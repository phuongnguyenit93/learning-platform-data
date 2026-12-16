# Protecting Invariants and Avoiding Shared Mutable Objects

## 1. Why is sharing mutable objects dangerous in dataflow?

In **Dataflow Programming**, a single result may be read by multiple branches, processed asynchronously by multiple actors, or retained in state across multiple firings. If branches hold references to the same mutable object, one branch can inadvertently alter data another branch is reading.

For example, an order event fans out concurrently to three branches: revenue calculation, risk check, and notification dispatch. If all three receive the same `Order` object with mutable fields, the risk branch might normalize the address by mutating the original object while the revenue branch is reading it. Outcomes depend on thread scheduling; the same input can yield different outputs across runs.

This involves **aliasing** (multiple references pointing to the same object), **data races** (multiple threads accessing the same data, with at least one write lacking proper synchronization), and **invariant** violations (breaking conditions the system requires to always hold).

This lesson belongs to the **Processing State and Feedback** chapter of the `DATAFLOW_PROGRAMMING` module. We focus on protecting shared data, maintaining invariants across state transitions, and designing actor boundaries so parallel execution never alters data semantics.

After this lesson, you will be able to:

1. Identify aliasing and data race scenarios in pipelines.
2. Distinguish immutable objects, unmodifiable views, defensive copies, and ownership transfer.
3. Design immutable messages so multiple branches can read safely.
4. Define invariants and validate them at ingestion, state transition, and emission boundaries.
5. Choose suitable state management strategies: single-writer, immutable state transitions, locks, atomic updates, or transactions.
6. Use Java 17 records, collection copies, and defensive copies properly.
7. Test that data is never unintentionally mutated under concurrent graph execution.

## 2. What is an invariant?

An **invariant** is a condition that must always hold whenever the system considers state valid. Invariants can apply to an object, an actor, a partition, or an entire pipeline.

Examples in an order-processing system:

- Item quantity must be greater than 0.
- Total amount is non-negative and uses the correct currency unit.
- State version only increases, never decreases.
- Event sequences within the same key never move backward.
- An order in `CANCELLED` status cannot transition straight to `SHIPPED`.
- Total tokens or elements inside a window do not exceed the defined limit.

Invariants define **which states are allowed to exist**. If a transformation produces state violating an invariant, the actor must reject the input, emit a structured error, or route the event to a quarantine stream per contract.

### 2.1. Local invariants vs. cross-component invariants

| Scope | Example | Typical check site |
|---|---|---|
| Field/object | quantity > 0, code non-blank | Constructor or factory |
| Message | Valid event ID, non-null timestamp | Ingress adapter |
| Actor state | Monotonically increasing sequence | State transition |
| Partition/key | Only one commit active per key | Keyed state owner |
| Graph | Output emitted only after all required inputs validate | Operator/transaction boundary |
| Business workflow | Do not ship before payment confirmation | Domain transition |

Cross-component invariants cannot always be enforced by a single object's constructor. For example, "only one actor may write an account's state at a time" requires an ownership, partitioning, or runtime synchronization rule.

### 2.2. At which boundaries must invariants hold?

A transformation may use temporary variables in an incomplete state internally, provided no other thread observes that intermediate state and results are published only after invariants are restored.

Practical rules:

1. Validate inputs before entering the graph.
2. Build the next state privately or under synchronization.
3. Verify invariants on the next state.
4. Commit state and output at a consistent boundary.
5. Publish references only after the object is complete and no longer mutated.

Publishing an object early and mutating fields afterward exposes consumers to partial data or shifting versions of the same object.

## 3. Aliasing: multiple branches holding one reference

An object-typed variable in Java stores a reference. Assigning one variable to another copies the reference, not the object.

Example:

```java
Order shared = new Order("O-42", "  Hanoi  ");
Order forRisk = shared;
Order forRevenue = shared;
```

`forRisk` and `forRevenue` point to the same object. If `Order` exposes setters and the risk branch calls `setAddress("Hanoi")`, the revenue branch sees that mutation too.

```mermaid
flowchart TD
    E[Order event] --> R[Risk branch]
    E --> V[Revenue branch]
    E --> N[Notification branch]
    R -. same object reference .-> O[(Shared mutable Order)]
    V -. same object reference .-> O
    N -. same object reference .-> O
```

This problem is not unique to multithreading. Even sequentially, one branch mutating an object alters the input another branch expected to read. Parallel execution makes bugs harder to reproduce because read/write interleavings vary.

### 3.1. Shallow copies do not eliminate all aliasing

Suppose an object holds a list of addresses:

```java
class Customer {
    String id;
    List<Address> addresses;
}
```

Copying `Customer` while reusing `addresses` creates only a *shallow copy*. Both `Customer` instances share the same `List`; even if a new `List` is allocated, `Address` elements themselves may still be shared mutable objects.

To truly separate ownership, identify the full mutable object graph. You can:

- Use immutable types at every level.
- *Deep copy* mutable subparts.
- Transfer ownership so only one party may mutate.
- Hide state behind a synchronized API and never let internal references escape.

Full deep copying is not always needed. If all child elements are immutable, copying the outer container via `List.copyOf` suffices.

## 4. Immutable objects, unmodifiable views, and defensive copies

These three concepts are often confused:

| Approach | Meaning | What does it protect? |
|---|---|---|
| Immutable object | Object state cannot change after creation | Multiple readers can safely share the same object |
| Unmodifiable view | API forbids caller mutation through that view | Does not prevent the backing collection from being mutated elsewhere |
| Defensive copy | Creates a separate copy isolated from caller-owned data | Prevents external changes from affecting the copy |
| Ownership transfer | Grants exclusive use/mutation rights to one party | Avoids multi-party writes if contract is honored |

### 4.1. Unmodifiable views are not immutable snapshots

`Collections.unmodifiableList(source)` returns a view forbidding mutation via that view. Yet if another party mutates `source`, the view reflects those changes.

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
```

If you need a structural snapshot at creation time, use `List.copyOf(source)`. Still, this remains a shallow copy: if elements are mutable objects, those elements can still change.

### 4.2. Defensive copies on both input and output

When accepting a collection from a caller, copy it before storing it. If an accessor returns a mutable internal collection directly, callers can mutate state after the constructor finishes.

General pattern:

```java
public final class Snapshot {
    private final List<String> names;

    public Snapshot(List<String> names) {
        this.names = List.copyOf(names);
    }

    public List<String> names() {
        return names;
    }
}
```

This works cleanly because `String` is immutable. For `List<MutableItem>`, `List.copyOf` does not make `MutableItem` instances immutable; copy or convert each element.

### 4.3. Defensive copies for arrays and buffers

Arrays in Java are mutable even if the reference field is declared `final`. If an object stores `byte[]`, clone on both intake and output:

```java
public final class Packet {
    private final byte[] payload;

    public Packet(byte[] payload) {
        this.payload = payload.clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Never return the internal array directly. With `ByteBuffer`, `asReadOnlyBuffer()` blocks writes through that view, yet does not freeze the backing memory if another reference retains write access. Manage memory ownership or copy for independent snapshots.

## 5. Java 17: records do not automatically make object graphs immutable

Records provide `final` fields, constructors, and generated accessors. That expresses data cleanly, yet **records are only shallowly immutable**: if a component is a mutable `List`, array, or mutable object, callers can still mutate referenced contents.

Example:

```java
record UnsafeBatch(List<String> values) {}
```

`values` cannot be reassigned via the record accessor, yet if the caller retains the original `List`, elements can still be added or removed.

A safer record with immutable elements:

```java
record Batch(List<String> values) {
    Batch {
        values = List.copyOf(values);
    }
}
```

If a component holds a list of mutable objects, convert each element to an immutable type or defensively copy appropriately. Never slap `final` on fields or turn a class into a `record` and declare it thread-safe.

### 5.1. Types commonly used to build immutable messages

- `String`, numeric wrappers like `Integer`, `Long`, `Boolean`.
- `Instant`, `LocalDate`, `LocalDateTime`, and other immutable `java.time` types.
- `enum`s.
- Records containing only immutable components or protected by defensive copies.
- `List.copyOf`, `Set.copyOf`, `Map.copyOf` with immutable elements/keys/values.

`Map.copyOf` and `Set.copyOf` likewise protect only collection structure. If values or elements are mutable, their state can still change.

### 5.2. Types requiring extra care

| Type | Risk | Mitigation |
|---|---|---|
| `ArrayList`, `HashMap` | Elements can be added/removed/modified | Copy or retain private ownership |
| Arrays | Elements are writable | Clone on entry and exit |
| `Date`, `Calendar` | Expose mutating APIs | Convert to `Instant` or copy |
| `StringBuilder` | Mutable content | Convert to `String` before publishing |
| DTOs with setters | Callers can mutate fields | Immutable DTOs or map to event records |
| `ByteBuffer` | Read-only views may share backing storage | Manage ownership or copy |

## 6. Safe publication of objects across threads

An immutable object prevents races only when fully constructed and safely published. If a constructor lets `this` escape before finishing, or the object holds mutable references modified after publication, readers can still observe unintended state.

In Java, mechanisms such as `ExecutorService.submit`, concurrent queues, `volatile`, `synchronized`, and atomic variables establish *happens-before* relationships per their contracts. They guarantee memory visibility and ordering; they do not magically turn mutable objects into immutable ones.

### 6.1. Safe publication rules

1. Fully initialize all fields before publishing the reference.
2. Never let `this` escape from constructors.
3. Use `final` fields for immutable state and hold no unprotected mutable references.
4. Pass messages across threads using well-defined concurrent queues, executors, or synchronization.
5. After publication, never mutate the message or any observable nested objects.
6. When state must update, build a new version or use a single synchronization mechanism.

### 6.2. Visibility is not atomicity

`volatile` guarantees visibility and ordering rules for that field, yet read-modify-write operations like `counter++` remain non-atomic. Likewise, a concurrent map protects map structure, not concurrent multi-thread mutations to mutable values inside the map.

For example, `ConcurrentHashMap<String, MutableState>` protects map operations, yet two threads calling `state.increment()` on the same `MutableState` still need internal synchronization/atomics or a single-writer rule.

## 7. Designing immutable messages for fan-out

When one event routes to multiple branches, the cleanest, most testable approach is building an immutable message at ingress and sharing that same reference across readers.

```mermaid
flowchart LR
    S[External input] --> V[Validate and normalize]
    V --> I[Immutable event]
    I --> A[Risk analysis]
    I --> B[Revenue calculation]
    I --> C[Notification]
    A --> OA[Risk result]
    B --> OB[Revenue result]
    C --> OC[Notification result]
```

Branches read the exact same event without cloning the entire payload. If a branch needs specialized normalization, it constructs a new object for its own output rather than mutating the shared event.

### 7.1. Separating commands and events

- **Command:** expresses a request to perform an action; handlers may update state under ownership rules.
- **Event:** expresses a fact that occurred; published events should be immutable so every subscriber observes identical history.
- **Snapshot:** expresses a point-in-time state version; consumers reading a snapshot must never mutate it.

Separating these three prevents a subscriber from accidentally altering data treated as historical fact.

### 7.2. Normalize at ingress, not on shared objects

If multiple branches need the same canonical format, normalize once prior to fan-out and publish an immutable event. If each branch has distinct rules, create separate projections:

- Risk projection holds normalized features for the risk model.
- Revenue projection holds validated amounts/currencies.
- Notification projection holds formatted messaging.

Projections can share immutable values like IDs and timestamps, while each branch owns its own output structure.

## 8. Managing state via immutable transitions

A stateful actor typically applies a transition:

\[
S_{n+1}=f(S_n,E_n)
\]

Where \(S_n\) is current state and \(E_n\) is the incoming event. When `f` constructs a new \(S_{n+1}\) instead of mutating \(S_n\), state versions become much easier to inspect and compare.

A clean transition should:

1. Accept validated state and event.
2. Verify the event matches the key and expected sequence.
3. Build the next state without mutating old state.
4. Validate invariants on the new state.
5. Commit the new version under concurrency rules.
6. Emit outputs only after commit succeeds.

This separates computation from commitment. It also aids replay because identical state and events reproduce identical next states when the transition is pure and free of external clocks/randomness.

### 8.1. Example invariants for per-device state

Suppose each device emits telemetry with increasing sequences. State stores:
- `deviceId`: device identifier.
- `version`: state update count.
- `lastSequence`: latest received sequence.
- `readings`: bounded window of recent samples.

Invariants:

- `deviceId` is non-blank.
- `version` is non-negative and increments by exactly 1 on each successful transition.
- `lastSequence` never decreases.
- Every reading belongs to the same device.
- Sequences in the window strictly increase.
- Reading count does not exceed `WINDOW_SIZE`.

If an incoming event has sequence `<= lastSequence`, the transition rejects it or routes it to duplicate/out-of-order handling per policy. Never silently roll state backward in time.

## 9. Java 17: immutable events and state transitions

The following example uses records for events and state snapshots. Lists are copied on construction; `Reading` elements are themselves records holding only immutable types. `append` produces a new state while leaving prior state intact.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ImmutableDataflowStateDemo {
    private static final int WINDOW_SIZE = 5;

    record Reading(
        String deviceId,
        long sequence,
        Instant eventTime,
        double value
    ) {
        Reading {
            Objects.requireNonNull(deviceId, "deviceId");
            Objects.requireNonNull(eventTime, "eventTime");

            if (deviceId.isBlank()) {
                throw new IllegalArgumentException("deviceId is blank");
            }
            if (sequence < 0) {
                throw new IllegalArgumentException("sequence must be non-negative");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("value must be finite");
            }
        }
    }

    record DeviceWindow(
        String deviceId,
        long version,
        long lastSequence,
        List<Reading> readings
    ) {
        DeviceWindow {
            Objects.requireNonNull(deviceId, "deviceId");
            readings = List.copyOf(readings);

            if (deviceId.isBlank()) {
                throw new IllegalArgumentException("deviceId is blank");
            }
            if (version < 0) {
                throw new IllegalArgumentException("version must be non-negative");
            }
            if (readings.size() > WINDOW_SIZE) {
                throw new IllegalArgumentException("window is too large");
            }

            long previous = -1;
            for (Reading reading : readings) {
                if (!reading.deviceId().equals(deviceId)) {
                    throw new IllegalArgumentException("mixed device IDs");
                }
                if (reading.sequence() <= previous) {
                    throw new IllegalArgumentException("sequence is not increasing");
                }
                previous = reading.sequence();
            }

            long expectedLast = readings.isEmpty()
                ? -1
                : readings.get(readings.size() - 1).sequence();

            if (lastSequence != expectedLast) {
                throw new IllegalArgumentException("lastSequence mismatch");
            }
        }

        static DeviceWindow empty(String deviceId) {
            return new DeviceWindow(deviceId, 0, -1, List.of());
        }
    }

    static DeviceWindow append(DeviceWindow current, Reading incoming) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(incoming, "incoming");

        if (!current.deviceId().equals(incoming.deviceId())) {
            throw new IllegalArgumentException("event belongs to another device");
        }
        if (incoming.sequence() <= current.lastSequence()) {
            throw new IllegalArgumentException("duplicate or out-of-order event");
        }

        List<Reading> nextReadings = new ArrayList<>(current.readings());
        nextReadings.add(incoming);

        if (nextReadings.size() > WINDOW_SIZE) {
            nextReadings.remove(0);
        }

        return new DeviceWindow(
            current.deviceId(),
            current.version() + 1,
            incoming.sequence(),
            nextReadings
        );
    }

    public static void main(String[] args) {
        DeviceWindow state0 = DeviceWindow.empty("sensor-7");

        Reading first = new Reading(
            "sensor-7", 10, Instant.parse("2026-12-06T08:00:00Z"), 28.4);
        Reading second = new Reading(
            "sensor-7", 11, Instant.parse("2026-12-06T08:00:01Z"), 28.5);

        DeviceWindow state1 = append(state0, first);
        DeviceWindow state2 = append(state1, second);

        System.out.println("state0 version=" + state0.version()
            + ", samples=" + state0.readings().size());
        System.out.println("state1 version=" + state1.version()
            + ", samples=" + state1.readings().size());
        System.out.println("state2 version=" + state2.version()
            + ", lastSequence=" + state2.lastSequence());

        // The list is unmodifiable and Reading values are immutable.
        try {
            state2.readings().add(first);
        } catch (UnsupportedOperationException expected) {
            System.out.println("Cannot mutate published snapshot");
        }
    }
}
```

Save as **ImmutableDataflowStateDemo.java**, compile with **javac ImmutableDataflowStateDemo.java**, and run **java ImmutableDataflowStateDemo** on JDK 17 or later.

### 9.1. What is protected in this example?

- `Reading` validates mandatory fields and valid values at creation time.
- `DeviceWindow` uses `List.copyOf` to decouple list structure from callers.
- `Reading` elements are immutable, so a shallow list copy suffices here.
- The constructor verifies increasing sequences, consistent device ID, window cap, and `lastSequence`.
- `append` never mutates old state; it builds a new snapshot with version incremented by one.
- Duplicate or out-of-order events are rejected before creating new state.

In production, state transitions also need a commit rule when multiple workers handle one device. For instance, partition by `deviceId` for a single actor owning that key's state, or use compare-and-set/version checks so only one transition wins. Immutability alone does not resolve conflicts when two workers commit from the same old version.

## 10. Choosing a state management strategy

Not every system must make every object immutable. What matters is controlling who holds write permission, when state is published, and how invariants are enforced.

| Strategy | How it works | When suitable | Risks/cost |
|---|---|---|---|
| Immutable state | Every update builds a new version | Fan-out, snapshots, small/medium state | Copying can cost CPU/memory |
| Single-writer | One actor/partition owns a key's state | Stateful streams, keyed aggregations | Requires proper routing and failover |
| Lock/synchronized | Guards shared read/write region | Small mutable state, low contention | Can bottleneck or deadlock |
| Atomic/CAS | Commits if version is unchanged | Contended updates safe to retry | Retry contention; logic must repeat safely |
| Copy-on-write | Readers use snapshots; writers copy | Many readers, rare writers | Updates incur copy cost |
| Transaction | State and output commit together | Side effects/offsets/state need consistency | Requires transaction support |
| Ownership transfer | One party holds exclusive mutation rights | Buffer/worker handoff | Ownership rules must be clear |

### 10.1. Single-writer per key

A straightforward way to avoid races routes all events of the same key to one state owner. Distinct keys still execute in parallel.

```mermaid
flowchart LR
    E[Events] --> P[Partition by deviceId]
    P --> W1[Worker 1: keys A, D]
    P --> W2[Worker 2: keys B, E]
    P --> W3[Worker 3: keys C, F]
    W1 --> S1[Owned state]
    W2 --> S2[Owned state]
    W3 --> S3[Owned state]
```

This reduces locking inside actors. Still, on partition rebalancing or worker failures, state, checkpoints, and ownership must migrate consistently. Epochs/fencing tokens prevent old workers from writing after a key moves.

### 10.2. Locks and synchronized

If multiple threads must mutate the same mutable object, use locks to protect the full invariant. Keep critical sections short, avoid network calls or external callbacks while holding locks, and enforce consistent multi-lock ordering to reduce deadlocks.

Never lock individual fields separately when invariants span multiple fields. For instance, `balance` and `version` must update together; separate locks allow readers to observe mismatched pairs.

### 10.3. Atomic updates and compare-and-set

With immutable state, store the state reference in an `AtomicReference` and update via CAS:

```java
AtomicReference<DeviceWindow> stateRef =
    new AtomicReference<>(DeviceWindow.empty("sensor-7"));

while (true) {
    DeviceWindow current = stateRef.get();
    DeviceWindow next = append(current, incoming);

    if (stateRef.compareAndSet(current, next)) {
        break;
    }
}
```

If CAS fails, another worker updated state; the loop reads the new version and recomputes. The transition function should be pure, or at least perform no side effects prior to CAS succeeding. Calling a payment API inside the CAS loop could execute it repeatedly on retries.

### 10.4. Transactions and outputs

If an actor updates state and then emits an event, crashing between the two leaves state altered without output published, or output published without state committed. When consistency is required, wrap state and output in a transaction if supported, or use a transactional outbox: persist state and an outbox row in the same transaction, then relay outbox messages idempotently.

## 11. Protecting invariants at dataflow boundaries

A pipeline should designate which boundary enforces each invariant:

| Boundary | Responsibility | Example |
|---|---|---|
| Ingress | Validate external data | Non-blank ID, valid schema |
| Normalize | Canonicalize into immutable message | Normalize currency/timezone |
| Queue/fan-out | Never mutate post-publish | Share immutable events |
| Actor transition | Enforce state invariants | Increasing sequence, valid version |
| Commit | Prevent lost updates | Single-writer, CAS, or transactions |
| Sink | Enforce business invariants | Unique event ID, idempotency key |
| Recovery | Restore state with input position | Consistent checkpoints and snapshots |

Do not validate invariants only at the end of the graph. If bad inputs traverse multiple stages, errors corrupt downstream state and become hard to trace.

### 11.1. Validate once or multiple times?

Schema/structural checks can run at ingress, yet actors still verify invariants involving current state. For instance, ingress checks `sequence >= 0`; the actor checks `sequence > lastSequence`. Two checks guard two distinct contracts.

For already-validated immutable data, avoid repeating expensive checks in every branch. Still, boundaries between trust domains or post-deserialization should validate data per contract.

### 11.2. Never leak intermediate state

An update may involve several steps: deducting inventory, bumping version, building output. If another consumer reads state after deducting inventory yet before updating version, invariants break.

Construct a fresh object and swap references atomically, wrap the transition in a lock, or use a transaction. Publish state only once all checks pass.

## 12. Copying, structural sharing, and performance

Immutability does not require copying everything at every stage. Excessive copying causes significant allocation and garbage collection. Ways to reduce cost:

- Use immutable payloads and share the same reference across readers.
- Copy only changed structural parts; share immutable sub-nodes.
- Use persistent data structures if collections update frequently with large data.
- Batch immutable items to reduce tiny-object counts.
- Transfer buffer ownership once producers stop using them.
- Cap state/window sizes so copy costs stay bounded.
- Use read-only views only when no writer retains mutation rights to backing memory.

### 12.1. Structural sharing

A persistent tree/list builds new versions by sharing unchanged subtrees with prior versions. Because shared nodes are immutable, many versions coexist without copying the full structure.

For example, a new configuration snapshot modifies a single entry in a large map while sharing unchanged entries. Standard Java collections are not general persistent collections, so adopt an immutable/persistent collection library if workloads warrant it.

### 12.2. When are defensive copies enough?

- Small payloads and moderate frequency: simple defensive copies, easy to audit.
- Large yet immutable payloads: share references.
- Large buffers moving across workers: ownership transfer with clear contracts.
- Many readers, rare writers: snapshots/copy-on-write.
- Many writers: single-writer per key, locks, CAS, or transactions.
- Long-term persisted data: versioned, schema-tagged immutable snapshots.

Pick the simplest approach meeting invariants, throughput, and memory budgets. Never optimize by sharing mutable references without explicit ownership/synchronization contracts.

## 13. Testing invariants and race conditions

One successful test run does not prove the absence of races. Concurrency bugs may surface only under load, specific thread interleavings, or mid-transition worker crashes.

Recommended test suites:

| Test | How to run | What to prove |
|---|---|---|
| Defensive copy | Mutate input collection after creating message | Message stays unchanged |
| Accessor protection | Attempt mutating returned collections/arrays | Internal state cannot be altered |
| Shallow vs. deep | Include mutable child elements | Verify exact copy boundaries |
| Fan-out | Send same message to multiple branches | Branches never alter shared input |
| Invariant | Send negative/duplicate/backward sequences | Transition rejects or routes to error |
| Concurrent update | Multiple workers update same key | No lost updates/versions |
| CAS retry | Force high CAS contention | No duplicate side effects |
| Snapshot consistency | Read state during updates | Readers see a single valid version |
| Recovery | Restart after state commits | State and offsets align |
| Property-based | Generate varied event sequences | Invariants hold after every transition |

### 13.1. Properties to verify automatically

- `version` after a successful transition equals prior version plus one.
- `lastSequence` never decreases.
- Every element in a snapshot belongs to the right key.
- Window size stays within `[0, WINDOW_SIZE]`.
- Identical state and valid event produce identical next state when transitions are deterministic.
- Rejected events leave prior state untouched.
- Mutating input collections post-publish leaves published snapshots intact.

### 13.2. Stress tests do not replace design verification

Stress tests expose races faster yet cannot prove race freedom. Pair them with ownership reviews, happens-before audits, static analysis, and concurrency tests. When failures happen, log `eventId`, `key`, `stateVersion`, `worker`, and commit order for reproduction.

## 14. Common mistakes

**Assuming `final` means immutable.** `final` prevents reassigning the reference, not mutating the referenced object.

**Assuming `record` is deeply immutable.** Records protect only component references; nested collections and objects can remain mutable.

**Treating unmodifiable views as snapshots.** Backing collections can still be mutated by another owner.

**Copying lists without copying mutable elements.** Aliasing survives deeper inside the object graph.

**Returning internal arrays from accessors.** Callers can mutate object internals post-publication.

**Using concurrent collections then mutating values unsynchronized.** Thread-safe collections do not make stored value objects thread-safe.

**Read-modify-write on `volatile`.** Visibility does not make multi-step sequences atomic.

**Publishing messages and continuing to mutate them.** Downstream branches observe shifting data mid-flight.

**Executing side effects inside CAS retry loops.** Failed CAS retries can repeat side effects multiple times.

**Updating multiple fields without one commit boundary.** Readers can observe half-old, half-new states.

**Unconditional deep copies on large payloads.** Causes unnecessary allocations, GC, and latency; prefer immutable sharing or ownership transfer where appropriate.

## 15. Practice lab: protecting telemetry pipeline state

### Context

A pipeline ingests telemetry keyed by `deviceId`. Three branches read every event: threshold alerting, window aggregation, and history storage. The aggregation actor retains the latest 5 samples and latest sequence per device.

### Requirements

Design messages and state so that:

- All three branches read the same event without mutating shared data.
- Each state accepts only events with sequence greater than already processed.
- Windows hold at most 5 samples.
- Each successful update bumps version by exactly one.
- Two workers cannot overwrite each other's updates.
- Replaying old events neither rolls state backward nor emits duplicate outputs.

### Implementation steps

1. Build immutable `Reading` with device ID, sequence, event time, and value.
2. Validate events at ingress and normalize timestamps.
3. Build `DeviceWindow` snapshots with defensive copies of readings.
4. Write pure transition `append(current, event)` returning new state.
5. Route events by `deviceId` for single-writer ownership, or use CAS/version checks.
6. Emit outputs only after state commits successfully.
7. Use event IDs/idempotency keys at sinks to guard replays.
8. Test duplicate sequences, backward sequences, malformed payloads, and concurrent updates.
9. Measure allocation/GC as window sizes and event rates scale.

### Acceptance criteria

- Published messages cannot be mutated by any branch.
- Prior state remains untouched after producing new state.
- Sequence, version, and window-size invariants are checked on every transition.
- Concurrent updates never lose versions or overwrite newer state.
- Duplicate/out-of-order events follow explicit policies.
- Side effects neither execute pre-commit nor repeat on retries.
- Copying overhead stays within memory/latency budgets.

## 16. Checklist before sharing objects across actors

1. **Ownership:** who creates the object, who may mutate it, and when do mutation rights end?
2. **Aliasing:** how many references point to the object and its children?
3. **Immutability:** are fields, collections, arrays, and nested payloads genuinely immutable?
4. **Defensive copying:** are inputs copied and accessors protected?
5. **Publication:** is the object fully constructed before passing through queues/executors?
6. **Invariants:** which conditions must hold before and after every transition?
7. **State owner:** does each key have a single writer, or are locks/CAS/transactions needed?
8. **Atomicity:** are related fields committed together?
9. **Fan-out:** do branches only read shared events and build private projections?
10. **Replay:** are transitions deterministic and side effects idempotent?
11. **Performance:** do copying, allocation, and GC stay within budget?
12. **Observability:** do logs record event IDs, keys, versions, and transition rejection reasons?

In dataflow, sharing a reference is not inherently dangerous; risk arises when multiple parties can mutate shared state without clear ownership or synchronization rules. Immutable messages, version-producing state transitions, and commit-boundary invariant checks allow parallel branches to see consistent data. When state must remain mutable, restrict writers or guard the full transition with appropriate locks, CAS, or transactions.