# Race Conditions from Mutating External Variables and Collections in Parallel Streams

**Topic:** Parallel streams in Java. This lesson focuses on bugs occurring when lambdas in a pipeline read/write **mutable variables** or **collections outside the stream** while multiple tasks run concurrently. Recommendations are based on the Stream API, the Java Memory Model, and concurrency libraries still used on modern JDKs. Complete examples use **Java 17+**.

## 1. The problem: Parallel Streams and shared state

In Java, `parallelStream()` or `stream().parallel()` allows the Stream framework to split work across multiple tasks, which may execute on multiple threads. The framework decides how to split, how many threads to use, and when lambdas are invoked; **there is no guarantee that each element runs on a separate thread** or finishes in source order.

A **race condition** occurs when results depend on the interleaving of concurrent operations that the program has not properly coordinated. A **data race** is a special case: conflicting accesses to the same state occur, at least one access is a write, and the required synchronization (*happens-before*) relationship is missing. Consequences can include **lost updates**, missing/duplicate data, inconsistent collection state, random exceptions, or differing results across runs.

An obvious broken example:

```java
int[] counter = {0};
List<Integer> results = new ArrayList<>();

IntStream.range(0, 100_000)
        .parallel()
        .forEach(n -> {
            counter[0]++;  // Writes to the same array slot from multiple tasks
            results.add(n); // Writes to the same unsynchronized ArrayList
        });
```

**This is an illustrative error snippet, not recommended to run or expected to have fixed stdout.** If placed in a method, `java.util.List`, `java.util.ArrayList`, and `java.util.stream.IntStream` must be imported. It can yield `counter[0]` less than 100,000, wrong `results.size()`, missing elements, or exceptions when `ArrayList` resizes internally. Do not assume it *always* fails on every run: race conditions can be masked by execution schedules.

**Why is `counter[0]++` wrong?** The increment consists of read, compute, then write; it is not an atomic operation. Two threads both read 10, both compute 11, and both write 11 → one increment is lost. Wrapping the variable in `int[]` only lets the lambda reference a final/effectively-final variable; it does **not** make array elements safe for concurrent access.

## 2. Captured variables and the effectively final rule

Java lambdas can reference local variables declared `final` or **effectively final** (never reassigned after initialization):

```java
int factor = 2;
int total = IntStream.rangeClosed(1, 3)
        .parallel()
        .map(n -> n * factor)
        .sum(); // 12
```

This is a **snippet inside a method**, requiring `java.util.stream.IntStream`. `factor` is not modified; lambdas only read a stable value, so it is safe regarding captured state.

Conversely, the code below **does not compile**:

```java
int total = 0;
IntStream.rangeClosed(1, 3).forEach(n -> total += n);
```

Reason: a lambda cannot reassign a captured local variable `total`. Switching to `int[]` or `AtomicInteger` solely to bypass the compiler error can disguise a design relying on shared state. When the goal is summing, write `IntStream.rangeClosed(1, 3).sum()`.

You must also distinguish an **effectively final reference** from an **immutable object**:

```java
List<Integer> shared = new ArrayList<>(); // reference is not reassigned
IntStream.range(0, 10).parallel().forEach(shared::add);
```

This is still wrong code: even though `shared` is effectively final, **the ArrayList contents can still be mutated concurrently by multiple threads**. The same holds for `StringBuilder`, `HashMap`, arrays, mutable object fields, and unsynchronized counters.

## 3. Three layers of safety to keep separate

| Question | Risk when answered wrong | Example |
| --- | --- | --- |
| Does the lambda update external state? | Data race, lost updates, unpredictable side effects | `count[0]++`, `builder.append(...)` |
| Is the **source** being traversed modified? | Non-interference violation, undefined results/exceptions | `list.parallelStream().forEach(list::remove)` |
| Is **result order** required? | `parallel().forEach(...)` does not respect encounter order | `sharedList.add(n)`, ordered file writes |

A thread-safe collection solves only **part** of the problem. `Collections.synchronizedList(...)` synchronizes `add` calls; `ConcurrentLinkedQueue` supports concurrent element insertion. Yet the order in which they receive elements still depends on when tasks run, **not automatically the stream's element order**, and modifying the traversed source still requires checking the non-interference contract.

## 4. Standard Stream API principles: non-interfering and stateless

Behavioral expressions passed to `filter`, `map`, `flatMap`, `reduce`, and most Stream methods should be:

- **Non-interfering:** do not modify the stream's data source while the pipeline is executing, except where source and API have clearly documented concurrent modification support. This applies to sequential streams too; parallel makes the risk surface more frequently.
- **Stateless:** do not depend on mutable state modified while the pipeline runs (especially state shared across elements). For instance, `filter(n -> n > 10)` and `map(n -> n * n)` are stateless; `map(n -> sharedCounter++)` is stateful and has races.
- **Make no assumptions about lambda invocation schedules:** the framework can execute on different threads, optimize, or skip unnecessary transformations in some pipelines. Side effects in `peek`/`map` are not a reliable foundation for counting executions or business logic.

`forEach` is a terminal operation explicitly intended for side effects, useful for logging/I/O or updating systems already designed to be thread-safe. However, **side effects must handle synchronization themselves when accessing shared state**, and in a parallel pipeline, `forEach` makes no ordering guarantee.

When the goal is **producing new values from data**, express it via transformations and reductions/collectors rather than mutating external objects.

## 5. Fix #1: use reductions/terminal operations instead of shared counters

### 5.1. Replace `counter++` with `count()` and `sum()`

An addition like:

```java
long[] total = {0};
LongStream.rangeClosed(1, 10_000)
        .parallel()
        .forEach(n -> total[0] += n); // Wrong: read-modify-write on shared long[]
```

should be changed to:

```java
long total = LongStream.rangeClosed(1, 10_000)
        .parallel()
        .sum(); // 50_005_000
```

These are snippets inside a method and require importing `java.util.stream.LongStream`. The wrong version has no fixed stdout; the right version returns a stable value on the data above.

**Why is it right?** The Stream framework performs reduction, which can compute separate intermediate results and combine them via addition. No user-created `long[]` is mutated directly by multiple tasks. With very large numeric ranges you still need to check for `long` overflow; `sum()` does not turn the result into arbitrary-precision integers.

### 5.2. Runnable Java 17+ example

Create file **`ParallelStreamSafeDemo.java`**:

```java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class ParallelStreamSafeDemo {
    public static void main(String[] args) {
        long sum = LongStream.rangeClosed(1, 10_000)
                .parallel()
                .sum();

        long evenCount = IntStream.range(0, 1_000)
                .parallel()
                .filter(n -> n % 2 == 0)
                .count();

        List<Integer> squares = IntStream.rangeClosed(1, 5)
                .parallel()
                .map(n -> n * n)
                .boxed()
                .toList();

        List<String> normalized = List.of(" A ", "B", " ", "C")
                .parallelStream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();

        System.out.println("Sum: " + sum);
        System.out.println("Even: " + evenCount);
        System.out.println("Squares: " + squares);
        System.out.println("Normalized: " + normalized);
    }
}
```

Run:

```bash
javac --release 17 ParallelStreamSafeDemo.java
java ParallelStreamSafeDemo
```

**Exact stdout:**

```text
Sum: 50005000
Even: 500
Squares: [1, 4, 9, 16, 25]
Normalized: [A, B, C]
```

- `sum()` and `count()` are reduction/terminal operations under the Stream contract; no side effects into external variables are needed.
- `IntStream.rangeClosed(1, 5)` and `List.of(...).parallelStream()` are **encounter-ordered** sources; `toList()` preserves result encounter order when the source is ordered, even when elements are computed in parallel.
- `Stream.toList()` has existed since **Java 16** and returns an **unmodifiable** list. If compatibility with older versions is needed, use `collect(Collectors.toList())`; if a specifically mutable `ArrayList` is needed, use `collect(Collectors.toCollection(ArrayList::new))`.
- Placing `parallel()` only permits parallel execution; it does not make `map` and `filter` side-effect-safe when they access shared mutable data.

## 6. Fix #2: collect into a List with `collect()`, not `forEach(shared::add)`

**Wrong (should not be run as a deterministic-output example):**

```java
List<Integer> output = new ArrayList<>();
IntStream.range(0, 10_000)
        .parallel()
        .forEach(output::add);
```

There are two flaws: `ArrayList` is unsafe for concurrent writes, and `forEach` does not guarantee order. Replacing `ArrayList` with `Collections.synchronizedList(new ArrayList<>())` can stop `add` calls from stepping on each other, **but still does not guarantee output ordered 0, 1, 2,...**. Using a concurrent queue also does not automatically preserve encounter order.

**Right:**

```java
List<Integer> output = IntStream.range(0, 10_000)
        .parallel()
        .boxed()
        .toList();
```

This is a snippet inside a method, requiring `java.util.List` and `java.util.stream.IntStream`; `output` contains values ordered from 0 to 9,999. Stream manages collecting elements; the list returned by `toList()` is unmodifiable. If a mutable list is needed:

```java
List<Integer> output = IntStream.range(0, 10_000)
        .parallel()
        .boxed()
        .collect(Collectors.toCollection(ArrayList::new));
```

This snippet additionally requires `java.util.stream.Collectors` and `java.util.ArrayList`. **There is no need to make `ArrayList` a synchronized list** here: the collector uses separate intermediate containers per mutable reduction rules and combines them; that is why `collect(...)` supports safe parallelism with standard collectors, provided no shared mutable state is introduced into accumulator/combiner.

### 6.1. `collect(supplier, accumulator, combiner)` also solves it

```java
List<Integer> output = IntStream.range(0, 10)
        .boxed()
        .parallel()
        .collect(
                ArrayList::new,
                ArrayList::add,
                ArrayList::addAll
        );
```

This is a **snippet inside a method** importing `List`, `ArrayList`, and `IntStream`. It is a mutable reduction, with a supplier creating each new container and a combiner merging elements from the second container into the first. With the ordered input here, `output` is `[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]`.

**Do not write `reduce(new ArrayList<>(), (list, x) -> { list.add(x); return list; }, ...)`** to collect data: `reduce` expects an operation obeying identity/associativity, whereas mutating a shared mutable identity can cause races and mix results when running in parallel. When a mutable result container is wanted, use `collect`.

## 7. Fix #3: group and count with Collectors

Suppose the program wants to count language occurrences in a list. Instead of `parallelStream().forEach(...)` updating an external `HashMap`, use a collector.

Create file **`ParallelGroupingDemo.java`**:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ParallelGroupingDemo {
    public static void main(String[] args) {
        List<String> words =
                List.of("java", "go", "java", "rust", "go");

        Map<String, Long> grouped = words.parallelStream()
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        Collectors.counting()
                ));

        ConcurrentMap<String, Long> concurrent = words.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Function.identity(),
                        Collectors.counting()
                ));

        System.out.println("groupingBy: java=" + grouped.get("java")
                + ", go=" + grouped.get("go")
                + ", rust=" + grouped.get("rust"));

        System.out.println("groupingByConcurrent: java="
                + concurrent.get("java")
                + ", go=" + concurrent.get("go")
                + ", rust=" + concurrent.get("rust"));
    }
}
```

Run:

```bash
javac --release 17 ParallelGroupingDemo.java
java ParallelGroupingDemo
```

**Exact stdout:**

```text
groupingBy: java=2, go=2, rust=1
groupingByConcurrent: java=2, go=2, rust=1
```

In the example, accessing **by specific key** makes the printed output deterministic; do not use `Map.toString()` to assert iteration order of `HashMap` or `ConcurrentMap`.

Comparison:

| Collector | Parallel-related guarantee | Ordering |
| --- | --- | --- |
| `groupingBy(classifier, downstream)` | Framework can create temporary maps then use combiner; resulting map need not be concurrent | For downstream ops requiring encounter order, framework must respect collector semantics, though map type/iteration order is **not guaranteed** |
| `groupingByConcurrent(classifier, downstream)` | Concurrent, unordered collector using `ConcurrentMap` for accumulation | Does not guarantee element order inside groups; use only when that order is not needed |
| `toConcurrentMap(...)` | Concurrent collector to build map, with duplicate-key merge policy when needed | Does not automatically iterate keys in encounter order |

Key point: a concurrent collector **does not make** downstream lists thread-safe for arbitrary operations after `collect`. Do not mutate result lists from multiple threads without a separate synchronization design. With `groupingByConcurrent`, if preserving **element order within each group** is needed, do not trade away ordering requirements for speed.

## 8. When side effects are genuinely needed: AtomicInteger, LongAdder, and concurrent collections

There are cases where an **independent metric** must be updated, a signal sent, or a side-effecting API called. In those cases, choose an appropriate synchronization mechanism.

### 8.1. `AtomicInteger` / `AtomicLong`

`AtomicInteger.incrementAndGet()` and `AtomicLong.addAndGet(delta)` are atomic update operations; they avoid the lost-update issue of `counter[0]++`. However, making **one variable** atomic does not turn other actions (reading maps, updating lists, writing files) into a single transaction.

Example **snippet inside a method**, requiring `java.util.concurrent.atomic.AtomicInteger` and `java.util.stream.IntStream`:

```java
AtomicInteger counter = new AtomicInteger();

IntStream.range(0, 1_000)
        .parallel()
        .forEach(n -> counter.incrementAndGet());

System.out.println(counter.get()); // 1000
```

The code is correct for updating a counter, yet when the goal is merely knowing element count, **`count()` is still clearer**, reduces side effects, and can avoid atomic variable contention overhead.

### 8.2. `LongAdder` when multiple threads update a metric

`LongAdder` is designed for counters under high contention. Complete program example **`LongAdderDemo.java`**:

```java
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.IntStream;

public class LongAdderDemo {
    public static void main(String[] args) {
        LongAdder visits = new LongAdder();

        IntStream.range(0, 1_000)
                .parallel()
                .forEach(n -> visits.increment());

        System.out.println("Visits: " + visits.sum());
    }
}
```

Run `javac --release 17 LongAdderDemo.java` and `java LongAdderDemo`:

```text
Visits: 1000
```

Because terminal `forEach` finishes before reading `visits.sum()`, the program gets the full count. **`LongAdder.sum()` is not an atomic snapshot** if other threads are updating concurrently; it does not replace an atomic counter when an exact point-in-time read during writes is needed. When only aggregating elements passing through a stream, `count()`/`sum()` should still be the first choice.

### 8.3. Collections safe for concurrent access

- `ConcurrentHashMap` supports many concurrent operations such as `compute`, `merge`, and `putIfAbsent` per API contract. When collecting into a map, prefer `toConcurrentMap` or `groupingByConcurrent` before writing `forEach`/`compute` manually.
- `ConcurrentLinkedQueue` allows multiple producers to add elements without corrupting queue structure, yet **does not guarantee encounter order** of a parallel stream; insertion order depends on task scheduling.
- `Collections.synchronizedList(new ArrayList<>())` provides synchronization for individual list methods. When **iterating the list's iterator while another thread modifies it**, external synchronization is still required per API instructions. Nor does it automatically turn "check-then-act" into an atomic operation.
- `CopyOnWriteArrayList` suits workloads with frequent reads/iteration and rare updates; each write incurs copy overhead, so it makes no sense for receiving millions of results from a parallel stream.

Having a thread-safe structure does not mean all access rules or ordering needs of the problem are satisfied. Verify **atomicity**, **visibility**, **iteration order**, **data independence**, and **cost** before choosing.

## 9. Difference between mutating the **destination** collection and mutating the **source** collection

### 9.1. Mutating the traversed source usually violates non-interference

Wrong example:

```java
List<Integer> source = new ArrayList<>(
        List.of(1, 2, 3, 4, 5)
);

source.parallelStream()
        .forEach(source::remove); // WRONG: mutating source while traversing
```

The snippet above is **for analysis only**, with no fixed stdout or exception type. Failure can be skipped elements, undefined behavior, or `ConcurrentModificationException` depending on collection and execution schedule. Instead of mutating the source during traversal, build a **new filtered result** and use it, or finish the stream before modifying the source using appropriate collection APIs.

Safe example:

```java
List<Integer> oddNumbers = source.parallelStream()
        .filter(n -> n % 2 != 0)
        .toList(); // [1, 3, 5]; source is untouched
```

This is a snippet placed **after creating a stable `source`**, inside a method. If `source` is being updated by **another thread** while the stream traverses it, the lambda itself not modifying `source` is not enough; a safe snapshot or coordinated access is required.

### 9.2. Taking a snapshot before running a stream

If a mutable collection may be modified elsewhere, choose an appropriate synchronization point to take a stable snapshot before processing. For instance, when sure no concurrent updates occur during copying:

```java
List<Integer> snapshot = List.copyOf(source);
List<Integer> processed = snapshot.parallelStream()
        .map(n -> n * 2)
        .toList();
```

`List.copyOf` has existed since Java 10 and rejects `null` elements. **Calling `List.copyOf(source)` itself does not synchronize with a writer mutating `source`**: if taking a snapshot concurrently, the copy step must be protected by an appropriate mechanism. The snapshot is also immutable only at the **list structure** level; if elements are mutable objects modified by other threads, reading them can still cause data races.

## 10. `forEach` and `forEachOrdered`: safety is different from keeping order

`forEach` is a terminal operation with intentional side effects. In a parallel stream, it **does not guarantee encounter order**; actions may run at different times and on different threads. If actions access shared state, the caller must synchronize them.

`forEachOrdered` executes actions in encounter order **if the stream has an encounter order**, and per API contract processes actions sequentially per element. This addresses terminal action ordering in certain cases, but can reduce parallelism benefits, does not fix mutating the source in other steps, and does not automatically make external state safe from threads outside the pipeline.

Side by side:

```java
IntStream.rangeClosed(1, 5)
        .parallel()
        .forEach(System.out::print); // Print order is not guaranteed

IntStream.rangeClosed(1, 5)
        .parallel()
        .forEachOrdered(System.out::print); // Prints 12345
```

This is an **illustrative snippet inside a method**, requiring `java.util.stream.IntStream`; the first line has no fixed stdout (it may happen to match expected order on a given run), while the second line prints `12345` when no interleaved output comes from other threads. This is an example of **action ordering**, not a scalable data-collection pattern; when an ordered list is wanted, `toList()`/`collect(...)` expresses intent more clearly.

## 11. Visibility bugs and "check-then-act" operations

Even if a program appears to work on a dev machine, lacking synchronization relationships in the Java Memory Model can prevent one thread from seeing another thread's updates at the expected time. The `volatile` keyword can provide visibility for a single variable, **but `volatile int count` with `count++` is still not atomic** because incrementing is a read–compute–write sequence.

Similarly:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

Checking then writing in two steps does not automatically become atomic merely because `map` is a `ConcurrentHashMap`. If truly sharing a map across threads, choose per-key atomic operations such as `putIfAbsent`, `computeIfAbsent`, or `merge`, and ensure the passed function conforms to the concurrent API contract. For collecting Stream elements, still prefer a Collector first.

## 12. Choosing among sequential, parallel, and concurrent collectors

| Scenario | Usually suitable solution |
| --- | --- |
| Only computing sum, count, min/max, average | `sum`, `count`, `summaryStatistics`, appropriate `reduce` |
| Transforming list, filtering, and keeping encounter order | `filter`/`map` then `toList` or `collect(toList())` |
| Building grouped map needing encounter order per group | `groupingBy` with suitable downstream; weigh combiner cost |
| Building grouped map without needing encounter order | `groupingByConcurrent`, measure performance on real data |
| Tracking external counter for coordination with other systems | `AtomicInteger`/`AtomicLong` or `LongAdder` depending on point-in-time accuracy needs |
| Updating a service or writing logs | Check thread safety, idempotency, rate limits, and order; consider sequential pipeline or dedicated worker model |
| Mutable source updated by other threads | Coordinate snapshots, locks, or concurrent-capable data source per contract |
| Small source, cheap operations, order-sensitive logic | Sequential `stream()` or ordinary loop is clearer and steadier |

Do not use `parallel()` hoping the system will sort out synchronization automatically. It **increases the chance of concurrent execution**, rather than fixing shared mutable state design bugs.

## 13. Debugging and checking race conditions in practice

1. **Find captured state:** references like `counter`, `resultList`, `map`, `StringBuilder`, or `entity` inside lambdas. A final variable reference does not mean an immutable object.
2. **Classify accesses:** only reading stable data or writing? Can two elements write to the same object? Can threads outside the pipeline access it concurrently?
3. **Inspect the source:** is the stream traversing a collection that another lambda/thread modifies? If so, switch to a non-interfering pipeline or a synchronized snapshot.
4. **Determine ordering needs:** is encounter order needed for the result? Use `toList` or an order-preserving collector; parallel `forEach` has no such guarantee.
5. **Replace with reduction/collector:** before adding locks/atomics, see if the problem can be expressed with `sum`, `count`, `collect`, or `groupingBy`.
6. **If side effects are mandatory:** choose safe structures, transaction/atomicity boundaries, and appropriate synchronization. Do not assume replacing `ArrayList` with a synchronized collection solves all requirements.
7. **Test predictable results:** check element sets, counts, sums, uniqueness, and order when constrained. Repeated runs/stress tests can help catch races, yet **cannot prove the absence of races** if a failure hasn't reproduced.
8. **Measure performance:** mutexes, contended atomics, concurrent collectors, and preserving order all have cost; keep `parallel` only when real gains exist.

## 14. Common misconceptions

- **"A captured variable is effectively final so its contents are immutable."** False: final on a reference does not make the pointed-to list, array, or object thread-safe.
- **"`counter[0]++` inside a parallel lambda works like sequential addition."** False: it is a non-atomic read-modify-write.
- **"`Collections.synchronizedList` preserves parallel stream order."** False: it synchronizes list operations, without restoring `forEach` encounter order.
- **"`ConcurrentHashMap` makes every check-then-write atomic."** False: you must use methods with atomic contracts for the operation.
- **"`volatile` is enough for `count++`."** False: volatility does not make increment atomic.
- **"`parallelStream()` runs each element on one thread."** False: partitioning/execution strategy is decided by the framework.
- **"Running 100 times with the right answer means no race."** False: a buggy schedule simply may not have occurred yet.
- **"`forEachOrdered` is the best way to build an ordered list."** Not necessarily: `collect`/`toList` is usually simpler and manages results directly.
- **"`LongAdder.sum()` is an atomic snapshot while multiple threads update."** False: it may not reflect a single instant in time.
- **"`groupingByConcurrent` is both concurrent and preserves element order per group."** False: this collector is unordered.
- **"`Collectors.toList()` must return an `ArrayList`."** The API does not guarantee a concrete implementation; use `Collectors.toCollection(ArrayList::new)` when that mutable type is genuinely needed.
- **"`parallel()` makes side-effecting code thread-safe automatically."** False: thread safety and non-interference remain the author's responsibility.

## 15. Self-check questions

1. Why can `int[] count = {0}` be captured by a lambda yet `count[0]++` can still lose updates?
2. To count elements matching a condition out of one million numbers, should you choose `parallel().forEach(n -> counter.incrementAndGet())` or `filter(...).count()`? Why?
3. Why can `parallel().forEach(synchronizedList::add)` contain all elements yet have an order not matching the source?
4. A source list is having elements appended by another thread: does simply switching to `parallelStream()` solve traversal consistency? What is needed for a stable snapshot?
5. How do `groupingBy` and `groupingByConcurrent` differ in ordering guarantees and parallel reduction mechanics?
6. Why can using a mutable `ArrayList` as the identity of `reduce` fail in a parallel stream?
7. When should `LongAdder` be chosen over `AtomicLong`, and why is `LongAdder`'s `sum()` not an atomic snapshot mid-update?

**Hints:** (1) final applies only to the reference; increment is non-atomic. (2) terminal `count()` eliminates shared state. (3) locking does not impose encounter order on parallel `forEach`. (4) must coordinate writers and snapshots or use a concurrent source with suitable semantics. (5) concurrent collector is unordered and can accumulate into a shared container; groupingBy typically merges temporary maps. (6) mutable identity violates reduction rules; use `collect`. (7) LongAdder excels under high contention when an exact mid-update snapshot is not needed.

**Takeaway:** In parallel streams, race condition bugs usually do not come from `parallel()`, but from **lambdas writing to shared mutable state or modifying the traversed source**. Prefer stateless transformations, proper `sum`/`count`/`reduce`, and standard `collect`/Collectors. Use atomics, synchronization, or concurrent collections only when side-effect requirements truly exist and atomicity, ordering, and data lifecycles are clearly defined.

## Still-applicable official Java documentation

- Stream package — Non-interference, statelessness, mutable reduction, ordering, side effects: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- Stream — `forEach`, `forEachOrdered`, `collect`, `toList`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- Collectors — `groupingBy`, `groupingByConcurrent`, and specialized collectors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- ConcurrentHashMap — `compute`, `merge`, and concurrent operations: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- LongAdder — `increment` and meaning of `sum()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- Collections — `synchronizedList`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html
