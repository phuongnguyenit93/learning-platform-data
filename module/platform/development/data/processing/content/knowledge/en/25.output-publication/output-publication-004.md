# Staging and Publishing After Completeness Verification

A revenue analytics system processes 12 payment deliveries from two source partitions. Normalization and aggregation are nearly complete, yet reference data for **one customer** is still unavailable. Another worker has finished writing 5 of 6 result groups. If the dashboard reads the tables currently being written directly, users may see **missing revenue totals**, inconsistent group counts, or a report where some groups reflect the new version while others still reflect the old version.

The core solution of **"Staging and Publishing After Completeness Verification"** is to **separate data generation from the act of making data the official version**:

1. **Stage** results in an isolated area carrying `runId`, `attemptId`, and a specific source scope.
2. **Verify completeness and correctness**: all partitions/offsets covered, no required records left `PENDING`, passing validation, and reconciling counts, amounts, group keys, and reference versions.
3. **Publish** a verified version via a conditional **version/manifest pointer** swap so readers see only complete versions.
4. **Clean up staging** after a safe retention period once the version is no longer referenced; mid-flight failures must never lose the currently serving version.

This topic sits in the **Output Publication** chapter of **DATA_PROCESSING**: designing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation with **Java Collections and the Stream API**; distinguishing **batch, streaming, and distributed processing**, while handling state, time windows, backpressure, retries, checkpoints, and reconciliation.

**Principle:** `STAGED`, `VALIDATED`, and `PUBLISHED` are distinct states. **Finishing writing a file or batch does not mean the result is complete and allowed to appear on the dashboard.**

## 1. Why Writing Directly to Official Outputs Causes Bugs

Suppose the current published report `v1` is complete with total 900 VND; the system is computing `v2` with expected total 1,200 VND across three groups:

| Group | Published v1 | Expected v2 | v2 Status |
| --- | ---: | ---: | --- |
| T1/VIP | 300 | 500 | Computed |
| T1/NEW | 400 | 250 | Processing |
| T2/TRIAL | 200 | 450 | Waiting on reference data |
| **Total** | **900** | **1,200** | **Incomplete** |

If the writer **overwrites in place** group by group and a reader queries mid-process, it may observe:

```text
T1/VIP = 500  (v2)
T1/NEW = 400  (v1)
T2/TRIAL = 200 (v1)
TOTAL = 1100   (hybrid snapshot, neither v1 nor v2)
```

Some storage engines with **transactions and snapshot isolation** can prevent this if all updates fit inside a single transaction. However, when outputs span multiple files, partitions, tables, objects, or target systems, **never assume** individual `write` calls form an atomic multi-object snapshot.

### 1.1. Four Distinct Kinds of "Done"

| Milestone | Meaning | Ready to Publish? |
| --- | --- | --- |
| **Output created** | Worker wrote temporary rows/files | No |
| **Durably written** | Staging blob/table is persisted and readable | Not sufficient |
| **Snapshot verified** | Full scope covered, contract met, no blockers remain | Eligible to propose publish |
| **Successfully published** | Readers resolve the new official manifest/pointer | Yes, within the actual transaction scope |

*Durability*, *atomicity*, and *completeness* **are not the same property**. A staging file can be durable yet miss a partition; a publish pointer can be atomic yet point to wrong data if unchecked; a dashboard can read a consistent snapshot built from an **incomplete source cutoff**.

### 1.2. The Staging -> Validation -> Publication Model

```mermaid
flowchart TD
    S["Source snapshot / offset vector"] --> P["Normalize, filter, join, group"]
    P --> W["Staging output v2 / attempt"]
    W --> M["Manifest + lineage + checksums"]
    M --> G{"Publication gate"}
    G -->|"Missing offsets / pending / diff / conflict"| B["BLOCKED: keep v1 serving"]
    G -->|"PASS"| V["VALIDATED v2"]
    V --> C{"CAS / transaction publish pointer"}
    C -->|"Success"| L["currentVersion = v2"]
    C -->|"Stale owner/version"| R["REJECTED / re-check"]
    L --> Q["Reader gets consistent v2 snapshot"]
    B --> F["Retry / fix reference / rebuild staging"]
    F --> W
```

**Readers must not scan the staging directory and pick the newest file.** They must follow the **source of truth for published versions** to the exact manifest and the data that manifest describes.

## 2. Designing the Publication Contract

Before writing code, define the **publication unit**:

- An entire daily revenue table?
- A group `(businessDay,tenantId,segment)`?
- A finalized `[windowStart,windowEnd)` window?
- A snapshot spanning multiple source partitions at the same offset vector?
- A bundle containing both detail and aggregate tables that dashboards must see at the same version?

There is no single answer. If the dashboard needs a **national total matching its breakdown groups**, publishing partitions independently can produce hybrid snapshots. If each tenant is independent and the contract allows differing freshness, you can use **per-tenant publish pointers**, though cross-tenant comparisons must know how to pin a unified snapshot.

### 2.1. Distinguishing Four Identifiers

```text
sourceSnapshot   = payments-2026-11-29-cutoff-A
runId            = revenue-day-2026-11-29-rule-v3
attemptId        = attempt-002
outputVersion    = revenue-2026-11-29-v2
```

| Identifier | Meaning | Stable Across Retries? |
| --- | --- | --- |
| `sourceSnapshot` / offset vector | Exact scope of input data | **Yes**, when retrying same scope |
| `runId` / computation specification | Computation run with defined rules | Usually yes; record rules/config |
| `attemptId` | Specific execution attempt that may fail mid-way | **No**, retries get new attempts |
| `outputVersion` | Logical result version intended for publication | **Yes**, if recomputing same snapshot/rules |

**Do not name output versions solely by machine timestamp** if data can be rerun or corrected. Use a snapshot/rule-derived identity and a versioned publish pointer so you can verify whether results for the same logical version match.

### 2.2. What Should a Manifest Record?

A manifest can contain:

```yaml
outputVersion: revenue-2026-11-29-v2
runId: revenue-day-2026-11-29-rule-v3
attemptId: attempt-002
sourceSnapshot: payments-cutoff-A
sourcePositions:
  p0: 106
  p1: 207
schemaVersion: payment-v2
ruleVersion: revenue-v3
referenceSnapshot: customer-segment-v9
businessZone: Asia/Ho_Chi_Minh
outputType: SNAPSHOT
status: VALIDATED
sourceDeliveries: 12
includedPaid: 9
excluded: 1
duplicate: 1
rejected: 1
pending: 0
groupCount: 6
contributionCount: 9
amountVnd: "930"
outputSha256: <digest of canonical data>
```

This is an **illustrative manifest structure for the lesson**, not a change to lesson YAML metadata and not claiming it already exists in the repository. Workload-specific fields can expand to `windowConfig`, `allowedLateness`, `partitionerVersion`, `codeVersion`, `sourceChecksum`, `sinkTransactionId`, or `outputFiles` with checksums/sizes.

What matters is not having mountains of metadata, but enough to answer:

1. **Where did the data come from and what scope did it cover?**
2. **Which rules and reference data computed it?**
3. **Which invariants were verified on the result?**
4. **Which objects/files belong to this snapshot?**
5. **Who published it, at which version/epoch, and what must readers fetch?**

### 2.3. Version Pointers and Immutability

A good snapshot layout:

```text
/staging/run-42/attempt-2/...
/snapshots/revenue-v1/{manifest,part-*.parquet}
/snapshots/revenue-v2/{manifest,part-*.parquet}

published/current → revenue-v1   (before publish)
published/current → revenue-v2   (after publish)
```

Writers can build `revenue-v2` **without mutating `v1`**. At publish time, swap only the **current pointer** via a conditional operation. Readers fetch `current` **once** and use that exact manifest version throughout the read. Never let each sub-query resolve `current` separately when cross-query snapshot consistency is required.

If the UI reads from multiple sources that do not share a transaction/snapshot protocol, a single pointer guarantees only **partial** consistency. Coordinate a `snapshotToken/version` across queries, or explicitly accept weaker consistency per contract.

## 3. Staging: Building Results Invisible to Users

Staging can be:

- An SQL table `revenue_stage` keyed by `(runId,attemptId,GroupKey)`;
- An object prefix `s3://.../staging/run-.../attempt-.../`, or equivalent blob storage;
- Temporary `*.tmp` files on the same filesystem;
- Upserts into a **table version not yet referenced by the published snapshot**;
- Changelog deltas held in `PREPARED` state prior to commit.

Pick staging storage based on data volume and rollback needs. The minimum requirement is that **official readers cannot see staged data**, and retries never mix failing attempts with verified attempts.

### 3.1. Do Not Overwrite Published Paths In Place

Unsafe:

```text
current/revenue.csv
  -> open and truncate
  -> write half the rows
  -> crash
```

Readers may see a truncated file or partial rows. Better:

```text
staging/attempt-2/revenue.csv.tmp  (write completely, verify)
snapshots/revenue-v2/revenue.csv   (immutable)
published/current                  (swap atomically if supported)
```

**Renaming** a single file can be atomic when supported by the filesystem and OS, but **never infer atomicity for a directory of multiple files**, nor durability across power loss without proper flush/fsync. On object stores, never assume atomic rename. When publishing multiple objects, prefer a **verified manifest + CAS/transactional metadata pointer**.

### 3.2. Controlling Duplicate Writes in Staging

If a partition task writes partial `(count=3,sum=200)`, times out, and retries, you may see:

```text
attempt-1 / partition-p0 / group-G → partial 3 / 200
attempt-2 / partition-p0 / group-G → partial 3 / 200
```

**Never merge both partials** just because both sit in staging. The contract should identify one **logical partial ID** `(sourceSnapshot,partition,offsetRange,metricVersion,groupKey)` and pick exactly one **committed attempt**. Other attempts are `ABORTED` or excluded from the official manifest.

A rerun can yield a different checksum if output is not canonicalized (e.g., different row order); checksum comparisons must first normalize **ordering, locale, timezone, numeric scale/format, encoding**, and manifest scope.

### 3.3. Guarding Staging Against Unbounded Growth

Staging does not mean keeping everything forever:

- Cap unpublished versions and attempt counts;
- Set quotas on storage bytes and file/partition counts;
- Define retention for audit, quarantine, pending, and staged outputs;
- Alert on age of incomplete stages;
- Clean up **only objects guaranteed no longer referenced by readers or recovery**;
- Do not delete `v1` right after publishing `v2` if readers still pin snapshot `v1`.

When staging space runs low, apply **backpressure** to sources/workers or use durable spill storage—never delete active serving results to free space.

## 4. "Completeness Verification" Must Check Both Source Scope and Results

An output can have accurate arithmetic over **processed events**, yet still miss a partition or leave an event pending. The publication gate must answer both **is it complete?** and **is it correct?**.

### 4.1. Verifying Source Coverage

Suppose the source is pinned at a nextOffset vector:

```text
p0: [0,6)  => 6 source deliveries
p1: [0,6)  => 6 source deliveries

expectedSourceDeliveries = 12
```

Do not check only `maxOffset=5` across the job. Verify:

- Are **all partitions** in scope present?
- Does each partition contain **every offset in range** without duplicates?
- Were offsets 3 and 4 skipped while max is still 5?
- Did records from an out-of-scope partition sneak in?
- Do output and manifest share the same source snapshot and schema/rule/reference versions?

This applies to pinned finite sources. In streaming, the cutoff is an **offset/epoch/checkpoint vector** or window completion condition, not necessarily "end of topic".

### 4.2. Verifying Classification of Every Delivery

In examples where one input does not spawn multiple outputs, every delivery gets one final or pending decision:

```text
receivedDeliveries
  = included + excluded + duplicate + rejected + pending + blocked
```

If `pending>0`, do not mark `FINAL_COMPLETE` for a snapshot requiring all events. If pending items move to a durable queue and a `PRELIMINARY` snapshot is published per contract, **explicitly flag incompleteness**, cutoff, and subsequent correction mechanisms. Never relabel `PENDING` as `REJECTED` just because the retry budget ran out.

### 4.3. Verifying Counts/Sums and Group Keys

When each unique PAID event contributes once to exactly one group:

```text
sum(group.count) = includedPaid
sum(group.sum) = sum(amount of included unique logical events)
```

Also reconcile:

- **Union of `GroupKey`** between output and reference expectations; detect missing/extra groups;
- Counts and `BigDecimal` sums **per group**, not just the global total;
- Duplicates and excluded records have **reason codes** and audit trails;
- Customer/reference snapshot is a **single consistent version**;
- Business day derives from **event time and contract timezone**, not worker processing time;
- Check join cardinality; one fact matching 3 dimension rows can **triple** totals even when all outputs wrote cleanly.

If outputs use **overlapping sliding windows**, `sum(group.count)` equals the count of **valid window memberships**, not automatically unique events. With corrections/retractions, check the **net contribution of the final version**, not merely the sum of received deltas.

### 4.4. Verifying Structure and Integrity

Depending on data format:

| Check | What It Catches |
| --- | --- |
| File/partition count, byte length | Missing objects or unexpectedly empty files |
| Schema/column order, nullability, precision | Schema mismatch or lost decimal precision |
| SHA-256/CRC on canonical output | Tampering or data mismatch against manifest |
| Unique output key `(version,GroupKey)` | Two rows with same key from bad retry merge |
| Row-count, min/max, amount sum | Missing/extra contributions |
| Source coverage manifest | Missing offsets/partitions/parts |
| Rule/ref/timezone versions | Mixing two definitions |
| Pending, retry, quarantine status | Unresolved decisions |
| Snapshot readability | Can consumer credentials actually read written objects? |

**Checksums prove data matches the hashed bytes**, not that monetary amounts are right or no source events were missed. Wrong output hashed consistently still passes its checksum.

### 4.5. A Gate Is a Business Condition, Not Just `filesExist()`

A general gate:

```text
ready =
    allExpectedSourcePartitionsCovered
    AND noMissingOrDuplicateSourcePositions
    AND allRequiredWorkDecided
    AND pendingCount == 0
    AND noUnresolvedAmbiguousWrites
    AND schemaAndReferenceVersionsConsistent
    AND logicalEffectsDeduplicated
    AND perGroupCountSumReconciled
    AND outputObjectsDurableAndReadable
    AND manifestChecksumsValid
    AND publishOwnershipStillValid
```

Specific conditions vary by workload, but **never drop conditions just because a job runs slowly**. Distinguish `VALIDATION_FAILED` from `WAITING_FOR_REFERENCE`: a data defect unfixable by retries differs from an unready dependency.

## 5. Publishing a Version via a Conditional Operation

Building `v2` does not grant permission to blindly set `current=v2`. Publishers must defend against two cases:

- **Two concurrent writers publishing:** writers A and B both read `current=v1`; A publishes `v2`; B publishes `v3` based on an older source snapshot. If B overwrites blindly, the dashboard can **regress versions or drop corrections**.
- **Retry after timeout:** A published successfully but lost the response; A retries publish. An already-applied action must be **recognized idempotently** without creating conflicting history.

### 5.1. Compare-and-Swap (CAS)

In a system supporting versioned metadata or transactions:

```text
current = v1
candidate = v2, manifest is VALIDATED

CAS(current, expected=v1, next=v2)

If true:
    PUBLISHED v2
If false:
    STALE_EXPECTED_VERSION / CONCURRENT_PUBLISH
    re-read current and evaluate whether to rebuild
```

**Do not assume CAS exists just because a file/object write API exists.** Some object stores offer conditional writes via ETag/generation; databases use version-checked transactions; metadata services may expose CAS. Check the API, pointer read consistency, and coordination with manifest-referenced objects.

### 5.2. Idempotency Contract for Repeated Publish Calls

If `current.version==candidate.version` and **manifest, checksums, source scope, rules, and output objects match**, the publisher can return `ALREADY_PUBLISHED`. If `outputVersion` matches yet checksums or source scope differ, fail with `VERSION_CONTENT_CONFLICT`—never overwrite silently.

`attemptId` may differ between two tries; `outputVersion` and logical content must stay stable when retrying the **same computation**. If a newer reference snapshot changes output, specify clearly whether that is an **unpublished attempt** of the same version or **a new output version**; never mutate an **immutable published version**.

### 5.3. Readers Must Pin One Snapshot

Logically safe read flow:

```text
reader:
    snapshot = loadPublishedPointerOnce()
    manifest = loadManifest(snapshot.version)
    verify manifest.version == snapshot.version
    read all output parts declared by manifest
    render/aggregate within this pinned version
```

If a reader queries multiple services, pass `snapshotToken/outputVersion` across calls or have backends align on the snapshot. If one query reads before publish and another reads after publish without pinning, the UI can display **two mixed versions** even if each service behaved correctly.

### 5.4. Publication Sequence and Durability

A general sequence:

```text
1. Compute and write output parts to staging.
2. Confirm each part is durably stored and readable.
3. Verify schema, coverage, counters, checksums, source lineage.
4. Create immutable manifest for outputVersion.
5. Ensure all manifest-referenced objects are ready.
6. CAS/transaction switches published/current to the new manifest.
7. Report PUBLISHED once the pointer's source of truth confirms commit.
8. Only then update notifications/metrics and schedule GC.
```

You cannot replace this chain with a single `rename` when outputs span multiple systems. If the publish pointer succeeded but the response was lost, re-read the pointer and **manifest identity** before retrying; never mint a new version just due to a request timeout.

## 6. Example Dataset: 12 Deliveries, 2 Partitions, One Late Customer

We have a pinned source set covering `p0=[0,6)` and `p1=[0,6)`. Each event carries `(tenantId,eventId,customerId,status,amountVnd,eventTime)`. Normalization rules:

- `status` normalizes to `PAID` or `CANCELLED`;
- `amountVnd` is a **non-negative** integer string, parsed with `BigDecimal` to avoid floating-point error;
- `eventTime` must be an ISO-8601 timestamp with offset; business day is computed in `Asia/Ho_Chi_Minh`;
- Business event key is `(tenantId,eventId)`; duplicate deliveries with identical normalized content do not add again;
- Dimension join by `(tenantId,customerId)`, segment taken from **one versioned reference snapshot**;
- Each valid `PAID` logical event contributes **exactly once** to `(businessDay,tenantId,segment)`;
- `CANCELLED` is valid yet `EXCLUDED` from revenue metrics; invalid-amount records are `REJECTED` with audit.

| SourceRef | Event key | Customer | Status | Amount (VND) | Interpretation |
| --- | --- | --- | --- | ---: | --- |
| p0#0 | T1/E1 | C1 | PAID | 100 | T1/VIP, Nov 29 |
| p0#1 | T1/E2 | C2 | PAID | 200 | T1/NEW, Nov 29 |
| p0#2 | T1/E3 | C1 | CANCELLED | 900 | Valid, excluded from metric |
| p0#3 | T1/E4 | C1 | PAID | 50 | T1/VIP, Nov 29 |
| p0#4 | T1/E5 | C2 | PAID | 75 | T1/NEW, **Nov 28** |
| **p0#5** | **T1/E6** | **C99** | **PAID** | **60** | **R1 lacks C99 reference → PENDING** |
| p1#0 | T2/E7 | C1 | PAID | 300 | T2/TRIAL, Nov 29 |
| p1#1 | T2/E8 | C1 | PAID | 80 | T2/TRIAL, Nov 29 |
| p1#2 | T2/E9 | C2 | PAID | 40 | T2/NEW, **Nov 28** |
| p1#3 | T2/E10 | C1 | PAID | -10 | `REJECTED/INVALID_AMOUNT` |
| p1#4 | T1/E2 | C2 | ` paid ` | 200 | Duplicate `T1/E2`, same `Instant` |
| p1#5 | T2/E12 | C2 | PAID | 25 | T2/NEW, Nov 29 |

Reference snapshot **R1** holds `T1/C1=VIP`, `T1/C2=NEW`, `T2/C1=TRIAL`, `T2/C2=NEW` but is **not yet finalized** and lacks C99. Hence `p0#5` is not permanently `UNKNOWN_CUSTOMER`, but **PENDING**.

Reference snapshot **R2** is finalized, adding `T1/C99=VIP`. Re-staging against the **same source snapshot** with R2 eliminates pending records.

### 6.1. Two Staging Attempts Yield Different Results

| Metric | Stage R1 — Blocked from Publication | Stage R2 — Eligible |
| --- | ---: | ---: |
| Source deliveries | 12 | 12 |
| INCLUDED PAID | 8 | 9 |
| EXCLUDED CANCELLED | 1 | 1 |
| DUPLICATE | 1 | 1 |
| REJECTED | 1 | 1 |
| PENDING | **1** | **0** |
| Non-empty groups | 6 | 6 |
| Computed PAID total | **870 VND** | **930 VND** |
| Publication gate | **BLOCKED** | **PASS** |

**Both R1 and R2 can be internally consistent over the events they computed**, yet R1 still **lacks reference coverage** for one event. `sum(group.count)=8` in R1 does not prove all 9 valid logical PAID events in the full snapshot were processed.

### 6.2. Final Per-Group Results with R2

| GroupKey `(businessDay,tenant,segment)` | Count | Sum (VND) |
| --- | ---: | ---: |
| 2026-11-28 / T1 / NEW | 1 | 75 |
| 2026-11-28 / T2 / NEW | 1 | 40 |
| 2026-11-29 / T1 / NEW | 1 | 200 |
| 2026-11-29 / T1 / VIP | 3 | 210 |
| 2026-11-29 / T2 / NEW | 1 | 25 |
| 2026-11-29 / T2 / TRIAL | 2 | 380 |
| **Total** | **9** | **930** |

Total from R2: `75+40+200+210+25+380=930` VND. R1 had Nov 29 T1/VIP at `150` VND; only after processing E6 (60 VND) does the group reach `210`. In both stages, **the two deliveries of E2 are counted only once**.

**Lesson point:** if R1 were published just because "all 6 groups were written", the dashboard would display 870 VND and potentially treat it as final revenue. Retaining `v1` until R2 passes ensures readers never see **incomplete R1 as an official version**.

## 7. Java 17: Staging, Publication Gate, and In-RAM Atomic Version Pointer

The following self-contained program simulates **two staging attempts** over the same 12-delivery snapshot:

1. `attempt-1` uses incomplete reference `R1` -> computes **8 PAID / 870 VND**, leaving **1 PENDING**. The gate **blocks publication**, and readers continue seeing `v1`.
2. `attempt-2` uses complete reference `R2` -> computes **9 PAID / 930 VND**, zero pending. The gate checks coverage, audit, per-group counts/sums, and SHA-256 over canonical representation.
3. The publisher uses `AtomicReference.compareAndSet` as an **in-JVM atomic publication pointer model** from `v1` to `v2`.
4. Calling publish again with the same `v2` -> `ALREADY_PUBLISHED`, writing no duplicate data.
5. A writer with `expectedCurrentVersion=v1` attempting to publish `v3` after `v2` became current -> `STALE_EXPECTED_VERSION`.
6. A reader that fetched `v1` before publish keeps `v1`; new readers fetch intact `v2`, never seeing maps mid-computation.

**Honest boundary:** this is an **in-RAM model**, not a database transaction, object-store CAS, or crash-durable publish. When practicing Java 17, the goal is understanding **data contracts and state transitions**. In production, replace `AtomicReference` with a CAS-capable metadata store/transaction and staging maps with durable manifested data parts.

### 7.1. Standalone Program

Save as `StagedPublicationDemo.java`:

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicReference;

public class StagedPublicationDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    static final String SOURCE_SNAPSHOT = "payments-cutoff-A";
    static final String RULE_VERSION = "revenue-v1";

    enum Kind {
        INCLUDED, EXCLUDED, DUPLICATE, REJECTED, PENDING
    }

    record CustomerKey(String tenant, String customer) {}
    record EventKey(String tenant, String eventId) {}
    record Raw(
        String partition, int offset, String tenant,
        String eventId, String customer, String status,
        String amountVnd, String eventTime
    ) {
        String sourceRef() {
            return partition + "#" + offset;
        }
    }
    record Event(
        EventKey key, String customer, String status,
        BigDecimal amount, Instant eventTime
    ) {}
    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayOrder = day.compareTo(other.day);
            if (dayOrder != 0) return dayOrder;
            int tenantOrder = tenant.compareTo(other.tenant);
            return tenantOrder != 0
                ? tenantOrder : segment.compareTo(other.segment);
        }
    }
    record Stats(long count, BigDecimal sum) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }
    record Decision(
        String sourceRef, Kind kind, String reason,
        Event event, GroupKey group
    ) {}

    record ReferenceSnapshot(
        String version, boolean complete,
        Map<CustomerKey, String> segments
    ) {
        ReferenceSnapshot {
            segments = Map.copyOf(segments);
        }
    }
    record Manifest(
        String outputVersion,
        String sourceSnapshot, Map<String, Integer> nextOffsets,
        String referenceVersion, String ruleVersion,
        int received, long included, long excluded,
        long duplicate, long rejected, long pending,
        long contributionCount, BigDecimal amountVnd,
        String outputSha256
    ) {
        Manifest {
            nextOffsets = Map.copyOf(nextOffsets);
        }
    }
    record Stage(
        String outputVersion, String attemptId,
        List<Decision> decisions,
        Map<GroupKey, Stats> groups,
        Manifest manifest
    ) {
        Stage {
            decisions = List.copyOf(decisions);
            groups = Collections.unmodifiableMap(
                new TreeMap<>(groups));
        }
    }
    record Snapshot(
        String version, Map<GroupKey, Stats> groups,
        Manifest manifest
    ) {
        Snapshot {
            groups = Collections.unmodifiableMap(
                new TreeMap<>(groups));
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class PublicationProblem extends RuntimeException {
        PublicationProblem(String code) { super(code); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customer(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String textAmount =
            required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!textAmount.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException exception) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), customer,
            status, new BigDecimal(textAmount), time);
    }

    static GroupKey groupOf(Event event, String segment) {
        return new GroupKey(
            event.eventTime()
                .atZone(BUSINESS_ZONE).toLocalDate(),
            event.key().tenant(), segment);
    }

    // Scope in this example starts at 0 in each partition.
    // Out-of-scope records or missing offsets/gaps fail staging.
    static List<Raw> orderedAndCovered(
            List<Raw> source, Map<String, Integer> expectedNext) {
        List<Raw> ordered = source.stream()
            .sorted(Comparator.comparing(Raw::partition)
                .thenComparingInt(Raw::offset))
            .toList();
        Map<String, Integer> next = new HashMap<>();
        for (Raw raw : ordered) {
            if (!expectedNext.containsKey(raw.partition())) {
                throw new PublicationProblem(
                    "UNEXPECTED_PARTITION");
            }
            int expected = next.getOrDefault(
                raw.partition(), 0);
            if (raw.offset() != expected) {
                throw new PublicationProblem(
                    "SOURCE_GAP_OR_DUPLICATE_POSITION");
            }
            next.put(raw.partition(), expected + 1);
        }
        if (!next.equals(expectedNext)) {
            throw new PublicationProblem(
                "INCOMPLETE_SOURCE_COVERAGE");
        }
        return ordered;
    }

    static long count(List<Decision> decisions, Kind kind) {
        return decisions.stream()
            .filter(d -> d.kind() == kind).count();
    }
    static long totalCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(Stats::count).sum();
    }
    static BigDecimal totalSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    // Canonical SHA-256 for example lineage and output groups.
    // Does not replace source checksums / file checksums in production.
    static String fingerprint(
            String source, Map<String, Integer> nextOffsets,
            String refVersion, String ruleVersion,
            Map<GroupKey, Stats> groups) {
        StringBuilder canonical = new StringBuilder();
        canonical.append(source).append('|')
            .append(refVersion).append('|')
            .append(ruleVersion).append('\n');
        nextOffsets.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e -> canonical.append(e.getKey())
                .append('=').append(e.getValue()).append('\n'));
        groups.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(e -> canonical
                .append(e.getKey().day()).append('|')
                .append(e.getKey().tenant()).append('|')
                .append(e.getKey().segment()).append('|')
                .append(e.getValue().count()).append('|')
                .append(e.getValue().sum().toPlainString())
                .append('\n'));
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256")
                .digest(canonical.toString().getBytes(
                    StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException impossibleOnJava17) {
            throw new IllegalStateException(
                "SHA256_UNAVAILABLE", impossibleOnJava17);
        }
    }

    // Stage from scratch over the same snapshot; does not mutate current pointer.
    static Stage buildStage(
            List<Raw> source, Map<String, Integer> expectedNext,
            ReferenceSnapshot ref, String outputVersion,
            String attemptId) {
        List<Raw> ordered =
            orderedAndCovered(source, expectedNext);
        Map<EventKey, Event> firstByEvent = new HashMap<>();
        List<Decision> decisions = new ArrayList<>();
        Map<GroupKey, Stats> groups = new TreeMap<>();

        for (Raw raw : ordered) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                decisions.add(new Decision(
                    raw.sourceRef(), Kind.REJECTED,
                    problem.getMessage(), null, null));
                continue;
            }

            Event first = firstByEvent.putIfAbsent(
                event.key(), event);
            if (first != null) {
                if (first.equals(event)) {
                    decisions.add(new Decision(
                        raw.sourceRef(), Kind.DUPLICATE,
                        "SAME_EVENT", null, null));
                } else {
                    decisions.add(new Decision(
                        raw.sourceRef(), Kind.REJECTED,
                        "CONFLICTING_EVENT_ID", null, null));
                }
                continue;
            }

            String segment = ref.segments().get(
                new CustomerKey(
                    event.key().tenant(), event.customer()));
            if (segment == null) {
                Kind kind = ref.complete()
                    ? Kind.REJECTED : Kind.PENDING;
                String reason = ref.complete()
                    ? "UNKNOWN_CUSTOMER_COMPLETE_REFERENCE"
                    : "REFERENCE_NOT_READY";
                decisions.add(new Decision(
                    raw.sourceRef(), kind, reason, event, null));
                continue;
            }

            if (event.status().equals("CANCELLED")) {
                decisions.add(new Decision(
                    raw.sourceRef(), Kind.EXCLUDED,
                    "CANCELLED_NOT_IN_REVENUE",
                    event, null));
                continue;
            }

            GroupKey group = groupOf(event, segment);
            groups.merge(group,
                new Stats(1, event.amount()), Stats::plus);
            decisions.add(new Decision(
                raw.sourceRef(), Kind.INCLUDED,
                "PAID_VALID_UNIQUE", event, group));
        }

        Manifest manifest = new Manifest(
            outputVersion, SOURCE_SNAPSHOT, expectedNext, ref.version(),
            RULE_VERSION, ordered.size(),
            count(decisions, Kind.INCLUDED),
            count(decisions, Kind.EXCLUDED),
            count(decisions, Kind.DUPLICATE),
            count(decisions, Kind.REJECTED),
            count(decisions, Kind.PENDING),
            totalCount(groups), totalSum(groups),
            fingerprint(SOURCE_SNAPSHOT, expectedNext,
                ref.version(), RULE_VERSION, groups)
        );
        return new Stage(
            outputVersion, attemptId, decisions,
            groups, manifest);
    }

    // Publication gate reconciles the stage itself; in real systems
    // also verify durable audit, file readability, and independent reconciliation.
    static void verifyReady(
            Stage stage, Map<String, Integer> expectedNext) {
        Manifest m = stage.manifest();
        if (!m.outputVersion().equals(stage.outputVersion())
                || !m.sourceSnapshot().equals(SOURCE_SNAPSHOT)
                || !m.nextOffsets().equals(expectedNext)
                || !m.ruleVersion().equals(RULE_VERSION)) {
            throw new PublicationProblem(
                "SOURCE_OR_RULE_SCOPE_MISMATCH");
        }

        Set<String> uniquePositions = new HashSet<>();
        for (Decision d : stage.decisions()) {
            if (!uniquePositions.add(d.sourceRef())) {
                throw new PublicationProblem(
                    "DUPLICATE_SOURCE_POSITION");
            }
        }
        if (m.received() != stage.decisions().size()
                || m.received() != expectedNext.values().stream()
                    .mapToInt(Integer::intValue).sum()
                || m.received() != m.included() + m.excluded()
                    + m.duplicate() + m.rejected() + m.pending()
                || m.included() !=
                    count(stage.decisions(), Kind.INCLUDED)
                || m.excluded() !=
                    count(stage.decisions(), Kind.EXCLUDED)
                || m.duplicate() !=
                    count(stage.decisions(), Kind.DUPLICATE)
                || m.rejected() !=
                    count(stage.decisions(), Kind.REJECTED)
                || m.pending() !=
                    count(stage.decisions(), Kind.PENDING)) {
            throw new PublicationProblem(
                "DECISION_COUNTER_MISMATCH");
        }

        Map<GroupKey, Stats> rebuilt = new TreeMap<>();
        for (Decision d : stage.decisions()) {
            if (d.kind() == Kind.INCLUDED) {
                if (d.event() == null || d.group() == null) {
                    throw new PublicationProblem(
                        "MISSING_CONTRIBUTION");
                }
                rebuilt.merge(d.group(),
                    new Stats(1, d.event().amount()),
                    Stats::plus);
            }
        }
        if (!rebuilt.equals(stage.groups())
                || totalCount(rebuilt) != m.contributionCount()
                || totalSum(rebuilt).compareTo(m.amountVnd()) != 0) {
            throw new PublicationProblem(
                "GROUP_RECONCILIATION_FAILED");
        }
        String digest = fingerprint(
            m.sourceSnapshot(), m.nextOffsets(),
            m.referenceVersion(), m.ruleVersion(),
            stage.groups());
        if (!digest.equals(m.outputSha256())) {
            throw new PublicationProblem(
                "OUTPUT_CHECKSUM_MISMATCH");
        }
        if (m.pending() != 0) {
            throw new PublicationProblem(
                "PENDING_DECISIONS_" + m.pending());
        }
    }

    static final class PublishedCatalog {
        private final Map<String, Integer> requiredOffsets;
        private final AtomicReference<Snapshot> current;

        PublishedCatalog(
                Snapshot initial,
                Map<String, Integer> requiredOffsets) {
            this.current = new AtomicReference<>(initial);
            this.requiredOffsets = Map.copyOf(requiredOffsets);
        }

        Snapshot readPinned() {
            return current.get();
        }

        String publish(
                Stage stage, String expectedCurrentVersion) {
            verifyReady(stage, requiredOffsets);
            Snapshot old = current.get();

            // Retry after CAS succeeded:
            // version and logical content must match exactly.
            if (old.version().equals(stage.outputVersion())) {
                if (!old.groups().equals(stage.groups())
                        || !old.manifest().equals(stage.manifest())) {
                    throw new PublicationProblem(
                        "VERSION_CONTENT_CONFLICT");
                }
                return "ALREADY_PUBLISHED";
            }
            if (!old.version().equals(expectedCurrentVersion)) {
                throw new PublicationProblem(
                    "STALE_EXPECTED_VERSION");
            }

            Snapshot next = new Snapshot(
                stage.outputVersion(),
                stage.groups(), stage.manifest());
            if (!current.compareAndSet(old, next)) {
                throw new PublicationProblem(
                    "CONCURRENT_PUBLISH");
            }
            return "PUBLISHED";
        }
    }

    static Raw raw(
            String partition, int offset, String tenant,
            String eventId, String customer, String status,
            String amount, String when) {
        return new Raw(
            partition, offset, tenant,
            eventId, customer, status, amount, when);
    }

    static List<Raw> source() {
        return List.of(
            raw("p0", 0, "T1", "E1", "C1", "PAID", "100",
                "2026-11-29T10:01:00+07:00"),
            raw("p0", 1, "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T10:02:00+07:00"),
            raw("p0", 2, "T1", "E3", "C1", "CANCELLED", "900",
                "2026-11-29T10:03:00+07:00"),
            raw("p0", 3, "T1", "E4", "C1", "PAID", "50",
                "2026-11-29T10:04:00+07:00"),
            raw("p0", 4, "T1", "E5", "C2", "PAID", "75",
                "2026-11-28T23:58:00+07:00"),
            raw("p0", 5, "T1", "E6", "C99", "PAID", "60",
                "2026-11-29T10:06:00+07:00"),
            raw("p1", 0, "T2", "E7", "C1", "PAID", "300",
                "2026-11-29T10:07:00+07:00"),
            raw("p1", 1, "T2", "E8", "C1", "PAID", "80",
                "2026-11-29T10:08:00+07:00"),
            raw("p1", 2, "T2", "E9", "C2", "PAID", "40",
                "2026-11-28T23:59:00+07:00"),
            raw("p1", 3, "T2", "E10", "C1", "PAID", "-10",
                "2026-11-29T10:10:00+07:00"),
            // Same logical T1/E2, same Instant despite different offset.
            raw("p1", 4, "T1", "E2", "C2", " paid ", "200",
                "2026-11-29T03:02:00Z"),
            raw("p1", 5, "T2", "E12", "C2", "PAID", "25",
                "2026-11-29T10:12:00+07:00")
        );
    }

    static ReferenceSnapshot referenceR1() {
        return new ReferenceSnapshot("R1", false, Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        ));
    }
    static ReferenceSnapshot referenceR2() {
        return new ReferenceSnapshot("R2", true, Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C99"), "VIP",
            new CustomerKey("T2", "C1"), "TRIAL",
            new CustomerKey("T2", "C2"), "NEW"
        ));
    }

    static void requireGroup(
            Snapshot snapshot, String date, String tenant,
            String segment, long expectedCount, String expectedSum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(date), tenant, segment);
        Stats actual = snapshot.groups().get(key);
        if (actual == null
                || actual.count() != expectedCount
                || actual.sum().compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH_" + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        Map<String, Integer> required =
            Map.of("p0", 6, "p1", 6);

        // Empty v1 is only the simulation bootstrap snapshot.
        PublishedCatalog catalog = new PublishedCatalog(
            new Snapshot("v1", Map.of(), null), required);
        Snapshot readerPinnedV1 = catalog.readPinned();
        System.out.println(
            "BEFORE version=" + readerPinnedV1.version()
            + " groups=" + readerPinnedV1.groups().size());

        Stage first = buildStage(
            input, required, referenceR1(),
            "v2", "attempt-1");
        System.out.printf(
            "STAGE_R1 received=%d included=%d excluded=%d"
            + " duplicate=%d rejected=%d pending=%d sum=%s%n",
            first.manifest().received(), first.manifest().included(),
            first.manifest().excluded(),
            first.manifest().duplicate(),
            first.manifest().rejected(),
            first.manifest().pending(),
            first.manifest().amountVnd().toPlainString());

        try {
            catalog.publish(first, "v1");
            throw new IllegalStateException(
                "PENDING_STAGE_MUST_NOT_PUBLISH");
        } catch (PublicationProblem blocked) {
            if (!blocked.getMessage().equals(
                    "PENDING_DECISIONS_1")) {
                throw blocked;
            }
            System.out.println("PUBLISH_BLOCKED reason="
                + blocked.getMessage() + " current="
                + catalog.readPinned().version());
        }

        Stage ready = buildStage(
            input, required, referenceR2(),
            "v2", "attempt-2");
        System.out.printf(
            "STAGE_R2 received=%d included=%d excluded=%d"
            + " duplicate=%d rejected=%d pending=%d sum=%s%n",
            ready.manifest().received(), ready.manifest().included(),
            ready.manifest().excluded(),
            ready.manifest().duplicate(),
            ready.manifest().rejected(),
            ready.manifest().pending(),
            ready.manifest().amountVnd().toPlainString());

        String published = catalog.publish(ready, "v1");
        Snapshot current = catalog.readPinned();
        if (!published.equals("PUBLISHED")
                || !current.version().equals("v2")
                || current.groups().size() != 6
                || totalCount(current.groups()) != 9
                || totalSum(current.groups()).compareTo(
                    new BigDecimal("930")) != 0) {
            throw new IllegalStateException(
                "PUBLICATION_INVARIANT_FAILED");
        }
        System.out.printf(
            "%s version=%s groups=%d count=%d sum=%s%n",
            published, current.version(), current.groups().size(),
            totalCount(current.groups()),
            totalSum(current.groups()).toPlainString());

        String replay = catalog.publish(ready, "v1");
        if (!replay.equals("ALREADY_PUBLISHED")) {
            throw new IllegalStateException(
                "NON_IDEMPOTENT_PUBLICATION");
        }
        System.out.println("REPLAY=" + replay);

        // Stale writer attempts to publish v3 based on outdated current=v1.
        Manifest v2Manifest = ready.manifest();
        Manifest staleManifest = new Manifest(
            "v3", v2Manifest.sourceSnapshot(),
            v2Manifest.nextOffsets(), v2Manifest.referenceVersion(),
            v2Manifest.ruleVersion(), v2Manifest.received(),
            v2Manifest.included(), v2Manifest.excluded(),
            v2Manifest.duplicate(), v2Manifest.rejected(),
            v2Manifest.pending(), v2Manifest.contributionCount(),
            v2Manifest.amountVnd(), v2Manifest.outputSha256());
        Stage staleCandidate = new Stage(
            "v3", "old-writer", ready.decisions(),
            ready.groups(), staleManifest);
        try {
            catalog.publish(staleCandidate, "v1");
            throw new IllegalStateException(
                "STALE_WRITER_MUST_NOT_PUBLISH");
        } catch (PublicationProblem stale) {
            if (!stale.getMessage().equals(
                    "STALE_EXPECTED_VERSION")) {
                throw stale;
            }
            System.out.println("STALE_WRITER="
                + stale.getMessage());
        }

        requireGroup(current, "2026-11-28", "T1", "NEW", 1, "75");
        requireGroup(current, "2026-11-28", "T2", "NEW", 1, "40");
        requireGroup(current, "2026-11-29", "T1", "NEW", 1, "200");
        requireGroup(current, "2026-11-29", "T1", "VIP", 3, "210");
        requireGroup(current, "2026-11-29", "T2", "NEW", 1, "25");
        requireGroup(current, "2026-11-29", "T2", "TRIAL", 2, "380");

        current.groups().forEach((key, stat) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), key.segment(),
                stat.count(), stat.sum().toPlainString()));
        System.out.printf(
            "PINNED_READER_VERSION=%s CURRENT_VERSION=%s%n",
            readerPinnedV1.version(), current.version());

        boolean checksumValid = current.manifest()
            .outputSha256().equals(fingerprint(
                current.manifest().sourceSnapshot(),
                current.manifest().nextOffsets(),
                current.manifest().referenceVersion(),
                current.manifest().ruleVersion(),
                current.groups()));
        if (!checksumValid
                || !readerPinnedV1.version().equals("v1")
                || catalog.readPinned() != current) {
            throw new IllegalStateException(
                "READER_OR_CHECKSUM_INVARIANT_FAILED");
        }
        System.out.println("MANIFEST_SHA256_VALID=true");
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.2. Compilation and Expected Output

Practice with Java 17:

```text
javac StagedPublicationDemo.java
java StagedPublicationDemo
```

```text
BEFORE version=v1 groups=0
STAGE_R1 received=12 included=8 excluded=1 duplicate=1 rejected=1 pending=1 sum=870
PUBLISH_BLOCKED reason=PENDING_DECISIONS_1 current=v1
STAGE_R2 received=12 included=9 excluded=1 duplicate=1 rejected=1 pending=0 sum=930
PUBLISHED version=v2 groups=6 count=9 sum=930
REPLAY=ALREADY_PUBLISHED
STALE_WRITER=STALE_EXPECTED_VERSION
2026-11-28 | T1 | NEW | count=1 sum=75 VND
2026-11-28 | T2 | NEW | count=1 sum=40 VND
2026-11-29 | T1 | NEW | count=1 sum=200 VND
2026-11-29 | T1 | VIP | count=3 sum=210 VND
2026-11-29 | T2 | NEW | count=1 sum=25 VND
2026-11-29 | T2 | TRIAL | count=2 sum=380 VND
PINNED_READER_VERSION=v1 CURRENT_VERSION=v2
MANIFEST_SHA256_VALID=true
RECONCILIATION=PASS
```

### 7.3. Why Can the Example Compare Accurately?

- `orderedAndCovered` checks offsets `[0,6)` separately in `p0` and `p1`. If `p1#2` is missing, you cannot "accidentally" have 11 rows yet publish under a 6/6 cutoff.
- `normalize` normalizes timestamps to `Instant` and statuses to enum strings; thus the two representations of E2 are recognized as duplicates by **business event key + normalized payload**.
- `buildStage` records a `Decision` for **every delivery** and computes immutable `Stats` via `Map.merge`, avoiding `double` for VND.
- `verifyReady` reconciles **decisions, groups, counts/sums, source scope, rule version, and checksum**. It rejects R1 even though all present groups sum properly.
- `PublishedCatalog.publish` switches the pointer only after the gate; `AtomicReference.compareAndSet` demonstrates **exactly one atomic switch within one JVM**.
- `Stage`, `Snapshot`, and `Manifest` hold immutable collection copies; a reader pinning `v1` is unaffected when `v2` publishes.
- `ALREADY_PUBLISHED` is returned for matching version and logical content; a writer with a stale expected version is rejected.

### 7.4. What the Code Has Not Yet Proven

1. **No durable staging or database:** `HashMap`, `List`, and `AtomicReference` live in RAM. A real crash wipes all demo state; `AtomicReference` does not replace durable CAS.
2. **No cross-system transactions:** source offsets, output, and published pointer reside in one program; production must coordinate transactions/idempotency/checkpoints.
3. **Audit and rejected rows are not durably stored:** the example has one REJECTED record; a production publication gate must verify corresponding quarantine/audit writes committed.
4. **Checksum is output-derived:** the fingerprint detects diffs/tampering in the generated canonical output, **is not an independent source checksum**, and cannot prove all source inputs were right.
5. **References are built in RAM:** R1 and R2 merely illustrate two completeness levels. Production needs effective metadata/snapshots and proof the reference was pinned.
6. **No real thread contention tested:** `compareAndSet` is atomic inside the JVM, yet the demo runs publishers sequentially. Load/concurrency tests and fencing are needed on real metadata stores.
7. **Only one output snapshot type:** does not model multi-table/multi-tenant snapshots, sliding windows, corrections/retractions, or detail writes; those require matching publish contracts.
8. **No downstream read-permission checks:** a staged dataset may pass worker checksums yet be unreadable under reader credentials. Production must verify accessibility, schema, and visibility.

## 8. Choosing a Publish Mechanism by Data Store Type

The concept does not depend on a single vendor. Evaluate the **atomically visible unit** actually supported by your storage engine.

### 8.1. Transactional SQL Database

For an aggregate table updatable in **one transaction**, you can use:

```sql
-- Conceptual pseudocode: tables, isolation, and locking depend on DBMS.
BEGIN;

-- Runs after staging has been verified.
-- Insert an immutable output version.
INSERT INTO revenue_snapshot (
    output_version, business_day, tenant_id,
    segment, event_count, amount_vnd
)
SELECT :new_version, business_day, tenant_id,
       segment, event_count, amount_vnd
FROM revenue_stage
WHERE run_id = :run_id AND attempt_id = :winning_attempt;

-- Flip pointer only if current version matches expected.
UPDATE published_report
SET current_version = :new_version
WHERE report_id = :report_id
  AND current_version = :expected_version;

-- Must check row count = 1; if 0, ROLLBACK.
COMMIT;
```

**Safety conditions** are that the DBMS provides proper transactions/isolation, writes to tables within the same transactional boundary, enforces uniqueness/version constraints, and the application checks **updated row count**. If the pointer updates in one database while data sits in a separate object store, **the SQL transaction does not bring the object store inside that transaction**.

To publish multiple tables atomically, generate the same `output_version` across all of them and flip only the metadata pointer in the transaction. Readers fetch the published version and query all tables with that same `output_version`. Clean up old versions only after ensuring no readers still use them.

### 8.2. Object Storage or Data Lake

A common pattern:

```text
staging/run-17/attempt-3/part-0000.parquet
staging/run-17/attempt-3/part-0001.parquet

snapshots/report-v2/part-0000.parquet
snapshots/report-v2/part-0001.parquet
snapshots/report-v2/manifest.json

metadata/current -> report-v2
```

Publisher:

1. Write all parts under a path **not scanned by official readers**.
2. Verify ETag/checksum/size/schema for every part, ensuring readability.
3. Build a manifest pointing to **the exact list of verified parts**.
4. Ensure the manifest is ready, then switch the metadata pointer using a **conditional update/transaction** if supported by the backend.
5. Readers read the pointer, fetch the manifest, and read only parts listed in the manifest.

**Never assume object stores have atomic directory renames.** Copying many files and then overwriting a `current.txt` without CAS lets two writers overwrite each other. Some table formats/data lake engines already provide snapshot/commit protocols; when using them, follow their transaction protocol rather than inventing a fragile external publish script.

### 8.3. Single File on a Filesystem

When **one file** holds the whole report (no multi-file/multi-table swap needed):

```text
write report.tmp
flush + sync per durability requirements
validate report.tmp
atomic move report.tmp -> report-current.csv
sync directory/metadata when filesystem/OS requires
```

`Files.move(..., ATOMIC_MOVE, ...)` in Java is a **request** for an atomic move. If the filesystem does not support it, the API throws `AtomicMoveNotSupportedException`. Replacing an existing file with `REPLACE_EXISTING` also depends on provider and specific semantics; do not infer "everything swapped atomically". Nor infer durability across power loss solely from `move` returning cleanly. For multiple files, use versioned snapshot directories + manifests/pointers.

### 8.4. Event Streaming and Upsert Outputs

When output is a **continuous stream of updates**:

```text
window G at revision 1: count=2,sum=100
window G at revision 2: count=3,sum=150
window G at revision 3: count=2,sum=130
```

You cannot treat these three messages as three independent additions. The output contract can use:

- **Versioned upsert** by `(windowKey,revision)`, where readers take the latest published revision.
- **Retract/add deltas** with changelog transaction/idempotency logic strong enough for accurate reads.
- **Periodic immutable snapshots** (e.g., every 5 minutes) with a pointer to the latest completed snapshot.
- **Final-only window output** when watermarks, allowed lateness, and closing policies allow.

If watermarks have not settled, results may need to be labeled `PRELIMINARY`. If lateness/corrections occur after `FINAL` has been published, define an **amended version or backfill**; never silently mutate an immutable snapshot without advancing the output version.

## 9. Four Failure Windows Around Publication

A sound publish flow must reason about what happens **right before and right after every milestone**, not just on the happy path.

### 9.1. Crash While Writing Staging

```text
staging attempt-1:
    part-0000 DONE
    part-0001 HALF WRITTEN
    process CRASH
published/current = v1
```

Expected behavior:

- Readers still see `v1`;
- `attempt-1` has no `VALIDATED` manifest and cannot be published;
- Scheduler retries with a new attempt, or resumes per partial checkpoint protocol;
- Failed temp files are cleaned up once no task holds access.

Never pick `part-0000` from a new attempt and `part-0001` from an old attempt without verifying both belong to the **same snapshot/rule/reference scope** and commit plan.

### 9.2. Crash After Full Staging, Before Validation

Staging may be complete yet lack validation evidence. The next run can **re-read staging and validate**, or rebuild from the source. It must never switch `current` simply because all files exist and timestamps look fresh.

If all parts exist yet **one object has a bad checksum**, staging still fails. If the source manifest requires `p1[0,6)` while staging has only `p1[0,5)`, staging also fails even if totals happen to look right in some edge case.

### 9.3. Crash After Validation, Before CAS

```text
staging v2 = VALIDATED
published/current = v1
process CRASH
```

This **does not expose incomplete output to readers**. The next run can retry publishing v2 if the pointer is still `v1` and v2 data remains intact. If another writer already published `v3`, re-read current and **do not overwrite v3 with v2**.

### 9.4. Timeout After Successful CAS

```text
publisher CAS v1 -> v2: SUCCESS at metadata store
response to publisher: LOST
publisher sees TIMEOUT
```

Never conclude "v2 was not published" solely from a client timeout. Re-read the pointer/commit token under the metadata store's consistency semantics:

- If current is already v2 with the **matching manifest/content**, return `ALREADY_PUBLISHED`;
- If current is still v1 and CAS truly did not commit, retry conditionally on version;
- If current is v3, conclude v2 was superseded or contested—never overwrite blindly;
- If status cannot be verified because the metadata service is still unhealthy, hold `UNKNOWN_COMMIT` and investigate instead of firing a wave of non-idempotent updates.

### 9.5. Reader Already Holding an Old Version During Publish

A reader reads `current=v1` right before the publisher switches to v2. Correct behavior is for the reader to **finish on v1** while snapshot v1 is retained and data is immutable; other readers can read v2. Systems do not have to switch all users at the exact same nanosecond, but no reader may stitch **half v1 and half v2** when the contract requires snapshot consistency.

## 10. Retries, Exactly-Once Effects, and Cleaning Up Old Data

### 10.1. "Re-Staging" Does Not Mean "Re-Adding"

Example partial for one group:

```text
sourceSnapshot=payments-cutoff-A
partition=p0
offsets=[0,6)
group=(2026-11-29,T1,VIP)
partial=(count=2,sum=150)
```

If writing the partial times out and retries:

- With staging **upserted by logical partial key**, the new attempt can replace the prior attempt via an appropriate transaction/version.
- With append-only staging, the manifest must pick **one committed attempt**, never summing both.
- If a correction produces a new partial, **assign a new version** or emit retract/add effects per contract.

**A `PUBLISHED` label alone does not create end-to-end exactly-once.** Sources can replay, state can restore from an older checkpoint, and sinks may have applied a delta before crashing. You must guarantee **business effect identity and source–state–sink commits** at the relevant boundaries.

### 10.2. Atomic Visibility and Completeness Can Diverge

A pipeline using flawless transactions can still publish **a snapshot missing E6** if it skips pending checks. Conversely, a pipeline reconciling the full 930 VND can let users read a **hybrid snapshot** while writing multiple tables if it lacks atomic visibility.

Therefore you need **both**:

```text
validatedCompleteness AND atomicPublication
```

If the system requires crash recovery:

```text
validatedCompleteness
  AND durableStaging
  AND versionedIdempotentPublish
  AND coordinatedProgress
```

### 10.3. Garbage Collection Must Not Break Readers

After publishing v2, you may want to delete v1 and old staging. However, readers on v1 may still be scanning v1 files; a v2 retry may also still reference uncleaned staging parts.

GC rules:

- Retain at least the versions required by the retention/rollback SLA;
- Track or estimate **reader leases/snapshot pins** before deleting;
- Delete **unreferenced objects only** after a grace period and when no recovery needs them;
- If v2 fails QA post-publish and needs rollback, v1 must still exist and rollback metadata must carry proper versions/epochs;
- Deleting failed attempts must not wipe required audit/quarantine/manifests;
- Never rely solely on file `mtime` to decide an object is unused.

On object stores with lifecycle policies, align retention with **snapshot history, long-running reads, backfills, and checkpoints**—not just staging-prefix age.

## 11. Batch, Streaming, and Distributed Processing: "Complete" Means Different Things

### 11.1. Finite Batch

Batch has a pinned source snapshot or input file set:

```text
INPUT snapshot S
  -> chunk/partition tasks
  -> partial staging
  -> merge groups
  -> verify coverage + totals
  -> immutable manifest
  -> publish outputVersion V
```

For batch, the gate can wait for **all chunks** to finish. If a chunk fails unrecoverably, the contract must choose `BLOCKED`, `REJECTED` with audit, or a separately labeled `PARTIAL` output—never turn `FAILED_CHUNK` into "done" just to hit a deadline.

For files larger than RAM, chunks can be streamed, externally sorted, spilled, and merged incrementally. Publication does not require holding everything in a Java `List` as in the demo, yet it does require a **complete manifest of all committed parts**.

### 11.2. Continuous Streaming

Streams have no single "end of source" moment. Thus the **publication unit** is usually:

- A snapshot at an offset/checkpoint vector;
- A micro-batch with a well-defined source range;
- An event-time window governed by watermark and allowed lateness;
- A materialized view version at a commit point;
- A specific tenant/group meeting published completeness criteria.

```text
current v10: offsets p0=500,p1=800
candidate v11: offsets p0=620,p1=920

Gate verifies source coverage [500,620), [800,920)
and corresponding state/output lineage.
```

If one partition lags behind the cutoff, never substitute another partition's higher offset. If an event-time window's watermark has not advanced far enough due to an idle or backlogged partition, the **window closing condition** is not met even if a batch processor finished.

When window outputs change due to late events, use versioned upserts/retractions and a correction publication mechanism:

```text
window v1: PRELIMINARY sum=870
window v2: FINAL per watermark sum=930
window v3: CORRECTED after backfill sum=950
```

These numbers illustrate distinct states. Never promise a `FINAL` that never changes if the contract permits late corrections; define **versions and how readers recognize them**.

### 11.3. Distributed Across Multiple Workers

A job has 10 workers, each producing multiple files/partitions. The publisher cannot merely ask "did workers 1..10 exit cleanly?":

- A worker finished computing, yet its partial **has not committed**;
- Two attempts ran for the same partition and one was aborted;
- A worker reports DONE while events remain **PENDING** on dimension data;
- A source partition was skipped during an owner rebalance;
- Checkpoint/source progress is out of sync with the sink;
- The manifest points to a deleted file or lacks read permissions.

You need a **coordinator/catalog** tracking committed task attempts and source coverage—never just `Future.isDone()` or worker exit codes. After a rescale, use `partitionerVersion`, owner epochs/fencing, and source offset vectors to verify outputs belong to the same run.

### 11.4. Optimizing Partial Aggregation While Preserving Correct Finalization

Suppose one million PAID events span 100 partitions, each emitting partial `(GroupKey,count,sum)`:

```text
partition p0 -> (T1/VIP,count=200,sum=10000)
partition p1 -> (T1/VIP,count=150,sum=8000)
...
final merge -> (T1/VIP,count=350,sum=18000) for these two partials
```

Associativity of `count/sum` permits order-independent merging if **each logical partial appears exactly once**. You still need proof that **all 100 partitions** and all in-scope source offsets arrived, rather than summing whichever partials showed up first.

For `average`, track `(sum,count)`; for distinct counts, never sum local distinct counts; for stateful corrections retracting old values, keep enough identity to emit deltas or rebuild snapshots. Reducing shuffle **does not eliminate the publication gate**.

## 12. Backpressure, Retries, and Holding Blocked Stages

A stage blocked on missing reference data **must not become an excuse to buffer unbounded futures, buffers, and millions of records in heap**. When source arrival outpaces valid snapshot production, manage the backlog:

```text
sourceOfferedRate = 12,000 events/s
validatedPublishRateEquivalent = 8,000 events/s

backlogGrowth ≈ 4,000 events/s
after 60 seconds ≈ 240,000 unpublished events
```

This is **end-to-end unpublished work**, not necessarily sitting inside a single queue. With a broker/durable log, backlog can stay at the source; with staging storage, provision disk capacity and retention windows. Simply bumping `-Xmx`, thread counts, or staged file counts **does not increase sink capacity**.

### 12.1. Separating Retry Paths

| Retry Path | Example | Policy |
| --- | --- | --- |
| **Compute/staging retry** | Worker crashes building part 3 | New attempt, same source snapshot/rules, pick only one committed partial |
| **Data-dependency retry** | Dimension C99 not yet arrived | PENDING, wait for appropriate reference snapshot/version |
| **Validation retry** | Storage read hiccup on one part | Backoff on infra error; real checksum fail rebuilds part |
| **Publish CAS retry** | Metadata timeout after v2 committed | Read current, verify matching manifest, return ALREADY_PUBLISHED |
| **Version contention** | v3 published while stale writer tries v2 | Do not blindly overwrite; re-read and reconcile |
| **Downstream notification retry** | Sending "v2 published" email fails | Outbox/idempotency; do not republish dataset |

A stage missing offsets because the source has not reached the cutoff is `WAITING_FOR_SOURCE`, not `checksum invalid`. A stage with negative amounts durably quarantined may still publish under an explicit `REJECTED` policy; a stage with `PENDING` may block or emit `PRELIMINARY` per contract. **Never apply a single "retry every Exception" rule** across all three situations.

### 12.2. Throttling the Source When Staging Capacity Runs Out

Quotas to monitor:

- `maxStagedVersions`, `maxStagedBytes`;
- `maxConcurrentRuns`, `maxAttemptsPerPartition`;
- `maxUncommittedPartialBytes`, `maxPendingReferences`;
- `maxInFlightWriteRequests` and `maxQueuedTaskBytes`;
- `oldestUnpublishedAge` and `sourceRetentionRemaining`;
- `publishCASConflictRate`, `pendingWindowCount`.

When quotas are exceeded, reduce polling/admission, hold events in the broker/durable inbox, or reject with retry per contract. **Never return a "published" ACK for data sitting only in staging**, and never advance source progress as served while mandatory effects are missing.

### 12.3. A Stage Can Be Aborted Without Losing Original Data

If a run hits a severe rule error:

```text
STAGED run-A -> VALIDATION_FAILED
run-A -> ABORTED (not published)
current remains v1
fix ruleVersion -> run-B from same source snapshot
run-B -> VALIDATED -> PUBLISHED v2
```

This requires that **the source remains replayable and the source scope is pinned**, or raw/staging snapshots are durably retained. Never purge source data before a valid version publishes if business rules demand recomputation.

## 13. Observing Progress and Separating "Computed" from "Published" Metrics

Never call `processed_records_total` "total transactions served" before the snapshot publishes.

| Metric | Meaning | When to Alert? |
| --- | --- | --- |
| `staging_runs_by_status` | Runs in STAGED/VALIDATED/BLOCKED/ABORTED | BLOCKED rising or uncleaned |
| `staged_bytes/part_count` | Staging resource usage | Approaching quota/disk |
| `stage_oldest_age` | Oldest unresolved stage | Pending longer than SLA |
| `source_coverage_missing_offsets` | Missing source positions within cutoff | Must not publish FINAL |
| `source_partition_completion_ratio` | Percentage of partitions finalized in scope | Multiple partitions missing |
| `pending_reference_count` | Records waiting on join/reference | Potential missing revenue |
| `rejected_durable_count` | Error records durably quarantined | Audit failure invalidates gate |
| `group_count_sum_diff` | Discrepancies per GroupKey | Partial multiplication, join fanout, or rounding bug |
| `manifest_checksum_failures` | Staging disagrees with manifest | Corruption or non-canonical format |
| `validated_to_published_lag` | Passed QA but CAS not yet finished | Metadata service slow/contended |
| `publish_attempts/conflicts` | Retries and stale CAS | Multiple concurrent writers |
| `published_version` | Current version visible to readers | Stagnant despite advancing source |
| `published_source_cutoff` | Offset vector of the official snapshot | Publication lag relative to source |
| `reader_snapshot_age` | How long readers hold older versions | Overly aggressive GC or stale UI |
| `orphan_staging_bytes` | Parts unreferenced by any attempt/manifest | Safe garbage collection |
| `rollback_count` | How often we reverted to an older version | Investigate contract/QA |

### 13.1. Distinguishing Three Latencies

```text
eventTime  -> source ingestion
source ingestion -> validated stage
validated stage -> published pointer
published pointer -> reader observed
```

A pipeline can compute very quickly yet stall for hours waiting on a slow reference feed. Conversely, v2 may already be published while client caches still show v1. Measure **end-to-end freshness** and pinpoint bottlenecks rather than staring only at `CPU%` or parse speed.

### 13.2. Dashboards Should Clearly Display Version and Completeness

For critical reporting tables, APIs or UIs can surface:

```text
reportVersion = revenue-v2
sourceCutoff = {p0:6,p1:6}
referenceSnapshot = R2
ruleVersion = revenue-v1
publishedAt = catalog-confirmed timestamp
completeness = FINAL_AT_CUTOFF
amountVnd = 930
pending = 0
```

**FINAL_AT_CUTOFF does not mean "every transaction in history has arrived"**. It means results are complete for the **published source scope, rules, reference snapshot, and lateness/correction policy**. Backfills past the cutoff require emitting a new version or a lineage-tracked correction.

## 14. Fault Injection Matrix to Verify Publication

| Scenario | Expected Outcome | What to Verify |
| --- | --- | --- |
| Stage wrote only 2/3 parts | Do not publish | Readers still see v1 |
| Part checksum mismatch | Validation failed | Corrupted part excluded from manifest |
| Missing `p1#2` while max offset is still 5 | Coverage failed | Source scope not marked complete |
| One event PENDING reference | Gate blocked | FINAL not published |
| Quarantine for error record uncommitted | Gate blocked/pending | REJECTED decision not finalized |
| Two duplicate deliveries of logical event | Single contribution | Scope-level dedup, unique effect key |
| Unintended one-to-many dimension join | Cardinality violation | Revenue not multiplied |
| Group count right yet sum wrong | Validation failed | Compare both count and sum per GroupKey |
| Global sum matches yet two groups offset each other | Validation failed | Compare GroupKey union, count/sum |
| Crash mid-staging write | v1 continues serving | New stage has no validated manifest |
| Crash after validate before CAS | Can retry CAS v2 | No partial output exposed |
| Timeout after CAS success | Retry returns ALREADY_PUBLISHED | Same manifest, no bogus v3 |
| Two publishers both based on v1 | Only one CAS wins | Losing writer sees conflict/stale |
| Same outputVersion, different checksum | VERSION_CONTENT_CONFLICT | Immutable snapshot not overwritten |
| Reader pins v1 right before v2 publish | Reader finishes all of v1 | No v1 objects deleted mid-read |
| Staging sink out of disk space | Controlled backpressure/retry | No source loss, no OOM |
| New version published without read ACLs | Gate fails or rolls back per policy | Readers can read all parts |
| Worker rescales during staging | Winning attempts chosen by epoch | Fenced partials not merged |
| Late event arrives after window publish | Correction/upsert version | Event time and window membership right |
| GC cleans staging/v1 | Does not delete reader-pinned versions | Snapshot retention/leases intact |
| RuleVersion changed and rebuilt on same source | New output/manifest version | Clear lineage, no silent overwrite |

## 15. Common Pitfalls

| Pitfall | Risk | Fix |
| --- | --- | --- |
| Overwriting current file/table in place | Readers observe half-written data | Staging + immutable output version + atomic pointer |
| Treating stage DONE as published | Dashboards see partials | Separate STAGED/VALIDATED/PUBLISHED states |
| Checking file count without checking offsets | A source partition may have gaps | Partition-level source coverage manifest |
| Checking global sum only | Two offsetting group errors | Compare GroupKey union, per-group counts/sums |
| Publishing FINAL despite pending references | Missing valid events | Block or publish contract-labeled PRELIMINARY |
| Treating REJECTED as done even if audit fails | Lost audit trail for errors | Durable quarantine before gate |
| Ignoring reference versions | Same event grouped differently | Pin reference snapshot/version |
| Merging partials from two attempts | Double counting | Logical partial ID + winning commit |
| Using ETag/checksum as business proof | Hash of wrong data is still valid | Combine coverage, metrics, and checksums |
| Renaming multiple files and calling the set atomic | Readers may see mixed old/new files | Manifest + protocol-enforced pointer |
| Treating JVM CAS as durable CAS | Crash loses RAM pointer | Metadata store transaction/conditional write |
| CAS without expected version check | Stale writer overwrites newer version | Compare-version / fencing |
| Creating a new version immediately on publish timeout | Conflicting publish history | Re-read current and manifest identity |
| Readers resolving `current` per subquery | UI mixes multiple snapshots | Pin snapshot token upfront |
| Deleting v1 immediately after v2 publishes | Active v1 readers crash | Retention/snapshot leases |
| Using processing time instead of event time on replay | Events land in wrong windows | Preserve event time and allowed lateness |
| Adding threads when publish sink is slow | Backlog/staging grows faster | Backpressure and bottleneck measurement |
| Omitting PRELIMINARY/FINAL/CORRECTED labels | Users assume snapshot is permanent | Versioned status/correction metadata |

## 16. Practice Exercises

**Exercise 1 — Why stage?** Current revenue snapshot `v1` has T1/VIP=300, T1/NEW=400, T2/TRIAL=200. Expected `v2` is 500, 250, and 450. Right after the writer updates T1/VIP, a reader queries. What total might the reader see, and why does that total belong to no complete snapshot? Propose an appropriate fix.

**Exercise 2 — Durability vs. publication.** A file `staging/report-v2.parquet` is durably written with a valid SHA-256. Can you immediately switch `current` to v2? What other evidence is needed if the report aggregates two partitions?

**Exercise 3 — Source coverage.** The manifest requires p0 offsets `[0,6)` and p1 `[0,6)`. Staging received all of p0, but p1 has offsets 0, 1, 3, 4, 5 (missing 2). `maxOffset` is still 5. Can it publish? State how to detect the gap.

**Exercise 4 — Reconciling pending records.** Based on the Java demo, how many INCLUDED, EXCLUDED, DUPLICATE, REJECTED, PENDING records and what total does R1 have? Why is the stage blocked even though all six groups are present?

**Exercise 5 — Reference arrival.** Once customer T1/C99=VIP arrives in R2, which group changes, and how do its count and sum change? How much does the report total increase? Why must the source snapshot remain identical when comparing R1 and R2?

**Exercise 6 — Atomic pointer commit.** Publishers A and B both read `current=v1`; A proposes `v2`, B proposes `v3`. If A's CAS succeeds, what status must B receive when passing `expected=v1`? Why must B not overwrite blindly?

**Exercise 7 — Timeout after publish.** Publisher succeeded in CAS v1 -> v2 yet lost the response. On retry, current is v2 and the v2 manifest matches the candidate. What is the right outcome? What if the name is v2 yet the checksum differs?

**Exercise 8 — Reader snapshot pinning.** Reader A fetches pointer v1 before publish; reader B fetches v2 after publish. Must A be forced to switch to v2 immediately? What conditions let A safely finish reading all of v1?

**Exercise 9 — Partial retry.** Partition p0 builds partial group G `(count=3,sum=200)` in attempt-1; the request times out, and attempt-2 builds the same partial. If both are merged, how wrong are count/sum? What keys and commit status are required?

**Exercise 10 — SQL publication.** A new snapshot table is inserted in a transaction, then `UPDATE published_report ... WHERE current_version=:expected` affects 0 rows. What should the transaction do? What must be verified before retrying?

**Exercise 11 — Object store.** A report consists of 100 Parquet files. Why is renaming 100 files sequentially insufficient to give readers an atomic snapshot? Describe using immutable parts, manifests, and conditional pointer updates.

**Exercise 12 — Single file.** Java `Files.move(source,target,ATOMIC_MOVE)` throws `AtomicMoveNotSupportedException`. Can you quietly copy-then-delete and claim "atomic publish"? Besides atomic visibility, what else prevents data loss after crashes?

**Exercise 13 — Overlapping windows.** An event at 10:07 belongs to 10-minute sliding windows sliding every 5 minutes. It arrives after one window already emitted preliminary results. Which windows does the event belong to by event time? How do you publish corrections without misadding to other windows?

**Exercise 14 — Crash injection.** Choose at least five crash points around staging/validation/CAS/readers. For each point, describe which version readers must see and how to safely retry/recover.

**Exercise 15 — Quarantine.** An event with `amount=-10` is marked REJECTED by the parser, but writing to audit/quarantine returns 503. May the event be considered done and the FINAL snapshot published? What must be retained and retried?

**Exercise 16 — Backpressure.** Source emits 12,000 events/s while the system can produce/publish equivalent results at only 8,000 events/s. Roughly how much does the backlog grow after 60 seconds? Must it sit in a RAM queue? Propose three resource bounds.

**Exercise 17 — Garbage collection.** After publishing v2, a dashboard still pins v1 for 30 minutes. If all v1 files are deleted immediately, what errors can happen? How do you design retention/leases?

**Exercise 18 — Changing rule sets.** On the same source snapshot, ruleVersion v1 computes revenue on PAID, while ruleVersion v2 changes the fee formula. Should you reuse already-published outputVersion v2 and overwrite its manifest? How should version/lineage be structured?

**Exercise 19 — Distinguishing COMPLETE and FINAL.** A streaming job finishes all pinned offsets, yet the watermark has not reached the closing point for window 10:00–10:10 while event-time late data may still arrive. Can you say "computation up to the offsets is complete"? Should the window be called FINAL yet? Why?

**Exercise 20 — Full reconciliation.** Once ref R2 is complete, total across groups equals 930 VND, yet an experimental pipeline has two groups off by +100/-100 relative to baseline. Why does checking the 930 sum falsely PASS? Write the per-group invariant and the metadata required alongside the cutoff.

### 16.1. Self-Check Hints

1. Readers can see `500+400+200=1,100` VND, matching neither v1=900 nor v2=1,200; use immutable snapshots and publish pointers after validation.
2. **Not sufficient**: must also verify p0/p1 source coverage, zero pending, rules/reference, count/sum, uniqueness, checksums of all parts, and readability.
3. **No**; verify exact offset sets or contiguous nextOffsets per partition, not merely `maxOffset`.
4. R1 has `8 INCLUDED, 1 EXCLUDED, 1 DUPLICATE, 1 REJECTED, 1 PENDING`, total **870 VND**; missing C99 leaves it incomplete.
5. Group `2026-11-29/T1/VIP` goes from `count=2,sum=150` to `count=3,sum=210`, up **60 VND**; keeping the source snapshot constant isolates the reference's effect.
6. B must get `STALE_EXPECTED_VERSION` or equivalent conflict, then re-read current. Blind overwrite can revert or discard previously published output.
7. `ALREADY_PUBLISHED` if version and content match; if checksum/content differs, `VERSION_CONTENT_CONFLICT` without overwriting.
8. A can finish all of v1; keep v1 files immutable, reader snapshot pins/leases, and consistent metadata until A finishes.
9. Merging both gives `count=6,sum=400` instead of `3,200`; include only one committed attempt per logical partial ID in the manifest.
10. **ROLLBACK** or abort the transaction per protocol; re-read current, determine stale/timeout/ownership before retrying.
11. File-by-file renames expose intermediate states; use 100 verified immutable parts, one complete manifest, and CAS only the pointer.
12. **Cannot** claim atomicity; must fail or use another mechanism, and verify flush/fsync/transaction durability per filesystem/provider.
13. Windows `[10:00,10:10)` and `[10:05,10:15)`; use event-time membership and versioned corrections/upserts/retractions.
14. Readers see only the last published snapshot; before CAS is v1, after CAS succeeds is v2; post-CAS timeouts re-query current/manifest; readers pinning v1 must be protected.
15. **No**; the decision is not durably saved—retry quarantine or keep raw/source uncommitted; never mistake storage failures for data errors.
16. Backlog grows by roughly **240,000 events**; it can live in a broker/durable inbox rather than RAM; bound bytes, in-flight runs, attempts, and staging retention.
17. Reader A can hit file-not-found/missing parts; retain versions per leases/grace periods, rollback SLAs, and GC only unreferenced data.
18. Never mutate immutable published v2; mint a new computation/output version bound to `ruleVersion` and scope, published via reconciled CAS.
19. You can say the source offset snapshot is complete, **not that the window is FINAL** if watermark/lateness has not passed; those are two separate criteria.
20. Compare **GroupKey union**, `count`, and `BigDecimal sum` per group; pin source snapshot/offset vector, reference snapshot, schema/rules, timezone/window config, and output version.

## 17. Pre-Launch Checklist for Publication Pipelines

| Question | Pre-Production Requirement |
| --- | --- |
| **Output unit** | Clear snapshot/day/tenant/window and what must be consistent together |
| **Source scope** | Source snapshot/offset vector, coverage rules, and zero gaps |
| **Business identity** | Dedup/revisions/corrections by stable key |
| **Processing rules** | Schema, timezone, grouping, rounding, and ruleVersion pinned |
| **Reference** | Join snapshot/version pinned; never treat 503 as unknown key |
| **Error handling** | REJECTED has durable audit; PENDING is never silently dropped |
| **Staging** | Never scanned by official readers; attempt/version isolated, size bounded |
| **Partial tasks** | Only one committed attempt per logical partial |
| **Validation** | Per-group count/sum, scope coverage, checksums, and readability |
| **Publication** | CAS/transaction/fencing in a capable metadata store |
| **Idempotency** | Retrying publish with same version/content creates no phantom version |
| **Readers** | Pin one snapshot/version across all queries needing consistency |
| **Recovery** | Defined handling for crashes pre/post-CAS and ambiguous commit timeouts |
| **Streaming/windows** | Watermarks, lateness, preliminary/final/corrected explicitly defined |
| **Backpressure** | Bounds on staging bytes, in-flight items, attempts, pending age |
| **Retention/GC** | Never delete versions needed by readers, rollbacks, or backfills |
| **Monitoring** | Published version, source cutoff, unpublished lag, validation errors |
| **Testing** | Failure injection, concurrent publishers, replays, golden dataset rebuilds |

### Key Takeaways

- **Staging is where results are built and checked; publication is the boundary making results readable as the official version.** Never let dashboards read parts mid-write.
- **Completeness verification requires both coverage and correctness:** complete partitions/offsets, zero skipped PENDING, consistent rules/references, durable error audits, accurate per-group counts/sums, matching manifests/checksums. File counts or a single grand total alone are not enough.
- **Atomic publication via versioned pointers/conditional transactions** ensures readers see either the old or the new snapshot, never a hybrid. Single-JVM CAS is only an illustration; production needs a durable metadata store and matching protocol.
- **Retries, timeouts, and concurrent writers** require stable identities, winning attempts, CAS/fencing, and idempotency. A `VALIDATED` stage can safely retry publishing; stale writers must never overwrite newer versions.
- Across **batch, streaming, and distributed systems**, completeness depends on source cutoffs, state, event-time windows, and correction policies. Readers must pin versions; old staging and snapshots are cleaned up **only after they are safely unreferenced**.
- **The closing question is not "how many rows were written?" but "which version has been proven complete, accurate, durable, and is actively serving readers?"** Good pipelines always distinguish `STAGED`, `VALIDATED`, `PUBLISHED`, `PRELIMINARY`, and `CORRECTED`.
