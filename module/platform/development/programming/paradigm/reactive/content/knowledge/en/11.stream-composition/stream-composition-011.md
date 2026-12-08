# Stream Composition

## Empty, Error, and Non-Terminating Sources During Composition

When composing multiple Publishers, the outcome does not depend solely on data elements. Each source's termination state also determines whether the pipeline can emit results, complete, or must report an error. Three cases to distinguish are an empty source (empty), an erroring source (error), and a source that neither emits signals nor terminates (never).

In Project Reactor, **Mono.empty()** and **Flux.empty()** complete normally without emitting elements. **Mono.error(...)** and **Flux.error(...)** terminate with **onError**. **Mono.never()** and **Flux.never()** emit no **onNext**, **onComplete**, or **onError**. When these sources are combined with **merge**, **concat**, **zip**, **combineLatest**, or **when**, each operator reacts differently.

Understanding these three states prevents subtle bugs such as **zip** failing to produce a tuple, **concat** never reaching the next source, or **mergeDelayError** holding onto an error forever because one source never terminates.

### 1. Distinguishing empty, error, and never

The three Publisher types have distinct lifecycles:

| Source type | Emitted signal | Meaning |
| --- | --- | --- |
| Empty | Immediate **onComplete**, no **onNext** | No data, yet the operation completed normally |
| Error | **onError(error)** | The operation failed and terminated |
| Never | No signals emitted | Neither data nor termination info yet |

Example:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Customer> noCustomer = Mono.empty();
Flux<Order> noOrders = Flux.empty();

Mono<Customer> failed =
    Mono.error(new IllegalStateException("customer service unavailable"));

Flux<Order> failedOrders =
    Flux.error(new IllegalArgumentException("invalid query"));

Mono<Long> pendingForever = Mono.never();
Flux<Event> liveButSilent = Flux.never();
~~~

**empty** is not equivalent to **null**. Reactive Streams does not allow a Publisher to emit **null** via **onNext**. When a query might not find a record, **Mono.empty()** represents a valueless result. **Mono.justOrEmpty(nullableValue)** is also helpful when converting a potentially **null** Java value into a Mono.

**error** is an explicit failure outcome. The Subscriber receives the terminal signal **onError**; that same subscription does not continue emitting elements after the error.

**never** is typically used in testing or to represent a source that may wait indefinitely. It is not the way to represent a query with no results: a query with no results should use empty so the subscriber knows the operation finished.

### 2. Impact of the three states on composition operators

Composition operators have different goals, so their handling of empty, error, and never differs as well:

| Operator | On empty | On error | On never |
| --- | --- | --- | --- |
| **merge** | Adds no elements; other sources keep running | Error propagates immediately; cancels remaining sources | Merged stream does not complete while never source stays active |
| **concat** | Skips empty source and subscribes to next source | Stops chain and propagates error | Never subscribes to next source if never source comes first |
| **zip** | Cannot form tuple; completes empty once a source finishes without a value | Propagates error | Waits for value from never source so no tuple is produced |
| **combineLatest** | Cannot form combination if a source completes without emitting a value | Propagates error | Cannot form combination if never source has not emitted a value |
| **when** | Treats empty as successful completion | Error fails coordination | Does not complete while never source has not ended |

This is operator-level behavior. When adding **switchIfEmpty**, **onErrorResume**, **timeout**, **take**, or another recovery operator, downstream behavior can change according to the declared policy.

### 3. merge: empty sources do not block other sources

**Flux.merge** emits elements from multiple sources as they arrive. An empty source simply completes without contributing elements; other sources continue:

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> merged =
    Flux.merge(
        Flux.just(1, 2),
        Flux.<Integer>empty(),
        Flux.just(3, 4)
    );
~~~

The result contains **1**, **2**, **3**, **4** (interleaving order may depend on emission timing of asynchronous sources). The empty source neither creates dummy elements nor drops data from remaining sources.

If one source in **merge** emits an error, the error propagates downstream immediately under the default fail-fast policy. Remaining active subscriptions receive a cancellation request:

~~~java
Flux<Integer> merged =
    Flux.merge(
        Flux.just(1, 2),
        Flux.error(new IllegalStateException("source failed")),
        Flux.just(3, 4)
    );
~~~

Do not assume elements **3** and **4** are guaranteed to be emitted before the error. Synchronous sources may emit in subscription order, while asynchronous sources depend on execution scheduling. When the error reaches downstream, remaining branches can be cancelled before finishing emission.

If one source is **Flux.never()**, **merge** can still emit data from other finite sources, yet the overall stream cannot complete while the never source remains participating:

~~~java
Flux<Integer> merged =
    Flux.merge(
        Flux.just(10, 20),
        Flux.<Integer>never()
    );
~~~

The Subscriber receives **10** and **20**, but never receives **onComplete**. If business logic needs a finite result, bound long-lived sources with timeout, take, or deliberate cancellation.

### 4. mergeDelayError: error is delayed, yet never can still hold the stream

**mergeDelayError** lets remaining sources continue emitting after one source errors. The error is forwarded downstream only when the involved sources finish:

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> delayed =
    Flux.mergeDelayError(
        16,
        Flux.<Integer>error(new IllegalStateException("source A failed")),
        Flux.just(10, 20),
        Flux.just(30)
    );
~~~

Successful sources still get the chance to emit **10**, **20**, and **30**; afterward downstream receives the error. If multiple sources error, Reactor can forward an aggregated exception containing the component errors.

However, if a non-terminating source is added:

~~~java
Flux<Integer> delayedForever =
    Flux.mergeDelayError(
        16,
        Flux.<Integer>error(new IllegalStateException("source A failed")),
        Flux.just(10, 20),
        Flux.<Integer>never()
    );
~~~

The error has been recorded, yet the never source emits no terminal signal. Hence the condition to forward the error downstream is never satisfied. Elements from finite sources can still reach downstream, while the error may be held back indefinitely.

Delay error is suitable when all sources have finite lifecycles or explicit time bounds. For long-lived sources like WebSockets or event buses, define clearly when they end, or use another structure to report errors per source individually.

### 5. concat: a never source blocks subsequent sources

**Flux.concat** subscribes to and consumes each source in sequence. The next source is subscribed only after the current source completes:

~~~java
import reactor.core.publisher.Flux;

Flux<String> sequence =
    Flux.concat(
        Flux.just("A", "B"),
        Flux.<String>empty(),
        Flux.just("C", "D")
    );
~~~

The second source is empty so it is skipped; then the third source is subscribed. The result is **A**, **B**, **C**, **D**, followed by completion.

If one source errors, **concat** stops the chain at that source and does not subscribe to subsequent sources:

~~~java
Flux<String> sequence =
    Flux.concat(
        Flux.just("A"),
        Flux.error(new IllegalStateException("step failed")),
        Flux.just("B")
    );
~~~

The Subscriber receives **A**, then receives the error. The source emitting **B** is not subscribed in this consumption.

If the first source is never, **concat** never moves on to the next source:

~~~java
Flux<String> sequence =
    Flux.concat(
        Flux.<String>never(),
        Flux.just("will not be reached")
    );
~~~

This is a direct consequence of sequential semantics: the operator requires **onComplete** from the current source before subscribing to the next source. If a source may stay silent indefinitely, set a timeout or define a stopping condition.

### 6. zip: every source must have an element to build a tuple

**zip** combines elements by position. To construct a tuple, every source must provide a corresponding element. With Monos, if one source completes empty before emitting a value, no tuple can be formed, so the zip result completes empty:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.function.Tuple2;

Mono<Tuple2<Customer, Address>> profile =
    Mono.zip(
        customerClient.findCustomer(customerId),
        addressClient.findPrimaryAddress(customerId)
    );
~~~

If **findCustomer** returns **Mono.empty()**, there is no Customer–Address tuple. This is not an error; it is an empty result of the combination. If one source emits an error, zip terminates with an error. If one source is never, zip must wait for a value from that source and thus cannot emit a tuple.

Example zip with an empty source:

~~~java
Mono<Tuple2<String, Integer>> combined =
    Mono.zip(
        Mono.just("order-42"),
        Mono.<Integer>empty()
    );
~~~

**combined** completes empty. In business design, decide whether missing one component means no combined result exists, or whether a default value is needed to still form a tuple.

### 7. Converting empty to a value before zip

If business rules want to keep results from sources that have data and explicitly represent a source without data, **singleOptional()** can be used before zip:

~~~java
import java.util.Optional;

import reactor.core.publisher.Mono;
import reactor.util.function.Tuple2;

Mono<Tuple2<Optional<Customer>, Optional<Address>>> profile =
    Mono.zip(
        customerClient.findCustomer(customerId).singleOptional(),
        addressClient.findPrimaryAddress(customerId).singleOptional()
    );
~~~

Each Mono after **singleOptional()** always emits an **Optional**: **Optional.of(value)** if data exists, or **Optional.empty()** if the source completes empty. This allows zip to form a tuple even when a source has no value.

This is also helpful when you need to guarantee every inner Publisher is subscribed to finish its work. Zip can terminate early once it knows no tuple can be formed; if all independent tasks must run, convert empty to a representative value before coordinating, or use **Mono.when** if you only need to wait for completion.

Do not replace empty with a dummy object if that object could be mistaken for real data. **Optional** makes the missing-data state explicit in the result type.

### 8. combineLatest: waiting for the first value from all sources

**combineLatest** emits results once every source has emitted at least one value. Afterward, each time a source emits a new value, the operator combines that new value with the latest values of the remaining sources:

~~~java
import reactor.core.publisher.Flux;

Flux<String> summary =
    Flux.combineLatest(
        Flux.just("PAID"),
        Flux.just("PACKING", "SHIPPED"),
        (payment, shipping) -> payment + ":" + shipping
    );
~~~

The payment source emits **PAID**; the shipping source emits statuses. Once both sources have values, results are created from the latest values. A source that completes after emitting a value still leaves its last value available to combine with subsequent updates from other sources.

If a source completes without ever emitting a value, no initial combination can be formed; the combined stream can complete without emitting results. If a source is never and has not emitted a value, other sources can emit, yet no combination is generated. If the never source also does not terminate, the subscriber receives no terminal signal from the combination.

Therefore, when using **combineLatest**, identify which sources must have an initial value. For sources that may be empty, **defaultIfEmpty** can supply a default value or map to **Optional** to retain missing-data semantics.

### 9. when: coordinating completion signals only

**Mono.when** fits when you need to wait for multiple tasks to complete without merging data values:

~~~java
import reactor.core.publisher.Mono;

Mono<Void> completed =
    Mono.when(
        auditService.write(event),
        notificationService.send(event),
        metricsService.record(event)
    );
~~~

A Publisher that completes empty is treated as completing successfully. If one task emits an error, **when** defaults to propagating the error immediately and cancelling remaining active tasks. If one task is never, **when** cannot complete until that task ends.

**Mono.whenDelayError** delays error propagation until Publishers finish. Like **mergeDelayError**, a never source can hold the error indefinitely. Only use delay error when tasks have finite lifecycles or appropriate timeouts.

### 10. Choosing behavior for empty sources

If an empty source is a normal business case, decide how to represent it before combining:

~~~java
import reactor.core.publisher.Mono;

Mono<Customer> customer =
    customerClient.findCustomer(customerId)
        .switchIfEmpty(Mono.defer(() ->
            customerRepository.findArchivedCustomer(customerId)
        ));
~~~

**switchIfEmpty** switches to the fallback source only when the first source completes without emitting a value. Use **defer** for the fallback source if the repository call needs to be deferred until actually needed.

If a default value is needed:

~~~java
import reactor.core.publisher.Mono;

Mono<ShippingStatus> status =
    shippingClient.findStatus(orderId)
        .defaultIfEmpty(ShippingStatus.UNKNOWN);
~~~

Now an empty source becomes an **UNKNOWN** value, allowing zip or combine operations to proceed. Ensure the default value has clear business meaning; do not turn missing data into a fake success state.

### 11. Choosing behavior for error sources

Errors should be classified by recoverability. If an alternative source exists:

~~~java
import reactor.core.publisher.Mono;

Mono<Customer> customer =
    customerClient.findCustomer(customerId)
        .onErrorResume(ServiceUnavailableException.class, error ->
            backupCustomerClient.findCustomer(customerId)
        );
~~~

**onErrorResume** switches to the fallback source only for the selected error type. Other errors still propagate downstream. Placing recovery inside each branch prior to combining allows a branch's individual error to be handled without failing the entire merge.

If you want to keep error info as data, you can use a result type with a status field or **materialize()** to represent signals. This requires careful design because **materialize** turns terminal signals into signal data; it does not make a never source emit a result on its own.

### 12. Bounding never or silent sources

A Publisher that emits no signals can make a pipeline wait forever. Depending on intent, it can be bounded with timeout or take:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;

Flux<Event> boundedEvents =
    eventClient.events()
        .timeout(Duration.ofSeconds(15));

Flux<Event> firstHundred =
    eventClient.events()
        .take(100);

Flux<Event> forThirtySeconds =
    eventClient.events()
        .take(Duration.ofSeconds(30));
~~~

**timeout(Duration)** emits an error if no matching signal arrives within the specified duration. With Flux, default timeout monitors the idle gap between signals; a source can still run for a long time if it keeps emitting data steadily. **take(100)** completes after 100 elements, yet if a never source emits nothing, it still waits. **take(Duration)** ends after the duration elapses, even if the source emits no data.

If you want to turn a timeout into a fallback source, use the timeout overload with a fallback:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;

Mono<Config> config =
    configClient.fetch()
        .timeout(
            Duration.ofSeconds(2),
            Mono.just(Config.defaults())
        );
~~~

When the source emits no signal within the deadline, the subscriber receives the default configuration. Distinguish timeout fallback from empty fallback: **switchIfEmpty** does not run simply because a source is silent; it runs only when the source emits **onComplete** without elements.

### 13. Cancellation is how to stop a source without waiting

If the subscriber no longer needs data, it can cancel the subscription. In Reactor, **subscribe** variants typically return a **Disposable**:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

Disposable subscription =
    Flux.<Event>never()
        .subscribe(this::handleEvent);

// When the owning component no longer needs the stream:
subscription.dispose();
~~~

Cancellation asks the source to stop emitting data for that subscription. It is not **onComplete** and does not turn a never source into a normally completed source. With external APIs that do not support cancellation, the adapter still needs a mechanism to close listeners or corresponding resources.

Do not use **block()** or **verifyComplete()** on a never Publisher in regular tests because the call will wait forever. Test cancellation or set a test timeout instead.

### 14. Testing empty, error, and never with StepVerifier

Testing each source type verifies the proper terminal signal:

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.create(Mono.<String>empty())
    .verifyComplete();

StepVerifier.create(
        Mono.<String>error(new IllegalStateException("unavailable"))
    )
    .expectErrorMessage("unavailable")
    .verify();

StepVerifier.create(Mono.<String>never())
    .thenCancel()
    .verify();
~~~

For an empty source, verify completion without elements. For an error source, verify the error. For a never source, explicitly cancel the subscription; do not wait for completion.

Testing **zip** with an empty source:

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<?> zipped =
    Mono.zip(
        Mono.just("order-42"),
        Mono.<Integer>empty()
    );

StepVerifier.create(zipped)
    .verifyComplete();
~~~

If business logic needs to preserve missing-data status, test the version using **singleOptional()**:

~~~java
import java.util.Optional;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.function.Tuple2;

import static org.junit.jupiter.api.Assertions.assertEquals;

Mono<Tuple2<Optional<String>, Optional<Integer>>> zipped =
    Mono.zip(
        Mono.just("order-42").singleOptional(),
        Mono.<Integer>empty().singleOptional()
    );

StepVerifier.create(zipped)
    .assertNext(tuple -> {
        assertEquals(Optional.of("order-42"), tuple.getT1());
        assertEquals(Optional.empty(), tuple.getT2());
    })
    .verifyComplete();
~~~

This test confirms zip creates a tuple containing one present value and one absent value represented by **Optional.empty()**.

### 15. Testing merge and concat when never is present

With **merge**, finite sources still emit data even if another source is never, yet the stream does not complete. Test by receiving elements and then cancelling:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> merged =
    Flux.merge(
        Flux.just(1, 2),
        Flux.<Integer>never()
    );

StepVerifier.create(merged)
    .expectNext(1, 2)
    .thenCancel()
    .verify();
~~~

With **concat**, a preceding never source prevents subsequent sources from being subscribed:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertFalse;

AtomicBoolean secondSubscribed = new AtomicBoolean();

Flux<Integer> sequence =
    Flux.concat(
        Flux.<Integer>never(),
        Flux.defer(() -> {
            secondSubscribed.set(true);
            return Flux.just(3);
        })
    );

StepVerifier.create(sequence)
    .thenCancel()
    .verify();

assertFalse(secondSubscribed.get());
~~~

After cancelling the subscription, the flag remains **false**: the second source has not been subscribed because the first source has not completed. This test confirms the sequential property of **concat**.

### 16. Design decision table

| Situation | Question to answer | Direction to handle |
| --- | --- | --- |
| A source may be empty | Is missing data normal or a business error? | Keep empty, use **defaultIfEmpty**, **switchIfEmpty**, or **singleOptional** |
| A source may error | Is there a fallback source or individual error result? | **onErrorResume**, turn error into data, or let error terminate pipeline |
| A source may be never | When must the source emit or terminate? | **timeout**, **take(Duration)**, cancellation, or source-closing protocol |
| Combining with merge | Should one source's error cancel other sources? | Choose **merge** or **mergeDelayError** |
| Combining with concat | Is it acceptable for an earlier source to make later sources wait? | Bound source duration and chain ordering |
| Combining with zip | Must every source have a value? | Use **singleOptional** or default values if a tuple is needed |
| Waiting for multiple tasks | Only need all to complete or need to merge data? | **Mono.when** or **Mono.whenDelayError** |

When composing Publishers in Project Reactor, treat empty as completion without data, error as terminal failure, and never as no signal to decide the next step. **merge** prioritizes emitting data from active sources; **concat** awaits each source in order; **zip** requires values from all sources; **combineLatest** requires initial values from all sources; and **when** cares only about completion. Choosing the right operator and adding fallbacks or time bounds in the right places keeps **Mono**/**Flux** pipelines from waiting indefinitely, preserves the meaning of missing data, and handles errors according to business requirements.
