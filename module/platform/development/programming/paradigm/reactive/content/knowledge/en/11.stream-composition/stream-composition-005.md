# switchMap: Switching to a New Source and Cancelling the Previous One

In a reactive pipeline, each element of the input stream can initiate an asynchronous inner stream. When a new input element arrives, sometimes the results of the old inner stream are no longer relevant. `switchMap` solves this case by switching to the latest inner Publisher and sending a cancellation signal to the previous inner Publisher. Elements arriving from the old inner stream after switching are no longer forwarded as current results.

This lesson belongs to the **Stream Composition** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. In Project Reactor, `switchMap` is especially useful when new input makes the running work obsolete, such as search suggestions as a user types.

## How switchMap switches between inner Publishers

`switchMap` takes a function that transforms each upstream element into a Publisher. Upon receiving the first element, the operator invokes the transform function and subscribes to the corresponding inner Publisher. When upstream emits the next element, `switchMap` cancels the subscription of the current inner Publisher and subscribes to the new inner Publisher.

For example, a search query stream might emit the keywords `ja`, `jav`, `java` sequentially. Each keyword creates an asynchronous search request:

~~~mermaid
sequenceDiagram
    participant Q as Query stream
    participant S as switchMap
    participant A as Search "ja"
    participant B as Search "jav"
    participant C as Search "java"
    Q->>S: "ja"
    S->>A: subscribe
    Q->>S: "jav"
    S--xA: cancel
    S->>B: subscribe
    Q->>S: "java"
    S--xB: cancel
    S->>C: subscribe
    C-->>S: Results for "java"
    S-->>Q: Forward latest results
~~~

After switching to the search for `jav`, the results of the `ja` request are no longer selected. When `java` appears, the `jav` request is also cancelled. The downstream Subscriber receives results only from the active inner Publisher, in the signal order processed by the operator.

Simple Reactor example:

~~~java
Flux<SearchResult> results = queries
    .switchMap(query -> searchService.search(query));
~~~

If `searchService.search` returns `Mono<SearchResult>`, `switchMap` still works; each inner Publisher emits at most one result. If it returns `Flux<SearchResult>`, the operator forwards results of the currently active inner stream until a new query arrives or the inner stream finishes.

## Typical scenario: typeahead search suggestions

In a search UI, users can type many characters rapidly. Every query change produces a new event, yet the application typically only needs results for the latest query. If `flatMap` were used, multiple requests could run concurrently and a slow response from an older query could arrive after a newer response.

`switchMap` combined with `debounce` and `distinctUntilChanged` forms a suitable pipeline:

~~~java
Flux<SearchResult> suggestions = queryChanges
    .map(String::trim)
    .filter(query -> !query.isEmpty())
    .debounce(Duration.ofMillis(250))
    .distinctUntilChanged()
    .switchMap(query -> searchService.search(query));
~~~

The operators before `switchMap` reduce the number of times work is launched:

- `map(String::trim)` normalizes leading and trailing whitespace.
- `filter` discards empty queries.
- `debounce` emits a query only after a quiet period, avoiding service calls for consecutive keystrokes.
- `distinctUntilChanged` discards queries identical to the immediately preceding one.
- `switchMap` switches to the latest search request and cancels the old request.

`debounce` and `switchMap` solve two different problems. `debounce` decides when a query is stable enough to be emitted. `switchMap` decides which inner Publisher remains observed when a new query arrives. Using `switchMap` does not create a waiting delay on its own; if every input change must launch work immediately, `debounce` can be omitted.

A service method used in a pipeline should return a lazy Publisher, meaning the actual I/O call starts only when the Publisher is subscribed. If the method performs blocking I/O immediately upon being called, placing it inside the `switchMap` lambda does not automatically move that operation to an appropriate thread. Wrap blocking adapters with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` at the integration boundary.

## How does switchMap differ from flatMap and concatMap?

All three operators transform upstream elements into inner Publishers, yet their stream composition policies differ:

| Operator | When a new upstream element arrives | Downstream results |
|---|---|---|
| `flatMap` | Can subscribe to multiple inner Publishers concurrently | Receives results from inner Publishers as they emit; order across inner streams is not preserved |
| `concatMap` | Waits for the current inner Publisher to complete before subscribing to the next inner Publisher | Preserves order by upstream element |
| `switchMap` | Cancels the current inner Publisher and switches to the new inner Publisher | Continues receiving results only from the latest inner Publisher |

Choose the operator based on the semantics of the work:

- Use `flatMap` when multiple independent requests must be processed concurrently and out-of-order results are acceptable.
- Use `concatMap` when all work must execute in order and earlier elements must not be skipped.
- Use `switchMap` when new input renders the result of earlier work obsolete.

For example, typeahead search usually fits `switchMap`, whereas sequential transaction recording typically requires `concatMap` or a suitable durable processing mechanism. Do not replace `concatMap` with `switchMap` merely to reduce latency if every command must be executed.

## What does cancelling a subscription mean?

When `switchMap` switches to a new inner Publisher, it sends a `cancel` signal via the old inner Publisher's subscription. This is part of the Reactive Streams contract: a Subscriber can cancel consumption to signal that it is no longer interested in subsequent signals.

Cancelling a subscription can help save resources:

- A reactive HTTP client may cancel pending requests or close connections depending on the implementation's capabilities.
- A timer-based Publisher can stop its emission schedule.
- A data-reading pipeline can close resources upon observing cancellation.
- A cooperatively designed task can check cancellation status and halt computation.

However, `cancel` is a request signal to stop, not a guarantee that all underlying work stops instantaneously. A blocking API or external library may not support cancellation. If a side effect has already been sent to another system, cancellation does not automatically undo that side effect either.

For instance, if a payment request has already been sent to a bank, cancelling the Publisher from the Subscriber does not mean the transaction has been rolled back. Similarly, `switchMap` is not a database transaction cancellation mechanism nor a guarantee that an older command has not been executed.

Therefore, only use `switchMap` for work whose old results can be discarded and whose operations can tolerate being cancelled or unexpectedly continuing to run. For critical side effects, design dedicated idempotency keys, confirmation mechanisms, transaction states, and reconciliation capabilities.

## Handling errors inside an inner Publisher

An inner Publisher can terminate with `onError`. Where the error-handling operator is placed determines whether the input stream continues processing subsequent elements.

If errors are handled inside the `switchMap` lambda, an error from one request can be turned into a replacement result or an empty stream while the outer query stream continues:

~~~java
Flux<SearchResult> suggestions = queryChanges
    .filter(query -> !query.isBlank())
    .switchMap(query ->
        searchService.search(query)
            .onErrorResume(SearchUnavailableException.class, error -> {
                metrics.recordSearchFailure(query);
                return Flux.empty();
            })
    );
~~~

Here, a `SearchUnavailableException` from one search is handled inside the inner Publisher. `switchMap` can continue receiving subsequent queries from `queryChanges`.

If `onErrorResume` is placed after `switchMap`, the error has escaped the inner Publisher and becomes an error of the composed pipeline:

~~~java
Flux<SearchResult> suggestions = queryChanges
    .switchMap(query -> searchService.search(query))
    .onErrorResume(error -> fallbackSearchResults());
~~~

In this case, the error can terminate the original query stream and switch the entire pipeline to a fallback Publisher. Whether this is appropriate depends on requirements: should one failed search affect subsequent queries or not?

Do not default to converting all errors into `Flux.empty()` if the UI needs to distinguish "no results found" from "search service encountered an error". When those two states carry different meanings, emit an explicit domain result type, such as `SearchState.Success`, `SearchState.Empty`, and `SearchState.Failed`.

## Behavior when the outer stream ends

When the outer Publisher emits a new element, the current inner Publisher is cancelled and the new inner Publisher is subscribed. If the outer Publisher completes normally, `switchMap` still gives the currently active inner Publisher a chance to finish emitting and complete; once that inner stream completes, the composed pipeline completes. If the outer Publisher terminates with an error, the pipeline terminates with an error and the active inner Publisher is cancelled.

This behavior matters when the outer source is a long-lived event stream, such as UI queries or a configuration change stream. When the outer source completes, the final results of the active inner Publisher can still be emitted before the pipeline completes.

## Testing source switching and cancellation of the old source

You can use `TestPublisher` to control each inner Publisher and verify that the old subscription is cancelled when new input arrives:

~~~java
TestPublisher<String> queries = TestPublisher.create();
TestPublisher<Integer> firstSearch = TestPublisher.create();
TestPublisher<Integer> secondSearch = TestPublisher.create();

Flux<Integer> results = queries.flux()
    .switchMap(query ->
        query.equals("java")
            ? firstSearch.flux()
            : secondSearch.flux()
    );

StepVerifier.create(results)
    .then(() -> queries.next("java"))
    .then(() -> firstSearch.next(1))
    .expectNext(1)
    .then(() -> queries.next("reactor"))
    .then(() -> firstSearch.assertCancelled())
    .then(() -> secondSearch.next(2))
    .expectNext(2)
    .thenCancel()
    .verify();
~~~

The test verifies the following points:

1. The first query subscribes to `firstSearch`.
2. Result `1` from the first inner Publisher is forwarded while it is active.
3. The new query causes `switchMap` to cancel `firstSearch` and subscribe to `secondSearch`.
4. Result `2` from the new inner Publisher is forwarded.

`assertCancelled()` verifies that the old inner Publisher received the cancel signal. This is an important check because verifying only the final result is not enough to prove the old work was requested to stop.

Another test can verify that an error inside an inner Publisher does not stop the query stream when the error is handled at the right spot:

~~~java
Flux<String> queries = Flux.just("first", "second");

Flux<String> results = queries.switchMap(query -> {
    if (query.equals("first")) {
        return Mono.<String>error(new IllegalStateException("temporary"))
            .onErrorResume(error -> Mono.empty());
    }
    return Mono.just("result for second");
});

StepVerifier.create(results)
    .expectNext("result for second")
    .verifyComplete();
~~~

The inner Publisher for the first query emits an error, yet handles it into an empty stream. The second query is still processed and emits its result. Without the inner `onErrorResume`, the error could terminate the composed pipeline before the second query is processed.

## Cases where switchMap should not be used

`switchMap` is very useful when new work supersedes old work, but it does not fit every asynchronous flow.

| Need | Usually better choice | Reason |
|---|---|---|
| Every command must be processed in order | `concatMap` | Waits for each inner Publisher to complete |
| Run multiple independent requests concurrently | `flatMap` | Allows multiple inner Publishers to stay active |
| Need results from the latest query | `switchMap` | Cancels old subscription when a new query arrives |
| Need to cancel tasks while still reconciling side effects | Dedicated cancellation and transaction design | Reactive cancellation does not roll back side effects |
| Blocking source that does not support interruption/cancel | Adapter with concurrency limit and dedicated resource policy | Cancel signal does not guarantee stopping blocking calls |

A common design mistake is using `switchMap` for a sequence of data-writing commands because you only want to keep the final work. If previous commands have already produced side effects or are required to be persisted, switching to a new command does not erase old commands from the system. Choose the operator according to the business contract of the data.

## Principles of application

Before using `switchMap`, determine:

1. Does a new input element make the result of the old inner Publisher obsolete?
2. Does the inner Publisher support cancellation and release resources when cancelled?
3. If old work has already produced side effects, does the application have a way to handle or reconcile them?
4. Should an error from one inner Publisher affect the input stream and subsequent processing?
5. Is `debounce` needed to reduce the number of inner Publishers launched?
6. Do tests verify both the latest result and the cancellation signal on the old inner Publisher?

`switchMap` expresses the policy of "only caring about the latest inner source." It fits interactive search, loading details for the current selection, or updating data dependent on new state. By understanding cancellation, errors, and side effects clearly, you can use this operator to keep reactive pipelines reflecting the state the user actually cares about.
