# Unintended Caching or Sharing Alters Lifecycle and Data

In the `REACTIVE_PROGRAMMING` module, we learn to process asynchronous event streams under the Publisher–Subscriber contract and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A common design mistake is adding `cache` or `share` to a pipeline merely to reduce upstream calls, without examining how it changes subscription lifecycles, replayed data, cancellation, and context scoping.

Caching and sharing operators are not mere performance optimizations. They can turn a cold source into a hot or shared source, change how many times upstream executes, retain stale values, retain errors or empty signals, expose one subscriber's data to later subscribers, and keep work running after a subscriber cancels. If the source depends on tenant, user, permissions, or request context, sharing across the wrong boundary can even leak data between requests.

This lesson distinguishes `cache`, `replay`, and `share` in Reactor, highlights common pitfalls, and shows how to test lifecycles to select the right policy.

## 1. Cold and Hot Sources Have Different Lifecycles

A cold Publisher typically creates or executes work for each subscription. For example:

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<String> source = Mono.fromSupplier(() ->
    "result-" + calls.incrementAndGet()
);
~~~

Two independent subscribers can trigger the supplier twice and receive two different results. Each subscription has its own lifecycle.

By contrast, a hot source can emit data independently of any specific subscriber. Late subscribers may miss previously emitted elements unless the source has a retention and replay policy. An event bus or sensor callback is a typical example.

| Characteristic | Cold Publisher | Hot/Shared Publisher |
|---|---|---|
| When does the source run? | Typically when each subscriber subscribes | Can run independently or when the first subscriber arrives |
| Multiple subscribers | May run a separate source per subscriber | May share a single upstream subscription |
| Late subscriber | Usually starts a new execution | Receives only elements from the time it joins, unless replay/cache is configured |
| Cancellation | Cancelling the subscription usually cancels its work if the source supports it | One subscriber cancelling may not stop upstream if other subscribers remain or the source is cached |
| Example | Reactive query created per subscription | `Sinks`, shared event streams, `cache`/`replay` |

Cold vs. hot is a property of subscription behavior, not merely the `Mono` or `Flux` type name. A `Flux` can be created cold and converted into a shared source via `share` or `cache`.

## 2. cache() Changes Upstream Execution Count

For `Mono`, `cache()` stores the terminal signal of the first execution and replays that signal to subsequent subscribers. The stored signal may be a value, an empty completion, or an error:

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<String> cached = Mono.fromSupplier(() ->
    "loaded-" + calls.incrementAndGet()
).cache();
~~~

The first subscriber triggers the source. Later subscribers receive the cached result instead of executing the supplier again. This can be desirable for shared data that is stable within a cache scope, yet buggy if each request is still expected to perform an independent read.

For example, a service method returning the same cached `Mono`:

~~~java
class ProfileService {
    private final Mono<Profile> profile;

    ProfileService(ProfileRepository repository) {
        this.profile = repository.loadDefaultProfile().cache();
    }

    Mono<Profile> load() {
        return profile;
    }
}
~~~

If `profile` is genuinely shared configuration that changes infrequently and has a clear lifecycle policy, caching may fit. If the repository method actually needs a user ID or tenant ID, keeping a cached `Mono` on a singleton service will cause requests to share the first result.

Remember: `cache()` stores the source's signal; it does not understand business expiration, which users are authorized to read the data, or when refreshes are needed.

## 3. Flux.cache() Can Retain Large History

For `Flux`, `cache` can replay stored elements to late subscribers. Using unbounded `cache` on a long-lived source can cause retained history to grow forever:

~~~java
Flux<Event> allEvents = eventSource.events().cache();
~~~

If the source emits continuously, every element retained can increase memory consumption over time. New subscribers may also have to consume a large backlog before catching up to live elements.

If only a recent slice of history is needed, bound the element count:

~~~java
Flux<Event> recentEvents = eventSource.events().cache(100);
~~~

Late subscribers receive up to the configured history followed by subsequent elements. Bounding by element count does not equal bounding by bytes: 100 small events and 100 events with huge payloads have very different memory footprints.

Some overloads support a TTL or combined history and TTL. Choose the right overload for your project's Reactor version and inspect its actual retention policy. TTL limits storage duration per operator semantics; it does not replace invalidation on business changes or payload-size control.

## 4. Distinguishing cache, replay, and share

These three operator families serve related goals with distinct semantics:

| Operator | Primary Behavior | Late Subscriber |
|---|---|---|
| `cache()` | Runs source and stores signals to replay per cache policy | Receives stored signals; with `Flux` may receive history |
| `replay(...)` | Shares source and retains history within replay limits | Receives retained history followed by new data |
| `share()` | Shares one upstream subscription among co-active subscribers; no history replay | Typically receives only elements emitted after joining |

Examples:

~~~java
Flux<Event> cachedHistory = source.cache(50);

Flux<Event> sharedLive = source.share();

Flux<Event> replayLatest = source.replay(1).refCount(1);
~~~

`cache(50)` retains up to 50 historical elements for late subscribers. `share()` focuses on sharing an active stream without storing history for latecomers. `replay(1).refCount(1)` shares the source and retains the latest element per replay policy over the connection's lifecycle.

Do not pick an operator based on its name alone. Determine whether new subscribers need a snapshot, partial history, or only future events. Also determine what happens when the last subscriber cancels, when the source completes, and when the source emits an error.

## 5. share() and refCount Lifecycle

`share()` is commonly understood as sharing one source among active subscribers. Upstream is connected when the first subscriber joins. When all subscribers leave before the source terminates, the upstream connection may be cancelled; a new subscriber can cause the source to be re-subscribed per the operator's `refCount` policy.

~~~java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1))
    .doOnSubscribe(s -> log.info("Upstream subscribed"))
    .doFinally(signal -> log.info("Upstream ended: {}", signal))
    .share();
~~~

Two concurrent subscribers can receive signals from one upstream source. If the first subscriber cancels while the second remains, the source must continue for the remaining subscriber. If the last subscriber cancels, `share` can cancel upstream.

Distinguish `share()` from `autoConnect()`. `autoConnect(n)` connects once the required number of subscribers arrives and does not automatically disconnect upstream just because downstream subscribers leave. If manual connection lifecycle control is needed, `ConnectableFlux` with `connect()` and `Disposable` lets the owner decide when to start and stop the source.

Post-terminal lifecycle behavior must be verified against the specific operator and Reactor version. Do not assume a completed or errored source automatically restarts like a fresh cold Publisher. If business logic requires a fresh source session after termination, design a factory creating a new Publisher or inspect reset/reconnect policies supported by the API.

## 6. Caching Both Empty and Error Signals Can Surprise You

A subtle mistake is assuming `cache` only stores successful values. `Mono.cache` stores the source's terminal signal, so empty completions and errors can also be replayed:

~~~java
AtomicInteger attempts = new AtomicInteger();

Mono<Product> cachedLookup = Mono.defer(() -> {
    attempts.incrementAndGet();
    return repository.findBySku("sku-404");
}).cache();
~~~

If the repository returns `Mono.empty()` the first time, subsequent subscribers may keep receiving empty without re-querying. If the first attempt emits a transient error, that error may also be cached and replayed. This is problematic when the source changes over time or errors are recoverable.

A TTL can limit signal retention duration:

~~~java
Mono<Product> cachedLookup = Mono.defer(() ->
    repository.findBySku("sku-404")
).cache(Duration.ofSeconds(10));
~~~

After the TTL expires, a new subscription can trigger the next load per the cache policy. With APIs offering separate TTL overloads for values, errors, and empty signals, you can assign different durations per signal type—for example, caching successful results longer than errors or empty results—but durations must match data requirements and recovery expectations.

If empty means "not created yet" and a record may be created right after, caching empty for too long makes subsequent requests see stale state. If an error is a brief timeout, caching errors for long prolongs an outage even after the dependency recovers.

## 7. Ordering of retry, Fallback, and cache Changes Outcomes

Operator ordering determines whether `cache` stores the result before or after retry/fallback:

~~~java
Mono<Product> retryThenCache = Mono.defer(() -> repository.findBySku(sku))
    .retryWhen(Retry.max(2))
    .cache();

Mono<Product> cacheThenRetry = Mono.defer(() -> repository.findBySku(sku))
    .cache()
    .retryWhen(Retry.max(2));
~~~

In the first pipeline, retry runs before `cache`. The source gets a chance to be re-subscribed per the retry policy; the final terminal signal after retries is cached. In the second pipeline, `cache` stores the very first signal. If that signal is an error, the downstream retry re-subscribes to the cache and receives the exact same stored error rather than re-invoking the repository as intended.

The same applies to empty fallbacks:

~~~java
Mono<Product> cacheCompleteResult = primaryLookup(sku)
    .switchIfEmpty(fallbackLookup(sku))
    .cache();

Mono<Product> cachePrimaryOnly = primaryLookup(sku)
    .cache()
    .switchIfEmpty(fallbackLookup(sku));
~~~

The first pipeline caches the final outcome after selecting either primary or fallback. The second pipeline caches only the primary source's signal; the fallback branch sits downstream and can run per downstream subscription. Which placement is right depends on whether you intend to cache the entire use-case outcome or only the primary source.

If the fallback also has side effects, wrap the factory in `defer` so it is only created/executed when that branch is actually selected:

~~~java
primaryLookup(sku)
    .switchIfEmpty(Mono.defer(() -> fallbackLookup(sku)));
~~~

## 8. Subscriber Context Can Become Pinned by cache/share

Reactor Context belongs to a subscription. However, when multiple subscribers share one upstream subscription, the upstream portion runs under a single subscription context. If the source reads tenant or user from Context and caches the result, the first subscriber can determine the cached data served to all subsequent subscribers.

~~~java
Mono<String> tenantData = Mono.deferContextual(context -> {
    String tenant = context.get("tenantId");
    return repository.loadTenantSummary(tenant);
}).cache();
~~~

If the first subscriber sets `tenantId = tenant-a`, `tenant-a`'s result can become the cached result emitted to a `tenant-b` subscriber. This is a severe data-isolation vulnerability.

Do not cache a Publisher that depends on tenant/user/request context at singleton scope unless the cache is partitioned by those keys. Safer options:

- Pass tenant ID as an argument and use a cache keyed by `(tenantId, resourceId)` in a dedicated cache layer.
- Create separate Publishers/caches per tenant or an explicit ownership scope.
- Cache public, permission-independent data, then apply authorization checks and filtering downstream per subscriber.
- Avoid sharing an upstream that has already performed authorization specifically for the first subscriber.

Context can still be read in downstream operators after the sharing boundary using each subscriber's own subscription. The risk lies in Context-dependent work placed before the `cache`/`share` boundary that executes only once for the shared upstream subscription.

## 9. Caching Mutable Objects Leaks Mutations Across Subscribers

Caching typically replays the exact same stored object reference. If the object is mutable, one subscriber can modify the data observed by subsequent subscribers:

~~~java
Mono<MutableProfile> profile = repository.loadMutableProfile().cache();

profile.subscribe(value -> value.setDisplayName("Changed by A"));
profile.subscribe(value -> log.info("name={}", value.getDisplayName()));
~~~

The second subscriber can observe the object modified by the first subscriber. This creates subscriber-order dependencies and makes results hard to reproduce.

Prefer:

- Using immutable records/value objects for cached data.
- Never returning mutable collections directly that callers can modify.
- Copying data at boundaries if consumers need to modify it.
- Routing updates through controlled commands/services rather than mutating cached objects in place.

A cache should hold a snapshot with clear semantics. If data changes, build a new snapshot and replace it per your invalidation policy instead of letting subscribers mutate a shared instance.

## 10. cache Can Keep Loading After a Subscriber Cancels

With certain cache operators, once the first subscription triggers loading and the cache needs to finish storing the signal, cancellation by one subscriber does not necessarily cancel upstream. This differs from an ordinary cold Publisher where cancelling the sole subscription can stop the work.

Consequences:

- A client may time out or close its connection while the cache keeps loading data.
- A slow query can hold a connection after the original caller is no longer waiting.
- Work with side effects should not be placed behind `cache` if execution lifecycle must remain tied directly to a single subscriber.

This is not always undesirable. For a shared cache, letting an in-flight load finish after the first caller leaves can benefit other subscribers arriving soon or when data is shared. However, timeouts, concurrency bounds, and reload policies are required to prevent long-lived orphaned work.

With `share()`/`refCount`, cancellation semantics differ: when the last subscriber cancels before the source terminates, upstream is normally cancelled. Do not apply `share`'s cancellation rules to `cache` or vice versa.

## 11. Backpressure and Replay Size

`cache`/`replay` introduces a storage layer between upstream and subscribers. That can alter how demand and consumption speed affect the source. A late subscriber may need to drain stored history before receiving live items; a fast source can build a backlog if subscribers fail to keep up.

Evaluate:

- Maximum number of retained elements.
- Average and peak size of each element.
- Emission rate and time subscribers need to consume replay history.
- Concurrent subscriber count.
- Policy when a subscriber is slow or cancels.
- Whether the source is demand-regulated or an unstoppable hot source.

Bounding history by element count is one safeguard, yet insufficient if payload sizes are uncontrolled. For large data, consider caching only IDs or compact snapshots and letting subscribers load details on demand.

Never use `cache()` in place of a durable queue or event store. If all events must survive restarts, use an appropriate broker/log/database. In-memory caching within a single process provides no durability.

## 12. Invalidation and Data Freshness

A cache is only correct when data lifetime aligns with business requirements. Product prices, inventory counts, or access permissions may change faster than a chosen TTL.

Before caching, answer:

1. Who modifies the data and through which paths?
2. How long is stale data acceptable?
3. Are invalidation events emitted on updates?
4. Should empty results be cached?
5. Should errors be cached, and for how long?
6. Is the cache partitioned by tenant, user, locale, or permissions?
7. When multiple concurrent requests miss the cache, is single-flight needed to prevent a stampede?

TTL is time-based expiration. Invalidation is reacting to a specific change. Both mechanisms can work together. If data must be consistent immediately after an update, TTL alone may not be enough.

With an instance-local cache, invalidating one instance does not automatically evict caches on other instances. Multi-replica systems need synchronization or a distributed cache with appropriate invalidation.

## 13. Testing Execution Count and Signal Caching

Use `AtomicInteger` to prove that `cache` runs the source only once across multiple subscriptions:

~~~java
@Test
void cachedMonoRunsSourceOnce() {
    AtomicInteger calls = new AtomicInteger();

    Mono<Integer> cached = Mono.fromSupplier(calls::incrementAndGet)
        .cache();

    StepVerifier.create(cached)
        .expectNext(1)
        .verifyComplete();

    StepVerifier.create(cached)
        .expectNext(1)
        .verifyComplete();

    assertEquals(1, calls.get());
}
~~~

Testing empty caching:

~~~java
@Test
void cachedEmptyIsReplayed() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> cached = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.empty();
    }).cache();

    StepVerifier.create(cached).verifyComplete();
    StepVerifier.create(cached).verifyComplete();

    assertEquals(1, calls.get());
}
~~~

Testing error caching:

~~~java
@Test
void cachedErrorIsReplayed() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> cached = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.error(new IllegalStateException("temporary"));
    }).cache();

    StepVerifier.create(cached)
        .expectErrorMessage("temporary")
        .verify();

    StepVerifier.create(cached)
        .expectErrorMessage("temporary")
        .verify();

    assertEquals(1, calls.get());
}
~~~

These three tests demonstrate that `cache` stores all three terminal signal kinds. When using TTL, test before and after expiration with virtual time, creating the Publisher inside the `StepVerifier.withVirtualTime` supplier so the virtual scheduler is applied properly.

## 14. Testing share() and Late Subscribers

For `share`, use a controllable source to observe subscribers joining before and after events are emitted. For example, using `Sinks`:

~~~java
@Test
void shareDoesNotReplayPastValuesToLateSubscriber() {
    Sinks.Many<Integer> sink = Sinks.many().multicast().onBackpressureBuffer();
    Flux<Integer> shared = sink.asFlux().share();

    List<Integer> firstValues = new ArrayList<>();
    Disposable first = shared.subscribe(firstValues::add);

    assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(1));

    List<Integer> lateValues = new ArrayList<>();
    Disposable late = shared.subscribe(lateValues::add);

    assertEquals(Sinks.EmitResult.OK, sink.tryEmitNext(2));
    assertEquals(Sinks.EmitResult.OK, sink.tryEmitComplete());

    first.dispose();
    late.dispose();

    assertEquals(List.of(1, 2), firstValues);
    assertEquals(List.of(2), lateValues);
}
~~~

This test verifies that the first subscriber receives both events, whereas the subscriber joining after the first event only receives events emitted after it joined. Because `share` does not replay history, the late subscriber does not receive value `1`. For buffered multicast sources, also test behavior with zero subscribers and when the buffer fills per the sink configuration.

Do not use real wall-clock time or `Thread.sleep` to force ordering in tests. Use `TestPublisher`, `Sinks`, bounded latches, or virtual time to trigger events deterministically.

## 15. Testing Context and Cross-Tenant Data Leakage

An important test is verifying that a cached Publisher does not inadvertently retain results from the first subscriber's Context:

~~~java
@Test
void demonstratesContextCapturedBySharedCache() {
    Mono<String> cached = Mono.deferContextual(context ->
        Mono.just(context.get("tenantId"))
    ).cache();

    StepVerifier.create(
            cached.contextWrite(Context.of("tenantId", "tenant-a"))
        )
        .expectNext("tenant-a")
        .verifyComplete();

    StepVerifier.create(
            cached.contextWrite(Context.of("tenantId", "tenant-b"))
        )
        .expectNext("tenant-a")
        .verifyComplete();
}
~~~

This test demonstrates the dangerous behavior so readers recognize that the cache is sharing results across contexts. In a real application, never keep this implementation for tenant-specific data. Add tests for the fixed design—for example, a cache partitioned by tenant ID or separate sources per tenant—and assert that `tenant-b` receives only `tenant-b`'s data.

## 16. Choosing a Policy Based on Lifecycle Requirements

| Need | Suitable Option | What to Verify |
|---|---|---|
| One shared result with a clear TTL | `Mono.cache(ttl)` | Value/empty/error caching, invalidation, and Context |
| Keep a few recent events for late subscribers | `Flux.cache(history)` or `replay(history)` | Memory, TTL, replay order |
| Share live events among active subscribers | `share()` | Late subscribers, `refCount`, and reconnects |
| Connect only when enough subscribers arrive | `publish().refCount(n)` | Connection threshold and cancellation |
| Manual connection with owner-managed lifecycle | `publish()`/`replay()` with `connect()` | Connection disposal and cleanup |
| History that must survive restarts | Broker or durable event store | Retention, consumer offsets, and durability |
| Cache per tenant/user/resource | Keyed cache with explicit invalidation | Access-control partitioning and stale data |

No single operator fits all cases. Selection must start from requirements: what new subscribers need, how stale data may be, who owns the connection, whether the source should cancel when no subscribers remain, and how errors/empty signals are cached.

## 17. Symptoms That cache/share Is Causing Bugs

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Later request receives the first request's data | Cached a Publisher depending on request or Context | Test two subscriptions with distinct Contexts |
| Data does not update after writes | Cache holds stale snapshot or stale empty | Inspect TTL and invalidation |
| Dependency keeps failing after recovering | Error signal was cached | Count subscriptions and inspect TTL/error policy |
| New subscriber misses recently emitted events | Used `share` without replay | Verify replay requirements and subscription timing |
| RAM grows over time | `Flux` `cache`/`replay` retains too much history | Measure element count, payload size, and retention |
| Request cancelled yet source load keeps running | `cache` started upstream and detached lifecycle from caller | Monitor upstream subscriptions and timeouts |
| Dependency called multiple times when late subscribers arrive | Used cold Publisher without `share`/`cache` | Verify whether sharing is actually desired |
| Results depend on subscriber order | Mutable object or Context captured upstream | Use immutable data and test multiple subscribers |

## 18. Decision Workflow Before Adding cache or share

Before adding the operator, answer in order:

1. **Is the current source cold or hot?** Should each subscription execute the source anew?
2. **Who needs to share the data?** Every subscriber, or only subscribers within the same request/tenant?
3. **What do late subscribers need?** No history, the latest snapshot, or partial history?
4. **How does the source terminate?** Complete, error, or run forever? Can it reconnect after a terminal signal?
5. **Must cancellation stop upstream?** If yes, pick `share`/`refCount` or a matching lifecycle mechanism and test it.
6. **Should empty/error signals be cached?** Configure separate TTLs if the API supports them and business rules permit.
7. **Is the data sensitive or mutable?** Partition by key, use immutable snapshots, and enforce authorization at the right boundary.
8. **How are backpressure and memory bounded?** Bound history, payload size, queues, and concurrency.
9. **When is the cache invalidated?** Based on TTL, update events, or data versions.
10. **What do tests prove?** Subscription counts, replay behavior, error/empty caching, cancellation, Context isolation, and upstream call counts.

`cache` and `share` change a pipeline's lifecycle contract. `cache()` can turn the first result—including empty or error—into a shared signal; `share()` shares an active stream under `refCount` rules; `replay` retains partial history for late subscribers. Only after specifying sharing scope, TTL, invalidation, Context handling, cancellation, and memory bounds can you use these operators as an intentional architectural decision rather than a small optimization that silently alters application data and behavior.
