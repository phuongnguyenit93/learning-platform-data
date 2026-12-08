# Merge Sort

**Merge sort** is a sorting algorithm based on **divide and conquer**: split the sequence into smaller parts, sort each part, then **merge two sorted parts** into one ordered sequence. A standard implementation uses extra temporary memory, runs in **O(n log n)** worst-case time, and can be **stable**, meaning elements with equal keys preserve their original relative order.

This lesson belongs to **comparison sorting**. The core ideas to understand are not only splitting the array in half, but also the **invariant of the merge step**, why total algorithm cost is O(n log n), how to guarantee stability, and the memory trade-offs.

## 1. The Problem and Divide-and-Conquer Idea

Given an array `a` of `n` elements and a comparison relation, permute the elements so that:

**a[0] ≤ a[1] ≤ ... ≤ a[n−1]** under the chosen ordering relation.

Assume the comparison relation defines a valid order: consistent and unchanging mid-sort. For Java object data, this relation can come from a **Comparator**.

Merge sort performs three steps:

1. **Divide:** if the sequence has more than one element, split it into a left half and a right half.
2. **Conquer:** recursively sort each half using the same algorithm. A sequence of 0 or 1 element is already sorted.
3. **Combine:** merge the two **already sorted** halves into one complete sorted sequence.

Example sorting the sequence **[8, 3, 5, 2, 7, 4, 6, 1]** in ascending order:

~~~text
                      [8,3,5,2,7,4,6,1]
                       /             \
                 [8,3,5,2]         [7,4,6,1]
                  /    \             /    \
               [8,3]  [5,2]       [7,4]  [6,1]
               /  \    /  \       /  \    /  \
              [8] [3] [5] [2]   [7] [4] [6] [1]

Merge bottom-up:
[3,8]  [2,5]  [4,7]  [1,6]
       [2,3,5,8]          [1,4,6,7]
              [1,2,3,4,5,6,7,8]
~~~

**Note:** "Dividing" only defines subranges; **merging in order** is what creates the sorted result. You cannot simply concatenate two sorted halves positionally if values from the two halves interleave.

## 2. The Merge Step: Combining Two Ordered Sequences

Consider two ascending sequences:

- Left: **L = [2, 5, 9]**
- Right: **R = [1, 3, 7, 10]**

Maintain two pointers `i` and `j` at the start of each sequence. Compare current elements, place the smaller element into the result, and advance its pointer.

| Step | Remaining Left Head | Remaining Right Head | Take | Partial Result |
| ---: | ---: | ---: | --- | --- |
| 1 | 2 | 1 | 1 from right | [1] |
| 2 | 2 | 3 | 2 from left | [1,2] |
| 3 | 5 | 3 | 3 from right | [1,2,3] |
| 4 | 5 | 7 | 5 from left | [1,2,3,5] |
| 5 | 9 | 7 | 7 from right | [1,2,3,5,7] |
| 6 | 9 | 10 | 9 from left | [1,2,3,5,7,9] |
| 7 | Exhausted | 10 | Copy remaining | [1,2,3,5,7,9,10] |

Each step consumes one element, and pointers never move backward. If the total length of both sequences is `m`, merge time is **O(m)**; in a buffer-based implementation, temporary memory for that merge is **O(m)**.

### Invariant Explaining Correctness

Right before writing the next element to the output:

- The written portion of the output is **ascending**.
- The written portion contains the exact smallest elements already taken from both source sequences.
- Both unconsumed tails in L and R remain ascending.
- **The smallest unwritten element** must be one of the two unused heads of L or R.

Thus choosing the smaller of the two unused heads is always right. Once one side is exhausted, the entire remaining part of the other side is already ordered and can be copied in order. After `m` insertions into the output, we obtain a sorted sequence preserving all elements.

The comparison relation must be consistent. If a Comparator produces conflicting results for the same pair of keys across calls, the assumption that "both halves are sorted in the same order" is no longer reliable.

## 3. Stability: Handling Equal Elements

A sorting algorithm is **stable** when for any two elements `p` and `q` with **equal comparison keys**, if `p` precedes `q` in the input, `p` still precedes `q` in the output.

Example `(score, student ID)` data:

~~~text
Before sorting:
(90,A) (70,B) (90,C) (70,D) (90,E)

Stably sorted ascending by score:
(70,B) (70,D) (90,A) (90,C) (90,E)
~~~

The order of B before D in the 70 group and A before C before E in the 90 group must be preserved.

**Key rule during merge:** when the keys of both heads are equal, **take the element from the left half first**. In Java, when calling `comparator.compare(left, right)`, the condition should be **≤ 0** to choose left. Arbitrarily using **< 0** and taking right on ties can invert equal-key pairs across the two halves, breaking stability.

Stability is proved by induction:

1. Sequences of 0 or 1 element are always stable.
2. Both halves are recursively sorted stably, so internal order of equal-key elements within each half is preserved.
3. If two equal-key elements reside in different halves, the left-half element originally appeared earlier in the source sequence; the rule **choose left on tie** preserves that order during merge.
4. Hence the overall result remains stable.

**Stability does not mean distinct elements keep their old positions.** It only preserves the *relative order among elements with equal keys*.

## 4. Top-Down Implementation: Half-Open Range `[from, to)`

A safe design uses the half-open interval **[from, to)**, inclusive of `from` and exclusive of `to`:

- Segment length is **to − from**.
- Left half **[from, mid)**.
- Right half **[mid, to)**.
- Merged region remains **[from, to)**.

The midpoint should be computed as **mid = from + (to − from) / 2**, avoiding integer overflow from `from + to` when indices are large.

Base case: **to − from ≤ 1**. For `n = 0`, no elements are accessed; for `n = 1`, nothing needs to be done. Every segment longer than 1 splits into two strictly shorter segments, so recursion terminates.

### Basic Pseudocode

~~~text
mergeSort(a, from, to):
    if to - from <= 1:
        return

    mid = from + (to - from) / 2

    mergeSort(a, from, mid)
    mergeSort(a, mid, to)
    mergeTwoSortedHalves(a, from, mid, to)
~~~

The merge step is valid only when **both subranges are already sorted**. Calling merge on unsorted ranges or with a wrong `mid` boundary can yield unsorted results.

### Using a Single Shared Auxiliary Array

A clean implementation allocates an auxiliary array of length `n` **once** at the outermost call, then reuses it across all merge steps. Allocating a new buffer array in every call creates unnecessary objects and increases allocation overhead.

In sequential recursion, merge calls do not execute concurrently, so they can safely reuse one shared buffer. If branches are parallelized, you must ensure each branch writes only to its own buffer slice or has safe memory isolation.

## 5. Java 17+: Runnable Program Preserving Stability

The following example is a standalone Java program sorting an `Integer` array and an `Entry` record array. The generic version applies to **object arrays** with a Comparator; in every merge step, when two keys are equal, the left-half element is always preferred.

The program includes a small optimization: after sorting both halves, if **the last element of the left half ≤ the first element of the right half**, the two halves are already globally ordered and the copy/merge step can be skipped. This optimization preserves stability.

~~~java
import java.util.Arrays;
import java.util.Comparator;

public class MergeSortDemo {

    record Entry(int score, String label) {}

    public static <T> void mergeSort(T[] array,
                                     Comparator<? super T> comparator) {
        if (array == null || comparator == null) {
            throw new IllegalArgumentException("array/comparator must not be null");
        }

        T[] aux = array.clone();
        sortRange(array, aux, 0, array.length, comparator);
    }

    private static <T> void sortRange(T[] array, T[] aux,
                                      int from, int to,
                                      Comparator<? super T> comparator) {
        if (to - from <= 1) {
            return;
        }

        int mid = from + (to - from) / 2;
        sortRange(array, aux, from, mid, comparator);
        sortRange(array, aux, mid, to, comparator);

        // Both halves are ascending and need no further merging.
        if (comparator.compare(array[mid - 1], array[mid]) <= 0) {
            return;
        }

        merge(array, aux, from, mid, to, comparator);
    }

    private static <T> void merge(T[] array, T[] aux,
                                  int from, int mid, int to,
                                  Comparator<? super T> comparator) {
        int i = from;
        int j = mid;

        for (int k = from; k < to; k++) {
            if (i == mid) {
                aux[k] = array[j++];
            } else if (j == to) {
                aux[k] = array[i++];
            } else if (comparator.compare(array[i], array[j]) <= 0) {
                // Choose left on tie to preserve stability.
                aux[k] = array[i++];
            } else {
                aux[k] = array[j++];
            }
        }

        System.arraycopy(aux, from, array, from, to - from);
    }

    public static void main(String[] args) {
        Integer[] numbers = {8, 3, 5, 2, 7, 4, 6, 1};
        mergeSort(numbers, Comparator.naturalOrder());
        System.out.println("Numbers: " + Arrays.toString(numbers));

        Entry[] records = {
                new Entry(90, "A"),
                new Entry(70, "B"),
                new Entry(90, "C"),
                new Entry(70, "D"),
                new Entry(90, "E")
        };
        mergeSort(records, Comparator.comparingInt(Entry::score));
        System.out.println("Stable: " + Arrays.toString(records));

        Integer[] empty = {};
        mergeSort(empty, Comparator.naturalOrder());
        System.out.println("Empty: " + Arrays.toString(empty));
    }
}
~~~

Save with exact filename **MergeSortDemo.java**, compile, and run with JDK 17 or later:

~~~bash
javac MergeSortDemo.java
java MergeSortDemo
~~~

Output:

~~~text
Numbers: [1, 2, 3, 4, 5, 6, 7, 8]
Stable: [Entry[score=70, label=B], Entry[score=70, label=D], Entry[score=90, label=A], Entry[score=90, label=C], Entry[score=90, label=E]]
Empty: []
~~~

**Code explanation:**

- **mergeSort** creates a clone as a buffer, then sorts the full range `[0, array.length)`.
- **sortRange** splits the range, sorts both halves first, then combines them. Both parts are processed sequentially so they do not overwrite each other's data.
- **comparator.compare(array[mid − 1], array[mid]) ≤ 0** indicates the largest value of the left half is no greater than the smallest value of the right half. Since each half is already ascending, concatenating them preserves order; no merge is needed.
- **merge** uses two pointers `i` and `j`. When one half is exhausted, elements are taken from the remaining half. While both have elements, **≤ 0** guarantees stability.
- **System.arraycopy** copies the exact slice `[from, to)` from `aux` back to `array`. Elements outside this slice are untouched by the merge step.
- Students B and D both have score 70, so the result keeps **B before D**; students A, C, E all have score 90 and keep **A before C before E**.
- The empty array is handled directly without calling the comparator or accessing out-of-bounds indices.

The input array is **mutated into sorted order**. This is in-place modification from an API perspective, yet **not an in-place algorithm in the sense of using O(1) auxiliary memory**, since it still requires an O(n) buffer.

## 6. Time Complexity Analysis

At any recursion level, the subranges have total length `n`. Merging each pair with two pointers gives a total merge cost across one level of **O(n)**.

Each split halves the size, so the recursion tree depth is **O(log n)**. There are roughly `log₂ n` merge levels, giving worst-case total time:

**O(n log n).**

When splitting into two nearly equal halves, the recurrence can be written as:

**T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + Θ(n)** when merging the full range, with `T(0), T(1) = Θ(1)`.

When `n` is a power of 2, the familiar form is **T(n) = 2T(n/2) + Θ(n)**, which solves to **Θ(n log n)**.

### Best, Average, and Worst

| Version | Best | Average | Worst |
| --- | --- | --- | --- |
| Top-down **always merging** two sorted halves | Θ(n log n) | Θ(n log n) | Θ(n log n) |
| Top-down **with boundary check to skip merge** like the Java code | Θ(n) on already ascending sequence | Typically O(n log n) | Θ(n log n) |

Why does the boundary-check version achieve **Θ(n)** when the sequence is already ascending? At every node in the recursion tree, the two halves are already ordered, so only a single comparison **array[mid−1] ≤ array[mid]** is needed to skip merging. The split tree has O(n) nodes, making total work Θ(n), even though there are still O(log n) call-depth levels.

This is an **optimization of a specific implementation**, not a mandatory property of every merge sort version. For arbitrary inputs, there is no guarantee merge steps will be skipped.

### Memory

In the version using a shared `aux` buffer:

- **Auxiliary array** holds `n` reference slots: **O(n)**.
- **Recursion stack** has depth **O(log n)**.
- Total auxiliary space remains **O(n)** for large `n`.

If the input contains heavy objects, `clone()` in the example creates only a **shallow copy of the reference array**, not deep copies of each object. Elements in both arrays point to the same objects; merging only reorders references.

Do not say merge sort always uses O(n) space in every model: there are more complex in-place merge algorithms, versions operating on linked lists, and variants for external memory. However, the **array-with-`aux` implementation** is the clean standard version and uses an O(n) buffer.

## 7. Bottom-Up Merge Sort: Iterative Version

Merge sort does not require recursion. In the **bottom-up** version, we start with sorted segments of length 1, then iteratively merge pairs of length 1 → 2 → 4 → 8 → ...

For each size `run = 1, 2, 4, ...`:

1. Process consecutive pairs of segments of length at most `run`.
2. Merge `[start, mid)` with `[mid, end)`, where **mid = min(start + run, n)** and **end = min(start + 2×run, n)**.
3. After one pass, sorted segments have length at most **2×run**.
4. Repeat until `run ≥ n`.

Conceptual pseudocode:

~~~text
run = 1
while run < n:
    start = 0
    while start < n:
        mid = min(start + run, n)
        end = min(start + 2*run, n)
        merge two sorted segments [start,mid), [mid,end)
        start = end
    run = 2*run
~~~

**Note when coding with very large ints:** doubling `run` or computing `start + 2*run` can overflow; use bounds-checked calculations or a wider integer type. When `[mid, end)` is empty, no merge is needed.

Bottom-up takes **O(n log n)** time and typically **O(n)** auxiliary space with a buffer array, without using a recursion stack. It extends naturally to merging **pre-existing sorted runs** or processing data in blocks.

## 8. Application: Counting Inversions in O(n log n)

An **inversion** of sequence `a` is a pair of indices `(i, j)` such that **i < j yet a[i] > a[j]**. This measures how far the sequence is from ascending order.

For example, **a = [4, 1, 3, 2]** has **4 inversions**:

- (4,1)
- (4,3)
- (4,2)
- (3,2)

Instead of checking all O(n²) pairs, we can add a counter inside merge sort:

- Recursively count inversions completely inside the left half.
- Recursively count inversions completely inside the right half.
- While merging, if **a[i] ≤ a[j]**, take the left element, creating no cross inversions.
- If **a[i] > a[j]**, take the right element `a[j]`. Because the left half is already ascending, all **mid − i** remaining left elements are greater than `a[j]`, adding **mid − i** cross inversions.

Summing the three counts produces the exact total in **O(n log n)**. When `n` is large, the maximum pair count `n(n−1)/2` can exceed **`int`**; use **`long`** or a type wide enough for the problem bounds.

This is an important application of the merge idea: **computing aggregate information as two halves are combined**, rather than only producing a sorted array.

## 9. When Is Merge Sort Advantageous?

| Criterion | Merge sort (array + aux) | Standard quicksort | Heapsort | Insertion sort |
| --- | --- | --- | --- | --- |
| Worst case | O(n log n) | O(n²) with bad pivots and no extra safeguard | O(n log n) | O(n²) |
| Common average | O(n log n) | O(n log n) | O(n log n) | O(n²) |
| Stable in standard version | **Yes**, if choosing left on tie | Usually **no** | Usually **no** | **Yes** when shifting strictly larger elements |
| Typical auxiliary memory | O(n) | O(log n) average for stack (implementation-dependent) | O(1) | O(1) |
| Key trait | Strong worst-case time, easy to merge runs, stable | Often efficient on arrays with good locality | No O(n) aux needed, guaranteed time | Good for small or nearly sorted segments |

The table describes **typical versions**. Real-world algorithms may use hybrids, randomized pivots, introsort, run optimizations, or library algorithms, so always inspect the actual implementation.

Merge sort is particularly useful when:

- **Stability is required:** after sorting by multiple keys, you want to preserve prior order among records sharing the new key.
- **An O(n log n) worst-case bound is needed** on general data.
- **Large external data (external merge sort):** split a file into RAM-sized chunks, sort each chunk, write runs to disk, then merge multiple runs sequentially using streams/heaps. Here I/O cost and block read/write counts dominate.
- **Data stored in linked lists:** lists can be split and nodes merged by relinking pointers; an O(n) auxiliary array as used for arrays is not necessary.
- **Divide-and-conquer problems with an ordered combine step:** counting inversions, certain statistical queries, or merging multiple sorted streams.

For a very small sequence, insertion sort can be simpler and faster due to merge sort's call and allocation overhead. If auxiliary memory is tightly constrained, O(n) aux may be a drawback.

### Merging Multiple Runs and External Sorting

When merging **two** sorted runs, two pointers suffice. When merging **k** sorted runs, you can use a **min-heap** holding the current head element of each run; repeatedly extract the smallest element and insert the next element from that run into the heap. For N total elements, comparison cost is typically **O(N log k)**.

If stability across multiple runs is required, you must define a tie-breaking rule on equal keys, such as preferring the lower original run index and then position within the run; otherwise stability across runs can be lost even if each run was stably sorted.

## 10. Java Has Built-In Sorting: Should You Write Your Own?

Java provides convenient APIs such as **Arrays.sort** and **List.sort**. In ordinary software, prefer library APIs when they satisfy requirements; writing your own merge sort is mainly for learning mechanics, applying specialized variants, or controlling the merge step.

Specifically:

- **Arrays.sort(Object[])** and **List.sort** are contracted to be **stable** for object elements under their comparator.
- For **primitive arrays** like `int[]`, there are no distinct-identity records sharing keys to observe stability in the usual way; do not rely on an assumption that library primitive sorts are stable.
- A library implementation may use hybrid algorithms such as TimSort or internal optimizations, so **do not claim every `Arrays.sort` call executes the exact merge sort code above**.
- When comparing objects, a Comparator should be consistent, transitive, and independent of state mutated during sorting.

In practice exercises, the custom implementation in Section 5 clearly illustrates stability via the **score** key and **label** tag.

## 11. Common Mistakes and How to Check

1. **Merging when both halves are not yet sorted.** Two pointers work only when each half is already ascending under the same Comparator.
2. **Mixing up `[from,mid)` and `[mid,to)` bounds.** Missing `mid` or going past `to` drops or corrupts elements.
3. **Picking the right half on equal keys.** Output may still be ascending, yet it is no longer **stable**.
4. **Copying only until one half runs out.** You must copy the entire remainder of the other half.
5. **Forgetting to copy `aux` back to `array`** or copying the wrong range. Higher recursion levels will see stale unsorted data.
6. **Allocating a new `aux` array inside every recursive call unnecessarily.** Increases allocation work and hurts efficiency.
7. **Confusing "mutates array directly" with an O(1)-auxiliary-memory algorithm.** The standard version uses O(n) aux.
8. **Claiming best case is always Θ(n log n).** True for versions that always merge, whereas versions checking the two boundaries can achieve Θ(n) on already sorted data.
9. **Computing `mid` as `(from + to)/2`.** Risks overflow when indices are large; use `from + (to−from)/2`.
10. **Broken or inconsistent Comparator.** Can invalidate the ordering assumption of both halves.
11. **Forgetting duplicate data or empty sequences.** Test `n = 0`, `n = 1`, and all-equal keys to check base cases and stability.
12. **Counting inversions in an `int` when `n` is large.** Total inversions can reach `n(n−1)/2`.
13. **Ignoring I/O costs when data exceeds RAM.** External merge sort must tune run size, buffers, and merge fan-in.
14. **Parallelizing with shared `aux` without partitioning write regions.** Two tasks writing to the same buffer region cause races; design disjoint regions.

### Minimum Test Suite

| Input Data | Expected Ascending Output | Test Objective |
| --- | --- | --- |
| [] | [] | Empty sequence |
| [5] | [5] | Single element |
| [1,2,3,4] | [1,2,3,4] | Already sorted, can skip merge |
| [4,3,2,1] | [1,2,3,4] | Reversed order |
| [3,1,3,1] | [1,1,3,3] | Duplicate keys |
| [-5,0,-2,8] | [-5,-2,0,8] | Negative and positive numbers |
| [(2,A),(1,B),(2,C)] | [(1,B),(2,A),(2,C)] | Stability with equal keys |
| [Integer.MAX_VALUE,Integer.MIN_VALUE] | [Integer.MIN_VALUE,Integer.MAX_VALUE] | Boundary values |

Besides checking ascending order, verify that **the input and output multisets are identical**, avoiding lost or duplicated elements in the merge step.

## 12. Self-Check

**Question 1.** When merging `[1,4,7]` and `[2,3,8]`, what is the result?  
**Answer:** `[1,2,3,4,7,8]`.

**Question 2.** Why does merge sort take O(n log n) time in the worst case?  
**Answer:** There are O(log n) halving levels; each level merges O(n) total elements, giving O(n log n) total.

**Question 3.** Given two records `(2,A)` in the left half and `(2,B)` in the right half, which must be taken first on equal keys to keep stability?  
**Answer:** Take **`(2,A)`** from the left first.

**Question 4.** Does an already ascending initial array make every merge sort achieve Θ(n)?  
**Answer:** No. Only versions that detect both halves are already ordered and skip merging, such as the Java code above, reach Θ(n) in this case; versions that always merge remain Θ(n log n).

**Question 5.** For `[4,1,3,2]`, how many inversions are there?  
**Answer:** 4: `(4,1)`, `(4,3)`, `(4,2)`, `(3,2)`.

**Question 6.** When data does not fit in RAM, how can the merge sort idea be applied?  
**Answer:** Sort memory-sized chunks into runs, then merge them sequentially or via k-way merge into an ordered output file.

## 13. Remember

**Merge sort = split in half + sort each half + merge two sorted halves.** The linear merge step works because both halves are ordered. Divide and conquer creates **O(log n)** levels, each performing **O(n)** total work, yielding **O(n log n)** worst case. To preserve **stability**, prefer the **left element when two keys are equal**. The clean array implementation uses **O(n)** auxiliary space; under special constraints consider bottom-up, linked-list merge, external merge, or an appropriate library algorithm.