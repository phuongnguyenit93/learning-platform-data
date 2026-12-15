# Stream.generate and iterate — Creating On-Demand, Finite or Infinite Stream Sources

## 1. The Problem to Understand

Java's Stream API, introduced in Java 8 and **still the primary tool supported on modern JDKs**, can pull data from collections/arrays/files or produce elements **on demand**. Two especially important factory methods live in `java.util.stream.Stream`:

- `Stream.generate(Supplier<? extends T> supplier)`: invokes a value supplier to produce elements; returns a **sequential, unordered, conceptually infinite Stream**.
- `Stream.iterate(T seed, UnaryOperator<T> next)`: starts from `seed` and produces the next element by applying `next` to the previous element; returns a **sequential, ordered, conceptually infinite Stream**.
- `Stream.iterate(T seed, Predicate<? super T> hasNext, UnaryOperator<T> next)`: an overload **since Java 9** that emits elements only while `hasNext` remains true; it is a **sequential, ordered Stream** and can terminate finitely if the condition eventually becomes false.

Both ways of creating streams are **lazy**: the factory call itself does not materialize an infinite list. Do not confuse "does not create everything immediately" with "automatically safe": a terminal operation like `collect(toList())` can try to pull elements forever, causing hangs, CPU spikes, or out-of-memory errors if the source lacks a termination condition.

**Objectives:** Distinguish value-generation rules, ordering (*encounter order*), termination mechanisms, applying `limit` and short-circuiting terminals, making the right choice for data dependent on prior state, handling parallel/null/overflow, and verifying behavior with a Java 17+ program that has deterministic output.

The content uses only **still-valid Java knowledge**, clearly distinguishing Java 8 and Java 9+ versions. It does not rely on internal APIs or obsolete stream techniques.

## 2. Stream Sources, Pipelines, and Lazy Evaluation

A pipeline consists of:

~~~text
Stream source
    │
    ├── generate(supplier)
    └── iterate(seed, next) / iterate(seed, hasNext, next)
    │
    ▼
intermediate operations: map / filter / limit / distinct / ...
    │
    ▼
terminal operation: collect / findFirst / anyMatch / reduce / ...
    │
    ▼
result
~~~

`generate` and `iterate` are **source factories**, not intermediate operations on an existing stream. The streams they create can be processed using the same operations as streams from a `List`.

Example source created from a constant:

~~~java
java.util.List<String> names =
    java.util.stream.Stream.generate(() -> "A")
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
// [A, A, A]
~~~

Mechanism:

1. `() -> "A"` is a `Supplier<String>`: returns `"A"` each time requested.
2. `Stream.generate` sets up a source capable of supplying elements continuously.
3. `limit(3)` is a short-circuiting intermediate operation: allows at most three elements through.
4. `collect` triggers the pipeline and builds the list.

**Fundamental note:** A stream can be viewed as a description of how to traverse/produce elements, rather than a container storing all elements upfront by default. A stream object is **consumed once**; after a terminal operation, a fresh stream must be created if you want to run another computation.

## 3. `Stream.generate(Supplier)` — Each Element from a Supplier

Signature:

~~~java
static <T> Stream<T> generate(Supplier<? extends T> s)
~~~

`Supplier<T>` is a functional interface with a single primary method `T get()`, taking no arguments. `Stream.generate` requires a non-null `Supplier`; because it does not receive a previous value as a parameter, it fits sources that are **independent across invocations**: constants, value producers, or pseudo-random data with appropriate requirements.

### 3.1. Generating Constant Values

~~~java
java.util.List<String> events = java.util.stream.Stream
    .generate(() -> "READY")
    .limit(4)
    .collect(java.util.stream.Collectors.toList());
// [READY, READY, READY, READY]
~~~

The input is still **not** a four-element collection. The constant `"READY"` is supplied only when the pipeline requests an element. This is a simple way to write tests with deterministic results.

### 3.2. Why Is `generate` Defined as Unordered?

The Javadoc states `generate` returns an *infinite sequential unordered stream*. **Unordered** means **the API guarantees no encounter order**, not "Java will shuffle elements on every run" nor that the stream immediately becomes parallel.

A `Supplier` returning identical elements can still make observed results appear uniformly ordered, but that is not evidence of an encounter order. If you write a Supplier that increments a counter to assign sequence numbers and rely on `limit` or `findFirst` in a parallel pipeline to pick "exactly the first n numbers," that design is error-prone.

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

java.util.stream.Stream<Integer> sequence =
    java.util.stream.Stream.generate(counter::incrementAndGet);
~~~

This snippet is **syntactically valid** and can illustrate a stateful supplier, but it is **discouraged** for representing an ordered number sequence in production. When a pipeline is parallel, calls may occur from multiple threads; the values and the timing of Supplier calls do not establish an encounter-order contract. If the business logic actually needs a sequence based on prior steps, use `iterate` (or a range stream for finite intervals) instead of relying on a shared counter.

### 3.3. Random Data with `generate`

~~~java
java.util.Random random = new java.util.Random(123);

java.util.List<Integer> samples =
    java.util.stream.Stream.generate(() -> random.nextInt(100))
        .limit(5)
        .collect(java.util.stream.Collectors.toList());
~~~

This is an **illustrative code fragment** showing the API call; no fixed stdout is prescribed because the point is the source mechanism, not promising a value sequence across arbitrary designs/concurrency. `Random` is stateful, so when proper parallel splitting or high volume is needed, consider specialized primitive stream APIs like `Random.ints(...)` and random generator strategies supported by your runtime.

**Security:** `Random` and ordinary pseudo-random generators must not be used for secrets or session tokens. For data requiring cryptographic randomness, use a security-designed API such as `SecureRandom`, while understanding throughput requirements and finite generation. A Stream factory does not make a Supplier cryptographically secure.

### 3.4. Can a Supplier Return null?

An object stream can contain `null` references in valid Java scenarios; generic type `T` **does not automatically establish a non-null contract**. If a Supplier can return null, downstream operations may throw an exception:

~~~java
// Fragment for analysis; not a recommended pattern:
// Stream.generate(() -> (String) null)
//       .limit(1)
//       .map(String::length)
//       .collect(Collectors.toList()); // Can NPE during map.
~~~

In particular, `Optional`-returning terminal operations such as `findFirst`/`findAny` cannot construct an `Optional` holding null; selecting null can result in a `NullPointerException`. If real data can be absent, use an `Optional`/valid-value model or filter with `Objects::nonNull` per the application's contract rather than silently passing null through every operation.

## 4. `Stream.iterate(seed, next)` — Next Element Depends on Previous Element

Signature available since Java 8:

~~~java
static <T> Stream<T> iterate(T seed, UnaryOperator<T> f)
~~~

The source sequentially produces:

~~~text
seed
f(seed)
f(f(seed))
f(f(f(seed)))
...
~~~

Unlike `generate`, `iterate` has a **seed** and a **state-transition rule from the previous value to the next**. The result is an **ordered sequential stream**, so it has an encounter order determined by the successive order of elements.

### 4.1. Natural Number Sequence

~~~java
java.util.List<Integer> numbers =
    java.util.stream.Stream.iterate(0, n -> n + 1)
        .limit(6)
        .collect(java.util.stream.Collectors.toList());
// [0, 1, 2, 3, 4, 5]
~~~

- `seed = 0`: the **first** element is 0, not 1.
- `next = n -> n + 1`: creates the next element.
- `limit(6)`: takes only six elements to terminate the pipeline.
- Without `limit`, this factory conceptually **continues generating** elements rather than stopping automatically upon exceeding some value.

### 4.2. Powers of Two

~~~java
java.util.List<Integer> powers =
    java.util.stream.Stream.iterate(1, n -> n * 2)
        .limit(5)
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 4, 8, 16]
~~~

`iterate` directly expresses "the next value depends on the current value," without needing an external mutable counter. However, with `int`, the sequence can **overflow** if continued long enough. Integer overflow in Java has well-defined wrap-around behavior and does not throw an exception automatically. To enforce numeric bounds, use a bounded predicate, check values before updating, or use another structure like `BigInteger` depending on the problem.

### 4.3. String Sequences and Immutable State

~~~java
java.util.List<String> steps =
    java.util.stream.Stream.iterate("A", s -> s + "A")
        .limit(4)
        .collect(java.util.stream.Collectors.toList());
// [A, AA, AAA, AAAA]
~~~

`String` is immutable so each step produces a new value; the logic does not need to mutate an external list. However, repeated string concatenation can become costly in time/memory for large sequences. Use math or an appropriate data model instead of generating strings of unboundedly growing size.

**Ordered characteristic:** `iterate` has the natural order of the sequence; however, if you deliberately append `unordered()` downstream or use a terminal that ignores encounter order, such as `findAny()` in parallel, some ordering guarantees at the end of the pipeline can change per API rules.

## 5. `Stream.iterate(seed, hasNext, next)` — Java 9+ Overload

Starting in **Java 9**, Java added a conditional overload:

~~~java
static <T> Stream<T> iterate(
    T seed,
    Predicate<? super T> hasNext,
    UnaryOperator<T> next
)
~~~

Its behavior mirrors a `for` loop:

~~~java
for (T value = seed;
     hasNext.test(value);
     value = next.apply(value)) {
    // use value
}
~~~

**Important rules:**

1. `hasNext` is tested against **seed before seed is emitted**. If immediately false, the stream is empty.
2. When true, the current value is emitted, and then `next` can be applied to prepare the next candidate when traversal requests it.
3. If `hasNext` is false for a candidate, that candidate is **not** part of the stream.
4. The condition guarantees a finite stream only if on the actual sequence it **eventually becomes false**. Writing a predicate that is always true still creates a potentially infinite stream.

### 5.1. Bounded Finite Sequence

~~~java
java.util.List<Integer> values =
    java.util.stream.Stream.iterate(1, n -> n <= 10, n -> n + 3)
        .collect(java.util.stream.Collectors.toList());
// [1, 4, 7, 10]
~~~

Trace:

~~~text
current=1   hasNext? true   -> emit 1    -> next=4
current=4   hasNext? true   -> emit 4    -> next=7
current=7   hasNext? true   -> emit 7    -> next=10
current=10  hasNext? true   -> emit 10   -> next=13
current=13  hasNext? false  -> STOP (13 is not emitted)
~~~

No `limit` is needed because the predicate has a clear stopping point and does not overflow within this range.

### 5.2. Seed Fails the Condition

~~~java
java.util.List<Integer> empty =
    java.util.stream.Stream.iterate(11, n -> n <= 10, n -> n + 3)
        .collect(java.util.stream.Collectors.toList());
// []
~~~

Because `hasNext.test(11) == false`, the stream is empty. Do not accidentally assume `seed` is **always** the first element of the three-argument overload: that holds for the two-argument overload, not when the predicate initially evaluates to false.

### 5.3. "Until" Differs from "Including the Stop Value"

~~~java
java.util.List<Integer> belowFive =
    java.util.stream.Stream.iterate(0, n -> n < 5, n -> n + 2)
        .collect(java.util.stream.Collectors.toList());
// [0, 2, 4]
~~~

Value 6 does not appear because the predicate is checked before emission. This is traversal with an **end-exclusive condition**, similar to `for (int i = 0; i < 5; i += 2)`.

Do not confuse `iterate(seed, hasNext, next)` with `Stream.iterate(seed, next).filter(hasNext)`: `filter` only discards non-matching elements and **does not cause the source to stop**. With an infinite source, collecting after filter can still run forever.

### 5.4. Using `BigInteger` to Avoid Integer Overflow

~~~java
java.math.BigInteger maximum = new java.math.BigInteger("1000");

java.util.List<java.math.BigInteger> values =
    java.util.stream.Stream.iterate(
        java.math.BigInteger.ONE,
        n -> n.compareTo(maximum) <= 0,
        n -> n.multiply(java.math.BigInteger.valueOf(2)))
    .collect(java.util.stream.Collectors.toList());
// [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
~~~

`BigInteger` improves numeric safety for sequences exceeding primitive ranges, though you must still bound step counts and memory. The example stops once the next value exceeds 1000.

**Version compatibility:** Code using the three-argument overload **does not compile with `--release 8`**. If you need source/binary support for Java 8 environments, use the two-argument overload combined with `limit` when step count is known upfront, or another suitable source design; do not mislabel this API as a Java 8 feature.

## 6. Brief Comparison: Which Source to Choose?

| Criterion | `generate(supplier)` | `iterate(seed, next)` | `iterate(seed, hasNext, next)` |
| --- | --- | --- | --- |
| Available since Java | 8 | 8 | **9** |
| Primary inputs | `Supplier<T>` | `seed` + `UnaryOperator<T>` | `seed` + `Predicate<T>` + `UnaryOperator<T>` |
| Value generation rule | Calls `get()` when needed | Computes next from previous element | Like iterate, but checks condition before emitting |
| Source encounter order | **Unordered** | **Ordered** | **Ordered** |
| Initial execution mode | Sequential | Sequential | Sequential |
| Default length | Potentially infinite | Potentially infinite | Finite if predicate terminates |
| When bounding is needed | `limit(n)` or conditional terminal | `limit(n)` or conditional terminal | Terminating predicate, or add protective `limit(n)` |
| Best suited for | Independent values, constants, data suppliers | Recurrence sequences based on prior step | Recurrence sequences with a stop condition |
| Common risks | Shared-state Supplier, unordered parallel | Overflow, unbounded recursion | Non-terminating predicate, overflow, side effects in predicate/next |

**Worth emphasizing:** All three factories return an **initially sequential stream**, which does not mean processing will never run in parallel: a downstream pipeline can call `parallel()`. In applications requiring predictable output, proactively design encounter order, length, and the purity of behavioral parameters.

## 7. Truncating Infinite Sources: `limit` and Short-Circuiting Terminals

### 7.1. Limiting Count with `limit(n)`

~~~java
java.util.List<Integer> firstFour =
    java.util.stream.Stream.iterate(100, n -> n + 10)
        .limit(4)
        .collect(java.util.stream.Collectors.toList());
// [100, 110, 120, 130]
~~~

`limit(maxSize)` is a **stateful + short-circuiting** intermediate operation allowing at most the specified number of elements through. `limit(0)` returns an empty stream, and `limit(-1)` throws `IllegalArgumentException`. For a finite source with fewer than `n` elements, the result contains only the elements actually present. `limit` does not enable every upstream source to terminate: a stage like `sorted()` placed **before limit** on an unbounded source may require all input before emitting a single element.

### 7.2. Short-Circuiting Terminals

~~~java
boolean hasTen =
    java.util.stream.Stream.iterate(0, n -> n + 1)
        .anyMatch(n -> n == 10);
// true
~~~

`anyMatch` can stop after encountering element 10. However, if the condition is **never** satisfied on an infinite source — such as `n < 0` on a non-negative sequence generated without overflowing in a practical timeframe — the terminal can still fail to terminate. Thus "having `anyMatch`" only means **capable** of stopping, not a guarantee of always being finite.

~~~java
java.util.Optional<String> first =
    java.util.stream.Stream.generate(() -> "ready")
        .findAny();
// Optional[ready]
~~~

`findAny` is a terminal that can stop once an element is available; because `generate` is unordered, there is **no** promise of "the first element by business sequence" when Supplier calls produce varying values.

### 7.3. Stage Order Determines Termination

~~~java
// Can complete, because it takes five values first then sorts:
java.util.List<Integer> ok =
    java.util.stream.Stream.iterate(0, n -> n + 1)
        .limit(5)
        .sorted(java.util.Comparator.reverseOrder())
        .collect(java.util.stream.Collectors.toList());
// [4, 3, 2, 1, 0]
~~~

~~~java
// DO NOT RUN with an infinite source:
// Stream.iterate(0, n -> n + 1)
//     .sorted()
//     .limit(5)
//     .collect(Collectors.toList());
~~~

In the second example, `sorted()` requires the entire source to sort everything and cannot complete on an unbounded sequence. `limit(5)` placed afterward cannot rescue an already blocked stage.

### 7.4. Infinite Stream + `count`

~~~java
// DO NOT RUN:
// Stream.generate(() -> 1).count();
// Stream.iterate(0, n -> n + 1).collect(Collectors.toList());
~~~

`count()` or `collect(toList())` on an unbounded source without an operation ensuring finiteness can consume unbounded time/resources. `Stream.generate` or `iterate` **does not provide built-in timeouts or cancellation**. When running in server systems, enforce count/time limits at an appropriate orchestration layer and verify cancellation/resource cleanup.

## 8. A `generate` Source Is Not a Synchronized Stateful Loop

A `Supplier` with side effects easily misleads learners into thinking the stream always calls it in exact order:

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger(1);

java.util.List<Integer> sample =
    java.util.stream.Stream.generate(counter::getAndIncrement)
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
~~~

With **sequential** traversal like this snippet, the result is typically `[1, 2, 3]`. However, this is only an **illustration to show that Supplier is called on demand**, not a pattern to pick as a business contract in parallel pipelines. `AtomicInteger` guarantees counter atomicity; it **does not** create encounter order for `generate` or guarantee how many times Supplier is invoked across every pipeline.

To produce 1,2,3 with clear ordering:

~~~java
java.util.List<Integer> safer =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 3]
~~~

For ordinary finite number sequences, **`IntStream.range(1, 4)` is even better**:

~~~java
java.util.List<Integer> range =
    java.util.stream.IntStream.range(1, 4)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 3]
~~~

`range` directly conveys start-inclusive/end-exclusive interval semantics, avoids boxing when an object stream is unnecessary, and suits splitting/parallel processing better than using `iterate` to mimic a simple for-loop.

### Should You Use Mutable State Inside `next`?

~~~java
// Do not implement a sequence relying on state from an external mutable variable:
// int[] shared = {0};
// Stream.iterate(0, previous -> ++shared[0]);
~~~

`iterate` already supplies the `previous` value, so express the state transition using **the lambda's input**:

~~~java
java.util.stream.Stream.iterate(0, previous -> previous + 1)
~~~

If state has multiple fields, use an immutable object (a record in modern Java, an immutable class in Java 8+) for seed/next; avoid mutating a seed shared across multiple places.

## 9. Primitive Streams: `IntStream.iterate` and `IntStream.generate`

When processing large numbers of primitives, `Stream<Integer>` creates wrapper objects in many cases. Java also provides:

- `IntStream.generate(IntSupplier)`;
- `IntStream.iterate(int seed, IntUnaryOperator next)`;
- `IntStream.iterate(int seed, IntPredicate hasNext, IntUnaryOperator next)` since Java 9+;
- Analogous versions for `LongStream` and `DoubleStream`.

~~~java
int sum =
    java.util.stream.IntStream.iterate(1, n -> n + 1)
        .limit(5)
        .sum();
// 15
~~~

~~~java
// Java 9+ (same result, no limit needed):
int sum =
    java.util.stream.IntStream.iterate(1, n -> n <= 5, n -> n + 1)
        .sum();
// 15
~~~

These snippets are independent; **do not** place both `int sum` declarations in the same scope. Choose primitive streams when reducing boxing/unboxing and using terminals like `sum`, `average`, `summaryStatistics`; this does not mean primitive streams are automatically safe from overflow. For `int sum` exceeding `Integer.MAX_VALUE`, appropriate numeric design is still required.

`IntStream.range` or `rangeClosed` is usually clearer and more efficient than `iterate` for **finite step-1 integer intervals**:

~~~java
int sum = java.util.stream.IntStream.rangeClosed(1, 5).sum();
// 15
~~~

Do not force every sequence into generate/iterate when a simpler factory expresses the exact contract.

## 10. Complete Java 17+ Example: Both generate and the Two Forms of iterate

Create UTF-8 file **`StreamFactoriesDemo.java`**. Use a project-supported JDK 17 or newer; no external dependencies are required. The program includes one part illustrating side effects with `AtomicInteger` **solely to observe lazy evaluation in a sequential pipeline**, not as a suggestion to use a counter as business state.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public final class StreamFactoriesDemo {
    public static void main(String[] args) {
        List<String> repeated = Stream.generate(() -> "ping")
            .limit(3)
            .collect(Collectors.toList());
        System.out.println("generate: " + repeated);

        List<Integer> doubled = Stream.iterate(1, n -> n * 2)
            .limit(5)
            .collect(Collectors.toList());
        System.out.println("iterate-two: " + doubled);

        List<Integer> bounded =
            Stream.iterate(1, n -> n <= 10, n -> n + 3)
                .collect(Collectors.toList());
        System.out.println("iterate-three: " + bounded);

        List<Integer> empty =
            Stream.iterate(11, n -> n <= 10, n -> n + 3)
                .collect(Collectors.toList());
        System.out.println("empty-seed: " + empty);

        AtomicInteger calls = new AtomicInteger();
        Stream<Integer> lazy = Stream.generate(() -> {
            calls.incrementAndGet();
            return 7;
        });
        System.out.println("before: " + calls.get());

        List<Integer> values = lazy.limit(2)
            .collect(Collectors.toList());
        System.out.println("values: " + values);
        System.out.println("after: " + calls.get());

        int sum = IntStream.iterate(1, n -> n <= 5, n -> n + 1)
            .sum();
        System.out.println("primitive-sum: " + sum);

        boolean found = Stream.iterate(0, n -> n + 1)
            .anyMatch(n -> n == 4);
        System.out.println("anyMatch: " + found);
    }
}
~~~

Compile and run:

~~~text
javac --release 17 -encoding UTF-8 StreamFactoriesDemo.java
java StreamFactoriesDemo
~~~

**Exact stdout — 9 lines:**

~~~text
generate: [ping, ping, ping]
iterate-two: [1, 2, 4, 8, 16]
iterate-three: [1, 4, 7, 10]
empty-seed: []
before: 0
values: [7, 7]
after: 2
primitive-sum: 15
anyMatch: true
~~~

Explanation:

1. `generate` is bounded by `limit(3)` so it creates a list of three `"ping"` strings.
2. `iterate(seed, next)` includes seed 1 and doubles successively; `limit(5)` keeps five numbers.
3. The three-argument overload checks `n <= 10` before each emission, so the sequence contains 1,4,7,10 and excludes 13.
4. Seed 11 fails the condition, yielding an empty stream.
5. Before the terminal operation, the supplier has not needed to run, so `calls` remains 0; after `collect` on this sequential `generate` source for two values of 7, the supplier was called twice in this specific pipeline.
6. Finite `IntStream.iterate` with a predicate yields the sum 1+2+3+4+5 = 15.
7. `anyMatch` finds 4 on the ordered iterate stream and can terminate without consuming an infinite source.

### How to Run on Java 8?

The main sample uses the **three-argument overload added in Java 9**, so it is incompatible with `javac --release 8` as written. If you need a standalone Java 8 example, create a separate file:

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class StreamJava8Demo {
    public static void main(String[] args) {
        List<Integer> numbers = Stream.iterate(1, n -> n + 3)
            .limit(4)
            .collect(Collectors.toList());

        List<String> labels = Stream.generate(() -> "ready")
            .limit(2)
            .collect(Collectors.toList());

        System.out.println(numbers);
        System.out.println(labels);
    }
}
~~~

~~~text
javac --release 8 -encoding UTF-8 StreamJava8Demo.java
java StreamJava8Demo
~~~

Output:

~~~text
[1, 4, 7, 10]
[ready, ready]
~~~

**Important comparison:** `limit(4)` says "take four elements," whereas the predicate `n <= 10` says "continue while the value satisfies the condition." Both give the same output in this small example, but **they are not equivalent for all inputs**. Choose according to the real requirement; do not replace a predicate with an assumed limit if the step count is not known upfront.

## 11. Source Ordering, Parallel Execution, and Guarantees You Should Not Infer

### 11.1. Initially Sequential Does Not Mean Ordered

`generate` is specified as **sequential unordered**; `iterate` is **sequential ordered**. The two adjectives describe **two orthogonal axes**:

- *Sequential/parallel* refers to execution mode and how the pipeline can process work.
- *Ordered/unordered* refers to encounter order that the pipeline is obligated to respect.

An unordered stream can still be traversed sequentially. An ordered stream can be processed in parallel; in that case, terminals like `forEach` do not guarantee action order, while `forEachOrdered` respects order if the stream has an encounter order.

### 11.2. `parallel()` Does Not Make a Supplier Thread-Safe

~~~java
// Do not use to generate an ordered increasing sequence in production:
// AtomicInteger counter = new AtomicInteger();
// Stream.generate(counter::incrementAndGet)
//       .parallel()
//       .limit(10)
//       .collect(Collectors.toList());
~~~

`AtomicInteger` protects the increment itself, but which values are kept when the pipeline is parallel/unordered and how many times the Supplier is invoked should not be treated as an API contract. If an ordered range is needed, `IntStream.range` is usually suitable; if a sequence depends on the previous element, `iterate` expresses the right meaning though **it does not guarantee parallel execution will be fast**.

### 11.3. `iterate` Has a Dependency Chain

In `iterate(seed, next)`, element `n+1` depends on element `n`, so arbitrary distant elements cannot be computed independently without stepping through the state transition. This can limit parallel splitting. The Javadoc specifies relevant *happens-before* relationships between successive applications of the function/predicate; execution may still occur on different threads. Therefore, **do not** rely on stateful side effects inside `next` for business synchronization.

Finite datasets representing integer intervals usually have better factories for parallelization, such as `IntStream.range`, `LongStream.range`, or a `Spliterator` designed with explicit characteristics, rather than forcing `iterate` to do everything.

### 11.4. `findFirst`, `findAny`, and `generate` Sources

With an ordered `iterate` source, `findFirst` returns the first element if present; with an **unordered** `generate` source, "first by business sequence" is not confirmed by the API. `findAny` can take any matching element and is useful for parallel processing when business logic does not require order.

Do not write unit tests expecting a stream generated by a shared mutable supplier to always return 1 from `findFirst` or `findAny` in every execution mode. Test with a **pure/deterministic** supplier or dedicated data assertions when correctness matters.

## 12. Stopping Streams, Cancellation, and External Resources

### 12.1. Why Does "Infinite" Only Mean the Source Has No Natural End?

`Stream.generate` and `Stream.iterate(seed,next)` are modeled as *infinite*: they can keep supplying elements on demand. However, actual execution can stop due to:

- A short-circuiting operation;
- An exception thrown by Supplier/UnaryOperator;
- Thread cancellation/system policy;
- Resource exhaustion;
- Process termination.

Error conditions **do not turn a source into a finite stream with a clean termination contract**. In a server, do not rely on "hoping an exception stops it" in place of explicit bounds design.

### 12.2. `limit` Bounds Element Count, Not Timeout

~~~java
java.util.List<String> result = java.util.stream.Stream
    .generate(() -> slowExternalCall())
    .limit(10)
    .collect(java.util.stream.Collectors.toList());
~~~

This is an **illustrative fragment**, not standalone runnable code because `slowExternalCall()` is undefined. `limit(10)` does not guarantee execution time: if the Supplier hangs on the first call or runs slowly, the pipeline can still wait for a very long time.

When a Supplier reads external resources such as files, network, or databases, prefer streaming APIs with explicit lifecycle and cancellation management; if building a custom source, close resources in `try-with-resources`/`onClose` or appropriate lifecycle logic. **Do not assume** short-circuiting or terminal operations automatically close external resources. `Stream.onClose` only registers a close handler; the application must still actually call `close()` when needed.

### 12.3. Avoid Materializing Unbounded Data

~~~java
// DO NOT RUN:
java.util.stream.Stream.generate(() -> "X")
    .collect(java.util.stream.Collectors.toList());
~~~

There is no output bound. Even if each string is one character, the list cannot be contractually finite and risks running out of memory. If the true goal is writing lines continuously, use a processing system with backpressure/cancellation/lifecycle rather than collecting into an unbounded `List`.

### 12.4. Overflow in Conditions

~~~java
// Wrong if you want to reliably stop at a very large value:
// Stream.iterate(1, n -> n > 0, n -> n * 2)
~~~

With `Integer`, repeated doubling can eventually overflow into negative/0 and cause the predicate to stop, but that **is not** a numeric bound you should rely on as a contract. Conversely, many `next` functions can cycle through states so the predicate **never becomes false**. Analyze the relationship between state, transition, and termination using maximal/boundary inputs.

### 12.5. Null from seed/next

`iterate` uses reference type `T` and can encounter null if seed/next returns null; that is not an implicit "end of stream" signal interpreted by the two-argument method. The predicate overload can implement corresponding stop logic, but you must still manage null evaluation and valid exceptions.

If data uses sentinels or nullable values, write an explicit state holder/`Optional` contract or an appropriate iterator/spliterator rather than expecting `Stream.iterate` to stop when next returns null. A terminal like `findFirst` on null can throw `NullPointerException`, so accepting nulls must be a tested decision.

## 13. Choosing Solutions Based on Real Needs

| Need | Suggested source | Reason |
| --- | --- | --- |
| Repeat a constant finitely N times | `Stream.generate(() -> constant).limit(N)` | Short, accurate, easy to test |
| Sequence depending on previous element | `Stream.iterate(seed, next)` with bound | Clear step-by-step recurrence model |
| Sequence with a value-based stop condition | `Stream.iterate(seed, hasNext, next)` Java 9+ | Predicate expresses stopping bound |
| Finite `int` interval | `IntStream.range`/`rangeClosed` | No boxing, clear interval semantics |
| Finite random number sequence | `Random.ints(...)`/supported random generator factories | Built-in count and range APIs |
| Data in a `List` | `list.stream()` | Preserves collection/order semantics |
| Data from a file | `Files.lines` with `try-with-resources` | Clear I/O resource management |
| Complex state recurrence | `iterate` with immutable state if suitable | Avoids shared mutable state, easy to verify termination |
| Continuous network items | Reactive/streaming API with backpressure and lifecycle | Stream factories do not provide backpressure/cancellation |
| Need only one matching element | `anyMatch`/`findFirst` on a controlled source | Short-circuits if satisfied; protective bound may still be needed |

Do not build a complex abstraction just to replace a simple loop. `for`/`while` remains a clear choice when logic requires mutation, early break, specific resource control, or depends on side-effect ordering details that the Stream API does not commit to.

## 14. Common Mistakes

### 14.1. "`generate` automatically has ordering like `iterate`"

**False.** `generate` is specified as **unordered**, whereas `iterate` is specified as **ordered**. Supplier output may look sequential in sequential mode, but **do not treat that as an encounter-order contract**.

### 14.2. "`generate` and `iterate` compute everything immediately upon invocation"

**False.** The factories create lazy source descriptions. However, an unbounded terminal operation can subsequently try to pull the entire infinite source.

### 14.3. "Having `limit` anywhere in the pipeline is always safe"

**False.** A stateful stage such as `sorted` placed before `limit` may still require the entire source. You must analyze **operation order** carefully.

### 14.4. "`filter(n -> n <= 10)` is equivalent to iterate with hasNext"

**False.** `filter` does not tell the source to stop when the condition becomes false; it merely drops non-matching elements. `iterate(seed, hasNext, next)` **stops the source** as soon as the predicate is false for the next candidate. On an infinite stream where no more elements pass the filter, a downstream collect can run forever.

### 14.5. "Seed is always emitted"

The two-argument overload starts with seed; the **three-argument** overload can be empty if `hasNext(seed) == false`. Always write an empty-seed test.

### 14.6. "Java 8 has the three-argument overload"

**False.** `Stream.iterate(seed, hasNext, next)` exists **since Java 9**. Code targeting `--release 8` must use the two-argument overload or another design; to learn the newer API, compile with `--release 17` or a project-supported release.

### 14.7. "Stream.generate(counter::incrementAndGet) is equivalent to an iterate sequence"

Counter is mutable state external to the Supplier; `generate` has no encounter order. `iterate` depends on the previous element and creates an ordered source. Parallelizing a counter does not guarantee sequence semantics.

### 14.8. "`count()` always calls Supplier exactly n times"

`count` is a terminal operation, but the optimizer may elide stages when the result can be derived from source metadata; do not treat side-effect invocation counts in `peek`/mapper as a general contract. With an unbounded, un-truncated generate source, `count` cannot have a valid finite result — do not run it.

### 14.9. "Parallel always speeds up iterate"

Uncertain. `iterate` has dependencies between elements, so splitting/parallel execution can be inefficient; always benchmark real workloads and check ordering constraints.

### 14.10. "A Supplier returning null means termination"

No such rule exists. `null` is a reference value that can cause downstream errors, not a default termination signal of `Stream.generate` or `Stream.iterate(seed,next)`.

### 14.11. "Just use `collect(toList())` on an unbounded source"

This can lead to non-termination and out-of-memory errors. Compute **output bounds and lifecycle** before materializing.

### 14.12. "An opened stream automatically closes on short-circuit"

Not true for sources holding external resources. Use try-with-resources when the API/source requires closing, and verify close/cancellation in tests.

## 15. Testing: What Must Have Evidence?

Your test suite should verify **results** and **termination conditions** without relying on the thread scheduler or unguaranteed side effects.

| Test case | Expression | Expectation |
| --- | --- | --- |
| Constant generate | `generate(() -> "X").limit(3)` | `[X, X, X]` |
| Sequential iterate | `iterate(1, n -> n*2).limit(4)` | `[1, 2, 4, 8]` |
| Bounded iterate | `iterate(1, n -> n <= 10, n -> n+3)` | `[1, 4, 7, 10]` |
| Invalid seed | `iterate(11, n -> n <= 10, n -> n+3)` | `[]` |
| Zero limit | `generate(() -> "X").limit(0)` | Empty result |
| Negative limit | `generate(() -> "X").limit(-1)` | `IllegalArgumentException` |
| Find on constant generate | `generate(() -> "X").findAny()` | A result `"X"` |
| Finite anyMatch | `iterate(0,n -> n+1).anyMatch(n -> n==4)` | true |
| Java version | Compile bounded iterate with `--release 8` | 3-arg method not supported |
| No duplicate consumption | Call terminal twice on same stream | Invalid; typically `IllegalStateException` |
| Primitive iterate | `IntStream.iterate(1,n -> n <= 5,n -> n+1).sum()` | 15 |
| Stateful supplier in parallel | Generate with counter and expect order | **Do not** assert sequence expectations not guaranteed by contract |

**Testing infinite cases:** Do not put an unbounded pipeline into CI and wait for it to exit on its own. Write tests for pipelines that already have `limit` or a stop condition, use timeouts in the test harness for cases that might hang to protect the runner, and **do not** treat a timeout as a way to produce a passing result.

### JUnit-Oriented Test Example (Fragment)

~~~java
// Inside a @Test method when the project has JUnit configured:
java.util.List<Integer> actual =
    java.util.stream.Stream.iterate(2, n -> n * 2)
        .limit(4)
        .collect(java.util.stream.Collectors.toList());

org.junit.jupiter.api.Assertions.assertEquals(
    java.util.Arrays.asList(2, 4, 8, 16), actual);
~~~

This is **not a standalone Java program**, and JUnit is a test-framework dependency, not included in Java SE. Use a JUnit version maintained and compatible with your project's toolchain; do not force outdated test tools into new applications.

### Checking Against the Decision Table

- Need **computation from the previous element in order**, choose `iterate`.
- Need an **independent Supplier**, choose `generate`.
- Need a **state-based stop condition**, choose **Java 9+ 3-argument** iterate.
- Need only the **first n elements**, place `limit(n)` in the right position.
- Need a **primitive range**, consider `IntStream.range`.
- Want **parallel** or **random**, check semantics/order/thread safety separately before optimizing.

## 16. Practice Exercises with Guided Answers

**Exercise 1 — Generating constants:** Write `Stream.generate(() -> "OK").limit(4)`. Answer when collected: `[OK, OK, OK, OK]`. Explain why a four-element List does not need to be created beforehand.

**Exercise 2 — Even numbers:** Use `Stream.iterate(0, n -> n+2).limit(5)`. Answer `[0, 2, 4, 6, 8]`; seed is emitted first.

**Exercise 3 — Multiples of three:** What does `Stream.iterate(1, n -> n*3).limit(4)` return? Answer `[1, 3, 9, 27]`; explain the overflow risk if unbounded.

**Exercise 4 — Java 9+ bounded sequence:** `Stream.iterate(0, n -> n < 10, n -> n+3)` returns `[0,3,6,9]`. Value 12 is not emitted.

**Exercise 5 — Empty seed:** What does `Stream.iterate(10, n -> n < 10, n -> n+1)` return? Answer: empty stream because the predicate is false at seed.

**Exercise 6 — Comparing semantics:** Try `iterate(0,n->n+1).filter(n->n<5).limit(3)` and `iterate(0,n->n<5,n->n+1).limit(3)` on Java 9+. Both can give `[0,1,2]`, yet only the second has a source-stopping condition; `filter` does not make the whole stream finite.

**Exercise 7 — Non-terminating:** Explain why `generate(() -> 1).collect(toList())` should not be run. Answer: unbounded output can exhaust memory.

**Exercise 8 — Sort and limit:** Why can't `iterate(0,n->n+1).sorted().limit(5)` terminate as expected on an infinite source? Answer: `sorted` blocks before limit receives anything; switch to `limit(5).sorted()` if you want to sort the first five values.

**Exercise 9 — Encounter order:** Write two sentences describing `generate` and `iterate`. Answer: generate is **unordered**, iterate is **ordered**, even though both initially return sequential streams.

**Exercise 10 — Primitive:** Use `IntStream.range(1,6).sum()` and `IntStream.iterate(1,n -> n <= 5,n -> n+1).sum()` to get 15. Explain when range is simpler.

**Exercise 11 — Parallel mutation:** Why shouldn't `Stream.generate(counter::incrementAndGet).parallel().limit(10)` be an API for "the first 10 ordered numbers"? Answer: unordered semantics and counter side effects; atomic only protects updates, not encounter order.

**Exercise 12 — Null data:** If Supplier returns null, why can `findFirst`/`map(String::length)` fail? Answer: null is not an automatic stop sentinel; those operations have contracts disallowing null in those positions.

**Exercise 13 — Versions:** Write a program using bounded iterate and compile with `--release 8`; note that no matching overload exists. Compile with a supported Java 17+ to run properly. Do not misattribute Java 9 features to Java 8.

**Exercise 14 — API design:** Choose sources for three problems: (a) 10 fixed values, (b) Fibonacci sequence, (c) interval 1..10. Suggested answers: generate+limit for (a), iterate with **immutable state** and proper termination for (b), IntStream.rangeClosed for (c).

**Exercise 15 — Resource safety:** Distinguish a pure in-memory Supplier from a Supplier calling a database/network. For the second case, check cancellation, timeout, close, and max requests; `limit` does not replace lifecycle management.

**Success criteria:** You accurately predict the Java output in Section 10, distinguish ordered/unordered from sequential/parallel, explain seed/next/predicate, place `limit` correctly, avoid materializing unbounded sources, and pick appropriate factories for finite sequences.

## 17. Still-Applicable Official Documentation

- **Java SE 26, `java.util.stream.Stream`:** Official Javadoc for `generate(Supplier)`, `iterate(seed,next)`, `iterate(seed,hasNext,next)`, `limit`, `findAny`, `anyMatch`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- **Java SE 26, `java.util.stream.IntStream`:** primitive iterate/generate/range overloads: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html
- **Java SE 26, package `java.util.stream`:** lazy pipeline, encounter order, side effects, non-interference, statelessness: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- **Dev.java — Creating Streams:** https://dev.java/learn/api/streams/creating/
- **Java SE 9 Stream API (historical introduction of the three-argument overload):** https://docs.oracle.com/javase/9/docs/api/java/util/stream/Stream.html

**Summary:** `generate` produces elements from a `Supplier` and **does not guarantee encounter order**; `iterate(seed,next)` creates an ordered sequence related to the prior element; `iterate(seed,hasNext,next)` (Java 9+) adds a stop condition. All three are lazy and all require resource-bound management. Choose stream creation based on **the real semantics of the data**, then set appropriate stop conditions and terminals before deploying to production.
