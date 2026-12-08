# Insertion Sort

> **Topic:** Computer Science Algorithms → Comparison Sorting.  
> **Goal:** Understand how insertion sort works, trace it step by step, prove correctness and stability, analyze time/space in each case, and know when to use insertion sort or its variants in Java 17+.

## 1. What Is Insertion Sort?

**Insertion sort** is a comparison sorting algorithm that builds a **sorted prefix** of the sequence. On each pass, the algorithm takes the next element, finds its appropriate spot in the sorted prefix, shifts larger elements to the right, and **inserts** that element into the gap.

Think of sorting playing cards in your hand: keep the cards on the left sorted; pick up a new card, scan back past larger cards, and place it in the right spot.

Suppose we need to sort an array in **non-decreasing** order:

```text
Initial: [5, 2, 4, 6, 1, 3]
          ^
          Prefix [5] is already sorted.

Take 2:  [2, 5, 4, 6, 1, 3]
Take 4:  [2, 4, 5, 6, 1, 3]
Take 6:  [2, 4, 5, 6, 1, 3]
Take 1:  [1, 2, 4, 5, 6, 3]
Take 3:  [1, 2, 3, 4, 5, 6]
```

In each line, the processed prefix grows by one element. On the last line, the processed segment is the entire array.

**Input precondition:** insertion sort does not require the array to be ordered beforehand. The requirement is that elements have a **consistent comparison relation**: for integers, use `<` or `>`; for objects, use a `Comparator` defining a valid ordering.

**A correct result** requires two properties: (1) the array is sorted in the requested order; (2) the array contains the exact original **multiset** of elements, including duplicates. If *stability* is also required, the algorithm must preserve the relative order of elements with equal keys.

## 2. Standard Algorithm: Insertion by Shifting Elements

Let `a` be an array of length `n`. After processing positions `0` through `i-1`, the segment `a[0..i)` is already sorted.

At step `i`:

1. Save `key = a[i]` to avoid losing its value while shifting.
2. Starting from index `j = i-1`, compare `a[j]` with `key`.
3. While `a[j] > key`, shift `a[j]` to position `j+1`, then decrement `j`.
4. When `j < 0` or `a[j] <= key`, stop and write `key` into `a[j+1]`.
5. The segment `a[0..i+1)` is now sorted; proceed to `i+1`.

**Pseudocode:**

```text
INSERTION-SORT(a):
    for i = 1 to a.length - 1:
        key = a[i]
        j = i - 1
        while j >= 0 AND a[j] > key:
            a[j + 1] = a[j]
            j = j - 1
        a[j + 1] = key
```

The condition `a[j] > key` is an essential detail:

- `>`: shifts only elements **strictly greater than** `key`; elements **equal** to `key` remain ahead of it, so the standard version is **stable**.
- `>=`: shifts equal elements too; the data still ends up ordered, yet it can **reverse the order of equal-key records**, making the algorithm unstable.

In Java, write `j >= 0 && a[j] > key` in **this exact order** so short-circuiting `&&` prevents accessing `a[-1]`.

### 2.1. Java 17: Complete Implementation for `int[]`

Save as **InsertionSortDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class InsertionSortDemo {
    static void insertionSort(int[] a) {
        Objects.requireNonNull(a, "a");

        for (int i = 1; i < a.length; i++) {
            int key = a[i];
            int j = i - 1;

            while (j >= 0 && a[j] > key) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = key;
        }
    }

    public static void main(String[] args) {
        int[] values = {5, 2, 4, 6, 1, 3};
        insertionSort(values);
        System.out.println("Sorted: " + Arrays.toString(values));

        int[] duplicates = {3, 1, 3, -2, 1};
        insertionSort(duplicates);
        System.out.println("Duplicates: " + Arrays.toString(duplicates));

        int[] empty = {};
        insertionSort(empty);
        System.out.println("Empty: " + Arrays.toString(empty));
    }
}
```

Run from the directory containing the file:

```bash
javac -encoding UTF-8 InsertionSortDemo.java
java InsertionSortDemo
```

Stdout:

```text
Sorted: [1, 2, 3, 4, 5, 6]
Duplicates: [-2, 1, 1, 3, 3]
Empty: []
```

The method **modifies the input array directly**, without creating another result array. `Objects.requireNonNull` rejects `null`; empty and single-element arrays are handled naturally because the `for` loop does not execute.

### 2.2. Tracing a Specific Insertion Pass

Suppose before pass `i=4` in the example above:

```text
Array: [2, 4, 5, 6, 1, 3]
        └── prefix ─┘  key=1
```

We hold `key=1`, then execute:

```text
j=3: a[3]=6 > 1  → shift 6 to position 4
       [2, 4, 5, 6, 6, 3]
j=2: a[2]=5 > 1  → shift 5 to position 3
       [2, 4, 5, 5, 6, 3]
j=1: a[1]=4 > 1  → shift 4 to position 2
       [2, 4, 4, 5, 6, 3]
j=0: a[0]=2 > 1  → shift 2 to position 1
       [2, 2, 4, 5, 6, 3]
j=-1: stop, write key at a[0]
       [1, 2, 4, 5, 6, 3]
```

During shifting, the array temporarily holds a **duplicate** of a value, since `key` was saved separately. Only writing `key` into the opened slot completes the pass and restores the original multiset. Do not treat mid-`while`-loop states as the final sorted result.

## 3. Proving Correctness with a Loop Invariant

Use an invariant at the **start of each `for` iteration with index `i`**:

> The segment `a[0..i)` is sorted in non-decreasing order and contains the exact multiset of elements **originally at positions `0..i-1` of the input**; the unprocessed segment `a[i..n)` still holds the original unprocessed elements.

This is stronger than "the prefix is ordered," because an algorithm that simply overwrote elements with the smallest value could make the prefix ordered while still being wrong.

### 3.1. Initialization

On the first iteration, `i=1`; the prefix contains only `a[0]`. A one-element sequence is trivially sorted and preserves that element. Positions from `1` onward are unchanged, so the invariant holds.

For `n=0` or `n=1`, the loop does not run; the entire array is already sorted and data is unchanged, so the algorithm is correct.

### 3.2. Maintenance

Assume before pass `i`, the prefix `a[0..i)` is ordered. We save `key=a[i]`.

Because the prefix is ordered, elements greater than `key` at the **tail of the prefix** sit contiguously. The `while` loop shifts each larger element one slot right. It stops right before the position of the last element `<= key` (or past the start of the array). Then:

- Every element **before** `key` is `<= key`.
- Every element **after** `key` in the new prefix is `> key`.
- Shifting only relocates existing elements; saving and writing `key` guarantees no element is lost or fabricated.
- Positions from `i+1` onward are untouched.

Thus the prefix `a[0..i+1)` is ordered and keeps its exact multiset of input elements. The invariant is maintained.

### 3.3. Termination and Halting

When the `for` loop finishes, `i=n`; the invariant implies the entire `a[0..n)` is sorted and preserves all input elements. That proves **partial correctness**.

The outer loop runs from `1` to `n-1`. Within a pass `i`, `j` decreases by exactly one per `while` iteration, from `i-1` down to at least `-1`. Because indices are bounded, both loops finish in finite steps, proving **termination**. Together, both results give **total correctness**.

### 3.4. Proof of Stability

Suppose two distinct records `x` and `y` have the same key, and `x` appears before `y` in the original data.

When inserting `y`, equal-key records in the prefix are **not shifted**, because the loop condition is `a[j] > key`, not `>=`. Hence `y` is placed after existing equal-key records. Later passes also do not cross equal-key records via shifting. Therefore, the relative order of equal-key records is preserved.

**Note:** stability means *preserving the relative order of records with equal keys*; if sorting only `int[]`, equal values carry no distinct identity, so this property cannot be observed from numeric outputs alone.

## 4. Complexity: Best, Average, Worst

Consider `n` elements.

| Case | Typical Input | Shifts | Time |
|---|---|---|---|
| **Best** | Non-decreasing array | `0` | `Θ(n)` for `n>=1` |
| **Average** | Random permutation of distinct keys | Average `n(n-1)/4` | `Θ(n²)` |
| **Worst** | Strictly decreasing array | `n(n-1)/2` | `Θ(n²)` |

For `n=0` or `n=1`, time is constant. The table analyzes elementary comparison/shift operations; constant factors from the JVM and hardware caches do not change asymptotic order.

### 4.1. Why Does a Sorted Array Run Fast?

On each pass `i`, `a[i-1] <= key`; the `while` loop performs zero shifts. There are `n-1` passes, each doing a constant amount of work. Thus key comparisons equal `n-1` for `n>=1`, giving linear time.

This property is called **adaptivity to nearly sorted data**: the fewer elements out of relative order, the fewer shifts the algorithm typically performs.

### 4.2. Why Does a Descending Array Take Quadratic Time?

If all elements are distinct and the sequence is strictly decreasing, on pass `i` the new element is smaller than all `i` preceding elements. The `while` loop shifts all `i` elements.

Total shifts:

`1 + 2 + ... + (n-1) = n(n-1)/2 = Θ(n²)`.

Comparisons are of the same order. Element reads and writes do not alter this conclusion.

### 4.3. Tight Relationship to Inversions

An **inversion** is a pair of indices `(p,q)` in the **initial** array such that `p < q` yet `a[p] > a[q]` when sorting non-decreasingly.

Let `I` be the number of inversions in the array. In **shift-based** insertion sort from Section 2, each shift of an element `a[j] > key` corresponds to exactly one element preceding `key` that is larger than it. Therefore:

- **The total number of shifts of elements larger than `key` equals `I` exactly.**
- Each pass also incurs constant overhead and at most one terminating key comparison upon insertion.

Thus operation cost can be expressed as `O(n + I)` (with `n=0` understood as constant). This clearly explains why insertion sort excels when data is already nearly sorted.

Example `a=[5,2,4,6,1,3]`:

```text
Pass inserting key=2: shift 1 element
Pass inserting key=4: shift 1 element
Pass inserting key=6: shift 0 elements
Pass inserting key=1: shift 4 elements
Pass inserting key=3: shift 3 elements
Total: 1+1+0+4+3 = 9 shifts.
```

The inversion count of the initial array is also `9`. For a uniformly random permutation of `n` **distinct** values, each pair of positions has probability `1/2` of being an inversion; there are `n(n-1)/2` pairs, so the expected number of inversions is `n(n-1)/4`.

**Auxiliary space:** the standard algorithm only needs `key`, `i`, `j`, and a few variables — **`O(1)` auxiliary space**. Data is sorted **in-place** without a recursion stack. It is not an `O(n log n)` worst-case algorithm.

### 4.4. Comparing Comparisons vs. Data Movements

An algorithm can reduce **comparisons** while still having to **shift many elements**. Standard insertion sort scans backward sequentially, comparing and shifting together. Replacing linear search with binary search can lower comparisons to `O(n log n)`, yet the array must still shift `O(n²)` elements in the worst case. Therefore, never conclude that "binary insertion sort runs in `O(n log n)` time" when still using an array and element shifting.

## 5. Java 17: Stability with Duplicate-Key Records

To test stability, we need records with a **comparison key** and a **distinct ID**. We can write a generic insertion sort using `Comparator` instead of direct integer comparisons.

Save as **StableInsertionSort.java**:

```java
import java.util.Comparator;
import java.util.Objects;

public class StableInsertionSort {
    record Entry(int score, String id) {}

    static <T> void sort(T[] a, Comparator<? super T> comparator) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(comparator, "comparator");

        for (int i = 1; i < a.length; i++) {
            T key = a[i];
            int j = i - 1;

            // compare > 0: shift only elements with strictly larger keys.
            while (j >= 0 && comparator.compare(a[j], key) > 0) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = key;
        }
    }

    public static void main(String[] args) {
        Entry[] entries = {
            new Entry(3, "A"),
            new Entry(1, "B"),
            new Entry(3, "C"),
            new Entry(2, "D")
        };

        sort(entries, Comparator.comparingInt(Entry::score));
        for (Entry entry : entries) {
            System.out.println(entry.score() + ":" + entry.id());
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 StableInsertionSort.java
java StableInsertionSort
```

Stdout:

```text
1:B
2:D
3:A
3:C
```

The two elements with `score=3` appear in the order **A then C**, matching the input order. For the program to remain correct, the comparator must represent a valid ordering (consistent, transitive); for example, `Comparator.comparingInt` compares safely across the entire `int` range without writing overflow-prone subtractions like `x.score()-y.score()`.

The generic version accepts an object array with non-`null` elements under this comparator contract. If `null` elements must be supported, choose a comparator with an explicit rule, such as `Comparator.nullsFirst(...)`, and ensure every element is handled under that rule.

### 5.1. Want Descending Order?

For integer arrays, change `a[j] > key` in the `while` loop to `a[j] < key` to shift **smaller** values right; the result is sorted **non-increasingly**. Keep the condition **strict** so equal keys are not reordered.

In the `Comparator` version, simply pass a reversed comparator, for instance:

```java
Comparator<Entry> descending =
    Comparator.comparingInt(Entry::score).reversed();
```

This is an **illustrative snippet** inside the same class where `Entry` is declared, not a standalone program. `sort` still uses `comparator.compare(a[j],key) > 0`, so it works with descending comparators too.

## 6. Variant: Binary Insertion Sort

Since the prefix is already sorted, **binary search** can determine the insertion position instead of scanning backward one element at a time.

To preserve stability, equal keys must be inserted **after** equal-key elements already in the prefix. We find the **upper bound**: the first index in the prefix whose element is **greater than** `key`; if none exists, the insertion position is `i`.

Then shift the block `a[pos..i)` one slot to the right (for example with `System.arraycopy`) and write `key` into `a[pos]`.

### 6.1. Java 17: Upper Bound and Block Shift

Save as **BinaryInsertionSortDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class BinaryInsertionSortDemo {
    // Prefix [0, hi) is already sorted non-decreasingly.
    // Find the first position with value > key.
    static int upperBound(int[] a, int hi, int key) {
        int lo = 0;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] <= key) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    static void sort(int[] a) {
        Objects.requireNonNull(a, "a");

        for (int i = 1; i < a.length; i++) {
            int key = a[i];
            int pos = upperBound(a, i, key);

            if (pos < i) {
                System.arraycopy(a, pos, a, pos + 1, i - pos);
                a[pos] = key;
            }
        }
    }

    public static void main(String[] args) {
        int[] a = {5, 2, 4, 6, 1, 3};
        sort(a);
        System.out.println(Arrays.toString(a));

        int[] b = {3, 1, 3, 2, 3};
        sort(b);
        System.out.println(Arrays.toString(b));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BinaryInsertionSortDemo.java
java BinaryInsertionSortDemo
```

Stdout:

```text
[1, 2, 3, 4, 5, 6]
[1, 2, 3, 3, 3]
```

**Why is `System.arraycopy` safe here?** Java handles overlapping regions within the same array as if copying via a temporary buffer, so shifting a segment one slot right preserves element order. The call only executes when `pos<i`; the destination ends at `i`, still inside the array.

**Complexity:**

- Each pass finds the position using `O(log(i+1))` comparisons, totaling `O(n log n)` comparisons.
- The number of shifted elements can still be `1+2+...+(n-1)=Θ(n²)`.
- Overall **worst-case time is `O(n²)`**, auxiliary space is `O(1)` apart from internal constant/optimized copy overhead.
- On an already sorted sequence, zero shifts occur because `pos=i`; however, binary search still performs around `O(n log n)` comparisons across all passes, unlike linear insertion sort which is `O(n)` on pre-ordered inputs.

**What improves** is the number of **key comparisons**, which is especially beneficial when the comparator is very expensive and memory shifting is relatively cheap. It does not eliminate element-movement cost.

**Distinguishing upper bound from lower bound:** finding the first position `>= key` (*lower bound*) and inserting there can place the new element **before** existing equal-key elements, breaking stability. Upper bound (`> key`) keeps older equal-key elements ahead.

## 7. Variant Using Adjacent Swaps

Another form of insertion sort moves the new element into place via **swaps with its left neighbor**:

```java
// Illustrative method placed inside any Java class.
static void insertionSortBySwaps(int[] a) {
    for (int i = 1; i < a.length; i++) {
        for (int j = i; j > 0 && a[j] < a[j - 1]; j--) {
            int temp = a[j];
            a[j] = a[j - 1];
            a[j - 1] = temp;
        }
    }
}
```

For ascending order, each adjacent swap between two out-of-order values reduces the inversion count by exactly one. Because the algorithm swaps only when `a[j] < a[j-1]`, it performs exactly `I` swaps and **remains stable**.

However, one swap takes more assignments than shifting one element. Thus for arrays, the **save `key` and shift** variant in Section 2 usually has lower write cost. The swap variant is convenient to interpret in problems asking for the minimum number of adjacent swaps: the minimum adjacent swaps to sort distinct values equals the inversion count.

**Do not confuse with bubble sort:** both can use adjacent swaps, yet their loop mechanics differ. Insertion sort picks each next element and inserts it into a sorted prefix; bubble sort repeatedly scans and pushes elements in one direction across passes.

## 8. When Should You Choose Insertion Sort?

Insertion sort is often suitable when:

- **Arrays are small:** simple loop, minimal setup overhead, no auxiliary array allocation.
- **Data is nearly sorted:** low inversion count means few shifts.
- **Stable output is desired:** provided only strictly larger elements are shifted (or comparator `> 0` is used).
- **Small streams arrive one element at a time:** each new element can be inserted into an ordered structure. With arrays, each insertion can still take `O(n)` due to shifting.
- **Hybrid algorithms:** many divide-and-conquer sorts use a variant of insertion sort for small subarrays because of its simplicity and practical efficiency at small sizes.

Situations where you generally **should not** use plain insertion sort:

- Sorting large unordered arrays; `Θ(n²)` worst-case time easily exceeds limits.
- Frequent insertions/deletions into a large sorted dataset: arrays incur `O(n)` shift cost per operation; consider balanced trees or another storage structure suited to query requirements.
- Problems requiring sorting millions of records under tight time bounds; normally pick an `O(n log n)` algorithm (mergesort/heapsort/quicksort with suitable guarantees) or the standard library.

### 8.1. Comparison with Other Sorting Families

| Algorithm | Best | Worst | Typical Auxiliary Space | Stable? | Identification Hint |
|---|---|---|---|---|---|
| **Insertion sort (shift)** | `Θ(n)` | `Θ(n²)` | `O(1)` | Yes, with `>` | Small arrays, nearly sorted |
| **Selection sort** | `Θ(n²)` | `Θ(n²)` | `O(1)` | Usually unstable with standard swap | When minimizing swaps |
| **Bubble sort with early exit** | `Θ(n)` | `Θ(n²)` | `O(1)` | Yes with strict swap | Illustrating adjacent swaps |
| **Array merge sort** | `Θ(n log n)` | `Θ(n log n)` | Usually `O(n)` | Yes if merge prefers left on ties | Need guaranteed time bound |
| **Common quicksort** | Average `Θ(n log n)` | `Θ(n²)` | Depends on recursion/partitioning | Usually no | In-place divide-and-conquer, pivot-dependent |

The table describes typical versions. Specialized variants may differ, so state the exact implementation and problem requirements when comparing.

### 8.2. What Does "Online" Mean?

In common usage, insertion sort is an **online** algorithm: as the next element arrives, it can be placed into the sorted sequence without knowing future elements. After each step, the received prefix is ordered.

However, **online does not mean `O(1)` insertion**. With contiguous arrays, finding the spot and shifting elements can take linear time in the number of received elements. For large dynamic datasets, balanced search trees or specialized structures may be more appropriate.

## 9. Common Implementation Mistakes

### 9.1. Forgetting to Save `key` Before Shifting

If you overwrite `a[j+1]=a[j]` directly without saving the original `a[i]`, the element being inserted can be overwritten. Always save `key=a[i]` before the `while` loop.

### 9.2. Placing the Element at the Wrong Index

When the `while` loop stops, `j` points to the last element `<=key` or equals `-1`. The right slot to write `key` is **`j+1`**, not `j`. Writing `a[j]` when `j=-1` throws an exception.

### 9.3. Reversing the `&&` Condition Order

The safe condition is:

```java
while (j >= 0 && a[j] > key) {
    // ...
}
```

Writing `a[j] > key && j >= 0` allows Java to access `a[-1]` before checking the bound. `&&` in Java evaluates left-to-right and short-circuits.

### 9.4. Accidentally Breaking Stability on Equal Elements

Using `>=` shifts equal-key elements, letting later records be inserted ahead of older ones. If stability is required, shift only when **strictly greater**.

### 9.5. Broken Comparator Due to Integer Overflow

For `int` values that may be very large or negative, writing `(x, y) -> x - y` can overflow and invert the ordering. Use `Integer.compare(x,y)` or `Comparator.comparingInt(...)`.

### 9.6. Thinking Binary Insertion Sort Is Always `O(n log n)`

Binary search reduces **comparisons**. Array elements may still have to shift `Θ(n²)` times, so worst-case time remains quadratic.

### 9.7. Confusing Space Complexity with Time Complexity

The in-place variant uses `O(1)` auxiliary space, which does not make it fast on large reversed arrays. Low memory and low running time are independent criteria.

### 9.8. Neglecting Empty and Single-Element Arrays

The outer loop must start at `i=1` and stop when `i<n`. This ensures empty or singleton arrays never cause out-of-bounds access.

### 9.9. Shifting Beyond the Unprocessed Segment

On pass `i`, shift only elements within **prefix** `0..i-1` up to at most index `i`. Do not shift elements at `i+1` onward, as they are unprocessed and must remain intact for subsequent passes.

### 9.10. Sorted Segment Not Following the Same Comparator

If the `while` loop compares ascending while another part of the program uses a descending or inconsistent comparator, the ordered-prefix invariant fails. A single consistent ordering rule is needed throughout.

## 10. Purposeful Testing and Verification

| Input | Non-Decreasing Output | Purpose |
|---|---|---|
| `[]` | `[]` | Empty array boundary |
| `[7]` | `[7]` | Single element |
| `[1,2,3]` | `[1,2,3]` | Best case |
| `[3,2,1]` | `[1,2,3]` | Worst case with distinct keys |
| `[5,5,5]` | `[5,5,5]` | All equal |
| `[0,-2,7,-2]` | `[-2,-2,0,7]` | Negative numbers, duplicates |
| `[2,1,2,1]` | `[1,1,2,2]` | Interleaved duplicates |
| `[Integer.MAX_VALUE,Integer.MIN_VALUE]` | `[Integer.MIN_VALUE,Integer.MAX_VALUE]` | `int` bounds, safe direct comparison |

You can build a **test oracle** using `Arrays.sort` on a cloned copy and comparing against insertion sort's output; this catches implementation bugs across many small arrays, though it does not replace an invariant proof.

For records sharing keys, compare the order of **IDs** after sorting to verify stability; comparing key values alone will not catch a `>=` bug.

Independent checks to verify:

1. **Ordered:** for all `i>0`, `a[i-1] <= a[i]`.
2. **Multiset preserved:** each value appears the exact same number of times before and after.
3. **Stability when required:** IDs with equal keys appear in original order.
4. **Termination and bounds safety:** the algorithm handles empty, singleton, negative, and duplicate inputs without invalid accesses.
5. **Reasonable cost:** on nearly sorted sequences, measured shift counts are small; on descending sequences, shift counts grow approximately quadratically.

## 11. Practice Exercises with Answers

**Exercise 1 — Trace insertion sort.** Sort `a=[4,3,1,2]` ascending. Record the array after each pass `i`.

**Answer:**

```text
i=1, key=3: [3,4,1,2]
i=2, key=1: [1,3,4,2]
i=3, key=2: [1,2,3,4]
```

Total shifts: `1+2+2=5`, matching the inversion count of the input.

**Exercise 2 — Best case.** For `a=[-5,-1,0,2,2,9]`, how many elements must be shifted in the standard version?

**Answer:** Zero elements must be shifted; every `key` is greater than or equal to the last element of the prefix. There are `n-1=5` key comparisons in the `while` loop, taking linear time.

**Exercise 3 — Worst case.** For `n=6` strictly decreasing distinct elements, how many element shifts occur?

**Answer:** `1+2+3+4+5=15` shifts. In general: `n(n-1)/2`.

**Exercise 4 — Preserving stability.** Given records `(2,A), (1,B), (2,C), (1,D)`, what is the order after stably sorting by key?

**Answer:** `(1,B), (1,D), (2,A), (2,C)`. `B` remains before `D` and `A` remains before `C` within each key group.

**Exercise 5 — Finding position via binary search.** The sorted prefix is `[1,3,3,5]`, `key=3`. To stay stable, at which index (0-based) should `key` be inserted?

**Answer:** Index `3` (after both existing `3`s), i.e., `upperBound=3`. Inserting at index `1` is the lower bound and can invert the order of equal-key records.

**Exercise 6 — Choosing an algorithm.** An array of millions of elements is nearly reversed and must be sorted completely. Should plain insertion sort be used?

**Answer:** Usually not. The inversion count is huge, giving insertion sort quadratic running time. Choose an algorithm with a better bound such as merge sort or an appropriate library sort.

## 12. Checklist for New Problems

When given a sorting problem, answer in order:

1. **Which key and which direction?** Ascending, descending, multiple keys; is the comparator consistent?
2. **Is stability mandatory?** If yes, shift only elements that come strictly "after" according to the comparator.
3. **How large is the input?** For large `n`, `Θ(n²)` worst-case time is usually unsuitable.
4. **Is the data nearly ordered?** Few inversions often make insertion sort effective.
5. **May the input be mutated directly?** Standard insertion sort mutates the array in-place using `O(1)` auxiliary space.
6. **Are comparisons or moves the bottleneck?** Binary insertion reduces comparisons without reducing total shifts.
7. **Is there a worst-case time requirement?** If an `O(n log n)` guarantee is needed, choose another algorithm or a well-analyzed hybrid strategy.
8. **What are the edge cases?** Empty, single element, duplicates, negatives, already sorted, reversed, very large data.
9. **Can correctness be explained?** Ordered-prefix and multiset-preservation invariant, insertion step maintains the invariant, and loops always terminate.

**Remember:** insertion sort maintains **a sorted prefix**, then inserts each new element into its proper spot. The standard shifting version is **stable, in-place with `O(1)` auxiliary space, and runs in `Θ(n)` on sorted sequences**, yet **`Θ(n²)` on average and in the worst case**. The number of shifts equals the input's inversion count, so how close the input is to sorted strongly determines real-world performance.