# Adaptive cost based on inversions or sorted runs

Two sequences with the same \(n\) elements can differ greatly in how close they are to sorted order. A nearly sorted sequence can often be processed much faster than a completely shuffled sequence. Analysis in terms of \(n\) alone does not reflect this difference. Adaptive analysis introduces parameters that describe input structure, such as the number of inversions \(I\) or the number of contiguous sorted runs \(r\).

Insertion sort takes \(O(n+I)\) time: each inversion corresponds to one element shift during insertion. Natural mergesort detects existing non-decreasing runs and merges them, achieving \(O(n(1+\log r))\) where \(r\) is the number of such runs. The two bounds measure two different forms of disorder. The number of inversions reflects pairwise order reversals between elements; the number of runs reflects the structure of contiguous already-ordered regions.

This lesson belongs to the **Parameters and Data Properties** chapter of the course analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also considering lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, the learner can:

- Define the number of inversions \(I\) and the number of non-decreasing runs \(r\).
- Analyze insertion sort in terms of the number of inversions rather than only \(n\).
- Analyze natural mergesort in terms of the number of sorted runs.
- Choose an algorithm based on the type of disorder in the data.
- Distinguish adaptive bounds from worst-case bounds in input size.
- Evaluate comparison, shift, memory, and data-reading costs.
- Design experiments to test the relationship among \(n\), \(I\), \(r\), and running time.

## 1. Why might using only n not be enough?

Let \(n\) denote the number of elements in the sequence. The \(O(n^2)\) bound for insertion sort describes the worst case, but it does not say that every sequence requires quadratic time.

Consider two sequences with the same 8 elements:

\[
A=[1,2,3,4,5,6,7,8]
\]

\[
B=[8,7,6,5,4,3,2,1]
\]

Sequence \(A\) is already sorted. Insertion sort only needs to scan through the sequence and confirm that each element is not smaller than the preceding element. Sequence \(B\) has many out-of-order pairs, so insertion sort must shift many elements.

With the same \(n=8\), the actual work is very different. We need an additional parameter to describe the degree of disorder.

Two useful parameters:

- \(I\): the number of inversions in the sequence.
- \(r\): the number of maximal contiguous non-decreasing runs.

An adaptive algorithm whose time bound depends on such parameters is called an adaptive algorithm. An adaptive bound indicates how well the algorithm exploits existing structure in the input.

## 2. Number of inversions

For a sequence \(A=(a_1,\ldots,a_n)\), an index pair \((i,j)\) is an inversion if:

\[
1\leq i<j\leq n
\quad\text{and}\quad
a_i>a_j
\]

The number of inversions:

\[
\boxed{
I(A)=
|\{(i,j):i<j,\ a_i>a_j\}|
}
\]

If keys are distinct:

- An ascending sequence has \(I=0\).
- A sequence with only one pair out of order has \(I=1\).
- A descending sequence has \(I=n(n-1)/2\), which is the maximum number of inversions.

When duplicate keys exist, equal pairs are not counted as inversions. The definition uses the strict condition \(a_i>a_j\).

### 2.1. Example of computing the number of inversions

Given:

\[
A=[2,4,1,3]
\]

The inversions are:

- \((2,1)\): value 2 appears before 1.
- \((4,1)\): value 4 appears before 1.
- \((4,3)\): value 4 appears before 3.

Therefore:

\[
I(A)=3
\]

When sorting in ascending order, these three pairs must reverse their relative order. The number of inversions thus measures a form of distance from the sequence to ascending order.

## 3. Number of contiguous non-decreasing runs

A contiguous non-decreasing run is a segment:

\[
A[l..r]
\]

satisfying:

\[
a_l\leq a_{l+1}\leq\cdots\leq a_r
\]

We partition the sequence into maximal non-decreasing runs, meaning a run cannot be extended to the left or right while preserving non-decreasing order. Let \(r\) be the number of such runs.

A simple way to determine \(r\): start a new run at every position \(i\) where:

\[
a_i>a_{i+1}
\]

Thus:

\[
\boxed{
r=1+|\{i:1\leq i<n,\ a_i>a_{i+1}\}|
}
\]

For \(n\geq1\), we have \(1\leq r\leq n\).

### 3.1. Example

Given:

\[
A=[1,3,5,\ 2,4,\ 0,7,9]
\]

The maximal non-decreasing runs are:

- \([1,3,5]\)
- \([2,4]\)
- \([0,7,9]\)

Therefore \(r=3\).

If the entire sequence is already ascending, \(r=1\). If the sequence is strictly descending, each element forms its own run and \(r=n\).

## 4. Relationship between I and r

Each starting point of a new run corresponds to an adjacent decreasing pair of elements:

\[
a_i>a_{i+1}
\]

This pair \((i,i+1)\) is an inversion. Decreasing points occur at distinct positions, so they create distinct inversions.

Therefore:

\[
\boxed{r-1\leq I}
\]

Consequences:

- If \(I=0\), then \(r=1\): the sequence is already non-decreasing.
- If \(I\) is small, the number of non-decreasing runs is also small.
- If \(r\) is small, \(I\) can still be very large.

Example:

\[
A=[5,6,7,8,\ 1,2,3,4]
\]

There are two non-decreasing runs so \(r=2\). However, each of the first four elements is greater than each of the last four elements, creating \(4\cdot4=16\) inversions. Thus \(I=16\).

Conversely:

\[
B=[2,1,4,3,6,5]
\]

has three inversions, each between two adjacent elements, and has four non-decreasing runs:

\[
[2],\ [1,4],\ [3,6],\ [5]
\]

Here \(I=3\), \(r=4\). The sequence has few inversions yet a larger number of non-decreasing runs.

The two parameters are related but cannot completely replace each other.

## 5. Insertion sort adapted to the number of inversions

Insertion sort maintains a sorted prefix. Each subsequent element is inserted into its proper position in that prefix.

Pseudocode:

~~~text
INSERTION-SORT(A, n):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

The strict comparison condition \(A[j]>key\) preserves stability for equal keys: an element equal to the key being inserted is not shifted past an equal element that appeared earlier.

## 6. Why does the number of shifts equal I?

Consider inserting element \(A[i]\) into the sorted prefix \(A[0..i-1]\).

The loop shifts right every earlier element whose key is greater than key. Each shifted element corresponds to an index \(j<i\) satisfying:

\[
A[j]>A[i]
\]

That is an inversion whose right element is at position \(i\).

Each inversion \((j,i)\) is processed exactly once, during the insertion of \(A[i]\). No other insertion processes that pair again. Therefore, the total number of element shifts is exactly:

\[
\boxed{\text{shifts}=I}
\]

This result assumes insertion sort uses element-by-element shifting as in the pseudocode and does not count writing the key element into its final position as an inversion shift.

## 7. O(n+I) time bound of insertion sort

Each outer iteration processes one element, so there are \(n-1\) insertions. For each insertion:

- Reading and storing key takes \(O(1)\).
- Each shift corresponds to one inversion.
- Checking the while-loop stopping condition adds at most a constant number of comparisons beyond the number of shifts.
- Writing key to its correct position takes \(O(1)\).

The total number of shifts is \(I\), and the total number of insertions is \(n-1\). Therefore:

\[
\boxed{T_{\text{insertion}}(n,I)=O(n+I)}
\]

In the standard implementation, the number of comparisons is also bounded by \(O(n+I)\). Auxiliary memory is \(O(1)\).

### 7.1. Special cases

**Already ascending sequence:** \(I=0\). Each insertion needs only one check and stops:

\[
T(n,0)=\Theta(n)
\]

**Nearly ascending sequence:** if \(I=O(n)\), time is:

\[
T(n,I)=O(n)
\]

**Strictly descending sequence:** \(I=n(n-1)/2\), so:

\[
T(n,I)=O(n^2)
\]

This is an adaptive bound covering both favorable inputs and the worst case.

## 8. Lower bound related to the number of inversions

For sorting algorithms based on swapping two adjacent elements, a single adjacent swap of two distinct elements changes the number of inversions by exactly one unit. To transform a sequence with \(I\) inversions into an ascending sequence, at least \(I\) adjacent swaps are required.

Insertion sort performs exactly \(I\) shifts of elements past larger elements. Therefore, the number of shifts is optimal within the class of adjacent-swap sorting algorithms.

One must not extend this conclusion to a lower bound of \(I\) comparisons for all sorting algorithms. An algorithm using comparisons and non-adjacent moves can eliminate many inversions in a single operation. \(I\) describes the degree of disorder and gives a tight bound on adjacent swaps, not a universal lower bound for every sorting model.

## 9. Natural mergesort adapted to the number of runs r

Natural mergesort exploits contiguous already-ordered runs. Instead of splitting the array into fixed-size segments from the start, the algorithm scans to detect maximal non-decreasing runs and then merges them.

Steps:

1. Scan the sequence from left to right to identify the \(r\) non-decreasing runs.
2. Merge adjacent runs into larger runs.
3. Continue merging level by level until only one run remains.

If \(r=1\), the sequence is already non-decreasing and the algorithm can stop after one scan pass.

### 9.1. Detecting runs

Pseudocode:

~~~text
DETECT-RUNS(A, n):
    runs = empty list
    start = 0

    for i = 0 to n - 2:
        if A[i] > A[i + 1]:
            append A[start .. i] to runs
            start = i + 1

    if n > 0:
        append A[start .. n - 1] to runs

    return runs
~~~

Each element is read a constant number of times. Therefore:

\[
T_{\text{detect}}(n)=O(n)
\]

The scan can also count \(r\) without creating copies of the runs yet.

## 10. Merging two sorted runs

Suppose we have two sorted runs:

\[
L=(l_1,\ldots,l_p),\qquad
R=(r_1,\ldots,r_q)
\]

We use two indices to compare the first unpicked element of each run, place the smaller element into the output, and advance the corresponding index. When one run runs out of elements, copy the remainder of the other run.

Pseudocode:

~~~text
MERGE(L, R):
    i = 0
    j = 0
    output = empty array

    while i < length(L) and j < length(R):
        if L[i] <= R[j]:
            append L[i] to output
            i = i + 1
        else:
            append R[j] to output
            j = j + 1

    append remaining elements of L to output
    append remaining elements of R to output
    return output
~~~

The merge preserves order because each step takes the smallest of the two remaining leading elements. Each element is placed into the output exactly once, so the time to merge two runs totaling \(p+q\) elements is:

\[
T_{\text{merge}}(p,q)=O(p+q)
\]

With an approach using an auxiliary buffer, temporary memory is also \(O(p+q)\).

## 11. O(n log r) bound of natural mergesort

After detecting the initial \(r\) runs, we merge pairs of adjacent runs. Each level reduces the number of runs by approximately half:

\[
r,\quad
\left\lceil\frac r2\right\rceil,\quad
\left\lceil\frac r4\right\rceil,\quad\ldots,\quad1
\]

The number of merge levels does not exceed:

\[
\lceil\log_2 r\rceil
\]

At each level, the runs being merged do not overlap in elements. The total length of all runs at a level does not exceed \(n\), so the total merge cost per level is \(O(n)\).

Therefore:

\[
T_{\text{merge-levels}}=O(n\log r)
\]

Combining with the run-detection cost:

\[
\boxed{
T_{\text{natural-merge}}(n,r)
=O(n(1+\log r))
}
\]

Writing \(1+\log r\) ensures the formula still accurately reflects the linear scan cost when \(r=1\). For \(r\geq2\), the bound is often written concisely as \(O(n\log r)\).

With a standard merge strategy using a buffer, auxiliary memory is \(O(n)\). Memory can be reduced using more complex in-place merge techniques, but their cost and stability must be analyzed separately.

## 12. Natural mergesort example with three runs

Given:

\[
A=[1,3,5,\ 2,4,\ 0,7,9]
\]

Three runs are detected:

\[
R_1=[1,3,5],\quad
R_2=[2,4],\quad
R_3=[0,7,9]
\]

At the first level:

- Merge \(R_1\) and \(R_2\) into \([1,2,3,4,5]\).
- Carry \(R_3\) over to the next level since there is no fourth pair.

At the next level:

- Merge \([1,2,3,4,5]\) with \([0,7,9]\).
- The result is \([0,1,2,3,4,5,7,9]\).

There are only \(\lceil\log_2 3\rceil=2\) merge levels. Each level processes at most \(n=8\) elements in total.

## 13. Two parameters reflect two different structures

Insertion sort and natural mergesort are both adaptive, but they exploit different structures:

| Algorithm | Primary parameter | Time bound | Structure exploited |
|---|---|---|---|
| Insertion sort | Number of inversions \(I\) | \(O(n+I)\) | Number of out-of-order pairs of elements |
| Natural mergesort | Number of non-decreasing runs \(r\) | \(O(n(1+\log r))\) | Contiguous already-ordered regions |

If \(I\) is small, insertion sort usually wins because the number of shifts is small. If \(r\) is small but the runs lie in distant value ranges and create many inversions between runs, natural mergesort can be more efficient.

Example:

\[
A=[100,101,\ldots,199,\ 0,1,\ldots,99]
\]

The sequence has two non-decreasing runs, so \(r=2\), yet has \(100\cdot100=10\,000\) inversions between the two runs. Insertion sort takes time proportional to \(n+I\), whereas natural mergesort needs only a number of merge levels proportional to \(\log r\).

Conversely, if there are only a few scattered inversions, insertion sort can process the sequence in nearly linear time.

## 14. Adaptive bounds do not mean worst-case bounds

Since:

\[
0\leq I\leq\frac{n(n-1)}2
\]

the insertion sort bound:

\[
O(n+I)
\]

becomes \(O(n^2)\) in the worst case.

Similarly:

\[
1\leq r\leq n
\]

so the natural mergesort bound:

\[
O(n(1+\log r))
\]

becomes \(O(n\log n)\) in the worst case.

When \(I=0\) or \(r=1\), the algorithm still needs \(\Omega(n)\) time if it must read the entire arbitrary sequence. Thus, a linear bound is appropriate and one cannot expect constant time merely because the data is already sorted.

## 15. Choosing an algorithm based on data

A practical strategy can choose an algorithm based on input size and structure:

- For small arrays, insertion sort has low constants and minimal auxiliary memory.
- For nearly ascending arrays, insertion sort has a good bound in terms of \(I\).
- For data consisting of a few already-ordered runs, natural mergesort exploits \(r\).
- For general data, a sorting algorithm with an \(O(n\log n)\) worst-case guarantee may be more suitable.

An algorithm should not be chosen based solely on one data sample. If \(I\) and \(r\) are unknown, they can be estimated via a linear scan, though the scan cost must be added to total time. Measuring structure beforehand can pay off if it helps choose an algorithm that saves more work than the measurement cost.

## 16. Combining adaptive strategies

A sorting system can combine multiple strategies:

1. Scan to detect ordered runs.
2. For very small runs, use insertion sort to complete or extend the run.
3. Merge runs according to a balanced or size-based schedule.
4. Choose switching thresholds based on the practical cost of comparisons and moves.

This is the idea appearing in practical sorting algorithms such as Timsort: identifying runs, exploiting already-ordered segments, using binary insertion sort or variants for small segments, and then merging runs according to rules designed to control depth and cost.

A specific implementation may use a different run definition, such as detecting both ascending and descending runs. If reversing descending runs, stability must be watched carefully: reversing a non-increasing run containing equal elements can change their relative order. A safe handling method is to reverse only strictly decreasing runs or use rules compatible with the stability specification.

One should not directly assign all guarantees of Timsort to the simple natural mergesort in this lesson. The \(O(n(1+\log r))\) bound here is proven for the number of non-decreasing runs and the balanced merge schedule described.

## 17. Memory and data-movement costs

Two algorithms can have similar comparison times yet differ in memory:

| Component | Insertion sort | Natural mergesort |
|---|---|---|
| Auxiliary memory | \(O(1)\) | Usually \(O(n)\) with merge buffer |
| Element moves | Possibly \(I\) shifts | Each merge level processes \(O(n)\) elements in total |
| Stability | Yes if shifting only on \(>\) | Yes if preferring elements from the left run on equality |
| Adaptive bound | In terms of \(I\) | In terms of \(r\) |

If elements are large records, movement cost can be substantial. One can sort an array of indices or references instead of moving entire records, but then index memory and indirect access cost must be included.

In the I/O model, natural mergesort may need to read and write the entire sequence at each merge level. If data is larger than memory, the number of passes and block I/Os can dominate runtime. Bounds in terms of comparison counts do not fully describe this cost.

## 18. Measuring I and r empirically

To evaluate adaptive algorithms, measure both input structure and running time:

- \(n\): number of elements.
- \(I\): number of inversions.
- \(r\): number of maximal non-decreasing runs.
- Number of comparisons.
- Number of element shifts or moves.
- Auxiliary memory and allocated bytes.
- Running time and variance across measurements.

Counting \(r\) takes one \(O(n)\) scan. Counting \(I\) exactly by comparing every pair takes \(O(n^2)\), which can skew a benchmark if used during measurement. A Fenwick tree or order-statistic tree can be used to count inversions in \(O(n\log n)\), though that cost must still be separated from the time of the algorithm under test.

Multiple data groups should be generated:

1. Already ascending sequences: \(I=0,r=1\).
2. Nearly ascending sequences with a few local swaps.
3. Sequences with few ascending runs whose value ranges are strongly reversed.
4. Random sequences.
5. Descending sequences.
6. Sequences with many duplicate keys.

These groups help examine how the algorithm reacts to \(I\) and \(r\), rather than comparing only on random data.

## 19. Workflow for analyzing an adaptive algorithm

When analyzing an algorithm whose cost depends on input structure:

1. Keep \(n\) as the baseline size.
2. Clearly define the adaptive parameter, such as \(I\) or \(r\).
3. Determine the minimum and maximum values the parameter can attain.
4. Express the cost of each operation in terms of that parameter.
5. Count the total number of times special operations occur.
6. Add the scan or preprocessing cost required to recognize the structure.
7. Check bounds when the input is already ordered and in the worst case.
8. Determine memory, number of moves, and I/O.
9. Compare against another algorithm exploiting a different parameter.
10. Measure empirically on workloads with controlled \(I,r\).

An adaptive bound is meaningful when the parameter is defined independently of the implementation and reflects a property of the input, rather than merely the loop iteration count of the algorithm itself.

## 20. Common pitfalls

- **Confusing inversions with adjacent decreasing points.** \(I\) counts all out-of-order pairs; \(r-1\) counts only adjacent decreasing pairs.
- **Claiming \(I\) is small if and only if \(r\) is small.** Only \(r-1\leq I\) holds; few runs do not force few inversions.
- **Ignoring the initial scan cost.** The algorithm must read the sequence to identify runs or check order.
- **Saying insertion sort takes only \(O(I)\).** When \(I=0\), \(O(n)\) is still needed to read and verify the sequence.
- **Writing natural mergesort as \(O(n\log r)\) without handling \(r=1\).** The run-detection pass must be included, so write \(O(n(1+\log r))\) or separate the case.
- **Using an unbalanced merge schedule while still claiming \(\log r\) levels.** The bound requires a merge schedule with controlled depth.
- **Equating comparison counts with move counts.** The two quantities can differ and have different hardware costs.
- **Counting inversions with a quadratic algorithm in benchmarks and forgetting to exclude its cost.** The measurement tool can be more expensive than the algorithm under study.
- **Ignoring duplicate keys and stability.** Comparison conditions and run-reversal methods can alter the order of equal elements.
- **Assuming every Timsort variant has the exact bound of the simple algorithm here.** One must use the exact run definition and merge rules of each implementation.

## 21. Practice exercises

**Exercise 1.** Compute the number of inversions of the sequence \(A=[3,1,2,5,4]\).

**Answer hint:** The inversions are \((3,1)\), \((3,2)\), \((5,4)\). Therefore \(I=3\).

**Exercise 2.** How many maximal non-decreasing runs does the sequence \(A=[2,4,6,1,3,5]\) have? How many inversions does it have?

**Answer hint:** The two runs are \([2,4,6]\) and \([1,3,5]\), so \(r=2\). Every element in the first run is greater than every element in the second run, so \(I=3\cdot3=9\). This example shows that few runs do not imply few inversions.

**Exercise 3.** Exactly how many elements does insertion sort shift when sorting a sequence with \(I=25\) inversions, under the element-by-element shifting implementation?

**Answer hint:** Each inversion is processed exactly once when the right element is inserted into the sorted prefix. The total number of shifts is 25; overall time is bounded by \(O(n+25)\).

**Exercise 4.** A sequence has \(n=1,024\) elements and \(r=8\) non-decreasing runs. At most how many merge levels does natural mergesort need under a balanced pairwise schedule? What is the time bound?

**Answer hint:** The number of levels is \(\lceil\log_2 8\rceil=3\). Each level takes \(O(n)\), plus the run-detection pass, so the total is \(O(n(1+\log_2 r))=O(n)\) for fixed \(r=8\).

## Conclusion

The number of inversions \(I\) and the number of non-decreasing runs \(r\) describe two different structural forms of an input. Insertion sort exploits the number of inversions because each inversion causes exactly one shift, achieving \(O(n+I)\). Natural mergesort exploits pre-existing sorted runs, detecting them in \(O(n)\) and merging through \(O(\log r)\) levels, achieving \(O(n(1+\log r))\). The relation \(r-1\leq I\) shows that the two parameters are connected but not equivalent. When choosing or evaluating an algorithm, identify the type of disorder in the data, include structure-detection costs, and account for comparisons, moves, memory, and I/O.
