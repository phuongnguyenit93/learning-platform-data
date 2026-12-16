# Determinism When State and Side Effects Coexist

> **Key idea:** A dataflow pipeline can maintain determinism even while holding state and performing side effects, provided event ordering, state transition rules, and side-effect execution boundaries are explicitly controlled. Identical inputs yield identical outputs only when initial state, meaningful processing order, logic version, and relevant environmental data are all fixed. If multiple branches mutate state or call external systems on uncontrolled schedules, results can depend on execution order, retries, and failure timing.

This lesson belongs to the **Processing State and Feedback** chapter of the **DATAFLOW_PROGRAMMING** module. It connects determinism with dataflow models, pipelines, stream merging, scheduling, distributed processing, and implementations via Java `CompletableFuture` or Reactive Streams. The focus is designing testable state transitions, coordinating side effects, handling retries/idempotency, and preserving reproducibility.

## 1. Why do state and side effects make things harder?

A pure transformation takes input and returns output. Given the same input, it returns the same output:

~~~text
normalize("  DataFlow ") -> "dataflow"
normalize("  DataFlow ") -> "dataflow"
~~~

A stateful step also depends on prior state:

~~~text
State: inventory = 10
Event: Reserve(3)
Result: inventory = 7
~~~

If the same `Reserve(3)` event is applied again, state can become 4. The outcome thus depends on initial state and whether the event was already applied.

Side effects broaden the dependency scope. For instance, an actor might update a balance and send an email or invoke a payment API. The external system may time out after receiving the request; the caller does not know whether the operation occurred. Retrying could trigger the side effect a second time.

~~~mermaid
flowchart LR
    I["Input event"] --> P["Pure decision"]
    P --> D["State transition"]
    D --> S["Persist state"]
    D --> C["Effect command"]
    C --> X["External system"]
    X --> O["Observed result"]
    O --> F["Feedback event"]
    F --> I
~~~

The diagram shows a typical flow: business decision, state update, emitting a side-effect command, and receiving external outcomes as feedback. Each boundary needs explicit contracts for ordering, retries, and uniqueness.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish determinism across pure computations, state transitions, and side effects.
2. Model state via state transition functions with explicit inputs and outputs.
3. Identify race conditions and the impact of event ordering.
4. Separate business decisions from I/O and external systems.
5. Design idempotency, transactions, outboxes, retries, and replay.
6. Use `CompletableFuture` or Reactor to coordinate ordered processing with bounded concurrency.

## 2. What conditions does determinism require?

Determinism can be stated as a contract:

> Given the same logic version, the same input stream in the same order, the same initial state, and the same recorded environmental values, the system produces the same sequence of state/output/commands under its defined semantics.

Typically required conditions:

- **Deterministic input:** event contents and order are known.
- **Deterministic initial state:** same snapshot or starting state.
- **Deterministic transitions:** same state and event yield the same next state and decision.
- **Contractual scheduling:** non-commutative operations are ordered or serialized.
- **Controlled environment:** time, random values, external responses, and configuration are passed in or recorded.
- **Identified side effects:** retries can recognize the same request to avoid unintended duplicate effects.

If any condition is missing, determine whether it is an accepted source of non-determinism or a design bug.

### 2.1. Determinism does not mean running the whole system sequentially

A system can run in parallel and remain deterministic if tasks are independent or explicitly coordinated.

For example, two actors updating two distinct accounts can execute concurrently. Yet two actors debiting the same account must synchronize by account ID or use atomic conditional updates.

The goal is serializing **dependent operations**, not eliminating all concurrency.

## 3. Pure state transition model

A testable design expresses business logic as a function:

\[
\delta(S,E) = (S', O, C)
\]

Where:

- \(S\): current state.
- \(E\): incoming event.
- \(S'\): next state.
- \(O\): business output that may be emitted.
- \(C\): commands requesting side effects.

Function \(\delta\) does not directly write to databases, send emails, or make HTTP calls. It solely decides which state to transition to and which commands to emit.

Inventory state example:

~~~text
State:
    available = 10
    version = 7

Event:
    Reserve(orderId="O-42", quantity=3)

Decision:
    nextState.available = 7
    nextState.version = 8
    output = ReservationAccepted("O-42")
    command = SendReservationNotice("O-42")
~~~

If only 2 items remain in stock, the function returns unchanged state and `ReservationRejected`. Identical state and event always yield identical decisions.

### 3.1. Functional core and imperative shell

An application can split into two regions:

- **Functional core:** validates, computes, applies rules, and produces decisions via pure functions.
- **Imperative shell:** reads inputs, loads state, commits transactions, calls APIs, emits messages, and handles I/O failures.

~~~mermaid
flowchart LR
    A["Event + State"] --> F["Functional core"]
    F --> D["Next state + commands"]
    D --> T["Transaction / state store"]
    D --> E["Effect executor"]
    E --> X["Database / HTTP / Email"]
    X --> R["Result event"]
~~~

This separation allows unit-testing business logic without databases or networks. Side effects still require separate integration tests, since pure function determinism does not prove external services always reply identically.

## 4. Event ordering can alter results

State transitions are generally non-commutative: changing event order can change outcomes.

Suppose initial state is `status = ACTIVE`:

~~~text
Event A: SuspendAccount
Event B: ChargePayment
~~~

Processing A before B may reject the payment because the account is suspended. Processing B before A may accept the payment before suspending the account.

\[
\delta(\delta(S,A),B) \ne \delta(\delta(S,B),A)
\]

Hence, if business logic requires order, the runtime must preserve it.

### 4.1. Sequence numbers and partition keys

Ways to establish order:

- Attach monotonically increasing sequence numbers per entity.
- Partition by account ID/order ID so same-entity events share a stream.
- Use optimistic concurrency with state versions.
- Reject stale-version events or detect sequence gaps.
- Assign a coordinator/actor owning a key's state.

Do not assume arrival order across distributed workers equals business order. Message brokers, retries, and networks can reorder events.

### 4.2. Commutative operations and parallel processing

Some operations combine safely in any order, such as non-overflowing integer addition:

\[
(a+b)+c = a+(b+c), \qquad a+b=b+a.
\]

Aggregations like `count` or `sum` partition and merge easily. By contrast, state updates like "overwrite with latest," "deduct inventory," or "advance order status" cannot be arbitrarily reordered.

Even addition requires attention to numeric types: integers can overflow; floating-point numbers can yield different sums depending on summation order. If bit-for-bit stability is required, choose matching numeric representations and reduction order.

## 5. Race conditions when multiple actors mutate state

A common bug is non-atomic read-modify-write:

~~~text
State balance = 100

Worker A reads balance = 100
Worker B reads balance = 100
Worker A writes balance = 70
Worker B writes balance = 80
~~~

If A deducts 30 and B deducts 20, the right result is 50. Yet because both read the same stale value, the final write overwrites the earlier update and leaves balance = 80.

This is a **lost update**. Common remedies:

- Per-key locking or actor serialization.
- Atomic operations/compare-and-set.
- Optimistic locking with versions.
- Appropriate transaction isolation.
- Partitioning so one worker owns each key's state at a time.

### 5.1. Optimistic concurrency

With optimistic locking, state carries a version. When writing, the app requires the current version to still equal the version read:

~~~sql
UPDATE account
SET balance = 70, version = 8
WHERE account_id = 'A-1' AND version = 7;
~~~

If affected rows equal 0, another worker changed state. The app must re-read, recompute its decision, or return a conflict per contract.

Optimistic locking detects contention; it does not decide which event wins. Business rules and ordering still must be defined.

## 6. Side effects and environmental non-determinism

A side effect observes or alters the environment outside the function, such as:

- Writing to a database or file.
- Sending email/SMS.
- Calling an HTTP API.
- Publishing a message.
- Reading the system clock or a random source.
- Charging a payment or actuating hardware.

The exact same command can yield different results due to the environment:

~~~text
ChargePayment(orderId="O-42", amount=100)

Attempt 1: timeout, unknown if provider charged
Attempt 2: provider returns success
~~~

You cannot conclude solely from a timeout that the operation failed. Blind retries can charge twice.

### 6.1. Making environmental data explicit inputs

Instead of calling the clock or random generator inside business functions, pass values in:

~~~text
decide(
    state,
    event,
    eventTime,
    generatedId,
    exchangeRateSnapshot
)
~~~

When these values are recorded, the function can be re-run with identical inputs to reproduce decisions.

Similarly, responses from external services should be converted into persistable events/records, such as `PaymentAuthorized` or `PaymentDeclined`. Downstream logic processes those events as input data.

## 7. Retries, idempotency, and duplicate messages

In distributed systems, messages can be redelivered if a consumer finishes processing yet crashes before acknowledging offset/ack. Thus, many real systems must be designed for **at-least-once delivery**.

An idempotent operation can be executed repeatedly without changing observed outcome after the first execution:

~~~text
SetOrderStatus(orderId="O-42", status="PAID")
SetOrderStatus(orderId="O-42", status="PAID")
~~~

Repeating an absolute state assignment can be safer than commands like `IncreaseBalance(100)`.

### 7.1. Idempotency key

Each command can carry a stable unique key:

~~~text
commandId = "payment:O-42:attempt-1"
~~~

The consumer or provider records processed keys. Receiving the same command ID again returns the prior result or skips duplicate side effects.

Choose key scope and retention long enough to cover retry/replay horizons. Expiring keys too early allows an older message to re-trigger effects.

### 7.2. Exactly-once requires end-to-end alignment

A broker may guarantee message processing within a specific transaction boundary, yet that does not automatically make side effects across every external system occur once.

For example, the database commits an internal payment while the notification HTTP call times out. The system must know which commands were emitted, which completed, and how retries work. Exactly-once is a property of coordinating source, state store, message broker, and sink together, not a single config flag.

## 8. Transactional outbox: reliably linking state and side effects

A classic failure mode:

1. Database state write succeeds.
2. Process crashes before publishing the message.
3. State changed, yet downstream never receives the event.

The converse also occurs: publish succeeds while the state transaction rolls back.

The **transactional outbox** closes this gap by writing state and an outbox row inside the same database transaction.

~~~mermaid
flowchart TD
    E["Input event"] --> D["Pure decision"]
    D --> T["DB transaction"]
    T --> S["Update state"]
    T --> O["Insert outbox row"]
    O --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> C["Idempotent consumer"]
~~~

Workflow:

1. Read state/version and compute next state plus commands.
2. Within one transaction, persist next state and outbox record.
3. Relay reads outbox and publishes to the broker.
4. Once published, relay marks the record sent or saves an appropriate checkpoint.
5. Downstream consumers use event IDs/idempotency keys to handle duplicate messages safely.

The relay may republish if it crashes after sending yet before marking completion. Thus, consumers still need idempotency.

Outbox ensures state changes and publication intent commit atomically inside the same database. It does not create an automatic distributed transaction spanning all external services.

## 9. Event sourcing and state reconstruction

In event sourcing, the system stores the sequence of accepted events rather than only current state. State is derived by applying events in order:

\[
S_n = \delta(\delta(\ldots\delta(S_0,E_1),E_2)\ldots,E_n).
\]

Example:

~~~text
S0: balance = 0
E1: Deposit(100)  -> balance = 100
E2: Withdraw(30)  -> balance = 70
E3: Deposit(20)   -> balance = 90
~~~

Advantages:

- Complete change history for auditing.
- Ability to rebuild state via replay.
- Ability to build alternate projections from the same event log.
- Easy inspection of which event produced a decision.

Conditions for replay to reproduce outcomes:

- Event log preserves required ordering.
- Projection logic is explicitly versioned.
- Transitions do not read clocks, random sources, or unrecorded external APIs.
- Event schemas have compatibility and migration rules.
- Side effects are not re-executed as though events were new.

### 9.1. Snapshots

For long event logs, rebuilding from scratch can be slow. Snapshots store state at a sequence number so replay only processes subsequent events:

~~~text
Snapshot at sequence 10,000
    + Event 10,001
    + Event 10,002
    + ...
    = Current state
~~~

Snapshots are an optimization, not a replacement for the event log. Store schema/logic versions alongside the sequence number to know precisely where replay resumes.

## 10. Feedback loops and loop state

In dataflow, a step's output can return as input to an earlier step. Example temperature control system:

~~~mermaid
flowchart LR
    S["Set point"] --> C["Controller"]
    C --> A["Actuator"]
    A --> P["Physical process"]
    P --> M["Sensor"]
    M --> C
~~~

The controller reads sensor feedback, compares against the setpoint, and issues adjustment commands. State may include accumulated integral values, prior error, and actuator status.

Feedback loops can oscillate or repeat responses if:
- Sensors resend identical readings without sequences/versions.
- Control commands retry against non-idempotent actuators.
- Multiple controllers drive one actuator simultaneously.
- High feedback lag causes controllers to act on stale state.
- Rate limits or stopping conditions are missing.

### 10.1. Making feedback predictable

A well-defined feedback loop requires:

- Meaningful sequence numbers or timestamps on each observation.
- A single entity owning state/control per device or key.
- Rules for duplicate and late observations.
- Command rate limits and timeouts.
- Command IDs so actuators recognize retries.
- Stopping conditions, safety bounds, and fallback behavior on feedback loss.

For stateful loops, look beyond graph topology. Specify initial tokens, starting state, feedback ordering, and loop termination.

## 11. Java: separating pure decisions from side effects

This Java 17 example models a state transition as a pure function. It returns new state and commands; an outer layer executes commands.

~~~java
import java.util.List;

public class DeterministicTransition {
    record State(int available, long version) {}
    record Reserve(String orderId, int quantity) {}
    record Command(String type, String orderId) {}
    record Decision(State next, String result, List<Command> commands) {}

    static Decision decide(State state, Reserve event) {
        if (event.quantity() <= 0) {
            return new Decision(
                state, "INVALID_QUANTITY", List.of());
        }

        if (state.available() < event.quantity()) {
            return new Decision(
                state, "REJECTED", List.of());
        }

        State next = new State(
            state.available() - event.quantity(),
            state.version() + 1
        );

        Command command =
            new Command("SEND_RESERVATION_NOTICE", event.orderId());

        return new Decision(
            next, "ACCEPTED", List.of(command));
    }

    public static void main(String[] args) {
        State initial = new State(10, 7);
        Reserve event = new Reserve("O-42", 3);

        Decision first = decide(initial, event);
        Decision second = decide(initial, event);

        System.out.println(first.equals(second)); // true
        System.out.println(first.next());         // State[available=7, version=8]
    }
}
~~~

Given identical state and event, `decide` returns identical decisions. In production, the orchestrator:

1. Reads state with version.
2. Calls `decide`.
3. Persists new state via transaction/optimistic lock.
4. Inserts commands into the outbox within the same transaction.
5. Lets the relay execute side effects and record results.

Never send emails or make HTTP calls directly inside `decide`, as retrying the function would repeat side effects.

## 12. Java CompletableFuture: per-entity ordering and cross-entity concurrency

`CompletableFuture` composes asynchronous steps. When two events mutate the same entity, chain them sequentially to preserve order while independent entities run in parallel.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;

public class PerKeySequencer {
    private final ConcurrentHashMap<String, CompletableFuture<Void>> tails =
        new ConcurrentHashMap<>();

    private final Executor executor;

    public PerKeySequencer(Executor executor) {
        this.executor = executor;
    }

    public CompletableFuture<Void> submit(
            String key, Runnable action) {
        return tails.compute(key, (k, previous) -> {
            CompletableFuture<Void> start =
                previous == null
                    ? CompletableFuture.completedFuture(null)
                    : previous.handle((ignored, error) -> null);

            CompletableFuture<Void> next =
                start.thenRunAsync(action, executor);

            return next;
        });
    }
}
~~~

Each key holds a chain tail future. New events for the same key append after the prior event; distinct keys execute concurrently.

This illustrates single-process behavior within one JVM. Production code must manage map lifecycle, key caps, business errors, shutdown, and guarantee only one instance owns that key's ordering. `ConcurrentHashMap` does not serialize across processes or machines.

If errors must be preserved, do not always swallow errors via `handle`; decide whether later events proceed when an earlier event fails. Record errors in state, apply bounded retries, or pause the partition per contract.

## 13. Reactor: concatMap and flatMap

In Project Reactor, `concatMap` processes elements sequentially, moving to the next item only after the current inner `Publisher` completes:

~~~java
Flux<Decision> decisions = events.concatMap(event ->
    loadState(event.key())
        .map(state -> decide(state, event))
        .flatMap(decision -> persistAndPublishIntent(decision))
);
~~~

`loadState`, `decide`, and `persistAndPublishIntent` are application-defined functions. This composition serializes processing within that subscription; it does not enforce global order across multiple subscriptions or instances.

`flatMap` allows inner `Publisher`s to run concurrently:

~~~java
Flux<Result> results = events.flatMap(
    event -> processIndependentEvent(event),
    16
);
~~~

Use `flatMap` when events are independent or when the state store handles synchronization/versioning. If two events modify state where order matters, concurrency can change results.

A common pattern partitions events by key, serializes inside each partition, and runs partitions in parallel. Monitor hot keys, ordering, retries, and recovery when workers change ownership.

## 14. Testing determinism and side effects

Test across multiple layers:

### 14.1. Unit-testing state transitions

With identical state and event, invoke transitions repeatedly and compare the entire decision:

- Next state.
- Business outputs.
- Emitted commands.
- Version/sequence.
- Errors or rejections.

Also test invalid events, boundary states, negative quantities, stale versions, and duplicates.

### 14.2. Testing ordering and concurrency

- Send two non-commutative events in both orders and confirm outcomes differ as contracted.
- Submit multiple same-key events concurrently to verify serialization.
- Submit events across different keys to verify parallel execution remains possible.
- Induce races where two workers read the same version and confirm one receives a conflict.
- Test sequence gaps and late events.

### 14.3. Testing side effects and recovery

- Timeout after the provider may have received the request.
- Crash after DB commit but before publishing.
- Crash after publishing but before marking outbox sent.
- Resend the same message/command ID.
- Replay event logs from a snapshot.
- Restart while a feedback loop has pending commands.

Expected outcome: side effects can retry without causing duplicate unintended impacts, and state restores cleanly at the exact sequence.

## 15. Process for designing pipelines with state and side effects

1. **Identify state owners:** which actor, partition, or service owns each state key?
2. **Define events:** schemas, event IDs, sequences, timestamps, and versions.
3. **Write pure transitions:** input state/event, output state/output/commands.
4. **Determine ordering:** which events require sequential execution, and which commute and can run in parallel?
5. **Select state write mechanism:** transactions, optimistic locks, actor ownership, or atomic operations.
6. **Decouple side effects:** outboxes, command handlers, or stateful workflows.
7. **Design retries:** timeouts, backoff, idempotency keys, deduplication, and dead-lettering.
8. **Define feedback:** correlation IDs, sequences, timeouts, late responses, and stopping conditions.
9. **Design replay:** event logs, snapshots, logic versions, and policies suppressing historical side effects.
10. **Observe:** state versions, command status, retry counts, duplicates, lag, and conflict rates.

A sound architectural decision states explicitly which order is guaranteed, which side effects can retry, and which results are reproducible.

## 16. Practice exercise: inventory reservation and notifications

A system receives two events for the same SKU:

~~~text
Initial state:
SKU-1 available = 5, version = 10

Event A:
Reserve(orderId="O-1", quantity=4)

Event B:
Reserve(orderId="O-2", quantity=3)
~~~

Both events arrive nearly simultaneously from two partitions. After accepting a reservation, the system must send an order notification.

Answer:

1. Why can processing both events concurrently via read-modify-write cause negative inventory or lost updates?
2. If A runs before B, what outcome is valid?
3. If B runs before A, what outcome is valid?
4. How do version/optimistic locking or actor-per-SKU protect state?
5. Why should notifications not be sent before the state transaction commits?
6. If the outbox relay publishes successfully then crashes before marking sent, how should consumers handle it?
7. When replaying the event log to rebuild inventory, how do you avoid re-sending notifications for historical reservations?

<details>
<summary>Suggested solution</summary>

Total demand is 7 against 5 in stock, so only one reservation can succeed. If A precedes B, O-1 succeeds leaving 1 in stock; O-2 is rejected. If B precedes A, O-2 succeeds leaving 2 in stock; O-1 is rejected. If business rules prioritize by timestamp or intake order, define explicit sequencing/ordering.

Use a single owner for SKU-1 or optimistic locking so only one transition writes the current version. Persist state and the outbox row in one transaction; since the relay may republish, consumers deduplicate via command/event ID. Replay rebuilds only state/decisions without re-running historical side effects. If side effects must be emitted for new events during replay, isolate them via separate mode and checkpoints.

</details>

### Self-check questions

1. **Do identical inputs always produce identical state?** Only when initial state, ordering, logic, and relevant environmental inputs are fixed.
2. **Are two same-key events always safe to run in parallel?** No; check whether transitions commute and state is protected.
3. **Why separate pure decisions from HTTP/email?** So retries and replays do not accidentally repeat side effects.
4. **What is an idempotency key for?** Identifying the same command/request when retried.
5. **What does outbox guarantee?** State and publish intent are written in the same transaction; relays can still resend, so consumers still need idempotency.
6. **Does `concatMap` guarantee ordering across multiple instances?** No; it serializes within that subscription.
7. **What conditions does event-sourcing replay require?** Ordered events, stable/versioned transitions, and side effects separated from state reconstruction.

## 17. Key glossary

| Term | Meaning |
| --- | --- |
| **Determinism** | Identical inputs, initial state, and ordering contracts produce identical results |
| **State transition** | Rule mapping current state and event to next state |
| **Pure function** | Function with no external mutations returning identical output for identical input |
| **Side effect** | Operation reading/writing or affecting the external environment |
| **Functional core** | Pure logic layer producing decisions |
| **Imperative shell** | Orchestration layer performing I/O and side effects |
| **Race condition** | Outcome depends on interleaving order of concurrent operations |
| **Lost update** | Update overwritten because multiple workers read stale state |
| **Idempotency** | Repeated calls cause no additional unintended effect |
| **Optimistic locking** | Detecting conflicts via versions when writing state |
| **Transactional outbox** | Recording state and publish intent in the same transaction |
| **Event sourcing** | Persisting events as source history to rebuild state |
| **Replay** | Re-processing stored events to reconstruct state or results |
| **Feedback loop** | Output returning as input to an earlier part of the pipeline |

## 18. Conclusion

Determinism can be preserved even when pipelines hold state and execute side effects, provided state transitions are explicitly modeled, non-commutative event ordering is controlled, and external actions carry identities and retry policies. Pure business functions enable reproducible decisions; transactions and optimistic locking protect state; idempotency and outboxes handle side effects reliably; event logs and snapshots support replay.

Concurrency remains valuable for independent events, yet partition by state key and serialize wherever business rules demand. In feedback loops, add sequences, correlation, timeouts, and stopping conditions. With these contracts in place, systems leverage parallelism while keeping outcomes explainable, testable, and recoverable.