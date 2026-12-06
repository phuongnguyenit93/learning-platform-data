# Choosing Chunk Size and Transaction Boundaries

> **Chapter:** Batch Processing  
> **Module:** DATA_PROCESSING  
> **Objective:** Choose processing *chunk* sizes based on cost, memory, database limits, and recovery requirements; define *transaction boundaries* aligned with output data and progress positions; use Java Collections and the Stream API to perform batch normalization, filtering, dedup, grouping, and aggregation without dropping or double-counting data.

A pipeline ingesting 120,000 payment transactions can perform **one transaction per record**, **one transaction per 500 records**, or **one transaction for the entire file**. The expected business outcome may be the same, yet speed, memory footprint, lock duration, rollback cost, and rework after failure differ drastically.

Both choices must be designed together, yet **are not the same concept**:

- **Chunk size:** How many records, how many bytes, or how long is batched together for one compute or write wave?
- **Transaction boundary:** Exactly which changes must succeed or fail together, and when can the source be acknowledged as safely processed?

A 500-record chunk can be written using **one transaction**, **multiple transactions**, or to a sink without traditional transactions. Therefore, you cannot conclude that "chunkSize=500" means all 500 records are committed atomically.

## 1. Distinguishing Chunk, Batch, Transaction, Checkpoint, and Commit

| Term | Definition in Pipeline | Example |
| --- | --- | --- |
| Batch/job | Finite input dataset with defined scope | Payment file for November 29 |
| Chunk | Small slice fed into processing per iteration or unit of work | 500 lines, up to 8 MiB |
| Transaction | Unit of durable changes that commit or roll back together in a transactional system | Writing output + writing cursor in one DB transaction |
| Checkpoint | Consistent snapshot of state and progress for recovery | Aggregation state and next source offset |
| Source cursor | Position of processed data under source semantics | File + nextRowIndex, or topic + partition + nextOffset |
| Publish boundary | When a data revision is considered ready for consumers | Switching report pointer from R3 to R4 |
| Idempotency key | Key identifying one logical effect so retries add no extra effect | `(inputSnapshot, chunkId)` or `(revision, eventId)` |

**Chunk** primarily governs how work and resources are bounded; **transaction** governs atomicity of changes; **checkpoint/cursor** governs where recovery can resume; **publish** governs when results become visible externally.

For instance, a job has 100 chunks, and each writes successfully into its own staging area. That does not mean **the whole report is published**. You may need to verify all 100 chunks before switching the report to the new revision.

## 2. Why Avoid Chunks That Are Too Small or Too Large?

| Size | Pros | Risks |
| --- | --- | --- |
| One transaction per record | Tiny failure boundary; minimal rollback work | Huge number of commits, round trips, and coordination cost |
| Small chunk | Easy to bound memory/lock time; failures affect few rows | Higher commit, network, and scheduler overhead |
| Medium chunk | Balances overhead and recovery cost | Must tune using real size and duration distributions |
| Very large chunk | Exploits bulk operations, fewer commits | High RAM, lock duration, transaction log, rollback/retry, timeouts |
| Entire batch in one transaction | Can be atomic within one DB if supported | Hard to scale; risks long locks and exceeding transaction limits |

There is no universal optimal size like "always 1,000 rows" for every system. A 200-byte CSV line and a JSON payload carrying a 5 MiB image cannot share a row-count cap without considering memory.

**Practical chunk sizing considers simultaneously:** record count, total bytes, processing duration, SQL statement limits, sink load capacity, state size, concurrent chunks, and rollback cost.

## 3. A Cost Model for Choosing a Starting Point

Suppose a batch has \(N\) rows, each row takes \(t_r\) seconds to process, each commit incurs about \(t_c\) seconds of fixed overhead, and each chunk has \(B\) rows.

A simple sequential model:

\[
T(B) \approx N \times t_r + \left\lceil\frac{N}{B}\right\rceil t_c.
\]

This model is **only** a starting point. It does not capture sink throughput varying with batch size, lock contention, garbage collection, retries, serialization, network, concurrent workers, or commit time growing with write volume.

### Idealized Cost Calculation Example

Suppose:

- \(N=120{,}000\) rows.
- \(t_r=0.4\ \text{ms/row}\).
- \(t_c=20\ \text{ms/commit}\).
- Each parsed row has a temporary footprint of 16 KiB.
- Execution is sequential, error-free, and ignores auxiliary memory overhead.

| Chunk B | Commits | Compute Time | Commit Overhead | Ideal Total | Temp Data per Chunk |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 2,400 | 48.0 s | 48.0 s | 96.0 s | ~0.78 MiB |
| 500 | 240 | 48.0 s | 4.8 s | 52.8 s | ~7.81 MiB |
| 2,000 | 60 | 48.0 s | 1.2 s | 49.2 s | ~31.25 MiB |
| 10,000 | 12 | 48.0 s | 0.24 s | 48.24 s | ~156.25 MiB |

These numbers show that as chunks grow, fixed overhead drops, yet **diminishing returns set in**: jumping from 500 to 2,000 saves only 3.6 s in the model while quadrupling temporary buffer size.

A real system can **reverse this conclusion** if oversized transactions trigger timeouts, GC flushes, lock waits, or failures forcing thousands of rows to rerun.

### Selecting a Verifiable Memory Cap

If the budget dedicated to active chunks is **20 MiB**, each row averages 16 KiB, and **two chunks run concurrently**, the average-based upper limit is roughly:

\[
B \leq \left\lfloor
\frac{20\times1024}{2\times16}
\right\rfloor=640\text{ rows}.
\]

A 500-row chunk uses ~15.63 MiB for **two buffers**, within the assumed budget; a 2,000-row chunk far exceeds it. Yet this is only an **average** estimate, omitting Maps/HashMaps, JSON decoders, object overhead, JDBC drivers, transaction logs, skew, and oversized records. In practice add headroom and cap by bytes, not row count alone.

**Pragmatic conclusion:** Use calculations as a baseline, then benchmark multiple sizes on representative data; pick a size in the stable plateau rather than chasing the single fastest run.

## 4. Transaction Boundaries Are Dictated by Data Invariants

A transaction should encompass changes that **must not exist independently** under the business contract.

For example, a system receiving a payment chunk must:

1. Write or update normalized records by `eventId`.
2. Record `DUPLICATE`/`INVALID` decisions for rows not applied.
3. Update relevant aggregates or staging if the design updates directly.
4. Record that the source chunk/cursor was safely processed.
5. Ensure every required piece of the same **commit boundary** succeeds together.

If step 4 commits before step 1, a crash can cause the system to **skip unsaved payments**. If step 1 commits while step 4 does not, messages redeliver and may be double-counted unless idempotent.

A strong pattern when source progress and results live in **one relational database**:

~~~text
BEGIN TRANSACTION
  upsert accepted events by stable event key
  write quarantine/decisions with stable row keys
  update affected aggregates or staging rows
  record processed chunk / next input cursor
COMMIT
~~~

This is a **logical diagram**, not exact SQL syntax for every database. If the source is a broker and the sink is a separate database, you cannot automatically include the broker offset inside the DB transaction and treat them as atomic. There you need idempotent writes, outbox/inbox, appropriate transactional integration, or framework-supported checkpoint/commit protocols.

### Three Questions to Test Transaction Boundaries

- If a crash hits right **before** COMMIT, are all effects of the chunk absent?
- If a crash hits right **after** COMMIT before receiving ACK, will a retry add any extra effect?
- If an external sink fails after DB COMMIT, is there a way to deliver the effect without losing or duplicating it?

A design unable to answer all three lacks a complete recovery protocol.

## 5. Per-Chunk Transactions Do Not Mean Whole-Batch Transactions

With 100 chunks, you can choose:

**Option A — Commit per chunk and publish incrementally.** Suits outputs that allow progressive visibility or versioned/provisional states. Downside: consumers may see incomplete reports if they do not distinguish finalized vs. partial.

**Option B — Commit per chunk to staging, then publish one revision after validation.** Suits reports requiring whole-batch consistency. Staging outputs are durably persisted piecewise to avoid full reruns, yet users still see the prior version until publication criteria pass.

**Option C — One single transaction for the whole batch.** Suitable only when volume, DB, and contention permit. For large batches, rollbacks/retries and massive logs make this unsafe.

~~~mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Split into bounded chunks"]
    B --> C["Process chunk"]
    C --> D["Transaction: output + progress"]
    D --> E["Staging revision"]
    E --> F{"All chunks present & validation PASS?"}
    F -- "No" --> G["Retry / quarantine / stop"]
    F -- "Yes" --> H["Publish revision atomically"]
~~~

**Scoped atomicity:** A chunk transaction does not cover whole-job publication. Conversely, atomically swapping a report pointer does not prove underlying staging chunks are complete without a quality gate.

## 6. Chunk by Record Count, Bytes, Time, or Key?

| Chunking Policy | Example | Best Suited For | Caveats |
| --- | --- | --- | --- |
| Record count | Max 500 rows | Relatively uniform records | Unusually huge records |
| Byte size | Max 8 MiB canonical data | Variable-size JSON payloads | Object/driver overhead may exceed raw bytes |
| Time | Close after at most 1 second | Latency-sensitive micro-batches | Size fluctuates with load |
| Hybrid caps | 500 rows **or** 8 MiB **or** 1 second | Real production pipelines | Needs flush policy when source goes idle |
| Business key | Keep all rows of one `orderId` in one unit | Needs full aggregate computation | Hot keys / giant orders exceeding limits |
| Partition and range | `(partition, startOffset, endOffset)` | Position-based checkpoint/replay | Partition split/rebalance must keep order and ownership |

**Every chunk need not hold the same row count.** The final chunk may hold 1 row. A single huge row can exceed byte limits; handle it explicitly (stream decode, reject/quarantine, store reference) rather than silently dropping or blowing up RAM.

### Chunks Must Not Split an Atomic Business Unit

If an order has a header and 20 order lines, a "500 rows per chunk" rule could put the header in chunk 1 and half the lines in chunk 2. Publishing each chunk independently as a **completed order** exposes orders with missing lines.

Handling depends on the model:

- Group and write by **`orderId`** if an entire order must be atomic and is small enough.
- Write individual lines idempotently to staging, marking an **order complete** only when all lines arrive per manifest/count.
- Use transactions or commit markers at the aggregate level when business boundaries demand it.
- If a single key is huge, split into sub-chunks while maintaining a **finalization barrier** for the business unit.

Never choose chunking purely for throughput when it violates output consistency requirements.

## 7. Distinguishing "Read," "Processed," "Committed," and "Published"

With a 10-row file source, a job might stand at:

~~~text
nextReadIndex = 10
nextProcessedIndex = 9
nextDurablyCommittedIndex = 6
publishedRevision = R2
stagingRevision = R3
~~~

This means the entire source may have been read, yet recovery can **safely resume only from index 6** if downstream snapshots/state and sinks are uncommitted. "Finished reading" must never be conflated with "batch complete."

For partitioned logs, store positions per `(topic, partition)`; **offset 100 on partition A is incomparable to offset 80 on partition B**. Some APIs track last processed offset while others track next offset; define and apply one convention consistently.

For files, store the **input snapshot ID/checksum**. If a file is overwritten between runs, row cursor 500 no longer points to the same record; resuming by line number without verifying the snapshot risks skipping or duplicating data.

Chunk metadata should include:

~~~text
inputSnapshotId
batchId
chunkId
sourceRangeStartInclusive
sourceRangeEndExclusive
ruleVersion
schemaVersion
referenceSnapshotId
attemptId
transactionCommitId
status: PLANNED / STAGED / COMMITTED / VALIDATED
outputRevision
~~~

**`attemptId`** changes on retry; **`chunkId`** and source bounds stay constant for the same logical unit of work. Do not use `attemptId` as a unique output key if the goal is preventing double writes on retry.

## 8. Designing Retryable Processing Units

A chunk should be identified by **immutable source range** and **processing version**, not by when a worker started:

\[
\mathrm{ChunkKey}=(\mathrm{snapshotId},\mathrm{start},\mathrm{end},\mathrm{ruleVersion}).
\]

Here the source interval is **[start, end)**, inclusive of start and exclusive of end. For instance, the first chunk covers indexes 0–2 as `[0,3)`; the next is `[3,6)`. These bounds prevent a row from landing in two chunks.

### Minimum Requirements

1. **Stable identity:** Chunk keeps a consistent key across all retries.
2. **Deterministic input:** Same key points to the same snapshot/source range.
3. **Idempotent effect:** Committing a chunk twice across attempts produces only one logical effect.
4. **Durable decisions:** Accepted, legitimately filtered, duplicate, and invalid rows all have traceable outcomes.
5. **Consistent progress:** Resume cursor advances only after mandatory effects are durable.
6. **Observable status:** Visibility into planned, running, staged, committed, or failed chunks.
7. **Recovery policy:** On mid-chunk failure, either roll back completely or identify exactly what committed.

If a chunk executes multiple smaller transactions, a **`chunkDone=true`** flag is written only after proving every sub-transaction succeeded. On retry, know which sub-units committed or ensure safe redo via upsert/idempotency.

## 9. Fixture for Verifying Chunk Boundaries

Consider a frozen source of **10 rows**, processed sequentially with chunk size **3**. Here each `eventId` is unique within this source scope; products A/B; currency USD. Only sum valid, unique **`PAID`** events.

| Row | eventId | product | amountText | status | Classification |
| ---: | --- | --- | --- | --- | --- |
| 1 | E01 | A | 100.00 | PAID | ACCEPT |
| 2 | E02 | B | 40.00 | PAID | ACCEPT |
| 3 | E03 | A | 80.00 | PENDING | FILTER |
| 4 | E04 | A | 50.00 | PAID | ACCEPT |
| 5 | E02 | B | 40.00 | PAID | DUPLICATE |
| 6 | E05 | B | 30.00 | PAID | ACCEPT |
| 7 | E06 | A | abc | PAID | INVALID |
| 8 | E07 | A | 20.00 | PAID | ACCEPT |
| 9 | E08 | B | 60.00 | PAID | ACCEPT |
| 10 | E09 | A | 10.00 | PAID | ACCEPT |

Chunks using **0-based indexing**:

| chunkId | Source Range `[start,end)` | Human Row Numbers | Outcome |
| --- | --- | --- | --- |
| C0 | `[0,3)` | 1, 2, 3 | 2 ACCEPT, 1 FILTER |
| C1 | `[3,6)` | 4, 5, 6 | 2 ACCEPT, 1 DUPLICATE |
| C2 | `[6,9)` | 7, 8, 9 | 2 ACCEPT, 1 INVALID |
| C3 | `[9,10)` | 10 | 1 ACCEPT |

**Reconciliation:** 10 raw = 7 ACCEPT + 1 FILTER + 1 DUPLICATE + 1 INVALID.

Revenue totals from ACCEPT rows:

\[
\mathrm{total}(A)=100+50+20+10=180.00\ \mathrm{USD}.
\]

\[
\mathrm{total}(B)=40+30+60=130.00\ \mathrm{USD}.
\]

\[
\mathrm{grandTotal}=310.00\ \mathrm{USD}.
\]

Row E02 in chunk C1 is a replay of E02 in C0. If dedup state were reset at **each chunk**, E02 in C1 would be counted twice, raising B to 170.00 and grand total to 350.00. Thus **chunk boundaries are not automatically event uniqueness boundaries**.

Invalid row E06 must be recorded in a source-keyed quarantine branch, yet can still count as **policy-resolved** when chunk C2 commits. It is never added to revenue.

## 10. Java 17: Simulating Chunk Commits and Crash Recovery

The example uses three Java Collections structures:

- **`seen`**: Map `eventId` → accepted canonical payload per schema; blocks cross-chunk replays.
- **`totals`**: Map `productId` → materialized `PAID` monetary total.
- **`quarantine`**: List referencing invalid rows for reconciliation; production should use a durable table or queue.
- **`nextIndex`**: Read continuation boundary on snapshot per `[start,end)`.

The program builds a **new state** from the committed one, swapping the state reference only upon finishing the chunk. This is an **in-RAM atomicity simulation**, not a database transaction or durable checkpoint. It demonstrates why related changes must be bound to the **same commit boundary**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Stream;

public class BatchChunkBoundaryDemo {
    enum Status { PAID, PENDING }

    record RawRow(
        int rowNumber, String eventId, String productId,
        String amountText, String statusText
    ) {}

    record Payment(
        String eventId, String productId,
        BigDecimal amount, Status status
    ) {}

    record State(
        Map<String, Payment> seen,
        Map<String, BigDecimal> totals,
        List<String> quarantine,
        int nextIndex,
        long accepted, long filtered,
        long invalid, long replay
    ) {
        State {
            seen = Map.copyOf(seen);
            totals = Map.copyOf(totals);
            quarantine = List.copyOf(quarantine);
        }

        static State empty() {
            return new State(
                Map.of(), Map.of(), List.of(),
                0, 0, 0, 0, 0
            );
        }
    }

    static String required(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing field");
        }
        return text.trim();
    }

    static Payment normalize(RawRow raw) {
        String id = required(raw.eventId());
        String product = required(raw.productId());
        if (!Set.of("A", "B").contains(product)) {
            throw new IllegalArgumentException("Unknown product");
        }

        BigDecimal amount = new BigDecimal(
            required(raw.amountText())
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        Status status = Status.valueOf(
            required(raw.statusText())
                .toUpperCase(Locale.ROOT)
        );
        return new Payment(id, product, amount, status);
    }

    static final class Engine {
        private State committed = State.empty();

        State current() {
            return committed;
        }

        void processChunk(
                List<RawRow> input,
                int chunkSize,
                boolean crashBeforeCommit) {
            if (chunkSize <= 0) {
                throw new IllegalArgumentException("chunkSize <= 0");
            }
            int start = committed.nextIndex();
            if (start >= input.size()) {
                return;
            }
            int end = Math.min(input.size(), start + chunkSize);

            // Build copy without mutating committed state yet.
            Map<String, Payment> seen =
                new LinkedHashMap<>(committed.seen());
            Map<String, BigDecimal> totals =
                new HashMap<>(committed.totals());
            List<String> quarantine =
                new ArrayList<>(committed.quarantine());

            long accepted = committed.accepted();
            long filtered = committed.filtered();
            long invalid = committed.invalid();
            long replay = committed.replay();

            for (int i = start; i < end; i++) {
                RawRow raw = input.get(i);
                Payment payment;
                try {
                    payment = normalize(raw);
                } catch (IllegalArgumentException
                         | ArithmeticException ex) {
                    // Demo stores only row ref and bounded reason.
                    quarantine.add(
                        "row " + raw.rowNumber() + ":INVALID_INPUT"
                    );
                    invalid++;
                    continue;
                }

                Payment first = seen.putIfAbsent(
                    payment.eventId(), payment
                );
                if (first != null) {
                    if (!first.equals(payment)) {
                        throw new IllegalStateException(
                            "CONFLICT_EVENT_ID: "
                            + payment.eventId()
                        );
                    }
                    replay++;
                    continue;
                }

                if (payment.status() == Status.PENDING) {
                    filtered++;
                } else {
                    accepted++;
                    totals.merge(
                        payment.productId(),
                        payment.amount(),
                        BigDecimal::add
                    );
                }
            }

            State candidate = new State(
                seen, totals, quarantine, end,
                accepted, filtered, invalid, replay
            );

            // Simulate crash after compute but before commit.
            if (crashBeforeCommit) {
                throw new IllegalStateException(
                    "SIMULATED_CRASH_BEFORE_COMMIT"
                );
            }

            // Only now consider the whole chunk committed
            // in the RAM model: state + cursor advance together.
            committed = candidate;
        }
    }

    static RawRow row(
        int num, String id, String product,
        String amount, String status
    ) {
        return new RawRow(num, id, product, amount, status);
    }

    public static void main(String[] args) {
        List<RawRow> input = List.of(
            row(1, "E01", "A", "100.00", "PAID"),
            row(2, "E02", "B", "40.00", "PAID"),
            row(3, "E03", "A", "80.00", "PENDING"),
            row(4, "E04", "A", "50.00", "PAID"),
            row(5, "E02", "B", "40.00", "PAID"),
            row(6, "E05", "B", "30.00", "PAID"),
            row(7, "E06", "A", "abc", "PAID"),
            row(8, "E07", "A", "20.00", "PAID"),
            row(9, "E08", "B", "60.00", "PAID"),
            row(10, "E09", "A", "10.00", "PAID")
        );

        int chunkSize = 3;

        // Continuous baseline run as reference result.
        Engine baseline = new Engine();
        while (baseline.current().nextIndex() < input.size()) {
            baseline.processChunk(input, chunkSize, false);
        }

        // Run crashing right before committing chunk C1.
        Engine recovering = new Engine();
        recovering.processChunk(input, chunkSize, false);
        State checkpoint = recovering.current();

        boolean crashObserved = false;
        try {
            recovering.processChunk(input, chunkSize, true);
        } catch (IllegalStateException ex) {
            if (!"SIMULATED_CRASH_BEFORE_COMMIT".equals(
                    ex.getMessage())) {
                throw ex;
            }
            crashObserved = true;
        }

        if (!crashObserved
                || !checkpoint.equals(recovering.current())) {
            throw new AssertionError(
                "Crash leaked uncommitted state"
            );
        }

        // Retry same chunk C1 then finish remaining chunks.
        while (recovering.current().nextIndex() < input.size()) {
            recovering.processChunk(input, chunkSize, false);
        }

        State end = recovering.current();
        if (!baseline.current().equals(end)) {
            throw new AssertionError(
                "Recovery state differs from baseline"
            );
        }

        // Stream API aggregating from committed snapshot.
        long classified = Stream.of(
            end.accepted(), end.filtered(),
            end.invalid(), end.replay()
        ).mapToLong(Long::longValue).sum();

        BigDecimal grandTotal = end.totals().values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (classified != input.size()
                || end.accepted() != 7
                || end.filtered() != 1
                || end.invalid() != 1
                || end.replay() != 1
                || grandTotal.compareTo(
                    new BigDecimal("310.00")
                ) != 0) {
            throw new AssertionError(
                "Accounting invariant failed"
            );
        }

        System.out.println("raw=" + input.size());
        System.out.println(
            "accepted=" + end.accepted()
            + ", filtered=" + end.filtered()
            + ", invalid=" + end.invalid()
            + ", replay=" + end.replay()
        );
        System.out.println(
            "totals=" + new TreeMap<>(end.totals())
        );
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("nextIndex=" + end.nextIndex());
        System.out.println(
            "quarantine=" + end.quarantine()
        );
        System.out.println("recoveryMatches=true");
    }
}
~~~

Expected primary output:

~~~text
raw=10
accepted=7, filtered=1, invalid=1, replay=1
totals={A=180.00, B=130.00}
grandTotal=310.00
nextIndex=10
quarantine=[row 7:INVALID_INPUT]
recoveryMatches=true
~~~

### Why Does the Example Use a Loop and State Copies?

- **Sequential loop:** Must preserve source row/offset order and dedup state. Do not use `parallelStream` with an unsynchronized shared `HashMap` to update `seen` and `nextIndex`.
- **Build candidate before commit:** All chunk outputs become committed only once `candidate` is complete. Crashes beforehand neither advance the cursor nor inflate totals.
- **Cross-chunk dedup state:** Replay E02 in C1 is caught via `seen` from C0, preventing an extra 40.00.
- **Invalid/filtered rows still count toward progress:** They have explicit policy decisions rather than disappearing silently.
- **Stream API post-commit:** Suits checking invariants and computing totals over a stable snapshot.
- **Comparing baseline and recovery:** Given the same input snapshot, retrying a failed chunk must yield the exact same end state.

**Intentional limitations:** Copying the full Map on each chunk costs CPU/RAM purely to simulate atomicity. A real system should use database transactions or state stores/checkpoints with proper guarantees instead of copying full historical state every time. The `committed` state name in the example represents **in-RAM commitment only**, excluding fsync, broker acknowledgment, or external sinks. Likewise, catching expected data errors must never mean catching all system errors and marking them INVALID.

## 11. From Java Demo to Database Transactions

In a relational DB, a logical design might include these tables:

~~~text
input_decisions:
  primary key (input_snapshot_id, source_row_key)
  event_id, route, reason, algorithm_version

seen_events:
  primary key (source_namespace, event_id)
  canonical_payload_reference, first_seen_at

payment_aggregates:
  primary key (output_revision, product_id)
  total_amount

processed_chunks:
  primary key (input_snapshot_id, rule_version, chunk_id)
  start_index, end_index, status, committed_at
~~~

With a transactional DB, you can execute these steps **inside one chunk transaction**:

~~~sql
BEGIN;

-- Check/lock chunk key to prevent two workers committing concurrently.
-- Write per-source-row decisions under a unique key.
-- Write business effects per event identity via valid upsert.
-- Update aggregates from newly confirmed events.
-- Write processed_chunks with committed end_index.

COMMIT;
~~~

This is SQL pseudocode; idempotent upsert syntax, row locks, isolation levels, and conflict handling depend on the engine. **What matters is unique constraints and transaction boundaries**, not the table names.

### Race Between Two Workers

Two workers might execute chunk C1 simultaneously due to lease expiration or parallel retry:

1. Worker A reads that C1 is uncommitted.
2. Worker B also reads that C1 is uncommitted.
3. Both attempt to increment aggregates.

Simply checking a flag with SELECT followed by an unguarded UPDATE can **double-count**. Use unique constraints/chunk ownership/fencing or turn increments into upserts on logical keys; never rely on "the scheduler surely runs only one worker."

### Limits of Transaction Isolation

Even when each chunk commits atomically, if two chunks update the same aggregate concurrently, lost updates or write skew can occur depending on the database and isolation level. Use locked atomic updates, optimistic version locking, per-key serialization, or rebuild aggregates from committed fact tables.

**Do not assume `READ COMMITTED` suffices for every read-modify-write.** Verify engine behavior and real concurrency races.

## 12. When Source and Sink Do Not Share a Transaction

A common case: the source is a message broker and the sink is a database. Failure can happen at any point:

| DB State | Source Ack State | What Happens on Crash |
| --- | --- | --- |
| Uncommitted | Unacked | Retry, typically reprocessable |
| Committed | Unacked | Message redelivered; needs idempotent sink |
| Uncommitted | Acked | **Risk of data loss** |
| Committed | Acked | Correct if all required effects are guaranteed |

Thus, a practical option under **at-least-once delivery** is writing idempotently to the DB first, then acking the source. If the ack fails, the message replays, while unique constraints, state versions, or output idempotency keys block duplicate effects.

This does not automatically guarantee end-to-end exactly-once: external APIs, emails, file writes, or multi-DB updates require additional mechanisms.

### Outbox for Side Effects to External Systems

If a chunk writes to a DB and must emit downstream notifications/events, use a **transactional outbox**:

~~~text
BEGIN DB TRANSACTION
  write payment decision/state
  write outbox row with stable idempotency key
  write committed progress/chunk record
COMMIT

separate publisher:
  read outbox rows
  send downstream (may retry)
  mark delivery status after confirmed delivery
~~~

The outbox prevents committed business state from losing its downstream message if a crash happens right after commit. Yet the publisher may emit duplicates if it crashes after sending and before marking delivered; downstream consumers still need idempotency.

**Do not put HTTP calls inside a long-held DB transaction** hoping for cross-system atomicity. A network timeout leaves it ambiguous whether the external party succeeded. An `operationId`-keyed idempotency protocol and outbox address this ambiguity.

## 13. Parallel Chunks: Never Advance the Cursor Over Gaps

A batch job can slice a source snapshot into disjoint ranges:

~~~text
C0 = [0,100)
C1 = [100,200)
C2 = [200,300)
C3 = [300,400)
~~~

Four workers run concurrently. Suppose C0, C2, and C3 commit while C1 is still failing. Taking **`max committed end = 400`** as the next cursor would restart at 400 and **skip `[100,200)`**.

Instead, persist commit status per chunk:

| Chunk | Status | Position |
| --- | --- | --- |
| C0 | COMMITTED | `[0,100)` |
| C1 | FAILED/RETRY | `[100,200)` |
| C2 | COMMITTED | `[200,300)` |
| C3 | COMMITTED | `[300,400)` |

The **contiguous commit frontier** of this snapshot is **100**, because only `[0,100)` is guaranteed complete contiguously from the start. Chunks C2/C3 can remain recorded in the task table so they are not recomputed, yet you must not conclude `[0,400)` is finished.

### Two Options for Progress Control

**Track the set of committed ranges:** Keep a durable chunk-status table and on resume execute only incomplete ranges. The frontier advances across contiguously committed chunks.

**Partition by source:** Each partition maintains its own read order and next offset while workers handle different partitions. If out-of-order processing occurs inside a partition, checkpoints must represent incomplete gaps.

Both approaches require ownership/fencing policies so workers with expired leases cannot write stale results.

### Consistency When One Chunk Produces Multiple Rows

A chunk may hold events for A and B, and each event may emit multiple rows after a JOIN. A chunk is `COMMITTED` only once all **required effects** per contract are durably confirmed. If aggregate A writes while B fails and the chunk is marked complete anyway, no `chunkSize` value saves correctness.

When multiple sinks cannot share one transaction, use **staging/commit markers, outboxes, or revisions** and track each sink's delivery state separately.

## 14. Micro-Batch and Streaming: Processing Boundaries Differ from Business Windows

A streaming system may also group records into micro-batches of 500 records or 1 second to reduce overhead. However:

- **Processing chunk/micro-batch:** Batch of messages a worker processes in one wave based on rate and resources.
- **Event-time window:** Set of events belonging to the same business interval, e.g., `[09:00,09:05)`.
- **Checkpoint interval:** Frequency of saving state and source positions.
- **Output transaction:** Unit of changes committed at the sink.

These four boundaries **do not have to coincide**.

For example, a micro-batch receives events with `eventTime` 09:04, 09:06, and 09:03 due to out-of-order arrival. They belong to **two different event-time windows** despite arriving in the same processing micro-batch.

### Watermarks and Late Data

**Watermarks** let the runtime estimate event-time progress to close or update windows per policy. They are not source offsets and do not guarantee all events have arrived.

If a payment with `eventTime` 09:04 arrives after window `[09:00,09:05)` emitted a provisional result, the pipeline can:

1. Accept the late event within allowed lateness, update the aggregate, and emit a new revision.
2. Emit a retraction + addition so the sink adjusts accurately once.
3. Route the event to correction/backfill if the window is final per policy.

Changing `chunkSize` from 500 to 1,000 must never change a payment's **business window**; it only alters processing grouping. If output changes due to chunk boundaries, inspect aggregation algorithms, state, and event-time policies.

### Deduplication Across Micro-Batches

A replay after 20 minutes must not be treated as a new event merely because it lands in a different micro-batch. Dedup TTL must reflect retry/replay horizons, not chunk length or checkpoint intervals. When TTL is insufficient, use sink idempotency or controlled rebuild workflows.

### When a Micro-Batch Fails

The engine may rerun the entire micro-batch, yet operator state, source progress, and sink effects must share consistent recovery boundaries. A non-idempotent append sink can duplicate payments even when the engine reprocesses accurately. Framework guarantees must be checked against specific sink and side-output behaviors.

## 15. Measuring Real Data to Choose Chunk Size

Metrics to measure in a repeatable benchmark:

| Metric | Interpretation | When Degraded |
| --- | --- | --- |
| End-to-end throughput | Committed valid rows/s or MiB/s | Backlog grows |
| p50/p95/p99 chunk latency | Time from chunk receive to commit | High tail latency, timeouts |
| Commit latency | Durable transaction duration | Round trips, WAL, lock contention |
| Peak/live heap & GC pauses | Memory cost of concurrent chunks | OOM, long GC pauses |
| Transaction log / WAL growth | Log volume retained/flushed | Disk exhaustion, replication lag |
| Lock wait / deadlock rate | DB transactional contention | Throughput drops as B grows |
| Failed/retried chunks | Risk and recovery cost | Heavy rework |
| DB/API batch limits | Max parameters, packet/statement limits | Rejected requests |
| Source lag & queue depth | Slowdown and backpressure | Missed latency SLA |
| Time to recover | Crash recovery and replay time | Long downtime |
| Data quality rate | Invalid/replay/conflict per chunk | Could fail whole chunks |

**Do not choose based solely on throughput from one error-free run.** For batches with sensitive data or SLA reports, test recovery and post-crash reconciliation.

### Recommended Benchmarking Workflow

1. Take **one immutable input snapshot**, containing small/large records, errors, replays, and hot keys.
2. Fix worker count, DB settings, network, `schema/ruleVersion`, and sink mechanism.
3. Test several caps, e.g., **50, 200, 500, 1,000, 2,000** rows, adding **byte/time caps** reflecting real operational bounds.
4. Run multiple iterations, discard warm-up where appropriate, and report median and tail latencies.
5. Measure **committed** end-to-end throughput, not just read/parse rate.
6. Inject faults right at boundaries: before COMMIT, after COMMIT/before ACK, during publish, and during worker rebalance.
7. Check invariants after every pass: `raw = accepted + filtered + duplicate + invalid` and exact monetary sums.
8. Pick the value meeting memory, timeout, lock, throughput, **and recovery SLOs**, leaving headroom for load spikes.

### Example Acceptance Criteria

Suppose a job's internal requirements are: chunk memory under 20 MiB, p99 commit under 2 seconds, single-chunk retry under 30 seconds, and 100% source row completeness before publish. These are **illustrative thresholds**, not defaults for every system.

Even if a 2,000-row chunk offers a few percent higher error-free throughput, it is invalid if it breaches memory/concurrency caps or violates rollback recovery SLAs.

## 16. Should `chunkSize` Be Tuned Dynamically?

Under fluctuating workloads, size can adapt to **operational signals**:

- If commit latency, memory, or lock waits spike: lower `chunkSize` or concurrency.
- If commit overhead is high and resources are abundant: raise `chunkSize` within safe bounds.
- If a massive record arrives: flush early on byte cap.
- If the sink is rate-limiting: lower request rate/backoff rather than growing batches unboundedly.
- If the source goes idle long: flush partial chunks on timeout/close signal rather than holding indefinitely.

**Safe rule for dynamic adjustment:** Only change `chunkSize` **before creating a new chunk**; never shift boundaries of a chunk that already holds a task key, staging output, or commit state.

If task IDs depend on `(start,end)`, changing `chunkSize` mid-retry can create overlapping ranges. Retain the **manifest of planned ranges** for the current run, or enforce strong per-row/event idempotency capable of handling shifting ranges.

### Adaptive Batching Must Not Alter Atomic Boundaries

An algorithm auto-increasing B for throughput must never merge transactions across separate business units requiring independent finalization, nor split an all-or-nothing unit without adding a commit barrier. Resource bounds and **business invariants** are both hard constraints.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One transaction for a huge dataset | Heavy locks/WAL/rollbacks/timeouts | Moderate chunks + staging/publish barrier |
| Committing every row unnecessarily | Extreme round-trip overhead | Bulk writes with bounded transactions |
| Capping row count only, ignoring bytes | Single chunk triggers OOM | Combine row cap, byte cap, and time cap |
| Using max end of parallel chunks as cursor | Skips failed ranges in the middle | Track committed ranges and contiguous frontier |
| Marking chunk done before writing sink | Risks losing output after crash | Commit output and progress under safe protocol |
| Writing sink then retrying append | Doubles effects | Unique keys, upsert, replace, or transactions |
| Dedup state scoped only inside chunk | Replays in later chunks get counted | Keep cross-chunk identity per policy |
| Treating business PENDING status as data error | Inflates invalid rate | Distinguish filtered from invalid |
| Advancing cursor on parse error without logging reason | Records vanish tracelessly | Durable quarantine/decision records |
| Splitting an entity and publishing as complete | Reports show missing child rows | Finalization per entity/aggregate |
| Two workers committing the same chunk | Lost updates/double counting | Leases, fencing, and DB uniqueness |
| Sizing B from error-free benchmarks | Fails recovery SLO | Inject faults and measure retries |
| Treating internal checkpoints as sink transactions | Risks external duplicates | Verify sink idempotency/transactions |
| Changing chunk ranges while job retries | Overlapping or skipped source ranges | Freeze chunk manifest/snapshot |
| Chunking by processing time to group event time | Wrong business windows | Use `eventTime`/window state properly |
| Scaling workers without limits | DB/sink overload, lock contention | Bound concurrency/backpressure |

## 18. Testing Transaction Boundaries and Recovery

A test suite must verify both **computed values** and **durability after faults**.

| Test Case | Input / Fault Injection | Expected Outcome |
| --- | --- | --- |
| Chunk smaller than dataset | 10 rows, chunkSize=3 | 4 chunks covering `[0,3), [3,6), [6,9), [9,10)` |
| Chunk larger than dataset | 10 rows, chunkSize=100 | Single chunk, never reads past source |
| Partial last chunk | 10 rows, chunkSize=3 | Row 10 still processed and committed |
| Empty input | 0 rows | Zero business side effects, clean completion per policy |
| Oversized single row | Exceeds byte cap | Handled per policy, no silent OOM |
| Replay across two chunks | E02 in C0 and C1 | Only one B=40.00 contribution from E02 |
| Parse error in chunk | Row 7 `amount=abc` | One INVALID/quarantine decision |
| Business PENDING | E03 | FILTER, no revenue added |
| Crash before C1 commit | Candidate unpublished | Cursor stays 3, C1 data has no effect |
| Retry C1 | Rerun exact same range | Identical result to crash-free run |
| Crash after DB commit/before source ACK | Source redelivers | Sink does not double-count |
| Two workers on same chunk | Same chunk key | One logical effect, conflict controlled |
| C1 fails while C2/C3 succeed | Parallel ranges | Frontier does not advance past C1 |
| Source snapshot changed | File checksum differs | Refuse to resume as same job |
| Conflicting `eventId` | Same ID, different payload | Do not silently treat as duplicate |
| Transaction timeout | Slow commit | Controlled retry, never falsely report success |
| Slow sink/backpressure | Raise concurrent chunks | Bounded queues, lag monitored |
| Multiplying JOIN | One fact matches multiple dimensions | Check cardinality, avoid wrong revenue multiplication |
| Multi-currency chunk | USD and VND | Never sum differing units directly |
| Window late event | Event time in closed window | Correction policy, independent of chunk boundary |
| Publish after partial chunks | Missing one task | Never mark report final |

### Fixture Reconciliation

\[
N_{\mathrm{raw}} =
N_{\mathrm{accepted}}+N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+N_{\mathrm{replay}}
=7+1+1+1=10.
\]

\[
\mathrm{grandTotal}
=
\mathrm{total}(A)+\mathrm{total}(B)
=180+130=310\ \mathrm{USD}.
\]

Reconcile under the **same input snapshot, `ruleVersion`, and reference version**. Correct math over a partial/altered input does not verify job completion.

### Crash-Matrix Testing

Execute these scenarios:

1. Crash before starting the transaction.
2. Crash after computing in RAM but before COMMIT.
3. Crash right while COMMIT awaits acknowledgment.
4. Crash after DB commit but before source ACK.
5. Crash after writing staging but before updating chunk status.
6. Crash after validation but before publishing the revision.
7. Crash after publish but before persisting publish ACK.

For each case, document **possible existing states**, **how to verify whether commit actually occurred**, **where to retry or roll back from**, and prove **exactly one logical effect**.

If transaction outcome is ambiguous after a network timeout, never assume "definitely failed" and blind-append. Query by transaction/chunk key or execute an idempotent retry.

## 19. Practical Exercises from Simple to Distributed

### Exercise 1 — Calculating Chunk-Size Cost

With 120,000 rows, $t_r=0.4\text{ ms}$, $t_c=20\text{ ms}$, calculate commit counts and ideal total time for $B=50, 500, 2,000$. Then factor in a 20 MiB budget and two concurrent chunks.

**Pass criteria:** Explain why $B=2,000$ is slightly faster in the idealized model yet can breach memory budgets.

### Exercise 2 — Java Collections and Stream API Practice

Run the Section 10 example. Change `chunkSize` from 3 to 2 and then 5; compare final state against baseline. Add another replay in a later chunk and a new invalid row.

**Pass criteria:** All chunking sizes on the same snapshot yield exact ACCEPT/FILTER/INVALID/DUPLICATE counts and identical monetary totals under consistent counting rules.

### Exercise 3 — Transaction Scope and Progress

Create `input_decisions`, `seen_events`, and `processed_chunks` tables in a test database. Design one transaction committing decisions and `committed end` together. Crash before and after COMMIT.

**Pass criteria:** Zero dropped rows, zero duplicate outputs, and cursor never skips uncommitted changes.

### Exercise 4 — Parallel Chunks

Split 400 rows into C0–C3, forcing C1 to fail while C2/C3 commit. Write an algorithm to compute the contiguous frontier and the retry list.

**Pass criteria:** Frontier stops at 100, C1 retries, and C2/C3 are not recomputed if their outputs are verified fully committed.

### Exercise 5 — Changing `chunkSize` During Retry

Create a manifest with `chunkSize=500` and fail on C2. During retry, try changing `B=200` without issuing a new manifest. Identify potentially overlapping ranges; propose how to keep stable chunk keys or per-event idempotency.

**Pass criteria:** Strategy prevents gaps or double-counting even when tuning chunk size between runs.

### Exercise 6 — Batch and Micro-Batch

Create events with `eventTime` from two different windows arriving in the same receive chunk. Add late events and replays after 20 minutes. Design watermarks, dedup TTL, checkpoints, and finality.

**Pass criteria:** Window results do not depend on processing-chunk splits, and sink effects never duplicate.

### Exercise 7 — Outbox and External Sinks

Simulate writing a payment to DB alongside an outbox row, then crash before publishing the downstream event. Retry the publisher and verify consumer idempotency.

**Pass criteria:** No lost logical notifications; understand why delivery attempts can exceed unique business effects.

## 20. Checklist for Choosing Chunk Size and Transaction Boundaries

- [ ] Distinguished batch/job, chunk, transaction, checkpoint, and publish revision.
- [ ] Frozen input snapshot/checksum along with schema/rule/reference versions.
- [ ] Sized chunks using row/byte/time caps and record size variability.
- [ ] Measured throughput, p95/p99 latency, memory, WAL/locks, retry cost, and recovery SLOs.
- [ ] Bounded total memory across all in-flight chunks, not just one chunk.
- [ ] Avoided splitting all-or-nothing business units without a finalization barrier.
- [ ] Identified changes that must commit together per data invariants.
- [ ] Progress/cursor advances only after mandatory effects are durable per protocol.
- [ ] Every chunk keeps a stable key and source range across retries.
- [ ] Implemented **cross-chunk** event-identity dedup when required by contract.
- [ ] Filtered/invalid/duplicate rows have recorded decisions rather than silent drops.
- [ ] Sink supports idempotent upsert/transaction/replace so replays never double-count.
- [ ] Multiple sinks use outboxes/revisions and independent delivery status if lacking shared transactions.
- [ ] Parallel execution tracks committed ranges and a contiguous frontier rather than max end over gaps.
- [ ] Leases/fencing/unique constraints prevent two workers from committing the same chunk.
- [ ] Whole batch publishes only when all chunks exist and validation PASSES if global consistency is required.
- [ ] Distinguished micro-batch processing from event-time windows and watermarks.
- [ ] State TTL, allowed lateness, and checkpoints are not conflated with `chunkSize`.
- [ ] Dynamic `chunkSize` adjustments never break already-planned ranges.
- [ ] Tested crashes before/after COMMIT, before/after ACK, before/after publish.
- [ ] Reconciled row counts and business totals on the exact same snapshot; never trust "SUCCESS" logs alone.
- [ ] Monitored queues/backpressure, retries, and resources to recover from overload.

**Core takeaway:** **Chunk size** is a performance and resource-bounding decision; **transaction boundary** is a consistency and recoverability decision. A sound batch design chooses chunks large enough to amortize overhead yet small enough to cap memory/locks/retries, advancing progress only once all mandatory effects for that range are safely committed. In DATA_PROCESSING, Java Collections and the Stream API organize normalization, filtering, dedup, and aggregation; in real batches, micro-batch streaming, and distributed processing, add stable source ranges, idempotent sinks, checkpoints, backpressure, publish gates, and fault injection to ensure **no data is lost or double-counted**.
