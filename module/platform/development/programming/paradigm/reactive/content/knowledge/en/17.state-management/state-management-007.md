# Determinism When Outcomes Depend on Order or Timing

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` process data asynchronously through the `Publisher–Subscriber` contract. A pipeline can receive multiple events, call multiple services concurrently, shift data across schedulers, and update state from those results. When outcomes depend on the order or timing of arriving signals, the same input can yield different outputs across runs.

Determinism is the property of producing the same result and observable behavior when given the same inputs and relevant conditions. Achieving it requires clarifying which order is business-meaningful, which timestamp is used for decisions, and which subscription owns which state. Not every asynchronous pipeline must execute sequentially; the key is choosing deliberately where order must be preserved and where work can run in parallel.

## 1. Why can the same input yield different results?

In the **State** chapter, we examine how outcomes evolve with prior events and state. A pipeline can lose determinism when:

- Inner Publishers complete in a different order than the input order.
- Multiple tasks update the same mutable state concurrently.
- A decision depends on `Instant.now()`, wall-clock timeouts, or real timers.
- A hot source emits events depending on when a Subscriber subscribes.
- Retries or multiple subscriptions cause a side effect to execute again.
- A result is computed from emission order when that order is not specified by the business domain.

For example, suppose an account receives two events: credit 100 and debit 30. If only computing the final balance via addition/subtraction, the result may be identical. However, if the first event is "close account" and the second is "record payment", order determines whether the payment is accepted. Non-commutative state updates require an explicit order.

## 2. Distinguishing input order, completion order, and emission order

When composing asynchronous Publishers, distinguish three orders:

1. **Input order:** the order of elements emitted by the outer Publisher into the flattening operator.
2. **Completion order:** the order in which inner Publishers finish their work.
3. **Emission order:** the order of elements actually received downstream.

With `flatMap`, inner Publishers can run concurrently and results are typically emitted as soon as ready. Thus, emission order can differ from input order:

```java
Flux<Integer> unordered = Flux.just(1, 2, 3)
    .flatMap(id -> {
        Duration delay = switch (id) {
            case 1 -> Duration.ofMillis(300);
            case 2 -> Duration.ofMillis(100);
            default -> Duration.ofMillis(200);
        };
        return Mono.delay(delay).thenReturn(id);
    }, 3);
```

All three inner Publishers are subscribed concurrently. Element `2` completes first, followed by `3`, then `1`; downstream may receive `2, 3, 1`. This behavior is appropriate when results are independent and completion order is acceptable.

If business logic requires preserving input order, choose one of two options:

| Operator | How it works | Trade-off |
|---|---|---|
| `flatMapSequential` | Subscribes to multiple inner Publishers concurrently but emits results in outer order | Early-completing results must wait buffered behind earlier elements |
| `concatMap` | Subscribes to the next inner Publisher only after the current one terminates | Preserves order and avoids concurrent inners, but a slow inner stalls subsequent elements |

Example preserving order while still letting work execute concurrently:

```java
Flux<Integer> ordered = Flux.just(1, 2, 3)
    .flatMapSequential(id -> {
        Duration delay = id == 1
            ? Duration.ofMillis(300)
            : Duration.ofMillis(100);
        return Mono.delay(delay).thenReturn(id);
    }, 3);
```

`flatMapSequential` preserves output emission order, but it does not serialize side effects inside inner Publishers. If each inner Publisher writes data or updates external state, those operations can still run concurrently. When the side effects themselves must occur sequentially, use `concatMap` or a serialization mechanism at the storage layer.

## 3. Signal ordering is not business processing order

Reactive Streams requires signals of one subscription to be delivered sequentially; `onNext` calls do not overlap and a Publisher's emission order is preserved. That does not automatically guarantee completion order of asynchronous work launched per element.

For example:

```java
Flux<Event> events = eventSource()
    .publishOn(Schedulers.parallel())
    .map(this::normalize);
```

`publishOn` moves downstream processing onto a scheduler and uses a queue to transfer signals. By itself, it does not reorder `onNext` signals for a subscription. However, if `flatMap` is used afterward to invoke multiple inner Publishers, asynchronous results can complete out of order.

Therefore, when investigating unstable results, locate the operator that actually introduces concurrency. Do not blame every ordering discrepancy on the scheduler. The scheduler determines where work runs; the merging operator determines how results from multiple operations are combined.

## 4. Accumulated state requires explicit state-transition rules

State is commonly computed from the previous state and the current event:

\[
S_{n+1} = f(S_n, E_n)
\]

Where \(S_n\) is the current state, \(E_n\) is the next event, and \(f\) is the transition function. If `f` depends on event order, changing input order can change the final result.

Reactor provides `scan` and `scanWith` to represent per-element state accumulation:

```java
record AccountEvent(long sequence, long delta) {}
record AccountState(long balance, long version) {}

Flux<AccountState> history = accountEvents
    .scanWith(
        () -> new AccountState(0, 0),
        (state, event) -> new AccountState(
            state.balance() + event.delta(),
            state.version() + 1
        )
    );
```

`scanWith` creates a fresh initial state per subscription. Each event produces a new immutable state, so subscribers do not mutate a shared accumulator object. Downstream receives intermediate states in the signal order of `accountEvents`.

If `accountEvents` already had its emission order altered by an upstream `flatMap`, `scanWith` still computes accurately for the order it receives, yet the result may differ from the intended business order. Guarantee ordering before the accumulation step.

## 5. Sorting events by sequence number when order matters

If a source can emit events out of business order, each event should carry a reliable ordering key, such as a source-generated sequence number:

```java
Flux<AccountEvent> orderedEvents = finiteEvents
    .sort(Comparator.comparingLong(AccountEvent::sequence));

Flux<AccountState> states = orderedEvents
    .scanWith(
        () -> new AccountState(0, 0),
        (state, event) -> new AccountState(
            state.balance() + event.delta(),
            state.version() + 1
        )
    );
```

`sort` buffers all elements before emitting sorted results. Thus, it fits finite sources and consumes memory proportional to source size. Never use `sort` on an infinite stream, because there is never a point when the full source completes so sorted emission can begin.

For continuous streams, a per-partition ordering rule or a bounded waiting window is needed. For instance, the system can hold events in a small reorder window, wait for missing sequences within a time allowance, and then emit. Beyond a watermark or deadline, late events must follow an explicit policy: drop, record separately, issue compensating updates, or trigger a replay.

Sequence numbers are only meaningful if the source defines how numbers are assigned and their uniqueness scope. If multiple producers assign numbers independently, a partition key or per-aggregate version is needed to avoid comparing sequences from different domains.

## 6. Avoiding shared mutable state across multiple subscriptions

A cold Publisher can be subscribed to multiple times. If a mutable accumulator is created outside the pipeline and shared, subscriptions can mutate the same object:

```java
// Avoid: the same list is used by multiple subscriptions.
List<String> shared = new ArrayList<>();

Mono<List<String>> result = names
    .reduce(shared, (list, name) -> {
        list.add(name);
        return list;
    });
```

The issue is not just thread safety. The second subscription's result can contain data inserted by the first subscription; ordering and contents depend on subscription history.

If a mutable accumulator is needed, create a new one per subscription via `reduceWith` or `collect` with an appropriate supplier:

```java
Mono<List<String>> isolated = names.reduceWith(
    ArrayList::new,
    (list, name) -> {
        list.add(name);
        return list;
    }
);
```

If the goal is collecting all elements into a list, `collectList()` expresses intent more clearly. For step-by-step accumulated state, prefer `scanWith` with immutable state.

## 7. Atomics do not create business ordering

`AtomicLong`, `AtomicReference`, or concurrent structures help prevent certain race conditions when multiple threads update shared state. However, atomics only guarantee atomic execution of their own mechanism; they do not enforce desired business order.

For example, two concurrent tasks call `incrementAndGet()`. The counter loses no increments, yet which sequence number each task receives depends on which reaches the atomic update first. If task A must precede task B in version order, atomics alone are insufficient.

When update order matters, pick an explicit mechanism:

- Serialize updates with `concatMap` within a partition.
- Use an actor or single-writer per aggregate.
- Use versions and optimistic locking in the database to reject updates based on stale state.
- Use sequence numbers from the source and process events in that order.

If updates are independent and the merge operation is commutative and associative, they can run in parallel and then aggregate. For instance, counting events or summing independent amounts may fit. Still, check for overflow, arithmetic precision, and whether events can be processed more than once.

## 8. Time is also part of state

Results can vary when logic reads the system clock in multiple places. For example:

```java
Mono<AuditRecord> audit = Mono.fromSupplier(() ->
    new AuditRecord(requestId, Instant.now())
);
```

Each subscription can produce a different timestamp. If timestamps decide expiration, event classification, or duration calculations, outcomes can change between runs.

Distinguish between:

- **Event time:** when the event actually occurred at the source, typically carried in the event payload.
- **Processing time:** when the application processes the event.
- **Ingestion time:** when the system receives the event at a specific boundary.

Do not substitute `Instant.now()` for event time if the business needs to know when the event happened. An event may arrive late while still carrying an older event time. For windowing, time-based aggregation, or late-event detection, define clearly which time semantics apply.

## 9. Injecting Clock to control time

Instead of scattering direct calls to `Instant.now()`, pass a `Clock` into the business component:

```java
final class AuditService {
    private final Clock clock;

    AuditService(Clock clock) {
        this.clock = clock;
    }

    Mono<AuditRecord> record(String requestId) {
        return Mono.fromSupplier(() ->
            new AuditRecord(requestId, clock.instant())
        );
    }
}
```

In production, use `Clock.systemUTC()`. In tests, use `Clock.fixed(...)` so every time read returns the same instant:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);

AuditService service = new AuditService(fixedClock);
```

For logic requiring time to advance, use a controllable mock clock in tests. `StepVerifier.withVirtualTime` controls Reactor's time scheduler for operators like `delay`, `interval`, and `timeout`; it does not automatically replace `Instant.now()` or system clock calls made directly by the application. Therefore, control both the scheduler and `Clock` when testing time-dependent behavior.

## 10. Hot sources, subscriptions, and when data reception starts

With cold sources, each subscription normally starts its own source execution. With hot sources, events can emit independently of subscribers. A late-subscribing consumer can miss earlier events unless the source supports replay or buffering.

For example, a shared event stream can emit data before a consumer subscribes. If the consumer's initial state assumes it received every event from the beginning, its state becomes non-deterministic.

Common solutions:

- Initialize the consumer from a versioned snapshot and consume only events after that version.
- Use a replaying source or durable log when history replay is needed.
- Define the exact semantics of `share`, `replay`, or `cache` and when the source connects.
- Bridge snapshot and event stream via sequence numbers so no events are missed or double-applied at the handoff boundary.

Never assume `share()` retains emitted items. Sharing a subscription and replaying history are two different requirements.

## 11. Retry and repeat can alter state

Retry resubscribes to the source on error. If the source is cold and already emitted some elements before failing, those elements can reappear after retry. If downstream already updated state or wrote data from the pre-error prefix, replaying can cause duplicate side effects.

```java
Flux<Event> applied = eventSource()
    .concatMap(event -> stateRepository.apply(event))
    .retry(1);
```

If several `apply` calls succeeded before the source errored, retry may apply those events a second time. For deterministic results, update operations must be idempotent, deduplicate by event ID/sequence, or use transactions/checkpoints at appropriate boundaries.

`repeat` resubscribes after the source completes normally. When used for polling, determine which state persists across cycles and which state is created fresh per subscription. Avoid placing a shared mutable accumulator outside the repeating source's factory.

## 12. Testing determinism with virtual time

Do not use `Thread.sleep` to test completion order. Use `StepVerifier.withVirtualTime` to simulate time and verify operator behavior.

Testing `flatMap` emitting in completion order:

```java
StepVerifier.withVirtualTime(() ->
        Flux.just(1, 2, 3)
            .flatMap(id -> {
                Duration delay = switch (id) {
                    case 1 -> Duration.ofMillis(300);
                    case 2 -> Duration.ofMillis(100);
                    default -> Duration.ofMillis(200);
                };
                return Mono.delay(delay).thenReturn(id);
            }, 3)
    )
    .thenAwait(Duration.ofMillis(300))
    .expectNext(2, 3, 1)
    .verifyComplete();
```

Testing `flatMapSequential` preserving input order:

```java
StepVerifier.withVirtualTime(() ->
        Flux.just(1, 2, 3)
            .flatMapSequential(id -> {
                Duration delay = switch (id) {
                    case 1 -> Duration.ofMillis(300);
                    case 2 -> Duration.ofMillis(100);
                    default -> Duration.ofMillis(200);
                };
                return Mono.delay(delay).thenReturn(id);
            }, 3)
    )
    .thenAwait(Duration.ofMillis(300))
    .expectNext(1, 2, 3)
    .verifyComplete();
```

These tests make the pipeline's chosen semantics explicit. When changing concurrency or flattening operators, keep ordering assertions to catch unintended behavioral changes.

## 13. Testing state and time independently of the environment

A state test suite should check:

1. The same sequence of events with identical sequence numbers always produces the same state history.
2. Multiple subscriptions do not unintentionally share mutable accumulators.
3. Out-of-order events are sorted, held, or handled according to the defined policy.
4. Duplicate updates caused by retries do not mutate state twice when business logic requires idempotency.
5. Timestamps are taken from event time or processing time as required.
6. A fixed or mock clock keeps tests independent of execution wall-clock time.
7. Virtual time controls delay/timeout operators and tests explicitly cover cancellation.

For instance, with `Clock.fixed`, you can assert an exact timestamp instead of checking whether it falls inside an approximate range:

```java
StepVerifier.create(service.record("req-42"))
    .expectNext(new AuditRecord(
        "req-42",
        Instant.parse("2026-01-15T10:00:00Z")
    ))
    .verifyComplete();
```

Using `Clock.systemUTC()` in tests makes results depend on when the test actually runs. Injecting `Clock` keeps tests focused on business logic.

## 14. Choosing a strategy by business requirement

| Requirement | Appropriate strategy | What to control |
|---|---|---|
| Independent results, order unimportant | `flatMap` with bounded concurrency | Load limits and per-inner error handling |
| Must emit in order while running in parallel | `flatMapSequential` | Buffering and head-of-line blocking |
| Side effects must execute sequentially | `concatMap` or single-writer | Slow-element latency and cancellation |
| Compute state from event sequence | `scanWith` with immutable state | Event ordering and sequence numbers |
| Events can arrive late or out of order | Event time, watermarks, or reorder window | Wait bounds and late-event policy |
| Output depends on current time | Inject `Clock` | Distinguish event time and processing time |
| Source may replay on retry | Idempotency and deduplication | Event ID, version, and checkpoints |

You do not need to serialize an entire pipeline to achieve determinism. Confine serialization to the aggregate or partition where order matters; independent tasks can still execute in parallel. This preserves state correctness while still leveraging asynchronous processing.

## 15. Checklist for diagnosing unstable results

When the same input produces different outputs, check in order:

1. Does the source emit the exact same set of events and sequence numbers?
2. Does `flatMap` or another operator allow results to complete out of order?
3. Should the preserved order be input order, event-time order, or completion order?
4. Is mutable state shared across multiple subscriptions or threads?
5. Are side effects running concurrently even though downstream emits results in order?
6. Does the logic read the system clock or depend on real timeouts?
7. Do `retry`/`repeat` replay events or re-execute side effects?
8. Can a hot source emit before a subscriber registers or drop history?
9. Do tests use virtual time, mock clocks, and fixed input data?

Determinism comes from specifying order, time, and state ownership explicitly. Use `flatMap` when order does not matter, `flatMapSequential` when only output emission order must hold, `concatMap` when side effects must be sequential, and per-subscription immutable state to prevent unintended sharing. Combining sequence numbers, event time, controllable clocks, and virtual-time testing enables reactive pipelines to produce predictable and reproducible results.
