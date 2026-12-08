# RxJava

## Choosing Reactor or RxJava Based on the Integration Environment

In Java, both Project Reactor and RxJava provide ways to build asynchronous pipelines using operators such as **map**, **filter**, **flatMap**, **zip**, and error-handling mechanisms. Both can represent data streams over time, compose multiple I/O operations, and coordinate work across schedulers. However, they differ in their type systems, consumption contracts, and integration ecosystems.

The right choice depends first on the application environment and the APIs the application already uses. A Spring WebFlux or reactive Spring Data service usually benefits from using Reactor as its primary model because those ecosystem APIs use **Mono** and **Flux**. An application that already uses RxJava broadly, or an integration library returning RxJava types, can continue with RxJava to avoid unnecessary conversions. When both ecosystems appear together, set clear conversion boundaries and maintain one consistent reactive model within each part of the application.

### 1. Two Libraries Sharing Operator Thinking, Not One Identical API

Both Reactor and RxJava let you describe chains of data transformations. A pipeline typically consists of a source, intermediate operators, and a final subscriber:

~~~text
Data source
    |
    v
map / filter / flatMap
    |
    v
Scheduling, error handling, demand limits
    |
    v
Subscriber or integration component
~~~

Similar operator names do not mean every detail is identical. Return types, empty stream representation, backpressure, default schedulers, context, testing, and subscription lifecycles can differ. When porting code between the two libraries, check each API's semantics instead of merely swapping class or operator names.

| Aspect | Project Reactor | RxJava |
| --- | --- | --- |
| Primary stream types | **Mono<T>**, **Flux<T>** | **Single<T>**, **Maybe<T>**, **Completable**, **Flowable<T>**, **Observable<T>** |
| Reactive Streams contract | **Mono** and **Flux** implement **Publisher** | **Flowable** implements **Publisher**; **Observable** does not use the Reactive Streams demand protocol |
| Schedulers | Reactor **Schedulers** | RxJava **Schedulers**; RxAndroid adds Android integration |
| Testing | **StepVerifier**, **reactor-test** | **TestObserver**, **TestSubscriber**, **TestScheduler** |
| Reactive Spring integration | Common native types are **Mono** and **Flux** | Can integrate via adapters, but not Spring WebFlux's default API types |

### 2. Start From the Integration Environment

If the application is built on Spring WebFlux, Reactor is usually the natural choice. Controllers can return **Mono<Response>** for a single result or **Flux<Event>** for a multi-element stream. Reactive Spring Data repositories such as R2DBC also commonly use **Mono** and **Flux**, allowing data to flow through layers without type conversions at every boundary.

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/orders")
    Flux<OrderView> listOrders() {
        return orderService.findAll();
    }

    @GetMapping("/orders/featured")
    Mono<OrderView> featuredOrder() {
        return orderService.findFeatured();
    }
}
~~~

In this case, using Reactor throughout the web, service, and repository layers preserves data types, error propagation, and backpressure mechanisms. If an external library returns RxJava types, convert only at an integration adapter rather than forcing every layer to know both type systems.

RxJava fits when a project is already standardized on RxJava or core components return RxJava types. RxJava is used across many kinds of Java applications, including Android apps, clients, and backend services. If an application already uses **Flowable**, **Observable**, **Single**, and RxJava testing tools, continuing with that library usually reduces relearning and conversion costs.

Do not choose a library just because an operator name looks familiar or an online example uses it. Look at the data types returned by existing frameworks, drivers, SDKs, and libraries; that is usually the clearest signal of integration cost.

When integrating RxJava, verify the exact major version used by dependencies. RxJava 2 and RxJava 3 use different package namespaces, so identically named types from the two versions cannot be passed directly to each other. Pick the version compatible with existing SDKs and plugins, and avoid exposing multiple major versions across the API of a single module.

### 3. Understand the Data Types Before Choosing

A key difference lies in how element cardinality is represented:

| Need | Reactor | RxJava | Meaning |
| --- | --- | --- | --- |
| Zero or one element | **Mono<T>** | **Maybe<T>** | Can emit one value or complete empty |
| Exactly one element | No separate type; use **Mono<T>** and define the contract | **Single<T>** | Must emit one value or terminate with an error |
| Emit no value, only signal completion | Usually **Mono<Void>** | **Completable** | Represents a task where only success or error matters |
| Zero or many elements, with backpressure | **Flux<T>** | **Flowable<T>** | Consumer can control demand per Reactive Streams |
| Zero or many elements, no demand protocol | No direct equivalent; usually **Flux<T>** | **Observable<T>** | Event stream without Reactive Streams' **request(n)** mechanism |

**Mono<T>** can complete empty, so it is not strictly equivalent to **Single<T>**. When moving from Mono to Single, decide what happens if Mono emits no value. RxJava's Single must emit exactly one value or an error; it cannot represent empty completion like **Mono.empty()**.

Similarly, **Mono<Void>** is close to **Completable** in representing a task that emits no data. For multi-element streams, **Flux<T>** is closer to **Flowable<T>** when Reactive Streams compliance is needed. **Observable<T>** can suit events needing no backpressure, but should not be viewed as an equivalent replacement for a demand-controlled Flux.

### 4. Backpressure: Distinguishing Flowable and Observable

Reactor **Flux** and RxJava **Flowable** participate in the Reactive Streams contract. The Subscriber requests how many elements it wants via **request(n)**, and the Publisher must respect demand. This is the foundation for throttling streams when consumers process slowly.

RxJava **Observable** has no **request(n)** demand protocol. It pushes signals; if the source emits faster than the consumer, the application must choose an appropriate throttling mechanism—such as buffering, sampling, debouncing, or dropping—according to business requirements. Those operators manage rate in their own ways, but they do not turn Observable into a backpressured Publisher.

Example retaining the newest value when the consumer only needs current state:

~~~java
import reactor.core.publisher.Flux;

Flux<PriceTick> latestReactorPrices =
    priceFeed.events()
        .onBackpressureLatest();
~~~

RxJava **Flowable** has a similar operator:

~~~java
import io.reactivex.rxjava3.core.Flowable;

Flowable<PriceTick> latestRxPrices =
    rxPriceFeed.events()
        .onBackpressureLatest();
~~~

The latest policy discards pending older values in favor of the newest value. It fits certain status displays or continuous telemetry, but does not fit events where every element matters, such as payments, order recording, or inventory changes.

For events that must all be processed, choose a bounded buffer, durable storage, or an acknowledgment-and-replay mechanism from the source. Do not use an unbounded buffer as a default solution: if the producer persistently outpaces the consumer, the queue can grow until memory runs out.

### 5. Schedulers and Thread Coordination

Both libraries provide schedulers, yet their names and operational details should not be treated as strictly identical.

| Type of work | Reactor | RxJava |
| --- | --- | --- |
| Short computational work | **Schedulers.parallel()** | **Schedulers.computation()** |
| Integrating blocking APIs | **Schedulers.boundedElastic()** | **Schedulers.io()** or an appropriately configured scheduler |
| Serializing on a single thread | **Schedulers.single()** | **Schedulers.single()** |
| Time-based testing | **VirtualTimeScheduler** / **withVirtualTime** | **TestScheduler** |

In Reactor, **subscribeOn** schedules source subscription and upstream requests; **publishOn** switches downstream signal processing after that operator onto the selected scheduler. RxJava has **subscribeOn** and **observeOn** with roughly corresponding roles: subscribeOn schedules subscription to the source, while observeOn switches subsequent signals onto the selected scheduler.

Reactor example:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyRepository.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::toCustomerView);
~~~

RxJava 3 example:

~~~java
import io.reactivex.rxjava3.core.Single;

Single<Customer> customer =
    Single.fromCallable(() -> legacyRepository.findCustomer(customerId))
        .subscribeOn(io.reactivex.rxjava3.schedulers.Schedulers.io())
        .observeOn(io.reactivex.rxjava3.schedulers.Schedulers.computation())
        .map(this::toCustomerView);
~~~

Both examples defer a blocking call and shift the subsequent transformation onto a computation scheduler. However, the concrete schedulers, thread-management policies, and configurability of each library differ. Read the documentation for the version in use and measure under real load; do not mechanically swap **boundedElastic** for **io** or **parallel** for **computation** without examining workload characteristics.

### 6. Error Handling Also Needs Semantic Comparison

Reactor uses operators like **onErrorReturn**, **onErrorResume**, and **retryWhen**. RxJava has operators like **onErrorReturnItem**, **onErrorResumeNext**, and **retryWhen**. Names and overloads can differ, and retry policies and return types must also be checked.

Example recovering from a lookup error in Reactor:

~~~java
import reactor.core.publisher.Mono;

Mono<Profile> profile =
    profileClient.findProfile(userId)
        .onErrorResume(
            ProfileUnavailableException.class,
            error -> cachedProfile(userId)
        );
~~~

Similar example in RxJava:

~~~java
import io.reactivex.rxjava3.core.Maybe;

Maybe<Profile> profile =
    rxProfileClient.findProfile(userId)
        .onErrorResumeNext(error -> {
            if (error instanceof ProfileUnavailableException) {
                return cachedProfileRx(userId);
            }
            return Maybe.error(error);
        });
~~~

Both examples express the same business intent: only fall back to the cache for the specified error type. Do not turn all errors into empty values if that would mask authentication errors, data errors, or system failures.

When migrating a pipeline between the two libraries, verify:

- Whether errors are emitted immediately or delayed when coordinating multiple sources.
- Whether retry applies to a single branch or the whole pipeline.
- Whether an error is converted into data or remains a terminal signal.
- Whether cancellation stops the source and releases resources.
- Whether timeouts and fallbacks preserve the API's contract.

### 7. Context and Per-Subscription Data

Reactor has a subscription-bound **Context**, often used to pass metadata such as tenant ID, correlation ID, or authentication info through a pipeline without threading it through every function:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> tenantId =
    Mono.deferContextual(context ->
        Mono.just(context.get("tenantId"))
    );

tenantId
    .contextWrite(Context.of("tenantId", "tenant-a"))
    .subscribe(System.out::println);
~~~

RxJava does not provide a direct equivalent of per-subscription Context in its core API. RxJava applications commonly pass metadata explicitly in data objects, use a request wrapper, or integrate a separate context library. Do not rely on **ThreadLocal** as if it propagates automatically across all schedulers; whenever a pipeline switches threads, ThreadLocal lifecycles and scopes must be managed separately.

If a module must work with both Reactor and RxJava, keep metadata in data types or a module-boundary abstraction. Adapters can translate metadata appropriately when entering each pipeline. This reduces dependence on one library's specific context mechanism.

### 8. Pipeline Testing

Reactor commonly uses **StepVerifier** to verify element ordering, terminal signals, demand, and virtual time:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(2)
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .verifyComplete();
~~~

RxJava provides **TestObserver**, **TestSubscriber**, and **TestScheduler**. TestSubscriber fits Flowable when verifying demand; TestObserver is commonly used with Observable, Single, Maybe, or Completable.

~~~java
import java.util.concurrent.TimeUnit;

import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.schedulers.TestScheduler;
import io.reactivex.rxjava3.subscribers.TestSubscriber;

TestScheduler clock = new TestScheduler();
TestSubscriber<Long> subscriber =
    Flowable.interval(1, TimeUnit.SECONDS, clock)
        .take(2)
        .test();

clock.advanceTimeBy(2, TimeUnit.SECONDS);

subscriber
    .assertValues(0L, 1L)
    .assertComplete()
    .assertNoErrors();
~~~

The virtual clocks of the two libraries are separate testing mechanisms. When migrating a pipeline from Reactor to RxJava, rewrite tests using the corresponding tools and verify behavior rather than merely translating syntax.

### 9. Interop via Reactive Streams

A major advantage is that **Flux**/**Mono** and RxJava **Flowable** can exchange data through the **org.reactivestreams.Publisher** interface. This enables integration boundaries without manually converting elements one by one.

From RxJava Flowable to Reactor:

~~~java
import io.reactivex.rxjava3.core.Flowable;
import reactor.core.publisher.Flux;

Flowable<OrderEvent> rxEvents = rxEventClient.events();

Flux<OrderEvent> reactorEvents =
    Flux.from(rxEvents);
~~~

From Reactor to RxJava Flowable:

~~~java
import io.reactivex.rxjava3.core.Flowable;
import reactor.core.publisher.Flux;

Flux<OrderEvent> reactorEvents = orderEventService.events();

Flowable<OrderEvent> rxEvents =
    Flowable.fromPublisher(reactorEvents);
~~~

Both conversion directions preserve the Reactive Streams model and Flowable demand. They are suitable when integrating an RxJava library into a Reactor service or vice versa. Keep adapters at system edges so core code does not depend on both libraries.

Not every RxJava type implements Publisher. **Observable**, **Single**, **Maybe**, and **Completable** have their own contracts. To convert them to Reactor, choose the corresponding representation and explicitly decide empty or error handling. For instance, converting Single to Mono can use **single.toFlowable()** followed by **Mono.from(...)**; converting Maybe needs to preserve the possibility of empty completion. Never force a Single into a nullable/empty-capable type without defining business meaning, or convert Observable to Flowable without picking a backpressure policy.

### 10. Choosing a Library by Scenario

| Scenario | Usually favorable choice | Reason |
| --- | --- | --- |
| New Spring WebFlux application | Reactor | **Mono** and **Flux** are the ecosystem's natural integration types |
| Reactive Spring Data or R2DBC | Reactor | Preserves return types across repository and service |
| Application already standardized on RxJava | RxJava | Reduces conversions and leverages existing code and skills |
| External library returning **Flowable** | RxJava or adapter to Reactor | Can keep the API as-is or convert at the Publisher boundary |
| Need Reactive Streams backpressure | Reactor **Flux** or RxJava **Flowable** | Both comply with the demand protocol |
| Push events without demand and custom overflow policy accepted | RxJava **Observable** may fit | No request protocol; throttling must be designed explicitly |
| One app needing both ecosystems | Pick one library as the primary model | Confine conversions to controlled adapters |

These are practical guidelines, not rigid rules. RxJava can be used on the backend and Reactor can be used outside Spring. What matters is that the library matches the data source contracts, framework, and operational requirements.

### 11. Questions to Answer Before Deciding

Before introducing Reactor or RxJava into a module, determine:

1. Which data types do the web framework, database driver, and SDK already return?
2. Can an operation complete empty, must it return one value, or does it emit many elements?
3. Does the consumer need demand/backpressure? Does the source support or adapt to demand?
4. Which schedulers does the pipeline need for blocking I/O and CPU-bound work?
5. Does the application need per-subscription context for tenant, trace, or correlation IDs?
6. Which testing tools are already used, and do they support virtual time, demand, and cancellation?
7. If interop is needed, where does the conversion boundary sit, and does it preserve error/cancellation semantics?
8. Can the team maintain one unified reactive model, or must it support two API sets long-term?

### 12. Integration and Migration Principles

When both libraries coexist, follow these principles:

- Pick one reactive type system as the primary contract in each module.
- Place adapters at boundaries with libraries returning different types.
- Convert cardinality accurately: zero-or-one, exactly-one, completion-only, or many.
- Preserve backpressure when converting between **Flux** and **Flowable**; avoid accidentally routing through **Observable** when demand is needed.
- Re-verify schedulers, error handling, retry, and cancellation after conversion.
- Do not call nested **subscribe()** inside a service just to link two pipelines; return a Publisher so the caller orchestrates lifecycle.
- Write tests on both sides of the adapter to verify elements, errors, completion, and cancellation.

A module should not let **Mono**, **Flux**, **Single**, **Maybe**, **Flowable**, and **Observable** types spread through every layer without clear justification. Maintaining an internal abstraction makes changing libraries or integrating additional data sources easier to control.

### 13. Selection Conclusion

If an application is closely tied to Spring WebFlux and reactive Spring Data, Reactor usually provides natural integration and keeps types consistent end-to-end. If the system already uses RxJava or key libraries return RxJava types, continuing with RxJava can be simpler and lower risk. When both ecosystems must work together, **Publisher** is a practical interop boundary for **Flux**, **Mono**, and **Flowable**; other types must be mapped according to their cardinality and contract.

A good choice preserves data semantics, demand, errors, and subscription lifecycles in the real environment. Prioritize integration fit, API consistency, and testability before familiarity with operator names. This approach keeps Java reactive modules stable whether using Reactor, RxJava, or both at well-defined boundaries.
