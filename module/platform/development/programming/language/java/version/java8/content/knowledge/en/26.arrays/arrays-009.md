# Arrays in Java: Comparing Sequential vs. Parallel Results and Numeric Overflow

**Parent topic:** Arrays. **Focus:** When processing `int[]`, `long[]`, `double[]`, or object arrays, a program can use **sequential** or **parallel** algorithms. To verify correctness, separate three questions: (1) are both execution modes guaranteed to produce **the same result per the contract**; (2) is that result **mathematically and domain-wise valid**; (3) are there issues with **numeric overflow, floating-point rounding, or shared side effects**.

`Arrays.sort`, `Arrays.parallelSort`, `Arrays.setAll`, `Arrays.parallelSetAll`, and `Arrays.parallelPrefix` remain supported APIs on modern JDKs. `Arrays.stream(array).parallel()` enables parallel Streams over arrays. Standalone programs in this lesson compile on **Java 17+**, use checks that verify results, and do not rely on thread execution order.

> **Immediate takeaway:** "Sequential and parallel return the same number" **does not prove that number did not overflow**. For instance, an `int` sum can overflow identically in both modes. Conversely, with `double`, combining finite numbers in different orders can produce different results **without any data race**.

## 1. Understanding "Sequential" and "Parallel" on Arrays

**Sequential** execution typically means a loop processing elements in deterministic order, or APIs like `Arrays.sort(array)`, `Arrays.setAll(array, ...)`, or `Arrays.stream(array).sum()` (streams are sequential by default). **Parallel** execution allows splitting data into chunks and running work across multiple tasks, such as `Arrays.parallelSort`, `Arrays.parallelSetAll`, `Arrays.parallelPrefix`, and `Arrays.stream(array).parallel()`.

Do not confuse these processing patterns:

| Need | Sequential approach | Parallel approach / notes |
| --- | --- | --- |
| Sort array | `Arrays.sort(copy)` | `Arrays.parallelSort(copy)` |
| Generate values by **index** | `Arrays.setAll(array, i -> ...)` | `Arrays.parallelSetAll(array, i -> ...)` |
| Cumulative prefix (*prefix scan*) | Left-to-right accumulation loop | `Arrays.parallelPrefix(array, op)` |
| Sum from `int[]` | `Arrays.stream(a).sum()` | `Arrays.stream(a).parallel().sum()` |
| Transform into new array | `Arrays.stream(a).map(...).toArray()` | `Arrays.stream(a).parallel().map(...).toArray()` |
| Perform action per element | `forEach(...)` | `parallel().forEach(...)`, **action order not guaranteed** |

The word **parallel** does not mean random results or results differing from sequential. For a stateless computation with a strict contract and suitable data, results should generally match; **callback order, runtime duration, and thread count** must not be used as pass/fail criteria.

`Arrays.parallelSort`/`parallelSetAll`/`parallelPrefix` can perform parallel work, yet **do not guarantee always being faster**. Array size, core count, active tasks, memory, split/merge cost, and algorithm all matter. Never write unit tests assuming "calling parallel guarantees multiple threads" or "must be 2x faster".

## 2. How to Compare Fairly: Identical Input, Two Separate Copies

`sort` and `parallelSort` **mutate the input array directly**. `parallelPrefix` also mutates the array directly. If you run the sequential algorithm on the array first and then run the parallel algorithm on the **already-mutated array**, you are no longer testing the same input.

**Correct comparison pattern**:

```java
int[] input = {5, 1, 3, 1, -2, 5};
int[] sequential = input.clone();
int[] parallel = input.clone();

Arrays.sort(sequential);
Arrays.parallelSort(parallel);

boolean same = Arrays.equals(sequential, parallel);
```

This is a **snippet inside a method** importing `java.util.Arrays`. `clone()` creates **a new array** containing a copy of the elements. For primitive arrays, values are copied independently; for object arrays, `clone()` creates only a **shallow copy** of the array (same element references), without deep-copying object state.

To compare two one-dimensional arrays, use:

- `Arrays.equals(int[], int[])`, `Arrays.equals(long[], long[])`, and matching primitive overloads.
- `Arrays.equals(T[], T[])` when comparing elements via `Objects.equals`.
- `Arrays.deepEquals(Object[], Object[])` when comparing nested structures of arrays appropriately.
- `Arrays.mismatch(a, b)` (Java 9+) to find the first differing index; returns `-1` if identical.

**Do not use `a == b` to compare array contents**: `==` compares **array references**. `Arrays.toString(a)` helps with logging/debugging, while testing should rely on assertions/`Arrays.equals` and explicit data rules.

## 3. `Arrays.sort` vs. `Arrays.parallelSort`: Results and Ordering

For `int[]` and valid comparators/natural semantics, both must sort into the specified order. There is no justification for thinking parallel sort may return an unsorted array simply due to different thread schedules.

### 3.1. Runnable Example: Primitives and Objects with Duplicate Keys

Create the file **`ArraySortComparisonDemo.java`**:

```java
import java.util.Arrays;
import java.util.Comparator;

public class ArraySortComparisonDemo {
    public static void main(String[] args) {
        int[] original = {5, 1, 3, 1, -2, 5};

        int[] sequential = original.clone();
        int[] parallel = original.clone();

        Arrays.sort(sequential);
        Arrays.parallelSort(parallel);

        System.out.println("sort sequential: "
                + Arrays.toString(sequential));
        System.out.println("sort parallel:   "
                + Arrays.toString(parallel));
        System.out.println("same: "
                + Arrays.equals(sequential, parallel));

        String[] words = {"bb", "a", "cc", "d", "eee"};
        Arrays.parallelSort(
                words, Comparator.comparingInt(String::length));

        System.out.println("stable words: "
                + Arrays.toString(words));
    }
}
```

Compile and run:

```bash
javac --release 17 ArraySortComparisonDemo.java
java ArraySortComparisonDemo
```

**Exact stdout:**

```text
sort sequential: [-2, 1, 1, 3, 5, 5]
sort parallel:   [-2, 1, 1, 3, 5, 5]
same: true
stable words: [a, d, bb, cc, eee]
```

Explanation:

1. Both `Arrays.sort` and `Arrays.parallelSort` mutate their own copies without altering `original`.
2. `Arrays.equals` returns `true` because both `int[]` arrays have the same length and matching values at every index.
3. `Arrays.parallelSort(String[], comparator)` **guarantees stability** for object arrays: `"bb"` and `"cc"` both have length 2 and preserve their original relative order; likewise `"a"` and `"d"` of length 1. `Arrays.sort(Object[], comparator)` also guarantees stability.
4. Comparator invocations during parallel sort may run across multiple tasks; the comparator must be consistent, independent of call order, and must not mutate unsynchronized shared state.

**Important note:** Stability applies to **object arrays** when the comparator treats two elements as equal. Primitive arrays have no distinct "element identity" when two numbers are equal; do not infer object-sort stability guarantees from `int[]` output.

### 3.2. Comparing on an Array Range

The `sort(a, fromIndex, toIndex)` and `parallelSort(a, fromIndex, toIndex)` overloads sort the `[fromIndex, toIndex)` segment: **left bound inclusive, right bound exclusive**. Outside this range, values must stay unchanged.

```java
int[] values = {9, 5, 3, 4, 1, 8};
Arrays.parallelSort(values, 1, 5);
System.out.println(Arrays.toString(values));
```

This is a **code snippet inside a method** importing `java.util.Arrays`, printing:

```text
[9, 1, 3, 4, 5, 8]
```

Because only indices 1, 2, 3, 4 are sorted; indices 0 and 5 remain 9 and 8. Compare the entire **result array**, not just the subrange. Boundary tests should cover `fromIndex == toIndex` (empty range), length-1 ranges, `fromIndex == 0`, `toIndex == array.length`, and invalid indices. For `fromIndex > toIndex` or out-of-bounds, the API throws the contracted exception.

### 3.3. `double[]` Arrays with Special Values

`Arrays.sort(double[])` and `Arrays.parallelSort(double[])` enforce a total order compatible with `Double.compare`: `-0.0` precedes `+0.0` and `NaN` is treated as greater than all numeric values. Do not test with a hand-written comparator using only `<` and `>`, because `NaN` breaks consistency.

For example, an input containing `NaN`, infinities, and signed zeros yields:

```text
[-Infinity, -0.0, 0.0, Infinity, NaN]
```

See the `ArrayFloatingComparisonDemo` program below for standalone verification.

## 4. `setAll` vs. `parallelSetAll`: Index-Based Generation by Nature

`Arrays.setAll(array, generator)` and `Arrays.parallelSetAll(array, generator)` assign the value at each index `i` via a generator:

```java
int[] values = new int[6];
Arrays.parallelSetAll(values, i -> i * i - 2 * i);
```

This is a **snippet inside a method** requiring `import java.util.Arrays`, producing `[0, -1, 0, 3, 8, 15]`. Each output depends only on **index `i`**, so there is no need to read values just written by another thread.

**Requirement for meaningful comparison:** the generator must be **independent across indices**, use no shared mutable counter, avoid reading/writing the array being updated in ways depending on other indices, and avoid relying on wall-clock time or callback order.

**Flawed parallel design**:

```java
// Counter-example, do not run expecting predictable stdout:
int[] result = new int[1000];
int[] counter = {0};
Arrays.parallelSetAll(result, i -> counter[0]++);
```

This is **unsafe code** because `counter[0]++` increments race against each other. Sequential execution may produce `0,1,2,...`, whereas parallel execution can lose updates and fails to guarantee index-mapped results.

If the goal is filling `0,1,2,...`, simply write:

```java
Arrays.parallelSetAll(result, i -> i);
```

This is a **snippet inside a method**, using the same allocated `result`; value generation is a pure function of the index with no shared state.

### 4.1. What If the Generator Throws an Exception?

Per the `Arrays.setAll`/`parallelSetAll` documentation, if the generator throws an exception, the operation fails and the array may be left in a **partially written state where per-slot values cannot be assumed**. Specifically for `parallelSetAll`, an unchecked exception is thrown and the array is in an indeterminate state per the API contract.

**Do not** assume "either all indices are assigned, or none are assigned". To achieve atomic publication, generate results into a **separate temporary array**, and expose that array to the system only after computation succeeds and validation passes. For mutable objects, account for shallow array copying and reference ownership.

## 5. Complete Example: Populating Arrays and Computing Prefix Sequentially/in Parallel

A prefix sum is a sequence where element `i` contains the sum of all elements from the start up to `i`. For `[2, 1, 0, 3]`, the additive prefix is `[2, 3, 3, 6]`.

Sequential pattern:

```java
for (int i = 1; i < values.length; i++) {
    values[i] += values[i - 1];
}
```

This is a **code snippet inside a method** with mutable array `values`. The parallel equivalent is `Arrays.parallelPrefix(values, Integer::sum)`; integer addition under Java semantics satisfies associativity modulo bit width, yet **can still overflow relative to the mathematical sum**.

Create the file **`ArrayFillAndPrefixDemo.java`**:

```java
import java.util.Arrays;

public class ArrayFillAndPrefixDemo {
    public static void main(String[] args) {
        int[] sequentialFill = new int[6];
        int[] parallelFill = new int[6];

        Arrays.setAll(sequentialFill, i -> i * i - 2 * i);
        Arrays.parallelSetAll(parallelFill, i -> i * i - 2 * i);

        System.out.println("setAll: "
                + Arrays.toString(sequentialFill));
        System.out.println("parallelSetAll equal: "
                + Arrays.equals(sequentialFill, parallelFill));

        int[] original = {2, 1, 0, 3};
        int[] sequentialPrefix = original.clone();
        int[] parallelPrefix = original.clone();

        for (int i = 1; i < sequentialPrefix.length; i++) {
            sequentialPrefix[i] += sequentialPrefix[i - 1];
        }
        Arrays.parallelPrefix(parallelPrefix, Integer::sum);

        System.out.println("prefix: "
                + Arrays.toString(parallelPrefix));
        System.out.println("prefix equals: "
                + Arrays.equals(sequentialPrefix, parallelPrefix));

        int[] range = {100, 1, 2, 3, 200};
        Arrays.parallelPrefix(range, 1, 4, Integer::sum);
        System.out.println("partial prefix: "
                + Arrays.toString(range));
    }
}
```

Run:

```bash
javac --release 17 ArrayFillAndPrefixDemo.java
java ArrayFillAndPrefixDemo
```

**Exact stdout:**

```text
setAll: [0, -1, 0, 3, 8, 15]
parallelSetAll equal: true
prefix: [2, 3, 3, 6]
prefix equals: true
partial prefix: [100, 1, 3, 6, 200]
```

**Explanation:**

- `setAll` and `parallelSetAll` use the exact same index formula without side effects and are verified with `Arrays.equals`.
- `parallelPrefix` is an **in-place** operation. To compare them, the initial array is cloned twice beforehand.
- `parallelPrefix(range, 1, 4, Integer::sum)` accumulates only **within indices 1..3**. Elements 0 (100) and 4 (200) do not participate in the prefix and stay unchanged.
- Using subtraction `(a,b) -> a-b` instead of addition for prefix uses a **non-associative** operator; when data is grouped differently, parallel computation does not necessarily match the sequential loop. Do not expect stable parallel results from an operator violating the contract.

## 6. Associativity: The Mathematical Condition Behind Parallel Reduction/Prefix

An operation `op` is **associative** if:

```text
(a op b) op c == a op (b op c)
```

With an associative operation, an algorithm can split a sequence and combine groups while preserving the result of the defined operation. For instance, integer addition **under `int` overflow semantics** is addition modulo `2^32`: different groupings produce identical result bits. However, that **does not mean** the computed sum equals the unbounded mathematical sum.

**Operations that can work well** when applied properly:

- `int`/`long` addition under Java semantics, if modulo wraparound is acceptable to the problem.
- `Integer::max` / `Long::min` over suitable data domains.
- Immutable, associative merge operations on custom types once associativity is proven.
- `BigInteger::add` when exact integer sums beyond `long` range are required.

**Operations not suitable by default:**

- Chained subtraction: `(a - b) - c` differs from `a - (b - c)`.
- Floating-point division: `(a / b) / c` usually differs from `a / (b / c)`.
- String concatenation that reorders elements or tries to share a mutable `StringBuilder` inside callbacks.
- "Clamped addition / returning sentinel on overflow", if clamping/error handling breaks associativity.
- Standard `double` addition is not strictly associative due to floating-point rounding.

**Safe rule:** For `parallelPrefix`, the operator should be **side-effect-free** and associative over the permitted domain. For parallel `Stream.reduce`, the operator must likewise satisfy identity, associativity, and statelessness per the Stream contract. Do not use external counters inside lambdas to simulate reduction.

## 7. Integer Overflow: Identical Results, Both Mathematically Wrong

Java uses signed 32-bit `int` and signed 64-bit `long`. Ordinary addition **does not throw an exception on overflow**: results wrap modulo bit width.

### 7.1. `int` Overflow in Both Sequential and Parallel Streams

Suppose:

```java
int[] amounts = {Integer.MAX_VALUE, 1, 1};
```

This is an array inside a method. The exact mathematical sum is **2,147,483,649**. Yet `int`'s maximum value is **2,147,483,647**, so:

```java
int sequentialSum = Arrays.stream(amounts).sum();
int parallelSum = Arrays.stream(amounts).parallel().sum();
```

Both variables can receive the identical result `-2147483647` under `int` addition semantics because the value wrapped. **Checking only `sequentialSum == parallelSum` reports PASS even though the real money/quantity total is wrong.**

### 7.2. Widen Types **Before** Adding

For `int[]`, use:

```java
long correct = Arrays.stream(amounts)
        .asLongStream()
        .sum();
```

or:

```java
long correct = Arrays.stream(amounts)
        .mapToLong(x -> x)
        .sum();
```

Both widen **each `int` element to `long` before summing**, yielding `2147483649L`. Do not write `(long) Arrays.stream(amounts).sum()`: the cast happens **after the `int` sum has already overflowed**, so lost data cannot be recovered.

However, `long` also has limits. `asLongStream().sum()` is mathematically accurate only **if the true total fits in `long` and intermediate operations are designed appropriately**. When totals can exceed `Long.MAX_VALUE`, consider `BigInteger`.

### 7.3. Prefixes Overflow Too

`Arrays.parallelPrefix(intArray, Integer::sum)` stores every prefix element as an `int`. Given `{Integer.MAX_VALUE, 1, 1}`:

```text
[2147483647, -2147483648, -2147483647]
```

If the desired mathematical prefixes are `[2147483647, 2147483648, 2147483649]`, start with **`long[]` from the beginning**:

```java
long[] wide = Arrays.stream(amounts)
        .asLongStream()
        .toArray();
Arrays.parallelPrefix(wide, Long::sum);
```

These lines belong inside a method; `wide` becomes `[2147483647, 2147483648, 2147483649]`.

## 8. Complete Example: Comparing int, long, BigInteger, and Checking Overflow

Create the file **`ArrayOverflowComparisonDemo.java`**:

```java
import java.math.BigInteger;
import java.util.Arrays;

public class ArrayOverflowComparisonDemo {
    public static void main(String[] args) {
        int[] amounts = {Integer.MAX_VALUE, 1, 1};

        int sequential = Arrays.stream(amounts).sum();
        int parallel = Arrays.stream(amounts).parallel().sum();
        long wide = Arrays.stream(amounts)
                .asLongStream()
                .sum();
        long wideParallel = Arrays.stream(amounts)
                .parallel()
                .asLongStream()
                .sum();

        System.out.println("int sequential: " + sequential);
        System.out.println("int parallel: " + parallel);
        System.out.println("long sequential: " + wide);
        System.out.println("long parallel: " + wideParallel);

        int[] intPrefix = amounts.clone();
        Arrays.parallelPrefix(intPrefix, Integer::sum);
        System.out.println("int prefix: "
                + Arrays.toString(intPrefix));

        long[] longPrefix = Arrays.stream(amounts)
                .asLongStream().toArray();
        Arrays.parallelPrefix(longPrefix, Long::sum);
        System.out.println("long prefix: "
                + Arrays.toString(longPrefix));

        try {
            Math.addExact(Integer.MAX_VALUE, 1);
            System.out.println("addExact overflow: false");
        } catch (ArithmeticException ex) {
            System.out.println("addExact overflow: true");
        }

        long[] beyondLong = {Long.MAX_VALUE, 1L};
        long wrapped = Arrays.stream(beyondLong).sum();
        BigInteger exact = Arrays.stream(beyondLong)
                .mapToObj(BigInteger::valueOf)
                .reduce(BigInteger.ZERO, BigInteger::add);

        System.out.println("long sum: " + wrapped);
        System.out.println("big sum: " + exact);
    }
}
```

Run:

```bash
javac --release 17 ArrayOverflowComparisonDemo.java
java ArrayOverflowComparisonDemo
```

**Exact stdout:**

```text
int sequential: -2147483647
int parallel: -2147483647
long sequential: 2147483649
long parallel: 2147483649
int prefix: [2147483647, -2147483648, -2147483647]
long prefix: [2147483647, 2147483648, 2147483649]
addExact overflow: true
long sum: -9223372036854775808
big sum: 9223372036854775808
```

**Lessons:**

- `int` and `long` wrap when sums exceed range; both can be "identical between sequential and parallel" yet mathematically wrong.
- `Math.addExact` signals `ArithmeticException` when two operands cannot be added accurately in the chosen type. It helps **detect** overflow rather than widening the result type.
- Exercise extreme caution if using `addExact` as a parallel reduction operator: **different groupings of partial sums can trigger an exception in one branch even when the final arithmetic total fits within the type**. It is not a total associative operator across values that can overflow. To compute large exact sums, widen the numeric domain beforehand.
- With `BigInteger`, integer addition has arbitrary precision limited only by resources. Both `BigInteger.ZERO` and `BigInteger::add` fit additive reduction. Use it only when data/output types truly require it, since allocation and performance differ from primitives.

### 8.1. If Overflow Is Disallowed, Which Approach Should You Pick?

| Requirement | Approach |
| --- | --- |
| `int[]` data, sum definitely fits in `long` | `Arrays.stream(a).asLongStream().sum()` |
| `long[]` data, sum may exceed `long` | Map each value to `BigInteger` and reduce |
| Fail immediately when any addition overflows | `Math.addExact` in an algorithm with controlled ordering; watch intermediate overflows |
| Compute all exact prefixes across a wide range | `long[]` if sufficient; `BigInteger[]` when large integers are needed |
| Values representing money/units | Specify unit, range, and rounding explicitly; use checked integer cents or `BigDecimal` when suitable |

Do not try to fix it by "adding `parallel()`" or "casting after the calculation". Neither **changes the width in which the sum is accumulated**.

## 9. Floating-Point: Identical Inputs Can Still Yield Different Valid Results

Do not conclude parallel execution has a race solely because `double` totals differ by a few bits. Floating-point `double` numbers round after every operation, and addition **is not strictly associative**.

Three-value example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
```

Mathematically, the sum is 1. Yet different groupings in `double` give:

```java
double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
```

In the second expression, `b + c` rounds so `1.0` disappears against magnitude `1e16`. Adding `a` then yields `0.0`. No thread modified external data; the discrepancy comes from **rounding order**.

### 9.1. `DoubleStream.sum` and `Arrays.parallelPrefix(double[], ...)`

- `Arrays.stream(doubleArray).sum()` and `Arrays.stream(doubleArray).parallel().sum()` are reductions that may use different split/merge strategies. `DoubleStream.sum` Javadoc notes arithmetic precision caveats, so tests should not assume identical bit patterns across every merge schedule.
- `Arrays.parallelPrefix(doubleArray, Double::sum)` can also differ from a sequential accumulation loop: the `Arrays.parallelPrefix(double[])` documentation **explicitly states** results may not match sequential computation because floating-point arithmetic is not strictly associative.
- `NaN` and `Infinity` complicate summing and comparisons; define whether they are permitted in your domain.
- If the problem involves currency or decimal numbers with exactness rules, do not compare `double == expected` as if every operation were exact real arithmetic. Consider `BigDecimal`, fixed-point, or a domain-defined strategy.

**Do not write a unit test asserting `parallelSum != sequentialSum`**: a run may still return identical results because the algorithm may pick the same or equivalent grouping. The grouping example above proves **divergence is possible**, not that Java always picks two different branches.

### 9.2. Testing `double[]` and Signed Zero

`Arrays.equals(double[], double[])` uses comparison semantics compatible with `Double.doubleToLongBits`: `NaN` representations are considered equal under that rule, whereas `-0.0` and `+0.0` **are not equal** for array equality.

If business logic treats nearby numbers as equivalent, write an **approximate comparison function** with explicit tolerance and handle `NaN`/Infinity/position checks. Do not blindly apply a tiny absolute epsilon across all magnitudes: a combination of absolute and relative error may be needed depending on the data domain.

### 9.3. Complete Example: Floating-Point and Sort Order

Create the file **`ArrayFloatingComparisonDemo.java`**:

```java
import java.util.Arrays;

public class ArrayFloatingComparisonDemo {
    public static void main(String[] args) {
        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        System.out.println("double left: " + ((a + b) + c));
        System.out.println("double right: " + (a + (b + c)));

        double[] special = {
                Double.NaN,
                Double.POSITIVE_INFINITY,
                +0.0,
                -0.0,
                Double.NEGATIVE_INFINITY
        };
        Arrays.parallelSort(special);

        System.out.println("floating sort: "
                + Arrays.toString(special));

        System.out.println("NaN arrays equal: "
                + Arrays.equals(
                        new double[]{Double.NaN},
                        new double[]{Double.NaN}
                ));

        System.out.println("signed-zero arrays equal: "
                + Arrays.equals(
                        new double[]{-0.0},
                        new double[]{+0.0}
                ));
    }
}
```

Run:

```bash
javac --release 17 ArrayFloatingComparisonDemo.java
java ArrayFloatingComparisonDemo
```

**Stdout:**

```text
double left: 1.0
double right: 0.0
floating sort: [-Infinity, -0.0, 0.0, Infinity, NaN]
NaN arrays equal: true
signed-zero arrays equal: false
```

Cases that need dedicated testing:

1. **Very large and very small values** in the same sum.
2. **Positive and negative numbers canceling out**, exposing rounding error.
3. **`NaN`, `±Infinity`, `+0.0`, and `-0.0`** in the dataset.
4. **Small negative values** and subnormal numbers if present in the domain.
5. Whether results **may be approximate** or must match exact bit patterns per algorithm requirements.

Better yet, compare **accuracy against a suitable high-precision reference** rather than merely checking sequential against parallel when neither might be accurate.

## 10. Output Data Order Is Not Lambda Execution Order

Streams created from arrays have an **encounter order**. A stateless pipeline using `map` followed by `toArray` may run transformations across multiple tasks yet still assemble results **in source order**.

Example:

```java
int[] transformed = Arrays.stream(new int[]{10, 20, 30, 40})
        .parallel()
        .map(x -> x + 1)
        .toArray();

System.out.println(Arrays.toString(transformed));
```

This is a snippet inside a method importing `java.util.Arrays`. Result:

```text
[11, 21, 31, 41]
```

However, with:

```java
Arrays.stream(new int[]{10, 20, 30, 40})
        .parallel()
        .forEach(System.out::println);
```

This is an **illustrative snippet** with no guaranteed stdout order. `forEach` may invoke its action in arbitrary order when running in parallel. If action ordering by encounter order is wanted, `forEachOrdered` clarifies the contract though it may reduce parallel gains. When **collecting a result array**, `toArray` is usually far better than writing into a shared `ArrayList`.

### 10.1. Why Using External Variables/Structures Is Dangerous

Counter-example:

```java
// Unsafe and has no guaranteed stdout:
int[] counter = {0};

Arrays.stream(new int[10_000])
        .parallel()
        .forEach(x -> counter[0]++);
```

Multiple threads concurrently updating one array slot with non-atomic `++` can lose increments. Replace with `count()` to count elements, or `sum()`/`reduce` with a proper associative operation for totals. If a problem truly requires side effects, design explicit synchronization and do not corrupt the source while the stream traverses it.

Also **do not** mutate the source array inside lambdas of `Arrays.stream(array).parallel()` assuming the Spliterator/Stream protects results; source data must remain stable while the pipeline consumes it, unless a specialized API explicitly allows concurrency under a clear contract.

## 11. Automated Testing: Against a Reference and Across Both Modes

Checking only `Arrays.equals(sequential, parallel)` is insufficient. Add an **expected reference** for critical cases. A good unit test:

- Compares both execution modes **on two copies** of the same input.
- Verifies results against an independently established expected value.
- Confirms the original input is not modified when the API/algorithm forbids it.
- Includes **overflow-triggering boundary inputs** verified against `long`/`BigInteger`.
- Never ties assertions to callback order or thread completion timing.
- Uses approximate comparison for `double` when requirements specify tolerance bounds.
- Verifies in-place APIs stay strictly within range without altering outside elements.

### 11.1. Java 17+ Program Using Explicit Assertions

Create the file **`ArrayComparisonChecks.java`**:

```java
import java.util.Arrays;

public class ArrayComparisonChecks {
    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        int[] original = {4, -2, 9, 4, 0, 1};
        int[] sequential = original.clone();
        int[] parallel = original.clone();

        Arrays.sort(sequential);
        Arrays.parallelSort(parallel);

        check(Arrays.equals(sequential, parallel), "sort mismatch");
        check(Arrays.equals(
                sequential,
                new int[]{-2, 0, 1, 4, 4, 9}),
                "wrong sorted values");
        check(Arrays.equals(
                original,
                new int[]{4, -2, 9, 4, 0, 1}),
                "original was modified");
        System.out.println("Sort: PASS");

        int[] source = {2, 1, 0, 3};
        int[] seqPrefix = source.clone();
        int[] parPrefix = source.clone();

        for (int i = 1; i < seqPrefix.length; i++) {
            seqPrefix[i] += seqPrefix[i - 1];
        }
        Arrays.parallelPrefix(parPrefix, Integer::sum);
        check(Arrays.equals(seqPrefix, parPrefix), "prefix mismatch");
        check(Arrays.equals(parPrefix, new int[]{2, 3, 3, 6}),
                "wrong prefix");
        System.out.println("Prefix: PASS");

        int[] edge = {Integer.MAX_VALUE, 1, 1};
        check(Arrays.stream(edge).sum()
                == Arrays.stream(edge).parallel().sum(),
                "unexpected int reduction");
        check(Arrays.stream(edge).asLongStream().sum()
                == 2147483649L,
                "wide sum incorrect");
        check(Arrays.stream(edge).sum() != 2147483649L,
                "overflow was not detected");
        System.out.println("Overflow detected: PASS");

        int[] empty = {};
        int[] one = {42};
        Arrays.parallelSort(empty);
        Arrays.parallelSort(one);
        check(empty.length == 0 && one[0] == 42,
                "boundary sort incorrect");
        System.out.println("Empty and singleton: PASS");
    }
}
```

Run:

```bash
javac --release 17 ArrayComparisonChecks.java
java ArrayComparisonChecks
```

**Stdout:**

```text
Sort: PASS
Prefix: PASS
Overflow detected: PASS
Empty and singleton: PASS
```

The `check(...)` helper throws `AssertionError` unconditionally on failure, so it works even without the JVM `-ea` flag. If you use standard Java `assert ...;` statements, you must enable `java -ea` during testing; many environments disable Java assertions by default.

**Test scope limits:** This program verifies concrete datasets, not equivalence across all inputs. Supplement it with arrays of varied sizes, heavy duplicates, negatives, extreme values, and larger lengths where algorithms actually split parallel tasks.

## 12. Essential Boundary Cases When Testing Array Algorithms

| Test group | Representative input | What to assert |
| --- | --- | --- |
| Empty array | `new int[0]` | Result/exception matches contract; sort does not break data |
| Single element | `{42}` | Does not rely on assuming multiple tasks |
| Two reversed elements | `{2, 1}` | Sort and prefix are accurate |
| Many duplicates | `{5, 5, 5, 1, 1}` | Sort loses no values; object sort keeps stable order where required |
| Already sorted | `{1, 2, 3, 4}` | Not mutated erroneously |
| Reversed | `{4, 3, 2, 1}` | Accurate at every position |
| Negatives and zero | `{-3, 0, 2}` | Sums/prefixes have accurate signs |
| `int` extremes | `{MIN_VALUE, MAX_VALUE, 1}` | Do not misread due to overflowing addition |
| `long` extremes | `{Long.MAX_VALUE, 1}` | Choose `BigInteger` if exactness is needed |
| Full range | `from=0, to=length` | Sort/prefix segment selected properly |
| Empty range | `from=to` | Elements outside range unchanged |
| Invalid indices | `from=-1`, `to>length` | Contracted exceptions thrown |
| Objects with equal keys | Comparator returns 0 on distinct objects | Stable order in object sort |
| Side-effecting generator | Shared mutable counter | Detect bad pattern, replace with pure generator |
| Huge + tiny floats | `1e16, -1e16, 1.0` | Recognize non-associative addition |
| Special floats | `NaN`, `±Infinity`, `±0.0` | Comparisons match contract |
| Repeated runs | Deterministically seeded generated data | No uncontrolled randomness dependency |

Simply running multiple times does not **prove absence of races**. When testing concurrency, inspect thread-safety contracts and, if needed, run stress tests or property tests designed to trigger race conditions.

## 13. Better Testing Architecture for Large Datasets

When handling millions of records:

1. **Define expected behavior first:** ascending sort, mathematically exact prefix, disallow overflow or wrap per protocol? No single answer fits all domains.
2. **Pick a simple reference:** a clear sequential algorithm with sufficient type width/precision. For large-value data, a `BigInteger` reference can be easier to verify.
3. **Compare independently:** run sequential and parallel on **copies of the input**. Never reuse the same mutable array for both runs.
4. **Verify all elements or required properties:** `Arrays.equals`, `Arrays.mismatch`, permutation/frequency checks if needed. If output is floating-point, define tolerances.
5. **Check data invariants:** no lost elements, counts preserved during sort, elements outside ranges untouched.
6. **Test all permitted data domains:** negatives, zeros, min/max, duplicates, empty, extreme values, null objects where handled by a Comparator.
7. **Separate correctness tests from performance benchmarks:** benchmarks do not prove correctness; passing unit tests does not prove parallel is faster.
8. **Optimize only when needed:** for small arrays or cheap tasks, split/merge costs can make parallel slower than sequential.

For serious Java benchmarking, use **JMH** to handle warm-up/JIT, avoid dead-code elimination, repeat runs, and control environment settings. Never conclude which algorithm is faster from a single `System.nanoTime()` call in an unwarmed program; background CPU load, memory/GC, and cache state vary.

## 14. Business Example: Total Quantity and Total Amount

Suppose an `int[] quantities` array stores sold quantities per order, and each quantity can be very large. When counting only orders:

```java
long numberOfOrders = quantities.length;
```

When summing product quantities, **do not** use `Arrays.stream(quantities).sum()` if the total can exceed `int`. When quantity totals fit in `long`:

```java
long totalQuantity = Arrays.stream(quantities)
        .parallel()
        .asLongStream()
        .sum();
```

These snippets belong **inside a method**, assuming `quantities` is an initialized `int[]`. Storing the result in a `long` variable **is not enough** if addition was computed in `int` first; widen each element before reduction.

If quantities represent money in the **smallest currency unit** (e.g., cents) and the input is `long[]`, determine the maximum sum range. If `long` can overflow, consider `BigInteger`; if decimal prices are needed, consider `BigDecimal` per system rounding rules. Using parallel arrays does not solve overflow or database synchronization outside the JVM.

If a **cumulative running total over time** from ordered entries is needed, `parallelPrefix` on a wide-typed array is an option, provided the combining operation is associative with the desired semantics. Avoid using `parallelPrefix` for logic with external side effects or thread-timing dependencies.

## 15. Common Mistakes

1. **Comparing on the same array already mutated by `sort`:** clone input separately for each algorithm.
2. **Using `arrayA == arrayB` to compare results:** that checks references, not contents; use `Arrays.equals`.
3. **Thinking parallel is always faster:** parallelism has overhead and depends on data and system state.
4. **Thinking parallel must match sequential callback order:** `parallel().forEach` does not guarantee order.
5. **Thinking parallel allows sorting into the wrong order:** `parallelSort` must still obey the sorting contract.
6. **Forgetting object sort stability:** `Arrays.parallelSort(T[], Comparator)` preserves relative order of elements considered equal by the comparator.
7. **Using a comparator with mutable state:** can cause data races or inconsistent order during sorting.
8. **Comparing sequential `int` `sum()` with parallel `int` `sum()` and concluding no overflow occurred:** both sides can wrap identically.
9. **Casting to `long` after computing an `int` sum:** an overflowed `int` cannot be recovered.
10. **Thinking `long` never overflows:** `long[]` sums still have a 64-bit limit.
11. **Using `Math.addExact` and thinking results gain infinite width:** `addExact` only detects overflow by throwing an exception.
12. **Assuming `Math.addExact` is a safe parallel reduction for all sequences whose final sum fits the type:** intermediate overflow depending on grouping can trigger failures.
13. **Using subtraction as the `parallelPrefix` operator:** subtraction is non-associative.
14. **Thinking `parallelPrefix` returns a new array:** it mutates the passed array in place.
15. **Taking a prefix of `[from,to)` and adding elements outside the range:** range prefix starts at the element at `fromIndex` itself.
16. **Using an external-counter generator in `parallelSetAll`:** depends on shared state and execution order.
17. **Ignoring the possibility that a generator throws:** the array may be partially mutated; there is no automatic rollback.
18. **Writing to an `ArrayList` from `parallel().forEach`:** `ArrayList` is not thread-safe; use `toArray` or a proper collector.
19. **Using `DoubleStream.sum` and asserting exact bitwise equality across all parallel runs:** grouping order and floating-point rounding must be considered.
20. **Treating `NaN` or `-0.0` like ordinary numbers in every comparison:** understand `Double.compare` and `Arrays.equals(double[])`.
21. **Using `Arrays.equals` as a deep compare for nested arrays:** for object arrays containing arrays, consider `Arrays.deepEquals`.
22. **Modifying input during parallel traversal:** violates stable-source rules and produces unpredictable results.
23. **Skipping empty, 1-element, and invalid-range tests:** tests fail to cover API boundaries.
24. **Timing once without warm-up and declaring parallel better:** benchmark properly on real data.

## 16. Self-Check Questions

1. Why must you `clone()` an array before running `Arrays.sort` and `Arrays.parallelSort` to compare them?
2. For `int[]{Integer.MAX_VALUE, 1, 1}`, why can `Arrays.stream(a).sum()` and `Arrays.stream(a).parallel().sum()` return the same value yet not equal the mathematical sum?
3. How does `(long) Arrays.stream(a).sum()` differ from `Arrays.stream(a).asLongStream().sum()`?
4. Does `Arrays.parallelPrefix(a, Integer::sum)` mutate the original array or create a new array?
5. Why is subtraction unsuitable as a `parallelPrefix` operator when expecting equivalence to sequential accumulation?
6. What bug can `Arrays.parallelSetAll(a, i -> counter++)` cause when `counter` is shared across threads? How should it be replaced if you want `a[i] = i`?
7. Is `Arrays.parallelSort(T[], Comparator)` permitted to swap two objects where `compare == 0`?
8. Why does `(1e16 + (-1e16)) + 1.0` differ from `1e16 + ((-1e16) + 1.0)` in `double`?
9. Why does `Arrays.equals(new double[]{-0.0}, new double[]{+0.0})` return `false` even though `-0.0 == +0.0` is `true`?
10. In `Arrays.parallelSort(a, 1, 5)`, which indices are sorted? Is index 5 included?
11. If you need to add `Long.MAX_VALUE + 1` accurately, which type should you widen to?
12. When `Arrays.parallelSetAll` has a generator that throws an exception, may you assume the whole array remained untouched?

**Suggested answers:** (1) Sort APIs mutate the array directly; two independent inputs are needed. (2) Both overflow in `int`; modulo wrap is not the mathematical sum. (3) The first casts after overflow, while the second widens elements before summing. (4) Mutates in place. (5) Non-associative, so different groupings yield different results. (6) Data races/lost updates; use `i -> i`. (7) No, object parallel sort is guaranteed to be stable. (8) Floating-point rounding and non-strictly-associative addition. (9) `Arrays.equals` uses comparison rules differing from `==` for signed zero. (10) 1, 2, 3, 4; does not include 5. (11) `BigInteger`. (12) No; the array may be left partially populated.

**Conclusion:** **Sequential and parallel** results must be compared according to each API's exact contract and **on independently copied identical inputs**. With integer arrays, addition can wrap so both modes **agree yet are arithmetically wrong**; with `double`, groupings can differ even when code has no data race. Pick appropriate numeric types, associative/side-effect-free operators, type-appropriate array equality checks, full boundary test suites, and independent reference verification before using parallelism to optimize speed.

## Official Java Documentation — Current APIs

- `Arrays` — `sort`, `parallelSort`, `setAll`, `parallelSetAll`, `parallelPrefix`, `equals`, and `mismatch`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html
- `IntStream` — `sum`, `asLongStream`, `parallel`, `toArray`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html
- `LongStream` — `sum`, `mapToObj`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html
- `DoubleStream` — `sum` and floating-point notes: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html
- Stream package — associative reduction, statelessness, non-interference, and parallel execution: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- `Math.addExact` — detecting overflow via exception: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html
- `BigInteger` — exact integers with large value range: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html
