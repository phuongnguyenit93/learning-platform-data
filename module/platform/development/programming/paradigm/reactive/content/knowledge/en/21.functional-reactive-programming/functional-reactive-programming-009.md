# Modeling Reactive User Interfaces Without Equating FRP with Asynchrony

A reactive user interface often changes in response to user interactions, incoming data, loading states, and time. Code can be written to update individual UI components whenever an event occurs, but that approach easily fragments state: one callback changes the content, another toggles a loading indicator, and a third updates an error message. When changes arrive close together, the UI can display an inconsistent combination of states.

Functional Reactive Programming (FRP) offers a different mindset: model time-varying values and events occurring at specific points in time, then describe the UI as a result derived from that model. FRP can use asynchronous operations, but the two concepts are not synonymous. An operation can be asynchronous without being modeled in FRP; conversely, a reactive value can change synchronously when a new event is processed.

This lesson belongs to the **Functional Reactive** chapter of the **REACTIVE_PROGRAMMING** module. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. We will use FRP concepts to design a UI model and then use Reactor as a tool for processing discrete event streams. Recognizing the tool's limits is essential: **Flux** is a Publisher emitting a sequence of elements, not a Behavior type in FRP by itself.

## What Does FRP Model?

FRP typically distinguishes two foundational concepts:

- **Behavior** (also called Signal in some systems): a value that can change over time. Examples: current search input text, login status, cursor position, or whether a button is visible.
- **Event**: an occurrence at a specific point in time. Examples: a user clicking a button, receiving search results, a timer firing, or losing a connection.

A Behavior answers the question "what is the current value?". An Event answers the question "what just happened?". A UI typically needs both: input events modify state, while current state determines what to render.

Search screen example:

| Component | FRP Perspective | Example |
|---|---|---|
| Query text | Behavior | Current string in the search box |
| User edits the query | Event | Typing or deleting a character |
| Loading state | Behavior | **true** while waiting for results |
| Search request sent | Event or an effect triggered by an Event | A service call |
| Current search results | Behavior | List of results currently displayed |
| User selects a result | Event | Clicking on a result row |

A Behavior does not have to be a manually mutated Java variable. In an FRP system, it can be a reactive object holding the current value and describing dependencies on other values. When an input changes, derived values are updated according to the system's time model.

## FRP Is Not Synonymous with Asynchrony

These axes answer different questions:

| Concept | Primary Question | Example |
|---|---|---|
| FRP | How are time-varying values and events modeled? | Button enabled state derived from form state |
| Asynchrony | When does work complete and which thread can keep running? | Making an HTTP call without blocking the UI thread |
| Reactive Streams | How do Publisher and Subscriber exchange elements, demand, and completion signals? | **Flux** emitting updates with backpressure |
| Event-driven programming | Which component emits and handles events? | Callback when a user clicks a button |

A callback making an HTTP call via an asynchronous API is asynchronous code, yet not necessarily FRP. If the callback manually mutates multiple UI variables in scattered places, the time model and dependency relationships may remain hidden inside imperative code.

Conversely, a reactive expression can be evaluated immediately on the same thread when an input value changes. It still describes relationships among values over time even without spawning new threads or waiting on I/O.

FRP is also not synonymous with using every API branded as reactive. Reactive Streams standardizes element exchange and backpressure protocols. A Reactor pipeline can be a building block in an FRP architecture, but **Mono** and **Flux** themselves do not provide the full continuous Behavior semantics or time-dependency graphs of every FRP model.

## Modeling UI with Immutable State

A solid practice in Java is consolidating UI values into an immutable state object. User actions and service responses are represented as Events. A pure reducer function accepts the current state and an Event, returning a new state.

For example, a search screen can have the model:

~~~java
record SearchState(
    String query,
    boolean loading,
    List<SearchItem> results,
    String error
) {
    static SearchState initial() {
        return new SearchState("", false, List.of(), null);
    }

    SearchState reduce(SearchEvent event) {
        if (event instanceof QueryChanged changed) {
            return new SearchState(
                changed.query(), false, List.of(), null);
        }
        if (event instanceof SearchRequested requested) {
            return new SearchState(
                requested.query(), true, results, null);
        }
        if (event instanceof SearchSucceeded succeeded) {
            if (!succeeded.query().equals(query)) return this;
            return new SearchState(
                query, false, succeeded.items(), null);
        }
        if (event instanceof SearchFailed failed) {
            if (!failed.query().equals(query)) return this;
            return new SearchState(query, false, results, failed.message());
        }
        return this;
    }
}
~~~

Event types can be defined with records:

~~~java
sealed interface SearchEvent
    permits QueryChanged, SearchRequested, SearchSucceeded, SearchFailed {}

record QueryChanged(String query) implements SearchEvent {}
record SearchRequested(String query) implements SearchEvent {}
record SearchSucceeded(String query, List<SearchItem> items)
    implements SearchEvent {}
record SearchFailed(String query, String message) implements SearchEvent {}
~~~

The example uses Java 17+ records and sealed interfaces. Lists placed into state should be copied or use immutable structures so they cannot be modified externally after emission. The reducer makes no HTTP calls, performs no database writes, and does not mutate the previous state object. It solely computes the next state from its two inputs.

The reducer also checks the query on responses. If a stale response arrives after the user has entered a new query, it must not overwrite the current state. **switchMap** can send cancellation to the old Publisher, yet checking the query identifier remains useful when the underlying API cannot cancel work in time.

With a pure reducer, state transitions can be tested without initializing UI components, threads, or network services. This forms the functional core of the model.

## Using Flux to Represent Event Sequences and Derived State

Reactor can process discrete Events and generate a sequence of state snapshots using **scan**:

~~~java
SearchState initial = SearchState.initial();

Flux<SearchState> states = allSearchEvents
    .scan(initial, SearchState::reduce)
    .startWith(initial)
    .distinctUntilChanged();
~~~

Meaning of the pipeline:

1. **allSearchEvents** emits Events from the UI and other sources.
2. **scan(initial, reducer)** applies each Event to the previous state and emits the new state.
3. **startWith(initial)** emits the initial state so the UI can render even before any Event arrives.
4. **distinctUntilChanged()** drops consecutive equal snapshots, avoiding re-renders when the model has not changed.

The UI only needs to observe state and render:

~~~java
states
    .publishOn(uiScheduler)
    .subscribe(view::render);
~~~

**uiScheduler** represents the scheduler provided by the UI platform to update components on the proper UI thread. Do not assume **Schedulers.parallel()** or **Schedulers.boundedElastic()** is a UI scheduler. In a real application, the UI adapter must supply the scheduler appropriate for the framework in use.

This is a practical event-to-state organization in Java applications. It models a sequence of discrete snapshots using Reactor; it does not automatically turn **Flux<SearchState>** into a continuous Behavior. If genuine Behavior semantics are needed, use an FRP abstraction or a state layer with explicit contracts for current value, update timing, and observer registration.

## Separating Asynchronous Effects from State Calculation

A search request requires calling an external service. Invoking the service is an asynchronous effect; the UI state is a value model updated when the effect starts and when a result arrives.

The flow can be expressed with Events:

~~~mermaid
flowchart TD
    A["User enters query"] --> B["QueryChanged"]
    B --> C["Reducer creates new state"]
    C --> D["Emit SearchRequested"]
    D --> E["Call asynchronous service"]
    E --> F{"Outcome"}
    F -->|"Success"| G["SearchSucceeded"]
    F -->|"Error"| H["SearchFailed"]
    G --> C
    H --> C
    C --> I["Render UI from state"]
~~~

In this design, the reducer does not call the service itself. An effect coordinator observes search-request Events, invokes the service, and converts outcomes back into Events. Asynchronous results become new inputs to the state model.

With Reactor, a stream of search requests can use **switchMap** to observe only the latest request:

~~~java
Flux<SearchEvent> searchOutcomes = searchRequests
    .switchMap(request ->
        searchService.search(request.query())
            .map(items -> (SearchEvent)
                new SearchSucceeded(request.query(), items))
            .onErrorResume(error ->
                Mono.just(new SearchFailed(
                    request.query(), error.getMessage()))
            )
    );
~~~

**switchMap** sends cancellation to the old inner Publisher when a new request arrives. This mechanism suits live search suggestions, where results from prior queries are usually obsolete. It does not guarantee that an underlying HTTP server or blocking task stops immediately, nor can it roll back side effects that already occurred.

When merging UI request streams with search outcomes, ensure sources are properly shared or multicast. Do not accidentally subscribe twice to a cold Event source if doing so causes the adapter to register duplicate listeners or perform duplicate reads. Use **publish** to share a single subscription within the pipeline scope:

~~~java
Flux<SearchEvent> allSearchEvents = uiEvents.publish(sharedUiEvents -> {
    Flux<SearchEvent> outcomes = sharedUiEvents
        .ofType(SearchRequested.class)
        .switchMap(request ->
            searchService.search(request.query())
                .map(items -> (SearchEvent)
                    new SearchSucceeded(request.query(), items))
                .onErrorResume(error ->
                    Mono.just(new SearchFailed(
                        request.query(), error.getMessage()))
                )
        );

    return Flux.merge(sharedUiEvents, outcomes);
});
~~~

This is an illustrative skeleton for combining UI Events and outcome Events. The application must fully define how **uiEvents** is produced and its error policy. When multiple requests can complete out of order, include a request identifier in Events and the reducer to ignore stale results if business rules require it.

## Maintaining Consistency When Multiple Values Depend on One Event

A UI may have multiple values derived from the same state:

- Whether the search button is enabled or disabled.
- Whether a loading spinner is visible.
- Which list of results is displayed.
- Which error message is shown.

If each value is updated inside separate callbacks, the UI can observe inconsistent intermediate states. For instance, the new list appears while the spinner remains visible, or the new query is displayed while old results are still treated as current.

Compute derived values from the same snapshot:

~~~java
record SearchViewModel(
    String queryText,
    boolean searchEnabled,
    boolean showSpinner,
    List<SearchItem> visibleItems,
    String errorMessage
) {
    static SearchViewModel from(SearchState state) {
        return new SearchViewModel(
            state.query(),
            !state.query().isBlank(),
            state.loading(),
            state.results(),
            state.error()
        );
    }
}
~~~

Then create one ViewModel per **SearchState** and render it as a single unit. When an Event is processed, all related values are derived from the same new state. This reduces the risk of the UI displaying combinations of values originating from different points in time.

In FRP, inconsistent updates across dependent values are often discussed under the concept of a **glitch**. An FRP system has update and dependency-synchronization semantics to avoid observing invalid intermediate combinations. With a reducer and immutable snapshot model, the application achieves a similar goal at the state boundary: downstream receives one complete state object per transition.

## Handling Time Without Confusing It with Asynchrony

Time is part of the reactive model. For example, a UI might display elapsed duration, login session status, or the latest sensor reading. Time ticks can be modeled as Events, with current state derived from them.

**Flux.interval** emits a sequence of ticks at regular intervals:

~~~java
Flux<Long> clockTicks = Flux.interval(Duration.ofSeconds(1));
~~~

A tick is an Event. From ticks and a start timestamp, the application can derive the displayed duration. That a scheduler emits ticks asynchronously is an execution detail; the FRP meaning lies in modeling a time-varying value and its relationship to UI state.

Similarly, **debounce** is a time-based operator over an Event stream:

~~~java
Flux<String> settledQueries = queryChanges
    .map(String::trim)
    .debounce(Duration.ofMillis(250))
    .distinctUntilChanged();
~~~

This operator emits a query only after a quiet period with no new Events. It is useful for reducing search requests, yet it is not the definition of FRP. An FRP model can still describe changing query text without debounce or any asynchronous I/O.

## Testing Reducers and State Streams

Because the reducer is a pure function, test important transitions directly:

~~~java
SearchState initial = SearchState.initial();
SearchState loading = initial.reduce(new SearchRequested("reactor"));

assertTrue(loading.loading());
assertEquals("reactor", loading.query());

SearchState loaded = loading.reduce(
    new SearchSucceeded("reactor", List.of(itemA, itemB))
);

assertFalse(loaded.loading());
assertEquals(2, loaded.results().size());
assertNull(loaded.error());
~~~

State sequences can be tested with **StepVerifier** and a controllable Event source:

~~~java
TestPublisher<SearchEvent> events = TestPublisher.create();
SearchState initial = SearchState.initial();

Flux<SearchState> states = events.flux()
    .scan(initial, SearchState::reduce)
    .startWith(initial);

StepVerifier.create(states)
    .expectNext(initial)
    .then(() -> events.next(new QueryChanged("reactor")))
    .expectNextMatches(state ->
        state.query().equals("reactor") && !state.loading())
    .then(() -> events.next(new SearchRequested("reactor")))
    .expectNextMatches(SearchState::loading)
    .then(() -> events.complete())
    .verifyComplete();
~~~

This test verifies the initial state and two Event-driven transitions. Cases for success, error, a new query arriving while an old request is in flight, and inner Publisher cancellation can be added. Testing the reducer separately helps distinguish state-model bugs from asynchronous execution bugs.

## Common Misconceptions

| Misconception | Why It Is Incorrect | Proper Perspective |
|---|---|---|
| FRP is just calling asynchronous APIs | Asynchrony is about completion timing and waiting; FRP is about modeling time-varying values and events | Separate the state model from I/O adapters |
| Every **Flux** is a Behavior | **Flux** emits elements per subscription and may not retain current values for late subscribers | Distinguish Event streams from abstractions holding current values |
| Callbacks are FRP | Callbacks can mutate state imperatively and scatter updates | Use explicit Events, pure reducers, and derived state |
| **switchMap** guarantees old tasks stop immediately | Cancellation is a cooperative signal; underlying libraries may not abort work | Design cancellable APIs and handle side effects safely |
| Each component keeps its own copy of state | Values can drift out of sync in time and produce inconsistent UI | Derive ViewModels from a single immutable snapshot |
| Having a scheduler means having FRP | Schedulers control execution threads, not value relationships over time | Distinguish model semantics from execution mechanisms |

## Reactive UI Design Principles

When modeling a UI with FRP thinking, determine:

1. Which values are current state that must be observed continuously?
2. Which events cause state to change?
3. Which display values can be derived from a single state snapshot?
4. Which asynchronous effects should be triggered by Events, and how do their outcomes feed back into the model?
5. If a new Event makes old results obsolete, what are the cancellation and stale-result detection policies?
6. Are dependent values rendered from the same consistent state?
7. Can the reducer be tested independently and the Event sequence tested with **StepVerifier**?

FRP helps describe a UI as a model of values and events changing over time. Asynchrony is an execution mechanism that can participate in that model, while Reactive Streams provides a protocol for transferring element sequences and controlling demand. When these three aspects are clearly separated, Java applications can organize UI state cleanly, manage I/O effects with control, and test each state transition.
