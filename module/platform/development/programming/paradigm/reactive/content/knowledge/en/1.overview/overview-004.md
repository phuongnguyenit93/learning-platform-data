# A running example: typeahead search suggestions as the user types

Imagine a product search box. The user types `c`, then `ca`, `cat`, and continues editing the keyword. The application needs to display suggestions quickly, avoid sending a query on every single keystroke, prevent results from an older keyword from overwriting newer results, and continue functioning when the search service is slow or encounters an error.

This is a fitting example for learning reactive programming in Java. We treat each change in the input box as an event, feed the events into a stream, and describe how to normalize, delay, deduplicate, call the search service, and emit results. The example also illustrates the distinct roles of `Mono`, `Flux`, Reactor operators, schedulers, Reactive Streams, and testing.

## 1. The problem and event stream

A simple sequential approach calls search immediately after each user input. This approach has two common issues:

- Multiple nearly identical queries are sent consecutively while the user is still typing.
- An older query may finish after a newer query. If the application displays every result as soon as it arrives, suggestions for an outdated keyword may appear after newer suggestions.

We want the following behavior:

1. Receive input box content-change events.
2. Normalize the string, such as trimming leading and trailing whitespace.
3. Wait for a short interval after the latest input, for example 250 ms.
4. Skip keywords identical to the previously processed keyword.
5. If the keyword is too short, emit an empty state and stop any running query.
6. If the keyword is valid, fetch at most 10 suggestions.
7. Display only the status and results for the current keyword.
8. Convert known service errors into a state that can be displayed to the user.

High-level diagram:

~~~mermaid
flowchart LR
    A["Input events"] --> B["Flux<String>"]
    B --> C["Normalize"]
    C --> D["debounce 250 ms"]
    D --> E["distinctUntilChanged"]
    E --> F["switchMap"]
    F --> G{"Keyword long enough?"}
    G -- "No" --> H["Empty state"]
    G -- "Yes" --> I["Flux<Suggestion>"]
    I --> J["take(10), collectList"]
    J --> K["Mono<List<Suggestion>>"]
    K --> L["SearchView"]
    H --> M["Subscriber / UI"]
    L --> M
~~~

In this example, `Flux<String>` represents the sequence of events from the input box. The event source might be a WebSocket or RSocket channel whose adapter converts inputs into a Publisher. If the application only uses standard REST, each HTTP request usually carries a single keyword; the browser needs to debounce or cancel requests on the client side to achieve similar behavior. A standalone REST endpoint cannot observe the entire keystroke history on its own.

A Reactive Streams compliant Publisher does not emit `null`. When the user clears the search box, the adapter sends an empty string to represent that change.

## 2. Choosing Mono and Flux for each data type

In Project Reactor:

- `Flux<T>` represents a Publisher that can emit zero, one, or many elements. The input event sequence is `Flux<String>`; search results can also be `Flux<Suggestion>`.
- `Mono<T>` represents a Publisher that can emit zero or one element. When returning an aggregated list of suggestions, `Mono<List<Suggestion>>` is the appropriate type.

Both types follow the Reactive Streams Publisher contract. They describe data to be emitted when a subscriber subscribes; constructing the pipeline typically does not execute queries immediately.

We use small data types to represent results:

~~~java
record Suggestion(String id, String title) {}

enum SearchStatus {
    EMPTY, LOADING, READY, UNAVAILABLE
}

record SearchView(
    String query,
    SearchStatus status,
    List<Suggestion> items
) {
    static SearchView empty(String query) {
        return new SearchView(query, SearchStatus.EMPTY, List.of());
    }

    static SearchView loading(String query) {
        return new SearchView(query, SearchStatus.LOADING, List.of());
    }

    static SearchView ready(String query, List<Suggestion> items) {
        return new SearchView(query, SearchStatus.READY, List.copyOf(items));
    }

    static SearchView unavailable(String query) {
        return new SearchView(query, SearchStatus.UNAVAILABLE, List.of());
    }
}
~~~

The search service contract returns a stream of suggestions:

~~~java
interface CatalogSearch {
    Flux<Suggestion> find(String query);
}
~~~

The search source can be a reactive repository, a reactive HTTP client, or another service capable of streaming results. If the data layer only provides a synchronous API, blocking calls must be handled separately; the scheduler section below explains how.

## 3. Building the search pipeline

This is the core of the example. We accept a `Flux<String>` of input box changes and return a `Flux<SearchView>` containing loading status, results, or a handleable error state.

~~~java
import java.time.Duration;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class SuggestionService {
    private final CatalogSearch catalog;

    SuggestionService(CatalogSearch catalog) {
        this.catalog = catalog;
    }

    Flux<SearchView> suggestions(Flux<String> queryChanges) {
        return queryChanges
            .map(String::trim)
            .debounce(Duration.ofMillis(250))
            .distinctUntilChanged()
            .switchMap(this::search);
    }

    private Flux<SearchView> search(String query) {
        if (query.length() < 2) {
            return Flux.just(SearchView.empty(query));
        }

        Mono<SearchView> result = catalog.find(query)
            .take(10)
            .collectList()
            .map(items -> SearchView.ready(query, items))
            .onErrorResume(
                SearchUnavailableException.class,
                error -> Mono.just(SearchView.unavailable(query))
            );

        return Flux.concat(
            Mono.just(SearchView.loading(query)),
            result
        );
    }
}
~~~

`SearchUnavailableException` is a business exception defined by the search layer when the service cannot serve the query. In a real project, replace it with the error types and handling rules appropriate to the system.

The pipeline is assembled from steps with distinct responsibilities:

**`map` — normalize input.** The adapter represents clearing the box with an empty string; `trim()` strips leading and trailing whitespace. Normalizing before comparing ensures values like `"cat"` and `" cat "` are treated as the same keyword.

**`debounce` — wait for the user to pause typing.** With a 250 ms window, the operator emits only the latest value after no subsequent event arrives within that duration. When the user types rapidly, multiple intermediate values collapse into a single query. This duration is a UX choice and can be tuned according to network latency and search characteristics.

**`distinctUntilChanged` — skip consecutive duplicate keywords.** If the normalized content is identical to the previously processed value, the pipeline does not re-issue the query. By default, the operator compares using `equals`; for complex data types, a custom comparison may be needed.

**`switchMap` — switch to the latest query.** When a new keyword passes debounce, `switchMap` cancels the subscription to the previous search stream and subscribes to the new stream. Consequently, late results from an old query no longer flow downstream. This is the right fit for typeahead search because the newest value supersedes older ones.

**Length check inside `search`.** If the string is shorter than two characters, the method returns an empty state. This step is placed inside the function called by `switchMap`. Thus, when the user deletes characters and the new keyword becomes too short, any previous search subscription is also canceled. If `filter` were used to discard short keywords before `switchMap`, filtered events would never reach `switchMap`, allowing the old query to keep running.

**`take(10)` and `collectList`.** `take(10)` limits suggestions to at most ten per query and cancels upstream once ten elements are received. `collectList()` collects elements into a `Mono<List<Suggestion>>`; if there are no suggestions, it still emits an empty list when upstream completes.

**`Flux.concat` — emit states in order.** The UI receives `LOADING` first, followed by `READY` or `UNAVAILABLE` after the query finishes. Both states carry the same keyword so the UI knows which query the result belongs to.

## 4. Why is switchMap needed to avoid stale results?

Suppose the user types `"ca"` and then quickly types `"cat"`. The `"ca"` query might take 600 ms, while the `"cat"` query takes only 120 ms. If `flatMap` were used, both queries could run concurrently and the `"ca"` results might arrive after `"cat"`.

With `switchMap`, once `"cat"` passes debounce, the subscription for the `"ca"` query is canceled. The new result stream is observed instead. Thus, the pipeline prioritizes results belonging to the latest keyword.

Stream-combining operators have different semantics:

| Operator | Behavior | When suitable |
|---|---|---|
| `flatMap` | Subscribes to multiple inner Publishers; results may interleave based on completion timing. | Processing multiple independent requests concurrently. |
| `concatMap` | Waits for the previous inner Publisher to complete before processing the next element. | Preserving sequential processing order. |
| `switchMap` | Cancels the old inner Publisher when a new element arrives. | Stale results lose value when input changes, such as typeahead search. |

Subscription cancellation is a cooperative signal. A reactive HTTP client or driver can abort an in-flight request when receiving cancel. If the underlying layer does not support cancellation, expensive work might still continue there; nonetheless, `switchMap` still prevents stale results from propagating through the replaced branch. Therefore, choose clients and drivers that support cancellation whenever possible.

## 5. Publisher, Subscriber, and backpressure in this example

A Reactor pipeline is a Publisher. When the UI adapter or another component subscribes, it becomes a Subscriber of that Publisher. The Publisher delivers a Subscription via `onSubscribe`; the Subscriber uses the Subscription to signal demand with `request(n)` or cancel with `cancel()`.

The relationship can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant UI as Subscriber / UI
    participant P as Publisher pipeline
    participant C as Catalog Publisher
    UI->>P: subscribe()
    P->>UI: onSubscribe(subscription)
    UI->>P: request(1)
    P-->>UI: onNext(LOADING)
    UI->>P: request(1)
    P->>C: subscribe(query)
    C-->>P: onNext(suggestion)
    C-->>P: onComplete()
    P-->>UI: onNext(READY)
    UI->>P: request(1)
    UI->>P: cancel() when channel closes
~~~

If manual demand control is needed in an adapter, Reactor provides `BaseSubscriber`. The example below requests one state at a time and only requests the next element after processing the current one:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

output.subscribe(new BaseSubscriber<SearchView>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(SearchView view) {
        render(view);
        request(1);
    }
});
~~~

`output` is the `Flux<SearchView>` returned by `SuggestionService`; `render` is a fast, non-blocking UI update operation. When the communication channel closes, the adapter must cancel the subscription. In typical WebFlux or RSocket applications, the framework manages demand and cancellation instead of hand-written `BaseSubscriber` code.

Three mechanisms in the pipeline should be distinguished:

- **Backpressure** is the protocol by which a Subscriber declares how many elements it is ready to receive. The Publisher must honor the requested demand.
- **Debounce** reduces query count by ignoring rapid consecutive input changes.
- **SwitchMap** cancels old work once a new keyword arrives.

These three mechanisms serve different goals. Debounce does not replace backpressure; nor does backpressure automatically determine which query is obsolete. `take(10)` caps the suggestion count for a query and also cancels the inner Publisher once that limit is reached.

## 6. Controlling schedulers when the search layer has blocking operations

A reactive pipeline does not automatically execute across multiple threads. Reactor typically executes operators on the thread emitting signals unless a scheduler or data source introduces a different execution boundary.

If the search layer uses a reactive driver, keep the processing flow non-blocking and do not switch schedulers merely because the code is reactive. If a legacy library with blocking methods must be called, wrap the call in `Mono.fromCallable` and offload it to `boundedElastic`:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<List<Suggestion>> findWithLegacyClient(String query) {
    return Mono.fromCallable(() -> legacyCatalog.search(query))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

`subscribeOn` specifies the scheduler for the subscription process and the Publisher's source. `boundedElastic` is suitable for isolating potentially blocking tasks, with thread counts managed within the scheduler's bounds.

`publishOn` switches execution of operators downstream of it to the chosen scheduler. For example, if a result-ranking step is CPU-intensive, an appropriate boundary can be placed:

~~~java
return catalog.find(query)
    .publishOn(Schedulers.parallel())
    .map(this::calculateScore);
~~~

`parallel` is suited for short, non-blocking computational work. Do not use it to run blocking I/O code. Also never call `block()` inside a WebFlux request handler or event loop; doing so can tie up threads needed to serve many other requests.

## 7. Error handling so the input stream continues

In the example, `SearchUnavailableException` is handled inside the inner Publisher for each keyword:

~~~java
.onErrorResume(
    SearchUnavailableException.class,
    error -> Mono.just(SearchView.unavailable(query))
)
~~~

This placement matters. A failing query is converted into an `UNAVAILABLE` state, while the outer input-event Publisher can still receive subsequent keywords. If the error escapes the entire pipeline and terminates the outer stream, future inputs may no longer be processed.

Do not turn every error into an empty list. An empty-result state (`READY` with an empty list) differs from an unavailable service (`UNAVAILABLE`). Distinguishing them helps the UI display accurate feedback and helps the system observe errors properly.

For transient errors, bounded timeouts and retries can be added at the service call boundary before mapping the final error into a UI state:

~~~java
import reactor.util.retry.Retry;

catalog.find(query)
    .timeout(Duration.ofSeconds(2))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransient))
    .take(10)
    .collectList();
~~~

`isTransient` is an application-defined policy. Retry only recoverable errors; do not retry validation errors, invalid input errors, or all errors unconditionally. Retries also increase call volume, so cap the retry count and wait duration.

Cancellation emitted by `switchMap` when a new keyword arrives is a normal part of the stream and should not be treated as a business error to retry.

## 8. Testing the pipeline with StepVerifier

Logic does not need to be tested via real keyboard input. You can construct input Publishers using `Flux.just`, `Flux.concat`, or mock Publishers, and then use `StepVerifier` to verify signal order and contents.

For example, when the source emits two keywords rapidly and completes, debounce emits only the final keyword. Consequently, the result Publisher only contains states for `"cat"`:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void chiTimKiemTuKhoaCuoiCung() {
    CatalogSearch catalog = query ->
        Flux.just(new Suggestion("1", query + " food"));

    SuggestionService service = new SuggestionService(catalog);

    StepVerifier.create(service.suggestions(Flux.just("ca", "cat")))
        .expectNextMatches(view ->
            view.query().equals("cat")
                && view.status() == SearchStatus.LOADING)
        .expectNextMatches(view ->
            view.query().equals("cat")
                && view.status() == SearchStatus.READY
                && view.items().size() == 1)
        .verifyComplete();
}
~~~

Virtual time can be used to test the debounce window without waiting a real 250 ms. The source below emits `"ca"` immediately, emits `"cat"` after 100 ms, and keeps the stream open. `"ca"` is not emitted after 250 ms because a new event arrived; `"cat"` appears once 250 ms of silence has elapsed after the second input:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void debounceChiPhatGiaTriSauCung() {
    CatalogSearch catalog = query ->
        Flux.just(new Suggestion("1", query + " food"));

    SuggestionService service = new SuggestionService(catalog);

    StepVerifier.withVirtualTime(() -> service.suggestions(
            Flux.concat(
                Flux.just("ca"),
                Mono.delay(Duration.ofMillis(100)).thenReturn("cat"),
                Flux.never()
            )))
        .thenAwait(Duration.ofMillis(350))
        .expectNextMatches(view ->
            view.query().equals("cat")
                && view.status() == SearchStatus.LOADING)
        .thenCancel()
        .verify();
}
~~~

Passing a Supplier to `withVirtualTime` ensures the pipeline is created after the virtual scheduler is installed. Time-based operators in the pipeline therefore use StepVerifier's virtual clock. `thenCancel()` ends the test because the input Publisher remains open.

Beyond these two cases, separately test:

- Keywords shorter than two characters emit `EMPTY` and cancel any running query.
- A normalized keyword matching the previous one does not call the service again.
- When the search Publisher emits a known error, `UNAVAILABLE` is returned and subsequent keywords are still processed.
- When the search Publisher emits more than ten elements, output contains at most ten suggestions.
- When a Subscriber cancels its subscription, the pipeline stops emitting data to that subscriber.

For verifying cancellation of old queries, `TestPublisher` or a non-completing Publisher can keep the old request active, emit a new keyword, and then verify that the old request received cancellation. This is a valuable test because it confirms `switchMap` behavior rather than checking only the final result.

## 9. Bringing the example into a real application

When implementing, define clear boundaries between the UI, transport channel, and search service:

- The UI converts content changes into events and renders `SearchView`.
- A WebSocket or RSocket adapter turns incoming messages into a Publisher. It is also responsible for canceling the subscription when the session closes.
- `SuggestionService` holds normalization, debounce, deduplication, and switching to the latest search Publisher.
- `CatalogSearch` accesses repositories or external services via reactive APIs when possible.
- Business errors are mapped to appropriate states; unexpected errors must be logged and handled at application boundaries.

A REST-based application can still apply the same principles. The browser debounces keystrokes, sends requests with the latest keyword, and aborts previous requests when possible; the Java endpoint receives a single keyword and returns `Mono<List<Suggestion>>`. When an entire sequence of events must flow continuously over a single connection, WebSocket or RSocket can provide a better-fitting Publisher boundary.

The typeahead search example shows how parts of the Java ecosystem cooperate: `Flux` represents input events and suggestion streams, `Mono` represents a collected result, operators describe transformations and query replacement, schedulers isolate blocking code, error handling keeps the stream alive, and Reactive Streams provides the demand and cancellation contract between Publisher and Subscriber. Testing with StepVerifier validates the pipeline across time and individual signals.
