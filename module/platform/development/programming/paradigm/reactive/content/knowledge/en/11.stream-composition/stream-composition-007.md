# zip and combineLatest: Combining by Position or Latest Value

When a reactive pipeline needs data from multiple sources, combining the streams must accurately reflect the relationship between the values. Sometimes the first element of source A must pair with the first element of source B, and the second with the second. Other times an application simply needs to combine the latest state from each source whenever any source updates. Reactor provides two key operators for these two requirements: **zip** and **combineLatest**.

zip pairs elements by emission position within each source: the n-th element of one source is combined with the n-th element of the other. combineLatest waits for every source to emit at least one value, and then each time any source emits a new value, combines that value with the most recent values received from the remaining sources. Both operators produce one result stream from multiple publishers, yet their data semantics and behavior when sources emit unevenly differ greatly.

## 1. Two ways of understanding stream combination

Suppose there are two sources:

~~~text
Source A: A1 -> A2 -> A3
Source B: B1 -> B2 -> B3
~~~

With zip, elements are paired by position:

~~~text
(A1, B1) -> (A2, B2) -> (A3, B3)
~~~

With combineLatest, once both sources have emitted their first value, each new value forms a combination with the latest value of the other source. For example, given the following emission sequence:

~~~text
A1 -> B1 -> A2 -> A3 -> B2
~~~

The generated combinations are:

~~~text
(A1, B1)
(A2, B1)
(A3, B1)
(A3, B2)
~~~

The difference lies in the business question:

- Use zip when two values at the same position are related to each other, such as two results for the same index set or two streams already synchronized in order.
- Use combineLatest when the result needs to reflect the latest state of multiple sources, such as current temperature combined with current humidity to produce an environmental snapshot.

Do not choose an operator based solely on the number of sources. Determine upfront whether data should be combined by positional pairs or by latest state.

## 2. zip combines the n-th element with the n-th element

In Reactor, Flux.zip combines multiple publishers by waiting for one element from each source and then invoking the combinator function. Each time a complete set is formed, the operator emits one result element.

Example with two streams having the same number of elements:

~~~java
Flux<String> productIds = Flux.just("P-01", "P-02", "P-03");
Flux<Integer> quantities = Flux.just(2, 1, 4);

Flux<String> lines = Flux.zip(
    productIds,
    quantities,
    (productId, quantity) -> productId + " x " + quantity
);
~~~

Result:

~~~text
P-01 x 2
P-02 x 1
P-03 x 4
~~~

The first element of productIds is paired with the first element of quantities; the second element is paired with the second element. zip does not check whether a product ID matches a quantity by any business key. It pairs purely by emission order.

### Zip with Tuple

If no combinator function is passed, Reactor can emit a Tuple2, Tuple3, or tuple matching the number of sources:

~~~java
Flux<Tuple2<String, Integer>> pairs = Flux.zip(
    productIds,
    quantities
);

Flux<String> descriptions = pairs.map(tuple ->
    tuple.getT1() + " x " + tuple.getT2()
);
~~~

Tuples are useful when you need to keep individual values for processing in a later step. In business pipelines, a combinator function usually expresses the result type more clearly and prevents tuples from spreading across multiple layers.

### Zip for Mono

Mono.zip is suitable when each source provides a single result. For example, a detail screen needs customer information and shipping address:

~~~java
Mono<Customer> customer = customerClient.findById(customerId);
Mono<Address> address = addressClient.findDefaultFor(customerId);

Mono<DeliveryProfile> profile = Mono.zip(
    customer,
    address,
    (customerValue, addressValue) ->
        new DeliveryProfile(customerValue, addressValue)
);
~~~

The result is produced only when both Monos emit a value. If one source fails, the error propagates downstream and the combined result terminates with an error. If one source completes empty, there are not enough values to form a pair, so the combined Mono completes empty.

## 3. zip depends on the element count of the shortest source

With Flux.zip, each result requires one element from every source. Thus, the maximum number of results is bounded by the source with the fewest elements.

~~~java
Flux<String> names = Flux.just("An", "Binh", "Chi");
Flux<Integer> scores = Flux.just(8, 9);

Flux<String> report = Flux.zip(
    names,
    scores,
    (name, score) -> name + ": " + score
);
~~~

The result has two elements:

~~~text
An: 8
Binh: 9
~~~

The scores source completes after two elements. There is no third element left to pair with Chi, so zip cannot form another pair and the combined stream completes. Remaining elements of the longer source do not produce combined results.

This is critical if two streams do not have the same length. If business rules require keeping every element of the longer source, zip is unsuitable without an alignment step or replacement values. You may need key-based matching via lookup, a source containing the full data structure, or separate source processing combined at another layer.

## 4. zip combines by position, not by timestamp or key

Publishers can emit at different rates. zip still pairs elements by order, without requiring them to arrive at the same instant.

| Order | Source A | Source B | Result |
| ---: | --- | --- | --- |
| 1 | A1 arrives early | B1 arrives late | (A1, B1) once both are ready |
| 2 | A2 arrives early | B2 arrives later | (A2, B2) once both are ready |
| 3 | A3 arrives | B has already completed | Cannot form third pair |

If A emits faster than B, A's elements may have to wait in an internal queue until B emits the corresponding element. Prefetch and demand affect how much data can be requested or held during combination. Therefore, avoid zipping a very fast source with a slow source without understanding buffer costs and demand bounds.

More importantly, position represents the same entity only if the source contract guarantees it. For instance, two independent queries may return lists in different orders; pairing the first element with the first element can produce wrong data without throwing any technical error. If you need to join by customerId, orderId, or another key, perform key-based matching rather than relying on position.

## 5. combineLatest combines the latest values

Flux.combineLatest fits when each source represents a piece of state that can change independently. The operator retains the latest value from each source. It does not emit until all sources have emitted at least one value; afterward, each time any source emits a new value, the combinator function is called with the latest values of all sources.

For example, a monitoring system receives temperature and humidity readings:

~~~java
Flux<Temperature> temperatures = sensor.temperatureReadings();
Flux<Humidity> humidities = sensor.humidityReadings();

Flux<ClimateSnapshot> snapshots = Flux.combineLatest(
    temperatures,
    humidities,
    (temperature, humidity) ->
        new ClimateSnapshot(temperature, humidity)
);
~~~

If temperature emits three times while humidity has not changed, each temperature update can produce a new snapshot reusing the same latest humidity value. When humidity changes, the next snapshot uses the latest temperature received.

### Timeline example

Suppose signals arrive in the following order:

| Step | Emitting source | New value | Latest A | Latest B | Emitted combination |
| ---: | --- | --- | --- | --- | --- |
| 1 | A | A1 | A1 | None yet | Not emitted yet |
| 2 | B | B1 | A1 | B1 | (A1, B1) |
| 3 | A | A2 | A2 | B1 | (A2, B1) |
| 4 | A | A3 | A3 | B1 | (A3, B1) |
| 5 | B | B2 | A3 | B2 | (A3, B2) |

combineLatest does not pair A2 with B2 by index. It uses the latest state of each source at the moment a new signal arrives. Consequently, the same B1 value can appear in multiple combinations while A changes repeatedly.

## 6. combineLatest does not emit before every source has a value

Suppose source A has emitted several values while source B has not emitted once. A complete combination cannot yet be formed because there is no latest value for B. Values of A can be updated while waiting, yet downstream receives no combined results yet.

When B emits its first value, the operator produces the first combination from the latest value of A and B. Afterward, every signal from A or B can produce a new result.

This matters for hot sources or sources with startup latency. If a sensor has not sent an initial reading, a dashboard combining temperature and humidity may have no snapshot yet. If an initial state is required, you can supply a valid default value, load an initial snapshot from a data store, or use a publisher guaranteed to emit an initial value.

Do not insert arbitrary default values merely to make combineLatest emit early. Default values must be meaningful to the business and distinguishable from real measurements if users need to know which state is estimated.

## 7. Behavior when sources complete or error

The two operators terminate differently because they construct results differently.

| Situation | zip | combineLatest |
| --- | --- | --- |
| One source emits a value | Waits for corresponding value from all sources | Updates latest value; does not emit if any source still lacks an initial value |
| One source completes after emitting some elements | Cannot form more pairs once that source ends; result finishes when no complete tuple remains | Can keep reusing the last value of the completed source while other sources keep emitting; result finishes when remaining sources complete |
| One source completes without emitting any value | Cannot form tuple; combined stream completes | Cannot form initial combination; combined stream completes |
| One source emits an error | Error propagates downstream; other sources cancelled per operator semantics | Error propagates downstream; other sources cancelled per operator semantics |
| Downstream cancels | Cancels subscriptions to upstream sources | Cancels subscriptions to upstream sources |

With zip, once a source completes and can no longer provide the next element for a tuple, the combined result cannot continue either. With combineLatest, if a source completes after having emitted a value, its last value can still be reused in new combinations as other sources continue emitting. If a source completes empty, no initial combination can be formed.

By default, an error from one source terminates the combination. If you want per-source error recovery, place handling logic on that publisher prior to combining, such as onErrorResume to substitute a fallback value or publisher. Consider whether fallback data could be mistaken for real data.

Example:

~~~java
Mono<Configuration> configuration = configClient.load()
    .onErrorResume(error -> Mono.just(Configuration.defaults()));

Mono<FeatureFlags> flags = flagClient.load();

Mono<AppContext> context = Mono.zip(
    configuration,
    flags,
    AppContext::new
);
~~~

Here, a configuration loading error is replaced with default configuration before zipping. If loading flags fails or a source completes empty, the result can still error or be empty accordingly. Fallbacks should be logged and observed if they affect application behavior.

## 8. Comparing purpose and cost

| Criterion | zip | combineLatest |
|---|---|---|
| Combination rule | n-th element with n-th element | New value with latest values of remaining sources |
| First emission condition | Every source has one element for the same position | Every source has emitted at least one value |
| Result count | At most the element count of the shortest source | Can emit repeatedly after all sources have initialized |
| Fast source elements | May have to wait and be held to pair with slow source | Updates latest value; can produce a new combination on each update |
| Suitable for | Position-synchronized data, parallel results for the same list | State snapshots, multi-field forms, changing sensors and configs |
| Main risks | Mis-pairing if source order does not share meaning; waiting on slow source; buffering | Emitting many combinations; stale value of infrequently updated source keeps being reused |

combineLatest does not store the full history of all sources; semantically, it needs to retain the latest value of each source. However, when downstream is slow, demand regulation and internal queues still need attention. Do not infer that combineLatest cannot create memory pressure simply because it only combines latest values.

## 9. Choosing zip for independent results to combine into one object

A typical scenario is fetching data from multiple independent services to build an aggregate object. For instance, an overview page needs user profile, wallet balance, and policy limit:

~~~java
Mono<User> user = userClient.findById(userId);
Mono<Balance> balance = walletClient.getBalance(userId);
Mono<Limit> limit = policyClient.getLimit(userId);

Mono<AccountOverview> overview = Mono.zip(
    user,
    balance,
    limit,
    AccountOverview::new
);
~~~

Three publishers provide one single result each. Mono.zip waits for all three values and creates AccountOverview. This pattern fits when the page is meaningful only if all three components arrive, or when explicit fallback policies exist for each source.

If one source is slow, the aggregate result must wait for it. Place timeouts on individual sources or on the whole combination according to business requirements. An overall timeout bounds the page wait time; per-source timeouts identify which component was slow and allow applying individual fallbacks.

## 10. Choosing combineLatest for independently changing state

A configuration form may have two independently updated fields: plan type and region. Whenever either field changes, the application needs to recalculate pricing based on the current value of both fields.

~~~java
Flux<PricingInput> inputs = Flux.combineLatest(
    selectedPlan,
    selectedRegion,
    (plan, region) -> new PricingInput(plan, region)
);
~~~

A change in selectedRegion produces a new input using the new region along with the latest plan. There is no need to wait for each source to emit an element at the same index.

If quote calculation is synchronous and lightweight, the combinator function can return PriceQuote directly. If calculating the price requires calling an asynchronous publisher, note that combineLatest's synchronous combinator does not automatically flatten an inner publisher. You can map the combined input to a publisher afterward using an appropriate composition step:

~~~java
Flux<PriceQuote> quotes = inputs
    .flatMap(pricingClient::quote);
~~~

If the user changes form fields rapidly, multiple quote requests may run concurrently. If only the result for the latest selection is needed, consider switchMap to cancel the old inner publisher when new input arrives. If all quotes must be preserved, bound concurrency and define a queuing policy.

## 11. Do not use zip to join by business key

Suppose two sources return lists:

~~~text
Source A: customer-01, customer-02, customer-03
Source B: customer-02, customer-01, customer-03
~~~

If you use zip, the result will pair customer-01 with customer-02, and customer-02 with customer-01. The pipeline still satisfies the zip contract yet is wrong for business logic if the goal is matching data for the same customer.

When you need to join by key, use a structure that expresses the key explicitly:

- Build a Map from one source and look up while processing the other source.
- Use groupBy if routing by key is needed and you have a group lifecycle management policy.
- Perform a join in the database if both datasets live in the same database management system.
- Use an API that returns objects already joined by key.
- Use a stream-processing engine or state store if distributed event streams must be joined by key and time window.

zip is not a key-based join, and combineLatest is not a key-based join either. combineLatest combines the latest state across all sources; it does not search for elements with matching IDs.

## 12. Demand, buffering, and source speeds

Both zip and combineLatest must honor demand from downstream. However, the way they combine creates different pressures:

- With zip, a fast source may have elements waiting while the operator waits for the slow source to emit the corresponding element. Prefetch and demand affect how much data is requested or held during combination.
- With combineLatest, each source's latest value is updated on signal arrival. One fast-emitting source can generate many combined results while another source keeps the same latest value.
- If downstream is slow, demand propagates upstream according to operator semantics, though push sources that do not support demand may still require buffer or overflow policies.
- If one source emits too quickly, you may need sampling, throttling, rate limiting, or aggregating data before/after the combination point depending on semantics.

Do not use combineLatest as a data-reduction mechanism by default. It can emit a result for every update of any source after initialization. If multiple sources update rapidly, the number of emitted combinations can be very large.

## 13. Cold, hot, and subscription counts when combining

When a subscriber subscribes to the combined publisher, the combining operator subscribes to the source publishers according to Reactor's implementation. If sources are cold, each subscription to the result can typically re-trigger each source. If a source is hot, the subscriber may only observe signals emitted after subscribing; prior data is not automatically replayed.

Example:

~~~java
Mono<User> user = userClient.findById(userId);
Mono<Orders> orders = orderClient.findOrders(userId);

Mono<Dashboard> dashboard = Mono.zip(user, orders, Dashboard::new);
~~~

If dashboard is subscribed to twice and the sources are cold, two combinations can invoke both clients twice. If you want to share a single execution, consider cache, share, or a sharing mechanism matching data lifetime and freshness. Do not share a cache if results depend on tenant, user, or permissions without capturing full scope in the cache key.

With hot sources, ensure the subscriber subscribes before critical data is emitted or the source provides an appropriate replay/snapshot mechanism. zip and combineLatest do not recover hot elements missed before the subscription started receiving.

## 14. Testing zip with StepVerifier

StepVerifier helps verify the order and contents of pairs created by zip:

~~~java
Flux<String> zipped = Flux.zip(
    Flux.just("A1", "A2", "A3"),
    Flux.just("B1", "B2"),
    (a, b) -> a + "-" + b
);

StepVerifier.create(zipped)
    .expectNext("A1-B1", "A2-B2")
    .verifyComplete();
~~~

The test verifies that zip produces only two pairs because the second source has two elements. You can add tests for an empty source, an erroring source, or a slow-emitting source using TestPublisher and virtual time.

## 15. Testing combineLatest with TestPublisher

For combineLatest, it is important to control emission order to verify it waits for the first value from all sources and then uses the latest value:

~~~java
TestPublisher<Integer> left = TestPublisher.create();
TestPublisher<String> right = TestPublisher.create();

Flux<String> combined = Flux.combineLatest(
    left,
    right,
    (number, label) -> number + ":" + label
);

StepVerifier.create(combined)
    .then(() -> left.next(1))
    .then(() -> right.next("A"))
    .expectNext("1:A")
    .then(() -> left.next(2))
    .expectNext("2:A")
    .then(() -> right.next("B"))
    .expectNext("2:B")
    .thenCancel()
    .verify();
~~~

The test demonstrates three points:

1. When only left emits 1, downstream does not yet receive a result because right has no value yet.
2. When right emits A, the first combination is 1:A.
3. When left emits 2, the new combination is 2:A; when right emits B, the next combination is 2:B.

In real tests, complete or cancel sources according to the scenario and verify terminal signals. If sources emit on different threads, use proper synchronization tools or virtual schedulers rather than relying on random timing.

## 16. Common mistakes

- **Using zip when joining by ID is needed:** zip only pairs by emission position; it does not check business keys.
- **Using combineLatest when same-index pairs are needed:** the operator may combine a new value with an old value from another source.
- **Assuming combineLatest emits as soon as one source has data:** it needs at least one value from every source before producing the first combination.
- **Assuming zip waits for all sources to complete before emitting:** zip emits each pair as soon as corresponding elements are available.
- **Overlooking the shortest source:** zip cannot produce more results once one source runs out of matching elements.
- **Overlooking stale values in combineLatest:** an infrequently updated source can keep contributing its last value across many combinations.
- **Assuming combineLatest emits only once per cycle:** every new signal from any source after initialization can produce a new combination.
- **Ignoring errors from a source:** errors terminate the combination by default; place fallbacks on the right source if business rules permit.
- **Failing to control subscription counts:** combining cold sources and subscribing multiple times can re-invoke all sources.
- **Ignoring hot sources:** a late subscriber can miss data emitted before the combining operator started receiving.
- **Forgetting buffer pressure:** a fast source and a slow downstream can create queued elements or many pending combinations.

## 17. Workflow for choosing a combining operator

Before wiring multiple publishers together, answer these in order:

1. Does each element in source A correspond to the element at the same position in source B? If yes and order is guaranteed, consider zip.
2. Does the result need to reflect the latest state of all sources whenever any source changes? If yes, consider combineLatest.
3. Can one source be empty or shorter than another? Define the expected outcome when a full dataset cannot be formed.
4. Does any source emit significantly slower or faster than the others? Consider demand, prefetch, buffering, sampling, and timeouts.
5. Are the sources cold or hot? Determine subscription counts, subscription timing, and data-loss risks.
6. Should an error from one source terminate the entire result? If not, place a fallback with clear semantics before combining.
7. Do values need to be joined by key rather than position/latest state? If yes, use a key-based join strategy.
8. Write tests controlling emission timelines with StepVerifier and TestPublisher to prove the chosen semantics.

zip and combineLatest both combine multiple sources, yet serve two different data relationships. zip builds tuples from positional elements and is bounded by the shortest source; combineLatest builds snapshots from latest values once every source has an initial value. Choose according to data meaning, carefully account for empty sources, errors, emission rates, subscriptions, and buffering. When source timelines are verified with StepVerifier, stream-combining pipelines become predictable and avoid results that look technically valid yet are wrong for business logic.
