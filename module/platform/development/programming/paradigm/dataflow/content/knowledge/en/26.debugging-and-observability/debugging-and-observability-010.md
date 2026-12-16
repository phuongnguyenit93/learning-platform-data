# Creating Small Reproduction Datasets That Preserve Failure Structure

## 1. Why Shrink Reproduction Datasets?

In **Dataflow Programming**, a bug often surfaces only when multiple conditions align: a specific event sequence, altered arrival order, a hot key, accumulated state, a watermark crossing a boundary, or a downstream stage running slower than upstream. Production datasets may contain millions of records, many partitions, and hours of history. Replaying the entire dataset makes investigation slow, hard to repeat, and obscures the condition actually triggering the bug.

A **minimal reproduction dataset** is the smallest—or suitably small—dataset that reliably reproduces the failure while preserving the structural properties tied to that failure.

The goal is not merely reducing line counts. The goal is preserving the cause:

- If the bug depends on ordering, preserve those ordering relationships.
- If the bug depends on keys/partitions, preserve key distribution or routing relationships.
- If the bug depends on state, preserve the prefix that builds state plus the triggering event.
- If the bug depends on event time, preserve timestamps, watermarks, and lateness.
- If the bug depends on concurrency/backpressure, preserve timing relationships and resource pressure.
- If the bug depends on graph topology, preserve the nodes/edges needed for the failure to occur.

```mermaid
flowchart TB
    P["Production failure"] --> C["Capture input + context"]
    C --> O["Define failure oracle"]
    O --> R["Reduce data and structure"]
    R --> V{"Failure still reproduces?"}
    V -->|"Yes"| R
    V -->|"No"| B["Restore removed condition"]
    B --> R
    R --> M["Minimal reproducible fixture"]
    M --> T["Regression test"]
```

A tiny fixture that strips out ordering, key distribution, or state prefixes may run fast yet no longer reproduce the original bug. Always distinguish **reducing size** from **distorting failure conditions**.

## 2. Precisely Defining the Failure to Reproduce

Before shrinking data, write a verifiable specification:

1. What is wrong: missing records, duplicates, wrong values, timeouts, deadlocks, or latency breaching thresholds?
2. At which boundary is the error observed: source, operator, exchange, state backend, or sink?
3. What triggers it: key, sequence, timestamp, partition, retry, or concurrency?
4. Which oracle determines whether a run exhibits the bug?
5. Does the bug reproduce deterministically or only probabilistically?

Example of a strong description:

> When a DEBIT event for account A is processed after the watermark crosses 10:00 while its event time is 09:59, the operator emits the final window result without emitting a correction. The bug is observed when the final sink total omits the debit amount.

This description translates directly into an automated check. A vague statement like "the job occasionally miscalculates" is insufficient for systematic data reduction.

### 2.1. Distinguish Symptom from Root Condition

The symptom is the visible effect, such as a missing sink row. The root condition may be a filter dropping records, checkpoint replay, key skew, late events, or failed sink commits.

A fixture should reproduce the root condition. Keeping only a faulty output without the inputs/metadata that produced it will not help verify a fix.

### 2.2. Choosing a Failure Oracle

A failure oracle is a check answering "does this run still reproduce the bug?" Examples:

- Output lacks a required event ID.
- A key shows decreasing sequence numbers.
- Aggregate sum differs from expected value.
- A specific exception class occurs.
- Deadlock detected via timeout and thread dump.
- In-flight requests exceed capacity.
- A record is committed more than once.

The oracle must be specific enough not to mistake a brand-new error introduced by shrinking for the original bug.

## 3. Data Structures to Preserve

A record used to debug a pipeline may carry many components beyond its payload:

| Component | Why It Can Matter |
| --- | --- |
| Event ID | Identifies the same event across retries/replays. |
| Business key | Determines keyed state and partitioning. |
| Partition/shard | Preserves routing topology. |
| Offset/sequence | Preserves source position and order. |
| Event time | Reproduces windows and late events. |
| Arrival/processing time | Reproduces scheduling and latency. |
| Causation/parent ID | Preserves dependency links between records. |
| Schema version | Reproduces parsing/serialization behavior. |
| Payload | Values actually processed by operators. |
| Attempt/retry metadata | Reproduces duplicates or replays. |

### 3.1. Do Not Keep Only the Payload

Two records with identical payloads yet different partitions, offsets, or event times may traverse the graph differently. Exporting only payloads to CSV and re-importing can erase the failure condition.

### 3.2. Keep Minimal Yet Sufficient Metadata

You do not need every production field. Retain only metadata influencing the failure oracle. However, before removing a field, verify it does not affect routing, ordering, state keys, serializers, watermarks, or retry policies.

### 3.3. Preserve Schemas and Encodings

Bugs can stem from schema evolution, nullability, decimal scale, timezones, or character encodings. Fixtures must keep schema versions and corresponding serialization formats when bugs occur at those boundaries.

## 4. Data Reduction vs. Structural Reduction

There are two reduction axes:

- **Data reduction:** cutting record counts or payload sizes while preserving graph/topology and critical metadata.
- **Structural reduction:** removing nodes, edges, partitions, fields, or concurrency dimensions once proven unnecessary for the bug.

Start with data reduction. Structural reduction carries higher risk because it can strip out the very interaction producing the bug.

| Action | Risk Level | What Must Be Verified |
| --- | --- | --- |
| Removing unrelated records | Low to medium | Failure oracle still triggers. |
| Shortening event sequences | Medium | State prefixes and trigger order preserved. |
| Shrinking payloads | Medium | Boundary values, nulls, and schema behavior preserved. |
| Reducing key count | Medium | Necessary hot keys or collisions preserved. |
| Reducing partitions | High | Routing and cross-partition interactions preserved. |
| Removing operators from graph | High | Prove operator is not on the causal path. |
| Serializing all execution | Very high | Does not eliminate races/backpressure. |

## 5. Delta Debugging: Shrinking by Groups

Delta debugging splits an input into chunks and iteratively tries removing chunks to find a subset that still triggers the failure.

Basic algorithm:

1. Split input into \(N\) chunks.
2. Test each subset or complement.
3. If a smaller subset still reproduces the failure, retain it and continue reducing.
4. If none reproduces, increase granularity (more chunks) or switch strategy.
5. Stop when no single unit can be removed under the chosen reduction step.

```mermaid
flowchart TB
    I["Input failing"] --> S["Split into chunks"]
    S --> T["Try subset / complement"]
    T --> O{"Failure remains?"}
    O -->|"Yes"| K["Keep smaller candidate"]
    O -->|"No"| N["Increase granularity"]
    K --> S
    N --> T
    K --> M["No further reduction"]
```

### 5.1. ddmin Does Not Guarantee a Global Minimum

Delta debugging typically finds a 1-minimal input relative to the chosen deletion granularity: no single unit can be dropped without losing the failure. It does not necessarily find the globally smallest record subset.

### 5.2. Oracles Must Be Stable

If a bug appears only 1 out of 20 runs, a valid candidate might be discarded simply because that trial missed the failure. For flaky failures, repeat each candidate multiple times, track reproduction rates, and define clear acceptance thresholds.

### 5.3. Reduce by Structure Instead of Random Deletion

For event streams, form chunks by sequence, key, partition, or window. Random deletion can break causation chains and state prefixes.

## 6. Layer-by-Layer Reduction

An effective strategy reduces from outside in:

1. Reduce observation duration or batch count.
2. Drop unrelated partitions/partition ranges.
3. Reduce keys while keeping failure-inducing keys.
4. Reduce events per key.
5. Strip unused payload fields.
6. Shrink values while keeping boundary cases.
7. Simplify graph/operators only after proving they are unnecessary.

Not every bug follows this exact order. If a failure stems from a global barrier or cross-partition ordering, do not drop partitions before understanding the trigger condition.

### 6.1. Preserve Causal Prefixes

Stateful operators often need a prefix that builds state before the failing event arrives. Removing the prefix can make the triggering event look valid and hide the bug.

Example:

```text
1. AccountOpened(A)
2. Credit(A, 100)
3. Debit(A, 150)   <- failure

The minimal fixture must keep the open and credit events if the bug depends on balance prior to debit.
```

### 6.2. Keep Triggering Events and Minimal Context

A good fixture usually includes:

- Setup events creating initial state.
- Triggering event.
- Competing or matching events if relevant.
- Relevant watermarks/checkpoints/timers or control signals.

History that does not affect state at trigger time can be discarded.

## 7. Preserving Ordering and Causality

If a bug depends on ordering, never sort the fixture merely to make output readable.

Properties to examine:

- Source encounter order.
- Offsets within the same partition.
- Per-key sequence.
- Parent/child relationships.
- Arrival order across multiple sources.
- Async task completion order.
- Sink commit order.

### 7.1. Preserve Partial Orders

If only A-before-C and B-before-C matter, do not artificially force A-before-B. Fixtures can retain mandatory dependencies while letting independent branches schedule freely.

### 7.2. Preserve Cross-Partition Interleaving

A race bug may require event A on partition 0 arriving between events B and C on partition 1. Merging all events into a single list and emitting in a different order can make the bug vanish.

### 7.3. Store Arrival Order Separately from Event Time

Never sort records by event time if the bug depends on arrival order. Record both arrival sequence and event timestamp to replay accurately.

## 8. Preserving State and Checkpoint History

For stateful bugs, keeping only the final event is rarely enough.

Identify:

- Initial state or checkpoint snapshot.
- Prefix that built the state.
- Failure-triggering event.
- Required timers/watermarks.
- State TTL or cleanup policy.
- State serializer/schema version.

### 8.1. Snapshot vs. Prefix Replay

Two common approaches:

| Approach | Pros | Cons |
| --- | --- | --- |
| Replay prefix from source | Easy to inspect every transition. | May require more events. |
| Restore state snapshot | Short, fast fixture. | Coupled to state format/version; harder to author clean snapshots. |

Snapshots need metadata specifying operator version, serializer, key group, and runtime compatibility. A raw state file without a manifest is hard to reuse.

### 8.2. Do Not Arbitrarily Collapse State Transitions

If state updates use a non-associative accumulator or produce side effects, replacing multiple events with one aggregated event alters semantics. Collapse prefixes only when merging is provably equivalent under contract.

### 8.3. Preserve TTL and Cleanup Timing

If a bug triggers when state hits TTL, fixtures must keep update timestamps, access timestamps, and clock semantics. Keeping payloads while dropping processing times may prevent state from ever expiring during replay.

## 9. Preserving Event Time, Watermarks, and Window Boundaries

For window bugs, fixtures must preserve:

- Event timestamps.
- Arrival order.
- Emitted watermarks and emission timings.
- Window size/slide/session gap.
- Allowed lateness.
- Trigger and cleanup policies.
- Late-event side outputs if used.

Example:

```text
Arrival 1: Event(time=10:02, value=5)
Watermark: 10:03
Arrival 2: Event(time=10:01, value=7)  <- late event

window=[10:00,10:03)
allowedLateness=0
Failure: window emitted output without producing a correction for the late event.
```

Sorting those two events by event time prior to replay eliminates the late-arrival condition.

### 9.1. Compress Timestamps While Preserving Relationships

Absolute timestamps can be shifted to relative times, such as 0 ms, 100 ms, 200 ms, provided you preserve:

- Which events precede/follow others.
- Distance relative to watermarks.
- Distance to window boundaries.
- Timeout/TTL thresholds.

Never collapse all timestamps to 0 if the bug involves timers.

### 9.2. Virtual Clocks

Using a simulated clock to control processing time prevents tests from depending on machine speed. Advance the clock deliberately to just before/after deadlines, TTLs, or timer boundaries.

## 10. Preserving Partitioning, Key Skew, and Routing

If a bug stems from keyed state or hot keys, fixtures must retain the offending keys and how they route.

### 10.1. Do Not Alter Keys Involved in Collisions

Hash collision, key normalization, or case-sensitivity bugs vanish if keys are replaced with simple dummies. Keep keys exhibiting the required normalized form or hash behavior.

### 10.2. Preserve Skew Proportions

If one key accounts for 90% of traffic, shrinking 1,000,000 records down to 10 evenly distributed records erases the skew. Shrink to 10 records while preserving concentration ratios, or keep a dedicated workload profile for load tests.

### 10.3. Keep Partition Counts for Cross-Partition Bugs

Reducing partition counts alters hash mappings, task assignments, barrier alignments, and interleavings. When shrinking, preserve relevant partition IDs and map keys to the same partitions as the original fixture.

### 10.4. Record Routing Metadata

Document the partitioner, key serializer, hash function/version, and parallelism whenever they affect routing. The same key string with a different serializer can hash to a different partition.

## 11. Preserving Concurrency, Backpressure, and Timing

Some bugs appear only when two tasks overlap or when buffers fill up.

Properties that may need preservation:

- Minimum workers needed to trigger a race.
- Barriers/latches controlling interleaving.
- In-flight request counts.
- Relative producer and consumer rates.
- Buffer capacities and occupancies.
- Blocking durations or timeouts.
- Callback and cancellation order.

### 11.1. Shrink Data While Keeping Concurrency Shape

If a bug requires two tasks updating state concurrently, the fixture may need only two keys or two events, provided overlap is preserved. Sequential execution loses that condition.

### 11.2. Preserve Ratios Instead of Real Duration

A backpressure bug can often be reproduced with 100 records instead of 1 million by preserving burst patterns, producer/consumer speed ratios, and proportional buffer capacities.

### 11.3. Deterministic Scheduling

Whenever possible, replace random timing with barriers/latches or deterministic test schedulers. This turns elusive races into controlled interleavings.

If a bug occurs only under real OS scheduling, keep a supplementary stress test; deterministic tests do not fully replace stress tests.

## 12. Shrinking the Graph Without Deleting the Failing Path

Large graphs contain many unrelated operators. Identify the causal path from source to the failing boundary:

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> F["Filter"]
    F --> K["KeyBy"]
    K --> A["Stateful aggregate"]
    A --> E["Enrich"]
    E --> W["Window"]
    W --> O["Sink"]
    S -. "unrelated branch" .-> U["Audit sink"]
```

If the bug occurs at Window/Sink and the Audit branch neither affects backpressure nor shares state, Audit can be omitted from the fixture. However, if both branches share an executor or resource pool, removing it may alter scheduling.

### 12.1. Preserve Operator Identities and Configurations

A bug may depend on operator UID, parallelism, chaining, serializers, or configs. Record those configurations in the fixture manifest when shrinking the graph.

### 12.2. Never Drop an Operator Merely Because Current Outputs Match

Two operators can produce identical outputs on a tiny fixture yet differ in state, scheduling, or side effects in production. Prove an operator sits off the causal path before removing it.

### 12.3. Minimal Graph and Minimal Data Are Distinct Artifacts

You can keep the production graph and shrink only inputs to isolate a data bug, or build a smaller graph to test one operator. Store both fixture data and the exact graph/config required to replicate the environment.

## 13. Building a Repeatable Failure Oracle

The oracle must verify the original bug, not merely a non-zero exit code.

Example oracles:

| Bug Type | Oracle |
| --- | --- |
| Missing record | Output event ID set omits a required ID. |
| Duplicate | Count per event ID exceeds 1. |
| Wrong aggregate | Value differs from expected outside tolerance/scale. |
| Wrong order | Per-key sequence fails to increase monotonically. |
| Dropped late event | Expected correction/side output missing per policy. |
| Backpressure | Buffer exceeds capacity or in-flight exceeds limit. |
| Deadlock | Completion misses deadline with matching thread dump. |
| State corruption | Post-replay state diverges from expected snapshot/result. |

### 13.1. Oracles Must Distinguish Original Bugs from Secondary Errors

A shrunk fixture might trigger a `NullPointerException` because a setup record was dropped, whereas the original bug was an aggregation error. Do not treat any failure as "still reproducing." Check error signatures, output symptoms, and causal boundaries.

### 13.2. Repeating Flaky Failures

Define acceptance thresholds—for example, a candidate must fail in at least 8 of 10 runs. Record reproduction rates and seeds. If the rate shifts drastically during reduction, the candidate likely altered interleaving probabilities.

## 14. Deterministic Replay and Capturing Nondeterminism

Reliable replays must capture factors not deducible from payloads alone:

- Random seeds.
- Clocks/timestamps and timer triggers.
- Arrival sequences.
- Scheduler/executor configurations.
- Partition assignments.
- Retry attempts and backoffs.
- Fault injection points.
- Checkpoint/savepoint references.
- External responses or stub results.

### 14.1. Record/Replay Boundaries

Capture inputs at the source boundary and outputs at the target operator/sink boundary. Capturing every internal object is unnecessary. Pick boundaries sufficient to re-drive the failure and verify outputs.

### 14.2. Mocking External Dependencies

Remote APIs, databases, and brokers can change across runs. Use recorded responses or deterministic stubs to preserve needed behavior. If the bug lives in a connector or network layer, run integration tests against the actual dependency rather than mocking everything away.

### 14.3. Replays Must Never Cause Production Side Effects

Direct fixtures to sandbox or fake sinks. Never replay events that trigger charges, emails, or production state updates without strict idempotency and isolation.

## 15. Synthetic Data and Data Protection

Never share raw production payloads containing personal data, secrets, or customer records.

Safe fixture construction techniques:

- Replace identifiers with stable tokens.
- Preserve equality/duplicate relationships across records.
- Preserve required formats, lengths, and boundary values.
- Preserve nulls, empty strings, malformed cases, and Unicode when relevant.
- Preserve key/skew distributions and timestamp relationships.
- Substitute sensitive payloads with structurally identical synthetic data.

### 15.1. Masking Must Preserve Bug Properties

If a bug requires two records sharing a customer ID, masking each row independently breaks equality. Use consistent tokenization so identical original values map to identical tokens.

If a bug involves collation or case folding, preserve matching uppercase/lowercase variants. If it involves decimal precision, preserve scales and magnitudes near boundaries.

### 15.2. Never Confuse Synthetic Data with Production Data

Clearly label fixtures as synthetic, masked, or sanitized. Document the transformation method and generator version so investigators understand reproduction limits.

### 15.3. Never Store Secrets in Manifests

Manifests contain only configuration names and safe references. Never store credentials, access tokens, private keys, or connection strings with passwords.

## 16. Manifest for a Reproduction Fixture

Fixtures should ship with a manifest describing how to run them:

```yaml
fixture:
  id: late-event-window-001
  description: "Late event arrives after the window watermark"
  synthetic: true
  schema_version: 2

source:
  name: orders-test-source
  partitions: [0]
  preserve_arrival_order: true

runtime:
  parallelism: 1
  operator_version: window-processor-v3
  clock_mode: virtual
  random_seed: 4172

semantics:
  event_time_field: eventTimeMillis
  watermark_millis: 11000
  allowed_lateness_millis: 0

oracle:
  type: missing-correction
  expected_event_ids: [evt-late-2]
```

This is an illustrative manifest, not a mandatory schema for Flink or Reactive Streams.

Manifests should record:

- Fixture ID and failure description.
- Schema/serializer versions.
- Source positions and arrival order.
- Graph/operator versions.
- Parallelism/partition configs.
- Clock/random seed.
- Checkpoint/state references if needed.
- Failure oracle and expected result.
- Data classification/sanitization notes.

## 17. Example: Shrinking a Late-Event Bug

Suppose a production job exhibits a bug: an event arrives late after the watermark passes the window end, yet the sink receives no correction.

### 17.1. Initial Data

A large capture spans many accounts, hours of events, and thousands of records. Investigation shows only three items are needed:

1. A normal event inside the window.
2. An event advancing the watermark past the window boundary.
3. An event with an older event time arriving after the watermark.

Small fixture:

```text
arrival=1, eventId=evt-1, key=A, eventTime=9000, value=10
arrival=2, eventId=evt-2, key=A, eventTime=11000, value=20
watermark=11000
arrival=3, eventId=evt-late-2, key=A, eventTime=9500, value=7

window=[0,10000)
allowedLateness=0
expected: late event follows the configured late-data policy
```

Crucially, `evt-late-2` arrives after the watermark even though its event time lies inside the closed window. Sorting by `eventTime` before replay eliminates the bug.

### 17.2. Failure Oracle

The oracle can assert:

- Late event emitted to the configured side output; or
- Sink receives a correction; or
- `late-dropped` counter increments accurately if policy is drop.

Never check only total output count; verify the exact configured policy behavior.

### 17.3. Reducing Further

If dropping `evt-1` still triggers the bug, it is unnecessary for the failure. Dropping `evt-2` stops the watermark from crossing the boundary, making the bug vanish. Reordering arrivals makes the bug vanish. Thus the minimal fixture retains the watermark-advancing event and the subsequent late event.

## 18. Java 17 Example: Modeling Fixtures and Failure Oracles

The example below keeps arrival order, event time, key, and watermarks separate. The oracle returns true only when a late event arrives after the watermark closes the window.

Save as `LateEventReproduction.java`:

```java
import java.util.List;

public final class LateEventReproduction {
    record Event(
            String eventId,
            String key,
            long eventTime,
            long value) {}

    record Signal(
            int arrivalOrder,
            Event event,
            Long watermark) {}

    record Fixture(
            List<Signal> signals,
            long windowStart,
            long windowEnd,
            long allowedLateness) {
        Fixture {
            signals = List.copyOf(signals);
        }
    }

    static boolean hasLateEventAfterWindowClose(Fixture fixture) {
        long currentWatermark = Long.MIN_VALUE;
        boolean lateEventSeen = false;

        for (Signal signal : fixture.signals().stream()
                .sorted(java.util.Comparator.comparingInt(
                        Signal::arrivalOrder))
                .toList()) {
            if (signal.watermark() != null) {
                currentWatermark = Math.max(
                        currentWatermark, signal.watermark());
                continue;
            }

            Event event = signal.event();
            boolean belongsToWindow =
                    event.eventTime() >= fixture.windowStart()
                    && event.eventTime() < fixture.windowEnd();
            boolean beyondAllowedLateness =
                    currentWatermark
                    > fixture.windowEnd() + fixture.allowedLateness();

            if (belongsToWindow && beyondAllowedLateness) {
                lateEventSeen = true;
            }
        }
        return lateEventSeen;
    }

    public static void main(String[] args) {
        Fixture fixture = new Fixture(
                List.of(
                        new Signal(1,
                                new Event("evt-1", "A", 9_000, 10),
                                null),
                        new Signal(2,
                                new Event("evt-2", "A", 11_000, 20),
                                null),
                        new Signal(3, null, 11_000L),
                        new Signal(4,
                                new Event("evt-late-2", "A", 9_500, 7),
                                null)
                ),
                0,
                10_000,
                0
        );

        if (!hasLateEventAfterWindowClose(fixture)) {
            throw new AssertionError("Late-event condition was not reproduced");
        }
        System.out.println("Late-event condition reproduced");
    }
}
```

### 18.1. Limitations of the Example

- The oracle models only the late-event condition to illustrate fixture design; it does not run a real window engine or sink correction.
- In real runtimes, watermarks are dedicated signals rather than inferred from a single event timestamp as in simplified examples.
- If the bug involves per-partition watermarks, idle partitions, or checkpoints, the fixture must retain that metadata.
- Integration tests must run the actual operator/window implementation with matching allowed lateness and trigger policies.

## 19. Shrinking Data for Other Failure Categories

### 19.1. Duplicates or Replays

Retain:

- One event ID.
- Source position/offset.
- Both deliveries or replay.
- Relevant checkpoint/commit boundaries.
- Sink idempotency key and deduplication state.

Unrelated events can be dropped if they do not affect offset progression or checkpoints.

### 19.2. Out-of-Order Per Key

Retain:

- Two or more events sharing a key.
- Original sequences.
- Partition mapping.
- Arrival/completion order causing the failure.
- Pre-existing state before the first event if needed.

Events for unrelated keys are unnecessary unless they induce contention or alter scheduling.

### 19.3. Hot Keys and Backpressure

Retain:

- The key carrying disproportionate share.
- Producer/consumer rate ratio.
- Burst sizes.
- Buffer capacities.
- Parallelism and partition mapping.
- Sink latency or blocking behavior.

Total records can be reduced without erasing skew ratios and burst patterns.

### 19.4. Race Conditions

Retain:

- Minimum competing threads/tasks.
- Shared state/resources.
- Failing interleavings.
- Barriers or synchronization states.
- Minimum executor/thread count exposing the bug.

Never serialize the test just to simplify the fixture.

### 19.5. Schema/Serialization

Retain:

- Schema version.
- Missing/null fields.
- Numeric boundaries, decimal scales, or Unicode.
- Serializer configuration.
- Raw payload bytes if the bug lies in binary encoding.

Strip unrelated fields while keeping field order/encoding intact when serializers depend on them.

### 19.6. Memory Leaks / State Growth

Retain:

- Event sequences driving state growth.
- TTL/cleanup configuration.
- Key counts/cardinality.
- State entry sizes.
- Time or cycles required to cross thresholds.

A three-record fixture cannot reproduce an accumulative memory leak. Such bugs require a compact yet sufficiently long workload or a dedicated state-growth test.

## 20. Evaluating Whether a Fixture Is Small Enough

A good fixture need not have the absolute fewest records. It should satisfy:

| Criterion | Verification Question |
| --- | --- |
| Reproducibility | Does it reproduce the bug reliably? |
| Causality | Does it preserve the triggering conditions? |
| Minimality | Can any record/field be dropped without losing the bug? |
| Fidelity | Does it preserve necessary graph/config/metadata? |
| Determinism | Are clocks, seeds, arrivals, and scheduling controlled? |
| Isolation | Does it run without side effects on production? |
| Privacy | Can it be shared safely? |
| Portability | Can someone else re-run it from the manifest? |
| Oracle quality | Does it pinpoint the original failure? |

### 20.1. 1-Minimal vs. Practical Minimal

A 1-minimal fixture cannot drop any single element under the chosen reduction rule and still reproduce. A practical minimal fixture may be slightly larger while remaining clearer, more stable, and easier to run.

In real projects, a readable, reliable fixture is far more valuable than one a few bytes smaller that relies on fragile timing.

### 20.2. Store Both the Fixture and How It Was Built

If generated by a script, save the generator, version, seed, and manifest. If sanitized from production, save sanitization rules and preserved invariants.

## 21. Integrating Fixtures into Regression Suites

Once a fixture is found:

1. Commit data and manifest into managed test fixtures.
2. Write a test running the real graph/operator at the appropriate test level.
3. Wire in the failure oracle used during reduction.
4. Verify the test fails before the fix and passes after the fix.
5. Keep the test independent of network access and production credentials.
6. Set generous timeouts and control nondeterminism.
7. Document required graph/operator versions.

### 21.1. Tests Must Prove the Fix

A useful regression test reproduces the failure before the fix. If a new fixture passes immediately on buggy code, the fixture likely lost the original trigger condition.

### 21.2. Avoid Opaque Fixtures

Give events meaningful names, explain why each record is required, and comment why it cannot be omitted. Fixtures serve as technical documentation for future investigators.

### 21.3. Separate Unit, Operator, and Integration Fixtures

- Unit fixtures test predicates and transform logic.
- Operator fixtures test state, timers, ordering, and backpressure on a single operator.
- Integration fixtures test connectors, checkpoints, networking, and sink behavior.

Avoid running full clusters when unit/operator tests suffice, yet never rely on unit tests alone for connector or checkpoint bugs.

## 22. Common Mistakes When Shrinking Data

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping only payloads, dropping source metadata | Loses partitions/order/offsets causing the bug. | Keep source positions and routing metadata. |
| Sorting records before replay | Erases late arrivals or race order. | Save and replay arrival order separately. |
| Deleting causal prefixes | State no longer matches failure point. | Keep setup events or state snapshots. |
| Shrinking partitions arbitrarily | Changes hash mappings and interleavings. | Keep relevant partitions and mappings. |
| Balancing keys for a skew bug | Removes the hot key. | Keep relative key distributions. |
| Running sequentially to simplify races | Concurrency bug disappears. | Control interleavings with barriers/latches. |
| Collapsing timestamps to a single value | Breaks timer/window boundaries. | Keep relative time relationships. |
| Replacing all payloads with one dummy | Loses equality/collisions/boundaries. | Sanitize while preserving relevant properties. |
| Checking only exit codes | Mistakes a new crash for the original bug. | Use specific failure oracles. |
| Trusting a single passing run | Discards valid candidates on flaky bugs. | Repeat multiple times and record reproduction rates. |
| Omitting graph config/operator versions | Fails to reproduce the same execution plan. | Save graph/runtime manifests. |
| Replaying into production sinks | Triggers real side effects or duplicates. | Use sandbox/fake sinks and idempotency. |

## 23. Process for Building a Minimal Reproduction Dataset

### Step 1 — Capture Failure

Capture inputs, source positions, graph/operator versions, runtime configs, clocks, seeds, partitions, state/checkpoints, and error/output symptoms.

### Step 2 — Write the Failure Oracle

Define a predicate checking the original bug at the exact target boundary.

### Step 3 — List Invariants to Preserve

Document keys, ordering, causality, event time, watermarks, partitions, state prefixes, concurrency, and schemas.

### Step 4 — Replay Unmodified Capture

Run the raw capture first to confirm the harness reproduces the failure.

### Step 5 — Reduce Records by Groups

Apply delta debugging or drop chunks by key/window/partition while re-running the oracle at every step.

### Step 6 — Shrink Payloads and Metadata

Strip unrelated fields/values while preserving boundaries, nullability, encodings, and necessary source identities.

### Step 7 — Reduce Graph Carefully

Remove operators/branches only after proving they sit outside the causal path and do not affect scheduling/resources.

### Step 8 — Make Replay Deterministic

Control clocks, seeds, arrival sequences, executors, fault injections, and external responses.

### Step 9 — Sanitize and Create Manifest

Mask sensitive data; document schemas, configs, graph version, oracle, and execution instructions.

### Step 10 — Add to Regression Suite

Verify the fixture fails prior to the fix, passes after the fix, and runs reliably in CI.

## 24. Self-Assessment Exercises

**Exercise A — Minimality.** Is the fixture with the fewest records always the best fixture?

**Hint:** No. It must reproduce reliably and preserve structural conditions; practical minimal can be larger than 1-minimal.

**Exercise B — Ordering.** A bug stems from a late event. Should the fixture be sorted by event time before replaying?

**Hint:** No. Keep arrival order and event time separate so the older event still arrives after the watermark.

**Exercise C — State.** Why might a failure-triggering event require retaining earlier events?

**Hint:** Prefixes build the state that the triggering event depends on.

**Exercise D — Partitions.** A bug occurs only with a hot key. If data is shrunk while distributing keys evenly, what happens?

**Hint:** Skew vanishes and the bug may disappear.

**Exercise E — Concurrency.** Why is sequential execution insufficient to reproduce race conditions?

**Hint:** Serialization eliminates interleaving among competing tasks.

**Exercise F — Oracle.** Why is checking only a non-zero process exit code insufficient?

**Hint:** Shrunk fixtures can trigger unrelated crashes. The oracle must verify the specific error signature or symptom.

**Exercise G — Privacy.** When masking customer IDs, why is consistent tokenization required?

**Hint:** To preserve record equality so `keyBy`/joins/dedup behave just like the original fixture.

**Exercise H — Replay.** Besides payloads, what should a manifest store?

**Hint:** Graph/operator versions, schemas, partitions/offsets, arrival order, clocks/seeds, checkpoints/state, runtime configs, and the failure oracle.

## 25. Key Takeaways

**A great reproduction dataset is the smallest dataset preserving the failure-inducing conditions—not simply the fewest lines.** Start with an explicit failure oracle, list invariants to protect, and reduce data systematically by groups.

Preserve ordering, keys/partitions, state prefixes, timestamps/watermarks, concurrency, and graph configurations whenever they participate in the failure. Use deterministic replay, virtual clocks, seeds, and manifests so others can re-run it. Sanitize payloads while maintaining relationships and boundary values. Finally, prove the fixture fails before the fix and passes afterward to turn incident investigations into dependable regression tests.
