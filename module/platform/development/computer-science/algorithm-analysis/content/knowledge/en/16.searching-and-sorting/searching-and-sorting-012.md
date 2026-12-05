# Bucket sort and data distribution assumptions

## Learning objectives

After this lesson, you will be able to:

- Describe the idea of bucket sort and the steps of partitioning, internal sorting, and concatenating results.
- Determine the condition under which bucket order guarantees global order.
- Map values into buckets in a real-number domain or an integer domain.
- Analyze time in terms of the number of elements in each bucket rather than only counting the number of buckets.
- Explain why bucket sort has expected \(O(n)\) time under appropriate distribution assumptions.
- Point out the worst-case scenario when data concentrates into a single bucket.
- Choose the number of buckets and the internal sorting algorithm according to data characteristics.
- Handle boundary values, duplicate data, constant domains, negative numbers, and floating-point precision errors.
- Evaluate the memory usage, stability, and empirical cost of bucket sort.

## 1. Idea of bucket sort

Bucket sort is a distribution sorting algorithm. Instead of comparing every pair of elements within a single structure, the algorithm partitions the value domain into intervals, places each element into its corresponding bucket, sorts each bucket individually, and then concatenates the buckets in interval order.

Suppose the input consists of \(n\) real numbers in the domain \([0,1)\). This domain can be divided into \(n\) equal-sized intervals:

\[
B_i=\left[\frac{i}{n},\frac{i+1}{n}\right),
\qquad 0\leq i<n.
\]

A value \(x\) is placed into bucket:

\[
index(x)=\lfloor nx\rfloor.
\]

After distributing all elements:

1. Sort the elements inside each bucket.
2. Concatenate bucket 0, then bucket 1, continuing through the last bucket.
3. The result is a sorted sequence.

The key idea is that buckets represent ordered value intervals. If every value in bucket \(i\) is less than or equal to every value in bucket \(i+1\), concatenating by bucket index produces global order, provided each bucket has been sorted internally.

Bucket sort is particularly useful when data is relatively uniformly distributed over a known or estimable domain. If data is heavily concentrated in a few regions, some buckets will contain very many elements and the time advantage may vanish.

## 2. Algorithm workflow

A general version can be described as follows:

~~~text
bucketSort(A, m):
    tạo m bucket rỗng

    for x in A:
        i = bucketIndex(x, m)
        thêm x vào bucket[i]

    for i = 0 .. m - 1:
        sort bucket[i]

    result = mảng rỗng
    for i = 0 .. m - 1:
        nối các phần tử bucket[i] vào result

    return result
~~~

Where:

- \(A\) is the input sequence.
- \(n=|A|\) is the number of elements.
- \(m\) is the number of buckets.
- The bucket-index mapping function places each value into a valid bucket.
- The sort function is the sorting algorithm used inside each bucket.

The algorithm consists of four groups of work:

| Phase | Work | Basic cost |
|---|---|---:|
| Initialization | Create \(m\) empty buckets | \(O(m)\) |
| Distribution | Read each element and append to a bucket | \(O(n)\) expected if append operation is appropriate |
| Internal sorting | Sort each bucket of \(n_i\) elements | Depends on the algorithm and size \(n_i\) |
| Concatenation | Traverse and concatenate \(n\) elements in total | \(O(n)\) |

Let \(n_i\) be the number of elements in bucket \(i\). When every element is distributed exactly once:

\[
\sum_{i=0}^{m-1}n_i=n.
\]

This is the central quantity when analyzing time. It is not the number of buckets that directly determines internal sorting cost, but the size of each bucket.

## 3. Guaranteeing global order

Suppose the value domain is partitioned into non-overlapping intervals in ascending order:

\[
B_0 < B_1 < \cdots < B_{m-1}.
\]

The notation \(B_i < B_j\) means every valid value in \(B_i\) is less than or equal to every valid value in \(B_j\), for \(i<j\).

If:

1. Each element is placed into the bucket containing its value.
2. Each bucket is sorted in ascending order.
3. The result is concatenated in bucket-index order.

then the final result is sorted in ascending order.

**Argument:** take any two elements \(x,y\) in the result, with \(x\) appearing before \(y\). If they are in the same bucket, their order is guaranteed by internal sorting. If they are in two different buckets, the bucket of \(x\) has a smaller index than the bucket of \(y\), so by the ordering of the intervals, \(x\leq y\). Therefore, every pair in order of appearance is non-decreasing.

This condition also shows why the bucket mapping must be monotonic with respect to value. If a larger element is placed into a bucket preceding a smaller element, concatenating buckets can produce an incorrect result even if each individual bucket is sorted perfectly.

## 4. Mapping values to buckets

For real-valued data in the domain \([L,U)\), \(L<U\), one can use:

\[
index(x)=
\left\lfloor
m\frac{x-L}{U-L}
\right\rfloor.
\]

Values are assumed to satisfy:

\[
L\leq x<U.
\]

Then the index lies in the range \(0,\ldots,m-1\).

For example, dividing the domain \([0,100)\) into 5 buckets:

| Interval | Bucket |
|---|---:|
| \([0,20)\) | 0 |
| \([20,40)\) | 1 |
| \([40,60)\) | 2 |
| \([60,80)\) | 3 |
| \([80,100)\) | 4 |

The value 17 belongs to bucket 0, 42 belongs to bucket 2, and 93 belongs to bucket 4.

If the data domain includes the value \(U\), a separate convention is needed for the right endpoint. A safe approach is to map \(x=U\) into the last bucket, or define the last bucket as closed at \(U\). The formula must not be allowed to produce index \(m\), because the last valid index is \(m-1\).

### Example with 10 buckets

Given values in the domain \([0,1]\), using 10 buckets. For values less than 1:

\[
index(x)=\lfloor 10x\rfloor.
\]

Some examples:

| Value | Computed index | Bucket |
|---:|---:|---:|
| 0.03 | 0 | 0 |
| 0.19 | 1 | 1 |
| 0.20 | 2 | 2 |
| 0.57 | 5 | 5 |
| 0.91 | 9 | 9 |
| 1.00 | 10 | 9 after handling the endpoint |

The value 1.00 needs to be placed into the last bucket rather than accessing bucket 10.

## 5. Step-by-step example

Consider a sequence of 10 values in the domain \([0,1]\):

\[
A=[0.42,0.32,0.23,0.52,0.25,0.47,0.51,0.18,0.36,0.29].
\]

Use 10 buckets, with index \(\lfloor10x\rfloor\).

After distribution:

| Bucket | Interval | Received elements |
|---:|---|---|
| 0 | \([0.0,0.1)\) | Empty |
| 1 | \([0.1,0.2)\) | 0.18 |
| 2 | \([0.2,0.3)\) | 0.23, 0.25, 0.29 |
| 3 | \([0.3,0.4)\) | 0.32, 0.36 |
| 4 | \([0.4,0.5)\) | 0.42, 0.47 |
| 5 | \([0.5,0.6)\) | 0.52, 0.51 |
| 6–9 | Remaining intervals | Empty |

Sort each bucket individually:

- Bucket 1: 0.18.
- Bucket 2: 0.23, 0.25, 0.29.
- Bucket 3: 0.32, 0.36.
- Bucket 4: 0.42, 0.47.
- Bucket 5: 0.51, 0.52.

Concatenating in bucket order yields:

\[
[0.18,0.23,0.25,0.29,0.32,0.36,0.42,0.47,0.51,0.52].
\]

Elements within a bucket may need internal sorting, but buckets are already ordered by value so no cross-comparisons between all pairs of buckets are needed.

## 6. Cost analysis by bucket size

Suppose bucket \(i\) is sorted using insertion sort. With \(n_i\) elements, the worst-case time for that bucket is:

\[
O(n_i^2).
\]

The total internal sorting time is bounded by:

\[
O\left(\sum_{i=0}^{m-1}n_i^2\right).
\]

Therefore, the total time of bucket sort with insertion sort is:

\[
T(n,m)=O\left(m+n+\sum_{i=0}^{m-1}n_i^2\right).
\]

This expression shows:

- If elements are evenly distributed, the \(n_i\) are small and the sum of squares is small.
- If one bucket contains most of the data, that bucket's quadratic term can dominate.
- Increasing the number of buckets can reduce the average size per bucket, but increases initialization cost and memory usage.

A simple bound for the sum of squares is:

\[
\sum_i n_i^2\leq
\left(\sum_i n_i\right)^2=n^2.
\]

Therefore, insertion sort in buckets has a worst-case of \(O(n^2)\), which occurs when all elements concentrate into a single bucket or a few very large buckets.

## 7. Why does uniform distribution yield linear expected time?

Consider the classic model:

- There are \(n\) independent elements.
- Each element is uniformly distributed on \([0,1)\).
- The domain is divided into \(m\) equal intervals.
- Each bucket is sorted using insertion sort.

The probability that an element falls into a specific bucket is \(1/m\). The number of elements \(n_i\) in bucket \(i\) follows a binomial distribution:

\[
n_i\sim Binomial(n,1/m).
\]

We have:

\[
E[n_i]=\frac{n}{m}.
\]

And:

\[
E[n_i^2]
=
Var(n_i)+(E[n_i])^2
=
n\frac1m\left(1-\frac1m\right)
+\frac{n^2}{m^2}.
\]

Summing over \(m\) buckets:

\[
E\left[\sum_i n_i^2\right]
=
n\left(1-\frac1m\right)+\frac{n^2}{m}.
\]

Hence:

\[
E\left[\sum_i n_i^2\right]
=O\left(n+\frac{n^2}{m}\right).
\]

The overall expected time is:

\[
E[T(n,m)]
=
O\left(m+n+\frac{n^2}{m}\right).
\]

If we choose \(m=\Theta(n)\), we get:

\[
E[T(n,n)]=O(n).
\]

With distribution and concatenation costs also linear, bucket sort has expected time \(O(n)\) in the uniform distribution model described above.

This is a conditional result. It does not say that bucket sort is always linear for every input. If the distribution is non-uniform, expected bucket sizes and the sum of squares can be larger.

## 8. Probability example with buckets equal to elements

When \(m=n\), each bucket has an expected number of elements:

\[
E[n_i]=1.
\]

However, this does not mean every bucket is guaranteed to contain exactly one element. There may be empty buckets, buckets with two elements, or more.

The sum-of-squares formula becomes:

\[
E\left[\sum_i n_i^2\right]
=
n\left(1-\frac1n\right)+n
=
2n-1.
\]

Therefore, the total internal insertion sort cost has linear expectation in \(n\).

Another way to view this is to count the number of pairs of elements falling into the same bucket. For an independent pair of elements, the probability they fall into the same bucket is \(1/n\). There are \(\binom n2\) pairs, so the expected number of colliding pairs is:

\[
\binom n2\frac1n
=\frac{n-1}{2}
=O(n).
\]

The number of pairs in the same bucket provides an upper bound on the number of pairs that insertion sort may have to compare or shift. Not every input performs all of these operations, but the expectation of the upper bound is linear. Therefore, the expected total internal work is also bounded by \(O(n)\).

## 9. Worst case: all elements in the same bucket

Suppose all \(n\) elements have very close values and all fall into one bucket. Then:

\[
n_0=n,\qquad n_1=\cdots=n_{m-1}=0.
\]

The total internal insertion sort cost is:

\[
\sum_i n_i^2=n^2.
\]

When choosing \(m=\Theta(n)\), initialization cost is \(O(n)\), so the worst-case time of the insertion-sort version is:

\[
T(n)=O(n^2).
\]

For an arbitrary number of buckets \(m\), the full bound is \(O(m+n^2)\); the \(O(n^2)\) conclusion here uses the classic choice \(m=\Theta(n)\).

If insertion sort is used to sort the single bucket containing all the data, the algorithm essentially becomes insertion sort over the whole sequence.

This is a point that must be stated explicitly when reporting complexity:

- Expected \(O(n)\) under the uniform distribution assumption and \(m=\Theta(n)\).
- Worst-case \(O(n^2)\) when using insertion sort and the data distribution can concentrate into one bucket.

If a better worst-case guarantee is needed, an \(O(k\log k)\) sorting algorithm can be used for a bucket of \(k\) elements. Then:

\[
\sum_i O(n_i\log n_i)
\leq O(n\log n),
\]

because \(n_i\leq n\) and the sum of \(n_i\) equals \(n\). The worst-case result will not exceed \(O(n\log n)\), plus initialization and distribution costs.

## 10. Choosing the number of buckets

The number of buckets \(m\) simultaneously affects:

- Initialization cost \(O(m)\).
- Average size of each bucket.
- Total internal sorting cost.
- Memory allocated for the buckets.
- Sensitivity to data distribution.

In the uniform model with insertion sort, the expected bound has the form:

\[
E[T(n,m)]
=
O\left(m+n+\frac{n^2}{m}\right).
\]

The two terms depending on \(m\) are \(m\) and \(n^2/m\). Ignoring constants and treating \(m\) as a continuous variable, this expression achieves balance when:

\[
m\approx n.
\]

Thus, choosing \(m=\Theta(n)\) is reasonable for the classic model.

However, setting the number of buckets equal to the number of elements is not the optimal rule for every application. If the number of buckets is too large:

- Bucket initialization and traversal costs increase.
- Many buckets are empty.
- Memory for bucket structures can be significant.

If the number of buckets is too small:

- Many elements share the same bucket.
- Internal sorting takes a lot of time.
- The advantage of distribution diminishes.

When information about the value domain or distribution is available, the number of buckets can be chosen based on data density, memory limits, and the internal sorting algorithm.

## 11. Non-uniformly distributed data

The uniform assumption is a strong condition. In practice, data may:

- Concentrate near a central value.
- Have a long tail or skewed distribution.
- Have many duplicate values.
- Have a few very large or very small outliers.
- Concentrate within a narrow interval of the overall domain.
- Have separate clusters and many empty gaps.

If the probability that an element falls into bucket \(i\) is \(p_i\), with:

\[
\sum_i p_i=1,
\]

then the bucket element count has expectation:

\[
E[n_i]=np_i.
\]

With independently distributed elements:

\[
E[n_i^2]=np_i(1-p_i)+n^2p_i^2.
\]

Summing over all buckets:

\[
E\left[\sum_i n_i^2\right]
=
n+n(n-1)\sum_i p_i^2.
\]

Thus, with insertion sort, the internal cost component depends on:

\[
\sum_i p_i^2.
\]

If \(p_i=1/m\) for every bucket, the sum of squared probabilities is \(1/m\), yielding the good result of the uniform model. If probability concentrates into a few buckets, \(\sum_i p_i^2\) increases and the expected cost increases accordingly.

The quantity \(\sum_i p_i^2\) reflects the concentration of the distribution. It helps explain why two different datasets with the same number of elements and buckets can produce very different running times.

## 12. Skewed distribution example

Suppose there are 1000 elements and 100 buckets.

**Nearly uniform case:** each bucket has about 10 elements. The sum of squared bucket sizes is approximately:

\[
100\cdot10^2=10\,000.
\]

**Skewed case:** one bucket contains 700 elements, 3 buckets contain 4 elements each, and 96 buckets contain 3 elements each. The total is still 1000 elements. The sum of squares is:

\[
700^2+3\cdot4^2+96\cdot3^2
=490\,000+48+864
=490\,912.
\]

With the same 1000 elements and 100 buckets, the sum of squared bucket sizes in the skewed case is much larger. With insertion sort, that creates substantially more comparisons and shifts.

This example is not intended to predict the exact running time of a specific machine. It shows that distribution structure directly affects the amount of work the internal sorting step must perform.

## 13. Estimating the value domain using min and max

When the value domain is not known in advance, the input can be scanned to find:

\[
L=\min(A),\qquad U=\max(A).
\]

This step takes \(O(n)\). Then values are mapped into \(m\) buckets over the domain \([L,U]\).

If \(L=U\), all elements are equal and the result is already sorted; division by \(U-L=0\) must not be performed. One can return the sequence or copy the input depending on the algorithm's contract.

For \(L<U\), the commonly used mapping is:

\[
index(x)=
\left\lfloor
m\frac{x-L}{U-L}
\right\rfloor.
\]

\(x=U\) must be handled specially to place it into the last bucket.

If data may contain values outside the expected domain, a policy must be chosen:

- Scan min/max beforehand to cover all data.
- Reject data outside the promised domain.
- Expand the domain and recompute buckets.
- Place outliers into a separate handling area and concatenate in the proper order.

Out-of-domain values must not be silently clamped into the first or last bucket if doing so loses order or alters semantics.

## 14. Integer data and interval-based buckets

For integers in the range \([L,U]\), the domain can be divided into integer intervals. If the domain is small, a bucket can correspond to a single value or a group of values.

For example, with integers from 0 to 999 and 10 buckets:

- Bucket 0 contains 0 to 99.
- Bucket 1 contains 100 to 199.
- ...
- Bucket 9 contains 900 to 999.

One can compute:

\[
index(x)=\left\lfloor\frac{x-L}{w}\right\rfloor,
\]

where \(w\) is the interval width, then handle boundary values separately and ensure indices remain in the valid range.

If the integer domain is small and the number of buckets equals the number of possible values, the algorithm becomes closer to counting sort: each bucket stores the occurrence count or a list of elements with the same key. When the domain is very wide, creating a bucket for every value can consume an unreasonable amount of memory.

Bucket sort and counting sort are closely related but differ in usage:

- Counting sort usually counts frequencies by integer key within a small domain.
- Bucket sort distributes values into intervals and then sorts each interval internally.

## 15. Duplicate values and stability

Multiple elements can have the same value or the same sort key. Bucket sort must retain all elements and must not overwrite a previous element merely because they map to the same bucket.

If the input consists of records with keys, it is necessary to determine whether the algorithm must preserve the relative order of records with equal keys.

Bucket sort can be stable if:

1. Elements are distributed into each bucket in the order they appear in the input.
2. The internal sorting algorithm for each bucket is stable.
3. Buckets are concatenated in index order without reversing element order.

If internal sorting is not stable, the relative order of equal-key elements within the same bucket may change. If two elements with equal keys end up in different buckets due to an inconsistent mapping, that is usually a design flaw in the mapping function.

For records, a secondary key can be used or original indices can be kept if stability is required while the internal algorithm does not guarantee it.

## 16. Choosing the internal sorting algorithm

Bucket sort does not mandate insertion sort. The choice depends on bucket sizes and distribution.

| Internal algorithm | Cost on bucket \(i\) | Characteristics |
|---|---:|---|
| Insertion sort | \(O(n_i^2)\) worst-case | Simple, efficient for small or nearly sorted buckets |
| Merge sort | \(O(n_i\log n_i)\) | Stable if implemented stably, requires auxiliary memory |
| Heap sort | \(O(n_i\log n_i)\) | Good worst-case bound, usually in-place |
| Introsort or library sort with suitable guarantees | Usually \(O(n_i\log n_i)\) worst-case per specific contract | Practical, API documentation must be checked |

If an algorithm with an \(O(k\log k)\) bound is used for a bucket of size \(k\), total internal cost does not exceed:

\[
\sum_i O(n_i\log n_i)
\leq O(n\log n).
\]

This provides a better worst-case bound than insertion sort, but may increase constant factors or memory cost. For small buckets, insertion sort is often advantageous because of low overhead and its ability to exploit nearly sorted data.

A practical design can use insertion sort for buckets below a threshold and an \(O(k\log k)\) algorithm for large buckets. Then anomalous buckets do not cause the algorithm to fall into prolonged quadratic behavior.

## 17. Memory of bucket sort

If \(m\) buckets are used and a total of \(n\) elements are stored, auxiliary memory is typically:

\[
O(n+m).
\]

Where:

- \(O(n)\) to store the distributed elements.
- \(O(m)\) to store bucket structures, pointers, or metadata.
- Additional auxiliary space may be needed for the internal sorting algorithm.
- \(O(n)\) may be needed for the result array if not written directly to the output.

If each bucket is a dynamic list, each list has its own capacity and may incur unused capacity. Total capacity may exceed \(n\), but with a reasonable growth policy it is still usually bounded by a constant factor of the stored elements, plus the \(m\) overhead.

If \(m\) is very large relative to \(n\), bucket initialization and metadata costs can dominate. Therefore, one should not choose an arbitrarily large number of buckets without accounting for memory.

## 18. Bucket sort vs. counting sort and radix sort

All three algorithms exploit key domains or digits, but they have different models.

| Algorithm | Organization | Common conditions | Typical complexity |
|---|---|---|---|
| Bucket sort | Partition domain into intervals, sort each bucket | Suitable data distribution | Expected \(O(n)\) in uniform model with \(m=\Theta(n)\) and insertion sort |
| Counting sort | Count occurrences of each key | Small integer key domain \(K\) | \(O(n+K)\) |
| Radix sort | Sort sequentially by each digit | Keys have finite representation and stable distribution | \(O(d(n+K))\) with \(d\) digits and \(K\) values per digit |

Bucket sort is suitable when the value range and distribution allow relatively balanced partitioning. Counting sort is suitable when the key domain is small and counts can be taken directly. Radix sort is suitable when keys have a finite number of digits and can be processed position by position.

Do not choose bucket sort solely because the data is numeric. One must consider the key domain, distribution, and memory cost.

## 19. Floating-point errors and boundary handling

Bucket mapping formulas typically use floating-point division and multiplication. Rounding errors can cause values near a boundary to be mapped to an adjacent bucket.

For safe implementation:

- Clearly specify the input domain, such as \([L,U]\) or \([L,U)\).
- Handle \(x=U\) separately if the domain is closed at the right endpoint.
- Check the index after computation to ensure \(0\leq index<m\).
- Do not use an arbitrary epsilon to alter the ordering of data.
- Use sufficiently accurate arithmetic or integer mapping when the domain allows.
- Define how to handle NaN and infinity if the floating-point type can contain them.

NaN does not follow standard numerical ordering: comparisons such as \(x<NaN\) and \(x>NaN\) are both false under IEEE 754 rules. It must be rejected, grouped separately, or given an appropriate total order before distribution.

When computing \(m(x-L)/(U-L)\), watch out for overflow or loss of precision when \(U-L\) is very large or very small. In the integer case, wider arithmetic can be used to avoid overflow when multiplying before dividing.

## 20. Negative data and arbitrary domains

Bucket sort is not restricted to numbers in \([0,1)\). For a domain \([L,U)\), the normalization formula brings values into the scaled interval:

\[
z=\frac{x-L}{U-L}.
\]

Then:

\[
index(x)=\lfloor mz\rfloor.
\]

If \(L\) is negative, the formula still works when \(U>L\), because the subtraction \(x-L\) produces a non-negative offset for all valid \(x\).

For example, the domain \([-50,50)\) with 10 buckets of width 10:

| Bucket | Value interval |
|---:|---|
| 0 | \([-50,-40)\) |
| 1 | \([-40,-30)\) |
| 2 | \([-30,-20)\) |
| 3 | \([-20,-10)\) |
| 4 | \([-10,0)\) |
| 5 | \([0,10)\) |
| 6 | \([10,20)\) |
| 7 | \([20,30)\) |
| 8 | \([30,40)\) |
| 9 | \([40,50)\) |

The intervals are in ascending order, so concatenating by bucket index still guarantees global order.

## 21. Bucket sort with unknown data distribution

If the distribution is unknown, one should not claim upfront that bucket sort will run in expected linear time. Several measures can be used:

- Scan data to estimate the min/max domain.
- Sample data to estimate density and choose bucket boundaries.
- Use intervals of varying widths to balance expected element counts.
- Monitor bucket sizes during distribution.
- If a bucket exceeds a threshold, use an \(O(k\log k)\) worst-case sorting algorithm for that bucket.
- Choose a fallback for heavily skewed distributions.

Sampling and distribution estimation also have costs. If the algorithm needs to re-read the entire dataset or sort the sample, those steps must be included in the total time. An adaptive method can improve practical performance, but its guarantee conditions must be clearly described.

## 22. General complexity analysis

Let:

- \(n\): number of elements.
- \(m\): number of buckets.
- \(n_i\): number of elements in bucket \(i\).
- \(S(k)\): time to sort a bucket of \(k\) elements.

The general time has the form:

\[
T(n,m)=O\left(m+n+\sum_{i=0}^{m-1}S(n_i)\right).
\]

If insertion sort is used:

\[
T(n,m)=O\left(m+n+\sum_i n_i^2\right).
\]

If an \(O(k\log k)\) sorting algorithm is used:

\[
T(n,m)=O\left(m+n+\sum_i n_i\log n_i\right)
=O(m+n+n\log n).
\]

With \(m=O(n)\), the worst-case bound of using an \(O(k\log k)\) internal sort is \(O(n\log n)\). With insertion sort and an independent uniform distribution, expected time is \(O(n)\), but worst-case remains \(O(n^2)\).

State clearly which bound is being used. Do not write a single line saying "bucket sort is \(O(n)\)" while omitting the distribution assumption and internal sorting algorithm.

## 23. Proof of the worst-case bound when using \(O(k\log k)\) internal sort

Suppose each bucket is sorted by an algorithm with worst-case \(O(k\log k)\). The total internal cost is:

\[
\sum_i O(n_i\log n_i).
\]

Since \(n_i\leq n\), we have:

\[
\log n_i\leq\log n
\]

for non-empty buckets. Therefore:

\[
\begin{aligned}
\sum_i n_i\log n_i
&\leq \sum_i n_i\log n\\
&=\log n\sum_i n_i\\
&=n\log n.
\end{aligned}
\]

Hence total internal cost is \(O(n\log n)\). Adding initialization \(O(m)\), distribution \(O(n)\), and concatenation \(O(n)\), if \(m=O(n\log n)\) then the total remains \(O(n\log n)\). In particular, choosing \(m=\Theta(n)\) gives the \(O(n\log n)\) bound.

This bound does not depend on the uniform distribution assumption, provided the mapping, distribution, and internal algorithm satisfy the stated costs.

## 24. Comparing distribution scenarios

| Scenario | Bucket characteristics | Internal insertion sort |
|---|---|---:|
| Uniform, independent | Bucket sizes are usually small | \(O(n)\) expected when \(m=\Theta(n)\) |
| Nearly uniform | Some buckets slightly skewed | Usually nearly linear, depends on \(\sum n_i^2\) |
| Concentrated in one region | A few large buckets | Can approach \(O(n^2)\) |
| All elements in same bucket | One bucket has \(n\) elements | \(O(n^2)\) |
| Already sorted data but unbalanced mapping | Bucket sizes depend on boundaries | Not automatically linear |
| Estimable distribution and adaptive boundaries | Element counts per bucket are more balanced | Can reduce internal cost, but estimation cost must be counted |

An already sorted input does not automatically make bucket sort fast or slow. What decides performance is how values fall into buckets and the performance of the internal sorting algorithm.

## 25. Bucket sort design and evaluation workflow

When considering bucket sort, perform the following steps:

1. **Identify the key domain:** real-number domain, integer domain, closed or open interval.
2. **Identify the distribution:** uniform, nearly uniform, skewed, multi-cluster, or unknown.
3. **Choose the number of buckets:** balance initialization cost, bucket sizes, and memory.
4. **Design the mapping:** ensure monotonicity and handle endpoints properly.
5. **Choose the internal algorithm:** insertion sort for small buckets; an \(O(k\log k)\) algorithm when a good worst-case bound is needed.
6. **Count bucket sizes:** use \(n_i\) and verify the sum \(\sum_i n_i=n\).
7. **Analyze time:** separate distribution, internal sorting, and concatenation.
8. **State the bound type:** worst-case, expected, or amortized; classic bucket sort mainly uses an expected-value argument by distribution.
9. **Compute space:** \(O(n+m)\), plus auxiliary space of the internal algorithm.
10. **Handle edge/outlier values:** min/max, constant domain, NaN, infinity, duplicates, and overflow.
11. **Measure empirically:** test uniform, skewed, clustered, heavy-duplicate distributions, and the all-in-one-bucket case.
12. **Compare with alternatives:** comparison sort, counting sort, or radix sort according to the data domain.

## 26. Common mistakes

- **Claiming bucket sort is always \(O(n)\).** The expected linear bound depends on the distribution and number of buckets.
- **Counting only the number of buckets.** Sorting cost must be computed per \(n_i\).
- **Ignoring the case where one bucket contains all elements.** With insertion sort, this is \(O(n^2)\).
- **Mapping the maximum value to index \(m\).** The last valid bucket is \(m-1\).
- **Not handling the \(L=U\) domain.** The normalization formula would divide by 0.
- **Using non-monotonic bucket boundaries.** Concatenating buckets can produce wrong results.
- **Not handling negative numbers or out-of-domain values.** Normalization or a clear policy is required.
- **Ignoring floating-point errors.** Values near boundaries may be classified unexpectedly.
- **Letting duplicate elements overwrite one another.** Every input element must be preserved.
- **Omitting the internal sorting algorithm.** The total bound depends directly on this choice.
- **Forgetting the cost of initializing \(m\) buckets.** When \(m\) is large, \(O(m)\) can be significant.
- **Confusing bucket sort with counting sort.** One sorts elements within intervals, while the other counts key frequencies.
- **Generalizing guarantees from a single benchmark.** One test distribution does not represent all inputs.

## 27. Self-check

### Question 1

What are the main phases of bucket sort?

**Answer:** Initializing buckets, distributing each element into a bucket, internally sorting each bucket, and concatenating the buckets in order.

### Question 2

Why does concatenating buckets by index produce a sorted sequence?

**Answer:** The buckets represent ordered, non-overlapping value intervals. Every element in an earlier bucket is less than or equal to any element in a later bucket; each bucket has already been sorted internally.

### Question 3

With \(m=n\) buckets and \(n\) independent uniformly distributed elements, why does internal insertion sort have expected \(O(n)\) time?

**Answer:** We have \(E[\sum_i n_i^2]=2n-1=O(n)\). Total insertion sort cost is bounded by the sum of squared bucket sizes, so the internal component has linear expectation. Distribution and concatenation also take \(O(n)\).

### Question 4

If all elements fall into the same bucket and insertion sort is used, what is the worst-case time?

**Answer:** That bucket contains \(n\) elements, and insertion sort takes \(O(n^2)\) in the worst case. The other buckets are empty.

### Question 5

How can the worst-case bound be improved when data may have a skewed distribution?

**Answer:** Use an internal sorting algorithm with \(O(k\log k)\) worst-case time for a bucket of size \(k\), or switch buckets exceeding a threshold to a suitable fallback algorithm. Then total internal cost is bounded by \(O(n\log n)\), independent of the uniform distribution assumption.

## Conclusion

Bucket sort distributes elements into ordered value intervals, sorts each bucket individually, and then concatenates the results. With \(m=\Theta(n)\), independent uniformly distributed data, and insertion sort within each bucket, the total expected cost is \(O(n)\), because the expected sum of squared bucket sizes is linear. If data concentrates into a single bucket, the worst case of this implementation is \(O(n^2)\). Using an internal algorithm with an \(O(k\log k)\) bound limits the overall worst case to \(O(n\log n)\). When evaluating bucket sort, it is necessary to explicitly state the value domain, mapping, number of buckets, data distribution, internal algorithm, boundary handling, and auxiliary space; linear results are always tied to specific assumptions.
