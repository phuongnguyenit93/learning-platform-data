# Stability in Building Counting Sort Output

**Counting sort** is a distribution-based sorting algorithm: it counts the occurrences of each key within a discrete range of values, then determines the target position of each element. With integer keys in a not-too-large domain, the algorithm can achieve **\(O(n+R)\)** time, where \(n\) is the number of elements and \(R\) is the number of possible key values. However, **counting frequencies accurately is not enough to guarantee a stable sort**. Stability depends on how slots in the result array are assigned and the **direction of input traversal**.

This lesson focuses on “**Stability in building counting sort output**”: what stability is, how to turn frequencies into boundaries of each key group, why placing elements from **right to left** is commonly used, a **left-to-right** variant that is also stable, and how to prove and test with duplicate-key records.

## 1. What Does Counting Sort Sort?

Suppose there are \(n\) records, each consisting of:

- **Key**: the field used for ordering, such as a score or priority level.
- **Payload (satellite data)**: name, ID, timestamp, original object.

Example input in order of appearance:

\[
[(2,A),(1,B),(2,C),(0,D),(1,E),(2,F)].
\]

The numbers 2, 1, 0 are keys; the letters A, B, ... are each record's unique identifier. The goal is to sort in ascending order by key. A **stable** output is:

\[
[(0,D),(1,B),(1,E),(2,A),(2,C),(2,F)].
\]

The three records with key 2 must remain in the order **A, C, F**, because that is the original order among records with the **same key**. The two records with key 1 must remain in the order **B, E**.

### Formal Definition

A sorting algorithm by key \(key(x)\) is called **stable** if for every pair of input positions \(i<j\):

\[
key(a[i])=key(a[j])
\ \Longrightarrow\
position_{\text{output}}(a[i])
<
position_{\text{output}}(a[j]).
\]

That is, elements with **equal keys—even if not identical in full data—** preserve their relative order. If we only sort plain integers without payloads, it is hard to observe the difference between stable and unstable algorithms because two `2`s look identical in value. Therefore, to verify stability, attach an **identifying label** or source index to each element.

Stability is especially useful when sorting by **multiple keys**, for instance sorting first by name and then **stably** by class: records in the same class retain the name order from the previous step. It is also the foundational requirement of **right-to-left (LSD) radix sort**: each digit distribution pass must be stable so it does not destroy the order created by less significant digits.

## 2. Counting Frequencies Determines Only Quantities

Assume keys lie in a contiguous integer domain \(\{min,min+1,\ldots,max\}\). Set

\[
R=max-min+1,\qquad idx(key)=key-min.
\]

The array `count[0..R-1]` starts at 0. For each record with `key`, increment `count[idx(key)]` by one.

Example input keys \([2,1,2,0,1,2]\), domain \([0,2]\):

| Key | 0 | 1 | 2 |
|---|---:|---:|---:|
| Frequency | 1 | 2 | 3 |

From the frequencies, we know the output will have **one** element with key 0, **two** elements with key 1, and **three** elements with key 2. But if we merely loop and print `0,1,1,2,2,2`, we **lose the A–F information**; there is no way to tell whether the two key-1 records or three key-2 records remain in the right order.

To sort records stably, we must move **each original record** into its proper position in the result array. This uses **prefix sums of frequencies**.

## 3. From Frequencies to Group End Boundaries

Let `freq[v]` be the frequency of the key corresponding to slot `v` in the counting array. Compute prefix sums:

\[
C[v]=\sum_{u=0}^{v}freq[u].
\]

This is the **number of records with key no greater than key `v`**. Thus, in a 0-based output array:

- `C[v]` is the **exclusive right boundary** (*exclusive end*) of key group `v`.
- The last position of this group is `C[v]-1`.
- The first position of this group is `C[v-1]` when `v>0`; when `v=0`, the first position is `0`.

Example with frequencies `[1,2,3]`:

| Key | `freq` | `C` (prefix sum) | Reserved indices in output |
|---|---:|---:|---|
| 0 | 1 | 1 | Index 0 |
| 1 | 2 | 3 | Indices 1, 2 |
| 2 | 3 | 6 | Indices 3, 4, 5 |

The prefix sum array here is **[1,3,6]**. We can view `C[v]` as a pointer indicating the position **immediately after the last remaining empty slot** of key group `v`. When placing a record into this group, decrement `C[v]` first and then place the record at `output[C[v]]`:

~~~text
C[v] = C[v] - 1
output[C[v]] = record
~~~

This is the principle for building stable counting sort output in the **right-to-left input traversal** version.

## 4. Standard Procedure: Right-to-Left Input Traversal

Four main phases of stable counting sort (ascending by key):

1. **Count frequencies:** how many elements have each key.
2. **Compute prefix sums:** turn each frequency into the exclusive right boundary of the region reserved for that key.
3. **Place elements:** traverse the input **from back to front**. For record `x`, choose `v` corresponding to its key, decrement `C[v]`, and write `output[C[v]] = x`.
4. **Return the output array:** the key regions are now filled in ascending order; within each region, equal-key order matches the input.

Pseudocode:

~~~text
stableCountingSort(input):
    if input is empty: return empty array

    find min, max and determine range R = max - min + 1
    allocate count[0..R-1] initialized to 0

    for each record x in input:
        count[x.key - min]++

    for v = 1 .. R - 1:
        count[v] += count[v - 1]

    allocate output[0..n-1]

    for i = n - 1 .. 0:
        x = input[i]
        v = x.key - min
        count[v]--
        output[count[v]] = x

    return output
~~~

**Essential point:** after the prefix-sum phase, `count[v]` no longer represents the unchanged frequency; it is the **write-position pointer** for key group `v` and decreases as the output is built. If you need the original frequencies later, keep a copy or compute a separate boundary array.

### Simulation with Six Records

Input: `[2:A, 1:B, 2:C, 0:D, 1:E, 2:F]`. Frequencies `[1,2,3]`; initial prefix sums `C=[1,3,6]`. Start from the last record `F`.

| Reverse Step | Key | Group Pointer After Decrement | Output Slot Written |
|---|---:|---:|---|
| F | 2 | `C[2]=5` | `output[5]=2:F` |
| E | 1 | `C[1]=2` | `output[2]=1:E` |
| D | 0 | `C[0]=0` | `output[0]=0:D` |
| C | 2 | `C[2]=4` | `output[4]=2:C` |
| B | 1 | `C[1]=1` | `output[1]=1:B` |
| A | 2 | `C[2]=3` | `output[3]=2:A` |

Final result array:

~~~text
Index:   0    1    2    3    4    5
Record:  0:D  1:B  1:E  2:A  2:C  2:F
~~~

In key group 2, `F` is visited first and placed at the **end** of the group; `C` is placed before `F`, and then `A` before `C`. Thus the order A–C–F is preserved.

## 5. Proof of Stability

We must prove both **ascending order by key** and **relative order of equal-key records**.

### 5.1. Different Keys Do Not Intermingle

After counting and prefix summing, each key `v` is assigned its own contiguous range of positions:

\[
start(v)\le position < end(v).
\]

Where `end(v)=C[v]` before the placement phase, while `start(v)=0` if `v=0` and `C[v-1]` if `v>0`. These segments have lengths exactly equal to each key's frequency and are laid out contiguously in ascending key order. Placing the `freq[v]` records of key `v` into `v`'s region ensures smaller-key records always precede larger-key records.

### 5.2. Two Records with the Same Key Keep Their Order

Consider two records `input[i]` and `input[j]` with the same key `v` and `i<j`. When traversing from right to left, the algorithm processes `input[j]` **before** `input[i]`. Both share the pointer `C[v]`. Every time a record with key `v` is placed, the pointer decreases by one.

Because `input[j]` is placed first, it receives a **larger output index**; when `input[i]` is reached, the pointer has decreased, so the earlier record is placed at a **smaller index**. Hence:

\[
position_{\text{output}}(input[i])
<
position_{\text{output}}(input[j]).
\]

This is precisely the definition of stability.

### 5.3. Every Element Is Written Exactly Once

Frequencies determine the exact number of slots in each group. Each input record is visited once and decrements one pointer once; each write uses an unoccupied slot inside its assigned group. Different keys have disjoint segments, and equal-key records get distinct indices because the pointer decrements. After `n` writes, every output slot is filled.

**Proof conclusion:** the output array is sorted in ascending key order, neither loses nor duplicates records, and preserves the original order between every pair of equal-key records.

## 6. Common Bug: Forward Traversal While Using End Boundaries

Suppose we keep the prefix sums `C=[1,3,6]` and the formula:

~~~text
C[v]--
output[C[v]] = x
~~~

but change the placement loop from **right to left** to **left to right**. Then an equal-key element appearing **earlier** gets placed in the **last** slot of the group, reversing the group's order.

For the three key-2 records appearing in order A, C, F:

| Forward Traversal | Slot Received in Group 2 |
|---|---:|
| A placed first | 5 |
| C placed next | 4 |
| F placed last | 3 |

Group 2 in the output now becomes **F, C, A**. Keys may still be in ascending order and counts remain right, yet the algorithm is **unstable**.

On the six-record example, forward traversal with end pointers yields:

~~~text
[0:D, 1:E, 1:B, 2:F, 2:C, 2:A]
~~~

Looking only at the key sequence `[0,1,1,2,2,2]`, a learner can easily mistake the output as completely correct. Using labels A–F reveals that the order of records for key 1 and key 2 has been reversed. **Stability must be tested on data with distinguishable records, not merely by comparing key arrays.**

Nor should you arbitrarily switch a backward scan to another variant without adjusting the position pointers. **Traversal direction and pointer convention must form a consistent pair.**

## 7. Another Stable Variant: Forward Traversal with Start Boundaries

Backward traversal is not the **only** way to preserve order. We can use a **pointer to the first empty slot** of each key group and scan the input **from left to right**.

From the frequency array `freq[0..R-1]`, compute:

\[
start[0]=0,\qquad
start[v]=\sum_{u=0}^{v-1}freq[u]\quad(v>0).
\]

When reading record `x` with key `v` from left to right:

~~~text
output[start[v]] = x
start[v]++
~~~

Each record with key `v` is written to the first empty slot of its group; an earlier record always receives a smaller index. Therefore this variant is also **stable**, with the same \(O(n+R)\) complexity.

| Input Traversal Direction | Key-Group Pointer | Position Update | Is It Stable? |
|---|---|---|---|
| **Right → Left** | Exclusive end boundary `end[v]` | `output[--end[v]]=x` | **Yes** |
| **Left → Right** | Start boundary `start[v]` | `output[start[v]++]=x` | **Yes** |
| Left → Right | Exclusive end boundary `end[v]` | `output[--end[v]]=x` | No, reverses equal keys |
| Right → Left | Start boundary `start[v]` | `output[start[v]++]=x` | No, reverses equal keys |

The key takeaway is that **stability comes from the order in which target slots are allocated within each group**, not from the name “counting sort” or the counting operation itself.

## 8. Java 17+: Stable Counting Sort for Records

The following program sorts an `Entry` array containing `key` (an integer key that may be negative) and `id` (a label to observe order). It uses prefix sums and right-to-left traversal. The input data is preserved, and the result is a new array.

To support negative keys and avoid overflow in `max-min+1`, the program computes the key domain size in **long** before converting to `int`. Nevertheless, counting sort still requires a key domain small enough to allocate a counting array; checking compatibility with available RAM is a precondition for using the algorithm.

Save as **StableCountingSortDemo.java**:

~~~java
import java.util.Objects;
import java.util.StringJoiner;

public class StableCountingSortDemo {
    record Entry(int key, String id) {}

    static Entry[] stableCountingSort(Entry[] input) {
        Objects.requireNonNull(input, "input");

        if (input.length == 0) {
            return new Entry[0];
        }

        Entry first = Objects.requireNonNull(input[0], "entry 0");
        int min = first.key();
        int max = first.key();

        for (int i = 0; i < input.length; i++) {
            Entry entry = Objects.requireNonNull(input[i], "entry " + i);
            int key = entry.key();
            if (key < min) {
                min = key;
            }
            if (key > max) {
                max = key;
            }
        }

        long domainSize = (long) max - (long) min + 1L;
        if (domainSize > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("key range too large");
        }

        int range = (int) domainSize;
        int[] count = new int[range];

        // 1) Frequencies, with an offset for negative keys.
        for (Entry entry : input) {
            int v = (int) ((long) entry.key() - (long) min);
            count[v]++;
        }

        // 2) Inclusive prefix counts = exclusive group ends.
        for (int v = 1; v < range; v++) {
            count[v] += count[v - 1];
        }

        // 3) Place records from right to left.
        Entry[] output = new Entry[input.length];
        for (int i = input.length - 1; i >= 0; i--) {
            Entry entry = input[i];
            int v = (int) ((long) entry.key() - (long) min);
            int destination = --count[v];
            output[destination] = entry;
        }
        return output;
    }

    static String describe(Entry[] entries) {
        StringJoiner result = new StringJoiner(", ", "[", "]");
        for (Entry entry : entries) {
            result.add(entry.key() + ":" + entry.id());
        }
        return result.toString();
    }

    public static void main(String[] args) {
        Entry[] data = {
            new Entry(2, "A"),
            new Entry(1, "B"),
            new Entry(2, "C"),
            new Entry(0, "D"),
            new Entry(1, "E"),
            new Entry(2, "F")
        };

        System.out.println("Input: " + describe(data));
        System.out.println("Sorted: "
            + describe(stableCountingSort(data)));

        Entry[] negative = {
            new Entry(-2, "X"),
            new Entry(0, "Y"),
            new Entry(-2, "Z"),
            new Entry(-1, "W")
        };
        System.out.println("Negative keys: "
            + describe(stableCountingSort(negative)));

        Entry[] equal = {
            new Entry(5, "P"),
            new Entry(5, "Q")
        };
        System.out.println("Equal keys: "
            + describe(stableCountingSort(equal)));

        System.out.println("Empty: "
            + describe(stableCountingSort(new Entry[0])));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac StableCountingSortDemo.java
java StableCountingSortDemo
~~~

**Stdout output:**

~~~text
Input: [2:A, 1:B, 2:C, 0:D, 1:E, 2:F]
Sorted: [0:D, 1:B, 1:E, 2:A, 2:C, 2:F]
Negative keys: [-2:X, -2:Z, -1:W, 0:Y]
Equal keys: [5:P, 5:Q]
Empty: []
~~~

**Explanation of stability in code:** `destination = --count[v]` retrieves the last unused slot of key group `v`. The placement loop runs with `i--` from end to start, so two equal-key records such as `2:A` and `2:C` receive slots in reverse order of processing but in the right order in the result array: `A` precedes `C`. Likewise, `X` precedes `Z` even though both have key `-2`. The program preserves the exact **`Entry` record references** rather than constructing new records; every label attached to a key stays with the exact element.

**`int` and `long` types:** writing `int range = max - min + 1` directly can overflow `int` when keys include very negative and very positive values. Here `(long)max - (long)min + 1L` performs arithmetic in `long` first, catching domains larger than `Integer.MAX_VALUE`. Even an arithmetically valid domain may not fit in available RAM for allocation; memory limits should be enforced at the calling layer appropriate for the system.

**Null handling:** `input == null` and element `input[i] == null` are rejected with a descriptive `NullPointerException`. For an empty array, the method immediately returns an empty array without requiring `min`/`max` keys.

## 9. Complexity and Practical Costs

Let \(n\) be the number of records and \(R=max-min+1\) be the key domain size (when input is non-empty). The four phases cost:

| Phase | Time |
|---|---:|
| Scan to find `min`/`max` | \(O(n)\) |
| Initialize and count frequencies | \(O(R+n)\) |
| Compute prefix sums | \(O(R)\) |
| Backward scan placing `n` records into output | \(O(n)\) |
| **Total** | **\(O(n+R)\)** |

- The `count` array has **\(R\)** integer slots: \(O(R)\) auxiliary space.
- The `output` array has **\(n\)** record reference slots: \(O(n)\) output space.
- Total extra memory beyond input: **\(O(n+R)\)** including `output`.
- The algorithm is *not in-place* in the standard sense because it requires a separate output array.

If \(R=O(n)\), total time can be regarded as \(O(n)\). If \(R\) is very large compared to \(n\), allocating and scanning `count` becomes expensive even with few elements: counting sort can lose to \(O(n\log n)\) comparison sorts in both time and RAM.

Do not state that counting sort always runs in \(O(n)\) based solely on having `n` records. State **\(O(n+R)\)** and specify the key domain. Only when \(R\) is known to be a small fixed constant does \(O(n+R)\) simplify to \(O(n)\).

### Can the Counts Overflow?

For a standard Java array, `input.length` is a non-negative `int`; the total frequency does not exceed the number of elements. Thus prefix count values in the example do not exceed `n`. However, when processing a data stream larger than the `int` index range, accumulating counts across batches, or using different data types, you must choose a sufficiently large numeric type and consider the addressability of the output structure. This is separate from `max-min` overflow when computing the domain width.

## 10. Edge Cases to Test

| Input | What to Verify |
|---|---|
| Empty array | Returns empty array; does not access nonexistent `min`/`max` |
| Single record | Returns one element with the exact record, no shifted positions |
| All keys equal | Preserves **exact label order**; clearest stability check |
| Interleaved duplicate keys | Key groups stay stable despite mixed input |
| Negative keys | Uses offset `key-min` when indexing `count`; output increases numerically |
| Widely separated keys | Range `R` may be infeasible for RAM; validate before allocating |
| `int` min/max keys | Uses `long` to compute domain width so `max-min+1` does not overflow |
| Multi-attribute payloads | Moves the **entire record or exact reference**, not only the key |
| Equal-key records with distinct labels | Output label order must equal initial label order within every group |
| Descending order required | Must recompute group boundaries in descending order and prove the corresponding placement rule is stable |

Some counting sort versions take a known `[0,K]` key domain upfront without scanning for `min`/`max`. That does not change the core mechanism: you still allocate a `K+1` counting array, turn frequencies into positions, and place records while respecting equal-key order.

## 11. Stability and Multi-Pass Sorting by Keys

Suppose we want to sort records by **(ascending class, ascending name)**. We can:

1. Stably sort by **name** (secondary key).
2. Stably sort by **class** (primary key).

After the second pass, records in the same class retain the name order established in the first pass. If the pass by class were unstable, it could scramble records in the same class and break the name order.

With **LSD radix sort** on digits: stably sort by the ones digit, then the tens digit, then hundreds... Stability preserves the order by less significant digits inside each group sharing the new digit. If one digit-distribution counting sort pass scans forward using end pointers, records sharing the current digit can be reversed, making the final result wrong even though each pass properly groups by the current digit.

**Stability is a property of the entire placement procedure**, so when using counting sort as a subroutine in LSD radix sort, never arbitrarily alter traversal direction or group boundary conventions.

## 12. Common Mistakes

1. **Assuming counting sort is naturally stable:** counting frequencies does not determine the order of equal-key records; the output construction phase does.
2. **Scanning left to right while decrementing end pointers:** reverses equal-key records, turning A–C–F into F–C–A.
3. **Computing prefix counts and using them as un-decremented 0-based indices:** `C[v]` is the exclusive right boundary; the last valid write slot is `C[v]-1`.
4. **Forgetting to update the pointer after each element:** equal-key elements overwrite the same slot.
5. **Dropping payloads:** sorting records must move **the entire record**, not just copy keys.
6. **Testing only with integer arrays:** cannot detect order inversions between equal numbers; use labels or IDs.
7. **Ignoring key domain `R`:** the algorithm can consume massive RAM or overflow when computing `max-min+1`.
8. **Using negative keys directly as array indices:** causes negative indexing; offset from `min` and validate the domain.
9. **Confusing raw counts with pointers after prefix summing:** `count` has changed meaning and continues to decrement during the write phase.
10. **Using an unstable distribution pass in LSD radix sort:** destroys the ordering established by earlier digit passes.
11. **Claiming “in-place, O(1) memory” for the version returning a new array:** requires an \(O(R)\) `count` array and an \(O(n)\) `output` array.
12. **Treating ascending key order as sufficient:** if the contract also requires stability, equal-key record order must also be preserved.

## 13. Self-Check Exercises

**Exercise 1.** Input `[1:A,2:B,1:C,2:D,1:E]`. Write the **stable** ascending-key sorted output.

*Answer:* `[1:A,1:C,1:E,2:B,2:D]`. Labels with key 1 keep A–C–E and key 2 keeps B–D.

**Exercise 2.** With frequencies for keys 0, 1, 2 equal to `[1,2,3]`, what are the prefix sums and which 0-based indices belong to key group 2?

*Answer:* Prefix sums `[1,3,6]`; key group 2 occupies indices **3, 4, 5**. The exclusive right boundary of the group is 6.

**Exercise 3.** Why does going from right to left with `output[--count[v]] = x` preserve stability?

*Answer:* An equal-key record appearing later is visited first and receives a **later slot** in the group. An earlier record is visited later, after the pointer has decreased, so it receives a smaller output index.

**Exercise 4.** Can we traverse from left to right and still be stable?

*Answer:* Yes. Use **group-start pointers** `start[v]` and place at `output[start[v]++]`. Earlier records receive earlier indices.

**Exercise 5.** An array has only two records `[-1:X, 1:Y]`. Why shouldn't you simply write `int range = max-min+1` in general for `int` keys?

*Answer:* This small example does not overflow, but for keys from **Integer.MIN_VALUE** to **Integer.MAX_VALUE**, the difference `max-min` and domain size exceed `int` limits. Use `long` during computation and check allocatability before casting.

**Key takeaway:** Stable counting sort is not just “counting accurately”. The algorithm must reserve exact position segments for each key and assign slots in the right direction. **Reverse scan + decrementing end pointers** or **forward scan + incrementing start pointers** both preserve the original order of equal-key records. That is essential for using counting sort on records and as the stable distribution step in LSD radix sort.
