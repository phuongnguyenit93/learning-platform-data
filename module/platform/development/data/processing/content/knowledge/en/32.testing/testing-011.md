# Testing Checkpoint Recovery and State Compatibility

## 1. Why Is Recovery Testing Necessary?

In a **Data Processing** pipeline, data typically flows through multiple steps: normalization, filtering, transformation, grouping, joining, and aggregation. Java Collections and the Stream API handle single-run data well, yet for long-running, stateful, or distributed pipelines, a restart must resume accurately from the data already processed earlier.

For example, a system reads payment events, sums amounts per account, and writes results to a database. A worker might die after updating the sum yet before confirming it read the event. If recovery loses state, the system undercounts; if it re-reads while writing without deduplication, the system computes or writes twice.

A **checkpoint** is a durably persisted recovery point containing processing state and the information needed to resume reading inputs consistently. **Recovery testing** verifies that a pipeline produces the same business outcomes after failures as during normal runs, under the system's promised processing guarantees. **State compatibility testing** verifies that a new application version can still decode, interpret, and use state persisted by an older version.

After this lesson, learners can:

- Distinguish state snapshots, consistent checkpoints, offsets, replays, and completed checkpoints.
- Design tests comparing results before and after failures at multiple checkpoint moments.
- Verify compatibility of serializers, schemas, partition keys, operator IDs, and window configs.
- Separate state **exactly-once** guarantees from external **output** exactly-once guarantees.
- Build repeatable test suites for pipeline upgrades or parallelism changes.

## 2. What Must a Valid Checkpoint Contain?

Suppose a pipeline reads an ordered event log:

~~~text
Event source -> normalize -> filter -> aggregate by accountId -> sink
                     |                       |
               offset/position      totals, dedupe IDs,
                                    window/timer if any
~~~

| Component | Role During Recovery | Common Mistakes |
| --- | --- | --- |
| Source read position | Determines which input portion to re-read | Restoring state from time A with offset from time B |
| Operator state | Holds aggregations, join buffers, seen keys, window state | Totals reset; pending join records lost |
| Checkpoint metadata | Identifies version, operator, serializer, checkpoint ID | Reading wrong checkpoint or undecodable bytes |
| Watermarks/timers if any | Preserves event-time processing and result triggers | Windows fire at wrong times; timers re-fire or get skipped |
| Sink state/transactions | Keeps external results consistent with snapshot | Already-written outputs get rewritten on replay |

A plain copy of a Java `Map` or `List` alone does not form a consistent checkpoint. In distributed pipelines, operators and sources may process different events at the same wall-clock instant. A framework's checkpoint mechanism typically coordinates sources, operators, and sinks via barriers or corresponding snapshot protocols to persist a **logically consistent point**. How offsets, buffers, watermarks, and timers are stored depends on the framework; tests must verify the exact guarantees of the system in use.

In batch processing, recovery can use committed input segments and intermediate outputs. In streaming, state, source progress, and sinks usually must stay synchronized. In distributed processing, rescaling or repartitioning adds the problem of remapping state to new workers.

### State and Offset Out-of-Sync Scenario

~~~text
T0: Read e0, e1; total A = 150
T1: Complete checkpoint C1 = (nextOffset = 2, total A = 150)
T2: Read e2; total A = 180; output may already be sent
T3: Process crashes before checkpoint C2 completes
T4: Restore C1, re-read from offset 2
T5: Reprocess e2; total A = 180
~~~

Restoring total A = 150 while resuming at offset 3 drops e2. Restoring total A = 180 while resuming at offset 2 double-counts e2. Pairing **state and source position within the same checkpoint** is a foundational invariant.

## 3. Define Correctness Criteria Before Writing Tests

First, choose a fixed input dataset and run the pipeline failure-free to establish a **baseline**. Then run the exact same data with fault stops, checkpoint recoveries, and compare against the baseline.

Criteria to measure separately:

1. **Final state:** aggregate values, record counts, dedup key sets, join buffers, and window state match expected outcomes.
2. **Source progress:** every event in test scope is processed per replay policy; none are skipped or double-advanced past offsets.
3. **Effective output:** sink-committed records match expected counts and contents. If the system only guarantees at-least-once, tests must show how the sink or app handles duplicates.
4. **Event time:** windows, watermarks, timers, and late data resolve per published configuration.
5. **Durability:** only completed, verifiable, version-compatible checkpoints are selected for recovery; corrupt or partial checkpoints must be rejected or skipped safely.

Do not default to comparing full global output order across multiple workers because cross-partition order can vary. When business does not require global order, compare by key, record sets, multisets, or aggregations; still verify **per-key ordering** if promised by the pipeline.

### At-Most-Once, At-Least-Once, and Exactly-Once

| Guarantee | Expectation on Failure & Replay | What to Verify |
| --- | --- | --- |
| At-most-once | Unfinished data may be lost | Do not treat data loss as a bug if matching contract |
| At-least-once | Replayable data is not lost, yet may be reprocessed | Idempotency/deduplication in business logic and sink |
| State exactly-once | Each logical event affects recovered state only once | State and source position stay consistent across checkpoints |
| End-to-end exactly-once | Externally committed outputs are also never duplicated | Transactions, idempotent upserts, or unique keys at sink |

**Note:** a framework supporting exactly-once checkpoints does not automatically turn HTTP calls, emails, or external DB INSERTs into exactly-once operations. A side effect executed right before a crash can fire again on replay without commit coordination or deduplication.

## 4. Designing Recovery Tests with Fault-Injection Points

A test scenario should control time, inputs, target checkpoints, and fault timing:

1. Initialize a finite source and clean state; run **failure-free** once to obtain a baseline.
2. Run from the start, letting checkpoint C complete at a deterministic point.
3. Process several more events, then **inject a fault** at the chosen point: kill the process, throw an exception, drop connections, or stall the worker.
4. Discard the old processor object so no in-memory state is accidentally reused. Create a fresh instance, restore from checkpoint C, and replay uncheckpointed log segments.
5. Run until the source finishes or reaches a test mark; compare state, committed outputs, offsets, errors, and metrics against the baseline.
6. Repeat the test across multiple checkpoint boundaries; give each test isolated namespaces, checkpoint directories, and test sinks.

| Fault-Injection Point | What Must Be Proven |
| --- | --- |
| Before checkpoint starts | Recovers from the prior completed checkpoint |
| Mid-snapshot write | Partial writes are never treated as valid checkpoints |
| Snapshot written but not yet confirmed complete | Incomplete checkpoint is never mistakenly used |
| Immediately after checkpoint completes | Boundary inputs are neither dropped nor duplicated |
| After sink write but before progress confirmation | Replay causes no contract-violating duplicate effective outputs |
| Mid-checkpoint across multiple partitions | Never restores mismatched state/offset points |
| Multiple consecutive restarts | Recovery repeats cleanly without accumulating errors |

For transactional sinks, test *prepare/pre-commit*, commit, and abort states per protocol. For upsert sinks, test stable upsert keys and final values. For append-only sinks, add reconciliation strong enough to catch duplicated rows.

## 5. Java 17 and JUnit 5 Example: Simulating Consistent Checkpoints

The example models a pipeline aggregating amounts per account. A checkpoint holds **next record index**, **per-account totals**, and **seen event IDs**. During processing, duplicate-ID records advance the log position without adding amounts again.

This is a logic-level test using immutable in-memory snapshots to illustrate the state + offset invariant. It does not replace real framework durable checkpoints, distributed barrier protocols, or sink commits.

~~~java
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckpointRecoveryTest {
    record Event(String id, String accountId, long amountCents) {}

    record Checkpoint(
            int nextIndex,
            Map<String, Long> totals,
            Set<String> seenIds) {
        Checkpoint {
            totals = Map.copyOf(totals);
            seenIds = Set.copyOf(seenIds);
        }
    }

    static final class Processor {
        int nextIndex;
        final Map<String, Long> totals = new HashMap<>();
        final Set<String> seenIds = new HashSet<>();

        void accept(Event event) {
            if (seenIds.add(event.id())) {
                totals.merge(
                        event.accountId(), event.amountCents(), Math::addExact);
            }
            nextIndex++; // Source progress advances, even on duplicate IDs.
        }

        Checkpoint snapshot() {
            return new Checkpoint(nextIndex, totals, seenIds);
        }

        static Processor restore(Checkpoint checkpoint) {
            Processor result = new Processor();
            result.nextIndex = checkpoint.nextIndex();
            result.totals.putAll(checkpoint.totals());
            result.seenIds.addAll(checkpoint.seenIds());
            return result;
        }
    }

    @Test
    void restoresStateAndSourcePositionAfterCrash() {
        List<Event> log = List.of(
                new Event("e1", "A", 100),
                new Event("e2", "A", 50),
                new Event("e2", "A", 50), // Duplicate in source.
                new Event("e3", "B", 70));

        Processor baseline = new Processor();
        log.forEach(baseline::accept);

        Processor interrupted = new Processor();
        interrupted.accept(log.get(0));
        interrupted.accept(log.get(1));
        Checkpoint completed = interrupted.snapshot(); // nextIndex = 2
        interrupted.accept(log.get(2)); // Not yet in checkpoint.

        // Simulate losing the entire process and uncheckpointed state.
        Processor recovered = Processor.restore(completed);
        for (int i = completed.nextIndex(); i < log.size(); i++) {
            recovered.accept(log.get(i));
        }

        assertEquals(Map.of("A", 150L, "B", 70L),
                recovered.snapshot().totals());
        assertEquals(baseline.snapshot().totals(),
                recovered.snapshot().totals());
        assertEquals(baseline.snapshot().seenIds(),
                recovered.snapshot().seenIds());
        assertEquals(log.size(), recovered.snapshot().nextIndex());
    }
}
~~~

This test catches bugs where restore keeps post-checkpoint sums while replaying from the checkpoint offset. It also catches snapshots saving sums without saving the deduplication ID set.

In real systems, add integration tests that stop and restart the JVM or container, load checkpoints from durable storage, run replayable sources, and inspect committed sink state. Never reuse source, sink, or cache instances from the prior run.

## 6. State Compatibility Across Version Upgrades

Checkpoints outlive individual program versions. If an older build wrote structure V1 and a newer build only understands V2, the pipeline may fail to start—or worse, start cleanly while misinterpreting data.

Compatibility spans **serialized bytes**, **business meaning**, and **how state attaches to operators**:

| Change from V1 to V2 | Risk | Testing Approach |
| --- | --- | --- |
| Add optional field with explicit default | Missing field read; wrong default applied | Restore real V1 snapshot, verify defaults and outputs |
| Rename field | Data loss if decoder ignores old name | Test controlled aliases/migrations |
| Widen `int` to `long` | Old and new serializers encode differently | Test reading V1 payloads; test overflow and conversion |
| Remove field, change currency unit or timezone | Schema decodes yet data meaning shifts | Check business invariants and explicit migrations |
| Change state type (Map/List/Value), key serializer | State unreadable or unredistributable | Test restore compatibility in engine; fail clearly if unsupported |
| Change operator ID, state name, or topology | Old state fails to rebind to right operator | Test stable UID/mapping and topology-change behavior |
| Change partition key, parallelism, partition count | Keys move workers; hash or partitioning shifts | Test rescaling and key-based state redistribution |
| Change window, watermark, TTL, or timers | Temporal outputs shift despite unchanged schema | Test open windows, timers, late data, and TTL |

There is no universal rule that adding a field is always compatible: it depends on the serializer, schema rules, and framework defaults. Avro, Protobuf, Kryo, Java Serialization, and dedicated state serializers follow different evolution rules. Always test with **the exact production serializer and config**.

### Example of a Controlled Migration

V1 stores totals, read position, and processed IDs. V2 adds metadata *lastTouchedMs*, unused in summation. Migration can initialize empty metadata without changing calculation semantics:

~~~java
record StateV1(
        int nextIndex,
        Map<String, Long> totals,
        Set<String> seenIds) {}

record StateV2(
        int nextIndex,
        Map<String, Long> totals,
        Set<String> seenIds,
        Map<String, Long> lastTouchedMs) {}

static StateV2 migrateV1(StateV1 oldState) {
    return new StateV2(
            oldState.nextIndex(),
            Map.copyOf(oldState.totals()),
            Set.copyOf(oldState.seenIds()),
            Map.of()); // New metadata: no timestamp history yet.
}
~~~

This code illustrates only **transforming already-decoded data**. Real compatibility tests must read **actual checkpoint bytes written by V1**, run V2 decoders/migrations, and then continue processing new data. If new metadata drives TTL state eviction, never blindly substitute current wall-clock time for missing timestamps: define explicit transition rules and test that old state is neither evicted prematurely nor retained forever.

Never allow recovery automatically when format or version cannot be identified. Compatibility failures should surface explicitly while preserving the old checkpoint untouched for rollback or verified migration tools.

## 7. Golden Checkpoints and Upgrade/Rollback Testing

A migration test constructing `StateV1` using V2 code can miss serializer differences. Better: generate **golden checkpoints** using the real V1 program, tag their versions, and freeze fixtures:

1. Run V1 on a deterministic source; stop at a completed checkpoint/savepoint and store both the artifact and verifiable metadata.
2. Boot V2 from that artifact; confirm serializers decode cleanly and every operator receives its state.
3. Process remaining data; reconcile aggregations, side outputs, timers, and sink results against the business baseline.
4. Test edge states: empty state, large values, Unicode keys, duplicates, unclosed windows, and state near/past TTL.
5. If rollback is required, test recovering V1 from an appropriate checkpoint. Never assume V1 can read checkpoints written by V2; rollback may require retaining pre-upgrade V1 checkpoints.

Maintain critical fixtures across multiple versions: V1 → V2 and V2 → V3, plus V1 → V3 if skipping a version is supported. Record artifact checksums/hashes to catch accidental fixture edits; never commit secrets from production data into test repositories.

**Checkpoints and savepoints do not always share the same purpose or migration contract.** Some frameworks design savepoints for controlled upgrades, whereas regular checkpoints optimize crash recovery. Check your engine's documentation and pick the right artifact type for upgrade tests.

## 8. Testing in Stateful, Windowed, and Distributed Pipelines

Simple aggregations do not cover a real data pipeline. Each state type needs dedicated test scenarios.

| Pipeline Type | Data / Conditions to Create | Post-Recovery Oracle |
| --- | --- | --- |
| Keyed aggregation | Multiple accountIds, duplicate event IDs | Per-key totals and dedup sets match |
| Event-time windows | Records near window edges, advancing watermark | Each window emits per policy; no lost timers |
| Two-stream join | One side arrives before checkpoint, the other after | Pending join records restore and match once per contract |
| Multi-stage batch | Crash after writing partial output partitions | Only committed outputs advance; retries write no corrupt data |
| Backpressure | Slow sink and full queues/buffers at checkpoint time | Pipeline handles errors safely without losing state or hanging |
| Distributed/rescale | Change parallelism 2 → 3 workers or reassign keys | Every key restores to right state after redistribution; global sum unchanged |
| TTL/compaction | Nearly expired state across checkpoints over hours | Evicts/retains state per config; restore never resurrects expired data illegally |

For event time, separate **source arrival order**, **event time**, **processing time**, and **watermarks**. Tests should use watermark-controllable sources or fake clocks rather than sleeps and wall-clock time. Late records must enter the exact branch defined by policy: drop, side output, or window update.

In the Java Stream API, `collect/groupingBy` computes outputs in a single pass with no built-in checkpointing. If building a custom stateful pipeline over Java Collections, design state persistence, recovery, validation, and snapshot commits explicitly. With streaming engines like Flink, Spark Structured Streaming, or Kafka Streams, use official checkpoint/state-store mechanisms and run integration tests on the real runtime; serializer support, watermarks, savepoints, and transaction details vary.

## 9. Avoiding False-Green Tests

Common mistakes:

- **Testing only that the process restarted:** a pipeline can technically recover while silently losing sums or timers.
- **Comparing only read record counts:** duplicates can alter monetary values or join results even when final row counts look right.
- **Reusing in-memory state:** tests never exercise real serialization and storage recovery.
- **Injecting faults only after completed checkpoints:** misses half-written snapshots, pre-commit transactions, and replays after side effects.
- **Creating V1 fixtures with V2 serializers:** misses failures decoding legacy data formats.
- **Checking state without checking sinks:** misses duplicate emissions pushed to external systems.
- **Using wall-clock time or non-deterministic sources:** tests flake intermittently, blurring recovery bugs and race conditions.
- **Ignoring config changes:** unchanged code with altered partitioners, TTLs, timezones, or worker counts can still corrupt outputs.

When encountering a corrupt checkpoint, tests must verify the system falls back to an earlier completed checkpoint **if the framework supports it**, or fails clearly and halts safely. Never silently adopt an unverified snapshot as valid state.

## 10. Recommended Test Tiers for CI

Split into three tiers to balance feedback speed and bug-finding depth:

| Tier | When to Run | Scope |
| --- | --- | --- |
| Unit / property-based | Every state-logic change | Snapshot/restore invariants, duplicate IDs, pure migrations, data boundaries |
| Integration with engine + test storage + test sink | Every PR touching checkpoints or state | Real kill/restart, durable snapshots, offsets, replays, effective outputs |
| Upgrade / rescale / end-to-end | Pre-release and serializer/topology changes | Multi-version golden checkpoints, parallelism changes, documented rollbacks, windows/timers |

With property-based testing, generate diverse event sequences and crash locations. The core property is:

~~~text
normalize(output_commit(run_without_crash, inputs))
    == normalize(output_commit(run_with_crash_restore, inputs))

state_final(run_without_crash, inputs)
    == state_final(run_with_crash_restore, inputs)
~~~

Both sides must match only within defined guarantee scopes; for instance, an append-only sink in an at-least-once pipeline may contain duplicate records if non-idempotent. Use identical data and seeds to reproduce failures. Alongside content assertions, log checkpoint IDs, offsets, state versions, fault-injection points, and failure reasons.

For operational monitoring, track **checkpoint duration**, **recovery duration**, **state size**, **checkpoint failures**, **post-restart lag**, and **duplicated or rejected outputs**. Never infer data loss solely from checkpoint intervals: as long as sources retain replayable logs and offsets/state stay synchronized, work since the last checkpoint can be reprocessed.

## 11. Acceptance Checklist

A change affecting checkpoints or state structures is ready when:

- [ ] A deterministic baseline and business-result oracle exist.
- [ ] Recovery from completed checkpoints is tested for faults before, during, and after checkpointing.
- [ ] State, source position, and sink outputs are verified consistent under processing guarantees.
- [ ] Scenarios include duplicate replays, multiple restarts, and corrupt/partial checkpoints.
- [ ] Windows, joins, timers, watermarks, TTLs, or rescaling are tested if used by the pipeline.
- [ ] Real golden checkpoints from supported prior versions are loaded and continued past upgrade.
- [ ] Handling of incompatible changes and rollbacks is verified.
- [ ] Tests run independently and reproducibly with logs identifying checkpoints and fault points.

## 12. Self-Check Questions

1. Why can restoring aggregate state without restoring the offset from the exact same point cause lost or duplicated data?
2. If state checkpoints are exactly-once yet the sink sends non-idempotent HTTP requests, are outputs exactly-once? What else must be tested?
3. Is adding `lastTouchedMs` to state always backward-compatible? Why does TTL change the answer?
4. Why are actual V1-generated checkpoint bytes more trustworthy than building V1 objects in V2 code?
5. When increasing worker count from 2 to 3, what must be compared to prove keyed state restored accurately?

Reliable recovery is proven only when a pipeline **resumes accurate business outcomes after failures** while **reading historical state under upgrade commitments**. Testing must cover state, offsets, sinks, event time, and version boundaries—not merely verify that the process restarted.
