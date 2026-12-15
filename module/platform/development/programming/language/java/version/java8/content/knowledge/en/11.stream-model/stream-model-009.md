# Side Effects and Pipeline Observability Limits in Java Streams

## 1. Learning Objectives

A **Stream pipeline** in Java describes *what result to compute* from a data source rather than specifying an explicit step-by-step loop execution order. This approach enables lazy evaluation, per-element processing as needed, optimizations, and parallel execution. However, it also creates a crucial difference from ordinary loops: **never infer what happens inside a pipeline by observing how many times a side-effecting lambda is invoked**.

In this lesson, a *side effect* means behavior that alters or observes state outside the transformation's return value, such as:

- Writing logs, printing to console, incrementing a counter.
- Writing data to a `List`, `Map`, database, or file.
- Calling an external HTTP API.
- Mutating a mutable object inside the Stream source.
- Updating shared state on another thread.

*Pipeline observability* refers to how much we can trust traces such as `map` invocation counts, line order printed by `peek`, execution threads, or external state to deduce what the Stream did.

You will learn how to:

1. Distinguish Stream sources, intermediate operations, and terminal operations.
2. Explain **lazy evaluation**, **short-circuiting**, and the ability to **elide** (skip) unnecessary stages.
3. Understand why `peek` is often helpful for debugging yet **is not an audit hook, event callback, or reliable counter**.
4. Distinguish *guaranteed output results* from *unguaranteed order/execution counts of behavioral parameters*.
5. Avoid violating **non-interference**, **statelessness**, and thread safety, especially in `parallelStream()`.
6. Replace side-effect accumulation with `collect`, `reduce`, `sum`, `count`, or appropriate control structures.
7. Write tests and logging/metrics mechanisms grounded in actual API contracts rather than a specific JDK implementation detail.

**Special Note — Current Scope:** All foundational Stream mechanisms continue to apply in modern Java. Main examples compile with Java 17+. Whenever an API introduced after Java 8 is used, the lesson notes the version explicitly.

## 2. Model of a Stream Pipeline

A typical pipeline consists of:

~~~java
List<Integer> result = List.of(1, 2, 3, 4, 5).stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toList();
~~~

In this example:

| Component | Expression | Role |
| --- | --- | --- |
| Source | `List.of(...).stream()` | Provides elements |
| Intermediate | `filter(...)` | Keeps elements matching condition |
| Intermediate | `map(...)` | Transforms values |
| Terminal | `toList()` | Produces final result |
| Result | `[4, 16]` | Data contract received by caller |

`List.of` is from Java 9; `Stream.toList()` is from Java 16. On Java 8, equivalent programs might use `Arrays.asList(...)` and `collect(Collectors.toList())`, yet **the returned List types have different contracts**, so do not treat them as identical regarding mutability.

A Stream is a *description of computation*. Creating a Stream or attaching `filter` and `map` **does not automatically iterate through the entire source at the declaration line**. Only when a terminal operation is called is the pipeline evaluated according to that result's needs.

### Example of Laziness

~~~java
AtomicInteger calls = new AtomicInteger();

Stream<Integer> pipeline = Stream.of(1, 2, 3)
        .map(n -> {
            calls.incrementAndGet(); // For observation in this example only.
            return n * n;
        });

System.out.println(calls.get()); // 0

List<Integer> result = pipeline.toList();
System.out.println(result);      // [1, 4, 9]
System.out.println(calls.get()); // 3 in this specific example
~~~

The code requires imports `AtomicInteger`, `Stream`, and `List`, which also appear in the complete program below. Because the `toList()` result must hold the squared numbers, this specific pipeline's mapper is used to construct the result. Before the terminal operation, creating the intermediate stage computes no squares.

**Do not generalize** from `map` being called three times here to a rule that "every mapper in every pipeline definitely runs once per source element." Certain terminal operations can deduce their result without executing some intermediate operations.

## 3. Side Effects Differ from Stream Results

Consider:

~~~java
List<Integer> doubled = numbers.stream()
        .map(n -> n * 2)
        .toList();
~~~

`n -> n * 2` is a value transformation. It neither mutates the source nor updates external state. We can reason about **output values** under the Stream contract.

Conversely:

~~~java
AtomicInteger seen = new AtomicInteger();

long count = numbers.stream()
        .peek(n -> seen.incrementAndGet())
        .count();
~~~

We have two independent things:
- **Official result** of the terminal operation: `count` is the number of elements.
- **Side observation**: `seen` counts how many times `peek` was actually invoked.

The Java Stream API allows optimizations that **skip executing part or all of a pipeline** while preserving the terminal result. Thus **there is no general guarantee** that `seen.get() == count`.

A program may return `count == 4` while `peek` ran zero times if the source size is known and the pipeline does not change element count. This behavior is **explicitly permitted by the `Stream.count()` documentation**, not a bug in Java.

### The Right Mental Model

**The product must be right:** returned data, sums, booleans, selected element sets, or explicit terminal operation effects per specification.

**Intermediate traces are not a contract:** lambda invocation counts, threads executing lambdas, log order per stage, or which elements passed through a `peek` during evaluation.

This is why you should never put business data updates, notifications, or critical audit writes inside `peek` assuming every element will be processed once.

## 4. Lazy Evaluation and the Possibility of No Traversal

The snippet:

~~~java
Stream<String> pipeline = Stream.of("A", "B", "C")
        .peek(System.out::println);
~~~

only **builds a pipeline**. Because there is no terminal operation yet, `A`, `B`, and `C` will normally not print at this point.

When adding:

~~~java
pipeline.forEach(x -> {
    // Terminal action.
});
~~~

the Stream starts being consumed. However, this **does not** mean every type of terminal operation has to run intermediate stages identically.

### Prominent Example: `count()` Size Optimization

~~~java
List<String> items = List.of("A", "B", "C", "D");

long total = items.stream()
        .peek(System.out::println)
        .count();

System.out.println("count=" + total);
~~~

`count` must equal `4`. However, printing four lines from `peek` **is not guaranteed**. With a `List` source of known size and a `peek` stage that does not change element count, a Stream implementation can compute `count` directly from size without traversing or running `peek`.

In modern OpenJDK releases, this case typically prints only:

~~~text
count=4
~~~

This is an **illustrative output of one valid optimization choice**, not a promise that every Java implementation must produce this exact output. If another JDK traverses elements, that can also be valid as long as `count` returns the right result per contract.

**Do not "fix" this by inserting a meaningless stage** to force `peek` to run. If a side effect is truly mandatory, put it in an explicit processing design rather than fighting whether the optimizer skips a stage.

### Why Can `count` Skip `peek` Without Returning the Wrong Result?

The Stream API permits eliding operations **when it can prove the computation result is unchanged**. `peek` only affects external state; it does not turn elements into more or fewer elements. Given a known-size source, terminal `count` needs only that number.

By contrast, with a `filter` whose predicate can reject elements, the output count generally **cannot be computed directly from source size alone**. Still, do not invent a general rule that all predicates must always be called an exact number of times; the specification still permits valid optimizations in concrete contexts.

## 5. `peek()`: Useful for Debugging, Not for Mandatory Logic

`Stream.peek(Consumer)` is an **intermediate operation**. Official documentation describes its primary purpose as **supporting debugging**, such as inspecting elements at a pipeline stage:

~~~java
List<String> names = Stream.of("ann", "bob", "chris")
        .filter(s -> s.length() >= 4)
        .peek(s -> System.out.println("filtered: " + s))
        .map(String::toUpperCase)
        .peek(s -> System.out.println("mapped: " + s))
        .toList();
~~~

This is **illustrative code** with appropriate imports. It helps observe when callbacks run, yet:

- Intermediate `peek` is only called when an element actually passes through that stage.
- Short-circuiting can prevent some elements from reaching `peek`.
- An optimizer can elide the stage if the main result does not need it.
- In a parallel pipeline, actions can run on different threads out of source order.
- Printed logs **do not necessarily reflect completion order or materialization order of the terminal result**.
- Different sources or terminals can change logging behavior.

### Do Not Use `peek` for Critical Business Logic

~~~java
// Risky design: writing to DB inside an intermediate stage.
long count = orders.stream()
        .peek(order -> repository.save(order))
        .count();
~~~

Even when `orders` contains many elements, do not rely on `repository.save` always being called. If output size is known, the optimizer can skip traversing the `peek` stage. Moreover, in parallel execution, unsynchronized DB calls, retries, or mid-stream failures require dedicated contracts.

If the goal is **saving each order**, use an explicit processing flow with proper error handling, transactions, and retry semantics. If the pipeline only needs to **count orders**, keep the stream transformation pure and let `count` do its job.

## 6. Short-Circuiting: Not Every Element Passes Through Every Stage

Several terminal operations can **stop once sufficient information is found**:

- `findFirst()`: returns the first matching element in encounter order of an ordered stream.
- `findAny()`: may return any matching element; useful for parallel execution and does not guarantee it is the first element.
- `anyMatch(predicate)`: returns true as soon as a matching element is found, potentially skipping the rest.
- `allMatch(predicate)`: can stop early when hitting a non-matching element.
- `noneMatch(predicate)`: can stop early when hitting a matching element.

Some intermediate operations also limit how many elements flow downstream:

- `limit(n)`: takes at most `n` elements.
- `takeWhile(predicate)`: takes the matching prefix on an ordered stream (Java 9+).
- `dropWhile(predicate)`: drops the initial matching prefix on an ordered stream (Java 9+).

Example:

~~~java
boolean hasOdd = Stream.of(2, 4, 5, 8)
        .anyMatch(n -> n % 2 != 0);
~~~

The result is `true`. The pipeline **does not need** to inspect `8` to know an odd number exists. If you place `peek(log)` before `anyMatch`, do not assume every number is logged.

### Do Not Rely on "Exactly How Many Times It Was Called"

You may observe a sequential run stop immediately upon seeing `5` with the predicate called three times. Yet never turn **predicate call count** into a business check, especially when switching to parallel streams.

In parallel execution, multiple tasks may already be scheduled and processing other elements before one task yields the short-circuit result. The actual count of elements passing through each callback can vary by schedule, source size, and optimizer.

**The guaranteed contract is the boolean/`Optional` result**, not "exactly three callbacks ran."

## 7. Stateful Intermediate Operations and Observability Limits

Some intermediate operations require information across multiple elements, such as:

- `sorted()` for sorting.
- `distinct()` for deduplicating.
- `limit()`, `skip()` for retaining/dropping part of the sequence.
- `takeWhile()`, `dropWhile()` for prefix handling depending on source and encounter order.

This affects **the order and timing** in which callbacks before/after the stage execute. For example:

~~~java
List<Integer> result = Stream.of(5, 1, 4, 2)
        .sorted()
        .filter(n -> n % 2 == 0)
        .toList();

// result: [2, 4]
~~~

The output can be relied upon. Yet if you place `peek(System.out::println)` before and after `sorted`, inferring an exact execution schedule across all stream implementations from the log lines is unsafe.

With ordered parallel pipelines, stages like `limit` and `skip` can be more expensive because they must preserve encounter order. `unordered()` can relax constraints when business logic **does not require order**, though this alters the contract and is inappropriate if you need "the exact first `n` elements."

### A Stream Is Not a Line-by-Line Chained `for` Loop

A `for` loop normally has an explicit program order per iteration. A Stream describes transformations that can be fused, partitioned, short-circuited, or optimized. Therefore you cannot assume "filter runs across all elements, then map runs across all elements" as a universal rule. What must hold is **result semantics** per specification.

## 8. Non-Interference: Do Not Mutate the Source Inside the Pipeline

**Behavioral parameters** (lambdas, method references, predicates, mappers) normally must be **non-interfering**: do not modify the Stream source while the pipeline is being evaluated, except when the source is designed for concurrent modification and its semantics permit it.

Error-prone example:

~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3, 4));

values.stream()
        .forEach(n -> values.add(n * 10)); // Should not be done.
~~~

This code **modifies the `values` source being traversed**. Behavior may be wrong, throw `ConcurrentModificationException`, or yield unpredictable results. Do not rely on exceptions to catch every violation: fail-fast detection is **best effort**, not a complete guarantee.

Some concurrent sources like `ConcurrentHashMap` are designed for concurrent access/modification and have a characteristic spliterator, yet that **does not** make arbitrary collection mutation safe for every Stream source.

### Right Approach: Create a Separate Result Collection

~~~java
List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> extended = values.stream()
        .map(n -> n * 10)
        .toList();

// values:   [1, 2, 3, 4]
// extended: [10, 20, 30, 40]
~~~

The mapping produces new values without mutating the source. This design is easy to reason about, easy to test, and parallelizes better.

### Beware of Element Mutation

Not directly modifying the `List` does not mean there are no side effects. For example, `map(user -> { user.setActive(true); return user; })` mutates **objects in the source**, causing observable effects elsewhere. If multiple threads share those objects or callbacks depend on mutable state, the pipeline can lose statelessness.

When entity state must be updated, define mutation and transaction boundaries explicitly. Do not default to `map` just because it can return the mutated object.

## 9. Statelessness: Do Not Let Results Depend on Shared Mutable State

Example using a counter inside a mapper:

~~~java
AtomicInteger nextId = new AtomicInteger();

List<String> labeled = source.parallelStream()
        .map(s -> nextId.incrementAndGet() + ":" + s)
        .toList();
~~~

`AtomicInteger` protects counter increments from data races, yet **does not guarantee the first element in encounter order gets ID 1 and the second gets ID 2**, because tasks can run in any order.

This illustrates two separate issues:

1. **Thread safety**: can increments suffer lost updates?
2. **Mapping determinism**: are assigned IDs stable with respect to encounter order?

An atomic counter addresses issue 1, yet **does not solve issue 2**. If business semantics require indices in order, generate indices using a method that guarantees the index-to-element relationship, such as iterating by index over a `List` or deliberate sequential processing.

### Stateful Predicates Cause Unstable Results

~~~java
Set<Integer> seen = Collections.synchronizedSet(new HashSet<>());

List<Integer> result = source.parallelStream()
        .filter(seen::add)
        .toList();
~~~

Even though the `Set` is synchronized, **which element is examined first** still depends on scheduling. For duplicate elements carrying extra data, representative selection can be unstable. Do not assume locking a `Set` suffices to turn a stateful predicate into a Stream-contract-compliant transformation.

If the goal is distinct values, use `distinct()`; if you must pick a representative by an explicit business rule, use collectors, grouping, or a deterministic algorithm.

## 10. Parallel Streams: Ordered Results Do Not Mean Ordered Callback Execution

A stream may have an **encounter order** originating from a `List`, array, or ordered range. Example:

~~~java
List<Integer> result = IntStream.rangeClosed(1, 5)
        .parallel()
        .map(n -> n * n)
        .boxed()
        .toList();
~~~

Result in encounter order:

~~~text
[1, 4, 9, 16, 25]
~~~

Yet **there is no promise** that the mapper ran in order `1,2,3,4,5` or on a single thread. It can execute in chunks on multiple worker threads, after which the terminal operation combines results in the required order.

Consequently:

- `toList()` output is deterministic for an ordered source + appropriate transformations.
- `peek(System.out::println)` inside a parallel stage may print out of encounter order.
- `map(n -> { log(n); return ...; })` does not guarantee log order matches result order.
- One element may pass through callbacks/stages on different threads depending on how the implementation structures the pipeline.
- Seeing a result at position three **does not prove** the callback producing it was the third callback invoked.

### No Guarantee on Visibility of Arbitrary Side Effects

The `java.util.stream` package documentation states that, unless specified otherwise, there is no general guarantee on **visibility of side effects across threads**, which thread executes stages for the same element, or whether behavioral parameters are always invoked.

If two callbacks read/write a mutable variable without synchronization, they can create a data race. Never conclude a design is safe just because "the printed output on my machine looked fine."

## 11. `forEach` and `forEachOrdered`: Where Are They Alike, Where Do They Differ?

`forEach(action)` and `forEachOrdered(action)` are **terminal operations** that execute actions to produce side effects. Per Stream documentation, these have explicit commitments to execute actions, unlike intermediate operations that can be elided.

### `forEach`

~~~java
List.of("A", "B", "C")
        .parallelStream()
        .forEach(System.out::println);
~~~

It performs the action for each stream element processed by the terminal, yet **does not guarantee action order** on parallel streams. Lines can print out of A, B, C order.

### `forEachOrdered`

~~~java
List.of("A", "B", "C")
        .parallelStream()
        .forEachOrdered(System.out::println);
~~~

With an ordered source like `List`, `forEachOrdered` runs the terminal action **in encounter order**. Thus we expect the three-line sequence:

~~~text
A
B
C
~~~

However, **do not infer** that the entire upstream pipeline runs sequentially A, then B, then C. `forEachOrdered` guarantees **terminal action** ordering, not a global thread/scheduling rule for every preceding `map`/`filter`/`peek`.

Per the Javadoc, the action executed on one element **happens-before** the action on the next element in encounter order; yet actions on different elements can still run on different threads. If you need parallel computation followed by ordered updates to an external resource, weigh performance and external system contracts rather than assuming `forEachOrdered` handles transactions/retries automatically.

### No Exactly-Once Delivery Guarantee for External Systems

A terminal `forEach` writing to a DB may fail on an element midway through. The Stream API provides no distributed transactions, retry semantics, or exactly-once delivery if the process stops or partial side effects already occurred.

If writing data is business-critical, you need transaction boundaries, idempotency keys, error handling, and retry mechanisms in application design. Do not jump from "the terminal action will be called" to "every side effect committed exactly once in all scenarios."

## 12. Collecting Data with `collect`/`toList` Instead of Side-Effect `forEach`

A common anti-pattern:

~~~java
List<Integer> output = new ArrayList<>();

source.parallelStream()
        .filter(n -> n % 2 == 0)
        .forEach(output::add);
~~~

`ArrayList` is not safe for multiple tasks adding elements concurrently. Lost updates, corrupt data, or exceptions can occur, and insertion order is not guaranteed by `forEach`.

### Appropriate Stream Usage

~~~java
List<Integer> output = source.parallelStream()
        .filter(n -> n % 2 == 0)
        .toList();
~~~

The `toList()` terminal coordinates result creation per the Stream contract. With an ordered source and order-preserving operations, element order in the result matches encounter order.

**Do not equate mutability:**
- `Stream.toList()` (Java 16+) returns an **unmodifiable List**. You cannot call `add` on the result.
- `collect(Collectors.toList())` creates a List, yet the specification **makes no guarantee of implementation type, mutability, serializability, or thread safety**.
- If you truly need a modifiable `ArrayList`, use `collect(Collectors.toCollection(ArrayList::new))`.

Example:

~~~java
ArrayList<Integer> modifiable = source.stream()
        .filter(n -> n % 2 == 0)
        .collect(Collectors.toCollection(ArrayList::new));

modifiable.add(100);
~~~

The code above is illustrative, assuming `source` is an integer collection. The collection is created and accumulated **through a collector** rather than having external lambdas concurrently mutate a `List`.

## 13. `reduce`, `sum`, `count`, and Grouping: Output Is the Contract

When you need a sum, do not create a shared mutable variable and update it inside `map` or `peek`:

~~~java
// Risky design if executed in parallel.
int[] total = {0};
numbers.parallelStream()
        .forEach(n -> total[0] += n);
~~~

Incrementing `total[0]` from multiple threads without synchronization causes a data race.

Right way:

~~~java
int total = numbers.stream()
        .mapToInt(Integer::intValue)
        .sum();
~~~

Or, for appropriate values:

~~~java
int total = numbers.stream()
        .reduce(0, Integer::sum);
~~~

`reduce` requires an **associative** combining operator and a matching identity to work properly with parallel execution. Subtraction or order-dependent operations are usually unsuitable as accumulators for parallel reduction if they break the contract.

A grouping example without client-side effects:

~~~java
Map<Boolean, List<Integer>> groups = numbers.stream()
        .collect(Collectors.partitioningBy(n -> n % 2 == 0));
~~~

There is no need to manually create a `HashMap` and update it inside `peek`. Terminal `collect` provides suitable accumulation/combining mechanics, provided you still use a contract-compliant collector.

**Do not assert that Maps from grouping/partitioning always have a desired iteration order** if the API makes no such promise. If output needs a specific presentation order, sort/query by key or pick an appropriate collector/map.

## 14. Multiple Stream Passes: Observation and Invalid Reuse

A Stream is normally a **single-use abstraction**. Once a terminal operation consumes the stream, you cannot reuse that pipeline for another terminal:

~~~java
Stream<Integer> stream = Stream.of(1, 2, 3);
long count = stream.count();

// Wrong: same stream already consumed.
// List<Integer> values = stream.toList();
~~~

The Java Stream API may detect reuse and throw `IllegalStateException`; never write code relying on reuse even if an implementation fails to detect it in a special case.

If two results are needed:
- Create **two fresh Streams** from a safely re-traversable source.
- Or use a collector/`summaryStatistics` depending on the goal.
- Or materialize data once into a collection and compute further from there.

Never rely on `peek` during the first pass as a data source for a later pass.

### Dangerous Debugging Habit

~~~java
Stream<Order> s = orders.stream();
System.out.println(s.count());
s.forEach(this::processOrder); // Invalid: stream reuse.
~~~

The fix is **not** trying to reset the Stream; use a new `orders.stream()` each time if the source can be traversed again, or process in one pass if data is costly or non-replayable. This is a modern Stream boundary, not an obsolete Java 8 quirk.

## 15. Side Effects and Resource Handling Outside Streams

A Stream can be created from a file or channel:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long nonBlank = lines.filter(s -> !s.isBlank()).count();
    System.out.println(nonBlank);
}
~~~

This is an **illustrative snippet** with `path` of type `Path` and the caller handling `IOException`. `Files.lines` is from Java 8; `String.isBlank()` is from Java 11. File-reading streams may require closing I/O resources.

Key points:

- Stream sources are read **lazily** when the terminal operation needs data.
- `Files.lines(...)` returns a stream holding resources that must be closed when finished; use `try-with-resources`.
- Terminal operations like `count()` **do not automatically replace** the `close()` required by the resource contract.
- `onClose(action)` registers a handler to run **when the Stream is closed**, not a callback "guaranteed to run after every terminal operation" even if the caller forgets to close.
- If the pipeline short-circuits, data actually read may be less than the whole file; resources still need closing even then.

Do not use `peek` as a mechanism to auto-close files or release transactions. Resources require explicit, exception-safe lifetime management.

## 16. What Is Actually Observable in Production?

### A. Consumed Results

You can log/test **after the terminal operation**:

~~~java
List<String> output = input.stream()
        .filter(Objects::nonNull)
        .map(String::strip)
        .toList();

logger.info("Created {} elements", output.size());
~~~

This is **illustrative code** with logger, input, and imports provided by the project. It measures **the size of the materialized result** rather than counting `peek` invocations. `String.strip` is from Java 11.

### B. Operational Cost

To measure query/pipeline duration, measure around the **terminal operation**, not just creating the intermediate stream:

~~~java
long start = System.nanoTime();

List<Integer> output = input.stream()
        .map(this::convert)
        .toList();

long elapsedNanos = System.nanoTime() - start;
~~~

This is illustrative code inside a class with suitable `input` and `convert`. `System.nanoTime()` measures elapsed intervals, not wall-clock timestamps. Timing only `input.stream().map(...)` misses most of the work performed by the terminal operation.

### C. Counting Specific Operations

If the goal is knowing exactly how many **output records** were successfully created, count from the produced output or use an appropriate terminal operation. If the goal is measuring each outbound **I/O request**, instrument at the **API actually sending the request** with metrics having clear semantics, rather than inferring backward from `peek`.

### D. Auditing and Transactions

If an audit log must be recorded only after data commits, place instrumentation at the transaction boundary or use framework-supported audit mechanisms. Calling code inside `map` or `forEach` does not prove a transaction committed, especially if an exception happens on a later element.

## 17. Complete Java 17+ Program with Deterministic Stdout

This program illustrates laziness, results of pure transformations, short-circuiting at the **logical result** level, parallel results preserving encounter order, and safe `AtomicInteger` usage inside **terminal `forEach`**. Side-effect usage for observation is purely for teaching and not recommended as business logic.

Save as **`StreamSideEffectsDemo.java`**:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class StreamSideEffectsDemo {
    public static void main(String[] args) {
        AtomicInteger mapped = new AtomicInteger();

        Stream<Integer> prepared = Stream.of(1, 2, 3)
            .map(n -> {
                mapped.incrementAndGet();
                return n * n;
            });

        System.out.println("before-terminal=" + mapped.get());

        List<Integer> squares = prepared.toList();
        System.out.println("squares=" + squares);
        System.out.println("mapped=" + mapped.get());

        List<Integer> evens = IntStream.rangeClosed(1, 8)
            .filter(n -> n % 2 == 0)
            .boxed()
            .toList();
        System.out.println("evens=" + evens);

        boolean anyDog = Stream.of("cat", "dog", "owl")
            .anyMatch(s -> s.startsWith("d"));
        System.out.println("anyDog=" + anyDog);

        String joined = Stream.of("java", "stream", "api")
            .map(s -> s.toUpperCase(Locale.ROOT))
            .collect(Collectors.joining("/"));
        System.out.println("joined=" + joined);

        List<Integer> parallelSquares = IntStream.rangeClosed(1, 5)
            .parallel()
            .map(n -> n * n)
            .boxed()
            .toList();
        System.out.println("parallel-squares=" + parallelSquares);

        int sum = IntStream.rangeClosed(1, 5).parallel().sum();
        System.out.println("sum=" + sum);

        AtomicInteger seen = new AtomicInteger();
        IntStream.range(0, 6).parallel()
            .forEach(n -> seen.incrementAndGet());
        System.out.println("forEach-count=" + seen.get());
    }
}
~~~

Compile and run on JDK 17 or a newer JDK supporting `--release 17`:

~~~bash
javac --release 17 StreamSideEffectsDemo.java
java StreamSideEffectsDemo
~~~

**Deterministic stdout verified by compiling and running Java 17-compatible code:**

~~~text
before-terminal=0
squares=[1, 4, 9]
mapped=3
evens=[2, 4, 6, 8]
anyDog=true
joined=JAVA/STREAM/API
parallel-squares=[1, 4, 9, 16, 25]
sum=15
forEach-count=6
~~~

### Result Breakdown

1. `before-terminal=0`: `prepared` is only a description; the mapper has not been asked to run yet.
2. `squares=[1, 4, 9]`: terminal `toList` needs the squared values.
3. `mapped=3`: in this specific pipeline, the mapper produces the three needed values; this is **not** a universal law for mapper call counts across all pipelines.
4. `evens=[2, 4, 6, 8]`: `filter` determines the output; the result is what should be tested.
5. `anyDog=true`: a string starting with `d` exists; the boolean output does not reveal how many times the predicate ran.
6. `joined=JAVA/STREAM/API`: string mappings and joining build deterministic data in encounter order.
7. `parallel-squares=[1, 4, 9, 16, 25]`: an ordered source yields an ordered result; **do not assume** the order in which threads ran `map`.
8. `sum=15`: terminal reduction aggregates the result without needing external mutable variables.
9. `forEach-count=6`: terminal action `forEach` executes on six elements of `IntStream.range(0,6)`; `AtomicInteger` prevents lost updates. **Does not** imply `peek` at an intermediate stage is always called six times.

The program does not print `Thread.currentThread().getName()` or logs from parallel `map` because thread order and names are not deterministic outputs under the Java Stream contract. To observe them in experiments, you can add separate logs without treating that output as a fixed answer.

## 18. Example Observing `count()` Optimization — Implementation-Dependent Output

The following snippet is kept separate from programs with fixed stdout:

~~~java
AtomicInteger peekCalls = new AtomicInteger();

long n = List.of(10, 20, 30, 40).stream()
        .peek(x -> peekCalls.incrementAndGet())
        .count();

System.out.println("count=" + n);
System.out.println("peekCalls=" + peekCalls.get());
~~~

With a `List` source of known size and no stage changing element count, a Stream implementation **is allowed** to skip running `peek`. A JDK may print:

~~~text
count=4
peekCalls=0
~~~

However, **`peekCalls=0` is not required output for every implementation**. That is the central point of this lesson: if code depends on `peekCalls` to decide further processing, that design relies on an attribute **not guaranteed by contract**.

What is guaranteed is `count=4`, assuming the source data is stable and Stream usage rules are respected. Conclusions about side effects must follow Javadoc, not a single coincidental run.

## 19. Common Errors and Fixes

| Issue | Why Is It Wrong? | Replace With |
| --- | --- | --- |
| Using `peek` to save to DB | Stage may be elided or not process all elements | Explicit business/transaction method |
| Using `peek` to count "processed" events | `count` and short-circuiting may skip `peek` | Measure at real processing boundary or from terminal result |
| `forEach(list::add)` on parallel stream | Mutable lists are usually not thread-safe | `collect`/`toList` |
| Using `AtomicInteger` as an index in parallel `map` | Thread-safe counter yet nondeterministic index assignment | Index with ordering contract or sequential processing |
| Mutating source in `filter`/`forEach` while traversing | Violates non-interference | Produce new result then update at a separate boundary |
| Expecting logs in `map` to match encounter order | Mapper may run on arbitrary threads | Log output after terminal, or use terminal `forEachOrdered` for action order |
| Expecting `forEachOrdered` to serialize everything upstream | Only guarantees terminal action order | Do not rely on upstream side effects for order |
| Expecting `anyMatch` to check all elements | Short-circuiting terminal | `forEach`/loop if every item must be handled, with clear error semantics |
| Expecting `count()` to run all `peek` calls | Can deduce size directly | Avoid intermediate side effects |
| Using `reduce` with a non-associative accumulator | Parallel combination can alter results | Associative reduction and valid identity |
| Reusing Stream after terminal | Stream is single-use | Create a new Stream or materialize collection |
| Forgetting to close `Files.lines` | Stream holds I/O resources | `try-with-resources` |
| Using `onClose` as an "after terminal callback" | Runs on close, not automatically right after terminal | Close in proper scope or run post-terminal logic explicitly |
| Asserting exact `peek` order in tests | Order/callback count is not an API contract | Assert final data and actual ordering contracts |
| Assuming `parallel()` is always faster | Splitting/synchronization/ordering incur costs | Real benchmarks on representative workloads |

## 20. When Should You Use a Loop Instead of a Stream?

Streams excel when the primary goal is **transforming, filtering, and aggregating data** declaratively. However, a loop or an explicit processing service is often clearer when the core requirement is:

- Sending a request per element with per-item error control.
- Saving each record to a database with exact transaction/retry/idempotency rules.
- Recording audits in mandatory order, knowing whether each request committed.
- Updating shared mutable resources requiring guaranteed synchronization.
- Needing to stop, roll back, or continue under a detailed exception policy.
- Each step must create an external side effect and **that is the primary goal**, not a "trace" of a computation.

Transparent loop example:

~~~java
for (Order order : orders) {
    processOrder(order); // Each pass is orchestrated explicitly.
}
~~~

This is illustrative code with application-defined `orders` and `processOrder`. It does not automatically handle failure/retry/transactions, yet at least side effects are **the direct goal of the control structure**, not hidden inside an intermediate stage that a Stream optimizer is allowed to elide.

If processing is huge and needs parallelism, consider a concurrency model using queues, executors, structured concurrency matching your baseline, or a batch-processing framework with explicit semantics, rather than assuming `parallelStream().peek(repository::save)` is the right solution.

## 21. Designing Contract-Accurate Tests

For a pipeline:

~~~java
List<Integer> output = List.of(1, 2, 3, 4, 5).stream()
        .filter(n -> n % 2 == 1)
        .map(n -> n * 10)
        .toList();
~~~

A unit test should assert:

~~~java
if (!output.equals(List.of(10, 30, 50))) {
    throw new AssertionError("Unexpected stream result");
}
~~~

Do not assert "filter was called exactly five times and map exactly three times" unless the application defines and guarantees an independent contract at another specific layer. Invocation counts are not the primary product of a Stream pipeline and can vary with implementation/short-circuiting.

### Testing Parallel Pipelines

When running a pipeline in parallel, verify:
- Element/sum results are right.
- Whether encounter order is required and whether the terminal operation preserves order per contract.
- Mappers/predicates do not depend on mutable shared state.
- No source mutation occurs during traversal.
- If external side effects exist, they are managed appropriately without relying on stage timing.

### Benchmarking

Never benchmark solely by log counts or time to declare `stream().map(...)`. Run the workload through a terminal operation and evaluate data size, allocations, contention, `sorted`/`distinct` cost, and ordered vs. unordered semantics. For serious benchmarking, use JIT warmup methodology and maintained tools like JMH rather than drawing conclusions from a single `System.nanoTime`.

## 22. Practice Exercises

**Exercise 1 — Lazy execution.** Create `Stream.of(1,2,3).map(...)` with an `AtomicInteger` counter and no terminal. Predict the counter value and explain why.

**Exercise 2 — `count` and `peek`.** For `List.of("A","B","C").stream().peek(System.out::println).count()`, why can't you promise three `peek` lines will print? What must `count` return?

**Exercise 3 — Short-circuit.** Use `anyMatch` to find a negative number in `Stream.of(5,3,-1,8)`. What is the result's contract? Why shouldn't you assert exact predicate call counts across all pipelines?

**Exercise 4 — Parallel map order.** An ordered source is processed by `parallel().map(x -> x*2).toList()`. Explain why the result is ordered yet logs inside the mapper can appear out of order.

**Exercise 5 — Non-interference.** Fix `list.stream().forEach(x -> list.add(x))` to produce a new result list without touching the source during traversal.

**Exercise 6 — Atomic counter.** Use `AtomicInteger` inside parallel `map` to number elements. Why might it lose no increments yet still assign indices inconsistent with encounter order?

**Exercise 7 — `collect` vs. `forEach`.** Replace `parallelStream().forEach(result::add)` where `result` is an `ArrayList` with a pipeline returning a result List. If you specifically need a mutable `ArrayList`, which collector do you use?

**Exercise 8 — Terminal action order.** Compare `parallelStream().forEach(System.out::println)` and `parallelStream().forEachOrdered(System.out::println)`. Which parts have guaranteed order and which do not?

**Exercise 9 — I/O stream.** Write `try-with-resources` for `Files.lines(path)`; use terminal `count` and ensure the resource closes even if an exception occurs.

**Exercise 10 — Reliable test.** Write a test asserting only `output.equals(List.of(...))` for a filter/map pipeline. Explain why `peek` counts are not a pass criterion.

**Exercise 11 — Observability tools.** If you need to count requests sent to a remote API, should you instrument in `peek` or at the boundary actually sending the request? How do you distinguish attempts, successes, and committed results?

**Exercise 12 — Design problem.** A system wants to run in parallel to sum order values and update a DB for each order. Separate the pure Stream calculation from the persistence step with clear transactions/retries. Why is merging both into `map` or `peek` hard to control?

## 23. Summary

- **A Stream pipeline is a lazy computation description**, not a guaranteed step-by-step execution record.
- Stream documentation permits **optimizing and eliding stages** when the primary result is unchanged. `count()` on sized sources is a prime example.
- **`peek` is primarily for debugging**. It is not an audit hook, validation hook, or reliable side-effect orchestrator.
- **Short-circuiting** can prevent elements from reaching downstream callbacks; do not rely on callback counts to drive business logic.
- **Parallel streams** make no guarantees on order, timing, or threads for intermediate actions; an encounter-ordered result does not turn side-effect logs into ordered logs.
- **`forEachOrdered` guarantees terminal action order** when the source has encounter order, not uniform ordering for all upstream side effects.
- **Non-interference and statelessness** are foundational requirements for behavioral parameters. `AtomicInteger` does not fix scheduling-order discrepancies.
- Use **`collect`, `toList`, `reduce`, `sum`, `count`** when data is the goal; choose a loop or explicit workflow when side effects are the primary objective.
- Streams from files/channels normally require **try-with-resources**; terminal operations do not replace resource management.
- Test **API-guaranteed results**, not `peek` line counts or thread names as part of a contract.
- These concepts remain current Java knowledge. Examples use Java 17+; when using `List.of`, `toList`, or `String.isBlank/strip`, preserve the matching JDK baseline.

## 24. Authoritative Documentation Still Applicable

1. Java SE 25 API — `Stream`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
2. Java SE 25 API — `java.util.stream` package, sections **Non-interference**, **Stateless behaviors**, **Side-effects**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
3. Java SE 17 API — `Stream.count()`, `Stream.peek()`, and `forEachOrdered()`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html
4. Java SE 17 API — `Collectors`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html
5. Java SE 17 API — `BaseStream`, `close()`, `onClose()`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/BaseStream.html
6. Java SE 17 API — `Files.lines(Path)`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html
7. Java SE 17 API — `AtomicInteger`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html
8. Java SE 17 API — `List` and `Stream.toList()` properties: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html

When reviewing a real-world Stream pipeline, first identify **what belongs to the API-promised result/behavior** and **what is merely a side trace of an execution plan**. That distinction keeps code correct, maintainable, and free of surprises when upgrading JDKs, scaling data, or enabling parallel execution.
