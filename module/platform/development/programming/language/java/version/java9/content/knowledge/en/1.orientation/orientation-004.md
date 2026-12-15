# Essential Knowledge of Generics, Streams, Exceptions, and Concurrency

These four topics complement each other in modern Java: generics provide type-safe data representation; Streams enable pipeline-based data processing; exceptions communicate and handle errors in a structured way; concurrency enables executing multiple tasks simultaneously while keeping data consistent.

**Version scope:** Core concepts and examples use Java 17 or later. The virtual threads section is marked separately because it requires Java 21 or later. The content focuses on APIs and practices that remain relevant in modern Java applications.

## Learning Objectives

After this lesson, you should be able to:

- Declare and use generic classes, generic methods, bounded types, and wildcards.
- Choose correctly between `? extends T` and `? super T`, and understand the PECS principle.
- Read, build, and optimize a Stream pipeline; know when not to use parallel streams.
- Distinguish checked exceptions, unchecked exceptions, and Errors; design contextual error handling.
- Manage concurrent tasks using `ExecutorService`, `Future`, and `CompletableFuture`.
- Recognize race conditions, visibility issues, and deadlocks, and select appropriate synchronization mechanisms.

## 1. Generics: Type Safety and Reusability

### 1.1. What Problem Do Generics Solve?

Generics allow a class, interface, or method to work with multiple data types while maintaining compile-time type checking. Instead of storing everything as `Object` and casting manually, we declare type parameters such as `T`, `E`, `K`, or `V`.

Example:

~~~java
List<String> names = new ArrayList<>();
names.add("An");
String first = names.get(0);
~~~

The compiler knows the elements of the list are `String`. If an `Integer` is added to the list, an error is caught at compile time rather than waiting until runtime. Generics also clarify API contracts: `List<String>` represents a list of strings, and `Map<Long, User>` represents a mapping from `Long` IDs to `User`.

Type parameter names are conventions, not mandatory keywords:

- T: a general type.
- E: an element in a collection.
- K and V: key and value.
- R: result type.

### 1.2. Generic Classes and Generic Methods

A generic class receives its type when an object is created. For example, `Box<T>` can hold a value of type `T`:

~~~java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = Objects.requireNonNull(value);
    }

    T get() {
        return value;
    }
}

Box<String> textBox = new Box<>("Java");
Box<Integer> numberBox = new Box<>(21);
~~~

Each instance uses its own concrete type. With `Box<String>`, the `get()` method returns `String` without casting.

A generic method declares type parameters immediately before the return type:

~~~java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(0);
}

String language = first(List.of("Java", "Kotlin"));
Integer number = first(List.of(10, 20, 30));
~~~

The compiler usually infers `T` from the arguments, so you do not need to pass the type explicitly in ordinary calls.

### 1.3. Bounded Type Parameters

When an algorithm requires specific capabilities from a type, constrain the type parameter with `extends`:

~~~java
static <T extends Number> double sum(List<T> values) {
    return values.stream()
            .mapToDouble(Number::doubleValue)
            .sum();
}
~~~

`T` in the example must be `Number` or a subclass of `Number`, so `doubleValue()` can be called. If multiple bounds are needed, use `&`: for example `T extends Number & Comparable<T>`. In a multiple-bound declaration, if a class is present, the class must appear before interfaces.

### 1.4. Wildcards and the PECS Principle

Generics in Java are invariant. `List<Integer>` is not a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`. If such an assignment were allowed, code could add a `Double` into a list intended only for `Integer`.

Wildcards help APIs accept a family of related types:

- `List<? extends Number>`: a list providing values of `Number` or a subtype. You can read elements as `Number`, but cannot add an arbitrary `Number` value because the underlying concrete type is unknown.
- `List<? super Integer>`: a list receiving `Integer` or a supertype of `Integer`. You can add `Integer`; when reading, the only common safe type is `Object`.
- `List<?>`: a list of an unknown type. Can be read as `Object`; cannot add ordinary elements.

PECS is a quick mnemonic: Producer Extends, Consumer Super. Use `extends` when a parameter primarily supplies data to the function; use `super` when a parameter primarily receives data from the function.

~~~java
static double sumNumbers(List<? extends Number> values) {
    return values.stream().mapToDouble(Number::doubleValue).sum();
}

static void addDefaultScores(List<? super Integer> destination) {
    destination.add(80);
    destination.add(90);
}
~~~

`sumNumbers` can accept `List<Integer>`, `List<Double>`, or `List<BigDecimal>`. `addDefaultScores` can accept `List<Integer>`, `List<Number>`, or `List<Object>`.

### 1.5. Type Erasure and Limitations to Know

Java uses type erasure: most type parameter information is erased at compile time and replaced with the bound type or `Object`. This keeps generics compatible with the pre-generics Java ecosystem, but leads to several limitations:

- You cannot instantiate directly with `new T()` because the JVM does not know the concrete `T` at runtime.
- You cannot use primitive types as type arguments; use `Integer`, `Long`, `Double`, and their corresponding wrappers.
- You cannot check `instanceof List<String>`; you can check `instanceof List<?>` and then inspect individual elements if business logic requires it.
- You cannot directly create a generic array such as `new T[10]`.
- You cannot overload two methods that differ only in erased type parameters if their post-erasure signatures collide.

Avoid raw types like `List` without type arguments and avoid unchecked casts. If you need to instantiate objects or check types at runtime, pass `Class<T>`, a factory, or a clearly typed abstraction into the API.

## 2. Stream API: Pipeline-Based Data Processing

### 2.1. Structure of a Stream Pipeline

A Stream describes a sequence of operations over a data source. A pipeline typically has three parts:

1. **Source:** A Collection, array, generator, or another Stream.
2. **Intermediate operations:** Operations such as `filter`, `map`, `flatMap`, `distinct`, `sorted`, and `limit`. They are usually lazy, meaning they do not execute until a terminal operation is invoked.
3. **Terminal operation:** Operations such as `toList`, `collect`, `count`, `reduce`, `forEach`, `findFirst`, or `anyMatch`.

Example:

~~~java
List<String> result = products.stream()
        .filter(product -> product.price() >= 100)
        .map(Product::name)
        .sorted()
        .toList();
~~~

The pipeline only executes when `toList()` is called. A Stream is not a Collection and does not store data. Once a Stream has been consumed by a terminal operation, it cannot be reused; if you need to process it again, create a new Stream from the source.

### 2.2. Commonly Used Operations

| Operation | Purpose |
| --- | --- |
| filter | Keeps elements matching a predicate |
| map | Transforms each element into another value |
| flatMap | Transforms and flattens nested Streams |
| distinct | Removes duplicate elements using `equals`/`hashCode` |
| sorted | Sorts according to natural order or a `Comparator` |
| limit / skip | Limits or skips a given number of elements |
| reduce | Combines elements into a single result |
| collect | Accumulates data into a collection or other structure |
| anyMatch / allMatch / noneMatch | Checks conditions and can short-circuit early |
| findFirst / findAny | Retrieves a matching element |

`map` fits when one input element produces one output element. `flatMap` fits when one element produces multiple elements, such as flattening a `List<List<String>>` into a single `Stream<String>`.

For integers or floating-point numbers, `IntStream`, `LongStream`, and `DoubleStream` can avoid unnecessary boxing. Operations like `sum`, `average`, `min`, and `max` are built into primitive streams.

### 2.3. Grouping and Producing Results

`Collectors` provides common ways to gather data:

~~~java
Map<String, Long> countByCategory = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                Collectors.counting()
        ));

Map<Boolean, List<Product>> byAvailability = products.stream()
        .collect(Collectors.partitioningBy(Product::available));
~~~

`groupingBy` groups elements by key; `partitioningBy` splits into two groups based on a boolean condition. You can combine downstream collectors such as `counting`, `mapping`, `summingInt`, or `toSet` to build the needed result structure.

`Stream.toList()` (Java 16+) returns an unmodifiable list. If you need a mutable `ArrayList`, use:

~~~java
List<Product> mutable = products.stream()
        .filter(Product::available)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

### 2.4. Rules for Predictable Streams

- Prefer short, clearly meaningful lambdas and method references.
- Predicates and mappers should be stateless and must not mutate shared state.
- Avoid using `peek` to perform business logic or write data; `peek` is only useful for controlled observation/debugging.
- Do not modify the source collection while the pipeline is traversing it.
- Do not use side effects to pass results between steps; use `map`, `reduce`, or collectors.
- Use `forEach` only when the goal is truly to execute a final action; if you need to build a list, use `toList` or `collect`.
- If preserving the original encounter order matters, choose appropriate operations and pay attention to the difference between `forEach` and `forEachOrdered`.

### 2.5. When to Use Parallel Streams?

`parallelStream()` can process independent chunks of data across multiple threads, but does not automatically make a program faster. The overhead of splitting data, coordination, synchronization, and merging results can outweigh the benefits.

Consider parallel streams only when the dataset is large enough, the work is primarily CPU-bound, each element is processed independently, operations do not depend on order, and performance has been benchmarked with realistic data. Avoid using them for blocking I/O tasks, small collections, logic with side effects, or operations requiring strict ordering. If you need control over thread count, task lifecycle, or cancellation, use `ExecutorService` or appropriate concurrency APIs instead of relying on parallel streams.

## 3. Exceptions: Describing and Handling Errors

### 3.1. Distinguishing Exception Categories

The main error hierarchy in Java starts from `Throwable`:

- **Error:** Serious issues in the JVM or runtime environment. Normal applications should not catch `Error` and continue operating as if nothing happened.
- **Exception:** The group of exceptions an application may need to handle.
- **Checked exception:** Exceptions not inheriting from `RuntimeException`. The compiler requires methods to catch them or declare `throws`. `IOException` is a common example.
- **Unchecked exception:** `RuntimeException` and its subclasses. Not required to be declared; commonly used for invalid arguments, inappropriate state, or programming errors.

Choose exception types based on the API contract and the caller's ability to handle them. Do not use exceptions as ordinary control flow for expected and common cases.

### 3.2. `try`, `catch`, `finally`, and Error Propagation

`try` contains code that may throw an exception; `catch` handles the appropriate exception type; `finally` is used for cleanup that must run after `try`/`catch`. If you cannot handle an error, propagate it up to a layer with enough context to decide.

~~~java
try {
    int quantity = Integer.parseInt(input);
    validateQuantity(quantity);
} catch (NumberFormatException exception) {
    throw new IllegalArgumentException("Quantity must be an integer", exception);
} catch (IllegalArgumentException exception) {
    logger.warn("Invalid quantity: {}", input, exception);
    throw exception;
}
~~~

Catch specific exceptions before general ones. When wrapping an exception inside another, preserve the `cause` so the stack trace and original reason are not lost. Only catch when you can recover, add useful context, or translate to the current layer's error contract. Avoid empty `catch` blocks or merely logging and continuing in an invalid state.

You can catch multiple exception types without a direct inheritance relationship using multi-catch:

~~~java
try {
    loadConfiguration();
} catch (IOException | SecurityException exception) {
    reportConfigurationFailure(exception);
}
~~~

### 3.3. Try-with-resources

Use try-with-resources for resources implementing `AutoCloseable`, such as I/O streams, readers, writers, connections, or statements:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.lines().toList();
}
~~~

Resources are closed automatically when exiting the block, even if an exception occurs; resources declared later are closed first. If both the block body and the `close` operation throw errors, the error thrown during `close` is preserved as a suppressed exception. This manages resources more cleanly than closing manually in `finally`.

### 3.4. Custom Exceptions and Helpful Messages

Create custom exceptions when the domain needs an error type with clear meaning to callers. Example:

~~~java
public final class InsufficientBalanceException extends RuntimeException {
    public InsufficientBalanceException(String message) {
        super(message);
    }

    public InsufficientBalanceException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Messages should indicate which operation or data was invalid, without putting passwords, tokens, or sensitive secrets into logs. Keep the `cause` when translating errors. Use checked exceptions when the contract genuinely requires callers to handle or declare them; use unchecked exceptions when handling belongs at a higher layer or indicates violated input/state preconditions.

Do not return `null` or a fake default value to hide an error if that prevents callers from distinguishing success from failure. If a result can validly be absent, consider `Optional` or an explicit result type.

## 4. Multithreading and Concurrency

### 4.1. Concurrency, Parallelism, and Race Conditions

Concurrency is the ability for multiple tasks to make progress over an overlapping period of time; parallelism is multiple tasks actually executing simultaneously on different processor cores. A program can be concurrent without running in parallel.

A race condition occurs when the outcome depends on the interleaving order between threads. For example, two threads executing `count++` can both read the same value and overwrite each other's result. An operation that looks simple may still consist of multiple read-modify-write steps.

### 4.2. Choosing Data Protection Mechanisms

- **Immutability:** Prefer immutable objects; once created, state cannot change, making them safe to share across threads.
- **Thread confinement:** Keep data within a single thread when possible; avoid unnecessary shared state.
- **synchronized:** Protects critical sections, guarantees only one thread enters the locked region at a time, and establishes visibility relationships between operations using the same monitor.
- **volatile:** Ensures threads see updated values and related ordering rules; `volatile` does not make compound operations like `count++` atomic.
- **AtomicInteger / AtomicLong / LongAdder:** Use for counters and appropriate atomic updates. `LongAdder` is useful when many threads update a high-contention counter and the value only needs to be summed later.
- **ConcurrentHashMap:** Use when multiple threads need to access/update a map. For multi-step business operations, you still must design atomic operations or appropriate locking.

If an invariant spans multiple fields that must always change together, protect the entire operation with the same lock or design an atomic API. Do not rely on `volatile` for a read-modify-write sequence.

### 4.3. Managing Tasks with ExecutorService

Instead of manually creating and managing a `Thread` per task, generally submit tasks to an `ExecutorService`. The executor manages execution and reuses worker threads. `submit` accepts a `Runnable` or `Callable`; `Future` lets you retrieve the result, wait for completion, or request cancellation.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    Future<Integer> result = executor.submit(() -> calculateTotal());
    Integer total = result.get();
} finally {
    executor.shutdown();
}
~~~

`get()` can block the calling thread until the task completes and may throw `ExecutionException` or `InterruptedException`. In real applications, specify timeouts where appropriate, handle task errors, bound queues/resources, and shut down the executor cleanly according to its lifecycle. `shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish; `awaitTermination()` can wait within a deadline. Use `shutdownNow()` only when early termination must be requested and tasks are designed to support cancellation.

When catching `InterruptedException`, do not swallow the interrupt signal. If the current layer cannot propagate the exception, restore the interrupted status via `Thread.currentThread().interrupt()` and then exit or transition state appropriately.

### 4.4. CompletableFuture for Asynchronous Pipelines

`CompletableFuture` fits well when composing asynchronous steps:

~~~java
CompletableFuture<String> nameFuture =
        CompletableFuture.supplyAsync(() -> loadUser(userId), executor)
                .thenApply(User::name)
                .exceptionally(exception -> "Unknown user");
~~~

`thenApply` transforms a result; `thenCompose` chains another asynchronous step; `thenCombine` merges two independent results; `exceptionally` provides a fallback result on error; `handle` processes both result and error. When resource control is needed, pass an explicit executor instead of defaulting all tasks to the common pool. Note that exceptions in a pipeline may be wrapped inside `CompletionException` when reading the result.

### 4.5. Virtual Threads in Java 21+

Java 21 provides virtual threads as a lightweight option for applications with many I/O-waiting tasks. You can create an executor using the one-virtual-thread-per-task model:

~~~java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> "done");
    System.out.println(result.get());
}
~~~

Virtual threads help serve many concurrent blocking tasks at lower overhead than platform threads in many scenarios. They do not make CPU-bound computations run faster and do not remove limits of databases, HTTP services, file descriptors, or connection pools. You still need to limit load on downstream dependencies and handle timeouts, cancellation, and backpressure properly.

### 4.6. Common Concurrency Design Mistakes

- Sharing mutable state across multiple threads without protection.
- Holding locks too long or calling external code while holding a lock.
- Acquiring locks in different orders across threads, creating deadlock risk.
- Calling `Future.get()` inside the same executor with too few workers, starving dependent tasks of workers to run.
- Using unbounded thread pools or creating too many tasks without resource limits.
- Ignoring `InterruptedException` or assuming cancellation always stops a task immediately.
- Assuming `synchronized`, `volatile`, atomics, and concurrent collections are interchangeable; each tool solves a different kind of problem.

## 5. Complete Runnable Example

The following example illustrates a generic class, a generic method, PECS wildcards, Stream, unchecked exceptions, and concurrent tasks. The code uses Java 17 and requires no external libraries.

Save the content as `CoreJavaConceptsDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CoreJavaConceptsDemo {
    record Product(String name, int price) {}

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = Objects.requireNonNull(value);
        }

        T get() {
            return value;
        }
    }

    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("values must not be empty");
        }
        return values.get(0);
    }

    static double sum(List<? extends Number> values) {
        return values.stream().mapToDouble(Number::doubleValue).sum();
    }

    static void addDefaults(List<? super Integer> target) {
        target.add(80);
        target.add(90);
    }

    static int requirePositive(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        return value;
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        Box<String> box = new Box<>("Java");
        System.out.println("generic=" + box.get());
        System.out.println("generic-first=" + first(List.of("Java", "Kotlin")));

        List<Integer> numbers = List.of(1, 2, 3);
        System.out.println("generic-sum=" + sum(numbers));
        List<Number> destination = new ArrayList<>();
        addDefaults(destination);
        System.out.println("generic-sink=" + destination);

        List<Product> products = List.of(
                new Product("Keyboard", 120),
                new Product("Mouse", 40),
                new Product("Monitor", 250)
        );
        List<String> names = products.stream()
                .filter(product -> product.price() >= 100)
                .map(Product::name)
                .toList();
        System.out.println("stream=" + String.join(", ", names));

        try {
            requirePositive(-1);
        } catch (IllegalArgumentException exception) {
            System.out.println("exception=" + exception.getMessage());
        }

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> first = executor.submit(() -> 20);
            Future<Integer> second = executor.submit(() -> 22);
            System.out.println("concurrency=" + (first.get() + second.get()));
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac CoreJavaConceptsDemo.java
java CoreJavaConceptsDemo
~~~

Stdout output:

~~~text
generic=Java
generic-first=Java
generic-sum=6.0
generic-sink=[80, 90]
stream=Keyboard, Monitor
exception=value must be positive
concurrency=42
~~~

The output above is deterministic because the program simply sums the results of two completed `Callable` tasks; the execution order of the workers does not affect the final total.

## 6. Choosing Tools in Practice

| Need | Tool to Consider |
| --- | --- |
| Collection with explicit element types | Generics such as `List<T>`, `Map<K, V>` |
| Function reading data from multiple subtypes | `extends` wildcard |
| Function writing data into a structure | `super` wildcard |
| Filtering, transforming, grouping data | Streams and `Collectors` |
| Recoverable error handling or propagation | Exceptions suited to the API contract |
| Background task needing a result or completion status | `ExecutorService` and `Future` |
| Chained asynchronous tasks with dependencies | `CompletableFuture` |
| Sharing counters or maps across multiple threads | Atomics/`LongAdder` or `ConcurrentHashMap` |
| Many blocking I/O tasks on Java 21+ | Virtual threads, with dependency load limits |

When designing, prefer concrete data types and APIs with clear contracts. Use Streams to express data transformations; use ordinary loops if logic has many branches, stateful steps, or needs explicit step-by-step control flow. Use exceptions for failure situations; do not mask errors with fake values. For concurrency, minimize shared state before adding locks; then pick the right mechanism based on atomicity, visibility, and task lifecycle requirements.

## 7. Self-Assessment Checklist

- [ ] Explain why `List<Integer>` cannot be assigned to `List<Number>`.
- [ ] Write generic classes, generic methods, and bounded type parameters.
- [ ] Choose `extends` or `super` accurately according to PECS.
- [ ] Explain type erasure and the main limitations of generics.
- [ ] Distinguish intermediate operations from terminal operations in Streams.
- [ ] Know when to use `map`, `flatMap`, `reduce`, and `Collectors`.
- [ ] Explain why parallel streams are not always faster.
- [ ] Distinguish checked exceptions, unchecked exceptions, and Errors.
- [ ] Use try-with-resources and preserve the cause when translating errors.
- [ ] Explain race conditions, visibility, and atomicity.
- [ ] Distinguish the effects of `synchronized`, `volatile`, and atomic classes.
- [ ] Manage `ExecutorService` lifecycles and handle interruption.
- [ ] Choose `CompletableFuture` or virtual threads based on task characteristics.
