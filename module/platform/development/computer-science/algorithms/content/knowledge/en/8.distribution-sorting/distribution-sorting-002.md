# Counting Sort and Finite Integer Key Domains

## 1. When Should Counting Sort Be Used?

**Counting sort** is a distribution sorting algorithm for data whose keys are integers belonging to a **finite domain** for which counters can be allocated. Unlike sorting based on repeatedly comparing pairs of elements, Counting sort counts the frequency of each key, determines the output region reserved for that key, and places elements into their proper positions.

For example, when sorting integer scores in `[0, 100]` or status codes from `0` to `9`, when the number of elements `n` is large while the number of possible keys `k` is small, this approach can be very efficient: **Θ(n + k)** time under an `O(1)` array-access model. This condition is very different from promising that “every integer sorting problem is linear”.

Counting sort requires a clear understanding of the **sorting key** and the **key domain**:

- An element may be just an integer such as `-2`, `0`, `5`, or a record such as `(key=2, tag="A")`.
- Keys may be negative; they do not need to start at `0`.
- Keys must lie within a specified integer interval **[minKey, maxKey]**.
- The key domain width is **k = maxKey − minKey + 1**, computed using arithmetic wide enough to avoid overflow.
- Multiple elements may share the same key. If they are distinct records, you must decide whether to preserve their original relative order.

| Property | Counting sort on a finite key domain |
| --- | --- |
| Input | `n` elements, each with an integer key |
| Key requirement | Key range is known and `k` counters can be allocated |
| Mechanism | Count keys → prefix sums → place into output array |
| Pairwise key comparisons for sorting | None needed |
| Time | Θ(n + k) for the stable version producing an output array |
| Auxiliary space | Θ(n + k) for records, including output array and counters |
| Stability | Yes, if elements are placed according to the proper rule |
| In-place | The standard stable version is not in-place |

**Note:** `k` is the **number of possible integer values across the entire range**, including keys that do not appear in the data. If there are only 5 elements yet keys lie in `[0, 1,000,000,000]`, `k` is still `1,000,000,001`, making allocating one counter per key infeasible.

## 2. Input–Output Contract and Assumptions

Consider the problem of sorting an array of records in ascending order, where each record has an `int` key and a distinguishing tag to observe stability. We choose the following contract:

1. Input is a non-null `Entry[]` array; every `Entry` element is also non-null.
2. Parameters `minKey` and `maxKey` bound the key domain, requiring `minKey ≤ maxKey`.
3. Every `key` satisfies `minKey ≤ key ≤ maxKey`.
4. The width `k` must be representable as an `int` array index, and the system must have enough memory to allocate both counters and output.
5. An empty array is valid: return a new empty array.
6. The output is **a new array**, sorted by key in non-decreasing order, containing the exact `n` records from the input with none added or dropped.
7. For elements with equal keys, their relative order in the output must match their order in the input (**stable**).
8. Do not mutate the input array. The Java version uses an immutable `record` for illustration.
9. Null inputs trigger `NullPointerException`; an invalid, overly wide domain or an out-of-domain key triggers `IllegalArgumentException`.

Actual memory limits depend on the machine and JVM. Even if `k` fits in an `int`, allocating `int[k]` may fail due to insufficient heap. In that case, Counting sort is unsuitable for the resource budget; choose another algorithm or restrict the input domain.

Postconditions can be stated as:

- **Ordered:** for all `i` from `1` to `n−1`, `output[i−1].key ≤ output[i].key`.
- **Element preservation:** each record object in `input` appears in `output` the exact number of times it appears in `input`.
- **Stability:** for all `i < j` with `input[i].key = input[j].key`, treating those two entries as distinct occurrences, the record at `i` appears before the record at `j` in `output`.
- **Input immutability:** elements at every position in `input` remain unchanged after the call.

Checking only that the output array is non-decreasing is insufficient: an algorithm that drops records while producing a sorted sequence still violates the contract.

## 3. Finite Key Domains and Mapping Negative Keys

Counting sort must convert each key value into a valid index in the counting array. For the domain `[minKey, maxKey]`, we use:

~~~text
k = maxKey - minKey + 1
bucket(key) = key - minKey
0 <= bucket(key) < k
~~~

Example with `minKey = −2`, `maxKey = 2`:

| Key | −2 | −1 | 0 | 1 | 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bucket index | 0 | 1 | 2 | 3 | 4 |

Do not use negative keys directly as Java array indices. Nor should you assume `minKey=0` when data contains negative keys. **Shifting the origin** by `minKey` handles negative keys while avoiding wasted counters for values below the actual domain.

**Overflow trap:** `minKey = Integer.MIN_VALUE`, `maxKey = Integer.MAX_VALUE`. Mathematically:

~~~text
k = 2,147,483,647 - (-2,147,483,648) + 1
  = 4,294,967,296
~~~

The result does not fit in a signed `int`. In Java, compute in `long` **before subtracting**:

~~~java
long width = (long) maxKey - (long) minKey + 1L;
~~~

Casting to `long` after an `int` subtraction is too late because overflow has already occurred. Only after checking `width > 0` and that `width` is small enough should you cast to `int` and allocate `int[k]`. Likewise, the bucket index should be computed via `long` subtraction and cast to `int` only after verifying the key lies within the domain.

If keys are sparse and far apart—for example `[-1,000,000,000, 1,000,000,000]` with only 3 elements—array-based Counting sort is unsuitable. Consider comparison sorting, coordinate compression (with its own cost), or a `Map` structure depending on the goal.

## 4. Three Phases of Stable Counting Sort

With `n` records and `k` buckets, the standard procedure has three steps.

### Phase 1 — Frequency Counting

Create `counts[0..k)` initialized to `0`. For each element `x`:

~~~text
counts[bucket(x.key)]++
~~~

After this pass, `counts[b]` is the **number of occurrences** of the key corresponding to bucket `b`. The sum of all `counts[b]` must equal `n`.

### Phase 2 — Prefix Sums

Iterate through buckets in ascending order:

~~~text
for b = 1 .. k-1:
    counts[b] = counts[b] + counts[b-1]
~~~

After this step, `counts[b]` equals the **number of elements with key no greater than the key at bucket `b`**. It is the index *immediately after* the region reserved for key `b` in the output array (exclusive end).

Thus, if `counts[b]=r`, the next element belonging to bucket `b` is placed at 0-based index `r−1`.

### Phase 3 — Reverse-Order Placement

Traverse the input array from right to left:

~~~text
for i = n-1 downTo 0:
    b = bucket(input[i].key)
    counts[b] = counts[b] - 1
    output[counts[b]] = input[i]
~~~

When placing an element, we decrement `counts[b]` first to obtain the last unused slot reserved for key `b`. Going from **right to left** preserves the relative order among records sharing the same key, because an element appearing later is placed further to the right.

Once placement finishes, `counts` no longer represents the original prefix sums. They have become pointers to the **next free slot on the left** of each key region; do not continue interpreting `counts` as a frequency table.

## 5. Step-by-Step Example: Counting, Prefix Sums, and Distribution

Consider five records:

~~~text
Input (in order of appearance):
[(2,A), (-1,B), (2,C), (0,D), (-1,E)]
minKey = -1
maxKey = 2
k = 4
~~~

The two records with key `2` are `A` and `C`; the two records with key `−1` are `B` and `E`. A **stable** output must keep `B` before `E` and `A` before `C`.

### 5.1. Frequency Counting

| Key | −1 | 0 | 1 | 2 |
| --- | ---: | ---: | ---: | ---: |
| Bucket | 0 | 1 | 2 | 3 |
| Frequency | 2 | 1 | 0 | 2 |

Frequency array: `counts = [2, 1, 0, 2]`.

Note that key `1` does not appear, yet it still has a bucket with frequency `0`.

### 5.2. Prefix Sums

Accumulate from left to right:

~~~text
Before prefix sum: [2, 1, 0, 2]
After prefix sum:  [2, 3, 3, 5]
~~~

Meaning: there are 2 elements with key ≤−1, 3 elements with key ≤0, 3 elements with key ≤1, and 5 elements with key ≤2. Therefore:

| Key | Region in output (half-open) |
| --- | --- |
| −1 | `[0, 2)` |
| 0 | `[2, 3)` |
| 1 | `[3, 3)` — empty |
| 2 | `[3, 5)` |

The half-open interval `[l, r)` includes `l` and excludes `r`; the number of slots in the interval is `r−l`.

### 5.3. Right-to-Left Placement

Start with `output` of 5 empty slots, `counts=[2,3,3,5]`:

| Step | Element | Bucket | Index after `--counts[bucket]` | Placed state |
| ---: | --- | ---: | ---: | --- |
| 1 | `(−1,E)` | 0 | 1 | `output[1] = E` |
| 2 | `(0,D)` | 1 | 2 | `output[2] = D` |
| 3 | `(2,C)` | 3 | 4 | `output[4] = C` |
| 4 | `(−1,B)` | 0 | 0 | `output[0] = B` |
| 5 | `(2,A)` | 3 | 3 | `output[3] = A` |

Final output:

~~~text
[(-1,B), (-1,E), (0,D), (2,A), (2,C)]
~~~

In the key `−1` group, `B` remains before `E`; in the key `2` group, `A` remains before `C`. This is an important benefit when using Counting sort as a subroutine of **Radix sort**: the order from earlier passes must be preserved for keys that tie in the current pass.

**Counterexample when scanning in the wrong direction:** if you keep exclusive-end `counts` and decrement before placing, yet traverse input **left to right**, equal-key elements are placed in reverse order: for `(2,A)` then `(2,C)`, `C` ends up before `A`. The result is still non-decreasing by key, but **unstable**.

## 6. Why Is the Algorithm Correct?

This can be proved via three invariants.

### 6.1. Counting Step Invariant

After processing `t` input elements, `counts[b]` equals the number of occurrences of bucket `b` among those exact `t` elements. At `t=0` all counters are `0`. When encountering a new element in bucket `b`, only `counts[b]` increases by `1`, preserving the invariant. At `t=n`, `counts` holds the true frequencies of the entire sequence.

### 6.2. Prefix-Sum Step Invariant

After computing up to bucket `b`, `counts[b]` equals the sum of initial frequencies of buckets `0..b`. Proof by induction: bucket `0` is already correct right after counting; assuming `counts[b−1]` is the sum of earlier buckets, adding the initial `counts[b]` yields the sum through `b`. Since all frequencies are non-negative, the prefix-sum sequence is non-decreasing, and the final value equals `n`.

The prefix values partition the output array into **disjoint, exact-sized** regions arranged in ascending key order. A bucket with frequency `0` corresponds to an empty region.

### 6.3. Placement Step Invariant and Stability

While scanning input from right to left, for each key `b`, the already-processed elements of key `b` occupy the **rightmost unused positions of region `b`**. `counts[b]` points to the remaining free boundary, so `--counts[b]` never steps outside the region.

If two records `x=input[i]` and `y=input[j]` share the same key with `i<j`, then `y` is visited **before** `x` during the backward scan and placed at a **rightward** index. Afterward, `x` is placed at a smaller index. Thus `x` precedes `y`.

Each element is placed exactly once, because each placement consumes one free slot of its key region, and the sum of all region lengths is `n`. Regions are ordered by key so the output is non-decreasing; no element is lost or duplicated. Because only references from `input` are read and written to a new `output`, `input` is untouched.

**Proof summary:** accurate counts → exact region sizes → accurate and stable placement. The algorithm terminates because the three loops take a finite number of steps: `n`, `k−1`, and `n`.

## 7. Java 17+: Standalone, Stable, and Safer Program for Negative Keys

The demo program uses `record Entry(int key, String tag)`. `key` is the sort field; `tag` lets us observe whether equal-key elements retain their original order.

Save as **CountingSortFiniteKeys.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class CountingSortFiniteKeys {
    private CountingSortFiniteKeys() {}

    public record Entry(int key, String tag) {}

    /**
     * Returns a new array, sorted by key in nondecreasing order.
     * Equal-key entries retain their original relative order.
     *
     * Requires minKey <= maxKey, every Entry non-null,
     * every key in [minKey, maxKey], and an allocatable key domain.
     * An empty input array is valid.
     */
    public static Entry[] stableCountingSort(
            Entry[] input, int minKey, int maxKey) {
        Objects.requireNonNull(input, "input");

        if (minKey > maxKey) {
            throw new IllegalArgumentException("minKey > maxKey");
        }

        long width = (long) maxKey - (long) minKey + 1L;
        if (width > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("key domain too wide");
        }
        int k = (int) width;

        int[] ends = new int[k];

        // Phase 1: count every key.
        for (Entry entry : input) {
            Objects.requireNonNull(entry, "entry");

            long offset = (long) entry.key() - (long) minKey;
            if (offset < 0 || offset >= width) {
                throw new IllegalArgumentException("key outside domain");
            }
            ends[(int) offset]++;
        }

        // Phase 2: exclusive end of each key's segment.
        for (int bucket = 1; bucket < k; bucket++) {
            ends[bucket] += ends[bucket - 1];
        }

        Entry[] output = new Entry[input.length];

        // Phase 3: right-to-left placement makes the sort stable.
        for (int i = input.length - 1; i >= 0; i--) {
            Entry entry = input[i];
            int bucket = (int) ((long) entry.key() - (long) minKey);
            int position = --ends[bucket];
            output[position] = entry;
        }

        return output;
    }

    public static void main(String[] args) {
        Entry[] data = {
            new Entry(2, "A"),
            new Entry(-1, "B"),
            new Entry(2, "C"),
            new Entry(0, "D"),
            new Entry(-1, "E")
        };

        System.out.println("Input: " + Arrays.toString(data));
        System.out.println("Sorted: "
                + Arrays.toString(stableCountingSort(data, -1, 2)));
        System.out.println("Unchanged: " + Arrays.toString(data));

        System.out.println("Empty: "
                + Arrays.toString(stableCountingSort(new Entry[0], 0, 0)));

        Entry[] extreme = {
            new Entry(Integer.MIN_VALUE, "X"),
            new Entry(Integer.MIN_VALUE + 1, "Y")
        };
        System.out.println("Extreme: "
                + Arrays.toString(stableCountingSort(
                        extreme, Integer.MIN_VALUE,
                        Integer.MIN_VALUE + 1)));

        try {
            stableCountingSort(
                    new Entry[] {new Entry(3, "bad")}, 0, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid key: IllegalArgumentException");
        }

        try {
            stableCountingSort(
                    new Entry[0], Integer.MIN_VALUE, Integer.MAX_VALUE);
        } catch (IllegalArgumentException ex) {
            System.out.println("Wide domain: IllegalArgumentException");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac CountingSortFiniteKeys.java
java CountingSortFiniteKeys
~~~

Exact expected stdout:

~~~text
Input: [Entry[key=2, tag=A], Entry[key=-1, tag=B], Entry[key=2, tag=C], Entry[key=0, tag=D], Entry[key=-1, tag=E]]
Sorted: [Entry[key=-1, tag=B], Entry[key=-1, tag=E], Entry[key=0, tag=D], Entry[key=2, tag=A], Entry[key=2, tag=C]]
Unchanged: [Entry[key=2, tag=A], Entry[key=-1, tag=B], Entry[key=2, tag=C], Entry[key=0, tag=D], Entry[key=-1, tag=E]]
Empty: []
Extreme: [Entry[key=-2147483648, tag=X], Entry[key=-2147483647, tag=Y]]
Invalid key: IllegalArgumentException
Wide domain: IllegalArgumentException
~~~

A Java `record` automatically generates string representations of the form `Entry[key=..., tag=...]`, so those lines can be predicted exactly. Returning a new array leaves `input` untouched while `output` still holds **the exact existing `Entry` records** without creating new records; because `Entry` is an immutable record, this is a clean illustration of stable sorting.

The "allocatable key domain" condition has practical meaning: the code rejects `width > Integer.MAX_VALUE`, yet **cannot guarantee** the machine has sufficient heap for every `width` below that threshold. If `k` is too large for RAM, allocation can throw `OutOfMemoryError`. For real applications, set a safe domain threshold according to the memory budget and switch algorithms before allocating.

## 8. Exact O(n+k) Cost Analysis

Let `n = input.length` and `k = maxKey−minKey+1`.

- Allocating `int[k]` and zero-initializing: `Θ(k)`.
- Counting `n` records: `Θ(n)`, with `O(1)` per bucket access.
- Prefix summing `k−1` buckets: `Θ(k)`.
- Allocating an output array of length `n` and placing `n` records: `Θ(n)`.
- Total: **Θ(n+k)** time.

For the given Java code, auxiliary memory consists of `int[k]` and `Entry[n]`, hence **Θ(n+k)**. Counting only a few loop variables as `O(1)` ignores the output array and counters, resulting in an incorrect space claim.

If only **integer values** need to be sorted and overwriting the input array is permitted, you can count keys in `int[k]` and write each key back into `input` according to its frequency. This variant takes `Θ(n+k)` time and `Θ(k)` auxiliary space, but does not exhibit **stability for equal-key records** because it does not maintain an output of distinct records. Do not cite the `Θ(k)` space bound of the overwriting variant to describe the stable program above.

### 8.1. When Is It Nearly Linear in n?

When **k = O(n)**, we have `n+k = O(n)`, so Counting sort runs in `Θ(n)` with respect to input size under the cost model. However, when `k` is much larger than `n`, initializing and scanning the counters can dominate.

Examples:

| `n` | Key Domain | `k` | Assessment |
| ---: | --- | ---: | --- |
| 100,000 | `[0, 99]` | 100 | Very well suited for direct counting |
| 100,000 | `[−500, 500]` | 1,001 | Usually still suitable |
| 10 | `[0, 1,000,000]` | 1,000,001 | Wastes time and memory on mostly unused buckets |
| 5 | `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | 4,294,967,296 | Cannot allocate a counting array of this size with Java `int` indices |

The cost of computing `min`/`max` from the input also counts. If the domain is not provided upfront, scanning `n` elements to find `min` and `max` takes `O(n)`, followed by overflow checks and Counting sort. Total remains `O(n+k)`; however, when reporting the full pipeline, include that domain-finding pass alongside the two counting/placement passes. Never treat `minKey/maxKey` as free when they must be discovered from the data.

### 8.2. Why Does This Not Contradict the Ω(n log n) Sorting Lower Bound?

The familiar `Ω(n log n)` lower bound applies to **comparison-based sorting algorithms** on `n` distinct keys in the comparison decision-tree model. Counting sort exploits the **ability to map integer keys to a bucket domain** and count frequencies, stepping outside the comparison-only model. Therefore `Θ(n+k)` does not violate the lower bound for comparison sorting.

In return, Counting sort pays memory for the entire key domain and is directly applicable only when keys are finite integers that map efficiently.

## 9. Stability and Its Application in Radix Sort

Stability means: for two distinct elements `x, y` with the same key, if `x` appears before `y` in `input`, then `x` remains before `y` in `output`. This matters when each element has multiple fields, for example:

~~~text
[(score=8, name="An"), (score=5, name="Bình"), (score=8, name="Chi")]
~~~

Stable sorting by score produces `[(5,Bình), (8,An), (8,Chi)]` and keeps `An` before `Chi`.

In digit-by-digit Radix sort—especially LSD radix sort (from least significant digit to most significant digit)—subsequent digit passes **must be stable** so they do not destroy the ordering formed by earlier digits. Stable Counting sort on digits `0..9` is a classic building block.

Merely using a `counts` array does not automatically make an algorithm stable. Stability comes from **how elements are placed**: prefix sums define output segments, and right-to-left placement decrements exclusive ends. If you use a variant that overwrites integer values directly from `counts`, you cannot conclude it preserves the order of distinct equal-key payloads.

Another point to note: Counting sort applied to records still needs the records themselves; it cannot return just a frequency list if the contract requires preserving labels or payloads attached to keys.

## 10. Edge Cases and Data Safety

| Case | Decision in Java Example |
| --- | --- |
| Empty array | Valid, returns a new empty array; key domain must still be valid |
| Single record | Returns a one-element array, same value but distinct array reference |
| All keys equal | One bucket holds `n`; preserves original record order |
| Negative keys | Shifts index by `minKey` using `long` arithmetic |
| Absent keys | Bucket has frequency `0`, output segment has length `0` |
| `minKey > maxKey` | `IllegalArgumentException` |
| Key outside domain | `IllegalArgumentException` |
| Null `input` or null record | `NullPointerException` |
| Domain wider than `Integer.MAX_VALUE` buckets | `IllegalArgumentException` |
| Valid domain but insufficient heap | Allocation may fail; requires separate budget decision |

Cases needing special care:

**Overflow during prefix sum:** a Java array's length fits in `int`. The sum of all frequencies is `n`, so when `n` is an actual array length, prefix sums `counts[b]` do not exceed `n`. However, the formula for **`k`** must still use `long` as shown in the code.

**Provided domain wider than actual data:** if `minKey/maxKey` are loose bounds where many intermediate keys do not occur, the algorithm remains correct but consumes resources proportional to the given `k`. Do not replace `k` with “number of distinct keys present” while keeping a direct-array design.

**Duplicate elements in input:** `counts` must record frequencies, not merely mark keys as “present/absent”. Replacing `counts[b]` with a boolean flag would lose element counts.

**Mutable payload objects:** the `output` copy is a new array, yet still references the same source objects when mutable reference classes are used. Using an immutable `record` clarifies non-mutation; in real systems, distinguish shallow copy from deep copy.

**Nulls and errors:** do not silently skip null records “just to keep sorting” when the contract preserves record count. Throwing exceptions as in the example aligns with strict input validation.

## 11. Comparison with Alternatives

| Algorithm / Approach | Idea | Typical Time or Guarantee | When Appropriate |
| --- | --- | --- | --- |
| Counting sort | Count keys in finite domain `k` | `Θ(n+k)` | Integer keys, sufficiently small `k` |
| Merge sort | Divide and merge | `Θ(n log n)` | Need clear time bound independent of key domain; can be stable |
| Quick sort | Partition around pivot | Average `Θ(n log n)` with good pivot choice; worst can be `Θ(n²)` | Often fast in practice with good implementation |
| Radix sort | Sort by key digits/positions | Depends on pass count `d` and per-pass cost, often `O(d(n+b))` with `b` buckets | Keys with finite digit representation |
| Frequency `HashMap` | Store only keys that actually occur | Expected `O(n)` to count; **does not** directly yield sorted order | Need counts when key domain is very sparse |

If `n` is small yet `k` is huge, comparison sorting is usually better. If only key frequencies are needed, a `HashMap` saves memory over a `k`-bucket array, but `HashMap` itself does not guarantee ascending key order; emitting in sorted order requires an extra sorting step.

If the key domain is already small and fixed (e.g., scores `0..100`), Counting sort avoids complex comparisons and is very predictable. Still, empirical performance depends on the JVM, array allocation cost, and CPU caches; one cannot conclude “Counting sort is always faster than Merge sort” from asymptotic notation alone.

## 12. Property-Based Testing, Not Just Value Checking

For instance, an output can look ascending yet still be wrong by dropping records or reversing equal-key elements. Therefore, test **three properties**: sorted order, record preservation, and stability.

| Input | Key Domain | Result to Verify |
| --- | --- | --- |
| `[]` | `[0,0]` | `[]` |
| `[(2,A)]` | `[2,2]` | `[(2,A)]` |
| `[(2,A),(-1,B),(2,C),(0,D),(-1,E)]` | `[−1,2]` | `[(-1,B),(-1,E),(0,D),(2,A),(2,C)]` |
| `[(5,A),(5,B),(5,C)]` | `[5,5]` | `A` before `B` before `C` |
| `[(-2,A),(0,B),(-1,C)]` | `[−2,0]` | `[(-2,A),(-1,C),(0,B)]` |
| `[(3,X)]` | `[0,2]` | `IllegalArgumentException` |
| Missing array (`null`) | `[0,0]` | `NullPointerException` |
| `[(Integer.MIN_VALUE,X),(Integer.MIN_VALUE+1,Y)]` | `[MIN,MIN+1]` | Two elements in proper order |
| `[]` | `[Integer.MIN_VALUE,Integer.MAX_VALUE]` | `IllegalArgumentException` because `k` is too wide |

For automated testing:

1. Generate records with random keys from a small domain, attaching tags or sequential indices from original positions.
2. Run Counting sort and a **stable** reference solution (e.g., library object sort with a `Comparator` on `key`) on equivalent data.
3. Compare every record by both `key` and `tag`, not just the sequence of keys.
4. Verify that every reference in `input` appears the exact same number of times in `output` and that `input` is unchanged.
5. Repeat with empty arrays, single elements, all equal keys, many missing keys, negative keys, `int` bounds, and invalid domains.

**Property checks:** for all `i>0`, `output[i−1].key ≤ output[i].key`; for all pairs with equal keys, relative order must hold; `length(output) = length(input)`; a frequency map by `tag` can verify no data is lost.

Java's `Arrays.sort(Object[], Comparator)` is documented as stable per Java SE specifications; when using it as an oracle, the `Comparator` must compare only `key` so that `tag` order within equal-key groups is preserved. Do not use `Arrays.sort(int[])` as evidence for record stability, because duplicate `int` values carry no labels to observe relative order.

## 13. Common Mistakes

1. **Claiming `O(n)` unconditionally.** Counting sort costs `Θ(n+k)`, and `k` can be huge even when `n` is small.
2. **Assuming keys start at `0`.** Negative keys cause negative indices; shift by `key−minKey`.
3. **Computing `k` in `int` then casting to `long`.** Subtraction can overflow before the cast; cast operands to `long` first.
4. **Forgetting `+1` in `k`.** The closed interval `[minKey,maxKey]` has `maxKey−minKey+1` values.
5. **Using `counts` as a frequency list after prefix summing.** Prefix sums have a different meaning and mutate further during placement.
6. **Forgetting to decrement `counts[b]` before writing to `output`.** When `counts[b]` is an exclusive end, the last valid slot is `counts[b]−1`.
7. **Scanning input left to right with end-of-bucket pointers.** This reverses equal-key records, breaking stability.
8. **Storing only counts and discarding records.** For data with payloads, output must contain the exact records, not merely keys.
9. **Ignoring null elements or out-of-domain keys.** This alters output semantics outside the contract.
10. **Omitting the output array from auxiliary space.** The stable example uses `Θ(n+k)`, not `Θ(k)`.
11. **Allocating arrays for ultra-wide `int` domains.** Being mathematically finite is not enough; the array must actually be allocatable.
12. **Confusing with comparison sorting.** The `Ω(n log n)` comparison-model bound does not apply directly to counting sort on finite integer keys.
13. **Benchmarking on a single dataset.** Verify correctness first, then measure across varying `n`, `k`, and key distributions.

## 14. Decision Checklist for Using Counting Sort

- [ ] Does the data have an integer key or a clear integer encoding?
- [ ] Is the domain `[minKey,maxKey]` properly determined, including negatives, with `k` computed safely?
- [ ] Is there enough RAM for `k` counters and `n` output slots?
- [ ] Do payloads and stability for equal-key records need to be preserved?
- [ ] If stability is required, are prefix sums and right-to-left placement used?
- [ ] Are policies defined for empty arrays, single elements, out-of-domain keys, nulls, and overly wide domains?
- [ ] Are there tests for sorted order, element preservation, relative order, and input immutability?
- [ ] Are `Θ(n+k)` time and `Θ(n+k)` auxiliary space accurately reported for the stable version?
- [ ] If a sparse key domain is detected, is there a plan to switch to another algorithm?
- [ ] If Counting sort is used inside Radix sort, is every pass guaranteed stable?

**Key takeaway:** Counting sort achieves efficiency by exploiting a **finite and sufficiently small integer key domain**. Frequencies tell *how many elements have each key*; prefix sums tell *each key's output region*; right-to-left placement guarantees *stability*. Only when `k`, memory usage, and record preservation are explicitly stated does the `Θ(n+k)` claim accurately describe the algorithm.
