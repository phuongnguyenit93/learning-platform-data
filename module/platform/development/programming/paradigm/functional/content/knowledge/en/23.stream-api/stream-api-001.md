# How Is a Stream a Data Processing Pipeline, and How Does It Differ from a Collection?

In Java, `Collection` and `Stream` can appear side by side on the same line of code, but they answer **two different questions**. A `Collection` primarily represents **a group of elements that can be stored, accessed, and traversed repeatedly**. A `Stream` represents **a flow of computations over elements**: taking data from a source, applying transformations/filters, and then producing a result or effect at the terminal operation.

This is foundational knowledge for the **Stream API** chapter in the **`FUNCTIONAL_PROGRAMMING`** module. It helps shift thinking from “iterating over a collection and mutating an accumulator variable” to “describing data transformations with small functions”, thereby connecting to **pure functions**, **immutable data**, **higher-order functions**, **composition**, and reasoning about **side effects**.

After this lesson, you can:

- Clearly explain how `Stream` differs from `Collection` in **role, storage, usage, and lifecycle**.
- Identify the three parts of a pipeline: **data source → intermediate operations → terminal operation**.
- Explain **lazy evaluation**, the single-use consumption mechanism, and early stopping (*short-circuit*) cases.
- Use `filter`, `map`, `flatMap`, `sorted`, `toList`, `reduce`, and `findFirst` appropriately.
- Write testable Java 17 code using pure transformations and recognize limitations regarding side effects, memory, and parallelization.

## 1. Looking from a Business Requirement

Suppose an application needs to retrieve **the codes of orders that are paid and have an amount of 100,000 VND or more**, then normalize the codes to uppercase.

With a standard loop:

```java
import java.util.ArrayList;
import java.util.List;

record Order(String code, boolean paid, long amountVnd) {}

List<Order> orders = List.of(
        new Order("a01", true, 150_000),
        new Order("b02", false, 220_000),
        new Order("c03", true, 80_000),
        new Order("d04", true, 310_000)
);

List<String> selected = new ArrayList<>();

for (Order order : orders) {
    if (order.paid() && order.amountVnd() >= 100_000) {
        selected.add(order.code().toUpperCase());
    }
}

System.out.println(selected); // [A01, D04]
```

The loop explicitly states each step: “iterate, check, add to list”. This is a valid style and sometimes the best choice, especially when processing involves complex state or control branches.

For the same requirement, the `Stream API` lets you describe **processing intent** through transformations:

```java
List<String> selected = orders.stream()
        .filter(order -> order.paid())
        .filter(order -> order.amountVnd() >= 100_000)
        .map(order -> order.code().toUpperCase())
        .toList();

System.out.println(selected); // [A01, D04]
```

You can read the pipeline like a sentence:

> From the orders, **keep** paid orders, **keep** orders meeting the threshold, **transform** them into uppercase codes, and then **collect the result** into a list.

The core difference is not that “a Stream is always faster than a loop”. What matters is that we express **what to compute** through composed functions, rather than manually manipulating a mutable result list on every iteration.

## 2. A Collection Is Data; a Stream Is a Computation Over Data

`Collection<E>` is an interface in the Java Collections Framework, encompassing collection types such as `List`, `Set`, and `Queue`. `Map` belongs to the Collections Framework but is **not** a subtype of `Collection`; a stream can be created from `map.entrySet()`, `map.keySet()`, or `map.values()`.

`Stream<T>` is an interface in `java.util.stream` used to represent a **sequence of operations** over elements of type `T`. It is not an independent element container like `ArrayList`.

| Aspect | `Collection<E>` | `Stream<T>` |
| --- | --- | --- |
| Primary role | Represents/organizes a **data collection** | Represents a **computation pipeline** over a data source |
| Stores its own elements? | The collection structure manages its elements | Not a storage container; pulls elements from the source during execution |
| Re-traversal | Usually can be traversed multiple times while the collection exists | **Should only be consumed once**; create a new stream to run again |
| Filtering/transformation | Can be traversed with loops or by calling `stream()` | Provides intermediate operations `filter`, `map`, `flatMap`, ... |
| When does processing happen? | Calls like `add`/`remove` take effect per the collection contract | Most intermediate operations are **lazy**; a terminal operation triggers consumption |
| Result | Can be long-lived, allowing storage/reuse | Can return a value, `Optional`, collection, statistics, or produce an effect |
| Parallelism | Must be organized manually or via other tools | Provides `parallel()`/`parallelStream()`, though not automatically faster or safer |
| Side effects | Depends on operations or stored elements | Depends on lambdas/callbacks and the terminal operation; **not automatically pure** |

**A stream can pull data from a collection**, but the two objects are not synonymous. For example:

```java
List<Integer> numbers = List.of(1, 2, 3);

var stream = numbers.stream();   // Creates an object describing the processing flow.
var doubled = stream.map(n -> n * 2).toList();

System.out.println(numbers); // [1, 2, 3]
System.out.println(doubled); // [2, 4, 6]
```

`numbers` is the source data and remains accessible after the stream finishes; `stream` is the flow that has been consumed. The resulting list `doubled` is a **new collection** created by the `toList()` terminal operation.

`Stream` in this lesson is not `java.io.InputStream` for reading bytes, nor is it automatically a “reactive stream” with asynchronous mechanics or *backpressure*. The standard Java Stream API is a synchronous processing model driven by the terminal operation; it can execute in parallel, but is not itself an asynchronous I/O API.

## 3. What Components Make Up a Pipeline?

A Stream pipeline typically has:

1. **Source:** a collection, array, generator function, or other data source.
2. **Intermediate operations:** such as `filter`, `map`, `flatMap`, `sorted`, `distinct`, `limit`. These steps return a new stream at the API level to continue chaining the pipeline.
3. **Terminal operation:** such as `toList`, `collect`, `reduce`, `count`, `findFirst`, `anyMatch`, or `forEach`. This operation requests execution of the pipeline to produce the final result.

Diagram:

```mermaid
flowchart LR
    A["Source: List<Order>"] --> B["filter: paid"]
    B --> C["filter: meets threshold"]
    C --> D["map: extract code"]
    D --> E["toList: terminal"]
    E --> F["Result: List<String>"]
```

In the example:

```java
orders.stream()                             // Source
      .filter(Order::paid)                   // Intermediate
      .filter(o -> o.amountVnd() >= 100_000) // Intermediate
      .map(Order::code)                      // Intermediate
      .toList();                             // Terminal
```

The `stream()` method creates a sequential stream from the list; `filter` and `map` describe the steps; `toList()` consumes the stream and builds a list.

Notice **the output type of each step**:

```text
List<Order>
    ↓ .stream()
Stream<Order>
    ↓ .filter(...)
Stream<Order>
    ↓ .map(Order::code)
Stream<String>
    ↓ .toList()
List<String>
```

`map` changes the **element type** from `Order` to `String` without manually creating and managing a target list. That is one advantage of higher-order functions: `map` knows how to traverse the data, while the passed-in function decides **what each element transforms into**.

## 4. Lazy Evaluation: Describe First, Execute When Needed

Most Stream intermediate operations **do not immediately perform work on each element**. They build a pipeline. Only when a terminal operation is invoked is the pipeline consumed.

Here is an illustrative example using print statements to observe execution timing; the print statements are placed intentionally for observation and are **not** a design pattern for every pipeline:

```java
import java.util.List;
import java.util.stream.Stream;

public class LazyStreamDemo {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
                .map(n -> {
                    System.out.println("Transform " + n);
                    return n * 10;
                });

        System.out.println("Pipeline created");
        List<Integer> result = pipeline.toList();

        System.out.println(result);
    }
}
```

With this sequential pipeline, the illustrative output is:

```text
Pipeline created
Transform 1
Transform 2
Transform 3
[10, 20, 30]
```

The line “Pipeline created” appears before the `map` operations, because only `toList` requests elements to build the list.

**Lazy does not mean every operation executes exactly once on every element in every pipeline.** Some terminal operations can **stop early**; some optimizations can **skip running intermediate callbacks** if they are not needed to compute the result. Therefore, you should not put critical side effects inside `map`, `filter`, or `peek` and assume they are guaranteed to run.

For example, `count()` can sometimes deduce the element count from the source and pipeline structure without invoking value-transforming callbacks. If the application needs to send an email or write to a DB, organize effects at clear boundaries instead of “hiding” them inside a `map` just to pass values through.

### 4.1. Pipeline-Style Execution, Not Mandatory Intermediate Lists

A common mental model is:

```text
filter all elements
    ↓
create temporary list
    ↓
map all elements
    ↓
create temporary list
    ↓
collect
```

However, **Stream does not force creating temporary lists after each step**. For many sequential pipelines made of *stateless* operations, steps can be fused so a single element passes through multiple transformations before moving to the next element. Stateful operations like `sorted` or `distinct` may need to store intermediate information.

This explains why pipelines can reduce boilerplate for managing temporary structures and sometimes reduce memory allocations. Even so, actual performance depends on operation types, the data source, boxing, JIT, and processing logic; you cannot conclude “Stream is always faster”.

## 5. A Stream Is Consumed Once

A stream cannot be used like a collection to run multiple terminal operations in succession:

```java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> numbers = List.of(1, 2, 3).stream();

long size = numbers.count(); // 3

// Wrong: the stream has already been consumed.
// List<Integer> again = numbers.toList();
```

A second consumption typically throws `IllegalStateException`. The safe rule is **one stream for one consuming pipeline**; do not reuse a stream after a terminal operation or try to branch the same stream into multiple processing chains.

If you want to run two independent computations on **the same collection**, create two streams:

```java
List<Integer> source = List.of(1, 2, 3);

long count = source.stream().count();
int sum = source.stream().mapToInt(Integer::intValue).sum();

System.out.println(count); // 3
System.out.println(sum);   // 6
```

The collection `source` remains reusable. If the stream source is generated dynamically, you can use a `Supplier<Stream<T>>` to create a **new stream each time**:

```java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> newStream =
        () -> List.of(1, 2, 3).stream();

System.out.println(newStream.get().count());  // 3
System.out.println(newStream.get().toList()); // [1, 2, 3]
```

This solution only produces a genuinely re-runnable stream if **the underlying source** also supports recreating or re-reading. A single-use I/O source does not become “rewindable” merely by wrapping it in a `Supplier`.

## 6. Core Transformations: filter, map, flatMap

### 6.1. `filter` Keeps Elements Matching a Condition

`filter(Predicate<T>)` retains elements for which the predicate returns `true`:

```java
List<Integer> evenNumbers = List.of(1, 2, 3, 4, 5, 6)
        .stream()
        .filter(n -> n % 2 == 0)
        .toList();

System.out.println(evenNumbers); // [2, 4, 6]
```

`Predicate<T>` is a **functional interface**: `boolean test(T value)`. The higher-order function `filter` handles traversal, while the predicate decides the meaning of the condition.

### 6.2. `map` Transforms Each Element Into Another Value

`map(Function<? super T, ? extends R>)` transforms each element of type `T` into an element of type `R`:

```java
List<String> names = List.of("  Lan ", " MINH  ", " An ");

List<String> normalized = names.stream()
        .map(String::strip)
        .map(s -> s.toLowerCase(java.util.Locale.ROOT))
        .toList();

System.out.println(normalized); // [lan, minh, an]
```

There is no requirement that `T` and `R` be the same:

```java
List<Integer> lengths = names.stream()
        .map(String::strip)
        .map(String::length)
        .toList();

System.out.println(lengths); // [3, 4, 2]
```

`String::strip` returns `String`, while `String::length` returns `int`, which is boxed into `Integer` when working with `Stream<Integer>`.

### 6.3. `flatMap` Turns One Element Into Many and Flattens

Suppose each team has multiple skill tags:

```java
record Team(String name, List<String> skills) {}

List<Team> teams = List.of(
        new Team("A", List.of("Java", "SQL")),
        new Team("B", List.of("Go", "Java"))
);
```

If using `map(Team::skills)`:

```java
List<List<String>> nested = teams.stream()
        .map(Team::skills)
        .toList();

// [[Java, SQL], [Go, Java]]
```

If the goal is **a flat list** of skills:

```java
List<String> skills = teams.stream()
        .flatMap(team -> team.skills().stream())
        .distinct()
        .toList();

System.out.println(skills); // [Java, SQL, Go]
```

`flatMap` differs from `map` in that the mapping function returns **a stream** for each input element; the substreams are concatenated into a single resulting stream. This expresses a “one-to-many” operation without manually managing nested loops.

`distinct` removes duplicates based on `equals`. If using domain objects, an appropriate `equals`/`hashCode` contract is needed; `record` provides value semantics when its components are chosen properly.

## 7. What Kinds of Results Do Terminal Operations Produce?

Not every pipeline ends with a list.

| Terminal operation | Primary output | Notes |
| --- | --- | --- |
| `toList()` | `List<T>` | Creates an unmodifiable result list in Java 16+ |
| `collect(...)` | Determined by `Collector` | Grouping, creating maps, collecting into desired structures |
| `count()` | `long` | Counts elements |
| `reduce(...)` | `T` or `Optional<T>` depending on overload | Combines multiple elements via an operator |
| `findFirst()` | `Optional<T>` | Gets the first element in encounter order if present |
| `findAny()` | `Optional<T>` | Gets an arbitrary element, useful when order is not required |
| `anyMatch(...)` | `boolean` | Does at least one element match the condition? |
| `allMatch(...)` | `boolean` | Do all elements match the condition? |
| `noneMatch(...)` | `boolean` | Does no element match the condition? |
| `forEach(...)` | `void` | Performs an action; requires considering side effects and order |

`Stream.toList()` returns an **unmodifiable** list; `Collectors.toList()` makes no specific guarantees about mutability, concrete implementation type, or serializability. If you genuinely need a mutable `ArrayList`, express that requirement explicitly with a collector:

```java
import java.util.ArrayList;
import java.util.stream.Collectors;

ArrayList<Integer> mutableCopy = List.of(1, 2, 3)
        .stream()
        .collect(Collectors.toCollection(ArrayList::new));

mutableCopy.add(4);
System.out.println(mutableCopy); // [1, 2, 3, 4]
```

Do not pick `Collectors.toList()` merely because you expect it to return an `ArrayList` on a specific JDK version. Rely on the API contract.

### 7.1. `Optional` Represents the Absence of an Element

`findFirst` cannot assume the source contains data:

```java
import java.util.Optional;

Optional<Integer> firstGreaterThanTen = List.of(2, 5, 8)
        .stream()
        .filter(n -> n > 10)
        .findFirst();

System.out.println(firstGreaterThanTen.isPresent()); // false
System.out.println(firstGreaterThanTen.orElse(-1));   // -1
```

`Optional<T>` makes explicit that an element may be **absent**, rather than forcing readers to guess the meaning of `null`. However, `orElse(-1)` is just a default value suited for the example; in real business logic, you must clearly define whether “not found” is a normal case, an error, or another rule.

## 8. Short-Circuiting: Not Always Traversing the Entire Source

Some operations can stop once enough data has been found:

```java
boolean exists = List.of(2, 5, 8, 11, 14)
        .stream()
        .anyMatch(n -> n > 10);

System.out.println(exists); // true
```

`anyMatch` can finish when it encounters `11`; there is no need to continue checking `14` to know at least one element matches.

Similarly:

```java
List<Integer> firstTwoEven = List.of(1, 2, 3, 4, 5, 6)
        .stream()
        .filter(n -> n % 2 == 0)
        .limit(2)
        .toList();

System.out.println(firstTwoEven); // [2, 4]
```

Only two even numbers need to be obtained in a sequential pipeline like this. Even so, **do not rely on callback invocation counts or callback logs** as a contract, especially when a pipeline is optimized or run in parallel.

Operations like `sorted` need to examine many elements to determine ordering, so they can negate the early-stopping benefit of `limit` in some pipelines. For example, finding “the two smallest elements” via `sorted().limit(2)` differs from “taking the first two elements” via `limit(2)`.

## 9. Complete Processing Flow with Java 17: Order Report

Let us write a standalone program from a `List<Order>` source to a result list and aggregate metrics. Data is modeled as a `record` to make value semantics explicit; steps use named predicates and method references.

Illustrative policy:

- Include only orders with status `PAID`.
- Report only orders with an amount of **100,000 VND** or more.
- Convert to an `OrderSummary` report object.
- Sort by amount **descending**, then by order ID ascending on ties.
- Compute the total amount of matching orders.

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.Predicate;

public class OrderStreamReport {

    enum Status { PAID, PENDING, CANCELLED }

    record Order(String id, Status status, long amountVnd) {}

    record OrderSummary(String id, long amountVnd) {}

    static final Predicate<Order> IS_PAID =
            order -> order.status() == Status.PAID;

    static final Predicate<Order> REACHES_MINIMUM =
            order -> order.amountVnd() >= 100_000;

    static OrderSummary toSummary(Order order) {
        return new OrderSummary(order.id(), order.amountVnd());
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O-01", Status.PAID, 150_000),
                new Order("O-02", Status.PENDING, 400_000),
                new Order("O-03", Status.PAID, 80_000),
                new Order("O-04", Status.PAID, 300_000),
                new Order("O-05", Status.PAID, 150_000)
        );

        Comparator<OrderSummary> byAmountDescendingThenId =
                Comparator.comparingLong(OrderSummary::amountVnd)
                        .reversed()
                        .thenComparing(OrderSummary::id);

        List<OrderSummary> report = orders.stream()
                .filter(IS_PAID)
                .filter(REACHES_MINIMUM)
                .map(OrderStreamReport::toSummary)
                .sorted(byAmountDescendingThenId)
                .toList();

        long totalVnd = orders.stream()
                .filter(IS_PAID)
                .filter(REACHES_MINIMUM)
                .mapToLong(Order::amountVnd)
                .sum();

        System.out.println(report);
        System.out.println("Total VND = " + totalVnd);
    }
}
```

Expected output:

```text
[OrderSummary[id=O-04, amountVnd=300000], OrderSummary[id=O-01, amountVnd=150000], OrderSummary[id=O-05, amountVnd=150000]]
Total VND = 600000
```

### Why Is This a Functional-Style Design?

- `IS_PAID` and `REACHES_MINIMUM` name the **business conditions** without manually managing loops.
- `toSummary` takes an `Order` and returns a new `OrderSummary`; it does not mutate the original order.
- `sorted` takes an explicit comparator; tie-breaking on equal amounts is fixed by order ID.
- `toList` creates the result collection from the computation; `orders` itself is not mutated.
- Each goal (report and total amount) has **its own separate stream**, because a consumed stream cannot be reused.

Using `mapToLong` processes `long` via `LongStream` instead of boxing every value through `Stream<Long>`. For money, using `long` is an illustrative model in VND units; production software needs overflow rules, rounding, and financial invariants. Calling `sum()` on `long` can overflow if the total exceeds the representable range.

The example prioritizes a readable structure, which is not necessarily the most optimal approach if dozens of reports are needed over a very large source. When performance matters, you can consider filtering once and aggregating required metrics with a collector or custom aggregation, then measuring concretely.

## 10. Stream and Collection Do Not Completely Replace Each Other

A common misconception is thinking that once you learn the Stream API, you no longer need `List` or `Set`. In practice:

- **Collection** is suited for holding data, allowing access, lookup, repeated iteration, or managing collection state.
- **Stream** is suited for expressing a **computation** over a data source.
- **Terminal operations** often produce a new collection if the caller needs a stored result for further use.

For example, `orders` can be passed around in many places as a list; `orders.stream()` represents just one consumption pass:

```java
List<String> paidIds = orders.stream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

Here `Order` is an illustrative type with `paid()` and `id()` accessors; it does not necessarily match the `Order` in the Java 17 example in Section 9, where `paid` was represented using `Status`. When applying this in a project, choose **one consistent data model**.

If you need to look up a code repeatedly by key, a `Map` may be better than scanning an entire stream every time. If you need to add/remove elements over time, a mutable collection with a clear ownership policy may be more practical. If you only need a single aggregation, building a full intermediate list may be unnecessary.

## 11. A Stream Does Not Have to Start from a Collection

A stream's data source can be:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.Stream;

// From a collection:
Stream<String> fromList = List.of("A", "B").stream();

// From an object array:
Stream<String> fromArray = Arrays.stream(new String[] {"A", "B"});

// From direct values:
Stream<Integer> fromValues = Stream.of(1, 2, 3);

// From an integer range:
IntStream fromRange = IntStream.range(1, 5); // 1, 2, 3, 4
```

A stream can also be **generated by rule**, without needing a collection holding all elements upfront:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> powersOfTwo = Stream.iterate(
        1,
        n -> n <= 16,
        n -> n * 2
).toList();

System.out.println(powersOfTwo); // [1, 2, 4, 8, 16]
```

`Stream.iterate(seed, hasNext, next)` is the bounded form with a stopping condition (Java 9+). `Stream.generate(supplier)` and other `iterate` overloads can produce **infinite streams**. With infinite sources, you must use a limiting operation or an appropriate terminal operation to avoid non-terminating execution:

```java
List<Integer> firstFour = Stream.iterate(1, n -> n + 1)
        .limit(4)
        .toList();

System.out.println(firstFour); // [1, 2, 3, 4]
```

An infinite stream combined with `sorted()` or an operation that must inspect the whole source may never complete. Pipeline design must account for **source finiteness** and **memory requirements of each step**.

## 12. Stateless and Stateful Operations: Impact on Memory

Not all intermediate operations share the same characteristics.

| Category | Examples | Characteristics |
| --- | --- | --- |
| **Stateless** | `map`, `filter` | Processing one element does not require remembering previous elements |
| **Stateful** | `distinct`, `sorted` | May need to remember previously seen data or buffer multiple elements |
| **Limiting/skipping** | `limit`, `skip` | Behavior depends on position/count of elements passed; can affect parallel execution |

`sorted()` typically needs to buffer elements of the segment being sorted before emitting sorted results. `distinct()` needs to track encountered values to deduplicate, and on ordered streams it must preserve the constraint of keeping the first occurrence.

Therefore, saying “Streams always use O(1) memory” is false. A `filter → map → sum` pipeline on a finite source can process incrementally with minimal temporary structures, whereas `sorted().toList()` must hold both the results and sorting data. `toList` also must allocate a list containing all resulting elements.

Choose transformations based on business requirements and actual data, then measure with profiling tools if optimization is needed.

## 13. Side Effects: What to Avoid When Using Streams

One of the key principles of functional programming is **preferring pure functions** inside pipelines. A pure function returns the same output for the same input and does not mutate external state.

An error-prone example with side effects:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();

List.of(1, 2, 3).stream()
        .map(n -> {
            output.add(n * 2); // Mutates external state.
            return n;
        })
        .count();

System.out.println(output);
```

**Do not rely on `output` containing `[2, 4, 6]`**. With a sized `List` source and a pipeline containing only `map`, `count()` can compute the element count without running the mapper. This is not a reliable way to write data.

The right way to express the transformation intent is:

```java
List<Integer> output = List.of(1, 2, 3).stream()
        .map(n -> n * 2)
        .toList();

System.out.println(output); // [2, 4, 6]
```

If the real goal is an **effect** (printing, saving, sending), invoke it deliberately at the appropriate boundary and consider ordering:

```java
List<String> messages = List.of("Ready", "Running", "Done");

// Intentional I/O side effect.
messages.forEach(System.out::println);
```

`forEach` is a terminal operation representing an action. However, in a parallel stream, `forEach` does not guarantee the same order as sequential traversal. If ordering is needed on a stream with encounter order, `forEachOrdered` can be used, though you still need to weigh the cost and I/O contract.

`peek` is often used to aid observation during debugging, but is unsuitable for critical business logic: like other intermediate operations, when and how many times the callback executes should not be the basis of program correctness.

### 13.1. Do Not Mutate the Source While the Pipeline Is Consuming It

You should not modify a source `ArrayList` from inside a stream callback traversing that list:

```java
List<Integer> source = new ArrayList<>(List.of(1, 2, 3));

// Dangerous: modifying source structure during traversal.
// source.stream().forEach(n -> source.add(n));
```

Depending on the source and execution strategy, this can lead to `ConcurrentModificationException` or unguaranteed results. Instead of in-place mutation, create a new collection or perform deliberate updates after the pipeline finishes.

### 13.2. Outer Variables Captured by Lambdas

Java requires local variables captured by a lambda to be `final` or **effectively final**. Hence the following does not compile:

```java
int sum = 0;

// Invalid: cannot reassign local variable sum inside a lambda.
// List.of(1, 2, 3).forEach(n -> sum += n);
```

You could wrap it in an outer mutable object to “work around” this restriction, but that makes reasoning and parallelization harder. For summation, using `mapToInt(...).sum()` or `reduce` expresses the intent far more clearly.

## 14. Reduce and Associativity Rules

`reduce` combines multiple elements into a single result:

```java
int sum = List.of(2, 3, 4).stream()
        .reduce(0, Integer::sum);

System.out.println(sum); // 9
```

Here `0` is the **identity element** of addition, and integer addition within the non-overflow range is **associative**:

```text
(a + b) + c = a + (b + c)
0 + a = a + 0 = a
```

Associativity allows elements to be grouped in different ways while preserving the result, which is especially important in parallel execution. Subtraction is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Thus, using `(a, b) -> a - b` in a reduce intended for parallel execution is inappropriate if the result must not depend on grouping. Nor should you replace pure addition with a lambda that logs or mutates a shared counter.

**Associativity is not commutativity**. String concatenation is associative, yet `"a" + "b"` differs from `"b" + "a"`; you must not infer that element order can be freely reversed during processing.

`reduce(BinaryOperator<T>)` without an initial value returns `Optional<T>` because the stream may be empty:

```java
var maximum = List.of(4, 9, 2).stream()
        .reduce(Integer::max);

System.out.println(maximum.orElseThrow()); // 9
```

Choose `reduce` when an appropriate associative operation exists. If you want to accumulate into a mutable container, `collect` with a contract-compliant collector is usually better than using `reduce` to mutate a shared `ArrayList`.

## 15. Parallel Streams: Available as a Tool, Not the Default

`parallelStream()` or `parallel()` allows the runtime to execute the pipeline in parallel:

```java
long count = List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .filter(n -> n % 2 == 0)
        .count();

System.out.println(count); // 3
```

This **does not mean every callback runs strictly in element order**, nor does it guarantee higher performance. For small datasets, coordination overhead can outweigh benefits. With callbacks that have side effects or shared state, the risk of bugs or unpredictable behavior increases.

When considering parallelism, check:

- Are `map`, `filter`, and `reduce` functions **stateless, non-interfering** with the source, and free of shared mutable state?
- Is the reduction operator **associative** with a valid identity?
- Are there **encounter order** constraints or stateful operations like `sorted`/`distinct` causing synchronization overhead?
- Are the data volume and per-element computation cost large enough to offset work-splitting overhead?
- Does the system involve I/O, locks, thread pools, or constrained resources that make parallel streams unsuitable?

A `List` source normally has encounter order. `forEach` on a parallel stream **does not guarantee** preserving that order; `forEachOrdered` can be used if actions must be serialized in encounter order, at a performance trade-off.

In this lesson, prefer **sequential, pure, and clear pipelines**; switch to parallel only when there is a real performance requirement and correctness constraints have been verified.

## 16. I/O Sources and Resource Lifecycle

A stream backed by a collection does not need to be closed to “release list data” after calling `toList`. However, some I/O-backed streams **hold resources** that must be closed. For example, `Files.lines` returns a stream reading from a file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class FileLinesExample {
    public static List<String> readNonBlankLines(Path path)
            throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                    .map(String::strip)
                    .filter(s -> !s.isEmpty())
                    .toList();
        }
    }
}
```

`try-with-resources` guarantees `close()` is called upon exiting the block, even if an exception occurs. Terminal operations **do not automatically close every stream**; resource-backed streams require lifecycle management according to the source's contract. I/O calls can throw `IOException`, making file reading a **boundary side effect** rather than a pure function.

A practical option is to read data at an adapter layer, convert it into immutable domain values, and then apply pure pipelines for business calculations. For very large data sources, you can process directly within the open resource scope while still controlling lifecycle and I/O errors.

## 17. Common Mistakes When Learning the Stream API

**“Stream is a new kind of collection.”** Incorrect. A Stream is a processing pipeline over a source, not a storage structure, and cannot be reused like a list.

**“Calling `map` transforms the data immediately.”** Incorrect in normal pipelines: `map` is a lazy intermediate operation; a terminal operation is needed to consume the data.

**“Streams are always faster and use less memory than loops.”** There is no such guarantee. `sorted`, `distinct`, `toList`, boxing, and pipeline setup overhead can have significant impact; measure when optimizing.

**“You can run a terminal operation twice on the same stream.”** No. Create a new stream from the source when computing a second result.

**“`peek` is a reliable place to send emails or write to a DB.”** No. Intermediate callbacks may not run as many times as you assume; place effects at clear boundaries.

**“Using lambdas automatically makes code pure.”** No. Lambdas can read/write mutable state and perform I/O. Purity comes from function behavior, not syntax.

**“`Stream.toList()` has the exact same contract as `Collectors.toList()`.”** No. `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` makes no specific promises about mutability or implementation class.

**“`parallelStream()` automatically makes reduce correct and fast.”** No. Operators must be properly associative, callbacks must avoid shared state, parallelization overhead must be justified, and ordering must be considered.

**“Streams can cancel themselves and handle errors asynchronously.”** The Java Stream API does not inherently have reactive stream semantics, async pipelines, or I/O cancellation mechanisms. Those needs must be designed with appropriate tools.

**“Using `List.copyOf` or `toList` makes all elements deeply immutable.”** No. An unmodifiable list only blocks structural changes through that reference; if elements are mutable, element state can still change.

## 18. Practice Exercises

### Exercise 1 — Identify the Three Pipeline Components

Given:

```java
List<String> result = List.of("  Java  ", "Go", "  FP ")
        .stream()
        .map(String::strip)
        .filter(s -> s.length() >= 3)
        .toList();
```

Identify the **source**, **intermediate operations**, and **terminal operation**. Predict the result and explain why `List.of(...)` continues to exist independently of the stream.

**Suggested answer:** The source is `List.of(...)`; the two intermediate operations are `map` and `filter`; the terminal operation is `toList`. The result is `[Java]` because `"FP"` and `"Go"` only have 2 characters after stripping whitespace.

### Exercise 2 — Lazy Evaluation and Short-Circuiting

Predict how many elements need to be checked in the following sequential pipeline, assuming we only observe the result without inserting side effects to “count callbacks”:

```java
boolean found = List.of(1, 2, 3, 4, 5)
        .stream()
        .filter(n -> n % 2 == 0)
        .anyMatch(n -> n > 2);
```

**Hint:** The result is `true` upon encountering `4`. With standard sequential traversal, `5` does not need to be evaluated. Explain why an application should not rely on a callback running an exact number of times when execution strategy or optimizations change.

### Exercise 3 — Choosing Between map and flatMap

Given the list:

```java
List<List<String>> groups = List.of(
        List.of("A", "B"),
        List.of("C")
);
```

Write two pipelines: one preserving the `List<List<String>>` structure, and one producing `List<String>` equal to `[A, B, C]`. Use `map` and `flatMap` so the output types reflect the exact intent.

**Suggested answer:**

```java
List<List<String>> nested = groups.stream()
        .map(List::copyOf)
        .toList();

List<String> flattened = groups.stream()
        .flatMap(List::stream)
        .toList();
```

### Exercise 4 — Reuse the Source, Not the Stream

A program needs both to count orders and to find the largest order. Why shouldn't you keep one variable `Stream<Order> stream = orders.stream()` and call `count` and `max` consecutively? Provide an approach using two separate streams or an appropriate collector, and note the trade-offs when data volume is very large.

### Exercise 5 — Choosing Side-Effect Boundaries

Given the pipeline:

```java
List<String> ids = orders.stream()
        .map(order -> {
            externalAuditService.send(order.id());
            return order.id();
        })
        .toList();
```

Why is sending audit events inside `map` misleading in intent and risky when switching to a parallel stream? Separate **purely computing the list of IDs** from **intentionally sending audit events**, and describe the error/ordering policy needed if auditing is mandatory.

### Exercise 6 — Reduce Constraints

Analyze two combining functions:

```java
BinaryOperator<Integer> sum = Integer::sum;
BinaryOperator<Integer> subtract = (a, b) -> a - b;
```

Which is more suitable for summing on a parallel stream with identity `0`? Prove it using associativity and the identity element. Also note the overflow limitation of `Integer` when used on overly large value ranges.

### Exercise 7 — Choosing the Right Tool

An application needs to (a) hold a list of products in memory for repeated lookups, (b) filter active products for display, (c) read a very large CSV file line by line, and (d) send emails to one million users with retries and rate limiting. Choose among collections, the Stream API, I/O utilities, and appropriate async/orchestration platforms; explain **why Stream is not the answer to every problem**.

### Self-Check Question

**If you call `orders.stream().filter(...).map(...)` without a terminal operation, has all the data been processed?**

**No.** Intermediate operations typically only construct the pipeline; element computation is requested when a terminal operation is called. For sources with resources or special behavior, you must still respect source evaluation contracts and resource lifecycles, so do not assume everything in the program “has not run”.

## 19. Summary

**A Collection stores and organizes data; a Stream describes how to process data.** One collection can supply the source for multiple independent streams; each stream is a single-use pipeline with intermediate operations that are typically lazy and a terminal operation that produces a result.

When applying the Stream API with functional thinking, prefer pure lambdas, immutable data where possible, and compose steps with clear business names. Understanding lazy evaluation, stream lifecycle, short-circuiting, stateful operations, associativity in reduce, and the impact of side effects will help you choose **the right time to use a Stream** — instead of using Streams merely as a syntactic replacement for loops.
