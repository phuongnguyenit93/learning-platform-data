# Element-by-Element Transformation Preserving One-to-One Cardinality

In a reactive pipeline, many steps only need to change the representation of each element without changing the number of elements. For example, a stream of `Order` objects can be converted into a stream of `OrderSummary` objects, a sequence of temperatures can be normalized to degrees Fahrenheit, or a database record can be converted into a DTO before returning from an API. With Reactor, the **map** operator is the fundamental choice for this kind of one-to-one transformation.

A one-to-one relationship means that each value emitted from upstream that reaches the operator produces exactly one corresponding value downstream. `map` does not filter elements, does not spawn additional inner publishers, and does not itself run an asynchronous task. It receives a value, applies a synchronous transformation function, and emits the result. Understanding these semantics accurately helps you choose `map` instead of `filter`, `flatMap`, or `concatMap`, while also predicting cardinality, ordering, and how errors flow through the pipeline.

## 1. What Is a One-to-One Transformation?

Suppose a source emits three integers:

~~~text
1 -> 2 -> 3
~~~

We want to multiply each value by 10:

~~~text
1 -> 10
2 -> 20
3 -> 30
~~~

Each input element produces exactly one output element. The count remains three, the order still follows the source emission order, and the data type can change from `Integer` to another type.

In Reactor:

~~~java
Flux<Integer> numbers = Flux.just(1, 2, 3);

Flux<Integer> multiplied = numbers
    .map(number -> number * 10);
~~~

`map` creates a new publisher describing the transformation. The source publisher is not mutated. When a subscriber subscribes to `multiplied`, each value from `numbers` is passed through the mapper function and the result is emitted downstream.

With `Mono`, the semantics are similar, except the publisher has at most one value:

~~~java
Mono<String> normalizedName = Mono.just("  Nguyen An  ")
    .map(String::trim)
    .map(String::toUpperCase);
~~~

If the `Mono` emits a value, the mapper produces a new value. If the `Mono` is empty, the mapper is not invoked and the resulting publisher remains empty. If the `Mono` terminates with an error, the error is propagated downstream and the mapper is not invoked for any value.

## 2. Using map to Convert Data Types

An application often receives data in a form suited for the persistence layer or an external source, and then converts it into a type suited for the business layer or API. `map` allows performing that conversion directly inside the pipeline.

For example, a repository emits orders and a service wants to return summary data:

~~~java
record Order(
    String id,
    BigDecimal total,
    OrderStatus status
) {}

record OrderSummary(
    String orderId,
    BigDecimal amount,
    String status
) {}

Flux<OrderSummary> summaries = orderRepository.findByCustomer(customerId)
    .map(order -> new OrderSummary(
        order.id(),
        order.total(),
        order.status().name()
    ));
~~~

Each `Order` produces one `OrderSummary`. The input publisher is `Flux<Order>` and the output publisher is `Flux<OrderSummary>`. The number of elements does not change because the mapper creates exactly one summary for each order received.

You can extract the transformation into a method reference if the logic has a clear name:

~~~java
private OrderSummary toSummary(Order order) {
    return new OrderSummary(
        order.id(),
        order.total(),
        order.status().name()
    );
}

Flux<OrderSummary> summaries = orderRepository.findByCustomer(customerId)
    .map(this::toSummary);
~~~

This approach makes the pipeline easier to read when the transformation has many fields or needs to be reused. The `toSummary` method should focus on converting a single value and avoid performing I/O or mutating external state.

## 3. map Preserves the Count and Order It Receives

Given an upstream sequentially emitting elements A, B, C, the `map` operator transforms them into f(A), f(B), f(C) in the exact signal order received. `map` itself neither drops elements nor reorders them.

| Characteristic | Behavior of map |
| --- | --- |
| Cardinality | One input value produces one output value |
| Data type | Can change from T to R |
| Ordering | Preserves the order of signals emitted by upstream |
| Empty publisher | Remains empty; mapper is not called |
| Error signal | Forwarded; mapper is not called after a terminal error |
| Mapper throws an exception | Pipeline terminates with onError |
| Mapper returns null | Invalid in Reactive Streams; Reactor turns it into an error |

The "preserves ordering" point must be understood at the operator boundary: `map` emits results in the order it receives upstream signals. If an earlier upstream stage combined multiple concurrent sources and emitted results in completion order, `map` does not automatically sort them back by a business key. When sorting is needed, you must use a sorting step or a combination strategy with appropriate order-preserving semantics.

## 4. Chaining Multiple map Operators to Express Transformation Steps

A value can go through several small transformations. You can chain multiple `map` operators so that each step expresses a distinct meaning:

~~~java
Flux<String> displayNames = userRepository.findActiveUsers()
    .map(User::displayName)
    .map(String::trim)
    .map(String::toUpperCase);
~~~

The pipeline sequentially extracts the display name, trims leading and trailing whitespace, and converts it to uppercase. Each step still maintains a one-to-one relationship. Separating small transformations often makes reading, testing, and reuse easier.

If the steps are too trivial and only make sense together, you can combine them into a single mapper:

~~~java
Flux<String> displayNames = userRepository.findActiveUsers()
    .map(user -> user.displayName().trim().toUpperCase());
~~~

Choose the style that helps readers understand the business logic. There is no need to create a `map` operator for every tiny expression if it makes the pipeline long and hard to follow. Conversely, an overly large mapper can hide multiple transformation rules and make it difficult in tests to pinpoint the cause of an error.

## 5. map Runs the Transformation Function Synchronously on the Signal-Emitting Thread

`map` does not automatically switch work to another scheduler. The mapper is invoked when an element passes through the operator, on the thread executing the signal at that position. If upstream emits synchronously during `subscribe`, the mapper can run directly on the thread calling `subscribe`. If upstream emits on a specific event loop or scheduler, the mapper typically runs on that thread until the pipeline reaches another scheduler boundary.

~~~java
Flux<Integer> result = Flux.range(1, 3)
    .map(value -> {
        logThread("map", Thread.currentThread().getName());
        return value * 2;
    });
~~~

This snippet illustrates how to observe the thread. You should not use `map` to perform heavy blocking calls on an event loop. If you must call a blocking library, isolate the blocking source with `Mono.fromCallable` or `Flux.defer` combined with `subscribeOn(Schedulers.boundedElastic())` at the proper boundary. If the mapper only performs CPU computation, evaluate its cost and decide whether to switch to a CPU-bound scheduler; thread switching also carries overhead.

Example of isolating a blocking call before transforming:

~~~java
Mono<User> user = Mono.fromCallable(() -> legacyRepository.findById(userId))
    .subscribeOn(Schedulers.boundedElastic());

Mono<UserView> view = user
    .map(this::toUserView);
~~~

`fromCallable` defers the call until subscription and `subscribeOn` places the blocking work on `boundedElastic`. `map` then transforms the result on the signal-emitting thread. If `toUserView` also performs blocking or very heavy computation, evaluate it separately rather than assuming the source's scheduler is automatically a good choice for every step.

## 6. Mapper Functions Should Focus on Transformation

A mapper that is easy to test typically takes a value and returns a new value, without depending on execution timing or external state. Good example:

~~~java
OrderSummary toSummary(Order order) {
    return new OrderSummary(
        order.id(),
        order.total(),
        order.status().name()
    );
}
~~~

Conversely, avoid using a mapper as a place to perform side effects:

~~~java
// Avoid: the mapper both transforms and writes data externally.
Flux<OrderView> views = orders.map(order -> {
    auditRepository.save(order);
    return toView(order);
});
~~~

The code above makes data transformation depend on a write operation. If the pipeline is subscribed to multiple times, the write operation may be repeated. If the write operation is blocking, it can block the signal-emitting thread. If the write fails, the mapper throws an exception and the pipeline terminates with an error.

If you need to perform a side effect, express it explicitly with an appropriate step and clearly define its asynchronous semantics. `doOnNext` is only suitable for lightweight observation actions such as logging or metrics; it is not a mechanism for composing an I/O operation that produces a result. For an asynchronous operation, `flatMap` is typically needed to compose that operation's publisher.

## 7. Handling null and Absent Values

Reactive Streams does not allow a publisher to emit `null` via `onNext`. Therefore, a mapper must not return `null` to represent "no result". In Reactor, if a mapper returns `null`, the pipeline terminates with a `NullPointerException`.

Avoid writing:

~~~java
Mono<String> name = userMono
    .map(user -> user.nickname() == null ? null : user.nickname());
~~~

If `nickname` can be absent, choose an explicit representation:

~~~java
Mono<Optional<String>> nickname = userMono
    .map(user -> Optional.ofNullable(user.nickname()));
~~~

Or, if the business requirement is to emit no result when `nickname` is absent:

~~~java
Mono<String> nickname = userMono
    .flatMap(user -> Mono.justOrEmpty(user.nickname()));
~~~

The second example uses `flatMap` because the conversion function returns a `Mono<String>` that can be empty. If you only need to represent a nullable field inside a DTO and still want one DTO per user, `map` together with `Optional` can preserve the one-to-one relationship.

## 8. Exceptions in the Mapper Become onError

A mapper can throw an exception when data is invalid or conversion fails. Reactor catches exceptions thrown by the mapper and turns them into an `onError` signal. The error signal terminates the current pipeline; subsequent upstream elements are no longer processed through that mapper.

~~~java
Flux<Integer> parsed = Flux.just("10", "20", "abc", "40")
    .map(Integer::parseInt);
~~~

The pipeline emits `10` and `20`, then `Integer.parseInt("abc")` throws `NumberFormatException`. The subscriber receives `onError`; the subsequent value `40` is not processed in this subscription.

If a transformation error needs to be mapped to a domain error, you can use `onErrorMap`:

~~~java
Flux<Integer> parsed = rawValues
    .map(Integer::parseInt)
    .onErrorMap(NumberFormatException.class,
        error -> new InvalidInputException("Invalid numeric value", error));
~~~

If each failing element needs to be replaced with another result while continuing to process subsequent elements, you must design a per-element recovery boundary. Do not assume `map` automatically skips failing elements. You can convert each element into an inner publisher with `flatMap` and place error handling inside the inner publisher, or use a transformation function returning a result type representing success/failure. The choice depends on whether you need to preserve or drop per-element errors.

## 9. Distinguishing map from filter, flatMap, and concatMap

These operators look similar in shape, but their semantics differ. Choose based on the relationship between one input element and the desired result.

| Operator | Cardinality relationship | Purpose |
| --- | --- | --- |
| map | 1 -> 1 | Converts one value into another value |
| filter | 1 -> 0 or 1 | Keeps or drops an element based on a condition |
| flatMap | 1 -> 0, 1, or many elements | Converts each value into an inner publisher and merges results; can run concurrently |
| concatMap | 1 -> 0, 1, or many elements | Converts each value into an inner publisher and processes sequentially in source order |
| handle | 1 -> 0 or 1 | Combines validation and conditional result emission in a single callback |

Example using `map` when each order produces exactly one label:

~~~java
Flux<String> labels = orders
    .map(order -> order.id() + ":" + order.status());
~~~

Use `filter` when you only want to keep paid orders:

~~~java
Flux<Order> paidOrders = orders
    .filter(order -> order.status() == OrderStatus.PAID);
~~~

Use `flatMap` when each order needs to call another publisher to fetch delivery information:

~~~java
Flux<Delivery> deliveries = orders
    .flatMap(order -> deliveryClient.findByOrderId(order.id()));
~~~

Use `concatMap` if inner publishers must be processed one after another and results must preserve source order:

~~~java
Flux<Delivery> deliveriesInOrder = orders
    .concatMap(order -> deliveryClient.findByOrderId(order.id()));
~~~

Do not use `map` when the mapper returns a `Mono` or `Flux` that you want to flatten. If you write `orders.map(order -> deliveryClient.findByOrderId(...))`, the result will be `Flux<Mono<Delivery>>`: a stream containing unflattened inner publishers. `flatMap` or `concatMap` clearly expresses subscribing to and combining those inner publishers.

## 10. Nested Transformations and Data Structures

`map` is suitable for transforming an element's structure without changing the number of elements in the stream. For example, a `Customer` may contain an address and a list of contact entries; the mapper can build a flat DTO for the API:

~~~java
Flux<CustomerView> views = customers
    .map(customer -> new CustomerView(
        customer.id(),
        customer.profile().fullName(),
        customer.address().city(),
        customer.contacts().size()
    ));
~~~

Each customer produces one view. The number of contacts is computed as a numeric field, rather than emitted as multiple elements. If the requirement is to emit each contact individually, the relationship is no longer one-to-one; in that case you need `flatMap` or an appropriate stream-transforming operator.

When nested data can be `null`, define the domain contract before accessing it. You can use `Optional`, a type representing absence, or a guarded transformation function. Do not let a potentially nullable access chain cause unexpected errors without tests covering that case.

## 11. Testing One-to-One Transformations

Reactor Test provides `StepVerifier` to verify the elements and terminal signals emitted by a publisher. A basic test verifies both values and count:

~~~java
Flux<Integer> transformed = Flux.just(1, 2, 3)
    .map(number -> number * 10);

StepVerifier.create(transformed)
    .expectNext(10, 20, 30)
    .verifyComplete();
~~~

`expectNext(10, 20, 30)` verifies exactly three values in the exact order; `verifyComplete()` verifies that the source completes normally. If the mapper accidentally filters an element or emits a wrong value, the test will fail.

You can test the empty `Mono` case:

~~~java
StepVerifier.create(Mono.<String>empty().map(String::toUpperCase))
    .verifyComplete();
~~~

The mapper is not called because there is no value. You can use a counter in a test to verify this, while avoiding putting side effects into mappers in production code just for testability.

Testing an error from the mapper:

~~~java
StepVerifier.create(
        Flux.just("12", "x", "30").map(Integer::parseInt))
    .expectNext(12)
    .expectError(NumberFormatException.class)
    .verify();
~~~

The test verifies that the first valid element is emitted, and then the conversion error terminates the pipeline. The element `"30"` is not emitted after the error. For business transformation logic, you should add direct unit tests for the mapper function to check data boundaries, formatting, and invalid cases.

## 12. Common Pitfalls

- **Using `map` to call an asynchronous API:** the mapper produces nested `Mono`/`Flux`; use `flatMap` or `concatMap` to compose inner publishers.
- **Thinking `map` changes the element count:** `map` preserves a one-to-one relationship; use `filter` to drop elements or `flatMap` to emit zero or many elements.
- **Returning `null` from a mapper:** Reactive Streams does not allow `null` via `onNext`; use `Optional`, an empty publisher, or an explicit result type.
- **Performing blocking I/O in a mapper:** the mapper runs on the signal-emitting thread and can block the event loop; isolate blocking sources with an appropriate scheduler.
- **Putting side effects in a mapper:** each subscription can re-run the source and mapper; side effects may repeat unexpectedly.
- **Assuming a mapper throwing an exception only corrupts one element:** an exception normally terminates the subscription with `onError`; per-element recovery requires placing an error-handling boundary per element.
- **Using `map` to sort data:** `map` only transforms; it preserves the order received rather than sorting by a key.
- **Packing too much logic into a single mapper:** long functions hinder testing and make it hard to identify which rule caused an error; extract methods when needed.
- **Assuming `map` creates a new thread:** `map` does not switch schedulers; use `publishOn`/`subscribeOn` when specific execution threading is required.

## 13. Process for Choosing an Operator for a Transformation

Before writing a processing step, determine the relationship between an input element and the result:

1. If each value produces exactly one new value, use `map`.
2. If a value may be dropped conditionally, use `filter` or `handle`.
3. If one value leads to another publisher, use `flatMap` or `concatMap` depending on concurrency and ordering requirements.
4. If the mapper might produce no result, express it explicitly with `Mono.empty`, `Optional`, or an appropriate result type; never return `null`.
5. If the mapper can fail, decide whether the error should terminate the entire pipeline or be recovered individually for that element.
6. If the mapper performs blocking or heavy computation, determine the scheduler and resource limits before implementation.
7. Write tests for count, order, values, emptiness, and errors.

`map` is the core operator for transforming individual elements in `Mono` and `Flux` while preserving a one-to-one relationship. It makes the pipeline clearly express type conversion or creating a new representation, while preserving the count and order of signals it receives. When you need to filter, emit multiple results, call an asynchronous publisher, or recover from errors per element, choose the operator with the corresponding semantics. Mappers should focus on value transformation, never return `null`, never block threads, and never hide side effects. Following these principles makes data transformation steps in Reactor easier to read, test, and compose into larger pipelines.
