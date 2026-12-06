# Choosing Publication Boundaries by Record, Chunk, or Full Job

> **Chapter:** Output Publication  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **processing boundary**, **durability boundary**, **commit boundary**, and **visibility/publication boundary**.
2. Describe the impact of publishing **per record**, **per chunk**, or **once per job/run** on latency, result integrity, verifiability, retries, and cost.
3. Choose a publication boundary matching the **output contract**: append-only event log, materialized upsert, file partitions, full-period snapshot, provisional dashboard, or source-complete accounting report.
4. Explain why **writing a file**, **closing a chunk**, **committing a DB transaction**, **ACKing an offset**, and **publishing a manifest** are not automatically equivalent.
5. Design a **staging -> validate -> commit -> publish** flow with **runId/source cut/rule version/output revision**, controlling duplicate attempts and partial results after crashes.
6. Write a **standalone Java 17** example simulating an interruption after processing four records, comparing what readers observe at the three boundaries and verifying safe replay.
7. Recognize differences when pipelines use **batch, micro-batch, event-time windows, incremental CDC, distributed workers, multi-sink publication**, or encounter late events/corrections.
8. Build tests, metrics, and reconciliation procedures by **record count, group count, total amount, version, source completeness, and allowed observation boundary**.

## 2. The Problem: Accurate Results Exposed Too Early

A pipeline reads payment events from an immutable snapshot and performs:

~~~text
Source → validate → normalize → filter CAPTURED → dedup
       → groupBy(accountId, minuteStartUtc)
       → sum/count → publish output
~~~

Suppose the source set has **9 records**, of which **8 CAPTURED** are valid and **1 FAILED** is excluded from the captured KPI:

| Source Position | eventId | accountId | Status | amountVnd | UTC Minute |
| ---: | --- | --- | --- | ---: | --- |
| 0 | E01 | A | CAPTURED | 100000 | 10:00 |
| 1 | E02 | B | CAPTURED | 70000 | 10:00 |
| 2 | E03 | A | CAPTURED | 50000 | 10:00 |
| 3 | E04 | B | CAPTURED | 40000 | 10:00 |
| 4 | E05 | A | FAILED | 90000 | 10:01 |
| 5 | E06 | A | CAPTURED | 30000 | 10:01 |
| 6 | E07 | B | CAPTURED | 10000 | 10:01 |
| 7 | E08 | A | CAPTURED | 20000 | 10:01 |
| 8 | E09 | B | CAPTURED | 5000 | 10:01 |

All event times fall on **2026-11-29 UTC**. `eventId` is unique in this sample snapshot; if real sources have duplicate deliveries, **deduplicate before summing contributions or at the sink via durable identity**. `FAILED` is not a negative deduction: under this illustrative contract, it does not participate in the CAPTURED KPI.

**Final result when the source is complete**:

| GroupKey | count | totalVnd |
| --- | ---: | ---: |
| A / 10:00 | 2 | 150000 |
| B / 10:00 | 2 | 110000 |
| A / 10:01 | 2 | 50000 |
| B / 10:01 | 2 | 15000 |
| **Full period** | **8** | **325000** |

Source invariant:

\[
9\ \text{source records}
=8\ \text{valid CAPTURED}+1\ \text{FAILED}.
\]

\[
100000+70000+50000+40000+30000+10000+20000+5000
=325000\ \mathrm{VND}.
\]

Consider a failure **after processing source positions 0–3**, before position 4. At that moment memory holds **4 CAPTURED**, totaling **260000 VND**. Report consumers may have already observed:

- **Per-record publication:** 4 records, 260000 VND.
- **Per-3-source-record chunk publication:** only the first chunk (positions 0–2), 3 CAPTURED, 220000 VND; position 3 is not yet in a completed chunk.
- **Full-job publication:** no final snapshot has been published from this run yet, so **no new run data is visible**; if a previous snapshot version existed, readers continue seeing that previous version.

None of these three states is inherently an error. What decides correctness is **whether readers are explicitly informed that data is PARTIAL/PROVISIONAL or are led to treat it as FINAL**.

## 3. Four Boundaries That Must Not Be Equated

### 3.1. Processing Completion of a Record

*Processing completion* may merely mean a handler finished computing in heap:

~~~java
Summary next = add(summary, payment);
~~~

If the JVM crashes before durable state persistence, the result can be lost. `map/filter/reduce` finishing does not mean output has reached the sink.

### 3.2. Durable Write

*Durability* means data is stored according to the storage system's guarantees and can recover under the defined fault model. For example:

- Database transaction has durably committed per DB configuration.
- Object has been stored and verified in an object store.
- Changelog/state checkpoint is durably written.
- File/manifest has been flushed/synced per the protocol and storage type.

**Writing to a buffer, calling `write()` successfully, or seeing a file in a directory does not guarantee survival across power loss.** Use the contract of your specific filesystem, object store, or DB.

### 3.3. Commit

*Commit* is the acceptance of a result/attempt/transaction into valid history. It may be:

- Committing a single-row or multi-row DB transaction.
- Locking in one partition attempt as the **winner**, discarding other attempts.
- Committing a checkpoint combining source position and keyed state.
- Finalizing an output manifest/run version.

Committing one component **does not automatically cover another**. For example, the database committed while the source has not been ACKed; replays must keep output idempotent. A `Map.copyOf` is not a durable commit.

### 3.4. Publication

*Publication/visibility* is the moment **consumers are allowed to see and use** an output as part of the contract. Some systems store data in staging long before publishing.

~~~mermaid
flowchart LR
    I["Input snapshot / offsets"] --> P["Parse + validate + transform"]
    P --> S["Write staging / durable state"]
    S --> V["Verify counts, sums, schema, versions"]
    V --> C["Commit winner / transaction"]
    C --> U["Publish visible result"]
    U --> R["Consumer / dashboard / API"]
~~~

Steps may be combined in a simple transaction, but never **assume** writing staging equals publishing. The design must specify the reader path and flags such as `IN_PROGRESS / PARTIAL / FINALIZED / SUPERSEDED`.

## 4. Three Publication Boundary Choices

### 4.1. Per-Record Publication (Record-Level)

Each valid record is published immediately after its effect is safely committed:

~~~text
E01 commit/publish
E02 commit/publish
E03 commit/publish
E04 commit/publish
...
~~~

Suitable when:

- Consumers accept **incremental data** or naturally view output as an event stream/changelog.
- Each record has a **stable ID** and application is idempotent.
- Records are relatively independent, or per-record transactions suffice.
- Low latency, near real-time visibility is required.

Trade-offs:

- Readers can observe **part of a day or part of a group**.
- Many small transactions/requests incur high overhead.
- Multi-row updates need special mechanisms to avoid half-updated snapshots.
- "Record seen" **does not** guarantee "entire source processed".
- If emitting early provisional totals, use versioned upserts or deltas with change IDs; never sum **replacement totals** as new amounts.

### 4.2. Per-Chunk Publication (Chunk / Micro-Batch / Partition)

Group multiple source records or output records into one **complete** unit and expose them to consumers together:

~~~text
source records 0..2 → chunk 0 commit/publish
source records 3..5 → chunk 1 commit/publish
source records 6..8 → chunk 2 commit/publish
~~~

Suitable when:

- Write/commit overhead needs reduction.
- Consumers accept results **growing by chunk**.
- A chunk can be written/committed via a transaction or **one immutable object + publish marker**.
- Chunk retries carry an **identity and winning commit**.

However, "chunk" must be pinned down in the contract:

- **Source chunk**: a set of records by source partition and source range.
- **Output chunk**: a file/DB transaction sized by the batch writer.
- **Processing-time micro-batch**: events grouped by tick/size.
- **Event-time window**: all events belonging to a business time interval.

These **are not equivalent**. One micro-batch can span multiple event-time windows; one window can receive data from multiple micro-batches.

If a chunk is written using **multiple statements outside one transaction**, it **has no atomic chunk publication**. Consumers can see the beginning of a chunk if allowed to read individually committed rows directly.

### 4.3. Full-Job Publication (Job/Run-Level)

The entire job writes data into **staging**, verifies all partitions and invariants, and then publishes **one version/manifest**:

~~~text
Run R42:
    stage part-000
    stage part-001
    stage part-002
    validate expected source cut + rules + counts/sums
    choose winning attempts
    publish manifest R42
~~~

Suitable when:

- Daily/monthly reports, accounting snapshots, full-period fact tables.
- Consumers require a **complete dataset, never half a period**.
- Latency waiting for job completion is acceptable.
- An old report must be replaced atomically with **a new version**.

Trade-offs:

- New output is invisible until the job finishes.
- If one partition is very slow, the entire job is blocked.
- Staging holds bytes/state until commit, requiring storage budget and cleanup.
- Without a real atomic publish mechanism, flipping a `FINAL` label after tables have already leaked partial data **cannot erase the dirty-read window**.

**Common technique:** write immutable part files and execute **a single pointer/manifest version swap** respected by all readers. Atomicity at the publication pointer level differs from writing every part file inside one filesystem transaction.

## 5. Comparison Table for Selecting a Boundary

| Criterion | Per Record | Per Chunk | Full Job |
| --- | --- | --- | --- |
| Latency of new data | Low | Medium, by chunk size/frequency | Wait for full job |
| What readers see on mid-job crash | Committed portion | Committed chunks | Previous snapshot or no new run |
| Atomicity to prove | Per effect/record | Per chunk | Whole run set visible together |
| Pre-visibility reconciliation | Per record, usually insufficient for full period | Per chunk, not necessarily whole source | Can reconcile entire run before publish |
| Request/commit overhead | High if one request per record | Reduced via batching | Stage + single metadata publish |
| Rollback of visible results | Requires retraction/correction | Requires replacing chunk/revision | Swap/revert manifest version |
| Retry identity | Event/operation ID | Run + source partition + chunk ID | Run/version + commit manifest |
| Suitable consumers | Stream/changelog | Incremental downstream | Intact snapshot/report |
| Late events/corrections | Explicit delta/upsert | Supplemental/correction chunks | Recompute or new snapshot version |
| Backpressure | Limit in-flight writes | Bounded chunk queues | Limit staging/task slots |
| Main drawback | Mistaking partial for final | Chunk does not mean full period | Latency and stragglers |

A **10 GB file** is not automatically an atomically committable chunk on storage; a **DB transaction** can hold 1000 records for atomic DB visibility yet is not atomic across a distributed system outside the DB. Always measure/verify the **sink's contract**.

## 6. Choosing Based on Consumer Requirements

### 6.1. Is Output an Event Log or a Summary Table?

- **Append-only event log:** record-level is often natural. Each event has a stable ID; consumers maintain their own watermarks/cuts if full-period totals are needed.
- **Incremental KPI table:** per-key upsert per event or chunk, carrying `outputRevision`/`isFinal` and source progress.
- **End-of-day financial report:** typically needs job-level snapshots so users never download reports missing part of the source.
- **Provisional enrichment table:** chunk publication may fit if downstream tolerates gaps flagged with status and source references.
- **Real-time dashboard:** record/chunk publication with provisional indicators and late-correction policies.
- **Machine learning dataset for one training run:** snapshot/run-level ensures reproducible feature sets and avoids training on half a dataset.

There is no single "fast and right for everything" boundary. Requirements for **completeness, freshness, consistency, latency, and fault tolerance** decide first.

### 6.2. Are Operations Independent Across Records?

A pure `map/filter` can publish per-record with stable identity. However:

- **Group-by sum/count:** each input feeds an accumulator; intermediate snapshots are *partial aggregates*.
- **Top-K:** one new item can reshuffle the entire top list; previously emitted records may need retraction.
- **Join:** an event may lack its matching counterpart yet; requires pending state and lateness policy.
- **Session window:** a late event can **merge two already-published sessions**.
- **CDC UPDATE changing keys:** must retract from the old group and add to the new group; publishing rows individually can create **half-corrected state**.
- **Global sort:** simply concatenating individually sorted chunks does not yield global order.

When operations are **incomplete at the record/chunk level**, early publication can still be valid **if the output contract is a changelog/provisional view**, but wrong if advertised as an immutable final snapshot.

### 6.3. Four Questions Before Choosing

1. **How soon must consumers see data?** Immediately per event, within a few seconds, or only when data is complete?
2. **Do consumers accept partials?** If yes, they must read status, source cut, and revision.
3. **What is the safely committable unit?** A record, a transactional chunk, an immutable partition file, or an atomic manifest pointer?
4. **After a crash/retry/correction, how is visible data retracted or replaced?** Identity/idempotency, tombstones, versioned upserts, retractions, or snapshot replacement.

If you cannot answer question 4, picking record-level publication solely for low latency is very risky for monetary KPIs.

## 7. Publication Boundaries and Source Progress

### 7.1. ACK/Offset Is Not a FINAL Label

In an at-least-once source, ACK/committing source progress must be tied to the **point safely processed per contract**. The publication boundary may come **afterward**:

~~~text
Read source chunk
Compute and write durable staging
Checkpoint source progress consistently with durable state
...
After all chunks:
Validate and publish manifest R42
~~~

In a run-level snapshot, checkpointing chunks into staging **does not mean data is exposed to consumers**. It only lets the job recover without recomputing everything.

If the source is ACKed before durable state exists to reconstruct the work, a crash can lose contributions. If the sink commits while the source is not yet ACKed, replays can redeliver: you need **idempotency** at the record/chunk/manifest level.

### 7.2. Per-Partition Offsets and Processing Gaps

Suppose offsets 10, 11, 12 belong to the same source partition:

~~~text
10: processed and safely staged
11: failed before safe stage
12: processed and safely staged
~~~

Do not commit a **next offset** implying everything through 12 is complete while 11 has a gap. When processing asynchronously across tasks, track the **highest contiguous completed position**, or use the engine's official checkpoint/state progress.

For multi-partition jobs, pin a **vector of source positions/snapshot identity** and check completeness before publication; a single offset does not represent all partitions.

### 7.3. Processing Progress Is Not Result Completeness

States should be kept distinct:

| State | What Has Completed? | May Consumers Treat It as Final Report? |
| --- | --- | --- |
| `RECEIVED` | Input received | No |
| `PROCESSED` | Handler computed in worker | No |
| `STAGED` | Saved temporarily, recoverable per contract | No |
| `PARTIAL_PUBLISHED` | A portion made visible with markers | No |
| `VALIDATED` | Invariants checked within defined scope | Not yet, if uncommitted/unpublished |
| `COMMITTED` | Result/attempt accepted | Only if publication contract allows |
| `PUBLISHED` | Consumers may read valid version | Yes, if version is final |
| `SUPERSEDED` | Replaced by a newer version | Do not use as latest version |

**Metadata must declare boundaries and versions.** If a dashboard lacks `PARTIAL/FINAL`, users easily mistake **260000 VND observed so far** for end-of-day revenue when the true source total is **325000 VND**.

## 8. Designing Commits and Publications for the Chosen Unit

### 8.1. Contract of a Publication Unit

Whether record, chunk, or job, an output unit should carry metadata:

~~~text
publicationUnit:
    publicationId       # Stable ID across retries
    runId / sourceCut    # Source that the result represents
    schemaVersion
    ruleVersion
    referenceVersion
    outputMode           # append / delta / upsert / snapshot
    status               # STAGED / COMMITTED / PUBLISHED / SUPERSEDED
    completeness         # PARTIAL / FINAL; covered data scope
    rowCount / groupCount
    sumVnd / checksum    # only when matching contract
    sourcePartition/range
    outputRevision
    committedAt          # metadata for audit, not event time
~~~

`rowCount` or `checksum` alone does not prove business correctness; you need to know **rowCount of which set** and whether all input partitions/validations passed.

### 8.2. Record-Level: Ledger by Event/Operation ID

A record-level system can write canonical events into a table with `UNIQUE(sourceNamespace,eventId)`. On replay of the same eventId, repeated inserts add no new record. If the payload differs under the same ID, raise a conflict or apply the business revision policy.

If also adding into materialized sums/counts, write the **event ledger and aggregate update in the same transaction**, or **recompute aggregates from canonical events**. If the two commits are separate, crashing after the ledger and before the aggregate can lose contributions on replay; crashing after the aggregate and before the ledger can double-count.

Individually published records do not make a **full-period** snapshot automatically complete. Consumers need watermark/source cut visibility and may need to wait for a completion signal.

### 8.3. Chunk-Level: Atomic Commit Must Be Proven

Two common approaches:

- **Database transaction:** all rows belonging to the chunk are written in one transaction; only after COMMIT do they become visible per DB isolation.
- **Object storage/files:** write the chunk to an immutable staging object key, verify hash/size, then emit a **commit marker** or add that object to the consumer-obeyed manifest.

If a batch writer splits a 1000-row chunk into 10 auto-committing requests, readers can observe the first 100 rows before all 1000 arrive. In that case a "1000-record chunk" is merely a **buffer unit**, not a **publication boundary**.

A chunk may yield 0 CAPTURED records after filtering; you must still mark that source chunk as **validly processed** so the completeness manifest does not mistake it for missing input.

### 8.4. Job-Level: Atomic Switch of a Snapshot Pointer

A snapshot model:

~~~text
Published pointer -> R41 (yesterday's report)

Run R42:
    stage R42/part-000
    stage R42/part-001
    stage R42/part-002
    validate 3/3 partitions + source cut + totals
    commit R42 manifest
    atomically switch published pointer R41 -> R42

Reader:
    read pointer once -> use manifest/parts of that same version
~~~

Critical conditions:

- Every part referenced by the manifest already exists and is readable per storage contract.
- The manifest is immutable after commit or carries a fixed version/hash.
- Switching the pointer uses an atomic/conditional update (e.g., transaction or compare-and-swap) supported by storage.
- Readers must **pin a version** for a read session; if a reader re-fetches the pointer between two queries, one screen can mix R41/R42.
- Retrying R42 with another attempt must never silently alter committed contents.
- After failure/cancellation, garbage-collect staging **only when** guaranteed no manifest or reader still references it.

An `ATOMIC_MOVE` on a supporting filesystem can swap **a single path**; it does not create a multi-file transaction, does not guarantee cross-volume behavior, and does not replace durability or consumer-caching protocols. An atomic pointer in Java RAM is likewise **not** durable cluster metadata.

### 8.5. Consumer Contracts Determine True Atomicity

Writing staging and manifests properly is useless if consumers:

- Scan the entire staging directory directly.
- List the bucket and grab every part with the newest name, bypassing the manifest.
- Read half of R41 and switch mid-way to R42.
- Treat `PARTIAL_PUBLISHED` as `FINAL`.
- Sum two output snapshots R41 and R42 as independent transaction batches.
- Cache the pointer too long without a freshness/version SLA.

**Principle:** design **writers and readers around the same protocol**. A publication boundary is a property of the *data observation path*, not solely of the writer.

## 9. Java 17: Simulating Three Boundaries and Recovery After Interruption

### 9.1. Simulation Scope and Assumptions

`PublicationBoundaryExample.java` runs in **a single JVM**, using Java 17 `record`, `Map`, `List`, and the Stream API. It simulates:

1. An input snapshot of **9 records**, 8 unique CAPTURED, exact total **325000 VND**.
2. All three publication modes process **the same first four source records** and then simulate a crash.
3. A **RecordPublisher** stores each CAPTURED record under `eventId`, preventing re-addition on replay.
4. A **ChunkPublisher** publishes only **complete chunks of 3 source records**, with stable idempotent chunk IDs.
5. A **JobPublisher** does not publish R42 until all source records arrive; on completion, it flips **an atomic reference** to the R42 snapshot.
6. After simulated "restart", **all 9 source records** are replayed from the beginning to verify replay does not multiply output.
7. Count/sum are reconciled per GroupKey and overall.

What the program **does not prove**: survival across a real JVM crash, database transactions, atomic file renames, multi-process concurrency, network shuffles, offsets/checkpoints, or exactly-once effects on real sinks. The publishers are **in-memory visibility models**; production must implement real DB/object-store/engine contracts.

### 9.2. Complete Code

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class PublicationBoundaryExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED
                        && amountVnd == 0L)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Summary(long count, long sumVnd) {

        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary combine(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static List<Event> captured(List<Event> events) {
        return events.stream()
            .filter(e -> e.kind() == Kind.CAPTURED)
            .toList();
    }

    static Map<GroupKey, Summary> group(
        List<Event> visible
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Event event : visible) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }

            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
            result.merge(key,
                Summary.one(event), Summary::combine);
        }
        return Map.copyOf(result);
    }

    static Summary grand(List<Event> visible) {
        return group(visible).values().stream()
            .reduce(new Summary(0L, 0L), Summary::combine);
    }

    static void check(
        List<Event> visible,
        long expectedCount,
        long expectedTotal,
        String label
    ) {
        Summary actual = grand(visible);
        if (!actual.equals(
                new Summary(expectedCount, expectedTotal))) {
            throw new AssertionError(
                label + " -> " + actual
            );
        }
    }

    // Each completed CAPTURED event is published individually.
    static final class RecordPublisher {
        private final Map<String, Event> committed =
            new LinkedHashMap<>();

        void processPrefix(List<Event> source, int count) {
            for (int i = 0; i < count; i++) {
                Event event = source.get(i);
                if (event.kind() != Kind.CAPTURED) {
                    continue;
                }

                Event before = committed.putIfAbsent(
                    event.eventId(), event
                );

                if (before != null && !before.equals(event)) {
                    throw new IllegalStateException(
                        "Record ID conflict"
                    );
                }
            }
        }

        List<Event> visible() {
            return List.copyOf(committed.values());
        }
    }

    // A part is published once ALL three source records
    // (not three CAPTURED records) are processed.
    static final class ChunkPublisher {
        private final int chunkSize;
        private final Map<Integer, List<Event>> committedParts =
            new HashMap<>();

        ChunkPublisher(int chunkSize) {
            if (chunkSize <= 0) {
                throw new IllegalArgumentException(
                    "chunkSize must be positive"
                );
            }
            this.chunkSize = chunkSize;
        }

        private void commitChunk(
            int chunkId, List<Event> sourceRows
        ) {
            List<Event> canonical = List.copyOf(
                captured(sourceRows)
            );

            List<Event> before = committedParts.putIfAbsent(
                chunkId, canonical
            );
            if (before != null && !before.equals(canonical)) {
                throw new IllegalStateException(
                    "Chunk ID conflict"
                );
            }
        }

        void processPrefix(List<Event> source, int count) {
            // Only FULL chunks can publish.
            for (int from = 0;
                    from + chunkSize <= count;
                    from += chunkSize) {
                commitChunk(
                    from / chunkSize,
                    source.subList(from, from + chunkSize)
                );
            }

            // A partial trailing chunk is finalized ONLY
            // when we KNOW FOR SURE the source has ended.
            if (count == source.size()
                    && count % chunkSize != 0) {
                int start =
                    (count / chunkSize) * chunkSize;
                commitChunk(
                    start / chunkSize,
                    source.subList(start, count)
                );
            }
        }

        List<Event> visible() {
            return committedParts.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .flatMap(entry -> entry.getValue().stream())
                .toList();
        }

        int committedChunkCount() {
            return committedParts.size();
        }
    }

    record PublishedSnapshot(
        String version,
        List<Event> events
    ) {
        PublishedSnapshot {
            events = List.copyOf(events);
        }
    }

    // Publishes one pointer to the complete snapshot.
    static final class JobPublisher {
        private final AtomicReference<PublishedSnapshot>
            current = new AtomicReference<>(
                new PublishedSnapshot(
                    "NONE", List.of()
                )
            );

        void processPrefix(List<Event> source, int count) {
            // Rows computed before this point remain
            // in staging, NOT YET published.
            if (count != source.size()) {
                return;
            }

            List<Event> canonical = captured(source);
            PublishedSnapshot before = current.get();

            if (!before.version().equals("NONE")) {
                if (!before.version().equals("R42")
                        || !before.events().equals(canonical)) {
                    throw new IllegalStateException(
                        "Published version conflict"
                    );
                }
                return; // replay of same run, no-op
            }

            current.set(new PublishedSnapshot(
                "R42", canonical
            ));
        }

        List<Event> visible() {
            return current.get().events();
        }

        String version() {
            return current.get().version();
        }
    }

    static List<Event> source() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000),
            new Event("E02", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"), 70_000),
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:20Z"), 50_000),
            new Event("E04", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:30Z"), 40_000),
            new Event("E05", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:01:00Z"), 90_000),
            new Event("E06", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:05Z"), 30_000),
            new Event("E07", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:10Z"), 10_000),
            new Event("E08", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:20Z"), 20_000),
            new Event("E09", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:30Z"), 5_000)
        );
    }

    static void print(
        String label, List<Event> events
    ) {
        Summary summary = grand(events);
        System.out.printf(
            "%s count=%d totalVnd=%d%n",
            label, summary.count(), summary.sumVnd()
        );
    }

    public static void main(String[] args) {
        List<Event> input = source();

        RecordPublisher records = new RecordPublisher();
        ChunkPublisher chunks = new ChunkPublisher(3);
        JobPublisher job = new JobPublisher();

        int crashCut = 4;

        // Pass 1: read/processed first 4 source records.
        records.processPrefix(input, crashCut);
        chunks.processPrefix(input, crashCut);
        job.processPrefix(input, crashCut);

        check(records.visible(), 4L, 260_000L, "RECORD");
        check(chunks.visible(), 3L, 220_000L, "CHUNK");
        check(job.visible(), 0L, 0L, "JOB");

        System.out.printf(
            "CRASH_CUT processedSource=%d%n", crashCut
        );
        print("RECORD partial", records.visible());
        print("CHUNK partial", chunks.visible());
        print("JOB partial", job.visible());
        System.out.println(
            "JOB partialVersion=" + job.version()
        );

        // Simulate restart: committed outputs remain intact
        // and the source is replayed from the start.
        records.processPrefix(input, input.size());
        chunks.processPrefix(input, input.size());
        job.processPrefix(input, input.size());

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("A",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 150_000L),
            new GroupKey("A",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(2L, 50_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 110_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(2L, 15_000L)
        );

        for (List<Event> visible : List.of(
                records.visible(),
                chunks.visible(),
                job.visible())) {
            if (!group(visible).equals(expected)) {
                throw new AssertionError(
                    "Publication results mismatch"
                );
            }
        }

        if (chunks.committedChunkCount() != 3
                || !job.version().equals("R42")) {
            throw new AssertionError("Commit metadata mismatch");
        }

        System.out.printf(
            "REPLAY sourceRecords=%d capturedUnique=%d%n",
            input.size(), captured(input).size()
        );
        print("RECORD final", records.visible());
        print("CHUNK final", chunks.visible());
        System.out.println(
            "CHUNK committedParts="
                + chunks.committedChunkCount()
        );
        print("JOB final", job.visible());
        System.out.println(
            "JOB finalVersion=" + job.version()
        );

        group(job.visible()).entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> entry) ->
                        entry.getKey().accountId()
                ).thenComparing(
                    entry -> entry.getKey().minuteStartUtc()
                )
            )
            .forEach(entry -> System.out.printf(
                "%s@%s count=%d sumVnd=%d%n",
                entry.getKey().accountId(),
                entry.getKey().minuteStartUtc(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            ));

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Save as `PublicationBoundaryExample.java`, compile and run on **Java 17**:

~~~text
javac PublicationBoundaryExample.java
java PublicationBoundaryExample
~~~

**Expected** output:

~~~text
CRASH_CUT processedSource=4
RECORD partial count=4 totalVnd=260000
CHUNK partial count=3 totalVnd=220000
JOB partial count=0 totalVnd=0
JOB partialVersion=NONE
REPLAY sourceRecords=9 capturedUnique=8
RECORD final count=8 totalVnd=325000
CHUNK final count=8 totalVnd=325000
CHUNK committedParts=3
JOB final count=8 totalVnd=325000
JOB finalVersion=R42
A@2026-11-29T10:00:00Z count=2 sumVnd=150000
A@2026-11-29T10:01:00Z count=2 sumVnd=50000
B@2026-11-29T10:00:00Z count=2 sumVnd=110000
B@2026-11-29T10:01:00Z count=2 sumVnd=15000
RECONCILIATION=PASS
~~~

### 9.3. Why Were 4 Records Processed Yet Only 3 Published by Chunk?

`ChunkPublisher(3)` publishes in **chunks of three source records**:

- Chunk 0: E01, E02, E03; complete 3 source rows, contributing **220000 VND**.
- E04 is the first record of chunk 1; since 3 source rows have not been reached, it is **not published** at the crash cut.
- After replaying all 9 rows, chunk 1 holds E04, E05 FAILED, E06; it is valid despite having only **2 CAPTURED**.
- Chunk 2 holds E07, E08, E09; 3 CAPTURED.

This definition is crucial: **chunk size is measured on source rows**, not on the remaining CAPTURED count after filtering. A chunk with zero CAPTURED outputs still needs a marker indicating **source processed** to verify completeness.

### 9.4. Why Does Record-Level Not Double-Count After Replay?

`RecordPublisher` stores canonical events by `eventId` using `putIfAbsent`. E01..E04 were already written in the previous pass, so replaying from the start sees identical IDs/payloads and adds no second copy. E06..E09 are added on the next pass.

In real production, a heap `LinkedHashMap` is **not durable** across JVM crashes. You need an event ledger/DB or state store with unique constraints and compatible transactions/restoration. This demo keeps the publisher object alive across a "second processing pass" to simulate an external sink.

### 9.5. Why Does Chunk-Level Not Double-Count After Replay?

Each chunk is identified by `chunkId` and holds an immutable list of canonical rows. Retrying the same source snapshot yields the same chunk content, so `putIfAbsent` is a no-op. If the same chunk ID has different content, the program fails rather than silently overwriting.

In real systems, keys need full scope such as `(runId, sourcePartitionId, chunkRange, ruleVersion)`; bare `chunkId=0` is insufficient across multiple partitions/runs. You also need winner commits/fencing for **concurrent attempts**, not just a single-threaded map.

### 9.6. Why Does Job-Level Not Appear Before Complete Source?

`JobPublisher` flips the pointer to R42 only when processed source records equal the known source size. In the example, the source is a finite `List.of`, making "complete source" trivial to check.

In production, rely on **manifests/source cuts, expected partition sets, row counts, rule/version validations, and commit status**. Never trust just a record count tallied by one worker, since that worker may never have seen a missing partition. `AtomicReference` is only an atomic pointer **inside one JVM**, not a durable publication pointer on object storage or a database.

### 9.7. A Correctness Comparison, Not a Performance Benchmark

All three modes reach **8 CAPTURED / 325000 VND** once replay completes. From this you **cannot infer** they share the same latency, throughput, RAM, reliability, or real storage cost.

If a run stops at position 4 and **never completes**, record/chunk publishers may continue exposing partial results (per contract), while the job publisher never exposes R42. If a prior snapshot R41 existed, job-level readers can keep using **complete R41** instead of seeing "0 revenue". The 0 in the program merely means **no new R42 rows are published in the simulation**.

## 10. Proving Completeness Before Full-Job Publication

### 10.1. An Empty Queue Does Not Mean the Source Is Complete

A worker reporting an empty work queue does not prove:

- All source partitions were discovered and assigned.
- All source offsets up to the cutoff were processed.
- No chunks or task attempts are currently retrying.
- No valid events sit in a durable retry topic.
- No source files were omitted from the manifest.
- No quarantined records await investigation or lack an explicit policy.
- No business revisions are still pending update.

To publish **job-level final**, you need a **source cut** and corresponding completeness evidence—never rely on "workers stopped".

### 10.2. Batch Sources with Snapshots and Manifests

Example metadata for a run:

~~~yaml
runId: R42
sourceSnapshot: S2026-11-29
schemaVersion: v3
ruleVersion: v5
referenceSnapshot: customers-C17
expectedSourceParts: 3
expectedSourceRows: 9000000
outputMode: snapshot-replacement
~~~

Each worker reports verification results:

~~~text
partition=part-0001
acceptedAttempt=R42:P1:A3
rowsRead=3000000
rowsAccepted=2935000
rowsFiltered=64000
rowsQuarantined=1000
outputUri=staging/R42/P1-A3
outputHash=...
~~~

If policy classifies records into **mutually exclusive and exhaustive** branches, we must have:

\[
rowsRead=rowsAccepted+rowsFiltered+rowsQuarantined.
\]

With `3\,000\,000` records: \(2\,935\,000+64\,000+1\,000=3\,000\,000\).

Do not assume `outputRows=rowsAccepted` when joins/`flatMap` can emit multiple rows per input or aggregations collapse many inputs into one output.

A job is considered complete when the **set of logical input partitions** finishes per source manifest, each partition has **one winning valid attempt**, and input/output invariants match.

### 10.3. Streaming Has Source Cuts Without a Permanent "End of Source"

In streaming, a snapshot can be pinned at a milestone:

~~~text
checkpoint C42
    payments partition 0 -> nextOffset 1060
    payments partition 1 -> nextOffset 2075
    stateVersion C42
    ruleVersion v5
~~~

This is an illustrative model. **Final at source cut C42** does not mean final for all future events. Nor does it mean final for an event-time window if data has lateness/corrections.

Distinguish:

1. **Source cut completeness:** all inputs up to the pinned offsets/manifest.
2. **Window completeness:** satisfies window trigger, watermark, and late policy.
3. **Reporting period completeness:** satisfies reporting contract across all sources, business revisions, and adjustment events.

### 10.4. Dedup, Business Revisions, and Output Cardinality

One `eventId` may be delivered multiple times yet produce **one effect**. In CDC, two events with the same paymentId but different revisions can be a valid business correction; you must retract before and add after, never counting two snapshots as two revenue amounts.

If 1 fact joins 3 valid dimension rows, it may produce 3 output rows. If the contract calls for a 1:1 join, this could be a **duplication bug**. Checking only total row count or byte size is insufficient; reconcile **grain and key uniqueness**.

## 11. Publishing via Databases, Files, and Object Storage

### 11.1. Database Transactions Define Atomicity Inside the DB

A chunk can be written inside one transaction:

~~~sql
-- Pseudocode: upsert/lock syntax depends on DBMS.
BEGIN TRANSACTION;

-- Validate unique(run_id, chunk_id, logical_record_id).
-- Insert/upsert all rows belonging to the chunk.
-- Check constraints and metadata within DB scope.

COMMIT;
~~~

If a real writer splits the chunk into 10 auto-committing HTTP requests, **the chunk is no longer an atomic publication unit**, even if the code calls it a "1000-record batch".

For a full-job snapshot, you can **stage all rows** under `run_id=R42`, validate thoroughly, and then update **one active version pointer** inside a DB transaction. Readers fetch `active_run_id` once and use that version for the entire report.

### 11.2. Minimal Schema for Versioned Reports

~~~sql
CREATE TABLE report_versions (
    report_name       VARCHAR(100) NOT NULL,
    run_id            VARCHAR(100) NOT NULL,
    status            VARCHAR(30) NOT NULL,
    source_snapshot   VARCHAR(100) NOT NULL,
    rule_version      VARCHAR(50) NOT NULL,
    expected_parts    BIGINT NOT NULL,
    committed_parts   BIGINT NOT NULL,
    PRIMARY KEY (report_name, run_id)
);

CREATE TABLE active_reports (
    report_name   VARCHAR(100) PRIMARY KEY,
    active_run_id VARCHAR(100) NOT NULL
);

CREATE TABLE report_rows (
    run_id      VARCHAR(100) NOT NULL,
    group_key   VARCHAR(200) NOT NULL,
    count_value BIGINT NOT NULL,
    total_vnd   BIGINT NOT NULL,
    PRIMARY KEY (run_id, group_key)
);
~~~

Publication protocol:

~~~text
Transaction:
  ASSERT R42.status == VALIDATED
  ASSERT R42.committed_parts == R42.expected_parts
  ASSERT active_reports[report] == R41
  SET active_reports[report] = R42
COMMIT

Reader:
  PIN active_run_id once
  SELECT rows WHERE run_id = pinned_run_id
~~~

Switching the pointer needs **compare-and-set/transaction** in a real DB to avoid two competing publishers. A constraint on `run_id` **does not automatically prove** all partitions are present or totals are right.

### 11.3. Files and Object Stores: Staging and Immutable Manifests

~~~text
staging/R42/part-0000.tmp
staging/R42/part-0001.tmp
staging/R42/part-0002.tmp

verify size, checksum, row counts, source coverage
finalize immutable parts
write manifest-R42.json
atomically/conditionally publish active-manifest -> R42
~~~

Readers **must not** scan staging or grab every file prefixed R42. They must read the **committed** manifest and use only the URIs/bytes/revisions it references.

`Files.move(..., ATOMIC_MOVE)` works only under filesystem/provider conditions for **a single move operation**; it does not create a multi-file transaction or guarantee cross-system durability. On object stores, rename may be copy+delete; hence **immutable objects + conditional manifest/pointer publish** per provider consistency contracts is standard.

### 11.4. Directory Listing Is Not a Completion Signal

A consumer seeing only:

~~~text
R42/part-0000.csv
R42/part-0001.csv
~~~

cannot infer the job only had two parts—or that three parts are complete. A worker may be running slow or crashed before writing the third part. Even with strongly consistent directory listings, listing two files **does not prove** the expected count is two.

The manifest needs metadata such as **expected parts, winning attempts, hashes, source cut, rule/schema/reference versions, validation status, and output revision**. "The directory has been quiet for 30 seconds" is not a safe commit protocol.

### 11.5. Multiple Sinks Do Not Share a Transaction

If a job writes simultaneously to a data lake, a database, and an HTTP notification, one DB transaction does not cover the other systems. You may need:

- **Outbox/inbox with idempotent consumers** for notification events.
- **Versioned outputs at each sink** and metadata so consumers read the same epoch.
- **Transactional sinks** within engine/DB-supported scopes.
- **Compensating changes** or reconciliation when no shared transaction exists.

Never promise "atomic publication to every consumer across every system" unless a system-wide transaction/visibility protocol is defined and verified.

## 12. Batch, Micro-Batch, and Event-Time Windows

### 12.1. Batch Snapshots Have Finite Sources

In batch, a sensible organization:

~~~mermaid
flowchart TD
    A["Immutable source snapshot"] --> B["Compute partitions"]
    B --> C["Durable staging"]
    C --> D["Verify source coverage/count/sum"]
    D --> E{"All expected parts valid?"}
    E -->|No| F["Retry/fail; published version unchanged"]
    E -->|Yes| G["Commit winning attempts + manifest"]
    G --> H["Switch active report version"]
    H --> I["Reader sees complete snapshot"]
~~~

If 2/3 partitions staged properly, a worker can recompute just the third partition **without exposing the first two parts to consumers**. Staging serves internal recovery; the publication boundary serves reader consistency.

### 12.2. Micro-Batches Are Not Event-Time Windows

A 5-second micro-batch may contain events from 10:00, 10:01, and 10:04 UTC due to out-of-order arrivals. Publishing a completed micro-batch states only that **deliveries in this batch** have committed; it does not guarantee all records for the 10:00 window have arrived.

An event-time window can receive data across **multiple micro-batches** and change due to late events. If consumers require final per-minute KPIs, rely on window triggers, allowed lateness, and correction policies.

### 12.3. Incremental Aggregates by Revision

A report table may publish early:

~~~text
revision R1: A/day total=100000 status=PROVISIONAL
revision R2: A/day total=150000 status=PROVISIONAL
revision R3: A/day total=200000 status=FINAL
~~~

These are **three replacement total values**, not three revenue entries to sum to 450000. Readers must take the appropriate revision and pin snapshots if cross-group consistency is needed.

Conversely, if emitting **deltas**:

~~~text
changeId C01: A/day delta=+100000
changeId C02: A/day delta= +50000
changeId C03: A/day delta= +50000
~~~

readers must apply each change ID **at most once**. The output mode must be explicit—**snapshot/upsert** vs. **delta/changelog**—never mixed implicitly.

### 12.4. Event Time, Watermarks, and Final Publication

E03 occurred at 10:00:20 UTC; even if ingested at 10:03, it belongs to `minuteStartUtc=10:00`. Watermarks assist event-time progression but **do not prove zero late events remain**.

An output may be **final at checkpoint C42** yet be **superseded by a valid correction** under the contract. Therefore `FINAL` must accompany source cut, window policy, and revision scope rather than implicitly promising "never amended".

### 12.5. Session Windows Can Alter Group Identity

A late event can merge two old sessions into a single new session depending on the inactivity-gap policy. If old sessions were already published, you must **retract/supersede** them and **upsert the merged session**. Simply appending the new session causes consumers to count both old and new.

When reporting forbids provisional sessions, delay publication until completeness thresholds are met per policy; if a fast dashboard is needed, choose **versioned incremental publication** and accept corrections.

## 13. CDC UPDATE/DELETE and Business Change Boundaries

### 13.1. One Business Change Can Modify Two GroupKeys

Payment P1 at revision 1 belongs to **A/10:00, 50000 VND**. Revision 2 moves it to **B/10:01, 80000 VND**:

~~~text
Retract from A@10:00:
    count -= 1
    sum   -= 50000

Apply to B@10:01:
    count += 1
    sum   += 80000
~~~

If published as two independent rows, readers can see **A subtracted while B is not yet added**. This may be acceptable in a **changelog with revision/commit groups**, but wrong when readers are promised always-consistent snapshots. The publication unit must encompass **the full changes of one business operation**, or readers must materialize snapshots at commit markers.

### 13.2. One Logical Record May Span Multiple Physical Rows

"Per-record publication" must define the **logical record**. A funds transfer generates two debit/credit postings. A CDC UPDATE event generates retract-before and apply-after. Never publish individual physical rows as separate transactions if the contract requires **both sides to coexist**.

If the database supports it, use one transaction for all rows of the logical event. With changelogs, use a `changeGroupId` and commit marker so consumers accept the group only when all parts are present.

### 13.3. Identifiers Scoped to the Right Unit

| Identifier | Scope | Purpose |
| --- | --- | --- |
| `eventId` | One canonical event | Deduplicate repeated deliveries |
| `paymentId + businessRevision` | One business state/change | Order UPDATE/DELETE |
| `GroupKey + outputRevision` | One aggregate version | Upsert/retract |
| `runId + sourcePartitionId` | One logical input part | Select exactly one result |
| `runId + sourcePartitionId + attemptId` | One execution attempt | Audit/retry fencing |
| `manifestVersion` | One published snapshot | Reader version pinning/rollback |

Using `accountId + minute` as a dedup key for **individual payments** wrongly drops two legitimate transactions in the same group. Generating a fresh UUID on every retry of the same delta prevents sinks from recognizing duplicate effects.

### 13.4. Snapshot Replacement vs. Changelog

**Snapshot replacement:**

~~~text
R41: A=50000, B=0
R42: A=0, B=80000
~~~

Readers use **R42 only**, never adding R41 to R42.

**Changelog:**

~~~text
C101: A delta=-50000
C102: B delta=+80000
commitGroup=G42: both changes committed
~~~

Readers must apply each `changeId` exactly once and obey `commitGroup` if instantaneous snapshot consistency is needed. Two sequential HTTP requests do not automatically form a transaction across two rows.

## 14. Distributed Execution, Retries, and Stale Publishers

### 14.1. Two Attempts of One Source Partition

On coordinator timeout, attempt A may still be running when attempt B launches:

~~~text
Attempt A:
    part-002 -> staging/R42/part-002-A
    coordinator timeout

Attempt B:
    part-002 -> staging/R42/part-002-B
    coordinator receives success
~~~

If a reducer merges **both** as separate inputs, counts/sums **double**. Pick one `commit winner` with fencing, and ensure the manifest references only one output per logical source partition.

### 14.2. Partitions, Workers, and Output Parts Are Different Units

A run may have 100 input partitions, 8 workers, 25 output files after compaction, and **one final manifest**. Changing worker counts must not alter source identity or create two final outputs for the same partition. Compaction/merging must preserve counts/sums and grain.

### 14.3. Stragglers and Hot Keys

If 99/100 partitions finish while one hot partition takes 30 minutes:

- **Job-level:** delay publish until the last partition meets the contract.
- **Chunk-level:** let consumers see 99/100 finalized chunks, explicitly marked `PARTIAL`.
- **Record-level:** the stream keeps emitting, yet the full period cannot be marked `FINAL`.

Adding workers does not automatically speed up a hot key requiring single-owner/DB row locks. Two-stage pre-aggregation/merge can help if it preserves dedup and associative combination.

### 14.4. Rebalance and Fencing

Worker X may lose ownership while worker Y restores state and continues. If X wakes up after a timeout and writes output, it can overwrite newer versions. You need:

1. Ownership epoch/fencing tokens.
2. Sink conditional writes or epoch-checked commit winners.
3. Consistent restoration of state/source offsets/timers.
4. Stale writers rejected or excluded from manifests.
5. Reconciliation against source partitions and output revisions.

`synchronized` inside JVM X **does not** stop JVM Y from writing to the same sink.

### 14.5. Data Locality, Residency, and Read Permissions

Manifests should reference only durable output parts readable by designated consumers, with compatible ACLs, encryption, and retention. Across regions, publication must also consider network cost, consistency, and data residency. Never log sensitive financial payloads solely for debugging.

## 15. Trade-offs in Latency, Cost, and Memory

### 15.1. Counting Publications Is Not Counting Bytes Written

Let \(N\) be source rows and \(C\) be chunk size. Chunks for a partition with \(N_p\) records:

\[
chunks_p=\left\lceil\frac{N_p}{C}\right\rceil.
\]

- Record-level can require roughly output-record-count commits/publications.
- Chunk-level reduces commits to roughly the number of chunks.
- Job-level still must **write all parts in staging**, yet may need only **one active-pointer switch** to publish a version.

**Do not infer job-level writes O(1) bytes**—only the *publication metadata update* can be small.

### 15.2. Chunks Too Small or Too Large

With one million rows, one DB transaction per row carries heavy overhead. 1000-row chunks cut transactions to around 1000 if each chunk truly commits in one transaction.

Oversized chunks hold locks, memory, or WAL too long, causing timeouts, GC stalls, and costly replays. Size chunks by benchmarking **per-chunk latency, peak RAM, lock wait, WAL/IOPS, sink QPS, and p99**, never assuming bigger is better.

### 15.3. Job-Level Does Not Require Holding the Whole Job in Heap

You can stream inputs, write partials to disk/object storage/DB staging, and keep bounded metadata and aggregate state. Conceptual budget:

\[
M\approx M_\text{runtime}
+M_\text{input buffers}
+M_\text{aggregate state}
+M_\text{output buffers}
+M_\text{inflight queue}.
\]

Bounding queues by record count **does not bound bytes** if payloads are unbounded; enforce limits on record size, in-flight bytes, task concurrency, and staging storage.

### 15.4. Backpressure Is Needed at Every Boundary

Suppose source produces 12000 events/s while sink commits only 9000 events/s. Backlog grows by:

\[
12000-9000=3000\ \text{events/s},
\]

meaning **180000 events in one minute** under steady load. Increasing chunk size or switching to full-job **does not increase sink throughput**. Use bounded queues, source pause/pull, durable brokers/spools, batched I/O, retries with backoff+jitter, and monitor source lag/retention.

Never drop valid CAPTURED events and then publish an incomplete report as FINAL.

### 15.5. Keeping the Old Snapshot When a New Run Fails

With job-level publication, if R42 fails, **R41 can remain the active snapshot**. This protects consistency at the cost of **freshness**: dashboards must display version/as-of time clearly instead of implicitly pretending R41 is R42's data. R42 staging cleanup must be conditional, never deleting parts still referenced by retries, manifests, or readers.

## 16. Choosing Boundaries by Output Contract

### 16.1. Decision Tree

~~~mermaid
flowchart TD
    A["Pin output contract"] --> B{"Consumer accepts partials?"}
    B -->|No| C["Full-job/period snapshot or full-scope transaction"]
    B -->|Yes| D{"Needs near per-event latency?"}
    D -->|Yes| E["Record-level + stable ID + revision"]
    D -->|No| F["Chunk-level + atomic chunk commit"]
    C --> G["Staging + validate + active pointer"]
    E --> H["Idempotent upsert/changelog"]
    F --> I["Chunk ID + winner + completeness"]
    G --> J["Inject crashes, replay, and reconcile"]
    H --> J
    I --> J
    J --> K{"Correctness, latency, cost met?"}
    K -->|No| L["Adjust boundary/contract/sink"]
    K -->|Yes| M["Canary rollout + monitoring"]
~~~

First ask **what consumers are allowed to observe**, then decide how to flush/partition tasks. When a business change spans two consistent rows, "record-level" may mean a **logical transaction**, not individual physical rows.

### 16.2. Selection Matrix

| Scenario | Boundary to Evaluate First | Mandatory Verification |
| --- | --- | --- |
| Canonical append events with stable eventId | Record | Unique ID, replay, and durable commit |
| Real-time dashboard accepting provisional numbers | Record/Chunk | Provisional/final, upsert/retract |
| Sink requires batch writes, consumer accepts partials | Chunk | Atomic chunk commit, chunk identity |
| End-of-day revenue report | Full job | Source cut, all parts, reconciliation |
| Feature export for an ML training run | Full job | Immutable snapshot and manifest |
| CDC UPDATE moving from A to B | Transaction/commit group | Two-key consistency |
| Session window with early results | Record/chunk changelog | Retract/supersede sessions |
| Per-event HTTP notification | Logical record | Idempotency key, unknown commit |
| Multi-sink release | Versioned publication protocol | Cross-sink consistency/failure behavior |
| Large file export needing chunk resume | Chunk staging + job-level publish | Never expose staging as final |

**Boundaries can be combined**: process/checkpoint **by chunk** to save recovery time, while **publishing only at full job**. There is no conflict because the **durability/progress boundary** differs from the **visibility boundary**.

### 16.3. Step-by-Step Implementation Process

1. **Identify readers and output mode:** append, delta, upsert, snapshot; are partials permitted?
2. **Pin grain and source:** eventId, business revision, GroupKey, event time, currency, and source cut.
3. **Build sequential oracle:** reconcile per-group counts/sums before parallelizing.
4. **Choose logical publication unit:** record, chunk, or run; explicit identity and scope.
5. **Design staging:** prevent readers from accidentally seeing unpublished data.
6. **Design sink-matched atomic commits:** transactions, immutable parts/manifests, conditional pointers, fencing.
7. **Design retries:** duplicate events/attempts must not multiply effects; post-commit timeouts must not corrupt output.
8. **Define completeness:** expected logical partitions, source positions, counts/checksums, and error routing.
9. **Handle stateful corrections:** UPDATE/DELETE, late events, window/session merges.
10. **Define reader contract:** pin version, never scan staging, respect PROVISIONAL/FINAL.
11. **Set resource budgets:** in-flight bytes, chunk size, staging retention, sink QPS, source lag.
12. **Inject failures and canary:** crashes before/after commit, missing parts, stale writers, checksum mismatches; publish only when validation passes.

## 17. Testing, Invariants, and Observability

### 17.1. Invariants to Uphold

**Invariant 1 — Source accuracy:** `9 source records = 8 CAPTURED + 1 FAILED` in the sample dataset.

**Invariant 2 — Total accuracy:**

\[
\sum_{\text{canonical CAPTURED}}amountVnd
=\sum_{\text{final groups}}totalVnd=325000.
\]

**Invariant 3 — Per-key accuracy:** A/10:00=(2,150000), B/10:00=(2,110000), A/10:01=(2,50000), B/10:01=(2,15000). Checking only grand totals can miss misrouting between groups.

**Invariant 4 — Partials do not masquerade as final:** mid-job record/chunk outputs must carry scope/source cut/status markers.

**Invariant 5 — Idempotent record replay:** same eventId/payload produces no extra effect.

**Invariant 6 — Idempotent chunk replay:** same logical chunk has at most one committed result in a run.

**Invariant 7 — Consistent job snapshot:** readers pin one run/version; never mix R41 and R42 rows in one logical read.

**Invariant 8 — Complete source:** never publish a full run if expected source partitions/offsets are missing or out-of-policy validation failures exist.

**Invariant 9 — Recoverable source/state/sink:** crash after sink before ACK does not double-apply; crash before durable stage loses no event after replay.

**Invariant 10 — Proper output mode:** snapshots are not summed like deltas; deltas carry unique change IDs.

**Invariant 11 — Valid corrections:** UPDATE/DELETE/retractions obey revisions and consistent boundaries.

**Invariant 12 — Stable event time:** retries do not shift events into processing-time windows.

**Invariant 13 — Adequate retention:** sources, dedup ledgers, checkpoints, staging, and active/rollback versions are retained per RTO/replay policy.

**Invariant 14 — Bounded resources:** buffers, in-flight chunks, staging bytes, sink calls, and source lag have explicit limits.

### 17.2. Test Matrix

| Case | Expectation | Bug to Catch |
| --- | --- | --- |
| Crash after four source records | Record visible 4/260000 | Missing committed records |
| Same cut, chunk size 3 | Chunk visible 3/220000 | Incomplete chunk exposed |
| Same cut, full run | R42 not yet visible | Premature publication |
| Replay record from start | Final 8/325000 | Double record effect |
| Replay chunk from start | Final 8/325000, 3 chunks | Double partial output |
| Replay full run | Single R42, final 8/325000 | Duplicate versions |
| Chunk containing FAILED | Source chunk still completes | Confusing chunk size with CAPTURED count |
| Source missing one partition | Do not publish final | False completeness |
| Two attempts for same input partition | One winning commit | Double merge |
| One-to-many join | Fan-out per contract | Unintended fact duplication |
| Timeout after sink commit | Retry adds no effect | Unknown commit |
| Crash after staging before pointer | Old active version | Reader scanning staging |
| Pointer committed, client timeout | Retry no-op/conditional | Duplicate version write |
| Multi-query reader during publish | Single pinned run | Version skew |
| Snapshot revision R2 after R1 | Replace, do not sum | Double-reporting |
| CDC moves A to B | Consistent by revision | Half-correction |
| Late event in old window | Upsert/retract per policy | Wrongly grouped by processing time |
| Session merge | Supersede old sessions | Counting both old and new |
| Rebalance old/new writer | Valid epoch/fencing | Stale overwrite |
| Many chunks in-flight | Bounded memory/bytes | OOM |
| Sink slower than source | Observable backpressure and lag | Unbounded backlog |
| Part file checksum failure | Do not publish final | Manifest pointing to bad output |
| Staging cleanup | Does not delete active parts | Reader fails post-publish |
| FINAL without clear source cut | Reject/warn | Unauditable |

### 17.3. Fault-Injection Testing Procedure

1. Pin snapshot `S1` containing nine records, along with schema/rule/reference versions.
2. Generate sequential oracle from canonical events.
3. For each publication mode, inject crashes after **0, 2, 4, 8, 9** source records.
4. Inspect **visible rows and status before retrying**.
5. Reprocess the same source snapshot multiple times; output must not multiply.
6. Inject timeouts after durable sink writes but before ACK; idempotency preserves count/sum.
7. Run two task attempts for the same input part concurrently; only one attempt wins.
8. Omit a part or corrupt a checksum; the job must not flip the active pointer.
9. Inject a CDC correction shifting two groups; verify commit/retract/revision.
10. Have a reader pin R41 while the publisher flips to R42; the reader must not mix both versions.
11. Rebalance keyed owners; verify fencing and checkpoint/source positions.
12. Measure latency, resources, lag, and reconcile by eventId/GroupKey/outputVersion before go-live.

**Stress tests do not prove atomicity merely by "seeing no errors".** Actively inject faults across **durable write -> validation -> commit -> visible pointer -> ACK**.

### 17.4. Operational Metrics

| Metric | What It Reveals |
| --- | --- |
| `records_in/accepted/filtered/quarantined` | Input/routing scope |
| `expected_partitions/committed_partitions` | Whether the run is complete |
| `source_cut / output_revision` | Which data the report represents |
| `staging_bytes/staging_age` | Staging cost and leftover garbage |
| `published_run_id/published_at` | Active version and freshness |
| `publication_status/completeness` | PARTIAL vs. FINAL |
| `record_commit_latency` | Record-level latency |
| `chunk_commit_duration/chunk_size` | Chunk-level performance |
| `job_end_to_publish_latency` | Validation and release delay |
| `manifest_validation_failures` | Missing/corrupt parts |
| `duplicate_attempts/fencing_rejections` | Retries/ownership |
| `dedup_hits/business_revision_conflicts` | Replays/corrections |
| `sink_timeout_after_write` | Ambiguous outcomes |
| `source_lag/queue_bytes/inflight_chunks` | Backpressure |
| `heap_peak/RSS/GC/spill_bytes` | Resource budget |
| `reconciliation_mismatch_by_group` | Silent KPI mismatches |
| `reader_version_skew` | Mixed-version reads |

Do not log full payment payloads unnecessarily; log only protected IDs, run/partition/attempt/offset, and verification metadata under access controls.

## 18. Practice Exercises and Summary

**Exercise 1 — Crash cut.** Processed E01=100000, E02=70000, E03=50000, E04=40000, then crashed. How much has record-level published?

**Answer:** 4 CAPTURED, **260000 VND**, assuming each effect record committed and became visible.

**Exercise 2 — Chunk size.** Same crash after E04, chunk size=3 source records. How much has chunk-level published?

**Answer:** Only the first chunk E01–E03: 3 CAPTURED, **220000 VND**. E04 belongs to an incomplete chunk.

**Exercise 3 — Full job.** R42 requires all 9 source records, crashing at position 4. Can R42 be treated as FINAL?

**Answer:** No. Readers still see R41 or no new snapshot from run R42.

**Exercise 4 — Partial source.** 9/10 expected source partitions finished; one worker lost its heartbeat. May the full job publish?

**Answer:** No. You must complete/recover the missing partition or follow an explicitly labeled partial-reporting policy.

**Exercise 5 — Duplicate attempts.** Two workers both write output for part-002 after a retry. Is a reducer summing both valid?

**Answer:** No. You must choose **one committed attempt** per logical source partition.

**Exercise 6 — Snapshot vs delta.** A dashboard holds three A/day totals R1=100000, R2=150000, R3=200000. Should they be summed to 450000?

**Answer:** Not when they are **replacement totals**; select the latest valid revision, e.g., 200000.

**Exercise 7 — Delta retry.** ChangeId C01 carrying +100000 is sent twice. How many times should the consumer apply it?

**Answer:** Once via an idempotency ledger, not summing to 200000.

**Exercise 8 — Atomic chunk.** 1000 rows written across 10 auto-committing requests. Is there atomic publication for the whole chunk?

**Answer:** No. Readers can see the initial rows before all 1000 complete.

**Exercise 9 — Directory listing.** A folder contains 2 files; is that enough to prove it holds the run's full output?

**Answer:** No. You need expected parts, a manifest/commit marker, and validation.

**Exercise 10 — Pinning versions.** A reader fetches R41 for query A, then re-fetches R42 for query B. What is the risk?

**Answer:** **Version skew**. Pin one run for the entire logical report read.

**Exercise 11 — CDC.** P1 moves from A/10:00 50000 to B/10:01 80000. If it crashes right after retracting from A, what happens?

**Answer:** Readers see a **half-updated** state; you need a transaction, changelog commit group, or versioned snapshot.

**Exercise 12 — Window time.** An event occurred at 10:00 but ran in a micro-batch at 10:03. Which group is right?

**Answer:** 10:00 if the KPI groups by event time. Micro-batches do not alter event time.

**Exercise 13 — Session merge.** A late event merges two previously published sessions. Can the two old sessions and the new one all remain as final?

**Answer:** Not if the contract requires the true final session set. You must retract/supersede the old sessions.

**Exercise 14 — Atomic move.** Does `ATOMIC_MOVE` on one file automatically commit 20 files and DB rows atomically?

**Answer:** No. A move is scoped to filesystem rules, not a cross-system transaction.

**Exercise 15 — Backpressure.** Source emits 12000 events/s, sink commits 9000 events/s. How large does the backlog grow after 60 seconds?

**Answer:** **180000 events** if load and capacity stay constant.

**Exercise 16 — Staging.** Chunk outputs were written, yet job validation failed. May readers scan staging to build a FINAL report?

**Answer:** No. The publication boundary was not reached; retain the previous active version.

**Exercise 17 — Per-key accuracy.** A should be 200000 and B should be 125000. If results give A=190000, B=135000, the grand total is still 325000. Does it pass?

**Answer:** No. There is a **grouping** bug. Compare each GroupKey and input identity.

**Exercise 18 — Combining boundaries.** End-of-day settlement requires a full snapshot, while workers want to checkpoint every 10000 records. Is there a conflict?

**Answer:** No. You can **checkpoint/stage by chunk** while **publishing by full job** after validation.

---

**Remember:** **Publication boundary** is the moment **readers are allowed to use a result**—not when code finishes computing, buffers flush, or offsets ACK. Choose **per-record** when incremental data is accepted and ID/idempotency exists; choose **per-chunk** when chunk-level partials are accepted and atomic chunk commits exist; choose **full-job** when complete snapshots are required via **source cut -> staging -> validation -> commit winner -> manifest/version pointer -> publication**. Whichever you choose, handle replays, UPDATE/DELETE, late events, distributed ownership, backpressure, and reconciliation so **visible data is accurate per contract**.
