# Conditions of Sufficiently Large, Easily Splittable Data and Sufficiently Heavy Work for Parallel Streams

## 1. When should Parallel Streams be used?

In Java, `parallelStream()` or `stream.parallel()` puts a Stream pipeline into **parallel processing mode**. Instead of a single execution thread processing all elements, the library can split the source into multiple chunks, process them across multiple workers, and combine the results. Parallel mode **does not guarantee** that each element runs on a separate thread, that all CPU cores are utilized, or that it is faster than a sequential pipeline.

The three most important conditions to consider when using Parallel Streams are:

1. **Sufficiently large data** so that useful processing time offsets the overhead of initialization, splitting, coordination, and combining results.
2. **Easily splittable data source** into relatively balanced chunks that can be traversed independently with low splitting overhead.
3. **Sufficiently heavy work per element**, typically independent CPU computation, so there is enough real work running across workers.

These are **conditions to examine**, not three checks that guarantee speedup. Outcomes also depend on the algorithm, terminal operation, memory, ordering requirements, available CPU cores, and concurrent application load.

For example: computing prime numbers over a large range is CPU work that can be split by each number; conversely, simply adding a few hundred numbers with `sum()` is very fast sequentially, so parallel overhead easily exceeds the time saved.

### 1.1. A cost model for thinking accurately

Consider total time in approximate components:

```text
T_sequential ≈ T_traverse_source + T_process

T_parallel   ≈ T_split_source + T_coordinate
             + T_process_on_branches
             + T_combine_results + T_sync/memory
```

A symbolic interpretation:

```text
T_sequential ≈ N × C
T_parallel   ≈ O + (N × C) / P_effective + M
```

Where `N` is the number of elements, `C` is the cost to process one element, `O` is splitting and coordination overhead, `P_effective` is effective parallelism (not necessarily equal to CPU count), and `M` is the cost of combining, synchronization, and memory access. This is only a **model for identifying influencing factors**, not an exact timing prediction formula for Java Streams.

If `N` increases while `C` is near zero, overhead may still dominate. If `N` is moderate while `C` is large and the source splits very evenly, parallel may still be beneficial. **There is no universal threshold like "use parallel above 1,000/10,000 elements".** Thresholds must be measured with the actual data, logic, and runtime environment.

## 2. First condition: sufficiently large data

### 2.1. "Sufficiently large" means large relative to overhead

Parallel mode incurs overhead for partitioning, dispatching work to workers, coordination, sometimes allocating temporary containers, and merging. With simple operations:

```java
long sum = java.util.stream.LongStream.rangeClosed(1, 10_000)
    .parallel()
    .sum();
```

The pipeline can be completely correct yet not necessarily faster than:

```java
long sum = java.util.stream.LongStream.rangeClosed(1, 10_000)
    .sum();
```

A `long` addition is very cheap; even with much larger inputs, memory bandwidth, loop optimizations, and worker overhead can still keep the sequential version competitive. The illustrative example above is only a snippet, not a benchmark claim for all machines.

### 2.2. Consider elements per branch, not just total size

A set of one million elements can fit well when each element uses enough CPU and splits evenly. But if too many tiny branches must be created, scheduling and merging time can outweigh the benefit. Conversely, fewer elements where each element is a heavy CPU calculation can still yield substantial work.

Prioritize checking:

- **Actual workload:** number of elements multiplied by the computational cost of each element.
- **Uniformity:** if a few elements are very heavy while most are very light, workers finishing early may wait on the heaviest branch.
- **Truly available cores:** container CPU-limited machines, heavily loaded machines, or services handling many concurrent requests may have no spare capacity.
- **Proportion of work in the whole request:** speeding up a processing step that takes very little of total time will barely improve overall latency.

For example, total request time is 200 ms, of which 180 ms is I/O and only 20 ms is computation. Even if computation speeds up by 2×, ideal latency drops by only 10 ms (to 190 ms), not counting overhead; you cannot conclude solely from element count.

### 2.3. Evaluate across multiple input sizes

Do not measure just one dataset. Test sizes representative of real load: small, medium, large, and skewed distributions. Track **processing time**, CPU, allocation/GC pressure, memory, and variance across runs; memory limits or contention can reverse the result.

## 3. Second condition: data source is easily splittable with `Spliterator`

### 3.1. `Spliterator.trySplit()` creates separate units of work

Java Streams rely on the source's `Spliterator` to traverse and support splitting. `trySplit()` can return another `Spliterator` responsible for a portion of untraversed elements, or return `null` when it cannot or chooses not to split further. A suitable source generally has the ability to:

- Split at **low cost**, without having to traverse most of the data just to find a cut point.
- Split into **relatively balanced** parts (in terms of actual work), reducing cases where one worker remains busy while others sit idle.
- Let branches traverse elements **independently**, with minimal locks or contention.
- Accurately or closely estimate remaining element count to guide further splitting decisions.

The characteristics `Spliterator.SIZED` and `Spliterator.SUBSIZED` help describe size:

- **`SIZED`:** the spliterator's size estimate is exact by contract when no invalid source modifications have occurred.
- **`SUBSIZED`:** child spliterators obtained from splitting are also `SIZED` and `SUBSIZED`.

These two characteristics help certain partitioning algorithms work more effectively, but **do not by themselves guarantee speedup**; balance and `trySplit()` cost still matter. A source lacking `SUBSIZED` also **does not mean it cannot run in parallel**.

### 3.2. Comparing some common sources

| Source | Splitting tendency | Notes |
| --- | --- | --- |
| `IntStream.range(...)`, `LongStream.range(...)` | Typically splits fast by index range | Very suitable for testing independent arithmetic tasks. |
| Arrays and `ArrayList` | Indexed access, known size | Typically easy to slice into nearly balanced ranges. |
| `LinkedList` | No efficient random access; splitting can be costlier | Still supports `trySplit()`, but do not assume parity with arrays. |
| `HashSet`/`HashMap` | Has split support, but characteristics and distribution differ from indexed sources | Must measure with real size, hash distribution, and processing. |
| Dynamically generated sources, iterators, or I/O | May have unknown size or split poorly | Do not assume suitable just because `parallel()` API exists. |

Differences depend on source type **and** JDK implementation. Avoid turning this table into an absolute rule. With external sources like files, databases, and APIs, I/O bottlenecks, connections, and backpressure usually require dedicated design.

### 3.3. Inspecting characteristics when diagnosing

```java
Spliterator.OfInt split = IntStream.rangeClosed(2, 100_000)
    .spliterator();

boolean sized = split.hasCharacteristics(Spliterator.SIZED);
boolean subsized = split.hasCharacteristics(Spliterator.SUBSIZED);
```

The code snippet uses `java.util.Spliterator` and `java.util.stream.IntStream`. Flags can be inspected via the API above, but speed measurement answers whether that source truly fits the specific problem.

**Do not re-traverse the same spliterator after it has been used to produce another result.** It is an element-consuming mechanism for one calculation, similar to how a Stream can only run one terminal operation.

## 4. Third condition: per-element work is sufficiently heavy

### 4.1. Independent CPU work is the clearest candidate

Problems well suited to parallelism include relatively heavy arithmetic computation, primality testing, independent per-element scoring, CPU simulations, or image processing on disjoint regions (with controlled memory access).

Example primality test by trial division:

```java
static boolean isPrime(int number) {
    if (number < 2) return false;
    if (number == 2) return true;
    if (number % 2 == 0) return false;

    for (int divisor = 3; divisor <= number / divisor; divisor += 2) {
        if (number % divisor == 0) return false;
    }
    return true;
}
```

Each number can be checked independently. This is CPU computation; when the number set is sufficiently large, workers can process many elements without updating shared variables. The complete code in section 7 illustrates both sequential and parallel modes.

### 4.2. Light work does not automatically get faster in parallel

For example, merely checking positive numbers, adding 1, or mapping an already-available field may take less time than organizing workers. In particular, `map(x -> x + 1)` on `Stream<Integer>` can incur boxing/unboxing; when processing only primitives, prefer `IntStream`, `LongStream`, and `DoubleStream` to reduce unnecessary object creation.

### 4.3. I/O-waiting work is not a default candidate

Calling HTTP, JDBC, or blocking file reads per element inside `parallelStream()` can stall workers, cause connection pool contention, and make timeout/retry control difficult. Parallel Streams work best when processing functions are **CPU-bound, stateless, and do not cause prolonged blocking**. If the bottleneck is I/O, evaluate bounded concurrency, connection pools, and async/concurrent mechanisms suited to the application; do not use `parallel()` as an automatic way to speed up every task.

## 5. Additional conditions: easy-to-combine results, low contention, few ordering constraints

### 5.1. Combining must be correct and cheap enough

Terminal operations such as `sum()`, `count()`, `min()`, or reductions with associative combining operations are usually favorable because each branch computes a temporary result and merges quickly.

```java
long sum = LongStream.rangeClosed(1, 1_000_000)
    .parallel()
    .sum();
```

A fast combine itself **does not** mean this example speeds up; per-element processing is also very light. A combine step that spends time allocating, merging millions of `Map` entries, or requiring synchronization locks can erase the benefit of multi-branch processing.

With `reduce(identity, accumulator)`, `identity` must be neutral and the combining operation must be associative. With a custom `Collector`, the supplier must create independent containers, and accumulator and combiner must have a consistent contract; do not add/write a default value every time a branch is created. Choose `Collectors.groupingByConcurrent` or `toConcurrentMap` only when the problem fits concurrent reduction and does not require preserving the corresponding order; do not treat them as default replacements for every grouping.

### 5.2. Do not rely on lambda completion order

A Stream with an encounter order can still process elements **out of chronological order** when running in parallel. Operations with encounter-order constraints such as `forEachOrdered`, `findFirst`, `limit`, `skip`, or some stateful steps like `sorted`/`distinct` can add synchronization/buffering cost and reduce parallel benefits, depending on the pipeline.

- `forEach()` on a parallel stream **does not guarantee** side-effect order.
- `forEachOrdered()` preserves encounter order but can reduce useful parallelism.
- `findAny()` allows selecting any matching element when problem semantics allow; `findFirst()` must prioritize the first element in encounter order.
- `unordered()` can relax some constraints for specific operations, **only use when the result does not require order**.
- `sorted()` or `distinct()` can still run in parallel but may incur state overhead; do not conclude they are always slow or always fast.

If results must be collected in exact order, choose a terminal operation and collector with the corresponding ordering contract and **benchmark** the full path.

### 5.3. Avoid shared state and contention

**Wrong:**

```java
List<Integer> result = new ArrayList<>();
numbers.parallelStream().forEach(result::add);
```

`ArrayList` is not safe for multiple threads adding elements concurrently; it can lose data, corrupt structure, or yield unpredictable results.

**Right when collecting a list:**

```java
List<Integer> result = numbers.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
```

These are illustrative code snippets, assuming `numbers`, `List`, `ArrayList`, and `Collectors` are declared/imported. The `collect` form lets the library handle temporary containers and merge them according to the collector contract. Do not rely on the concrete `List` type or mutability returned by `Collectors.toList()`.

Synchronization/atomics can be used to avoid data races, but frequent updates to a shared variable create **contention** and defeat speedup. For summation, usually prefer `mapToLong(...).sum()` or a pure `reduce`.

**Whether sequential or parallel**, lambdas must be non-interfering (do not modify the source being traversed unless the source has a concurrent contract) and mostly stateless; avoid mutable caches, incrementing global variables, or depending on the call count/order of `map`/`filter`.

## 6. System limits that can reverse the benefit

Parallelism uses shared processing resources. A standalone batch program and a service handling hundreds of concurrent requests can observe different performance results on the same algorithm.

- **Truly available CPU:** `Runtime.getRuntime().availableProcessors()` only reports the number of processors visible to the JVM; it is not a guarantee of free CPU share or speedup.
- **JVM and environment:** common implementations use Fork/Join, often involving the common pool; do not assume a specific thread count, splitting schedule, or worker policy is a fixed contract of `Stream`.
- **Concurrent load:** multiple requests calling `parallelStream()` simultaneously can contend for CPU and worker resources. Measure service-wide throughput and percentile latencies, not just a single isolated request.
- **Memory/GC:** multiple branches can allocate extra temporary objects and intermediate containers; if a pipeline is memory-bandwidth bound, adding threads may not help.
- **Work skew:** equal element counts split across branches do not guarantee equal CPU per branch; a different partitioning design may be needed if element costs are heavily skewed.

Do not rely on `parallel()` to limit concurrent requests or replace queue design. The scope of this lesson is **deciding when to use Parallel Streams for splittable aggregate computations**.

## 7. Complete Java example: comparing sequential and parallel results

Problem: count prime numbers in ranges `[2, 1_000]` and `[2, 100_000]`, using an independent primality test per number. `IntStream.rangeClosed` is a sized source that easily splits by numeric subranges. The terminal operation `count()` combines branch counts and requires no ordering.

Save to **ParallelStreamCriteriaDemo.java**. The example uses APIs available since Java 8, compiles with `javac --release 8` on JDKs supporting that flag, and runs on JDK 17+.

```java
import java.util.Spliterator;
import java.util.stream.IntStream;

public class ParallelStreamCriteriaDemo {
    static boolean isPrime(int number) {
        if (number < 2) {
            return false;
        }
        if (number == 2) {
            return true;
        }
        if (number % 2 == 0) {
            return false;
        }
        for (int divisor = 3; divisor <= number / divisor; divisor += 2) {
            if (number % divisor == 0) {
                return false;
            }
        }
        return true;
    }

    static long countPrimes(int upperBound, boolean parallel) {
        IntStream candidates = IntStream.rangeClosed(2, upperBound);
        if (parallel) {
            candidates = candidates.parallel();
        }
        return candidates
            .filter(ParallelStreamCriteriaDemo::isPrime)
            .count();
    }

    public static void main(String[] args) {
        int[] bounds = {1_000, 100_000};

        for (int n : bounds) {
            long sequentialCount = countPrimes(n, false);
            long parallelCount = countPrimes(n, true);
            System.out.println("N=" + n
                + ", sequential=" + sequentialCount
                + ", parallel=" + parallelCount
                + ", equal=" + (sequentialCount == parallelCount));
        }

        Spliterator.OfInt split =
            IntStream.rangeClosed(2, 100_000).spliterator();
        System.out.println("Range SIZED: "
            + split.hasCharacteristics(Spliterator.SIZED));
        System.out.println("Range SUBSIZED: "
            + split.hasCharacteristics(Spliterator.SUBSIZED));

        boolean parallelMode =
            IntStream.rangeClosed(2, 10).parallel().isParallel();
        System.out.println("Che do parallel: " + parallelMode);
    }
}
```

Compile/run in the directory containing the file:

```bash
javac -encoding UTF-8 ParallelStreamCriteriaDemo.java
java ParallelStreamCriteriaDemo
```

**Stdout:**

```text
N=1000, sequential=168, parallel=168, equal=true
N=100000, sequential=9592, parallel=9592, equal=true
Range SIZED: true
Range SUBSIZED: true
Che do parallel: true
```

**Explanation:**

1. `countPrimes` creates **a new stream on every call**. A Stream object that has executed a terminal operation cannot be reused.
2. `isPrime` only takes a number and returns `boolean`, without updating shared state. Primes are tested independently; the work is CPU-bound, suitable for trying parallel execution.
3. `IntStream.rangeClosed` splits by numeric range and avoids boxing of `Stream<Integer>`; the two characteristics `SIZED`/`SUBSIZED` are observed from the range's spliterator.
4. `count()` returns the same result in both modes because counting does not depend on number completion order.
5. `parallel().isParallel()` returns `true` because pipeline mode is enabled; that **does not prove** the program ran on multiple threads or sped up.
6. The two counts `168` and `9_592` are deterministic arithmetic results for those ranges. The program **does not measure time**, because a correct result alone cannot prove a performance benefit.

### 7.1. Quick timing for exploration, not a conclusive benchmark

You can time once for preliminary observation, but **do not hardcode timing values in stdout** because they depend on machine, system load, and JIT/GC state:

```java
long start = System.nanoTime();
long answer = countPrimes(100_000, true);
long elapsedNanos = System.nanoTime() - start;
System.out.println("Ket qua: " + answer);
System.out.println("Elapsed ns: " + elapsedNanos);
```

This is an illustrative snippet placed **inside `main` of `ParallelStreamCriteriaDemo`**; it is not a standalone program. To compare modes, run both `false` and `true` with the same input; warm up the JVM first, measure multiple iterations, and verify identical results. Do not draw conclusions from a single `System.nanoTime()` call because JIT optimization, garbage collection, turbo boost, and the scheduler cause measurements to fluctuate. For reliable microbenchmark comparisons, use **JMH (Java Microbenchmark Harness)** with proper warmup, measurement, and forks/blackhole configuration.

If production request latency matters, also measure when many requests execute concurrently and when the system is CPU- or memory-constrained. A quick measurement on a development machine **is not enough** to decide production configuration.

## 8. Practical scenarios for choosing

| Work | Key signals | Selection guidance |
| --- | --- | --- |
| Summing a few hundred/thousand integers | Each element is too light, `sum` is very cheap | Start with sequential; do not enable parallel just because there are many elements. |
| Checking many independent primes | Substantial CPU; `range` splits easily; `count` combines cheaply | Reasonable candidate for parallel benchmarking. |
| Processing a large `ArrayList` with pure CPU hashing/scoring | Splittable source, each element has significant compute cost | Test sequential and parallel; measure CPU, GC, and latency. |
| Traversing `LinkedList` to extract a simple property | Less favorable splitting than indexed sources; light work | Usually prefer sequential or revisit data structure; measure. |
| HTTP/JDBC query per element | Blocking I/O and connection limits | Consider controlled concurrency/I/O mechanisms; do not default to parallel Stream. |
| `groupingBy` into a large `Map` | Merging temporary maps can cost memory/CPU | Measure combiner time too; consider algorithm/collector matching requirements. |
| Mandatory ordered processing using `forEachOrdered` | Ordering constraints can reduce benefits | Identify exactly where order is needed before using parallel. |
| CPU-saturated web service | Requests contend for CPU with each other | Measure system-wide throughput/latency; do not add parallelism mechanically. |

The table presents **technical hypotheses to verify**, not a performance verdict for every JDK and hardware setup.

## 9. Decision checklist and reading measurement results

Before changing `stream()` to `parallelStream()`, answer sequentially:

1. **Is the result correct?** Are per-element calculations independent, lambdas stateless/non-interfering, and reduction/combining associative with a valid identity? Are sequential and parallel outputs equivalent per business requirements?
2. **Is the data large enough?** Are element count and processing heaviness enough to offset overhead? Is data skewed so only a few branches are very heavy?
3. **Does it split well?** Can `Spliterator` perform `trySplit()` fast into relatively balanced segments? Is the source easy to traverse independently without locks/I/O limits?
4. **Is the task heavy enough and primarily CPU?** Have blocking, contention, shared mutable state, and unnecessary boxing/allocation been avoided?
5. **Is combining cheap?** Can `reduce`/`collect` parallelize cleanly under contract? Is there a `sorted`, `distinct`, or ordering step adding synchronization/buffering?
6. **Does the environment have resources?** Are there enough truly available CPUs, memory, and suitable concurrent load levels?
7. **Is the measurement fair?** Have you warmed up, repeated many times, tested multiple sizes, compared latency/throughput/GC in a realistic environment, and verified answers?
8. **Is the gain worth keeping?** Is the time reduction large and consistent enough to justify added complexity, contention risk, and resource cost?

Compute `speedup = T_sequential / T_parallel` from reliable measurements. For a **hypothetical** example of `T_sequential=120 ms` and `T_parallel=60 ms`, speedup is `2×`; if `T_parallel=150 ms`, speedup is `0.8×` (slower). Do not call a tiny difference a real improvement if it falls within measurement noise or sharply raises system-wide CPU consumption.

Do not equate **throughput** with **latency**: a single request might finish faster using multiple CPUs, while the whole system handles fewer requests per second due to resource contention.

## 10. Common mistakes and self-practice questions

**Common mistakes:**

- Using arbitrary element-count thresholds like "over 10,000 means parallel" without considering processing cost, source type, and machine.
- Assuming `parallel().isParallel()` confirms multi-core usage; in fact it only confirms the mode.
- Using a parallel stream and mutating a shared `ArrayList` or counter inside `forEach`.
- Using `reduce`/`Collector` with a wrong combiner or wrong identity causing results to depend on partitioning.
- Ignoring the cost of `groupingBy`, `sorted`, `distinct`, or `forEachOrdered` in the pipeline.
- Measuring once without warm-up, without checking the answer, or comparing under unequal load.
- Believing `SIZED/SUBSIZED` sources always yield speedup, or sources without them cannot run in parallel.
- Enabling parallel at every point in a multi-request service contending for CPU without measuring application-wide impact.

**Self-practice:**

1. **There are 100 elements, each costing 20 ms of independent CPU work. Should parallel definitely be used?** No. It may be a candidate if multiple CPUs are free, splitting is good, and the combiner is cheap, but you must measure. Work skew and contention still matter.
2. **There are ten million elements, each only adding 1. Is parallel guaranteed to be faster?** No. Coordination overhead, memory bandwidth, and sequential optimizations can dominate.
3. **Why does `IntStream.range` usually split better than a custom unknown-size iterator?** Because the source knows its indices/bounds and can split ranges quickly into segments of predictable size.
4. **Does `forEachOrdered` preserve order?** Yes, according to the source's encounter order when defined; the ordering cost can reduce parallel benefit.
5. **If two versions give the exact same result, can you conclude parallel is better?** No. Correctness and performance are two separate checks, both necessary.

## 11. API documentation and performance measurement

The APIs below have existed since Java 8 and remain maintained; links point to modern JDK docs to ensure accurate contracts:

- [Java Stream package — Parallelism, non-interference, ordering](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html).
- [`Stream` — intermediate, terminal, and reduction operations](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
- [`Spliterator` — `trySplit`, `SIZED`, `SUBSIZED`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html).
- [JMH — Java Microbenchmark Harness (OpenJDK)](https://openjdk.org/projects/code-tools/jmh/) for microbenchmarking with warmup/forks.
