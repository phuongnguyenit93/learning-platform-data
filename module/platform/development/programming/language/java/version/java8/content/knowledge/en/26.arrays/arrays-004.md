# Arrays.parallelSetAll and Side-Effect Limits (Java 8)

`Arrays.parallelSetAll` is a method in `java.util.Arrays`, available since Java 8 and **still supported in modern Java**. It assigns values to **each position in an existing array**, using a `generator(index)` function to compute the corresponding element. Unlike a regular `for` loop or sequential `Arrays.setAll`, `Arrays.parallelSetAll` **allows multiple indices to be processed in parallel**.

The safest way to use it is to make the generator a **deterministic function with no uncontrolled side effects**, depending only on the index and **stable** read-only data. A generator that reads positions currently being updated, increments a counter to determine values, appends to a shared `ArrayList`, or writes to a database in order will make results depend on execution scheduling, create data races, lose data, or degrade performance.

This lesson focuses on **how it works**, **which side effects are allowed and which must not be relied upon**, **how to write safe generators**, **exception handling**, **choosing between sequential and parallel**, and **testing results independently of execution order**. The standalone examples use Java 8 APIs and have been verified to compile and run at `--release 8`.

## 1. Mental Model: Each Index Determines One Element

Suppose you have an array of length 8 and want to generate squared index values:

```java
int[] squares = new int[8];
Arrays.parallelSetAll(squares, index -> index * index);
```

When successful, the array contains:

```text
index:     0  1  2  3   4   5   6   7
generator: 0  1  4  9  16  25  36  49
result:    0  1  4  9  16  25  36  49
```

**What is guaranteed about the result** is that each position corresponds to the generator value for that index, assuming the generator computes properly without conflicts or exceptions. **What is not guaranteed** is that the generator for index 0 runs before index 1, or that the callback runs on a fixed thread. Two tasks may finish in a different order while the final array remains correct.

Conceptual diagram:

```text
Target array:    [ ?, ?, ?, ?, ?, ?, ?, ? ]
                     │
        split indices 0..length-1
                     │
          ┌──────────┼──────────┐
       group A    group B    group C
          │           │           │
      generator    generator    generator
      (index)      (index)      (index)
          └──────────┼──────────┘
                     │
       write value at array[index] itself
                     │
                target complete
```

This diagram is **not a mandatory execution schedule** of any JDK. Worker count, index partitioning, and callback ordering are implementation details; do not write logic relying on those assumptions.

## 2. Four Supported Overloads and Generator Types

In Java 8, `Arrays.parallelSetAll` has four primary overloads:

| Target array | Generator function type | Return value from lambda |
| --- | --- | --- |
| `T[]` | `IntFunction<? extends T>` | Object of type `T` or subtype |
| `int[]` | `IntUnaryOperator` | `int` |
| `long[]` | `IntToLongFunction` | `long` |
| `double[]` | `IntToDoubleFunction` | `double` |

API signatures:

```java
// Abbreviated API signatures, not a standalone Java class.
static <T> void parallelSetAll(
    T[] array, IntFunction<? extends T> generator);

static void parallelSetAll(
    int[] array, IntUnaryOperator generator);

static void parallelSetAll(
    long[] array, IntToLongFunction generator);

static void parallelSetAll(
    double[] array, IntToDoubleFunction generator);
```

**Easily confused details:**

- The argument to **all generators is the `int` index**, not the current value in the array.
- The method mutates **the passed-in array itself**, does not create a new array, and returns `void`.
- Valid indices run from `0` to `array.length - 1`. There are no indices to process if length is 0.
- For `T[]`, the generator may return `null` if the array type and business rules allow it. For `int[]`, `long[]`, `double[]`, elements are primitives so `null` does not apply.
- There are no direct overloads for `byte[]`, `short[]`, `char[]`, `boolean[]`, or `float[]` in this API. When those types need handling, choose a loop or another suitable approach.
- An invalid array or generator can cause the method to throw an exception; `Arrays` documentation specifies `NullPointerException` for a null array (unless stated otherwise) and separately notes a null generator.
- The method does not define operations like sorting or accumulation. It only asks "what is the value at this index?".

### Distinguishing Index and Element

```java
int[] numbers = {100, 200, 300};
Arrays.parallelSetAll(numbers, i -> i + 10);
// Result: [10, 11, 12], NOT [110, 210, 310].
```

In the call above, `i` is **0, 1, 2**, not **100, 200, 300**. If you want to transform based on old values, you must actively preserve the source before writing, as shown in a later example.

## 3. Comparing Arrays.setAll with Arrays.parallelSetAll

Java 8 provides a pair of APIs equivalent in **computing values by index**:

```java
// Two separate arrays, same pure generator.
int[] a = new int[8];
int[] b = new int[8];

Arrays.setAll(a, i -> i * i);
Arrays.parallelSetAll(b, i -> i * i);
```

Upon success with a deterministic generator, both `a` and `b` hold identical contents. The main difference is execution strategy.

| Aspect | `Arrays.setAll` | `Arrays.parallelSetAll` |
| --- | --- | --- |
| Processing model | Sequential by index | Can process multiple indices in parallel |
| Generator call order | Follows sequential progression | Must not rely on a specific order |
| Order-dependent side-effect generator | Even if observable, hard to maintain | **Unsafe** if relying on order |
| Small data / light computation | Usually simple, low overhead | May be slower due to coordination cost |
| Heavy, index-independent computation | Does not exploit parallelism here | May be beneficial, must benchmark |
| Output | Writes into the passed array | Writes into the passed array |
| On generator error | Array may be partially updated | Array is in an indeterminate state per contract |

**Do not simply swap `setAll` to `parallelSetAll` while keeping a generator with mutable state.** A function that works sequentially may break when multiple callbacks run concurrently.

## 4. Runnable Example: int, long, double, and Object[]

The file **`ParallelSetAllBasicsDemo.java`** generates values purely from indices. It compares `setAll`/`parallelSetAll` via `Arrays.equals`, checks all four array types, and tests a zero-length array.

```java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ParallelSetAllBasicsDemo {
    static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        int[] sequential = new int[8];
        int[] parallel = new int[8];

        Arrays.setAll(sequential, index -> index * index);
        Arrays.parallelSetAll(parallel, index -> index * index);
        require(Arrays.equals(sequential, parallel),
            "same indexed result");

        long[] largeValues = new long[4];
        Arrays.parallelSetAll(
            largeValues, index -> 1_000_000_000L * (index + 1));

        double[] fractions = new double[4];
        Arrays.parallelSetAll(fractions, index -> index * 0.25);

        String[] labels = new String[4];
        Arrays.parallelSetAll(labels,
            index -> (index % 2 == 0)
                ? "item-" + index : null);

        int[] empty = new int[0];
        AtomicInteger emptyCalls = new AtomicInteger();
        Arrays.parallelSetAll(empty, index -> {
            emptyCalls.incrementAndGet();
            return index;
        });
        require(emptyCalls.get() == 0, "empty array");

        System.out.println(
            "sequential=" + Arrays.toString(sequential));
        System.out.println(
            "parallel=" + Arrays.toString(parallel));
        System.out.println(
            "longs=" + Arrays.toString(largeValues));
        System.out.println(
            "doubles=" + Arrays.toString(fractions));
        System.out.println(
            "objects=" + Arrays.toString(labels));
        System.out.println(
            "emptyCalls=" + emptyCalls.get());
        System.out.println("PASS");
    }
}
```

Run with JDK 8 or higher:

```bash
javac -encoding UTF-8 ParallelSetAllBasicsDemo.java
java ParallelSetAllBasicsDemo
```

Or when using a newer JDK and verifying Java 8 API compatibility:

```bash
javac --release 8 -encoding UTF-8 ParallelSetAllBasicsDemo.java
java ParallelSetAllBasicsDemo
```

**Verified stdout:**

```text
sequential=[0, 1, 4, 9, 16, 25, 36, 49]
parallel=[0, 1, 4, 9, 16, 25, 36, 49]
longs=[1000000000, 2000000000, 3000000000, 4000000000]
doubles=[0.0, 0.25, 0.5, 0.75]
objects=[item-0, null, item-2, null]
emptyCalls=0
PASS
```

### Reading the Results

1. Squaring the index produces equal `int[]` arrays. There is no reason the result should depend on task splitting because `index * index` uses only the index.
2. For `long[]`, `1_000_000_000L` is a `long` literal; the product is computed in `long` arithmetic. Do not multiply in `int` and then cast to `long` when values can overflow.
3. For `double[]`, values `0.0, 0.25, 0.5, 0.75` have exact binary representations in this example, so printing is stable.
4. For `String[]`, returning `null` at odd indices is a **permitted result**, though a real application must decide whether downstream code accepts nulls.
5. For a length-0 array, there are no indices to process; the generator is never called. The counter in the example serves only for **testing**, not as a recommendation to use a shared counter for array values.

## 5. What Does "Limiting Side Effects" Mean?

The `Arrays.parallelSetAll` method itself **must write to the target array** — that is its intended side effect. Side-effect warnings focus on the **generator function**.

An ideal generator:

- Receives `index` and computes the value to store at that position.
- Reads only data that **does not change during the call**.
- Does not write to other indices and does not mutate a source array being read by other callbacks.
- Does not update shared mutable collections or counters to decide values.
- Does not depend on callback order, executing thread, or callback completion timing.
- Does not perform I/O or external side effects not designed for parallel invocation.
- Is easy to verify against a reference function: `expected[i] = f(i)`.

We can call this **relative statelessness/purity of the generator**. It can still read an immutable configuration table, a read-only source array, or constants; it does not have to be limited to arithmetic. The goal is that invoking the generator at any index first never alters the correct value of any remaining index.

### Safe Pattern

```java
// In a context with int[] result and final int multiplier.
Arrays.parallelSetAll(result, index -> index * multiplier);
```

Here, each index is independent. If `multiplier` is constant, the result is stable. If multiplication can overflow `int`, define an arithmetic policy such as `Math.multiplyExact` or switching the target array to `long[]`.

### Unsafe Pattern: Result Depending on a Shared Counter

```java
// COUNTER-EXAMPLE: do not use as position-based ID generation logic.
AtomicInteger next = new AtomicInteger();
int[] ids = new int[1000];

Arrays.parallelSetAll(
    ids, index -> next.incrementAndGet());
```

`AtomicInteger` makes each increment **atomic**, yet **does not guarantee ID 1 goes to index 0 and ID 2 goes to index 1**. Which index calls `incrementAndGet` first depends on execution scheduling. The result can be an arbitrary permutation of issued numbers rather than the desired positional mapping.

If you want `ids[i] = i + 1`, write it directly:

```java
Arrays.parallelSetAll(ids, index -> index + 1);
```

**Thread-safe does not mean deterministic by index.** Using synchronization primitives only ensures the safety of an individual update; it does not provide a fixed callback order.

## 6. Do Not Write to Shared ArrayList/HashMap Inside the Generator

A very common mistake is using the generator both to populate the array and to collect a "log" or "side result" in a collection:

```java
// COUNTER-EXAMPLE: side effect on a shared ArrayList.
List<Integer> visited = new ArrayList<>();
int[] output = new int[10000];

Arrays.parallelSetAll(output, index -> {
    visited.add(index); // Not thread-safe.
    return index * 2;
});
```

`ArrayList.add` is unsafe when multiple threads call it concurrently on an unsynchronized instance. Consequences include lost elements, inconsistent collection state, or exceptions; **there is no safety guarantee** just because each callback writes to a distinct slot in the target array.

Replacing it with `Collections.synchronizedList(...)` or a concurrent collection may avoid some data races, yet still introduces two issues:

1. **Insertion order is not index order.** Do not use the log list to infer `0, 1, 2, ...` in order.
2. **Contention/overhead.** Callbacks must share a single resource, reducing the benefit of splitting work.

If you genuinely need auxiliary data in a one-to-one relationship with indices, use an **auxiliary array** and write only `aux[index]` independently, or design a separate collection phase after computation. Adding side effects to a generator just to save one pass can make the application far harder to reason about.

### Writing to Other Indices Also Violates Ownership

`Arrays.parallelSetAll` is already responsible for assigning `array[index]`. If the generator writes:

```java
// COUNTER-EXAMPLE: do not write into another callback's slot.
Arrays.parallelSetAll(array, i -> {
    if (i + 1 < array.length) {
        array[i + 1] = 0;  // Another callback may write the same slot.
    }
    return i * 10;
});
```

then the value at index `i+1` can be raced on by two callbacks. The final array **is no longer guaranteed to reflect the index generator** you intended.

**Safe side-effect boundary:** let the API write to the assigned slot; the generator should not actively mutate the target or other shared mutable data.

## 7. Reading Old Values from the Array Being Written Is a Major Risk

Goal: from input array `[2, 4, 6, 8, 10]`, create a new array by multiplying the old value by three and adding the index.

How **not** to do it:

```java
// COUNTER-EXAMPLE: reading from the same array being modified by parallelSetAll.
int[] data = {2, 4, 6, 8, 10};
Arrays.parallelSetAll(
    data, i -> data[i] * 3 + i);
```

With this statement, the lambda reads `data[i]` while the `parallelSetAll` call itself is updating that array. For independent per-index lookups, it might happen to produce the expected result in some implementations, yet the design provides no **immutable input snapshot** and becomes very dangerous when extending the formula to values at other indices or adding another writer.

The bug becomes obvious when summing adjacent elements:

```java
// COUNTER-EXAMPLE: do not use to compute from a neighbor's old value.
int[] data = {1, 2, 3, 4};

Arrays.parallelSetAll(data, i ->
    i == 0 ? data[i] : data[i - 1] + data[i]);
```

If the callback for index 1 has already updated `data[1]` before the callback for index 2 reads `data[1]`, index 2 may read the **new value**; otherwise, it may read the **old value**. Different runs can produce different results. That differs from an "initial-snapshot transformation", which must produce `[1, 3, 5, 7]` in this example.

### The Right Way: Fix the Input, Write to a Separate Output

```java
// Illustrative code: source is not modified while running.
int[] source = {2, 4, 6, 8, 10};
int[] snapshot = Arrays.copyOf(source, source.length);
int[] result = new int[source.length];

Arrays.parallelSetAll(
    result, i -> snapshot[i] * 3 + i);
```

Benefits:

- `snapshot` **is never modified** during the computation.
- Each callback reads only `snapshot[i]` and returns the value for `result[i]`.
- Callbacks share no write state beyond their distinct target positions.
- `source` is preserved. If the generator fails, `source` is not turned into a half-old, half-new array.
- `result` can be verified independently against `source` and sequential execution.

If the source is already immutable and nothing else modifies it, copying just to prove immutability is unnecessary. In the example, copying makes the ownership condition explicit. If objects inside a reference source array are themselves mutable, copying the reference array is a **shallow copy** and does not make inner objects immutable.

## 8. Complete Example: Independent Generator and Large-Array Testing

The file **`IndependentGeneratorDemo.java`** combines the snapshot pattern with testing 10,000 indices. It uses an `AtomicInteger` counter **solely to verify callback count in the test**, not to compute array values.

```java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class IndependentGeneratorDemo {
    static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static int deterministic(int index) {
        return (index * 31 + 7) ^ 0x5A5A;
    }

    public static void main(String[] args) {
        int[] source = {2, 4, 6, 8, 10};
        int[] sourceSnapshot =
            Arrays.copyOf(source, source.length);
        int[] result = new int[source.length];

        Arrays.parallelSetAll(result,
            index -> sourceSnapshot[index] * 3 + index);

        require(Arrays.equals(
            result, new int[]{6, 13, 20, 27, 34}),
            "expected transform");
        require(Arrays.equals(source, sourceSnapshot),
            "source must not be modified");

        int[] parallel = new int[10_000];
        int[] sequential = new int[10_000];
        AtomicInteger calls = new AtomicInteger();

        Arrays.parallelSetAll(parallel, index -> {
            calls.incrementAndGet(); // test instrumentation only
            return deterministic(index);
        });

        Arrays.setAll(sequential,
            index -> deterministic(index));

        require(Arrays.equals(parallel, sequential),
            "parallel must equal sequential for pure generator");
        require(calls.get() == 10_000,
            "one callback per index");

        System.out.println(
            "source=" + Arrays.toString(source));
        System.out.println(
            "result=" + Arrays.toString(result));
        System.out.println(
            "largeEqual=" + Arrays.equals(parallel, sequential));
        System.out.println(
            "generatorCalls=" + calls.get());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 IndependentGeneratorDemo.java
java IndependentGeneratorDemo
```

Verified stdout:

```text
source=[2, 4, 6, 8, 10]
result=[6, 13, 20, 27, 34]
largeEqual=true
generatorCalls=10000
PASS
```

Meaningful assertions:

1. **Exact per-index value.** `sourceSnapshot[index] * 3 + index` produces `[6, 13, 20, 27, 34]`, a deterministic result.
2. **Source untouched.** `source` still equals `sourceSnapshot`, so producing the new result does not corrupt input data.
3. **Parallel equals sequential.** Two 10,000-element arrays, one using `Arrays.parallelSetAll` and one using `Arrays.setAll`, yield equal contents for the same index calculation.
4. **Verifiable call count on success.** The counter uses `AtomicInteger` because callbacks can execute concurrently; do not use a plain `int calls++` inside a parallel callback, as updates are non-atomic.
5. **No assertion on callback order.** Array results are determined by index, not by which index was processed first.

This test increases confidence in **correctness**, not that parallel is faster. Measuring performance requires a dedicated experiment with representative workloads and array sizes.

## 9. When the Generator Throws an Exception, the Array Is Not Transactional

A direct rule from the Java SE 8 `Arrays.parallelSetAll` documentation: if the generator throws an exception, the method throws an **unchecked exception** and the array is left in an **indeterminate state per the contract**.

This means:

- There is no automatic rollback to all pre-call values.
- There is no guarantee whether the entire array was updated or not.
- Do not claim "only elements before the failing index were updated": callbacks do not execute in a fixed index order.
- There is no guarantee that all other callbacks stop immediately at a deterministic point when one callback fails.
- Do not use an array that may be partially updated as a successful result.
- If a callback wrote external data to a Map, file, or database, those side effects are not automatically rolled back either.

Therefore, the safe rule when a generator can fail is **not to publish the new array to consumers before computation completes successfully**. If the old array must remain intact, create a separate target array, run `parallelSetAll` on the new array, and swap the reference only after no exceptions occur.

### Do Not Write Tests Assuming "x Elements Must Have Updated"

Suppose you intentionally throw an exception at index 3. Test code can **verify that an exception is thrown**, but must not rely on specific array contents after failure to infer overall progress. Do not print the array after an exception and treat stdout as a cross-JVM contract.

## 10. Complete Example: Exceptions and Null Generator

The file **`ParallelSetAllFailureDemo.java`** illustrates testing exceptions **without assuming array state upon failure**.

```java
import java.util.*;
import java.util.function.IntUnaryOperator;

public class ParallelSetAllFailureDemo {
    public static void main(String[] args) {
        int[] values = new int[8];
        Arrays.fill(values, -1);

        boolean errorCaught = false;

        try {
            Arrays.parallelSetAll(values, index -> {
                if (index == 3) {
                    throw new IllegalStateException("index 3 failed");
                }
                return index + 100;
            });
        } catch (RuntimeException ex) {
            errorCaught = true;
        }

        if (!errorCaught) {
            throw new AssertionError("generator must fail");
        }

        // Do not inspect values elements after failure:
        // array contents have no contract guarantee.

        boolean nullGeneratorCaught = false;
        try {
            Arrays.parallelSetAll(
                new int[2], (IntUnaryOperator) null);
        } catch (NullPointerException ex) {
            nullGeneratorCaught = true;
        }

        if (!nullGeneratorCaught) {
            throw new AssertionError("null generator");
        }

        System.out.println("errorCaught=" + errorCaught);
        System.out.println("contentsNotAssumed=true");
        System.out.println(
            "nullGeneratorCaught=" + nullGeneratorCaught);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ParallelSetAllFailureDemo.java
java ParallelSetAllFailureDemo
```

Verified stdout:

```text
errorCaught=true
contentsNotAssumed=true
nullGeneratorCaught=true
PASS
```

**Analysis:**

- With a generator throwing `IllegalStateException` at index 3, the test checks only **that the method did not complete normally**. Catching `RuntimeException` aligns with the API propagating an unchecked exception; avoid unnecessary assumptions that exception wrappers or messages are identical across implementations.
- The test **does not** check `values[0]`, `values[3]`, or other indices after failure, because the contract does not permit assuming a specific completion state for the array.
- Passing a null generator is tested by explicitly casting to `IntUnaryOperator`, avoiding overload ambiguity. Java SE 8 specifies that a null generator results in `NullPointerException`.
- The two exception cases are independent; neither has transactional effects on external systems.

If the application must guarantee **"on failure, the old array remains intact"**, the solution is to keep the old array separate and avoid modifying it directly in a call that can fail:

```java
// Illustrative code: oldData is an int[] currently in use by the application.
int[] candidate = new int[oldData.length];
Arrays.parallelSetAll(candidate, i -> safeCompute(i));
// Publish candidate only if the method completes successfully.
// oldData remains intact.
```

The `safeCompute` method must still obey rules on shared state and side effects. If it writes to a database and then throws, replacing the target array **cannot roll back the database**.

## 11. Side Effects Like Logging, I/O, and Service Calls

Suppose each generator needs to call an HTTP API, write a database row, or print a log line:

```java
// COUNTER-EXAMPLE: schedule-dependent external actions.
// Illustrates risk only, not a standalone program.
Arrays.parallelSetAll(data, i -> {
    remoteService.update(i);    // external side effect
    return calculate(i);
});
```

Potential issues:

- External calls execute **concurrently and out of index order**.
- Services can be rate-limited, exhaust connection pools, or time out.
- If one callback fails, other side effects may already have completed; the API provides no rollback.
- Logs may appear out of order, misleading readers into thinking data processing order broke.
- Serializing with a lock inside the generator to "force order" usually destroys parallel benefits and risks deadlock if multiple locks exist.

If the work involves **I/O or business operations with side effects**, use a purpose-built pipeline: concurrency limits, timeout/retry management, idempotency, ordering, and compensation. `parallelSetAll` is best suited for **independent per-index computations**, not orchestrating thousands of external actions.

### Can We Log While Debugging?

You can print logs **for observation**, but never write tests expecting log lines in `0,1,2,...` order. Include the index in messages for tracing. If logging adds major overhead, remove it from benchmarks because I/O overhead can drown out parallel gains.

### Can We Use AtomicInteger Inside a Generator?

An atomic counter can be used for **instrumentation** like in section 8, yet never use the counter's returned value as a result requiring positional order. Atomicity provides no scheduling guarantees. Furthermore, contention on a shared counter can degrade throughput.

## 12. Choosing Numeric Types and Handling Overflow

Although the index is always `int`, the result type depends on the overload. Keep in mind:

```java
// For int[]: multiplication runs in int arithmetic, can overflow.
Arrays.parallelSetAll(intValues, i -> i * i);

// For long[]: cast/promote to long before multiplying.
Arrays.parallelSetAll(longValues, i -> (long) i * i);
```

If `i` is large enough, `i*i` in `int` can overflow before assignment; merely using `long[]` as the target while keeping the expression `i * i` can still overflow in `int` before conversion to `long`. Choose the type or `Math.multiplyExact` appropriately, and define exception behavior according to business rules.

For `double[]`, each index can be computed independently, yet results follow IEEE 754 floating-point rules, including rounding and special values like `NaN`/`Infinity`. If exact monetary decimal arithmetic is needed, `double[]` does not guarantee business precision; consider `BigDecimal` in an object array or integer representation in the smallest unit.

An example where a generator returns `null` for `String[]` is type-valid, yet verify whether downstream consumers tolerate nulls. For object arrays, creating a new object per index can cause heavy allocation and garbage collector pressure.

## 13. When Can parallelSetAll Be Faster Than setAll?

**There is no guarantee `parallelSetAll` is always faster.** Parallelism incurs work-splitting, scheduling, and coordination costs. Any benefit depends on the amount of work **per index**.

Practical questions:

1. **Is the array large enough?** For a few elements or a generator returning just `i`, a `for` loop or `Arrays.setAll` is usually easier to understand and may be faster.
2. **Is the per-index calculation CPU-intensive enough?** For instance, a pure, index-independent mathematical simulation can utilize multiple cores better than a trivial `i * 2`.
3. **Are there cross-index dependencies?** If index `i` needs the value written at `i-1`, you have a sequential dependency problem and cannot parallelize it via an independent generator.
4. **Is external state written or shared?** Locks, contended counters, and I/O can wipe out parallel gains.
5. **Is memory usage heavy?** Object allocations, cache locality, memory bandwidth, and garbage collection can become bottlenecks.
6. **Is the application already running lots of concurrent work?** Adding parallel tasks can compete for CPU or memory with other operations.
7. **Can you measure both correct output and stable timing?** Benchmarks must verify output correctness before comparing speeds.

Do not claim that thread counts, size thresholds, or index-splitting strategies are fixed across JDKs. If a computation model needs a dedicated executor, custom thread pool policy, or exact task limits, design it with suitable concurrency tools instead of assuming `parallelSetAll` exposes all those controls.

## 14. Designing Meaningful Benchmarks

A useful microbenchmark should:

- Run both `Arrays.setAll` and `Arrays.parallelSetAll` with the **same deterministic generator** and same data.
- Cover multiple sizes, from small to large; measuring 8 elements does not represent 10 million elements.
- Test varying generator CPU weights: ultra-light, moderate, CPU-heavy without I/O.
- Prepare equivalent target arrays for both approaches; decide explicitly whether array allocation cost is included in the measurement.
- Verify output with `Arrays.equals` or an index oracle. A fast run producing the wrong array is not an optimization.
- Warm up the JVM, run multiple iterations/forks, and watch GC and contention. For serious Java microbenchmarks, use **JMH** instead of a single `System.nanoTime()`.
- Do not call `System.out.println` inside every callback while measuring; I/O alters workload and scheduling.
- Consider impact on overall application latency/throughput, not just one isolated array update.

Benchmark results **depend on the environment**: JDK, hardware, core count, data, memory, and co-running applications. This lesson does not claim `parallelSetAll` is faster by any fixed multiplier.

## 15. Distinguishing parallelSetAll from parallelSort and parallelPrefix

`Arrays` methods containing `parallel` do not serve the same purpose:

| API | Effect | Input function |
| --- | --- | --- |
| `Arrays.parallelSetAll(array, generator)` | **Assigns each slot by index**, possibly in parallel | `index → value` function |
| `Arrays.setAll(array, generator)` | Also assigns each slot by index, but **sequentially** | `index → value` function |
| `Arrays.parallelSort(array)` | **Sorts** existing elements in the array | `Comparator` or natural ordering depending on overload |
| `Arrays.parallelPrefix(array, op)` | Computes **cumulative prefix** using an associative operation | Two-argument function combining values |
| `IntStream.range(0,n).parallel()` | Creates an index stream, composable with other operations | Lambdas per Stream operation |

**Do not use `parallelSetAll` for prefix operations with cross-index dependencies.** If the problem needs cumulative prefix totals, `Arrays.parallelPrefix` has its own semantics and operator requirements; do not replace it with a lambda reading `array[i-1]` while it is being updated.

**Do not use `parallelSetAll` for sorting.** Generator values depend only on index, not on collecting and comparing whole-array data. Use `Arrays.sort` or `Arrays.parallelSort` when sorting is the actual goal.

If you only need to populate a **subrange** of an array, `parallelSetAll` has no `fromIndex/toIndex` overload. An illustrative index-based equivalent is:

```java
// Illustrative code; start/end are validated.
IntStream.range(start, end)
    .parallel()
    .forEach(i -> array[i] = generator.applyAsInt(i));
```

This **does not grant permission** to add arbitrary side effects: each index still needs independent writes, stable read data, and proper exception handling. For specialized sources or boundaries, other work-splitting approaches may be chosen.

## 16. Testing Parallel-Initialized Arrays

A good test suite does not check only `array.length`. It verifies per-index values, source immutability, and error behavior.

| Scenario | Input | Expected |
| --- | --- | --- |
| Empty array | `new int[0]` | No callbacks, result length 0 |
| Single element | `new int[1]` | Index 0 generated properly |
| Small array | `new int[8]` | Every `a[i] = f(i)` |
| Large array | `new int[10000]` | Matches sequential/oracle result |
| Boundary indices | `0` and `length-1` | No off-by-one errors |
| Primitive `int` | `int[]` | Expression returns valid `int`, no unintended overflow |
| `long` type | `long[]` | Proper `long` multiplication |
| `double` type | `double[]` | Floating-point rules and appropriate tolerance |
| Object type | `String[]` | Proper value/nullability policy |
| Independent generator | Depends only on index and snapshot | Identical across repeated runs |
| Source snapshot | Separate source and target | Source unchanged |
| Throwing generator | One index throws exception | Unchecked exception thrown; **do not assert array contents** |
| Null generator | Null callback | `NullPointerException` |
| Mutable shared state | Anti-pattern code | Avoid design; if present, test races/contract explicitly |
| Successful callback count | Test-only `AtomicInteger` | Once per processed index in completed run |
| Multiple threads writing same target externally | Shared state outside API | Do not use without explicit coordination |

### Schedule-Independent Oracle

For a deterministic function `f(i)`, compute the expected array sequentially or via a separate formula:

```java
// Illustrative code, not a standalone file.
int[] expected = new int[10000];
int[] actual = new int[10000];

Arrays.setAll(expected, i -> pureFormula(i));
Arrays.parallelSetAll(actual, i -> pureFormula(i));

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("parallel result differs");
}
```

If both the oracle and code under test use **the same buggy function** (e.g., integer overflow), both arrays can still match. Therefore, include **hand-calculated golden cases** on small inputs plus boundary tests. In section 8's example, `[6,13,20,27,34]` is an explicit independent expectation.

### Do Not Test Callback Order

A test asserting "the callback at index `i` must be called after the callback at index `i-1`" tests the wrong contract. Using `AtomicInteger` to count callbacks can be a diagnostic aid, but never compare counter sequence values against indices and conclude the JDK has a bug.

### Do Not Use a Failed Array as a Valid Result

If the generator throws an exception, the array state is indeterminate. Tests should verify the exception and error handling, while the affected array must be **discarded, reset, or replaced**, not asserted against an expected prefix.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Thinking lambda receives current value | Formula is wrong because it receives index | Name parameter `index`, hand-verify small cases |
| Thinking `parallelSetAll` returns a new array | Code fails to compile because method returns `void` | Allocate array, call to update in place |
| Reading mutating neighbor elements | Schedule-dependent results, data race | Read immutable snapshot, write separate target |
| Writing to `array[i+1]` from `i`'s generator | Two callbacks race on same index | Only return value for the assigned index |
| Calling `sharedList.add(i)` inside generator | Non-thread-safe mutable collection | Collect separately afterward or use contract-safe structures |
| Using `AtomicInteger` for index-based sequence | Atomic, yet assignment order is nondeterministic | Return `i+1` or a pure function of `i` |
| Logging and asserting ascending log order | Callbacks have no guaranteed encounter order | Include index in logs, do not assert order |
| Making HTTP/DB calls from every callback | Rate-limits, blocking, non-rollbackable side effects | Use a dedicated I/O/concurrency pipeline |
| Generator throws yet target array still used | Array is in indeterminate state | Publish only upon completion, discard/reset failed array |
| Using `int` multiplication before assigning to `long` | `int` overflows prior to assignment | Cast/use `long` operands from the start |
| Using `parallelSetAll` for a few elements | Overhead may exceed computation | Prefer `setAll` or `for` loop, benchmark |
| Thinking `parallelSetAll` sorts | Wrong purpose | Use `sort`/`parallelSort` |
| Thinking `parallelSetAll` computes prefix sums | Violates dependency constraints | Use `parallelPrefix` with proper operator |
| Returning `null` in `Object[]` when downstream forbids it | Later NPE | Define nullability contract, test it |
| Testing only that no exception was thrown | Values can be wrong while test passes | Compare against per-index oracle/golden cases |
| Relying on current JDK thread count or order | Implementation-dependent code | Do not rely on scheduling; measure performance separately |

## 18. Practice Exercises

### Exercise 1 — Build a Table of Squares

**Prompt:** use `parallelSetAll` to create a 10-element array with `a[i] = i*i`. Verify the expected array.

**Guided solution:**

```java
int[] a = new int[10];
Arrays.parallelSetAll(a, i -> i * i);
// Expected: [0,1,4,9,16,25,36,49,64,81].
```

Correctness relies on each index being independent. No counter or external collection is needed.

### Exercise 2 — Scaling Up Without `int` Overflow

**Prompt:** store squared indices up to large sizes where results can exceed the `int` range. Which array and expression should you choose?

**Solution:**

```java
long[] squares = new long[n];
Arrays.parallelSetAll(squares, i -> (long) i * i);
```

Do not just allocate `long[]` while writing `i*i` without casting before multiplying.

### Exercise 3 — Transforming Based on Old Data

**Prompt:** given `[1,2,3,4]`, produce `b[0]=a[0]` and `b[i]=a[i-1]+a[i]` for subsequent indices. Can you use `parallelSetAll(a, i -> a[i-1]+a[i])`?

**Solution:** no, because the callback reads elements in the array currently being updated. Create a separate result array:

```java
int[] source = {1, 2, 3, 4};
int[] result = new int[source.length];
Arrays.parallelSetAll(result, i ->
    i == 0 ? source[0] : source[i - 1] + source[i]);
// Expected: [1, 3, 5, 7].
```

Keep `source` unmodified throughout the calculation.

### Exercise 4 — Why Isn't AtomicInteger Enough?

**Prompt:** an `AtomicInteger counter` is used to return running numbers for indices. Every increment is atomic. Can you assert element `i` will equal `i+1`?

**Solution:** no. Callbacks can execute out of index order. Atomicity only prevents lost updates on the counter; it does not decide which index gets which number. To compute index-based values, use `i+1`.

### Exercise 5 — Needing Rollback on Failure

**Prompt:** updating an array referenced by consumers, yet the generator can throw an exception. How do you prevent consumers from seeing a half-written array?

**Guided solution:** build a separate `candidate` array, run `parallelSetAll(candidate, generator)`, verify success, and only then publish the `candidate` reference. Ensure proper publication and data-ownership rules for multithreaded contexts, and do not assume external side effects are rolled back.

### Exercise 6 — Evaluating Parallel Benefit

**Prompt:** an array has 100 elements, and each generator just computes `i+1`. Should you default to `parallelSetAll` because it says "parallel"?

**Solution:** no. Splitting and coordination costs can outweigh tiny computations. Prefer clear code, compare against `Arrays.setAll`, and only use parallel when representative benchmarks show a benefit.

## 19. Self-Check Questions

**1. Does the `Arrays.parallelSetAll` generator receive the index or the current value?**  
It receives the **`int` index**. It must return the value to assign into that corresponding position.

**2. Does `Arrays.parallelSetAll` return a new array?**  
No. It returns `void` and writes directly into the passed array.

**3. Does a pure generator's result depend on callback execution order?**  
No, if each result depends only on the index and stable read-only data. Final values remain right per index even when callbacks run in a different order.

**4. Is it safe to update a shared `ArrayList` inside the generator?**  
Not safe if callbacks write without synchronization. Separate data collection responsibilities or use an appropriate synchronization structure/strategy without depending on execution order.

**5. Does using `AtomicInteger` inside the generator make results match index order?**  
No. Atomicity of the counter does not determine which callback executes first.

**6. When the generator throws an exception, is the array guaranteed to have updated only a prefix?**  
No. The array is in an **indeterminate state per the contract**; do not infer a prefix or rollback.

**7. How do you compute from old values of neighboring elements?**  
Separate the unchanging source (snapshot or read-only source array) from the target array; the generator reads the source and returns the value for its assigned index.

**8. Which array types does `parallelSetAll` directly support in Java 8?**  
`T[]`, `int[]`, `long[]`, and `double[]`.

**9. When should you consider `Arrays.parallelPrefix` instead of `parallelSetAll`?**  
When the problem is genuinely computing a cumulative prefix using an associative operation with sequential dependencies across elements.

**10. Should you claim `parallelSetAll` is always faster than `setAll`?**  
No. Measure with representative array sizes and per-index costs, while verifying accurate output.

## Official Java Documentation

- [Java SE 8 — Arrays](https://docs.oracle.com/javase/8/docs/api/java/util/Arrays.html): `parallelSetAll`/`setAll`, four overloads, and exception contract when generator fails.
- [Java SE 8 — IntUnaryOperator](https://docs.oracle.com/javase/8/docs/api/java/util/function/IntUnaryOperator.html): `int → int` function used for `int[]`.
- [Java SE 8 — IntToLongFunction](https://docs.oracle.com/javase/8/docs/api/java/util/function/IntToLongFunction.html): `int → long` function used for `long[]`.
- [Java SE 8 — IntToDoubleFunction](https://docs.oracle.com/javase/8/docs/api/java/util/function/IntToDoubleFunction.html): `int → double` function used for `double[]`.
- [Java SE 8 — IntFunction](https://docs.oracle.com/javase/8/docs/api/java/util/function/IntFunction.html): `int → T` function used for object arrays.
- [Java SE 8 — java.util.stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html): non-interference, stateless behavior, and nondeterministic side-effect ordering in parallel processing.
- [Java SE 26 — Arrays (confirming API still exists)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): `parallelSetAll` overloads remain supported in modern Java.

**Takeaway:** `Arrays.parallelSetAll` works best when each value is **an independent function of the index and immutable data**, while the API handles writing the elements. Do not rely on callback ordering, do not mutate shared collections, do not read values being written in the same array, and do not assume atomic behavior if the generator fails. Keep the source stable, create a separate target array if old data must be preserved, test results per index, and choose parallel execution only when real measurements show a gain.
