# Choosing an Algorithm by Data, Memory, and Stability Requirements

No comparison sorting algorithm is best for **every** situation. A sort that is very fast on a few million integers may be unsuitable when each element is a large record; a low-memory sort may reorder records sharing the same key; and an algorithm with good average complexity can still encounter inputs that trigger very high worst-case running time.

To choose well, start from the **output specification** and **data characteristics**, then trade off running time, auxiliary memory, *stability*, and practical operation costs. This lesson focuses on **comparison-based sorting**: insertion sort, selection sort, merge sort, heap sort, quicksort, and hybrid variants. Counting sort or radix sort are not purely comparison-based; they should only be considered when key ranges and data assumptions fit.

## 1. Before Picking an Algorithm: Specify Exact Requirements

Suppose there are `n` elements and a key comparison. A correct sorting result normally must satisfy **two conditions**:

1. The output sequence is non-decreasing under the comparison: for all `i` from `1` to `n−1`, `compare(a[i-1], a[i]) <= 0`.
2. The output sequence is **a permutation of the input**: no elements dropped, added, or altered; the multiplicity of every element is preserved.

If the problem requires **stability**, it must also satisfy:

3. For any two elements appearing at positions `i < j` and **considered equal by the comparator** (`compare(x, y) == 0`), element `x` still precedes `y` in the output.

This third condition matters when sorting **records with identity**, such as students with the same score, transactions on the same date, or events with the same priority. Two equal integers in an `int[]` array are indistinguishable; yet two objects with the same score can carry different IDs and payloads.

Before deciding on structures and algorithms, determine:

- **Size `n`:** dozens, thousands, millions, or exceeding RAM?
- **Element type:** small primitives, large objects, long strings, pointer-linked structures? Should we sort the data directly or only **references/indices** pointing to it?
- **Ordering characteristics:** random, already sorted, nearly sorted, reversed, made of many pre-sorted runs, or heavily duplicated keys?
- **Stability requirement:** must equal-key records keep their initial order?
- **Auxiliary memory limit:** can an `O(n)` array be allocated, or must extra space stay near `O(1)`?
- **Time objective:** prioritize average performance, or require a guaranteed `O(n log n)` worst-case bound?
- **Practical system factors:** CPU caches, object allocation, GC, disk reads/writes, concurrency, and comparator cost.
- **Output scope:** do we need to sort **everything**, only the `k` best values, or only a single element's rank?

A specification saying only "sort ascending" is not enough to conclude quicksort, merge sort, or heap sort is optimal across all criteria.

## 2. Stability: A Requirement That Changes the Choice

Consider records of the form `(score, id)`:

~~~text
Input:
[(8, A), (6, B), (8, C), (6, D)]

Sort ascending by score and PRESERVE order on equal scores:
[(6, B), (6, D), (8, A), (8, C)]
~~~

`B` precedes `D` in the score-6 group; `A` precedes `C` in the score-8 group. That is **stable** sorting. An unstable algorithm could produce:

~~~text
[(6, D), (6, B), (8, C), (8, A)]
~~~

The sequence is still ascending by score and preserves all records, yet **violates the order-preservation requirement**.

### When Is Stability Actually Needed?

- **Multi-pass multi-key sorting.** For instance, first sort by name, then stably sort by department: names within each department retain the order from the earlier pass. If using a single full comparator `(department, name)`, two passes are unnecessary, though order when both keys tie still depends on requirements.
- **Displaying user lists.** When multiple records share the same priority, preserving arrival/registration order keeps the list from jumping around.
- **Event data.** Events sharing a timestamp may need source order kept to uphold a business rule.
- **Records with an implicit secondary order.** When sorting by one attribute, other attributes cannot substitute for arrival order if the requirement is "preserve original order."

**Stability is not sorting by a secondary key.** If the comparator checks only score, equal-score records are tied; a stable sort keeps original order. If the comparator checks score then ID, ordering by ID is a **new comparator rule**, not stability. Both choices may yield the same output on some examples, yet their semantics differ.

### Quick Counterexample for Swap-Based Selection Sort

Given records `[(2,A), (2,B), (1,C)]`, selection sort swaps the minimum `(1,C)` with the first slot `(2,A)`, producing `[(1,C), (2,B), (2,A)]`. `A` before `B` flipped to `B` before `A`, so the **direct-swap** version is unstable.

A classic stable algorithm on arrays is **merge sort** when its merge step prefers the left-half element on equal keys. **Insertion sort** is stable when it shifts preceding elements only if their key is **strictly greater than** the key being inserted, never shifting equal-key elements.

## 3. Comparison Table of Common Choices

The bounds below describe **common array implementations**, assuming `O(1)` comparison cost. When a comparator is expensive (e.g., comparing long strings), actual time must include comparator cost. Do not treat the table as a guarantee for every version or library.

| Algorithm | Best Time | Average / Expected | Worst Time | Typical Auxiliary Space | Stable? |
| --- | --- | --- | --- | --- | --- |
| Swap selection sort | Θ(n²) | Θ(n²) | Θ(n²) | O(1) | No |
| Insertion sort (shifting) | Θ(n) | Θ(n²) on random data | Θ(n²) | O(1) | Yes if implemented properly |
| Bubble sort with stop flag | Θ(n) | Θ(n²) | Θ(n²) | O(1) | Yes if swapping only on `>` |
| Array merge sort | Θ(n log n) for standard split | Θ(n log n) | Θ(n log n) | O(n) buffer array | Yes if merged properly |
| Array heap sort | Θ(n log n) | Θ(n log n) | Θ(n log n) | O(1) with in-place heap | No |
| Common quick sort | Θ(n log n) | Θ(n log n) expected with suitable pivot | Θ(n²) on unbalanced splits | O(log n) expected stack; O(n) worst case | Usually no |
| TimSort / run-adaptive sort | O(n) on favorable data | O(n log n) | O(n log n) | Up to O(n) | Yes |

**Clarifying common points of confusion:**

- **Big-O differs from actual runtime.** `O(n log n)` usually beats `O(n²)` for large `n`, yet an algorithm with high setup, allocation, or comparator overhead can be slower at very small `n`.
- **Quicksort has many variants.** The `Θ(n log n)` average bound depends on pivot choice, partitioning, input distribution, and analysis model; poor pivot choice can cost `Θ(n²)`. Randomization, pivot sampling, or switching to heapsort on deep recursion are common remedies, yet you must specify which variant provides which guarantee.
- **Heapsort has a strong worst-case time bound** and `O(1)` auxiliary space on arrays, though it is generally unstable and can exhibit less cache-friendly memory access than some alternatives.
- **Array merge sort** cleanly achieves stability and `Θ(n log n)` even on unfavorable inputs, trading off an `O(n)` buffer array.
- **TimSort** exploits pre-ordered segments (*runs*), so it can run faster on nearly sorted data; that does not mean every input takes `O(n)` time.
- **Selection sort** makes few swaps (at most `n−1` actual swaps) yet still performs `Θ(n²)` comparisons — fewer writes do not imply less total computation.

At `n = 100,000`, standard selection sort performs exactly `n(n−1)/2 =` **4,999,950,000** comparisons. That is why it suits teaching or tiny sets rather than serving as a default for large-scale data.

## 4. Input Data Determines Algorithmic Advantage

### 4.1. Small Arrays: Favor Simple, Low-Overhead Algorithms

For a handful or a few dozen elements, **insertion sort** is very easy to implement, uses `O(1)` auxiliary space, is stable, and has tiny setup overhead. Many hybrid sorters also use an insertion-sort variant for small subarrays.

No single cutoff like "`n ≤ 32`" or "`n ≤ 64`" holds across all machines, element types, and comparators; thresholds should be verified in real contexts.

**Selection sort** is also easy to understand, yet scanning the whole suffix every pass prevents it from exploiting nearly sorted data. Choose selection sort to demonstrate minimum-selection invariants, minimize swaps, or meet an explicit problem requirement; do not assume simplicity makes it fastest for small `n`.

### 4.2. Nearly Sorted Arrays: Insertion Sort and Adaptive Sorts

Insertion sort takes each next element and shifts **strictly larger** elements right until finding the insertion slot. On an already ascending array, each element needs one primary check and zero shifts: `Θ(n)` time. With few out-of-order pairs, shifts remain few.

An **inversion** is an index pair `i < j` with `a[i] > a[j]`. In insertion sort shifting one adjacent element at a time, each shift past a larger element removes one inversion. Under a consistent comparator, total shifts equal the key-inversion count; comparisons typically scale as **O(n + inversions)**.

Example:

~~~text
Initial:            [1, 2, 4, 3, 5]
Only one inversion: (4, 3)
Insert 3 before 4:  [1, 2, 3, 4, 5]
~~~

Nearly sorted data arises after one record changes position, when appending a few new items to an ordered list, or when data consists of several ascending *runs*. In such cases, an adaptive sort like TimSort deserves preference over a plain quicksort that ignores runs.

### 4.3. Reversed Arrays or Adversarial Distributions

For `n` distinct elements in descending order, insertion sort performs nearly `n(n−1)/2` shifts, taking `Θ(n²)` time. Quicksort picking **first or last pivot naively** can also split sorted/reversed data into maximally unbalanced parts, leading to `Θ(n²)`.

When inputs might be adversarial or worst-case deadlines are strict, consider:
- Merge sort or heap sort with standard `O(n log n)` worst-case bounds.
- **Introsort:** starts like quicksort, switches to heap sort when recursion gets too deep, and typically adds insertion sort for small ranges. Verify whether a given library actually uses introsort rather than guessing from an API name.
- A well-tested standard library sorter rather than a naive fixed-pivot quicksort.

### 4.4. Many Duplicate Values

When keys take only a few values, especially for objects sharing keys, ask:
- Is **stability** required among records with the same key?
- Under what conditions does the comparator treat two values as tied?
- Does the partitioning scheme handle equal-to-pivot elements efficiently?

Simple two-way quicksort can perform poorly with many equal elements depending on the implementation. **Three-way partitioning (`< pivot, = pivot, > pivot`)** is an effective solution. It does not by itself make quicksort stable; swaps can still reorder equal-key records.

If you only have **integer keys in a small known range**, non-comparison options like counting sort or radix sort may apply, though they carry their own preconditions, space costs, and stability requirements and cannot handle arbitrary comparators directly.

### 4.5. Large Records, Expensive Comparators

Sorting an array of object references differs from repeatedly copying huge records. When records live on disk or have heavy structures, you can:
1. Sort **indices or references** by key instead of moving full payloads.
2. Precompute expensive keys when appropriate (e.g., normalized keys) instead of recomputing on every `compare`.
3. Build a consistent comparator independent of state mutating mid-sort.
4. Favor algorithms making fewer expensive key comparisons, while still weighing writes and auxiliary space.

Measure performance on realistic data: with identical comparison counts, access patterns and data layout can dramatically change runtime.

## 5. Memory: `O(1)` Does Not Mean Zero Cost

Memory analysis should separate:

- **Input storage:** `O(n)` to hold elements or references, present before sorting starts.
- **Algorithm auxiliary space:** buffer arrays, temporary variables, recursion stack, scratch space.
- **Object/structure overhead:** object headers, reference arrays, boxing/unboxing, temporary caches; this can dwarf key size.

### In-Place and Stack Space

**Selection sort, insertion sort, and heapsort** can all be implemented on arrays with `O(1)` auxiliary space. However, **recursive quicksort** typically needs `O(log n)` average/expected stack space on balanced splits and up to `O(n)` under extreme skew, unless bounded by implementation techniques.

**Array merge sort** may need an `O(n)` buffer to merge two halves stably; its recursive form also uses `O(log n)` stack space. If auxiliary space is capped at a few kilobytes, you cannot ignore this buffer just because merge sort's time complexity is good.

### Practical Scenario

An array of 10 million 32-bit integers takes roughly **40 MB** just for the `int` payload (excluding array header overhead), whereas boxed `Integer` objects plus a reference array consume substantially more depending on runtime and allocation. A buffer array of the same length adds significantly to RAM usage.

When RAM cannot hold an extra length-`n` array, options include:
- Using primitive arrays instead of objects where data permits.
- Choosing in-place heap sort when needing an `O(n log n)` bound with low auxiliary space and no stability requirement.
- Sorting **indices** or compact representations when records are large.
- Switching to **external sorting** when data exceeds RAM rather than forcing everything into memory.

**Never claim a library API uses `O(1)` space just because it takes an array and returns `void`.** A method signature reveals nothing about internal temporary buffers.

## 6. Scenarios Requiring Stability and Multiple Keys

When equal-key records must keep their order, choose an algorithm/implementation **with a stability guarantee**. On object arrays, merge sort and TimSort are standard choices. Insertion sort is also stable when properly coded, especially on short sequences.

### Example: Two-Level Priority Sorting

Given records `(name, department, arrivalTime)`, sort by:
1. Department ascending.
2. Within the same department, preserve original arrival order.

If input data is already ordered by arrival time, a **stable sort by department alone** preserves arrival order. Yet if the initial data is **no longer ordered by arrival time**, stability alone cannot reconstruct that order; include arrival time in the comparator or pre-sort first.

For two keys `(department, name)`, there are two ways:
- Direct composite comparator: compare department, then name on ties.
- Stably sort by **secondary key first**, then stably sort by **primary key second**. The second pass preserves secondary order within primary tie groups.

The order **secondary first, primary second** is critical. Reversing it breaks the intended grouping. Two passes also cost more work, so a composite comparator is usually simpler unless intermediate sorted results are needed.

### Why Is "Just Appending Original Index to the Key" a Trade-Off?

Sorting by `(primaryKey, originalIndex)` lets even an unstable algorithm produce stability-equivalent output, since composite keys become unique. Yet:
- The comparator changes semantics from "primary key only" to "primary key then original index."
- Original indices must be stored or derived accurately, potentially increasing memory.
- If callers expect preserving **current** order after prior sorts, which moment defines "original index" must be clear.

This technique does not make the underlying algorithm itself stable.

## 7. Java 17: Choosing the Right Sorting API for the Data Type

In Java, prefer standard APIs for **solving practical problems** rather than rolling your own sorting algorithm outside learning contexts.

### 7.1. Primitive Arrays

`Arrays.sort(int[])`, `Arrays.sort(long[])`, `Arrays.sort(double[])`, etc. sort arrays directly in each type's natural order. In JDK 17, primitive sorting algorithms are tuned by type and implementation details, such as dual-pivot quicksort techniques. **Do not assume a stability contract for `int[]`**: two equal `int` values carry no distinct identity or secondary order to preserve.

Notes:
- `Arrays.sort(int[])` mutates the input array in-place and returns `void`.
- If source ordering metadata sits in a **parallel** array, sorting `int[]` alone breaks pairing with the other records. Sort objects containing all fields or sort an index array and apply the permutation.
- Never assume the library always uses classic quicksort, heapsort, or strictly in-place space just from the name `sort`. Read the contract and, if needed, the exact JDK version's documentation.

### 7.2. Object Arrays

`Arrays.sort(T[], Comparator)` guarantees **stable sort**: elements evaluated as equal by the comparator never reverse relative order. When sorting Comparable objects by natural order, `Arrays.sort(Object[])` also guarantees stability by contract.

In Java 17, object-array sorting typically exploits pre-ordered runs (TimSort family). That is an implementation detail subject to change across JDK versions; the **stability contract** is what application code should rely on.

Other APIs:
- `List.sort(comparator)` performs a stable sort per the `List` contract; `Collections.sort(list, comparator)` is also stable.
- With `Comparator.comparingInt`, `thenComparing`, and `Comparator.naturalOrder()`, ensure the comparator obeys a consistent ordering relation.
- Avoid `(a, b) -> a.score() - b.score()` because subtraction can overflow `int`. Use `Integer.compare` or `Comparator.comparingInt`.
- If key values can be null, specify a policy upfront, such as `Comparator.nullsFirst(...)`; do not assume comparators handle null automatically.

**Remember:** a stable algorithm cannot fix a broken comparator. If a comparator is non-transitive, reads mutating state, or returns conflicting results across calls, sorting can produce garbage or fail in some implementations.

## 8. Complete Java 17 Example: Three Distinct Decisions

The program below illustrates:

1. Sorting a **primitive `int[]` array** via `Arrays.sort`.
2. Sorting **records with identity** by priority while keeping original order on ties, using the stability of `Arrays.sort(T[], Comparator)`.
3. Using **insertion sort** on a nearly sorted array while counting comparisons and shifts.

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.StringJoiner;

public class SortingChoiceDemo {
    record Task(String id, int priority) {}
    record Stats(long comparisons, long shifts) {}

    static Stats insertionSort(int[] a) {
        long comparisons = 0;
        long shifts = 0;

        for (int i = 1; i < a.length; i++) {
            int key = a[i];
            int j = i - 1;

            while (j >= 0) {
                comparisons++;
                if (a[j] <= key) {
                    break;
                }

                a[j + 1] = a[j];
                shifts++;
                j--;
            }
            a[j + 1] = key;
        }
        return new Stats(comparisons, shifts);
    }

    static String describe(Task[] tasks) {
        StringJoiner joiner = new StringJoiner(", ");
        for (Task task : tasks) {
            joiner.add(task.id() + ":" + task.priority());
        }
        return joiner.toString();
    }

    public static void main(String[] args) {
        int[] numbers = {5, 1, 4, 1, 3};
        Arrays.sort(numbers);
        System.out.println("primitive=" + Arrays.toString(numbers));

        Task[] tasks = {
            new Task("A", 2),
            new Task("B", 1),
            new Task("C", 2),
            new Task("D", 1)
        };

        Arrays.sort(tasks, Comparator.comparingInt(Task::priority));
        System.out.println("stable=" + describe(tasks));

        int[] nearlySorted = {1, 2, 4, 3, 5};
        Stats stats = insertionSort(nearlySorted);
        System.out.println("insertion=" + Arrays.toString(nearlySorted)
                + " comparisons=" + stats.comparisons()
                + " shifts=" + stats.shifts());
    }
}
~~~

Save as **SortingChoiceDemo.java** and run with **JDK 17 or later**:

~~~bash
javac SortingChoiceDemo.java
java SortingChoiceDemo
~~~

Exact output:

~~~text
primitive=[1, 1, 3, 4, 5]
stable=B:1, D:1, A:2, C:2
insertion=[1, 2, 3, 4, 5] comparisons=5 shifts=1
~~~

**Explanation:**
- The primitive array is sorted ascending, and both `1`s remain present; duplicates are not lost.
- The `Task` comparator inspects only `priority`. `B` and `D` share priority 1 so **`B` stays before `D`**; `A` and `C` share priority 2 so **`A` stays before `C`**, matching the object-sort API's stability contract.
- The nearly sorted array has only one inversion: `(4, 3)`. Insertion sort needs **1 shift** (shifting 4 right). Four outer passes make **5 total key comparisons**: 1, 1, 2, and 1 respectively. This is the count for **this specific code**, not a universal bound for every insertion sort.
- In insertion sort, **stopping when `a[j] <= key`** is equivalent to shifting only when `a[j] > key`. Because it never shifts past equal elements, a record-based version written similarly preserves tie order.
- `record` is a Java 17 feature; both records hold immutable fields once constructed. Avoid `int` counters for cumulative comparisons to prevent overflow in large tests.

The demo assumes valid non-null arrays; when designing a library API, define null-argument handling, comparator policies, and preconditions explicitly.

## 9. A Need-Driven Decision Framework

Start with the sequence below instead of trying to memorize a single "fastest" algorithm:

### Step 1 — Do You Actually Need to Sort Everything?

If you only need:
- **Minimum or maximum value:** single `O(n)` array scan.
- **Top-`k` largest elements with `k ≪ n`:** size-`k` min-heap achieves `O(n log(k + 1))` time and `O(k)` space.
- **The k-th ranked element:** selection algorithms like quickselect run in `O(n)` expected time in standard models without sorting everything, mindful of worst-case bounds.
- **Many rank queries on mostly static data:** sort once then use binary search or an index structure.

Sorting everything when only one extremum is needed can be wasted work.

### Step 2 — If Sorting Is Needed, Is Stability Required?

**Yes:** prefer a stable object-sorting API, stable merge sort, or a stable adaptive algorithm. If `O(1)` space and small `n` are required, stable insertion sort may suffice; for large `n`, carefully weigh the memory trade-off.

**No:** heapsort/quicksort and direct primitive sorting become options. However, "stability not required" does not mean "must pick an unstable algorithm"; if a stable API fits all other constraints, it is still fine to use.

### Step 3 — How Much Auxiliary Memory Is Available?

- **RAM permits an `O(n)` buffer:** stable merge sort / TimSort on objects is reasonable when source order matters.
- **Strictly `O(1)` auxiliary space and large `n`:** in-place heapsort offers an `O(n log n)` worst-case bound; stability must be traded off or addressed separately.
- **Input exceeds RAM:** use external merge sort; sort RAM-sized chunks and merge via disk/buffers.

### Step 4 — What Are the Data Characteristics?

- **Very small / nearly sorted:** consider insertion sort or an adaptive sort.
- **Heavy duplicate keys:** watch stability and equal-key handling; avoid poorly partitioning quicksort.
- **Many pre-sorted runs:** run-exploiting algorithms can pay off.
- **Large data without special traits:** prefer standard library sorters optimized and tested for that element type.
- **Expensive comparator:** consider precomputing keys or representations requiring fewer comparator calls.

### Step 5 — Is a Worst-Case Bound Required?

If inputs can be adversarial or exceeding latency bounds has severe consequences, inspect **worst case**, not just average/expected time. Standard merge sort and heap sort have `O(n log n)` bounds; plain quicksort can hit `O(n²)`, though hybrid variants mitigate this.

### Step 6 — Verify Correctness Before Optimizing

For any candidate, verify **ordering**, **multiset preservation**, **stability** when needed, **peak memory**, **runtime on target data**, and **edge cases**. Use representative workloads rather than benchmarking a single random array.

## 10. Concrete Selection Scenarios

| Scenario | Direction of Choice | Do Not Overlook |
| --- | --- | --- |
| 30 integers, nearly ascending | Insertion sort or standard API | Tiny array; no need to custom-write without reason |
| 2 million `int`s ascending, no metadata | `Arrays.sort(int[])` | Primitive data; measure RAM and actual runtime |
| Student records keeping order on equal scores | Stable object sort / merge sort | Compare score, preserve original order within tied score groups |
| Large array needing `O(n log n)` worst case and ~`O(1)` aux space | In-place heapsort | Unstable; constant factors and cache behavior may be worse |
| Many pre-ordered runs, object array | Adaptive sort like TimSort | Evaluate real runs and merge buffers |
| Array with heavy duplicate keys | Well-behaved standard sort, or three-way partitioning if writing quicksort | Do not infer stability from three-way partitioning |
| Data file too big to fit in RAM | External merge sort | I/O, fan-in, buffers, temp files, and tie order |
| Only the 100 largest values out of millions | 100-element min-heap | No need to sort everything |

### Example Decision with Conflicting Constraints

A service must sort 5 million records by score, **strictly stably**, while allowing only a few MB of auxiliary memory. "Standard array merge sort" gives a good time bound and stability yet typically needs `O(n)` auxiliary memory; in-place heapsort is unstable. Neither constraint may be dropped simply to fit a familiar algorithm.

Options to evaluate are: can memory budget be raised, can a compact reference/offset structure be used, should we switch to a disk-backed strategy, or does a more complex in-place stable sort fit actual constraints? **Stating conflicts explicitly** is part of sound engineering design.

## 11. Sorting Data Larger Than RAM: Why Must I/O Be Considered?

When data exceeds available RAM, an `O(n log n)` in-memory bound does not reflect disk read/write cost. The standard method is **external merge sort**:

1. Read a RAM-sized batch of records as a **chunk**.
2. Sort the chunk in RAM with a suitable algorithm.
3. Write the sorted chunk to a temporary file as a **run**.
4. Read the head of each run and perform a **k-way merge** using a minimum-selecting structure (e.g., min-heap), keeping only small buffers per run.
5. Write the merged stream to output; multiple merge rounds may be needed if the run count exceeds the simultaneous open-file limit.

The goal is sequential block access, minimizing read/write passes and avoiding expensive random disk seeks. Choose chunk size, merge fan-in, open file count, and buffer sizes based on RAM and storage hardware.

If **global stability** is required, preserve **original arrival order** when equal-key records come from different runs. One way is adding secondary key `(originalRunOrder, positionInRun)` for equal keys and sorting stably when creating runs; or attaching each record's original sequence number. A heap comparing only the primary key without a tie-breaker **does not preserve** original order on its own.

## 12. Verifying Correctness and Meaningful Benchmarking

### 12.1. Correctness Test Suite

Include these input shapes:

- **Empty and singleton:** `[]` and `[5]`.
- **Ascending:** `[1,2,3,4]`; **reversed:** `[4,3,2,1]`.
- **Duplicate keys:** `[2,2,1,1]`; all equal `[7,7,7]`.
- **Negatives and extremes:** `[Integer.MAX_VALUE, 0, Integer.MIN_VALUE]`.
- **Nearly sorted:** `[1,2,4,3,5]`; concatenated ascending runs.
- **Skewed distributions:** many identical values plus a few outliers.
- **Records with equal keys:** test identities and original order explicitly, not just sorted keys.

To test a custom implementation, clone the input, sort the clone with a suitable standard API, and check both output equality **and multiplicity preservation**. If stability is required, attach IDs/arrival indices to confirm equal-key groups stay in order. Comparing against a library is a **test oracle**, yet you still need invariants to prove correctness across all valid inputs.

### 12.2. Benchmarking

Java performance measurements must account for **JIT compilation, warmup, GC, allocations, caches, and system noise**. For serious comparisons, use JMH or a harness with warmup, multiple iterations, and statistics rather than a single `System.nanoTime()` call.

In particular:
- Give each run an **identical fresh copy** of the data. If algorithm A sorts the array in-place first, algorithm B receives an already sorted array and the comparison is unfair.
- Test multiple distributions: random, nearly sorted, reversed, heavy duplicates, real production traces.
- Separate **data generation/loading**, **key computation**, **sorting**, **input copying**, and **output formatting**; measure what you actually aim to optimize.
- Monitor **peak memory** and GC activity under tight RAM budgets.
- Never extrapolate a single `n` or single machine to every deployment environment.

Benchmarks guide implementation selection, while complexity analysis predicts scalability and worst-case behavior.

## 13. Common Pitfalls When Choosing an Algorithm

**"O(n log n) is always faster than O(n²)."** False for tiny `n` or special data shapes; for large `n`, complexity remains a crucial foundation. Account for constants, comparators, cache locality, and distribution.

**"Quicksort is always O(n log n)."** Plain quicksort has a `Θ(n²)` worst case. Expected `O(n log n)` relies on pivot/distribution assumptions and is no substitute for a worst-case guarantee.

**"Ascending order is enough."** If equal-key records must keep their order, a key-ascending output that scrambles records still violates the specification.

**"Merge sort always uses O(1) space."** Standard array merge sort typically needs an `O(n)` buffer; other variants exist and must be analyzed separately.

**"In-place means zero RAM needed."** The input array still occupies memory; recursive algorithms also use stack frames and runtimes have overhead.

**"Two equal `int` values carry inherent arrival order."** No. Only records/metadata give an observable stability requirement.

**"Nearly sorted data makes selection sort fast."** Selection sort still performs `Θ(n²)` comparisons. Insertion sort is what exploits low inversion counts via fewer shifts.

**"If stability isn't needed, you must pick an unstable algorithm."** False. Stability is an extra guarantee; if a stable API meets time and memory constraints, using it is completely valid.

**"Returning `a − b` is a fast integer comparator."** Subtraction can overflow; use `Integer.compare` or Java comparator builders.

**"One benchmark on a random array is enough."** False: many algorithms are sensitive to pre-sorted data, duplicate keys, distributions, comparator cost, and memory.

**"Sort means only ascending order."** Specifications can require descending order, multiple keys, stability, null handling, locale collation, or custom rules. Define comparators and postconditions precisely.

## 14. Practice Questions and Guided Answers

**Exercise 1 — choosing by near-sortedness.** A 20-element array has only one adjacent pair out of order. Compare insertion sort and selection sort.

*Guidance:* Insertion sort needs very few shifts; comparisons are nearly linear. Standard selection sort still compares `20×19/2 =` **190** times, even with few swaps.

**Exercise 2 — stability.** Given `[(3,A),(1,B),(3,C),(1,D)]`, sort ascending by number while keeping initial order on ties. What must the result be?

*Answer:* `[(1,B),(1,D),(3,A),(3,C)]`. Output `[(1,D),(1,B),(3,A),(3,C)]` is ascending by key yet unstable.

**Exercise 3 — memory.** There are 2 million elements and no length-`n` auxiliary array is allowed. The problem requires `O(n log n)` worst case and does not require stability. Which algorithm fits?

*Answer:* In-place heapsort meets the time bound and `O(1)` auxiliary space. Still evaluate practical throughput and input storage limits.

**Exercise 4 — multiple keys.** A list is already sorted by name. You want it sorted by department, preserving name order within each department. How do you do this with two sort passes?

*Answer:* The final pass must be a **stable sort by department** to preserve the established name order. If not originally sorted by name, stably sort by name first and then by department; or use a composite `(department, name)` comparator.

**Exercise 5 — Java.** Why does `Arrays.sort(Task[], Comparator.comparingInt(Task::priority))` keep `B` before `D` when both tasks share priority?

*Answer:* The object-array overload guarantees **stable sort**. The comparator considers `B` and `D` equal by priority, so relative input order is preserved.

**Exercise 6 — data exceeding RAM.** There is 100 GB of data and only 2 GB of RAM. Why not pick heapsort solely because it uses `O(1)` auxiliary space?

*Answer:* In-place heapsort assumes random access in RAM; when data sits on disk, I/O dominates cost. External merge sort with RAM-sized runs and block-based merging is typically far more suitable.

**Exercise 7 — only top-k needed.** Out of one million numbers, only the 50 largest are needed in any order. Must you sort everything?

*Answer:* Not necessarily. A min-heap holding 50 candidates uses `O(n log 50)` time and `O(50)` extra memory, usually cheaper than sorting everything.

## Remember

**Choosing a sorting algorithm** starts from the specification — what data, what ordering, whether stability is required — before weighing average/worst-case time, memory overhead, and practical performance.

- **Insertion sort:** simple, in-place, stable when implemented cleanly, effective for small or nearly sorted arrays; `O(n²)` worst case.
- **Merge sort / TimSort:** strong when stability or exploiting runs is needed, typically trading auxiliary space.
- **Heapsort:** `O(n log n)` worst case, `O(1)` auxiliary space on arrays, yet unstable.
- **Quicksort:** often fast with good partitioning, yet worst-case behavior and duplicate handling must be addressed.
- **Java 17 APIs:** `Arrays.sort(int[])` is convenient for primitives; `Arrays.sort(Object[], Comparator)` guarantees stability for records.
- **Data exceeding RAM:** consider external sorting and I/O costs, not just in-memory Big-O.

A strong choice does not merely produce the right order; it also **preserves data, satisfies stability and resource limits**, and clearly documents accepted trade-offs.