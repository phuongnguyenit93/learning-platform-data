# Preserving Raw Values and Change Trails for Reconciliation

Data normalization typically makes inputs easier to consume: stripping extra spaces, standardizing statuses, parsing currency strings into numbers, converting timestamps to a canonical point, and enriching from lookup tables. Yet after several transformation steps, when a revenue report disagrees with expectations, the hardest question is: **which raw records produced this figure, which rules were applied, and where did the data change?**

For example, a source sends `" paid "` and the system stores `PAID`; the source sends `2026-11-29T00:05:00+07:00` and the system stores `2026-11-28T17:05:00Z`. Both normalizations may be correct, yet if only the processed values remain, it is hard to see what the source actually sent, which rule ran, or why a record was quarantined. **Preserving raw data and change trails** enables traceability, reconciliation, recomputation after rule fixes, and explainable reporting.

Within the **Data Normalization** chapter of **DATA_PROCESSING**, this lesson connects normalization with **filtering, transformation, grouping, joining, and aggregation** using Java Collections and the Stream API. The same lineage principles apply to **batch, streaming, and distributed** execution when recovering state, handling time windows, managing backpressure, replaying failed data, and verifying results.

## 1. Distinguishing Raw Data, Normalized Data, and Processing Lineage

An easily reconcilable design usually distinguishes three data layers:

| Layer | What is stored? | Primary purpose | Example |
| --- | --- | --- | --- |
| **Raw data (raw)** | Data exactly as received, with source and source position/version | Reconcile against input, investigate errors, reprocess | Row `E-1, paid ,100000,2026-11-29T00:05:00+07:00` |
| **Normalized data (normalized/curated)** | Fields parsed, validated, and unified in type and meaning per rules | Stable filtering, joining, grouping, aggregation | `eventId=E-1`, `status=PAID`, `amount=100000`, `eventTime=2026-11-28T17:05:00Z` |
| **Processing trail (audit/lineage)** | Which raw records produced which outputs, rule versions, accept/reject decisions, changes, and errors | Explain outputs, trace backward, verify each step | `sourceRef`, `ruleVersion`, `rawHash`, `decision=ACCEPTED`, changed-fields list |

These three layers are **not three identical copies**. Raw data preserves input evidence; normalized data powers computation; the audit trail links them together with explainable identifiers and decisions.

```mermaid
flowchart LR
    A["Source: file, API, CDC, event"] --> B["Store raw + sourceRef"]
    B --> C["Parse and validate schema"]
    C -->|"Pass"| D["Normalize and transform"]
    C -->|"Fail"| X["Quarantine + reasonCode"]
    D --> E["Deduplicate, filter, join, group, sum"]
    E --> F["Outputs with key + metricVersion"]
    C -.-> G["Decision trail"]
    D -.-> G
    E -.-> G
    F -.-> G
    G -.-> B
```

In small programs, these three layers may simply be data structures in one process. When durability and post-incident reconciliation are needed, raw records, normalized records, and lineage must be persisted to appropriate storage with commit guarantees and clear retention policies.

## 2. Why Must You Not Store Only Normalized Data?

Consider partner orders. An initial normalization step applies `status.trim().toUpperCase()`, then selects `PAID` for revenue. A week later, the partner reports they mistakenly sent `PAID_BACK`, which the system treated as an invalid status. If only final outputs were kept, you cannot easily determine **how many records were dropped**, from which source, or how to re-read them properly.

Keeping raw data enables:

1. **Source reconciliation:** compare row counts, checksums, identifiers, and actual received values, including malformed records.
2. **Explaining decisions:** answer why `E-102` was kept, `E-103` was quarantined, or `E-104` was excluded from revenue.
3. **Controlled reprocessing (replay):** re-run the raw dataset under updated rules and diff outputs before and after.
4. **Post-release bug recovery:** repair data corrupted by bad normalization—such as stripped leading zeros on IDs, wrong timezone shifts, or improper monetary rounding.
5. **Proving completeness:** confirm no records vanished between ingestion, filters, joins, sums, and output sinks.

However, keeping raw data **does not mean retaining everything indefinitely**. Contracts must balance reconciliation windows against privacy, storage cost, deletion requests, and access controls. Raw records may contain unmasked or unnormalized sensitive fields and therefore require stricter protection than reporting tables.

### 2.1. "Intact" Must Be Defined Precisely

Keeping an object re-serialized into fresh JSON is **not necessarily equivalent** to keeping the original payload: field ordering, whitespace, number formatting, encoding, or unrecognized fields may have changed.

- When byte-for-byte reconciliation is required, store the **received byte sequence**, format/encoding, checksum, and source metadata. Converting bytes into a `String` may already have erased encoding differences if decoding failed.
- When the contract only requires semantic record reconciliation, you may store a controlled canonical representation while documenting that exact original bytes are not retained.
- If files can be overwritten, `fileName + lineNumber` **is not a durable address**. Attach file version, object version, or snapshot content hash alongside line/byte offset.
- For message brokers, `(topic, partition, offset)` identifies **position in the log**, whereas `eventId` identifies the business event per source contract. These two keys serve different tracing purposes.

When sources provide digital signatures or checksums, document **the algorithm, exact byte range hashed/signed, and trusted verification anchor**. A matching hash checks integrity, yet **a self-computed hash stored in the same place does not by itself prove the sender is authentic or that data was not intentionally altered**.

## 3. Which Metadata Should Accompany Raw Data?

A solid audit trail starts at ingestion, before knowing whether a record is valid.

| Metadata | Example | Purpose |
| --- | --- | --- |
| `sourceSystem` | `payment-partner-A` | Identifies the emitting system |
| `sourceRef` | `file-version=42, line=17` or `(topic, partition, offset)` | Locates the exact received input position |
| `ingestedAt` | `2026-11-29T03:15:00Z` | Records arrival time, separate from transaction time |
| `rawHash` | SHA-256 over raw payload | Verifies raw content still matches |
| `schemaVersion` | `payment-event.v2` | Determines parsing and field interpretation |
| `eventId`/`businessKey` | `E-101`/`(tenant, orderId)` | Detects redeliveries and links to business entities |
| `runId`/`attempt` | `batch-20261129-01`/`2` | Distinguishes a run from a retry attempt |
| `ruleVersion` | `normalize-v3` | Identifies the transformation rule set applied |
| `referenceSnapshot` | `customers@2026-11-28` | Reproduces joins against the same reference version |
| `decision`/`reasonCode` | `REJECTED / INVALID_AMOUNT` | Explains where the record went and why |
| `outputKey`/`metricVersion` | `(day, segment)`/`v5` | Links to outputs or metric definitions |

Not every system needs all fields. Select fields **sufficient to reconstruct decisions** within business scope. `runId` identifies a run while `eventId` is the logical identity; **never use `runId` as the deduplication key**, because the same event can be reprocessed across runs.

### 3.1. Record-Level and Field-Level Change Trails

**Record-level lineage** answers "which raw records produced this output record?". **Field-level lineage** answers "which source field produced this field, and by which rule?". For example:

| Raw value | Canonical value | Rule | What to store? |
| --- | --- | --- | --- |
| `" paid "` | `PAID` | `trim`, `toUpperCase(Locale.ROOT)` | `field=status`, before/after or rule code |
| `" 100000 "` | `BigDecimal("100000")` | Strip spaces, parse integer VND | Source field, unit, and rule version |
| `2026-11-29T00:05:00+07:00` | `2026-11-28T17:05:00Z` | `OffsetDateTime -> Instant` | Keep original event time and zone/offset |
| `customerId=C1` | `segment=VIP` | Join segment snapshot | Join key and reference table version |

Avoid unconditionally duplicating **every raw value** into audit logs: it inflates storage and spreads sensitive data. A common pattern records `sourceRef`, identifiers, rule codes, and before/after values **only for fields needing explanation**, keeping full raw payloads in an access-controlled store. For sensitive data, logs can record only field name, change type, and reference ID.

### 3.2. Processing Logs Should Append, Not Silently Rewrite History

If an earlier run recorded `REJECTED` and a newer run accepts the same record after a rule fix, preserve **both decisions by version/run**. Updating current record status is necessary, yet you should not erase "why it was once rejected." Use an append-only audit log or appropriate versioning depending on audit requirements and retention policies.

## 4. What Must a Normalization Contract Preserve?

Cleaning operations may change representation, yet must never arbitrarily change **semantics**.

| Processing step | What to preserve or verify | Risk without lineage |
| --- | --- | --- |
| **Schema parsing** | Identify source and record position; report missing fields | Lose bad records without knowing source |
| **String normalization** | Preserve ID case if case-sensitive; normalize enums only per contract | Accidentally merge two distinct customers or orders |
| **Numeric normalization** | Currency unit and precision; never round invalid amounts silently | Revenue totals fail to reconcile with source |
| **Time normalization** | Preserve exact `Instant`; separate event/ingestion/processing time | Transactions shift to wrong reporting days |
| **Filtering** | Count valid-but-out-of-scope records separately from invalid records | Cannot explain count discrepancies |
| **Deduplication** | Same logical event contributes once; detect same-ID conflicts | Retries inflate revenue |
| **Joining** | Exact keys, join multiplicity, and reference version | Duplicate dimension rows multiply transactions |
| **Grouping, aggregation** | Every contribution maps to a defined group; group sums match eligible inputs | Cannot trace which transaction skewed a group |
| **Writing output** | Stable group keys and versions; retries add no extra values | Re-runs create duplicate metric rows |

For a single ingestion batch, you can define **mutually exclusive outcomes**: `ACCEPTED_UNIQUE`, `DUPLICATE_DELIVERY`, and `REJECTED`. Within a single source/offset/run scope:

```text
receivedCount = acceptedUniqueCount + duplicateDeliveryCount + rejectedCount
acceptedUniqueCount = includedByRuleCount + excludedByRuleCount
sum(groupTotals) = sum(amount of valid, unique, eligible events)
```

This is an **illustrative contract**, not a universal formula for every pipeline. If `PENDING_REFERENCE`, `RETRYING`, or open windows exist, include those branches in reconciliation. With overlapping sliding windows, one event can contribute to multiple windows; the sum across windows differs from the unique-event sum and must be verified against the exact window specification.

## 5. Java 17 Example: Keeping Raw Data, Recording Audits, and Reconciling Outputs

Consider a minimal CSV source with four fields: `eventId,status,amountVnd,eventTime`. Task: normalize status, VND amount, and timestamp, deduplicate by `eventId` from **a single source**, count only `PAID`, and sum revenue by Vietnam day. Every received row gets an audit entry even when parsing fails.

Example rules:

- Raw input strings are preserved in `RawRow`. `sourceRef` is `source#lineNumber`, simulating a versioned file.
- IDs are normalized with `trim` per sample contract and remain case-sensitive. `status` is trimmed and uppercased.
- `amountVnd` must be a non-negative integer stored as `BigDecimal`. `eventTime` must include an offset and convert to `Instant`.
- Same `eventId` with identical normalized fields: duplicate delivery. Same `eventId` with differing normalized fields: quarantine **conflicting delivery**, keeping the earlier accepted event per sample policy.
- `CANCELLED` is valid yet excluded from revenue. Schema errors, negative amounts, or offset-less timestamps enter `REJECTED`.
- Audit stores decision code, reason, changed fields list, and **SHA-256 of the received raw string**. Use hashes for integrity checks; never treat hashing as anonymization.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class NormalizationTraceDemo {
    record RawRow(String source, int lineNumber, String payload) {
        String sourceRef() { return source + "#" + lineNumber; }
    }

    record Change(String field, String before, String after, String rule) {}

    record Event(String id, String status, BigDecimal amountVnd,
                 Instant eventTime) {}

    record Candidate(Event event, List<Change> changes) {}

    record Audit(String sourceRef, String rawSha256, String ruleVersion,
                 String eventId, String decision, String reason,
                 List<Change> changes) {}

    static final String RULE_VERSION = "normalize-v1";
    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String rawHash(String payload) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(payload.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return value.trim();
    }

    static void addChange(List<Change> changes, String field,
                          String before, String after, String rule) {
        if (!Objects.equals(before, after)) {
            changes.add(new Change(field, before, after, rule));
        }
    }

    static Candidate normalize(RawRow raw) {
        // Simple CSV only, without quoted commas.
        String[] fields = raw.payload().split(",", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("COLUMN_COUNT");
        }
        List<Change> changes = new ArrayList<>();

        String id = required(fields[0]);
        addChange(changes, "eventId", fields[0], id, "TRIM_ID");

        String status = required(fields[1]).toUpperCase(Locale.ROOT);
        addChange(changes, "status", fields[1], status, "NORMALIZE_STATUS");
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("UNKNOWN_STATUS");
        }

        String amountText = required(fields[2]);
        if (!amountText.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);
        addChange(changes, "amountVnd", fields[2],
                  amount.toPlainString(), "PARSE_INTEGER_VND");

        String timeText = required(fields[3]);
        Instant when = OffsetDateTime.parse(timeText).toInstant();
        addChange(changes, "eventTime", fields[3],
                  when.toString(), "TO_INSTANT_UTC");

        return new Candidate(
            new Event(id, status, amount, when), List.copyOf(changes));
    }

    public static void main(String[] args) {
        List<RawRow> rawStore = List.of(
            new RawRow("orders.csv@v1", 1,
                " E-1 , paid , 100000 ,2026-11-28T17:05:00Z"),
            new RawRow("orders.csv@v1", 2,
                "E-2,CANCELLED,40000,2026-11-28T10:00:00+07:00"),
            new RawRow("orders.csv@v1", 3,
                "E-1,PAID,100000,2026-11-29T00:05:00+07:00"),
            new RawRow("orders.csv@v1", 4,
                "E-3,PAID,-1000,2026-11-29T12:00:00+07:00"),
            new RawRow("orders.csv@v1", 5,
                "E-4,PAID,25000,2026-11-28T23:50:00+07:00"),
            new RawRow("orders.csv@v1", 6,
                "E-1,PAID,110000,2026-11-29T00:05:00+07:00"),
            new RawRow("orders.csv@v1", 7,
                "E-5, paid,30000,2026-11-29T13:00:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Audit> auditLog = new ArrayList<>();

        for (RawRow raw : rawStore) {
            String sha256 = rawHash(raw.payload());
            try {
                Candidate candidate = normalize(raw);
                Event event = candidate.event();
                Event previous = acceptedById.putIfAbsent(event.id(), event);

                String decision;
                String reason;
                if (previous == null) {
                    decision = "ACCEPTED";
                    reason = "VALID_UNIQUE_EVENT";
                } else if (previous.equals(event)) {
                    decision = "DUPLICATE";
                    reason = "SAME_NORMALIZED_EVENT";
                } else {
                    decision = "REJECTED";
                    reason = "CONFLICTING_EVENT_ID";
                }
                auditLog.add(new Audit(raw.sourceRef(), sha256,
                    RULE_VERSION, event.id(), decision, reason,
                    candidate.changes()));
            } catch (IllegalArgumentException | DateTimeException ex) {
                auditLog.add(new Audit(raw.sourceRef(), sha256,
                    RULE_VERSION, null, "REJECTED",
                    "INVALID_INPUT: " + ex.getMessage(), List.of()));
            }
        }

        // Only aggregate accepted, valid, unique, PAID events.
        Map<LocalDate, BigDecimal> revenueByDay = acceptedById.values()
            .stream().filter(e -> e.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                e -> e.eventTime().atZone(REPORT_ZONE).toLocalDate(),
                TreeMap::new,
                Collectors.reducing(BigDecimal.ZERO,
                    Event::amountVnd, BigDecimal::add)
            ));

        long duplicates = auditLog.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = auditLog.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = acceptedById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();
        long included = acceptedById.size() - excluded;

        BigDecimal expected = acceptedById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actual = revenueByDay.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Reconcile within the scope of one received file/snapshot.
        if (rawStore.size() != auditLog.size()
                || rawStore.size() != acceptedById.size() + duplicates + rejected
                || acceptedById.size() != included + excluded
                || actual.compareTo(expected) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByDay.forEach((day, total) -> System.out.printf(
            "%s | %s VND%n", day, total.toPlainString()));
        System.out.printf("received=%d accepted=%d duplicate=%d rejected=%d "
                + "included=%d excluded=%d total=%s VND%n",
            rawStore.size(), acceptedById.size(), duplicates,
            rejected, included, excluded, actual.toPlainString());

        // Trace back records with REJECTED decisions.
        auditLog.stream().filter(a -> a.decision().equals("REJECTED"))
            .forEach(a -> System.out.printf("%s -> %s%n",
                a.sourceRef(), a.reason()));
    }
}
```

Expected output (rows sorted by date via `TreeMap`):

```text
2026-11-28 | 25000 VND
2026-11-29 | 130000 VND
received=7 accepted=4 duplicate=1 rejected=2 included=3 excluded=1 total=155000 VND
orders.csv@v1#4 -> INVALID_INPUT: INVALID_AMOUNT
orders.csv@v1#6 -> CONFLICTING_EVENT_ID
```

**How to read the output:**

1. `E-1` appears with two different timestamp strings that convert to the same `Instant`, amount, and status after normalization. Row 3 is recorded as `DUPLICATE` even though its **raw hash differs** from row 1. Raw hashes verify input content; duplicate detection relies on **identity and normalized semantics** per contract.
2. Row 6 uses the same `eventId=E-1` with a different amount, so it is recorded as `CONFLICTING_EVENT_ID`. The example retains the first accepted event and quarantines the conflict; financial systems may need stricter policies such as halting publication for that key until resolved.
3. `E-2` is valid yet `CANCELLED`, counted in `accepted` and `excluded`, **not in revenue**. `E-3` has a negative amount and is quarantined prior to calculation.
4. `E-4` belongs to **Nov 28**, while `E-1` and `E-5` belong to **Nov 29** in `Asia/Ho_Chi_Minh`. Total is **25,000 + 100,000 + 30,000 = 155,000 VND**.
5. There are **7 raw rows and 7 audit entries**. Delivery invariant is `7 = 4 unique + 1 duplicate + 2 rejected`; valid-event invariant is `4 = 3 included + 1 excluded`.

In this example, raw storage is simulated with a `List`, hashes are computed over UTF-8 of **already-decoded strings**, and the audit log sits in RAM. That clarifies the logic but **does not prove durable storage, exact raw byte retention, or crash resilience**. For production CSVs, use a parser supporting quoting/escaping; for multi-source inputs, use a composite key such as `(sourceId, eventId)` rather than bare `eventId`. `List<Change>` illustrates field trails; in practice, replace raw values with reason codes and transformation rules where needed to limit exposure of sensitive data.

## 6. Tracing Backward from Reports to Source Records

A report row like `2026-11-29 | 130000 VND` is a **many-to-one** aggregate: looking at the sum alone does not reveal which events formed it. To ensure explainability, build a traceable chain across stages:

```text
ReportKey / metricVersion
  -> runId or checkpoint + outputVersion
    -> groupKey / ruleVersion / referenceSnapshot
      -> EventKeys of contributors or reproducible input range
        -> sourceRef -> raw object version -> original bytes
```

Not every system stores **millions of `eventId`s per summary cell**. You can store offset ranges, data snapshots, partition keys, and calculation versions, and query/reconstruct contributors on demand. This requires that sources and reference versions remain available and processing is deterministic enough to reproduce.

For **joins**, lineage must indicate which reference table version was used. For instance, if `customerId=C1` changes segment from `VIP` to `NEW`, recomputing from raw data against **the current snapshot** shifts transactions into a different group even though raw events did not change. Thus, reproducibility requires picking the exact **reference data version and temporal join policy**.

For **filters**, distinguish three cases: unparseable/invalid records (`REJECTED`), valid records failing metric criteria (`EXCLUDED_BY_RULE`), and duplicates (`DUPLICATE`). Reporting only `"7 input, 3 aggregated"` without decision breakdowns leaves a four-record gap unexplained.

## 7. Reprocessing When Normalization Rules Change

Suppose `normalize-v1` rejects `"100000.00"` because it allows only integers without `.00`. After confirming with the source that `.00` is a valid representation of integer VND, you can deploy `normalize-v2` and **re-run stored raw data**. When doing so:

1. **Keep inputs unchanged:** use the exact same raw snapshot or offset ranges, verified via hashes/versions.
2. **Record code and configuration versions:** parsing rules, timezones, filter logic, lookup tables, and metric definitions.
3. **Run under a distinct run identifier:** never silently overwrite the old run's audit log.
4. **Diff the outputs:** changes in accepted/rejected counts, group counts, amounts, and which IDs changed status or group key.
5. **Publish new results by key/version:** upsert, swap snapshots, or publish a new metric version per contract; avoid duplicate group rows.
6. **Record the transition decision:** who/what applied the new rules, when, and which scope was recomputed, within permitted audit bounds.

Keeping raw data **without keeping join-table versions or processing configs** can still cause reprocessing to diverge without code changes. Keeping audits **without raw data** explains some past decisions yet may prevent reconstructing full records. Both complement each other.

### Comparing Results Before and After a Rule Fix

| Comparison metric | Question to answer |
| --- | --- |
| `acceptedCount` | Were valid records gained or lost? Why? |
| `rejectedByReason` | Which error codes rose or fell? Which records changed status? |
| `duplicateCount` | Did duplicate detection semantics change? |
| `sumByGroup` | Which day/customer groups changed totals, and by how much? |
| `lineageCompleteness` | Do all new outputs trace fully back to source references? |
| `referenceVersion` | Was the exact same reference table version used in comparisons? |
| `outputVersion` | Which output version are dashboard users viewing? |

Rule updates do not always require rewriting already-published numbers. Deciding whether to **recompute history or apply only to new data** is part of the business contract and must be documented so report consumers understand period-over-period comparisons.

## 8. How Traceability Differs Across Batch, Streaming, and Distributed Processing

| Model | Primary reconciliation scope | Special lineage required |
| --- | --- | --- |
| **Bounded batch** | One file/snapshot or bounded offset range | `runId`, input snapshot, checksum, received–valid–error counts, output version |
| **Continuous streaming** | Checkpoints, partition/offset ranges, windows, or emission cycles | Event ID, checkpoint/state version, watermark, allowed lateness, output updates |
| **Distributed processing** | Multiple partitions/workers and shuffle/join stages | Partition keys, task attempts, commit status, shared data versions |

### 8.1. Streaming: The Same Event May Be Processed Multiple Times

A consumer that writes outputs and crashes before committing offsets can re-receive the same event on restart. If the audit logs another `RECEIVED` row on the second delivery, those are **two deliveries** of **one logical event**. Distinguish:

- **Delivery/processing attempt:** each delivery or attempt, used to measure retries and trace operational failures.
- **Logical event identity:** the key determining whether the business effect has already been applied.
- **State/checkpoint/output commit:** how progress and final effects remain intact across crashes.

Systems need idempotency, transactions, or coordinated write/commit protocols to prevent double-counting an event. A thorough audit log **does not by itself guarantee** revenue totals are accurate; it provides evidence for verification. Likewise, an in-memory `HashSet` does not prevent duplicates across worker restarts.

### 8.2. Windows and Late Events

Suppose an event occurs at 10:03, arrives at 10:12, and belongs to event-time window `[10:00, 10:05)`. If that window already emitted results at 10:08, an explicit policy is needed: retain state for late updates, emit a **revision keyed by `windowKey`**, quarantine beyond a cutoff, or reconcile via batch backfill.

Watermarks indicate the engine's assumed event-time progress, **not absolute proof that no older events remain upstream**. Update lineage should record `windowKey`, `previousResultVersion`, `newResultVersion`, update timestamp, and reason `LATE_EVENT`. When storing via `upsert`, avoid treating successive result versions as independent revenue rows and summing them together.

With **overlapping sliding windows**, one event can contribute to multiple windows by contract. Lineage must reflect allowed contribution multiplicity rather than forcing a rigid one-event-one-group formula.

### 8.3. State, TTL, and Backpressure

`seenEventIds` tables, window totals, join buffers, and checkpoints also need lifecycle bounds. Retaining every `eventId` forever causes unbounded state growth; expiring it too early risks double-counting replayed events after TTL expiry. Align TTL with replay windows, allowed lateness, and recomputation requirements.

When input outpaces processing, **backpressure** and bounded queues prevent out-of-memory errors. Lineage should record arrival time, processing time, lag, backlog, retries, and quarantine decisions to distinguish "source hasn't sent yet" from "received and queued." Never replace `eventTime` with `processingTime` to hide real lag.

### 8.4. Distributed: Controlling Versions and Worker Retries

In multi-worker systems, partitions complete at different times or tasks get retried. Include sufficient metadata to distinguish **committed official outputs** from speculative/partial outputs of failed attempts; summing both double-counts results. Workers must also share identical normalization rules, schemas, timezones, and join snapshots when computing a unified output.

Distributed reconciliation typically checks **per-partition counts**, **local partial sums**, **post-shuffle sums**, **join drop counts**, and **committed outputs**. Local partial sums can be summed when contributions are disjoint and the addition operation is well-defined; for money, `BigDecimal` and consistent rounding prevent order-dependent drift.

## 9. Preserving Lineage While Protecting Data and Performance

Traceability carries operational cost. Do not turn audit trails into uncontrolled copies of all PII and raw payloads:

| Decision | Practical direction |
| --- | --- |
| **Access control** | Restrict who/what can read raw data; aggregated data can have broader access |
| **Encryption and key management** | Protect raw, audit, and backups at rest and in transit; control decryption access |
| **Log data minimization** | Prefer `sourceRef`, error codes, and rule versions; mask sensitive fields when possible |
| **Retention** | Tie retention to reconciliation needs and legal mandates, with proper deletion workflows |
| **Integrity** | Hashes/manifests, write controls, and change history in storage; record versions |
| **Cost and querying** | Partition raw/audit by date and source, index trace keys, avoid storing all contributor links if reconstructible |
| **Replayability** | Store sources and metadata in readable versioned formats; state replay time limits |

**Hashes do not replace anonymization or encryption:** anyone knowing the input domain can brute-force hashes to guess values, especially in low-cardinality fields. To prove tamper resistance against intentional modification, establish a **trust anchor** outside self-reported rows—such as signed manifests or append-only immutable storage per system requirements.

## 10. Testing and Reconciling End-to-End Across the Pipeline

A useful test needs **raw inputs**, **expected outputs**, **rules used**, and **evidence explaining why each record was included or excluded**.

| Scenario | What to verify |
| --- | --- |
| `" paid "` normalized to `PAID` | Raw preserved; audit captures rule code or field change trail |
| Same instant, different offsets | Parse to identical `Instant`; still distinguish events by `eventId` |
| Two deliveries with same `eventId` and normalized content | Only one revenue contribution; audit logs one duplicate delivery |
| Same `eventId` with differing business payload | Explicit conflict recorded; never silently overwrite accepted data |
| Missing offset, invalid amount, invalid enum | Raw remains retrievable; audit holds reason code; totals uncontaminated |
| Valid `CANCELLED` record | Counted in `excludedByRule`, not counted as `rejected` |
| Dimension join with two matching key rows | Check join multiplicity and source version; prevent doubling sums |
| Re-run on same snapshot and rules | Identical business outputs and error counts; no duplicate output rows |
| Re-run with updated rules | Clear diff of records changing status and groups changing totals |
| Crash between sink write and offset commit | After replay, final state is accurate; audit distinguishes attempt from logical event |
| Window receiving late event | Emits update or quarantines per policy, with traceable result versions |

### Core Reconciliation Formulas

For a finalized input snapshot with **mutually exclusive** processing branches:

```text
rawReceived = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
sum(groupTotals) = sum(amount of unique eligible records)
count(auditRows) = rawReceived                # if contract logs 1 audit per delivery
```

If `PENDING` records remain, include them explicitly under their current status. For continuous streams, reconcile at **the exact same checkpoint/offset and result version**; never compare the latest ingestion counts against an earlier finalized window total. For `BigDecimal` money values, compare with `compareTo(...) == 0` when scale differences carry no business meaning.

Reconciliation must also verify **lineage completeness**: output rows link to rules/versions, input snapshots/offsets, and reference snapshots; rejected records hold `sourceRef` and reasons; window updates track previous/new result versions. Operational metrics—errors per source, backlog, latency, retries, and state size—surface imbalances before dashboards drift noticeably.

## 11. Practice Exercises

**Exercise 1 — Tracing a normalization error.** A source sends `E-17, paid ,100000.00,2026-11-28T17:05:00Z`. Rule v1 permits only integer amounts without `.00`; v2 accepts `.00` and normalizes to scale-0 `BigDecimal`. List the artifacts and versions you must retain to prove v1 rejected it, v2 accepted it, and how report totals changed.

**Exercise 2 — Count reconciliation.** A batch receives 1,000 rows: 900 unique valid records, 40 duplicate deliveries, 35 schema-invalid records, and 25 records missing reference data. Among the 900 unique valid records, 100 are `CANCELLED`. Write the reconciliation formulas and clarify whether the 25 missing-reference records belong to `REJECTED`, `PENDING`, or another contracted group.

**Exercise 3 — Tracing a revenue discrepancy.** The dashboard shows 500,000 VND for Nov 29 VIP segment, while raw reconciliation sums to only 470,000 VND. Outline the inspection order: dedup keys, filter predicates, `eventTime` and timezone, segment table version, join multiplicity, sink writes, and metric version.

**Exercise 4 — Streaming and replays.** A worker processes `E-20`, updates the window total, and crashes before committing offsets. On restart, `E-20` is redelivered. Distinguish the two deliveries from one logical event; specify which lineage keys/metadata are needed and what guarantees prevent the final total from increasing twice.

**Self-check hints:** Exercise 1 needs raw snapshot, `sourceRef`/hash, schema/rule versions, error decision, and output version; Exercise 2 must define mutually exclusive branches before summing counts, with `CANCELLED` as valid excluded; Exercise 3 reconciles under identical input and reference versions; Exercise 4 requires stable event identity, checkpoints, and idempotent or transactional sinks, because an audit log alone is insufficient.

### Key Takeaways

- **Raw data** preserves received input for reconciliation and reprocessing; **normalized data** serves computation; **lineage** explains the link and decisions between them.
- Retain `sourceRef`, raw version, business identifiers, `ruleVersion`, `referenceSnapshot`, reason codes, and output keys/versions according to required traceability.
- Separate **invalid records**, **valid business-excluded records**, and **duplicate deliveries** when reconciling; every filter, join, group, and aggregate needs matching invariants.
- In batch, streaming, and distributed systems, account for **retries, checkpoints, state, windows, watermarks, late data, backpressure, and output versioning**; audit trails locate discrepancies yet must be paired with proper write mechanics.
- Auditability must be paired with **access controls, encryption, retention limits, and sensitive-data minimization**. Evidence only retains value when it remains intact, properly access-controlled, and tied to the exact processing rules.
