# Quicksort with balanced, skewed, and duplicate-heavy partitions

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probabilistic analysis. The content also includes lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Searching and Sorting** chapter. Quicksort is a partition-based sorting algorithm: choose an element as a pivot, move elements smaller than the pivot to one side and larger elements to the other side, and then recursively sort the subregions. The algorithm's running time depends strongly on the sizes of the resulting regions.

If partitions are nearly balanced, the recursion tree has logarithmic height and the running time is typically \(\Theta(n\log n)\). If partitions are repeatedly skewed, one region contains almost all remaining elements, and the time can grow to \(\Theta(n^2)\). When the data has many duplicate keys, how elements equal to the pivot are handled also matters: a careless two-way partition can create unnecessarily large branches, whereas a three-way partition can group all elements equal to the pivot into one region and exclude them from further calls.

## 1. Quicksort and the partition step

Given an array A with n elements. A Quicksort call on the index range from low to high performs:

1. If the range has at most one element, it is already sorted.
2. Choose a pivot element within the range.
3. Partition the range according to the relation with the pivot.
4. Recursively sort the unsorted subregions.

In the two-way partition version, if the pivot ends up at position p, elements to the left are placed no greater than the pivot and elements to the right no smaller than the pivot. Then:

~~~text
QUICKSORT(A, low, high):
    if low >= high:
        return

    p = PARTITION(A, low, high)
    QUICKSORT(A, low, p - 1)
    QUICKSORT(A, p + 1, high)
~~~

The exact partition condition depends on the PARTITION algorithm. Some methods place elements equal to the pivot on the left side, some place them on the right side, and some split into three regions. The correctness proof must use the exact invariant of the chosen partitioning method.

### 1.1. Cost of a single partition

A typical partition scans through the current range a constant number of times. Each element is compared with the pivot and may be swapped or moved.

For a range with m elements, the partition cost is:

\[
P(m)=\Theta(m)
\]

If the child calls have sizes k and \(m-k-1\), the time recurrence has the form:

\[
T(m)=T(k)+T(m-k-1)+\Theta(m)
\]

The linear term is the cost at the current node, including choosing the pivot if that operation takes constant or linear time, partitioning, and range management operations. The two T terms describe the work of the child calls.

To analyze Quicksort, the key question is how k varies across calls.

### 1.2. Correctness of partitioning

After partitioning, the pivot must be at a position such that every element in the left region satisfies the ordering condition with the pivot and every element in the right region satisfies the opposite condition. When both regions are sorted recursively, the entire range will be sorted.

An inductive argument:

- A range with 0 or 1 element is already sorted.
- Assume the child calls correctly sort the left region and the right region.
- Partitioning ensures every left element is no greater than every right element according to the relation with the pivot.
- Since the pivot lies between the two regions, combining the three parts yields a non-decreasing range.

For data with duplicate keys, it is necessary to specify clearly how equality is handled. If the left region allows equality with the pivot and the right region also allows equality with the pivot, equal elements may appear on both sides; this can be order-correct but affects balance and performance.

## 2. Balanced partitions: \(\Theta(n\log n)\) time

Balanced partitioning occurs when the two subregions have nearly equal sizes. With n elements, each region has approximately n/2 elements. Ideal recurrence:

\[
T(n)=2T(n/2)+\Theta(n)
\]

This is the standard form of the Master theorem with a = 2, b = 2, and local cost f(n) = Θ(n).

We have:

\[
n^{\log_2 2}=n
\]

The local cost has the same order as \(n^{\log_2 2}\), so:

\[
T(n)=\Theta(n\log n)
\]

### 2.1. View via a recursion tree

At the first level, one partition processes n elements, costing Θ(n).

At the next level, there are two ranges, each of about n/2 elements. The total size of the ranges remains about n, so the total partition cost of the level is Θ(n).

At level j:

- There are approximately \(2^j\) ranges.
- Each range has size approximately \(n/2^j\).
- The total number of elements belonging to ranges at that level is approximately n.

Since each level has total cost Θ(n), and the tree has about \(\log_2 n\) levels, the total time is:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n)
\]

Leaves have size 0 or 1, and the total cost at the leaf level does not change the order of the result.

### 2.2. Partitions do not need to split exactly in half

Suppose at each partition, the two regions have sizes approximately \(\alpha n\) and \((1-\alpha)n\), where \(\alpha\) is a constant satisfying \(0<\alpha<1\) and is bounded away from 0 and 1.

Then the tree depth is still Θ(log n). The total size of ranges at the same level does not exceed n, and the partition cost at sufficiently large levels is of linear order. Therefore, the time is still:

\[
T(n)=\Theta(n\log n)
\]

The crucial point is that the two fractions must not approach 0 or 1 as n grows. A partition of 1 element and n−2 elements does not belong to this balanced case.

### 2.3. Example

With n = 16, if each partition splits nearly in half, the segment sizes along one path can be:

\[
16\to 8\to 4\to 2\to 1
\]

The depth is only about 4 partition steps. At each level, the total number of elements scanned is close to 16. The total work is proportional to \(16\log_2 16\).

## 3. Skewed partitions: \(\Theta(n^2)\) time

Skewed partitioning occurs when the pivot repeatedly produces one very small region and one region nearly equal to the entire current range. The extreme case is when the pivot is always the smallest or largest element in the range.

Then, a call of size n creates subproblems of sizes 0 and n−1:

\[
T(n)=T(n-1)+\Theta(n)
\]

Expanding:

\[
\begin{aligned}
T(n)
&=T(n-1)+cn\\
&=T(n-2)+c(n-1)+cn\\
&=\cdots\\
&=T(1)+c(2+3+\cdots+n)
\end{aligned}
\]

Since:

\[
2+3+\cdots+n=\Theta(n^2)
\]

we get:

\[
T(n)=\Theta(n^2)
\]

### 3.1. The recursion tree becomes a long chain

With skewed partitions, each level leaves only one large child call. The size decreases one unit at a time:

\[
n,\ n-1,\ n-2,\ \ldots,\ 2,\ 1
\]

The partition costs at the levels are Θ(n), Θ(n−1), ..., Θ(1), respectively. The sum of these costs forms an arithmetic progression, which is quadratic.

The recursion depth is also Θ(n). This increases the risk of stack overflow when n is large, in addition to increasing running time.

### 3.2. When do skewed partitions commonly occur?

Several situations can produce skewed partitions:

- Choosing the first element as the pivot in an array already sorted in ascending or descending order.
- Choosing the last element as the pivot when the data has the corresponding unfavorable ordering.
- Nearly sorted data where the pivot selection strategy fails to handle that case.
- Many duplicate keys where a two-way partition always places keys equal to the pivot on the same side.
- Input data crafted deliberately to degrade a fixed pivot strategy.

A sorted array does not make every Quicksort run in Θ(n²). The outcome depends on the pivot selection method and the partitioning rules. Still, a simple pivot strategy can be made repeatedly skewed by ordered inputs.

### 3.3. Numerical example

Suppose each time the last element is chosen as the pivot and partitioning places the pivot at its final position when the array is already sorted in ascending order. With n = 5, the subproblem sizes can be:

\[
5\to 4\to 3\to 2\to 1
\]

The number of elements scanned across the partitions is proportional to:

\[
5+4+3+2=\Theta(5^2)
\]

As n grows, the total work grows quadratically.

## 4. Best-case, worst-case, and average-case analysis

Quicksort does not have a single time order across all inputs and all pivot choices.

| Case | Partition shape | Typical recurrence | Time |
|---|---|---|---|
| Best | Two nearly equal regions | \(2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Balanced with fixed ratio | Both regions shrink by a fraction | \(T(\alpha n)+T((1-\alpha)n)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Worst | One region empty, the other n−1 | \(T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) |
| Expected with random pivot and distinct keys | Partition varies with pivot | Expected recurrence | \(\Theta(n\log n)\) |

The best case describes a favorable partition structure. The worst case is the bound that must be considered when time guarantees are required for every input. The expected case must clearly state the source of randomness: random input or randomly chosen pivot.

### 4.1. Do not equate the average with the arithmetic mean of two cases

One cannot take the average of Θ(n log n) and Θ(n²) and call it the average-case time. One needs a probability distribution over inputs or over pivot choices, and then computes the expectation under that distribution.

If the input is fixed but each pivot choice is independently random, we analyze the expectation over pivot choices. If the pivot is fixed and the input is assumed to be a random permutation, we analyze over the permutation distribution. Both models can lead to similar results in some implementations, but the model being used must be stated explicitly.

## 5. Random pivot and expected time

One way to reduce the risk of systematic skewed partitions is to choose the pivot randomly from the current range. With distinct keys, every element has equal probability of being chosen as the pivot.

If the pivot has rank k in the range sorted by value, the two regions have sizes k−1 and n−k. Therefore, the expected recurrence has the form:

\[
\mathbb E[T(n)]
=\frac1n\sum_{k=1}^{n}
\left(
\mathbb E[T(k-1)]
+\mathbb E[T(n-k)]
\right)
+cn
\]

where c is a constant representing the linear partition cost.

The pivot can fall at any rank. Some choices produce balanced partitions, while others produce skewed partitions. The expectation sums the cost of all cases weighted by their respective probabilities.

The standard result for Quicksort with a random pivot on n distinct keys is:

\[
\mathbb E[T(n)]=\Theta(n\log n)
\]

### 5.1. Counting comparisons by pairs of keys

Assume the keys are distinct and numbered in increasing order from 1 to n. Consider two keys with ranks i and j, where i < j.

These two keys are compared with each other if and only if the first element chosen as a pivot in the rank range from i to j is either i or j. If a key strictly between i and j is chosen first, the two keys fall into different regions and are never directly compared.

There are \(j-i+1\) keys in that range, each equally likely to be chosen first. Therefore:

\[
P(\text{i and j are compared})
=\frac{2}{j-i+1}
\]

Let C be the total number of comparisons between pairs of keys. By linearity of expectation:

\[
\mathbb E[C]
=\sum_{1\leq i<j\leq n}
\frac{2}{j-i+1}
\]

This sum simplifies to:

\[
\mathbb E[C]=2(n+1)H_n-4n
\]

where:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

is the n-th harmonic number. Since \(H_n=\ln n+\Theta(1)\), it follows that:

\[
\mathbb E[C]=\Theta(n\log n)
\]

This exact formula assumes distinct keys and the standard random-pivot model. When there are duplicate keys, the partitioning method and number of recursive regions change; one must analyze according to the algorithm handling duplicates.

### 5.2. What does randomization protect against?

With a random pivot, a fixed ordered input cannot force the algorithm to always pick the smallest or largest element via a fixed positional rule. Expectation over random choices yields Θ(n log n) time on distinct keys.

However:

- A specific run can still encounter a very bad sequence of pivots.
- The worst-case bound across all pivot-choice sequences remains Θ(n²).
- Randomization does not automatically solve the duplicate-heavy issue if a two-way partition handles equality poorly.
- The random number generator, pivot selection method, and partitioning method all affect deployment.

If worst-case O(n log n) time is required, one can consider algorithms with worst-case guarantees such as heapsort or introsort, rather than relying solely on the expectation of randomized Quicksort.

## 6. Many duplicate keys and the issue with two-way partitioning

Suppose the array has many equal values. A two-way partition might place all elements equal to the pivot on the same side. If all n elements are equal, that approach can create two regions of sizes 0 and n−1 on every call.

Then, even though every element has the same value and the range is already in a state needing no further sorting, the algorithm still keeps partitioning nearly the entire range:

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2)
\]

This is why data with many duplicate keys needs an appropriate partitioning strategy.

### 6.1. Three-way partitioning

Three-way partitioning splits the range into:

- Region smaller than the pivot.
- Region equal to the pivot.
- Region larger than the pivot.

Notation:

\[
A[low\ldots lt-1]<p
\]

\[
A[lt\ldots gt]=p
\]

\[
A[gt+1\ldots high]>p
\]

After partitioning, only the smaller and larger regions need to be sorted recursively. The region equal to the pivot is already in its proper relative position and needs no further processing.

Dutch National Flag pseudocode:

~~~text
PARTITION-THREE-WAY(A, low, high):
    pivot = choose_pivot(A, low, high)

    lt = low
    i = low
    gt = high

    while i <= gt:
        if A[i] < pivot:
            swap A[lt], A[i]
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            swap A[i], A[gt]
            gt = gt - 1
        else:
            i = i + 1

    return (lt, gt)
~~~

After the loop, the range is divided into three regions according to the relation with the pivot. When encountering an element greater than the pivot, we swap it with A[gt] and decrement gt, without incrementing i yet because the element just brought from the end has not been inspected.

### 6.2. Three-way Quicksort

~~~text
QUICKSORT-THREE-WAY(A, low, high):
    if low >= high:
        return

    (lt, gt) = PARTITION-THREE-WAY(A, low, high)

    QUICKSORT-THREE-WAY(A, low, lt - 1)
    QUICKSORT-THREE-WAY(A, gt + 1, high)
~~~

If all elements equal the pivot, after one partition pass we have lt = low and gt = high. Both recursive regions are empty, so the algorithm finishes after the Θ(n) work of a single scan.

This is much better than a two-way partition that can produce the chain n, n−1, ..., 1.

## 7. Analyzing Quicksort with many duplicate keys

Let d be the number of distinct values in the array. Three-way partitioning groups all elements equal to the pivot into one region and does not recurse on that region.

Some cases:

- If d = 1, all elements are equal. A single Θ(n) scan suffices.
- If d = 2, after choosing one pivot, elements are split into two value groups; the region equal to the pivot is excluded from recursion. With three-way partitioning, the amount of processing can drop substantially compared to the two-way approach.
- If all elements are distinct, the region equal to the pivot has only one element and the algorithm reverts to ordinary Quicksort behavior.

With a random pivot chosen from the elements and standard three-way partitioning, the expected number of comparisons is typically bounded by \(O(n\log(d+1))\), where d is the number of distinct values. This bound reflects that the algorithm only needs to distinguish different value groups; when d is small, the cost approaches linear. The worst-case bound can still be Θ(n²) if pivots create skewed partitions among distinct values.

### 7.1. Example with all keys equal

Given the array:

\[
[7,7,7,7,7,7,7,7]
\]

Three-way partitioning with pivot 7 performs one scan:

- No elements are smaller than 7.
- All 8 elements belong to the region equal to 7.
- No elements are larger than 7.

There are no child calls. The time is Θ(n), not Θ(n log n) or Θ(n²).

### 7.2. Example with only two values

Given an array consisting of many 2s and 5s. If the pivot is 2, three-way partitioning groups all 2s into the equal-to-pivot region and the 5s into the larger region. Only the region of 5s is called recursively. When pivot 5 is chosen in the subsequent call, the entire remaining region can also be grouped into the equal-to-pivot region.

With two distinct values, only a number of partition passes corresponding to the number of value groups is needed, though each pass may scan the remaining elements. Total work is linear in n for a small fixed number of groups d.

### 7.3. Why is randomizing the pivot alone not enough?

If a two-way partition always pushes elements equal to the pivot to the same side, choosing a random pivot may still fail to remove a large number of duplicate keys from the subproblem. On data where all elements are equal, every pivot has the same value; the partitioning rule can continue creating a large branch.

Randomization improves the pivot rank distribution when keys are distinct. Three-way partitioning directly solves grouping equal keys. The two techniques can be combined.

## 8. Choosing the pivot: impact on tree shape

The pivot determines the sizes of the two recursive regions. A pivot near the median typically yields a balanced partition; a pivot near an extreme yields a skewed partition.

Common strategies:

| Strategy | Selection method | Strengths | Risks or costs |
|---|---|---|---|
| First/last element | Choose by fixed position | Simple, O(1) selection cost | Easily skewed by ordered inputs |
| Random element | Choose a random position | Good expectation on distinct keys | Random number generation cost; worst case still Θ(n²) |
| Median-of-three | Take median of first, middle, last | Avoids some simple ordered cases | Does not guarantee always balanced |
| Exact median | Find median via a selection algorithm | Produces balanced partitions | Higher pivot selection cost; usually not worthwhile on every call |

### 8.1. Median-of-three

Median-of-three picks the median among three elements at the start, middle, and end of the range. This often improves behavior on ascending or descending data compared to always picking the last element.

However, it is a heuristic, not a worst-case guarantee. Inputs can be constructed where the sampled elements still produce skewed partitions.

### 8.2. Randomization by position

One can choose a random index in the range and swap that element into the position used as the pivot. With distinct keys, each rank has equal probability of becoming the pivot.

If data is chosen adversarially to degrade a fixed pivot, randomization makes constructing a bad partition sequence hard to predict. However, one must ensure the random number generator is not fixed in a way that causes the same choice to repeat across ranges.

### 8.3. Pivot selection does not eliminate the need for analysis

Regardless of how the pivot is chosen, each partition still takes Θ(m) for a range of m elements. Pivot selection only changes the sizes of the subproblems and thus changes the total number of levels, total cost, and stack depth.

## 9. Stack space and recursion depth

Quicksort usually partitions in place, so it does not need to create two new subarrays. Auxiliary space mainly comes from the recursive call stack and a few temporary variables.

If partitions are balanced, recursion depth is \(O(\log n)\). If partitions are repeatedly skewed, depth can be \(O(n)\). Therefore, one cannot conclude auxiliary space is always \(O(\log n)\) solely from typical behavior.

### 9.1. Recursing into the smaller region first

One technique to bound stack depth is to always recurse on the smaller region and use a loop to continue processing the larger region:

~~~text
QUICKSORT-BOUNDED-STACK(A, low, high):
    while low < high:
        (lt, gt) = PARTITION-THREE-WAY(A, low, high)

        left_size = lt - low
        right_size = high - gt

        if left_size < right_size:
            QUICKSORT-BOUNDED-STACK(A, low, lt - 1)
            low = gt + 1
        else:
            QUICKSORT-BOUNDED-STACK(A, gt + 1, high)
            high = lt - 1
~~~

At each step, the recursive call only enters the smaller region. Because this region is no larger than half the elements of the current range, stack depth is \(O(\log n)\). The larger region is handled by the loop. This technique bounds stack space but does not by itself change the total number of comparisons; running time can still be \(\Theta(n^2)\) if partitions are repeatedly skewed.

### 9.2. Tail recursion and stack limits

Some compilers or languages can optimize a recursive call at the end of a function. One should not rely on this optimization if the language or deployment configuration does not guarantee it. Writing an explicit loop for the larger branch or always recursing on the smaller branch makes stack control explicit.

## 10. Two-way partitioning, three-way partitioning, and implementation bugs

There are multiple partitioning algorithms. They differ in their invariants, how elements equal to the pivot are handled, and what position is returned.

### 10.1. Lomuto-style partitioning

A Lomuto variant typically uses the last element as the pivot, maintains a region of elements no greater than the pivot, and then places the pivot at the final position of that region. Its advantage is short code that is easy to prove. Its disadvantage is that it can perform many swaps and handle data with many equal keys poorly if all elements equal to the pivot are gathered onto one side.

### 10.2. Hoare-style partitioning

Hoare uses two indices scanning from both ends and swaps elements on the wrong sides. It typically returns a partition boundary, not necessarily the final position of the pivot. When using Hoare, the recursive calls must be based on the returned boundary strictly according to the function's contract. Using the Lomuto call formula with Hoare's index can cause infinite loops or omit elements.

### 10.3. Three-way partitioning

Three-way partitioning is especially useful when duplicates are heavy. It needs a single scan with three indices lt, i, and gt. The loop invariant is:

- Every element before lt is smaller than the pivot.
- Every element from lt to i−1 equals the pivot.
- Every element after gt is larger than the pivot.
- The range from i to gt has not yet been classified.

When the loop terminates, the unclassified region is empty and the three regions have the desired properties.

### 10.4. Comparison of partitioning methods

| Partitioning method | Return value | Points to note |
|---|---|---|
| Lomuto | Usually the pivot's final position | Keys equal to pivot can pile up on one side |
| Hoare | Boundary between two regions | Pivot does not necessarily lie at the boundary; recursive bounds differ from Lomuto |
| Three-way | Two bounds lt and gt of the equal region | No recursion on the equal region; must re-check the element swapped from the end |

### 10.5. Common bugs when partitioning

- Incrementing i after swapping A[i] with A[gt] even though the newly brought element has not been inspected.
- Calling recursion with wrong bounds, causing the pivot to be reprocessed or an element to be dropped.
- Using `<` on one side and `<=` on the other without adjusting the invariant.
- Choosing the pivot by referencing a cell and then swapping so that the pivot value changes before partitioning finishes; a stable pivot value should be saved when needed.
- Failing to handle an empty range or a single-element range.
- In Hoare, treating the return value as the final position of the pivot.
- With duplicate keys, letting all elements equal to the pivot pile into one recursive region.

## 11. Proving the correctness of Quicksort

A complete proof consists of the correctness of partitioning and the correctness of recursion.

### 11.1. Three-way partitioning invariant

In the Dutch National Flag algorithm, at the start of each loop iteration:

\[
A[low\ldots lt-1]<pivot
\]

\[
A[lt\ldots i-1]=pivot
\]

\[
A[gt+1\ldots high]>pivot
\]

The region \(A[i\ldots gt]\) is unclassified.

There are three cases:

1. If A[i] < pivot, swap A[i] with A[lt], increment lt and i. The small element is moved into the smaller region; the element at the old i position has already been inspected or belongs to the equal-to-pivot region.
2. If A[i] > pivot, swap A[i] with A[gt], decrement gt. Do not increment i because the element just swapped in has not been inspected.
3. If A[i] = pivot, increment i to expand the equal-to-pivot region.

Each step decreases the size of the unclassified region. When i > gt, the loop ends and the three regions are correctly classified.

### 11.2. Induction on range size

Base case: a range with at most one element is already sorted.

Inductive step: assume the two recursive calls correctly sort the regions smaller than and larger than the pivot. Partitioning has ensured that every element in the smaller region is smaller than the pivot, every element in the larger region is larger than the pivot, and the middle region equals the pivot. Since both subregions are sorted correctly, the entire range after combining the three regions is non-decreasing.

Because each recursive call processes a range strictly smaller than the original range (with the pivot belonging to the equal region), the algorithm eventually terminates and returns a sorted sequence.

### 11.3. Correctness does not imply good performance

A skewed partitioning method can still be correct. It merely makes the recursion tree deep and increases running time. Conversely, a partitioning method that looks balanced but drops elements or uses wrong boundaries is incorrect.

We must evaluate separately:

- Correctness of partitioning.
- Correctness of recursive calls.
- Balance and time cost.
- Stack space.
- Handling of duplicate keys.

## 12. Empirical measurement and choosing a variant

To evaluate Quicksort, one should use many types of data:

- Random arrays with distinct keys.
- Arrays already sorted in ascending order.
- Arrays already sorted in descending order.
- Nearly sorted arrays.
- Arrays with all keys equal.
- Arrays with a few heavily repeated values.
- Arrays with many distinct values but skewed frequencies.
- Small arrays, large arrays, and sizes near the stack limit.

Record:

- Running time.
- Number of comparisons.
- Number of swaps.
- Number of partition calls.
- Maximum recursion depth.
- Stack space or auxiliary space.
- Number of times elements equal to the pivot are processed.

### 12.1. Do not measure just a single run

A random pivot can cause results to differ between runs on the same data. One should run multiple times with a controlled seed, report the median and percentiles of running time, and keep a worst-case benchmark to observe risk.

If comparing two-way and three-way variants, one must use the same dataset and the same environmental conditions. For duplicate-heavy data, measure separately because that is the case three-way partitioning is designed to improve.

### 12.2. Introsort and worst-case guarantees

Some sorting libraries use a hybrid strategy such as introsort: start with Quicksort, monitor recursion depth, and switch to heapsort when depth exceeds a threshold. This preserves Quicksort's good average performance and avoids the quadratic worst-case time of an overly skewed partition sequence.

When using a standard library, one must check the guarantees of the specific implementation and version. One should not assume every function named sort uses the same algorithm or has the same worst-case bound.

## 13. Complexity summary table

Assume each partition takes Θ(m) for a range of m elements:

| Scenario | Partition form | Time | Typical stack depth |
|---|---|---:|---:|
| Balanced | Two regions near n/2 | \(\Theta(n\log n)\) | \(O(\log n)\) |
| Fixed ratio away from boundaries | \(\alpha n\) and \((1-\alpha)n\) | \(\Theta(n\log n)\) | \(O(\log n)\) |
| Maximum skew | 0 and n−1 | \(\Theta(n^2)\) | \(O(n)\) |
| Random pivot, distinct keys | Random partition | \(\Theta(n\log n)\) expected | \(O(\log n)\) expected; worst case \(O(n)\) |
| All keys equal, unfavorable two-way partition | Repeated 0 and n−1 | Can be \(\Theta(n^2)\) | Can be \(O(n)\) |
| All keys equal, three-way partition | Equal-to-pivot region spans whole range | \(\Theta(n)\) | \(O(1)\) child calls |

The table describes typical cases. Exact results depend on the pivot selection rule, equality handling, and whether the implementation bounds the stack.

## 14. Common mistakes

**Assuming Quicksort always takes O(n log n) time.** This is the best-case or expected result under appropriate assumptions. The worst case of skewed partitioning is Θ(n²).

**Looking only at the pivot without looking at the sizes of the two regions.** The pivot value matters less than its rank in the current range. Subregion sizes must be analyzed.

**Assuming sorted data always makes Quicksort slow.** This depends on pivot selection and partitioning. A suitable pivot selection strategy can handle ordered data well.

**Thinking a random pivot eliminates the worst case.** Randomization improves expectation; sequences of pivot choices yielding Θ(n²) time still exist.

**Ignoring duplicate keys.** If elements equal to the pivot are repeatedly pushed to the same side, duplicate-heavy data can produce very skewed partitions.

**Using three-way partitioning but incrementing i after every swap.** When swapping with A[gt], the newly brought element is unclassified; it must be re-checked.

**Using the wrong returned boundary for Hoare or Lomuto.** The two partitioning styles have different contracts. Recursive calls must match the style being used.

**Concluding the stack is always O(log n) because Quicksort is usually balanced.** Worst-case partitions can create O(n) depth. To bound the stack, one must use a recurse-on-smaller-branch strategy or a hybrid algorithm.

**Confusing in-place partitioning with absolute O(1) space.** Quicksort still uses a recursion stack, temporary variables, and possibly buffers of the pivot generator.

**Comparing benchmarks while ignoring the data.** One variant may perform well on distinct keys but poorly on duplicate-heavy data. One must measure according to the workload.

## 15. Workflow for analyzing a Quicksort implementation

When reading or designing Quicksort, follow these steps:

1. **Identify pivot selection:** fixed, random, median-of-three, or another strategy?
2. **Identify partition contract:** does it return the pivot position or a region boundary? Where are elements equal to the pivot placed?
3. **Write the sizes of the two regions:** call them k and n−k−1 or three-way form with separate sizes.
4. **Compute partition cost:** typically Θ(n) for the current range.
5. **Write the recurrence:** use the exact region sizes, without assuming balance before proving it.
6. **Analyze the tree:** determine total cost per level and depth.
7. **Examine duplicate keys:** check whether the equal-to-pivot region is excluded from recursion.
8. **Analyze expectation:** state clearly whether randomness is in the pivot or in the input.
9. **Analyze stack:** worst-case depth can be linear; check whether stack depth is bounded.
10. **Check correctness:** partition invariant, range boundaries, and termination condition.
11. **Benchmark multiple data patterns:** random, ordered, skewed, duplicate-heavy, and varying sizes.
12. **Consider hybrid algorithms:** if worst-case guarantees are needed, consider introsort or an algorithm with an appropriate worst-case bound.

## 16. Self-check exercises

**Exercise 1.** If each partition splits the array into two nearly equal halves and the partition cost is Θ(n), write the recurrence and determine the running time.

**Exercise 2.** If the pivot is always the smallest element, what form does the recurrence take? Expand it and determine the running time.

**Exercise 3.** Why does a partition with ratio \(\alpha n\) and \((1-\alpha)n\), where \(\alpha\) is a constant bounded away from 0 and 1, still give Θ(n log n) time?

**Exercise 4.** With a random pivot on distinct keys, what is the probability that a pair of keys of ranks i and j are compared?

**Exercise 5.** Why does a random pivot not guarantee O(n log n) worst-case time?

**Exercise 6.** An array has all elements equal. In what time does three-way partitioning handle it and why?

**Exercise 7.** In the Dutch National Flag loop, why is i not incremented immediately after swapping A[i] with A[gt]?

**Exercise 8.** Distinguish Lomuto and Hoare partitioning by return value and recursive call structure.

**Exercise 9.** How can stack space be bounded to O(log n) even when partitions are skewed?

**Exercise 10.** When should introsort be considered instead of pure Quicksort?

### Answer hints

1. \(T(n)=2T(n/2)+\Theta(n)\), so \(T(n)=\Theta(n\log n)\).
2. \(T(n)=T(n-1)+\Theta(n)\). The sum \(n+(n-1)+\cdots+1=\Theta(n^2)\).
3. The largest size decreases by a fixed factor smaller than 1 so the depth is logarithmic; the total size of ranges at each level is Θ(n), hence the total is Θ(n log n).
4. \(2/(j-i+1)\), because the first element chosen as pivot in the rank range i to j must be i or j.
5. There is still positive probability of a sequence of pivots repeatedly near an extreme. A good expected bound does not eliminate every bad choice sequence.
6. Θ(n), because one scan groups all elements into the equal-to-pivot region and the two recursive regions are empty.
7. The element swapped from the end into position i has not been classified yet; it must be inspected before incrementing i.
8. Lomuto usually returns the pivot's final position; Hoare returns a partition boundary and the pivot does not necessarily lie at that boundary. Child call bounds must follow the exact contract.
9. Always recurse on the smaller region and process the larger region with a loop. The size of the recursive branch does not exceed half of the current range.
10. When Quicksort's good average performance is needed while limiting the risk of Θ(n²) worst-case time, especially in general-purpose libraries with uncontrolled inputs.

## Conclusion

Quicksort's running time depends on partition shape. Balanced or fixed-ratio shrinking partitions yield Θ(n log n) time; repeatedly skewed partitions can lead to Θ(n²) time and linear stack depth. With a random pivot on distinct keys, expected time is Θ(n log n), but that is not a guarantee for every run.

When data has many duplicate keys, three-way partitioning groups elements equal to the pivot and avoids recursing on that region; the all-equal-keys case thus requires only one linear scan. Analyze subregion sizes, partition cost, equality handling, and stack depth accurately. Pivot selection, stack bounding, and using a hybrid algorithm should be based on the type of time guarantee the application requires.