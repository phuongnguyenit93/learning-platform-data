# Comparing Full Recomputation Against Incremental Processing

> **Chapter: Testing — `DATA_PROCESSING` module.** In pipelines performing normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections/Stream API, results can be rebuilt from the entire dataset (*full recomputation*) or maintained by applying new changes (*incremental processing*). This lesson guides using full recomputation as a baseline, building repeatable tests, and reconciling across batch, streaming, or distributed pipelines. State, time windows, backpressure, failures, and sinks all directly affect how comparisons are made.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish full recomputation from incremental updates by **data semantics**: append-only, upsert, update, and delete.
2. Select a **consistent input cut point** to compare both results without false mismatches from a changing source.
3. Implement an independent baseline and a stateful incremental processor, verified with Java 17 / JUnit 5 examples.
4. Design test cases for replays, duplicates, out-of-order events, deletes, group key changes, mid-run crashes, and late windows.
5. Reconcile by key, by window, and overall; classify discrepancies and diagnose root causes prior to production operation.

## 2. Two Processing Approaches and Questions to Answer

Suppose a system aggregates revenue from `PAID` orders grouped by customer.

| Approach | Mechanism | Strengths | Main Risks |
| --- | --- | --- | --- |
| **Full recomputation** | Read source snapshot/log at a fixed cut point, rebuild state, and re-aggregate everything | Easy to use as a baseline; independent of prior run state | Expensive in time and resources; wrong if source snapshot is inconsistent |
| **Incremental processing** | Keep current state/totals; apply incoming change records one by one | Efficient for large sources, low latency | Easy to miss records, double-count, mishandle updates/deletes, or lose checkpoints |

Both approaches must share the **exact same business contract**. Full recomputation is not guaranteed error-free: if both share a buggy normalization function, both outputs will still match. Therefore, add small hand-calculated fixtures, independent invariants, and tests at source/sink boundaries.

### 2.1. Append-Only Case

When each event represents an **immutable, unique** increment, per-key totals can update via:

\[
T_{k}^{(n+1)} = T_k^{(n)} + \Delta_{k}^{(n+1)}
\]

Here `Δ` is the valid contribution of the new event. This formula holds only when each event applies once by business identity or goes through deduplication. Re-reading an event after a crash and adding it again corrupts the sum.

### 2.2. Updates and Deletes Case

With **CDC/upserts** (where a new record is the *current* state image of an order), adding the full amount of every message is wrong. When `o1` changes from `100` to `150` cents, the sum must increase by `50`, not `150`. When `o1` is deleted or transitions from `PAID` to `CANCELLED`, its prior contribution must be retracted.

Define `contribution(order)` as cents if the order is `PAID`, or `0` otherwise. For an order-change event:

\[
T'_k = T_k - C_k(old) + C_k(new)
\]

`C_k` is the contribution specifically for **key k**. If the customer changes from `A` to `B`, subtract from `A` and add to `B`. If the record is deleted, `new` contributes nothing. Distinguishing these two models is essential to avoid writing invalid tests.

## 3. Compare Only at a Consistent Data Cut Point

```mermaid
flowchart LR
    I[Change log / source snapshot] --> C{Choose data cut point}
    C --> F[Read full history up to cut and recompute]
    C --> N[Restore state and apply incrementally up to cut]
    F --> J[Normalize output]
    N --> J
    J --> V{Compare by key / window}
    V -->|Match| P[Pass at test cut]
    V -->|Mismatch| D[Diagnose, replay, reconcile]
```

Reconciliation is meaningful only when both branches observe **the exact same change set and rule version**. For example, full recomputation reading up to offset `1000` while the incremental branch processed up to `1030` legitimately differs; that is not an algorithm bug.

Record at minimum:

- **Source and cut point:** snapshot ID or batch ID; for partitioned logs, a `partition → offset` vector (or equivalent positions), not one arbitrary global number.
- **Rule version:** versions of schema, normalization, filter predicates, joins, and rounding/money rules.
- **Key and time scope:** which customers, which event-time windows, timezone, watermark, and late-update policies.
- **Completion status:** full snapshot read consistently; incremental applied every change up to the cut and committed required transactions.
- **Sink observation:** committed/published data rather than staging outputs mid-write.

In batch, freeze input files using a manifest listing files, checksums, and batch ID. In databases, use appropriate snapshot/transaction isolation so tables do not mutate mid-read. In streaming, freeze per-partition positions and wait for state/sinks to converge to that exact offset vector. When multiple uncoordinated sources lack a shared snapshot, define a logical boundary and document comparison limits; never claim full reconciliation while sources remain at different versions.

## 4. Practical Problem: Reconciling Customer Revenue

Suppose a CDC log has records `{orderId, version, value}`:

- `orderId` is a stable order identifier.
- `version` increases **monotonically per `orderId`**, not necessarily globally across orders.
- `value` holds the current state image `(customerId, amountCents, status)`; `null` represents a tombstone (order deletion).
- Two messages sharing `orderId` and `version` are valid only when they hold identical `value`. Differing payloads indicate a source version conflict requiring error reporting or quarantine.
- Only `PAID` orders with `amountCents > 0` contribute to totals. Money uses integer cents; inputs are pre-normalized upstream.

Example log:

| Step | Change | Correct Totals After Step (cents) |
| --- | --- | --- |
| 1 | `o1 v1`: A, `100`, PAID | `A=100` |
| 2 | `o2 v1`: A, `200`, PENDING | `A=100` |
| 3 | `o2 v2`: A, `200`, PAID | `A=300` |
| 4 | `o1 v2`: A, `150`, PAID | `A=350` |
| 5 | `o3 v1`: B, `50`, PAID | `A=350, B=50` |
| 6 | `o2 v3`: B, `200`, PAID (customer changed) | `A=150, B=250` |
| 7 | `o3 v2`: tombstone | `A=150, B=200` |

Replaying `o2 v1` after step 7 leaves results **unchanged** because `o2 v3` is already newer. Replaying `o3 v2` (tombstone) keeps B at `200`: you must retain the tombstone version rather than deleting version metadata and letting stale events resurrect the order.

## 5. Implementing Both Algorithms in Java 17

The illustration below provides two independent methods in one class. One reads the **entire change list** and builds snapshots by highest version; the other updates incrementally from a prior `State`. Both use immutable `Map`s so old state never mutates, and `Math.addExact`/`subtractExact` so `long` overflow never occurs silently.

Create `Reconciliation.java`:

```java
package example.processing;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class Reconciliation {
    private Reconciliation() {}

    public enum Status { PAID, PENDING, CANCELLED }

    public record Order(String customerId, long amountCents, Status status) {
        public Order {
            if (customerId == null || customerId.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    // value == null means delete; version increases per orderId.
    public record Change(String orderId, long version, Order value) {
        public Change {
            if (orderId == null || orderId.isBlank() || version <= 0) {
                throw new IllegalArgumentException("Invalid orderId/version");
            }
        }
    }

    public record Versioned(long version, Order value) {}

    public record State(Map<String, Versioned> latest,
                        Map<String, Long> totals) {
        public State {
            latest = Map.copyOf(latest);
            totals = Map.copyOf(totals);
        }

        public static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    // Method 1: baseline. Each call reads the entire log up to cut.
    public static Map<String, Long> fullRecompute(List<Change> log) {
        Map<String, Versioned> latest = new HashMap<>();
        for (Change change : log) {
            Versioned prior = latest.get(change.orderId());
            if (prior == null || change.version() > prior.version()) {
                latest.put(change.orderId(),
                        new Versioned(change.version(), change.value()));
            } else if (change.version() == prior.version()
                    && !Objects.equals(change.value(), prior.value())) {
                throw new IllegalArgumentException("Conflicting version");
            }
        }

        Map<String, Long> totals = new HashMap<>();
        for (Versioned versioned : latest.values()) {
            Order order = versioned.value();
            if (order != null && order.status() == Status.PAID
                    && order.amountCents() > 0) {
                totals.merge(order.customerId(), order.amountCents(),
                        Math::addExact);
            }
        }
        return Map.copyOf(totals);
    }

    // Method 2: incremental per-change processing without mutating input state.
    public static State apply(State state, Change change) {
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(change, "change");
        Versioned old = state.latest().get(change.orderId());
        if (old != null) {
            if (change.version() < old.version()) return state; // stale
            if (change.version() == old.version()) {
                if (!Objects.equals(change.value(), old.value())) {
                    throw new IllegalArgumentException("Conflicting version");
                }
                return state; // duplicate, no effect
            }
        }

        Map<String, Long> totals = new HashMap<>(state.totals());

        // Retract prior contribution, even if customerId changed.
        if (old != null && old.value() != null
                && old.value().status() == Status.PAID
                && old.value().amountCents() > 0) {
            Order previous = old.value();
            long after = Math.subtractExact(
                    totals.getOrDefault(previous.customerId(), 0L),
                    previous.amountCents());
            if (after == 0) totals.remove(previous.customerId());
            else totals.put(previous.customerId(), after);
        }

        Order current = change.value();
        if (current != null && current.status() == Status.PAID
                && current.amountCents() > 0) {
            long after = Math.addExact(
                    totals.getOrDefault(current.customerId(), 0L),
                    current.amountCents());
            totals.put(current.customerId(), after);
        }

        Map<String, Versioned> latest = new HashMap<>(state.latest());
        latest.put(change.orderId(),
                new Versioned(change.version(), change.value()));
        return new State(latest, totals);
    }
}
```

Key design details in the code:

1. `State.latest` retains the highest version **including tombstones**. Removing the entry from `latest` on tombstone would allow older messages to recreate the order.
2. On update, `apply` retracts the old state's contribution and then adds the new contribution. This properly handles amount edits, `status` transitions, `customerId` changes, and deletes.
3. `State` and its maps are copied on update; if addition overflows, the method throws and the previous state **is never partially mutated**.
4. The baseline aggregates totals **from the final snapshots**, never summing every CDC message directly. That keeps semantics identical between both algorithms.
5. `fullRecompute` picks the highest version when scanning the log; `apply` skips late stale versions. Both are valid only when `version` provides a reliable per-order ordering.

**Limitations of the example:** the code models state in RAM and forbids `null` elements inside `List<Change>`. It does not provide checkpoints, transactions, retention, parallelism, or DB writes. When inputs share `(orderId, version)` with differing payloads, conflicts should be caught right at ingestion via unique constraints or validation—even if that version is older than current. Real applications need explicit schemas/IDs, metadata, and tombstone retention rules. Under concurrent updates, serialize or synchronize read-modify-write state transitions per `orderId` and per-key totals.

## 6. Testing Equivalence After Every Log Prefix

Never compare only at the end of a run. If one update produces a wrong sum and a later update accidentally offsets it, end-only checks miss the bug. Comparing after **every prefix** pinpoints the exact first change causing divergence.

Create `ReconciliationTest.java` with JUnit 5:

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import example.processing.Reconciliation.Change;
import example.processing.Reconciliation.Order;
import example.processing.Reconciliation.State;
import example.processing.Reconciliation.Status;

class ReconciliationTest {

    private static Change upsert(String id, long version,
                                 String customer, long cents, Status status) {
        return new Change(id, version, new Order(customer, cents, status));
    }

    @Test
    void incrementalEqualsRecomputeAtEveryPrefix() {
        List<Change> log = List.of(
                upsert("o1", 1, "A", 100, Status.PAID),
                upsert("o2", 1, "A", 200, Status.PENDING),
                upsert("o2", 2, "A", 200, Status.PAID),
                upsert("o1", 2, "A", 150, Status.PAID),
                upsert("o3", 1, "B", 50, Status.PAID),
                upsert("o2", 3, "B", 200, Status.PAID),
                new Change("o3", 2, null));

        State state = State.empty();
        List<Change> prefix = new ArrayList<>();
        for (Change change : log) {
            prefix.add(change);
            State before = state;
            state = Reconciliation.apply(state, change);
            assertEquals(Reconciliation.fullRecompute(prefix), state.totals(),
                    () -> "Mismatch after " + change);
            assertNotSame(before, state); // new version always yields new state
        }
        // Independent hand-calculated oracle, not just comparing two methods.
        assertEquals(Map.of("A", 150L, "B", 200L), state.totals());
    }

    @Test
    void replayAndOlderVersionDoNotDoubleCountOrResurrect() {
        Change first = upsert("o1", 1, "A", 100, Status.PAID);
        Change update = upsert("o1", 2, "A", 150, Status.PAID);
        State state = Reconciliation.apply(
                Reconciliation.apply(State.empty(), first), update);

        assertEquals(state, Reconciliation.apply(state, first));  // stale
        assertEquals(state, Reconciliation.apply(state, update)); // replay

        Change delete = new Change("o1", 3, null);
        State removed = Reconciliation.apply(state, delete);
        assertEquals(Map.of(), removed.totals());
        assertEquals(removed, Reconciliation.apply(removed, first));
        assertEquals(removed, Reconciliation.apply(removed, delete));
    }

    @Test
    void duplicateVersionWithDifferentContentIsAnError() {
        State state = Reconciliation.apply(State.empty(),
                upsert("o1", 1, "A", 100, Status.PAID));
        assertThrows(IllegalArgumentException.class, () ->
                Reconciliation.apply(state,
                        upsert("o1", 1, "A", 999, Status.PAID)));
    }

    @Test
    void emptyResultAndOverflowHaveExplicitContracts() {
        assertEquals(Map.of(), Reconciliation.fullRecompute(List.of()));
        assertEquals(Map.of(), State.empty().totals());

        State first = Reconciliation.apply(State.empty(),
                upsert("o1", 1, "A", Long.MAX_VALUE, Status.PAID));
        assertThrows(ArithmeticException.class, () ->
                Reconciliation.apply(first,
                        upsert("o2", 1, "A", 1, Status.PAID)));
        assertEquals(Map.of("A", Long.MAX_VALUE), first.totals());
    }
}
```

In a project with JUnit Jupiter on the test classpath, `@Test` methods run as standard unit tests. The code demonstrates algorithms and contracts; compiling/running with dependencies belongs to project build verification. When comparing floating-point data, avoid naive `==` comparisons: `double` addition is not strictly associative and introduces rounding error. For money, prefer `long` cents or `BigDecimal` with consistent rounding rules.

## 7. Reconciliation Case Matrix

| Test Case | Full Recomputation Baseline | Incremental Must Guarantee |
| --- | --- | --- |
| Empty input | `{}` | Empty state, no phantom groups |
| Add one `PAID` | Increases corresponding key total | Adds once by exact cents |
| Add `PENDING`/`CANCELLED` | Totals unchanged | Not mistakenly added |
| Update amount `100` to `150` | Counts only `150` from new version | Subtracts `100`, adds `150` |
| Transition `PENDING → PAID` | Counts current value | Adds upon status change |
| Transition `PAID → CANCELLED` | No longer contributes | Retracts prior contribution |
| Key change `A → B` | A decreases, B increases | Updates **both groups** |
| Tombstone/delete | Excludes record from sum | Decreases sum; still retains delete version |
| Replay same `id/version` | Single final state | Neither adds nor subtracts again |
| Stale message arriving after newer | Picks highest version | Ignores stale version |
| Same version with different payload | Signals data conflict | Never accepts silently |
| Multiple orders per customer | Per-customer sum | Independent of inter-order arrival order |
| `0`, `Long.MAX_VALUE`, overflow | Follows arithmetic contract | Never silently wraps/overflows |
| Checkpoint/restart | Computed over frozen dataset | Restores and replays to matching result |
| Invalid data | Bad records have stats/quarantine rules | Never silently drops, skewing input set |

For other business metrics, rewrite both oracle and aggregation rules. For example: `COUNT(DISTINCT customerId)` cannot be maintained merely by counting events when deletes exist; averages must store **sum and count** and compute `sum / count` from state; `min/max` with deletes requires a multiset structure or partial recomputation; joins can emit multiple outputs per input, altering cardinality.

## 8. Useful Invariants and Metamorphic Checks

Beyond fixed fixtures, verify these properties across randomly generated change sequences. Use fixed seeds to reproduce failures; property-based libraries like jqwik can generate data and shrink counterexamples.

### 8.1. Equivalence at Every Cut Point

For prefix log `L[0..n]` and incremental state `S_n`, the key condition is:

\[
\operatorname{incremental}(L[0..n]).totals
= \operatorname{fullRecompute}(L[0..n])
\]

Check after every event or after controlled batches based on cost. Upon mismatch, capture the **smallest failing prefix**, the triggering event, pre/post state, and per-key outputs for fast reproduction.

### 8.2. Replays and Permitted Reordering

- **Repeating the same message:** `apply(apply(s,e),e) = apply(s,e)` for identical `id/version/payload`. Valid only under deduplication contracts like the example.
- **Stale event:** a `version` lower than the applied version leaves state unchanged.
- **Reordering across different orders:** final state must match as long as each `orderId` has meaningful version ordering and no payload conflicts or overflows occur; do not apply unconditionally to order-sensitive operations.
- **Splitting and concatenating batches:** processing `batchA` followed by `batchB` equals processing both together from the same initial state.
- **Delete after upsert:** the record's contribution disappears, and older versions must not resurrect it on replay.

All checks should compare **keyed maps**, independent of `HashMap` iteration order. For ordered outputs like top-N, agree on sort keys and *tie-breakers*.

### 8.3. Comparing Against an Independent Oracle

If baseline and incremental share the same flawed logic, matching each other proves too little. Add tests with hand-calculated answers (like the 7-step table above), tiny exhaustively checkable datasets, and metamorphic relations:

- Adding a `PENDING` order leaves `PAID` totals unchanged.
- Increasing a `PAID` amount by `25` cents increases only that customer's total by `25` if no overflow occurs.
- Moving a `PAID` order from A to B keeps system-wide totals **unchanged** while changing the two group totals.
- Deleting a `PAID` order reduces the system-wide total by its exact contribution.
- Replaying older events after deletion never resurrects old data.

## 9. How Must Comparisons Extend for Windows, Joins, and State?

### 9.1. Event-Time Windows

For 5-minute revenue windows, the reconciliation key is `(customerId, windowStart)` instead of just `customerId`. For UTC window `[10:00,10:05)`, an event at `10:04:59.999` belongs to window `10:00`, while `10:05:00.000` belongs to window `10:05`.

| Scenario | What Must Be Checked |
| --- | --- |
| Late event within allowed lateness | Old window updates properly per policy |
| Event dropped as too late | Baseline must apply the **same drop policy** or track late/dropped separately |
| Update shifts `eventTime` across windows | Retract contribution from old window, add to new window |
| Watermark / window closure | Reconcile after window completion or distinguish interim vs. final outputs |
| Restoring window state from checkpoint | Must not double-count data already stored in state |

If full recomputation accepts all late events while incremental drops them past the watermark, outputs diverge **by design**, not necessarily due to a bug. Decide clearly: compare against “complete ground-truth data” to measure business drift, or against identical runtime policies to verify the algorithm.

### 9.2. Joins and Mutable Reference Data

For joins between orders and customers, freeze the customer table version used by both branches. When customer attributes update, incremental joins may need to retract and re-emit previously joined orders. Test:

- Unmatched keys / multiple matching keys: verify join type and cardinality.
- Customer updates: affected outputs retract and re-emit cleanly.
- Time-versioned lookup tables: compare under declared *as-of event time* or snapshot time rather than current state on one branch and historical state on the other.
- Multi-stream joins with distinct watermarks: note when results can be considered final.

### 9.3. Partitioning, State, and Ordering

In distributed execution, sources can span multiple partitions; the cut point is an **offset vector** and completed operator checkpoints. When partition count changes or rescaling occurs, each business key must restore its state without duplication. For updates/deletes across multiple workers, concurrent handling of the same `orderId` requires serialization, locking, or transactions. Unit tests on `apply` prove only sequential state transitions; race conditions, state backends, and checkpoints require integration and fault-injection tests.

## 10. Failure Testing and Post-Recovery Reconciliation

An incremental pipeline can pass when healthy yet diverge after restarts. Test workflow:

1. **Freeze input:** a reproducible log with IDs, versions, and a cut point; compute baseline from immutable input.
2. **Run incremental** partway through the log; persist a checkpoint containing **both state and matching source progress**.
3. **Inject faults** before sink commit, after sink commit but before saving offsets, mid-checkpoint, during state writes, or on timeouts.
4. **Recover** following real operational procedures, replaying from committed source positions while preserving keyed idempotency.
5. **Wait until cut completion:** never compare while any partition lags or sinks have uncommitted outputs.
6. **Reconcile** per-key/per-window totals and state metadata. Inspect duplicates, missing keys, latest versions, tombstones, and monetary deltas.

| Fault Point | Common Discrepancy | PASS Evidence |
| --- | --- | --- |
| Crash before checkpoint | Uncheckpointed tail replays | Post-replay state/totals equal full recomputation |
| Crash after sink commit, before offset commit | Source replays already-written events | Idempotent sink produces zero duplicate effects |
| Offset commit before sink | Events can be lost | Design forbids data-losing order or recovers safely |
| State persisted without synced offset | Same changes re-applied | Synchronized state/offset snapshot or idempotent updates |
| Replay after tombstone | Deleted order resurrects | State retains delete version long enough; outputs match |
| Prolonged slow sink | Backlog and latency rise | Bounded memory, retries, backpressure; catches up to cut after recovery |

With DBs, synchronize total writes, dedup markers, and checkpoints/offsets under the designed consistency mechanism. With file/object storage, write immutable batch/version outputs and publish via atomic rename or manifest/pointer swaps. `write()` returning success does not mean the entire output is committed or published.

## 11. Building a Practical Data Reconciliation Workflow

### 11.1. From Small Tests to Scheduled Reconciliation

| Level | Data | Goal | When Appropriate |
| --- | --- | --- | --- |
| Unit tests | A few hand-crafted events/records | Prove updates, deletes, versioning | Every code change |
| Property / metamorphic | Constrained generated event sequences | Catch ordering, duplicate, permutation, overflow bugs | In CI within time budget |
| Integration tests | Test DB, queue, state store/sink | Verify checkpoints, replays, transactions, serialization | Pre-release, tech upgrades |
| Shadow / reconciliation | Real snapshots/logs at cut points | Measure per-key, per-segment, per-window deltas | Per batch or scheduled cadence |
| Recovery drills | Replayable data, controlled fault injection | Ensure restarts cause no missing/duplicate data | Per RTO/RPO targets |

Reconciliation on huge datasets can shard by day, customer hash bucket, or partition. First compare row counts, key counts, `count`, `sum`, and canonical hashes/checksums per bucket. Drill down key-by-key only when a bucket diverges. **Checksums detect potential discrepancies** but do not replace detailed comparison when proving correctness; standardize serialization, ordering, and `null` encoding before hashing.

### 11.2. Example Per-Key Discrepancy Report

Suppose both branches froze at batch ID `2026-11-29-B01`:

| Customer | Full (cents) | Incremental (cents) | Delta = Incremental − Full | Outcome |
| --- | ---: | ---: | ---: | --- |
| A | 150 | 150 | 0 | Match |
| B | 200 | 250 | +50 | Mismatch: suspect missed delete `o3` |
| C | 0 | 0 | 0 | Match |

Do not report only the count of differing keys; persist a reconciliation record/artifact containing `cutId`, `ruleVersion`, `key`, `expected`, `actual`, `delta`, related `eventId/version`, `checkpointId`, and run timestamp. In operations tooling, emit metrics `mismatched_keys`, `absolute_delta_cents`, `missing_keys`, `extra_keys`, `source_lag`, and reconciliation rate. If differences occur because branches have not reached the same offset, tag the run **NOT_READY** rather than raising a business-error alert.

### 11.3. Diagnosing Mismatches

Verify in order:

1. **Cut point:** do both branches share the exact snapshot ID, offset vector, and watermark?
2. **Rules:** do schemas, normalization, filters, timezones, numeric types, and join versions match?
3. **Source records:** are there differing missing, duplicate, out-of-order, version-conflicting, tombstone, or dropped malformed records?
4. **State:** were old/new deltas, key moves, recovery resets, TTLs, or serialization handled properly?
5. **Sink:** were outputs committed/published without duplicate writes after timeout/retry or missing partial batches?
6. **Minimize counterexample:** narrow down to the first diverging key/window and its related events, then rerun against an independent oracle.

Never blindly fix production numbers by overwriting incremental results with full recomputation outputs without knowing the root cause: another sink, checkpoint, or downstream consumer may still hold stale state. Use a versioned backfill/rebuild workflow with controlled publishing and post-fix reconciliation.

## 12. Practice Exercises

**Exercise 1 — Catching update bugs:** Using the 7-step log in this lesson, write an intentionally broken incremental version that adds `new.amountCents` without subtracting `old.amountCents`. Identify the first failing prefix and its delta. Fix the algorithm and rerun the per-prefix tests.

**Exercise 2 — Replay and tombstones:** Build a log receiving `o1 v3` delete before `o1 v1` arrives late. Prove why deleting the key from the map without saving the delete `version` yields wrong results.

**Exercise 3 — Grouping and joins:** Add `productCategory` from a versioned lookup table and aggregate by `(customerId, productCategory)`. Write tests where category metadata changes and propose how to align snapshots so both branches see the same lookup table.

**Exercise 4 — Windows:** Sum `PAID` amounts in 5-minute UTC windows, testing event times `10:04:59.999` and `10:05:00.000`. Feed an update shifting an order's event time into another window; verify incremental processing retracts from the old window and adds to the new window accurately.

**Exercise 5 — Failure injection:** Design an integration test crashing after sink commit yet before offset commit. Specify checkpoint, replay, idempotency key, oracle, and PASS criteria.

## 13. Checklist Before Declaring Parity

- [ ] Both branches use the **exact same data cut point**, key/window scope, and rule versions.
- [ ] Append-only events are distinguished from CDC/upserts; updates/deletes adjust both old and new contributions.
- [ ] Hand-calculated oracle fixtures exist and verify after every prefix or controlled batch.
- [ ] Tests cover duplicate events, stale versions, version conflicts, tombstones, and group key changes.
- [ ] Outputs compare by key/window, counts, exact types, and explicit rounding rules.
- [ ] Cases cover empty input, time boundaries, bad data, and overflow.
- [ ] In streaming, watermarks, allowed lateness, and interim vs. final output states are frozen.
- [ ] For joins, both branches read the same reference table snapshot/version.
- [ ] Checkpoints, restarts, replays, retries, and sink commits are tested; results still reconcile post-failure.
- [ ] Mismatch reports, metrics, key isolation, and backfill/reconcile workflows are in place.

**Takeaway:** Full recomputation is a powerful verification reference for incremental pipelines, provided you control **identical data, identical rules, and identical observation cut points**. Testing per prefix, preserving update/delete semantics, checking replays, and reconciling by key expose subtle bugs that comparing a single grand total easily overlooks.
