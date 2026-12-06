# Freezing Data Scope Before Starting Processing

> **Batch Processing · DATA_PROCESSING** — A batch job needs to know **exactly which data belongs to the run** before starting normalization, filtering, transformation, joins, grouping, and aggregation. If a program discovers additional files while reading, reads a mutating reference table, or uses date conditions without an explicit timezone, the same `runId` can yield two different results. This lesson designs an **input scope contract** for batch processing with Java Collections/Stream API that can be reconciled, rerun, and extended to streaming and distributed systems without dropping or double-counting data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why you must **freeze the source set**, **time interval**, **reference data version**, and **processing rules** before executing a batch.
2. Distinguish **file/record read scope**, **eligible event scope**, **consistent snapshot**, and **source progress position**.
3. Use a file *manifest* or database snapshot to fix inputs; recognize the limitations of merely "listing files" or recording a single timestamp.
4. Define **half-open** time boundaries `[start, end)` using `Instant`, converted from a business date and `ZoneId`, without confusing event time with ingestion/processing time.
5. Design Java 17 code with `record`, `List`, `Map`, `BigDecimal`, `Instant`, `OffsetDateTime`, and the Stream API to read the exact frozen source set and reconcile every branch.
6. Establish rules for late-arriving data, mid-batch failures, retries, backfills, report versioning, and atomic publication.
7. Understand additional requirements for state, watermarks, CDC, backpressure, partitioning, distribution, and consistency when batch coordinates with streaming or distributed processing.

## 2. "Data Scope" Is More Than Just a Date Range

Suppose the system needs a report on **paid order revenue for November 1, 2026 in Vietnam**. That request alone is insufficient to run a reproducible job:

- Is **Nov 1** calculated in UTC or `Asia/Ho_Chi_Minh`?
- Do we use **when the order occurred** or **when the system received/read the order**?
- Which files need processing? Should a new file appearing while the job is running be included?
- If a file's contents are edited under the same name, which version is taken?
- Are orders updated or canceled after scope freeze reflected in this run?
- At what point in time is the customer → region table captured?
- Are events sent twice counted as two orders?
- If the job crashes at minute 40 and retries, will it **reread the exact same data** or automatically ingest newly arrived data?

A batch run can be conceptually described as:

\[
\text{BatchRun} =
(\text{sourceSnapshot},\text{inputManifest},\text{timeScope},
\text{referenceSnapshot},\text{contractVersion},\text{runId})
\]

This is a **mental model**, not a mandatory schema. In practice, components can be a database snapshot ID, a list of immutable object versions, an offset vector from a broker, or a combination of those sources.

### 2.1. Three Distinct Sets Within the Same Batch

Let:

- **`R` — read records:** every row present in the exact frozen source/files. May include errors, duplicates, and events outside the date range.
- **`V` — valid records:** records from `R` after parsing, validation, and duplicate policy.
- **`E` — eligible records for reporting:** the subset of `V` satisfying the date window, business status, and join conditions.

```text
Input manifest (R)
    → parse / validate
    → reject + reason
    → dedup eventId
    → filter [start, end) by event time
    → filter status PAID
    → join reference snapshot
    → group / aggregate (E)
```

**Not including a row in a report** can happen for several reasons. Do not label all of them "out of source scope"; distinguish **rows in the source that failed filters** from **rows that never belonged to the run's source**.

## 3. Dimensions That Must Be Frozen in the Contract

| Scope Dimension | Must Specify | Risk If Omitted |
|---|---|---|
| **Source** | System, bucket/table/topic, tenant, partition | Mixing data from another source or missing partitions |
| **Source version** | Snapshot ID, object version, checksum, CDC position | Reading two different states of the same "file" |
| **Input set** | List of files/partitions/row ranges or snapshot query | Extra files arriving mid-job make results unstable |
| **Business time** | `eventTime`, `ZoneId`, `[start,end)` | Wrong day/window, double-counting at boundaries |
| **Snapshot point** | Cutoff point of the source data | Records/versions mutate during read |
| **Reference tables** | Snapshot of customers, regions, FX rates, products | One batch uses two different join versions |
| **Data contract** | Schema, ID normalization, currency, validity, dedup | Rerun produces different result on same data |
| **Write scope** | Target, generation, idempotency key, publication method | Retry duplicates data or overwrites newer report |
| **Exception handling** | Invalid, missing, duplicate, late arrival, conflict | Silently drops data, cannot reconcile |
| **Permissions/access** | Credentials/access at the right time, retention | Snapshot unreadable when replay is needed |

You must freeze the **semantics** of these dimensions, not merely log them as strings.

### 3.1. Source Scope and Business Scope Are Independent

Suppose a file contains transactions for both Nov 1 and Nov 2. That file **can belong to the manifest** for the Nov 1 batch, yet the Nov 2 rows **must not be included in Nov 1 metrics**.

Conversely, a file arriving after the manifest is frozen that contains Nov 1 orders **is not automatically pulled into the running job**. It can go into the **next batch** or a **backfill/correction workflow** per the contract. Defining such boundaries clearly prevents scope "drift" during processing.

## 4. Freezing File Sets with an Immutable Manifest

For file batches, a verifiable pattern is creating a **manifest** upfront, after which all workers read only the listed objects.

Conceptual structure example:

```yaml
runId: "sales-2026-11-01-r01"
source: "order-events"
sourceSnapshotId: "orders-export-snapshot-S184"
businessDate: "2026-11-01"
reportingZone: "Asia/Ho_Chi_Minh"
eventTimeRange:
  startInclusive: "2026-10-31T17:00:00Z"
  endExclusive: "2026-11-01T17:00:00Z"
schemaVersion: "order-event-v3"
contractVersion: "daily-paid-revenue-v2"
referenceSnapshotId: "customer-regions-R77"
files:
  - key: "orders/part-0001.jsonl"
    objectVersion: "v8"
    expectedRows: 4
    sha256: "<checksum-from-source>"
  - key: "orders/part-0002.jsonl"
    objectVersion: "v3"
    expectedRows: 4
    sha256: "<checksum-from-source>"
outputGeneration: "sales-2026-11-01-g17"
publishState: "BUILDING"
```

`sha256` here is an **illustrative checksum placeholder**, not a real computed hash. In real production systems, the manifest must store the true checksum of the frozen bytes and re-verify it on read.

### 4.1. What Makes a Good Manifest?

1. **Complete object list:** which files, which partitions, which versions, and read order if it matters.
2. **Content identity:** immutable object version and/or checksum, byte size, expected record count.
3. **Freeze point:** who/which task decided the manifest is complete, `READY` state, `runId`.
4. **Time bounds and filter rules:** unambiguous business time range.
5. **Interpretation info:** schema/contract version, currency unit, zone, reference snapshot.
6. **Publication scope:** output generation, destination key, and completion rules.

**Recording only path + rowCount is not enough**. A file edited while keeping the same row count can still alter revenue. If storage supports immutable object version IDs, use explicit versions; if files can change at the same path, use snapshots/copy-on-write or a protocol prohibiting mutation during reads.

### 4.2. Why Listing a Directory and Running Is Not Always Safe

Code like:

```java
// Anti-pattern for a scope contract:
Files.list(inputDirectory)
    .filter(path -> path.toString().endsWith(".jsonl"))
    .forEach(this::processFile);
```

has several problems:

- New files may appear while other workers start scanning.
- A producer may still be halfway through writing a file.
- Two retries will see two different lists.
- One filename can point to two different content versions.
- There is no proof that **all expected partitions were read**.

A better approach is for the producer to write files with immutable names/versions and publish a **completion marker** or commit the manifest after all files are ready; consumers process only committed manifests. Across object storage or HDFS, commit semantics differ; do not assume rename/listing/transaction semantics are identical across systems.

### 4.3. Two States: "File Seen" vs. "File Ready"

A file appearing in a listing does not mean it has finished writing. Common strategies:

- Write to a temporary name, and only commit/rename once complete as supported by the storage engine.
- Write to an immutable object, then commit a manifest referencing the **exact object version**.
- Have the producer emit a signed/checksummed `_SUCCESS`/manifest after checking all partitions.
- Verify partition counts, record counts, and checksums before transitioning `BUILDING → READY`.

Do not treat `_SUCCESS` as absolute proof unless the producer enforces strict creation rules; build a clear **data export/import protocol**.

## 5. Freezing Time Intervals with `Instant` and `ZoneId`

### 5.1. Use Half-Open Intervals `[start, end)`

For business date `2026-11-01` in `Asia/Ho_Chi_Minh`:

```text
startInclusive = 2026-10-31T17:00:00Z
endExclusive   = 2026-11-01T17:00:00Z
```

These two bounds can be created in Java:

```java
LocalDate businessDate = LocalDate.of(2026, 11, 1);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();

boolean belongs = !eventTime.isBefore(start)
    && eventTime.isBefore(end);
```

In this snippet, `eventTime` is the `Instant` of a parsed record. Half-open intervals ensure:

- Records at exact `start` **are included** in the day under consideration.
- Records at exact `end` **belong to the next day**, never double-counted.
- No need to construct end-of-day values like `23:59:59.999` that can miss micro/nanoseconds.
- In zones with DST, taking the **start of two consecutive calendar days** is more accurate than blindly adding `24 hours`.

### 5.2. Event Time Is Not Ingestion Time

Consider an event:

```text
occurredAt = 2026-11-01T16:59:00Z
receivedAt = 2026-11-01T17:07:00Z
processedAt = 2026-11-03T09:00:00Z
```

The order occurred at **23:59 on Nov 1 in Vietnam**, was received at **00:07 on Nov 2**, and the batch processed it on Nov 3. If the report asks for **transaction date**, filter by `occurredAt`. If the question is "which day was the event ingested," `receivedAt` is appropriate.

**Business day scope** and **source data snapshot scope** are not the same: an order with event time Nov 1 arriving on Nov 5 might **not be in the snapshot** of the batch run on Nov 2. That is a **late-data** issue, not a reason to silently mutate a published manifest.

### 5.3. Distinguish Zoned Calendar Days from Absolute Durations

For daily periods in a zone with daylight saving transitions, the span from one day's start to the next can be **23, 24, or 25 hours**. Do not use `start.plus(Duration.ofDays(1))` as a general formula for the end of a local calendar day.

If a report spans multiple tenants in different zones, freeze the zone per tenant/snapshot or split batches cleanly. Avoid `ZoneId.systemDefault()`, because jobs running on different machines can group records differently.

## 6. Freezing Database Snapshots and Reference Tables

### 6.1. SQL Has Multiple Consistency Models

A query reading a table on a database with active concurrent updates may see different records if split into multiple pages/calls.

For example, on a database **supporting snapshot isolation or appropriate repeatable read**, a job can pin a transactional snapshot so multiple SELECT statements see the same state per the DBMS guarantees. However:

- **Isolation levels, transaction snapshots, MVCC retention, and snapshot export capabilities** depend on the specific database.
- A transaction **lasting for hours** can impact resources/retention and is not always advisable.
- Using `LIMIT/OFFSET` on mutating data without a stable sort key and consistent snapshot easily skips or duplicates rows.
- A cutoff `updatedAt <= :time` is **not** sufficient proof of a consistent snapshot if clocks are skewed, data is backdated, or the condition does not cover all mutations.

There is no cross-database synchronization merely because queries use the **same timestamp**. If orders and customers live in two separate sources, you must define **which snapshot pair may be combined** or use a versioned materialized reference store.

### 6.2. Example: Customer Table Changes Region Mid-Batch

The batch has processed 60% of orders under snapshot:

```text
C01 -> North  (reference snapshot R1)
```

Mid-job, the reference table is updated:

```text
C01 -> South  (reference snapshot R2)
```

If the rest of the job looks up `customers` at its current live state, the same `customerId=C01` within one `runId` can be tagged both North and South. Global revenue might still match, yet **regional revenue is wrong**.

The contract must state **at what point region is taken**: snapshot R1, snapshot R2, or the effective state at each order's `occurredAt` (*temporal/as-of join*). For as-of joins, freeze the version history and verify that effective intervals do not overlap and cause fan-out.

### 6.3. CDC High-Water Marks Do Not Replace Business Dates

If a batch needs to be followed up by a change stream (CDC), mark `H` can be a log sequence, source offset, or vector of frozen partition positions. It dictates **which changes belong to the snapshot and which must be replayed next**.

`H` is not the same concept as `endExclusive` of event time. A transaction update occurring yesterday may still carry a log position **after H**. Hence you must design all three together:

- **Consistent snapshot** up to position `H`.
- **CDC after H** with no gaps and deduplication across any overlap window.
- **Time scope** filtering business logic by `occurredAt` or defined date rules.

With multiple partitions, a scalar mark does not automatically cover all of them. You may need a source position vector and a connector-supported barrier/snapshot protocol.

## 7. Batch Workflow Before Processing the First Row

```mermaid
flowchart TB
    A["Select reporting period, source, tenant"] --> B["Create snapshot/manifest<br/>and freeze reference version"]
    B --> C{"Is manifest complete, immutable,<br/>and verified?"}
    C -->|No| X["Block job / await commit<br/>do not read partial data"]
    C -->|Yes| D["Freeze run contract<br/>time scope, schema, dedup"]
    D --> E["Read ONLY sources in manifest"]
    E --> F["Parse, normalize, validate<br/>quarantine errors"]
    F --> G["Dedup → filter event time<br/>→ filter business rules"]
    G --> H["Join reference snapshot"]
    H --> I["Group / aggregate and reconcile"]
    I --> J{"Results complete and valid?"}
    J -->|No| Q["Keep in staging; log errors<br/>do not publish"]
    J -->|Yes| P["Write output generation<br/>and publish atomically"]
```

**A run starts processing** only after having a **locked contract**. Child workers may execute in parallel, but must never alter the file list, time bounds, schema, or reference snapshot on their own.

### 7.1. Freezing Scope Does Not Mean "No Further Filtering"

The manifest defines the bytes/records **permitted to be read**. Parsers and pipelines can still quarantine bad data, deduplicate, filter by status, or filter by event time.

A filter may drop a row **according to the frozen contract**; it must not secretly change the reporting period or alter criteria to "hit expected revenue."

## 8. Java 17: Processing Only the Two Frozen Files Even When a New File Appears

This simple example uses in-memory data while modeling **manifest**, **file revisions**, and **reference snapshot**. It illustrates the behavioral boundaries of a batch. Each order has an `eventId` to prevent replay duplicates; the report computes `PAID` order revenue by region for **November 1, 2026 in Vietnam**.

**Assumptions of the example:**

1. File snapshot `r1` does not mutate during read; `DataFile` in the demo is an immutable list.
2. `Manifest` freezes **two** files `part-a` and `part-b` (4 rows each); a file `part-c` exists in the store but is **not in the manifest**, so the job does not pick it up.
3. Checking `revision` and row count is illustrative; production must also verify **actual checksum/object version** because identical row counts can still have different bytes.
4. `eventId` is unique for a logical event; replays with identical canonical payload are dropped, while same ID with different content raises an error.
5. `occurredAtText` must be an ISO-8601 timestamp with offset; parsed via `OffsetDateTime` and converted to `Instant`.
6. `amountText` must be a positive integer VND amount; uses `BigDecimal` to avoid depending on `double`.
7. Table `C01 → North`, `C02 → South` is a **frozen snapshot**; order `C99` has no region assigned.
8. Records can be excluded by **date**, **status**, or **join**, yet still belong to the frozen file set and are counted in reconciliation.

### 8.1. Sample Data

| File | Event | Status | Amount | occurredAt (UTC) | Interpretation |
|---|---|---|---:|---|---|
| A | E01 | PAID | 100000 | 2026-11-01T16:59Z | Inside Nov 1 in Vietnam |
| A | E02 | PAID | 80000 | 2026-11-01T17:00Z | Exactly at **end** boundary, excluded from Nov 1 |
| A | E03 | CANCELLED | 50000 | 2026-11-01T08:00Z | Inside day but not PAID |
| A | E04 | PAID | `"wrong"` | 2026-11-01T10:00Z | Invalid amount, rejected |
| B | E05 | PAID | 60000 | 2026-11-01T09:00Z | Inside day, customer C02 |
| B | E01 | PAID | 100000 | 2026-11-01T16:59Z | Duplicate of E01, not counted twice |
| B | E06 | PAID | 40000 | 2026-10-31T16:59Z | Before **start** boundary |
| B | E07 | PAID | 30000 | 2026-11-01T12:00Z | Inside day, customer C99 has no region |
| C | E08 | PAID | 70000 | 2026-11-01T12:20Z | **File not in manifest; not read** |

The revenue of the frozen batch is `100000 + 60000 = 160000 VND`. If file C were added while the job ran and automatically ingested, the result would increase by `70000` to `230000` under the same `runId` — an example of **scope drift**.

### 8.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FixedBatchScopeDemo {
    record RawOrder(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Order(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    record FileRef(String key, String revision, int expectedRows) {}

    record DataFile(String revision, List<RawOrder> rows) {
        DataFile {
            rows = List.copyOf(rows);
        }
    }

    record Manifest(
        String runId, LocalDate businessDay, ZoneId zone,
        List<FileRef> files, Map<String, String> regions
    ) {
        Manifest {
            files = List.copyOf(files);
            regions = Map.copyOf(regions);
        }
    }

    sealed interface Result permits Accepted, Rejected {}
    record Accepted(Order order) implements Result {}
    record Rejected(String eventId, String reason) implements Result {}

    record Enriched(Order order, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static String normalize(String s) {
        return s == null ? null : s.strip().toUpperCase(Locale.ROOT);
    }

    static Result parse(RawOrder raw) {
        if (raw == null) return new Rejected("?", "NULL_ROW");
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

        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected(id, "MISSING_AMOUNT");

        BigDecimal amount;
        try {
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(0, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException ex) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank())
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Order(
                id, orderId, customerId, Status.valueOf(status),
                amount, occurredAt
            ));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static List<RawOrder> verifiedRows(
        Map<String, DataFile> store, FileRef ref
    ) {
        DataFile file = store.get(ref.key());
        if (file == null
                || !file.revision().equals(ref.revision())
                || file.rows().size() != ref.expectedRows()) {
            throw new IllegalStateException(
                "INPUT_MANIFEST_MISMATCH: " + ref.key());
        }
        return file.rows();
    }

    static RawOrder row(
        String eventId, String orderId, String customerId,
        String status, String amount, String occurredAt
    ) {
        return new RawOrder(
            eventId, orderId, customerId, status, amount, occurredAt);
    }

    public static void main(String[] args) {
        Map<String, DataFile> store = Map.of(
            "batch/part-a", new DataFile("r1", List.of(
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T16:59:00Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T17:00:00Z"),
                row("E03", "O103", "C01", "CANCELLED", "50000",
                    "2026-11-01T08:00:00Z"),
                row("E04", "O104", "C02", "PAID", "wrong",
                    "2026-11-01T10:00:00Z")
            )),
            "batch/part-b", new DataFile("r1", List.of(
                row("E05", "O105", "C02", "PAID", "60000",
                    "2026-11-01T09:00:00Z"),
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T16:59:00Z"),
                row("E06", "O106", "C01", "PAID", "40000",
                    "2026-10-31T16:59:00Z"),
                row("E07", "O107", "C99", "PAID", "30000",
                    "2026-11-01T12:00:00Z")
            )),
            // A newly arrived file; not part of the frozen manifest.
            "batch/part-c", new DataFile("r1", List.of(
                row("E08", "O108", "C01", "PAID", "70000",
                    "2026-11-01T12:20:00Z")
            ))
        );

        Manifest manifest = new Manifest(
            "run-20261101",
            LocalDate.of(2026, 11, 1),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            List.of(
                new FileRef("batch/part-a", "r1", 4),
                new FileRef("batch/part-b", "r1", 4)
            ),
            Map.of("C01", "North", "C02", "South")
        );

        Instant start = manifest.businessDay()
            .atStartOfDay(manifest.zone()).toInstant();
        Instant end = manifest.businessDay().plusDays(1)
            .atStartOfDay(manifest.zone()).toInstant();

        // Important: iterate manifest, NOT store.keySet().
        List<Result> results = manifest.files().stream()
            .flatMap(ref -> verifiedRows(store, ref).stream())
            .map(FixedBatchScopeDemo::parse)
            .toList();

        List<Rejected> invalid = results.stream()
            .filter(r -> r instanceof Rejected)
            .map(r -> (Rejected) r).toList();
        List<Order> valid = results.stream()
            .filter(r -> r instanceof Accepted)
            .map(r -> ((Accepted) r).order()).toList();

        Map<String, Order> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Order order : valid) {
            Order previous = unique.putIfAbsent(order.eventId(), order);
            if (previous == null) continue;
            if (!previous.equals(order)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID: " + order.eventId());
            }
            duplicates++;
        }

        // Half-open bounds computed from the manifest's zone.
        List<Order> inScope = unique.values().stream()
            .filter(o -> !o.occurredAt().isBefore(start)
                      && o.occurredAt().isBefore(end))
            .toList();

        List<Order> paid = inScope.stream()
            .filter(o -> o.status() == Status.PAID).toList();

        List<Order> unmatched = paid.stream()
            .filter(o ->
                !manifest.regions().containsKey(o.customerId()))
            .toList();

        List<Enriched> matched = paid.stream()
            .flatMap(o -> Optional.ofNullable(
                    manifest.regions().get(o.customerId()))
                .map(region -> new Enriched(o, region))
                .stream())
            .toList();

        Map<String, Totals> revenueByRegion = matched.stream().collect(
            Collectors.toMap(
                Enriched::region,
                e -> new Totals(1L, e.order().amount()),
                Totals::merge,
                TreeMap::new
            )
        );

        System.out.printf(
            "manifest=%s files=%d raw=%d valid=%d invalid=%d " +
            "duplicates=%d unique=%d outside=%d inScope=%d " +
            "paid=%d cancelled=%d unmatched=%d matched=%d groups=%d%n",
            manifest.runId(), manifest.files().size(),
            results.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), unique.size() - inScope.size(),
            inScope.size(), paid.size(), inScope.size() - paid.size(),
            unmatched.size(), matched.size(), revenueByRegion.size()
        );

        revenueByRegion.forEach((region, total) ->
            System.out.printf("%s | orders=%d | revenue=%s%n",
                region, total.count(), total.revenue().toPlainString())
        );
        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(o -> System.out.println(
            "UNMATCHED " + o.eventId()));

        boolean lateFileIncluded = manifest.files().stream()
            .anyMatch(ref -> ref.key().equals("batch/part-c"));
        System.out.println("lateFileIncluded=" + lateFileIncluded);
    }
}
```

### 8.3. Expected Output

```text
manifest=run-20261101 files=2 raw=8 valid=7 invalid=1 duplicates=1 unique=6 outside=2 inScope=4 paid=3 cancelled=1 unmatched=1 matched=2 groups=2
North | orders=1 | revenue=100000
South | orders=1 | revenue=60000
REJECT E04 INVALID_AMOUNT
UNMATCHED E07
lateFileIncluded=false
```

### 8.4. Why Did the Input Dataset Not Change?

`store` is the set of accessible objects, **not** the list of objects to process. The job iterates only over the frozen `manifest.files()`, so `part-c` does not participate even though it contains a `PAID` transaction on the target date and already sits in the simulated `store`.

`verifiedRows` detects missing files, differing revisions, or mismatched row counts. It **does not prove byte-level integrity** if contents change while retaining a mock revision and row count; real systems require immutable object versions/checksums from the storage layer.

### 8.5. Reconciling Every Branch

```text
raw = invalid + valid
    = 1 + 7 = 8

valid = duplicates + unique
      = 1 + 6 = 7

unique = outside + inScope
       = 2 + 4 = 6

inScope = cancelled + paid
        = 1 + 3 = 4

paid = unmatched + matched
     = 1 + 2 = 3

SUM(report.orders) = matched = 2
SUM(report.revenue) = 100000 + 60000 = 160000 VND

REJECT E04   → invalid amount
DUPLICATE E01 → same eventId and payload
OUTSIDE E02, E06 → outside [start,end)
CANCELLED E03 → in day but not PAID
UNMATCHED E07 → missing region mapping C99
EXCLUDED FILE part-c → not in manifest; excluded from raw=8
```

These identities hold only when each valid record falls into **one classification branch at each step**, deduplication is by `eventId`, and the join is many orders → one customer in the snapshot. With 1:N joins or multi-error records, metrics must be adjusted per the contract.

### 8.6. Limitations of the Example

- This is an immutable simulation in RAM, **without real filesystem/database I/O**, and without distributed checkpointing.
- `List<Result>` and `Map` hold all data for illustration. Large batches can stream sequentially per file/partition, maintain per-group accumulators, or use out-of-core engines; **never dynamically expand the file list**.
- The example uses `eventId` to deduplicate events, but does not address snapshots with **multiple versions of the same `orderId`**. For updating state snapshots, version and selection rules are needed; for ledgers, each transaction must be processed individually.
- `part-c` can be ingested into **a new run/correction**. Do not quietly append it to an already published `runId` without changing the scope contract and result version.
- If the report is defined as "all transactions occurring on Nov 1 **including late data arriving until week's end**," you must specify the **ingestion cutoff** and end-of-week snapshot mechanism; freezing a manifest at a single instant does not satisfy that requirement by itself.
- Auditing/data sensitivity concerns require appropriate storage and access control; hashes or manifests do not replace data governance policies.

## 9. Multi-File or Multi-Partition Batches: Assignment and Completeness Control

A large job might freeze:

```text
manifest.files = [
  part-0001,
  part-0002,
  ...,
  part-0400
]
```

Then 20 workers process subsets of files. Key requirements:

- Each `FileRef` in the manifest is processed **exactly once** (unless the contract allows rereads with idempotency keys).
- No file is skipped due to task timeout or worker death.
- Task retries on the same file must not **additively write results** a second time.
- The same `eventId` may appear across **two files** or partitions; per-file dedup is insufficient if the contract requires batch-wide uniqueness.
- Reference tables and normalization policies must be uniform across workers.
- Partial result sets are published only after all expected parts succeed.

### 9.1. Manifest-Driven Assignment Protocol

One design approach:

```text
runId: R1
manifestVersion: M1
totalPartitions: 400

Worker A → assigned {1..20}
Worker B → assigned {21..40}
...
Worker T → assigned {381..400}
```

Partial results should carry keys such as `(runId, manifestVersion, partitionId, attemptEpoch)` to distinguish attempts; the coordinator picks **one accepted complete result per partition**, rather than blindly summing all attempts.

If a partition returns different results across two attempts of the **same manifest and algorithm**, that may indicate mutated source data, join snapshot drift, or non-deterministic code. Investigate rather than taking whichever wrote last.

### 9.2. Cross-Partition Deduplication

This may require:

- Shuffling/grouping by `eventId` so duplicates land together.
- Using a unique table with version/transaction checks.
- Or producing unpublished intermediate results, then applying global deduplication before grouping.

**Merging per-partition totals is insufficient to fix cross-partition duplicates** once `eventId` has been discarded. Thus step ordering is part of the data contract.

### 9.3. Associativity of Aggregations

`SUM` and `COUNT` can be computed locally and merged because each element contributes additively under the same key and contract. However, an `AVG` metric must retain **`sum` and `count`** or **valid numerator and denominator**, rather than taking an unweighted average of partition averages. `COUNT DISTINCT` or medians require different state/algorithms.

Use `BigDecimal` for money or integer minor units with sufficient range, avoiding premature rounding and counter overflow.

## 10. Freezing Scope with Database Paging and CDC

### 10.1. Paging Over Mutating Data

If page 1 is fetched with `OFFSET 0`, followed by inserts/deletes, page 2 with `OFFSET 1000` can skip or duplicate rows unless there is a stable snapshot and ordering. **Keyset pagination** along an increasing key eliminates many offset hazards, yet **does not create a snapshot by itself** if rows can be updated or deleted.

Safer approaches depend on the source:

- Snapshot transactions capable of partitioned reads on the exact snapshot.
- Materialized exports with an immutable manifest.
- CDC snapshot combined with positioned change logs when catch-up is required.
- For append-only data, freezing a source-committed high-water key/offset while still verifying monotonicity/completeness.

### 10.2. Snapshot + CDC: Avoiding Gaps and Overlaps

```mermaid
flowchart LR
    S["Snapshot up to H"] --> B["Fixed batch processing"]
    L["CDC after position H"] --> D["Dedup + version contract"]
    B --> M["Per-entity state or staging"]
    D --> M
    M --> V["Reconcile and publish"]
```

Mark `H` must come from a **consistent source protocol**. Taking a snapshot up to H while reading CDC from `H+10` drops changes in between. Reading CDC from an overlapping position delivers the same change twice: handle idempotency using `eventId`/version or source rules.

**Never treat `H` as an event-time watermark**: events that occurred in the past can still be written to CDC after H due to updates, cancellations, or adjustments.

## 11. Coordinating with Streaming and Late Data

**Streaming** ingests continuously; **batch** processes a defined finite set. Both may feed the same data store, yet must not overwrite each other depending on execution order.

### 11.1. When Is a Period Considered "Closed"?

For example, the Nov 1 revenue report can have three statuses:

1. **PROVISIONAL:** temporary report still accepting late data.
2. **READY/FINAL:** past the acceptance cutoff and reconciled per contract.
3. **CORRECTED:** published output replaced by a new generation due to retroactive amendments.

These labels are **product policies**, not built-in states of Java or a streaming engine. If an event arrives late after `FINAL`, a decision is needed: run a correction, book an adjustment in a later period, or reject with reason; never slip it into a previously finalized run.

### 11.2. Watermarks Do Not Replace Manifests

A watermark in streaming is an estimated progress signal for **event time**, helping decide when to close windows/timers. It does not prove:

- A file export finished writing all files of a run.
- Reference tables used the same snapshot.
- No further retroactive events can arrive.
- A report is complete enough for official batch publication.

A batch run may be triggered **after a watermark** if that is the policy, yet it still must freeze the **source set, snapshot, and computation contract**.

### 11.3. Preventing Backfills from Overwriting Newer Results

When backfilling an old period, build a **new output generation** in staging, verify against the snapshot or catch up newer CDC/updates, then flip the publication pointer via transaction/CAS. For per-entity updates, use business versions and deduplication so older data never beats newer data.

An `INSERT OVERWRITE` can be valid when writing into a **building generation** of complete scope, yet dangerous if directly replacing a partition being updated by live streams before the backfill completes.

## 12. Writing Results: Staging, Commit, and Safe Reruns

### 12.1. Distinguishing Computation Complete from Publication Complete

A batch can finish reading all files yet still not have:

- Successfully written all grouped results.
- Written sufficient reconciliation/quarantine counts.
- Verified that no partition failed.
- Committed the transaction at the sink.
- Switched the generation readable by consumers.

Only once all checks pass does it transition from `BUILDING` to `PUBLISHED`.

### 12.2. Example Result Protocol

```text
1. Create generation G17 (BUILDING, manifest M42, algorithm V2)
2. Process exactly the refs in M42
3. Save partial results keyed by (G17, partitionId)
4. Verify expected partitions, row counts, checksums, counters
5. Merge global dedup/groups and check business invariants
6. Mark G17 READY (immutable)
7. Atomic CAS: publishedGeneration from G16 to G17
8. Readers now read only G17
```

If step 5 fails validation, G16 remains served and G17 stays in staging for fixes/retries. If step 7 fails because a newer generation was already published, do not overwrite the pointer backward.

### 12.3. Idempotency of Reruns

Use one or more keys:

- `(runId, manifestVersion, partitionId)` for partial results.
- `(generation, businessDay, region)` for grouped reports.
- `(sourceSystem, eventId)` for event deduplication.
- `(orderId, orderVersion)` for business state when the source is versioned snapshots.

The right key depends on **grain** and purpose. Do not use `runId` alone to claim a transaction row is unique. Nor use `eventId` when the problem needs to count distinct status transitions of an order without update semantics.

If the sink lacks transactions spanning current state and aggregate tables, you can write a changelog/outbox to apply uniquely keyed deltas, or recompute reports from normalized state. A **source checkpoint** does not by itself guarantee exactly-once writes externally.

## 13. Error Handling Before and During a Batch Run

| Error / Situation | Recommended Response |
|---|---|
| Manifest not `READY` | Do not process; require producer completion |
| Listed file missing | BLOCKED/FAILED; do not publish incomplete result |
| Object version or checksum mismatch | Halt/quarantine; do not silently read new version |
| Unexpectedly empty file | Verify row counts/expectations; do not assume "zero orders" |
| Record missing event time | Reject with reason; do not assign processing time without contract |
| Invalid amount value | Quarantine; do not add money or replace with 0 |
| Duplicate `eventId` and payload | Deduplicate and increment counter |
| Duplicate ID with differing payload | Conflict; do not pick arbitrarily |
| Missing reference row | Unmatched/side output; publish per policy |
| Source mutates during read | Detect via version/checksum/snapshot; fail or start new generation |
| Task timeout/retry | Rerun exact `FileRef`; partial results are idempotent |
| Partially written output | Staging stays unpublished; retry/reconcile |
| Data arrives after freeze | New run/correction per policy; do not edit manifest |
| Batch and live write same sink | CAS/version/generation/fencing to prevent old overwriting new |

**Avoid** `catch (Exception) { /* ignore */ }` when reading files or parsing: it can let a job finish with a "low-revenue report" without anyone realizing 10% of data was dropped. Counts and reasons must exist at every step.

## 14. Verifying Scope: Row Counts Alone Are Not Enough

### 14.1. Completeness Invariants

At the manifest level:

```text
expected_files = processed_files + failed_files + pending_files

In a READY generation:
failed_files = 0
pending_files = 0
processed_files = expected_files

expected_raw_rows = SUM(manifest.expectedRows)
read_raw_rows     = SUM(rowsReadForEachSelectedFile)
```

In the sample:

```text
expected_files = 2
processed_files = 2
expected_raw_rows = 4 + 4 = 8
read_raw_rows = 8
```

Yet **matching 8 rows does not prove identical content**; verify object version/checksum identity and source ID/snapshot.

### 14.2. Pipeline-Level Invariants

```text
raw = invalid + valid
valid = duplicate + unique
unique = outside_time_scope + within_time_scope
within_time_scope = business_filtered + business_eligible
business_eligible = unmatched + matched

report_count = matched      (when N:1 join and one order → one group)
report_revenue = SUM(matched.amount)
```

If a record can appear in multiple groups or undergo a 1:N join, adjust the definition of `report_count` and the revenue formula rather than enforcing these invariants mechanically.

### 14.3. Cross-Run Invariants

For the **same manifest, same object versions, same reference snapshot, and same contract**:

- The set of validly parsed events must be identical.
- Counters for invalid/duplicate/outside/unmatched must be identical.
- Grouped results and revenue must match in **arithmetic semantics**, modulo any explicitly documented non-determinism.
- Output row ordering may differ if sorting is not required; ordering differences must never alter conflict resolution choices.
- Retries must never generate extra published result rows.

If a rerun yields a different total, investigate byte changes, reference snapshot drift, parse/timezone rules, algorithm version, dedup policy, invalid handling, or sink races.

## 15. Pre-Launch Operational Checklist

- **Business:** reporting period, tenants/sources, metric definitions, contract version?
- **Source set:** manifest committed? All files/partitions, object versions, checksums, and expected row counts present?
- **Time:** event time or ingestion time? `ZoneId` and `[start,end)` frozen?
- **DB source:** consistent snapshot? Risks of paging or snapshot retention expiring mid-job?
- **CDC:** did mark H come from a consistent protocol? Can it replay gap-free if needed?
- **Reference:** regions/FX rates/customers pinned to appropriate snapshot/version?
- **Keys:** dedup by event, entity version, or business key? Conflict resolution contract defined?
- **Joins:** N:1 cardinality verified; unmatched side output routed?
- **Resources:** estimated row count, key cardinality, RAM, disk spill, shuffle, read/write throughput, skew?
- **Distributed:** one accepted result per partition, retries cannot double-add?
- **Sink:** writing to staging or production? Generation/atomic switch/rollback present?
- **Validation:** counters for invalid, duplicate, outside, businessFiltered, unmatched, matched, revenue?
- **Operations:** alerts on progress, checksum mismatch, lag, retries, timeouts, backpressure?
- **Late risk:** how is data arriving after freeze backfilled?
- **Reproducibility:** are manifest, checksums, snapshots, contract, code version, and reconciliation numbers retained?

## 16. Common Mistakes

1. **"Running by date" is enough**: lacks timezone, timestamp field, and frozen source snapshot.
2. **Listing files during processing**: same `runId` reads different sets.
3. **Trusting filename as immutable identity**: contents can mutate at the same path.
4. **Reading a file as soon as it appears**: producer may not have committed fully.
5. **Saving only rowCount**: a file can have edited values with the same row count.
6. **Using `processedAt` to filter transaction date**: old backfills get counted under today's run.
7. **Using closed boundaries on both ends** `[start,end]`: an event at `end` is counted in two periods.
8. **Adding 24 hours for every local day**: breaks in zones with DST.
9. **Joining a live mutating reference table**: one batch uses multiple versions, making grouping unstable.
10. **Paging with OFFSET on a changing table**: can duplicate or skip rows.
11. **Treating CDC offset as event time**: log position and business occurrence time are different.
12. **Deduplicating per file independently then summing**: same `eventId` across two files gets double-counted.
13. **Checking only revenue total without row counts**: joins can multiply rows or errors across groups can cancel out.
14. **Editing an old manifest when a late file arrives**: destroys reproducibility of published results.
15. **Publishing partitions individually while building**: dashboards show incomplete totals.
16. **Retrying with a fresh `INSERT`**: partial results can duplicate.
17. **Changing `runId` without changing input/contract**: fails to address the root discrepancy.
18. **Treating a watermark as certification of batch completeness**: watermarks do not replace manifests and reconciliation.

## 17. Practice Exercises

1. Define a manifest for the `2026-11-01` daily report of a system with 3 immutable files, including `ZoneId`, object versions, checksums, reference snapshot, and output generation.
2. A file is edited from `amount=100000` to `110000` while keeping 4 rows. Does a row count check detect it? What additional check is needed?
3. Two consecutive daily batches use `[start,end)` bounds. Which day in `Asia/Ho_Chi_Minh` does an event at `2026-11-01T17:00:00Z` belong to?
4. If `E01` appears in both part-A and part-B, why is local `distinct` within each worker insufficient?
5. While a job is processing Nov 1, a new file arrives containing transactions for that day. Should you append it directly to the running list or create a new generation? Explain how to reconcile.
6. A customer table updates `C01: North → South` while a job is running. What happens if 50% of orders look up the old table and 50% look up the new table?
7. A batch reads a database using `LIMIT/OFFSET` during concurrent inserts/deletes. Give an example of skipping or duplicating a row and propose a way to freeze the snapshot.
8. In the Java code, try replacing `manifest.files()` with `store.keySet()`. How can file `part-c` alter the result, and why?
9. State the differences between `eventTimeEnd`, `snapshotId`, and `CDC high-water mark H`.
10. A job succeeds on 19/20 partitions and writes those 19 results straight into a production table. Design staging/commit so dashboards do not show an incomplete report.
11. A sales event from Nov 1 arrives on Nov 7, after the Nov 2 batch. Design a correction or backfill policy that preserves reproducibility.
12. Using the sample output, verify `8 = 1 invalid + 1 duplicate + 2 outside + 1 cancelled + 1 unmatched + 2 matched`.
13. If the report changes its algorithm from `SUM PAID` to `SUM PAID minus REFUND`, why can't you overwrite the old generation with an incomplete backfill?
14. Rerun the same manifest on two different worker pools. Which metadata, metrics, and invariants must match before allowing publication?

**Remember:** In **batch processing**, "freezing scope" means pinning down the **exact immutable source set**, **business time interval**, **reference snapshot**, **processing contract**, and **result generation** before computing. A versioned/checksummed manifest and `[start,end)` period form the foundation for drift-free reruns; validation, dedup, join, group, and aggregation steps must each be reconciled. When scaling from Java Collections/Stream API to multi-worker batches, streaming/CDC, or distributed processing, preserve source consistency, backpressure, error recovery, and atomic publication so a run retains clear semantics and verifiable results.
