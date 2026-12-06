# Counting sort by element count and value range

Counting sort is an algorithm that sorts integer keys by counting the number of occurrences of each value within a specified key range. Instead of comparing pairs of elements, the algorithm uses the key value to directly index into a counting array. After obtaining the frequency of each value, we can construct the sorted sequence or compute the final position of each key group.

The cost of counting sort depends simultaneously on two quantities: the number of elements n and the size of the value range k. If keys lie in the integer interval from a to b, then:

\[
k=b-a+1
\]

The standard running time of the algorithm is \(O(n+k)\). Therefore, counting sort can run in linear time in n when k is no larger than a linear multiple of n. If the value range is very wide relative to the number of elements, initializing and scanning the counting array can be more expensive than comparison-based algorithms.

This lesson belongs to the **Searching and Sorting** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies algorithm correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. For counting sort, we must clearly analyze assumptions about the key range, data size, counting array initialization cost, and stability requirements when sorting records.

After this lesson, learners will be able to:

- Describe the counting sort principle and determine the key value range.
- Compute k from the lower bound a and upper bound b of the key range.
- Implement counting sort using a frequency array to sort integer values.
- Implement stable counting sort to sort records by key.
- Explain the role of cumulative sums and reverse traversal of the input.
- Prove correctness and stability of the standard variant.
- Analyze \(O(n+k)\) time and space in terms of n and k.
- Evaluate cases where k is small, k is of the same order as n, and k is much larger than n.
- Handle negative keys via index shifting and avoid overflow errors.
- Compare counting sort with comparison-based sorting, radix sort, and range compression.
- Decide when counting sort is suitable for given data and memory constraints.

## 1. Problem and counting principle

Suppose the input is a sequence of n integers:

\[
A=(A_1,A_2,\ldots,A_n)
\]

Each element lies in a contiguous integer value range:

\[
a\le A_i\le b
\]

We want to produce a sequence B containing the same elements as A in non-decreasing order:

\[
B_1\le B_2\le\cdots\le B_n
\]

Counting sort uses a counting array C. For each value x in the range [a,b], C stores the number of times x appears in A.

To map value x to a 0-based array index, use:

\[
index(x)=x-a
\]

Therefore, array C has k cells, where:

\[
k=b-a+1
\]

and:

\[
C[x-a]=|\{i:A_i=x\}|
\]

After counting finishes, we iterate through values from a to b in ascending order and write value x exactly C[x-a] times. The generated sequence is the sorted input sequence.

### 1.1. Short example

Given:

\[
A=[4,2,2,8,3,3,1]
\]

The minimum and maximum values of the range are a = 1 and b = 8, respectively. Thus:

\[
k=8-1+1=8
\]

The counting array has eight positions corresponding to values 1, 2, ..., 8:

| Value x | Index x - a | Number of occurrences |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 2 | 2 |
| 4 | 3 | 1 |
| 5 | 4 | 0 |
| 6 | 5 | 0 |
| 7 | 6 | 0 |
| 8 | 7 | 1 |

Iterating over the values in ascending order yields:

\[
B=[1,2,2,3,3,4,8]
\]

There is no need to compare 4 with 2 or 8 with 3. Each element only contributes one increment to its corresponding count cell.

### 1.2. Why must the value range be known?

Counting sort needs one counting slot for every value that can appear. If values belong to a small interval like [0, 100], the counting array only has 101 cells. If values belong to [0, 10^9], the array may need over a billion cells even if the input only has a few thousand elements.

The number of elements n alone does not determine the feasibility of counting sort. One must also consider the width of the key range k.

### 1.3. Counting sort is non-comparison-based sorting

The algorithm does not determine order by comparing pairs of keys. It uses keys as indices into a counting array, then builds the output from frequencies or cumulative positions.

This allows counting sort to surpass the \(\Omega(n\log n)\) lower bound for purely comparison-based sorting algorithms in the standard decision model. There is no contradiction: counting sort exploits the additional assumption that keys are integers within a range small enough for direct indexing.

## 2. The two quantities n and k

Analyzing counting sort requires separating:

- n: number of input elements.
- a: smallest allowed key value.
- b: largest allowed key value.
- k: number of integer values in the range [a,b], namely \(b-a+1\).

If the key range is known in advance, a and b can be configuration constants. If the range is unknown, we can scan the input to find the min and max.

### 2.1. Total time has two parts

The standard algorithm performs two groups of work:

1. Processing the n input elements to count frequencies.
2. Initializing or scanning k positions in the key range to build the output.

Therefore:

\[
T(n,k)=O(n+k)
\]

If the stable variant is used, the algorithm also computes cumulative sums over k cells and iterates over n elements to place them into the output array. The number of passes still remains of order \(O(n+k)\).

### 2.2. Regimes of correlation between n and k

| Relation between n and k | Time | Remarks |
|---|---|---|
| \(k=O(1)\) | O(n) | Fixed, small key range |
| \(k=O(n)\) | O(n) | Counting sort is linear in element count |
| \(k=\Theta(n)\) | \(\Theta(n)\) with full loops | Both cost parts have the same order |
| \(k\ll n\) | O(n) | Data reading cost dominates |
| \(k\gg n\) | O(k) | Key range initialization and scanning dominate |
| \(k\) very large, exceeding RAM limit | May be infeasible | Cannot allocate counting array directly |

This table shows that counting sort should not be described solely as O(n). The bound \(O(n+k)\) properly reflects both the data cost and the value range cost.

### 2.3. Scale comparison example

Case A:

- n = 1,000,000 elements.
- Key range [0, 99], so k = 100.

The algorithm reads one million elements and processes 100 count cells. The main cost is proportional to n.

Case B:

- n = 1,000 elements.
- Key range [0, 10,000,000], so k = 10,000,001.

Even though the input has only one thousand elements, the counting array still has over ten million cells. Allocating and initializing the array can dominate both time and memory.

## 3. Counting sort using a frequency array

The simplest variant is used when the input consists of values to sort and only the output sequence of values is needed. It does not need to preserve the original relative order between equal elements because elements with the same value are indistinguishable in the result.

### 3.1. Pseudocode

Assume a and b are known, \(a\le b\):

    counting_sort_values(A, a, b):
        n = length(A)
        k = b - a + 1

        count[0..k-1] = 0

        for x in A:
            count[x - a] = count[x - a] + 1

        output = empty array

        for j = 0 to k - 1:
            repeat count[j] times:
                append (a + j) to output

        return output

Array `count` is initialized to 0. Each element x increments cell `count[x-a]`. Afterward, we iterate over j in ascending order and output value `a+j` according to the counted occurrences.

### 3.2. Invariant of the counting loop

After processing the first i elements of A, for every index j:

\[
count[j]=
|\{t:1\le t\le i,\ A_t=a+j\}|
\]

In other words, `count[j]` always equals the number of times value `a+j` appears in the processed prefix of the input.

- Initially i = 0, every cell is 0, so the invariant holds.
- When reading element x, only cell `x-a` increases by one. The frequency of x in the processed segment increases by exactly one, while other frequencies remain unchanged.
- After processing all n elements, `count` contains the exact frequencies of the entire input.

### 3.3. Invariant of the output loop

When starting to process index j, all values smaller than `a+j` have already been output the exact number of times, in ascending order. The remaining cells contain the exact frequencies of the values not yet output.

The loop outputs `a+j` exactly `count[j]` times, then moves to `j+1`. Because j increases, all values are output in non-decreasing order. Because each frequency is output the exact number of times, no element is lost or added.

### 3.4. Full example

With A = [4, 2, 2, 8, 3, 3, 1], a = 1, b = 8:

Counting array with 0-based indexing:

| Index j | Value a+j | count[j] |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 2 | 2 |
| 2 | 3 | 2 |
| 3 | 4 | 1 |
| 4 | 5 | 0 |
| 5 | 6 | 0 |
| 6 | 7 | 0 |
| 7 | 8 | 1 |

When outputting:

- Value 1 is output once.
- Value 2 is output twice.
- Value 3 is output twice.
- Value 4 is output once.
- Values 5, 6, 7 do not appear.
- Value 8 is output once.

Result:

\[
[1,2,2,3,3,4,8]
\]

### 3.5. Complexity

- Initializing `count` array: O(k).
- Counting n elements: O(n).
- Scanning k values: O(k).
- Writing n elements to output: O(n).

Total time:

\[
T(n,k)=O(n+k)
\]

The counting array requires O(k) cells. If a separate output array is created, the output requires O(n) cells. Thus, total auxiliary memory is:

\[
S(n,k)=O(n+k)
\]

If overwriting A is allowed after counting finishes, we can write the sorted values directly into A. In that case, auxiliary memory beyond the counting array can drop to O(k), though this approach cannot preserve the relative order of records with equal keys.

## 4. Stable sorting of records

In many applications, an element is not merely an integer. It can be a record consisting of a key and associated data, for example:

- Score and student ID.
- Date and transaction ID.
- Priority level and job information.
- Postal code and address.

When two records have the same key, we may need to preserve their original order of appearance. This property is called **stability** (stable).

A stable sorting algorithm guarantees: if two elements x and y have equal keys and x appears before y in the input, then x still appears before y in the output.

### 4.1. Example of stability

Given records in input order:

| Input position | Record | Key |
|---:|---|---:|
| 1 | A | 2 |
| 2 | B | 1 |
| 3 | C | 2 |
| 4 | D | 1 |

A stable result must be:

| Output position | Record | Key |
|---:|---|---:|
| 1 | B | 1 |
| 2 | D | 1 |
| 3 | A | 2 |
| 4 | C | 2 |

Within key group 1, B still precedes D. Within key group 2, A still precedes C.

If we only count frequencies and rewrite key values, we cannot recover the record data and the original order of equal-key records. A variant with an output array and cumulative sums is needed.

## 5. Stable counting sort using cumulative sums

Instead of letting `count[j]` only hold the number of occurrences of key j, we transform this array into the number of elements with keys no larger than the corresponding value.

Initially:

\[
count[j]=|\{i:A_i=a+j\}|
\]

After computing ascending cumulative sums:

\[
count[j]=\sum_{t=0}^{j}freq[t]
\]

Then `count[j]` tells us how many elements have keys not exceeding `a+j`. With 0-based array indexing, this is also the 1-based ending position of that key group.

For a 0-indexed output array, the next position for key `a+j` is:

\[
pos=count[j]-1
\]

After placing a record at position `pos`, decrement `count[j]` by one.

### 5.1. Complete pseudocode

    counting_sort_stable(A, a, b):
        n = length(A)
        k = b - a + 1

        count[0..k-1] = 0

        for record in A:
            j = key(record) - a
            count[j] = count[j] + 1

        for j = 1 to k - 1:
            count[j] = count[j] + count[j - 1]

        output[0..n-1]

        for i = n - 1 down to 0:
            record = A[i]
            j = key(record) - a
            pos = count[j] - 1
            output[pos] = record
            count[j] = count[j] - 1

        return output

Here `key(record)` returns the integer key of the record. The remaining data of the record is copied intact into `output`.

### 5.2. Why do cumulative sums determine positions?

After the accumulation step, `count[j]` equals the total number of elements with keys less than or equal to `a+j`.

Therefore, the output positions are partitioned into contiguous segments by key:

- The smallest key group occupies the first positions.
- The next key group occupies the segment immediately following it.
- Larger key groups occupy subsequent segments.

For example, if the frequencies of keys 1, 2, 3 are 2, 3, 1 respectively, the frequency array is:

\[
[2,3,1]
\]

The cumulative sum array is:

\[
[2,5,6]
\]

Interpretation:

- Two elements with key 1 occupy positions 0 and 1.
- Three elements with key 2 occupy positions 2, 3, and 4.
- One element with key 3 occupies position 5.

The value `count[j]` is the group's ending position under 1-based indexing, so `pos = count[j] - 1` is the last available slot of that group.

### 5.3. Why must the input be traversed from right to left?

Suppose two records x and y have the same key, and x appears before y in A.

When traversing from right to left:

1. y is processed first and placed at a larger position in the segment reserved for that key.
2. x is processed later and placed at a remaining position to the left of y.

Thus, the order x before y is preserved in `output`.

If we traversed from left to right using the same rule of decrementing `count[j]`, a record appearing later could be placed at a smaller position than one appearing earlier, reversing the order within equal-key groups.

### 5.4. Example of computing cumulative sums and positions

Input with keys:

\[
A=[2_A,1_B,2_C,1_D]
\]

Labels A, B, C, D denote associated data; the key is written as the leading number.

Key range [1,2], so frequencies are:

| Key | Frequency |
|---:|---:|
| 1 | 2 |
| 2 | 2 |

After accumulation:

| Key | Cumulative count |
|---:|---:|
| 1 | 2 |
| 2 | 4 |

Traversing from right to left:

- D has key 1 (index j = 0): pos = 2 - 1 = 1; place D into output[1], then count[0] = 1.
- C has key 2 (index j = 1): pos = 4 - 1 = 3; place C into output[3], then count[1] = 3.
- B has key 1 (index j = 0): pos = 1 - 1 = 0; place B into output[0], then count[0] = 0.
- A has key 2 (index j = 1): pos = 3 - 1 = 2; place A into output[2], then count[1] = 2.

Result:

\[
[B,D,A,C]
\]

The order within each key group is preserved: B before D and A before C.

## 6. Proof of correctness of counting sort

We prove two parts: the counting array accurately represents frequencies, and the output construction step produces the right order.

### 6.1. Correctness of the frequency array

After reading i input elements, the invariant is:

\[
count[x-a]=|\{t:1\le t\le i,\ A_t=x\}|
\]

for all x in [a,b].

**Base case:** When i = 0, every count cell equals 0. No element has been read yet, so all frequencies are 0.

**Inductive step:** Assume the invariant holds after i elements. When reading the next element with value x, the algorithm only increments `count[x-a]` by one. The frequency of x increases by one and other values remain unchanged. Hence the invariant continues to hold after i+1 elements.

After processing all n elements, `count` stores the exact frequencies of the entire A.

### 6.2. Correctness of the output in the frequency variant

The output loop iterates j from 0 to k-1. For each j, the algorithm writes value `a+j` exactly `count[j]` times.

By the proof above, `count[j]` equals the number of times value `a+j` appears in A. Therefore, each value is written the exact number of times, with no element lost or added.

Values are output in increasing order of j, corresponding to increasing values `a+j`. Thus, the output is non-decreasing and is a permutation of the input. This is precisely the sorted sequence A.

### 6.3. Correctness of cumulative sums

After the cumulative sum step, the invariant is:

\[
count[j]=\sum_{t=0}^{j}freq[t]
\]

That is, `count[j]` is the number of records with keys no larger than `a+j`.

Because keys are considered in ascending order, key group `a+j` must occupy a contiguous segment of length `freq[j]`, immediately following all smaller key groups. The ending position of the segment is determined by `count[j]`.

Segments of different keys do not overlap and cover all n positions, since `count[k-1] = n`.

### 6.4. Correctness of the record placement step

When processing a record with key `a+j`, the algorithm places the record at `count[j]-1` and then decrements `count[j]`.

Before each placement, `count[j]-1` is the largest remaining empty position in the segment reserved for key `a+j`. Thus, no two records with the same key overwrite each other and no record is placed outside its key's segment.

After processing the entire input, every record has been placed exactly once into a position in `output`. The key segments are arranged in ascending order, so `output` is sorted.

### 6.5. Stability

Consider two records x and y with the same key, where x precedes y in A.

The algorithm traverses A from right to left, so y is placed first. Each placement takes the largest remaining free position in the key's segment. Because y is placed first, it receives a larger position; x is placed later, so it receives a smaller position.

Therefore x still precedes y in `output`. The argument holds for every pair of records with the same key, so the algorithm is stable.

## 7. Handling negative keys and index shifting

Counting sort does not require keys to be non-negative. The required condition is that keys belong to a sufficiently small contiguous integer interval.

If the key range is [a,b], the array index is computed by:

\[
j=x-a
\]

Example:

\[
A=[-3,2,-1,2,0,-3]
\]

We have a = -3, b = 2, and:

\[
k=2-(-3)+1=6
\]

Mapping:

| Value x | Index x-a |
|---:|---:|
| -3 | 0 |
| -2 | 1 |
| -1 | 2 |
| 0 | 3 |
| 1 | 4 |
| 2 | 5 |

Corresponding counting array:

| Value | Frequency |
|---:|---:|
| -3 | 2 |
| -2 | 0 |
| -1 | 1 |
| 0 | 1 |
| 1 | 0 |
| 2 | 2 |

Result:

\[
[-3,-3,-1,0,2,2]
\]

Index shifting preserves order: if x < y then x-a < y-a. Therefore, iterating over indices in ascending order still outputs keys in ascending order.

### 7.1. Avoiding overflow errors when computing k

If a and b are integers with finite representation limits, computing `b-a+1` can overflow even when both a and b are valid.

For example, if a is near the minimum value of an integer type and b is near the maximum value, the difference `b-a` can exceed the representable range of the same type.

One should:

- Compute the difference using a wider integer type if possible.
- Check b ≥ a before computing.
- Check whether k can be converted to a valid array size.
- Check that `x-a` does not overflow before converting it to an index.
- Reject ranges that are too large before allocating.

Never let overflow turn a large range into a negative number or an invalid index.

## 8. When the value range is not known in advance

In practice, sometimes only the sequence A is given without knowing bounds a and b. We can scan the input to find the minimum and maximum values.

    find_range(A):
        if length(A) == 0:
            return empty_range

        a = A[0]
        b = A[0]

        for x in A:
            if x < a:
                a = x
            if x > b:
                b = x

        return (a, b)

Then, create a counting array of `k = b-a+1` cells and run counting sort.

### 8.1. Cost of finding the range

Scanning to find min and max takes O(n) time and O(1) auxiliary space.

The algorithm afterward still takes O(n+k) time. In total:

\[
O(n)+O(n+k)=O(n+k)
\]

Therefore, finding the range from the data does not change the overall time order.

### 8.2. Handling empty input

If n = 0, there is no min and max. One must not access `A[0]` or attempt to compute k.

An empty sequence can be returned immediately. This is an edge case that must be handled before creating the counting array.

### 8.3. Known range vs. observed range

One must distinguish:

- **Allowed range:** valid keys according to the specification, such as exam scores from 0 to 100.
- **Observed range:** the actual minimum and maximum values appearing in the current data.

Using the allowed range can help a system reuse a stable structure across multiple data batches. Using the observed range can reduce k if a batch only uses a small portion of the allowed range.

However, finding the observed range requires scanning the input first, and if the data changes frequently, the range of each batch may also change.

## 9. Loop-by-loop time analysis

Standard counting sort can be broken down into loops:

| Phase | Iterations | Cost |
|---|---:|---:|
| Initialize count | k | O(k) |
| Count frequencies | n | O(n) |
| Compute cumulative sums (stable variant) | k-1 | O(k) |
| Place records into output (stable variant) | n | O(n) |
| Scan range and write values (frequency variant) | k+n | O(k+n) |

For the stable variant:

\[
T(n,k)=O(k)+O(n)+O(k)+O(n)=O(n+k)
\]

For the frequency variant:

\[
T(n,k)=O(k)+O(n)+O(k+n)=O(n+k)
\]

The loops execute sequentially, so the total time is the sum of iteration counts, not their product.

### 9.1. Tight bound when processing the full range

If the algorithm initializes all k cells and scans the entire range, it performs at least an amount of work proportional to k, in addition to reading n elements. With this implementation, the time is:

\[
\Theta(n+k)
\]

in a model where each initialization, access, and update of a count cell costs O(1).

The notation O(n+k) remains a general upper bound; Θ(n+k) describes it more tightly when the full loops are actually executed.

### 9.2. Cost of integer operations

The O(n+k) analysis typically assumes the word-RAM model, where keys, indices, and counters fit within a machine word and addition, comparison, and array access take O(1).

If keys are very large integers with hundreds or thousands of bits, multi-precision arithmetic cost must be accounted for. Similarly, if k cannot be represented or allocated on the system, the asymptotic bound does not guarantee the algorithm can run.

## 10. Memory analysis

The memory of counting sort consists of the counting array, the output array, and auxiliary data.

### 10.1. Frequency-counting-only variant

If a separate `output` array is created:

- `count` has k cells.
- `output` has n elements.

Auxiliary memory:

\[
O(n+k)
\]

If overwriting A after counting is permitted, no separate `output` array is needed. Auxiliary memory can be O(k), apart from a few control variables.

### 10.2. Stable variant

The stable variant must place output records into their final positions without overwriting unprocessed input data. Thus, it uses:

- A `count` array of k counters.
- An `output` array of n positions.

Auxiliary memory:

\[
S(n,k)=O(n+k)
\]

If records are large, `output` can store references or indices to the original records instead of copying the entire structures, depending on application requirements. Even then, O(n) reference or index slots are still needed.

### 10.3. Memory estimation in bytes

Suppose each counter uses 8 bytes and each output slot uses an 8-byte reference. Approximate raw memory is:

\[
M\approx 8k+8n\text{ bytes}
\]

This is only an estimate for the two arrays, excluding runtime metadata, memory alignment, allocator overhead, payload, and temporary buffers.

For instance, if k = 100,000,000, the 64-bit counter array alone requires about 800 MB in decimal units. If n is also large, the output array can push total memory past limits.

### 10.4. Counters must be able to hold n

Each `count` cell can store the number of times a value appears, up to n. Therefore, the counter data type must be able to represent n.

If an 8-bit type is used while a key can appear thousands of times, the counter can overflow and yield wrong results. Choose the integer type based on the upper bound of n, not solely based on key values.

## 11. Counting sort and the comparison-based sorting lower bound

In a purely comparison-based sorting model, an algorithm must distinguish enough orderings among input permutations. The decision tree has at least n! leaves in the case of distinct keys. Therefore, the tree height has the lower bound:

\[
\Omega(\log(n!))=\Omega(n\log n)
\]

This is the lower bound for the standard comparison model.

Counting sort does not rely on comparisons to decide order. It uses key values directly to select count cells. Therefore, O(n+k) time does not violate the lower bound above.

### 11.1. Additional assumptions of counting sort

Counting sort is appropriate when:

- Keys are integers or can be mapped exactly to integer indices.
- The contiguous key range has a sufficiently small size k.
- A counting array for k values can be allocated.
- Accessing a cell by index has constant cost in the model being used.

If keys are arbitrary strings, complex objects, or continuous real numbers, counting sort cannot be applied automatically by using the keys themselves as indices.

### 11.2. Not all linear-time algorithms share the same assumptions

Algorithms with linear running time may exploit different input structures. When comparing them, one must state explicitly:

- The computation model.
- Key types.
- Value range.
- Range size.
- Extra memory.
- Stability requirements.

Comparing O-notation alone while ignoring input assumptions leads to inaccurate conclusions.

## 12. When k is much larger than n

Counting sort can take k time and memory even when very few values actually appear.

Example:

\[
A=[-10^9, 10^9, 10^9]
\]

The observed range has width:

\[
k=2\cdot10^9+1
\]

while n = 3. A direct counting array is unsuitable.

### 12.1. Sparse ranges

A sparse range occurs when most values in [a,b] do not appear. A dense counting array still reserves a cell for every value, including cells with frequency 0.

A hash table storing only the values that actually appear can reduce memory to the number of distinct values u. However, if keys must be output in ascending order, we still have to sort the u distinct keys or use an ordered structure.

One possible approach is:

1. Use a hash table to count the frequency of each appearing key.
2. Extract the list of u distinct keys.
3. Sort the u keys in order.
4. Output each key according to its count.

If sorting the distinct keys uses a comparison-based algorithm, total time can be O(n + u log u), assuming O(1) expected hash table lookup. This is no longer O(n+k) linear counting sort, but is more suitable when k is huge and u is small.

### 12.2. Coordinate compression

If only the relative order of appearing values matters, coordinate compression can be used:

- Sort the distinct values.
- Assign ranks 0, 1, ..., u-1 to them.
- Map each element to its rank.
- Count over the small rank range.

After compression, the range has u values, with u ≤ n. However, finding the order of distinct values typically takes O(n log n) if comparison sorting is used. Coordinate compression does not eliminate the cost of determining the initial order.

If data is already provided in an ordered lookup table or a smaller known range, the compression cost may differ; it must be accounted for based on the specific data source.

### 12.3. Do not allocate before checking k

Before creating the `count` array:

1. Validate a and b.
2. Compute k using a sufficiently wide numeric type.
3. Compare k against memory limits.
4. Estimate the required number of bytes.
5. Choose another algorithm if the range cannot be safely allocated.

This check prevents huge allocation failures, overflow, or indexing errors.

## 13. Comparing counting sort with other algorithms

| Algorithm | Typical time | Auxiliary space | Characteristics |
|---|---:|---:|---|
| Counting sort | O(n+k) | O(k) or O(n+k) | Non-comparison-based; suitable for small integer ranges |
| Merge sort | O(n log n) | Usually O(n) | Stable in standard implementations; independent of key range |
| Heap sort | O(n log n) | O(1) for in-place implementation | Not stable; deterministic time bound |
| Quick sort | Average O(n log n), worst O(n²) for basic variants | Stack depending on implementation | Often fast in practice; not stable by default |
| Radix sort | Depends on digit count and base | Often uses a buffer | Sorts digit by digit; can use counting sort as a subroutine |

Counting sort does not replace all sorting algorithms. The choice depends on range size, element count, memory, key type, and stability requirements.

### 13.1. Counting sort vs. merge sort

If k = O(n), counting sort runs in O(n) time, asymptotically lower than O(n log n) of merge sort in the corresponding model. However, counting sort requires a counting array proportional to the value range.

Merge sort works on any keys with an ordering comparison and does not need a small contiguous key range. If k is very large or keys are not integers, merge sort may be more suitable.

### 13.2. Counting sort vs. radix sort

Radix sort sorts keys digit by digit or by bit groups. Each pass can use counting sort over a small digit range.

If keys have d digits and each digit has base r, a common analysis gives O(d(n+r)) for the LSD variant with a stable counting step. When r is small and d is bounded, running time can be nearly linear in n.

Radix sort is useful when the overall key range is large yet admits a suitable digit representation. Direct counting sort requires a small overall range; radix sort breaks that range into multiple smaller passes.

### 13.3. Counting sort and nearly sorted data

If the input is already nearly sorted, some adaptive comparison algorithms can exploit that structure. Counting sort still has to count n elements and usually initializes k cells, so it does not automatically benefit from nearly ordered input.

## 14. Stability and multi-criteria sorting applications

Stability enables multi-criteria sorting by performing stable sorting passes in order from the secondary criterion to the primary criterion.

For example, to sort students by:

1. Department in ascending order.
2. Score in descending order within each department.

One can:

- Perform a stable sort by score in descending order.
- Then perform a stable sort by department in ascending order.

The second pass preserves the score ordering among students in the same department, so the final result is properly ordered by both criteria.

Stable counting sort can serve as a step in this pipeline if the key of each pass belongs to a small integer range.

### 14.1. Condition for chaining multiple passes

Each pass must be stable to preserve the order established by earlier criteria. If a pass is unstable, it can scramble the order among elements sharing the current pass's key, losing the effect of secondary criteria.

### 14.2. Secondary keys with a small range

For example, exam scores from 0 to 100 have k = 101. Stable counting sort can be used to sort by score while preserving the initial order of records with the same score.

If one wants to sort by score and then by class, run the stable pass by score first, followed by class if class also has a small integer code range. The pass order must follow the rule: sort by the least significant criterion first, and the most significant criterion last.

## 15. Implementation assumptions to verify

### 15.1. Keys must lie within the chosen range

If an element x is smaller than a or larger than b, index `x-a` falls out of bounds. Implementations must validate data or ensure the range is computed accurately.

Out-of-range elements must not be silently skipped, as doing so would drop data and the output would no longer be a permutation of the input.

### 15.2. The range must be contiguous in counting units

Basic counting sort allocates one cell for every integer from a to b. If valid keys are only sparse discrete codes such as {10, 1000, 1000000}, the contiguous range has k near one million despite having only three valid values.

In such cases, one can map valid codes to ranks if their order is known, or choose a sparse structure.

### 15.3. Do not confuse the value range with the number of distinct values

Let u be the number of distinct keys that actually appear. We always have:

\[
u\le\min(n,k)
\]

Yet a dense counting array still uses k cells, not u cells. This difference is why counting sort can be wasteful when the range is very sparse.

### 15.4. Records and keys must be kept distinct

In the stable variant, `count` is indexed by keys, while `output` must store entire records. If only keys are written back, the associated data will be lost.

Use a `key(record)` function to extract the key, then copy the entire record into `output` at the computed position.

### 15.5. Handling real-number keys

Basic counting sort is not directly suitable for arbitrary real numbers because there is no sufficiently small finite integer index range.

If values have fixed precision, they can be multiplied by a scaling factor to convert to integers. However, one must check:

- Rounding errors.
- Overflow during multiplication.
- Range size after scaling.
- Whether two distinct values get mapped to the same key.

If no suitable exact conversion exists, choose a sorting algorithm supporting ordering on real numbers.

## 16. Edge cases and common mistakes

1. **Computing k incorrectly.** The range [a,b] has \(b-a+1\) values, not b-a.
2. **Forgetting to shift indices when a differs from 0.** One must use x-a.
3. **Not handling negative keys.** Negative keys are valid as long as the range is shifted to non-negative indices.
4. **Allocating the array before checking k.** A huge range can exhaust memory.
5. **Using a counter type that is too small.** A key can appear up to n times.
6. **Failing to verify keys lie in [a,b].** Out-of-range indices can cause crashes or memory corruption.
7. **Confusing frequencies with cumulative sums.** The two arrays have different meanings and are used at different stages.
8. **Forgetting to compute cumulative sums in the stable variant.** Output positions will not be determined correctly.
9. **Traversing input from left to right when using decreasing positions.** This can break stability.
10. **Copying only the key and forgetting the payload.** Output must preserve the full record.
11. **Claiming counting sort is always O(n).** The accurate bound is O(n+k).
12. **Ignoring the initialization cost of `count`.** Even if most of the range has no values, a dense array still needs k cells initialized.
13. **Using counting sort on an extremely large sparse range.** Cost can depend on k instead of n.
14. **Assuming counting sort is stable in every variant.** Simply counting frequencies and rewriting values does not preserve record stability; the stable placement procedure is required.
15. **Computing the difference b-a with an overflow-prone integer type.** Use a wide type and validate before allocating.
16. **Failing to distinguish allowed range from observed range.** Choosing an overly wide range increases memory unnecessarily.
17. **Ignoring data conversion costs.** Decoding, normalization, or coordinate compression can dominate total time.
18. **Comparing with the comparison-sorting lower bound while forgetting assumptions.** Counting sort uses direct information from the key range and does not belong to the comparison-only model.

## 17. Empirical measurement and algorithm selection

The O(n+k) bound shows the trend, but actual performance also depends on counter size, allocation strategy, cache, record layout, and memory access patterns.

When benchmarking, vary n and k independently to identify which part dominates.

### 17.1. Data regimes to test

- Small n, small k.
- Large n, fixed k.
- Both n and k growing together.
- Large n with very small k.
- Small n with very large k.
- Dense key range, where most values appear.
- Sparse key range, where only a few values appear.
- Data with many duplicate keys.
- Large records with payloads.
- Negative keys or ranges far from 0.

### 17.2. Quantities to measure

- Time to find min/max if the range is unknown.
- Time to initialize the counting array.
- Time to count frequencies.
- Time to compute cumulative sums.
- Time to build the output.
- Peak memory usage.
- Ratio of allocation time to data processing time.
- Time for stable vs. unstable variants.

Separating phases reveals whether the k cost arises in initialization, accumulation, or range scanning.

### 17.3. How to interpret results

If doubling n while keeping k constant makes running time roughly double, time scales nearly linearly in n.

If doubling k while keeping n constant makes running time of a full-range-scanning implementation roughly double, time scales nearly linearly in k.

If k is very large, `count` initialization can dominate even with few elements. This signals that a sparse structure or another algorithm should be considered.

Do not use a fixed k/n threshold for all applications. The practical threshold depends on memory, data types, runtime, cache, and latency requirements.

## 18. Examples of choosing a solution by n and k

### 18.1. Exam scores from 0 to 100

There are n = 200,000 records, with integer score keys from 0 to 100. Here k = 101.

Counting sort takes O(200,000 + 101) time, and the counting array is tiny. If the order of records with equal scores must be preserved, use the stable variant.

### 18.2. Item counts by ID from 1 to 50,000

If n = 1,000,000 and IDs lie in [1, 50,000], then k = 50,000. The counting array has a moderate size compared to n. Counting sort can be suitable, especially when only sorting IDs or grouping records by ID.

### 18.3. Data with a wide range

If n = 500 yet keys lie in [−10^12, 10^12], k is approximately two trillion. A dense counting array is impractical.

One can use merge sort or another comparison-based algorithm; if there are only a few distinct values, one can count using a hash table and then sort the distinct keys.

### 18.4. Small range but large records

If records are large, the stable variant needs `output` to hold n records or n references. One can store record indices in `output` and construct a reference ordering, avoiding copying large payloads during sorting.

However, when reading results through references, the application must keep the original data alive and account for indirection costs.

## 19. Self-check exercises

### Exercise 1: Computing range size

Keys are integers in the interval [−5, 12]. How many cells does the counting array need?

**Answer:**

\[
k=12-(-5)+1=18
\]

18 cells are needed, corresponding to values from −5 to 12.

### Exercise 2: Index mapping

With a = −5, which index does key x = 3 map to?

**Answer:**

\[
index(3)=3-(-5)=8
\]

Key 3 resides at index 8 if the array is 0-indexed.

### Exercise 3: Computing frequencies

Given A = [2, 1, 2, 3, 1, 2] and range [1,3], write the frequency array.

**Answer:**

Value 1 appears twice, 2 appears three times, and 3 appears once. The `count` array ordered by [1,2,3] is [2,3,1].

### Exercise 4: Sorted output

With the data in Exercise 3, what is the counting sort result?

**Answer:**

\[
[1,1,2,2,2,3]
\]

Each value is written according to its number of occurrences and in ascending order.

### Exercise 5: Time analysis

An input has n = 50,000 elements and a range of k = 200. What is the time order of counting sort?

**Answer:**

\[
O(n+k)=O(50,000+200)=O(n)
\]

Because k is much smaller than n, the cost of reading and counting elements dominates.

### Exercise 6: Large range

An input has n = 100 elements, yet k = 10,000,000. Why might counting sort be unsuitable?

**Answer:**

The algorithm must initialize and typically scan ten million count cells, despite having only 100 elements. Time and memory costs depend on k, so a range too wide relative to n makes this approach wasteful.

### Exercise 7: Stability

The input consists of records A(2), B(1), C(2). Which order between A and C must be preserved in a stable result?

**Answer:**

A must precede C because A appears before C in the input and both have key 2.

### Exercise 8: Traversal direction

Why does the stable counting sort variant traverse the input from right to left when placing records into `output` using `count[j]-1`?

**Answer:**

A record appearing later is placed first into a larger position. A record appearing earlier is placed later into a smaller position within the same key segment. Thus the initial order of records with the same key is preserved.

### Exercise 9: Lower bound

Why does O(n+k) counting sort not contradict the \(\Omega(n\log n)\) lower bound of comparison-based sorting?

**Answer:**

The lower bound applies to a model that uses only comparisons to determine order. Counting sort uses key values as indices and assumes an integer range of sufficiently small size k. The two classes of algorithms exploit different input models.

### Exercise 10: Memory calculation

A stable counting sort has n = 1,000,000 records and k = 1,000. The `output` array stores an 8-byte reference per record, and the `count` array uses 8-byte counters. Estimate the raw memory of the two arrays.

**Answer:**

`output` needs about 8,000,000 bytes; `count` needs about 8,000 bytes. The total is nearly 8,008,000 bytes, excluding metadata and other runtime overhead.

### Exercise 11: Negative range

Given A = [−2, 0, −1, 0] and range [−2,0], what are the counting array and result?

**Answer:**

Indices map −2 → 0, −1 → 1, 0 → 2. Frequencies are [1,1,2], and the result is [−2,−1,0,0].

### Exercise 12: Choosing an algorithm

There are n = 2,000,000 integer keys with allowed range [0, 999]. Is merge sort necessary?

**Answer:**

Not necessarily. k = 1,000 is very small compared to n, so counting sort runs in O(n+k) time, uses little counting memory, and can sort linearly in n. If the data consists of records and the order of equal keys must be preserved, use the stable variant.

## 20. Procedure for analyzing and implementing counting sort

When considering counting sort, follow this sequence:

1. Identify the sorting key and the unit representing the key.
2. Determine n, the number of input elements.
3. Determine the key range [a,b] from the specification or by scanning the data.
4. Compute \(k=b-a+1\) using a sufficiently wide numeric type.
5. Check whether k can be allocated and initialized within memory limits.
6. Estimate n+k to assess running time.
7. Decide whether only values need to be sorted or entire records need to be sorted.
8. If stability is required, use frequencies, cumulative sums, and right-to-left input traversal.
9. Choose a counter type that can hold up to n.
10. Verify that all keys lie within the chosen range.
11. Handle empty inputs and single-value ranges.
12. Avoid integer overflow when shifting keys and computing indices.
13. If k is much larger than n, consider a sparse structure, coordinate compression, or another sorting algorithm.
14. Measure initialization, counting, accumulation, and output construction times separately.
15. Verify that the output is a permutation of the input, is non-decreasing, and preserves stability if required.

### 20.1. Post-sorting checks

A valid result must satisfy:

- The length of `output` equals n.
- Every input record appears exactly once in `output`.
- Keys of `output` are non-decreasing.
- If the algorithm is required to be stable, the relative order of records with the same key does not change.

For small datasets, one can cross-check against a standard sorting algorithm or brute force to test the program. When verifying stability, attach the original position index to each record and confirm that the indices increase within each equal-key group.

## 21. Conclusion on counting sort by n and k

Counting sort sorts integer keys by counting frequencies over a contiguous value range. With n elements and range [a,b] containing \(k=b-a+1\) values, the standard algorithm takes O(n+k) time. The counting array uses O(k) memory; the stable variant also needs an O(n) output array, making total auxiliary memory O(n+k).

When k is small or \(k=O(n)\), counting sort can run linearly in the number of elements. When k is much larger than n, initialization and key-range scanning costs can dominate, making the algorithm unsuitable even for small inputs. Negative keys are handled via index `x-a`; an unknown range can be found in one pass, though overflow and allocation limits must be checked.

The stable variant uses cumulative sums to determine position segments for each key and traverses the input from right to left to preserve the order of equal-key records. When choosing counting sort, consider n, k, memory, key type, stability, and data conversion costs simultaneously. This forms the basis for deciding whether direct counting is more suitable than a comparison-based sorting algorithm.
