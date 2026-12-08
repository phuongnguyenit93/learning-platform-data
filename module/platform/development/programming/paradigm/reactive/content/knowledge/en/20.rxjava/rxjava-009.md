# Connecting RxJava With Reactive Streams and Reactor

RxJava and Project Reactor both support asynchronous programming using publishers, but they have their own type sets and API organization. A Java system may use RxJava in a legacy library, use Reactor in Spring WebFlux, or need to integrate a component that emits data via Reactive Streams. When connecting these libraries, it is essential to preserve subscription, demand, cancellation, and terminal signal contracts.

The natural bridge between RxJava and Reactor is the **Reactive Streams** specification. In RxJava 2 and RxJava 3, `Flowable<T>` implements `org.reactivestreams.Publisher<T>`. Reactor's `Flux<T>` and `Mono<T>` also implement the Publisher contract. Therefore, publishers can be passed between the two libraries without manually forwarding elements one by one through callbacks. However, not every RxJava type is a Reactive Streams Publisher: `Observable<T>` does not support backpressure and requires an explicit conversion policy before entering Reactor.

## 1. The Role of Reactive Streams in Integration

Reactive Streams defines a small contract so streaming libraries can interoperate:

- `Publisher<T>` emits elements and terminal signals.
- `Subscriber<T>` receives the subscription, elements, errors, and completion.
- `Subscription` lets the subscriber request elements via `request(n)` and cancel via `cancel()`.
- `Processor<T, R>` is both a subscriber of type T and a publisher of type R.

A basic signal flow:

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(this)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
~~~

The Subscriber must not receive more elements than requested demand. `onError` and `onComplete` are terminal signals: after either signal, the publisher must not emit further `onNext` or terminal signals. Cancellation is a request from the subscriber to stop emitting data; it is not an `onError`.

When both RxJava and Reactor use `org.reactivestreams.Publisher`, adapters can forward this contract. Demand and cancellation propagate across the library boundary according to the adapter implementation. Sharing an interface does not mean all RxJava- and Reactor-specific semantics vanish; schedulers, hot/cold behavior, replay, and error policies still depend on the original publisher and assembled operators.

## 2. Choosing the Right RxJava Type

RxJava has two common API groups:

| Type | Cardinality | Backpressure | Reactive Streams Publisher |
| --- | --- | --- | --- |
| `Flowable<T>` | 0 to many elements | Yes | Yes |
| `Observable<T>` | 0 to many elements | No | No |
| `Single<T>` | Exactly one result or error | Stream demand not applicable | Not directly |
| `Maybe<T>` | 0 or one result | Stream demand not applicable | Not directly |
| `Completable` | Complete or error only | No elements | Not directly |

`Flowable` is the natural choice when integrating with Reactor via Reactive Streams. `Observable` fits non-backpressured sources such as UI events or callback APIs, but requires choosing a throttling strategy when converting to `Flowable`. `Single`, `Maybe`, and `Completable` represent results with specific cardinalities; they can be converted via `Flowable` adapters or corresponding APIs of the RxJava version in use.

Examples in this lesson use RxJava 3 with package `io.reactivex.rxjava3.*` and Reactor Core. RxJava 2 uses package `io.reactivex.*`; do not mix RxJava 2 and RxJava 3 types in the same pipeline without an explicit conversion adapter.

## 3. Bringing an RxJava Flowable Into Reactor

Because `Flowable<T>` is a Reactive Streams Publisher, Reactor can consume it directly with `Flux.from(...)` or `Mono.from(...)`.

~~~java
import io.reactivex.rxjava3.core.Flowable;
import reactor.core.publisher.Flux;

Flowable<Integer> rxNumbers = Flowable.range(1, 5)
    .map(number -> number * 10);

Flux<Integer> reactorNumbers = Flux.from(rxNumbers);
~~~

`Flux.from` creates a Reactor publisher from the input publisher. When subscribed to, Reactor subscribes to the Flowable and receives signals under the Reactive Streams contract. If downstream requests demand, the adapter forwards that request upstream through the Subscription.

Example usage inside a Reactor service:

~~~java
Flux<PriceUpdate> prices() {
    Flowable<PriceUpdate> rxFeed = legacyPriceClient.updates();

    return Flux.from(rxFeed)
        .filter(PriceUpdate::isValid)
        .map(this::normalize);
}
~~~

The service can use Reactor operators downstream without converting elements one by one via listeners. `Flux.from` also preserves source properties: if the Flowable is cold, each subscription can trigger a new execution; if the Flowable is hot, subscribers receive data according to the hot source's semantics.

### When to use Mono.from?

`Mono.from(Publisher)` fits when you need at most one element from a publisher. If upstream is a multi-element Flowable, Mono takes the first element and then cancels the upstream subscription. If upstream completes without emitting an element, Mono completes empty; if upstream errors before emitting an element, Mono emits the error.

~~~java
Mono<User> firstUser = Mono.from(
    Flowable.just(userA, userB, userC)
);
~~~

The snippet keeps only `userA`; subsequent elements are not part of the Mono result. Do not use `Mono.from` if the requirement is to assert that the publisher emits strictly one element. When cardinality needs to be verified, use an appropriate verification operator or convert the source under an explicit contract.

## 4. Bringing a Reactor Flux or Mono Into RxJava

In the opposite direction, RxJava's `Flowable.fromPublisher(...)` accepts any Reactive Streams Publisher, including `Flux` and `Mono`.

~~~java
import io.reactivex.rxjava3.core.Flowable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> reactorFlux = Flux.range(1, 4)
    .map(number -> number + 100);

Flowable<Integer> rxFlowable =
    Flowable.fromPublisher(reactorFlux);

Mono<String> reactorMono = Mono.just("ready");

Flowable<String> rxSingleValue =
    Flowable.fromPublisher(reactorMono);
~~~

`Flowable.fromPublisher` subscribes to the Reactor publisher when an RxJava subscriber subscribes. With Flux, elements are forwarded according to demand. With Mono, Flowable receives at most one element and then completes, or completes empty or errors according to the Mono's signals.

You can encapsulate the adapter at a module boundary:

~~~java
Flowable<OrderEvent> rxOrderEvents() {
    return Flowable.fromPublisher(orderService.orderEvents());
}
~~~

Keeping Reactive Streams types at the boundary prevents the rest of the module from depending directly on Reactor's internal types. Conversely, if the application mainly uses Reactor, convert Flowable to Flux once at the adapter and keep the internal pipeline uniform.

## 5. Converting Observable Requires a Backpressure Policy

`Observable<T>` does not implement Reactive Streams Publisher and has no `request(n)` protocol. Therefore, you cannot pass Observable directly into `Flux.from` like Flowable. You must convert it to Flowable and select a `BackpressureStrategy`.

~~~java
import io.reactivex.rxjava3.core.BackpressureStrategy;
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Observable;
import reactor.core.publisher.Flux;

Observable<SensorEvent> observable = sensorApi.events();

Flowable<SensorEvent> flowable =
    observable.toFlowable(BackpressureStrategy.LATEST);

Flux<SensorEvent> events = Flux.from(flowable);
~~~

In the example, `LATEST` keeps the newest value when downstream falls behind. This can fit telemetry displaying current state, but it can skip intermediate events. If every event must be processed or audited, `LATEST` is inappropriate.

Common policies:

| BackpressureStrategy | Behavior | When to consider |
| --- | --- | --- |
| `BUFFER` | Buffers elements waiting for demand | Use only when data volume is bounded or the buffer is controlled; can grow memory |
| `LATEST` | Keeps the newest element, replacing any older pending value | Snapshots/state where only the latest value matters |
| `DROP` | Drops elements arriving while downstream is not ready | Data loss is acceptable to the business |
| `ERROR` | Signals an error when unable to emit per demand | Want to detect sources faster than consumers and handle overflow explicitly |
| `MISSING` | Applies no strategy at the conversion point | When configuring backpressure handling yourself downstream |

`BUFFER` is not a safe infinite solution. If the producer is persistently faster than the consumer, the queue can grow until heap is exhausted. `DROP` and `LATEST` intentionally trade off data completeness. `ERROR` makes overload observable but requires an error-handling policy. Choose the strategy based on data meaning, source rate, and memory budget.

### Example detecting overflow

~~~java
Flowable<SensorEvent> checked = observable
    .toFlowable(BackpressureStrategy.ERROR);

Flux<SensorEvent> events = Flux.from(checked);
~~~

If the source emits faster than consumption capacity and cannot honor demand, downstream can receive a backpressure error. You can attach `onErrorResume` to transition to an error state or trigger an alert, but do not silently ignore errors if doing so drops important data.

## 6. Converting Single, Maybe, and Completable

RxJava's `Single<T>` represents one result or error; `Maybe<T>` represents zero or one result. They can be converted into single-element publishers for use in Reactor:

~~~java
Mono<User> user = Mono.from(
    legacyUserClient.findUser(userId).toFlowable()
);

Mono<Profile> maybeProfile = Mono.from(
    legacyProfileClient.findProfile(userId).toFlowable()
);
~~~

With `Maybe`, `toFlowable()` can complete empty if there is no value. Thus, `Mono.from(maybe.toFlowable())` preserves zero-or-one semantics. With `Single`, success always emits one value; errors are forwarded as onError.

`Completable` represents only completion or error. When you need to connect it into a Reactor pipeline, you can convert via RxJava's completion publisher or use the corresponding adapter in your library version. Check the generic type returned by the conversion API and observe only the terminal signal rather than fabricating a dummy value if business logic does not need one.

With `Single`, `Maybe`, and `Completable`, define how empty, success, and error map to Mono. Do not assume all types are interchangeable: Single has no empty branch, whereas Maybe can complete without emitting a value.

## 7. Demand and Cancellation Across Library Boundaries

A Reactive Streams–compliant adapter must forward both demand and cancellation:

- Reactor subscriber calls `request(n)`; the request is forwarded to the RxJava publisher.
- Reactor subscriber cancels; the upstream subscription is canceled.
- RxJava emits `onNext`, `onError`, or `onComplete`; Reactor receives the same signal type.
- Neither publisher may emit `null` via `onNext`.

For example, a Reactor consumer requests only the first two elements:

~~~java
Flux<Integer> values = Flux.from(
    Flowable.range(1, 100)
);

StepVerifier.create(values, 2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();
~~~

Downstream requests only two elements and then cancels. Cancellation must travel through the adapter to the Flowable so the source has a chance to stop. If the source performs a non-cancellable side effect—such as a request already sent to an external system—cancellation does not automatically undo that side effect.

When integrating a custom-written publisher or a non-standard adapter, verify that it honors demand, emits signals sequentially, and stops after cancel. Sharing the Publisher type across libraries does not fix bugs inside a custom publisher implementation.

## 8. Schedulers of the Two Libraries Do Not Merge Automatically

RxJava and Reactor each have their own schedulers:

| Intent | RxJava | Reactor |
| --- | --- | --- |
| Schedule subscription/source | `subscribeOn(...)` | `subscribeOn(...)` |
| Shift where downstream signals run | `observeOn(...)` | `publishOn(...)` |
| Scheduler for CPU computation | `Schedulers.computation()` | `Schedulers.parallel()` |
| Scheduler for blocking tasks | `Schedulers.io()` or suitable scheduler | `Schedulers.boundedElastic()` |

When converting a Flowable to a Flux, scheduler boundaries already placed in RxJava still apply to the RxJava upstream portion. Adding `publishOn` in Reactor introduces another scheduler switch on the Reactor side. The two scheduler systems do not automatically merge into one shared scheduler.

Example:

~~~java
Flowable<Integer> rxSource = Flowable.range(1, 10)
    .observeOn(io.reactivex.rxjava3.schedulers.Schedulers.computation())
    .map(this::cpuTransform);

Flux<Integer> reactorPipeline = Flux.from(rxSource)
    .publishOn(reactor.core.scheduler.Schedulers.parallel())
    .map(this::enrich);
~~~

The example has two thread-switching boundaries. They may be necessary if each library owns a separate stage of work, yet they can also add context switches and queues. When designing an integration, decide which library owns each stage and avoid placing redundant `observeOn` and `publishOn` calls out of habit.

`subscribeOn` on one side can affect the subscription thread of the publisher on the other side because subscription crosses the adapter. However, if both RxJava and Reactor set `subscribeOn`, operator order and subscription timing determine the actual effect. Only place scheduler boundaries where thread control is required; do not use schedulers to hide an unidentified blocking API.

## 9. Propagating Errors Across Adapters

`onError` is a Reactive Streams terminal signal. If an RxJava Flowable emits an error, Flux receives the corresponding error; if a Reactor Flux emits an error, Flowable receives the corresponding error. Errors can be handled on the side owning business logic or at the adapter depending on the contract:

~~~java
Flux<Order> orders = Flux.from(legacyOrderClient.findOrders())
    .onErrorMap(
        LegacyClientException.class,
        error -> new OrderLookupException("Unable to load orders", error)
    );
~~~

The example maps a legacy library-specific exception into a business domain exception so the Reactor side does not depend on internal error types. Do not turn every error into empty or a default value if consumers need to distinguish system failures from absent data.

Retry and fallback ordering also matters. Retries placed before or after the adapter can both re-subscribe to the upstream publisher, but a retry policy only makes sense if the source is safe to repeat. For operations with side effects, retries can duplicate transactions or send messages twice; an idempotency key or reconciliation mechanism is needed.

When cancellation and error happen concurrently, an error arriving after downstream has canceled may no longer be deliverable to the subscriber. Some libraries have mechanisms for reporting undeliverable errors via a global error handler. Configure the handler at the application level and record these errors instead of assuming every exception always reaches the final consumer's `onError`.

## 10. Hot/Cold Behavior Does Not Change Just by Switching Libraries

An adapter does not turn a hot source into a cold one, or vice versa:

- A `Flowable.defer(...)` can create a fresh source per subscription; converting it to Flux preserves that behavior.
- A hot Flowable may emit before a Flux subscriber subscribes; the adapter does not automatically replay missed data.
- A cold Flux converted to Flowable can still re-execute on each subscription.
- `share`, `publish`, `replay`, or `cache` can change the lifecycle where applied, but that policy must be chosen explicitly.

Example converting a hot Flowable:

~~~java
Flowable<Notification> hotNotifications = notificationBus.events();

Flux<Notification> notifications =
    Flux.from(hotNotifications);
~~~

If `notificationBus` does not replay, a late Reactor subscriber receives only notifications emitted after joining. If the newest state or history is needed, ask the source for replay/snapshot support or apply an appropriate retention policy.

## 11. Integrating Along Module Boundaries

In systems using both RxJava and Reactor, designate one library as the primary model for each module. For instance, an adapter wrapping an RxJava SDK can return `Flux<T>` to the rest of a Reactor application:

~~~java
final class RxJavaPaymentAdapter {
    private final LegacyPaymentClient client;

    Flux<PaymentEvent> paymentEvents() {
        return Flux.from(client.paymentEvents());
    }

    Mono<PaymentResult> charge(ChargeCommand command) {
        return Mono.from(client.charge(command).toFlowable());
    }
}
~~~

The snippet assumes `paymentEvents()` returns `Flowable<PaymentEvent>` and `charge()` returns RxJava `Maybe<PaymentResult>` or a type with an appropriate `toFlowable()`. If `charge()` is a Single, success always yields one value; if it is a Maybe, it can complete empty. The adapter must preserve that distinction.

A module boundary should be responsible for:

- Converting publisher types.
- Mapping internal exceptions to module exceptions.
- Choosing a backpressure strategy if the source is Observable.
- Specifying schedulers if the SDK has specific threading requirements.
- Preserving empty, cancellation, and hot/cold semantics.
- Defining contract tests for the adapter.

Do not let RxJava types leak through every layer of a Reactor application when most code only needs Mono/Flux. Conversely, if an existing module is standardized on RxJava, avoid bouncing back and forth between both libraries in every method without concrete benefit.

## 12. Testing Bidirectional Adapters

Tests should verify both data and the subscription contract. You can use `StepVerifier` for Reactor publishers and `TestSubscriber` for RxJava.

### RxJava Flowable to Reactor Flux

~~~java
Flowable<Integer> rxSource = Flowable.range(1, 3)
    .map(value -> value * 2);

Flux<Integer> reactorSource = Flux.from(rxSource);

StepVerifier.create(reactorSource)
    .expectNext(2, 4, 6)
    .verifyComplete();
~~~

The test verifies that elements and their order are forwarded.

### Reactor Flux to RxJava Flowable

~~~java
Flux<Integer> reactorSource = Flux.range(1, 3)
    .map(value -> value + 10);

Flowable<Integer> rxSource =
    Flowable.fromPublisher(reactorSource);

TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);
rxSource.subscribe(subscriber);

subscriber.assertNoValues();
subscriber.requestMore(2);
subscriber.assertValues(11, 12);
subscriber.cancel();
~~~

The Subscriber starts with zero demand, then requests two elements and cancels. This test checks whether the publisher honors demand across the adapter. You can add assertions for completion or cancellation state depending on the source.

### Testing Observable policies

When converting Observable to Flowable, test scenarios where the producer outpaces the consumer and verify the strategy:

- `ERROR`: consumer receives a backpressure error in the overflow scenario.
- `DROP`: receives only elements arriving under available demand per strategy semantics.
- `LATEST`: receives the newest value remaining once downstream is ready.
- `BUFFER`: receives all elements in finite-data tests, while testing load bounds in stress tests.

Do not use a small synchronous test to conclude that `BUFFER` is safe in production. Test large data volumes or mismatched producer/consumer speeds to uncover queue-growth risks.

## 13. Common Mistakes

- **Passing Observable directly into Flux.from:** Observable is not a Reactive Streams Publisher; convert via Flowable and pick a backpressure strategy.
- **Choosing BUFFER for unbounded sources:** A producer faster than the consumer can grow memory indefinitely.
- **Using LATEST for events needing auditing:** Intermediate updates can be replaced and lost.
- **Confusing Mono.from with asserting exactly one element:** Mono.from takes the first element and cancels upstream; it does not verify that the source emits only one element.
- **Assuming the adapter turns hot into cold:** Hot/cold behavior belongs to the source and sharing/replay operators, not the target type name.
- **Putting schedulers on both libraries without reason:** observeOn and publishOn can introduce extra queues and context switches.
- **Swallowing errors into empty:** Consumers cannot distinguish missing data from source failures.
- **Assuming cancel reverses side effects:** Sent requests or committed transactions require dedicated idempotency/compensation.
- **Mixing RxJava 2 and RxJava 3:** Packages and dependencies differ; standardize on one version or use a dedicated adapter.
- **Letting RxJava types spread across a Reactor app:** Boundary adapters keep module contracts consistent.
- **Not testing demand:** Tests verifying only values can miss backpressure or cancellation bugs.
- **Ignoring undeliverable errors:** Errors arriving after cancellation must be observed by a suitable global error handler.

## 14. Process for Choosing an Integration Approach

Before connecting RxJava with Reactor, determine:

1. Is the source `Flowable`, `Observable`, `Single`, `Maybe`, or `Completable`?
2. Does the source implement Reactive Streams Publisher?
3. If it is Observable, may data be buffered, dropped, replaced with latest, or trigger an overflow error?
4. Does the consumer need the entire stream, at most one element, or a single result?
5. Is the source cold or hot? Do late subscribers need replay or a snapshot?
6. Are demand and cancellation forwarded accurately across the adapter?
7. Which scheduler owns each stage? Are there redundant observeOn/publishOn boundaries?
8. Do errors need mapping, retry, or fallback? Is retry safe with side effects?
9. Does the adapter preserve empty, error, and complete semantics?
10. Do tests check data, demand, cancellation, backpressure, and errors?

RxJava and Reactor combine naturally when using Reactive Streams as the shared contract. `Flowable` is the direct bridge: use `Flux.from(flowable)` to bring RxJava into Reactor and `Flowable.fromPublisher(flux)` to bring Reactor into RxJava. `Mono.from` fits when at most one element is needed. For `Observable`, convert to Flowable and select a backpressure strategy based on data meaning. Adapters do not automatically alter hot/cold behavior, schedulers, errors, or source lifecycles. Place explicit conversion boundaries, keep one primary model per module, and test demand, cancellation, and terminal signals so integration never weakens Reactive Streams guarantees.
