# Lambdas, Boxing, Temporary Objects, and Memory Allocation Pressure

In functional programming with Java, chains like `stream().map(...).filter(...).collect(...)` often make code concise and easy to reason about. However, if a pipeline processes millions of elements, especially on a hot path, the important question is not only **"is the code correct and pure?"** but also **"how much work and how many objects are created, how long do they live, and can the JVM optimize them away?"**.

Look at two ways to compute the sum of squares:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

int boxed = numbers.stream()
    .map(n -> n * n)
    .reduce(0, Integer::sum);

int primitive = numbers.stream()
    .mapToInt(n -> n * n)
    .sum();

System.out.println(boxed);     // 30
System.out.println(primitive); // 30
```

They produce the same result on small data, yet their **intermediate types** differ: `Stream<Integer>.map` yields `Integer` wrapper elements, whereas `mapToInt` switches to `IntStream` and subsequent arithmetic uses primitive `int`. That difference can add boxing/unboxing work and allocations in the first approach, although the actual object count after JVM optimizations is not decided by source syntax alone.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand trade-offs between **pure functions, immutable data, higher-order functions, composition, and lazy evaluation** and the JVM's execution capabilities, avoiding optimizations based on faulty intuition. Concepts like Functor/Monad appear via `map` and `flatMap`, yet what we need to measure is the **entire pipeline**, not just a single method in isolation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **lambda expressions**, **functional interfaces**, **lambda objects**, and **callback execution time**.
2. Analyze the impact of **capturing** and **non-capturing lambdas** on reference retention and execution cost.
3. Explain **boxing/unboxing**, the characteristics of `Stream<Integer>` versus `IntStream`, and the limits of wrapper caching.
4. Identify sources of temporary objects: boxing, object mapping, `flatMap`, `Optional`, immutable copies, collections, and strings.
5. Distinguish **allocation rate**, **retained heap**, **GC pressure**, **latency**, and **throughput**.
6. Understand why JIT, inlining, escape analysis, and scalar replacement produce different results across runtime environments.
7. Know when lazy pipelines avoid intermediate allocations and when terminal operations force data materialization.
8. Use primitive streams and collectors properly without breaking correctness or purity to optimize.
9. Design measurements with JMH/JFR or a profiler using representative workloads, minimizing flawed benchmarks.
10. Choose among Streams, loops, immutable data structures, and local mutable accumulation APIs based on evidence.

## 2. Four Cost Dimensions That Must Not Be Conflated

When saying "this pipeline uses a lot of memory", ask **in what sense**:

| Dimension | Meaning | Typically Observed With |
| --- | --- | --- |
| CPU time | Time spent computing plus callback/pipeline overhead | JMH throughput/average time, CPU profiler |
| Allocation rate | How many bytes are allocated over time or per operation | JMH GC profiler, JFR allocation events |
| Retained heap | How many objects remain kept alive at a point in time | Heap profiling, retained size, heap dump |
| GC pressure | Collection work driven by object lifetimes and turnover rate | GC logs, JFR, allocation/GC metrics |

Two programs with the same **retained heap** can have vastly different **allocation rates**: the first creates many short-lived objects and discards them; the second uses few objects but keeps them for a long time.

Similarly, **fewer allocations do not guarantee lower latency** if the code must process many branches, cache misses, I/O, or synchronization. To optimize, first identify the metric affecting the real goal: p95/p99 latency, throughput, requests/second, CPU usage, memory, or GC pauses.

### Cost Across the Lifecycle

```text
Object creation -> Use -> Still alive or becomes garbage?
       |            |                  |
       v            v                  v
   Allocation    CPU work        Retention / GC
```

Temporary objects with very short lifetimes are typically handled fairly efficiently by the JVM, so **not every allocation is a bug**. However, excessive allocation volume on a frequently executed path can still increase collection pressure and affect response times.

## 3. A Lambda Expression Does Not Necessarily Allocate a New Object Every Time

In Java, a lambda is an expression producing a value of a **functional interface** determined by context (*target typing*):

```java
import java.util.function.IntUnaryOperator;
import java.util.function.Function;

IntUnaryOperator doubleIt = n -> n * 2;
Function<String, Integer> length = text -> text.length();

System.out.println(doubleIt.applyAsInt(4)); // 8
System.out.println(length.apply("java"));   // 4
```

A lambda is not a block of code that "runs immediately" when declared; it provides behavior callable via the interface's single abstract method (SAM).

### Creating a Callback Differs from Invoking a Callback

```java
import java.util.function.IntSupplier;

IntSupplier work = () -> {
    System.out.println("Callback is running");
    return 42;
};

// Up to here, the lambda body has not executed.
int value = work.getAsInt(); // Now prints and returns 42.
```

Do not confuse **the evaluation time of a lambda expression** with **the execution time of the lambda body**. This also matters when analyzing latency and allocation: building a callback and executing a callback are two separate phases.

### How Does the JVM Handle Lambdas?

At the language level, Java does not promise that each evaluation of a lambda expression creates a new instance. The runtime commonly uses mechanisms involving `invokedynamic` and JVM strategies to bind a functional interface instance to the lambda's implementation.

Therefore:

- It is **incorrect** to claim "every lambda invocation creates an object".
- It is **incorrect** to claim "lambdas are always singletons and never allocate".
- You **should not** infer cost from `System.identityHashCode` or `==` checks between two lambdas.
- The JIT may inline callbacks and eliminate some allocations when optimization conditions allow.

This is why a benchmark must measure **actual behavior on the target JVM**, not merely count occurrences of the `->` syntax.

## 4. Non-Capturing Lambdas: Holding No Data from Outer Scope

A **non-capturing lambda** does not use local variables or `this` from the enclosing environment:

```java
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = n -> n * n;
```

A method reference that does not capture an external instance is similar regarding retained data:

```java
import java.util.function.ToIntFunction;

ToIntFunction<String> stringLength = String::length;
```

In the non-capturing case, the runtime often has opportunities to **reuse the functional object**, and the JIT can optimize well. However, instance sharing, object identity, or allocated byte counts are not requirements for a Java program to function correctly.

### Do Not Use Identity as a Correctness Condition

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator operator() {
    return n -> n + 1;
}
```

Do not write tests like:

```java
// Not a lambda contract:
// assertSame(operator(), operator());
```

An implementation may reuse an object or create another while **the computation result remains correct**.

### Purity Does Not Equal Non-Capturing

A non-capturing lambda can perform I/O:

```java
Runnable action = () -> System.out.println("side effect");
```

It holds no outer local state, yet still has an effect when run. Conversely, a lambda capturing an **immutable value** can still be a pure function if all inputs affecting the result are clearly determined.

## 5. Capturing Lambdas: Retaining Information from the Environment

A capturing lambda uses values from an enclosing scope:

```java
import java.util.function.IntUnaryOperator;

int multiplier = 3;

IntUnaryOperator scale = n -> n * multiplier;
System.out.println(scale.applyAsInt(4)); // 12
```

In Java, captured local variables must be **final or effectively final**. This prevents reassigning the local variable after capture, yet **does not guarantee every captured object is immutable**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> names = new ArrayList<>();
names.add("A");

Supplier<Integer> count = () -> names.size();

names.add("B");
System.out.println(count.get()); // 2
```

The `names` variable is not reassigned, yet **the internal state of `ArrayList` still changes**. If multiple threads mutate the list without synchronization, the callback can also cause races.

### Capturing Can Keep Objects Alive Longer Than Expected

```java
import java.util.function.Supplier;

final class LargeContext {
    final byte[] buffer = new byte[10_000_000];
    String describe() { return "context"; }
}

LargeContext context = new LargeContext();

Supplier<String> supplier = () -> context.describe();
```

If `supplier` is stored in a long-lived listener registry, cache, or queue, it can **keep `context` reachable** even after the callback's creation site has completed. Retained heap can grow even if the callback is rarely invoked.

**The issue here is not necessarily the number of lambda objects**, but the **object graph kept alive through the captured reference**.

### Ways to Reduce Reference Lifetime

- Capture only the values truly needed (e.g., an ID instead of a whole large aggregate).
- Unregister listeners and release callbacks when their lifecycle ends.
- Avoid pulling `this` with many dependencies into long-lived callbacks.
- Do not rush to replace objects with static mutable state to "avoid capturing": moving where state is stored does not make bugs disappear.

## 6. Bound and Unbound Method References

Two similar syntaxes can differ in capture mechanics:

```java
import java.util.function.Function;
import java.util.function.Supplier;

String prefix = "Hello";

Supplier<String> bound = prefix::toUpperCase;
Function<String, String> unbound = String::toUpperCase;

System.out.println(bound.get());        // HELLO
System.out.println(unbound.apply("hi")); // HI
```

`prefix::toUpperCase` is bound to a **specific receiver object** at the time the method reference is created, so it must retain the ability to invoke on that receiver. `String::toUpperCase` receives the receiver as a parameter upon invocation, so it does not need to capture an external instance.

Method references are not always faster than equivalent lambdas. Both are usually well optimized by the compiler/JVM; differences can come from capture type, call path, and inlining level, not merely from `::` versus `->`.

### Capturing a Mutable Receiver

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> words = new ArrayList<>();
Supplier<Integer> size = words::size;

words.add("x");
System.out.println(size.get()); // 1
```

The bound reference here always observes **the same mutable list**. Do not treat a method reference as a data snapshot.

## 7. Boxing and Unboxing: When Primitives Pass Through Generics

Java generics use reference types, so you cannot declare `Stream<int>` or `List<int>`. Instead we have:

```java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

List<Integer> values = List.of(1, 2, 3);
Stream<Integer> boxedStream = values.stream();
IntStream primitiveStream = IntStream.of(1, 2, 3);
```

- `Integer` is the wrapper for `int`.
- **Autoboxing** converts `int` to `Integer` when a context requires a wrapper.
- **Unboxing** extracts the `int` value from an `Integer`.
- `IntStream` provides a specialized API for primitive integers.

```java
int primitive = 42;
Integer boxed = primitive; // Boxing.
int back = boxed;          // Unboxing.
```

### Wrapper Caching Is No Reason to Use `==`

```java
Integer a = 100;
Integer b = 100;

System.out.println(a.equals(b)); // true
```

The runtime may reuse some boxed wrappers, especially within a specified small-value range. **Do not check equality with `a == b`** because that compares references. Larger values may produce distinct instances.

```java
Integer x = 1000;
Integer y = 1000;

System.out.println(x.equals(y)); // true
// Do not rely on x == y as a value contract.
```

### Unboxing Null

```java
Integer number = null;

// At runtime this can throw NullPointerException:
// int raw = number;
```

When converting `Stream<Integer>` to `IntStream`, you must have a policy for `null` if the source can contain nulls. Do not silently turn null into 0 if `0` has a different meaning from "missing".

## 8. Per-Element Boxing in a Pipeline

Example of two ways to sum squares:

```java
import java.util.List;

List<Integer> xs = List.of(1, 2, 3, 4);

int viaWrappers = xs.stream()
    .map(n -> n * n)
    .reduce(0, Integer::sum);

int viaPrimitives = xs.stream()
    .mapToInt(n -> n * n)
    .sum();

System.out.println(viaWrappers);  // 30
System.out.println(viaPrimitives); // 30
```

Type analysis:

```text
Approach A:
Stream<Integer>
  --map(Integer -> Integer)--> Stream<Integer>
  --reduce(Integer, ...)----> Integer

Approach B:
Stream<Integer>
  --mapToInt(Integer -> int)--> IntStream
  --sum()-------------------> int
```

Approach A may need to unbox to multiply, then box the result to fit `Stream<Integer>`, and perform reduce operations on wrappers. Approach B unboxes the input and keeps subsequent steps on a primitive stream.

**Important:** `xs` is already a `List<Integer>`, so source elements **are already represented as wrappers**. `mapToInt` does not make them disappear from the list; it only helps arithmetic steps **after conversion** avoid intermediate boxing.

### Cut Off the Boxed Path as Early as Reasonable

```java
long total = xs.stream()
    .mapToLong(Integer::longValue)
    .map(n -> n * n)
    .sum();
```

Here, computation happens in `long` from the start, avoiding `int` overflow when squaring large values (though `long` sum still has limits). Converting types before multiplication is a matter of **correctness**, not just performance.

## 9. Primitive Streams and Specialized Functional Interfaces

Java provides three primitive streams:

| Stream | Value | Operations |
| --- | --- | --- |
| `IntStream` | `int` | `map`, `sum`, `average`, `mapToObj` |
| `LongStream` | `long` | `map`, `sum`, `asDoubleStream` |
| `DoubleStream` | `double` | `map`, `sum`, `average` |

And specialized functional interfaces:

| Interface | SAM Method | Avoids Wrappers in Signature |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T)` | Not necessarily |
| `IntUnaryOperator` | `int applyAsInt(int)` | Yes |
| `ToIntFunction<T>` | `int applyAsInt(T)` | `int` output |
| `IntPredicate` | `boolean test(int)` | `int` input |
| `IntConsumer` | `void accept(int)` | `int` input |
| `IntFunction<R>` | `R apply(int)` | `int` input |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | `long` input/output |

```java
import java.util.function.IntUnaryOperator;
import java.util.stream.IntStream;

IntUnaryOperator square = n -> n * n;

int[] result = IntStream.rangeClosed(1, 4)
    .map(square)
    .toArray();

// [1, 4, 9, 16]
```

A primitive pipeline can reduce per-element boxing. However, it **does not eliminate all allocations**: the pipeline may still require state, result objects, or other structures.

### Object Results Still Need Objects

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = IntStream.rangeClosed(1, 3)
    .mapToObj(n -> "item-" + n)
    .collect(Collectors.toList());
```

Here the output is strings and a list, so creating `String`/collections is intentional. There is no reason to force everything into primitives when the actual goal is domain objects.

## 10. Avoid Unnecessary Boxing Followed by Unboxing

The following pipeline converts primitives to wrappers and then back to primitives:

```java
import java.util.stream.IntStream;

long count = IntStream.range(0, 1000)
    .boxed()
    .mapToInt(Integer::intValue)
    .filter(n -> (n & 1) == 0)
    .count();

System.out.println(count); // 500
```

If no step requires a wrapper, write:

```java
long count = IntStream.range(0, 1000)
    .filter(n -> (n & 1) == 0)
    .count();
```

The second version is shorter, directly expresses the primitive domain, and requires no two intermediate type conversions. In real benchmarks, the JVM may optimize away part of the boxing in the first version; yet this source cleanup also **simplifies intent**, not just performance.

### Primitive APIs Do Not Hold Null

If the source data is a `Stream<Integer>` that may contain nulls:

```java
import java.util.Arrays;
import java.util.Objects;

int total = Arrays.asList(1, null, 3).stream()
    .filter(Objects::nonNull)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 4
```

Dropping nulls must match the contract. If null represents corrupt data, validate and report an error rather than letting an "optimized" pipeline silently drop records.

## 11. From Raw Primitive Data to Results

When the source is already an `int[]` array, there is no need to create wrappers for each value:

```java
import java.util.Arrays;

int[] raw = {1, 2, 3, 4};

long sumOfSquares = Arrays.stream(raw)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(sumOfSquares); // 30
```

Compared to converting `int[]` into `Integer[]` or `List<Integer>` before computing, `Arrays.stream(raw)` keeps the primitive representation from the start of the pipeline.

### Pitfalls When Creating Streams from Arrays

```java
int[] raw = {1, 2, 3};

long oneArray = java.util.stream.Stream.of(raw).count();
long threeInts = java.util.Arrays.stream(raw).count();

System.out.println(oneArray);  // 1
System.out.println(threeInts); // 3
```

`Stream.of(raw)` creates a `Stream<int[]>` with one element being the entire array; `Arrays.stream(raw)` creates an `IntStream` containing each number.

### When a Wrapper List Is Needed

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> values = IntStream.range(0, 5)
    .boxed()
    .collect(Collectors.toList());
```

`List<Integer>` requires wrapper elements; boxing at this **output boundary** is reasonable. Do not try to avoid allocations by changing domain APIs if callers genuinely need an object collection.

## 12. Optional and Temporary Objects

`Optional<T>` represents presence/absence of a value and supports `map`/`flatMap`:

```java
import java.util.Optional;

Optional<String> name = Optional.of(" An ");

String label = name
    .map(String::trim)
    .map(String::toUpperCase)
    .orElse("UNKNOWN");

System.out.println(label); // AN
```

Intermediate `Optional`s and result objects can arise, yet the JIT may eliminate some allocations if they do not escape. Do not claim every `map` call creates a heap object that **survives after optimization**.

### Primitive Optional

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble average = IntStream.of(10, 20, 30)
    .average();

System.out.println(average.orElse(0.0)); // 20.0
```

`OptionalInt`, `OptionalLong`, and `OptionalDouble` use specialized APIs avoiding `Integer`, `Long`, and `Double` wrappers for the inner value. Still, they remain specialized Optional object types at the API level; there is no "zero allocation" guarantee in every context.

### `Optional.stream()` and Flattening

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<Integer>> readings = List.of(
    Optional.of(1),
    Optional.empty(),
    Optional.of(3)
);

int sum = readings.stream()
    .flatMap(Optional::stream)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sum); // 4
```

`Optional.stream()` (Java 9+) is very expressive: 0 or 1 element. However, it can generate sub-streams; when performance is critical and workloads are large, `mapMulti` (Java 16+) is an option to consider, **not a mandatory rule to change APIs**.

## 13. `flatMap` and Sub-Stream Objects

`Stream.flatMap` accepts a mapper returning a Stream for each element:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = List.of("A", "B", "C");

List<String> combined = labels.stream()
    .flatMap(label -> IntStream.range(0, 2)
        .mapToObj(n -> label + n))
    .collect(Collectors.toList());

System.out.println(combined); // [A0, A1, B0, B1, C0, C1]
```

Conceptually, the callback creates a **sub-Stream** for each label and `flatMap` concatenates results. If the number of labels is very large and each produces few elements, the structure of many sub-Streams can increase overhead; the JVM may still optimize parts, so measurement is required.

### `mapMulti` from Java 16

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> combined = List.of("A", "B", "C")
    .<String>mapMulti((label, downstream) -> {
        downstream.accept(label + 0);
        downstream.accept(label + 1);
    })
    .collect(Collectors.toList());

System.out.println(combined); // [A0, A1, B0, B1, C0, C1]
```

`mapMulti` emits 0 to many elements through a `Consumer`, without explicitly creating a sub-Stream in the mapper. It can help reduce allocations on some workloads, but does not eliminate creating **output strings** or the **target collection**.

### `flatMap` Still Has Reasons to Exist

If data already consists of sub-Streams, each branch has a complex pipeline, or sub-Stream closing must be managed per contract, `flatMap` is often easier to read. Optimizing with `mapMulti` is only worthwhile after weighing **clarity, Java version, and real measurements**.

## 14. Lazy Evaluation Does Not Automatically Mean Zero Allocation

A Stream pipeline has lazy **intermediate operations**:

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.range(0, 100)
    .map(n -> n * 2)
    .filter(n -> n % 3 == 0);

// Elements are not yet traversed because there is no terminal operation.
long count = prepared.count();
```

`map` and `filter` do not pre-build an intermediate result List for each step. When a terminal operation runs, elements usually flow through steps on demand instead of constructing a result array after each `map`.

However:

- **Building the pipeline** can create objects describing stages/sinks.
- Callbacks can create **temporary objects per element**.
- The terminal operation can retain data in a collector.
- Stateful operations like `sorted` and `distinct` may need to keep buffers/state.
- Lazy does not mean a Stream can be reused after a terminal operation.

### Short-Circuiting Does Less Work

```java
int found = IntStream.range(0, 1_000_000)
    .map(n -> n * 2)
    .filter(n -> n >= 20)
    .findFirst()
    .orElse(-1);

System.out.println(found); // 20
```

In this sequential pipeline, `findFirst` can stop after finding the first qualifying value, avoiding processing all 1 million elements.

Do not use `peek` or side effects inside `map` expecting every element to be processed. Some terminal operations can optimize away traversing unnecessary stages; purity keeps that optimization from breaking results.

## 15. When Must a Terminal Operation Materialize?

`count`, `sum`, or `anyMatch` can often hold only small aggregate state. However:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> labels = IntStream.range(0, 100_000)
    .mapToObj(n -> "id-" + n)
    .toList(); // Java 16+.
```

`toList()` creates a List holding 100,000 references to output strings. Those strings remain reachable through the List, so they are **no longer temporary objects easily collected right away**.

### `Stream.toList` Differs from `Collectors.toList`

- `Stream.toList()` (Java 16+) returns a List **that does not support structural modification**.
- `Collectors.toList()` does not guarantee the exact implementation class, mutability, or thread safety of the returned List in its API contract.
- Both must store output elements in some collection form; there is no zero-allocation promise.

If you only need a count, do not materialize the whole List and take `size()`:

```java
long count = IntStream.range(0, 100_000)
    .count();

System.out.println(count); // 100000
```

Yet if the caller needs to access all 100,000 elements later, materializing them may be **a necessary cost**, not a bug.

## 16. Temporary Objects in Strings

A pipeline creating many strings typically allocates more objects than a pipeline only summing numbers:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> ids = List.of(1, 2, 3);

List<String> labels = ids.stream()
    .map(id -> "user-" + id)
    .collect(Collectors.toList());
```

Strings like `"user-1"` are **business output** retained in the List. Do not label all of them "temporary garbage"; only when objects are created and immediately discarded without contributing to the result is there risk of redundant allocation.

### Joining Many Strings: Avoid Unsuitable Reduce

```java
import java.util.List;
import java.util.stream.Collectors;

String joined = List.of("A", "B", "C").stream()
    .collect(Collectors.joining(","));

System.out.println(joined); // A,B,C
```

`Collectors.joining` uses an accumulation mechanism suited for string concatenation, instead of forcing the author to repeatedly allocate intermediate strings with `reduce("", (a,b) -> a + b)` on large sets.

Concatenating strings via `reduce` can allocate many intermediate results and copy characters across iterations; do not assert exact cost levels without measuring. For multi-element data, prefer a collector designed for joining strings.

## 17. Immutable Updates May Allocate Yet Remain Beneficial

One way to perform an immutable update is creating a new object:

```java
record OrderLine(String sku, int quantity) {
    OrderLine {
        if (sku == null || sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException();
        }
    }
}

OrderLine before = new OrderLine("BOOK", 2);
OrderLine after = new OrderLine(before.sku(), before.quantity() + 1);

System.out.println(before.quantity()); // 2
System.out.println(after.quantity());  // 3
```

New objects may increase allocations, yet reduce aliasing risks, support value-based reasoning, and allow safe sharing if the whole graph is immutable.

### Copy Only What Needs Copying

```java
import java.util.ArrayList;
import java.util.List;

List<OrderLine> original = List.of(
    new OrderLine("A", 1),
    new OrderLine("B", 2)
);

ArrayList<OrderLine> copy = new ArrayList<>(original);
copy.set(0, new OrderLine("A", 3));

List<OrderLine> updated = List.copyOf(copy);
```

Here we copy **the List structure**, not the unchanged `OrderLine` elements. That is how immutability helps reduce **unnecessary copying** costs.

However, copying a long List remains \(O(n)\) with this way of constructing a new list. If the application needs frequent updates on a very large list, consider an appropriately designed **persistent data structure** with structural sharing, while measuring access overhead and library dependencies.

### `List.copyOf` Does Not Deep-Copy

If elements are mutable objects, `List.copyOf` only protects the collection structure, not preventing other callers from mutating elements. Do not trade correctness to save allocations by sharing beans with uncontrolled setters.

## 18. JIT, Inlining, and Escape Analysis: Source Code Does Not Tell the Full Cost

Seeing a `new` expression or a lambda in source code is not enough to conclude **a corresponding object will always be allocated on the heap at runtime**.

The JVM can apply various optimizations depending on version, code hotness, and context:

- **Inlining:** places the logic of a method or lambda directly at the call site, reducing call-boundary overhead.
- **Escape analysis:** analyzes whether an object escapes the scope the compiler can optimize.
- **Scalar replacement:** replaces storing an intermediate object with its component values when it can be proved the object itself is not needed observationally.
- **Dead-code elimination:** removes computations whose results cannot be observed.
- **Profile-guided specialization:** optimizes a common call path and can deoptimize if assumptions cease to hold.

Example:

```java
record Pair(int a, int b) {}

static int calculate(int value) {
    Pair temporary = new Pair(value, value + 1);
    return temporary.a() + temporary.b();
}
```

`Pair` in the method above is neither returned nor stored in a long-lived structure. A JIT may optimize so no real `Pair` needs heap allocation, yet **there is no language contract forcing every JVM to do so**.

### Escape in Callbacks

```java
import java.util.ArrayList;
import java.util.List;

static List<Pair> createAll(int n) {
    List<Pair> result = new ArrayList<>();
    for (int i = 0; i < n; i++) {
        result.add(new Pair(i, i + 1));
    }
    return result;
}
```

The `Pair` instances are returned via the List, so they must be represented by values observable after the method. Opportunities to eliminate each object as in the prior example are smaller; **do not predict exact allocation counts** without measuring.

### Inlining Matters for Streams

`map`, `filter`, and functional interfaces create many call layers in source code. With a hot JIT, those steps can be inlined and optimized quite aggressively. However, branch-heavy callbacks, polymorphic call sites, method size, or libraries lacking profiling info can limit optimization.

That is one reason **microbenchmarks taken before warm-up** can lead to false conclusions.

## 19. GC Pressure: Many Short-Lived Objects Differ from a Memory Leak

When continuously creating temporary objects, many objects can become garbage very quickly. Modern generational JVM GCs are typically tuned for many short-lived objects, yet **total cost** still depends on allocation rate, surviving object count, and workload characteristics.

```text
Request 1:  objects -> reachable -> unused
Request 2:  objects -> reachable -> unused
Request 3:  objects -> reachable -> unused
                         |
                         v
                 GC must manage memory regions
```

A pipeline can create many temporary objects, yet if they are not held long, heap used at any single moment is not excessive. Conversely, a lambda capturing a 100 MB object held in a listener registry can cause high retained heap even while creating almost no new garbage.

### Metrics to View Together

- **Bytes/op:** average allocation per benchmark operation.
- **Allocations/second or MB/s:** pressure per unit of time.
- **Live set/retained size:** memory currently kept alive by references.
- **GC count and pauses:** frequency/duration of collections, per JVM config.
- **Latency percentiles:** p95/p99 of real requests.
- **Throughput:** operations processed within a time interval.

Do not optimize solely to make GC charts look "smaller" when latency and throughput do not improve, or replace a cheap allocation with an expensive, complex pooling/locking mechanism.

### Do Not Use `System.gc()` to Compare Two Pipelines

`System.gc()` is a **hint request** to the JVM, not an accurate allocation measurement. It can distort benchmarks and does not guarantee all objects are collected immediately. Use appropriate profiling tools.

## 20. Retained Memory from Long-Lived Stored Callbacks

A different problem from boxing is **unexpectedly retaining references**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final class Context {
    final byte[] payload = new byte[8_000_000];
    String currentLabel() { return "READY"; }
}

List<Supplier<String>> callbacks = new ArrayList<>();
Context context = new Context();

callbacks.add(() -> context.currentLabel());
```

If `callbacks` lives for the application's lifetime, `context` can remain reachable through the capturing lambda. This is **retention**, not necessarily allocation per callback invocation.

### Intentionally Reducing Retention

If the callback only needs an immutable label, we can snapshot the label:

```java
String labelSnapshot = context.currentLabel();

callbacks.add(() -> labelSnapshot);
```

In this case, the callback holds a `String` rather than a `Context` with a large payload. However, **the semantics have changed**: the label will not update if context changes. Only apply this when the requirement is **keeping the value at registration time**, not fetching the latest value on each call.

If fresh data is needed, retaining context may be the right choice; then you must manage **subscription/listener lifecycle**, unregister on time, and consider safe state sharing.

### Do Not Use Weak References Indiscriminately

`WeakReference` can solve some retention cases, yet it does not replace lifecycle APIs. Data can be collected at unpredictable times; if a callback is contractually required to work until cancelled, using a weak reference can break the contract.

## 21. Stream vs. Loop: Choose According to Workload

The same computation can be expressed with a primitive loop or a Stream:

```java
static long sumSquaresLoop(int[] values) {
    long sum = 0;
    for (int n : values) {
        sum += (long) n * n;
    }
    return sum;
}
```

```java
static long sumSquaresStream(int[] values) {
    return java.util.Arrays.stream(values)
        .mapToLong(n -> (long) n * n)
        .sum();
}
```

**What is identical:** same input, same widening-to-`long` rule before multiplying, same output type.

**What differs:** loop vs. pipeline expression, library overhead, JIT inlining opportunities, implementation, and actual executed machine code.

There is no law that "loops are always faster than Streams" or "JIT optimizes Streams to always match loops". Outcomes depend on:

- Array size.
- Data types.
- Work inside callbacks.
- Pipeline shape (stateless/stateful).
- JVM version, compiler flags, GC, and hardware.
- Whether data resides in CPU cache.
- Whether computation cost or I/O is the real bottleneck.

### Readability Trade-offs

A clear pipeline:

```java
long total = java.util.Arrays.stream(values)
    .filter(n -> n > 0)
    .mapToLong(n -> (long) n * n)
    .sum();
```

can be easier to inspect than a loop with multiple complex condition flags. If the workload is small or not on a hot path, do not trade maintainability just to eliminate one unmeasured allocation.

## 22. Lambdas Created Inside Loops

Consider a list of callbacks, each holding a value:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<IntSupplier> suppliers = new ArrayList<>();

for (int i = 0; i < 3; i++) {
    final int captured = i;
    suppliers.add(() -> captured * 2);
}

System.out.println(suppliers.get(0).getAsInt()); // 0
System.out.println(suppliers.get(2).getAsInt()); // 4
```

Each callback must remember a different `captured` value. The JVM may use a specific representation/instantiation mechanism for these captured values; do not assume **every callback is a singleton**.

### Why Not Capture `i` Directly?

The loop variable `i` is mutated on each iteration, so it is not effectively final. Java does not allow a lambda to capture `i` directly in an example like:

```java
// Does not compile:
// for (int i = 0; i < 3; i++) {
//     suppliers.add(() -> i * 2);
// }
```

Creating `final int captured = i` explicitly captures the value of the current iteration.

### Are the Callbacks Stored?

If a callback is created and invoked immediately, it may exert less retained heap pressure than a list storing millions of distinct callback instances. If the application must store callbacks, check **whether a functional object per element is truly needed**, or whether storing **data** and applying one shared function at processing time makes more sense.

Replacing one million `Supplier<Integer>` instances with a number array + one shared operator can reduce overhead, provided deferred evaluation and call-time effects are properly preserved.

## 23. Mutable Accumulators Inside Collectors Do Not Contradict Functional Design

Functional programming in Java does not mean **forbidding all mutation**. Many collectors use local mutable accumulators to limit creating intermediate objects:

```java
import java.util.List;
import java.util.stream.Collectors;

String output = List.of("A", "B", "C").stream()
    .collect(Collectors.joining(","));

System.out.println(output); // A,B,C
```

The key is that the mutable accumulator is **encapsulated within the collection process**, never exposed for other callbacks to mutate uncontrollably.

### Writing a Custom Collector

```java
import java.util.stream.Collector;

final class Totals {
    long count;
    long sum;

    void add(int value) {
        count++;
        sum += value;
    }

    Totals combine(Totals other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}

Collector<Integer, Totals, Totals> collector =
    Collector.of(
        Totals::new,
        Totals::add,
        Totals::combine
    );
```

This pattern creates accumulation state per `collect` scope and provides a combiner for parallel merging. However, the returned `Totals` class is **mutable**; if an immutable value object is needed at the domain boundary, use a finisher creating a snapshot with final fields/record.

### Do Not Use a Mutable Identity in `reduce`

```java
// Avoid:
// stream.parallel().reduce(
//     new StringBuilder(),
//     (sb, text) -> sb.append(text),
//     (left, right) -> left.append(right)
// );
```

`reduce` has requirements on identity, statelessness, and associativity that differ from `collect`. Misusing a shared mutable accumulator can cause races or wrong results in parallel.

For data that must be collected into a List, Map, or string, prefer `collect`/a collector with the right contract rather than trying to save a few objects via a rule-breaking `reduce`.

## 24. Stateful Operations Can Increase Intermediate Memory

Not every intermediate operation processes element-by-element in constant memory.

### `sorted`

```java
import java.util.List;

List<Integer> sorted = List.of(5, 2, 4, 1, 3).stream()
    .sorted()
    .toList(); // Java 16+.
```

To emit elements in sorted order, a general `sorted` typically must buffer elements during processing. Memory usage can grow with source size.

### `distinct`

```java
List<Integer> unique = List.of(1, 2, 2, 3, 1).stream()
    .distinct()
    .toList();
```

To eliminate duplicates, implementations usually must remember seen values or use another structure depending on pipeline, ordering, and data types.

### `limit` and Infinite Sources

```java
long count = java.util.stream.IntStream.iterate(0, n -> n + 1)
    .limit(100)
    .count();

System.out.println(count); // 100
```

`limit` can truncate work on a potentially infinite source; do not call a terminal operation forcing full traversal on an infinite Stream without a stopping condition.

**Rule:** The word "lazy" does not guarantee every operation uses \(O(1)\) space. Analyze stateful steps and terminal operations separately.

## 25. Parallel Streams: Adding Threads Does Not Remove Allocation Pressure

`parallel()` can increase throughput for sufficiently large, CPU-bound, cleanly splittable computations:

```java
long total = java.util.stream.IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(n -> (long) n * n)
    .sum();
```

However, parallel execution can require:

- Splitting work across partitions.
- Multiple local accumulators/sinks.
- Merging intermediate results.
- Thread synchronization and coordination.
- Higher pressure on CPU caches or memory.
- Harder observation of order and side effects.

For very small pipelines or overly lightweight callbacks, splitting overhead can outweigh benefits.

### Do Not Share a Mutable List via `forEach`

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

// Unsafe when run in parallel:
// IntStream.range(0, 100_000).parallel()
//     .forEach(shared::add);
```

Instead:

```java
int[] values = java.util.stream.IntStream.range(0, 100_000)
    .parallel()
    .toArray();
```

The returned value is assembled per the Stream API contract, without manually mutating a shared `ArrayList`.

### Associativity and Rounding Error

`long` sums can overflow; `double` sums can differ in trailing bits when addition grouping changes. Correctness and reproducibility requirements must be checked before using parallel to "boost performance".

## 26. `orElse` and `orElseGet`: Cost from Fallback Evaluation

`Optional.orElse` takes a **value**, so the fallback expression is evaluated by Java before calling the method, even when the Optional is present:

```java
import java.util.Optional;

static String loadDefault() {
    System.out.println("Creating fallback");
    return "DEFAULT";
}

Optional<String> present = Optional.of("OK");

String first = present.orElse(loadDefault()); // Prints "Creating fallback".
String second = present.orElseGet(() -> loadDefault());

System.out.println(first);  // OK
System.out.println(second); // OK
```

`orElseGet` accepts a `Supplier` and calls it only when the Optional is empty.

If the fallback allocates expensive objects or performs I/O, picking the wrong API can cause **unnecessary work**, not just extra allocation. Yet if the fallback is a constant `"UNKNOWN"`, `orElse("UNKNOWN")` is simpler and easier to read.

### Distinguish Lazy Callbacks from Eagerly Computed Data

`Optional.map` executes the mapper immediately when the Optional has a value. Meanwhile, `Stream.map` is generally lazy until a terminal operation. This distinction affects how many times callbacks run and when work happens.

Do not place callbacks with mandatory side effects inside pipelines assuming they run a fixed number of times.

## 27. Caching and Memoization: Reduces Recomputation, Increases Retention

Memoization stores results by input so they are not recomputed:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.function.IntUnaryOperator;

final class SquareCache {
    private final Map<Integer, Integer> values = new HashMap<>();

    int square(int n) {
        return values.computeIfAbsent(n, key -> key * key);
    }
}
```

This can reduce repeated computation, yet:

- `HashMap<Integer,Integer>` requires wrappers/entries and retained heap.
- Large caches can retain many long-lived objects.
- This implementation is not thread-safe if called concurrently without synchronization.
- `key * key` can overflow `int` per language rules.
- Needs an eviction/TTL policy if the input domain is large.
- Cached data can become stale if computation depends on external state.

For a trivial `int` squaring operation, the cache above can be **slower and use more memory** than computing directly. Memoization makes sense when a pure computation is sufficiently expensive and inputs repeat frequently.

### Immutable Data and Caches

When caching an immutable result, callers cannot easily corrupt cached contents via mutation. However, this **does not solve** key cardinality, eviction, stale data, or cache races.

## 28. Designing Comparable JMH Benchmarks

**JMH (Java Microbenchmark Harness)** is a benchmarking tool in the Java ecosystem; it is not in Java SE and requires compatible build dependencies/plugins. The template below compares three ways to compute **the same sum of squares** on the same pre-built `int[]` array.

```java
package example;

import java.util.Arrays;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class StreamAllocationBenchmark {

    @State(Scope.Thread)
    public static class Input {
        @Param({"1000", "100000"})
        public int size;

        int[] values;

        @Setup(Level.Trial)
        public void setup() {
            values = new int[size];
            for (int i = 0; i < size; i++) {
                values[i] = i % 100;
            }
        }
    }

    @Benchmark
    public long loopPrimitive(Input input) {
        long sum = 0;
        for (int n : input.values) {
            sum += (long) n * n;
        }
        return sum;
    }

    @Benchmark
    public long streamPrimitive(Input input) {
        return Arrays.stream(input.values)
            .mapToLong(n -> (long) n * n)
            .sum();
    }

    @Benchmark
    public long streamWithBoxing(Input input) {
        return Arrays.stream(input.values)
            .boxed()
            .map(n -> n * n)
            .mapToLong(Integer::longValue)
            .sum();
    }
}
```

### Why Is This Benchmark Designed This Way?

- All three methods take **the same `int[]`** in `@State`.
- `@Setup` separates data creation from the measured region.
- `i % 100` prevents `int` overflow in `n * n` of the boxing pipeline; all three yield **the same result**.
- Returning `long` lets JMH observe the result rather than leaving an unused computation.
- Includes warm-up, measurement, and forks to reduce bias.
- Two input sizes allow observing how pipeline overhead scales with element count.

### What This Benchmark Does Not Prove

- It does not represent every numerical calculation or every machine.
- `streamWithBoxing` adds `boxed`/`map`/`mapToLong` steps relative to `streamPrimitive`; measurements reflect **overall pipeline cost**, not isolating exact bytes strictly for boxing.
- The JVM may optimize away many intermediate wrappers.
- It does not measure concurrent server latency, I/O, memory retention, or monetary arithmetic correctness.
- To draw conclusions about a source List that is already boxed, write a **separate** benchmark with a `List<Integer>` built in setup and matching computation/contract.

Do not claim "X times faster" without actually running the benchmark in the target environment.

## 29. Measuring Allocation with JMH and Observing with JFR

Beyond average execution time, we need **bytes allocated per operation**. JMH has a built-in GC profiler in its ecosystem, typically invoked via `-prof gc` when running benchmarks.

Metrics like `gc.alloc.rate.norm` (if supported by the profiler/JVM) show allocation volume corresponding to one benchmark operation. One **operation** in the example processes **the entire array**, not a single element.

### How to Read Metrics

Suppose two benchmarks have the same element count and produce the same result:

| Metric | Interpretation |
| --- | --- |
| Lower time/op | This benchmark processes the workload faster in the measurement environment |
| Lower bytes/op | Fewer allocated bytes measured per operation |
| Lower GC count | Fewer collections during the test; does not guarantee better latency |
| Higher throughput | More operations completed in the same time |
| Better p99 latency | Better tail latency on the corresponding application workload |

**Do not infer every other metric from a single metric.** A structure holding objects long-term can have a low allocation rate yet high live heap. An optimization using a large cache may help CPU while hurting GC over time.

### Java Flight Recorder (JFR)

JFR observes JVM and application events, including allocation statistics/sampling points depending on configuration and version. It is well suited for finding **call paths with heavy allocation** in real systems.

A workflow:

1. Collect metrics on a representative workload.
2. Identify requests or processing flows generating high byte volumes.
3. Inspect call trees, allocation sites, and relationships to GC.
4. Change one point with a clear hypothesis.
5. Re-measure the same workload, comparing CPU, throughput, and latency.
6. Verify functionality and accuracy remain unchanged.

JFR allocation events may rely on **sampling** or configuration-dependent recording mechanisms; do not treat a statistical sample as an exact count of every object.

## 30. Common Benchmarking Pitfalls

### 1. No Warm-Up

The JIT typically optimizes code after running hot enough. An initial measurement can include class loading, verification, JIT compilation, and library initialization.

### 2. Unused Results

```java
// Very easily optimized away during manual measurement:
for (int i = 0; i < 1_000_000; i++) {
    int ignored = i * i;
}
```

Use JMH, returning the result or consuming via `Blackhole` per the benchmark contract.

### 3. Unintentionally Measuring Input Creation

If a benchmark builds a 100,000-element List inside the measured method, results may mostly reflect input creation, not the pipeline. Both may be measured in a **separate end-to-end benchmark**, provided the purpose is clearly distinguished.

### 4. Non-Equivalent Data

Comparing a loop on `int[]` with a Stream on `List<Integer>` mixes effects of **different data sources**, boxing, and APIs. To examine pipeline boxing, use the same source and computation as in the earlier template.

### 5. Non-Equivalent Result Semantics

Overflowing `int` vs. accurate `long`, or approximate `double` vs. exact `BigDecimal` is not a fair functional comparison if the business requires identical results.

### 6. Too Short a Run Time

A single microsecond measurement via `System.nanoTime()` is easily disturbed by the scheduler, GC, and JIT. JMH provides a better measurement methodology; it does not turn a benchmark built on wrong assumptions into a valid one.

### 7. Measuring Only Averages

Server applications may care about p95/p99 request latency, whereas microbenchmark average time does not capture queueing, GC pauses, or I/O.

### 8. Not Checking Reproducibility

Record JDK version, GC type, thread count, CPU, input size, benchmark config, and environment. Comparing two results from different environments without noting differences is misleading.

## 31. Business Example: Order Total Value

Suppose a system has immutable order data:

```java
import java.util.List;

record OrderLine(String sku, int quantity, long unitPriceCents) {
    OrderLine {
        if (sku == null || sku.isBlank()
                || quantity < 0 || unitPriceCents < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}
```

We need to sum amounts in cents, without converting to `double` merely because `DoubleStream` is convenient.

### Value-Oriented Pipeline

```java
import java.util.List;

List<OrderLine> lines = List.of(
    new OrderLine("A", 2, 150L),
    new OrderLine("B", 3, 200L)
);

long total = lines.stream()
    .mapToLong(line ->
        Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        )
    )
    .reduce(0L, Math::addExact);

System.out.println(total); // 900
```

`Math.multiplyExact` and `Math.addExact` enforce a policy of **failing on `long` overflow**. When run in parallel, addition grouping may differ; for inputs whose partial sums exceed `long` range in some groupings even though the final sum fits, the exception policy must also be considered. If exact mathematical totals are required for arbitrary valid quantities/transactions, a larger representation such as `BigInteger` may be more appropriate.

### Do Not Create Intermediate Objects Only to Discard Them

Unnecessary example:

```java
// Just to sum afterward, no need to create a MoneyLine per element:
// lines.stream()
//   .map(line -> new MoneyLine(line.unitPriceCents() * line.quantity()))
//   .mapToLong(MoneyLine::cents)
//   .sum();
```

If `MoneyLine` adds no validation, unit, or semantics, this can be unnecessary intermediate work. However, if `MoneyLine` enforces **monetary invariants** or carries currency, creating the value object may be the right decision; do not strip away meaningful abstractions solely for a microbenchmark.

### Stored Results vs. Aggregation-Only Results

If only a total is needed, `mapToLong(...).sum()` or `reduce` fits. If each monetary line must be displayed, creating named value objects and keeping them in a List may be the exact required output.

## 32. Measure Properly First, Then Optimize One Hypothesis at a Time

An evidence-based optimization process:

1. **Define the goal:** latency, throughput, memory footprint, or GC.
2. **Ensure correctness:** clear outputs and business errors, controlled overflow/precision.
3. **Measure baseline:** representative workload, JDK/GC/CPU documented.
4. **Profile hotspots:** inspect allocation sites, retained heap, and CPU.
5. **Form a hypothesis:** e.g., "`Stream<Integer>.map` is creating many intermediate wrappers".
6. **Try a small change:** `mapToInt`, keep primitive sources, reduce sub-`flatMap`s, reduce materialization.
7. **Keep behavior tests:** compare outputs, ordering, null/absence, and exceptions.
8. **Re-measure:** using the same configuration and inputs.
9. **Assess trade-offs:** is the code harder to read, or does it add state/races?
10. **Accept only worthwhile optimizations:** do not turn a clear pipeline into a complex system for unstable gains.

### Choosing Tools by Question

| Question | How to Evaluate |
| --- | --- |
| How much overhead does a small computation have? | JMH with controlled data/configuration |
| Which methods allocate on a production-like workload? | JFR or an appropriate profiler |
| Why does heap remain high after GC? | Heap dump, retained size, and reference paths |
| Does GC affect tail latency? | GC logs/JFR + request latency |
| Does Parallel Stream help throughput? | Load/capacity test with real concurrency |
| Are results still right after changing the pipeline? | Unit/property/integration tests |
| Does overall system memory decrease? | Compare live heap, allocation rate, and peak footprint |

## 33. Misconceptions That Easily Lead to Wrong Optimizations

| Misconception | Reality to Remember |
| --- | --- |
| "Every lambda always `new`s an object" | Runtime/JIT have many opportunities to reuse or eliminate allocations |
| "Non-capturing lambdas are always singletons" | Do not rely on object identity in contracts |
| "Capturing lambdas definitely create garbage every call" | Distinguish callback creation from invocation; measure in practice |
| "`effectively final` makes captured objects immutable" | Only prevents reassigning local variables, not mutating objects |
| "Method references are always faster than lambdas" | Differences depend on target/capture/inlining |
| "Wrapper caching makes boxing free" | Cache has limits and boxing/unboxing still carries type costs |
| "`Stream<Integer>` is the same as `IntStream`" | One uses wrappers, the other a primitive API |
| "`IntStream` creates zero objects" | Pipeline/collector/outputs can still allocate |
| "`mapToInt` removes wrappers already in a List" | It only changes types for subsequent steps |
| "`flatMap` is always slower than `mapMulti`" | Must consider workload/JVM/readability |
| "Lazy means using no RAM" | Pipelines and stateful operations still hold state |
| "All Streams use O(1) memory" | `sorted`/`distinct`/`toList` can grow with data |
| "`toList` does not allocate because it is immutable" | Results still must store elements |
| "Avoiding immutability is always faster" | Shared mutation brings race/coupling risks and maintenance costs |
| "`List.copyOf` deep-copies beans" | Only copies structure per contract, does not deep-copy elements |
| "Frequent GC = definitely a memory leak" | Churn and retention are two different problems |
| "Caching always improves performance" | Caches have allocation, retained memory, and synchronization costs |
| "Adding `parallel()` is guaranteed faster" | Carries overhead, resource limits, and associativity rules |
| "One JMH run is enough to conclude" | Needs forks, warm-up, variance, and representative inputs |
| "Boxing optimization can skip overflow checks" | Arithmetic correctness always takes priority |
| "`orElse` evaluates fallback only when empty" | Arguments are evaluated before the call |
| "Low bytes/op means low p99 latency" | CPU, GC, contention, I/O, and the overall system also matter |

## 34. Checklist Before Optimizing Lambdas and Memory

- [ ] Is there a **profile or benchmark** pointing to a real hotspot?
- [ ] Have **allocation rate** and **retained heap** been distinguished?
- [ ] Do you know if any lambda **captures large/long-lived state**?
- [ ] Are callbacks created repeatedly in a loop because each behavior actually must be stored?
- [ ] Does the pipeline have unnecessary mid-stream boxing/unboxing?
- [ ] Is the source a primitive array or a wrapper collection?
- [ ] Can `IntStream`/`LongStream`/`DoubleStream` reasonably be preserved further?
- [ ] Are sub-Streams repeatedly created via `flatMap` when only emitting a few elements?
- [ ] Are Lists/Maps/strings materialized when only a sum/count is needed?
- [ ] Are `sorted`/`distinct` used when data or business rules do not require them?
- [ ] Has a workload large enough to expose fixed pipeline costs been tested?
- [ ] Have `null`, overflow, `double` precision, and ordering been checked?
- [ ] Does JMH separate setup from measurement, include warm-up, forks, and result consumption?
- [ ] Has measurement run on a **JVM/GC/hardware close to production**?
- [ ] Does the optimization expose mutable shared state or break collector contracts?
- [ ] Do business tests, purity, and reproducibility still pass?

## 35. Practice Exercises

### Exercise 1 — Distinguishing Lambda Creation and Invocation

```java
java.util.function.IntSupplier supplier =
    () -> expensiveCalculation();
```

At this line, has `expensiveCalculation()` run yet?

**Answer:** No. The lambda body runs when the caller invokes `supplier.getAsInt()` or an equivalent mechanism. Callback creation cost (if any) differs from callback execution cost.

### Exercise 2 — Capturing and Effectively Final

```java
List<String> values = new ArrayList<>();
Supplier<Integer> size = () -> values.size();
values.add("A");
```

Why can this code be valid even though `values` is mutated?

**Answer:** The local variable `values` is not reassigned; the object it references remains mutable. The lambda captures the reference and reads the new size when invoked.

### Exercise 3 — Retained Heap

A listener holds a callback capturing a `Context` containing 50 MB. The callback is called only once per day. Could this be a memory issue?

**Answer:** Yes. As long as the listener holds the callback, the context can stay reachable, increasing retained heap even though allocations per callback are very low. Lifecycle must be controlled or only needed values captured.

### Exercise 4 — Bound Method Reference

Do `object::method` and `Type::method` always have the same capture mechanism?

**Answer:** No. A bound reference can retain a receiver object; an unbound instance reference takes the receiver as its first argument. Specific types and targets must be examined.

### Exercise 5 — Boxing in Streams

Compare:

```java
numbers.stream().map(n -> n * 2).reduce(0, Integer::sum);
numbers.stream().mapToInt(n -> n * 2).sum();
```

Which expression keeps primitives after the map operation?

**Answer:** The second expression uses `IntStream` after `mapToInt`, avoiding several intermediate wrapper steps. If `numbers` is a `List<Integer>`, source elements remain boxed.

### Exercise 6 — Wrapper Cache

Why should `Integer a == Integer b` not be used to decide whether two numeric values are equal?

**Answer:** `==` compares wrapper reference identity; caching can make some values share instances, but it is not a general equality contract. Use `equals` or unbox after handling nulls.

### Exercise 7 — Primitive Arrays

How do `Stream.of(intArray)` and `Arrays.stream(intArray)` differ?

**Answer:** `Stream.of(intArray)` is a Stream with one array element; `Arrays.stream(intArray)` is an `IntStream` over each numeric value.

### Exercise 8 — Primitive Optional

`IntStream.average()` returns `OptionalDouble`. Can we conclude zero objects are created?

**Answer:** No. `OptionalDouble` is a specialized API type, while actual allocations may be optimized by the JVM. There is no zero-allocation guarantee for all contexts.

### Exercise 9 — mapMulti

Why can `mapMulti` reduce overhead in a pipeline where each element produces 0–2 results?

**Answer:** It pushes values directly downstream instead of explicitly creating sub-Streams like `flatMap`. However, the JIT may optimize either, so measure and note the Java 16+ requirement.

### Exercise 10 — Materialization

Why can `IntStream.range(0, n).mapToObj(...).toList()` create significant retained heap?

**Answer:** The List retains result elements, such as many Strings. They stay reachable, so not all are short-lived garbage collectible right away.

### Exercise 11 — Immutable Copy

Does `List.copyOf(List<MutableBean>)` make the beans immutable?

**Answer:** No. It protects the list structure, yet mutable elements can still be modified through other aliases. Convert beans into value objects if the core requires immutability.

### Exercise 12 — Collectors and Reducing Allocation

Why is `Collectors.joining(",")` generally better suited than `reduce("", (a,b)->a+b)` for concatenating many strings?

**Answer:** The Collector is designed to accumulate strings, avoiding the repeated intermediate string concatenation and copying prone to happen with naive reduce. Actual results still depend on workload and JVM.

### Exercise 13 — JMH

In a benchmark, does creating a 100,000-element array inside each benchmark method skew measuring a Stream pipeline?

**Answer:** If the goal is measuring only the pipeline, yes, because data creation cost is included. Use `@Setup` to build inputs, and create a separate end-to-end benchmark when measuring the whole process.

### Exercise 14 — Arithmetic Correctness

Why does switching from `Stream<Integer>` to `IntStream` not solve overflow in `n*n`?

**Answer:** `IntStream.map` still computes in `int`. To compute in `long`, widen before multiplying with `mapToLong(n -> (long) n*n)` and check sum bounds.

### Exercise 15 — GC and Memory Leak

One pipeline allocates many temporary objects that are collected quickly; one callback retains 100 MB of long-lived data. Which issue is churn, and which is retention?

**Answer:** The pipeline with many short-lived objects is allocation churn; the callback retaining 100 MB is retention. The two issues require different tools and remedies.

### Exercise 16 — Parallel

Why is `parallelStream().forEach(sharedList::add)` on an `ArrayList` unsafe?

**Answer:** Multiple threads can modify the same unsynchronized ArrayList concurrently, causing races. Use an appropriate collector/`toArray` or a clearly synchronized architecture; adding threads does not replace correctness.

### Exercise 17 — Money and BigDecimal

Should `BigDecimal` be converted to `double` just to use `DoubleStream.sum()` faster?

**Answer:** Not if the business needs decimal precision. Preserve the exact representation and optimize within correctness constraints.

### Exercise 18 — Choosing Optimizations

A readable pipeline consumes 0.5% of application CPU. Rewriting it into hard-to-control stateful code makes the microbenchmark 10% faster. Is it definitely worth deploying?

**Answer:** No. Whole-system benefit may be tiny while maintenance and race risks rise. Prioritize real hotspots and measure end-to-end after changes.

## 36. Summary

**Lambdas, boxing, temporary objects, and memory allocation pressure** are key considerations when applying functional programming in Java, yet they cannot be evaluated simply by looking at source code. Lambdas may or may not capture data; creating a callback differs from invoking it; the JVM may reuse, inline, or eliminate some allocations via JIT/escape analysis optimizations.

`Stream<Integer>` uses wrappers, whereas `IntStream` and primitive streams help avoid many intermediate boxing/unboxing steps. `flatMap` can create sub-Streams; `mapMulti` offers a way to push elements directly. Lazy evaluation avoids creating a List at each pipeline step, yet `sorted`, `distinct`, `toList`, and object results can still retain significant data. Immutability may require copying, while offering benefits in reasoning, testing, and ownership.

Crucially, **distinguish allocation volume from live retained memory**. A long-lived capturing lambda can retain an entire large object graph; conversely, many short-lived objects can be collected efficiently by GC. To find real bottlenecks, use JMH/JFR or profilers with representative inputs, JVM, GC, and workloads; track CPU, bytes/op, throughput, latency, and retained heap together.

**Practical rule:** keep transformations pure and data meanings clear, avoid unnecessary boxing or materialization, never sacrifice correctness or concurrency safety for a small benchmark win, and optimize only when measurements prove benefit in the real system.
