# Verifying Results and Progress Before Allowing Further Processing

> **Chapter:** Errors and Recovery  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

A pipeline processes six transactions from one partition: offsets 100–105. A worker finishes offset 104 very fast; offsets 100 and 101 finish too. Yet offset 102 wrote to the database and lost its response, while offset 103 failed to write due to a dependency timeout. Dashboards might show "processed" events nearly matching "read" events; nonetheless, **you cannot yet safely acknowledge the source past offset 103 or start a downstream job depending on all six transactions**.

If a coordinator takes `maxCompletedOffset + 1` or trusts a `future.isDone()` callback to trigger the next stage, it skips gaps, loses data on restart, or runs downstream work over incomplete snapshots. Conversely, stalling the entire system for every partition when business rules require ordering only per key creates unnecessary bottlenecks.

**Verifying results and progress before allowing further processing** means designing a **gate** (*validation/progress gate*): is there sufficient evidence that prior work reached its required state? This gate separates **read progress**, **computation progress**, **durable write progress**, **publication progress**, and **acknowledged source progress**, while accounting for data quality, failures, ownership, and replayability.

The right question is not "did the worker return?", but:

> "**Which results are verified and committed, which work remains pending, how far is the checkpoint safe, and which business conditions must genuinely complete before admitting/emitting the next stage?**"

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish `fetched`, `admitted`, `processed`, `classified`, `sink-committed`, `source-acknowledged`, and `published`, identifying required checks before each transition.
2. Pick the proper **gate scope**: record, key, partition, checkpoint epoch, micro-batch, window, stage, or whole job.
3. Build **contiguous prefix** checkpointing when tasks finish out of order and some records remain pending.
4. Design **GO / WAIT / RETRY / QUARANTINE / FAIL / COMMIT_UNKNOWN** gates with explicit reasons and actions.
5. Verify invariants for counts, monetary totals, schemas, source versions, reference/rule versions, event-time windows, and output durability.
6. Write a Java 17 simulation featuring an idempotent sink, out-of-order completion, pre-commit errors, ambiguous commits, retries, and a gate opening only with full evidence.
7. Separate **dispatch progress** from **acknowledgeable progress**, never trusting `max(offset)` or `Future.isDone()` as proof of results.
8. Coordinate batch, streaming, distributed processing, checkpoints, replays, watermarks, backpressure, and controlled shutdowns.
9. Design metrics, fault-injection tests, and runbooks proving when a pipeline is safe to proceed.

## 2. "Allowing Further Processing" Requires Defining Exact Boundaries

The phrase **proceeding further** has at least four distinct meanings:

| Next Step Requested | Minimum Evidence to Consider | When Must You Block? |
|---|---|---|
| **Admit more input** from source | Capacity/in-flight quota, owner authority, storage/replay headroom | Queue full, source retention expiring without safe backlog protection |
| **Run dependent stage** on prior output | Required records/keys/window state and valid decisions ready | Unclassified records remain or mandatory inputs missing |
| **Emit/publish results** to consumers | Validation PASS, sink/staging commit protocol satisfied | Missing parts, count/sum mismatch, commit unknown |
| **Checkpoint/ack source** | Every mandatory effect/decision in prefix is durable or transactionally guarded | Offset gap, uncommitted DLQ, sink commit unknown |
| **Start next batch/epoch** depending on prior | Barrier/manifest/output version and prior job passed gate | Prior batch unpublished or state/checkpoint misaligned |
| **Close/purge window state** | Watermark/retention/allowed lateness and required emissions done | Late corrections or output versions still uncommitted |

**You do not always need to halt the whole system.** A pipeline can process newer records while older ones stay in flight, provided admission quotas and checkpoint/ordering safeguards hold. Only **genuinely dependent steps** need strict barriers.

For instance, summing independently per partition lets partition B continue while partition A retries, whereas an end-of-day snapshot report needing all partitions must wait for A before publishing its complete manifest.

## 3. Six Distinct Progress Milestones

```mermaid
flowchart LR
    S["Source event"] --> F["FETCHED: read"]
    F --> A["ADMITTED: custody accepted"]
    A --> D["DECIDED: processing decision made"]
    D --> C["COMMITTED: result durably written"]
    C --> K["ACKED: source progress confirmed"]
    C --> P["PUBLISHED: consumers see valid output"]
```

The order of `ACKED` and `PUBLISHED` varies by protocol, transactions, and guarantees; they represent **two separate progress dimensions**, not always one linear chain.

| Milestone | What Does It Mean? | Insufficient to Prove |
|---|---|---|
| `FETCHED` | Client read bytes/message from source | Processed, persisted, or eligible to ack |
| `ADMITTED` | Service accepted custody per defined contract | Business result exists |
| `PROCESSED/DECIDED` | Computed/classified in attempt or recorded per contract | Sink committed; retries won't duplicate |
| `STAGED` | Output exists temporarily in unpublished area | Readers see final report |
| `SINK_COMMITTED` | Effect/decision confirmed by sink per durability contract | Source checkpoint advanced |
| `SOURCE_ACKED` | Source recorded resumable position | All readers see output if sink caches/replicates |
| `PUBLISHED` | Output version/manifest/transaction visible to consumers per contract | Auxiliary side notifications (e.g., emails) sent |

**Processed is not published.** An in-RAM `map` returning a value is computation, not durable storage. `sendAsync` returning a future only schedules dispatch; the sink may not have committed.

### Specify Units on Every Metric

`processed_attempts=1000` can include retries of the same event. `published_rows=20` can be 20 aggregate groups representing 900 valid events. Those numbers cannot be compared directly as subsets of one dataset.

Attach **units** to every state/metric: unique source records, execution attempts, contributions, result rows, window versions, acked offsets, or jobs.

## 4. Anatomy of a Validation/Progress Gate

A decision gate typically checks six dimensions:

| Group | Question | Blocking Signal |
|---|---|---|
| **Completeness** | Have all mandatory sources, ranges, keys, or parts reached decisions? | Missing/pending items, no EOF/barrier yet |
| **Correctness** | Do schema, counts, amounts, keys/windows, reference/rule versions match? | Violated invariants, checksum mismatches |
| **Durability** | Have mandatory effects or decisions actually committed? | Only in RAM/staging, or commit unknown |
| **Progress** | Is checkpoint a contiguous prefix matching state/sink? | Offset holes or skewed watermarks/state |
| **Ownership** | Does the current worker/attempt still hold publish/commit authority? | Stale owner epoch, duplicate range retry |
| **Resources & policy** | Do quotas, deadlines, retry budgets, and loss/late policies hold? | Full queue, disk full, nowhere to retain inputs |

A gate can return:

```text
GO             : criteria met, proceed with requested step
WAIT           : insufficient results, work still in flight
RETRY          : transient failure within budget
QUARANTINE     : bad input classified, evidence must persist
FAIL           : program/invariant bug or contract forbids partial results
COMMIT_UNKNOWN : side effect may have occurred, must reconcile
```

**Do not return a bare `true/false` boolean in production** when auditability and automated recovery are needed. Return structured decisions with `gateId`, `scope`, `expectedVersion`, `reasonCode`, `blockingOffsets`, `nextAction`, and `observedAt`. In the Java 17 demo below, `boolean` keeps code focused; real systems need richer decision types.

### Gates Verify Evidence, Not Worker Optimism

A worker returning `SUCCESS` may reflect only **an attempt completing** before callbacks dropped or sink writes failed. Publication gates check **sink transaction/commit markers**; checkpoint gates check **durable effects/decisions and source positions**; batch-completion gates check **manifests and output validation**, not raw callback counts.

## 5. Contiguous Prefixes Govern Safe ACK Progress

For an integer contiguous-offset source:

```text
Source:                100  101  102  103  104  105
Sink confirmed:         ✓    ✓    ?    ✗    ✓    ✓
Checkpoint nextOffset:           102
```

Here offset 102 reached the sink yet lost its commit response (`?`). Offset 103 hit an infrastructure failure (`✗`). Offsets 104–105 committed durably, yet the checkpoint must not "jump" past 102–103.

**Invariant:**

\[
\forall o < \mathrm{nextOffset},\quad
o\text{ has an eligible durable effect/decision}.
\]

`nextOffset=102` means offsets from range start through 101 resolved per contract; it does not imply 102 is done. Scope by `(sourceId,partitionId)` namespace; offset 102 on two partitions represents two independent positions.

### Never Use These Broken Formulas

- `checkpoint = maxCompletedOffset + 1` under parallel execution.
- `checkpoint = maxFetchedOffset + 1` right after polling.
- `checkpoint = maxSubmittedTaskIndex + 1` right after enqueueing.
- `checkpoint = maxCallbackIndex + 1` when callbacks signal only in-RAM computation.
- `checkpoint = lastWatermarkTimestamp` since watermarks are not source offsets.

For opaque cursors or non-contiguous offsets, **never blindly add 1**; follow the source's official acknowledgment or cursor protocol. Prefix formulas apply only when position spaces have defined ordering semantics.

### Per-Key or Per-Partition?

When business permits per-partition progress, each partition tracks `nextAck` independently. One slow partition need not stall checkpoints on healthy partitions. Yet if emitting a **global cross-partition summary file**, the publish gate blocks until every partition in the snapshot finishes.

## 6. Parallel Progress and Head-of-Line Blocking

A batch can hand six tasks to three workers whose completion order becomes:

```text
submit:   100, 101, 102, 103, 104, 105
finish:   104, 102, 100, 105, 101, 103
```

If only final grouped aggregates matter and merges are associative/commutative, completion order is irrelevant **algorithmically**. Yet for offset checkpointing, unfinished 103 still forms a gap.

A coordinator can track:

- `inFlight`: dispatched source positions lacking terminal decisions.
- `ready`: computed results not yet eligible to emit/commit.
- `confirmed`: sink-confirmed positions, potentially disjoint.
- `nextToAck`: smallest unresolved position in the acked prefix.
- `nextToSubmit`: next position admissible within outstanding limits.
- `publishedVersion`: consumer-visible output snapshot/manifest.

**Ready is not confirmed.** Results sitting in a `TreeMap` waiting to write vanish on JVM crashes. **Confirmed is not acknowledged.** Offset 105 may be committed yet unacked because 103 remains missing.

### Proper Buffer Bounds

If offset 103 fails continuously, producers can still send millions of later records whose finished outputs pile up awaiting the checkpoint. Bounding only the thread pool fails when buffered results grow unboundedly.

A sequence-throttling invariant:

\[
0\le \mathrm{nextToSubmit}-\mathrm{nextToEmit}\le B,
\]

where `B` caps unemitted positions (in-flight plus ready results). For checkpoints, add `maxUnackedPositions` so the gap between fetched and acknowledged never grows endlessly when a hole stays open.

**Never ack across a gap just to escape head-of-line blocking.** Partition by key or shard where business allows to shrink blocked blast radii.

## 7. How Data Errors, Program Bugs, and Infra Failures Impact Gates

| Situation | Terminal for Record? | May Checkpoint Pass? | When to Halt |
|---|---|---|---|
| `CANCELLED` filtered per policy | Yes: `REJECTED_BY_POLICY` | After required decision/audit commits | If downstream mandates every status |
| Record has `amount="oops"` | Possibly: `FAILED_DATA` | Only after durable quarantine/decision per contract | If batch mandates 100% valid inputs |
| Code throws `IllegalStateException` on invariant | Never auto-label data error | Not while affected scope unresolved | Halt affected scope, fix/replay |
| DB write timeout | Uncertain | Never assume "unwritten"; reconcile | When retry budget exhausts or commit unknown persists |
| DLQ unwritable | Data error **lacks durable decision** | No | Pause/fail per policy |
| Source retention expired before checkpoint | Unreplayable from old point | Never auto-`seek latest` | Recover/backfill or report data gap |
| System overloaded | Tasks pending | Never ack on enqueue | Backpressure / admission rejection |
| Sink committed, ACK lost | Sink decision may be durable | Retry/reconcile then advance prefix | Never blindly double-add side effects |

### "Classified" Differs from "Settled"

A parser returning `FAILED_DATA/BAD_AMOUNT` in RAM only decides the input is invalid. If policy mandates quarantine and the quarantine store is down, **the record remains durability-pending**. Gates must not open just because an error counter incremented.

Similarly, a code bug earlier in a stage may have corrupted aggregates before throwing. Halting on the exception does not fix prior outputs: locate affected source ranges/windows, roll back versions or compensate, and reconcile.

## 8. Java 17: A Gate Opening Only After Results and Checkpoints Align

This standalone example requires no broker or database. It demonstrates:

- A source with offsets 100–105 in one partition.
- Tasks **driven in completion order differing from source order**.
- Sink storing decisions by offset and rejecting conflicting replays while permitting idempotent retries of identical decisions.
- Offset 102 **commits yet loses response**, requiring idempotent retry for confirmation.
- Offset 103 hits a **transient pre-commit failure**, while 104 and 105 complete.
- Coordinator advances checkpoint strictly across **the sink-confirmed prefix**.
- The gate demands **every offset in range has a decision**, checkpoint reaches the boundary, and counts/revenue match an independent test baseline.

**Scope warning:** sink and checkpoint are **in-RAM simulations within one JVM**. Exceptions simulate lost responses rather than process kills. The code verifies orchestration logic/invariants—it **does not** prove durability or exactly-once across real crashes. In production, use transactions, durable ledgers, checkpoint/owner epochs, and real protocols.

Save as `ResultProgressGateDemo.java`; run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ResultProgressGateDemo {
    enum Disposition { SUCCESS, REJECTED, FAILED_DATA }

    record Event(
        long offset, String id, String status,
        String region, String amountText
    ) {
        Event {
            if (offset < 0) {
                throw new IllegalArgumentException("Bad offset");
            }
            Objects.requireNonNull(id, "id");
        }
    }

    record Decision(
        long offset,
        String id,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {
        Decision {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
            if (disposition == Disposition.SUCCESS
                    && (region == null || amount == null)) {
                throw new IllegalArgumentException(
                    "Success needs region and amount");
            }
        }
    }

    static Decision classify(Event e) {
        String id = e.id().strip();
        if (!id.matches("[A-Za-z0-9-]{1,30}")) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_ID", null, null);
        }

        String status = e.status() == null
            ? "" : e.status().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_STATUS", null, null);
        }

        String region = e.region() == null
            ? "" : e.region().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN").contains(region)) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_REGION", null, null);
        }

        String amountText = e.amountText() == null
            ? "" : e.amountText().strip();
        if (!amountText.matches(
                "(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_AMOUNT", null, null);
        }

        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                e.offset(), id, Disposition.REJECTED,
                "NOT_PAID", null, null);
        }

        return new Decision(
            e.offset(), id, Disposition.SUCCESS,
            "ACCEPTED", region, amount);
    }

    static final class TransientFailure
            extends RuntimeException {
        TransientFailure() {
            super("Injected failure before commit");
        }
    }

    static final class CommitUnknown
            extends RuntimeException {
        CommitUnknown() {
            super("Injected lost commit response");
        }
    }

    static final class SimulatedSink {
        private final Map<Long, Decision> committed =
            new HashMap<>();
        private final Set<Long> failBeforeOnce =
            new java.util.HashSet<>();
        private final Set<Long> failAfterOnce =
            new java.util.HashSet<>();

        void injectFailureBefore(long offset) {
            failBeforeOnce.add(offset);
        }

        void injectLostResponseAfter(long offset) {
            failAfterOnce.add(offset);
        }

        void commit(Decision decision) {
            Decision existing = committed.get(
                decision.offset());

            if (existing != null) {
                if (!existing.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting committed decision");
                }
                return; // Same operation: idempotent retry.
            }

            if (failBeforeOnce.remove(decision.offset())) {
                throw new TransientFailure();
            }

            committed.put(decision.offset(), decision);

            if (failAfterOnce.remove(decision.offset())) {
                // WRITTEN, yet client never received
                // confirmation. Must not auto-ack.
                throw new CommitUnknown();
            }
        }

        Decision find(long offset) {
            return committed.get(offset);
        }

        int uniqueCount() {
            return committed.size();
        }

        Map<Disposition, Long> counts() {
            return committed.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()));
        }

        Map<String, BigDecimal> revenue() {
            return committed.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add));
        }
    }

    static final class Checkpoint {
        private long nextOffset;

        Checkpoint(long firstOffset) {
            nextOffset = firstOffset;
        }

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expected) {
            if (nextOffset != expected) {
                throw new IllegalStateException(
                    "Unsafe checkpoint gap");
            }
            nextOffset = Math.addExact(expected, 1L);
        }
    }

    static final class Coordinator {
        final SimulatedSink sink;
        final Checkpoint checkpoint;
        private final TreeMap<Long, Decision> confirmed =
            new TreeMap<>();
        int attempts;
        int transientErrors;
        int unknownResponses;
        int idempotentRetries;

        Coordinator(SimulatedSink sink, Checkpoint checkpoint) {
            this.sink = Objects.requireNonNull(sink);
            this.checkpoint = Objects.requireNonNull(checkpoint);
        }

        // Single owner/coordinator thread only in this model;
        // not intrinsically thread-safe.
        boolean attempt(Event event) {
            if (event.offset() < checkpoint.nextOffset()) {
                return true; // Already acked in same namespace.
            }
            if (confirmed.containsKey(event.offset())) {
                return true; // Confirmed, awaiting prior gap.
            }

            attempts++;
            Decision decision = classify(event);

            try {
                boolean wasAlreadyCommitted =
                    sink.find(decision.offset()) != null;
                sink.commit(decision);

                if (wasAlreadyCommitted) {
                    idempotentRetries++;
                }

                Decision previous = confirmed.putIfAbsent(
                    decision.offset(), decision);
                if (previous != null &&
                        !previous.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting confirmed result");
                }

                // Advance strictly by prefix, never maxCompleted.
                while (true) {
                    long next = checkpoint.nextOffset();
                    Decision ready = confirmed.remove(next);
                    if (ready == null) {
                        break;
                    }
                    checkpoint.advance(next);
                }
                return true;
            } catch (TransientFailure failure) {
                transientErrors++;
                return false; // No sink commit occurred.
            } catch (CommitUnknown unknown) {
                unknownResponses++;
                return false; // Do not assume committed.
            }
        }

        boolean canStartNextEpoch(
            List<Event> expectedInput,
            long expectedEndOffset,
            Map<String, BigDecimal> expectedRevenue
        ) {
            // Gate for ONE finite epoch.
            if (checkpoint.nextOffset() != expectedEndOffset
                    || sink.uniqueCount() != expectedInput.size()
                    || !confirmed.isEmpty()) {
                return false;
            }

            // Verify every position and identity;
            // total count == N alone misses one missing item
            // swapped by one extra item.
            for (Event event : expectedInput) {
                Decision saved = sink.find(event.offset());
                if (saved == null ||
                        !saved.id().equals(event.id())) {
                    return false;
                }
            }

            if (!sink.revenue().equals(expectedRevenue)) {
                return false;
            }

            long classified = sink.counts().values().stream()
                .mapToLong(Long::longValue).sum();
            return classified == expectedInput.size();
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            new Event(100, "e100", "PAID",
                "HCM", "100.00"),
            new Event(101, "e101", "PAID",
                "HN", "50.00"),
            new Event(102, "e102", "PAID",
                "HCM", "20.00"),
            new Event(103, "e103", "PAID",
                "HN", "30.00"),
            new Event(104, "e104", "CANCELLED",
                "HN", "99.00"),
            new Event(105, "e105", "PAID",
                "HCM", "10.00")
        );

        Map<String, BigDecimal> expectedRevenue =
            Map.of("HCM", new BigDecimal("130.00"),
                   "HN", new BigDecimal("80.00"));

        SimulatedSink sink = new SimulatedSink();
        sink.injectLostResponseAfter(102);
        sink.injectFailureBefore(103);
        Checkpoint checkpoint = new Checkpoint(100);
        Coordinator c = new Coordinator(sink, checkpoint);

        // Tasks finish out of order: 102 unconfirmed,
        // 104 succeeded, 100/101 done.
        check(!c.attempt(input.get(2)), "102 unknown");
        check(c.attempt(input.get(4)), "104 committed");
        check(c.attempt(input.get(0)), "100 committed");
        check(c.attempt(input.get(1)), "101 committed");

        check(checkpoint.nextOffset() == 102,
            "No ack past unknown offset 102");
        check(sink.uniqueCount() == 4,
            "Sink already has four decisions");
        check(!c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must block before recovery");
        System.out.println(
            "Before recovery: next=102 gate=BLOCKED");

        // Retry 102 with same ID: sink no-ops then
        // checkpoint advances to 103.
        check(c.attempt(input.get(2)),
            "102 idempotent retry should succeed");
        check(checkpoint.nextOffset() == 103,
            "102 should be acknowledged");

        // 103 infra failure before commit; 105 finishes.
        check(!c.attempt(input.get(3)),
            "103 should fail before commit");
        check(c.attempt(input.get(5)),
            "105 committed out of order");
        check(checkpoint.nextOffset() == 103,
            "105 cannot skip unresolved 103");
        check(!c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must remain closed at 103");
        System.out.println(
            "Partial recovery: next=103 gate=BLOCKED");

        // Retry 103 succeeds, releasing 104, 105.
        check(c.attempt(input.get(3)),
            "103 retry should succeed");
        check(checkpoint.nextOffset() == 106,
            "Checkpoint must reach end of epoch");
        check(c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must open after all checks");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.getOrDefault(
            Disposition.SUCCESS, 0L) == 5L,
            "Wrong success count");
        check(counts.getOrDefault(
            Disposition.REJECTED, 0L) == 1L,
            "Wrong reject count");
        check(c.attempts == 8
                && c.transientErrors == 1
                && c.unknownResponses == 1
                && c.idempotentRetries == 1,
            "Incorrect attempt/retry accounting");

        System.out.println(
            "After recovery: next=106 gate=OPEN");
        System.out.println(
            "Committed=6, SUCCESS=5, REJECTED=1");
        System.out.println(
            "Revenue HCM=130.00 HN=80.00");
        System.out.println(
            "Attempts=8, transient=1, unknown=1");
        System.out.println("Validation: PASS");
    }
}
```

Expected output:

```text
Before recovery: next=102 gate=BLOCKED
Partial recovery: next=103 gate=BLOCKED
After recovery: next=106 gate=OPEN
Committed=6, SUCCESS=5, REJECTED=1
Revenue HCM=130.00 HN=80.00
Attempts=8, transient=1, unknown=1
Validation: PASS
```

### 8.1. Why Can the Checkpoint Be Lower Than Committed Decision Count?

Before recovery, the sink already held decisions for 100, 101, 102, and 104. Yet the coordinator confirmed only 100 and 101; offset 102 had **commit outcome unknown**. Thus `nextOffset=102` is right even though the sink's internal map already contained 102.

After retrying 102, the sink confirmed the existing identical decision, advancing checkpoint to 103. Yet 103 remained uncommitted after its initial pre-commit failure, preventing 104 and 105 from advancing the checkpoint until 103 confirmed.

### 8.2. Gates Check Multiple Criteria, Not Just Counts

A bug could omit offset 103 while duplicating another record to reach count 6. Checking `sink.uniqueCount()==6` alone misses that. Additional checks:

- Verify identity of every offset in the source snapshot.
- Verify checkpoint reached the ending boundary.
- Verify zero confirmed-but-unacked gaps remain.
- Compare HCM/HN revenue against the trusted baseline **in the demo**.
- Verify total terminal decisions match expected input counts.

**In production, a hardcoded "expected amount" rarely exists**; baselines come from independent reconciliation, signed manifests, sample/batch direct oracles, or contribution verification per ID/partition/window. Gates must use system-appropriate verification rather than pretending every stream has a pre-known "expected total".

### 8.3. Why Must Already-Committed Results Still Retry?

After `CommitUnknown`, the client cannot auto-ack lacking confirmation. Real sinks may expose `operationId` and status-lookup APIs; if supporting idempotent retries, resend the same logical operation ID to retrieve confirmation. The demo checks existing records by offset.

If a sink only supports non-idempotent `UPDATE total = total + amount`, blind retries double-add. Use transactions with unique constraints/inboxes or deterministic contribution-ID deltas/upserts.

### 8.4. Important Limitations

- `SimulatedSink` and `Checkpoint` are **in-memory** and do not survive real crashes. Both objects persist throughout the demo.
- Source offsets 100–105 are contiguous within **one partition**; full multi-partition namespaces are omitted.
- The gate uses a fixed baseline and a finite epoch; unbounded streaming must gate per checkpoint epoch/window/range rather than waiting for "the whole stream to end".
- Sequential calls to `Coordinator.attempt` model an out-of-order schedule without real multi-threading. Concurrent executors require owner-thread serialization or synchronization/transactions.
- Records emit one decision each; policy-rejected `CANCELLED` goes to the simulated sink. Real error/quarantine records need separate durability guarantees.
- No keyed-window state, watermarks, reference joins, multi-sink transactions, owner epochs, or network durability—those are addressed in subsequent sections.
- The demo does not re-evaluate acked decisions on source replay; real sources must maintain cursors/checkpoints and idempotency matching namespaces and retention.

## 9. Result Quality Gate: "Has Output" Does Not Mean "Right Output"

Progress checks ensure steps settled per protocol; they do not replace **business correctness** checks. A bug can process all N records, commit N decisions, and compute wrong amounts.

Verification dimensions:

| Dimension | What Is Checked? | Example |
|---|---|---|
| **Schema validation** | Required fields, right types/versions | `amount` is decimal, `eventTime` is valid timestamp |
| **Domain validation** | Values within valid domains | 3-letter currency, supported region code |
| **Cardinality** | Record/decision/match counts | `success+reject+failed=pending-adjusted input` |
| **Uniqueness** | Identities never multiplied | One logical `(tenant,eventId,revision)` yields one final contribution |
| **Conservation** | Total counts/amounts per unit | Sum of committed amounts equals accepted contributions |
| **Reference consistency** | Versioned rules/reference snapshots | Joined against exact catalog at event time |
| **Window assignment** | Event time and boundaries | `[10:00,10:05)` excludes exact 10:05 |
| **Determinism/replay** | Same input/version → same decision | Retries never change final output |
| **Durability** | Output/decision genuinely committed | Transaction/manifest/commit marker present |
| **Ownership** | Attempt holds authority to commit | Stale workers never publish post-rebalance |

### Count Checks Must Use Matching Units

Suppose 1,000 messages comprise 20 duplicate retries, 10 invalids, 70 valid rejections, and 900 accepted contributions. When reconciling **logical unique events**, explicitly define whether the 20 duplicates drop before or after counting.

Never see `groupedRows=12` and panic that 988 events went missing. Each group aggregates many contributions; check:

\[
\sum_{\text{group}}\mathrm{count}
=N_{\text{accepted contributions}},
\]

when each accepted event contributes once. For sliding windows or one-to-many joins, reconcile **assignments/fan-out counts**, not raw event counts.

### Check Monetary Totals per Currency

Never sum 100 USD and 100 VND into 200 of an unknown unit. A sound invariant is:

\[
\forall c,\quad
\sum_{\substack{\text{published groups}\\\text{currency}=c}}
\mathrm{amountTotal}
=
\sum_{\substack{\text{accepted contributions}\\\text{currency}=c}}
\mathrm{amount}.
\]

If corrections change regions/currencies, retract old contributions before comparing. If rounding per transaction or converting at event time, use the exact same rule version on both sides.

## 10. Gating Across Filter, Dedup, Join, Grouping, and Fan-Out

A common error is demanding every input yield one output row. That fails across many data operators:

| Stage | Valid Output | What the Gate Should Check |
|---|---|---|
| 1-to-1 `map` | One result per valid input | Mapping per source position |
| `filter` | 0/1 record passes, yet has decision | Passed + rejected per policy |
| Dedup | Duplicates emit no new business effect | Duplicates/accepted/conflicts traced |
| `flatMap` | 0..n rows per input | Fan-out count/lineage |
| Many-to-one join | 0/1 match | Unmatched/matched per contract |
| One-to-many join | Multiple rows | Cardinality and amount allocation |
| `groupingBy` | One group replaces many events | Sum of group counts and amounts |
| Sliding window | One event enters multiple windows | Window assignment count |
| Latest-state coalesce | Multiple updates yield one snapshot | Winning revision, superseded count |
| Partial pre-aggregation | N events form M partials | Proper merge, non-duplicated partial identities |
| Late correction | Output version updated/replaced | Upsert/retraction at exact version |

Filtered records emit nothing to the main sink, yet if the contract mandates a decision ledger, the gate advances checkpoints only after **filter decisions durably persist**. Conversely, if policy allows stateless filtering and sources are replayable, gates can rely on corresponding state/checkpoint protocols. **Contracts always define decision scope.**

### Join Not Found Differs from Lookup Failure

If the reference table responds cleanly that `productId` does not exist, that is an unmatched/data error per policy. If the lookup times out or returns 503, the dependency step never completed; never open the gate claiming "missing reference" without evidence.

## 11. Batch: Publish Only When Manifest and Validation Pass

In finite batches, a publication gate typically sits at **staging → validated → published**:

```mermaid
flowchart TD
    I["Input snapshot / manifest"] --> S["Workers process partitions"]
    S --> T["Stage output parts + decision ledger"]
    T --> B{"All parts and source ranges complete?"}
    B -->|No| W["WAIT / RETRY missing partitions"]
    B -->|Yes| V{"Schema, count, amount, hash, version PASS?"}
    V -->|No| F["FAILED / investigate / backfill"]
    V -->|Yes| C["Commit manifest or transaction"]
    C --> K{"Commit confirmed?"}
    K -->|Yes| P["PUBLISHED output version"]
    K -->|Unclear| U["COMMIT_UNKNOWN / reconcile"]
```

### Two Checkpoint Levels in Batch

1. **Chunk progress checkpoint:** tracks processed chunk/source ranges with durable staging/decisions to avoid wrong rework.
2. **Whole-batch commit:** consumers see final outputs only once all required chunks pass the validation gate.

Never equate "20/20 task callbacks finished" with "20/20 output parts committed". One task might succeed on CPU while failing upload; another uploaded a part whose attempt lost authority under speculative execution.

### Multi-File Publication Is Not Automatically Atomic

If a report spans 20 files on an object store lacking multi-object transactions, publish a **manifest version** only after all required parts pass checksum and metadata checks. Consumers read strictly from final manifests, never scanning staging directories for whatever files happened to appear.

When committing a manifest times out, inspect manifest/version and transaction ID before minting a new version to avoid double-publishing or replacing the wrong version.

### Fail on Partial Data or Publish-with-Errors?

You may publish reports containing quarantined `FAILED_DATA` records when business rules permit and quality ratios pass. Yet when **`UNPROCESSED`** records remain due to outages, never relabel them `FAILED_DATA` to force counts to balance. Gates must expose policy-compliant quality status and unresolved gaps.

## 12. Streaming: Gate by Epoch/Partition Instead of Waiting for the Whole Stream

Continuous streams lack a global `end-of-stream`. Gates can evaluate:

- A specific offset range per partition.
- A checkpoint epoch with source/state/sink barriers.
- An event-time window reaching its watermark trigger.
- A transactional output version or micro-batch slice.
- A keyed state update requiring per-key serial ordering.

### Choosing the Correct Cursor

For partition A, `nextOffset=300` resumes from 300 on contiguous-offset sources. Partition B may sit independently at `nextOffset=900`. Never take `min(300,900)` as a shared checkpoint across independent offset namespaces.

Offset 304 might commit to the sink ahead of offset 302; checkpointing still follows **the contiguous prefix**. When frameworks align state via consistent checkpoint barriers, follow the engine's protocol rather than updating offsets from the last callback.

### Watermarks Are Not Sufficient to Publish

A watermark closing a window triggers aggregate computation, yet does not prove:

- All output side effects committed.
- Zero late corrections remain within retention.
- Downstream consumers see the new version.
- Keyed state, dedup, and checkpoints are synchronized.

A window may have *fired* on time while still accepting late updates and emitting upserts/retractions. Gates for **final historical reports** often enforce stricter rules than gates for **on-time dashboard updates**.

### Idle Inputs and Progress

A partition emitting no events can stall a global watermark if still included in `min`. Sources/frameworks may mark it idle when justified, yet absence of events never proves the partition finished.

When watermarks advance after idleness, late events can reappear; state-cleanup gates must honor allowed lateness and correction policies rather than deleting all state immediately on on-time firing.

## 13. Distributed Processing: Publication and Commit Authority

When multiple workers run concurrently:

```text
logicalTask=(job-7,partition-2,range=[100,200))
attempt A: staged partial, timed out
attempt B: retried, committed partial
attempt A: late callback arrives
```

If a gate merely counts "two SUCCESS callbacks received", it merges two partials for the same range and double-counts. Global gates must track:

- **Logical work unit:** `(jobId,sourceId,partition,range,ruleVersion)`.
- **Attempt ID:** execution try, not a separate contribution.
- **Owner epoch/fencing token:** who holds commit authority at that instant.
- **Partial/output version:** snapshot vs. delta and its identity.
- **Commit marker:** which attempt won as final output.

**An old worker can keep running after the scheduler declares it dead.** Cancellation requests or timeouts never guarantee side effects stopped. Sinks/coordinators must enforce version/fencing/transaction guards to reject stale writes.

### Local Partials vs. Global Merge Gates

Local pre-aggregation by `(region,windowStart)` might emit `sum=100` followed by snapshot `sum=120`. Summing both globally gives 220. Gates must separate:

- Partial deltas `+100` then `+20`, each properly keyed and acked.
- Partial snapshots version 1=100, version 2=120; the newer **replaces** the prior or computes exact deltas.
- Retries of the same logical partial; applied strictly once.

Global gates can require **all scoped contributions** before finalizing; in unbounded streams, completeness depends on watermarks/epochs/source progress rather than waiting for "every event in the universe".

### Namespace-Scoped Gating to Prevent System-Wide Stalls

If `account-A` awaits `revision=6`, block publishing revision 7 for `account-A`. Meanwhile `account-B` can proceed independently if uncoupled, even sharing physical partitions or workers. This optimization requires knowing source ordering rules while still advancing checkpoints safely.

## 14. Gates for Unknown Commit Outcomes

This failure window frequently loses or duplicates data:

```text
worker dispatches sink write
sink COMMITS successfully
response lost on network
worker sees timeout
```

From the worker's view, success vs. failure is unknowable. Treating timeouts as success and acking skips truly uncommitted writes. Treating them as failures and re-running `ADD total += 100` double-counts.

Strategies:

1. **Query operation status** using a stable `operationId` when supported by the sink.
2. **Idempotent retry** with identical logical contribution ID, unique constraints, or inbox transactions.
3. **Fencing/versioned upserts** so old workers cannot overwrite new ones.
4. **Reconciliation** via commit logs, manifests, or decision ledgers if status stays unclear.
5. **Keep the gate closed** and source unacked past that range lacking alternative guarantees.

Never slap on `Thread.sleep` assuming timeouts disappear. Retries need budgets, exponential backoff/jitter, deadlines, and in-flight limits to avoid retry storms.

### Read-Only Commands vs. Mutating Writes

A read-only lookup timing out can safely retry per API contract because it causes no business side effects. A write transaction timing out creates **`COMMIT_UNKNOWN`**. The same `TimeoutException` class does not determine retry safety; inspect operation, side effects, and state.

### Reconciling Sink with Source

Good gates check **contribution IDs** and **versions**. Source offsets alone cannot deduplicate across partitions when `eventId` duplicates; enforce identities like `(tenantId,eventId,revision)` with conflict resolution. Never treat offset-keyed maps as proof of system-wide exactly-once.

## 15. Controlled Shutdown: Gating Before Releasing Resources

Upon receiving shutdown/cancel/rebalance:

1. Stop **admitting** new inputs in the stopping scope.
2. Snapshot in-flight, ready, confirmed-but-unacked, and staged tasks.
3. Drain within deadline when safe.
4. Inspect errors, pending items, and unknown commits; never convert everything to success just because the deadline hit.
5. Commit required sink/decision state, then checkpoint the safe prefix or use engine transaction protocols.
6. Retain replayable sources/cursors for ineligible records; never delete state or spill files needed for recovery.
7. Close resources by ownership; remote tasks with live side effects still require fencing/idempotency.
8. Report `STOPPED`, `PARTIAL_DRAIN`, or `FAILED` with reason and scope—never `PUBLISHED` if the gate failed.

**Controlled shutdown differs from stopping at any cost.** With an unknown payment commit in flight, blocking checkpoints and preserving reconciliation paths beats forcing a checkpoint just to meet a shutdown timer.

### Full Queues and Stop Signals

A producer blocked on `BlockingQueue.put` can deadlock shutdown. Use timeouts, cancellation, and interrupts per contract, never holding locks that prevent consumers from draining. A poison pill alone cannot solve full queues or multi-consumer pools; enforce explicit source-close and task-ownership protocols.

## 16. Resource Costs of Gates

Let:

- `N`: logical records in a finite scope.
- `P`: partition count.
- `B`: outstanding position cap per scope.
- `R`: finished results buffered awaiting the prefix.
- `K`: keys/windows retaining active state.
- `U`: source/sink updates or commit ACKs.
- `C`: unresolved commits.

Using a `TreeMap` to buffer out-of-order confirmed items takes `O(R)` memory with `O(log R)` inserts/removes. Bounding outstanding positions by `B` ensures `R≤B` by design. Without prefetch and attempt limits, `R` balloons alongside backlog behind a stuck offset.

A gate re-checking **all N identities** on every callback incurs up to `O(NU)` naive overhead. Split into:

- **Incremental fast path:** maintain confirmed prefixes, counts, checksums/aggregates, and commit flags.
- **Barrier validation:** at batch/epoch boundaries, scan manifests or reconcile the full emission scope.
- **Audit/reconciliation:** deep sampled or full verification where needed without blocking independent per-record progress.

However, a single incremental counter never catches compensating missing/duplicate bugs. Choose data structures and commit markers matching risk, SLAs, and correctness demands.

### Never Force Gates Open by Overloading Peers

A gate waiting on all outputs can grow queues when dependencies slow. Bound:

- `maxInFlight` per stage and partition.
- `maxUnackedPositions`, `readyBytes`, and `oldestGapAge`.
- `checkpointLag` and dedup-ID retention.
- `spillBytes`, `diskQuotaRemaining`.
- Live key-window state entries and watermark lag.
- Retry/commit-unknown rates and DLQ backlogs.

When quotas saturate, trigger backpressure or admission rejection per contract. Never silently drop transactions just to make "processed" counts satisfy a gate.

## 17. Key Invariants to Prove

### 17.1. Source–Progress Invariant

Let `p` be a partition and `nextAck_p` the next position per source semantics:

\[
\forall o \prec \mathrm{nextAck}_p,\quad
\mathrm{requiredEffect}(p,o)\text{ is durable or holds equivalent recovery guarantees}.
\]

`≺` denotes partition order, not necessarily numeric comparison for all connectors.

### 17.2. Scope Completeness Invariant

For a snapshot of N logical records where each belongs to exactly one state:

\[
N=N_{\mathrm{resolved}}+N_{\mathrm{pending}}+N_{\mathrm{unprocessed}}.
\]

Strict completion gates require `pending=0` and `unprocessed=0`. Records **durably quarantined per policy** belong to `resolved`; in-RAM-only errors do not.

### 17.3. Final Decision Invariant

\[
N_{\mathrm{resolved}}
=N_{\mathrm{success}}
+N_{\mathrm{rejected}}
+N_{\mathrm{failedDataQuarantined}}
+N_{\mathrm{otherAuthorizedTerminal}}.
\]

Never count `retry_attempts` as extra records, nor `spilled_records` as an exclusive disposition; a spilled-and-committed record remains one record.

### 17.4. Non-Duplication Invariant

A logical contribution with a defined identity/version must never apply twice to monetary totals due to retries, rebalances, or lost commit responses. When a new revision arrives for the same event ID, resolvers decide **replacement, delta, or conflict**, never defaulting to a brand-new payment.

### 17.5. Business Quality Invariant

Within the same currency, rule set, and final contribution set:

\[
\sum_{\mathrm{accepted\ contribution}}\mathrm{amount}
=\sum_{\mathrm{committed\ aggregate}}\mathrm{amountTotal},
\]

when each accepted contribution belongs to one group. For 1-to-many joins, sliding windows, and corrections, adjust expected sums per cardinality and event-time policies.

### 17.6. Output Version Invariant

Any `PUBLISHED` output must point to a confirmed manifest/commit carrying all required parts and exact rule/reference/source versions. Never expose staged data as final.

### 17.7. No Standard-Lowering Under Errors

When dependencies fail, gates choose tracked WAIT/RETRY/FAIL. Never skip amount checks, ack across missing offsets, or flip `COMMIT_UNKNOWN` to `SUCCESS` just to "keep the job moving".

## 18. Operational Observability: Why Is the Gate Blocking?

| Metric | Purpose |
|---|---|
| `gate_open_total{scope}` | Scopes cleared to proceed |
| `gate_blocked_total{reason}` | Gate rejections by stable reason code |
| `gate_blocked_duration_seconds` | Duration a gate remained closed |
| `oldest_unresolved_offset_age` | Age of the earliest gap |
| `fetched_next_offset` | Source read progress |
| `processed_max_offset` | Highest observed processed offset, **never use for ack** |
| `committed_decision_count` | Logical decisions committed per scope |
| `acknowledged_next_offset` | Safe source prefix |
| `confirmed_out_of_order_count` | Committed positions held behind earlier gaps |
| `sink_commit_unknown_total` | Commits awaiting reconciliation |
| `retry_pending_count` and `retry_exhausted_total` | Work lacking durable outcomes |
| `quarantine_committed_total` | Data errors persisted externally per policy |
| `business_rejected_total` | Valid policy-filtered records |
| `output_manifest_status` | Staged / Validated / Published |
| `reconciliation_gap_total` | Discrepancy between expected contributions and committed |
| `checkpoint_age_seconds` | Lag between state snapshots and sources |
| `watermark_lag_seconds` | Event-time progress delay |
| `active_window_state_bytes` | Pressure while windows await cleanup |
| `backpressure_wait_seconds` | Gate throttling impact on upstream |
| `owner_epoch_conflicts_total` | Stale attempts trying to commit after losing authority |

Never use per-record `eventId` as unbounded-cardinality metric labels. Detailed logs/traces may capture source positions, event IDs, rule versions, and operation IDs under proper sensitivity and retention controls.

### Actionable Alerts

- **Checkpoint stalled while sink commits rise:** early gap or unknown commit blocking prefix; inspect `oldestUnresolved`.
- **Processed rises while published stays flat:** check validation, staging, manifest commits, and sink lag.
- **Gate blocked on count mismatch:** verify filters/dedup/fan-out before assuming lost records.
- **Mass quarantines post-deploy:** likely schema drift or rule bug rather than sudden universal bad inputs.
- **Commit unknowns climbing with retries:** check operation idempotency/drivers and network health.
- **Watermark stalled while state grows:** separate idle inputs, backpressure, and failures.
- **Old workers still emitting results:** verify fencing and commit authority.

## 19. Gate and Fault-Injection Test Matrix

Tests should deliberately skew **read progress, computation progress, commit progress, and ack progress**.

| Test | Setup | Expected Gate Behavior |
|---|---|---|
| Empty input with real EOF | Confirmed manifest N=0 | Gate may GO if other criteria hold |
| N=0 from source read failure | Connection failed before fetch | Never treat as successful empty batch |
| Out-of-order callbacks | 104 finishes before 100 | Ack advances strictly by prefix |
| Mid-offset hole | 100,102,103 committed; 101 pending | Checkpoint stops before 101 |
| Commit unknown | Sink wrote then dropped response | WAIT/RECONCILE; never guess ack |
| Idempotent retry | Resend same operation ID | Single effect; gate opens after confirmation |
| Commit conflict | Same ID, differing payload | FAIL/CONFLICT, never ignore |
| Parse error | `amount="oops"` | `FAILED_DATA`; requires quarantine per policy |
| DLQ unavailable | Data error unpersisted | WAIT/FAIL; do not ack |
| Valid filter | `CANCELLED` | Terminal `REJECTED` per contract |
| Program defect | Broken invariant during aggregation | FAIL; block final output |
| Sink pre-commit timeout | Multiple attempts | Bounded retry; checkpoint holds |
| Retry budget exhausted | Dependency never recovers | PAUSE/FAILED, never convert to data error |
| Out-of-order sink commit | 104 committed, 103 pending | `nextAck` stops before 103 |
| Partial batch output | 19/20 parts staged | Manifest never publishes |
| Matching count, swapped IDs | One missing ID, one duplicate ID | Gate identity check catches bug |
| Grouped output | 1,000 inputs → 12 groups | `ΣgroupCount` reconciles with accepted |
| One-to-many join | One record yields 4 outputs | Reconcile fan-out rather than forcing `rows=N` |
| Cross-partition duplicate | Same `eventId` at two offsets | Resolver avoids double contribution |
| Revision alters amount | New revision updates old | Upsert/retraction keeps sum exact |
| Watermark reaches window end | Eligible for on-time firing | Sink gate still requires commit |
| Late event within retention | Window emitted, still mutable | New version, never sums two snapshots |
| Late event past retention | State purged | Side output/drop/backfill per policy |
| Checkpoint/state skew | Old state, new offset | Gate/recovery test catches mismatch |
| Crash after sink before ack | Replays from old offset | No duplicate effect |
| Stale attempt post-rebalance | A/B both return partials | Fencing ensures one logical contribution |
| Queue full | Cannot admit more | Backpressure/admission reject, no fake accept |
| Stop mid-drain | Tasks remain in flight | `PARTIAL_DRAIN`, replay path preserved |
| Manifest commit timeout | Publish outcome unknown | `COMMIT_UNKNOWN`, inspect version |
| Mismatched reference version | Two workers used different catalogs | Fail/segregate versions, never merge blindly |
| Coalesce latest state | Snapshots v1/v2 | Gate checks revision rather than demanding all updates |
| Key skew | One key lags far behind | Scoped gating avoids stalling independent keys unnecessarily |

### Testing Real Post-Crash State

Throwing in-JVM exceptions alone **cannot prove durability**. Production suites must kill processes/nodes or sever networks before/after sink commits, restart from real checkpoints, and reconcile durable ledgers against consumer-visible outputs.

When multiple attempts cover one logical range, test stale workers sending callbacks **after** new owners committed. Fencing must not live solely inside an old coordinator's memory.

## 20. Runbook: Pipeline Processed Data Yet Cannot Proceed

When a job stalls at a gate:

1. **Identify the blocked gate:** admission, record ack, per-key ordering, checkpoint epoch, window trigger, or batch publish.
2. **Gather exact scope:** source ID, partition, offset range, job/epoch, key/window, code/rule/reference versions.
3. **Compare the three cursors:** fetched/processed, sink committed, and acknowledged—never conflating them.
4. **Find the first gap:** `oldestUnresolved`, pending decisions, retry/DLQ failures, unknown commits, or missing output parts.
5. **Check quality:** data errors, mismatched IDs/counts/amounts/currencies, join cardinalities, duplicate partials.
6. **Check worker authority:** owner epoch, active attempt validity, checkpoint/state consistency.
7. **Resolve root cause:** repair/quarantine durably; safely retry infra; fix bugs and replay; reconcile unknown commits.
8. **Re-reconcile:** inspect logical contributions and published versions rather than trusting `SUCCESS` counters alone.
9. **Open the exact scoped gate** once evidence suffices—never relax validation just for throughput.
10. **Document incident and regression tests:** root cause, affected range, remediation, and recovery proof.

If source retention expired on an unconfirmed offset, never "`seek latest` and GO" while claiming intact results. Recover from alternate sources/backfills or report unrecoverable gaps per contract.

## 21. Pre-Deployment Design Checklist

Answer for every stage:

1. **What is the work unit and scope?** Raw message, logical event, key, window, source range, chunk, or job?
2. **Which steps must wait on which?** Can independent keys/partitions proceed in parallel?
3. **What defines success?** In-RAM computation, sink commit, durable decision, source ack, or published manifest?
4. **Where does the gate read proof?** Transaction logs, commit markers, source checkpoints, state snapshots, quality reports?
5. **Do counters match units?** Attempts, logical events, contributions, output rows, versions?
6. **How are progress gaps tracked?** `nextAck`, confirmed sets, pending retries, oldest gap?
7. **How are unknown commits handled?** Operation IDs, idempotent retries, and reconciliation?
8. **Do filtered/invalid records persist durable decisions?** When may they ack?
9. **Can program bugs commit wrong outputs silently?** Do direct oracles/invariants catch them?
10. **Do checkpoints and keyed/window state stay aligned?** Does retention cover replays/late windows?
11. **What authority does each worker/attempt hold?** Fencing tokens and versions?
12. **What happens when queues/spills fill?** Backpressure/rejection without silent drops?
13. **What happens on mid-run shutdown?** Drain deadlines, partial progress, and replay paths?
14. **Have all mandatory sinks committed?** Are any auxiliary side effects permitted to stay pending?
15. **When do final outputs publish?** Single object, transaction, or versioned manifest?
16. **Which metrics prove correctness?** Counts/amounts, source snapshots, checksums, identities, replay equivalence?
17. **How would you catch a prematurely opened gate?** Fault injection, production alerts, reconciliation gaps?

## 22. Practice Exercises

A sales platform reads a three-partition Kafka-like source; inputs:

```text
sourceId, partitionId, offset,
tenantId, eventId, revision,
status, region, currency, amount,
eventTime, referenceVersion
```

Pipeline:

```text
poll source
 -> parse / validate
 -> normalize / dedup
 -> join reference snapshot
 -> filter PAID
 -> groupBy(region,currency,5-minute-event-time-window)
 -> partial aggregate / global merge
 -> sink transaction + audit/quarantine
 -> source checkpoint
 -> publish dashboard/report
```

Incident context:

- Partition p0 processes offsets 100–109 concurrently; 107–109 wrote to sink while 104 is still retrying.
- Offset 103 has a bad amount; the parser caught it, yet the DLQ is unreachable.
- Offset 105 wrote to the DB yet lost its commit response.
- Partition p1 received zero new events for 30 minutes without an official EOF signal.
- Partition p2 aggregated using a different reference version than p0.
- A batch report has 20 output parts, with only 19 committed.
- Worker A rebalanced away yet still sent a partial after worker B took authority.
- A late correction shifted a transaction from HCM to HN after the on-time window already emitted.

Complete the following:

1. Identify all gates: per-record, per-partition checkpoint, per-window publication, whole-batch manifest. Specify **GO/WAIT/FAIL criteria** for each.
2. Compute p0's safe checkpoint, explaining why `maxCompletedOffset+1` fails. Propose how to track confirmed offsets and gaps.
3. Explain why offset 103 cannot ack despite `FAILED_DATA` existing in RAM; what proof is needed from the DLQ?
4. Design `operationId` and idempotent retry or transaction-status lookup for offset 105 in `COMMIT_UNKNOWN`.
5. Diagram a state machine separating `FETCHED`, `PROCESSED`, `SINK_COMMITTED`, `ACKED`, and `PUBLISHED`. Note which steps can execute concurrently.
6. Choose a rule/version gate preventing merging partials built from differing reference snapshots.
7. Explain why p1's silence does not equal finished. Propose a watermark/idleness policy and its effect on window gates.
8. Design versioned upserts/retractions for the late correction moving HCM → HN without adding both old and new amounts.
9. Propose an output manifest/transaction so readers never see a report missing its 20th part.
10. Design owner epochs/fencing so late callbacks from worker A fail the gate even if attempt A claims SUCCESS.
11. Write reconciliation equations from 1,000 logical inputs through dedup/filter/join/aggregate; distinguish output rows, attempts, and unique contributions.
12. Write Java 17 using `Map` or `TreeMap` to buffer per-partition confirmed-but-unacked positions alongside the next-epoch gate.
13. Design at least 12 fault-injection tests across parsing, decisions, DLQ, sink commits, checkpoints, rebalances, and publication.
14. Design a dashboard tracking fetched, processed attempts, committed decisions, checkpoints, oldest gap age, commit unknowns, pending quarantines, watermark lag, and manifest states.
15. Propose policies when RAM/spill fills while a gate blocks: bounded queues, pauses, retry budgets, or admission rejections without fake accepts.
16. Write a runbook for "dashboard shows 100% processed yet report unpublished", detailing how to locate missing output parts, unknown commit statuses, and pending data.

**Completion criteria:** a reviewer can explain precisely **which gate is blocking, why, which states are confirmed, where commit evidence lives, which checkpoint restores safely, and which data/version consumers are authorized to read**.

## Key Takeaways

**Computed results and observed progress are not enough to allow the next step.** Check the exact dependency scope, ensure records/groups/windows are decided, validation passes, sinks or side outputs committed, checkpoints cover a safe prefix, and the current attempt still owns publish authority. Infrastructure failures, unquarantined data errors, program defects, or `COMMIT_UNKNOWN` all require keeping gates closed.

In DATA_PROCESSING, separate **fetched → processed → committed → acknowledged → published** per each source/sink contract; pair idempotency and reconciliation with retries, consistent state/checkpoints with streaming, manifests with batch, owner fencing with distributed workers, and backpressure whenever progress blocks. **Open the gate only with proof preserving correctness and recoverability; never let callback counts, highest offsets, or an in-RAM `SUCCESS` flag stand in for genuinely committed results.**
