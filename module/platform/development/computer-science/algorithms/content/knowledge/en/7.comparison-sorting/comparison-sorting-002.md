# Stability, In-Place Execution, and Adaptivity

When choosing a **comparison sorting** algorithm, time complexity such as O(n log n) or O(n²) does not tell the whole story about its behavior. Three properties that directly affect data and practical cost are:

- **Stability:** do elements with **equal comparison keys** preserve their original relative order?
- **In-place execution:** how much **auxiliary memory** does the algorithm require beyond the data region to be sorted?
- **Adaptivity:** does the algorithm exploit how **already ordered** the input is to reduce work?

These are **three distinct properties**. An algorithm can be stable, in-place, and adaptive all at once; another can be in-place but unstable; another can be stable and adaptive while using extra memory. You cannot deduce the other two properties from any single property alone.

## 1. Why Does Stability Matter?

Suppose the data consists of `(score, id)` records and we want to sort by **score ascending**, without using the ID as a tie-breaker:

```text
Input:           (80,A), (90,B), (80,C), (70,D)
Comparison key:  score
Stable:          (70,D), (80,A), (80,C), (90,B)
```

The two records `(80,A)` and `(80,C)` have the **same key 80**; `A` appeared before `C` in the input, so a stable sort must keep `A` before `C` in the output. If an algorithm returns `(70,D), (80,C), (80,A), (90,B)`, the keys are ascending, yet the result is **unstable**.

**Precise definition:** for any two input positions `i < j` with `key(A[i]) = key(A[j])`, a stable algorithm must keep the element originating from `i` before the element originating from `j` in the output. Stability concerns the order **among elements that compare equal under the comparator**, not whether elements stay at their old indices or whether groups are fully sorted.

### Multi-Criteria Sorting via Multiple Passes

Suppose we need to sort employees by **department ascending**, and within each department by **registration time ascending**. We can:

1. Perform a **stable** sort by registration time (secondary criterion).
2. Perform a **stable** sort by department (primary criterion).

The second pass places employees of the same department together, and thanks to stability, the registration order from the first pass is preserved within each group. **If the final pass is unstable**, this rule can be broken.

Another approach is using a single comparator that directly compares the `(department, time)` pair. Once a composite comparator with a tie-breaking rule is used, "equality" for stability refers to equality under the **entire comparator**, not just department.

### Example of an Algorithm That Can Lose Stability

Basic selection sort finds the smallest element in the unsorted region and **swaps it directly** with the start of that region. Consider three records:

```text
Input:       (2,A), (2,B), (1,C)
First pass:  swap (2,A) with (1,C)
After swap:  (1,C), (2,B), (2,A)
```

The resulting array has ascending keys, yet `B` precedes `A` even though `A` originally preceded `B`. Therefore, **selection sort using swaps like this is unstable**. This is a concrete counterexample; there is no need to claim every "select minimum" algorithm is unstable, since a shift-based version can be designed to be stable at a different cost.

## 2. What Is In-Place Sorting?

In algorithm analysis, the term **in-place** is typically used when the amount of **auxiliary memory** is only **O(1)** relative to the size `n` of the input array. The provided input array itself does not count as auxiliary memory; a few index variables and a temporary variable for swapping take only constant space.

For example, swapping two array positions:

```text
temp <- A[i]
A[i] <- A[j]
A[j] <- temp
```

Only one `temp` variable is needed, so the swap step is in-place. If an algorithm allocates an additional `buffer` array of length `n` to store results, its auxiliary space is **O(n)** and it is not called O(1) in-place in the strict sense.

**Three things to distinguish:**

- **Mutating the array directly** is not enough to prove in-place execution: an algorithm can still mutate the array while allocating an auxiliary buffer of length `n`.
- **Using recursion** can consume call-stack memory. A quicksort partition may use O(1) auxiliary variables, but standard recursive quicksort also consumes stack space: typically O(log n) when splits are balanced, and potentially O(n) in the worst case. Do not claim such a recursive implementation uses O(1) memory overall.
- **Copying the input to preserve original data** is a cost of the surrounding workflow. In the Java example below, the `clone()` calls merely allow running three algorithms independently on the same initial data; they are **not inside** `insertionSort` or `selectionSort` themselves.

### Comparing Merge Sort and Heap Sort

**Standard array merge sort:** splits the sequence, sorts both halves, then merges them. When merging, the simple and common implementation uses an auxiliary buffer of size O(n). Merge sort can be stable if, when two keys are equal, it takes the element from the **left half first**, but that buffer-based version is not O(1) in-place.

**Heap sort:** builds a heap directly in the array and repeatedly moves the largest element to the end, using O(1) auxiliary memory in a non-recursive array heap sort implementation. Standard heap sort is **unstable** because swaps do not preserve the original order of equal keys.

Do not conclude "if it is stable, it cannot be in-place": **insertion sort** is a fundamental example that is both stable and in-place. There are also more complex in-place stable sorting variants.

## 3. Adaptivity to Already Ordered Data

An algorithm is **adaptive** if the degree of pre-existing order in the input reduces the amount of work compared to scrambled data. Simply "seeming fast on this machine" does not define adaptivity; the reduced work should be explainable in terms of an input property, such as:

- **Inversions:** pairs of indices `i < j` where `A[i] > A[j]` by key. An ascending array has 0 inversions; a descending array of `n` distinct keys has `n(n-1)/2` inversions.
- **Pre-existing ordered runs:** contiguous segments that are already ascending or descending. Algorithms that exploit runs can perform fewer operations when data is nearly sorted.
- **Displacement distance** of elements from their final sorted positions.

Not **every sorting algorithm** is automatically adaptive. Basic selection sort compares nearly the same number of pairs regardless of whether the input is ascending or reversed. By contrast, insertion sort generally performs fewer shifts when data is nearly ordered.

### Insertion Sort and Inversions

In shift-based insertion sort, each time `A[i]` is inserted into the sorted prefix, elements **greater than** the inserted key are shifted right. Each shift of a larger element past the inserted element corresponds to resolving one inversion. Hence insertion sort's running time can be analyzed as **O(n + I)** where `I` is the number of inversions:

- Ascending sequence: `I=0`, time **O(n)**.
- Nearly ascending sequence: small `I`, nearly linear time.
- Descending sequence with distinct keys: `I=n(n-1)/2`, time **O(n²)**.

For standard insertion sort, best case is O(n) and worst case is O(n²). This does not contradict the **Ω(n log n) worst-case lower bound** for general comparison sorting: the lower bound applies to **all inputs in the worst case**, and does not forbid an algorithm from running faster on special inputs.

### Bubble Sort with Early-Exit Optimization

A bubble sort that only swaps when the left key is **greater than** the right key can be stable. If a `swapped` flag is added to stop immediately after a pass with no swaps, it runs in O(n) on an already sorted array. Without an **early-exit check**, a fixed-pass version can still perform O(n²) comparisons even on an ordered array.

This shows that **adaptivity depends on the specific implementation**, not just the algorithm's name.

## 4. Insertion Sort: Stable, In-Place, and Adaptive

Insertion sort maintains a sorted prefix at the start of the array, then takes each next element in turn and **inserts** it into the appropriate position within that prefix.

Pseudocode for an array of records with key `KEY(x)`:

```text
ALGORITHM STABLE_INSERTION_SORT(A)
    n <- LENGTH(A)

    FOR i FROM 1 TO n - 1 DO
        chosen <- A[i]
        j <- i - 1

        WHILE j >= 0 AND KEY(A[j]) > KEY(chosen) DO
            A[j + 1] <- A[j]
            j <- j - 1
        END WHILE

        A[j + 1] <- chosen
    END FOR
END ALGORITHM
```

The condition in the `WHILE` loop is **`>`**, not `>=`. As a result, when encountering a record whose key **equals** `chosen`'s key, the loop stops and inserts `chosen` **after** any equal-key records that preceded it. This is what determines stability.

**Invariant:** right before pass `i`, the slice `A[0..i-1]` is sorted by key and preserves the relative order of equal keys from the input. Shifting larger-key elements right and inserting `chosen` preserves both sortedness and stability. When `i=n`, the entire array satisfies the condition.

The outer loop runs `n-1` passes, and the inner loop always decrements `j` until stopping, so the algorithm terminates. Each pass only uses variables `chosen` and `j`: **O(1) auxiliary memory**. The number of shifts equals the exact number of inversions involving the inserted elements, giving O(n+I) time and O(n²) worst case.

**Boundaries:** an empty or single-element array never enters the outer loop, so the result stays unchanged. Duplicate keys keep their order. On ascending data, the inner loop checks once and stops on each pass. On descending data, nearly every new element must be shifted all the way to the front.

## 5. Basic Selection Sort: In-Place, Yet Unstable and Non-Adaptive

Selection sort picks the smallest element in the unsorted region and swaps it directly with the front of that region:

```text
ALGORITHM SELECTION_SORT_BY_SWAP(A)
    n <- LENGTH(A)

    FOR i FROM 0 TO n - 2 DO
        minIndex <- i

        FOR j FROM i + 1 TO n - 1 DO
            IF KEY(A[j]) < KEY(A[minIndex]) THEN
                minIndex <- j
            END IF
        END FOR

        SWAP(A[i], A[minIndex])
    END FOR
END ALGORITHM
```

**Invariant:** after `i` passes, `A[0..i-1]` contains the `i` smallest keys already in non-decreasing order at their final positions. However, **SWAP** operations can move one equal-key record past another equal-key record as in `[(2,A),(2,B),(1,C)]`; thus this version is **unstable**.

It only needs index variables and a temporary variable when swapping, i.e., O(1) auxiliary memory. The number of key comparisons remains `n(n-1)/2` in the basic version, **even when the input is already sorted**, so it does not adapt to pre-existing order. Time complexity is Θ(n²); it usually performs fewer swaps than bubble sort, though that does not reduce the total number of comparisons.

Specifically, **skipping the swap when `minIndex == i`** only reduces writes; it does not make basic selection sort adaptive in terms of comparisons.

## 6. Java 17+: Comparing Three Algorithms on the Same Data

The program below demonstrates **stable insertion sort**, **unstable swap-based selection sort**, and **`Arrays.sort` on an object array with a comparator guaranteed stable** by the Java API contract. It also counts key comparisons in insertion sort on integer arrays with varying degrees of pre-existing order.

Create file **`SortPropertiesDemo.java`**:

```java
import java.util.Arrays;
import java.util.Comparator;

public class SortPropertiesDemo {
    record Item(int key, String tag) {}

    static void insertionSort(Item[] a) {
        for (int i = 1; i < a.length; i++) {
            Item chosen = a[i];
            int j = i - 1;

            while (j >= 0 && a[j].key() > chosen.key()) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = chosen;
        }
    }

    static void selectionSort(Item[] a) {
        for (int i = 0; i < a.length - 1; i++) {
            int minIndex = i;
            for (int j = i + 1; j < a.length; j++) {
                if (a[j].key() < a[minIndex].key()) {
                    minIndex = j;
                }
            }
            Item temp = a[i];
            a[i] = a[minIndex];
            a[minIndex] = temp;
        }
    }

    static long insertionComparisons(int[] a) {
        long comparisons = 0;
        for (int i = 1; i < a.length; i++) {
            int chosen = a[i];
            int j = i - 1;

            while (j >= 0) {
                comparisons++; // Count only comparisons between two values.
                if (a[j] <= chosen) {
                    break;
                }
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = chosen;
        }
        return comparisons;
    }

    static String show(Item[] a) {
        StringBuilder out = new StringBuilder("[");
        for (int i = 0; i < a.length; i++) {
            if (i > 0) {
                out.append(", ");
            }
            out.append("(")
               .append(a[i].key())
               .append(",")
               .append(a[i].tag())
               .append(")");
        }
        return out.append("]").toString();
    }

    public static void main(String[] args) {
        Item[] original = {
            new Item(2, "A"),
            new Item(2, "B"),
            new Item(1, "C"),
            new Item(3, "D")
        };

        Item[] insertion = original.clone();
        Item[] selection = original.clone();
        Item[] library = original.clone();

        insertionSort(insertion);
        selectionSort(selection);
        Arrays.sort(library, Comparator.comparingInt(Item::key));

        System.out.println("insertion=" + show(insertion));
        System.out.println("selection=" + show(selection));
        System.out.println("library=" + show(library));

        int[] sorted = {1, 2, 3, 4, 5, 6};
        int[] almost = {1, 2, 3, 5, 4, 6};
        int[] reversed = {6, 5, 4, 3, 2, 1};

        System.out.println("sortedComparisons=" +
                insertionComparisons(sorted));
        System.out.println("almostComparisons=" +
                insertionComparisons(almost));
        System.out.println("reverseComparisons=" +
                insertionComparisons(reversed));
        System.out.println("almostSorted=" + Arrays.toString(almost));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac SortPropertiesDemo.java
java SortPropertiesDemo
```

Exact output:

```text
insertion=[(1,C), (2,A), (2,B), (3,D)]
selection=[(1,C), (2,B), (2,A), (3,D)]
library=[(1,C), (2,A), (2,B), (3,D)]
sortedComparisons=5
almostComparisons=6
reverseComparisons=15
almostSorted=[1, 2, 3, 4, 5, 6]
```

**Reading the output:**

- Records `A` and `B` both have `key=2`. Insertion sort and `Arrays.sort` keep `A` before `B`; selection sort turns it into `B` before `A` after swapping `C` to the front.
- The `clone()` calls merely copy the array **to preserve the initial data for each demonstration**. Because each copy is created before invoking an algorithm, comparing results is unaffected by previously run algorithms. When analyzing `insertionSort`/`selectionSort` on their own, both functions still use O(1) auxiliary memory.
- The `insertionComparisons` counter counts **comparisons between two integer values**, not the index check `j>=0`. A length-6 ascending sequence makes 5 comparisons; reversed makes `1+2+3+4+5=15`; nearly sorted has only one inversion and counts 6.
- `StringBuilder` in `show` and `Arrays.toString` use memory to **display** data, not as part of the sorting algorithms being analyzed.
- Calling `Arrays.sort(library, Comparator.comparingInt(Item::key))` compares only the `key` field. Because Java's **object** array sort overload is stable, equal-key elements keep their order. Do not generalize this guarantee to every data structure/type or every sorting algorithm.

## 7. Comparison Table of Common Sorting Algorithms

The properties in the table apply to the **specified standard versions**, without ruling out the existence of other variants:

| Algorithm / Version | Stable? | O(1) Auxiliary In-Place? | Adaptive? | Typical Time |
| --- | --- | --- | --- | --- |
| **Insertion sort** (shift on `>`) | Yes | Yes | Yes, by inversion count | Best O(n), worst O(n²). |
| **Selection sort** (find min then swap) | No | Yes | No in basic version | Θ(n²) comparisons. |
| **Bubble sort** (swap on `>`, early exit) | Yes | Yes | Yes for ordered cases | Best O(n), worst O(n²). |
| **Heap sort** on array | No in common version | Yes | No in common version | O(n log n) worst-case. |
| **Merge sort** with common merge buffer | Yes if taking from left half on tie | No, typically O(n) auxiliary | Standard version does not heavily exploit order | O(n log n). |
| **Quicksort** common partition and recursion | No | O(1) partition, plus recursion stack | Not by default | Average O(n log n), worst O(n²). |
| **Run-exploiting sort** (e.g., TimSort-style) | Yes in stable implementations | Typically uses auxiliary memory growing with size | Can exploit runs | Depends on algorithm and input structure. |

**Note on the term in-place:** many sources call quicksort "in-place" because partitioning happens directly on the array without an O(n) buffer array. Under this article's definition of **O(1) auxiliary memory including the stack**, standard recursive quicksort does not qualify. Always clarify **whether the recursion stack is counted** when comparing memory.

**Note on adaptivity:** when an implementation exploits existing runs, cost can drop significantly on nearly sorted data, yet not every merge sort or quicksort is automatically adaptive. Do not infer a library implementation's properties solely from an algorithm name.

## 8. Three Related but Non-Interchangeable Properties

- A **stable** algorithm is not automatically **fast**, nor does it automatically use little memory. Insertion sort is stable yet can be O(n²); buffered stable merge sort is typically O(n log n) yet costs O(n) auxiliary memory.
- An **in-place** algorithm is not automatically **stable**. Common selection sort and heap sort are counterexamples.
- An **adaptive** algorithm is not necessarily **in-place**. Run-based techniques may use buffers to merge data.
- A **non-adaptive** algorithm can still be suitable thanks to worst-case guarantees, low memory, or fewer writes. For instance, selection sort makes O(n²) comparisons, yet the select-and-swap version performs at most one swap per pass; this can be useful when writes are costlier than comparisons and data is small.
- Properties also depend on the **comparator**. If a comparator includes a secondary criterion, two records that appear "equal" on one field might not be treated as equal by the actual comparator.

In practical selection, ask first: does the data have duplicate keys whose order must be kept; may the input be mutated; how much auxiliary memory is allowed; is the data nearly sorted or random; is a worst-case guarantee required; and what is the scale of `n`?

## 9. How to Test the Three Properties

### Testing Stability

You cannot verify stability with a plain integer array containing duplicates without tagging element identities, because two 2s look identical. Use `(key, originalId)` records; after sorting, check:

1. Keys must be non-decreasing.
2. Within each group sharing the same key, `originalId` or **original arrival position** must increase in the original order.

The example `[(2,A),(2,B),(1,C)]` is enough to catch unstable swap-based selection sort.

### Testing Auxiliary Memory

Do not infer in-place simply from the input array being modified. Inspect or analyze the code: does it allocate an `n`-element array, does it add structures like a stack/queue or collection of size `n`, and how deep is recursion? Fixed index and temporary variables cost O(1), whereas a `clone()` copy of length `n` costs O(n).

### Testing Adaptivity

Compare comparison/move counts across inputs of the **same length**: ascending, nearly sorted, reversed, and containing long runs. Do not rely on a single wall-clock timing measurement, because JIT compilation, CPU caches, and environmental noise can obscure algorithmic behavior.

In the demonstration program, all three arrays have length 6, yet comparison counts are **5, 6, 15** respectively; this clearly reflects insertion sort's ability to leverage pre-existing order.

## 10. Common Pitfalls

1. **Calling "stable" "does not change element positions."** Stability only requires preserving the **relative order of equal-key elements**, not keeping every index unchanged.
2. **Confusing record equality with key equality.** Two distinct objects can be equal according to the comparator used for sorting.
3. **Using `>=` in insertion sort's shift loop** and claiming stability. That condition can push an older equal-key record behind a newer one.
4. **Assuming in-place swap implies stability.** Swap-based selection sort is an unstable example.
5. **Ignoring the recursion stack** when reporting O(1) auxiliary memory for a recursive algorithm.
6. **Assuming any algorithm that mutates the input array is in-place.** It might still allocate an O(n) buffer array.
7. **Claiming standard merge sort is always in-place.** Standard array merge implementations typically use an O(n) buffer, even though specialized variants exist.
8. **Attributing adaptivity to every version sharing a name.** Bubble sort requires an early-exit optimization to achieve O(n) on sorted arrays in the described implementation.
9. **Confusing best case with worst case.** Insertion sort is O(n) on sorted sequences yet remains O(n²) on reversed sequences.
10. **Testing one example and generalizing a property to all inputs.** Stability is a guarantee **for all valid inputs**; disproving it takes only one counterexample, while proving it requires an invariant/mechanism argument.
11. **Assuming every Java `Arrays.sort` overload carries the same guarantee.** Distinguish the object-array overload with comparator from primitive-array overloads; stability has no standard observable meaning for duplicate primitive values.
12. **Writing only O(n log n) while ignoring practical requirements.** Preserving secondary order, limiting memory, or exploiting nearly sorted data may matter more than optimizing worst-case time alone.

## 11. Practice Exercises with Solutions

**Exercise 1.** After stably sorting `[(3,X),(1,Y),(3,Z),(2,T)]` ascending by `score`, what must the result look like? **Solution:** `[(1,Y),(2,T),(3,X),(3,Z)]`. The two records with key 3 keep `X` before `Z`.

**Exercise 2.** On `[(2,A),(2,B),(1,C)]`, is the version of selection sort that swaps the minimum with the start of the slice stable? **Solution:** No; after the first swap it becomes `[(1,C),(2,B),(2,A)]`, reversing `A` and `B` despite equal keys.

**Exercise 3.** Why does insertion sort shift when `A[j] > chosen` and not when equal? **Solution:** It stops right after the older equal-key record so the new record is inserted after it, preserving original relative order and thus stability.

**Exercise 4.** An algorithm modifies `A` directly, yet also allocates `int[] buffer = new int[A.length]`. Is it O(1) in-place? **Solution:** No. The buffer has size O(n), even though `A` is modified.

**Exercise 5.** How many inversions are in an ascending integer array of length 6? How many in the descending array `[6,5,4,3,2,1]`? **Solution:** `0` and `6·5/2=15`, respectively. Insertion sort's shifts grow in proportion to the inversion count.

**Exercise 6.** Standard merge sort uses an auxiliary array of length `n` and prefers the left half when two keys are equal. Is it stable, and is it O(1) in-place? **Solution:** Stable if both halves are also stably sorted and merging always draws from the left half on ties; **not** O(1) in-place because it uses an O(n) buffer.

**Exercise 7.** Bubble sort only swaps when `left.key > right.key`, yet always runs a fixed number of passes even when the array is already sorted. Is it stable, and is it adaptive to sorted arrays? **Solution:** Stable because it never reorders equal-key elements; however, without early exit, this version does not exploit sorted arrays in comparison count.

**Exercise 8.** To sort by `department` and then by `registrationTime` using two stable sorts, which key must be run first? **Solution:** Stably sort by the secondary criterion `registrationTime` first, then stably sort by the primary criterion `department`. The second pass preserves the first pass's order within each department group.

**Exercise 9.** A quicksort variant recurses on subranges. Can you reliably report O(1) total auxiliary memory simply because the partition step uses O(1)? **Solution:** No. You must account for the recursion stack; its depth and split structure determine total auxiliary memory.

## 12. Sorting Algorithm Selection Checklist

When given a sorting problem, answer:

1. **What is the comparison key?** When two elements are "equal" by key, must their arrival order be preserved?
2. **May the input be mutated?** May the algorithm allocate O(n) auxiliary space, or is it constrained to O(1) (including the stack)?
3. **How ordered is the data already?** Are there many runs, few inversions, or is it nearly ascending?
4. **What time guarantee is needed?** Do best-case, average-case, or worst-case bounds matter?
5. **What are the data size and write/comparison costs?** Small data may suit insertion sort; large data requires evaluating appropriate algorithms and APIs.
6. **Can it be verified?** Test duplicate keys with distinct tags, empty arrays, single-element arrays, sorted arrays, reversed arrays, and many equal values.

**Remember:** *stability* concerns **relative order on equal keys**; *in-place* concerns **auxiliary memory**; *adaptivity* concerns **the ability to leverage existing order in the data**. Evaluating all three properties separately helps you pick the right sorting algorithm for real requirements.