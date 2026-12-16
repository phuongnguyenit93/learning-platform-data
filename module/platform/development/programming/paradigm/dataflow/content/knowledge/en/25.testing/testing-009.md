# Fault Injection, Data Replay, and Post-Recovery State Verification

## 1. Why test recovery?

A dataflow pipeline may run accurately under normal conditions yet lose data or produce duplicates when a source, operator, network, checkpoint, or sink fails. Recovery testing must prove the system preserves business invariants after faults occur and data is replayed.

In **DATAFLOW_PROGRAMMING**, work is divided into stages linked by dependencies. An event may have been read from the source, updated operator state, entered a queue, been sent to a sink, or produced external side effects. Failures at different boundaries lead to different outcomes.

Testing must answer:

- If a worker stops after reading an event but before updating state, is the event re-read?
- If state updated but a checkpoint did not finish, which state does the runtime restore?
- If a sink wrote successfully before the source offset was confirmed, does replay create duplicate records?
- If a checkpoint is corrupt or storage is unreachable, which checkpoint does the system fall back to?
- If one partition stalls or one event always errors, does the pipeline get stuck?
- After recovery, are event counts, totals, per-key ordering, and side effects still right?

**Fault injection** deliberately induces failures at controlled points to verify system behavior. **Replay** re-processes data from the beginning, a checkpoint, or a chosen offset. **Recovery verification** reconciles post-recovery state and outputs against expected results.

```mermaid
flowchart TD
    A["Define invariants and fault model"] --> B["Run baseline pipeline"]
    B --> C["Capture checkpoint and offsets"]
    C --> D["Inject fault at a known boundary"]
    D --> E["Restart / restore"]
    E --> F["Replay required input range"]
    F --> G["Verify state, output and side effects"]
    G --> H{"All invariants hold?"}
    H -->|Yes| I["Record recovery evidence"]
    H -->|No| J["Find loss, duplicate or divergence"]
    J --> A
```

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow programming paradigm, pipeline design, stream composition, scheduling, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams. This lesson focuses on verifying pipelines under failure, specifically consistency across source positions, operator state, checkpoints, replay, and sinks.

After this lesson, you will be able to:

- Build a fault model per stage and failure boundary.
- Inject deterministic faults and controlled distributed faults.
- Design tests around checkpoints, source offsets, and sink commits.
- Replay data without creating unpermitted duplicate side effects.
- Verify state using invariants, checksums, counts, aggregates, and event identity.
- Test retries, timeouts, backpressure, poison events, and dead-letter queues.
- Distinguish deterministic fault tests from chaos experiments.
- Measure recovery time, replay throughput, and backlog catch-up lag.

## 2. Start with business invariants

You cannot declare recovery successful just because a process restarts or queues empty out. First define what must always hold for data and state.

Example transaction pipeline:

```text
Source: transaction events
  -> Validate
  -> Aggregate by accountId
  -> Persist ledger entry
  -> Publish account balance
```

Invariants can include:

- Each valid event is applied exactly once in terms of observable business outcomes;
- Rejected events record a reason and never alter balances;
- Final balance equals opening balance plus the sum of deltas of accepted events;
- Events for the same account preserve required business ordering;
- Source offsets advance only past data processed per protocol;
- Checkpoints are considered complete only when state and source positions are consistent;
- Replay never sends duplicate payments, emails, or notifications outside policy;
- Failed events are retried or routed to a DLQ, never silently dropped.

### 2.1. Turning invariants into checks

For example:

\[
Balance_{final}(a)=Balance_{initial}(a)+
\sum_{e\in Accepted(a)}e.delta
\]

For each account `a`, compute the sum of deltas from an independent valid event set and compare it with post-recovery state. Never use the pipeline's own state as the sole source for expected results; doing so can reproduce the same bug in both actual and expected values.

### 2.2. Check both positive and negative outcomes

Checking only that valid events were written is insufficient. Confirm that invalid, duplicate, unauthorized, or poison events do not corrupt state. For each failure class, specify whether events are retried, quarantined, audited and skipped, or fail the pipeline.

### 2.3. Define the scope of exactly-once

"Exactly-once" must be defined at the level of observable outcomes: an event may be delivered multiple times while the sink applies it once; or a single transaction coordinates source offsets and sink commits. Never assume a framework checkpoint automatically guarantees every HTTP call or database side effect executes once.

## 3. Building a fault model

A fault model describes which components can fail, failure modes, blast radius, and expected system responses. Use it to target fault injection rather than breaking the environment randomly.

| Area | Failure modes | Questions to verify |
|---|---|---|
| Source | Disconnect, timeout, unavailable partition | Does it reconnect and resume from the right position? |
| Source data | Duplicate, out-of-order, malformed events | How do deduplication, ordering, and validation behave? |
| Operator | Exception, crash, slow task | How are state and in-flight records recovered? |
| Network | Delay, packet loss, partition, connection reset | Are retry/backoff and timeouts bounded? |
| Queue/buffer | Full, memory pressure, slow consumer | Do backpressure, drop, or spill policies behave properly? |
| Checkpoint | Timeout, write failure, corrupt snapshot | Are partial checkpoints discarded and valid ones restored? |
| State backend | Read/write failure, disk full | Is state flagged corrupt or restored from backup? |
| Sink | Reject, timeout, commit ambiguity | Do retries avoid duplicate side effects? |
| Runtime | Worker/process/node/zone crash | Do scheduler and failover restore the graph? |
| Dependency | Rate limit, unavailable, slow response | Are bulkheads, circuit breakers, and retry budgets effective? |
| Control plane | Coordinator/metadata unavailable | Are checkpoints and task reassignments safe? |
| Clock | Clock skew, timestamp jumps | Do watermarks, TTLs, and windows drift? |

### 3.1. Classifying faults by recoverability

- **Transient:** temporary errors such as network resets, HTTP 503, or broker leader changes. Can be retried boundedly.
- **Permanent:** data or permission errors such as invalid schemas or denied authorization. Infinite retries cannot fix these.
- **Ambiguous outcome:** client times out after sending a request and does not know whether the server committed. Requires idempotency keys or status queries.
- **Infrastructure failure:** process/node/storage/network loss. Requires restart, failover, or restore.
- **Byzantine/corruption:** corrupted data or responses that appear valid. Requires validation, checksums, and reconciliation.

### 3.2. Identifying failure boundaries

Map points where state or side effects change:

1. Source read the record.
2. Record entered the queue.
3. Operator updated state.
4. Checkpoint snapshotted state.
5. Sink wrote the record.
6. Sink transaction committed.
7. Source position was checkpointed/committed.
8. Consumer acknowledged output.

Inject faults just before and just after each boundary to test both sides. "Committed but ACK lost" cases are especially critical because the client cannot know for sure whether the side effect took place.

## 4. Deterministic fault injection vs. chaos testing

These two approaches complement each other:

| Approach | Characteristics | Goal |
|---|---|---|
| Deterministic fault injection | Faults triggered at specific points, times, or counts | Reproduce bugs and verify invariants |
| Chaos experiment | Faults injected in integration environments with bounded scope, duration, and stop conditions | Verify real-world fault tolerance and system interactions |

### 4.1. Start with deterministic tests

For instance, always time out the sink after the 50th event. Tests are repeatable and let you compare post-recovery outcomes. This works well for catching logic bugs and building regression tests.

### 4.2. Chaos does not mean arbitrary destruction

A chaos experiment needs:

- a clear hypothesis, e.g., losing one worker drops zero confirmed events;
- bounded scope by service, partition, or environment;
- baseline metrics before starting;
- run duration and stop conditions;
- rollback/kill switch;
- active observers with authority to intervene;
- pass/fail criteria tied to SLOs.

Never run data-losing or disruptive experiments in production outside approved scopes. This lesson uses local, test, or staging environments with synthetic data.

### 4.3. Turning chaos findings into regression tests

Whenever a chaos experiment uncovers a bug, reproduce it with deterministic fault injection at the smallest possible level. After fixing it, keep the regression test so the bug never returns.

## 5. Testing checkpoints and source positions

A checkpoint is a consistent snapshot of the state needed to resume processing. In a dataflow runtime, checkpoints typically span:

- operator state/keyed state;
- source positions or split/partition offsets;
- timers, watermarks, and window state;
- graph/runtime metadata;
- sink transactions or commit handles if supported by the sink protocol.

A checkpoint should be marked complete only after the runtime confirms every required component was persisted per protocol. Partially written snapshots must never be treated as valid checkpoints.

### 5.1. Source offsets and operator state must align

Suppose a source has offsets 100, 101, 102. Operator state has already included event 101. If the checkpoint stores state containing event 101 yet the source position points back to 101 to re-read it, event 101 could be applied twice. If the source position jumps to 103 while state only includes 100, events 101 and 102 could be skipped.

A checkpoint must form a consistent cut: source position and state reflect the exact same processing boundary.

```mermaid
flowchart LR
    S["Source offsets"] --> O["Operator state"]
    O --> K["Checkpoint barrier"]
    K --> P["Persist snapshot + positions"]
    P --> C{"Checkpoint complete?"}
    C -->|Yes| V["Eligible for restore"]
    C -->|No| D["Discard incomplete snapshot"]
```

### 5.2. Barriers and in-flight records

In runtimes supporting barrier-based checkpoints, barriers flow through the graph to mark snapshot boundaries. With multiple inputs, operators coordinate barriers and handle pre-/post-barrier records per semantics. Aligned and unaligned checkpoints handle in-flight data differently.

Tests should generate concurrent load across multiple inputs, intentionally slow one input, and confirm checkpoints do not lose in-flight records.

### 5.3. Testing corrupted checkpoints

Inject failures while writing snapshots, drop metadata, or make storage unreachable. Verify the runtime:

- never marks an incomplete snapshot valid;
- preserves the latest completed checkpoint;
- reports errors and causes clearly;
- never overwrites a good checkpoint with a corrupt one;
- can restore from a valid checkpoint per retention policy.

### 5.4. Testing restore compatibility

Changing serializers, schemas, operator IDs, or topologies can break state restoration. Test restoring across upgrades, verify migration/compatibility, and confirm keys/states map to the right operators.

## 6. Replay from start, checkpoint, and offset

Replay operates at multiple levels:

- **Full replay:** re-reads all retained events from a chosen starting point.
- **Checkpoint replay:** restores state from the latest checkpoint and resumes from the associated source position.
- **Offset replay:** re-reads a range or partition starting at a specified offset.
- **Selective replay:** re-runs only a subset of keys, tenants, or quarantined events; must ensure ordering and related invariants are not broken.

### 6.1. Full replay

Full replay helps rebuild state from event history, validate new logic, or reconcile data. It can take significant time and may need an isolated sink or dry-run mode to avoid production side effects.

### 6.2. Checkpoint replay

Checkpoint replay usually cuts recovery time by loading saved state and resuming from its matching offset. Verify the checkpoint captures the right state, source positions, watermarks, and metadata.

### 6.3. Offset replay

Offset replay reprocesses a slice of data. Before running it, know whether offsets are inclusive or exclusive, per-partition ordering, whether retention still covers the range, and whether the sink deduplicates.

### 6.4. Replaying faster than live speed

Replay can run faster than original ingestion rates. This drains backlogs faster yet can overwhelm sinks or downstream dependencies. Configure dedicated rate limits, batch sizes, and concurrency for replay; measure catch-up time rather than just source read speed.

## 7. At-least-once, at-most-once, and effectively-once

Delivery semantics shape how post-replay results are interpreted.

| Semantics | Characteristics | Risks |
|---|---|---|
| At-most-once | Events are attempted at most once | Events may be lost on failure |
| At-least-once | Events are redelivered until acknowledged per policy | Duplicates may be processed |
| Exactly-once processing | Runtime coordinates state/source so each input updates internal state consistently once within protocol scope | Does not automatically cover external side effects |
| Effectively-once outcome | May replay multiple times, but observable outcomes are never duplicated due to transactions/dedup | Depends on sink and identity |

### 7.1. Retries do not make duplicates automatically safe

If an invoice-creation API commits yet the response is lost, retrying the same request can create a second invoice. Clients need stable idempotency keys or endpoints supporting status lookup by request ID.

### 7.2. Exactly-once requires explicit boundaries

A runtime may guarantee operator state and source positions restore consistently, yet if the sink is an HTTP API lacking idempotency or transactions, side effects can still repeat. State the exact boundary of guarantees instead of claiming the whole pipeline is broadly exactly-once.

### 7.3. Transactional sinks

With sinks supporting transaction/checkpoint integration, outputs commit only when checkpoints complete per protocol. Tests must cover prepare, commit, abort, and coordinator failures, confirming uncommitted transactions never expose partial data.

## 8. Idempotency and deduplication during replay

Idempotency means applying the same event multiple times yields the exact same observable outcome as applying it once, within a defined scope.

### 8.1. Event identity

Every event needs a stable ID, such as `eventId`, `transactionId`, or `(sourcePartition, offset)`. Never mint a fresh UUID during replay, or the sink will fail to recognize the same event.

### 8.2. Deduplication state

Sinks can store processed event IDs inside the same transaction as business updates. If event IDs live only in an ephemeral cache, a process restart wipes deduplication state and duplicates reappear.

### 8.3. Upserts and version checks

Upserting by business key prevents duplicate rows yet may not prevent duplicate side effects. For versioned data, sinks can accept only versions newer than the stored version. Define how late events or out-of-order replays are handled.

### 8.4. Retention of deduplication keys

Deduplication records must be retained at least as long as events can be replayed. If events can replay after 30 days while deduplication keys expire after 7 days, duplicates can still happen.

## 9. Verifying post-recovery state

After a job restarts, verify both internal state and external outputs—not merely that the process status is `RUNNING`.

### 9.1. Invariant-based state checks

For account aggregates:

\[
ExpectedBalance(a)=OpeningBalance(a)+
\sum_{e\in ValidEvents(a)}e.delta
\]

Compare the independently computed expected balance against post-recovery state. Where rounding applies, use business decimal/precision rules rather than arbitrary floating-point comparisons.

### 9.2. Event coverage checks

Reconcile processed events against eligible events:

- no valid events are missing;
- duplicates do not increase side effects;
- invalid events are recorded in rejected/DLQ channels;
- events outside the replay range are not reprocessed unintentionally.

### 9.3. Ordering checks

For each key, verify sequences/versions advance per contract. Do not assume an entire distributed stream has a single global total order; ordering is typically guaranteed only within a partition or key.

### 9.4. Timer and watermark checks

Stateful streams with windows, timers, or event-time watermarks must be verified after restore. Jumping watermarks can close windows prematurely, drop late events, or fire windows twice.

### 9.5. Side-effect checks

Count emails/payments/notifications/external jobs created per event ID. A correct database row is insufficient if an external API was called twice.

## 10. Reconciliation: independent verification

Reconciliation compares pipeline outputs against an independent data source or computation. This catches discrepancies that runtime logs cannot detect on their own.

Metrics to reconcile:

- counts of read, accepted, rejected, processed, and committed events;
- sum of amounts/counts per partition, account, or time window;
- min/max offsets and sequence gaps;
- unique event ID counts and duplicate counts;
- batch or partition checksums/hashes;
- state totals before and after recovery;
- output counts and external side effects per event ID.

### 10.1. Per-partition checksums

Partition data by shard or key range, compute counts and checksums from accepted inputs, and compare against outputs/state. If global totals match while one partition undercounts and another overcounts, per-partition checks expose the mismatch.

### 10.2. Do not compare totals alone

Two bugs can cancel out: one missing event of 100 and one duplicated event of 100 yield the right final total. Combine aggregates with event IDs, counts, sequences, and per-key distributions.

### 10.3. Independent oracle

Expected results should be computed from reference inputs/fixtures via a simple implementation or independent reconciliation query. Never reuse the code path under test to compute expected outputs.

## 11. Injecting faults at each stage

A systematic test suite exercises faults before and after critical boundaries.

| Injection point | Expected behavior | Post-recovery checks |
|---|---|---|
| After source read, before state update | Event re-read if uncheckpointed | Zero lost events |
| After state update, before checkpoint | Restore older checkpoint and replay | State does not double-count |
| During checkpoint write | Partial snapshot discarded | Previous valid checkpoint restored |
| After sink write, before checkpoint/offset commit | Event may be replayed | Idempotent/transactional sink prevents duplicates |
| After checkpoint completion | Restore from new checkpoint | Resumes at exact next offset |
| On network partition | Retry or pause per policy | Stays within retry budget, zero loss |
| On ambiguous sink timeout | Verify commit via idempotency key | Zero duplicate side effects |
| On worker crash | Runtime restarts task | State/partition ownership is right |
| On poison event | Bounded retry then quarantine/DLQ | Subsequent events proceed if policy allows |
| On corrupt snapshot restore | Fall back to another valid checkpoint or fail loudly | Never runs with untrusted state |

### 11.1. Failure after sink write is a critical scenario

Suppose the sink committed event E, yet the ACK never reached the worker. The worker times out and resends E. Without an idempotency key, the sink may record E twice. This is an ambiguous outcome; retries alone cannot solve it.

### 11.2. Failure after state update

If state lives only in memory uncheckpointed, restarting the worker must restore the prior snapshot and replay the event. If the runtime kept the updated state yet re-read the same event, state could double-count. Tests must confirm state restoration and source offsets share the same checkpoint boundary.

## 12. Retries, backoff, and dead-letter queues

Retries fit transient faults, not every fault.

### 12.1. Bounded retries

A retry policy needs:

- retryable vs. non-retryable classification;
- max attempts or deadline;
- exponential backoff;
- jitter to prevent synchronized worker retries;
- retry budgets and concurrency limits;
- per-attempt metrics/logs;
- idempotency keys for side effects.

### 12.2. Poison events

A poison event deterministically fails an operator—such as malformed payloads or invariant violations. Infinite retries stall the partition and block subsequent events.

After the configured attempts, quarantine/DLQ per contract. A DLQ entry should retain:

- original payload or raw bytes;
- event ID, source partition/offset;
- schema/version;
- error type/message and appropriate stack context;
- attempt count and timestamp;
- pipeline version and correlation ID.

### 12.3. Replaying from a DLQ

Before replaying a DLQ, fix the root cause or verify whether the data was already processed. Keep original event IDs, rate-limit, define ordering, and verify idempotency. Never mint new event IDs just to bypass deduplication.

### 12.4. Retry storms

When a dependency is overloaded, aggressive retries worsen the outage. Tests must simulate 429/503 responses, timeouts, and dependency recovery, verifying backoff, jitter, circuit breakers, bulkheads, and retry budgets.

## 13. Backpressure and recovery with slow consumers

During an outage, sources may accumulate backlog. When workers recover, replay can overwhelm downstream if read rates exceed sink capacity.

If backlog is B records, processing capacity is C records/sec, and live input arrives at λ records/sec, approximate drain time is:

\[
t_{drain}\approx\frac{B}{C-\lambda},\qquad C>\lambda
\]

If C is less than or equal to λ, the backlog will never shrink. You must scale capacity, throttle inputs, rate-limit replay, or batch work.

### 13.1. Checking queue bounds

Queues must be bounded by item count and bytes. When full, the system must pause sources, apply backpressure, spill to storage, drop per policy, or fail gracefully. Unbounded queues turn outages into memory exhaustion.

### 13.2. Recovery throughput

Measure:

- replay rate;
- concurrent live input rate;
- sink commit rate;
- lag/oldest event age;
- time from restart to catch-up;
- CPU, memory, network, and checkpoint overhead.

### 13.3. Slow dependencies

Inject delays or rate limits at the sink to verify the pipeline stays within in-flight request limits, respects quotas, and avoids unbounded retries. Once the dependency recovers, the backlog must drain as expected.

## 14. Stateful windows, watermarks, and late events

Stateful operators hold per-key/window aggregates, timers, and watermarks. Recovery must restore all of these, not just aggregate totals.

### 14.1. Window state

Test cases:

- checkpointing while a window is still open;
- crashing after receiving part of a window's events;
- replaying events before/after the watermark;
- late events within allowed lateness;
- timers firing exactly once per semantics;
- state cleanup after window expiration.

### 14.2. Watermarks

Watermarks represent event-time progress per source/runtime policy. Upon restore, watermarks must resume from a consistent state. Jumping too far ahead drops late events; lagging too far behind bloats state.

### 14.3. Timers and side effects

Timer callbacks may emit outputs or call external services. If timers restore and re-fire, side effects must be idempotent or committed under the checkpoint protocol.

## 15. Deterministic testing with Java

Failpoints can be added at boundaries so tests reliably reproduce faults. Failpoints should be enabled only in tests; production defaults to a no-op implementation never controllable by external requests.

Java 17 example:

```java
import java.util.concurrent.atomic.AtomicReference;

enum FailurePoint {
    AFTER_SOURCE_READ,
    AFTER_STATE_UPDATE,
    AFTER_SINK_WRITE,
    BEFORE_CHECKPOINT_COMPLETE
}

@FunctionalInterface
interface FaultInjector {
    void hit(FailurePoint point);
}

final class InjectedFailure extends RuntimeException {
    InjectedFailure(FailurePoint point) {
        super("Injected failure at " + point);
    }
}

final class OneShotFaultInjector implements FaultInjector {
    private final AtomicReference<FailurePoint> target =
            new AtomicReference<>();

    void failOnceAt(FailurePoint point) {
        target.set(point);
    }

    @Override
    public void hit(FailurePoint point) {
        if (target.compareAndSet(point, null)) {
            throw new InjectedFailure(point);
        }
    }
}
```

Pipeline invokes the injector at boundaries:

```java
Event event = source.readNext();
faults.hit(FailurePoint.AFTER_SOURCE_READ);

state.apply(event);
faults.hit(FailurePoint.AFTER_STATE_UPDATE);

sink.commit(event);
faults.hit(FailurePoint.AFTER_SINK_WRITE);

faults.hit(FailurePoint.BEFORE_CHECKPOINT_COMPLETE);
checkpointStore.complete(snapshot(state, source.position()));
```

The snippet above is wiring pseudocode: `commit` means the sink confirmed durable persistence; `source`, `state`, `sink`, and `checkpointStore` are application abstractions. In real runtimes, checkpoint completion may be managed by a coordinator; failpoints must be placed at the corresponding test harness hooks rather than assuming workers commit checkpoints directly.

### 15.1. Why use a one-shot failpoint?

A failpoint fires once so the recovery path can proceed. If faults fire continuously after restart, tests merely prove the system cannot run when errors never clear. To test sustained failures, write a separate test with bounded duration/attempts.

### 15.2. Never enable arbitrary failpoints in production

Restrict failpoints to test builds, test profiles, or strictly guarded control planes. Never let user requests pass failpoint names to crash the pipeline.

## 16. Idempotent sink example for replay

The following example models an in-memory sink: each account stores its balance alongside the set of applied event IDs. `ConcurrentHashMap.compute` atomically updates an account's state, preventing replayed events from adding their delta twice in the same process.

```java
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

record AccountEvent(
        String eventId,
        String accountId,
        long delta) {}

record AccountState(
        long balance,
        Set<String> appliedEventIds) {}

final class IdempotentLedgerSink {
    private final ConcurrentHashMap<String, AccountState> accounts =
            new ConcurrentHashMap<>();

    void apply(AccountEvent event) {
        accounts.compute(event.accountId(), (accountId, current) -> {
            AccountState old = current == null
                    ? new AccountState(0L, Set.of())
                    : current;

            if (old.appliedEventIds().contains(event.eventId())) {
                return old;
            }

            Set<String> nextIds =
                    new HashSet<>(old.appliedEventIds());
            nextIds.add(event.eventId());

            long nextBalance =
                    Math.addExact(old.balance(), event.delta());
            return new AccountState(
                    nextBalance, Set.copyOf(nextIds));
        });
    }

    AccountState stateOf(String accountId) {
        return accounts.getOrDefault(
                accountId, new AccountState(0L, Set.of()));
    }
}
```

Tests can invoke `apply` twice with the same event and verify the balance changes only once. This is merely an in-memory illustration: process restarts wipe both balances and event IDs. In production, deduplication records and business updates must persist durably within the same transaction or equivalent sink protocol, with deduplication retention covering the maximum replay horizon.

## 17. Practice scenario: crash after sink commit

Consider an account with opening balance 1,000. The source emits event E1 with delta `+200` and E2 with delta `-50`.

### 17.1. Baseline

No faults injected:

| Event | Delta | Balance after event |
|---|---|---:|
| Opening | — | 1,000 |
| E1 | +200 | 1,200 |
| E2 | -50 | 1,150 |

Expected final balance is 1,150 and both event IDs must appear exactly once in the ledger.

### 17.2. Fault injection

1. Pipeline reads E1.
2. Operator processes E1.
3. Sink commits E1.
4. Worker crashes before checkpoints/source positions record E1 as completed.
5. Runtime restores the checkpoint prior to E1.
6. Source replays E1.

Without an idempotent sink, the balance could become 1,400 after replaying E1 and then proceed to E2. With transactional deduplication by event ID at the sink, the second write of E1 is recognized as a duplicate and the balance remains 1,150 once E2 finishes.

### 17.3. Pass criteria

- E1 may be redelivered yet affects the balance only once.
- E2 is not skipped.
- Ledger contains exact event IDs E1 and E2.
- Post-recovery source position advances past E2.
- Zero unintended side effects occur.
- Recovery time and replay throughput meet targets.

## 18. Designing a layered test suite

Not every bug needs a chaos test. Layering tests catches bugs quickly while bounding blast radius.

| Layer | Examples | Goal |
|---|---|---|
| Unit | Failpoints in operators, dedup, state transitions | Verify small logic and invariants |
| Component | Source + operator + mocked sink | Verify boundaries and retries |
| Integration | Real broker/database in test environment | Verify offsets, transactions, checkpoints |
| Recovery | Kill/restart worker, restore snapshot | Verify state and replay |
| Load/soak | High load, long duration, backlogs | Verify capacity and state growth |
| Chaos | Network partitions, bounded node/zone failures | Verify failure-domain interactions |
| Reconciliation | Independent input/output/state comparison | Catch business discrepancies |

### 18.1. Deterministic tests first

Start with fake clocks, controllable futures, in-memory sources, deterministic schedulers, and failpoints. This reproduces bugs without random timing dependencies.

### 18.2. Integration tests next

Use real or containerized brokers/databases to verify semantics fakes cannot fully capture: transaction isolation, offset commits, broker rebalances, network timeouts, and storage behavior.

### 18.3. Chaos in staging

Only after establishing baselines and regression tests should you run worker kills, network delays/losses, or dependency outages in staging. Watch SLOs and abort immediately if blast radius limits are exceeded.

### 18.4. Testing `CompletableFuture` and Reactive Streams

For `CompletableFuture`, use test-controlled futures instead of `sleep` to decide when sinks finish. Tests can hold futures pending, complete normally, or fail exceptionally at exact points, then check dependent stages, retries, and recovery.

Illustrative example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

CompletableFuture<SinkAck> sinkAck = new CompletableFuture<>();
CompletableFuture<PipelineResult> run =
        pipeline.process(event, () -> sinkAck);

assertFalse(run.isDone());

// Simulate the sink receiving the request while the ACK times out.
sinkAck.completeExceptionally(
        new TimeoutException("acknowledgement timed out"));

assertThrows(CompletionException.class, run::join);

// Restore checkpoint, replay the same eventId, and verify an idempotent sink.
pipeline.restore(lastCompletedCheckpoint);
pipeline.replay(event);
assertEquals(expectedBalance, pipeline.balanceOf(event.accountId()));
```

Place this snippet inside a JUnit 5 test method. `Pipeline`, `SinkAck`, `PipelineResult`, and `event` represent test-harness types. The key point is that the test controls exactly when the future completes and checks post-replay state without using `Thread.sleep` to guess callback execution.

For `Flow`/Reactive Streams, use your chosen library's `TestPublisher`/`TestSubscriber` or a mock publisher with controlled demand. Test batch requests, mid-stream cancellation, `onError`, terminal signals, and slow subscribers. Verify source offsets advance strictly per contract, buffers stay bounded, and cancelling one subscriber does not accidentally halt other subscribers on a shared source.

If callbacks run on a separate executor, wait on dependent futures or terminal latches with finite timeouts. Never shut down executors before tested callbacks have had a chance to execute.

## 19. Measuring recovery and acceptance criteria

Recovery time is more than process restart duration:

\[
T_{recovery}=T_{detect}+T_{restart}+T_{restore}+T_{replay}+T_{catchup}
\]

Where:

- `T_detect`: failure detection time;
- `T_restart`: worker/job initialization time;
- `T_restore`: checkpoint/state loading time;
- `T_replay`: time to reprocess required data;
- `T_catchup`: time to catch up to live input.

This is a budgeting decomposition. Phases may overlap in the runtime; when evaluating RTO, measure end-to-end duration directly and avoid double-counting parallel intervals.

### 19.1. RTO and RPO

- **RTO (Recovery Time Objective):** maximum allowable duration for the service to recover.
- **RPO (Recovery Point Objective):** maximum allowable data loss measured in time or business terms.

RPO = 0 is meaningful only when defining exactly which data was acknowledged and specifying source/sink commit semantics. A successful checkpoint alone does not prove external side effects committed exactly once.

### 19.2. Go/no-go criteria

- all business invariants hold after recovery;
- zero valid events are lost;
- duplicates are eliminated or handled per defined semantics;
- offsets and state align on a consistent boundary;
- corrupt checkpoints are never used for restore;
- DLQs retain sufficient data and metadata for investigation/replay;
- recovery time meets RTO;
- data loss stays within RPO;
- backlogs shrink and catch up to live input within deadline;
- dashboards, alerts, and runbooks pinpoint which boundary failed.

### 19.3. Evidence to retain

Each test run should archive the test ID, pipeline version, input fixture/hash, fault point, checkpoint ID, source offsets, worker restart time, replay range, output checksums, duplicate/missing counts, recovery duration, and logs/correlation IDs. This evidence enables comparisons across code or config changes.

## 20. Self-practice exercises

**Exercise 1 — Fault boundary.** A worker crashes after the source reads an event but before updating state. What must the runtime do to avoid losing the event?

**Exercise 2 — Checkpoint consistency.** Why must operator state snapshots and source offsets represent the exact same processing boundary?

**Exercise 3 — Ambiguous sink outcome.** An HTTP sink committed, yet the response timed out. Why can retries create duplicates? Name two mitigations.

**Exercise 4 — Idempotency retention.** A pipeline permits replaying 30 days of data, while deduplication keys are retained for only 7 days. What can happen on day 20?

**Exercise 5 — Poison event.** One event consistently throws a parser exception. Why are infinite retries dangerous? Design an appropriate policy.

**Exercise 6 — State verification.** Why can checking only final aggregate totals fail to detect one dropped event and one duplicated event?

**Exercise 7 — Window recovery.** Upon restore, the watermark jumps past the event time of several late records. What bugs can result? Which state must be checked?

**Exercise 8 — Replay throughput.** Backlog is 1,200,000 events, the consumer handles 8,000 events/s, and live traffic keeps arriving at 2,000 events/s. Estimate backlog drain time assuming steady capacity.

**Exercise 9 — Exactly-once.** The runtime restores operator state accurately yet re-invokes an HTTP API to send an email. Why isn't checkpointing enough? What else is needed?

**Exercise 10 — Chaos experiment.** Design an experiment that drops database connectivity in staging. State the hypothesis, scope, metrics, stop conditions, and pass criteria.

### Answer hints

- **Exercise 1:** Restore a checkpoint whose source position precedes that event and re-read it. If the event was already acked at the source before state became durable, check the protocol guaranteeing replay.
- **Exercise 2:** If offsets advance past state, data is lost; if state advances past offsets, events replay and risk double-application. A consistent cut is required.
- **Exercise 3:** The server may have committed while the client missed the ACK. Use stable idempotency keys and query operation status by request ID, or use transactional sinks.
- **Exercise 4:** Old events replayed after 20 days may lack deduplication keys and get re-applied. Deduplication retention must cover the replay horizon or use durable identity/versioning.
- **Exercise 5:** Infinite retries stall the partition, increase load, and never fix malformed data. Cap attempts/deadlines, classify errors, and route events to an audited DLQ/quarantine.
- **Exercise 6:** An undercount and an overcount of equal value cancel out in sums. Check event IDs, counts, partitions/keys, sequences, and aggregates.
- **Exercise 7:** Windows may close early, late events may drop, or outputs may duplicate. Inspect watermarks, timers, window state, allowed lateness, and emitted-result identities.
- **Exercise 8:** Excess capacity is `8,000 - 2,000 = 6,000` events/s. Drain time is roughly `1,200,000 / 6,000 = 200` seconds (3 minutes 20 seconds).
- **Exercise 9:** Checkpoints protect state/sources within the runtime boundary, not external email API transactions. Add idempotency keys, outbox patterns, or transactional integration.
- **Exercise 10:** Hypothesis: temporary DB outage drops zero accepted events; pipeline backpressures or retries boundedly. Disconnect only the test DB in staging while monitoring error rate, queue/lag, retries, DLQ, duplicates, and RTO. Abort if queues exceed limits, data corrupts, or unrelated dependencies degrade. Pass when DB recovers, backlog drains, invariants hold, and zero duplicate side effects occur.

## 21. Summary

Recovery testing must begin with business invariants and a fault model. Inject faults across sources, operators, checkpoints, networks, and sinks to test both sides of commit boundaries. Source positions and operator state must belong to the same consistent checkpoint; replays must preserve event identity, ordering, retention, and idempotency to avoid data loss or duplicated side effects.

In **DATAFLOW_PROGRAMMING**, recovery does not finish when the worker restarts. Verify state, event coverage, timers/watermarks, sink outputs, and external side effects using an independent oracle; reconcile counts, checksums, sequences, and aggregates. Combine deterministic fault injection, integration tests, and controlled chaos experiments. Measure RTO/RPO, replay throughput, and backlog catch-up time, and archive evidence so every pipeline change stays verifiable.
