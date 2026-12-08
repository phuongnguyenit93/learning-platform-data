# Creating Streams from a Value, Array, Collection, and Number Range

In the **Source Creation** chapter, this lesson covers how to create finite publishers in Reactor from data that already exists in the application: a single value, an array, a collection, or a sequence of numbers. These are common ways to create sources when turning ordinary Java data into a reactive pipeline.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. Module guide: “Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem.” When creating a source, we need to choose the right publisher type, understand when data is retrieved, and know which sequence of signals each subscription will receive.

## 1. From Java Data to Publisher

In Reactor, the two basic source types are:

- `Mono<T>`: represents at most one element of type `T`, then terminates with `onComplete`; or terminates immediately without emitting any element.
- `Flux<T>`: represents zero to many elements of type `T`, then terminates with `onComplete`, or terminates with `onError` if an error occurs.

Both follow the Reactive Streams contract. A subscriber registers and receives a `Subscription`; the subscriber requests data using `request(n)`, and then the publisher emits at most the requested number of elements. For a finite source, after the last element, the publisher sends a completion signal.

A few examples of inputs and commonly used source creation methods:

| Input data | How to create source | Result type |
|---|---|---|
| A single object | `Mono.just(value)` | `Mono<T>` |
| One or more hardcoded values | `Flux.just(a, b, c)` | `Flux<T>` |
| Array | `Flux.fromArray(array)` | `Flux<T>` |
| `Iterable` such as `List` or `Set` | `Flux.fromIterable(items)` | `Flux<T>` |
| Consecutive integer range | `Flux.range(start, count)` | `Flux<Integer>` |

Choose the publisher according to the number of elements the pipeline needs to represent. A single object usually fits `Mono`; a set of elements fits `Flux`.

## 2. Creating a Source from a Value with `just`

`Mono.just(value)` creates a publisher that emits exactly one value and then completes. `Flux.just(a, b, c)` creates a publisher that emits the values in the order they were passed in.

```java
Mono<String> greeting = Mono.just("Xin chào");

Flux<String> colors = Flux.just("đỏ", "xanh", "vàng");
```

When subscribed, `greeting` emits one value `"Xin chào"` and then completes. `colors` emits three values in the order `đỏ`, `xanh`, `vàng` and then completes.

You can use `Mono.just` when an operation already has a result available and you want to bring that result into a pipeline:

```java
Order order = orderRepository.findCachedOrder(orderId);

Mono<Order> orderPublisher = Mono.just(order);

orderPublisher
    .map(Order::getId)
    .subscribe(System.out::println);
```

Note that the argument expression is evaluated by Java immediately when `Mono.just` is called. In the example above, `findCachedOrder(orderId)` runs before the publisher is subscribed; the example assumes the method returns a non-`null` object. If the result may be absent, use `Mono.justOrEmpty`. `just` holds the value passed to it; it does not re-invoke the data-fetching method for each subscriber.

If you want to defer value creation until subscription time, you can use `Mono.fromSupplier` or `Mono.defer`:

```java
Mono<Order> lazyOrder =
    Mono.fromSupplier(() -> orderRepository.findCachedOrder(orderId));
```

The supplier is called when there is a subscription. If the supplier returns `null`, `Mono.fromSupplier` completes without emitting an element. This approach suits a synchronous computation that may return a value or have no result.

If you want to defer the creation of the entire publisher itself, use `defer`:

```java
Mono<Order> deferredOrder =
    Mono.defer(() -> Mono.just(loadOrder(orderId)));
```

The function inside `defer` is called for each subscriber to create the corresponding publisher. This is a useful choice when each subscription needs to read fresh state or needs to create the source according to the context at subscription time.

### Do not emit `null`

Reactive Streams does not allow a publisher to emit `null` as an element. Therefore, `Mono.just(null)` and `Flux.just(..., null, ...)` are not valid ways to represent absent data.

If a value may be absent, represent that case with an empty publisher:

```java
Mono<String> present = Mono.justOrEmpty("reactive");
Mono<String> absent = Mono.justOrEmpty((String) null);

Mono<String> fromOptional =
    Mono.justOrEmpty(Optional.of("publisher"));
```

`Mono.justOrEmpty` emits one value if the argument has a value; if the argument is `null` or `Optional.empty()`, the publisher completes without emitting an element. This representation clearly distinguishes “no data” from an actual value.

## 3. Creating a Stream from an Array with `fromArray`

When data is already in a Java array, use `Flux.fromArray(array)` to emit each element of the array in index order.

```java
String[] roles = {"ADMIN", "EDITOR", "VIEWER"};

Flux<String> rolePublisher = Flux.fromArray(roles);

rolePublisher
    .map(String::toLowerCase)
    .subscribe(System.out::println);
```

The result is three elements: `admin`, `editor`, `viewer`. The publisher emits the elements of the array, not the array itself as a single element.

Distinguish the following two meanings:

```java
String[] roles = {"ADMIN", "EDITOR"};

Flux<String> eachRole = Flux.fromArray(roles);
Mono<String[]> wholeArray = Mono.just(roles);
```

- `Flux.fromArray(roles)` emits each string one by one.
- `Mono.just(roles)` emits a single element of type `String[]`, which is the entire array.

A similar distinction appears with collections: `Flux.fromIterable(items)` emits each element, whereas `Mono.just(items)` emits the entire collection object as a single value.

Arrays are mutable structures. If the application modifies array elements while the publisher is being consumed, the outcome can be unpredictable. You should treat the input array as immutable data throughout the processing lifecycle, or create a copy if data isolation is needed.

## 4. Creating a Stream from a Collection with `fromIterable`

`Flux.fromIterable(iterable)` turns an object implementing `Iterable` into a stream. This is the common approach for `List`, `Set`, or other collection types.

```java
List<String> productCodes =
    List.of("P-100", "P-200", "P-300");

Flux<String> products = Flux.fromIterable(productCodes);

products
    .filter(code -> code.startsWith("P-"))
    .map(String::toLowerCase)
    .subscribe(System.out::println);
```

The publisher emits each product code in the order provided by the iterator. With `List`, element order is preserved by list position. With some `Set` implementations, iteration order may not be guaranteed; if the business logic depends on order, choose a collection with explicit ordering rules.

An empty collection creates an empty `Flux`:

```java
Flux<String> noProducts =
    Flux.fromIterable(Collections.emptyList());
```

When subscribed, the publisher emits no `onNext`; it sends `onComplete`. This is a valid empty stream, not an error.

`Iterable` provides an iterator to traverse the data. Reactor fetches data when the publisher is subscribed to and consumes it according to downstream demand. With a re-iterable collection like `List`, each subscription typically creates its own traversal:

```java
Flux<String> names =
    Flux.fromIterable(List.of("An", "Bình", "Chi"));

names.subscribe(name -> System.out.println("A: " + name));
names.subscribe(name -> System.out.println("B: " + name));
```

The two subscribers receive two independent emissions from the same input data. This is still a cold publisher: subscribing again does not automatically share the results of the previous run.

Do not modify the collection while the pipeline is traversing it. For collections with concurrent modification detection, altering the structure during iteration can lead to `ConcurrentModificationException`. If data needs to change over time, design a dedicated event source instead of using a collection that is concurrently updated by multiple threads.

### When the input is a Stream

A Java `Stream` differs from an `Iterable`: a stream can only be consumed once. If you pass an already-created stream directly via `Flux.fromStream(stream)`, a subsequent subscription may fail because the stream has already been used or closed.

If multiple subscriptions are needed, pass a supplier that creates a new stream for each subscription:

```java
List<String> names = List.of("An", "Bình", "Chi");

Flux<String> namePublisher =
    Flux.fromStream(names::stream);
```

Reactor closes the stream after the stream finishes or is cancelled. The supplier must create a fresh stream on each invocation and must not return an already-consumed stream.

## 5. Creating a Number Sequence with `range`

`Flux.range(start, count)` creates a stream of `count` consecutive integers starting from `start`.

```java
Flux<Integer> sequence = Flux.range(10, 4);

sequence.subscribe(System.out::println);
```

The stream emits:

```text
10
11
12
13
```

The second parameter is the number of elements, not the ending value. Therefore:

```java
Flux.range(1, 5)
```

emits five numbers `1, 2, 3, 4, 5`. If you want to generate a sequence from 1 to 100, you can write `Flux.range(1, 100)`.

Some edge cases to keep in mind:

- `Flux.range(5, 0)` creates an empty stream and completes.
- A negative `count` is invalid.
- `range` produces integers of type `Integer`; if you need another numeric type or complex generation rules, choose an appropriate source and transformation.

A source from `range` is particularly useful for generating sample data, producing sequence numbers, index-based pagination, or experimenting with operators:

```java
Flux<String> pageLabels =
    Flux.range(0, 5)
        .map(index -> "Trang " + (index + 1));
```

The result is five page labels. There is no need to pre-create a list of integers just to convert that list into a `Flux`.

## 6. Combining Sources with Operators

Publishers created from values, arrays, collections, or number ranges can all be connected into the same pipeline. Operators such as `map`, `filter`, `flatMap`, and `collectList` transform or aggregate data without modifying the original source.

For example, create a stream of product codes from a collection, filter valid codes, and map them to objects:

```java
record Product(String code, String displayName) {}

List<String> codes =
    List.of("P-100", "X-404", "P-200");

Flux<Product> products =
    Flux.fromIterable(codes)
        .filter(code -> code.startsWith("P-"))
        .map(code -> new Product(code, "Sản phẩm " + code));
```

You can generate indices using `range` and combine them with another source. For instance, each element in a list is paired with a position:

```java
List<String> tasks = List.of("validate", "persist", "notify");

Flux<String> indexedTasks =
    Flux.range(0, tasks.size())
        .map(index -> (index + 1) + ". " + tasks.get(index));
```

The result is `1. validate`, `2. persist`, `3. notify`. In this example, `range` generates the indices, and `map` looks up the corresponding element in the list.

If you only need to collect the elements of a `Flux` into a list at the end of the pipeline, use `collectList()`:

```java
Mono<List<Integer>> collected =
    Flux.range(1, 4)
        .map(number -> number * 10)
        .collectList();
```

The result is a `Mono<List<Integer>>` emitting the list `[10, 20, 30, 40]`. This collection step needs to hold the elements until the source completes; for large or unbounded streams, do not gather everything into memory.

## 7. Data Creation Time and Per-Subscription Behavior

When working with sources, distinguish three points in time:

1. **Assembly:** the application calls methods such as `Mono.just`, `Flux.fromIterable`, or `Flux.range` to build the pipeline description.
2. **Subscription:** a subscriber registers; the publisher sets up the emission process and creates the subscription.
3. **Demand and signals:** the subscriber requests data; the publisher emits `onNext` according to demand, then sends `onComplete` or `onError`.

Not every value is created at the same point in time. With `Mono.just(load())`, the `load()` method runs at assembly time. With `Mono.fromSupplier(this::load)`, the supplier runs on subscribe. This difference matters if the data-fetching operation is expensive, depends on current state, or needs to be re-executed for each subscriber.

Sources from values, arrays, collections, and ranges are typically cold sources. Each subscription creates a new consumption pass as defined by the publisher. If multiple subscribers need to observe a single emission, use an appropriate source-sharing mechanism; calling `subscribe()` multiple times on a cold publisher does not automatically create multicast behavior.

Backpressure still matters for finite sources. A subscriber can request data incrementally; the publisher must not emit more elements than the demand received. For example, when downstream requests only two elements from `Flux.range(1, 5)`, the publisher can emit the first two elements and wait for the next request.

## 8. Testing Created Sources

You can use `StepVerifier` in Reactor Test to verify the sequence of values and the terminal signal. The examples below test sources created from a value, array, collection, and range:

```java
StepVerifier.create(Mono.just("ready"))
    .expectNext("ready")
    .verifyComplete();

StepVerifier.create(Flux.fromArray(new Integer[] {2, 4, 6}))
    .expectNext(2, 4, 6)
    .verifyComplete();

StepVerifier.create(Flux.fromIterable(List.of("A", "B")))
    .expectNext("A", "B")
    .verifyComplete();

StepVerifier.create(Flux.range(3, 3))
    .expectNext(3, 4, 5)
    .verifyComplete();
```

Each test verifies both the values and the completion signal. For an empty publisher, you can verify that no elements are emitted:

```java
StepVerifier.create(Flux.range(10, 0))
    .verifyComplete();
```

When testing sources created from a supplier or `defer`, also verify the number of times the supplier is invoked to confirm that data is only created at the expected time and recreated for the exact number of subscriptions.

## 9. Choosing Operators and Avoiding Common Mistakes

| Need | Recommended | Notes |
|---|---|---|
| A result that is already available | `Mono.just(value)` | Value is evaluated at assembly time |
| A synchronous computation that should run on subscribe | `Mono.fromSupplier(...)` | A `null` value produces an empty publisher |
| A value that may be absent | `Mono.justOrEmpty(...)` | Represents absence via completion |
| Emit each element of an array | `Flux.fromArray(array)` | Does not emit the whole array as one element |
| Emit each element of a collection | `Flux.fromIterable(items)` | Each subscription performs a traversal |
| Emit each element of a Stream | `Flux.fromStream(supplier)` | Supplier must create a new stream per subscription |
| Generate a consecutive integer sequence | `Flux.range(start, count)` | Second parameter is the element count |

Common mistakes when starting with source creation:

- **Using `Mono.just` for data that may be absent.** If the input can be `null`, use `justOrEmpty` or an appropriate publisher instead of letting an error occur.
- **Confusing a collection with its elements.** `Mono.just(list)` emits one `List` object; `Flux.fromIterable(list)` emits each element.
- **Assuming `just` defers the function call.** The argument to `just` is evaluated before the method is called; use `fromSupplier` or `defer` if deferral is needed.
- **Re-subscribing to an already-used Stream.** Use `Flux.fromStream(() -> source.stream())` to create a fresh stream each time.
- **Misunderstanding the parameters of `range`.** The second parameter is the number of elements, not the end value of the sequence; calculate the count to emit.
- **Collecting a large stream into a List.** `collectList()` holds all elements in memory; use it only when the data size is appropriate.

## 10. Practice Exercise

A service needs to create a pipeline to process a list of transaction codes. The input data may come from an array, a `List` loaded from a repository, or a sequence of numbers generated by the program.

Write the corresponding publishers and explain your choices:

1. Create a `Mono` that emits a single transaction code.
2. Create a `Flux` that emits each code in the array `{"TX-01", "TX-02", "TX-03"}`.
3. Create a `Flux` that emits each element from `List.of("TX-04", "TX-05")`.
4. Create a `Flux` consisting of ten sequence numbers starting from 100.
5. Create a publisher from a supplier so that the data-reading operation only runs when there is a subscription.
6. Use `StepVerifier` to verify the order of elements and the completion signal.

After practicing, answer for yourself: when is `Mono` needed and when is `Flux` needed; why is `Mono.just(list)` different from `Flux.fromIterable(list)`; what happens when subscribing multiple times; and why can a `Stream` not be reused like a `List`?

Choosing the right source helps the pipeline accurately express element cardinality, data retrieval timing, and the lifecycle of each subscription.
