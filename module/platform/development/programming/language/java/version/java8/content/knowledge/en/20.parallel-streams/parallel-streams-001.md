# parallelStream(), parallel(), and sequential() in Java Stream

**Topic:** Java 8 → Parallel streams → parallelStream, parallel, and sequential.

**Java Stream** allows you to describe data transformations, filtering, and aggregation as a pipeline. The same pipeline can be executed in **sequential mode** or **parallel mode**. The three core APIs of this lesson are **Collection.parallelStream()**, **BaseStream.parallel()**, and **BaseStream.sequential()**. These APIs were introduced in Java 8 and still apply in modern Java.

Key point to remember from the start: **parallel mode does not guarantee that a program runs faster**, nor does it mean that each operation in the pipeline runs in a separate thread. Result correctness, element ordering, side effects, and work splitting/merging overhead must all be considered.

Standalone examples use **Java 17+**. Helper APIs used such as **List.of(...)** (Java 9+) and **Stream.toList()** (Java 16+) are not considered features that existed since Java 8.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between **creating** a parallel stream from a Collection and **switching the mode** of a stream being constructed.
2. Explain the value of **isParallel()** and why the last mode-switching operation determines the **entire pipeline** when the terminal operation runs.
3. Correctly predict the results of **map**, **filter**, **sum**, **toList**, **findFirst**, and **findAny** in ordered examples.
4. Distinguish the source's **encounter order** from **thread execution order** and from the observation order of **forEach**.
5. Write lambdas that do not interfere with the source and do not rely on shared mutable state; use **reduce/collect** properly when aggregation is needed.
6. Decide when to try parallel, when to stay sequential, and verify with benchmarks on real data.

## 2. Sequential and parallel are pipeline modes

A **Sequential stream** processes a pipeline in sequential mode. A **Parallel stream** allows the implementation to split data into chunks, execute chunks that can overlap in time across threads, and combine results according to the contract of each operation.

~~~text
Splittable source
      │
      ├── sequential: pipeline is processed in sequential mode
      │
      └── parallel:   source → data chunks
                           → parallel processing when possible
                           → combining / maintaining result contract
~~~

This is a **conceptual diagram**, not an assertion that the number of threads always equals the number of data chunks. A parallel stream may still run part of the work on the calling thread and may not achieve effective parallel execution if the source is hard to split, the data is too small, or resources are constrained.

**Lazy stream pipeline:** intermediate operations such as **filter**, **map**, **parallel**, and **sequential** do not traverse all data by themselves. Work usually begins when a terminal operation such as **sum()**, **collect(...)**, **toList()**, **count()**, or **forEach(...)** is invoked.

**Important:** **parallel() and sequential() change the mode of the pipeline**, rather than acting as a boundary where "preceding operations run in mode A and following operations run in mode B". By the **java.util.stream** contract, **the last mode setting** applies to the **entire pipeline** when the terminal operation is executed.

## 3. Three APIs to distinguish

| API | Called on | Meaning | Return value |
|---|---|---|---|
| **collection.parallelStream()** | **Collection<E>** | Creates a stream from a Collection with parallel processing capability | **Stream<E>** |
| **stream.parallel()** | **BaseStream** / concrete streams | Returns an equivalent stream in **parallel** mode | Corresponding stream |
| **stream.sequential()** | **BaseStream** / concrete streams | Returns an equivalent stream in **sequential** mode | Corresponding stream |
| **stream.isParallel()** | **BaseStream** / concrete streams | Checks whether the pipeline **would** be in parallel mode if executed right here | **boolean** |

### 3.1. parallelStream() is a method of Collection

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5);

int total = numbers.parallelStream()
        .mapToInt(Integer::intValue)
        .sum();
~~~

This is an **illustrative snippet**; **java.util.List** must be imported. A List source can be split for parallel processing. If parallel capability is not needed, use **numbers.stream()**.

**API precision note:** **Collection.parallelStream()** is specified to return a **possibly parallel Stream**; a Collection implementation **is allowed to return a sequential stream**. The default implementation creates a parallel stream from the Spliterator. Therefore, do not rely on the assumption that every Collection implementation always returns **isParallel()==true**. With an existing stream, call **parallel()** to request parallel mode.

**parallelStream()** is not a method of every Stream. Once you have a **Stream<T>**, choose **parallel()** or **sequential()** on that stream.

### 3.2. parallel() switches a Stream to parallel mode

~~~java
long total = java.util.stream.IntStream.rangeClosed(1, 100_000)
        .parallel()
        .asLongStream()
        .sum();
~~~

**IntStream.rangeClosed(...)** creates a sequential **IntStream**, **parallel()** enables parallel mode, and **asLongStream()** widens the type so the sum does not overflow **int** in the example. The mathematical sum from 1 to 100,000 equals **5,000,050,000**, which is greater than **Integer.MAX_VALUE**; converting to **long before sum()** is very important.

**parallel()** is defined on **BaseStream**, so it works with **Stream<T>**, **IntStream**, **LongStream**, and **DoubleStream**. It may return the current stream object itself or an equivalent stream; do not assume the call always creates an independent object.

### 3.3. sequential() switches the pipeline back to sequential

~~~java
List<String> names = List.of("An", "Binh", "Chi");

List<String> normalized = names.parallelStream()
        .sequential()
        .map(String::toUpperCase)
        .toList();
~~~

The result is **[AN, BINH, CHI]** because the final pipeline is in sequential mode and List has an encounter order. However, a result in the same order can also occur when **map(...).toList()** runs in parallel on a List. Therefore, **the order of the resulting List is not a measurement proving how many threads ran**.

**sequential()** is useful when you want to force a pipeline into sequential mode, for instance to avoid unnecessary splitting/merging overhead. Do not call it expecting "only from this point onward runs sequentially"; the mode applies to the pipeline as a single unit.

### 3.4. isParallel() checks the mode flag, not runtime behavior

~~~java
boolean parallel = numbers.stream()
        .parallel()
        .isParallel(); // true
~~~

**isParallel()** describes the mode if a terminal operation were executed; it does not measure the actual thread count, CPU usage, or speed. **Do not check isParallel() on a stream that has already been consumed by a terminal operation**: the API contract does not guarantee a meaningful result in this case.

## 4. Standalone example: creating a stream, toggling, and checking mode

Save the file **StreamModeDemo.java**:

~~~java
import java.util.List;

public class StreamModeDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        boolean initial = values.stream().isParallel();
        boolean enabled = values.stream().parallel().isParallel();
        boolean disabled =
                values.parallelStream().sequential().isParallel();

        boolean lastSequential = values.stream()
                .parallel()
                .filter(x -> x > 0)
                .sequential()
                .isParallel();

        boolean lastParallel = values.stream()
                .sequential()
                .filter(x -> x > 0)
                .parallel()
                .isParallel();

        System.out.println("initial=" + initial);
        System.out.println("enabled=" + enabled);
        System.out.println("disabled=" + disabled);
        System.out.println("lastSequential=" + lastSequential);
        System.out.println("lastParallel=" + lastParallel);
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac -encoding UTF-8 StreamModeDemo.java
java StreamModeDemo
~~~

**Stdout:**

~~~text
initial=false
enabled=true
disabled=false
lastSequential=false
lastParallel=true
~~~

**Explanation:**

- **Collection.stream()** creates a sequential stream.
- **parallel()** switches to parallel mode.
- **parallelStream().sequential()** returns a pipeline in sequential mode, even if the initial source stream was created with parallel capability.
- In the two pipelines with multiple mode switches, **the last call** determines the check result. **filter** does not split the pipeline into two modes.
- Each line creates a **new stream** from **values**. A stream that has already used a terminal operation cannot be reused for another terminal operation.

**Do not use isParallel()==true as proof that the pipeline ran fast or was definitely split across multiple threads.** It only indicates the mode recorded by the Stream API.

## 5. Standalone example: same data result in both modes

Save the file **ParallelPipelineDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ParallelPipelineDemo {
    public static void main(String[] args) {
        List<Integer> numbers = IntStream.rangeClosed(1, 10)
                .boxed()
                .toList();

        List<Integer> sequentialSquares = numbers.stream()
                .filter(x -> x % 2 == 0)
                .map(x -> x * x)
                .toList();

        List<Integer> parallelSquares = numbers.parallelStream()
                .filter(x -> x % 2 == 0)
                .map(x -> x * x)
                .toList();

        long total = IntStream.rangeClosed(1, 100_000)
                .parallel()
                .asLongStream()
                .sum();

        System.out.println("sequential=" + sequentialSquares);
        System.out.println("parallel=" + parallelSquares);
        System.out.println("equal=" + sequentialSquares.equals(parallelSquares));
        System.out.println("total=" + total);

        Stream.of("A", "B", "C")
                .parallel()
                .forEachOrdered(System.out::print);
        System.out.println();
    }
}
~~~

~~~bash
javac -encoding UTF-8 ParallelPipelineDemo.java
java ParallelPipelineDemo
~~~

**Stdout:**

~~~text
sequential=[4, 16, 36, 64, 100]
parallel=[4, 16, 36, 64, 100]
equal=true
total=5000050000
ABC
~~~

**Why is the result deterministic?** With a **List** source that has an encounter order, **filter/map** are operations that do not alter the logical element order, and **Stream.toList()** preserves the encounter order of an ordered stream. The final part uses **forEachOrdered(...)**, which is required to observe elements in encounter order, so it prints **ABC** even though the pipeline is in parallel mode.

Not every terminal operation preserves the order of **side-effect execution**. If you change **forEachOrdered(...)** to **forEach(...)** in a parallel pipeline, the print order may differ and depends on thread scheduling. **Do not write a fixed stdout** for an example using parallel **forEach** when the order is nondeterministic.

The example also illustrates choosing a sum appropriate for the numeric type: if you replace **asLongStream().sum()** with **IntStream.sum()** for the sequence 1 to 100,000, the **int** sum will overflow. Parallel mode does not automatically check for or fix overflow.

## 6. Encounter order does not mean execution order

**Encounter order** is the order defined by the source/pipeline. For example:

- **List** and **arrays** have a clear element order.
- **HashSet** does not guarantee an encounter order used to determine the "first element" by business logic.
- **sorted(...)** establishes an order according to a comparator; if stable selection is needed when multiple values share the same key, an appropriate tie-break rule must be specified.

A parallel stream can process chunks of data on different threads, at different times, and in different orders, yet **the logical result of an ordered operation** must still conform to the corresponding contract.

| Scenario | Is element/side-effect order guaranteed? |
|---|---|
| **list.parallelStream().map(...).toList()** | Resulting list follows the List's encounter order |
| **list.parallelStream().forEach(action)** | Action invocation order is **not** guaranteed |
| **list.parallelStream().forEachOrdered(action)** | Action runs in encounter order if the stream is ordered |
| **list.parallelStream().findFirst()** | Returns the first element in encounter order, if present |
| **list.parallelStream().findAny()** | Returns any matching element; no guarantee of the first element |
| **unordered().parallel()** | No longer required to preserve encounter order in permitted operations |

**forEachOrdered** guarantees the sequence in which actions are observed; **it does not mean preceding map/filter steps will be called sequentially on a single thread**. If you want ordered processing to produce a list, it is usually better to express the result with **toList()** or **collect(...)** rather than collecting manually via side effects of **forEach**.

### 6.1. findFirst and findAny in parallel streams

Save the file **ParallelFindDemo.java**:

~~~java
import java.util.List;

public class ParallelFindDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(5, 6, 7, 8, 9, 10);

        int first = values.parallelStream()
                .filter(x -> x > 5)
                .findFirst()
                .orElse(-1);

        int any = values.parallelStream()
                .filter(x -> x > 5)
                .findAny()
                .orElse(-1);

        System.out.println("first=" + first);
        System.out.println("anyIsValid=" + List.of(6, 7, 8, 9, 10)
                .contains(any));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ParallelFindDemo.java
java ParallelFindDemo
~~~

**Stdout:**

~~~text
first=6
anyIsValid=true
~~~

**Explanation:** **findFirst()** must choose 6 because it is the first element in the List's encounter order satisfying the condition. **findAny()** may choose any of 6, 7, 8, 9, or 10; the example only prints the validity of the element rather than asserting a specific value. If the stream is empty after filtering, both return **Optional.empty()**.

If you only need a boolean answer "is there a matching element?", **anyMatch(...)** usually expresses the intent more directly than **findAny().isPresent()**.

### 6.2. unordered() is a decision independent of parallel()

**BaseStream.unordered()** removes the encounter order constraint so that some operations can be better optimized. It **does not randomly shuffle data**, **does not turn a stream into parallel**, and is not a way to restore sequential execution. Four concepts should be distinguished:

- **parallel()**: execution mode.
- **sequential()**: sequential execution mode.
- **unordered()**: drops the ordering requirement, if the source/pipeline is ordered.
- **forEachOrdered()**: terminal operation that preserves action encounter order if ordering exists.

For example, when a problem **only needs any 100 elements** from a large source without caring about the first 100 in order, dropping the ordering constraint can make **limit(100)** easier to optimize. But if the requirement is **the first 100 records after sorting**, ordering must not be dropped.

Operations like **limit**, **skip**, and some other stateful operations can be more expensive with an ordered parallel source because they must preserve the ordering constraint. Only use **unordered()** if business logic allows changing which elements are selected.

## 7. Correctness: stateless, non-interfering, and avoiding shared mutable state

Parallel streams introduce concurrent execution, so lambdas in **map/filter/flatMap** must obey the contract:

- **Stateless**: the result for an element does not depend on mutable state updated concurrently by other elements.
- **Non-interfering**: do not modify the structure of the data source being traversed, except when the source is explicitly designed for concurrent access.
- **Make no assumptions about invocation order** of lambdas, do not rely on the current thread, and do not require each element to be processed at a fixed time.

### 7.1. Incorrect example: adding to a shared ArrayList in forEach

~~~java
// WRONG illustrative snippet, do not use in real programs:
List<Integer> result = new ArrayList<>();

IntStream.range(0, 1_000)
        .parallel()
        .forEach(result::add);
~~~

This snippet requires importing **java.util.List**, **java.util.ArrayList**, and **java.util.stream.IntStream** if tried standalone. **ArrayList** is not thread-safe: actions can update the same ArrayList concurrently, causing lost elements, corrupted data, or runtime errors. Sometimes observing all 1,000 elements does not make the code safe.

**Correct way if a result list is needed:**

~~~java
List<Integer> result = IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .toList();
~~~

This is a Java 17+ illustrative snippet; **toList()** creates an unmodifiable result List. Because the **IntStream.range(...)** source has an encounter order, the resulting List is ordered from 0 to 999. The Stream framework performs the aggregation itself, without requiring user threads to mutate the same List.

If a mutable list is genuinely needed after collecting:

~~~java
List<Integer> mutable = IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
~~~

Collector is designed around the supplier/accumulator/combiner contract so implementations can collect into separate state on each branch and then merge safely. **There is no need to wrap a global ArrayList with synchronized to simulate a collector**.

### 7.2. Do not use a mutable counter outside the pipeline

~~~java
// WRONG: data race when running in parallel.
int[] count = {0};
items.parallelStream().forEach(item -> count[0]++);
~~~

This is an illustrative snippet, assuming **items** is a Collection. **count[0]++** is not atomic and can lose updates. Even if replaced with **AtomicInteger** to avoid races, counting each element via shared atomic state can cause contention and goes against the intent of an aggregate operation.

**Correct:** use **items.parallelStream().count()**, or appropriate reductions/collectors if more complex statistics are needed.

### 7.3. Do not use side effects to test ordering

~~~java
// Illustrative snippet whose print order is UNSPECIFIED:
IntStream.rangeClosed(1, 5)
        .parallel()
        .forEach(System.out::println);
~~~

You might see 3, 4, 5, 1, 2 or another order, depending on the JVM and scheduling conditions. If stdout order **1,2,3,4,5** is required, use **forEachOrdered(System.out::println)**. If only the resulting data is needed, using **toList()** is a clearer choice.

**peek(...)** is also not an auditing mechanism guaranteed to be called once per element in order; Stream may optimize away producing certain elements when the terminal operation does not need them. Use **peek** mainly for observation/debugging, not to hold critical business logic.

## 8. Proper reduction with parallel processing

When using **reduce(identity, accumulator)**, the accumulator must satisfy **associative** and **stateless** requirements; the identity must be correct for the combining operation. For non-overflowing integer summation, addition is usually the natural choice:

~~~java
long total = LongStream.rangeClosed(1, 1_000)
        .parallel()
        .reduce(0L, Long::sum);
// total == 500500L
~~~

This is an illustrative snippet; **java.util.stream.LongStream** must be imported. The system can compute partial sums and combine them while still obtaining the mathematically equivalent result when the **long** range is sufficient.

**Do not use subtraction as a general reducer when expecting left-to-right evaluation semantics:**

~~~java
// WRONG assumption about associativity:
int value = IntStream.of(10, 3, 2)
        .parallel()
        .reduce(0, (a, b) -> a - b);
~~~

Subtraction is not associative: grouping **(10 - 3) - 2** differs from **10 - (3 - 2)**. Therefore, this is not a suitable reduction for results to be independent of splitting/combining. The issue here is **having the right combining operation**, not just turning parallel on or off.

### 8.1. double and addition order rounding errors

**double** addition rounds according to IEEE 754; therefore, mathematical real-number associativity is not completely preserved in machine arithmetic:

~~~java
double a = (1e16 + 1.0) + (-1e16); // may become 0.0
double b = 1e16 + (1.0 + (-1e16)); // usually also becomes 0.0

// Clearer example of ordering:
double first = (1e16 + 1.0) - 1e16; // 0.0
double second = (1e16 - 1e16) + 1.0; // 1.0
~~~

The expressions above illustrate **rounding error**, not a standalone program. A parallel reduction summing **double** values may group additions differently from a sequential loop and produce results differing by a few bits. For typical double summation, **DoubleStream.sum()** may use compensated summation to improve accuracy over naive summation, though **it does not guarantee exact precision or the exact same addition order across all runs**.

If business logic requires **exact decimals** (especially money), choose **BigDecimal** or integers in the defined smallest unit; do not use parallel as a fix for floating-point error.

### 8.2. Collector and combiner

**collect(...)** using a valid collector can aggregate elements in parallel without needing an unprotected shared container. For example:

~~~java
Map<Integer, Long> counts = names.parallelStream()
        .collect(Collectors.groupingBy(
                String::length,
                TreeMap::new,
                Collectors.counting()));
~~~

This is an illustrative snippet; **Map**, **TreeMap**, **Collectors**, and a declared **List<String> names** are required. **groupingBy** uses a Collector to split/combine results; it does not require all threads to directly update the same **TreeMap**.

A **custom Collector** must have a supplier that creates a new container, an accumulator that adds elements, a combiner that properly merges state, and a valid finisher. **Do not declare Collector.Characteristics.CONCURRENT** for an ordinary mutable ArrayList, HashMap, or StringBuilder without a mechanism guaranteeing safe concurrent updates to the same container.

## 9. Complete example: grouping count in a parallel stream

Save as **ParallelGroupingDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ParallelGroupingDemo {
    public static void main(String[] args) {
        List<String> names = List.of(
                "Java", "Kotlin", "Go", "Rust", "JavaScript"
        );

        Map<Integer, Long> counts = names.parallelStream()
                .collect(Collectors.groupingBy(
                        String::length,
                        TreeMap::new,
                        Collectors.counting()
                ));

        System.out.println("grouped=" + counts);
    }
}
~~~

~~~bash
javac -encoding UTF-8 ParallelGroupingDemo.java
java ParallelGroupingDemo
~~~

**Stdout:**

~~~text
grouped={2=1, 4=2, 6=1, 10=1}
~~~

**Why is it stable?** **TreeMap** sorts keys in ascending order; **String.length()** is deterministic for this input; each name is counted exactly once. Using **parallelStream()** does not force the aggregated result to have a varying merge order in the output.

Note: **groupingBy(...)** is not a concurrent collector by default; on large data it can incur map merging overhead. For some problems, **groupingByConcurrent(...)** may be suitable when order does not matter, but you must verify result characteristics and application needs before switching. Do not switch simply because you see the word "parallel".

## 10. How does a parallel stream use threads?

In common JDK implementations, parallel streams typically use the **Fork/Join** mechanism and **ForkJoinPool.commonPool()** to execute most of the work. This is an important implementation detail when analyzing performance, but **the Stream API does not guarantee that every call always uses a fixed set of threads, exact CPU count, or a specific designated pool**.

Do not treat **parallelStream()** as a background task scheduling API where you can:
- precisely control which thread executes each element;
- assign independent timeouts/cancellation per element;
- force each task into an application-managed executor;
- guarantee I/O access is concurrently bounded by quota or rate limit.

If a problem needs coordination mechanisms such as **ExecutorService**, **CompletableFuture**, external service throttling, timeouts, or retry policies, design an explicit concurrency layer rather than relying on parallel streams to solve it automatically.

**Do not default to using parallel streams for blocking I/O tasks** such as remote database queries, per-element HTTP calls, file writes, or long-held locks. Those operations can occupy workers, affect other work, and degrade overall throughput.

## 11. When is parallel likely to be beneficial?

A parallel stream is usually worth trying when the following conditions are met:

| Factor | Impact |
|---|---|
| **Sufficiently large source** | Initialization/splitting/merging overhead can be offset by computation volume |
| **Sufficiently heavy CPU-bound per-element work** | Independent work that can be distributed across multiple cores |
| **Easily splittable source** | Arrays, ArrayList, and IntStream.range are typically Spliterator-friendly |
| **No shared mutable state** | Avoids contention, race conditions, and nondeterministic results |
| **Suitable combining operation** | Associative reduction/collector and valid combiner |
| **No heavy ordering constraints** | Avoids overhead of certain stateful ordered operations |
| **Available CPU resources** | Avoids excessive competition with other tasks in the application |

**Situations where sequential should be preferred first:**
- Small datasets and very cheap processing like summing a few dozen numbers.
- Tasks dependent on order/previous elements, having shared state, or requiring sequential side effects.
- Hard-to-split sources or pipelines with many **sorted**, **limit**, **skip**, **distinct** operations that must preserve ordering constraints.
- Blocking/I/O calls, semaphores, transaction contexts, or thread-bound state.
- Server applications handling many concurrent requests; adding parallel per request can cause the entire system to contend for CPU.

A simple **map operation on 100 elements** is usually not enough basis to claim parallel is faster. Conversely, a heavy independent computation over millions of elements may be worth benchmarking. **Only real measurement results decide.**

### 11.1. Why do naive benchmarks easily mislead?

The first time the JVM runs code, it may be affected by **class loading, JIT compilation, memory allocation, and GC**. If you just run once with **System.nanoTime()** and draw a conclusion, the result easily depends on CPU temperature, system load, JIT warm-up, and how data was generated.

When performance truly matters:
1. Use a dataset representative of production, including size distribution and filter pass rate.
2. Compare **the same correct algorithm**, changing only sequential/parallel mode.
3. Warm up adequately, run multiple iterations, and measure result distributions rather than a single number.
4. Inspect **throughput**, **latency**, CPU utilization, allocation, and impact on other workloads.
5. For serious Java benchmarking, use an appropriate tool like **JMH** to minimize distortion from JVM optimizations.

Do not measure by printing thread names to the console inside each **map(...)**: logging/synchronization itself skews the measurement and does not guarantee observing execution order.

## 12. Frequently asked questions and common mistakes

### 12.1. What happens if parallel() is called in the middle and sequential() at the end?

~~~java
long sum = LongStream.rangeClosed(1, 1_000)
        .parallel()
        .filter(x -> x % 2 == 0)
        .sequential()
        .sum();
~~~

**The entire final pipeline is in sequential mode**; there is no contract that **filter(...)** ran in parallel and only **sum()** ran sequentially. **parallel() and sequential() are modes of the pipeline prior to the terminal operation.**

### 12.2. Does calling sequential() always change the result?

**No.** For pure pipelines, operations with deterministic contracts, and ordered sources, results are generally equivalent regardless of mode. However, intentionally nondeterministic operations such as **findAny**, side effects with unguaranteed observation order, or floating-point rounding differences can produce variations consistent with the API contract.

### 12.3. Is calling parallelStream() guaranteed to be faster?

**No.** It is a request/capability for parallel execution, not a guarantee of performance, worker count, or speedup. Only confirm via benchmarks.

### 12.4. Can a Stream be reused to test both modes?

~~~java
// WRONG if pipeline has already been consumed:
Stream<Integer> stream = values.stream();
long a = stream.count();
long b = stream.parallel().count(); // Cannot reuse Stream
~~~

This is an illustrative error snippet, assuming **values** is a List and Stream is imported. After a terminal operation, the stream has been consumed; a subsequent terminal call can throw **IllegalStateException**. Create a fresh **values.stream()** for each trial.

### 12.5. Can two variables hold the same stream and run in two modes?

Do not branch/reuse the same pipeline to invoke multiple terminal operations:

~~~java
// WRONG regarding Stream lifecycle: two variables may share the pipeline.
Stream<Integer> s = values.stream();
Stream<Integer> p = s.parallel();
Stream<Integer> q = s.sequential();
// Do not use p and q for two separate terminal calls.
~~~

**parallel()/sequential() may return the same stream object or mutate pipeline state**; the contract does not promise always creating an independent new pipeline. Recreate the stream from the source for each run.

### 12.6. Why does code with forEach work sequentially but fail in parallel?

If the accumulator/sink is shared and not thread-safe, updates can occur concurrently. Parallel **forEach** order is also not guaranteed. Switch to **map/filter then collect/toList**, or use an appropriate concurrency architecture when side effects are required.

### 12.7. Is unordered() the same as sequential()?

**No.** **unordered()** changes the encounter order constraint; **sequential()** changes the execution mode. A stream can be **parallel and ordered**, **parallel and unordered**, **sequential and ordered**, or **sequential and unordered**.

### 12.8. Does parallelStream make the whole application run in parallel?

**No.** It only sets the mode for the pipeline being constructed. Other application work, API calls, database transactions, or other Streams do not automatically switch to parallel.

### 12.9. Should Thread.sleep or HTTP calls be put inside map to demonstrate parallel?

Examples using sleep easily lead learners to draw wrong conclusions about speed because they depend on pools, scheduling, and I/O. This lesson prioritizes **pure computation** examples with deterministic results. For production code, avoid mixing Stream data transformations with blocking I/O or hard-to-control side effects.

### 12.10. If a parallel stream fails in one branch, do the remaining branches stop immediately?

Do not build logic requiring **certainty that no other side effects occur after one branch fails**. Other chunks of work may already be underway. Avoid non-idempotent side effects in pipelines and use dedicated coordination/cancellation mechanisms if the problem demands strict control.

## 13. Exercises with answers

Given source:

~~~java
List<Integer> data = List.of(1, 2, 3, 4, 5, 6);
~~~

Assume **java.util.List** is imported.

**Question 1.** What is the value of **data.stream().parallel().sequential().isParallel()**?

**Question 2.** What is the value of **data.stream().sequential().parallel().isParallel()**?

**Question 3.** With **data.parallelStream().filter(x -> x % 2 == 0).toList()**, in what order is the result?

**Question 4.** With **data.parallelStream().filter(x -> x > 2).findFirst()**, what element is found?

**Question 5.** Can you assert that **data.parallelStream().filter(x -> x > 2).findAny()** always returns **3**?

**Question 6.** Why is using a **shared ArrayList** in **parallelStream().forEach(shared::add)** unsafe? What alternative should be chosen?

**Question 7.** If a pipeline has **parallel().map(...).sequential().sum()**, is the **map** stage guaranteed to run in parallel?

**Question 8.** When finding the **first 100 elements in order**, should you call **unordered()** just to speed up **parallel().limit(100)**?

**Answers:**

1. **false**, because the last mode switch is sequential.
2. **true**, because the last mode switch is parallel.
3. **[2, 4, 6]**. The List source has an encounter order; the toList result preserves logical order even though work may be executed in parallel.
4. **3**, because **findFirst** enforces the first-element rule in encounter order.
5. **No**; **findAny** is allowed to return **3, 4, 5, or 6**.
6. **ArrayList** is not thread-safe when multiple actions write concurrently. Use **filter(...).toList()** or **collect(...)** with an appropriate Collector.
7. **No**. The final pipeline has sequential mode; **an earlier parallel() does not create a separate execution region for map**.
8. **No**, because dropping ordering changes the "first in order" requirement. Only drop the constraint when business logic accepts any 100 elements.

## 14. Key takeaways and official documentation

- **Collection.stream()** creates a sequential stream; **Collection.parallelStream()** returns a **possibly** parallel stream per the Collection contract.
- **BaseStream.parallel()** sets parallel mode; **BaseStream.sequential()** sets sequential mode; **isParallel()** checks the mode a terminal operation would use.
- **The last mode switch governs the entire pipeline**. Both are intermediate operations, not points that execute part of the pipeline immediately.
- **Parallel does not break all ordering guarantees**: read each operation's contract. **toList/findFirst/forEachOrdered** have encounter order guarantees when the source is ordered; **forEach/findAny** do not.
- **Avoid shared mutable state**; prefer stateless lambdas, non-interference with the source, and valid reducers/collectors.
- **Choose parallel based on real benchmarks**, because performance depends on source size, operation cost, data splittability, ordering requirements, and CPU load.

All presented APIs are available in current Java:

- [BaseStream — parallel(), sequential(), isParallel(), unordered() (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html)
- [Collection — stream() and parallelStream() (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html)
- [Stream — forEach/forEachOrdered/findFirst/findAny/toList (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [java.util.stream — Parallelism, Ordering, and Side-effects (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [IntStream and LongStream (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
