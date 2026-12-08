# Tracking Extrema, Frequencies, and Simple Statistics in Sequence Processing

## 1. Goals and How to Think When Scanning a Sequence

Given a sequence `a` of `n` elements, we often need to determine: minimum/maximum values, their positions of occurrence, sum, mean, count of each value, number of distinct values, or the most frequent value. These requirements are closely tied to **accumulated state**: each time one more element is read, update the running result using the newly known information.

For example, with `a = [4, -2, 4, 7, -2, 4]` and 0-based indexing:

- `Min = -2`, first occurrence at index `1`; `max = 7`, first occurrence at index `3`.
- `Sum = 15`; `mean = 15/6 = 2.5`.
- Frequencies: `-2` appears `2` times, `4` appears `3` times, `7` appears `1` time; there are `3` distinct values.
- `Mode = 4` as it has the highest frequency.
- Population variance equals `11.25`; median equals `4`.

Each statistic has its own state, update formula, cost, and validity conditions. If results are only needed after reading the entire sequence, we can often compute multiple statistics in **a single O(n) pass**. If range queries, element updates, or sliding windows must be handled, additional data structures may be needed.

## 2. Tracking Minimum, Maximum, and Position

### Extrema in a Single Pass

For a non-empty sequence, initialize with the first element:

~~~text
min = max = a[0]
for i = 1..n-1:
    if a[i] < min: min = a[i]
    if a[i] > max: max = a[i]
~~~

**Loop invariant:** after examining `a[0..i]`, `min` is the smallest value and `max` is the largest value of that prefix. The update step is correct because the new extremum can only be the previous extremum or the newly read element. Since each element is examined once, time is O(n) and auxiliary space is O(1).

Initializing `max = 0` is wrong on all-negative sequences; initializing `min = 0` is wrong on all-positive sequences. Reading `a[0]` also requires a non-empty sequence, so there must be a precondition or a mechanism to handle empty inputs.

### Tracking Indices and Tie-Breaking Rules

To return the **first** occurrence index, initialize `minIndex = maxIndex = 0`, and change the index only when a value is **strictly smaller** or **strictly larger**:

~~~text
if a[i] < min: min = a[i]; minIndex = i
if a[i] > max: max = a[i]; maxIndex = i
~~~

Using `<=` and `>=` causes the last index of the extremum to win. To collect **all extremum positions**, you must store an additional list of indices or perform a second scan; the output can take O(n) length. The tie-breaking rule is part of the specification and cannot be ignored when duplicate elements exist.

### Walkthrough on the Example

| Element just read | Prefix Min | Prefix Max | Prefix Sum |
| ---: | ---: | ---: | ---: |
| 4 | 4 | 4 | 4 |
| -2 | -2 | 4 | 2 |
| 4 | -2 | 4 | 6 |
| 7 | -2 | 7 | 13 |
| -2 | -2 | 7 | 11 |
| 4 | -2 | 7 | 15 |

If extrema need to be output **after each prefix**, you can update and print immediately using O(1) auxiliary space; if all `n` results must be stored, the output array takes O(n) space.

**Important limitation:** a state containing only `min`/`max` supports fast element insertion, but is insufficient for arbitrary element deletion. When the `min` value is removed, we do not know the next `min` without keeping extra information or rescanning the sequence.

## 3. Counting Frequencies, Distinct Elements, and Mode

The frequency of a value `x` is the number of indices `i` such that `a[i] = x`. How the frequency table is represented depends on the value domain.

### Use a Counting Array When the Value Domain Is Small

If every `a[i]` belongs to `[0, 100]`, use `int[] count = new int[101]`; upon encountering `x`, execute `count[x]++`. Indexed access takes O(1) time, building the frequency table takes O(n + R) where `R = 101` including initialization, and space is O(R).

If the value domain is `[L, U]`, you can use `count[x - L]`, provided you check `0 ≤ x - L < R` and avoid overflow when computing the span `U - L + 1`. Do not allocate a huge array just because a few values are far apart, such as `-1,000,000,000` and `1,000,000,000`.

### Use a HashMap When the Value Domain Is Large or Sparse

In Java, `HashMap<Integer, Integer>` lets you use values directly as keys:

~~~java
Map<Integer, Integer> count = new HashMap<>();
for (int x : values) {
    count.merge(x, 1, Integer::sum);
}
~~~

With an appropriately distributed hash function, each update takes O(1) expected time, the entire sequence takes O(n) expected time, and space is O(u) where `u` is the number of distinct values. Do not treat this expected O(1) as an absolute worst-case guarantee.

After building the frequency map:

- `count.getOrDefault(x, 0)` gives the frequency of `x`.
- `count.size()` gives the number of distinct values, **not** the length of the sequence.
- The sum of all frequencies equals `n`: this is a useful invariant for testing.
- Any value with frequency greater than `1` is a duplicate value.
- **Mode** is the value with the highest frequency.

**The mode might not be unique.** For example, `[2, 2, 1, 1]` has two modes, `1` and `2`. If a problem requires a single unique mode, state the rule explicitly: pick the smallest value on a tie, pick the first encountered value, or another policy. `HashMap` does not guarantee iteration order, so do not rely on key order to arbitrarily pick a result.

We can maintain `mode`/`modeCount` while incrementing the count map: when the frequency of `x` exceeds `modeCount`, update; if it equals `modeCount`, compare using the tie-breaking rule. With the "pick smallest value" tie-breaker, update when `count[x] > modeCount` **or** `count[x] == modeCount` and `x < mode`.

If you only need to check "has it appeared yet?", `HashSet` is usually enough; if you want ordered key queries alongside frequencies, `TreeMap` is suitable, though lookup/insertion takes O(log u).

## 4. Sum, Mean, and Arithmetic Statistics

### Sum and Mean

The formulas are `sum = Σ a[i]` and `mean = sum / n` for `n > 0`. Use `long` for the accumulator of `int` values in Java to avoid `int` overflow, and also avoid integer division:

~~~java
long sum = 0;
for (int x : values) {
    sum += x;
}
double mean = (double) sum / values.length;
~~~

In a Java `int[]`, the array length and `int` value range are bounded, so the maximum mathematical sum of the entire array fits within `long`. For data arriving from an unbounded stream, or when summing `long` values, overflow must be handled separately. Casting **after** an `int` sum has overflowed will not rescue the result. For an empty sequence, the mean is undefined.

The mean is very sensitive to outliers: `[1, 2, 3, 100]` has a mean of `26.5`, which is not close to most of the values. When measuring "center", you sometimes also need the median and dispersion metrics.

### Variance and Standard Deviation

With mean `μ`, population variance is:

~~~text
variance_population = (Σ (a[i] - μ)^2) / n       (n > 0)
variance_sample     = (Σ (a[i] - μ)^2) / (n - 1) (n > 1)
standard_deviation  = sqrt(variance)
~~~

Sample variance uses denominator `n - 1` according to the standard unbiased estimator definition for population variance; population variance uses `n`. Name them clearly and do not mix the two concepts. With `[4, -2, 4, 7, -2, 4]`, `mean = 2.5`; sum of squared deviations is `67.5`; population variance is `67.5 / 6 = 11.25`, and sample variance is `67.5 / 5 = 13.5`.

A straightforward two-pass approach computes `mean` in pass one and sums squared deviations in pass two. When data is streaming or to reduce catastrophic cancellation from subtracting two large nearly-equal numbers in `E[x²] - E[x]²`, **Welford's algorithm** can be used:

~~~text
count = 0, mean = 0, M2 = 0
for each x:
    count += 1
    delta = x - mean
    mean += delta / count
    delta2 = x - mean
    M2 += delta * delta2

variance_population = M2 / count         (count > 0)
variance_sample     = M2 / (count - 1)   (count > 1)
~~~

`M2` is the accumulated sum of squared deviations adjusted as `mean` changes. Only `count`, `mean`, and `M2` are needed: O(n) time, O(1) auxiliary space. `double` still has rounding error; if statistics require exact decimal precision or serve financial operations, an appropriate data type and rounding mode must be specified.

### Median and Distinct Elements

The median of a sorted sequence is the middle value if `n` is odd; if `n` is even, it is the average of the two middle values. For example, sorting `[4, -2, 4, 7, -2, 4]` gives `[-2, -2, 4, 4, 4, 7]`, so the median is `4`.

If the median is only needed once, copying and sorting in O(n log n) is simple and leaves the original sequence unchanged. When averaging two large `int` values, do not add them as `int` before dividing, as that can overflow; use `long` or `double` as an intermediate. The exact median cannot be deduced from `min`, `max`, `sum`, and `mean` alone. For a stream needing a continuous median, two heaps are a common approach, though with more complex state and balancing rules.

## 5. Comparison Table by Requirement

| Requirement | State to store | Time for `n` elements | Auxiliary space |
| --- | --- | --- | --- |
| Min, max, first index | Values and indices | O(n) | O(1) |
| Sum, mean | Sum and count | O(n) | O(1) |
| Streaming mean, variance | `count`, `mean`, `M2` | O(n) | O(1) |
| Frequency of all values | Counting array or `HashMap` | O(n + R) or O(n) expected | O(R) or O(u) |
| Mode | Frequencies + `mode`/`modeCount` | O(n) expected with `HashMap` | O(u) |
| Prefix maxima | Current max and result array | O(n) | O(n) if storing results |
| One-time median | Sorted copy of sequence | O(n log n) | O(n) for the copy |
| Sums of `q` ranges on static sequence | Prefix sum array | Build O(n), query O(1)/range | O(n) |

`R` is the counting domain size and `u` is the number of distinct values. Output memory cost is noted separately when multiple results must be stored.

## 6. Java 17+ Example: Combining Multiple Statistics in One Pass

The following self-contained program computes `min`/`max` and their **first** indices, `sum`, `mean`, Welford population variance, frequencies, distinct element count, mode with the "pick smallest value" tie-breaker, and the prefix maxima array. `null`/empty inputs to `summarize` are explicitly rejected.

Save as **SequenceStatsDemo.java**:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class SequenceStatsDemo {
    record Summary(
            int min, int firstMinIndex,
            int max, int firstMaxIndex,
            long sum, double mean, double populationVariance,
            int mode, int modeCount,
            int distinctCount, Map<Integer, Integer> frequencies) {
    }

    static Summary summarize(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }
        if (values.length == 0) {
            throw new IllegalArgumentException("values must not be empty");
        }

        int min = values[0], max = values[0];
        int minIndex = 0, maxIndex = 0;
        int mode = values[0], modeCount = 0;
        long sum = 0;
        double mean = 0.0, m2 = 0.0;
        Map<Integer, Integer> counts = new HashMap<>();

        for (int i = 0; i < values.length; i++) {
            int x = values[i];

            if (x < min) {
                min = x;
                minIndex = i;
            }
            if (x > max) {
                max = x;
                maxIndex = i;
            }

            sum += x;

            int newCount = counts.merge(x, 1, Integer::sum);
            if (newCount > modeCount ||
                    (newCount == modeCount && x < mode)) {
                mode = x;
                modeCount = newCount;
            }

            int processed = i + 1;
            double delta = x - mean;
            mean += delta / processed;
            double deltaAfter = x - mean;
            m2 += delta * deltaAfter;
        }

        return new Summary(
                min, minIndex, max, maxIndex,
                sum, mean, m2 / values.length,
                mode, modeCount, counts.size(), Map.copyOf(counts)
        );
    }

    static int[] prefixMax(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }
        int[] result = new int[values.length];
        for (int i = 0; i < values.length; i++) {
            result[i] = (i == 0) ?
                    values[i] : Math.max(result[i - 1], values[i]);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] values = {4, -2, 4, 7, -2, 4};
        Summary s = summarize(values);

        System.out.printf("min=%d at %d; max=%d at %d%n",
                s.min(), s.firstMinIndex(),
                s.max(), s.firstMaxIndex());
        System.out.printf(Locale.ROOT, "sum=%d; mean=%.2f%n",
                s.sum(), s.mean());
        System.out.printf("mode=%d (%d times); distinct=%d%n",
                s.mode(), s.modeCount(), s.distinctCount());
        System.out.printf(Locale.ROOT, "population variance=%.2f%n",
                s.populationVariance());
        System.out.println("frequency(-2)=" +
                s.frequencies().getOrDefault(-2, 0));
        System.out.println("prefix max=" +
                Arrays.toString(prefixMax(values)));

        try {
            summarize(new int[0]);
        } catch (IllegalArgumentException e) {
            System.out.println("empty: " + e.getMessage());
        }
    }
}
~~~

Compile and run in the directory containing the file, using JDK 17 or later:

~~~bash
javac SequenceStatsDemo.java
java SequenceStatsDemo
~~~

Output:

~~~text
min=-2 at 1; max=7 at 3
sum=15; mean=2.50
mode=4 (3 times); distinct=3
population variance=11.25
frequency(-2)=2
prefix max=[4, 4, 4, 7, 7, 7]
empty: values must not be empty
~~~

**Explanation and costs:**

- For each `x`, two comparisons update the extrema, while `sum` accumulates in `long`. Strict comparisons keep the first position even when extrema repeat.
- `counts.merge` increments frequency. `mode` is updated when the count hits a new record or ties with a smaller value than the current `mode`. Thus the result does not depend on `HashMap` iteration order.
- `mean` and `m2` are updated via Welford's algorithm. The method returns population variance `m2 / n`, which is `11.25` for the example above. When `n = 1`, population variance is `0`.
- `Map.copyOf` returns an unmodifiable copy of the frequency table so callers cannot mutate it directly. The original `values` array is not modified.
- `summarize` takes O(n) **expected** time and O(u) space for `u` distinct keys. Without frequency/mode tracking, extrema, `sum`, and Welford statistics need only O(1) auxiliary space.
- `prefixMax` produces an array of length `n`; each position `i` stores `max(a[0], ..., a[i])`, with O(n) total time and O(n) output space. For an empty sequence, it returns an empty array; whereas `summarize` rejects empty sequences because `min`/`mean` are undefined under its contract.

This example handles a single-threaded `int[]` array. Decimal data, multithreading, or infinite input streams may require different policies for numeric types, synchronization, and capacity.

## 7. Static Sequences, Range Queries, and Sliding Windows

### Range Sums When the Sequence Does Not Change

If there are `q` queries asking for "the sum from `l` to `r`", build prefix sums:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]
sum(l,r) = prefix[r+1] - prefix[l]    (0 <= l <= r < n)
~~~

Use `long[]` if `a[i]` is `int`. Building takes O(n), answering one range sum takes O(1), and space is O(n). The average of a segment of length `r - l + 1` is `sum(l, r) / (double) (r - l + 1)`. If the sequence is updated frequently, prefix sums are usually unfavorable because a single change affects many subsequent sums; consider a Fenwick tree or segment tree if requirements go beyond basic static statistics.

### Fixed-Length Windows of Size `k`

A sliding window consists of exactly `k` contiguous elements. After shifting one position to the right, one element leaves and one new element enters:

- **Window sum:** add the entering element and subtract the leaving element, O(1) per step.
- **Window mean:** window sum divided by `k`, O(1) per step after updating the sum.
- **Window frequencies:** increment the entering element's count, decrement the leaving element's count, and remove the key if its count drops to `0`; O(1) expected per step with `HashMap`.
- **Window min/max:** a single `min`/`max` variable is insufficient when the extremum leaves the window. A **monotonic deque** storing candidate indices can be used, achieving O(n) total time across all windows.
- **Window median:** more complex, due to both insertions and deletions; requires an order-maintaining structure or two heaps with appropriate lazy deletion.

Example `a = [2, 1, 4, 3, 5]`, `k = 3`: window sums are `[7, 8, 12]`; window maxima are `[4, 4, 5]`. Valid values of `k` must be specified, e.g., `1 ≤ k ≤ n`; behavior for `k = 0` or `k > n` must be defined before implementing.

### Answering Multiple Frequency Queries

A single query can scan in O(n). If there are `q` frequency queries on the same sequence and `q` is very large, build a `HashMap` in O(n) expected time, after which each query takes O(1) average time. If the sequence is sorted and static, two binary searches (lower bound and upper bound) can find the number of elements equal to `x` in O(log n) per query without needing a frequency map.

## 8. Edge Cases to Specify Clearly

| Situation | Behavior and considerations |
| --- | --- |
| Empty sequence | Min/max/mean/mode/median are typically undefined; reject or use a type representing absence |
| Single element | `Min = max = mode =` that value, population variance `= 0`; sample variance is undefined |
| All negative numbers | Max is still negative; never default `max = 0` |
| Multiple equal extrema | Specify whether to take the first, last, or all positions |
| Multiple modes with same frequency | Specify selection rule; avoid depending on `Map` order |
| Very large `int` elements | Use `long` for `sum`; when averaging two middle integers for median, avoid `int` addition overflow |
| Large, sparse, or negative key domain | Use `HashMap` or coordinate compression; never index a counting array directly with negative numbers |
| `double` data with `NaN`/`Infinity` | Set a policy upfront; standard numeric comparisons with `NaN` do not behave like finite numbers |
| Elements deleted or updated | A single current `min`/`max` or `mode` cannot derive the new state |
| Concurrent updates from multiple threads | Standard `HashMap` and statistic variables are not thread-safe under concurrent writes |

With `double`, rounding error is normal; in tests, compare within an appropriate tolerance instead of demanding exact equality in all cases. For integer sums within an appropriate domain, use exact equality.

If only `min`, `max`, `mean`, and variance are needed from a data stream, O(1) state via accumulation variables suffices; **exact frequencies for all keys** generally require space proportional to the number of distinct keys. The exact median of a stream also cannot be derived from a few simple aggregate variables.

## 9. Proving Correctness and Generating Tests

Write postconditions before writing code:

- `Min` is an element of the sequence and is no greater than any element; `max` is also an element of the sequence and is no smaller than any element.
- If `firstMinIndex` is returned, `a[firstMinIndex] = min` and no smaller index holds `min`.
- `Sum` equals the exact mathematical sum of the elements; `mean = sum / n` when `n > 0`.
- For every value `x`, `frequency(x)` equals the exact number of positions where `a[i] = x`; the sum of all frequencies equals `n`.
- `Mode` has the highest frequency and satisfies the tie-breaking rule.
- `PrefixMax[i] = max(a[0], ..., a[i])` and is non-decreasing as `i` increases.
- If variance is returned, state clearly whether it is population or sample variance.

Essential test table:

| Input | Expected answer or property |
| --- | --- |
| `[5]` | `Min=max=mode=5`; `sum=5`; `mean=5`; population variance`=0` |
| `[-9, -4, -7]` | `Max=-4`, not `0` |
| `[2, 2, 1, 1]` | `Mode=1` if tie-breaker picks smallest value |
| `[0, 0, 0]` | `Distinct=1`; `mode=0`; variance`=0` |
| `[Integer.MAX_VALUE, Integer.MAX_VALUE]` | `Sum=4294967294` (`long`) |
| `[4, -2, 4, 7, -2, 4]` | `Min=-2` at `1`; `max=7` at `3`; `sum=15`; `mode=4`; `mean=2.5` |
| `[]` and `null` | Fails per contract, does not return a fake `"min=0"` |

You can run property-based tests on random inputs: after every frequency increment, the sum of counts in the map equals the number of elements read so far; after every step, `min ≤ every examined element ≤ max`; `prefixMax` is non-decreasing; and statistics do not mutate the source sequence. For finite data, the ideal mean lies between `min` and `max` (allowing appropriate floating-point tolerance).

## 10. Common Pitfalls

1. **Wrong extremum initialization:** `max = 0` or `min = 0` breaks all-negative or all-positive sequences.
2. **Undefined tie-breaking policy:** first vs. last extremum position differs based on `<` versus `<=`.
3. **Confusing key count with element count:** `HashMap.size()` returns `u`, not `n`.
4. **Using `HashMap` iteration order to decide mode:** there is no order guarantee, and results may not reproducibly obey the tie-breaking policy.
5. **Integer division in `sum / n`:** drops the fractional part; cast before dividing.
6. **Adding with `int` then casting to `long`:** addition already overflowed before casting; use a `long sum` variable from the start.
7. **Forgetting empty sequences:** `a[0]` cannot be read and division by `n = 0` is invalid.
8. **Mixing sample and population variance:** denominator `n - 1` is only valid when `n > 1` and has a distinct statistical meaning.
9. **Using single `min`/`max` variables under deletions:** unable to determine the next candidate when the extremum disappears.
10. **Over-engineering:** a problem needing only the final `min`/`max` does not need a heap, balanced tree, or frequency map.

## 11. Practice Exercises

1. Write a function returning the **first and last positions of the maximum value**; define behavior for empty sequences, single elements, and multiple duplicate maxima.
2. For `[-3, 2, -3, 5, 2, 5]`, build the frequency table and find all modes; then apply the "pick smallest value" tie-breaker.
3. Write a streaming statistics tracker keeping only `min`, `max`, `long sum`, `count`, `mean`, and `M2`. Explain why all elements do not need to be stored.
4. Given `[2, 1, 4, 3, 5]` and `k = 3`, compute `sum`, `mean`, and `max` for each window by hand; explain why updating `sum` is simpler than updating `max` when an element leaves the window.
5. Given `100,000` values and `100,000` queries asking "how many times does `x` appear?", compare direct scanning, `HashMap`, and a counting array when all values fall within `[0, 100]`.

**Key takeaway:** `min`/`max`, sum, mean, and variance can be computed with small state in a sequential scan; frequencies and mode require value-based counters; medians or dynamic window statistics may require sorting or other supporting structures. The deciding factors are **the required operations, valid input domain, and output guarantees**.
