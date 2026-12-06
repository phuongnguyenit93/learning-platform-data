# Per-Subscription and Shared Publishers (Cold/Hot)

In reactive programming, a data source can create a dedicated stream for each subscriber, or emit the same event stream to multiple subscribers. These two patterns are commonly called a **cold publisher** and a **hot publisher**. Choosing the right publisher model directly affects how many requests are sent over RSocket, when users receive events, how connections are canceled, and how the system handles backpressure.

In this lesson, we use Reactor to clarify publisher lifecycles and then apply them to RSocket interactions such as request-response and request-stream. Examples focus on Java and Spring RSocket.

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between cold and hot publishers based on subscription lifecycle.
- Identify code that creates cold publishers, hot publishers, and shared publishers.
- Choose among **share**, **publish**, **replay**, and **cache** according to stream requirements.
- Predict the impact of multiple subscribers on RSocket requests, backpressure, and stream cancellation.
- Build a hot event source using **Sinks.Many** and handle emission results.

## 1. Publishers and Subscriptions

Reactive Streams models asynchronous data using three primary roles:

- **Publisher** emits **onNext**, **onError**, or **onComplete** signals.
- **Subscriber** subscribes to receive signals and requests how many elements it can process via **request(n)**.
- **Subscription** links both sides, allowing the subscriber to request more data or stop receiving data with **cancel()**.

In Reactor, **Mono<T>** represents at most one element and **Flux<T>** represents zero, one, or many elements. Both are publishers. The **Mono** or **Flux** type itself does not determine whether a source is cold or hot; that depends on how the publisher creates and distributes signals.

A reactive pipeline typically goes through two moments:

1. **Assembly time**: the program declares the publisher and wires operators into a pipeline.
2. **Subscription time**: a subscriber calls **subscribe**; the publisher starts executing or connecting to the data source according to its semantics.

The difference between cold and hot becomes clear at subscription time: whether a new subscriber receives an independent execution or joins an already shared event source.

## 2. Cold Publishers: Each Subscriber Gets Its Own Execution

A cold publisher generally starts generating data only when there is a subscriber. Each subscription creates an independent execution. A second subscriber does not resume from where the first subscriber read; it starts a fresh run.

Simple example:

~~~java
Flux<Integer> numbers = Flux.range(1, 3);

numbers.subscribe(value -> System.out.println("A: " + value));
numbers.subscribe(value -> System.out.println("B: " + value));
~~~

Both A and B receive **1, 2, 3**. Each subscription runs through its own **Flux.range** source.

An example that makes re-execution clearer:

~~~java
Mono<String> quote = Mono.fromCallable(() -> {
    System.out.println("Calling quote service");
    return pricingService.fetchQuote("ACME");
});

quote.subscribe(value -> System.out.println("A: " + value));
quote.subscribe(value -> System.out.println("B: " + value));
~~~

The quote-fetching function is called once per subscription. Thus, two subscribers may receive different results if data in the service changes between calls.

### 2.1. Distinguishing Eager Value Creation from Creation at Subscribe Time

Not every expression creating a **Mono** defers work until subscription:

~~~java
// fetchQuote is called immediately when this line executes.
Mono<Quote> eager = Mono.just(pricingService.fetchQuote("ACME"));

// fetchQuote is called for each subscription.
Mono<Quote> deferred =
        Mono.fromCallable(() -> pricingService.fetchQuote("ACME"));
~~~

**Mono.just(value)** takes a value that has already been computed. If the service call sits inside the argument of **just**, that call happens at assembly time. **fromCallable** defers invoking the function until subscription and invokes it again for subsequent subscriptions.

For another publisher that must be created fresh per subscriber, use **defer**:

~~~java
Mono<Quote> quote = Mono.defer(() ->
        pricingService.fetchQuoteReactive("ACME")
);
~~~

**defer** invokes the supplier on subscription and uses the publisher returned by that supplier. This is useful when you need to build a request, read current configuration, or initialize resources per subscriber.

### 2.2. Cold Publishers in RSocket

For a request-response interaction, applications usually want each subscriber to execute an independent request. That intent can be expressed clearly with **defer**:

~~~java
Mono<Quote> quote = Mono.defer(() ->
        requester
                .route("pricing.quote")
                .data(new QuoteRequest("ACME"))
                .retrieveMono(Quote.class)
);
~~~

Each subscription to **quote** creates a separate request execution. This fits when each caller needs its own result, or when requests have distinct input data and access permissions.

Similarly, a request-stream can be created per subscriber:

~~~java
Flux<PriceTick> prices = Flux.defer(() ->
        requester
                .route("market.prices")
                .retrieveFlux(PriceTick.class)
);
~~~

Two subscribers to **prices** can create two separate RSocket request-streams. Each stream has its own subscription, data demand, and cancellation lifecycle. This is appropriate when each client needs an independent stream session.

## 3. Hot Publishers: Multiple Subscribers Observe the Same Event Source

A hot publisher distributes signals from an active source. Subscribers observe that shared source instead of each subscriber triggering an independent execution. The source may receive events from sensors, message brokers, callbacks, price aggregators, or another RSocket stream.

A late-arriving subscriber normally receives only signals emitted after the moment it subscribes. Previously emitted signals are not automatically replayed unless the publisher has a storage and replay mechanism.

For example, a sink emitting price events:

~~~java
Sinks.Many<PriceTick> priceSink =
        Sinks.many().multicast().onBackpressureBuffer();

Flux<PriceTick> livePrices = priceSink.asFlux();

livePrices.subscribe(tick -> System.out.println("A: " + tick));
livePrices.subscribe(tick -> System.out.println("B: " + tick));

priceSink.tryEmitNext(new PriceTick("ACME", 101.25));
~~~

Both A and B receive events emitted after both have subscribed. The sink has only one event source; it does not re-invoke price-generation logic per subscriber.

**Sinks.Many** is the API for pushing signals into a publisher. **asFlux()** provides a **Flux** view for subscribers. With a multicast sink, current subscribers receive the same new events. Subscribers joining later do not automatically receive full history.

### 3.1. Checking Emission Results

Do not ignore the result of **tryEmitNext**. Emission can fail, such as when the sink has already terminated, its buffer is full, or concurrent emission conflicts occur:

~~~java
Sinks.EmitResult result =
        priceSink.tryEmitNext(new PriceTick("ACME", 101.25));

if (result.isFailure()) {
    log.warn("Could not emit PriceTick: {}", result);
}
~~~

If multiple threads emit concurrently, choose a conflict-handling approach suited to the data source. You can serialize emission operations, inspect **EmitResult**, or use **emitNext** with a well-designed failure handler. Do not treat calling a sink as an operation that always succeeds.

### 3.2. Late Subscribers and Replay

A hot publisher does not imply history storage. If a dashboard opens after the source has already emitted many events, the dashboard may see only new data. When business requirements call for a portion of the most recent history, replay can be used:

~~~java
Sinks.Many<PriceTick> recentPriceSink =
        Sinks.many().replay().limit(20);

Flux<PriceTick> recentPrices = recentPriceSink.asFlux();
~~~

A replay sink retains at most the 20 most recent signals so new subscribers can receive them. Choose the limit based on memory capacity, emission frequency, and business needs. Retaining the entire history of an unbounded stream can cause memory to grow continuously.

## 4. Turning a Cold Source into a Shared Source in Reactor

A cold publisher can be shared using multicast operators. Multiple subscribers then share a single subscription to the upstream source.

### 4.1. **share()**

**share()** is a concise option for sharing a source among active subscribers. The upstream source is connected when the first subscriber arrives; when the last subscriber cancels, the upstream connection is canceled. For a long-lived RSocket stream, this means multiple components in the same application can share one request-stream.

~~~java
Flux<PriceTick> sharedPrices = prices.share();

Disposable dashboard = sharedPrices.subscribe(this::updateDashboard);
Disposable alerting = sharedPrices.subscribe(this::checkAlert);
~~~

When dashboard and alerting are both subscribed while the stream is active, they receive signals from the same upstream subscription. If both cancel and no subscribers remain, **share()** cancels upstream. A new group of subscribers can cause the source to be subscribed to again.

**share()** does not replay data emitted before a subscriber joined. If dashboard subscribes after alerting, dashboard receives only subsequent signals emitted after it joins.

### 4.2. **publish()** and **ConnectableFlux**

**publish()** creates a **ConnectableFlux**. This publisher lets the application decide when to connect to the source:

~~~java
ConnectableFlux<PriceTick> connectable = prices.publish();

connectable.subscribe(this::updateDashboard);
connectable.subscribe(this::checkAlert);

// Start the subscription to the upstream source after registering consumers.
connectable.connect();
~~~

This approach is useful when you need to register a group of consumers before starting to receive data. If you forget to call **connect()**, the upstream source will not be connected.

You can connect automatically after a specified number of subscribers:

~~~java
Flux<PriceTick> sharedAfterTwoSubscribers =
        prices.publish().autoConnect(2);
~~~

**autoConnect(2)** connects once two subscribers are present. The connection stays active according to **autoConnect** policy; it does not automatically disconnect simply because the subscriber count drops back to zero.

### 4.3. **refCount()**

**refCount(n)** connects once at least **n** subscribers are present and cancels the connection when the subscriber count drops below the threshold. For example:

~~~java
Flux<PriceTick> sharedWhenObserved =
        prices.publish().refCount(1);
~~~

With a threshold of one, common behavior matches **share()**: start when the first subscriber arrives and disconnect when the last subscriber leaves. Some overloads of **refCount** allow specifying a grace period before disconnecting, useful when subscribers may leave and return briefly.

### 4.4. Comparing Common Options

| Mechanism | When It Connects to Source | Data for Late Subscribers | Connection Lifecycle |
|---|---|---|---|
| Cold publisher | On every subscribe | Starts a fresh run | Each subscription is independent |
| **share()** | First subscriber | Signals only from time of joining | Disconnects when last subscriber cancels |
| **publish().connect()** | When connect() is called | Signals only from time of joining | Actively managed by application |
| **publish().autoConnect(n)** | When n subscribers arrive | Signals only from time of joining | Auto-connects; does not auto-disconnect based on subscriber count |
| **publish().refCount(n)** | When n subscribers arrive | Signals only from time of joining | Disconnects when subscriber count drops below threshold |
| **replay(n)** | When connected per chosen policy | Can replay up to the n most recent signals | Depends on connection and management |
| **cache()** | When first subscriber subscribes | Replays cached signals | Cache retains data per config; use caution with unbounded streams |

**cache()** typically fits finite results that need reuse. With an unbounded event stream, an unbounded cache can hold too much data and keep the source active longer than intended. Choose history limits or a replay mechanism with an explicit lifecycle.

## 5. Applying This to a Realtime Price Stream over RSocket

Suppose a service provides market prices via the **market.prices** route. A dashboard, an alerting component, and a data recorder all need to read prices.

### 5.1. Each Consumer Creates Its Own Request-Stream

~~~java
Flux<PriceTick> pricesPerSubscriber = Flux.defer(() ->
        requester
                .route("market.prices")
                .retrieveFlux(PriceTick.class)
);

Disposable dashboard =
        pricesPerSubscriber.subscribe(this::updateDashboard);

Disposable alerting =
        pricesPerSubscriber.subscribe(this::checkAlert);
~~~

Each subscriber creates its own request-stream. This works well when consumers have separate filters, metadata, access permissions, or backpressure demands. On the other hand, the server may have to serve more streams and perform more upstream work.

### 5.2. Sharing One Request-Stream Within the Same Application

If consumers need the same dataset and share the same access policy, the stream can be shared:

~~~java
Flux<PriceTick> upstreamPrices = Flux.defer(() ->
        requester
                .route("market.prices")
                .retrieveFlux(PriceTick.class)
);

Flux<PriceTick> sharedPrices = upstreamPrices.share();

Disposable dashboard =
        sharedPrices.subscribe(this::updateDashboard);

Disposable alerting =
        sharedPrices.subscribe(this::checkAlert);
~~~

While both consumers are active, they observe the same upstream request-stream. This can reduce requests to the RSocket server and avoid creating duplicate read sources. When the last consumer cancels its subscription, **share()** cancels upstream; if a new consumer arrives later, the publisher can open a new request-stream.

Share only when consumers can genuinely share one source. If each user needs data filtered by account, tenant, or permissions, create separate sources or apply filtering and authorization checks before distribution. A hot stream shared across the wrong scope can leak data between users.

### 5.3. Emitting a Hot Source from an RSocket Endpoint

On the server side, an internal event source can be exposed to multiple clients through a request-stream endpoint:

~~~java
@Controller
public class MarketController {

    private final Sinks.Many<PriceTick> priceSink =
            Sinks.many().multicast().onBackpressureBuffer();

    @MessageMapping("market.prices")
    public Flux<PriceTick> prices() {
        return priceSink.asFlux();
    }

    public void publish(PriceTick tick) {
        Sinks.EmitResult result = priceSink.tryEmitNext(tick);
        if (result.isFailure()) {
            log.warn("Failed to emit tick: {}", result);
        }
    }
}
~~~

Each client subscribing to the **market.prices** route becomes a subscriber to the same sink. Currently subscribed clients receive new ticks from that source. Clients connecting late do not automatically receive all older ticks because this is a multicast sink without replay.

This is only an example of wiring a hot source to an endpoint. In real applications, clearly define who is allowed to subscribe, what data may be emitted to each client, how the sink is closed when the application shuts down, and how to handle consumers that cannot keep up with the emission rate.

## 6. Backpressure When Sharing a Source

Reactive Streams allows a subscriber to request the number of elements it is ready to process. With a cold publisher, each subscription has its own demand flow. With a shared hot source, the emitter may keep receiving events while one or more subscribers process slowly.

When feeding hot data into an RSocket request-stream, decide the policy explicitly when a consumer falls behind:

- **Keep every event**: use a bounded buffer and define behavior when full. This fits when every event matters, but capacity and overflow policy must be calculated.
- **Need only the latest state**: use a latest strategy to skip stale values when a consumer is slow. Fits UI screens showing current status.
- **Allow dropping events**: use drop when losing events does not affect business correctness, such as certain telemetry samples.
- **Isolate consumers**: if a dashboard and a recorder have different requirements, consider separate subscriptions or pipelines so one consumer does not affect the other.

Do not use an unbounded buffer as a default solution. If the emission rate stays higher than the processing rate, the queue grows continuously and eventually causes memory pressure. Measure emission rate, consumption rate, latency, and overflow counts in an environment close to production.

RSocket has flow control for stream-based interactions. When an application exposes a publisher as a request-stream, receiver-side demand affects how much data is requested over the stream. When multiple subscribers share one upstream, understand how the multicast operator coordinates demand and buffers; never assume each subscriber always gets an independent upstream copy.

## 7. Choosing Cold or Hot Based on Requirements

| Requirement | Recommended Choice | Reason |
|---|---|---|
| Every read must call a service and get fresh results | Cold (**defer**, **fromCallable**, request publisher) | Each subscription gets its own execution |
| Each client needs an independent RSocket stream | Cold | Each client has its own lifecycle and demand |
| Multiple consumers in one process need the same stream | **share()** or **publish().refCount(...)** | Shares a single upstream subscription |
| Need to register consumers before starting the source | **publish()** then **connect()** | Actively controls connection timing |
| Need a minimum number of consumers before starting the source | **autoConnect(n)** or **refCount(n)** | Waits for subscriber threshold |
| New subscribers need to see recent events | Bounded replay | Replays stored history |
| Finite results need to be reused | **cache()** with care | Caches signals for subsequent subscribers |
| Each tenant or user has isolated data | Dedicated source or authorized pipeline | Prevents accidentally sharing data across security boundaries |

Before choosing an operator, answer four questions:

1. Does a new subscriber need to trigger a new request?
2. Does a late subscriber need to receive old data?
3. When the last subscriber leaves, should the upstream source stop?
4. When a consumer processes slowly, must the system keep, drop, or isolate data?

These answers determine most of the cold/hot design and backpressure policy.

## 8. Common Design Mistakes

### Calling a Service Directly Inside **Mono.just**

Placing a call with side effects inside **Mono.just** executes that call at assembly time. Use **fromCallable** or **defer** if the work must run at subscription time.

### Assuming **Flux** Is Always Cold

**Flux** is only a multi-element publisher type. It can be cold, hot, or a multicast view from another publisher. Inspect how the source is created and which operators are applied.

### Using **share()** Expecting Late Subscribers to Receive History

**share()** distributes signals while subscribers are concurrently subscribed. It is not a history store. If old data is needed, choose bounded replay or query history from an appropriate store.

### Caching an Unbounded Stream

Caching all signals of a non-terminating stream can grow memory without bound and keep the source active longer than expected. Use history limits, TTL, or a controlled storage mechanism.

### Sharing a Stream Before Defining Authorization Scope

A hot publisher shared across multiple clients can emit the same data to all subscribers. Authentication and per-user or per-tenant filtering must be designed before the multicast point.

### Failing to Manage Subscriptions

Long-lived subscriptions must be retained and canceled along the proper lifecycle. When a component stops, cancel the corresponding **Disposable** or let the framework manage the lifecycle. Otherwise, a consumer that left the screen may continue receiving data and holding resources.

## 9. Summary

A cold publisher creates an independent execution for each subscription. It is usually the right choice for request-response and request-stream interactions where each client needs its own lifecycle. A hot publisher distributes signals from a shared source; it fits realtime events and consumers needing the same data. Reactor provides **share**, **publish**, **autoConnect**, **refCount**, **replay**, and **cache** to control connection and replay behavior. When using them with RSocket, design stream count, cancellation lifecycle, backpressure, replay, and data security scope together.
