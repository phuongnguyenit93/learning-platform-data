# Dynamic Dependencies, Source Switching, and Feedback Loops

In a reactive system, new data can change which source a pipeline needs to observe. A user switches from one account to another, a search filter changes with every keystroke, or the current state determines the next processing step. In such cases, the pipeline must switch to a new Publisher and stop observing the old source. Conversely, some systems need to generate new events from newly computed state to continue processing. This is a form of feedback loop.

This lesson belongs to the **Functional Reactive** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is modeling data-driven dependencies, switching sources with `switchMap`, and building bounded feedback loops with explicit stopping conditions and resource control.

After this lesson, you will be able to:

- Represent a dynamic dependency using a selection stream and inner Publishers.
- Choose among `switchMap`, `flatMap`, or `concatMap` based on the policy for handling old sources.
- Distinguish source switching from fallback on empty or error sources.
- Explain cancellation when a new Publisher replaces an active Publisher.
- Design a feedback loop from events, state, and effects without creating unintended infinite loops.
- Use `scan`, `Sinks.Many`, and schedulers to build an illustrative feedback loop.
- Test source switching, discarding stale results, stopping conditions, and cancellation.

## 1. What Is a Dynamic Dependency?

A static pipeline can be described by a fixed chain of operators: read a source, transform, filter, and emit results. However, many applications have a control value that changes at runtime. That value determines which Publisher is currently the data source to observe.

Examples:

- A user enters a new keyword; search results must switch to the request for the latest keyword.
- A user selects an account; the dashboard must stop listening to the old account and listen to the new one.
- A device changes operating mode; the pipeline must switch to the telemetry source for the current mode.
- A state stream selects an endpoint; subsequent requests must go through the currently selected endpoint.

In some FRP libraries, the system can track a dependency graph and automatically update affected nodes. Reactor is a Reactive Streams library, so we express that change explicitly using a Publisher emitting selections and an operator switching to the corresponding inner Publisher. This is dynamic dependency modeling at the pipeline level.

```text
selection stream: A -------- B -------- C -------->
                  |          |          |
                  v          v          v
inner Publisher: source-A   source-B   source-C
                  |          |          |
                  +----X     +----X     +---------->
                      cancel     cancel     current source
```

When a new selection appears, the pipeline can cancel the subscription to the old inner source and switch to the new inner source. `switchMap` is the operator commonly used for this policy.

## 2. `switchMap`: Keep Only the Latest Inner Publisher

`switchMap` takes each element from the control source, creates an inner Publisher, and forwards signals from the latest active inner Publisher. When the next control element arrives, the subscription to the previous inner Publisher is canceled and the pipeline switches to the new inner Publisher.

Keyword search example:

```java
Flux<String> queries = queryInput
    .map(String::trim)
    .filter(query -> !query.isEmpty())
    .distinctUntilChanged();

Flux<SearchResult> results = queries
    .switchMap(query -> searchClient.search(query));
```

Suppose the user types `rea`, then `reac`, then `react`. The pipeline starts a request for `rea`. When `reac` arrives, the `rea` request is canceled and the `reac` request is subscribed. When `react` arrives, the `reac` request is canceled and the `react` request becomes the current source.

This is the right choice when old results lose value once a new selection appears—such as live search, viewing details of the currently selected item, or monitoring the current device.

### Cancellation does not guarantee external side effects are reversed

`switchMap` cancels the subscription to the old inner Publisher. If the inner Publisher honors cancellation, it can stop reading data or abort a pending request. However, cancellation cannot guarantee that a side effect already accepted by an external system will be undone.

For example, an HTTP write request may already have reached the server before the subscription is canceled. `switchMap` does not turn that write operation into a rollback. Therefore:

- Use `switchMap` for reads or computations whose stale results can be discarded.
- For writes, payments, or irreversible operations, consider `concatMap`, idempotency keys, or a separate confirmation protocol.
- If the inner Publisher does not support cancellation well, also check sequence/version numbers to discard stale results if they complete late.

## 3. Choosing Between `switchMap`, `flatMap`, and `concatMap`

All three operators map elements to inner Publishers, but their policies for active inner Publishers differ.

| Operator | When control source emits a new selection | Result order | Suitable use cases |
|---|---|---|---|
| `switchMap` | Cancels old inner Publisher, switches to the latest inner Publisher | Emits only from the current inner; old results are dropped after switching | Search, current selection, replaceable read data. |
| `flatMap` | Keeps active inners and subscribes to the new inner | May interleave depending on completion times | Every request matters and can run concurrently. |
| `concatMap` | Queues new selections, waits for the previous inner to complete | Preserves source order | Writes or tasks requiring sequential execution. |

Example with the same control source:

```java
// Only results of the latest selection are observed.
Flux<Result> latest = selections
    .switchMap(this::loadResult);

// All selections are processed; inners may run concurrently.
Flux<Result> concurrent = selections
    .flatMap(this::loadResult, 8);

// All selections are processed sequentially in arrival order.
Flux<Result> sequential = selections
    .concatMap(this::loadResult);
```

Do not choose `switchMap` merely to make a pipeline "faster." It changes semantics by stopping observation of older inners' results. If every selection is a business command that must execute, switching to the latest source can drop work.

### Reducing source switches

A control source can emit identical values repeatedly or emit too rapidly. Inner Publisher creations can be reduced with operators placed before `switchMap`:

```java
Flux<SearchResult> results = queryInput
    .map(String::trim)
    .filter(query -> query.length() >= 2)
    .distinctUntilChanged()
    .debounce(Duration.ofMillis(250))
    .switchMap(searchClient::search);
```

`distinctUntilChanged` skips consecutive duplicate selections. `debounce` emits a value only after no new value arrives within the specified duration, suitable for search boxes to avoid firing a request on every keystroke. `debounce` changes when selections are emitted; do not use it if every control event must be processed.

## 4. Switching a Stream of Inner Publishers with `switchOnNext`

Sometimes the control source already emits Publishers rather than keys for a mapper to construct Publishers. `Flux.switchOnNext` can be used to switch to the latest inner Publisher:

```java
Flux<Publisher<Reading>> selectedSources = deviceSelections
    .map(device -> telemetryClient.readings(device.id()));

Flux<Reading> activeReadings = Flux.switchOnNext(selectedSources);
```

When `selectedSources` emits a new Publisher, `switchOnNext` switches to that Publisher and cancels the previous inner subscription. This pattern is useful when an upstream step is already responsible for selecting and creating inner sources.

If you only have a selection value and need to map it to a Publisher, `switchMap` is usually easier to read. `switchOnNext` fits when the control stream itself already contains inner Publishers.

## 5. Source Switching vs. Fallback

Switching sources upon a new selection and falling back when a source fails are two different policies.

| Situation | Operator | Trigger condition |
|---|---|---|
| New control selection appears | `switchMap` | A new element arrives from the control source. |
| Current source completes empty | `switchIfEmpty` | Source completes without emitting an element. |
| Current source signals an error | `onErrorResume` | Receives an `onError` signal. |
| Current source emits no signal | `timeout` | No signal within the deadline. |

For example, each selected account can fall back to cache if the primary source is empty, yet when another account is selected, the entire old branch must still be replaced:

```java
Flux<AccountView> views = selectedAccountIds
    .distinctUntilChanged()
    .switchMap(accountId ->
        accountClient.load(accountId)
            .switchIfEmpty(accountCache.load(accountId))
            .onErrorResume(TemporaryAccountServiceException.class,
                error -> accountCache.load(accountId))
    );
```

Inside each inner Publisher:

- `switchIfEmpty` handles the case where the primary source completes with no data.
- `onErrorResume` handles the specified transient error.
- Outer `switchMap` replaces the entire old account branch when a new ID appears.

If the cache source also errors, that error propagates downstream unless another recovery policy exists. Do not turn every error into empty, as doing so can hide operational incidents.

## 6. Inner Publisher Errors and Recovery Scope

An inner Publisher error can cause the entire `switchMap` chain to terminate with an error. If you only want to skip or recover from an error for the current selection and continue receiving new selections, place error handling inside the mapper:

```java
Flux<SearchResult> results = queries
    .switchMap(query -> searchClient.search(query)
        .onErrorResume(SearchUnavailableException.class, error -> {
            log.warn("Search temporarily unavailable for query={}", query, error);
            return Flux.empty();
        })
    );
```

Expected errors are handled inside the inner Publisher; the outer `queries` source continues receiving new selections. If `onErrorResume` is placed outside `switchMap`, an inner error can terminate the entire chain before the outer fallback runs. In that case, the original control source may already be canceled and no new selections will be processed.

Define the error recovery scope:

- Failure of a single data load: handle inside the mapper if subsequent selections remain meaningful.
- Failure of the control source itself: handle outside `switchMap`.
- Severe or programming errors: usually propagate rather than silently turning into empty.

## 7. What Is a Feedback Loop?

A feedback loop forms when state is computed from events, and an effect based on that state emits a new event back to the input. This pattern appears in controllers, load-regulation systems, multi-step workflows, or applications that generate follow-up commands after updating state.

```text
       Command / Event
              |
              v
        State reducer
              |
              v
          New State
              |
              v
       Effect / Decision
              |
              +--------> New Command
                            |
                            +------> input
```

In a functional model, the reducer should be a pure transformation: taking old state and a new event, returning new state. Side effects are separated from the reducer. Effects can emit new commands, but they need clear stopping conditions, rate limits, and error policies.

A feedback loop without a stopping condition can create an infinite event stream. If every state emits another command that keeps changing state, the pipeline can consume CPU, grow queues, and hold resources indefinitely.

## 8. Building State from Events with `scan`

`scan` is a natural way to represent state updated event by event:

```java
record CounterState(int value) {
    static CounterState initial() {
        return new CounterState(0);
    }
}

sealed interface CounterCommand permits Increment, Decrement {}
record Increment(int amount) implements CounterCommand {}
record Decrement(int amount) implements CounterCommand {}

CounterState reduce(CounterState state, CounterCommand command) {
    return switch (command) {
        case Increment increment ->
            new CounterState(state.value() + increment.amount());
        case Decrement decrement ->
            new CounterState(state.value() - decrement.amount());
    };
}

Flux<CounterState> states = commands
    .scan(CounterState.initial(), this::reduce)
    .distinctUntilChanged();
```

The reducer does not write to a database, make HTTP calls, or emit new commands. It only computes the next state. This separation allows testing the reducer with pure unit tests and controlling side effects at a separate boundary.

On Java versions that do not yet support sealed interfaces or pattern matching for switch, regular interfaces/classes and `instanceof` can be used. The architectural idea does not depend on specific Java syntax.

## 9. Controlled Feedback Loops with Sinks

Reactor `Sinks.Many` allows an application to push events into a stream. A sink can serve as an ingress for commands, after which state is computed with `scan`. The following example creates a counter that increments itself up to a threshold to illustrate feedback with a stopping condition:

```java
Sinks.Many<Integer> commands = Sinks.many()
    .unicast()
    .onBackpressureBuffer(new ArrayBlockingQueue<>(128))
    .asSerialized();

Flux<Integer> states = commands.asFlux()
    .scan(0, Integer::sum)
    .replay(1)
    .autoConnect(1);

Disposable feedback = states
    .filter(total -> total < 5)
    .publishOn(Schedulers.single())
    .subscribe(total -> {
        Sinks.EmitResult result = commands.tryEmitNext(1);
        if (result != Sinks.EmitResult.OK) {
            log.warn("Unable to emit feedback command: {}", result);
        }
    });
```

When `feedback` subscribes, `autoConnect(1)` connects the state stream to the sink. `scan` emits the seed `0`; the effect emits command `1`. State becomes `1`, `2`, `3`, `4`, `5` in turn. When state reaches `5`, the filter stops forwarding to the effect, so the feedback loop halts.

The details in the example are deliberate:

- `unicast()` allows a single direct subscriber to read ingress; `replay(1).autoConnect(1)` shares computed state and retains the latest state for downstream subscribers.
- `ArrayBlockingQueue<>(128)` bounds pending commands; when the queue is full, `tryEmitNext` can return `FAIL_OVERFLOW`.
- `asSerialized()` protects the sink against concurrent or re-entrant emission calls according to the sink's serialized contract.
- `publishOn(Schedulers.single())` decouples the effect from the sink's synchronous emission path, avoiding nested feedback emission directly on the same state-processing call stack.
- The `tryEmitNext` result is always checked; emission failures must not be ignored because a command may have been rejected.

This example illustrates a small feedback loop. Real-world applications must manage the `Disposable`, complete the sink when the lifecycle ends, decide how to handle overflow, and ensure effects cannot emit commands infinitely. If multiple sources emit commands, use a serialized sink or a single ingress with clear ownership.

### Avoiding unbounded loops

If the `total < 5` condition is removed, every state emits another command, causing state to grow forever. The system may never become idle and may accumulate a queue if emission speed exceeds processing speed.

A production feedback loop needs at least:

- A termination condition or convergence criterion.
- An iteration cap or deadline when convergence cannot be proven.
- A bounded queue and overflow policy.
- Rate control for feedback emission.
- Idempotency or deduplication if commands may be re-emitted.
- Observability for iteration count, queue length, effect errors, and convergence time.

## 10. Do Not Mix Reducers with Side Effects

An approach that is difficult to control is calling services or emitting commands directly inside the `scan` accumulator:

```java
// Avoid: accumulator has side effects and may re-execute.
Flux<State> states = commands.scan(initialState, (state, command) -> {
    State next = reduce(state, command);
    commandSink.tryEmitNext(createFollowUp(next));
    return next;
});
```

The accumulator may execute again upon a new subscription or when the pipeline retries. Side effects inside the reducer make state computation impure and unpredictable. It can also cause nested signal emissions, races, or ignored emission failures.

Split it into two parts:

1. A pure reducer computing new state from old state and an event.
2. An effect observing the new state, deciding whether action is needed, and emitting commands through a controlled ingress.

When an effect must run only once per state, clearly define subscription and sharing semantics. A cold pipeline subscribed to twice can run effects twice. Use `share`, `publish`, `replay`, or a single owning service depending on the desired lifecycle; sharing operators have different connect/disconnect behaviors and should be tested.

## 11. When Feedback Is Only Stream Expansion, Consider `expand`

Not every iterative process needs a sink and a feedback loop. If each value produces subsequent values according to a finite recursive rule, Reactor provides `expand` and `expandDeep`.

Example of level-by-level tree traversal:

```java
Flux<Node> breadthFirst = Mono.just(root)
    .expand(Node::children);
```

`expand` expands breadth-first: emitting the current node and then expanding child nodes in turn. `expandDeep` traverses depth-first. These operators suit graph traversal or generating structured recursive sequences; they do not replace a feedback loop continuously interacting with external event sources.

If a graph has cycles, a mechanism to detect visited nodes or limit expansion depth is required. Otherwise, expansion may never terminate.

## 12. Testing Source Switching and Feedback Loops

### Testing that `switchMap` keeps only the latest source

`TestPublisher` lets tests control when each source emits data:

```java
TestPublisher<TestPublisher<String>> selections = TestPublisher.create();
TestPublisher<String> first = TestPublisher.create();
TestPublisher<String> second = TestPublisher.create();

Flux<String> selected = selections.flux()
    .switchMap(TestPublisher::flux);

StepVerifier.create(selected)
    .then(() -> selections.next(first))
    .then(() -> first.next("old"))
    .expectNext("old")
    .then(() -> selections.next(second))
    .then(first::assertCancelled)
    .then(() -> second.next("new"))
    .expectNext("new")
    .then(() -> second.complete())
    .then(() -> selections.complete())
    .verifyComplete();
```

The example controls the selection stream separately so the first inner has time to emit `old` before the second inner is selected. When the new selection arrives, `switchMap` cancels the first inner; `assertCancelled()` verifies that cancellation was sent. Then the second inner emits `new` and completes. This control avoids `Flux.just(first, second)` emitting both selections immediately upon subscription, which would cancel the first inner before the test could emit data.

### Testing the reducer stopping condition

```java
StepVerifier.create(
        Flux.just(1, 1, 1)
            .scan(0, Integer::sum)
            .takeWhile(total -> total <= 3)
    )
    .expectNext(0, 1, 2, 3)
    .verifyComplete();
```

The test verifies that state accumulates in order and the stream is bounded by the condition. `takeWhile` stops here when the condition no longer holds; when used with an infinite source, this is one way to place a state-based emission bound.

### Testing that effects do not emit past the threshold

For sink-based feedback loops, test the reducer in isolation first, then integration-test with the sink using a small queue and a deterministic stopping condition. Verify:

- Initial state is correct.
- Each valid command produces exactly one new state.
- The effect emits commands only when the condition allows.
- Once the threshold is reached, no new commands are emitted.
- Queue overflow or failed `EmitResult` is observed.
- Cancellation/dispose stops the effect and releases subscriptions.

Do not use `Thread.sleep` to wait for a feedback loop in tests. Prefer `StepVerifier`, virtual schedulers when appropriate, or latches/barriers with timeouts for explicit synchronization.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `flatMap` when only the latest source is needed | Old inners keep running and may emit stale results. | Use `switchMap` when a new selection replaces the old one. |
| Using `switchMap` for all write commands | Old commands may be canceled even though side effects already started. | Use `concatMap`, idempotency, or an appropriate write protocol. |
| Confusing `switchMap` with `switchIfEmpty` | Empty fallback does not react to new control selections. | Use `switchMap` for source switching, `switchIfEmpty` for empty completion. |
| Placing `onErrorResume` in the wrong scope | One failing inner can terminate the entire control source. | Recover inside the mapper if only the current inner's error should be handled. |
| Emitting feedback directly inside the accumulator | Reducer has side effects, is prone to re-entrancy, and is hard to test. | Separate pure reducer from effects. |
| Creating feedback with no stopping condition | Stream runs forever, consuming CPU and resources. | Define a stopping condition, iteration cap, or deadline. |
| Ignoring `tryEmitNext` results | Commands can be lost on sink overflow, termination, or missing subscribers. | Inspect `EmitResult` and handle each failure status. |
| Using unbounded queues | Increasing load can cause uncontrolled memory growth. | Use bounded queues with an overflow policy. |
| Assuming cancellation undoes side effects | External effects may already have been executed. | Use idempotency, compensation, or transactions if needed. |

## 14. Dynamic Dependency and Feedback Design Checklist

Before putting a pipeline into production, verify:

- Which value controls inner Publisher selection?
- When a new selection appears, should the old inner be canceled, continue running, or finish first?
- Can stale results be discarded; do inner sources honor cancellation?
- Should an inner error stop the control source or affect only the current selection?
- Do empty, error, and timeout cases have dedicated policies?
- Is the reducer pure, performing no I/O and emitting no commands?
- Does feedback have a stopping condition, queue bounds, and an overflow policy?
- Are effects idempotent or protected against duplicate emissions?
- Do shared subscriptions have a clear connect/disconnect lifecycle?
- Do tests cover source switching, late stale results, errors, cancellation, and stopping conditions?

Dynamic dependencies allow a pipeline to react to new selections by switching to the appropriate data source. `switchMap` fits when a new source replaces the old one; `flatMap` and `concatMap` fit policies that retain or serialize work. Feedback loops extend that model by feeding new commands back to the input, but they require pure reducers, separated effects, stopping conditions, and resource bounds so the system stays under control.
