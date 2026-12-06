# Why non-comparison algorithms can beat comparison-model lower bounds

When studying sorting, we often encounter the conclusion that every sorting algorithm requires at least \(\Omega(n\log n)\) comparisons in the worst case. This conclusion holds for the **comparison-based sorting model**, in which an algorithm learns ordering relationships between keys only through queries such as \(a_i<a_j\), \(a_i=a_j\), or \(a_i>a_j\). It is not a lower bound for every algorithm that can run on a computer.

If keys are integers in a known small range, an algorithm can use the key value as an array index. If keys can be split into digits, an algorithm can process them digit by digit. If the data has a suitable distribution, an algorithm can distribute elements into buckets. These approaches exploit the structure of the data instead of only asking which of two elements comes before the other. Therefore, they can sort in \(O(n+k)\), \(O(d(n+b))\), or linear expected time under appropriate assumptions.

This lesson belongs to the **Searching and Sorting** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This topic directly connects lower bounds to the model of computation, the input value domain, and the assumptions an algorithm is allowed to exploit.

## Learning objectives

After this lesson, you can:

- State the \(\Omega(n\log n)\) lower bound and the assumptions of the comparison-based sorting model.
- Explain why non-comparison algorithms do not contradict that lower bound.
- Analyze counting sort, radix sort, and bucket sort in terms of time, memory, and applicability conditions.
- Distinguish worst-case time, expected time, and key-domain-dependent time.
- Identify cases in searching that can exploit direct addressing, hashing, or key structure.
- Choose a model and algorithm suited to the practical data domain.

## 1. Lower bound of comparison-based sorting

### Decision tree model

Suppose there are \(n\) distinct elements and the algorithm is only allowed to compare two keys. Each comparison can lead to two basic branches: the true or false outcome of the relation being queried. The entire execution can be represented by a decision tree:

- Each internal node is a comparison.
- Each edge represents a possible outcome.
- Each leaf represents a final output of the algorithm.

With \(n\) distinct elements, there are \(n!\) possible input orderings. To always return the correct ascending order, the algorithm must distinguish all \(n!\) cases. Hence the decision tree must have at least \(n!\) leaves.

A binary tree of height \(h\) has at most \(2^h\) leaves. It follows that:

\[
2^h\geq n!
\quad\Longrightarrow\quad
h\geq \log_2(n!)
\]

By Stirling's approximation:

\[
\log_2(n!)=n\log_2 n-\Theta(n)
=\Omega(n\log n)
\]

Because the height of the tree is the maximum number of comparisons along a path, every sorting algorithm based solely on comparisons requires \(\Omega(n\log n)\) comparisons in the worst case.

### What does this lower bound say?

A lower bound states the limit of a **model**. It does not say that every sorting program, for every data type and every operation, must take \(n\log n\) steps.

The comparison model treats keys as objects that can only be queried for order relations. This model does not permit an algorithm to directly use a key's numerical value to index into an array, extract digits, or compute a bucket position from the value domain.

If the input consists of integers in a small range, the information "the key equals 7" can be used directly. This is stronger information than the answer to the question "is this key smaller than that key?". An algorithm using that information belongs to a computational model richer in operations than the pure comparison model.

### Why is there no contradiction?

Suppose an algorithm sorts integers from 0 to 99 by counting the occurrences of each value. The algorithm does not need to determine the order of every pair of elements. It simply reads each value, increments the corresponding counter, and outputs the values in counter-index order.

The algorithm can run in \(O(n+100)\), yet this does not refute the decision-tree lower bound. It uses the assumption that keys belong to a small integer domain and the array-indexing operation. That assumption and operation lie outside the pure comparison model.

## 2. Two models to distinguish

| Aspect | Comparison model | Key-exploiting model |
| --- | --- | --- |
| Information used | Comparison outcomes between keys | Values, digits, key domain, or key structure |
| Primary operations | Comparisons and swaps/moves | Array indexing, counting, digit extraction, bucket distribution |
| Assumptions on keys | Ordered; no small value domain required | Often requires integers, finite-length keys, or suitable distribution |
| Typical bound | \(\Omega(n\log n)\) comparisons in the worst case | Can be linear in n and the domain/representation size |
| Examples | Merge sort, heap sort, quicksort | Counting sort, radix sort, bucket sort |

The name "non-comparison-based" does not mean the algorithm performs absolutely zero comparisons. It means the output order is not determined solely by a decision tree of pairwise key comparisons. An implementation may still compare indices, bucket boundaries, or elements within a bucket.

## 3. Counting sort: counting by value domain

### Idea

Counting sort is suitable when keys are integers in a small range, such as from 0 to k. Instead of comparing pairs, the algorithm creates a count array in which count[v] stores how many times value v appears.

For example, given the array:

~~~text
A = [4, 2, 2, 8, 3, 3, 1]
~~~

The count array shows:

| Value | Number of occurrences |
| ---: | ---: |
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 1 |
| 5 | 0 |
| 6 | 0 |
| 7 | 0 |
| 8 | 1 |

Reading the count array from smallest to largest index and outputting each value according to its occurrence count produces:

~~~text
[1, 2, 2, 3, 3, 4, 8]
~~~

### Basic version

~~~text
counting_sort_values(A, k):
    count = array of k + 1 zeros

    for x in A:
        count[x] = count[x] + 1

    output = empty array
    for value from 0 to k:
        repeat count[value] times:
            append value to output

    return output
~~~

The first loop reads n elements. The second loop iterates over k+1 values and writes a total of exactly n elements. Therefore:

\[
T(n,k)=\Theta(n+k),\qquad
S(n,k)=\Theta(n+k)
\]

If \(k=O(n)\), the running time is \(O(n)\). If k is much larger than n, initializing and scanning the count array can cost k steps and k memory cells even when the data has few elements.

### Negative keys and shifted key domains

If keys lie in the interval \([L,U]\), each key x can be mapped to index \(x-L\). Then the number of count slots needed is:

\[
k=U-L+1
\]

The algorithm still runs in \(O(n+k)\) time. One should check subtraction and array size to avoid integer overflow or out-of-bounds/excessive allocation.

### Sorting records and stability

The basic version only outputs key values. In many problems, each element is a record containing a key and associated data, for example:

~~~text
(diem = 8, ten = "An")
(diem = 5, ten = "Binh")
(diem = 8, ten = "Chi")
~~~

We want to sort records by score while preserving the original order of records with the same score. An algorithm with this property is called **stable**.

To make counting sort stable:

1. Count the number of occurrences of each key.
2. Convert the count array into prefix sums. After this step, each position indicates how many elements have a key no greater than that key.
3. Traverse the input from right to left, placing each record into the last available slot for its key in output.
4. Decrement the key's counter after each placement.

~~~text
stable_counting_sort(A, k):
    count = array of k + 1 zeros
    for record in A:
        count[record.key] += 1

    for v from 1 to k:
        count[v] += count[v - 1]

    output = array of length n
    for i from n - 1 down to 0:
        v = A[i].key
        output[count[v] - 1] = A[i]
        count[v] -= 1

    return output
~~~

The stable version uses an extra output array of size n, so it still has \(O(n+k)\) time and \(O(n+k)\) auxiliary memory. Traversing from right to left is the condition that keeps records with the same key in their proper relative order.

## 4. Radix sort: sorting digit by digit

### Idea

Radix sort sorts keys whose representation consists of multiple digits or bit groups. Instead of comparing two whole keys, the algorithm sorts pass by pass on each digit. Each pass must use a stable sorting algorithm so that the order established in previous passes is preserved.

In LSD radix sort (least significant digit first), we process the least significant digit first and move progressively to the most significant digit. For example, in base 10:

~~~text
Input:  [170, 45, 75, 90, 802, 24, 2, 66]

Sau lượt hàng đơn vị:
[170, 90, 802, 2, 24, 45, 75, 66]

Sau lượt hàng chục:
[802, 2, 24, 45, 66, 170, 75, 90]

Sau lượt hàng trăm:
[2, 24, 45, 66, 75, 90, 170, 802]
~~~

In the example, each pass groups elements by the current digit while keeping the relative order of elements with the same digit. Thanks to stability, the ordering from previously processed digits remains in effect.

### Pseudocode

~~~text
LSD_radix_sort(A, d, base):
    for position from least_significant to most_significant:
        stable_sort A by digit(A, position) in range 0..base-1
    return A
~~~

Counting sort is commonly used for each pass because a digit's domain has only base values.

### Complexity analysis

Let n be the number of keys, d be the number of digits or bit groups to process, and b be the radix (base), i.e., the number of possible values in one digit.

One pass of counting sort takes \(O(n+b)\). There are d passes, hence:

\[
T(n,d,b)=O(d(n+b))
\]

Using an output array and a count array, auxiliary memory is typically \(O(n+b)\). For fixed-length keys where d and b are constants, running time grows linearly in n.

### Example with 32-bit keys

A 32-bit unsigned integer can be split into four groups of 8 bits each. Then d=4 and b=256. Each pass scans n elements alongside a 256-slot count array:

\[
T(n)=O(4(n+256))=O(n)
\]

The constant of four passes and memory overhead still need to be accounted for in practical comparisons. Choosing a larger digit group reduces the number of passes but enlarges the count array; choosing a smaller group makes the count array more compact but increases the number of passes.

### Conditions and limitations

- LSD radix sort requires a stable algorithm for every pass.
- Keys must have a finite representation and efficient digit extraction.
- Negative keys, floating-point numbers, or variable-length strings require appropriate encoding and ordering rules.
- If the number of digits d grows with key size, d cannot be treated as a constant in the analysis.
- If the digit range b is too large, initialization and memory costs per pass can make radix sort unattractive.

For negative numbers, one way to handle them is to map their representation onto an order where the bits of signed keys reflect arithmetic order; another way is to separate negative and non-negative groups and combine them under a clear rule. One should not apply radix sort verbatim to signed bit representations while ignoring arithmetic order.

## 5. Bucket sort: distributing by value intervals

### Idea

Bucket sort divides the value range into multiple intervals, places each element into the corresponding bucket, sorts each bucket internally, and then concatenates the buckets in order. The algorithm leverages assumptions about the data distribution.

For example, if real numbers lie in the interval \([0,1)\), we can divide the interval into n equal buckets. A value x is placed into bucket:

\[
\operatorname{bucket}(x)=\lfloor nx\rfloor
\]

After distribution, each bucket is sorted, and bucket contents are concatenated from smallest to largest index.

### Pseudocode

~~~text
bucket_sort(A, n):
    create n empty buckets

    for x in A:
        i = floor(n * x)
        append x to buckets[i]

    for each bucket:
        sort bucket locally

    concatenate buckets in index order
~~~

The code above assumes all values belong to \([0,1)\). If the input has domain \([L,U)\), values must be normalized over that interval and boundary values handled separately so as not to access out of bounds of the bucket array.

### Time analysis

Let \(n_i\) be the number of elements in the i-th bucket. Distribution cost is \(O(n+k)\), where k is the number of buckets. If each bucket uses insertion sort, internal sorting cost can be bounded by:

\[
\sum_{i=1}^{k} O(n_i^2)
\]

Since \(\sum_i n_i=n\), the worst case occurs when nearly all elements fall into the same bucket. Then the running time can be \(O(n^2)\).

If elements are nearly uniformly distributed and the number of buckets is proportional to n, each bucket has a constant expected number of elements. Then the total expected internal sorting cost is \(O(n)\), so the expected running time of bucket sort is linear.

This conclusion depends on the distribution assumption. Bucket sort does not carry a linear guarantee for every input.

### When is bucket sort suitable?

- Values lie in a continuous domain or can be normalized into intervals.
- The input distribution is relatively uniform or has a known distribution model.
- The number of buckets can be chosen to avoid a few buckets becoming overly crowded.
- The cost of allocating and concatenating buckets is acceptable.

If data clusters in a small region, many elements may pile into the same bucket. This can be improved by choosing bucket boundaries according to an estimated distribution, though the cost of estimating and maintaining boundaries must be counted.

## 6. Comparing the three non-comparison algorithms

| Algorithm | Main assumption | Time | Typical auxiliary memory | Main risk |
| --- | --- | --- | --- | --- |
| Counting sort | Integer keys in a small domain of k+1 values | \(O(n+k)\) | \(O(n+k)\) if stable output is needed | Key domain too wide |
| LSD radix sort | Keys have d digits, each with b values; stable sub-passes | \(O(d(n+b))\) | \(O(n+b)\) | Many passes, key representation, and radix choice |
| Bucket sort | Values follow a suitable distribution over bucketed domain | Expected \(O(n+k)\) under suitable distribution assumption; worst-case can be \(O(n^2)\) | \(O(n+k)\) | Bucket imbalance |

These formulas are typical models. Actual running time also depends on how buckets are stored, allocation strategy, record size, locality, and copying cost.

## 7. Searching can also exploit key domains

Lower bounds for searching depend on input information and the types of queries an algorithm is allowed to make.

### Searching in an unsorted array

Without additional information, to be certain a value does not appear, an algorithm may have to inspect all n elements. The worst-case lower bound is \(\Omega(n)\), and linear search achieves \(O(n)\).

### Searching in a sorted array

If the array is sorted and the algorithm only compares the key against the middle element, binary search eliminates roughly half of the search region after each comparison. The time is \(O(\log n)\). In the comparison-based search model on a sorted sequence, distinguishing positions or confirming an element's absence requires \(\Omega(\log n)\) comparisons in the worst case.

### Direct-address table

If keys are integers in a small domain \([0,U-1]\), one can create a marker array or an array storing positions:

~~~text
present = array of U false values

for x in input:
    present[x] = true

query(x):
    return present[x]
~~~

Looking up a valid key takes \(O(1)\) under the array-access model. In return, the structure requires \(O(U)\) memory and initialization can take \(O(U)\) time. If there are only n keys while U is very large, a direct-address table wastes memory.

If a key can appear multiple times, a counter can be stored at each index. If records must be stored, each slot can hold a list of records carrying that key.

### Hash table

A hash table maps keys to buckets using a hash function. When the hash function distributes keys well and the load factor is controlled, search, insertion, and deletion typically run in \(O(1)\) expected time.

However:

- Collisions can always occur because multiple keys can map to the same bucket.
- In the worst case, many keys land in one bucket and operations can become \(O(n)\).
- Expected time depends on assumptions about the hash function, key distribution, and collision resolution.
- A hash table does not inherently maintain key order; traversing in sorted order requires an extra structure or sorting step.

Thus, hashing does not break the comparison-search lower bound. It uses computation on keys and accepts a different guarantee model, typically expected-case rather than a distribution-independent worst-case bound.

### Trie and string keys

For string keys, a trie follows each character from the root to the node representing the string. If the query length is L, lookup time is typically \(O(L)\), not directly dependent on the number of keys n in character count, provided edge access is efficient.

A trie exploits the prefix structure of strings. In return, the number of nodes and memory usage can be large; if every node holds a pointer array for the entire alphabet, overhead can be substantial. Compressed tries or sparse edge tables can reduce memory.

## 8. Lower bounds still matter when faster algorithms are used

A lower bound does not lose its value when we find a faster algorithm for a special case. It helps pinpoint exactly which assumption produces the advantage.

| Situation | Appropriate bound or analysis | Representative algorithm |
| --- | --- | --- |
| Arbitrary keys, comparison-only, sorting needed | \(\Omega(n\log n)\) comparisons in the worst case | Merge sort, heap sort |
| Integer keys in a small domain k | Depends on both n and k | Counting sort |
| Keys with d digits, each having b values | Depends on n, d, and b | Radix sort |
| Nearly uniformly distributed keys on a partitionable domain | Expected-case analysis by distribution | Bucket sort |
| Searching an unsorted array | \(\Omega(n)\) in the worst case without an index | Linear search |
| Searching a sorted array by comparisons | \(\Omega(\log n)\) in the worst case | Binary search |
| Key lookup in a small domain, directly by index | \(O(1)\) per query, \(O(U)\) initialization memory | Direct addressing |
| Lookup via hash table | Expected \(O(1)\), worst-case \(O(n)\) | Hash search |

When an algorithm takes \(O(n+k)\) time, one should not simply write "linear" and ignore k. If k can be much larger than n, actual cost and growth rate in the input can differ completely. Likewise, \(O(d(n+b))\) is nearly linear in n only when d and b are kept bounded.

## 9. Expected-value analysis of bucket sort

Suppose there are n independent elements, each placed into one of k buckets with equal probability. Let \(n_i\) be the number of elements in the i-th bucket. When insertion sort is used inside each bucket, the number of internal comparisons can be bounded by a constant times:

\[
\sum_{i=1}^{k} n_i^2
\]

We have:

\[
\sum_i n_i^2
=\sum_i n_i+\sum_i n_i(n_i-1)
=n+\sum_i n_i(n_i-1)
\]

For each pair of distinct elements, the probability that both fall into the same bucket is \(1/k\). There are \(n(n-1)\) ordered pairs, so:

\[
\mathbb{E}\left[\sum_i n_i(n_i-1)\right]
=\frac{n(n-1)}{k}
\]

Therefore:

\[
\mathbb{E}\left[\sum_i n_i^2\right]
=n+\frac{n(n-1)}{k}
\]

If we choose \(k=\Theta(n)\), the expected expression is \(O(n)\). Adding the distribution and bucket-concatenation costs, the expected running time is \(O(n)\).

This derivation requires the assumption of a nearly uniform distribution and bucket assignments sufficiently close to an independent model. If the input is adversarial or skewed, many elements can land in the same bucket and the internal cost becomes \(\Theta(n^2)\). This is a classic example of the difference between expected-case and worst-case bounds.

## 10. Choosing an algorithm based on input characteristics

Before selecting an algorithm, describe the data using concrete questions:

1. What type are the keys: integers, floating-point numbers, strings, or objects supporting only comparisons?
2. Is the value domain bounded? What is the domain width \(U-L+1\) compared to n?
3. Is the key representation fixed-length? Can digits or bit groups be extracted efficiently?
4. Is the data distribution nearly uniform, heavily skewed, or unknown?
5. Must the relative order of records with the same key be preserved?
6. What is the maximum auxiliary memory allowed?
7. Is a worst-case time guarantee required, or is expected time acceptable?
8. Does the data fit entirely in RAM, or must I/O cost be accounted for?

Some common choices:

| Data characteristics | Suggested direction |
| --- | --- |
| Arbitrary keys, large or unknown domain | Comparison algorithms such as merge sort or heap sort |
| Non-negative integers, small domain | Counting sort |
| Fixed-width integers, multiple digits | Radix sort |
| Real numbers in a normalized interval, nearly uniform distribution | Bucket sort |
| Membership lookup in a small integer domain | Direct-address table |
| General key lookup, order not needed | Hash table |
| Prefix search or strings with shared structure | Trie |

The choices above are starting points. One must account for structure construction cost, the number of queries or sorts to be performed, memory, and update cost when data changes.

### Example 1: sorting exam scores

A system has several hundred thousand records, where each score is an integer from 0 to 100. The key domain has only 101 values, significantly smaller than the number of records. Counting sort takes \(O(n+101)=O(n)\) time and can stably preserve the order of students with the same score.

If sorting by multiple criteria is needed, such as score then student ID, one must define a composite key or a multi-pass sorting order. Stability can help sort multiple keys by priority order: stable sort by the secondary key first, then stable sort by the primary key.

### Example 2: sorting fixed-size numeric identifiers

A dataset contains 32-bit unsigned integer IDs. The value domain can contain billions of values, so counting sort could take far too much memory. Radix sort with four passes, processing 8 bits per pass, needs only a 256-element count array and an output array of size n. This exploits the fixed width of keys rather than allocating an array for the entire value domain.

### Example 3: product lookup

If product codes are consecutive integers in a small domain, a direct-address table can support existence checks or record retrieval in \(O(1)\), at the cost of memory proportional to the code domain. If codes are strings with a wide domain, a hash table is usually more memory-efficient and gives \(O(1)\) expected time, though it does not maintain lexicographic order. If prefix suggestions are needed, a trie may be more appropriate.

## 11. Empirical measurement and system costs

Asymptotic analysis indicates how running time grows as input size increases, but it does not replace measurements on a real system. Non-comparison algorithms can reduce comparisons while using more auxiliary memory, accessing large arrays, or performing multiple passes over the data.

### Factors that should be measured

- Overall running time and the time of each pass.
- Peak auxiliary memory, sizes of count, output, and bucket arrays.
- Number of allocations and initialization cost of auxiliary structures.
- Duplicate key rate, actual key domain, and domain width.
- Distribution of elements across buckets.
- Cache misses, memory bandwidth, and copying cost if measurement tools support them.
- Median latency and high percentiles when consistent response time is needed.

### Designing a fair benchmark

1. Use the same set of records and the same output ordering requirements.
2. Verify whether results are correct, preserve records, and satisfy stability requirements.
3. Measure data preparation cost and sorting cost separately; state clearly whether allocation/initialization steps are included in the results.
4. Test multiple sizes n and multiple domain widths k or U.
5. For bucket sort, test both nearly uniform and skewed distributions to observe the difference between expected and worst-case behavior.
6. For radix sort, benchmark different radix choices because the number of passes and count-table size change.
7. Repeat measurements, warm up the program, and report the runtime, allocator, CPU, memory, and compiler configuration.

In large-scale data processing systems, I/O cost can dominate. Counting sort or radix sort may need to scan and write auxiliary arrays multiple times; if data exceeds RAM, reading/writing these passes to disk can sharply erode the in-RAM speed advantage. In that case, one must analyze block read/write passes, buffer size, and batch processing capability.

## 12. Common misconceptions

- **Thinking every sorting algorithm has an \(\Omega(n\log n)\) lower bound:** that bound applies to the comparison-based sorting model with its corresponding assumptions.
- **Saying counting sort is always linear:** the time is \(O(n+k)\); if the key domain k is very large, the algorithm can spend k time and memory.
- **Ignoring the number of digits in radix sort:** time depends on d and b; it can be considered linear in n only when d and b are bounded.
- **Treating bucket sort as always linear:** the linear result is typically expected-case under distribution assumptions; the worst case can be \(O(n^2)\).
- **Confusing stability with duplicate-key handling:** a stable algorithm preserves the initial relative order of records with equal keys, whereas whether duplicate values are kept or deduplicated is a separate question.
- **Ignoring auxiliary memory:** counting sort, radix sort, and bucket sort can require count arrays, output arrays, or many buckets.
- **Comparing comparison counts instead of total cost:** memory accesses, initialization, copying, and I/O also consume time.
- **Assuming a hash table is ordered:** hashing supports lookup, but does not inherently provide ascending order.
- **Using a key domain without bounds checking:** out-of-range keys can cause invalid array accesses or allocation failures.
- **Treating an expected-case result as a worst-case guarantee:** distribution assumptions must be stated explicitly and match the actual data.

## 13. Reasoning checklist when encountering an algorithm faster than a familiar bound

When encountering an algorithm claimed to run faster than \(\Omega(n\log n)\), check in order:

1. Identify which problem and which model the lower bound was proved for.
2. List the operations permitted by that model.
3. Identify what extra information about keys or distribution the new algorithm uses.
4. Write out all parameters besides n, such as k, U, d, b, or string length L.
5. Distinguish worst-case, average-case, and expected bounds.
6. Account for auxiliary memory and preprocessing cost.
7. Check whether the algorithm preserves records, handles duplicate keys, and satisfies stability.
8. Check assumptions against the real data domain.

If the algorithm uses information or operations outside the lower bound's model, the faster result is not a paradox. If the algorithm strictly adheres to the same model, re-examine the proof, assumptions, or complexity interpretation.

## Conclusion

The \(\Omega(n\log n)\) lower bound limits the number of comparisons of comparison-based sorting algorithms in the worst case. Counting sort, radix sort, and bucket sort can be faster because they exploit key domains, digit representations, or data distributions. Counting sort depends on key-domain width; radix sort depends on the number of digits and the radix; bucket sort typically achieves linear expected time when data is sufficiently uniformly distributed.

In searching, direct-address tables, hash tables, and tries also exploit key structure to achieve costs different from pure comparison-based search. Advantages always come with assumptions and costs: auxiliary memory, preprocessing, stability, collisions, distribution, and I/O. Proper analysis must explicitly state the model, parameters, and type of guarantee before concluding that an algorithm beats a lower bound.
