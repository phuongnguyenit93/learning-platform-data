# Merging Sorted Sequences

> **Topic:** Computer Science Algorithms → Sequence Processing.  
> **Objectives:** Understand how to merge two or more **already sorted** sequences, prove correctness via invariants, preserve duplicates and stability when needed, choose an appropriate memory strategy, and implement solutions in Java 17+.

## 1. Problem and Input Preconditions

Given two sequences:

- `A` with `m` elements, sorted in **non-decreasing** order;
- `B` with `n` elements, also sorted in **non-decreasing** order according to the **same criterion**.

The task is to produce a sequence `C` of `m + n` elements such that:

1. `C` is sorted in non-decreasing order;
2. **every element of `A` and `B` appears in `C` with the exact same multiplicity** (*multiset preservation*);
3. if a **stable merge** is required, elements with equal keys preserve their original order according to the specified convention.

Example:

```text
A = [-4, 1, 1, 7]
B = [-3, 1, 6, 9]

C = [-4, -3, 1, 1, 1, 6, 7, 9]
```

This is the **merge** operation on sorted sequences. It differs from concatenating two sequences and sorting from scratch: by exploiting existing order, we achieve **O(m + n)** time instead of the **O((m + n) log(m + n))** typically required by general comparison sorting.

**Essential precondition:** each input sequence must be sorted by the same ordering relation. If one sequence is ascending and the other descending, or the two sequences are sorted by incompatible comparators, direct merging will not guarantee correctness.

### 1.1. Two Aspects of "Stability"

Within each source sequence, merging with ascending pointers always preserves the relative order of elements from **the same sequence**. If we view the original data as concatenating `A` followed by `B`, to preserve stability **across the two sequences** as well when keys are equal, we prefer elements from `A` on ties:

```text
If A[i] <= B[j] then take A[i]; otherwise take B[j].
```

Example with records keyed by `time`:

```text
A = [(2,A1), (2,A2), (5,A3)]
B = [(2,B1), (4,B2)]

Stable merge by time:
[(2,A1), (2,A2), (2,B1), (4,B2), (5,A3)]
```

Using `A[i] < B[j]` instead favors `B` on ties. The result is still **sorted** and **has all elements**, yet it is not stable with respect to the `A`-before-`B` concatenation convention. If a problem has a secondary tie-breaker, such as timestamp then ID, explicitly document the comparator and tie-breaking rule.

## 2. Merging Two Sequences with Two Pointers

Let:

- `i`: index of the first untaken element in `A`;
- `j`: index of the first untaken element in `B`;
- `k`: next index to write into `C`.

Since both sequences are already sorted, the smallest remaining element in `A` is `A[i]`, and the smallest remaining element in `B` is `B[j]`. The smallest element of the **union of both remaining parts** must be one of these two heads. Thus we simply compare the two values, take the smaller one, and advance its corresponding pointer.

**Pseudocode:**

```text
i = j = k = 0
while i < m AND j < n:
    if A[i] <= B[j]:       // Favor A on ties for stable merge
        C[k] = A[i]
        i++
    else:
        C[k] = B[j]
        j++
    k++

while i < m:               // B is exhausted
    C[k++] = A[i++]

while j < n:               // A is exhausted
    C[k++] = B[j++]

return C
```

Step-by-step trace:

| Step | Remaining head of `A` | Remaining head of `B` | Chosen element | Result prefix |
|---|---:|---:|---|---|
| 1 | -4 | -3 | -4 from A | `[-4]` |
| 2 | 1 | -3 | -3 from B | `[-4,-3]` |
| 3 | 1 | 1 | 1 from A | `[-4,-3,1]` |
| 4 | 1 | 1 | 1 from A | `[-4,-3,1,1]` |
| 5 | 7 | 1 | 1 from B | `[-4,-3,1,1,1]` |
| 6 | 7 | 6 | 6 from B | `[-4,-3,1,1,1,6]` |
| 7 | 7 | 9 | 7 from A | `[-4,-3,1,1,1,6,7]` |
| 8 | A empty | 9 | Copy remainder | `[-4,-3,1,1,1,6,7,9]` |

Key insight: **there is no need to scan for the minimum across both entire sequences** at each step; the two current heads suffice because all trailing elements are no smaller than their respective head.

### 2.1. Java 17 Example: Two Integer Arrays

Save as **MergeTwoSortedArrays.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class MergeTwoSortedArrays {
    // Precondition: a, b are sorted in non-decreasing order.
    static int[] merge(int[] a, int[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.length > Integer.MAX_VALUE - b.length) {
            throw new IllegalArgumentException("Output array too large");
        }

        int[] result = new int[a.length + b.length];
        int i = 0;
        int j = 0;
        int k = 0;

        while (i < a.length && j < b.length) {
            if (a[i] <= b[j]) {
                result[k++] = a[i++];
            } else {
                result[k++] = b[j++];
            }
        }
        while (i < a.length) {
            result[k++] = a[i++];
        }
        while (j < b.length) {
            result[k++] = b[j++];
        }
        return result;
    }

    public static void main(String[] args) {
        int[] a = {-4, 1, 1, 7};
        int[] b = {-3, 1, 6, 9};

        System.out.println(Arrays.toString(merge(a, b)));
        System.out.println(Arrays.toString(merge(new int[0],
                                                 new int[]{2, 2})));
        System.out.println(Arrays.toString(merge(new int[0],
                                                 new int[0])));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MergeTwoSortedArrays.java
java MergeTwoSortedArrays
```

Stdout:

```text
[-4, -3, 1, 1, 1, 6, 7, 9]
[2, 2]
[]
```

The method **does not modify** `a` or `b`. The output array is allocated with exact size `m + n`. Both arrays empty, one array empty, negative elements, and duplicate elements are all handled. The length-sum check prevents `int` overflow when adding two `int` lengths, though in practice JVM memory or array-size limits may be hit before that point.

### 2.2. Proof via Loop Invariants

Let `C[0..k)` be the written result prefix. At the start of each main loop iteration, maintain three invariants:

1. `C[0..k)` contains **exactly** the consumed elements: `A[0..i)` and `B[0..j)` (with multiplicities); `k = i + j` always holds.
2. `C[0..k)` is sorted in non-decreasing order.
3. If the prefix is non-empty, every unconsumed element in both sequences is greater than or equal to the last element of the prefix.

**Initialization:** `i = j = k = 0`. Prefix is empty, nothing consumed; every clause holds.

**Maintenance:** while both sequences have elements left, `A[i]` and `B[j]` are the smallest elements of the two remaining tails. Picking the smaller ensures the appended element is no smaller than the last element of the prefix, without dropping or duplicating any element. Exactly one source pointer and `k` increment by `1`. The invariants continue to hold.

**Main loop termination:** at least one sequence is exhausted. The remaining sequence is sorted, and all its remaining values are no smaller than the written prefix, so copying the entire tail preserves all three properties. Upon completion, `k = m + n`, so the result is both sorted and preserves the exact input multiset.

**Termination:** the total number of unconsumed elements `(m - i) + (n - j)` decreases by `1` on each write; starting as a non-negative integer, it eventually reaches `0`. The tail-copying loops also advance their pointers to finite bounds.

**Stability:** when two elements have equal keys, `<=` selects `A` before `B`; relative order within each source is never inverted because pointers only advance. Thus the result is stable under the convention placing `A` elements before `B` on ties.

### 2.3. Complexity and Optimality Limits

- **Time:** `O(m + n)`. Each element is written **exactly once**, and each step advances one pointer. When both sequences are non-empty, the main loop performs at most `m + n - 1` key comparisons.
- **Auxiliary space:** `O(m + n)` if allocating an independent output array; index variables outside the array are `O(1)`.
- **Output lower bound:** if a **new array of size `m + n` must be created**, writing the elements alone requires `Ω(m + n)` operations. Hence `O(m + n)` time is asymptotically optimal in this model.
- **If output is a stream/iterator:** elements can be emitted one by one without storing the whole output, keeping only the two current unconsumed heads and reader states, achieving **O(1)** working memory excluding I/O buffers.
- **If both arrays are already in RAM:** never say "merge always uses O(1) space" while allocating a `result` of length `m + n`; distinguish output space from extra working space.

Do not use `Arrays.sort(concat)` as a "merge" step; re-sorting ignores the pre-existing order and usually incurs higher cost. `Arrays.sort` is for when inputs are **unsorted**—a different problem.

## 3. Stable Merging of Records with Equal Keys

With plain integers, two `1`s look identical, making stability bugs hard to spot. With records carrying both keys and distinct labels, we can verify ordering when multiple records share the same key.

Save as **StableRecordMerge.java**:

```java
import java.util.Arrays;

public class StableRecordMerge {
    record Event(int time, String id) {
        @Override
        public String toString() {
            return time + ":" + id;
        }
    }

    // Both arrays are sorted non-decreasingly by Event.time().
    static Event[] merge(Event[] a, Event[] b) {
        Event[] result = new Event[a.length + b.length];
        int i = 0;
        int j = 0;
        int k = 0;

        while (i < a.length && j < b.length) {
            // On equal time, Event from a is taken first.
            if (a[i].time() <= b[j].time()) {
                result[k++] = a[i++];
            } else {
                result[k++] = b[j++];
            }
        }
        while (i < a.length) {
            result[k++] = a[i++];
        }
        while (j < b.length) {
            result[k++] = b[j++];
        }
        return result;
    }

    public static void main(String[] args) {
        Event[] a = {
            new Event(1, "A1"),
            new Event(2, "A2"),
            new Event(2, "A3"),
            new Event(4, "A4")
        };
        Event[] b = {
            new Event(1, "B1"),
            new Event(2, "B2"),
            new Event(3, "B3")
        };

        System.out.println(Arrays.toString(merge(a, b)));
    }
}
```

Run:

```bash
javac -encoding UTF-8 StableRecordMerge.java
java StableRecordMerge
```

Stdout:

```text
[1:A1, 1:B1, 2:A2, 2:A3, 2:B2, 3:B3, 4:A4]
```

At key `2`, `A2` and `A3` keep their relative order and both precede `B2`. Changing `<=` to `<` lets `B` records with equal keys appear before corresponding `A` records, breaking stability relative to concatenating `A` then `B`.

**For generic types:** replace integer comparison with a consistent, transitive `Comparator<? super T>`. For stability, use `comparator.compare(a[i], b[j]) <= 0`. Do not write `a.time() - b.time() <= 0` for arbitrary integers because subtraction can overflow and invert the comparison.

If **descending** sorted output is desired, both inputs must already be descending, and head selection must choose the **larger** element (e.g., `>=` for numbers), or use a descending comparator consistently throughout. Changing only the comparison inside `merge` without updating the precondition is wrong.

## 4. Merging Into the First Array: Working from Back to Front

Sometimes array `A` already has trailing empty capacity reserved to hold both sequences. Example:

```text
first  = [1, 3, 5, _, _, _]   m = 3, capacity 6
second = [2, 5, 6]            n = 3

Result needed directly inside first:
[1, 2, 3, 5, 5, 6]
```

Merging from the **front of the first array** into itself can overwrite unread elements of `A`. The effective approach works **backward from right to left**:

- `i = m - 1`: last valid element of `A`;
- `j = n - 1`: last element of `B`;
- `k = m + n - 1`: last destination slot of `A`.

At each step pick the **larger element** to place into `first[k]`, then step its pointer backward. On ties, place the element from **`B`** into the later slot to preserve `A`-before-`B` order in the final result.

### 4.1. Java 17 Example: Merging into Reserved Capacity

Save as **MergeIntoFirst.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class MergeIntoFirst {
    // first has exactly m valid leading elements and n trailing empty slots.
    // second has n elements, as an independent array.
    static void mergeIntoFirst(int[] first, int m, int[] second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
        if (m < 0 || m > first.length
                || first.length - m != second.length) {
            throw new IllegalArgumentException("Invalid capacity or m");
        }

        int i = m - 1;
        int j = second.length - 1;
        int k = first.length - 1;

        // If second is exhausted, remaining elements of first are already in place.
        while (j >= 0) {
            if (i >= 0 && first[i] > second[j]) {
                first[k--] = first[i--];
            } else {
                first[k--] = second[j--];
            }
        }
    }

    public static void main(String[] args) {
        int[] first = {1, 3, 5, 0, 0, 0};
        int[] second = {2, 5, 6};
        mergeIntoFirst(first, 3, second);
        System.out.println(Arrays.toString(first));

        int[] emptyPrefix = {0, 0};
        mergeIntoFirst(emptyPrefix, 0, new int[]{-2, 7});
        System.out.println(Arrays.toString(emptyPrefix));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MergeIntoFirst.java
java MergeIntoFirst
```

Stdout:

```text
[1, 2, 3, 5, 5, 6]
[-2, 7]
```

**Why are unread elements never overwritten?** While elements remain in `B` (`j >= 0`), the write index satisfies `k = i + j + 1`, so `k > i`. Every write into `first[k]` sits strictly after all unprocessed original elements of `A`. Once `B` is exhausted, remaining elements of `A` are already in their final positions, so we can stop.

**Reverse invariant:** suffix `first[k + 1 .. m + n)` holds the exact **largest selected elements** of the two sequences in non-decreasing order at the destination end. Unprocessed elements remain in `first[0..i]` and `second[0..j]`. Picking the larger of the two tails maintains the invariant; on equal keys, placing `B` after `A` preserves stability under the `A`-before-`B` convention.

**Cost:** `O(m + n)` time, **O(1)** auxiliary space because it reuses pre-allocated destination slots. The method **mutates** `first`. Both sequences must be sorted; `second` must be an array independent of `first` so it is not unintentionally overwritten.

The reserved trailing slots of `first` do not have to contain `0`; they are **not input data**. The example uses `0` only because Java default-initializes integer arrays to `0`.

**If the first source array has no trailing buffer:** this method cannot be used as-is without allocating extra space or shifting data. True zero-buffer in-place merge algorithms exist but are far more complex; `O(m + n)` time with an output buffer is usually simpler and more reliable.

## 5. Merging `k` Sorted Sequences

Given `k` sequences with `N` total elements, two basic approaches exist:

1. **Sequential pairwise merge:** merge sequences 1 and 2, then merge that result with sequence 3, and so on. Simple, yet can take `O(kN)` operations in the worst case because elements in the accumulated result are copied repeatedly.
2. **Balanced merge or priority queue:** uses structure to reduce how many times each element is inspected, typically achieving `O(N log k)` for `k >= 2`.

### 5.1. `k`-Way Merge with a Min-Heap

Keep **at most one unconsumed head element from each sequence** inside a min-heap. Each heap entry holds a value and its source index.

Procedure:

1. Insert the first element of every **non-empty** sequence into the heap.
2. Extract the smallest element from the heap and write it to the output.
3. From that same source sequence, insert its **next element** into the heap if one remains.
4. Repeat until the heap is empty.

Because every sequence is sorted, its smallest unconsumed element is always its current head. The min-heap holds all such heads, so the extracted element is the minimum **across all remaining sequences**.

To make the result stable with respect to concatenating `sequence 0`, `sequence 1`, ..., `sequence k - 1`, break **equal value** ties using the smaller source index as secondary key. Within each source, the next element is inserted only after extracting the previous one, so internal source order is preserved.

### 5.2. Java 17: Merging Multiple Sequences Using a Heap and Iterators

Save as **KWayMergeDemo.java**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;
import java.util.PriorityQueue;

public class KWayMergeDemo {
    record Head(int value, int source) {}

    static List<Integer> merge(List<List<Integer>> streams) {
        // Heap prioritizes smaller value, then smaller source index.
        PriorityQueue<Head> heap = new PriorityQueue<>(
            Comparator.comparingInt(Head::value)
                      .thenComparingInt(Head::source)
        );

        List<Iterator<Integer>> iterators = new ArrayList<>();
        int source = 0;
        for (List<Integer> stream : streams) {
            Iterator<Integer> iterator = stream.iterator();
            iterators.add(iterator);
            if (iterator.hasNext()) {
                heap.add(new Head(iterator.next(), source));
            }
            source++;
        }

        List<Integer> result = new ArrayList<>();
        while (!heap.isEmpty()) {
            Head head = heap.remove();
            result.add(head.value());

            Iterator<Integer> from = iterators.get(head.source());
            if (from.hasNext()) {
                heap.add(new Head(from.next(), head.source()));
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<List<Integer>> streams = List.of(
            List.of(1, 4, 9),
            List.of(1, 3, 10),
            List.of(),
            List.of(2, 6)
        );
        System.out.println("Merged: " + merge(streams));
    }
}
```

Run:

```bash
javac -encoding UTF-8 KWayMergeDemo.java
java KWayMergeDemo
```

Stdout:

```text
Merged: [1, 1, 2, 3, 4, 6, 9, 10]
```

**Assumptions:** every source list is sorted non-decreasingly with no `null` elements; source lists are not concurrently modified during iteration. Using `Iterator` traverses both `ArrayList` and `LinkedList` efficiently without repeated `get(i)` calls on linked lists.

**Correctness:** before each heap extraction, the heap contains **exactly one unconsumed head element** from each non-exhausted source. The heap minimum equals the minimum across all unconsumed data, so appending it preserves sorted order. Replacing it with the next head from that same source re-establishes the invariant. Every source element is inserted into and removed from the heap once; when the heap empties, all elements have been written.

**Cost:** the heap holds at most `k` elements. For `k >= 2`, each `remove`/`add` takes `O(log k)`, totaling `O(k + N log k)` including initialization and scanning the source list headers. Working memory is **O(k)** for the heap and iterators, excluding **O(N)** to hold the output list. For `k = 0`, the result is empty; for `k = 1`, a simple scan over the single sequence takes `O(N)`. Streaming elements directly to output rather than appending to `result` avoids the `O(N)` output memory.

**Note on real streams:** the example stores `List<Integer>` in RAM for easy execution. For data read from files or APIs, replace `Iterator` with buffered readers holding each source's current element and write directly to the destination. Working memory then depends on the buffer sizes of the `k` sources rather than holding all `N` elements in RAM.

### 5.3. Divide-and-Conquer `k`-Way Merge

Another option splits the `k` sequences into two halves, recursively merges each half, and merges the two results using two pointers. Visualizing a balanced merge tree:

```text
Seq 0 ──┐
        ├─ merge ──┐
Seq 1 ──┘          │
                   ├─ merge ── result
Seq 2 ──┐          │
        ├─ merge ──┘
Seq 3 ──┘
```

At each level of the balanced tree, each element participates in at most one merge. With `O(log k)` levels, time is `O(N log k)` for `k >= 2`. This suits **batch processing** and easily reuses an existing two-way merge. A heap suits **multi-source streaming** since it only tracks one head per source.

**Sequential pairwise merging does not always cost exactly `kN`:** that is a typical worst-case bound; when sequence lengths are heavily skewed or many sequences are empty, actual cost differs. Count the total elements read/written per pass.

## 6. How Merging Differs from Union, Intersection, and Difference of Sorted Sets

Two pointers also serve many other sorted-sequence operations, but **output semantics differ**.

| Problem | Handling when `A[i] == B[j]` | Keeps duplicate values? |
|---|---|---|
| **Merge two sequences** | Pick one source; the other source will be picked in a later step | **Yes**, keeps every occurrence |
| **Set union** | Emit the value once, skip duplicates from both sides | No, once per value |
| **Set intersection** | Emit the common value once, skip duplicates | No, only common values |
| **Set difference `A \ B`** | Skip value from `A` if it also appears in `B` | No, only values in `A` and not in `B` |
| **Multiset intersection** | Emit `min(countA, countB)` times | Yes, up to the minimum count |

Example:

```text
A = [1, 1, 2, 5, 5]
B = [1, 3, 5, 5, 7]

Merge (keep all):   [1, 1, 1, 2, 3, 5, 5, 5, 5, 7]
Set union:          [1, 2, 3, 5, 7]
Set intersection:   [1, 5]
Set difference A\B: [2]
Multiset intersect: [1, 5, 5]
```

For deduplicating set operations, the two pointers must **skip the entire run of equal values** after processing each value; advancing `i` and `j` only once each can leave duplicates or miss items. For pure merging, **never automatically skip duplicates**, as that alters the data.

### 6.1. Two-Pointer Pattern for Set Intersection (No Duplicates)

The snippet below is an **illustration** inside a method (not a standalone Java program):

```java
List<Integer> result = new ArrayList<>();
int i = 0, j = 0;

while (i < a.length && j < b.length) {
    int x = a[i], y = b[j];
    if (x < y) {
        while (i < a.length && a[i] == x) i++;
    } else if (x > y) {
        while (j < b.length && b[j] == y) j++;
    } else {
        result.add(x);
        while (i < a.length && a[i] == x) i++;
        while (j < b.length && b[j] == y) j++;
    }
}
```

Assume `a` and `b` are sorted non-decreasingly. Each pointer only advances, never retreats, so time remains `O(m + n)`. This snippet uses `java.util.List`, `java.util.ArrayList`, and two arrays `int[] a`, `int[] b` declared in an enclosing scope.

## 7. Connections to Merge Sort, Linked Lists, and Large Data

### 7.1. Merge Sort Relies on Merging

**Merge sort** splits an array into two halves, recursively sorts both halves, and calls merge on **two sorted segments**. With an `O(n)` merge step, the typical recurrence is:

`T(n) = T(floor(n/2)) + T(ceil(n/2)) + O(n)`

which yields `O(n log n)` time. Each recursive call must return proper sorted order; if one half is unsorted, merging cannot guarantee the combined segment is sorted.

One way to prove merge sort is by induction on length: empty/single-element segments are sorted; assuming both halves are correctly sorted, the merge algorithm (proved independently) produces a sorted segment preserving all elements. Picking from the left half on equal keys makes merge sort **stable** when every merge step follows that rule.

### 7.2. Merging Two Sorted Linked Lists

For two sorted singly linked lists, the two-pointer algorithm still holds. Instead of an output array, we can re-link nodes using a **dummy head** and a `tail` pointer.

- Compare the values of the two unconsumed head nodes; attach the smaller node to `tail.next`.
- Advance the pointer in the chosen source list, then advance `tail`.
- Once one list is exhausted, attach the entire remaining chain.

Verify that the two lists are **disjoint in node identity**, contain no cycles, and allow **mutating links**. Under those conditions, time is `O(m + n)` and auxiliary space is `O(1)` beyond existing nodes. If both source lists must remain unchanged, allocate new result nodes or use immutable nodes; you cannot simultaneously rewire source nodes and promise immutable sources.

**Do not call `list.get(i)` repeatedly on `LinkedList`:** each indexed lookup can traverse many nodes. Two iterators or two node pointers preserve linear time.

### 7.3. Merging Sorted Files or Streams (*External Merge*)

When data does not fit in RAM, keep a **read buffer** per file and a **write buffer** for output. Merging two files only looks at the pending head element from each source, picks the smaller one, and reads the next item from that source. Loading all data into RAM is unnecessary.

With multiple files, a min-heap holds the current record from each file. This forms the basis of **external merge sort**, where data is first split into sorted *runs* and then merged in one or more passes.

When reading/writing in blocks of `B` elements, sequential two-file merging alone uses roughly `O(N / B)` block I/Os in an ideal model, aside from file open/close and buffer allocation overhead. Merging `k` files in one pass requires enough RAM for all input and output buffers; if `k` is too large, multiple passes are required. Also specify the **sort key**, duplicate handling, and source tie-breaking order when stability is required.

Applications: combining timestamp-sorted logs, merging external sort runs, unifying event streams, building a sorted list from multiple partitions, or the `merge` join step in database queries when two inputs share sorted keys.

**Distinction from "merging intervals":** the *merge overlapping intervals* problem sorts intervals by start point and fuses overlapping intervals together. Despite sharing the word *merge*, its semantics differ from preserving all elements of sorted sequences.

## 8. Common Implementation Mistakes

### 8.1. Wrong Stopping Condition or Dropping Tails

Stopping as soon as one source empties **without copying the remainder** of the other source loses data. Handle both tail-copying loops; typically at most one of them executes.

### 8.2. Advancing the Wrong Pointer

After taking from `A`, increment only `i`; after taking from `B`, increment only `j`. `k` always increments once per element written. Mistakenly advancing both `i` and `j` drops data; forgetting to advance causes an infinite loop.

### 8.3. Failing to Maintain the Same Comparator

Both sources must be sorted in the **same direction** matching the merge selection rule. If `A` ascends and `B` descends while using `<=`, the invariant "each head is the smallest remaining element" fails.

### 8.4. Unintentionally Dropping Duplicates

Standard merging preserves **every occurrence**, unlike set union. If the inputs contain four `5`s combined, the merged output must also contain four `5`s.

### 8.5. Losing Stability on Equal Keys

For records, using `<` instead of `<=` alters the relative order of records across sources when keys tie. If stability is required, keep the source-priority convention consistent.

### 8.6. Overwriting Unread Elements in In-Place Merge

If `A` holds `m` real elements and `n` reserved trailing slots, merge **from the back**, or use a sufficiently large buffer. Merging from the front directly into the same array overwrites unread elements of `A`.

### 8.7. Confusing Reserved Slots with Data

`first = [1, 3, 5, 0, 0, 0]` with `m = 3` means only the first three elements belong to `A`. The three trailing `0`s are **free space**, not real data values. The valid size `m` is part of the input.

### 8.8. Comparing via Subtraction and Risking Overflow

Never write `return a - b` when implementing a comparator for arbitrary integers. Near `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, subtraction can overflow and flip the comparison. Use `Integer.compare(a, b)` or `Comparator.comparingInt(...)`.

### 8.9. Confusing Heap Space with Output Space

`k`-way merge uses `O(k)` heap working memory, **but** storing everything in an `ArrayList` still requires `O(N)` output space. Calling `get(index)` per element on `LinkedList` inputs destroys linear/log-linear time; use iterators or node pointers.

### 8.10. Assuming Sorted Input Without Documenting the Contract

Sample methods assume sorted inputs; they skip verifying sortedness to avoid an extra scan. In public APIs, document the precondition or validate it if safety outweighs scan cost.

## 9. Purposeful Test Suite

The cases below expose boundary and semantic bugs:

| `A` | `B` | Expected merge result | What it tests |
|---|---|---|---|
| `[]` | `[]` | `[]` | Both sources empty |
| `[]` | `[2, 2]` | `[2, 2]` | One source empty; keep duplicates |
| `[1]` | `[]` | `[1]` | Copying tail of `A` |
| `[1, 2]` | `[3, 4]` | `[1, 2, 3, 4]` | Disjoint ranges |
| `[3, 4]` | `[1, 2]` | `[1, 2, 3, 4]` | `B` entirely smaller than `A` |
| `[-4, -1, 8]` | `[-2, 0]` | `[-4, -2, -1, 0, 8]` | Negative and positive numbers |
| `[1, 1, 3]` | `[1, 2, 3]` | `[1, 1, 1, 2, 3, 3]` | Preserving duplicate counts |
| `[5, 5]` | `[5, 5]` | `[5, 5, 5, 5]` | All keys equal |
| `[1, 7]` | `[2, 3, 4, 5, 6]` | `[1, 2, 3, 4, 5, 6, 7]` | Skewed sizes |

For labeled records, verify **label ordering** on equal keys, because integer-array tests cannot catch instability.

You can build a **test oracle** by concatenating both arrays, sorting a copy, and comparing with the merge output. The oracle is not optimal in complexity, yet it is great for catching bugs in new implementations across small/random inputs. Also check total element count and frequency of each value.

**Invariants you can automatically assert on the result:**

- `result.length == a.length + b.length`.
- For every index `t > 0`, `result[t - 1] <= result[t]`.
- `count(result, x) == count(a, x) + count(b, x)` for each value `x`.
- For records, the list of IDs from any single source appears in its original order.
- Under the `A`-before-`B` convention, when keys tie across sources, `A`'s record precedes `B`'s record.

These checks catch implementation bugs, while the invariant proof in Section 2 gives a general guarantee whenever preconditions hold.

## 10. Practice Exercises

### Exercise 1: Descending Merge

Given `A = [9, 7, 1]` and `B = [8, 6, 1]`, both sorted descending, adjust the comparison rule and state the result.

**Answer:** pick the **larger** element from the two heads, favoring `A` on ties (`>=`). Result: `[9, 8, 7, 6, 1, 1]`. Using `<=` from the ascending version will not guarantee descending order.

### Exercise 2: Stability Check

Given `A = [(2, A1), (2, A2)]`, `B = [(2, B1)]`, which rule produces a stable result matching concatenating `A` then `B`?

**Answer:** on equal keys, pick from `A` (`<=` when comparing keys). Result: `[(2, A1), (2, A2), (2, B1)]`. Picking `B` on ties violates this requirement.

### Exercise 3: Array with Trailing Buffer

Given `first = [2, 4, 9, 0, 0]`, `m = 3`, `second = [1, 10]`, what does proper in-place merging produce?

**Answer:** `[1, 2, 4, 9, 10]`. Use three backward pointers at the end to avoid overwriting unread values of `A`.

### Exercise 4: Many Sequences

There are `k = 100` sorted sequences totaling `N = 1,000,000` elements. If you only need to stream them out in order, what should you consider?

**Hint:** a min-heap holding the head of each source costs roughly `O(N log k)` time and `O(k)` working memory plus buffers. There is no need to store all one million elements in a single result array if output can be streamed directly.

### Exercise 5: Common Elements Only

Given `A = [1, 1, 2, 5, 5]`, `B = [1, 3, 5, 5, 7]`. If a problem asks for the **intersection of the two sets of distinct values**, what is the result? How does it differ from merging?

**Answer:** set intersection is `[1, 5]`; full merge is `[1, 1, 1, 2, 3, 5, 5, 5, 5, 7]`. Set intersection uses two pointers while skipping duplicates and emitting only values present in both sequences.

## 11. Workflow for Choosing the Right Variant

1. **Are inputs genuinely sorted?** Same direction, same comparator, same handling of `null` and duplicate keys?
2. **Does the problem keep every record or only distinct values?** Standard merge keeps **every** occurrence.
3. **Is stability required?** If so, specify the tie-breaking source priority and preserve internal source order.
4. **How many sequences?** Two sequences → two pointers. Many sequences → heap or balanced merge.
5. **Where does the output go?** New array (`O(m + n)` output space); first array with buffer → reverse merge (`O(1)` auxiliary space); stream → emit incrementally.
6. **What data representation?** Arrays have `O(1)` indexed access; linked lists/streams suit iterators or node pointers.
7. **System limits:** check output length, data sums, JVM memory, and I/O if merging large files.
8. **Proof and tests:** prefix invariant (or suffix invariant for reverse merge), consuming all elements, tail exhaustion, ties, and edge cases.

**Key takeaway:** merging sorted sequences leverages one strong observation: **the smallest unconsumed element of each sequence always sits at the front of its unprocessed part**. Two pointers suffice for two sources; a min-heap or merge tree scales to many sources. Correctness requires simultaneously **sorted order**, **multiset preservation**, and **stability when specified**.
