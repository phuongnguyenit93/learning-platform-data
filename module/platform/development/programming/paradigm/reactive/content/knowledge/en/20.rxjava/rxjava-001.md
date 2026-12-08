# Observable, Flowable, Single, Maybe, and Completable

RxJava provides several reactive source types to describe how many values an operation can emit. Choosing the right type lets an API signature clearly express its data contract: a stream that can emit many elements, a result that must be present, a result that may be absent, or an operation that only signals completion. Type selection also affects how an application handles backpressure, composes tasks, and writes tests.

The five common types are Observable, Flowable, Single, Maybe, and Completable. Observable and Flowable emit from zero to many elements; the main difference is that Flowable supports Reactive Streams backpressure. Single emits exactly one value or an error. Maybe emits at most one value or completes empty. Completable represents only completion or an error, emitting no data values.

This lesson belongs to the **RxJava** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice Mono, Flux, operator composition, schedulers, error handling, and Java pipeline testing. Understanding RxJava types helps you choose the right contract when integrating other reactive libraries in the Java ecosystem.

The examples use RxJava 3 APIs. Names such as orderRepository, cache, or notificationService represent application components; add the corresponding imports and domain types when applying them in a project.

## Learning Objectives

After this lesson, you can:

- Distinguish the cardinality contracts of Observable, Flowable, Single, Maybe, and Completable.
- Choose the appropriate type for a data source and API requirements.
- Explain the role of backpressure in Flowable and the limitations of Observable.
- Convert between types while preserving data semantics.
- Combine types in a pipeline using flatMap, zip, andThen, and related operators.
- Test values, completion, errors, and demand with TestObserver and TestSubscriber.

## 1. Viewing the Five Types Through Their Data Contracts

The starting point when choosing a type is asking: how many values can a subscription emit?

| Type | Successful values | Successful termination | Backpressure |
|---|---:|---|---|
| Observable<T> | 0 to many | onComplete | Does not support request(n) |
| Flowable<T> | 0 to many | onComplete | Yes, per Reactive Streams |
| Single<T> | Exactly one | onSuccess(value) | Does not use Flowable's demand contract |
| Maybe<T> | 0 or one | onSuccess(value) or empty onComplete | Does not use Flowable's demand contract |
| Completable | No values | onComplete | Does not use Flowable's demand contract |

Observable and Flowable both fit multiple elements, but use different source contracts. Observable implements RxJava's ObservableSource and emits at the source's pace; it is not a Reactive Streams Publisher. Flowable implements org.reactivestreams.Publisher, so downstream can request a number of elements via request(n). When a source can emit faster than a consumer, Flowable provides mechanisms to handle that mismatch.

Single, Maybe, and Completable express more specific cardinalities. They implement RxJava's own source contracts and do not directly implement Reactive Streams Publisher like Flowable does. When you need to pass them into an API that accepts Flowable or Observable, you can convert them explicitly.

You can visualize this as:

~~~text
RxJava reactive sources
|
+-- Multiple elements
|   |-- Observable: push, no request(n)
|   `-- Flowable: Reactive Streams, with backpressure
|
`-- Single-operation tasks
    |-- Single: exactly one value
    |-- Maybe: zero or one value
    `-- Completable: no value
~~~

Classification diagram by the number of successful values. Observable and Flowable differ in backpressure; Maybe can complete empty, whereas Completable always emits no data.

## 2. Observable: Multi-Element Stream Without Backpressure

Observable represents a source that can emit zero, one, or many elements, and then complete or emit an error:

~~~java
Observable<String> names =
    Observable.just("An", "Bình", "Chi");

Observable<Integer> numbers =
    Observable.range(1, 5);
~~~

Observable is often suitable for event streams whose rate is controlled at the application layer, UI data, or small finite sources. It is also useful when integrating callback APIs that do not provide a demand mechanism.

An Observable subscriber does not send request(n). If the source emits faster than the processing step, Observable does not throttle the source according to Reactive Streams. Operators such as buffer, sample, debounce, or observeOn can change how data is processed and stored, but they do not turn Observable into a backpressure-enabled source.

For example:

~~~java
Observable<UiEvent> uiEvents =
    view.clickEvents()
        .observeOn(Schedulers.computation())
        .map(this::toUiEvent);
~~~

observeOn shifts downstream signals to another scheduler. It does not itself limit how many events the source can emit; if the producer is persistently faster than the consumer, queues between schedulers can grow.

Use Observable when the source contract and load allow push-style processing, or when a drop/batching policy for events is clearly defined. If you need to coordinate demand with the source via Reactive Streams, consider Flowable.

## 3. Flowable: Multi-Element Stream With Backpressure

Flowable represents a Publisher that can emit many elements and follows the Reactive Streams demand mechanism. The Subscriber requests the number of elements it is ready to receive. The source may only emit within the limit of the requested demand.

~~~java
Flowable<Integer> values =
    Flowable.range(1, 1_000)
        .map(value -> value * 2);
~~~

Flowable fits data sources that can throttle according to requests or pipelines that need to control the amount of data being consumed. Sources such as range, iterable, and many reactive clients can support demand directly.

### Observing demand with TestSubscriber

~~~java
TestSubscriber<Integer> subscriber =
    new TestSubscriber<>(0L);

Flowable.range(1, 5).subscribe(subscriber);

subscriber.assertNoValues();

subscriber.request(2);
subscriber.assertValues(1, 2);

subscriber.cancel();
~~~

TestSubscriber starts with zero demand, so it receives no elements yet. After request(2), the subscriber receives exactly the first two values. Canceling ends the subscription's consumption demand.

In applications, demand is typically managed by operators and the final subscriber. When implementing a Subscriber yourself, follow the Reactive Streams rules: request positive counts, do not emit beyond demand, and do not emit further signals after cancel or a terminal signal.

### Sources that do not support backpressure

A callback or device may emit data at its own pace and cannot wait for requests. When converting such a source into a Flowable, you must choose a BackpressureStrategy:

~~~java
Flowable<SensorReading> readings =
    Flowable.create(emitter -> {
        SensorRegistration registration =
            sensor.register(emitter::onNext);

        emitter.setCancellable(registration::dispose);
    }, BackpressureStrategy.LATEST);
~~~

The example uses LATEST to keep the most recent value when downstream has not caught up. Registration and the sensor API are illustrative application types; registration errors and stopping the sensor must also be handled according to the actual SDK contract.

If the SDK can invoke callbacks from multiple threads concurrently, serialize the signals before emitting—for example, by using an emitter on which serialize() has been called. Attaching setCancellable is also crucial: when the subscriber cancels, the sensor registration must be disposed to stop callbacks and avoid retaining resources.

Common strategies:

| BackpressureStrategy | Behavior | When appropriate |
|---|---|---|
| BUFFER | Buffers elements waiting for demand | Need to retain data and have a clear load limit; the default buffer can grow large |
| DROP | Drops incoming elements when there is no demand | Excess data can be discarded |
| LATEST | Keeps the latest value, replacing the older pending value | Only the most recent state is needed |
| ERROR | Emits an error when unable to forward due to lack of demand | Want to detect a consumer falling behind |
| MISSING | Applies no policy at the source | The application will handle backpressure at a later step |

BUFFER is not a safe infinite-memory solution. If the average arrival rate exceeds the processing rate for a long time, the queue can still grow until memory is exhausted. DROP and LATEST intentionally lose data; use them only when the business domain allows it. ERROR turns falling behind into an error signal so the calling layer can decide what to do next.

Flowable does not automatically slow down an external device or callback. When a source does not support demand, the backpressure strategy decides which data is kept, dropped, or turned into an error.

## 4. Single: One Required Value

Single represents an operation that succeeds with exactly one value or terminates with an error. It does not emit onComplete after onSuccess; onSuccess itself is the successful completion signal.

~~~java
Single<Customer> customer =
    Single.fromCallable(() ->
        customerRepository.findRequired(customerId)
    );
~~~

Single fits queries that must return a result, computations that return one value, or service calls that return a single response. If no data is found, the repository layer needs to represent that situation as an appropriate error, or the API should use Maybe if absence is a normal outcome.

Single.fromCallable requires the function to return a non-null value. If the function returns null, Single emits a NullPointerException; when null means “no result”, use Maybe.fromCallable to represent the empty branch.

Example of combining two single results:

~~~java
Single<CustomerView> view =
    Single.zip(
        customerRepository.findRequired(customerId),
        accountRepository.loadBalance(customerId),
        CustomerView::new
    );
~~~

zip waits for both Singles to emit successfully and then combines the two values. If one source errors, the combined result emits an error. The combiner function should be fast and not perform blocking I/O.

Some common operators:

- map transforms one value into another value.
- flatMap chains into another Single when the next step also returns one value.
- onErrorReturn or onErrorResume provides a fallback value or fallback source on error.
- toMaybe converts a required-single-value contract into a nullable/empty-capable contract.
- ignoreElement discards the value and preserves the completion result as a Completable.

If the function inside Single.fromCallable performs blocking I/O, specify an appropriate scheduler:

~~~java
Single<Customer> customer =
    Single.fromCallable(() ->
        blockingRepository.findRequired(customerId)
    )
    .subscribeOn(Schedulers.io());
~~~

subscribeOn schedules where the subscription and source work begin running. Switching schedulers does not make a blocking API non-blocking; it only isolates blocking work from inappropriate threads.

## 5. Maybe: Zero or One Value

Maybe represents a result that may exist or be absent. When data is present, it emits onSuccess(value). When there is no data, it emits onComplete without an onNext. It can also emit onError.

~~~java
Maybe<Customer> cachedCustomer =
    Maybe.fromCallable(() ->
        customerCache.find(customerId)
    );
~~~

In the example, if the function returns null, Maybe.fromCallable completes empty. If there is a Customer, it emits exactly one value. If the function throws an error, Maybe emits onError.

Maybe is suitable for:

- Looking up a record that may not exist.
- Reading a cache value that may not have been populated yet.
- Finding the first element in a source that may be empty.
- Optional operations without using null as a data signal.

Example fallback when the cache has no data:

~~~java
Maybe<Customer> customer =
    customerCache.find(customerId)
        .switchIfEmpty(
            customerRepository.findOptional(customerId)
        );
~~~

switchIfEmpty subscribes to the fallback source when Maybe completes without emitting a value. If the first source emits a Customer, the fallback source is not used.

You can convert Maybe to Single when you need to supply a default value or an error if empty:

~~~java
Single<Customer> requiredCustomer =
    customer
        .switchIfEmpty(Maybe.error(
            new CustomerNotFoundException(customerId)
        ))
        .toSingle();
~~~

Distinguish whether “not found” is normal or a business error. If the calling API strictly requires a result, Single or a specific error can express the contract more clearly. If absence is normal, keeping Maybe forces the caller to handle the empty branch.

## 6. Completable: Caring Only About Completion

Completable represents an operation that does not need to return a data value. It terminates with onComplete or onError:

~~~java
Completable saveOrder =
    Completable.fromAction(() ->
        orderRepository.save(order)
    );
~~~

The example uses fromAction to wrap a synchronous action. If the repository has a reactive API, you should preserve the repository's Publisher instead of calling a blocking method inside fromAction.

Completable is often suitable for:

- Saving or updating data when the caller only needs to know success or failure.
- Sending a control command that returns no payload.
- Clearing a cache or releasing a resource.
- Completing a cleanup workflow.

You can chain multiple operations in order:

~~~java
Completable workflow =
    orderRepository.save(order)
        .andThen(notificationService.sendOrderCreated(order))
        .andThen(auditService.record(order));
~~~

andThen only subscribes to the next step after the previous step completes successfully. If an earlier step emits an error, subsequent steps do not run and the error is forwarded downstream.

If you need to retrieve a value after a Completable, use andThen with Single or Maybe:

~~~java
Single<OrderReceipt> receipt =
    orderRepository.save(order)
        .andThen(receiptRepository.createFor(order));
~~~

Completable has no onNext. Therefore, do not use it if the caller needs an ID, status, or computed result; use Single or Maybe depending on the result's cardinality.

## 7. Choosing a Type Based on Business Requirements

| Requirement | Type to consider | Reason |
|---|---|---|
| A push event stream, no demand needed | Observable | Simple API for sources that do not support backpressure |
| A data stream that can throttle by request | Flowable | Supports Reactive Streams and backpressure |
| A query that must return exactly one record | Single | Contract mandates one value |
| A query that may find no record | Maybe | Clearly expresses an empty result |
| A command that only needs to report success or error | Completable | Emits no unnecessary payload |
| A hot source emitting faster than the consumer | Flowable with an appropriate backpressure strategy | Choose how to buffer, drop, keep latest, or error |
| Need to preserve every business event | Flowable or an appropriate durable storage mechanism | Do not use data-dropping strategies |

Do not choose a type based solely on the current number of items. Choose based on the contract the caller needs to rely on. If an API returns Single when data might actually be absent, the caller will have to handle an error instead of an empty branch. If an API returns Observable for a source that can emit very fast, the application takes responsibility for rate and memory.

## 8. Converting Between Types

RxJava allows type conversions to connect components with different contracts. When converting, pay attention to whether the operation changes cardinality or backpressure.

### Relation to Mono and Flux in Reactor

When integrating RxJava with Project Reactor, you can use the following table to compare contracts. This is a comparison of cardinality and backpressure, not a claim that both APIs have all the same operators or identical signal emission behavior:

| RxJava | Closest Reactor equivalent | Points to remember |
|---|---|---|
| Flowable<T> | Flux<T> | Both are multi-element streams supporting Reactive Streams backpressure |
| Observable<T> | No direct equivalent | Observable does not propagate demand; when converting to Flux you must choose how to handle the push source |
| Single<T> | Mono<T> | Single requires one value; Mono can complete empty |
| Maybe<T> | Mono<T> | Both represent zero or one value |
| Completable | Mono<Void> | Both can represent only complete/error without emitting a payload |

When converting between libraries, clearly define how empty, error, cancellation, and backpressure map across. In particular, never assume a Single can complete empty like a Mono.

### Observable and Flowable

~~~java
Observable<Event> observable =
    legacyEventSource();

Flowable<Event> buffered =
    observable.toFlowable(BackpressureStrategy.BUFFER);

Observable<Event> withoutDemand =
    buffered.toObservable();
~~~

toFlowable requires choosing a backpressure strategy because the source Observable does not receive demand. Choose BUFFER, DROP, LATEST, ERROR, or MISSING according to the data characteristics. Converting Flowable back to Observable loses the ability to propagate demand across the Observable interface.

### Single and Maybe

~~~java
Single<Customer> required =
    customerRepository.findRequired(customerId);

Maybe<Customer> optional =
    required.toMaybe();
~~~

toMaybe relaxes the contract to allow empty, even though a successful Single always has a value. The reverse direction requires deciding how to handle an empty Maybe:

~~~java
Single<Customer> required =
    optional.toSingle(defaultCustomer);
~~~

You can supply a default value or turn empty into an error with the corresponding operators. Do not automatically substitute null because null is not a valid onNext value in RxJava.

### Discarding the value and keeping the completion signal

Single or Maybe can be converted to Completable when the caller only needs to know that the operation completed:

~~~java
Completable saved =
    orderRepository.saveAndReturnOrder(order)
        .ignoreElement();
~~~

ignoreElement discards the payload and preserves the complete/error signal. Use this when the return value is no longer needed in later steps.

### Combining Completable with a value-producing source

~~~java
Single<Order> savedOrder =
    orderRepository.save(order)
        .andThen(Single.fromCallable(() ->
            orderRepository.findRequired(order.id())
        ));
~~~

andThen guarantees the read step only runs after the save step completes. If save errors, the read step is not subscribed to.

## 9. Combining Types in a Single Pipeline

An application often involves multiple cardinalities. For example, an order stream emits many orders; each order needs a Single to look up the customer; sending a notification returns a Completable.

~~~java
Flowable<Order> orders =
    orderEventSource();

Flowable<NotificationResult> notifications =
    orders.flatMapSingle(order ->
        customerRepository.findRequired(order.customerId())
            .flatMap(customer ->
                notificationService.send(customer, order)
                    .andThen(Single.just(
                        NotificationResult.sent(order.id())
                    ))
            ),
        false,
        8
    );
~~~

The example illustrates transforming a Flowable<Order> into a Flowable<NotificationResult>. flatMapSingle pairs each source element with a Single; the concurrency parameter limits simultaneous inner tasks to at most eight. The second parameter is delayErrors: false means errors are forwarded immediately according to the operator's policy rather than waiting for the remaining inner sources to complete.

If output order must follow order arrival order, consider concatMapSingle. It processes each inner Single in source order, at the cost of reduced concurrency.

When a step only needs to signal completion, you can use Completable in an andThen chain. When a value is needed, use Single or Maybe. Keep specific types as long as possible so pipeline signatures express exactly what each step guarantees.

## 10. Error Handling and Terminal Signals

All RxJava types can emit onError, but their success signals differ:

| Type | Success | Error |
|---|---|---|
| Observable | 0..N onNext then onComplete | onError |
| Flowable | 0..N onNext per demand then onComplete | onError |
| Single | One onSuccess | onError |
| Maybe | One onSuccess or empty onComplete | onError |
| Completable | onComplete | onError |

Some error-handling operators:

- onErrorReturn replaces an error with a fallback value, suitable for Observable, Flowable, or Single.
- onErrorResumeNext switches to a fallback source on error.
- onErrorComplete turns an error into empty completion for types that support this operation, typically used when the error is acceptable by policy.
- retry re-subscribes to the source; ensure side effects are safe to repeat or have an idempotency mechanism.

Example with Maybe:

~~~java
Maybe<Customer> customer =
    customerCache.find(customerId)
        .onErrorResumeNext(error -> {
            log.warn("Cache failed, reading primary source", error);
            return customerRepository.findOptional(customerId);
        });
~~~

Example with Completable:

~~~java
Completable cleanup =
    resource.close()
        .onErrorComplete(error -> {
            log.error("Unable to close resource", error);
            return false;
        });
~~~

In the second example, the predicate returning false keeps the error; only when the predicate returns true is the error converted to complete. Do not swallow all cleanup errors if doing so leaves resources held without alerting the system.

With Single, a “not found” case cannot be represented by empty completion; use Maybe or convert it into a specific domain error. With Completable, there is no value to carry a result code; if the caller needs success details, return Single or a data-bearing type.

## 11. Testing With TestObserver and TestSubscriber

RxJava provides TestObserver for Observable, Single, Maybe, and Completable; TestSubscriber is used for Flowable. These tools let you assert data, terminal signals, errors, and demand without manual subscription in most unit tests.

### Observable

~~~java
Observable.just("A", "B", "C")
    .test()
    .assertResult("A", "B", "C");
~~~

assertResult verifies the exact values in order, no errors, and source completion.

### Flowable and demand

~~~java
TestSubscriber<Integer> subscriber =
    new TestSubscriber<>(0L);

Flowable.range(1, 4).subscribe(subscriber);

subscriber.assertNoValues();

subscriber.request(2);
subscriber.assertValues(1, 2);

subscriber.cancel();
~~~

The test verifies that the source respects zero initial demand and only emits two elements after request(2).

### Single

~~~java
Single.just("saved")
    .test()
    .assertValue("saved")
    .assertNoErrors();
~~~

Single emits exactly one value. Errors can be tested with assertError or assertFailure as required.

### Maybe

~~~java
Maybe.<String>empty()
    .test()
    .assertNoValues()
    .assertComplete();
~~~

The test verifies that Maybe completes without emitting any value. For Maybe.just, use assertValue to verify the data branch.

### Completable

~~~java
Completable.complete()
    .test()
    .assertComplete()
    .assertNoErrors();
~~~

Completable emits no onNext; testing focuses on complete or error.

When testing schedulers and timers, use TestScheduler or RxJava's time utilities to control emission timing. Avoid Thread.sleep because tests can become slow and flaky under machine load. For real asynchronous sources, set test timeouts and dispose subscriptions after asserting results.

## 12. Common Type-Selection Mistakes

**Using Observable for a source with an uncontrolled rate.** Observable has no request(n). If the source emits fast, queues at asynchronous boundaries can grow. Switch to Flowable when backpressure is needed, or choose an appropriate sampling/dropping policy.

**Using Flowable for a single result.** If an operation returns only one value, Single expresses the contract more clearly and tells callers there are not multiple items to consume.

**Using Single for data that may be absent.** Do not turn “not found” into a technical error if it is a normal outcome. Use Maybe or an appropriate domain result type.

**Using Completable and then trying to retrieve a payload.** Completable only represents completion or error. If the caller needs an ID or result, return Single<T>.

**Using unbounded BUFFER for a hot source.** The buffer can accumulate indefinitely when the consumer is slow for a long time. Choose capacity, overflow policy, and metrics according to data requirements.

**Converting Flowable to Observable and forgetting about demand.** Once converted, the downstream Observable no longer sends requests. Re-evaluate the source rate and downstream queues.

**Ignoring the empty branch of Maybe.** If the caller requires a mandatory result, empty must be handled with a default value, fallback, or domain error.

## 13. Practice Exercise

An e-commerce service has the following APIs:

- A stream of new order events emitting continuously.
- A customer detail query that must return exactly one record or error if it does not exist.
- An avatar query that may have no data.
- Sending a confirmation email that only needs to know success or failure.
- A legacy SDK that fires callbacks rapidly and does not support request(n).

Choose an RxJava type for each API and explain:

1. Why should the order stream use Flowable if downstream needs to regulate demand?
2. When is Observable still an acceptable choice for UI events?
3. Why is Single suitable for the mandatory customer query?
4. Why does Maybe express a missing avatar better than null?
5. Why can sending an email return Completable?
6. When converting the SDK callback to Flowable, should you choose BUFFER, DROP, LATEST, or ERROR? State the business requirements that determine the choice.
7. If each order needs to look up the customer with a Single and then send an email with a Completable, sketch a pipeline using flatMapSingle and andThen.
8. Write tests for a Flowable that respects requests, an empty Maybe, and an erroring Completable.

A good design must clarify cardinality, backpressure policy, the meaning of an empty result, and who is responsible for error handling. There is no single type that fits every source; let the data contract guide the choice.

## Conclusion

Observable and Flowable emit zero or more elements; Flowable supports Reactive Streams backpressure whereas Observable does not. Single expresses one required value, Maybe expresses zero or one value, and Completable only reports completion or error. Choosing the right type lets an API clearly express cardinality, how absent data is handled, and how the source can be throttled. When combining types in a pipeline, keep contracts specific, handle errors, and test both data and demand with TestObserver or TestSubscriber.
