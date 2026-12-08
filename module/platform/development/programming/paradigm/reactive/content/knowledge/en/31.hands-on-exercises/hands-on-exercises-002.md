# Autocomplete Search with Debounce, Deduplication, and switchMap

An autocomplete search box typically receives many events as the user types. For the keyword `reactor`, the browser may emit `r`, `re`, `rea`, `reac`, and so on. Sending a request for every keystroke generates unnecessary requests; responses from older requests can also arrive after newer ones and overwrite the UI.

In this exercise, we build a Reactor pipeline that accepts a stream of keywords, waits until the user pauses typing for a period of time (*debounce*), drops consecutive duplicate keywords using `distinctUntilChanged()`, and uses `switchMap` to keep only the latest keyword's request. The exercise also tests cancellation, errors, timeouts, and pipeline behavior using `StepVerifier` and `TestPublisher`.

## 1. Exercise Goal and Contract

The input is a `Flux<String>` simulating changes in the search box. The output is a `Flux<SuggestionState>` so the UI receives either the suggestion list or the error state corresponding to the keyword.

The pipeline must satisfy the following requirements:

1. Normalize keywords by trimming leading/trailing whitespace and converting to lowercase.
2. Emit a keyword only after no new value has arrived for 300 ms.
3. Skip a keyword if it is identical to the previously emitted keyword.
4. When a new keyword is accepted, cancel the old search publisher if it is still running.
5. A blank keyword must cancel any active search and return an empty suggestion list.
6. A timeout or error of a single request is represented as an error state for that keyword without terminating the stream receiving subsequent keywords.

Here `Flux<String>` represents a continuous event stream, such as events from a WebSocket or an adapter receiving UI input. If the browser sends an independent HTTP request for each character, debouncing is usually performed on the client before sending requests; the server then receives only throttled keywords.

## 2. Preparing Data Types and Service

Create data types for suggestions and returned states:

```java
public record Suggestion(String id, String label) {}

public record SuggestionState(
    String query,
    List<Suggestion> items,
    String error
) {
    public static SuggestionState success(
            String query, List<Suggestion> items) {
        return new SuggestionState(query, List.copyOf(items), null);
    }

    public static SuggestionState empty(String query) {
        return new SuggestionState(query, List.of(), null);
    }

    public static SuggestionState failure(String query, Throwable error) {
        return new SuggestionState(query, List.of(), error.getMessage());
    }
}
```

`SuggestionState` distinguishes success results, empty lists, and errors. Do not use `Flux.empty()` to represent a search error, because the UI would receive no state to update. Copying the list with `List.copyOf` also prevents subscribers from seeing a collection mutated after emission.

Assume the search service has the contract:

```java
public interface SuggestionService {
    Mono<List<Suggestion>> suggest(String normalizedQuery);
}
```

The service may call a repository, `WebClient`, or another data source. In this exercise, we pass the service into the pipeline so it can be replaced with a simulated publisher in tests.

## 3. Understanding the Role of the Three Operators

The three operators solve three different problems:

| Operator | Role | Effect |
| --- | --- | --- |
| `sampleTimeout` | Holds the latest element and emits it only if its waiting window finishes before a new element arrives | Debounce: avoids searching while the user is still typing |
| `distinctUntilChanged` | Drops an element if it equals the most recently emitted element | Avoids calling the service again for consecutive identical keywords |
| `switchMap` | Maps each keyword to a search publisher and cancels the previous inner publisher when a new keyword arrives | Keeps only the result of the latest search |

In Reactor, time-based debouncing can be expressed with `sampleTimeout(query -> Mono.delay(duration))`. Each keyword creates a timer publisher. When the next keyword arrives, the previous timer is cancelled; only a keyword whose timer completes is emitted downstream.

The step order in this exercise is:

```mermaid
flowchart LR
    A[Query events] --> B[Trim and lowercase]
    B --> C[Debounce 300 ms]
    C --> D[distinctUntilChanged]
    D --> E[switchMap]
    E --> F[Latest search request]
    F --> G[SuggestionState]
```

Placing `distinctUntilChanged` after debounce drops keywords emitted consecutively after the user pauses typing. If placed before debounce, a duplicate event could be dropped before refreshing the wait timer; the two placements can produce different emission times.

## 4. Building the Search Pipeline

Create an orchestrator class that accepts the input stream and the search service:

```java
public final class SuggestionPipeline {
    private static final Duration DEBOUNCE = Duration.ofMillis(300);
    private static final Duration SEARCH_TIMEOUT = Duration.ofSeconds(2);

    private final SuggestionService suggestionService;

    public SuggestionPipeline(SuggestionService suggestionService) {
        this.suggestionService = suggestionService;
    }

    public Flux<SuggestionState> suggestions(Flux<String> queryEvents) {
        return queryEvents
            .map(String::trim)
            .map(query -> query.toLowerCase(Locale.ROOT))
            .sampleTimeout(query -> Mono.delay(DEBOUNCE))
            .distinctUntilChanged()
            .switchMap(this::searchLatest);
    }

    private Mono<SuggestionState> searchLatest(String query) {
        if (query.isBlank()) {
            return Mono.just(SuggestionState.empty(query));
        }

        return suggestionService.suggest(query)
            .timeout(SEARCH_TIMEOUT)
            .map(items -> SuggestionState.success(query, items))
            .onErrorResume(error ->
                Mono.just(SuggestionState.failure(query, error))
            );
    }
}
```

`sampleTimeout` is the debounce step. If the user types `r`, `re`, `rea` within 300 ms, the timers for `r` and `re` are cancelled; only `rea` is emitted after 300 ms with no new character.

`distinctUntilChanged()` compares the normalized keyword against the previously emitted keyword. For instance, `" Reactor "` and `"reactor"` become the same string after trim/lowercase, so the second one does not trigger a new request. This operator only drops consecutive duplicates; if the sequence is `reactor`, `java`, `reactor`, the final `reactor` is still emitted.

`switchMap` turns a keyword into a `Mono<SuggestionState>`. When a new keyword passes debounce and distinct, `switchMap` cancels the old inner publisher and subscribes to the new search publisher. If the keyword is blank, the `Mono.just(emptyState)` branch still flows through `switchMap`, cancelling the old request and clearing suggestions in the UI.

Timeout is placed inside each request. `onErrorResume` also resides inside the inner publisher, so an error in a single search is converted into `SuggestionState.failure`; the outer query stream continues receiving subsequent keywords.

## 5. Tracing the Flow with a Timeline Example

Suppose debounce is 300 ms and the user types rapidly:

| Time | Event | What happens |
| ---: | --- | --- |
| 0 ms | `r` | Start timer for `r` |
| 100 ms | `re` | Cancel `r` timer, start `re` timer |
| 180 ms | `rea` | Cancel `re` timer, start `rea` timer |
| 480 ms | No new character | `rea` is emitted past debounce |
| 480 ms | `switchMap` | Start search request for `rea` |
| 600 ms | `reac` | Start new timer; `rea` request continues running during debounce |
| 900 ms | No new character | `reac` is emitted; `switchMap` cancels `rea` request and starts `reac` request |

Key point: `switchMap` cancels the previous request when it receives a new inner publisher—that is, after the new keyword passes debounce and distinct. During the 300 ms debounce window, the current request can still continue. This is desirable behavior so a running request is not cancelled just because a key was pressed while the user may still be typing.

Cancellation propagates down to the HTTP client or repository to the extent supported by the source publisher. With reactive `WebClient`, cancellation is typically propagated to the transport to stop consuming the response and can cancel an in-flight request. However, the target server may have already received and continued processing the request; cancellation is not a guarantee that work on the external system stops instantaneously.

## 6. Testing Debounce with Virtual Time

Do not use `Thread.sleep(300)` in tests to wait out debounce. `StepVerifier.withVirtualTime` lets you advance virtual time without real-time waiting:

```java
@Test
void emitsOnlyTheLastQueryAfterDebounceWindow() {
    TestPublisher<String> input = TestPublisher.create();
    SuggestionService service = query -> Mono.just(List.of(
        new Suggestion("1", "Result for " + query)
    ));
    SuggestionPipeline pipeline = new SuggestionPipeline(service);

    StepVerifier.withVirtualTime(() -> pipeline.suggestions(input.flux()))
        .then(() -> input.next("r"))
        .thenAwait(Duration.ofMillis(100))
        .then(() -> input.next("re"))
        .thenAwait(Duration.ofMillis(100))
        .then(() -> input.next("rea"))
        .expectNoEvent(Duration.ofMillis(299))
        .thenAwait(Duration.ofMillis(1))
        .expectNext(SuggestionState.success(
            "rea", List.of(new Suggestion("1", "Result for rea"))))
        .then(input::complete)
        .verifyComplete();
}
```

The test emits `r`, `re`, `rea` at intervals shorter than the debounce window. During the 299 ms after `rea`, no result is emitted. Once 300 ms elapse, only `rea` is searched and emitted. `TestPublisher` keeps the source open until the test explicitly completes it, avoiding dependence on how the last element is handled when a source completes immediately.

Timer publishers must be created inside the `withVirtualTime` supplier, as in the example, so Reactor installs the virtual scheduler before the pipeline is assembled. If you pass a separate scheduler into `sampleTimeout` or `Mono.delay`, the test must control that scheduler separately.

## 7. Testing Duplicate Keyword Filtering

We need to verify that two events normalizing to the same keyword trigger only one service call:

```java
@Test
void ignoresConsecutiveDuplicateQueries() {
    TestPublisher<String> input = TestPublisher.create();
    AtomicInteger calls = new AtomicInteger();

    SuggestionService service = query -> {
        calls.incrementAndGet();
        return Mono.just(List.of(new Suggestion("1", query)));
    };

    SuggestionPipeline pipeline = new SuggestionPipeline(service);

    StepVerifier.withVirtualTime(() -> pipeline.suggestions(input.flux()))
        .then(() -> input.next(" Reactor "))
        .thenAwait(Duration.ofMillis(300))
        .expectNext(SuggestionState.success(
            "reactor", List.of(new Suggestion("1", "reactor"))))
        .then(() -> input.next("reactor"))
        .thenAwait(Duration.ofMillis(300))
        .then(input::complete)
        .verifyComplete();

    assertEquals(1, calls.get());
}
```

Both values normalize to `reactor`. The second value passes debounce but is dropped by `distinctUntilChanged` before `switchMap`, so the service is called only once. If you need deduplication across the entire history rather than only consecutive values, `distinctUntilChanged` does not satisfy that requirement; you need a dedicated history-tracking policy and must bound its memory usage.

## 8. Testing switchMap Cancellation of Old Requests

To prove the old request is cancelled, use a `TestPublisher` as the first inner publisher. After a new keyword passes debounce, `switchMap` must cancel the old inner publisher:

```java
@Test
void cancelsPreviousSearchWhenNewQueryIsAccepted() {
    TestPublisher<String> input = TestPublisher.create();
    TestPublisher<List<Suggestion>> oldRequest = TestPublisher.create();
    AtomicInteger calls = new AtomicInteger();

    SuggestionService service = query -> {
        calls.incrementAndGet();
        if (query.equals("ca")) {
            return oldRequest.mono();
        }
        return Mono.just(List.of(new Suggestion("2", "Cat")));
    };

    SuggestionPipeline pipeline = new SuggestionPipeline(service);

    StepVerifier.withVirtualTime(() -> pipeline.suggestions(input.flux()))
        .then(() -> input.next("ca"))
        .thenAwait(Duration.ofMillis(300))
        .then(() -> input.next("cat"))
        .thenAwait(Duration.ofMillis(300))
        .expectNext(SuggestionState.success(
            "cat", List.of(new Suggestion("2", "Cat"))))
        .then(input::complete)
        .verifyComplete();

    oldRequest.assertWasSubscribed();
    oldRequest.assertCancelled();
    assertEquals(2, calls.get());
}
```

The `ca` request is subscribed after the first debounce but emits no result. When `cat` is accepted, `switchMap` cancels `oldRequest` and subscribes to the new publisher. The test verifies that the old request was subscribed and subsequently received cancellation; the service was called only for `ca` and `cat`.

## 9. Testing Blank Queries Cancelling Requests and Clearing Suggestions

Do not filter out blank strings before `switchMap`. Doing so prevents the search-box clear event from reaching `switchMap`, allowing an old request to continue and stale results to still appear. The current pipeline passes blank strings through debounce and distinct, after which `searchLatest` returns an empty list:

```java
@Test
void blankQueryCancelsActiveSearchAndClearsSuggestions() {
    TestPublisher<String> input = TestPublisher.create();
    TestPublisher<List<Suggestion>> activeRequest = TestPublisher.create();

    SuggestionService service = query -> query.equals("reactor")
        ? activeRequest.mono()
        : Mono.just(List.of());

    SuggestionPipeline pipeline = new SuggestionPipeline(service);

    StepVerifier.withVirtualTime(() -> pipeline.suggestions(input.flux()))
        .then(() -> input.next("reactor"))
        .thenAwait(Duration.ofMillis(300))
        .then(() -> input.next("   "))
        .thenAwait(Duration.ofMillis(300))
        .expectNext(SuggestionState.empty(""))
        .then(input::complete)
        .verifyComplete();

    activeRequest.assertCancelled();
}
```

When the blank string is normalized to `""`, it passes through debounce. `switchMap` cancels the pending `reactor` request and emits an empty state. The UI can use this state to clear the suggestion list and hide the results menu.

## 10. Testing Timeouts and Errors Without Killing the Query Stream

Errors must be handled inside the publisher created by `switchMap`. If you place `onErrorResume` outside the entire pipeline and turn an error into a completing `Flux`, the search event stream can terminate; subsequent keywords will no longer be processed.

```java
private Mono<SuggestionState> searchLatest(String query) {
    if (query.isBlank()) {
        return Mono.just(SuggestionState.empty(query));
    }

    return suggestionService.suggest(query)
        .timeout(SEARCH_TIMEOUT)
        .map(items -> SuggestionState.success(query, items))
        .onErrorResume(error ->
            Mono.just(SuggestionState.failure(query, error))
        );
}
```

Testing timeout with virtual time:

```java
@Test
void convertsSearchTimeoutToFailureState() {
    TestPublisher<String> input = TestPublisher.create();
    SuggestionService service = query -> query.equals("reactor")
        ? Mono.never()
        : Mono.just(List.of(new Suggestion("2", "Java")));
    SuggestionPipeline pipeline = new SuggestionPipeline(service);

    StepVerifier.withVirtualTime(() -> pipeline.suggestions(input.flux()))
        .then(() -> input.next("reactor"))
        .thenAwait(Duration.ofMillis(300)) // Debounce.
        .thenAwait(Duration.ofSeconds(2))  // Search timeout.
        .expectNextMatches(state ->
            state.query().equals("reactor") && state.error() != null)
        .then(() -> input.next("java"))
        .thenAwait(Duration.ofMillis(300))
        .expectNextMatches(state -> state.query().equals("java"))
        .then(input::complete)
        .verifyComplete();
}
```

The test verifies that the first request's timeout becomes a failure state, and the query stream still processes the keyword `java` afterward. In a production project, distinguish timeouts, network errors, and business errors so the UI can display appropriate messages; raw exception messages should not necessarily be exposed to end users.

## 11. Connecting the Pipeline to a Real Event Source

A WebSocket handler can map text messages to a stream of keywords and send search states back to the client. The snippet below illustrates the reactive boundary; serializing the state to JSON can use the application's codec or mapper:

```java
Mono<Void> handle(WebSocketSession session) {
    Flux<String> queryEvents = session.receive()
        .map(WebSocketMessage::getPayloadAsText);

    Flux<String> responses = suggestionPipeline
        .suggestions(queryEvents)
        .map(this::encodeState);

    return session.send(
        responses.map(session::textMessage)
    );
}
```

The handler returns `Mono<Void>` so the framework manages the subscription. When the WebSocket closes, the receive/send subscriptions terminate or are cancelled; the search pipeline is also cancelled through composition. Do not call `subscribe()` inside the handler, as doing so decouples the search lifecycle from the connection lifecycle.

When implemented over independent HTTP requests, the frontend typically debounces and deduplicates before sending requests; each new request can abort the old one using the HTTP client's mechanism. The backend still needs to handle timeouts, errors, and cancellation because the client can disconnect at any time.

## 12. Common Implementation Pitfalls

- **Filtering out blank strings before `switchMap`:** clear events fail to cancel the old request. Let blank strings reach `switchMap` and return an empty state.
- **Placing `distinctUntilChanged` before normalization:** `"reactor"` and `" reactor "` may be treated as different. Normalize before comparing.
- **Using `flatMap` instead of `switchMap`:** old requests can still emit results after newer requests. Choose `switchMap` when only the latest result remains valid.
- **Placing error handling outside the entire stream:** an inner error can terminate the event stream. Recover inside `searchLatest` if you want to keep receiving queries.
- **Omitting a timeout:** a hanging request can keep the inner publisher and loading state alive indefinitely.
- **Using `Thread.sleep` in tests:** tests become slow and scheduling-dependent. Use virtual time.
- **Assuming cancellation always stops processing on the target server:** cancellation propagates according to client/transport capabilities, but the external server may already have started work.
- **Calling `subscribe()` inside a handler:** detaches the subscription from the lifecycle of the WebSocket or HTTP request.

## 13. Extension Exercises

After completing the basic pipeline, try the following changes:

1. Make the debounce duration configurable by device type: 150 ms on desktop and 350 ms on slow connections.
2. Limit suggestion results to 10 items and verify the ranking order from the service.
3. Add a `loading` state when a new request starts and `success`/`failure` states when it finishes.
4. Cache popular keywords while still ensuring a new query cancels the old subscription.
5. Add a correlation ID to trace a query from the WebSocket handler to the search service.
6. Write a test proving `"reactor"`, `"java"`, `"reactor"` triggers three searches because `distinctUntilChanged` only drops consecutive duplicates.

When adding a loading state, you can use `Flux.concat` or `startWith` inside the inner publisher to emit loading before emitting the result. Keep the entire sequence inside `switchMap` so both loading and the old result are cancelled together when a new query is accepted.

## 14. Completion Criteria

The exercise is complete when you can prove with tests that:

- Multiple characters arriving within the 300 ms window trigger only one request for the last keyword.
- Keywords are trimmed and normalized before duplicate comparison.
- Two consecutive identical keywords call the service only once.
- A newly accepted keyword cancels the old inner request.
- A blank string cancels any running request and clears suggestions.
- A request timeout/error produces an error state while keeping the query stream active.
- The subscription is managed by the caller or framework and is cancelled when the event source closes.

The three operators combine according to clear responsibilities: debounce reduces search frequency while the user is typing; `distinctUntilChanged` drops consecutive repeated searches; `switchMap` keeps the latest request and cancels the old one. When ordered properly and tested for both signals and cancellation, the autocomplete pipeline conserves resources and prevents stale results from overwriting newer ones.
