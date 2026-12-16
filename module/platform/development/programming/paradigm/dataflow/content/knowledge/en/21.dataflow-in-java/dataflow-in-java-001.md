# Representing Transformations with Function, Predicate, and Functional Types

In Java, a dataflow processing step can be represented as a value: a function that takes input data and returns transformed data, a condition that decides whether a record proceeds, or an action that consumes data. When operations are represented as function objects, a program can compose them, pass them into other components, configure pipelines, and test each step independently.

For example, an order pipeline might consist of the following steps: normalizing the customer ID, checking that the order is paid, converting the order into a revenue line item, and summing by customer. Each transformation can be represented with `Function<T, R>`, conditions with `Predicate<T>`, and then combined with the Stream API or a dataflow runtime.

This lesson belongs to the **Dataflow in Java** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is on `java.util.function`, especially `Function` and `Predicate`, along with related functional types, composition, how to wire them into a pipeline, and the contracts that must be upheld when exceptions, side effects, or parallel processing are involved.

## Learning Objectives

After this lesson, you will be able to:

1. Explain functional interfaces and the role of lambdas/method references in Java dataflow.
2. Use `Function<T, R>` to represent transformations and `Predicate<T>` to represent filter conditions.
3. Compose functions with `compose`/`andThen`, and compose predicates with `and`/`or`/`negate`.
4. Choose `Consumer`, `Supplier`, `UnaryOperator`, `BinaryOperator`, and `BiFunction` for their intended roles.
5. Leverage primitive functional interfaces to reduce boxing/unboxing.
6. Combine functional types with `Stream.map`, `filter`, `flatMap`, and terminal operations.
7. Design functions that are easy to test, deterministic, and safe when a pipeline runs in parallel.
8. Handle exceptions and side effects at the appropriate boundaries of a pipeline.

## 1. What is a Functional Interface?

A functional interface is an interface with exactly one abstract method. It may have default methods and static methods, but only a single abstract method so that a lambda expression or method reference can provide its implementation.

Example:

```java
@FunctionalInterface
interface Transformer<T, R> {
    R transform(T input);
}

Transformer<String, Integer> length = text -> text.length();
int result = length.transform("dataflow"); // 8
```

`@FunctionalInterface` is not required to create a functional interface, but the compiler will verify that the interface still satisfies the single-abstract-method rule. The annotation helps catch accidental changes that would make the interface incompatible with lambdas.

Java provides many built-in functional interfaces in `java.util.function`. Using standard types makes APIs easier to compose with the Stream API and Java libraries than defining custom interfaces for every transformation.

### Lambdas and Method References

A lambda expresses an implementation of the abstract method:

```java
Function<String, Integer> parse = text -> Integer.parseInt(text);
Predicate<String> nonEmpty = text -> !text.isEmpty();
```

A method reference uses an existing method as the implementation:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Order, Long> amount = Order::amount;
Predicate<String> nonEmpty = text -> !text.isEmpty();
```

Lambdas are generally suitable when a short expression or inline logic combination is needed. Method references are useful when the operation already has a clear name and compatible signature.

### Function Objects as Data Describing Processing

A `Function<T, R>` can be stored in a variable, passed as a parameter, returned from a method, or configured in a registry. Creating a function object does not necessarily execute the transformation; calling `apply` runs the function body.

```mermaid
flowchart LR
    A["Input value T"] --> F["Function<T, R>"]
    F --> B["Output value R"]
    P["Predicate<T>"] --> D{"test(input)?"}
    A --> D
    D -->|"true"| N["Continue pipeline"]
    D -->|"false"| X["Filter out"]
```

Separating description from execution makes it possible to build configurable pipelines. However, not every runtime defers execution: calling `function.apply(value)` directly executes immediately; Stream intermediate operations have their own lazy mechanism.

## 2. Function<T, R>: Representing Transformations

`Function<T, R>` is a functional interface representing a transformation from type `T` to type `R`. Its abstract method is `R apply(T input)`.

```java
Function<String, Integer> length = String::length;
int count = length.apply("dataflow"); // 8
```

`Function` is suitable for parsing, normalization, projection, enrichment, mapping, and converting domain objects to DTOs.

### Function.identity() and Composition
`Function.identity()` creates a function that returns its input unchanged. It is useful when an API requires a function, but that step does not need to alter the data.

```java
Function<Order, Order> unchanged = Function.identity();
Order sameOrder = unchanged.apply(order);
```

`andThen` runs the current function first and then runs the next function. `compose` runs the passed-in function first and then runs the current function.

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase = value -> value.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
Function<String, Integer> pipeline = trim.andThen(uppercase).andThen(length);
int size = pipeline.apply("  dataflow  "); // 8
```
With `f.andThen(g)`, the order is equivalent to `g(f(x))`; with `f.compose(g)`, the order is equivalent to `f(g(x))`. Generics allow the compiler to verify that the output type of the preceding step is compatible with the input type of the following step.

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = value -> value * 2;
Function<String, Integer> parseThenDouble = doubleValue.compose(parse);
int answer = parseThenDouble.apply("21"); // 42
```

If a step throws an exception, subsequent steps do not run and the exception propagates to the caller, unless handled inside the function or the orchestration layer. Composition does not automatically convert exceptions into typed error results.

## 3. Predicate<T>: Representing Conditions

`Predicate<T>` represents a condition that accepts a value of type `T` and returns a `boolean`. Its abstract method is `boolean test(T value)`. Predicates are commonly used for filtering, validation, routing, and guard conditions.

```java
Predicate<Order> isPaid = order -> order.status() == Status.PAID;
Predicate<Order> positiveAmount = order -> order.amount() > 0;
boolean accepted = isPaid.test(order) && positiveAmount.test(order);
```

### Composing Predicates

- `and(other)`: both predicates must be true; short-circuiting.
- `or(other)`: at least one predicate is true; short-circuiting.
- `negate()`: inverts the true/false result.
- `Predicate.not(predicate)`: static helper since Java 11 to create a negated predicate.

```java
Predicate<Order> paid = order -> order.status() == Status.PAID;
Predicate<Order> highValue = order -> order.amount() >= 1_000_000;
Predicate<Order> eligible = paid.and(highValue);
Predicate<Order> notPaid = paid.negate();
Predicate<String> nonEmpty = Predicate.not(String::isEmpty);
```

With `and`, if the left-hand predicate returns false, the right-hand predicate is not called. With `or`, if the left-hand predicate is true, the right-hand predicate is not called. Therefore, predicates should be pure and must not rely on side effects or assume that all branches will be executed.

### Predicate.isEqual

`Predicate.isEqual(target)` creates a predicate that compares the input with the target using `Objects.equals`, thus handling null according to `Objects.equals` semantics:

```java
Predicate<String> isReady = Predicate.isEqual("READY");
boolean ready = isReady.test(status);
```

A predicate only returns true/false. If you need to explain why data is invalid, use a validation function that returns a richer result type such as `ValidationResult`, or separate the filtering step from the step that produces rejection reasons.

## 4. Commonly Used Functional Interfaces

The `java.util.function` package provides many standard functional types. Choosing the interface by input/output shape helps an API express its exact role and avoids defining unnecessary custom types.

| Interface | Abstract method | Dataflow role | Example |
| --- | --- | --- | --- |
| `Function<T,R>` | `R apply(T)` | One input, one output of another type | Parse string to integer. |
| `Predicate<T>` | `boolean test(T)` | Check/route/filter | Order is paid. |
| `Consumer<T>` | `void accept(T)` | Consume input, return no output | Write log or send to sink. |
| `Supplier<T>` | `T get()` | Supply a value when called | Generate batch ID or read configuration. |
| `UnaryOperator<T>` | `T apply(T)` | Same-type transformation | Normalize string. |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Two inputs, one output | Combine two records. |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Condition over two inputs | Match two keys. |
| `BiConsumer<T,U>` | `void accept(T,U)` | Consume two inputs | Write key/value. |
| `BinaryOperator<T>` | `T apply(T,T)` | Merge two values of the same type | Sum/merge two aggregates. |

### UnaryOperator and BinaryOperator

`UnaryOperator<T>` is a specialization of `Function<T,T>`; the input and output types are the same. `BinaryOperator<T>` is a specialization of `BiFunction<T,T,T>`; both inputs and the output share the same type.

```java
UnaryOperator<String> normalize = value -> value.trim().toLowerCase(Locale.ROOT);
BinaryOperator<Long> add = Math::addExact;

String normalized = normalize.apply("  JAVA  "); // java
long total = add.apply(10L, 20L);                 // 30
```

`BinaryOperator` frequently appears in reduce/aggregate operations. For merges running in a distributed or parallel manner, the operator should be associative; if the runtime can reorder merges, commutativity may also be required so the result does not depend on ordering.

### Consumer and Supplier

```java
Consumer<Order> audit = order -> System.out.println(order.id());
Supplier<String> requestId = () -> UUID.randomUUID().toString();

audit.accept(order);
String id = requestId.get();
```

`Consumer` typically represents an effect at the end of a pipeline or a callback. `Supplier` represents a value generated or read upon invocation; if a supplier has side effects or returns a value that changes on every call, it must not be assumed to be deterministic or to run only once.

### BiFunction and Combining Two Data Streams

`BiFunction<T,U,R>` is useful when an operator takes two inputs, such as joining two matched records or combining partial aggregates:

```java
BiFunction<Order, Customer, EnrichedOrder> enrich =
        (order, customer) -> new EnrichedOrder(order.id(), customer.segment(), order.amount());
```

This interface only describes the function that combines two values. Synchronizing two streams, joining keys, buffering, windowing, and handling unmatched records are the responsibility of the operator/runtime.

## 5. Primitive Functional Interfaces and Boxing

Generic types such as `Function<Integer, Integer>` use object wrappers. When processing large numbers of primitive values, boxing/unboxing can create unnecessary allocations or overhead. Java provides specialized functional interfaces for primitives.

| Interface | Signature | Example |
| --- | --- | --- |
| `IntFunction<R>` | `R apply(int)` | Convert int to DTO/string. |
| `ToIntFunction<T>` | `int applyAsInt(T)` | Extract quantity from record. |
| `IntUnaryOperator` | `int applyAsInt(int)` | Normalize/increment int. |
| `IntPredicate` | `boolean test(int)` | Filter positive numbers. |
| `IntConsumer` | `void accept(int)` | Write or add an int. |
| `IntSupplier` | `int getAsInt()` | Generate int value. |
| `LongUnaryOperator` | `long applyAsLong(long)` | Transform long. |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Merge two longs. |
| `ToLongFunction<T>` | `long applyAsLong(T)` | Extract amount from record. |

Example using `mapToLong` to convert an object stream to a primitive stream:

```java
ToLongFunction<Order> amount = Order::amount;
long total = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .mapToLong(amount)
        .sum();
```

Primitive specializations are not always necessary. For small datasets or when downstream APIs require objects, the difference may be negligible. Prioritize the right data types and measure allocation/throughput on realistic workloads.

## 6. Combining Functions with the Stream API

The Stream API provides finite or infinite dataflow pipelines consisting of a source, intermediate operations, and a terminal operation. Functional interfaces define the logic for each step:

| Stream operation | Typical functional interface | Meaning |
| --- | --- | --- |
| `map` | `Function<T,R>` | Transform each element. |
| `filter` | `Predicate<T>` | Keep elements satisfying condition. |
| `flatMap` | `Function<T, Stream<R>>` | One element produces zero or more elements. |
| `peek` | `Consumer<T>` | Observe elements; should not be used for business side effects. |
| `reduce` | `BinaryOperator<T>` or another accumulator | Combine multiple elements into a result. |
| `forEach` | `Consumer<T>` | Consume elements at the terminal stage. |

Example:

```java
List<String> customerIds = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(Order::customerId)
        .map(String::trim)
        .distinct()
        .toList();
```

In this pipeline, `filter` uses a predicate; each `map` uses a function. `distinct` is a stateful intermediate operation; `toList` is a terminal operation that collects the results.

### Lazy Evaluation

Intermediate operations such as `filter`, `map`, and `flatMap` are typically lazy: they describe the pipeline without traversing the source yet. A terminal operation such as `toList`, `collect`, `count`, `reduce`, or `forEach` triggers traversal.

```java
Stream<Order> pipeline = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(this::enrich);

// Does not traverse orders just because the pipeline is declared.
List<EnrichedOrder> result = pipeline.toList(); // begins execution
```

A Stream can only be consumed once. You cannot invoke two terminal operations on the same already-consumed stream; if two results are needed, create a new stream from a re-readable source or intentionally materialize/copy the data.

### flatMap: One Input to Many Outputs

`map` produces one output per input. `flatMap` is used when one input can produce zero or more outputs, for example an order containing multiple order lines:

```java
List<OrderLine> lines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .toList();
```

The function passed to `flatMap` returns a sub-stream; the runtime flattens the sub-streams into a single stream. Care must be taken with lifecycle if sub-streams are created from I/O; do not open streams/files without explicit resource-closing rules.

### reduce and BinaryOperator

`reduce` combines elements to produce a single result. When using a parallel stream, the combiner must obey the associativity rule; a non-associative operation can produce different results when the runtime changes grouping.

```java
long total = amounts.stream().reduce(0L, Math::addExact);
```

For integer addition with overflow checking, `Math.addExact` throws an exception when exceeding the `long` range. For floating-point numbers, addition order can change rounding error because floating-point addition is not strictly associative.

### Do Not Use peek as a Sink

`peek` is primarily for observation/debugging. Because Streams are lazy and traversal can be optimized, you should not rely on `peek` to perform business side effects such as writing to a database or sending messages. Place side effects in a terminal operation/sink with clear semantics.

## 7. Designing Pipelines with Named Functions

When a pipeline has multiple steps, transformations should be separated into small functions named after their business meaning. This makes the plan easier to read, allows testing each step individually, and enables logic reuse:

```java
Function<String, String> normalizeCustomerId =
        raw -> raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);

Predicate<Order> isPaid = order -> order.status() == Status.PAID;

Function<Order, OrderView> toView = order ->
        new OrderView(normalizeCustomerId.apply(order.customerId()), order.amount());

Function<Order, OrderView> paidOrderToView =
        order -> isPaid.test(order) ? toView.apply(order) : null;
```

The last snippet returns `null` for invalid records, which is usually not a good design for a Stream pipeline. Separate the condition into `filter` and the transformation into `map` so the output type is not nullable due to control flow:

```java
List<OrderView> views = orders.stream()
        .filter(isPaid)
        .map(toView)
        .toList();
```

### Composing into a Reusable Function

```java
Function<String, String> normalize =
        raw -> raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);
Function<Order, String> customerKey = Order::customerId;
Function<Order, String> normalizedCustomerKey = customerKey.andThen(normalize);
```

Returning an empty string for null in `normalize` is a business decision that should be explicitly documented. If null is an invalid input, you may choose to reject it or use `Optional`/`ValidationResult` instead of silently turning it into an empty string.

### Functions with Generic Variance

When writing an API that accepts a function, wildcards can be used to allow the function to accept a supertype of the input and return a subtype of the output:

```java
static <T, R> List<R> transform(
        List<T> input, Function<? super T, ? extends R> mapper) {
    return input.stream().map(mapper).toList();
}
```

`? super T` allows the mapper to accept `T` or a supertype of `T`; `? extends R` allows the mapper to return `R` or a subtype of `R`. This is the consumer/producer principle that keeps the API flexible while remaining type-safe.

## 8. Pure Functions, State, and Side Effects

A functional interface only specifies a method's shape; it does not guarantee that the function is pure, stateless, or thread-safe.

### Pure Functions

A pure function produces the same output for the same input and causes no observable side effects. Pure functions are easy to test, cache, retry, and run in parallel because they do not depend on invocation order or external state.

```java
Function<String, String> normalize =
        value -> value.trim().toLowerCase(Locale.ROOT);
```

### Functions with Captured State

A lambda can capture variables from its enclosing scope if those variables are final or effectively final. However, the captured object itself can still be mutable:

```java
AtomicLong counter = new AtomicLong();
Function<Order, Long> numberOrder = order -> counter.incrementAndGet();
```

The function above is non-deterministic: the same order may receive different sequence numbers depending on execution scheduling. `AtomicLong` protects the increment from data races, but it does not make the result deterministic. If the pipeline requires a stable sequence, assign sequences at a boundary with clear ordering.

### Stateless and Non-Interfering in Streams

The Stream API generally requires behavioral parameters not to interfere with the source and not to mutate shared state in a way that causes races. With parallel streams, a lambda may be invoked concurrently across multiple threads. Avoid updating a shared `ArrayList` or `HashMap` from `map`/`filter`; use an appropriate collector or reduction.

```java
// Unsafe: shared ArrayList modified from multiple workers.
List<Long> totals = new ArrayList<>();
orders.parallelStream().forEach(order -> totals.add(order.amount()));

// Safer: let Stream collect results via a terminal operation.
List<Long> collected = orders.parallelStream()
        .map(Order::amount)
        .toList();
```

### Side Effects at Boundaries

Placing side effects at sink/terminal boundaries separates transformations from effects. If a sink may retry, the effect needs idempotency or a transaction. `Consumer<T>` represents a consuming action, but the interface itself does not provide exactly-once delivery, retries, or transactions.

## 9. Null, Optional, and Checked Exceptions

### Null Contract

`Function` does not forbid null inputs or outputs. However, passing null through many steps makes a pipeline hard to read and prone to `NullPointerException`. Decide whether null is a valid value, a missing value, or an invalid input.

Several options:

- Reject null at the source/validation boundary and emit an error with a reason.
- Use `Optional<T>` when a lookup operation may yield no result.
- Use a result type like `ValidationResult<T>` when multiple errors or rejection reasons are needed.
- Only use a default value if that default has clear business meaning.

Example with Optional:

```java
Function<String, Optional<Customer>> findCustomer =
        id -> repository.findById(id);

Optional<CustomerView> view = findCustomer.apply(customerId)
        .map(customer -> new CustomerView(customer.id(), customer.name()));
```

`Optional.map` only runs the mapper when a value is present. If the mapper returns null, the resulting Optional becomes empty; therefore, the mapper should return a non-null object or use `flatMap` if the mapper already returns an `Optional`.

### Checked Exceptions

Standard methods like `Function.apply` and `Predicate.test` do not declare checked exceptions. Therefore, a lambda cannot directly throw an unhandled checked exception:

```java
// Does not compile if readConfig() throws IOException:
// Function<Path, Config> load = path -> readConfig(path);
```

You can handle the exception inside the lambda and convert it to a result type, or wrap it into an unchecked exception for the orchestration layer to handle at the boundary:

```java
Function<Path, Config> load = path -> {
    try {
        return readConfig(path);
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
};
```

Wrapping exceptions maintains compatibility with functional APIs, but does not replace an error contract. You must preserve the cause, classify retryable vs. permanent failures, and decide whether errors propagate to the caller, go to an error side output, or fail the entire pipeline. Do not wrap every exception into a generic error that loses context.

## 10. Java 17 Example: Order Pipeline

The complete example below uses `Predicate<Order>` to select valid paid orders, `Function<Order, OrderView>` to transform records, and `Consumer<OrderView>` as an illustrative sink. The functions are declared separately so they can be tested independently and reused.

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class DataflowFunctionsDemo {
    enum Status { PAID, PENDING, CANCELLED }

    record Order(String id, String customerId, Status status, long amount) {}
    record OrderView(String orderId, String customerId, long amount) {}

    static final Function<String, String> trim = String::trim;
    static final Function<String, String> uppercase =
            value -> value.toUpperCase(Locale.ROOT);
    static final Function<String, String> normalizeCustomerId =
            trim.andThen(uppercase);

    static final Predicate<Order> validPaidOrder = order ->
            order != null
                    && order.status() == Status.PAID
                    && order.amount() > 0
                    && order.customerId() != null
                    && !order.customerId().isBlank();

    static final Function<Order, OrderView> toView = order ->
            new OrderView(order.id(),
                    normalizeCustomerId.apply(order.customerId()),
                    order.amount());

    public static void main(String[] args) {
        List<Order> source = List.of(
                new Order("O-1", " c01 ", Status.PAID, 120_000),
                new Order("O-2", "C02", Status.PENDING, 90_000),
                new Order("O-3", "C01", Status.PAID, 80_000),
                new Order("O-4", "C03", Status.CANCELLED, 50_000)
        );

        List<OrderView> accepted = source.stream()
                .filter(validPaidOrder)
                .map(toView)
                .toList();

        Map<String, Long> totalByCustomer = accepted.stream()
                .collect(Collectors.groupingBy(
                        OrderView::customerId,
                        Collectors.summingLong(OrderView::amount)));

        Consumer<OrderView> sink = System.out::println;
        accepted.forEach(sink);
        System.out.println(totalByCustomer);
    }
}
```

The result contains only `O-1` and `O-3`; the customer ID is normalized to `C01`, and the total revenue for customer `C01` is `200000`. The pipeline cleanly separates conditions, transformations, aggregation, and the sink.

### Reading the Pipeline by Data Types

```text
Stream<Order>
  -- filter(Predicate<Order>) --> Stream<Order>
  -- map(Function<Order, OrderView>) --> Stream<OrderView>
  -- collect(groupingBy(...)) --> Map<String, Long>
```

Each step has explicit input/output types. The compiler verifies that `validPaidOrder` accepts `Order`, and `toView` accepts `Order` and returns `OrderView`; type mismatch errors are typically caught at compile time rather than runtime.

## 11. Functions in CompletableFuture and Asynchronous Dataflow

`CompletableFuture` uses functional interfaces to describe the next step when a result becomes available:

| Method | Common functional type | Role |
| --- | --- | --- |
| `supplyAsync` | `Supplier<T>` | Start a task that produces a value asynchronously. |
| `thenApply` | `Function<T,R>` | Transform the result when the future completes. |
| `thenCompose` | `Function<T, CompletionStage<R>>` | Chain another asynchronous step and flatten nested stages. |
| `thenAccept` | `Consumer<T>` | Consume the result without producing a new value. |
| `thenCombine` | `BiFunction<T,U,R>` | Combine two completed futures. |
| `exceptionally` | `Function<Throwable, T>` | Convert an error into a fallback value of the same type. |
Example:

```java
CompletableFuture<Order> loaded = CompletableFuture.supplyAsync(
        () -> repository.load(orderId), executor);

CompletableFuture<OrderView> view = loaded
        .thenApply(toView)
        .thenApply(this::addDisplayLabel);

CompletableFuture<Void> written = view.thenAccept(viewSink::write);
```

`thenApply` accepts a synchronous function on the result. If the next step itself returns a `CompletionStage`, use `thenCompose` to avoid `CompletableFuture<CompletableFuture<T>>`. `thenAccept` is a consumption point; if `write` has side effects, retry/idempotency rules must be defined at the sink.

### thenApply and thenCompose

```java
Function<Order, CompletionStage<Customer>> loadCustomer =
        order -> customerService.load(order.customerId());

CompletableFuture<CompletionStage<Customer>> nested =
        loaded.thenApply(loadCustomer);

CompletableFuture<Customer> flattened =
        loaded.thenCompose(loadCustomer);
```

`thenApply` keeps the returned stage wrapped inside, creating a nested future. `thenCompose` flattens the inner stage into the current chain, similar to `flatMap` on other abstractions.

### Choosing an Executor

Async overloads without an executor parameter typically use the common ForkJoinPool. For blocking I/O, pass an appropriate executor instead of occupying workers from the pool used for CPU tasks. Continuations without the `Async` suffix may run on the thread completing the future or the calling thread depending on state; do not rely on a specific thread unless guaranteed by the API.

## 12. Applying with the Flow API

The Java Flow API (`java.util.concurrent.Flow`) defines `Publisher`, `Subscriber`, `Subscription`, and `Processor` following the Reactive Streams model. `Function` and `Predicate` do not create publishers/processors on their own, but they are the transformation units invoked inside a `Processor` or operator adapter.

A map processor conceptually performs:

```text
onNext(input):
    output = mapper.apply(input)
    downstream.onNext(output)
```

A filter processor performs:

```text
onNext(input):
    if predicate.test(input):
        downstream.onNext(input)
    else:
        request replacement demand if protocol requires it
```

In a real implementation, the adapter must honor subscription demand, never emit more items than the subscriber has requested, handle `onError`/`onComplete`, propagate cancellation, and never call downstream in violation of the Reactive Streams protocol. A pure `Function` or `Predicate` only describes logic for a single item; it does not solve backpressure or subscription lifecycle by itself.

## 13. Validation Results and Asynchronous Error Handling

If you only need a keep/drop decision for a record, `Predicate<T>` is sufficient. If rejection reasons are needed, create an explicit result type:

```java
record Validation<T>(T value, List<String> errors) {
    boolean valid() { return errors.isEmpty(); }
}

Function<Order, Validation<Order>> validate = order -> {
    List<String> errors = new ArrayList<>();
    if (order.amount() <= 0) errors.add("amount must be positive");
    if (order.customerId() == null || order.customerId().isBlank()) {
        errors.add("customerId is required");
    }
    return new Validation<>(order, List.copyOf(errors));
};
```

After validation, the pipeline can route `valid()` items to the business path and route failures to the rejection/DLQ path. The result type preserves context and multiple reasons rather than just a boolean.

### Error Handling in a CompletableFuture Chain

`exceptionally` receives an error and returns a fallback value; `handle` receives both the result and the error and always produces a new result; `whenComplete` observes the result/error without altering the original completion value (though if the callback itself throws an exception, dependent stages may fail).

```java
CompletableFuture<OrderView> recovered = loaded
        .thenApply(toView)
        .exceptionally(error -> fallbackView(error));

CompletableFuture<OrderView> inspected = loaded
        .thenApply(toView)
        .whenComplete((value, error) -> metrics.record(value, error));
```

Do not use fake fallbacks to mask errors if consumers could mistake them for real data. The error contract should distinguish valid fallbacks, rejections, and processing failures.

## 14. Testing Functions and Pipelines

Because functions are represented as values, each step can be tested individually before assembling the pipeline.

### Unit Tests for Function

Test inputs/outputs, null contracts, boundary values, and exceptions:

```java
assertEquals("C01", normalizeCustomerId.apply(" c01 "));
assertEquals(42, parseThenDouble.apply("21"));
assertThrows(NumberFormatException.class, () -> parseThenDouble.apply("abc"));
```

### Unit Tests for Predicate

Test both true and false cases, especially boundaries such as zero amount, invalid status, and null fields:

```java
assertTrue(validPaidOrder.test(new Order("O-1", "C1", Status.PAID, 100)));
assertFalse(validPaidOrder.test(new Order("O-2", "C1", Status.PENDING, 100)));
assertFalse(validPaidOrder.test(new Order("O-3", "C1", Status.PAID, 0)));
```

### Testing Composition

Verify the order of function composition with an example where swapping the order changes the result. With `trim → uppercase → length`, an input containing whitespace helps catch accidentally placing `length` before `trim`.

### Testing Parallel Safety

If a function is used in a parallel stream or across multiple workers, test with many concurrent inputs and verify:

- No shared mutable state causes races/lost updates.
- Results do not depend on scheduling order if the contract does not require ordering.
- Aggregates produce the same result under the chosen semantics.
- Side effects only occur at defined boundaries and support idempotency on retry.

### Property-Based Testing

Many random strings can be generated to verify properties:

```text
normalize(normalize(x)) == normalize(x)  // idempotent normalization
predicate(x) == expectedRule(x)
pipeline(x) == referenceImplementation(x)
```

A normalization is idempotent if applying it multiple times does not change the result after the first application. This is a useful property for testing trim/case normalization.

## 15. Performance and Choosing Functional Types

Functional interfaces make APIs flexible, but do not automatically make code faster or slower. The JIT compiler can inline lambdas/method references when call sites are sufficiently stable; lambda allocations can also be optimized depending on the implementation. You should not assume every lambda always allocates a new object per record.

### Factors to Measure

- Boxing/unboxing when using generic wrappers instead of primitive specializations.
- Allocation of intermediate collections and result objects.
- Cost of predicates and filter selectivity.
- Cost of parsing/lookup/I/O inside functions.
- Sequential vs. parallel stream and task splitting/merging overhead.
- Contention if lambdas update shared state.

### When to Use Parallel Streams?

Parallel streams can be helpful for CPU-bound workloads with sufficiently large datasets, independent operations, and reductions with valid semantics. They are generally unsuitable if:

- The work is primarily blocking I/O using the uncontrolled common pool.
- Functions rely on shared mutable state or order-dependent side effects.
- The dataset is small, where task-splitting overhead outweighs the benefit.
- Backpressure, cancellation, retries, or per-subscription resource limits are required.

If you need control over concurrency, queues, retries, cancellation, and backpressure, use an appropriate executor/`CompletableFuture` or reactive/dataflow framework rather than expecting parallel streams to provide all operational mechanics.

### Do Not Benchmark with a Single Run

Use warm-up, multiple runs, identical inputs/configurations, and measure throughput, latency, and allocation/GC. Profile before replacing `Function` with manual loops; the compiler may already optimize the abstraction well.

## 16. Workflow for Designing Pipelines with Functional Types

1. **Identify input/output types:** what type does each step accept and return?
2. **Separate transformations and conditions:** use `Function` for transformations, `Predicate` for true/false decisions.
3. **Name functions by business meaning:** `normalizeCustomerId`, `isEligible`, `toInvoiceLine` are clearer than long inline lambdas.
4. **Compose in clear order:** use `andThen`/`compose`; place `filter` before `map` when mapping is only valid for records passing the condition.
5. **Choose interfaces matching roles:** `Consumer` for effects, `Supplier` for value sources, `UnaryOperator` for same-type transforms, `BinaryOperator` for merges.
6. **Define null/error semantics:** rejection, `Optional`, `ValidationResult`, or exception policy.
7. **Determine purity/concurrency:** does the function capture mutable state; will it run in parallel or retry?
8. **Choose execution model:** direct invocation, Stream, `CompletableFuture`, or Flow/reactive runtime.
9. **Place effects at boundaries:** sinks, transactions, and idempotency must have explicit contracts.
10. **Test and measure:** unit/property tests for functions; integration/benchmark tests for the executing pipeline.

## 17. Common Mistakes When Using Function and Predicate

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `Predicate` when rejection reasons are needed | Loses information on why a record was rejected | Return `ValidationResult` or an error type. |
| Swapping `compose` and `andThen` | Steps execute in the wrong order | Explicitly keep in mind `f.andThen(g) = g(f(x))`. |
| Invoking side effects in `map`/`filter` | Retries/parallel execution may duplicate or reorder effects | Move effects to a sink with transactions/idempotency. |
| Using shared mutable collections in parallel streams | Race conditions or lost updates | Use collectors/reductions or partitioned state. |
| Using generic wrappers on hot numeric paths without measuring | Boxing/unboxing may increase overhead | Consider primitive specializations and benchmark. |
| Returning null from mappers without a contract | Downstream NPEs that are hard to trace | Use `Optional`/validation or reject early. |
| Wrapping all exceptions into one generic error | Loses root cause and retry classification | Preserve cause, error code, and retryability. |
| Using `peek` to write business data | Side effect depends on traversal/optimization | Use an explicit terminal sink. |
| Assuming Function provides backpressure | Queues/in-flight data can still grow unbounded | Use a reactive protocol/runtime with demand and bounded buffers. |

## 18. Self-Check Exercises

**Question 1.** When should you use `Function<T,R>` and when should you use `Predicate<T>`?

**Answer:** Use `Function` when transforming an input into an output; use `Predicate` when making a true/false decision for filtering or checking a condition.

**Question 2.** What execution order does `trim.andThen(uppercase)` follow?

**Answer:** Runs `trim` first, then passes the result into `uppercase`.

**Question 3.** Which expression is `f.compose(g)` equivalent to?

**Answer:** `f(g(x))`; function `g` runs first, followed by `f`.

**Question 4.** Why might `Predicate.and` not invoke the right-hand predicate?

**Answer:** It short-circuits. If the left predicate is false, the result is already false, so the right side does not need to be evaluated.

**Question 5.** Which interface fits a `String → String` transformation, and which fits merging two `long` values into one `long`?

**Answer:** `UnaryOperator<String>` for a same-type transformation; `LongBinaryOperator` for combining two `long` values into one `long`.

**Question 6.** Why might `Function<Integer, Integer>` be less suitable than `IntUnaryOperator` on a hot path?

**Answer:** The generic type uses the `Integer` wrapper, which can incur boxing/unboxing. `IntUnaryOperator` takes and returns primitive `int`.

**Question 7.** Why should you avoid writing to a database inside `map` of a parallel stream?

**Answer:** `map` is a transformation; parallelism/retries/ordering can cause side effects to run concurrently or repeatedly. Sinks need transactions/idempotency and clear commit semantics.

**Question 8.** When should you use `thenCompose` instead of `thenApply`?

**Answer:** When the function returns another `CompletionStage` and you want to chain that stage into the pipeline, avoiding nested futures.

**Question 9.** Do `Function` and `Predicate` automatically guarantee backpressure for a publisher?

**Answer:** No. They only describe single-value processing. Backpressure belongs to protocols/runtimes such as Flow Subscription demand and bounded buffering.

## Key Takeaways

- **Functional interfaces** have one abstract method; lambdas and method references supply implementations.
- **`Function<T,R>`** describes transformations; **`Predicate<T>`** describes boolean conditions.
- **`andThen`** runs the current function first; **`compose`** runs the passed-in function first.
- **`Consumer`, `Supplier`, `UnaryOperator`, `BinaryOperator`, and `BiFunction`** describe other common processing shapes.
- **Primitive functional interfaces** reduce boxing/unboxing when processing primitives on hot paths.
- **Stream** combines functions/predicates via `map`, `filter`, `flatMap`, and `reduce`; intermediate operations are lazy until a terminal operation.
- **Functional interfaces do not guarantee purity/thread-safety**; avoid shared mutable state and side effects inside transformations.
- **CompletableFuture** uses functional types to chain asynchronous steps; **Flow** additionally requires subscription, demand, cancellation, and backpressure protocols.
- **Nulls, exceptions, retries, and sink effects** require explicit contracts; composition does not solve them automatically.

When expressing dataflow in Java, start by choosing the right type for each step: **Function to transform, Predicate to decide, Consumer to consume, and Supplier to provide data**. Chain steps using composition or the Stream API, then clearly define the execution model, error/effect boundaries, and concurrency contracts so the pipeline is both readable and verifiable.
