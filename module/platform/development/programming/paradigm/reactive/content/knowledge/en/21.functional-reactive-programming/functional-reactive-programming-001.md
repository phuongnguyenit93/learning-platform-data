# Functional Reactive Programming (FRP) and Its Relationship to Functional Programming

An application often has to react to data that changes over time: a sensor temperature rises, a user drags a slider, stock prices update, or a connection state transitions from online to offline. When written imperatively, each place that receives a change may have to manually update multiple variables, invoke multiple functions, and synchronize multiple components. Update steps easily become order-dependent and produce inconsistent state.

Functional Reactive Programming (FRP) describes time-varying data using values and event streams that can be combined through functional transformations. Instead of imperatively commanding each component to update, we describe the relationships between inputs and results. When an input changes, the system recomputes dependent values according to the declared model.

FRP combines two ideas: a model for reacting to changes over time and the program organization of functional programming. In the Java ecosystem, Reactor provides publishers such as Mono and Flux, along with operators for transforming and combining streams. Reactor supports many functional-style reactive programming patterns, but Reactive Streams and Reactor are not synonymous with the entirety of the classical FRP model. Understanding this boundary helps you choose the right tool and avoid attributing guarantees to a pipeline that it does not provide.

## 1. What Problem Does FRP Solve?

Consider a screen displaying a temperature alert. The screen has two independently changing inputs:

- A sensor continuously sends new temperature readings.
- An operator can change the alert threshold.

The alert result depends on both inputs. With an imperative approach, each handler may have to read the other variable, recompute the state, and update the UI. If another input such as maintenance mode is added, the number of places needing synchronization increases further. A handler might forget to update or read the state at an inappropriate moment, causing an incorrect display.

FRP encourages describing the relationship directly:

    alert = new_temperature > current_threshold

The two inputs are time-varying signals. The result is a signal derived from them. When the temperature or threshold changes, the expression is re-evaluated according to the chosen combination rules.

This model is useful when:

- Multiple independently changing inputs jointly affect a single result.
- Events, current state, and computations need to be combined.
- Pure business logic should be separated from I/O and UI updates.
- You need to describe a pipeline that can be tested with deterministic input data.
- You want to reduce manual management of state variables and interdependent callback chains.

FRP does not automatically solve every issue related to concurrency, ordering, persistence, or errors. Those properties still need to be defined in the source model and execution library.

## 2. Two Core Concepts: Event and Behavior

In common descriptions of FRP, two important kinds of signals are Event and Behavior. Naming and semantic details may vary across FRP libraries, but the following distinction is a useful foundation.

### 2.1. Event: occurrences at discrete points in time

An Event represents instances when something happens. An event stream may emit zero events, one event, or many events over time.

Examples:

- A user clicks a button.
- A sensor sends a message.
- An order is created.
- A timer emits a tick.

An Event is often described as a sequence of occurrences:

    Event<Click>
        click-1 ---- click-2 -------- click-3 ---->
        t1          t2               t3

There is no continuous event value existing between two emissions. Each emission is a distinct occurrence.

### 2.2. Behavior: a value that changes over time

A Behavior represents a value that can be observed at any point in its time domain. The value may remain constant over an interval and then change when new input arrives.

Examples:

- The current cursor position.
- The current temperature threshold.
- The current connection state.
- The current volume level.

A behavior can be visualized as:

    Behavior<Double>
        20.0 -------- 22.5 -------- 22.5 ----- 24.0 --->
        t0            t1            t2         t3

At any given time, a behavior has a current value. As time advances, that value can change.

### 2.3. Relationship between Event and Behavior

An Event describes changes or occurrences; a Behavior describes the value currently in effect at a given moment. An event can update a behavior. Conversely, a behavior can be sampled when an event occurs.

Examples:

- ThresholdChanged(30) is an event.
- currentThreshold is a behavior holding the threshold currently in effect.
- Each TemperatureReceived is an event.
- isOverLimit is a value derived from the new temperature and the current threshold.

Not every reactive library provides distinct Event and Behavior types. In Reactor, Flux<T> represents a sequence of discrete signals quite naturally. A stream emitting state updates can be used to model a behavior; however, Flux itself does not have the "value at every point in time" semantics of a Behavior in classical FRP.

## 3. Relationship to Functional Programming

Functional programming organizes programs around applying functions to values. Common characteristics include pure functions, immutable data, higher-order functions, and function composition.

FRP uses those characteristics to describe time-varying data:

| Functional Programming Idea | Usage in FRP |
|---|---|
| Pure functions | Describe how to compute new values from inputs |
| Immutable data | Represent state with new values instead of mutating shared variables |
| Higher-order functions | Accept or return signal transformations |
| Composition | Compose small transformations into a processing stream |
| Separating side effects | Keep I/O, logging, and system updates at appropriate boundaries |

### 3.1. Pure functions make results predictable

A pure function returns the same result given the same inputs and does not modify external state:

    record Temperature(double celsius) {}
    record Threshold(double celsius) {}

    boolean isOverLimit(
        Temperature temperature,
        Threshold threshold
    ) {
        return temperature.celsius() > threshold.celsius();
    }

The result of isOverLimit depends only on its two parameters. We can test the function without creating a publisher, network connection, or real clock.

Conversely, a function that reads a global variable or calls Instant.now() internally has a result that depends on the environment:

    // Depends on external state and invocation time.
    boolean isExpired(Instant deadline) {
        return Instant.now().isAfter(deadline);
    }

To make logic easier to test and compose, pass the current time as an input:

    boolean isExpired(Instant now, Instant deadline) {
        return now.isAfter(deadline);
    }

Time sources and I/O are obtained at the application boundary, and the values are then passed into pure functions.

### 3.2. Immutable data makes changes explicit

Instead of mutating a shared object across multiple callbacks, a new value can be created:

    record SensorState(
        String sensorId,
        double temperature,
        Instant observedAt
    ) {}

    SensorState withTemperature(
        SensorState previous,
        double newTemperature,
        Instant observedAt
    ) {
        return new SensorState(
            previous.sensorId(),
            newTemperature,
            observedAt
        );
    }

Each new state represents the result of a transformation. This makes testing, logging, and comparing states easier. For large datasets or specific performance requirements, mutable structures may be used within a controlled scope; however, mutable state should not be shared across subscriptions without explicit synchronization.

## 4. FRP Describes Relationships, Not Update Command Sequences

Suppose an application receives temperature readings and alert thresholds. An imperative approach might store currentTemperature, currentThreshold, and alertActive, and then update alertActive in both handlers.

A functional model describes the result in terms of all inputs:

    alertActive =
        temperature > threshold
        && !maintenanceMode

When an input changes, the result is recomputed using the same expression. There is no need to write one separate branch for "temperature changed" and another for "threshold changed" if the signal library already provides the appropriate combination operation.

In classical FRP, this expression is understood over time-varying Behaviors. With discrete event streams, the system must clearly specify when to re-evaluate: each time an input emits an event, when a tick occurs, or when sampling periodically.

## 5. Expressing Transformations with Reactor

Reactor provides Mono and Flux to represent asynchronous publishers:

- Mono<T> emits at most one element and terminates with complete or error.
- Flux<T> emits zero, one, or many elements and terminates with complete or error.

Operators such as map, filter, scan, flatMap, and combineLatest allow building transformations over those signals.

For example, normalizing and filtering a sensor stream:

    Flux<Temperature> validReadings =
        sensorClient.readings()
            .map(reading -> new Temperature(
                Math.round(reading.celsius() * 10.0) / 10.0
            ))
            .filter(reading ->
                Double.isFinite(reading.celsius())
            );

The map operation transforms each value, while filter keeps valid values. This is a functional way to transform an event sequence without mutating a shared collection.

### 5.1. Combining two changing streams with combineLatest

When a result depends on the latest value of two sources, Flux.combineLatest is an appropriate operator. It waits for each source to emit at least one element; thereafter, whenever a source emits a new value, the operator combines that value with the most recent value from the other source.

Sensor model example:

    record Reading(String sensorId, double celsius) {}
    record TemperatureLimit(double celsius) {}
    record Evaluation(Reading reading, TemperatureLimit limit) {}
    record Alert(String sensorId, double measured, double limit) {}

    Flux<Reading> readings = sensorClient.readings();
    Flux<TemperatureLimit> limits = settings.limitUpdates();

    Flux<Alert> alerts =
        Flux.combineLatest(
            readings,
            limits,
            Evaluation::new
        )
        .filter(evaluation ->
            evaluation.reading().celsius()
                > evaluation.limit().celsius()
        )
        .map(evaluation -> new Alert(
            evaluation.reading().sensorId(),
            evaluation.reading().celsius(),
            evaluation.limit().celsius()
        ));

When a new temperature arrives, it is compared against the latest limit. When the limit changes, the latest temperature is also re-evaluated against the new limit. This describes the relationship between updating streams without writing two handlers that mutate the same result variable.

combineLatest has its own semantics:

- Does not emit a result until every source has emitted at least one element.
- Each new signal from any source can produce a combined result.
- The combined values are the latest values the operator has observed from each source.
- It does not reconstruct source history and does not automatically sort by business timestamp.

If a source never emits its first element, the combined output will not start. If an initial value is needed, provide a source with an explicit initial value or model the initial state at the business layer.

### 5.2. Using scan to derive state from an event stream

An event stream can update state element by element. scan maintains an accumulator and emits the state value after each step:

    record CounterEvent(int delta) {}

    Flux<Integer> counts =
        counterEvents
            .scan(0, (current, event) ->
                current + event.delta()
            );

Each event produces a new counter state from the previous state. With the overload that takes an initial value, scan emits the initial state and then the states after each event; unlike reduce, which only emits the aggregated result when the source completes.

For sources that never complete, such as a live event stream, scan is suitable for representing a sequence of new states. If the source replays or has multiple subscribers, it is necessary to understand whether the source is cold or hot and how the accumulator is created per subscription.

## 6. What Style of FRP Does Reactor Support and Where Are Its Limits?

Reactor is designed around Reactive Streams: transmitting discrete, asynchronous signals with backpressure and a subscription lifecycle. This is a very useful foundation for building applications with functional and reactive thinking.

However, Flux<T> should not be treated directly as Behavior<T>:

| Aspect | Classical FRP | Reactor / Reactive Streams |
|---|---|---|
| Time model | Can describe continuous time-varying values and discrete events | Focuses on sequences of discrete signals |
| Current value | Behavior represents a value at a given point in time | Requires a clearly designed state source or update publisher |
| Events | Event represents occurrences | Flux<T> typically represents a sequence of elements |
| Flow control | Depends on the FRP system | Reactive Streams has request(n) and backpressure |
| Lifecycle | Depends on the FRP model | Subscription has complete, error, and cancellation |

Reactor fits asynchronous data streams in backends, network integration, event processing, and business pipelines. For problems requiring continuous signals, precise time synchronization, or specialized Behavior semantics, a dedicated FRP library or a custom domain abstraction may be needed.

## 7. Distinguishing FRP, Reactive Programming, and Reactive Streams

The three terms are related but refer to different aspects:

**Functional Reactive Programming** is a programming model that describes time-varying values and events using functional transformations. The focus is on declaratively expressing relationships between data and time.

**Reactive Programming** is an approach to organizing programs that react to data or events arriving over time. This term is broader, and not every reactive system uses a pure functional model or has Behavior/Event like FRP.

**Reactive Streams** is a protocol specification for asynchronous stream processing with backpressure between Publisher and Subscriber. It defines the Publisher, Subscriber, and Subscription components, signals, and demand rules. It is a data transport contract, not a full programming language or FRP model.

The relationship can be summarized as:

    Functional Programming
       |  pure functions, immutability, composition
       v
    FRP: describes time-varying values and events
       |
       | a reactive implementation may use
       v
    Reactive Programming
       |
       | may use the data transport contract
       v
    Reactive Streams: Publisher / Subscriber / backpressure

The diagram illustrates conceptual relationships, not a mandatory hierarchy. An application can use Reactive Streams without implementing classical FRP; an FRP system can also use a different execution mechanism.

## 8. Separating Pure Logic from Side Effects

A reactive pipeline typically has two kinds of work:

- Data transformations: normalization, computation, filtering, state combination.
- Side effects: HTTP calls, database writes, sending messages, updating metrics or UI.

Keep business transformations as pure functions whenever possible, and attach I/O at the necessary boundaries:

    BiFunction<Reading, TemperatureLimit, Evaluation> evaluate =
        Evaluation::new;

    Flux<Evaluation> evaluations =
        Flux.combineLatest(readings, limits, evaluate);

    Flux<Alert> alerts =
        evaluations
            .filter(result ->
                result.reading().celsius()
                    > result.limit().celsius()
            )
            .map(result -> toAlert(result));

In the example, each Evaluation is created from the current Reading and TemperatureLimit. Pass both inputs into the combination function rather than reading a shared mutable variable inside the function. Sending alerts can be attached with flatMap to keep side effects within the same pipeline:

    Flux<DeliveryReceipt> deliveries =
        alerts.flatMap(
            notificationClient::send,
            16
        );

Limiting concurrency controls how many sends happen simultaneously. Errors and cancellation of the sending publishers are managed within the pipeline instead of creating detached subscriptions via subscribe() inside computation functions.

## 9. Time Must Be Represented Explicitly

In FRP, "current value" has meaning relative to time. However, not all timestamps are of the same kind:

- Event time: the time the event occurred according to the source.
- Processing time: the time the pipeline processes the signal.
- Sampling time: the time a behavior is sampled.

If business logic needs to know the time, include the timestamp in the data or pass it as a parameter. Avoid calling a global clock inside pure functions.

Example:

    record PriceTick(
        String symbol,
        BigDecimal price,
        Instant occurredAt
    ) {}

    record PriceChange(
        String symbol,
        BigDecimal difference,
        Instant measuredAt
    ) {}

    Function<PriceTick, PriceChange> toChange(
        BigDecimal previousPrice,
        Instant measuredAt
    ) {
        return tick -> new PriceChange(
            tick.symbol(),
            tick.price().subtract(previousPrice),
            measuredAt
        );
    }

The function explicitly accepts previousPrice and measuredAt, so the result can be tested with fixed inputs. Obtaining the real time and finding the previous price belong to the orchestration layer or a stateful operator.

## 10. Backpressure and Event Sources

FRP focuses on signal models and relationships between values; Reactive Streams adds a demand contract for transferring element sequences. When using Reactor, a subscriber requests data via request(n), and the publisher adheres to not emitting beyond the granted demand.

However, an external event source may not support pausing, such as callbacks from hardware devices or UI libraries. In that case, the adapter needs a policy when events arrive faster than downstream can consume:

- Bounded buffer to absorb burst loads.
- Drop if some events can be discarded.
- Latest if only the most recent state is needed.
- Reject or signal overflow when no more items can be held.
- Offload to a durable broker if every event must be stored and processed later.

Do not confuse backpressure with changing FRP semantics. It regulates the number of elements flowing through a subscription; it does not decide which events are important or how time-varying values are computed.

## 11. Common Mistakes When Applying FRP Thinking

**Treating Event and Behavior as the same.** An Event is a discrete occurrence; a Behavior is a value in effect over time. Using the right concept helps determine when current state needs to be retained.

**Treating every Flux as a Behavior.** Flux emits a sequence of elements and does not inherently support sampling the current value at any point in time. If current state is needed, design an appropriate state source or replay mechanism.

**Putting side effects into transformation functions.** Functions that log, write to a database, or mutate external variables are hard to test and may run repeatedly on new subscriptions. Keep computations pure and attach I/O at clear boundaries.

**Using shared mutable variables as signal state.** Multiple subscribers may read or modify the same variable at different times. Use immutable data, per-subscription state, or a clearly designed synchronization mechanism.

**Assuming combineLatest orders by event time.** The operator combines the latest values in the order it observes signals, not by re-sorting by business timestamp.

**Failing to specify initial values.** combineLatest does not emit a result until every source has emitted its first element. If the business logic requires a default value, represent it explicitly.

**Confusing Reactive Streams with full FRP.** Reactive Streams defines a data transport protocol with backpressure. It does not specify full Behavior semantics, continuous time, or event-time windows.

## 12. Testing Functional Transformations

One benefit of functional organization is that business logic can be tested without starting a reactive runtime. For example:

    @Test
    void detectsTemperatureAboveLimit() {
        Temperature temperature = new Temperature(32.0);
        Threshold threshold = new Threshold(30.0);

        assertTrue(isOverLimit(temperature, threshold));
    }

Then test how publishers combine using StepVerifier:

    Flux<Alert> alerts =
        Flux.combineLatest(
            Flux.just(new Reading("sensor-1", 32.0)),
            Flux.just(new TemperatureLimit(30.0)),
            Evaluation::new
        )
        .filter(evaluation ->
            evaluation.reading().celsius()
                > evaluation.limit().celsius()
        )
        .map(evaluation -> new Alert(
            evaluation.reading().sensorId(),
            evaluation.reading().celsius(),
            evaluation.limit().celsius()
        ));

    StepVerifier.create(alerts)
        .expectNextMatches(alert ->
            alert.sensorId().equals("sensor-1")
                && alert.measured() == 32.0
                && alert.limit() == 30.0
        )
        .verifyComplete();

The test verifies the result of combining two sources. For long-lived streams or hot publishers, also test subscription order, initial values, cancellation, backpressure, and how errors or non-emitting sources are handled.

## 13. When to Use Which Approach?

| Problem | Suitable Approach |
|---|---|
| Computing a result from an input value | Pure function, map, or equivalent transformation |
| Reacting to a sequence of discrete events | Event stream, often represented by Flux |
| Combining the latest updates from multiple sources | combineLatest or an appropriate combination operator |
| Computing accumulated state from events | scan or stateful transformation |
| Obtaining at most one asynchronous result | Mono |
| Transporting data with backpressure | Publisher/Subscriber per Reactive Streams |
| Modeling continuous signals or specialized Behavior | FRP library or appropriate time abstraction |

There is no need to turn every piece of code into a reactive pipeline. A simple pure function is often the best choice for an independent calculation. Use publishers when data is genuinely emitted asynchronously, produces multiple elements over time, or needs to coordinate with reactive APIs.

## 14. FRP Design Checklist

When modeling a feature that reacts to changes, determine:

1. Which inputs are event occurrences and which inputs represent current state?
2. Which values does the result depend on?
3. When a source changes, at what point should the result be recomputed?
4. Are there initial values for each source?
5. Can the computation be written as pure functions using immutable data?
6. At which pipeline boundaries do side effects reside?
7. Are signal ordering, event time, and processing time confused anywhere?
8. Does the source support backpressure, or does it need buffer/drop/latest?
9. What policy handles publisher errors and cancellation?
10. Can the calculation be tested independently and the pipeline tested with StepVerifier?

FRP helps describe relationships among events, state, and results over time using composable transformations. Functional programming provides the tools to keep computations clear, minimize hidden state dependencies, and facilitate testing. In Java, Reactor supports this mindset through Mono, Flux, and stream-combining operators, while Reactive Streams adds a data transport contract with backpressure and cancellation. When these conceptual layers are properly distinguished, you can build reactive pipelines that remain easy to reason about while keeping time, state, and execution lifecycle under control.
