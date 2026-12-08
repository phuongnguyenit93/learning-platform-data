# Emitting Elements on Demand with a Stateful Generator

When creating a reactive source, data is sometimes not already available in a collection to convert into a Flux. Instead, the source must compute the next value from its current state: counting iterations, generating a number sequence, reading records one by one from a cursor, or executing a small state machine. If you want the source to produce only one element each time downstream requests data, Reactor provides Flux.generate.

Flux.generate is a way to create a synchronous, stateful source that obeys Reactive Streams demand. The generator is called turn by turn; each invocation may emit at most one element or one terminal signal. This fits sequential algorithms where the next value depends on the previous state. In the REACTIVE_PROGRAMMING module, it connects source creation with the Publisher–Subscriber contract, backpressure, and pipeline lifecycle management.

## 1. What is Flux.generate used for?

Flux.generate creates a Flux using a generator function invoked sequentially to produce signals. Each time the function is called, it receives a SynchronousSink<T>. The function can emit one element with next, complete normally with complete, or terminate with an error using error.

Key characteristics:

- The generator is synchronous: the call producing an element finishes before the next generation turn occurs.
- Each invocation may emit at most one signal: one onNext, onComplete, or onError.
- The generator can maintain state across turns to decide the next element.
- Flux.generate obeys demand: it does not produce and emit infinite elements beyond the amount downstream has requested.
- When a state supplier is provided, each subscription receives its own initial state.

Simple example generating a number sequence:

    Flux<Integer> numbers = Flux.generate(
        () -> 1,
        (state, sink) -> {
            sink.next(state);
            return state + 1;
        }
    );

This source emits 1, 2, 3, ... on demand. It does not pre-generate the entire sequence; each time more elements are needed, the generator uses the current state, emits that value, and returns the next state.

## 2. Three Parts of a Stateful Generator

The overload with state and a cleanup function has the general form:

    Flux.generate(
        stateSupplier,
        generator,
        stateConsumer
    );

The three parts have distinct responsibilities:

| Component | General type | Responsibility |
|---|---|---|
| stateSupplier | Callable<S> | Creates initial state for each subscription |
| generator | BiFunction<S, SynchronousSink<T>, S> | Reads current state, emits one signal, and returns the next state |
| stateConsumer | Consumer<S> | Cleans up or handles state when the stream terminates or is cancelled |

The state supplier is invoked when a subscriber subscribes. Therefore, two subscribers to the same Flux start from two independent states. The generator receives the current state and the sink; it can emit one value or a terminal signal and return the new state. The state consumer is invoked when the sequence terminates or the subscription is cancelled, making it suitable for closing resources created alongside the state.

Without a state supplier, you can use the simpler overload when the generator does not need to maintain dedicated state. However, for algorithms that depend on prior results, a state supplier and state transitions make the source's lifecycle clearer.

## 3. SynchronousSink and the One-Signal-Per-Turn Rule

SynchronousSink<T> is the object Reactor passes to the generator to emit signals. Within a single generator invocation, at most one signal may be emitted:

- sink.next(value) emits one element.
- sink.complete() terminates normally.
- sink.error(error) terminates with an error.

Do not call next twice in the same generator turn. Nor call next and then complete in the same turn. If you need to emit multiple elements from a single callback or handle asynchronous callback sources, choose another appropriate source-creation API instead of forcing multiple signals into Flux.generate.

Null values cannot be emitted through Reactive Streams. If there is no value, represent that by terminating the stream, using a data type that represents absence, or choosing a suitable source model; do not call sink.next(null).

The generator is invoked sequentially. This makes state transitions easy to reason about: the state returned from the previous turn becomes the input state for the next turn. Do not store a shared mutable state in a variable shared across multiple subscriptions, because subscribers could interfere with each other.

## 4. Example: A Bounded Counter

The following example produces three countdown numbers. The state is the remaining count. When state is greater than 0, the generator emits the current number and returns state decremented by one. When state reaches 0, the generator sends onComplete.

    import reactor.core.publisher.Flux;

    Flux<Integer> countdown = Flux.generate(
        () -> 3,
        (remaining, sink) -> {
            if (remaining == 0) {
                sink.complete();
                return remaining;
            }

            sink.next(remaining);
            return remaining - 1;
        },
        remaining -> log.info("Generator stopped at {}", remaining)
    );

    countdown.subscribe(
        value -> log.info("Received {}", value),
        error -> log.error("Countdown failed", error),
        () -> log.info("Countdown completed")
    );

With a default subscriber requesting unbounded data, the stream emits 3, 2, 1 in order, and then the generator is called one more turn to emit onComplete. The state consumer receives the final state for logging or cleanup.

Illustrative output:

    Received 3
    Received 2
    Received 1
    Generator stopped at 0
    Countdown completed

Notably, the generator does not run through the entire sequence immediately when the Flux is declared. Source creation is lazy; work begins only when there is a subscription and demand.

## 5. Demand Controls the Number of Generation Turns

Flux.generate honors Reactive Streams backpressure. When a subscriber requests n elements, the generator can be invoked to produce up to n onNext elements for that demand. Once finite demand is fulfilled, the source stops emitting more elements to the subscriber until a new request arrives.

Example using StepVerifier to test an infinite generator in batches:

    import reactor.core.publisher.Flux;
    import reactor.test.StepVerifier;

    Flux<Integer> sequence = Flux.generate(
        () -> 1,
        (current, sink) -> {
            sink.next(current);
            return current + 1;
        }
    );

    StepVerifier.create(sequence, 0)
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .thenCancel()
        .verify();

The verifier starts with 0 demand, so no elements are requested yet. thenRequest(2) allows the first two elements, then thenRequest(3) allows three more elements. The infinite source is cancelled after the fifth element. The example shows that the generator creates elements only when there is demand, and cancellation stops further generation.

Demand limits the number of elements emitted downstream; it does not mean every operation inside the generator is free. If each turn performs heavy computation or blocking I/O, processing one element can still take a long time. Consider the nature of the generator and the scheduler executing it.

### 5.1. Finite sources and when completion is received

With a finite generator, the generator often needs an extra invocation to detect that the state is exhausted and call sink.complete(). The countdown example above emits 1 and returns state 0; the next turn sends onComplete.

Therefore, if downstream requests only the exact number of remaining elements and requests no more, the generator might not be called again yet to detect the termination condition. The subscriber may need to request again to observe the terminal signal, or cancel if it no longer cares about the source. This is why it is important to understand the difference between the number of requested elements and when the generator checks the termination state.

With a standard subscriber requesting unbounded demand, the termination-check turn happens right after the last element, and the subscriber receives onComplete. With a consumer managing demand manually, design and test the case where demand matches the exact count of final elements.

## 6. State Supplier Creates Per-Subscriber State

A Flux can be subscribed to multiple times. If state were created outside the generator and shared, subscribers could continue from the same mutated variable. A state supplier avoids this by creating a fresh initial state for each subscription.

Example:

    Flux<Integer> perSubscriberCounter = Flux.generate(
        () -> 1,
        (current, sink) -> {
            sink.next(current);
            return current + 1;
        }
    );

    perSubscriberCounter.take(3).subscribe(
        value -> log.info("Subscriber A: {}", value)
    );

    perSubscriberCounter.take(3).subscribe(
        value -> log.info("Subscriber B: {}", value)
    );

Each subscriber starts from 1 and receives 1, 2, 3. take(3) cancels the subscription after three elements; the second subscription creates its own state and does not continue from 4 where the first subscriber stopped.

For complex state, prefer an object owned solely by that subscription. Immutable state makes transitions easy to verify, while mutable state can reduce allocations for small state or complex structures, provided it is never shared improperly.

## 7. Using a Generator to Read Sequentially from a Cursor

An application may need to read data sequentially from a cursor or iterator. The generator state holds the current cursor; each generation turn fetches at most one record. When data is exhausted, the generator emits onComplete. The state consumer closes the cursor when the sequence terminates or is cancelled.

The example below assumes RowCursor is an application-defined abstraction with hasNext(), next(), and close():

    interface RowCursor {
        boolean hasNext();
        Row next();
        void close();
    }

    Flux<Row> rows = Flux.generate(
        () -> repository.openCursor(),
        (cursor, sink) -> {
            if (cursor.hasNext()) {
                sink.next(cursor.next());
            } else {
                sink.complete();
            }
            return cursor;
        },
        RowCursor::close
    );

The state supplier opens a separate cursor per subscriber. The generator reads at most one record per turn. The state consumer closes the cursor when the stream completes or is cancelled, tying resource management to the subscription lifecycle.

This is an example of a synchronous API. If openCursor(), hasNext(), or next() performs blocking I/O, do not run them on an event loop. You can shift subscription and the synchronous source onto boundedElastic:

    Flux<Row> rowsOnWorker =
        rows.subscribeOn(Schedulers.boundedElastic());

subscribeOn places source execution on a scheduler suited for blocking tasks. It does not turn a cursor into an asynchronous API, nor does it guarantee a JDBC library can stop immediately upon cancel. Understand your cursor's cancellation capabilities and ensure close() releases resources safely.

## 8. State Transitions: Mutable or Immutable?

A generator can use mutable or immutable state. Both are valid as long as the state belongs to a single subscription and the generator updates it in a clear sequence.

| State storage approach | Example | Advantages | Things to watch |
|---|---|---|---|
| Immutable | Returning a new counter or new record | Easy to track changes, less in-place mutation | Can allocate more objects |
| Mutable | Updating a field or array element | Reduces allocation for small state or complex structures | Do not share across subscribers; cleanup must use the right object |

Immutable state example:

    record RangeState(int current, int end) {}

    Flux<Integer> range = Flux.generate(
        () -> new RangeState(1, 4),
        (state, sink) -> {
            if (state.current() > state.end()) {
                sink.complete();
                return state;
            }

            sink.next(state.current());
            return new RangeState(state.current() + 1, state.end());
        }
    );

Each turn returns a new RangeState, so no fields are mutated in place. A mutable state example might use an object wrapping a cursor and updating its read position. When using mutable state, do not store that object in a static variable or share it across subscriptions.

## 9. Error Handling in a Generator

Errors can happen when computing the next value, reading a data source, or transitioning state. If the generator cannot continue, it can emit an error via sink.error(error). Reactor also turns exceptions thrown inside the state supplier or generator into publisher errors.

Example:

    Flux<Integer> parsedNumbers = Flux.generate(
        () -> 0,
        (state, sink) -> {
            try {
                int value = readNextValue(state);
                sink.next(value);
                return state + 1;
            } catch (EndOfInputException end) {
                sink.complete();
                return state;
            } catch (Exception error) {
                sink.error(error);
                return state;
            }
        }
    );

Here EndOfInputException indicates the source is exhausted, so the generator completes normally. Any other error terminates the stream with onError. Do not use a single generic exception to represent both end-of-data and system errors if the two situations require different handling.

If an error is recoverable, you can place an operator such as onErrorResume downstream to switch to a fallback source. However, once a generator emits onError it is terminated; you cannot keep using the same subscription as though the error had not occurred.

## 10. Limitations of Flux.generate

Flux.generate fits synchronous, sequential sources producing at most one element per turn. It should not be used for every kind of source.

- If an asynchronous callback can emit multiple independent events, consider Flux.create or an appropriate callback integration API.
- If you need to push data from a synchronous producer that may emit multiple elements within one subscription turn, choose a source-creation mechanism that allows multiple emissions.
- If read operations block, move them off the event loop with an appropriate scheduler or use an asynchronous driver.
- If the source must retain history or replay to late subscribers, choose a replay mechanism or an event store rather than relying solely on a generator.

Do not call sink.next multiple times in the same generator turn to simulate a push source. The one-signal-per-turn rule is part of this API's contract.

## 11. Testing Generators

StepVerifier helps verify values, terminal signals, and cancellation without running a full application.

Testing a finite sequence:

    StepVerifier.create(countdown)
        .expectNext(3, 2, 1)
        .verifyComplete();

Testing an infinite generator with finite demand:

    StepVerifier.create(sequence, 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(1)
        .expectNext(2)
        .thenCancel()
        .verify();

Testing state cleanup on cancellation:

    AtomicBoolean closed = new AtomicBoolean();

    Flux<Integer> resourceBacked = Flux.generate(
        () -> new CursorState(),
        (state, sink) -> {
            sink.next(state.nextValue());
            return state;
        },
        state -> {
            state.close();
            closed.set(true);
        }
    );

    StepVerifier.create(resourceBacked)
        .expectNextCount(2)
        .thenCancel()
        .verify();

    assert closed.get();

In real test code, use JUnit assertions or a testing library to verify closed. The example assumes CursorState has nextValue() and close(); the key point is that the state consumer runs when the subscription is cancelled.

## 12. Common Mistakes

**Emitting more than one signal in a turn.** SynchronousSink allows only one next or one terminal signal per generator invocation. Split work across generation turns.

**Sharing state across multiple subscribers.** Create state inside the state supplier so each subscription has an independent lifecycle.

**Holding resources without cleanup.** If state opens a cursor, file, or connection, supply a state consumer to close it on complete or cancel.

**Running blocking I/O on an event loop.** The generator runs synchronously; blocking operations inside the generator block whichever thread executes it. Move blocking sources to boundedElastic or use a non-blocking API.

**Confusing request count with generator turns.** Demand bounds how many onNext elements are emitted. A finite generator may need one additional turn to detect the termination state, so test the case where a subscriber requests only the exact count of final elements.

**Conflating errors and completion states.** Distinguish end-of-data from real errors; use complete for normal termination and error for failure cases.

## 13. Design Checklist for Stateful Generator Sources

Before using Flux.generate, determine:

1. What minimal state must be retained to compute the next element?
2. Does the state supplier create fresh state for each subscriber?
3. Does each generator turn emit at most one signal?
4. Are normal completion conditions and error conditions clearly distinguished?
5. If state holds a resource, does the state consumer close it on complete or cancel?
6. Does the generator perform blocking I/O or long-running computation?
7. Can finite demand delay the termination-check turn or cleanup?
8. Has StepVerifier verified values, backpressure, terminal signals, and cancellation?

Flux.generate is the right tool when a source can be described as a synchronous state machine: receive state, emit one element or a terminal signal, and return the next state. By combining per-subscription state, downstream demand, and lifecycle cleanup, you can build sequential, controlled, and easily testable data sources in Java reactive pipelines.
