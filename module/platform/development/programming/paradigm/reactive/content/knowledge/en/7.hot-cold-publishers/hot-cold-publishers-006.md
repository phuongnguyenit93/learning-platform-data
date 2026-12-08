# Hot and Cold Publishers

## Replay, Caching, and Retention Limits

With a Publisher, a late-subscribing subscriber may need to see a portion of data emitted earlier. For example, a newly opened dashboard needs to receive the last few updates to build its initial state; another service needs to read an already executed query result again; or an event stream needs to keep a short data window so new consumers do not start from an empty state.

Replay allows a publisher to resend stored signals to later subscribers. Caching combines sharing a source with retaining signals so subsequent subscriptions can reuse the data. In Project Reactor, APIs such as **replay**, **cache**, and **share** have different semantics regarding connection timing, retained history, and source lifecycle. Choosing the right retention policy balances consumer experience, data freshness, and memory limits.

### 1. Why Is Data Replay Needed?

A hot publisher can emit independently of individual subscribers. If a subscriber subscribes after the source has emitted some events, that subscriber typically receives only new events from subscription time onward. This suits consumers that care only about future data, but is insufficient for consumers needing the latest state to initialize.

For example, a price stream has emitted updates 100, 101, and 102. The first subscriber received all three. If a second subscriber subscribes after price 102 was emitted, it may receive only the next value 103. If the UI needs to display the most recent price immediately, waiting for the next update can make data appear missing.

Replay solves this by retaining a portion of history. Late subscribers can receive stored elements before continuing to receive new data. How much history to retain depends on the purpose:

- One or a few most recent values to construct initial state.
- A fixed number of events to support late-arriving consumers.
- Events within a time window to maintain a recent sliding window.
- The entire result of a finite task to avoid repeating expensive work.

Not every stream needs replay. If older data is no longer meaningful or can be queried from a primary data store, emitting only new events may be simpler and more resource-efficient.

### 2. Replay in Project Reactor

The **replay()** operator on a Flux creates a **ConnectableFlux** capable of storing and replaying emitted signals. Subscribers can be subscribed beforehand, and then **connect()** is explicitly called to start the source:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.ConnectableFlux;
import reactor.core.publisher.Flux;

ConnectableFlux<Integer> replayed =
    Flux.range(1, 5).replay(2);

replayed.subscribe(value -> System.out.println("A: " + value));

Disposable connection = replayed.connect();

// The source has finished emitting; subscriber B receives the last two elements.
replayed.subscribe(value -> System.out.println("B: " + value));
~~~

With a history limit of two elements, subscriber A receives values 1 through 5. When subscriber B subscribes after the source completes, it receives the last two values, 4 and 5, followed by the completion signal. The object returned from **connect()** lets you manage the source connection.

Replay can also be configured by time:

~~~java
import java.time.Duration;

import reactor.core.publisher.ConnectableFlux;

ConnectableFlux<PriceUpdate> recentPrices =
    priceFeed.liveUpdates()
        .replay(100, Duration.ofMinutes(2));
~~~

This example retains at most 100 updates within a two-minute window. New subscribers receive only elements still within the retention bounds, then continue receiving new data if the source is still active. Count limits and time limits complement each other: the count limit prevents the window from growing too large during bursty emission; the time limit prevents stale data from lingering when emissions are sparse.

The **replay** overloads support count limits, time windows, or both. Because this produces a **ConnectableFlux**, decide how to connect: call **connect()** manually, use **autoConnect(n)** to connect after enough subscribers attach, or use **refCount(n)** to manage connection by active subscriber count.

### 3. Cache: Sharing a Source and Storing Signals

**cache()** turns a Flux into a hot source with history retention. The first subscriber activates the source; subsequent subscribers can receive the cached signals. Unlike **replay()**, basic usage of **cache()** does not require calling **connect()** manually.

~~~java
Flux<Product> products =
    productRepository.findFeaturedProducts()
        .cache();

products.subscribe(this::renderCatalog);
products.subscribe(this::updateRecommendationPanel);
~~~

If the source publisher is cold, the first subscription triggers reading the data. Subsequent subscribers reuse the cached signals rather than creating a new upstream read. This is useful when data is finite, changes infrequently, and multiple components need the same result.

By default, **cache()** retains unbounded history for the lifetime of the publisher and replays the terminal signal as well. For a finite stream, that can be appropriate. For an infinite event stream, every new element continues to be retained, causing memory to grow over time. Therefore, do not use unbounded cache for long-lived or high-rate sources without an explicit retention policy.

### 4. Bounding Cache by Element Count

The **cache(history)** overload limits the number of elements retained for replay:

~~~java
Flux<OrderEvent> recentOrderEvents =
    orderEventSource.events()
        .cache(200);
~~~

The publisher retains at most the 200 most recent historical elements for later subscribers. This is suitable when a count-based window is needed, such as displaying the last 200 events in a monitoring screen.

A count limit does not guarantee an absolute memory limit. An element may contain a tiny payload or a large object with deeply nested data. If element size varies widely, 200 items can still occupy substantial memory. In that case, consider bounding payload size, moving to external storage, or caching only trimmed data.

### 5. Bounding Cache by Time-to-Live

The **cache(ttl)** overload sets a time-to-live for stored signals:

~~~java
Flux<PriceUpdate> priceWindow =
    priceFeed.liveUpdates()
        .cache(Duration.ofMinutes(3));
~~~

Updates are retained only within the configured time window. Late subscribers do not receive signals whose retention period has expired. This is helpful when old data loses value after a period, such as recent monitoring status or temporary results.

A TTL-only limit can still retain many elements if the source emits thousands of events within that period. When emission rate fluctuates, consider bounding both count and duration simultaneously:

~~~java
Flux<OrderEvent> boundedRecentEvents =
    orderEventSource.events()
        .cache(500, Duration.ofMinutes(10));
~~~

This example sets two limits: at most 500 historical elements and a maximum retention duration of ten minutes. Check the overload suitable for the project's Reactor version and define policies for terminal signals as well. TTL caches also have expiration and source-reload rules; understand the exact behavior of the overload in use before relying on it for business data.

### 6. Caching Terminal Signals and Errors

Cache in Reactor stores the source's terminal signal, not just data elements. Thus, if the source completes, a later subscriber can receive the still-retained elements along with the completion signal. If the source terminates with an error, that error can also be replayed to subsequent subscribers.

For example:

~~~java
Mono<Configuration> configuration =
    configurationClient.fetch()
        .cache();
~~~

With **Mono**, cache can store a value, an empty state, or an error. If the first call fails and the error is cached, subsequent subscribers may receive the stored error instead of automatically calling the service again. This is why you must decide explicitly whether errors should be cached and for how long.

Placement of recovery and cache operators changes behavior:

~~~java
Mono<Configuration> recoveredThenCached =
    configurationClient.fetch()
        .onErrorResume(error -> loadFallbackConfiguration())
        .cache();

Mono<Configuration> cachedThenRetried =
    configurationClient.fetch()
        .cache()
        .retry(2);
~~~

In the first pipeline, errors fall back to the alternative source before signals are cached. Subscribers can receive the stored fallback configuration. In the second pipeline, an upstream error may already be cached; downstream retry resubscribes to the cache and can receive the same stored error rather than re-executing the original request. If the goal is to retry the source operation before storing the final outcome, place **retry** before **cache**:

~~~java
Mono<Configuration> retriedThenCached =
    configurationClient.fetch()
        .retry(2)
        .cache();
~~~

Retries still need bounds and safe repeatability. Cache does not replace retry strategies, fallbacks, or business error handling.

### 7. Distinguishing `share`, `replay`, and `cache`

These three operators are commonly used to share publishers, but their history policies differ:

| Mechanism | Source Connection | Late Subscribers | Retained History |
| --- | --- | --- | --- |
| **share()** | Auto-connects when subscribers attach | Receive new data while sharing remains active | Does not replay already emitted elements |
| **replay(n)** | Connects via **connect()**, **autoConnect**, or **refCount** | Replay up to `n` most recent retained elements | Can be bounded by count and/or time |
| **cache(n)** | First subscriber activates the source | Replay cached history | Bounded by count |
| **cache(ttl)** | First subscriber activates the source | Replay signals still within TTL | Bounded by time |
| **cache(n, ttl)** | First subscriber activates the source | Replay elements within both limits | Bounded by count and time |

**share()** fits when active subscribers need to share a source and do not need history. **replay()** fits when you want to control connection timing and replay policy. **cache()** fits when you want the source to start automatically on the first subscriber and retain results for subsequent subscriptions.

Do not choose cache solely to avoid calling the source multiple times without examining data freshness. If data changes frequently, a cache without TTL can return stale data indefinitely. Conversely, an overly short TTL can cause frequent source calls and increase system load.

### 8. Estimating Retention Limits and Memory Budget

Limiting element count is a simple control, but memory should be estimated from actual data sizes. A rough estimate:

\[
\text{Cache memory}
\approx
\text{Retained element count}
\times
\text{Average size per element}
\]

If 500 elements are retained and each averages 8 KB, the payload alone is roughly 4 MB, excluding object overhead, storage structures, references, and other buffers in the pipeline. If each element holds a reference to a large object graph, the actual cost can be significantly higher.

For TTL-based cache, estimate the emission rate:

\[
\text{Elements in window}
\approx
\text{Emission rate per second}
\times
\text{TTL in seconds}
\]

If a source emits an average of 300 events per second and the TTL is 120 seconds, the window can hold about 36,000 events. A seemingly short TTL can still create a large cache when the source emits densely. Combining a count limit helps guard against traffic spikes.

### 9. In-Memory Cache Is Not Durable Storage

Reactor's cache lives in process memory. When the application restarts, cached data is lost. It does not replace a database, event store, message broker with retention, or storage used for crash recovery.

For data that must be replayed across deployments, multiple instances, or process restarts, use durable storage and appropriate offsets/sequence numbers. Local caching can supplement it to reduce repeated queries, though each instance may have its own cache and expiration timing. If multiple instances serve the same data, consider consistency and invalidation strategies.

Additionally, sensitive data must be retained only within permitted scope and duration. Do not cache personal information or authentication data longer than actually necessary. Limiting TTL, count, and payload size reduces both memory cost and the exposure of data held in process.

### 10. Testing Replay and History Limits

You can use **StepVerifier** to verify that a late subscriber receives the exact number of most recent elements:

~~~java
import reactor.core.publisher.ConnectableFlux;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

ConnectableFlux<Integer> replayed =
    Flux.range(1, 5).replay(2);

replayed.connect();

StepVerifier.create(replayed)
    .expectNext(4, 5)
    .verifyComplete();
~~~

The source emitted and completed before StepVerifier subscribed. Replay retains the last two elements, so the new subscriber receives 4 and 5 and then receives the completion signal.

With cache, you can verify that a cold source is subscribed only once across subscribers sharing the cache:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicInteger subscriptions = new AtomicInteger();

Flux<Integer> cached =
    Flux.defer(() -> {
        subscriptions.incrementAndGet();
        return Flux.range(1, 3);
    }).cache(2);

StepVerifier.create(cached)
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(cached)
    .expectNext(2, 3)
    .verifyComplete();

assertEquals(1, subscriptions.get());
~~~

The first subscriber receives all three elements. The second subscriber receives the last two elements according to the history limit. The counter verifies that the source was subscribed only once during this cache's lifecycle. In real tests, place imports and assertions matching the JUnit version in use.

For TTL, use Reactor's virtual time tools to test expiration without waiting in real time. Tests should verify replayed elements, terminal signals, cache expiration timing, and whether the source is resubscribed according to the chosen overload.

### 11. Choosing a Replay and Cache Policy

Before adding replay or cache, answer:

- How many historical elements do late subscribers need to receive?
- How long does old data remain useful?
- Is the source finite or continuously emitting?
- Should completion or error signals be replayed?
- When the cache expires, how should the source be reloaded?
- What memory budget do the emission rate and element size imply?
- Do multiple instances need to share history and cache state?
- Is there sensitive data whose retention duration must be restricted?

For a finite lookup result, **Mono.cache(Duration)** can reduce repeated calls over a short window. For a long-running event stream, **replay(history, ttl)** or **cache(history, ttl)** maintains a bounded window. For consumers needing only new data, **share()** may suffice. When history must be recovered after a process stops, use durable storage instead of in-memory cache.

In the REACTIVE_PROGRAMMING module, understanding replay and retention bounds helps distinguish hot/cold publisher lifecycles, control subscription counts, and manage resources. A retention policy should be treated as part of the data contract: it determines what late subscribers see, how long data lives, and when the source is re-executed.
