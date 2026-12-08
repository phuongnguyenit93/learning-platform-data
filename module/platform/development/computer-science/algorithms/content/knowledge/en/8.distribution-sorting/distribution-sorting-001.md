# Exploiting Key Structure to Go Beyond the Comparison-Only Model

> **Topic:** Computer Science Algorithms → Distribution Sorting.  
> **Goal:** Understand why comparison-based sorting has an `Ω(n log n)` lower bound, identify additional information about **key domain, digits, lexicographic order, and key distribution**, then choose and prove counting sort, radix sort, or bucket sort correct. Know how to analyze **time, memory, stability, and input constraints** and implement in Java 17+.

## 1. What Does “Going Beyond the Comparison-Only Model” Mean?

In the **comparison sorting model**, an algorithm determines the order of elements solely by asking questions such as `a < b`, `a == b`, or `a > b`. Merge sort, heapsort, and standard quicksort belong to this group.

With `n` **distinct** keys, there are `n!` possible input permutations corresponding to `n!` orderings to distinguish. A **binary comparison decision tree** must have at least `n!` leaves to identify every possibility. If its height is `h`, the tree has at most `2^h` leaves, so:

`2^h >= n!`, therefore `h >= log2(n!) = Ω(n log n)`.

Therefore, in the worst case, **every comparison-only sorting algorithm** requires `Ω(n log n)` comparisons for distinct keys. This is a lower bound of the stated **operation model**, **not** a rule that every sorting method on a computer must take `Ω(n log n)` time.

If keys are **integers in a finite domain**, sequences of **digits of bounded length**, or scores lying in known intervals, an algorithm can read the key structure directly:

- Use the key value as an index in a **counting array**.
- Split keys into **digits/bytes** and distribute across multiple passes.
- Map keys into **buckets** and only sort inside each bucket.

Those algorithms additionally rely on array access, counting, byte extraction, arithmetic operations, and memory allocation, rather than only comparing two arbitrary elements. Thus they **do not contradict** the lower-bound proof above.

**Key takeaway:** the time advantage does not come for free. It requires an assumption about the key domain, number of digits, machine-word operation cost, or data distribution; the full cost of those assumptions must be accounted for.

## 2. Inspecting the Keys Before Choosing an Algorithm

Consider four different data shapes:

| Data | Exploitable Key Structure | Approach |
|---|---|---|
| Integer test scores from `0` to `100` | Key domain has `101` values | Counting sort or count-and-emit |
| 32-bit signed integer IDs | Exactly `4` bytes per key | 4-pass radix sort with base `256` |
| Strings of uppercase ASCII letters only, equal length `d` | `d` characters, 26 possibilities per character | LSD radix by character position |
| Real numbers in `[0,1)` nearly uniformly distributed | Known range and distribution characteristics | Bucket sort, with an in-bucket sorting algorithm |

Conversely, if keys are arbitrary objects with only a `Comparator`, have no way to be assigned to a **reasonable number of buckets**, or computing digits is expensive, you should not force distribution sorting.

Three questions must be answered before using this family of algorithms:

1. **Is there a finite and accessible key representation?** You must identify the domain `min..max`, digit length `d`, or bucket mapping function.
2. **What needs to be preserved?** The result must be in the right order, contain all elements, and preserve exact multiplicities. For records with duplicate keys, is **stability** required?
3. **What is the price paid?** A counting array of length `K`, an output buffer of length `n`, `d` passes, `b` buckets, and distribution skew are all real costs.

Distribution sorts typically leverage a **small key domain or bounded key length**. When those quantities grow with the input, simply writing “`O(n)`” may no longer be accurate.

## 3. Counting Sort: Distributing by Integer Value

### 3.1. Problem and Idea

Given `n` elements with **integer keys** in the inclusive range `[minKey, maxKey]`. Let:

`K = maxKey - minKey + 1`.

Create an array `count[0..K-1]`, where an element with key `x` corresponds to index `x - minKey`.

Example keys:

```text
Input: [2, -1, 2, 0, -1]
Domain: [-1, 2]  →  K = 4

Key:        -1   0   1   2
Count:       2   1   0   2
Output:     -1  -1   0   2   2
```

If we only need to sort **numeric values** and do not need to preserve original records, we can count frequencies and emit each value the corresponding number of times. However, if each element is a record `(key,id)`, achieving **stability** requires distributing the actual records to their proper positions.

### 3.2. Stable Counting Sort Using Prefix Sums

Let `count[t]` be the number of occurrences of the key at index `t`.

1. **Count:** increment `count[key-minKey]` for each record.
2. **Accumulate:** turn `count[t]` into the total number of elements with key **less than or equal to** key `t`. This is the **exclusive end** position of that group in the output array.
3. **Scan input from right to left:** for a record with key index `t`, decrement `count[t]`, then place the record at `out[count[t]]`.
4. Copy/return the result array.

For example, two records with the same key `2` are `(2,A)` then `(2,C)`. When scanning backwards, `(2,C)` is placed into the **last slot** reserved for key `2`; `(2,A)` is placed into the slot immediately before it. Hence the result still has **A before C**.

**Stability invariant:** the slots reserved for each key form a contiguous segment; when scanning backwards, a record appearing later in the original data is placed in the last unoccupied position of that key's segment. All records with the same key keep their original relative order.

### 3.3. Java 17: Stable Counting Sort with Negative Keys

Save as **StableCountingSortDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class StableCountingSortDemo {
    record Entry(int key, String id) {
        @Override
        public String toString() {
            return key + ":" + id;
        }
    }

    static Entry[] sort(Entry[] input, int minKey, int maxKey) {
        Objects.requireNonNull(input, "input");
        if (minKey > maxKey) {
            throw new IllegalArgumentException("Invalid key domain");
        }

        // Compute in long to avoid overflow when subtracting two ints.
        long span = (long) maxKey - minKey + 1L;
        if (span > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Key range too large");
        }
        int[] count = new int[(int) span];

        for (Entry entry : input) {
            Objects.requireNonNull(entry, "entry");
            if (entry.key() < minKey || entry.key() > maxKey) {
                throw new IllegalArgumentException("Key outside domain");
            }
            int slot = (int) ((long) entry.key() - minKey);
            count[slot]++;
        }

        // count[t] is the number of elements with key <= key at t.
        for (int t = 1; t < count.length; t++) {
            count[t] += count[t - 1];
        }

        Entry[] output = new Entry[input.length];
        for (int i = input.length - 1; i >= 0; i--) {
            Entry entry = input[i];
            int slot = (int) ((long) entry.key() - minKey);
            output[--count[slot]] = entry;
        }
        return output;
    }

    public static void main(String[] args) {
        Entry[] items = {
            new Entry(2, "A"),
            new Entry(-1, "B"),
            new Entry(2, "C"),
            new Entry(0, "D"),
            new Entry(-1, "E")
        };

        System.out.println("Input:  " + Arrays.toString(items));
        System.out.println("Sorted: " + Arrays.toString(sort(items, -1, 2)));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 StableCountingSortDemo.java
java StableCountingSortDemo
```

Stdout:

```text
Input:  [2:A, -1:B, 2:C, 0:D, -1:E]
Sorted: [-1:B, -1:E, 0:D, 2:A, 2:C]
```

For key `-1`, B comes before E; for key `2`, A comes before C. The input array is not modified. This example applies to records because **only the key** is used to compute positions, while the entire object is moved intact.

**Range note:** the example requires a valid domain `[minKey,maxKey]` even when `input` is empty. If `K` is very large even though `n` is small, allocating `int[K]` may be infeasible in real memory. Having `span <= Integer.MAX_VALUE` is only a condition on Java array indexing; it **does not guarantee** enough RAM to allocate.

### 3.4. Proof of Correctness

Let `F(t)` be the number of elements with key index equal to `t`, `P(t)` be the sum `F(0)+...+F(t)`, and `P(-1)=0`.

- After the counting step, `count[t]=F(t)` because each element contributes exactly once to the slot corresponding to its key.
- After the accumulation step, `count[t]=P(t)`. The region reserved for key `t` is `[P(t-1),P(t))` and has exactly `F(t)` slots.
- When scanning backwards, each time key `t` is encountered, `--count[t]` assigns an **unused** slot within that region; no two records receive the same slot.
- There are exactly `F(t)` records with key `t`, so every slot of `[P(t-1),P(t))` is filled, with no records dropped or duplicated.
- Regions for smaller keys lie completely before regions for larger keys, because `P(t)` is non-decreasing. Therefore the output is sorted.
- Scanning from right to left combined with filling from the end of the region toward the start preserves the relative order within each key group; the algorithm is stable.

**Cost:** counting `O(n)`, prefix sum `O(K)`, distribution `O(n)` → **`O(n+K)` time**, **`O(n+K)` auxiliary space** for the output and count arrays. If we only need to emit integer values (not records), an extra output buffer may not be needed when overwriting the input is allowed, though the `O(K)` count array is still required.

**Warning for negative keys:** indices must be shifted by `key - minKey` and subtracting/computing `K` must avoid `int` overflow. If `minKey = Integer.MIN_VALUE`, `maxKey = Integer.MAX_VALUE`, the domain has `2^32` values, so a counting array cannot be allocated this way. When the domain is extremely wide while only a few keys appear, consider a sparse structure or another algorithm.

## 4. Radix Sort: Distributing Digit by Digit

### 4.1. Multi-Digit Keys

Instead of creating a counting array large enough for the entire key domain, **radix sort** splits each key into digits in base `b` (for example `10`, `16`, `256`). Each digit takes values `0..b-1`, so each pass only needs to count **`b` buckets**.

Two main approaches:

- **LSD (*least significant digit*)**: processes the **least significant** digit first, moving toward more significant digits; **every pass must be stable** to preserve the ordering established by previously processed digits.
- **MSD (*most significant digit*)**: distributes by the most significant digit first, then processes **recursively inside each group** on the next digit; must handle end-of-string sentinels and base cases properly.

Radix sort is not a direct comparison of full keys. It relies on reading digits independently of key magnitude, typically combined with **stable counting sort** for each pass.

### 4.2. LSD Example with Two Decimal Digits

Given `[31,12,21,13]`, two-digit keys:

```text
Initial:                     [31, 12, 21, 13]
Ones digit pass:             [31, 21, 12, 13]
                              ^1  ^1  ^2  ^3
Tens digit pass:             [12, 13, 21, 31]
                              ^1  ^1  ^2  ^3
```

In the ones pass, `31` stays before `21` because both have ones digit `1` and the distribution pass is stable. In the tens pass, `12` stays before `13` because both have tens digit `1`; stability preserves the ones-digit order from the previous pass. This is why **every LSD pass must be stable**.

### 4.3. Invariant of LSD Radix Sort

Suppose every key has `d` digits under the same leading-zero convention where needed. After processing the `r` least significant digits using stable distribution passes, the sequence is correctly sorted by the **`r` least significant digits** of the keys.

- **Base case:** after the least significant digit pass, the sequence is ordered by that digit.
- **Inductive step:** the next digit pass sorts by the new digit; within groups sharing the same new digit, stability preserves the order by the lower digits from earlier passes. Thus the sequence is correct on the `r+1` least significant digits.
- **Conclusion:** after `d` passes, all digits have participated, so the sequence is ordered by the entire key.

If keys share the same prefix or suffix accordingly, stable ordering avoids reordering records with completely equal keys.

**General cost:** with `n` elements, `d` passes, and `b` buckets, one stable counting sort pass takes `O(n+b)`. Total is **`O(d(n+b))` time**, auxiliary space is typically **`O(n+b)`** (reusing arrays). Only when `d` and `b` are bounded by constants in the appropriate cost model can it be called **linear in n**.

### 4.4. Negative Integers and the Sign Bit in Java

Java `int` is a **32-bit signed** integer; simply reading its four bytes from low to high as unsigned numbers would place negative numbers after positive numbers unless sign-bit interpretation is fixed.

Keys can be transformed using:

`mapped = value ^ Integer.MIN_VALUE`.

This XOR operation **flips the sign bit**:

- Negative numbers map to the lower half of the **unsigned** space.
- Non-negative numbers map to the upper half.
- Within each half, signed integer order is preserved when compared as unsigned bits.

Therefore, sorting the four bytes of `mapped` in **unsigned** order yields the exact ascending order of the original `int` values. We only use `mapped` to extract digits, while the result array keeps the original `int` values. Do not use `Math.abs(value)` to handle signs: `Math.abs(Integer.MIN_VALUE)` remains negative because its corresponding positive value cannot be represented in `int`.

### 4.5. Java 17: LSD Radix Sort for the Full `int` Domain

Save as **RadixSignedIntDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class RadixSignedIntDemo {
    static void sort(int[] a) {
        Objects.requireNonNull(a, "a");

        int[] buffer = new int[a.length];
        final int RADIX = 256;

        // int has 32 bits: 4 passes, each processing 8 bits.
        for (int shift = 0; shift < 32; shift += 8) {
            int[] count = new int[RADIX];

            for (int value : a) {
                int mapped = value ^ Integer.MIN_VALUE;
                int digit = (mapped >>> shift) & 0xFF;
                count[digit]++;
            }

            // next[d] is the starting write slot for digit group d.
            int[] next = new int[RADIX];
            for (int d = 1; d < RADIX; d++) {
                next[d] = next[d - 1] + count[d - 1];
            }

            // Left-to-right scan + next[d]++ => stable distribution.
            for (int value : a) {
                int mapped = value ^ Integer.MIN_VALUE;
                int digit = (mapped >>> shift) & 0xFF;
                buffer[next[digit]++] = value;
            }

            System.arraycopy(buffer, 0, a, 0, a.length);
        }
    }

    public static void main(String[] args) {
        int[] a = {
            12, -1, Integer.MIN_VALUE, 3,
            0, Integer.MAX_VALUE, -9, 0
        };
        sort(a);
        System.out.println("Sorted: " + Arrays.toString(a));

        int[] empty = {};
        sort(empty);
        System.out.println("Empty: " + Arrays.toString(empty));
    }
}
```

Run:

```bash
javac -encoding UTF-8 RadixSignedIntDemo.java
java RadixSignedIntDemo
```

Stdout:

```text
Sorted: [-2147483648, -9, -1, 0, 0, 3, 12, 2147483647]
Empty: []
```

The code uses `>>>` for **unsigned right shift**. `& 0xFF` keeps exactly one byte from `0` to `255`. Each pass has `256` buckets; the start position of a group is computed as the total number of elements in **smaller** groups, and a left-to-right scan maintains stability.

**Complexity:** exactly four passes give `O(4(n+256))`, often written `O(n)` when treating the 32-bit `int` key width and base `256` as constants; plus `buffer[n]` and two 256-element arrays per pass, i.e., **`O(n+256)`** auxiliary space. This does not mean arbitrary-length numbers can also be sorted in four passes.

**`Integer.MIN_VALUE` and `Integer.MAX_VALUE` cases:** covered by the example; there is no subtraction to compute digits, avoiding overflow. For 64-bit `long`, **eight byte passes** can be used, flipping the sign bit with `Long.MIN_VALUE` and using `>>>` on `long`.

**Stability note:** with `int[]` data, equal keys carry no labels so stability is hard to observe. The same stable distribution can be applied to records by storing **records** in the buffer and extracting the key to read bytes; if every pass is stable, records with the same key preserve their original order.

## 5. Radix Sort on Strings: Exploiting Character Positions

When data consists of strings, a “digit” can be the **character at a position**. However, the conditions are not as simple as with integers.

**An especially easy case:** all strings have the same length `d`, consist only of uppercase ASCII letters `'A'..'Z'`, and the desired order is **lexicographic order on those ASCII characters**. Each position has only 26 values, so LSD radix can be run from the last character to the first.

If strings have **different lengths**, we must explicitly handle an **end-of-string sentinel** so that `"AB"` comes before `"ABA"` in lexicographic order; we cannot arbitrarily pad with spaces or `'Z'` without considering the effect on ordering. For Vietnamese text, Unicode, case sensitivity, normalization, and locale-specific collation, character order may differ from Unicode code point order; a specific comparator/normalization must be defined before designing radix sort.

### 5.1. Java 17: Fixed-Width ASCII Strings

Save as **FixedWidthStringRadixDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class FixedWidthStringRadixDemo {
    static void sort(String[] words, int width) {
        Objects.requireNonNull(words, "words");
        if (width < 0) {
            throw new IllegalArgumentException("Negative width");
        }
        for (String s : words) {
            if (s == null || s.length() != width) {
                throw new IllegalArgumentException("Different word lengths");
            }
            for (int p = 0; p < width; p++) {
                if (s.charAt(p) < 'A' || s.charAt(p) > 'Z') {
                    throw new IllegalArgumentException("Only ASCII A..Z");
                }
            }
        }

        String[] buffer = new String[words.length];
        // From the last character back to the first character.
        for (int p = width - 1; p >= 0; p--) {
            int[] count = new int[26];

            for (String s : words) {
                count[s.charAt(p) - 'A']++;
            }
            // count[d] is the exclusive end position of group d.
            for (int d = 1; d < 26; d++) {
                count[d] += count[d - 1];
            }

            // Reverse scan for stable distribution.
            for (int i = words.length - 1; i >= 0; i--) {
                String s = words[i];
                int d = s.charAt(p) - 'A';
                buffer[--count[d]] = s;
            }
            System.arraycopy(buffer, 0, words, 0, words.length);
        }
    }

    public static void main(String[] args) {
        String[] words = {"CAB", "ABC", "BAA", "ABA", "AAA", "CAB"};
        sort(words, 3);
        System.out.println(Arrays.toString(words));
    }
}
```

Run:

```bash
javac -encoding UTF-8 FixedWidthStringRadixDemo.java
java FixedWidthStringRadixDemo
```

Stdout:

```text
[AAA, ABA, ABC, BAA, CAB, CAB]
```

**Cost:** if `n` strings each have length `d` and alphabet size `R=26`, input validation takes `O(nd)`, each distribution pass takes `O(n+R)`, totaling **`O(d(n+R))` time**. Auxiliary memory is `O(n+R)` references/counters, excluding storage for string contents. If `d` grows with input size, you **must not** collapse it into a constant and claim `O(n)` unconditionally.

**Stability:** duplicate `"CAB"` entries keep their relative order because each distribution pass uses prefix sums and reverse scanning. If strings are records sharing a `key`, we can distribute records instead of `String`, just as in counting sort.

## 6. Bucket Sort: Exploiting Range and Distribution

**Bucket sort** partitions the key domain into `b` intervals (*buckets*), places each element into an interval, sorts the elements **inside each bucket**, and concatenates the buckets in order.

For finite real numbers in **`[0,1)`**, a common mapping is:

`bucketIndex(x) = floor(b * x)` with `b` buckets and `0 <= x < 1`.

Bucket 0 holds keys near 0; the last bucket holds keys near 1. If all buckets correspond to disjoint intervals ordered from low to high, **every element in bucket i is smaller than every element in bucket j whenever i < j**. Hence we only need to sort inside each bucket and concatenate.

Example with `b=5`:

```text
Input: [0.78, 0.17, 0.39, 0.26, 0.72, 0.94, 0.21, 0.17]

Bucket 0 [0.0, 0.2):  [0.17, 0.17]
Bucket 1 [0.2, 0.4):  [0.39, 0.26, 0.21]
Bucket 2 [0.4, 0.6):  []
Bucket 3 [0.6, 0.8):  [0.78, 0.72]
Bucket 4 [0.8, 1.0):  [0.94]

Sort each bucket, concatenate: [0.17, 0.17, 0.21, 0.26,
                                0.39, 0.72, 0.78, 0.94]
```

Important observation: a bucket can hold multiple elements, so we **cannot** just count elements and output them if keys inside a bucket differ. Each bucket needs an internal sorting method, such as insertion sort, or a deeper distribution step.

### 6.1. Java 17: Bucket Sort on `double` in `[0,1)`

The example chooses `b=n` buckets to illustrate the uniform-distribution assumption and uses insertion sort within each bucket.

Save as **BucketSort01Demo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BucketSort01Demo {
    static double[] sort(double[] values) {
        Objects.requireNonNull(values, "values");
        int n = values.length;
        List<List<Double>> buckets = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            buckets.add(new ArrayList<>());
        }

        for (double v : values) {
            if (!Double.isFinite(v)
                    || Double.compare(v, 0.0) < 0
                    || v >= 1.0) {
                throw new IllegalArgumentException("Expected 0 <= x < 1");
            }
            // Clamp rounding error at the upper boundary.
            int index = Math.min(n - 1, (int) (v * n));
            buckets.get(index).add(v);
        }

        double[] result = new double[n];
        int write = 0;
        for (List<Double> bucket : buckets) {
            // Stable insertion sort inside each bucket.
            for (int i = 1; i < bucket.size(); i++) {
                double key = bucket.get(i);
                int j = i - 1;
                while (j >= 0 && bucket.get(j) > key) {
                    bucket.set(j + 1, bucket.get(j));
                    j--;
                }
                bucket.set(j + 1, key);
            }
            for (double v : bucket) {
                result[write++] = v;
            }
        }
        return result;
    }

    public static void main(String[] args) {
        double[] a = {
            0.78, 0.17, 0.39, 0.26,
            0.72, 0.94, 0.21, 0.17
        };
        System.out.println(Arrays.toString(sort(a)));
        System.out.println(Arrays.toString(sort(new double[0])));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BucketSort01Demo.java
java BucketSort01Demo
```

Stdout:

```text
[0.17, 0.17, 0.21, 0.26, 0.39, 0.72, 0.78, 0.94]
[]
```

The method rejects `NaN`, infinities, negative values (including `-0.0` under `Double.compare`), and values `1.0` or greater. For an empty input, there are no buckets and the result is an empty array. This domain condition is the **contract of the example**, not a mandatory restriction of every bucket sort algorithm.

**Complexity:**

- Creating `b` buckets `O(b)`, distributing `O(n)`, concatenating `O(n)`.
- If bucket `i` contains `n_i` elements and is sorted with insertion sort, total cost is `O(b+n+Σ n_i²)`.
- **Worst case:** all elements fall into the same bucket, which can be **`O(n²+b)`**.
- **Expected:** if keys are **independent, uniformly distributed** samples on `[0,1)` and `b=Θ(n)` is used, bucket sizes are well-balanced in expectation; the sum `Σ n_i²` has expectation `O(n)`, so expected time is **`O(n)`**.
- **Memory:** `O(n+b)` to store buckets, references/values, and result, not counting Java's `ArrayList`/boxed `Double` object overhead.

**Do not claim bucket sort is always `O(n)`**: skewed distributions, many duplicate elements, or a poor bucket mapping can make one bucket huge. If an `O(t log t)` algorithm is used internally instead of insertion sort, the overall worst-case time bound changes.

### 6.2. Correctness and Stability of Bucket Sort

1. Every valid element is placed into **exactly one** bucket by the mapping function; thus no element is lost or duplicated.
2. Bucket intervals must be ordered: if `i<j`, every key in bucket `i` is no greater than every key in bucket `j`.
3. After each bucket is sorted properly, concatenating buckets from smallest to largest yields a globally ordered sequence preserving the multiset.
4. If stability is needed, the in-bucket sorting algorithm must be stable, and elements with equal keys must land in the same bucket; then the relative order of equal-key records is preserved. The code uses `>` during insertion so equal keys are not swapped past each other.

Correctness analysis **does not require** the uniform distribution assumption; that assumption is only used to **estimate expected time**. Distinguishing these two purposes is an essential skill when evaluating algorithms.

## 7. Exploiting Key Structure Is Not Always Faster

### 7.1. Counting Sort with an Overly Wide Domain

`n=1_000` records, but keys span from `-1_000_000_000` to `1_000_000_000` ⇒ `K≈2×10^9`; allocating an enormous counting array makes no sense. `O(n+K)` is far larger than `O(n log n)` on `n` elements.

If only a few distinct key values appear, a **counting map** can save memory, but we still must **sort the distinct keys** to emit them in order; this step adds cost. You cannot claim a `HashMap` automatically yields sorted output because a hash table does not maintain keys in ascending order.

### 7.2. “Coordinate Compression” Does Not Erase the Comparison Lower Bound

Suppose the initial keys are very large integers. We want to replace each value with its **rank** `0..u-1` in ascending order and then run counting sort.

If ranks are produced by **sorting distinct values using a comparator**, coordinate compression already pays the sorting cost, typically `O(n log n)` when no other key structure is exploited. You cannot count only the counting step and claim the entire solution runs in `O(n)`.

Coordinate compression remains very useful when ranks are already available, reused across many operations, or computed via a more suitable method.

### 7.3. Radix Sort and Digit Count

For 32-bit integers, four byte passes are constant. But for keys of length `d` characters, complexity is `O(d(n+b))`, and simply **reading/writing all characters** already takes time proportional to total length.

If strings are very long, Unicode data must be normalized, or digit access is not constant-time, actual cost differs significantly. In Java, `String.length()` counts **UTF-16 code units**, not always the user-perceived Unicode characters; you should not directly apply ASCII radix sort to Vietnamese words when locale-aware ordering is required.

### 7.4. Bucket Sort and Real-World Distributions

With data clustered near a single value, equal-width buckets may send almost every element into one bucket. Possible responses:

- Adjust the bucket mapping function to match the known distribution.
- Use a better sorting algorithm inside large buckets.
- Choose another algorithm if there is no sufficiently strong assumption on the distribution.

If a **worst-case** time guarantee is required, do not rely solely on a linear expected-time result as a guarantee.

### 7.5. Do Not Ignore Memory Access and Allocation

In practice, counting/radix/bucket sorts typically allocate buffers and perform multiple passes. For small arrays, an in-place comparison sort can be faster due to constant factors, cache behavior, and GC. “Fewer comparisons” does not always mean “less execution time”. Alongside Big-O, benchmark **on the actual data shape and memory budget**.

## 8. Algorithm Selection and Complexity Table

Notation: `n` is the number of elements, `K` is the number of integer values in the domain, `d` is the number of digits, `b` is the number of buckets/radix values, and `n_i` is the number of elements in bucket `i`.

| Algorithm | Exploitable Condition / Key | Time | Auxiliary Space | Stable? |
|---|---|---|---|---|
| **Stable counting sort** | Integer keys in a sufficiently small domain `K` | `O(n+K)` | `O(n+K)` | Yes, when distributed properly |
| **LSD radix + counting** | Keys with `d` digits in base `b` | `O(d(n+b))` | `O(n+b)` | Yes if every pass is stable |
| **MSD radix** | Can inspect most significant digit first and subdivide groups | Depends on distribution/key length | Depends on implementation | Must analyze each branch explicitly |
| **Bucket + insertion** | Keys can be mapped into ordered intervals | `O(b+n+Σ n_i²)`; expected `O(n)` under suitable assumptions | `O(n+b)` | Yes if sub-bucket sort is stable |
| **Merge sort** | Needs only a comparator | `O(n log n)` | Usually `O(n)` for arrays | Yes if merge is stable |
| **Heapsort** | Needs only a comparator | `O(n log n)` | `O(1)` in-place | Usually no |
| **Standard quicksort** | Needs only a comparator | Expected/avg `O(n log n)`, worst `O(n²)` | Depends on recursion | Usually no |

The table assumes key/digit access operations have appropriate cost under the stated model. Edge cases (`n=0`, invalid `K=0` when keys exist, `b=0`, zero-digit keys) must be defined explicitly in the implementation.

**On stability:** counting/radix sort is not automatically stable just because it “does not use comparisons”. You need a distribution mechanism that preserves order within each group. Bucket sort likewise depends on the in-bucket algorithm and how equal elements are handled.

## 9. Common Design and Java Pitfalls

### 9.1. Using Negative Values as Array Indices

Wrong:

```java
count[key]++; // key = -3 => ArrayIndexOutOfBoundsException.
```

Right for a declared domain `[minKey,maxKey]`: use index `key-minKey`, validate the domain, and compute the difference in `long` if endpoints may lie near `int` limits.

### 9.2. Counting and Distributing While Losing Stability

When `count[t]` holds the **exclusive end position**, you must **scan the input from right to left** and assign `out[--count[t]] = item`, or use an array of **start** positions and scan forward. Scanning forward while decrementing from the end position reverses records with equal keys.

### 9.3. Memory Abuse from an Overly Large `K`

Compute `K` in `long` before allocating. A `K` orders of magnitude larger than the actual element count can make counting sort slow or run out of memory. Do not assume that a `K` fitting in `int` will fit in RAM.

### 9.4. Assuming Radix Sort Does Not Need Stability

In LSD radix sort, on a higher-digit pass, elements sharing the same higher digit must keep the ordering formed by lower digits. If a distribution pass breaks ties in reverse or arbitrarily, the final result can be wrong.

### 9.5. Handling Negative `int` Values with `Math.abs`

`Math.abs(Integer.MIN_VALUE)` does not return the expected positive number because `2147483648` cannot be represented as an `int`. The Java version uses `x ^ Integer.MIN_VALUE` to map signed order into unsigned bit order, applied uniformly across all four bytes.

### 9.6. Confusing `>>` and `>>>`

Signed right shift `>>` fills with the sign bit, whereas `>>>` fills with 0. When extracting a byte from a possibly negative number, use `>>>` together with `& 0xFF` to obtain a digit in `0..255`.

### 9.7. Ignoring Interval Endpoints

The bucket sort example requires **`0 <= x < 1`**, rejecting `x=1`. Using `floor(b*x)` with `x=1` produces index `b`, outside `0..b-1`. You must also handle `NaN`, infinities, and floating-point rounding error. For values near the upper endpoint, code may clamp the index after validating the domain.

### 9.8. Assuming Buckets Are Already Internally Sorted

Buckets only guarantee **ordering across intervals** when the mapping is valid. Elements within the same bucket can still be unordered; internal sorting is required before concatenation.

### 9.9. Inconsistent String Semantics

ASCII character order does not replace natural-language collation; fixed-length `'A'..'Z'` is a specific precondition of the example. For Unicode, variable-length strings, or accented characters, normalization, comparison rules, and end-of-string sentinels must be defined when using radix sort.

### 9.10. Miscounting Cost When Claiming to Beat `n log n`

Saying only “each element is visited once” is incomplete: counting sort traverses the `K`-sized count array, radix performs `d` passes, and bucket sort also pays for internal sorting. You must account for **`n`, `K`, `d`, `b`, and the distribution**.

### 9.11. Equating Stability with Multiset Preservation

An algorithm can return all elements in sorted key order yet **scramble the IDs of equal-key records**. Testing stability requires keeping labels/IDs, not merely comparing arrays of numeric keys.

### 9.12. Ignoring Key Transformation Costs

If complex strings must be converted to numbers, JSON parsed, Unicode normalized, or hashes computed, transformation cost can dominate. Hashing **does not preserve order** by default, so you cannot replace comparison keys with hashes and counting-sort to recover the original order.

## 10. Contract-Based Testing

### Counting Sort

| Input | Domain | Expected Output | What to Check |
|---|---|---|---|
| `[]` | `[0,2]` | `[]` | Empty array |
| `[0]` | `[0,0]` | `[0]` | Single unique key |
| `[-2,0,-2,3]` | `[-2,3]` | `[-2,-2,0,3]` | Offset index, negative values |
| `[4,4,4]` | `[4,4]` | `[4,4,4]` | Duplicate keys |
| `[(1,A),(0,B),(1,C)]` | `[0,1]` | `[(0,B),(1,A),(1,C)]` | Stability |

An input array containing a key **outside the domain** is a precondition violation; the illustrative implementation throws an exception rather than silently dropping elements.

### Radix Sort for `int`

Use test suites covering: empty, all zeros, mixed negative/positive, duplicates, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, and values differing only in the high byte. For each case, compare the output against `Arrays.sort` on a **copy** to catch sign-bit and per-pass distribution bugs.

### Bucket Sort

Test values near `0`, near `1` while still less than `1`, equal elements, all elements falling into one bucket, empty arrays, and out-of-domain inputs (`NaN`, `1.0`, negatives). The **all-elements-in-one-bucket** case is especially useful to confirm runtime can hit the worst case.

**Invariants to verify:**

1. **Order:** for all adjacent positions, the preceding key is no greater than the following key.
2. **Multiset preservation:** every element/record appears with its exact original multiplicity.
3. **Stability if required:** labels of equal-key records retain their input order of appearance.
4. **Domain safety:** no negative indices, no out-of-bounds access on count arrays or buckets.
5. **Cost:** measure domain size and number of passes/distributions, not just element count.

Testing helps catch implementation bugs; **proofs** must rely on distribution invariants, key structure, and explicit input assumptions.

## 11. Worked Exercises

### Exercise 1 — When Is Counting Sort Advantageous?

Data consists of `n=200_000` integer scores from `0` to `100`. Is an `O(n log n)` comparison algorithm necessary?

**Answer hint:** not required. The domain has only `K=101` keys, so counting sort runs in `O(n+101)` and uses a tiny counting array. If distinct records share scores and stability is needed, use the stable distribution version with an `O(n)` buffer as in Section 3.

### Exercise 2 — Counting Sort with Negative Keys

Given `[-3, 1, -3, 0]` and domain `[-3,1]`. Write the index of each value into `count`.

**Answer:** use `index=value-(-3)=value+3`: `-3→0`, `0→3`, `1→4`. The final count array has `K=5` slots with frequencies `[2,0,0,1,1]`.

### Exercise 3 — Why Does LSD Need Stability?

Given two-digit numbers `[31,12,21,13]`. What is the result after a stable ones-digit pass? What is the risk if the tens-digit pass is unstable?

**Answer:** `[31,21,12,13]`. If the tens-digit pass reorders elements sharing the same tens digit, `12` and `13` could be swapped, or `31` and `21` could be swapped. The final result becomes wrongly ordered overall even though each pass appears to group digits.

### Exercise 4 — Does 32-Bit Radix Sort Handle Negative Numbers Automatically?

Someone claims that sorting the four bytes of the raw `int` representation in turn, treating each byte as unsigned, suffices to obtain ascending order for all `int` values.

**Answer:** incorrect for negative numbers. The highest bit of a negative number is 1, so negative high-byte groups would be placed after positive groups under unsigned interpretation. Flipping the sign bit with `x ^ Integer.MIN_VALUE` produces bytes that sort in the desired order.

### Exercise 5 — Is Bucket Sort Always Linear?

There are `n` real numbers all equal to `0.51`, using `n` buckets and internal insertion sort. Can we claim `O(n)` worst case?

**Answer:** no. All fall into one bucket; insertion sort has an `O(n²)` worst-case bound on general data (even though when **all keys are truly equal**, stable insertion sort with `>` runs fast on that input). To construct an input that actually hits the quadratic worst case, use **`n` distinct keys falling into the same bucket in descending order**; internal insertion sort then performs `Θ(n²)` steps.

### Exercise 6 — Cost of Coordinate Compression

Given `n` large integers, we first sort distinct values to assign ranks, then run counting sort on the ranks. May we claim `O(n)` total time?

**Answer:** no if the ranking step relies on `O(n log n)` comparison sorting. The subsequent counting sort may be linear, but the **entire pipeline** is not linear.

### Exercise 7 — Choosing a Method for Strings

There are one million three-character codes, each character only in `'A'..'Z'`, requiring ASCII lexicographic order. What information can be exploited?

**Answer hint:** fixed length `d=3`, digit alphabet `R=26`; a 3-pass stable LSD radix sort can be used, taking `O(3(n+26))` time and `O(n+26)` auxiliary space. If codes vary in length or Vietnamese collation is required, the design must change accordingly.

## 12. Pre-Implementation Selection Checklist

1. **What are the keys?** Integers, fixed-width digits, strings, bounded reals, or arbitrary objects?
2. **What non-comparison information is available?** Are domain `K`, radix `b`, length `d`, or bucket mapping well-defined and cheap?
3. **How wide is the domain relative to element count?** Counting sort shines when `K` is reasonable; not when the domain is huge.
4. **Is key length bounded?** Radix sort on 32-bit `int` has four byte passes; strings of length `d` must be accounted for in terms of `d`.
5. **Does the input have a suitable distribution?** Bucket sort is fast in expectation when data is not skewed, not guaranteed for every case.
6. **Are there negative values, sign bits, endpoints, or Unicode?** Handle offsets, sign bits, `[0,1)` bounds, and end-of-string sentinels properly.
7. **Is stability required?** Choose target-region calculation and scan direction accordingly; test with labeled/ID records.
8. **Is memory sufficient?** Account for counts, buckets, buffers, boxing, passes, and practical overhead.
9. **Do complexity figures include all parameters?** State `O(n+K)`, `O(d(n+b))`, or `O(b+n+Σ n_i²)` before simplifying under specific conditions.
10. **Can you prove correctness?** Every element distributed exactly once; inter-group order is valid; intra-group order is valid; stability and preconditions hold.

**Conclusion:** the `Ω(n log n)` lower bound constrains **algorithms that obtain order information solely from comparing arbitrary keys**. When **known key structure** can be exploited, counting/radix/bucket sort can dramatically improve runtime on suitable data domains. In return, you must prove correctness of key mapping, distribution, stability, and element preservation, while accurately accounting for **`K`, `d`, `b`, distribution, and memory**. There is no “linear sort for all arbitrary keys” just by renaming the algorithm.
