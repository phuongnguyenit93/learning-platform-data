# Taking, Skipping, and Limiting Elements by Count or Condition

In a reactive pipeline, we do not always need to consume all data from a source. A screen may only display the first few results, a task may only need to skip a header section and process the remainder, or a stream may need to stop when encountering a boundary-marking event. Project Reactor provides operators such as `take`, `skip`, `takeWhile`, `takeUntil`, `skipWhile`, and `skipUntil` to express these rules directly in the pipeline.

This lesson belongs to the **Data Transformations** chapter of the **REACTIVE_PROGRAMMING** module. The module helps learners think reactively through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the operators in this lesson are applied alongside `Mono`, `Flux`, schedulers, error handling, and Java pipeline testing.

The examples use Project Reactor. Names such as `orderRepository`, `log`, or `Order` represent application components; replace them with actual types and beans from your project.

The code snippets focus on the pipeline itself and therefore omit some imports and domain declarations. When integrating into a project, add the corresponding types such as `Flux`, `Mono`, `Duration`, `StepVerifier`, and domain classes.

## Learning Objectives

After this lesson, you can:

- Limit the number of output elements with `take(n)` and skip a number of input elements with `skip(n)`.
- Distinguish `takeWhile` from `takeUntil`, as well as `skipWhile` from `skipUntil`.
- Determine whether the element at a condition boundary is emitted or discarded.
- Explain the impact of `take` and `skip` on demand, cancellation, and upstream work.
- Predict the result when combining operators in different orders.
- Test data streams, stop conditions, and cancellation behavior with `StepVerifier`.

## 1. Taking and Skipping by Count

### take(n): receive at most n elements

`take(n)` limits the number of elements a `Flux` emits downstream. Once `n` elements have been emitted, the operator cancels the upstream subscription because no more data is needed:

~~~java
Flux<Integer> firstThree =
    Flux.range(1, 10)
        .take(3);
~~~

The result is 1, 2, 3, and then the `Flux` completes. The original source has ten elements, but downstream receives at most three elements.

A common example is displaying only the first few results:

~~~java
Flux<Order> featuredOrders =
    orderRepository.findRecentOrders()
        .take(5);
~~~

If the repository emits many orders, the subscriber receives at most the first five. For sources that support cancellation, `take` signals upstream that it no longer needs to continue querying or emitting data for that subscription. How much work actually stops depends on how the source and driver implement cancellation.

Some edge cases:

- `take(0)` emits no elements.
- If the source only has two elements and `take(5)` is used, both elements are emitted and then the source completes naturally.
- If downstream only requests one element, `take` cannot emit beyond that demand even if its limit is five.
- Once the limit is reached, `take` cancels upstream; the final subscriber still receives a normal completion signal from the `take` operator.

Do not confuse `take` with indexing into a list. `take` does not need to wait for the entire source to complete to know the result; it can emit each element as soon as it arrives and stop once the count is met.

### skip(n): discard the first n elements

`skip(n)` consumes and discards the first `n` elements, then forwards the remaining elements:

~~~java
Flux<Integer> afterHeader =
    Flux.range(1, 8)
        .skip(3);
~~~

The result is 4, 5, 6, 7, 8. The operator discards 1, 2, 3 and emits the rest.

An application might skip a number of initial records to process newer data:

~~~java
Flux<AuditEvent> events =
    auditRepository.readEvents()
        .skip(100);
~~~

`skip` does not cancel the source after skipping `n` elements. It continues forwarding data until the source completes, emits an error, or is cancelled by downstream.

If the source ends before `n` elements are emitted, `skip` emits nothing and forwards the completion signal downstream. For example, `Flux.range(1, 2).skip(5)` produces an empty `Flux`.

### take and skip are not the same as filter

`take` and `skip` operate by position in the sequence of elements. `filter` evaluates each element against a condition and can drop multiple elements at any position.

~~~java
Flux<Integer> firstThree =
    Flux.range(1, 10)
        .take(3);

Flux<Integer> evenNumbers =
    Flux.range(1, 10)
        .filter(number -> number % 2 == 0);
~~~

`firstThree` emits 1, 2, 3 and stops. `evenNumbers` emits 2, 4, 6, 8, 10 and continues until the source completes. `filter` does not automatically stop after a certain number of removals or after the first match.

## 2. Taking Elements by Condition

Conditional operators evaluate each element with a `Predicate`. The key difference lies in when they stop and whether the element that triggers the condition is emitted downstream.

### takeWhile(predicate): emit while the condition remains true

`takeWhile` emits consecutive elements from the start of the stream as long as the predicate returns `true`. As soon as it encounters the first element for which the predicate returns `false`, the operator drops that element and stops receiving data from upstream:

~~~java
Flux<Integer> belowFour =
    Flux.range(1, 8)
        .takeWhile(number -> number < 4);
~~~

The result is 1, 2, 3. Element 4 makes the condition `false`, so it is not emitted. Elements 5, 6, 7, 8 are also not processed because `takeWhile` has terminated the upstream subscription.

Use `takeWhile` when data is ordered along a contiguous boundary, such as reading records until encountering the first record outside a time range:

~~~java
Flux<Reading> currentWindow =
    readings.takeWhile(reading ->
        reading.timestamp().isBefore(windowEnd)
    );
~~~

This example is only suitable if records arrive in chronological order. If a record that fails the condition appears and later another record satisfies it, `takeWhile` will already have stopped at the first failing element.

### takeUntil(predicate): also emit the element that makes the condition true

`takeUntil` also stops when the predicate returns `true`, but it emits the element that satisfied the condition before terminating:

~~~java
Flux<Integer> throughFour =
    Flux.range(1, 8)
        .takeUntil(number -> number == 4);
~~~

The result is 1, 2, 3, 4. Element 4 is kept because it marks the last element to be emitted.

This operator is suited when the boundary-marking element also needs to be processed, for example receiving events up to and including the `SESSION_CLOSED` event:

~~~java
Flux<SessionEvent> sessionEvents =
    eventSource.takeUntil(event ->
        event.type() == EventType.SESSION_CLOSED
    );
~~~

If the session-close event needs to be recorded, `takeUntil` retains it. Using `takeWhile` with the negated condition would drop that boundary element itself.

### Boundary Comparison

| Operator | When predicate returns true | Element making condition true |
|---|---|---|
| `takeWhile` | Continues emitting | Emits only while predicate remains `true`; the first `false` element is dropped and the stream stops |
| `takeUntil` | Stops after current element | Emitted and then the stream stops |

You can remember this by asking: does the condition describe the elements to keep (`takeWhile`) or the ending event to include (`takeUntil`)?

## 3. Skipping Elements by Condition

### skipWhile(predicate): skip consecutively while the condition remains true

`skipWhile` drops elements from the beginning of the stream while the predicate returns `true`. When it encounters the first element for which the predicate returns `false`, the operator emits that element and all subsequent elements:

~~~java
Flux<Integer> fromFour =
    Flux.range(1, 8)
        .skipWhile(number -> number < 4);
~~~

The result is 4, 5, 6, 7, 8. After encountering 4, `skipWhile` stops checking the condition for skipping decisions. Therefore, if 5 or 6 later satisfied the original condition again, they would still be emitted.

Example for skipping records that have not yet reached the start time of a window:

~~~java
Flux<Reading> window =
    readings.skipWhile(reading ->
        reading.timestamp().isBefore(windowStart)
    );
~~~

This usage assumes the source is sorted by time. `skipWhile` does not search for every matching element to discard; it only skips a contiguous prefix at the beginning of the stream.

### skipUntil(predicate): skip until a matching element is found

`skipUntil` discards initial elements until the predicate returns `true`. The first element matching the condition is emitted, followed by all subsequent elements:

~~~java
Flux<Integer> fromMarker =
    Flux.range(1, 8)
        .skipUntil(number -> number == 4);
~~~

The result is 4, 5, 6, 7, 8. Unlike `skipWhile`, the condition here expresses the event marking the starting point to keep.

An example is skipping events before receiving a session-start signal:

~~~java
Flux<SessionEvent> activeEvents =
    eventSource.skipUntil(event ->
        event.type() == EventType.SESSION_STARTED
    );
~~~

The `SESSION_STARTED` event is emitted downstream. If the source completes without ever encountering this event, `skipUntil` completes without emitting any elements.

### Comparing skipWhile and skipUntil

| Operator | Skipping rule | First element emitted |
|---|---|---|
| `skipWhile` | Skips while predicate remains `true` | First element making predicate `false` |
| `skipUntil` | Skips until predicate is `true` | First element making predicate `true` |

Both only apply the condition at the beginning of the stream. They do not go back to dropping elements in the middle of the stream once emission has started.

## 4. Combining Operators and the Effect of Order

The `take`, `skip`, and `filter` operators can be combined to express data-retrieval rules. However, changing the order of operators can change the result.

~~~java
Flux<Integer> firstThenSkip =
    Flux.range(1, 20)
        .take(10)
        .skip(5);

Flux<Integer> skipThenTake =
    Flux.range(1, 20)
        .skip(5)
        .take(10);
~~~

| Pipeline | Result |
|---|---|
| `take(10).skip(5)` | 6, 7, 8, 9, 10 |
| `skip(5).take(10)` | 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 |

In the first pipeline, `take` limits the source to ten elements and then `skip` drops five of them. In the second pipeline, `skip` drops the first five elements and then `take` takes up to the next ten elements.

Order relative to `filter` is also important:

~~~java
Flux<Integer> filterThenTake =
    Flux.range(1, 10)
        .filter(number -> number % 2 == 0)
        .take(3);

Flux<Integer> takeThenFilter =
    Flux.range(1, 10)
        .take(3)
        .filter(number -> number % 2 == 0);
~~~

`filterThenTake` emits 2, 4, 6: it filters even numbers first and then takes three results. `takeThenFilter` only looks at the first three numbers 1, 2, 3, then filters and emits only 2. When designing a pipeline, determine whether the limit applies to the source elements or to the transformed/filtered elements.

A good practice is to read the pipeline from top to bottom and note which set of elements each step changes. This is especially helpful when several `filter`, `skip`, and `take` steps appear in sequence.

## 5. Taking or Skipping Elements at the End of a Stream

In addition to operators working from the start of the source, Reactor also has `takeLast` and `skipLast`:

- `takeLast(n)` retains up to the last `n` elements and only emits them when the source completes.
- `skipLast(n)` keeps a buffer of the most recent `n` elements to be sure which elements belong to the end of the stream; when a new element arrives, the older element is emitted downstream.

~~~java
Flux<Integer> lastThree =
    Flux.range(1, 8)
        .takeLast(3);

Flux<Integer> withoutLastTwo =
    Flux.range(1, 8)
        .skipLast(2);
~~~

`lastThree` emits 6, 7, 8 after the source completes. `withoutLastTwo` emits 1, 2, 3, 4, 5, 6, dropping 7 and 8.

These operators need to buffer data at the end of the stream. `takeLast(n)` must hold the last elements until it knows the source has completed; `skipLast(n)` must hold the most recent `n` elements to know whether they truly are the last elements. For an infinite source, `takeLast` can never emit final results because the source never completes; `skipLast` can still emit elements older than the buffer as new data arrives.

Because buffering is involved, consider the size of `n` and the size of each element. Do not use `takeLast` or `skipLast` with a large buffer on an infinite source without another termination condition or bound.

## 6. Demand, Backpressure, and Cancellation

Taking/skipping operators do not only affect output values; they also affect how the pipeline consumes upstream.

### take limits overall demand

`take(n)` emits no more than `n` elements. Once the limit is reached, it cancels the upstream subscription to stop receiving more data. This is especially useful with infinite sources:

~~~java
Flux<Long> sample =
    Flux.interval(Duration.ofMillis(100))
        .take(5);
~~~

`Flux.interval` can emit indefinitely, but `take(5)` makes the pipeline emit only five values and then terminate. The final subscriber receives `onComplete`. The `take` operator cancels the interval source so it does not keep producing ticks for this subscription.

With a hot source shared across multiple subscribers, cancellation by one subscriber does not necessarily stop the source for other subscribers. It only cancels the current subscription; whether the hot source stops depends on how the source is shared and managed.

### skip still needs to consume dropped elements

`skip(n)` does not emit the first `n` elements, yet still must receive them from upstream to know when enough elements have been skipped. Therefore, `skip` does not mean the source avoids producing or reading the skipped elements.

If the source can satisfy demand, the operator coordinates requests to consume both the skipped portion and the portion to emit. For sources reading from files or databases, skipping elements at the reactive layer may still require reading through that data. If the goal is to optimize queries or reduce source I/O, consider pushing pagination or filtering conditions down to the database or API layer when appropriate.

### Stop conditions also cancel upstream

`takeWhile` stops at the first element failing the condition; `takeUntil` stops after the first element matching the condition. Neither needs to wait for the source to complete naturally. Once the stop condition is determined, the operator cancels upstream to avoid consuming unnecessary data.

Conversely, `skipWhile` and `skipUntil` do not stop the source after finding the boundary. They switch into element-emitting mode and continue until the source completes, errors, or downstream cancels.

### Not every source stops instantaneously

Cancellation is an asynchronous control signal. It cannot undo an operation that has already finished and does not guarantee that every external API stops immediately. With HTTP clients, database drivers, or callback adapters, check how the library supports cancellation and configure appropriate timeouts. Do not rely on `take` as a substitute for all timeout limits on dependent systems.

## 7. Handling Empty Sources, Errors, and Conditions That Never Match

Taking/skipping operators still obey the Reactive Streams lifecycle:

- If the source completes before reaching the count, the available elements are emitted according to the operator's rules and then the pipeline completes.
- If the source errors before the operator reaches its stop condition, the error is propagated downstream.
- If `takeWhile` encounters the first non-matching element, that element is dropped and the pipeline completes.
- If `takeUntil` encounters the first matching element, that element is emitted and then the pipeline completes.
- If `skipUntil` never encounters a `true` condition and the source completes, downstream receives an empty stream that completes normally.
- If downstream cancels before the stop condition occurs, upstream receives cancellation.

The predicate may be called multiple times, once per element passing through the operator until a stop decision is made. The predicate should be a pure, fast function with no side effects. If the predicate throws an exception, the pipeline terminates with `onError`. Avoid using predicates to update business state or perform blocking I/O.

For example, write conditions determined directly from the element itself:

~~~java
Flux<Order> validPrefix =
    orders.takeWhile(order ->
        order.status() != OrderStatus.CANCELLED
    );
~~~

If the condition requires querying an external service, transform it into a `Publisher` and use an appropriate asynchronous composition operator. The predicate of `takeWhile`/`takeUntil` is a synchronous function and does not accept `Mono<Boolean>` or `Flux<Boolean>`.

## 8. Testing with StepVerifier

`StepVerifier` helps verify exact emitted elements, terminal signals, and cancellation.

### Testing take and skip by count

~~~java
StepVerifier.create(Flux.range(1, 10).take(3))
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(Flux.range(1, 8).skip(3))
    .expectNext(4, 5, 6, 7, 8)
    .verifyComplete();
~~~

The two tests confirm that `take` limits the output while `skip` discards the leading portion.

### Testing condition boundaries

~~~java
StepVerifier.create(
        Flux.range(1, 8).takeWhile(number -> number < 4)
    )
    .expectNext(1, 2, 3)
    .verifyComplete();

StepVerifier.create(
        Flux.range(1, 8).takeUntil(number -> number == 4)
    )
    .expectNext(1, 2, 3, 4)
    .verifyComplete();
~~~

This test clarifies the difference at the boundary element: `takeWhile` drops the first non-matching element, whereas `takeUntil` emits the first matching element.

### Testing skipWhile and skipUntil

~~~java
StepVerifier.create(
        Flux.range(1, 8).skipWhile(number -> number < 4)
    )
    .expectNext(4, 5, 6, 7, 8)
    .verifyComplete();

StepVerifier.create(
        Flux.range(1, 8).skipUntil(number -> number == 4)
    )
    .expectNext(4, 5, 6, 7, 8)
    .verifyComplete();
~~~

In this example the two operators produce the same output, but their meanings differ: one stops skipping when the first `false` condition appears, while the other stops skipping when the first `true` condition appears.

### Testing that take cancels the source after reaching the count

~~~java
AtomicBoolean upstreamCancelled = new AtomicBoolean();

Flux<Integer> source =
    Flux.range(1, 100)
        .doOnCancel(() -> upstreamCancelled.set(true));

StepVerifier.create(source.take(3))
    .expectNext(1, 2, 3)
    .verifyComplete();

assertTrue(upstreamCancelled.get());
~~~

Once `take` has emitted three elements, it cancels the upstream subscription. The `doOnCancel` hook confirms that behavior. With a finite source, `take` can cancel before the source finishes emitting; with a source containing exactly three elements, natural completion can occur at the same boundary, so the example uses a longer source to clearly test cancellation.

In a project, place these test snippets inside an appropriate test class and add the necessary imports, such as `reactor.test.StepVerifier`, `reactor.core.publisher.Flux`, and `java.util.concurrent.atomic.AtomicBoolean`.

## 9. Choosing an Operator by Requirement

| Requirement | Operator |
|---|---|
| Take at most the first `n` elements | `take(n)` |
| Skip the first `n` elements, emit the rest | `skip(n)` |
| Emit the leading segment while condition holds | `takeWhile(predicate)` |
| Emit up to and including the first element matching condition | `takeUntil(predicate)` |
| Skip the leading segment while condition holds | `skipWhile(predicate)` |
| Skip until and start emitting from the first element matching condition | `skipUntil(predicate)` |
| Emit only the last `n` elements after the source completes | `takeLast(n)` |
| Skip the last `n` elements | `skipLast(n)` |

Before choosing an operator, ask yourself:

1. Does the rule apply to the beginning, the end, or the entire stream?
2. Does the element that makes the condition true need to be emitted?
3. When reaching the boundary, should upstream be stopped immediately?
4. Is the source finite or potentially infinite?
5. Is skipping elements at the reactive layer efficient enough, or should the condition be pushed down to the data source?
6. Do skipped elements have any side effects or audit requirements that need handling?

## 10. Practice Exercise

A device event stream consists of `CONNECTED`, `MEASUREMENT`, and `DISCONNECTED` elements. The data may contain multiple events before the device connects and after the device disconnects. The application requirement is to skip all events before `CONNECTED`, emit starting from the `CONNECTED` event itself, take measurements up to and including `DISCONNECTED`, and then end the subscription.

Build the pipeline using `skipUntil` and `takeUntil`:

~~~java
Flux<DeviceEvent> session =
    deviceEvents
        .skipUntil(event -> event.type() == EventType.CONNECTED)
        .takeUntil(event -> event.type() == EventType.DISCONNECTED);
~~~

Then answer:

1. Why does `skipUntil` keep the `CONNECTED` event?
2. Why does `takeUntil` keep the `DISCONNECTED` event?
3. If the stream never contains `CONNECTED` and completes, what signals does the subscriber receive?
4. If the stream has `CONNECTED` but no `DISCONNECTED`, how will the pipeline continue?
5. If the subscriber cancels while receiving `MEASUREMENT`, how is upstream notified?
6. If both boundary events needed to be dropped, where would you place `filter` and how would that change the result?

Write `StepVerifier` tests for at least three cases: a session with both boundary events, a source completing before `CONNECTED`, and a subscriber cancelling mid-session. The goal is to verify both the output data and the subscription lifecycle.

## Conclusion

`take` and `skip` limit or discard elements by count. `takeWhile` and `takeUntil` stop the stream based on a condition, differing in whether the boundary element is emitted. `skipWhile` and `skipUntil` discard a contiguous prefix at the beginning of the stream before switching to emitting data. The order in which operators are combined determines the resulting set, while `take` and conditional stopping operators can cancel upstream when no further data is needed. Understanding element boundaries, demand, and cancellation clearly enables you to build `Flux` pipelines that are easy to read and accurately tested.
