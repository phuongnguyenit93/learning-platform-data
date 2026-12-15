# Inclusive vs. Exclusive Range Bounds in Primitive Streams

## 1. Objective

When generating a sequence of consecutive integers in Java Streams, two key methods are:

- **`IntStream.range(startInclusive, endExclusive)`**: includes the **start bound**, **excludes the end bound**.
- **`IntStream.rangeClosed(startInclusive, endInclusive)`**: includes **both the start and end bounds**.

`LongStream` provides two corresponding methods for the `long` type. These APIs belong to `java.util.stream`, appeared in Java 8, and are still used in modern Java. The parameter names state their meaning clearly: `inclusive` means **included**, `exclusive` means **excluded**.

Example with `start=2`, `end=6`:

```text
IntStream.range(2, 6)       -> [2, 3, 4, 5]
IntStream.rangeClosed(2, 6) -> [2, 3, 4, 5, 6]
```

A single value `6` at the end bound completely changes the element count. This is the classic **off-by-one** error common when iterating array indices, generating sequence numbers, processing date ranges, or summing over an integer interval.

This lesson focuses on **range boundary semantics** in primitive streams, empty-stream conditions, applying ranges to array/list indices, `int`/`long` types, integer bounds, and choices that prevent boundary errors.

## 2. Two APIs: Half-Open vs. Closed Intervals

### 2.1. `range(a, b)` — Half-Open Interval `[a, b)`

```java
IntStream.range(int startInclusive, int endExclusive);
LongStream.range(long startInclusive, long endExclusive);
```

These are **illustrative signatures of the static factory methods**, not a standalone program. How to read the value set:

```text
startInclusive <= n < endExclusive
```

If `a < b`, the stream contains `a, a+1, a+2, ..., b-1`. The value `b` is **not** in the result.

Example:

```java
// Illustrative code inside a method importing java.util.stream.IntStream.
IntStream.range(0, 4);   // 0, 1, 2, 3
IntStream.range(-2, 2);  // -2, -1, 0, 1
IntStream.range(5, 5);   // empty
IntStream.range(7, 3);   // empty
```

The `[a, b)` interval fits arrays and `List`s naturally because valid indices run from `0` to `size - 1`. Writing `IntStream.range(0, size)` generates exactly `size` indices without accessing the out-of-bounds position `size`.

### 2.2. `rangeClosed(a, b)` — Closed Interval `[a, b]`

```java
IntStream.rangeClosed(int startInclusive, int endInclusive);
LongStream.rangeClosed(long startInclusive, long endInclusive);
```

How to read it:

```text
startInclusive <= n <= endInclusive
```

If `a <= b`, the stream contains `a, a+1, ..., b`. The value `b` **is present** in the result.

Example:

```java
// Illustrative code inside a method importing java.util.stream.IntStream.
IntStream.rangeClosed(1, 4);   // 1, 2, 3, 4
IntStream.rangeClosed(-2, 2);  // -2, -1, 0, 1, 2
IntStream.rangeClosed(5, 5);   // single element: 5
IntStream.rangeClosed(7, 3);   // empty
```

The `[a, b]` interval fits cases where both endpoints are valid values in the dataset, such as sequence numbers from `1` to `N` or all calendar days numbered `1..31`.

### 2.3. Quick Comparison Table

| Property | `range(a, b)` | `rangeClosed(a, b)` |
| --- | --- | --- |
| Mathematical notation | `[a, b)` | `[a, b]` |
| Contains `a`? | Yes, if interval is non-empty | Yes, if interval is non-empty |
| Contains `b`? | No | Yes, if `a <= b` |
| When `a < b` | `a` to `b - 1` | `a` to `b` |
| When `a == b` | Empty | Single element `a` |
| When `a > b` | Empty | Empty |
| Default step | `+1` | `+1` |
| Source ordering | Ascending encounter order | Ascending encounter order |
| Typical use | Indices `0..size-1` | Numbers `1..N` including `N` |

**No exception is thrown merely because `start >= end`**: the methods return an empty stream when no integers satisfy the bounds. The difference is that when `start == end`, `rangeClosed` still produces **one** element.

## 3. Example 1 — All Basic Boundary Cases

Create the file **RangeBasicsDemo.java**:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

public class RangeBasicsDemo {
    public static void main(String[] args) {
        System.out.println("range=" +
            Arrays.toString(IntStream.range(2, 6).toArray()));

        System.out.println("rangeClosed=" +
            Arrays.toString(IntStream.rangeClosed(2, 6).toArray()));

        System.out.println("rangeEqual=" +
            Arrays.toString(IntStream.range(5, 5).toArray()));

        System.out.println("closedEqual=" +
            Arrays.toString(IntStream.rangeClosed(5, 5).toArray()));

        System.out.println("rangeReverse=" +
            Arrays.toString(IntStream.range(7, 3).toArray()));

        System.out.println("closedReverse=" +
            Arrays.toString(IntStream.rangeClosed(7, 3).toArray()));

        System.out.println("negative=" +
            Arrays.toString(IntStream.range(-2, 2).toArray()));

        System.out.println("rangeCount=" +
            IntStream.range(2, 6).count());

        System.out.println("closedCount=" +
            IntStream.rangeClosed(2, 6).count());
    }
}
```

Run on JDK 17 or later; all APIs in the example also exist in Java 8:

```bash
javac RangeBasicsDemo.java
java RangeBasicsDemo
```

Stdout:

```text
range=[2, 3, 4, 5]
rangeClosed=[2, 3, 4, 5, 6]
rangeEqual=[]
closedEqual=[5]
rangeReverse=[]
closedReverse=[]
negative=[-2, -1, 0, 1]
rangeCount=4
closedCount=5
```

Key observations:

1. With the same two arguments `(2, 6)`, `range` has `4` elements while `rangeClosed` has `5` elements.
2. `range(5, 5)` is empty because no integer `n` satisfies `5 <= n < 5`.
3. `rangeClosed(5, 5)` contains `5` because `5 <= n <= 5` holds.
4. `range(7, 3)` and `rangeClosed(7, 3)` are both **empty**: this API does not infer that you want to count backward.
5. Negative values are handled normally in ascending order; `range(-2, 2)` still has an exclusive upper bound.

In the example, `Arrays.toString(...)` is used solely to print values clearly. `toArray()` converts a finite primitive stream into an `int[]` array.

## 4. What Happens When start or end Are Special?

### 4.1. When `start == end`

```text
range(4, 4)       -> []
rangeClosed(4, 4) -> [4]
```

Practical scenario: a range of order numbers from `startOrder` to `endOrder`. If both numbers are equal and the requirement **includes both endpoints**, `rangeClosed` retains that order. If `end` represents **the first position after the data slice**, `range` is right because an `[i, i)` slice has zero elements.

### 4.2. When `start > end`

```text
range(8, 2)       -> []
rangeClosed(8, 2) -> []
```

Both return an empty stream, **do not count downward**, and **do not throw simply because bounds are reversed**. If a user enters invalid bounds and business rules disallow an empty interval, **validate at the application layer**:

```java
// Illustrative snippet, not a standalone program.
if (start > end) {
    throw new IllegalArgumentException("start must not exceed end");
}
int[] values = IntStream.rangeClosed(start, end).toArray();
```

`start`/`end` variables and `IntStream` import must be defined by the calling program. The example simply illustrates how to validate if the application forbids inverted closed intervals.

### 4.3. Do They Create Infinite Streams Automatically?

No. Given two concrete `int` or `long` bounds, `range` and `rangeClosed` describe a **finite** interval. Still, an interval can be huge; calling `toArray()` on a massive range can exhaust memory, and traversing all elements can take a long time. Combine with `limit`, `skip`, `filter`, or process incrementally as required.

Note: these are **primitive streams**, so unnecessary boxing of each number into `Integer`/`Long` is avoided. `IntStream.range(...)` returns `IntStream`, not `List<Integer>`.

## 5. Using range with Array and List Indices

This is the classic practical case where an **exclusive upper bound** should be preferred.

An array of length `length = 4` has valid indices:

```text
0, 1, 2, 3
```

Therefore:

```java
IntStream.range(0, array.length)
```

matches the index set of the loop:

```java
for (int i = 0; i < array.length; i++) {
    // process array[i]
}
```

**Do not write `rangeClosed(0, array.length)` to index an array**, because it also generates `array.length` — an invalid index that causes `ArrayIndexOutOfBoundsException` if accessed.

Likewise, `List.size()` is the element count, while the last index is `size() - 1`. Writing `IntStream.range(0, list.size())` directly expresses Java indexing rules.

### Example 2 — Numbering Positions and Summing an Array Slice

Create the file **IndexRangeDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class IndexRangeDemo {
    public static void main(String[] args) {
        List<String> tasks = Arrays.asList("read", "test", "deploy");

        List<String> indexed = IntStream.range(0, tasks.size())
            .mapToObj(i -> i + ":" + tasks.get(i))
            .collect(Collectors.toList());

        int[] data = {4, 6, 8, 10};

        int sumFromIndexOne = IntStream.range(1, data.length)
            .map(i -> data[i])
            .sum();

        int inclusiveSum = IntStream.rangeClosed(1, 4)
            .sum();

        int[] evens = IntStream.rangeClosed(1, 8)
            .filter(n -> n % 2 == 0)
            .toArray();

        int[] stepTwo = IntStream.range(0, 4)
            .map(i -> 2 + i * 2)
            .toArray();

        System.out.println("indexed=" + indexed);
        System.out.println("sumFromIndexOne=" + sumFromIndexOne);
        System.out.println("inclusiveSum=" + inclusiveSum);
        System.out.println("evens=" + Arrays.toString(evens));
        System.out.println("stepTwo=" + Arrays.toString(stepTwo));
    }
}
```

```bash
javac IndexRangeDemo.java
java IndexRangeDemo
```

Stdout:

```text
indexed=[0:read, 1:test, 2:deploy]
sumFromIndexOne=24
inclusiveSum=10
evens=[2, 4, 6, 8]
stepTwo=[2, 4, 6, 8]
```

Explanation:

- `range(0, tasks.size())` generates `0, 1, 2`; `mapToObj` turns each index into `"i:task"`. `Collectors.toList()` collects the strings into `List<String>`.
- `range(1, data.length)` generates indices `1, 2, 3`, so the sum is `data[1] + data[2] + data[3] = 6 + 8 + 10 = 24`, never touching `data[4]`.
- `rangeClosed(1, 4).sum()` computes `1 + 2 + 3 + 4 = 10` — the upper endpoint `4` itself is included.
- `filter(n -> n % 2 == 0)` selects even numbers from the closed interval `1..8`.
- `range(0, 4).map(i -> 2 + i * 2)` transforms indices into `2, 4, 6, 8`. `range` itself always steps by `1`; here `map` creates a sequence with step `2`.

**When you only need values and not indices**, prefer `tasks.stream()` directly over `range(0, tasks.size()).mapToObj(tasks::get)`. Range is most useful when **the index itself carries meaning**, or when working with arrays and positional data.

For a `List` whose `get(i)` is not constant-time (such as `LinkedList`), repeated indexed access can be inefficient; consider traversing elements directly or using an appropriate data structure.

## 6. LongStream.range and LongStream.rangeClosed

The two methods on `LongStream` follow the **exact same boundary rules**, with `long` inputs and elements:

```java
LongStream.range(10L, 13L)       // 10, 11, 12
LongStream.rangeClosed(10L, 13L) // 10, 11, 12, 13
```

Choose `LongStream` when the range values or domain require `long`, rather than narrowing to `int`. Time data in epoch milliseconds, `long` IDs, or large counters may require `long`; however, avoid materializing huge streams just because `long` has a wide range.

### Example 3 — long Ranges and the Maximum Bound

Create the file **LongRangeDemo.java**:

```java
import java.util.Arrays;
import java.util.stream.LongStream;

public class LongRangeDemo {
    public static void main(String[] args) {
        System.out.println("longRange=" +
            Arrays.toString(LongStream.range(10L, 13L).toArray()));

        System.out.println("longClosed=" +
            Arrays.toString(LongStream.rangeClosed(10L, 13L).toArray()));

        System.out.println("nearLongMax=" +
            Arrays.toString(LongStream.rangeClosed(
                Long.MAX_VALUE - 2,
                Long.MAX_VALUE
            ).toArray()));

        System.out.println("longEqual=" +
            Arrays.toString(LongStream.range(
                Long.MAX_VALUE,
                Long.MAX_VALUE
            ).toArray()));
    }
}
```

```bash
javac LongRangeDemo.java
java LongRangeDemo
```

Stdout:

```text
longRange=[10, 11, 12]
longClosed=[10, 11, 12, 13]
nearLongMax=[9223372036854775805, 9223372036854775806, 9223372036854775807]
longEqual=[]
```

**Why is this example important?** `LongStream.rangeClosed(Long.MAX_VALUE - 2, Long.MAX_VALUE)` validly represents the last three `long` values, **including** `Long.MAX_VALUE`. Trying to rewrite it as `LongStream.range(start, end + 1)` causes `Long.MAX_VALUE + 1` to overflow before `range` receives the argument.

Both `IntStream` and `LongStream` provide `range` and `rangeClosed` factory methods. **`DoubleStream` has no corresponding `range(...)` or `rangeClosed(...)`**. For a fixed-step sequence of floating-point values, you can generate indices with `IntStream.range` and map via `mapToDouble`, while keeping floating-point rounding error in mind.

## 7. Critical Bug: Replacing rangeClosed with range(end + 1)

For small intervals, we often see:

```java
// For ordinary values, these two sequences are identical.
IntStream.rangeClosed(1, 5); // 1, 2, 3, 4, 5
IntStream.range(1, 6);       // 1, 2, 3, 4, 5
```

But **do not assume** the general formula is always:

```java
// Unsafe when end == Integer.MAX_VALUE.
IntStream.range(start, end + 1);
```

Because `int` only holds values from `-2147483648` to `2147483647`, when `end = Integer.MAX_VALUE`, `end + 1` overflows to `Integer.MIN_VALUE`. Then `range(start, end + 1)` becomes an **empty interval** even though data should exist.

### Example 4 — Checking Overflow Near Integer.MAX_VALUE

Create the file **BoundaryRangeDemo.java**:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

public class BoundaryRangeDemo {
    public static void main(String[] args) {
        System.out.println("nearIntMaxExclusive=" +
            Arrays.toString(IntStream.range(
                Integer.MAX_VALUE - 2,
                Integer.MAX_VALUE
            ).toArray()));

        System.out.println("nearIntMaxInclusive=" +
            Arrays.toString(IntStream.rangeClosed(
                Integer.MAX_VALUE - 2,
                Integer.MAX_VALUE
            ).toArray()));

        int overflowedEnd = Integer.MAX_VALUE + 1;
        System.out.println("overflowedEnd=" + overflowedEnd);

        System.out.println("wrongRange=" +
            Arrays.toString(IntStream.range(
                Integer.MAX_VALUE - 2,
                overflowedEnd
            ).toArray()));

        System.out.println("parallelOrdered=" +
            Arrays.toString(IntStream.range(1, 6)
                .parallel()
                .toArray()));
    }
}
```

```bash
javac BoundaryRangeDemo.java
java BoundaryRangeDemo
```

Stdout:

```text
nearIntMaxExclusive=[2147483645, 2147483646]
nearIntMaxInclusive=[2147483645, 2147483646, 2147483647]
overflowedEnd=-2147483648
wrongRange=[]
parallelOrdered=[1, 2, 3, 4, 5]
```

Analysis:

- `range(Integer.MAX_VALUE - 2, Integer.MAX_VALUE)` **excludes** `2147483647`.
- `rangeClosed(Integer.MAX_VALUE - 2, Integer.MAX_VALUE)` **includes** `2147483647` and terminates cleanly.
- `Integer.MAX_VALUE + 1` is evaluated in 32-bit integer arithmetic, yielding `Integer.MIN_VALUE` due to overflow. Hence `range(2147483645, -2147483648)` is empty.
- `parallel()` allows the stream to execute in parallel, yet `toArray()` still returns an array in **encounter order** because the source is ordered. This output does not imply internal tasks ran sequentially.

**Safety rule:** When business logic requires the end bound **to be included**, call `rangeClosed(start, end)` directly. Do not mechanically add `1` to `end`. The exact same issue exists for `LongStream` at `Long.MAX_VALUE`.

A related point: **the return type of summation also has limits**. For example, `IntStream.rangeClosed(1, 100000).sum()` returns `int`, and the mathematical sum exceeds `int`, causing overflow. Use `mapToLong(i -> i).sum()` or a wider numeric type when large sums are needed. **Sum overflow is not a bug in `rangeClosed`**.

## 8. Element Ordering and Parallel Execution

All four factory methods—`IntStream.range`, `IntStream.rangeClosed`, `LongStream.range`, and `LongStream.rangeClosed`—create a **sequential, ordered primitive stream** incrementing by step `1`. For `range(1, 6)`, the encounter order is:

```text
1 -> 2 -> 3 -> 4 -> 5
```

When `parallel()` is called, computation can split across branches while the source still retains its encounter order. Choose the terminal operation to match requirements:

| Terminal operation | Ordering behavior |
| --- | --- |
| `toArray()` on an ordered stream | Resulting array follows encounter order. |
| `forEachOrdered(action)` | Runs actions in encounter order, even on parallel streams. |
| `forEach(action)` on a parallel stream | **No guarantee** on action order; do not use if output order is required. |
| `sum()`, `count()` | Total/count; traversal order is typically not observable. |

Example, given a freshly initialized `IntStream`:

```java
// Illustrative snippet, not a standalone program.
IntStream.range(1, 6)
    .parallel()
    .forEachOrdered(System.out::println);
// Prints 1, 2, 3, 4, 5 on separate lines.
```

Do not depend on the order of `parallel().forEach(System.out::println)`: output can vary from run to run. For small computations over short ranges, `parallel()` also adds splitting/combining overhead and is not automatically faster.

## 9. Non-Unit Steps, Counting Backward, and Floating-Point Sequences

`range` and `rangeClosed` **only generate integers incrementing by `1`**; neither method has a `step` parameter.

### Step 2

A simple approach is using `range` as an **index sequence**, then mapping to the target values:

```java
// Illustrative snippet; import IntStream in real programs.
int[] evens = IntStream.range(0, 4)
    .map(i -> 2 + i * 2)
    .toArray();
// [2, 4, 6, 8]
```

Or if an integer interval is already given:

```java
// Illustrative snippet.
int[] evens = IntStream.rangeClosed(1, 8)
    .filter(n -> n % 2 == 0)
    .toArray();
// [2, 4, 6, 8]
```

`filter` checks every number in the interval, whereas `map` over a bounded index range directly expresses the number of elements to produce. When `start`, `step`, and `count` depend on input data, watch for overflow in `start + i * step`.

### Counting Backward

`range(5, 1)` does not give `5,4,3,2`; it gives an **empty stream**. To count down over a small controlled range, transform an index range:

```java
// Illustrative snippet: sequence 5, 4, 3, 2, 1.
int[] descending = IntStream.rangeClosed(1, 5)
    .map(i -> 6 - i)
    .toArray();
```

In Java 9+ (still applicable today), `IntStream.iterate(seed, hasNext, next)` supports custom stopping conditions and negative steps; if strict Java 8 compatibility is required, `IntStream.iterate(seed, next).limit(n)` works in suitable cases. Whichever approach is chosen, verify step, bounds, and overflow.

### double Sequences

There is no `DoubleStream.range`. If you want `0.0, 0.5, 1.0, 1.5`, use integer indices and convert:

### Example 5 — Converting a range to double Values

Create the file **DoubleRangeDemo.java**:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

public class DoubleRangeDemo {
    public static void main(String[] args) {
        double[] halves = IntStream.range(0, 4)
            .mapToDouble(i -> i * 0.5)
            .toArray();

        System.out.println("halves=" + Arrays.toString(halves));
    }
}
```

```bash
javac DoubleRangeDemo.java
java DoubleRangeDemo
```

Stdout:

```text
halves=[0.0, 0.5, 1.0, 1.5]
```

When using decimal steps such as `0.1`, remember that `double` cannot represent every decimal value exactly. If the application requires monetary or exact decimal precision, choose appropriate types and algorithms.

## 10. Deciding Between Inclusive and Exclusive Ranges

| Business requirement | Way to write | Why |
| --- | --- | --- |
| Iterate indices `0` to `size - 1` | `IntStream.range(0, size)` | `size` is the **element count**, not the last index. |
| Repeat exactly `n` times starting at `0` | `IntStream.range(0, n)` | When `n=0`, an empty result is expected. |
| Numbers `1` through `n`, including `n` | `IntStream.rangeClosed(1, n)` | The end bound is a value that must be processed. |
| Integers from `a` up to before `b` | `IntStream.range(a, b)` | Represents interval `[a, b)`. |
| Integers from `a` to `b`, including `b` | `IntStream.rangeClosed(a, b)` | Represents interval `[a, b]`. |
| Values in the `long` range | `LongStream.range/ rangeClosed` | Uses the right numeric type for bounds and elements. |
| Custom step size | `range(...).map(...)` or conditional `iterate(...)` | Both range factories always increment by `1`. |
| Processing data directly without needing position | `list.stream()` | Avoids creating unnecessary indices. |

A simple question to ask yourself: **"Is the `end` parameter the last element I want, or the first position after the region I want?"**

- If `end` is the **last element**, choose `rangeClosed`.
- If `end` is the **stopping point right after**, choose `range`.

## 11. Common Mistakes and Fixes

### Mistake 1 — Off-by-one

```java
// Wrong if you need all numbers 1,2,3,4,5.
IntStream.range(1, 5);        // only 1..4
// Correct:
IntStream.rangeClosed(1, 5);  // 1..5
```

**Fix:** call the API matching the semantics of the upper bound, not merely out of habit from `for` loops.

### Mistake 2 — Accessing index beyond size

```java
// Wrong if using i to access list.get(i).
IntStream.rangeClosed(0, list.size());
// Correct:
IntStream.range(0, list.size());
```

This snippet is illustrative, assuming `list` already exists. Use an **exclusive** upper bound when indexing. For an empty list, `range(0, 0)` naturally yields zero elements.

### Mistake 3 — Thinking range(start, end) counts backward automatically

`IntStream.range(10, 1)` is empty, not `10,9,...,2`. Explicitly define a descending sequence if business logic requires one.

### Mistake 4 — Using end + 1 without checking overflow

`IntStream.range(start, end + 1)` fails when `end = Integer.MAX_VALUE`. Replace it with `IntStream.rangeClosed(start, end)`. The same applies to `LongStream.rangeClosed` at `Long.MAX_VALUE`.

### Mistake 5 — Summing in a type that is too narrow

The generated sequence may be completely right while `int` `sum()` overflows. Check the result range; if needed, use `mapToLong(i -> i).sum()` or a wider type. Do not confuse a summation overflow with a range boundary bug.

### Mistake 6 — Assuming range validates invalid input

Reversed bounds return an empty stream. If the application must reject `start > end`, **validate inputs yourself**. An empty result can mask a configuration or user error.

### Mistake 7 — Generating a massive sequence then calling toArray

`IntStream.rangeClosed(1, Integer.MAX_VALUE).toArray()` has a huge potential size; do not use it without sufficient memory. Build pipelines with realistic sizes; do not materialize every range into an array merely to process elements one by one.

### Mistake 8 — Assuming parallel forEach ordering

`IntStream.range(1, 6).parallel().forEach(...)` does not promise execution in `1,2,3,4,5` order. If order is required, use `forEachOrdered` or a terminal operation preserving encounter order such as `toArray`.

### Mistake 9 — Assuming DoubleStream.range exists

In standard Java Streams, `range` and `rangeClosed` are provided on `IntStream` and `LongStream`, not `DoubleStream`. Use an `int/long` index sequence and convert via `mapToDouble` if appropriate.

### Mistake 10 — Reusing a terminated Stream

```java
// Stream lifecycle violation: never call two terminal operations on the same stream.
IntStream values = IntStream.range(1, 5);
long count = values.count();
// int sum = values.sum(); // Cannot reuse after count().
```

If both `count` and `sum` are needed, create **two fresh streams** from the bounds or use a single terminal operation returning multiple statistics, such as `summaryStatistics()`. This is a general Stream rule, not specific to `range`.

## 12. Knowledge Self-Check

**Question 1.** What values are in `IntStream.range(3, 7).toArray()`?

**Answer:** `[3, 4, 5, 6]`. The bound `7` is excluded.

**Question 2.** How does `IntStream.rangeClosed(3, 7).toArray()` differ?

**Answer:** `[3, 4, 5, 6, 7]`. The bound `7` is included, yielding one more element.

**Question 3.** Are `range(8, 8)` and `rangeClosed(8, 8)` the same?

**Answer:** No. `range(8, 8)` is empty, whereas `rangeClosed(8, 8)` contains only `8`.

**Question 4.** For a `List` with `size() == 3`, what is the valid index range?

**Answer:** `0,1,2`. Use `IntStream.range(0, list.size())`.

**Question 5.** Should `rangeClosed(10, Integer.MAX_VALUE)` be replaced with `range(10, Integer.MAX_VALUE + 1)`?

**Answer:** No. `Integer.MAX_VALUE + 1` overflows to a negative number, producing the wrong interval. Call `rangeClosed` directly.

**Question 6.** Does `IntStream.range(5, 2)` return `5,4,3` or an empty stream?

**Answer:** An empty stream. `range` does not automatically generate descending numbers.

**Question 7.** What does `LongStream.rangeClosed(10L, 12L)` produce?

**Answer:** `10L, 11L, 12L` — three `long` values.

**Question 8.** What does `IntStream.range(0, 4).map(i -> 3*i).toArray()` return?

**Answer:** `[0, 3, 6, 9]`. `range` generates indices `0..3`, then `map` multiplies each element by `3`.

**Question 9.** Does calling `parallel()` cause `range` to lose its encounter order?

**Answer:** It does not lose encounter order; however, parallel `forEach` does not guarantee **action execution order**. `toArray` on an ordered stream or `forEachOrdered` preserves order as required.

## 13. Official References

- [Oracle Java SE 26 — IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html): `range(int,int)` and `rangeClosed(int,int)`, start/end bound semantics, and primitive terminal operations.
- [Oracle Java SE 26 — LongStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html): the corresponding methods for `long`.
- [Oracle Java SE 26 — DoubleStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html): available methods, contrasting the absence of `range`.
- [Oracle Java SE 26 — Stream package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html): rules for encounter order, terminal operations, and parallel pipelines.

**Key takeaway:** `range(start, end)` creates the interval **`[start, end)`** (excluding `end`); `rangeClosed(start, end)` creates the interval **`[start, end]`** (including `end`). For indices from `0` to `size - 1`, use `range(0, size)`. For numeric values from `1` to `n` including `n`, use `rangeClosed(1, n)`. Never manually add `1` to the upper bound where overflow could occur.
