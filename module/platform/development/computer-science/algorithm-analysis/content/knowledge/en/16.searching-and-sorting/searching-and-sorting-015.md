# Comparing stability, in-place behavior, and key comparison costs

When evaluating sorting algorithms, knowing only that the running time is \(O(n\log n)\) or \(O(n^2)\) is often not enough to choose a suitable algorithm. Two algorithms with the same asymptotic number of comparisons can differ in the number of data moves, auxiliary memory, and how they handle elements with equal keys. If key comparisons are expensive, such as comparing long strings or applying locale-specific collation rules, the cost of each comparison can also dominate total running time.

Three properties that need to be analyzed separately are:

- **Stability:** elements with equivalent keys preserve their initial relative order.
- **In-place behavior:** the algorithm uses very little auxiliary memory outside the input data region, according to a convention that should be stated clearly.
- **Key comparison cost:** the time and number of comparisons performed to determine the order between two elements.

These three properties are independent. An algorithm can be stable yet require an auxiliary array; it can be in-place yet unstable; or it can reduce the number of comparisons while still performing many data moves. Analyzing each property properly helps select an algorithm suited to the data and practical constraints.

## 1. Learning objectives

After this lesson, you can:

- Define stability based on key equivalence order.
- Distinguish equal keys from two identical objects.
- Explain why stability matters when sorting multi-field records.
- Determine whether a sorting algorithm is stable from how it handles elements with equal keys.
- Define in-place behavior by the amount of auxiliary memory and distinguish stack memory.
- Compare stability and in-place behavior as two independent axes.
- Separately analyze the number of comparisons, number of writes, number of swaps, and auxiliary memory.
- Model cost when key comparison does not take constant time.
- Choose ways to reduce comparison cost by preprocessing or storing extracted keys.
- Evaluate common sorting algorithms by time, memory, and stability.
- Recognize when non-comparison algorithms are more suitable.

## 2. Stability of a sorting algorithm

A sorting algorithm is **stable** if any two elements with equivalent keys still appear in the same relative order as in the input.

Suppose each record has two fields:

\[
(\text{score},\text{submission time}).
\]

We sort only by score. If two people have the same score, a stable algorithm must preserve the submission-time order already present in the input data.

Example input:

| Initial position | Name | Score |
|---:|---|---:|
| 1 | An | 8 |
| 2 | Binh | 6 |
| 3 | Chi | 8 |
| 4 | Dung | 6 |
| 5 | Ha | 9 |

Sorting in ascending order by score with a stable algorithm:

| Position after sorting | Name | Score |
|---:|---|---:|
| 1 | Binh | 6 |
| 2 | Dung | 6 |
| 3 | An | 8 |
| 4 | Chi | 8 |
| 5 | Ha | 9 |

Binh still comes before Dung because both have score 6 and Binh came first in the input. An still comes before Chi because both have score 8 and An came first in the input.

An unstable algorithm may return Dung before Binh or Chi before An and still be considered correctly sorted by the score key. The order among elements with the same key is not constrained by the ordinary sorting requirement.

### 2.1. Formal definition

Let \(a_i\) be the element at position \(i\) in the input. The comparison function inspects only the key \(key(a)\). Two elements are key-equivalent if neither element is considered smaller than the other under the ordering relation being used.

For all \(i<j\), if \(a_i\) and \(a_j\) are key-equivalent, a stable algorithm must place \(a_i\) before \(a_j\) in the output.

Stability is relative to the comparison relation used by the algorithm. Two objects do not need to be identical in every data field; only their sort keys need to be equivalent.

### 2.2. Equivalent keys do not mean identical records

Consider two records:

\[
a=(\text{score}=8,\text{id}=A17),
\]

\[
b=(\text{score}=8,\text{id}=B24).
\]

If the algorithm compares only the score field, the two records are key-equivalent even though their IDs differ. Stability requires preserving the original order between \(a\) and \(b\).

If the comparison function uses both score and ID, the two records may no longer be equivalent. In that case, stability is evaluated with respect to the new total ordering relation.

### 2.3. Why is stability useful?

Stability is important when:

- Sorting a list by score while wanting to keep the original entry order among people tied in score.
- Sorting transactions by time after already sorting them by account.
- Displaying products by price while keeping the previous ranking order among products of the same price.
- Sorting data by multiple keys using multiple stable sorting passes.
- Processing events with the same timestamp when their order of occurrence must be preserved.

If the relative order of equal-key elements is meaningful to the application, stability is a functional requirement, not merely an implementation detail.

## 3. How to check whether an algorithm is stable

To determine stability, examine how the algorithm handles two elements with equal keys.

An intuitive test is to tag elements with their input order:

\[
[(4,A),(2,B),(4,C),(2,D)].
\]

When sorting in ascending order by the first component, the stable result must be:

\[
[(2,B),(2,D),(4,A),(4,C)].
\]

If the result has \(D\) before \(B\), or \(C\) before \(A\), the algorithm has changed the relative order of a group with equal keys.

### 3.1. Condition in insertion sort

Insertion sort is usually implemented by shifting elements larger than the new key to the right:

~~~text
for i = 1 to n - 1:
    x = A[i]
    j = i - 1

    while j >= 0 and A[j] > x:
        A[j + 1] = A[j]
        j = j - 1

    A[j + 1] = x
~~~

The condition uses strict greater-than, not greater-than-or-equal. When \(A[j]\) equals \(x\), the loop stops and the new element is placed after the existing element with the same key. Therefore, relative order is preserved.

If the condition is changed to greater-than-or-equal, equal-key elements can be shifted to the right. The new element can jump past equal-key elements that preceded it, causing the algorithm to lose stability.

### 3.2. Condition in bubble sort

Bubble sort can be stable if it swaps two adjacent elements only when the left element is strictly greater than the right element.

~~~text
if A[j] > A[j + 1]:
    swap(A[j], A[j + 1])
~~~

If two keys are equal, they are not swapped. Because only strictly inverted pairs are exchanged, the order of equal-key elements is preserved.

If a greater-than-or-equal condition is used, equal-key elements can swap past one another, and stability is no longer guaranteed.

### 3.3. Long-distance swaps can break stability

An algorithm can move an element across multiple positions in a single swap. That can cause two equal-key elements to cross over each other even though each step still places one key into its proper region.

For example, selection sort selects the smallest element in the unsorted region and swaps it with the first element of that region. This swap can move another element past an equal-key element.

Therefore, stability cannot be inferred merely from the fact that an algorithm uses key comparisons or eventually produces an ascending sequence. One must check the relative order of equal-key elements across every operation.

## 4. Stability in multi-key sorting

Suppose we need to sort an employee list by:

1. Department ascending.
2. Within the same department, salary descending.
3. If department and salary are equal, preserve the initial order.

There are two approaches.

### 4.1. Using a single full comparator

We define a lexicographic order on the key tuple:

\[
(\text{department ascending},\text{salary descending},\text{initial position ascending}).
\]

If the initial position is included in the key, every element is distinguished by a secondary component. Even an unstable algorithm can produce the desired order because the comparator explicitly specifies how ties are broken.

This approach requires storing the initial position or an equivalent sequence identifier.

### 4.2. Multi-pass sorting with a stable algorithm

Another approach is:

1. Perform a stable sort by salary descending.
2. Perform a stable sort by department ascending.

After the second pass, departments are grouped in order. Because the second pass is stable, the salary order established within each department group is preserved. Thus the result satisfies both keys.

General rule: when sorting by multiple keys over multiple passes, process lower-priority keys first and higher-priority keys last, using a stable algorithm on each pass.

### 4.3. If a full comparator is used, is stability still needed?

If the comparator already specifies the order for every case, including the final tie-breaker, stability is no longer needed to determine the outcome between distinct records. However, if the comparator treats two records as equivalent and the application requires keeping the input order, the algorithm must still be stable.

We should distinguish the order specified by the comparator from stability: the comparator determines which element comes first; stability preserves the input order among elements that the comparator treats as equivalent.

## 5. In-place behavior

A sorting algorithm is called in-place when it uses the input data region to perform the sort and needs only a very small amount of auxiliary memory.

Under the strict definition commonly used, an in-place algorithm uses:

\[
O(1)
\]

auxiliary memory beyond the input array.

For example, an algorithm can swap two elements using one temporary variable:

~~~text
temp = A[i]
A[i] = A[j]
A[j] = temp
~~~

The temporary variable occupies only a fixed amount of memory, independent of \(n\).

### 5.1. Auxiliary memory and input memory

When analyzing memory, we should separate:

- **Input storage memory:** the region holding the \(n\) initial elements.
- **Auxiliary memory:** additional memory allocated to support the algorithm.
- **Stack memory:** space used for recursive function calls or local variables.

If an algorithm creates an extra array of size \(n\), auxiliary memory is \(O(n)\), even if the final result can be copied back into the input array.

If the algorithm uses only a few index variables and temporary variables, auxiliary memory can be \(O(1)\).

### 5.2. Is the recursion stack counted?

There are two conventions in textbooks and analysis frameworks:

- Under the strict definition, all auxiliary memory, including the recursion stack, is counted.
- In some presentations, an algorithm is still called in-place if it does not allocate a large auxiliary array, even if it uses \(O(\log n)\) stack space.

To avoid ambiguity, it is good practice to report clearly:

\[
S_{\text{aux}}(n)=
S_{\text{explicit}}(n)+S_{\text{stack}}(n).
\]

For example, in-place partitioning quicksort can use only \(O(1)\) auxiliary variables per call, yet the recursive version has \(O(\log n)\) average stack space and \(O(n)\) worst-case stack space. A version with a strategy that processes the smaller segment first can bound stack depth in some designs.

### 5.3. In-place does not mean data is unchanged

An in-place algorithm usually modifies the order of elements directly inside the input array. It can swap or overwrite old positions after preserving the needed values.

In-place does not mean:

- Using no temporary variables.
- Using no stack.
- Performing no allocations at all.
- Leaving the input array unmodified.

This property describes the amount of auxiliary memory, not immutability of the input data.

## 6. Stability and in-place behavior are two independent properties

Stability cannot be deduced from in-place behavior or vice versa.

| | Stable | Unstable |
|---|---|---|
| **In-place** | Typical insertion sort; bubble sort with strict swap condition | Heapsort; standard selection sort; standard partitioning quicksort |
| **Not strictly in-place** | Typical array merge sort; stable counting sort; stable LSD radix sort | Some sorting variants using auxiliary partitioning or result arrays that do not preserve equal-key order |

The table lists common implementations, not impossibility limits. There exist algorithm variants that alter memory characteristics or stability by changing how partitioning, data movement, or storage is done.

### 6.1. Stability does not necessarily require an auxiliary array

Insertion sort is a clear example: it is stable and needs only one temporary variable and a few indices. Thus it is incorrect to assume every stable algorithm requires \(O(n)\) auxiliary memory.

### 6.2. In-place does not mean few data moves

An algorithm can use \(O(1)\) auxiliary memory yet perform a great many swaps. Heapsort is an example: it sorts in place but can perform a substantial number of writes or swaps.

Conversely, merge sort usually uses an \(O(n)\) auxiliary array, yet can have efficient comparison counts and memory access patterns. Choosing an algorithm requires looking at memory, number of moves, and access patterns together.

## 7. Key comparison cost

In the basic model, each comparison of two keys is assumed to take \(O(1)\). This assumption fits fixed-size machine integer keys with direct comparison.

However, many applications use keys with non-constant comparison cost:

- Text strings can be long.
- Lexicographic comparison may have to read a long prefix before finding a differing character.
- Language-specific comparison rules may require normalization or collation table lookups.
- Keys that are large integers can span many bits.
- A comparator may compare multiple fields or compute keys from records.

Let \(c_{\text{cmp}}(a,b)\) be the cost of comparing two elements \(a,b\). The total comparison cost of the algorithm is:

\[
C_{\text{weighted}}
=
\sum_{(a,b)\in\mathcal C}
c_{\text{cmp}}(a,b),
\]

where \(\mathcal C\) is the multiset/set of element pairs compared by the algorithm.

If every comparison has cost at most \(L\), and the algorithm performs \(C(n)\) comparisons, we have:

\[
T_{\text{compare}}(n)=O(C(n)L).
\]

If the cost varies across key pairs, the weighted sum above describes it more accurately than multiplying by an average constant.

### 7.1. String example

Suppose each key is a string of maximum length \(L\). Lexicographic comparison can stop at the first differing character. In the worst case, two strings match across nearly their entire prefix and require reading \(O(L)\) characters.

Therefore:

\[
c_{\text{cmp}}=O(L).
\]

A comparison-based sorting algorithm performing \(O(n\log n)\) comparisons has a comparison time of:

\[
O(nL\log n)
\]

in the worst case if every comparison requires \(O(L)\).

If strings usually differ within the first few characters, practical cost can be lower. However, when analyzing the worst-case bound, one must use the prefix length that may have to be inspected.

### 7.2. Multi-field comparator

Suppose records have the fields:

\[
(\text{last name},\text{first name},\text{date of birth},\text{id}).
\]

The comparator compares last name first, then first name if last names match, then date of birth, then ID. The cost of one comparison depends on how many fields must be examined and the comparison cost of each field.

If the first field usually distinguishes most records, the comparator can return early. If many records share the leading fields, the number of checked fields increases.

A good analysis should state the structure of the comparator rather than treating every call as a free atomic operation.

## 8. Separating comparison cost from movement cost

A sorting algorithm does not only compare keys. It also reads, writes, swaps, or copies elements.

Let:

- \(C(n)\): number of comparisons.
- \(M(n)\): number of element moves or writes.
- \(c_{\text{cmp}}\): average cost or upper bound of one comparison.
- \(c_{\text{move}}\): cost of moving one element.
- \(S(n)\): auxiliary memory.

A simple model is:

\[
T(n)
=
O(C(n)c_{\text{cmp}}+M(n)c_{\text{move}}).
\]

If comparisons and moves have significantly different costs, counting only comparisons can lead to the wrong choice.

### 8.1. When records are large

Suppose each element is a large record containing many fields and attached payload. Swapping two records can require moving many bytes.

One optimization is to create an array of indices or pointers, sort this small array by the key, and then access records in the new order. That reduces the number of moves of large records, at the cost of \(O(n)\) auxiliary memory for the indices or pointers.

If the required output is a physically sorted array of records, one still has to apply the final permutation to the data or provide an indirection layer.

### 8.2. When comparison is more expensive than movement

If keys require string normalization or complex computation, a comparison can be more expensive than a swap. In that case one can:

- Compute a derived key once per element.
- Store the derived key together with the original index.
- Sort by the precomputed derived key.
- Use the original index to break ties if needed.

This turns repeated recomputation of the same key into a single preprocessing step, in exchange for auxiliary memory and the cost of writing the derived keys.

### 8.3. When movement is more expensive than comparison

If records are very large while keys are small, one can sort indices or pointers to reduce movement. One can also choose an algorithm with fewer writes, even if the number of comparisons is slightly higher.

Some systems separate keys and records: they sort an array of keys paired with references to records, moving only the references. One must account for the added indirection access cost and memory of the reference array.

## 9. Comparing common sorting algorithms

The following table describes typical array-based variants:

| Algorithm | Typical / worst-case time | Auxiliary memory | Stable? |
|---|---|---:|---|
| Insertion sort | Best \(\Theta(n)\), worst \(\Theta(n^2)\) | \(O(1)\) | Yes, if shifting only strictly larger keys |
| Bubble sort | Worst \(\Theta(n^2)\) | \(O(1)\) | Yes, if swapping only on strict greater-than |
| Selection sort | \(\Theta(n^2)\) | \(O(1)\) | No, standard swap version |
| Heapsort | \(\Theta(n\log n)\) | \(O(1)\) | No |
| Quicksort | Average \(O(n\log n)\), worst \(O(n^2)\) | Stack average \(O(\log n)\), worst \(O(n)\) | No, standard partitioning version |
| Array merge sort | \(\Theta(n\log n)\) | \(O(n)\) | Yes, if ties are handled properly |
| Counting sort | \(O(n+k)\) | \(O(n+k)\) for the standard stable version | Can be |
| LSD radix sort | Depends on number of digits and range per digit | Typically \(O(n+k)\) per pass | Yes if each pass is stable |

In the table, \(k\) is the key range size or the number of possible values in counting sort or one pass of radix sort. Bounds can vary depending on implementation, data type, and memory model.

### 9.1. Insertion sort

- Stable if equal-key elements are not shifted.
- In-place with \(O(1)\) auxiliary memory.
- Can be very fast on small or nearly sorted arrays.
- Worst-case \(O(n^2)\) due to shifts and comparisons.

Insertion sort is suitable when data is small, nearly ordered, or used inside hybrid algorithms to handle short subarrays.

### 9.2. Selection sort

Selection sort picks the smallest element of the unsorted segment and swaps it with the first position of that segment.

- Uses \(O(1)\) auxiliary memory.
- Performs \(\Theta(n^2)\) comparisons.
- Standard swap version is unstable.
- Number of swaps can be only \(O(n)\).

This shows that the number of writes can be low even when the number of comparisons is large. If data write cost is high, this property can sometimes be valuable. A stable variant can be created by taking the smallest element, shifting the intervening segment right, and inserting at the front; however, the number of moves can increase.

### 9.3. Heapsort

Heapsort builds a heap in the array and repeatedly extracts the extreme element by swapping the root with the last element and restoring the heap.

- In-place with \(O(1)\) auxiliary memory in the typical iterative implementation.
- Worst-case time \(\Theta(n\log n)\).
- Unstable due to swaps between distant positions.

Heapsort is useful when a worst-case \(O(n\log n)\) time bound and strict auxiliary memory limits are required.

### 9.4. Quicksort

Quicksort partitions the array around a pivot element and recursively sorts the two segments.

- Common partitioning versions are unstable.
- Partitioning can be done in place.
- Stack memory depends on recursion depth.
- Average time \(O(n\log n)\), worst-case \(O(n^2)\) if partitioning is repeatedly unbalanced.

Good pivot selection, randomization, or hybrid strategies can reduce the risk of bad inputs. Stack memory should also be reported when evaluating in-place behavior in the strict sense.

### 9.5. Merge sort

Merge sort splits the sequence into small segments, sorts each segment, and merges two sorted segments.

To preserve stability, when two keys in the two halves are equal, the merge must take the element from the left half first. The left half contains elements that appeared earlier in the initial input of that merge.

Array merge sort typically requires an \(O(n)\) auxiliary array, but achieves \(\Theta(n\log n)\) time and stability. Some in-place merging variants exist, though they are more complex and involve other trade-offs.

## 10. Counting sort and radix sort: non-comparison-based

The \(\Omega(n\log n)\) lower bound for comparison-based sorting applies when an algorithm gathers ordering information only through comparisons between keys in the corresponding decision model.

Counting sort and radix sort exploit key-domain structure to bypass the pure comparison model.

### 10.1. Counting sort

If keys are integers in a small range \(0,\ldots,k-1\), counting sort counts how many times each value appears and then constructs the output in order.

The typical stable version:

1. Counts the number of elements for each key.
2. Computes prefix sums to find the target region for each key.
3. Traverses the input in reverse order and places each element into the last available slot for that key.

Reverse traversal together with updating the cumulative position preserves the original order among elements with the same key.

Time:

\[
O(n+k),
\]

and the auxiliary memory of the standard stable version is \(O(n+k)\).

Counting sort is appropriate when the key range is small relative to the number of elements. If \(k\) is very large, the count array can consume unreasonable memory.

### 10.2. Radix sort

Radix sort sorts keys digit by digit or by bit groups. For LSD radix sort, passes must use a stable algorithm so that the order established on less significant digits is not destroyed when processing more significant digits.

If there are \(d\) passes, each taking \(O(n+k)\), total time is:

\[
O(d(n+k)).
\]

Radix sort is useful for keys with a finite representation that can be split into digits with small ranges. It is not a general-purpose choice for every key type.

## 11. Comparison lower bound and practical cost

In the comparison-based sorting model, with \(n\) distinct keys, an algorithm must distinguish among \(n!\) possible input orders. A comparison decision tree needs at least:

\[
\log_2(n!)
\]

comparison levels in the worst case.

Using Stirling's approximation:

\[
\log_2(n!)=\Theta(n\log n).
\]

Hence every general comparison-based sorting algorithm requires:

\[
\Omega(n\log n)
\]

comparisons in the worst case.

This lower bound counts comparisons; it does not automatically describe total time when each comparison has a different cost. If string comparisons can cost \(O(L)\), total time can grow by an additional factor related to \(L\).

The lower bound also does not apply directly to algorithms that exploit key domains, such as counting sort or radix sort, because they use information beyond pairwise comparisons.

## 12. Reducing key cost with preprocessing

If keys must be computed from records or repeated comparisons are expensive, we can separate key preparation from the sorting step.

Suppose each record \(a_i\) has a key computed by a function \(f(a_i)\) at cost \(K_i\). If the comparator invokes \(f\) repeatedly, the total key-extraction cost can become large.

One approach is to build pairs:

\[
(f(a_i),i).
\]

Here \(i\) is the original position. Then sort the pairs by the computed key.

### 12.1. Decorate-sort-undecorate

Procedure:

1. **Decorate:** create an auxiliary array holding the computed key and a reference or index to the record.
2. **Sort:** sort the auxiliary array by key.
3. **Undecorate:** read the records in the sorted order or apply the permutation to the original array.

If the key is computed once per element, the extraction cost is:

\[
O\left(\sum_{i=1}^{n}K_i\right).
\]

Afterward, if sorted by an \(O(n\log n)\) algorithm, the number of comparisons on the auxiliary keys is \(O(n\log n)\), which typically costs less than recomputing keys from records.

In return, this approach requires \(O(n)\) auxiliary memory for the keys and indices or references, depending on how they are stored.

### 12.2. Adding the initial index for tie-breaking

If sorting by the pair:

\[
(key(a_i),i),
\]

then the initial index serves as an ascending secondary key. This reproduces a stable order even if the pair-sorting algorithm is unstable, provided the comparator actually compares the indices when primary keys are equal.

This turns an equivalence order into a total order. It does not prove that the underlying algorithm is stable; it encodes the stability requirement into the comparator.

### 12.3. Avoiding key recomputation while minding memory

If records are large, storing derived keys can increase memory usage significantly. One can store only indices and compute keys once into a separate array. One can also use a cache or a normalized key field inside the record if the data lifecycle permits.

The decision should weigh:

- Cost of computing the key.
- Number of times the comparator is called.
- Size of the derived key.
- Number of record moves.
- Permitted auxiliary memory.
- Possibility of reusing keys after sorting.

## 13. Comprehensive analysis of a sorting algorithm

When evaluating an algorithm, one should report at least four quantities:

\[
(C(n),M(n),S(n),\text{Stable?}).
\]

Where:

- \(C(n)\): number of comparisons.
- \(M(n)\): number of data moves or writes.
- \(S(n)\): auxiliary memory.
- Stable?: does the algorithm preserve order among equivalent elements?

If comparison and movement costs are unequal, one can use the model:

\[
T(n)=
\sum_{\text{comparisons}}c_{\text{cmp}}
+
\sum_{\text{moves}}c_{\text{move}}
+
T_{\text{other}}.
\]

For example, with very large records and small keys:

- Algorithm A has few comparisons but many record swaps.
- Algorithm B has more comparisons but sorts only indices.

If moving records is very expensive, Algorithm B can be faster in practice despite having more comparisons.

If the comparator performs complex normalization, the number of comparisons can matter more than moving a few bytes.

### 13.1. Checklist before choosing an algorithm

| Question | Impact on choice |
|---|---|
| Must input order be preserved among equal keys? | Choose a stable algorithm or encode a secondary key |
| What is the maximum auxiliary memory? | Determines whether merge sort or counting sort can be used |
| Do keys have high comparison cost? | Consider preprocessing and caching keys |
| Are records large in size? | Reduce moves by sorting indices or references |
| Is a guaranteed worst-case bound needed? | Consider heapsort or introsort |
| Is the data nearly ordered? | Insertion sort or an adaptive algorithm may be effective |
| Is the key domain small and finite? | Counting sort or radix sort may be suitable |

## 14. Examples of choosing an algorithm by requirements

### Scenario A: Score list needing input order preserved for equal scores

Stability is important. Insertion sort or stable merge sort can satisfy this. If the list is large, merge sort usually offers better time, though it requires \(O(n)\) auxiliary memory in the common array version.

### Scenario B: Very tight auxiliary memory and need for a worst-case bound

Heapsort is an option because it has \(O(n\log n)\) worst-case time and \(O(1)\) auxiliary memory in an iterative implementation. However, it is unstable. If stability is also mandatory, another algorithm or representation must be found that satisfies both constraints.

### Scenario C: Sorting large records by expensive string keys

One can compute and store normalized keys once, then sort indices or references. This reduces the number of string reads and comparisons while limiting movement of full records. Auxiliary memory for keys and indices must be accounted for.

### Scenario D: Keys are integers in a small range

Counting sort can achieve \(O(n+k)\), avoiding the \(O(n\log n)\) bound of comparison-based sorting. If stability is needed, use the cumulative-count and reverse-distribution version.

## 15. Common mistakes

- **Equating equal keys with identical records.** Stability applies to elements that are equivalent under the comparator.
- **Assuming every sorting algorithm is stable.** Output ordered by key does not guarantee relative order among equal keys.
- **Assuming in-place means no temporary variables.** A fixed number of auxiliary variables still fits \(O(1)\).
- **Ignoring the recursion stack.** Stack memory must be reported in a strict evaluation.
- **Assuming stability always requires \(O(n)\) memory.** Insertion sort is stable and in place.
- **Assuming in-place means few writes.** An algorithm can use little memory yet perform many swaps.
- **Counting only comparisons.** Moving large records can dominate running time.
- **Assuming string comparison is always \(O(1)\).** The worst case can require reading \(O(L)\) characters.
- **Recomputing expensive keys on every comparator call.** Keys can be preprocessed and stored.
- **Using the initial index but forgetting to include it in the comparator.** Storing indices alone does not create stability.
- **Using multiple sorting passes without a stable algorithm.** Later passes can destroy the order created by earlier passes.
- **Applying the \(\Omega(n\log n)\) lower bound to every sorting algorithm.** That bound belongs to the comparison-based model; counting sort and radix sort exploit key domains.

## 16. Self-check exercises

### Exercise 1: Checking stability

Input consists of:

\[
[(5,A),(3,B),(5,C),(3,D)].
\]

Sort in ascending order by the numeric key. Which result demonstrates stability?

**Solution.**

\[
[(3,B),(3,D),(5,A),(5,C)].
\]

B must precede D and A must precede C as in the input.

### Exercise 2: Is insertion sort stable?

For insertion sort that shifts elements when \(A[j]>x\), is the algorithm stable? What if this is replaced by \(A[j]\ge x\)?

**Solution.** Using strict greater-than makes the new element stop after equal-key elements, so it is stable. Using greater-than-or-equal can cause the new element to jump past equal-key elements, so stability is no longer guaranteed.

### Exercise 3: In-place behavior

An algorithm uses the input array, one temporary variable, and three index variables, allocating no auxiliary space proportional to \(n\). What is the order of auxiliary memory?

**Solution.** The number of auxiliary variables is constant, so \(S_{\text{aux}}(n)=O(1)\). The algorithm is in-place under the strict definition if there are no other auxiliary structures.

### Exercise 4: Recursion stack

A quicksort uses in-place partitioning but has maximum recursion depth \(n\). What is the worst-case auxiliary memory if the stack is included?

**Solution.** Each call uses a constant amount of memory, but there can be \(n\) simultaneous calls. Worst-case stack memory is \(O(n)\).

### Exercise 5: String comparison cost

An algorithm performs \(O(n\log n)\) comparisons. Each comparison of two strings of length at most \(L\) takes \(O(L)\). What is the time bound for the comparison part?

**Solution.**

\[
O(nL\log n).
\]

### Exercise 6: Choosing how to sort large records

Records are large, keys are small, and \(O(n)\) auxiliary memory is allowed. What is one way to reduce record movement cost?

**Solution.** Create an array of indices or references, sort that array by key, and then access the records in the new order or apply the final permutation. Auxiliary memory of \(O(n)\) must be accounted for.

### Exercise 7: Multi-key sorting

Suppose we want to sort by city first, then by full name within each city in two passes. Which order should be performed if both passes use a stable algorithm?

**Solution.** Stable sort by full name first, then stable sort by city. The second pass groups by city while preserving the full-name order within each group.

### Exercise 8: Comparison lower bound

Why does counting sort not contradict the \(\Omega(n\log n)\) lower bound of comparison-based sorting?

**Solution.** Counting sort exploits a finite integer key domain and directly counts occurrences instead of relying solely on pairwise comparisons. Thus it falls outside the model where the comparison decision-tree lower bound applies.

## 17. Conclusion

Stability, in-place behavior, and key comparison cost describe three distinct aspects of sorting algorithms. Stability preserves input order among elements that are equivalent under the comparator. In-place behavior bounds auxiliary memory and requires stating clearly whether the recursion stack is counted. Comparison cost should be evaluated alongside the number of moves because large records or expensive comparators can dominate running time.

Insertion sort is an example that is stable and in place, but has quadratic worst-case time. Heapsort is in place with an \(O(n\log n)\) worst-case bound, but is unstable. Array merge sort is usually stable and runs in \(O(n\log n)\) time, in exchange for linear auxiliary memory. Counting sort and radix sort exploit key-domain structure to avoid the general comparison model.

When choosing an algorithm, first determine requirements on the order of equal keys, memory limits, record size, comparator cost, and number of data writes. Only then compare time bounds. A model that separates comparisons, moves, and auxiliary memory will yield decisions better suited to real workloads.
