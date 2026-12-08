# Memory Cost and Data with Very Large Value Domains

Distribution sorting leverages **key** structure—value range, digits, or value intervals—rather than merely comparing pairs of elements. Counting sort, radix sort, and bucket sort are key representatives. They can achieve linear time under the right conditions, yet efficiency depends heavily on memory organization. When data has only a few hundred elements while keys span from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`, a direct value-indexed counting array is a poor choice or impossible to allocate.

This lesson focuses on **memory cost and data with very large value domains** under **Distribution Sorting**. The goal is to distinguish **element count**, **value-domain width**, **distinct key count**, **digit count**, and **memory budget**, choosing suitable structures instead of applying direct counting sort everywhere.

## 1. Quantities That Must Be Measured Accurately

Given an integer array `a` of `n` elements, define:

- **n:** number of input elements, including duplicates.
- **min, max:** actual minimum and maximum values in a non-empty array.
- **R = max − min + 1:** number of possible integer values in the closed interval `[min, max]`, even if few values actually appear in the array.
- **k:** number of **distinct keys actually present**, always `0 ≤ k ≤ n`, and `k ≤ R` when `n > 0`.
- **B:** number of buckets or possible digit values in one radix sort pass, e.g., `B = 256` for a byte.
- **d:** number of digit passes, e.g., `d = 4` for 32-bit `int` processed byte-by-byte.

Never equate `R` with `n` or `k`. For example, `a = [Integer.MIN_VALUE, 5, Integer.MAX_VALUE, 5]` has `n = 4`, `k = 3`, yet `R = 4,294,967,296`. `R` can be vastly larger than `n`, even exceeding Java's maximum allowed array length.

**Important unit:** one element of `int[]` uses 4 bytes of integer payload (excluding array header, alignment padding, and other memory overhead). A counting array of `R` elements requires roughly **4 × R bytes** for counters alone. Actual memory also depends on the runtime and data structures; `4 × R` is a raw payload estimate, **not an exact prediction of total Java heap usage**.

## 2. Direct Counting Sort: When Fast, When Over Budget?

For integer keys with a narrow enough value domain, counting sort stores `frequency[v − min]` = number of elements with value `v`. After counting, scan slots `0` through `R−1` and write each value out its counted number of times. For `a = [3, −1, 2, −1, 0, 3]`, `min = −1`, `max = 3`:

| Bucket Index | 0 | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Value for Bucket | −1 | 0 | 1 | 2 | 3 |
| Occurrences | 2 | 1 | 0 | 1 | 2 |

Result: **[−1, −1, 0, 2, 3, 3]**. Only `R = 5` counters are needed for `n = 6` elements. The counting array is zero-initialized; allocating and scanning it also carry cost.

**Complexity of count-and-overwrite:** `O(n + R)` time and `O(R)` auxiliary space. It modifies the `int` array in place in the sense that results stay in the input array, yet **that does not mean `O(1)` space**, because `frequency` is still allocated.

**Stability note:** “count then write values back” handles integers only and does not preserve relative order of **records with equal keys**. Stable counting sort adds an output array, prefix sums to determine positions, and stable record placement, typically needing `O(n + R)` auxiliary space. Never call all counting sort variants stable without checking how output is built.

## 3. Ultra-Wide Domains: Small n Cannot Rescue a Direct Counting Array

Consider two integers:
- `a[0] = Integer.MIN_VALUE = −2,147,483,648`.
- `a[1] = Integer.MAX_VALUE = 2,147,483,647`.

The contiguous integer key domain for these two boundary values has:

~~~text
R = max - min + 1
  = 2,147,483,647 - (-2,147,483,648) + 1
  = 4,294,967,296 = 2^32 slots.

Raw capacity of int[R] = 4 × 4,294,967,296
                       = 17,179,869,184 bytes
                       = 16 GiB, excluding overhead.
~~~

That is an enormous number of counters just to sort **two numbers**! Moreover, Java cannot even represent an array length as large as this `R` in an `int`. Allocating an `int[]` with too many bins is not merely slow; it causes array-size errors, out-of-memory failures, or severe GC pressure on the JVM.

This is the key insight: counting sort can be linear in **n + R**, yet **not linear in `n`** if `R` grows independently of `n`. Even at `n = 2`, `R` can be in the billions. Complexity must state parameter `R` explicitly and never collapse to `O(n)` unless the value domain is bounded.

Even when `R` fits in `int`, a dense array can still make no sense when `R` is large and `n` is tiny. For instance, 100 elements spread across one million values still require allocating, initializing, and scanning one million counters.

## 4. Safe Domain Calculation and Pre-Allocation Limits

For 32-bit signed integers in Java, **`max − min + 1` computed in `int` can overflow**. If `max = Integer.MAX_VALUE` and `min = Integer.MIN_VALUE`, the mathematical result is `2^32`, which `int` subtraction cannot represent.

**Correct approach:** widen both operands to `long` before subtracting.

~~~java
long range = (long) max - (long) min + 1L;
if (range > MAX_DENSE_BINS) {
    throw new IllegalArgumentException("value range is too wide");
}
int[] frequency = new int[(int) range];
~~~

When computing bucket indices, also subtract in `long` first and cast to `int` only after verifying `range` is small enough. In the full example, `MAX_DENSE_BINS = 1_000_000` is an **illustrative memory-policy threshold**, not a universal optimum for all applications. In production, choose thresholds based on heap size, concurrency, intermediate array counts, latency limits, and dataset size.

Pre-check workflow before selecting dense counting:

1. For `n = 0` or `1`, no counting array is needed to sort; return immediately.
2. Find `min` and `max` in a single `O(n)` scan if data is non-empty.
3. Compute `R` in `long`; verify `R` is representable and within your bin budget.
4. Estimate frequency memory (`4 × R` bytes) **plus** output array memory if stability is required.
5. Allocate `frequency` only after passing these checks; otherwise, switch structures.

Never attempt a giant allocation and rely on catching `OutOfMemoryError` as normal control flow. Pre-checking against a budget is safer and predictable.

## 5. Sparse Data: Counting Only Values That Actually Appear

When `k` is tiny relative to `R`, a **sparse** counting structure stores only occurring values. A Java `TreeMap<Integer, Integer>` handles this directly:

- Scan `n` elements, incrementing each key's frequency.
- Keys in `TreeMap` are maintained in ascending order.
- Iterate from smallest key to largest, emitting each key its counted number of times.

For example, `[Integer.MAX_VALUE, −2, Integer.MIN_VALUE, 5, −2]` has only **4 distinct keys** even though `R` spans the entire `int` domain. `TreeMap` holds 4 entries, not `4,294,967,296` buckets.

Expected complexity for `k` distinct keys is **O(n log(k + 1) + n + k)** time (balanced-tree inserts/lookups plus writing `n` elements) and **O(k)** auxiliary structure space. The `+1` merely keeps the expression well-defined for small `k`. In return, each `TreeMap` entry carries object/node overhead, references, tree structure, and potentially boxing; it is less compact than `int[]` when `R` is small.

**`HashMap` does not sort automatically:** if you count with a `HashMap`, never iterate its entries assuming keys emerge in order. You must extract the `k` keys and sort them, costing `O(n)` average time to count and `O(k log k)` to sort keys, plus `O(n)` to write elements.

Sparse approaches fit well when data has many repeats over a wide domain. If `k` is close to `n`, `TreeMap` can consume more memory and comparison work than sorting the array directly with a comparison algorithm.

## 6. Coordinate Compression: Shrinking Existing Keys into a Small Domain

**Coordinate compression** maps sparse, huge values into contiguous indices `0..k−1` while preserving order among distinct values.

Example:

~~~text
Original values:    [-2_000_000_000, 5, 900_000_000, 5]
Sorted unique keys: [-2_000_000_000, 5, 900_000_000]
Compressed indices: [0, 1, 2]
Compressed array:   [0, 1, 2, 1]
Counts per index:   [1, 2, 1]
~~~

To reconstruct sorted data, iterate compressed indices in ascending order and map back to original values. For records requiring stability, keep the index mapping and run stable distribution using prefix sums over the **compressed domain `k`**, rather than merely regenerating keys.

Common steps:

1. Build a list of the keys of the `n` elements.
2. Sort and deduplicate to obtain `k` ascending keys.
3. Map each original key to its rank (via binary search or a map).
4. Use compressed indices in counting, prefix sums, or downstream structures.

Coordinate compression shrinks **counter storage** from `O(R)` to `O(k)`, yet **is not free**: ordering keys usually requires comparison sorting, e.g., `O(n log n)` time when sorting all `n` keys. Never say “coordinate compression + counting sort is always `O(n)`”; preprocessing can dominate.

Compression shines when many subsequent operations run on **ranks** (Fenwick trees, segment trees, frequency prefix queries) rather than just sorting once.

## 7. Radix Sort: Cost Driven by Digits, Not Contiguous Range R

For fixed-bit-width integers, **radix sort** groups by digits/bit chunks without allocating an `R`-sized array. For 32-bit `int`:

- Choose radix `B = 256`, i.e., one 8-bit byte.
- Run `d = 4` passes, from lowest byte to highest byte (LSD radix).
- Each pass builds a 256-bucket counting array and **stably** scatters elements to a buffer.
- After 4 passes, all keys are sorted in byte order provided byte order is properly designed.

One pass on `n` elements and `B` groups costs **O(n + B)**; `d` passes cost **O(d(n + B))**. For 32-bit `int`, `d = 4` and `B = 256` are constant, so this can be viewed as `O(n)` in element count under a fixed-key model. Auxiliary space is **O(n + B)**: one `n`-int buffer plus small 256-element arrays.

Unlike dense counting sort, radix **never allocates `R` buckets**. Even with two keys at opposite ends of `int`, each pass still uses only 256 groups.

**Trade-off:** radix makes multiple passes over the data, and the `O(n)` buffer can be too large under tight memory limits. For variable-length keys like strings or arbitrary-precision integers, cost must be measured by actual digits/bytes rather than assuming four passes.

## 8. Negatives and Stability in Radix Sort

If Java `int` bits are treated merely as **unsigned** integers, negative values end up after non-negative values in unsigned bit order. That is **wrong** for Java's standard signed ascending order.

In the program below, we use a transformed key:

~~~text
transformed = value XOR Integer.MIN_VALUE
bucket = (transformed >>> (pass * 8)) & 255
~~~

XORing with `Integer.MIN_VALUE` flips the **sign bit**: negative values precede non-negatives under unsigned order of the transformed key, while internal order within each half is preserved. Sorting the 4 bytes of `transformed` yields signed ascending `int` order. Original data is written out—**not** replaced by XORed keys.

Each byte-counting pass must be **stable**: elements with the same current byte keep the relative order established by lower-byte passes. In the program, `starts[bucket]` is built from prefix sums, then `source` is scanned left to right and written to `target` at incrementing positions. That preserves per-pass stability.

Grouping by byte while scrambling equal-byte elements breaks LSD from low to high and produces wrong output. That is the difference between “counting to regenerate values” and “counting to distribute records stably”.

## 9. Bucket Sort and Often-Overlooked Costs

**Bucket sort** maps values into groups using a distribution rule, sorts inside each group, and concatenates groups in order. Three kinds of memory must be considered:

1. Memory to manage the buckets (an array of `B` bucket heads or list objects).
2. Memory to store elements inside buckets (typically `O(n)` total, plus collection spare capacity).
3. Memory and stack used by the sorting algorithm **inside each bucket**.

Complexity is not automatically `O(n)`: if all elements fall into one bucket, internal work resembles comparison-sorting `n` elements. Uniform distribution and picking `B` matter greatly. Under heavy skew or unknown distribution, a guaranteed `O(n log n)` method may be more reliable.

**Sparse-value bucketing** does not require allocating every bucket from `min` to `max`. You can allocate buckets only for actually used groups, though you must then order the groups—much like keeping keys ordered in a map.

## 10. Comparing Strategies by Time and Space

| Strategy | Typical Time for Analysis | Auxiliary Space | Best Suited When |
| --- | --- | --- | --- |
| Direct counting, overwrite `int` | `O(n + R)` | `O(R)` | `R` is small relative to memory budget |
| Stable counting for records | `O(n + R)` | `O(n + R)` | `R` is small and equal-key record order matters |
| `TreeMap` counting present keys | `O(n log(k + 1) + n + k)` | `O(k)` entries plus overhead | `R` is huge, `k` is fairly small |
| `HashMap` count + sort `k` keys | `O(n)` avg count, `O(k log k)` sort, plus `O(n)` emit | `O(k)` plus sort space | Sparse keys, flexible key sorting |
| Coordinate compression then count | Often `O(n log n)` preprocessing + `O(n + k)` scatter | `O(n + k)` impl-dependent | Ranks can be reused across many operations |
| LSD radix, 4 bytes/`int` | `O(4(n + 256))` | `O(n + 256)` | 32-bit `int` keys, enough RAM for buffer |
| Bucket sort | Depends on distribution and per-bucket sort | Typically `O(n + B)` plus overhead | Valid distribution assumption or strong bucketing rule |
| Comparison sort on array | `O(n log n)` with guaranteed algorithms | Algorithm/impl-dependent | Avoid `R`-sized allocation or keys lack exploitable structure |

In the table, `O(k)` for `TreeMap` counts **entries**, not a promise that each entry takes only a few bytes. Compression, maps, buckets, and radix use intermediate structures with differing overhead. In Java, measure peak heap and throughput on real data if operating near memory limits.

## 11. Java 17+ Program Comparing Three Approaches

The program demonstrates:

- **`sortDenseCounting`:** allocates a counting array only if `R` is within `MAX_DENSE_BINS`; handles negative numbers by offsetting from `min`, overwriting values in place.
- **`sortSparseTreeMap`:** keeps counters only for the `k` distinct keys present, naturally ordered in the tree.
- **`sortSignedRadix`:** splits keys into four bytes, uses 256 buckets per pass, and handles sign via XOR with `Integer.MIN_VALUE`; output ends up in the passed array.

Full file named **DistributionSortMemory.java**:

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.TreeMap;

public final class DistributionSortMemory {
    private static final int MAX_DENSE_BINS = 1_000_000;

    private DistributionSortMemory() {
    }

    private static void requireArray(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
    }

    public static void sortDenseCounting(int[] a) {
        requireArray(a);
        if (a.length < 2) {
            return;
        }

        int min = a[0];
        int max = a[0];
        for (int value : a) {
            if (value < min) {
                min = value;
            }
            if (value > max) {
                max = value;
            }
        }

        long bins = (long) max - (long) min + 1L;
        if (bins > MAX_DENSE_BINS) {
            throw new IllegalArgumentException("value range is too wide");
        }

        int[] frequency = new int[(int) bins];
        for (int value : a) {
            frequency[(int) ((long) value - min)]++;
        }

        int index = 0;
        for (int bucket = 0; bucket < frequency.length; bucket++) {
            int value = (int) ((long) min + bucket);
            for (int remaining = frequency[bucket]; remaining > 0; remaining--) {
                a[index++] = value;
            }
        }
    }

    public static void sortSparseTreeMap(int[] a) {
        requireArray(a);
        TreeMap<Integer, Integer> frequency = new TreeMap<>();
        for (int value : a) {
            frequency.merge(value, 1, Integer::sum);
        }

        int index = 0;
        for (Map.Entry<Integer, Integer> entry : frequency.entrySet()) {
            for (int i = 0; i < entry.getValue(); i++) {
                a[index++] = entry.getKey();
            }
        }
    }

    public static void sortSignedRadix(int[] a) {
        requireArray(a);
        int[] buffer = new int[a.length];
        int[] source = a;
        int[] target = buffer;
        int[] counts = new int[256];
        int[] starts = new int[256];

        for (int pass = 0; pass < 4; pass++) {
            Arrays.fill(counts, 0);
            int shift = pass * 8;

            for (int value : source) {
                int bucket = ((value ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
                counts[bucket]++;
            }

            starts[0] = 0;
            for (int b = 1; b < 256; b++) {
                starts[b] = starts[b - 1] + counts[b - 1];
            }

            for (int value : source) {
                int bucket = ((value ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
                target[starts[bucket]++] = value;
            }

            int[] temporary = source;
            source = target;
            target = temporary;
        }

        if (source != a) {
            System.arraycopy(source, 0, a, 0, a.length);
        }
    }

    private static void checkOne(int[] input) {
        int[] expected = input.clone();
        Arrays.sort(expected);

        int[] dense = input.clone();
        int[] sparse = input.clone();
        int[] radix = input.clone();
        sortDenseCounting(dense);
        sortSparseTreeMap(sparse);
        sortSignedRadix(radix);

        if (!Arrays.equals(expected, dense)
                || !Arrays.equals(expected, sparse)
                || !Arrays.equals(expected, radix)) {
            throw new AssertionError("Mismatch on " + Arrays.toString(input));
        }
    }

    private static void verifySmallCases() {
        int[] alphabet = {-2, 0, 2};
        int checked = 0;
        for (int length = 0; length <= 5; length++) {
            int combinations = 1;
            for (int i = 0; i < length; i++) {
                combinations *= alphabet.length;
            }

            for (int encoded = 0; encoded < combinations; encoded++) {
                int[] input = new int[length];
                int remaining = encoded;
                for (int i = 0; i < length; i++) {
                    input[i] = alphabet[remaining % alphabet.length];
                    remaining /= alphabet.length;
                }
                checkOne(input);
                checked++;
            }
        }

        int[] extremes = {
            Integer.MAX_VALUE, -2, Integer.MIN_VALUE, 5, -2
        };
        int[] reference = extremes.clone();
        Arrays.sort(reference);
        int[] sparse = extremes.clone();
        int[] radix = extremes.clone();
        sortSparseTreeMap(sparse);
        sortSignedRadix(radix);

        if (!Arrays.equals(reference, sparse)
                || !Arrays.equals(reference, radix)) {
            throw new AssertionError("Extreme values test failed");
        }

        System.out.println("Verified " + checked + " generated arrays: PASS");
        System.out.println("Extreme values test: PASS");
    }

    public static void main(String[] args) {
        int[] smallDomain = {3, -1, 2, -1, 0, 3};
        sortDenseCounting(smallDomain);
        System.out.println("Dense: " + Arrays.toString(smallDomain));

        int[] sparseDomain = {
            Integer.MAX_VALUE, -2, Integer.MIN_VALUE, 5, -2
        };
        int[] radixInput = sparseDomain.clone();
        sortSparseTreeMap(sparseDomain);
        sortSignedRadix(radixInput);
        System.out.println("Sparse: " + Arrays.toString(sparseDomain));
        System.out.println("Radix: " + Arrays.toString(radixInput));

        long fullRange = (long) Integer.MAX_VALUE
                - (long) Integer.MIN_VALUE + 1L;
        System.out.println("Full int domain bins: " + fullRange);

        try {
            sortDenseCounting(radixInput);
            System.out.println("Dense range guard: FAILED");
        } catch (IllegalArgumentException expected) {
            System.out.println("Dense range guard: PASS");
        }
        verifySmallCases();
    }

~~~

Compile and run from the file's directory:

~~~bash
javac DistributionSortMemory.java
java DistributionSortMemory
~~~

Exact output:

~~~text
Dense: [-1, -1, 0, 2, 3, 3]
Sparse: [-2147483648, -2, -2, 5, 2147483647]
Radix: [-2147483648, -2, -2, 5, 2147483647]
Full int domain bins: 4294967296
Dense range guard: PASS
Verified 364 generated arrays: PASS
Extreme values test: PASS
~~~

The self-check takes alphabet `{-2, 0, 2}`, generating all arrays of length 0 through 5: `1 + 3 + 9 + 27 + 81 + 243 = 364 arrays`. All three approaches run on independent copies and are checked against `Arrays.sort`. These test arrays have small `R`, so dense allocation is permitted. Next, the extreme-value test with `Integer.MIN_VALUE` and `Integer.MAX_VALUE` verifies only sparse and radix, because dense must reject the overly wide domain.

**Sample limitation:** the dense method overwrites an `int` array and therefore cannot serve as evidence for stability of records with satellite fields. All three methods demonstrate the “sort integers in ascending order” contract, not an API that automatically selects the optimal algorithm for every dataset.

## 12. Practical Memory Analysis of the Examples

In the dense case, beyond the existing input array, an `int[]` of length `R` is allocated; when `R = 1,000,000`, `int` elements take `4,000,000` bytes, roughly `3.81 MiB` excluding overhead. For smaller `R`, this memory shrinks proportionally.

In sparse `TreeMap`, the number of entries equals `k`; each entry is a balanced-tree node and values are boxed as reference/value objects. For the same `k`, it can consume far more bytes than a `k`-length `int[]`. Yet if `k` is only `10` while `R` is a billion, the difference in bucket count outweighs per-entry overhead.

In radix, the `int[]` buffer holds `n` values (~`4n` bytes of payload), plus two 256-element count/start arrays (~`2 KiB` of integer data) and a few local variables. For very large `n`, the `O(n)` buffer dominates; for small `n`, the 256-bucket arrays are nearly fixed overhead. In the demo, after four passes, data ends up back in the input array without allocating four separate buffers.

**Do not confuse existing data with auxiliary memory:** in extra-space analysis, the initial `input` array does not count as extra allocated space; in real heap capacity planning, **both input and auxiliary memory** occupy RAM. The two measurements answer different questions.

## 13. Decision-Making by n, R, k, and Key Type

A practical strategy-selection workflow:

1. **Define the data contract.** Are keys `int`/`long`, strings, or floats? Sorting keys or records? Is stability needed? May the original array be mutated?
2. **Handle trivial inputs.** For `n ≤ 1`, no full distribution structure is needed; an empty array has no `min`/`max`.
3. **Measure `R` safely.** For `int`, use `long` for `max − min + 1`; compare against your budget, not just `n`.
4. **Estimate `k` or sparsity.** If distinct keys are few, consider a frequency map or coordinate compression. You do not need an expensive structure to count `k` if input characteristics already guide the choice.
5. **Consider fixed-width keys.** For 32-bit `int` with enough RAM for a buffer, radix avoids dependence on `R`; for variable-length keys, byte cost and lexicographic order must be re-evaluated.
6. **Evaluate system constraints.** Concurrent requests, heap size, GC pressure, cache locality, and latency can make a theoretically faster option slower in practice.
7. **Verify before optimizing.** Compare against a standard sort on small cases, negatives, duplicates, all-equal arrays, `int` extremes, and sorted/reversed inputs.

Two decision examples:

- **`n = 1,000,000, R = 20`:** counting sort is very attractive because the frequency array is tiny; check stability if sorting records.
- **`n = 100, R = 2^32, k = 4`:** never allocate a domain-wide counting array; a `TreeMap` of frequencies or a simple comparison sort fits better, while four radix passes rarely pay off when `n` is tiny.

No single `R/n` threshold fits every environment. Base decisions on real memory limits and benchmarks.

## 14. Common Mistakes and Edge Cases

| Scenario | Correct Action | Common Mistake |
| --- | --- | --- |
| Empty array | Return empty before computing `min`/`max` | Accessing `a[0]` |
| Single element | No distribution needed | Allocating a giant counting array |
| Many duplicates | Count exact frequencies and preserve multiplicities | Dropping duplicates by using a set |
| Negative numbers | Use safe `v − min` or proper bit mapping | Indexing directly with negative `v` |
| Extreme `int` bounds | Compute `R` in `long` before allocating | `int` overflow corrupting `R` |
| Large `R`, small `n` | Pick sparse, radix, or comparison approach | Creating `int[R]` and hitting OOM |
| Frequency `HashMap` | Sort keys before emitting | Assuming `HashMap` iterates in order |
| Stable LSD radix | Preserve intra-group order in every pass | Unstable distribution |
| Sorting signed `int`s | Handle sign bit consistently | Sorting as unsigned `int`s |
| Sorting records | Keep payloads and stability if needed | Overwriting keys and losing records |
| Tight memory | Account for input, buffers, maps, and concurrent tasks | Counting only the `frequency` array |

**Memory-unit pitfall:** `1 GiB = 1,073,741,824` bytes, different from `1 GB = 1,000,000,000` bytes. Near RAM limits, distinguish units and include overhead.

**Multiplication overflow on size estimates:** computing `bytes = 4 × R` in `int` can overflow. Use `long` or wider integers when estimating, and check JVM and OS limits.

## 15. Applied Exercises

**Exercise 1 — Choosing a structure:** Given `n = 10,000` records with keys spread in `[−1,000,000,000, 1,000,000,000]` yet only `k = 20` distinct keys, propose at least two solutions. Compare counting structures, initialization cost, stability requirements, and output construction cost.

**Exercise 2 — Stable counting after compression:** Write pseudocode to compress keys into `0..k−1` and then use prefix sums to distribute records in key order while preserving equal-key record order. Explicitly state the cost of obtaining the `k` ordered keys, key mapping, and the `n`-element output array.

**Exercise 3 — Radix with negatives:** Explain via bit order why `Integer.MIN_VALUE` must precede `0` in signed ascending sort. Test with `−1`, `0`, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE`, and verify the sign-bit XOR transform.

**Exercise 4 — Memory budget:** Given at most `64 MiB` of auxiliary memory, `n = 5,000,000`, and `R = 10,000,000`. Estimate the sizes of `frequency`, `output`, and remaining memory. Ask whether allocating both simultaneously fits the budget; state assumptions on element size, overhead, and runtime memory.

**Summary questions:** Why does a huge `R` not imply a large `k`? Why must stable counting sort distribute records rather than merely write values back? Why can `int` radix sort use 256 buckets even when data spans the entire 32-bit domain? When should you avoid distribution algorithms altogether?

**Conclusion:** When analyzing distribution sorting, never ask only “can it run in `O(n)`?”. Ask **under what assumptions is it `O(n)`, and how much memory does it pay in `R`, `k`, `B`, and `n`?** For small domains, direct counting is simple and effective. For huge domains with sparse keys, use sparse storage or coordinate compression. For fixed-bit-width keys, radix avoids `R` dependence while needing an `n`-sized buffer. Picking the right structure is a design problem balancing **time, memory, and output specification**.
