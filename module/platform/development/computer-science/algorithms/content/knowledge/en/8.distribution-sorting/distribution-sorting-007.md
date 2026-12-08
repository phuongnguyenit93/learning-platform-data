# Bucket Sort and Data Distribution Assumptions

## Learning Objectives

After this lesson, you will be able to:

1. Explain **bucket sort**: mapping keys into value intervals, sorting each bucket, and concatenating the results.
2. Distinguish **algorithm correctness** from **data distribution assumptions for good performance**.
3. Design a bucket-mapping function with clear boundaries; handle boundary values, negatives, duplicates, empty arrays, and stability.
4. Analyze bucket sizes, expected cost when inputs are independent and uniformly distributed, and the **worst case when data is heavily skewed**.
5. Implement bucket sort in Java 17+ for a specified integer domain, test it, and compare it with counting sort, radix sort, and comparison sorts.

## 1. What Is Bucket Sort?

Bucket sort belongs to the **distribution sorting** family. Instead of directly comparing all elements with one another in a single structure, we use **value-domain information** to partition the sequence into multiple **buckets**.

Typical workflow:

1. **Choose the key domain and bucket intervals.** For instance, integers from 0 to 99 are divided into five roughly equal intervals.
2. **Distribute:** for each input element, compute its bucket index and append the element to that bucket.
3. **Sort internally:** sort each bucket with a suitable algorithm, often insertion sort when buckets are expected to be small.
4. **Concatenate results:** iterate over the buckets in ascending value order and concatenate the sorted elements from each bucket.

Diagram:

```text
Input: [42, 5, 19, 80, 62, 41, 21, 99, 40, 20]
                         |
                Distribute by key
                         |
Bucket 0 [0,20):     [5, 19]
Bucket 1 [20,40):    [21, 20]
Bucket 2 [40,60):    [42, 41, 40]
Bucket 3 [60,80):    [62]
Bucket 4 [80,100):   [80, 99]
                         |
                 Sort each bucket
                         |
Bucket 0: [5, 19]
Bucket 1: [20, 21]
Bucket 2: [40, 41, 42]
Bucket 3: [62]
Bucket 4: [80, 99]
                         |
                    Concatenate
                         v
[5, 19, 20, 21, 40, 41, 42, 62, 80, 99]
```

Two facts must be kept separate:

- **Correctness:** if every element in an earlier bucket is no greater than every element in a later bucket, and each bucket is properly sorted, then concatenating the buckets produces a globally sorted sequence.
- **Performance:** if elements spread fairly evenly across many buckets, the internal sorting subproblems become small. If nearly all elements land in the same bucket, distribution does not meaningfully reduce internal sorting cost.

Thus, the name “bucket sort” does not by itself guarantee linear runtime. **The data distribution model, bucket count, and in-bucket sorting algorithm** determine performance.

## 2. Problem Model and Input Contract

In our main example, consider:

- Array `a` of `n` integers, possibly with duplicates.
- Valid domain: `0 <= a[i] < B`, where `B` is a positive integer.
- `k >= 1` buckets indexed `0, 1, ..., k-1`.
- Output must be a new array containing the exact original values with exact multiplicities, sorted in non-decreasing order.
- The original array remains unmodified (the Java demo returns a new result array).
- If an element falls outside the declared domain, throw an error—**never** silently drop it or clamp it into a wrong bucket.

Bucket index mapping formula:

\[
b(x)=\left\lfloor\frac{kx}{B}\right\rfloor,\qquad 0\le x<B.
\]

Since `0 <= x < B`, we have `0 <= kx/B < k`, so `0 <= b(x) < k` always holds. In particular, when `x=B-1`, `b(x)` never exceeds `k-1`.

Example `B=100`, `k=5`:

| Bucket Index | Value Interval | Sample Values |
| ---: | --- | --- |
| 0 | `[0,20)` | 0, 5, 19 |
| 1 | `[20,40)` | 20, 21, 39 |
| 2 | `[40,60)` | 40, 41, 42, 59 |
| 3 | `[60,80)` | 60, 62, 79 |
| 4 | `[80,100)` | 80, 99 |

When `B` is not divisible by `k`, integer intervals can differ slightly in size. The formula remains valid because the bucket index is **non-decreasing** as `x` increases.

**Do not arbitrarily write `b(x)=x/k`**, unless `k` is simultaneously defined as **bucket width** rather than **bucket count**. Throughout this lesson, `k` always denotes the **number of buckets**, and `B` is the exclusive upper bound of the value domain.

### Mapping for Normalized Real Numbers

The textbook formulation considers real keys `x` in the half-open interval `[0,1)`:

\[
b(x)=\lfloor kx\rfloor.
\]

For `k=5`, `x=0.62` falls into bucket `3` because `floor(5 * 0.62)=3`.

**The boundary `1` is not in `[0,1)`.** If `x=1.0` and you apply this formula directly, the resulting index is `k`—out of bounds for buckets `0..k-1`. You must pick an explicit contract: reject `1`, or use the closed interval `[0,1]` and handle the upper endpoint explicitly. Never blindly multiply and index out of bounds.

For a general interval `[min, max)` with `max > min`, the ideal real-number formula is:

\[
b(x)=\left\lfloor k\,\frac{x-min}{max-min}\right\rfloor.
\]

In code, validate endpoints, overflow, floating-point precision, and `NaN`/infinities. For integers, use a wide type when multiplying the numerator before division to prevent `int` overflow.

## 3. Algorithm Pseudocode

Assume a `bucketIndex(x)` function guaranteeing **monotonicity with respect to keys**: if `x < y`, then `bucketIndex(x) <= bucketIndex(y)`; more importantly, for any two elements in different buckets, the key in the lower-indexed bucket must precede the key in the higher-indexed bucket.

```text
BUCKET_SORT(a, B, k):
    requires:
        a is non-null
        B > 0, k >= 1
        every element x satisfies 0 <= x < B

    create k empty buckets buckets[0..k-1]

    for each x in a in input order:
        index <- floor(k * x / B)
        append x to the end of buckets[index]

    for index from 0 to k-1:
        sort buckets[index] in ascending order

    create result as a new array of the same length as a
    for index from 0 to k-1:
        copy elements of buckets[index] to the end of result

    return result
```

With dynamic lists as buckets, **appending to the end of a bucket** takes amortized constant time per element. In standard analysis, distribution and concatenation cost `O(n+k)` assuming reasonable list allocation/writes. If you choose a different bucket data structure, re-analyze its operation costs.

**The internal sorting algorithm does not have to be insertion sort.** You can choose insertion sort for small buckets, an `O(m log m)` algorithm for large buckets, or an adaptive strategy. Changing the in-bucket sort preserves **correctness** under the same argument, while **complexity and stability** must be re-evaluated.

## 4. Complete Five-Bucket Execution Trace

Consider:

```text
a = [42, 5, 19, 80, 62, 41, 21, 99, 40, 20]
B = 100
k = 5
```

With `b(x) = floor(5*x/100)`:

| Element `x` | Index `b(x)` | Bucket |
| ---: | ---: | --- |
| 42 | 2 | Bucket 2 |
| 5 | 0 | Bucket 0 |
| 19 | 0 | Bucket 0 |
| 80 | 4 | Bucket 4 |
| 62 | 3 | Bucket 3 |
| 41 | 2 | Bucket 2 |
| 21 | 1 | Bucket 1 |
| 99 | 4 | Bucket 4 |
| 40 | 2 | Bucket 2 |
| 20 | 1 | Bucket 1 |

End of distribution phase:

```text
bucket[0] = [5, 19]
bucket[1] = [21, 20]
bucket[2] = [42, 41, 40]
bucket[3] = [62]
bucket[4] = [80, 99]
```

Internal sorting phase via insertion sort:

```text
bucket[0] = [5, 19]
bucket[1] = [20, 21]
bucket[2] = [40, 41, 42]
bucket[3] = [62]
bucket[4] = [80, 99]
```

Concatenate sequentially from bucket 0 to bucket 4:

```text
result = [5, 19, 20, 21, 40, 41, 42, 62, 80, 99]
```

We never need to compare `19` in bucket 0 with `20` in bucket 1 directly, because **bucket boundaries guarantee** every key in bucket 0 is smaller than every key in bucket 1. That is the benefit of using range information: internal comparisons happen only among elements landing in the same bucket.

## 5. Proof of Correctness

We must prove **both sorted order** and **multiset preservation**.

### 5.1. No Elements Lost, Added, or Altered

Each input element is visited once and placed into **exactly one bucket**. The condition `0<=b(x)<k` ensures a valid bucket index. Internal sorting only permutes positions without changing element multiplicities. Concatenation copies every element of every bucket once. Hence the output sequence is **a permutation (as a multiset)** of the input sequence.

### 5.2. Ordering Within Each Bucket

Suppose the internal sorting algorithm sorts bucket `j` under the same ascending key relation. Upon completing this phase, every adjacent pair inside bucket `j` is non-decreasing. This must be guaranteed by the internal sorting algorithm; it does not follow from distribution alone.

### 5.3. Ordering Across Buckets

With `b(x)=floor(kx/B)`, if `b(x)<b(y)` then `x<y` must hold. Indeed, suppose to the contrary `x>=y`; multiplying by `k/B>0` and applying the non-decreasing floor function yields `b(x)>=b(y)`, a contradiction.

Thus every element in a lower-indexed bucket is **strictly smaller** than every element in a higher-indexed bucket. Once each bucket is sorted individually, concatenating them in ascending bucket index order produces a globally non-decreasing sequence.

Combined with multiset preservation, the output is correct for every valid input, **without assuming random or uniformly distributed data**.

### 5.4. Termination

The distribution phase loops over finitely many (`n`) elements; there are `k` buckets, each holding finitely many elements; internal insertion sort uses bounded forward/backward index loops; concatenation copies `n` elements. Thus the program terminates.

**Key conclusion:** the uniform distribution assumption helps prove **expected performance**, not the **correctness** of bucket sort.

## 6. Cost in Terms of Bucket Sizes

Let:

- `n`: number of input elements.
- `k`: number of buckets.
- `b_j`: number of elements falling into bucket `j`, for `0<=j<k`.
- Always `b_0+b_1+...+b_{k-1}=n`.

Assuming each bucket is sorted with insertion sort, with an `O(b_j^2)` upper bound on a bucket of `b_j` elements: initializing buckets costs `O(k)`, distribution costs `O(n)`, and concatenation costs `O(n)`.

Hence:

\[
T(n,k)=O\left(n+k+\sum_{j=0}^{k-1} b_j^2\right).
\]

This is a **bound in terms of actual bucket counts**. It explains why distribution matters:

- If buckets are all small, the sum of squares `b_j^2` is small.
- If one bucket receives almost all `n` elements, `b_j^2` can reach `n^2`.
- If too many buckets are chosen, the `O(k)` cost to initialize and scan buckets becomes significant.

### Balanced Distribution

Suppose `n` elements split nearly evenly across `k` buckets, each having roughly `n/k` elements. Then:

\[
\sum b_j^2 \approx k\left(\frac nk\right)^2=\frac{n^2}{k}.
\]

Corresponding cost bound:

\[
O\left(n+k+\frac{n^2}{k}\right).
\]

If `k` is on the order of `n` and every bucket holds a constant-bounded number of elements, runtime is `O(n)`. Yet **an arbitrary sequence does not automatically balance** just because we choose `k=n`: all elements can still land in one bucket.

### Worst Case with Insertion Sort

If nearly all elements fall into one bucket and arrive in reverse order with distinct keys, insertion sort on that bucket can perform `Theta(n^2)` comparisons and shifts.

Example with `B=100`, `k=5`:

```text
Input = [19, 18, 17, 16, 15]
All values belong to bucket[0], since all lie in [0,20).
Bucket[0] before sorting = [19,18,17,16,15].
```

The algorithm essentially runs insertion sort on five reversed elements. Scaling to arbitrary size: pick `B=n^2`, `k=n`, and input `[n-1,n-2,...,0]` for `n>=2`; all elements still fall into bucket 0 because `floor(nx/n^2)=floor(x/n)=0` for `0<=x<n`. Sorting bucket 0 with insertion sort then takes `Theta(n^2)`, **even though bucket count equals element count**.

Therefore, with internal insertion sort, the general worst case has bound **`O(n^2+k)`**, and there exist input families achieving that quadratic term. Never state “bucket sort is always `O(n)`” without specifying the distribution model and bucket-count choice.

### Auxiliary Space

Using `k` bucket lists storing all `n` elements requires `O(n+k)` space for buckets and elements. The program below also allocates an output array of length `n`; total auxiliary space remains `O(n+k)`, not `O(1)`.

The allocation overhead of a particular list structure, boxing `int` into `Integer` in Java, and object headers can be substantially larger than simple element counts, though they do not change the asymptotic `O(n+k)` order in the standard model.

## 7. Which Assumptions Yield Linear Expected Time?

A classic analysis assumes:

1. Each key `X_i` is drawn **independently** of the other keys.
2. Each `X_i` is **uniformly** distributed on `[0,1)`.
3. `k` equal-width subintervals are used; each key has probability `1/k` of entering any given bucket.
4. Each bucket is sorted using insertion sort.
5. Distribution and appending to a bucket list are accounted for as in Section 6.

Then each bucket size `b_j` follows a binomial distribution `Binomial(n,1/k)`. Although the `b_j` values are not mutually independent because their sum is always `n`, we **do not need them to be independent** to compute the expectation of the sum of squares.

Writing `b_j = sum_i I(X_i falls in bucket j)` and using independence across **distinct elements**:

\[
\mathbb E[b_j^2]
 = \mathbb E[b_j]+\mathbb E[b_j(b_j-1)]
 =\frac nk+\frac{n(n-1)}{k^2}.
\]

Summing over `k` buckets:

\[
\mathbb E\left[\sum_{j=0}^{k-1} b_j^2\right]
 =n+\frac{n(n-1)}{k}.
\]

Hence:

\[
\mathbb E[T(n,k)]
=O\left(n+k+\frac{n^2}{k}\right).
\]

Choosing `k=n` for `n>=1`:

\[
\mathbb E\left[\sum b_j^2\right]=2n-1,
\qquad
\mathbb E[T(n,n)]=O(n).
\]

That is the basis for saying “bucket sort can achieve **linear expected time**”.

**Do not swap assumptions:** if each element is uniformly distributed individually yet they are **completely dependent**—for instance every element equals the same random draw `U`—then buckets do not receive independent samples. All elements can land in the same bucket. The `1/k^2` probability for two elements sharing a bucket no longer holds. Hence “uniform” without specifying independence is insufficient for this proof.

Another caution: `E[T]=O(n)` is a statement about **expectation over the data model**, not a guarantee that every single run is fast; a rare sample or adversarial input can still cause severe skew.

### What If k Is Fixed While n Grows?

Suppose we pick exactly five buckets regardless of input size and elements are genuinely uniformly distributed. Then the quadratic bound on internal sorting yields:

\[
O\left(n+5+\frac{n^2}{5}\right)=O(n^2).
\]

So never write “uniform data ⇒ `O(n)`” while omitting the condition that **bucket count must scale appropriately with `n`** (when still using insertion sort). The Java example below uses five buckets to **demonstrate the algorithm on a short array**, not to claim five buckets are optimal for all sizes.

## 8. Non-Uniform Distributions: Why Can Bucket Sort Perform Poorly?

Real-world data is rarely perfectly uniform:

- Exam scores often cluster around the mean.
- Response latencies are typically right-skewed, with many small values and a few large outliers.
- Product prices, transactions, or heights may cluster in bands.
- Many records share the same key, such as the same status or code.
- An adversary may deliberately craft inputs that overload one bucket.

Using **equal-width intervals** when data clusters in a narrow region makes bucket loads unbalanced. One large bucket can dominate total cost.

**Distinguish two scenarios:**

1. **Many distinct keys clustered in one bucket in reverse order:** insertion sort on that bucket easily hits quadratic worst-case work.
2. **Many identical keys:** they also cluster in one bucket, yet insertion sort with shift condition `previous > key` performs minimal shifts when keys are all equal. Thus “all elements equal” **does not by itself prove** a run takes `Theta(n^2)`; the general `b_j^2` upper bound can be loose on that input.

What matters for performance is **the volume and internal order of data inside each bucket**, not merely how many buckets are non-empty. When profiling or benchmarking, inspect max bucket size and comparison/shift counts.

### Mitigations When Distribution Is Unknown or Non-Uniform

- **Inspect beforehand:** sample the data to estimate distribution, duplicate rate, min/max, and outliers; account for sampling cost.
- **Quantile bucketing:** if a reliable distribution is known, pick boundaries so each bucket has roughly equal probability. This differs from equal **value** spacing. Ensure the bucket mapping stays monotonic and handle boundary duplicates properly.
- **Adaptive per-bucket sorting:** if a bucket grows large, switch to an algorithm with better worst-case bounds than insertion sort instead of letting one bucket become a bottleneck.
- **Cap bucket count:** too many buckets increase allocation and scanning overhead, leaving most buckets empty.
- **Switch algorithms:** if no distribution assumption holds and `O(n log n)` worst-case guarantees are needed, pick a suitable comparison sort; if the integer domain is small, consider counting sort; if keys have digit/byte structure, consider radix sort.

These mitigations carry their own costs and preconditions. In particular, quantile estimation does not automatically solve **heavy duplicate keys**: you cannot split a single key value across multiple value intervals and still expect concatenation alone to preserve stability without explicit tie-handling and distribution rules.

## 9. Complete Java 17+ Program

Save the example as **`BucketSortDemo.java`**. It operates on `int[]` in the domain `[0, upperExclusive)`, maps using the formula in Section 2, uses `ArrayList<Integer>` per bucket, and performs **stable insertion sort** inside each bucket. The input array is unmodified.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class BucketSortDemo {

    // Stable insertion sort within one bucket.
    private static void insertionSort(List<Integer> bucket) {
        for (int i = 1; i < bucket.size(); i++) {
            int key = bucket.get(i);
            int j = i - 1;

            while (j >= 0 && bucket.get(j) > key) {
                bucket.set(j + 1, bucket.get(j));
                j--;
            }

            bucket.set(j + 1, key);
        }
    }

    // Returns a NEW sorted array; does not modify input.
    public static int[] bucketSort(
            int[] input, int upperExclusive, int bucketCount) {

        if (input == null || upperExclusive <= 0 || bucketCount <= 0) {
            throw new IllegalArgumentException(
                    "Require non-null input, upperExclusive > 0, "
                            + "bucketCount > 0");
        }

        List<List<Integer>> buckets = new ArrayList<>(bucketCount);
        for (int i = 0; i < bucketCount; i++) {
            buckets.add(new ArrayList<>());
        }

        for (int value : input) {
            if (value < 0 || value >= upperExclusive) {
                throw new IllegalArgumentException(
                        "Value outside [0, upperExclusive): " + value);
            }

            // Multiply as long to avoid int overflow.
            int index = (int) (
                    ((long) value * bucketCount) / upperExclusive);
            buckets.get(index).add(value);
        }

        for (List<Integer> bucket : buckets) {
            insertionSort(bucket);
        }

        int[] result = new int[input.length];
        int write = 0;

        for (List<Integer> bucket : buckets) {
            for (int value : bucket) {
                result[write++] = value;
            }
        }

        return result;
    }

    public static void main(String[] args) {
        int[] input = {42, 5, 19, 80, 62, 41, 21, 99, 40, 20};

        int[] result = bucketSort(input, 100, 5);
        System.out.println("Original: " + Arrays.toString(input));
        System.out.println("Sorted: " + Arrays.toString(result));

        int[] duplicateKeys = {50, 0, 50, 99, 0, 0};
        System.out.println("Duplicates: " + Arrays.toString(
                bucketSort(duplicateKeys, 100, 5)));

        System.out.println("Empty: " + Arrays.toString(
                bucketSort(new int[0], 100, 5)));
    }
}
```

Compile and run with JDK 17 or later from the file's directory:

```bash
javac BucketSortDemo.java
java BucketSortDemo
```

Stdout:

```text
Original: [42, 5, 19, 80, 62, 41, 21, 99, 40, 20]
Sorted: [5, 19, 20, 21, 40, 41, 42, 62, 80, 99]
Duplicates: [0, 0, 0, 50, 50, 99]
Empty: []
```

### Why Does the Code Satisfy the Contract?

- `bucketCount` must be positive, ensuring at least one bucket.
- `upperExclusive` is positive and every value lies in `[0, upperExclusive)`, so mapping never yields a negative or out-of-bounds index.
- `((long)value * bucketCount)` widens the product to `long` **before** multiplication, preventing `int` overflow when both operands are large. Because `value<upperExclusive` and `bucketCount>0`, the quotient lies in `[0,bucketCount)`. With two non-negative `int` operands, the maximum product fits comfortably in `long`.
- Every element is added **exactly once** to its corresponding bucket's list.
- `insertionSort` uses `>`, shifting only strictly larger keys; equal keys are never shifted past one another inside a bucket.
- `result` has the same length as `input` and is filled with all elements from each bucket in ascending bucket index order.
- `input` is untouched: we only read its values during distribution.
- An empty array is valid, creating empty buckets and returning `[]`.
- `0` enters the first bucket; `upperExclusive - 1` enters a valid bucket at the upper end of the domain. Values equal to `upperExclusive` are rejected.

**Limitation of the demo:** creating `bucketCount` bucket objects can consume substantial memory when `bucketCount` is huge. Do not assume this method is automatically memory-optimal or viable for arbitrary user-supplied `bucketCount`; production code needs resource limits.

### Why Use Insertion Sort for Each Bucket?

For small buckets, insertion sort is simple, has low setup overhead, and runs fast when element counts are tiny or nearly sorted. However, if a bucket grows large, its quadratic worst case becomes a problem. Switching to an internal sort with tighter bounds changes the analysis in Sections 6–7; never apply the **insertion sort** expectation formula to every possible in-bucket sorter.

## 10. Is Bucket Sort Stable?

**It can be stable, though not by default.** A stable sorting algorithm must preserve the relative order of **distinct records sharing the same comparison key**.

Bucket sort is stable if all of the following hold simultaneously:

1. All records with equal keys map to the **exact same bucket** (for example, bucket index is a deterministic function of the key).
2. Records are appended to buckets in **input traversal order**.
3. The sorting algorithm **inside each bucket is stable**.
4. Buckets are concatenated from lowest index to highest without altering their internal ordering.

For instance, given `(A,score=42)` and `(B,score=42)` with `A` before `B`, both enter the same bucket by score. If the bucket stores them in arrival order and uses a stable internal sort, `A` stays before `B`.

Conversely, using an unstable internal sort or scattering equal-key records into different buckets without an ordering rule causes bucket sort to lose stability. In Section 9's `int[]` program, two `42` values are indistinguishable by identity; to **test stability**, test on records carrying both an `id` and a numeric key.

**Stability is orthogonal to uniform distribution**: a design can be stable on skewed data and still be slow; a design on uniform data can be fast yet unstable.

## 11. Comparison with Counting Sort, Radix Sort, and Comparison Sort

| Algorithm | Condition / Mechanism | Performance and Caveats |
| --- | --- | --- |
| **Bucket sort** | Distribute keys into interval buckets, sort internally, concatenate | Can achieve expected `O(n)` under distribution assumptions and `k≈n`; worst case depends on internal sort; `O(n+k)` memory in demo |
| **Counting sort** | Count occurrences of each integer key in a sufficiently small discrete domain, then construct output | `O(n+R)` time and `O(n+R)` space for stable output-array version; `R` is domain size |
| **Radix sort** | Process digits/bytes pass by pass using stable distribution | Cost depends on digit pass count and base; requires key representation/sign strategy and pass stability |
| **Merge sort** | Divide, sort, and merge by comparisons | `O(n log n)` worst-case in standard design; can be stable; does not require uniform distribution |

A common misconception: “Bucket sort is a non-comparison sort so it automatically beats the `Omega(n log n)` bound.” In fact, **bucket sort typically still compares elements inside each bucket**. Its efficiency stems from **domain information and distribution assumptions**, not a magical mechanism eliminating comparisons for arbitrary inputs.

If the key domain has only a few integer values, counting sort is often better. If keys are long numbers or have digit structure, radix sort fits well when distribution passes are designed properly. Without domain bounds or probabilistic guarantees, a comparison sort with worst-case `O(n log n)` usually offers more predictable guarantees.

## 12. Choosing Bucket Count and Boundaries in Practice

Suppose data has `n` elements in domain `[min,max)`. Before choosing `k`:

1. **Identify the true valid domain.** Can there be negative values, upper-endpoint values, `NaN`, `null` elements, or non-numeric keys?
2. **Estimate the distribution.** If heavily skewed or clustered, equal-width value intervals will be unbalanced.
3. **Choose bucket count based on data size and overhead.** Aiming for `k≈n` makes sense under uniform distribution with internal insertion sort, yet creating millions of buckets may be impractical.
4. **Use half-open boundary rules.** E.g., `[0,20),[20,40),...` so boundary values belong to exactly one bucket.
5. **Ensure mapping monotonicity.** Buckets must correspond to ascending value intervals so concatenation needs no cross-bucket comparisons.
6. **Pick an internal sort suited to actual load.** Never assume all buckets are small merely because `k` is large.
7. **Check stability criteria and duplicates.** Equal keys must be handled deliberately.
8. **Measure and test:** record per-bucket counts, max bucket size, empty bucket count, comparison/shift counts, runtime, and memory across multiple data distributions.

When using **quantile buckets**, you can construct boundaries so intervals each have probability roughly `1/k` under an estimated distribution. However, the cost of learning/maintaining boundaries, distribution drift over time, and boundary-duplicate handling must be included in total cost.

### Guarding Against Heavily Skewed Data

A pragmatic strategy is **switching to a stronger internal sorter when a bucket becomes too large**, such as using an `O(m log m)` worst-case algorithm on a bucket of `m` elements. Assuming `O(n+k)` distribution/concatenation, the overall bound becomes:

\[
O\left(n+k+\sum_j b_j\log(b_j+1)\right)
\subseteq O(n+k+n\log(n+1)).
\]

This mitigates quadratic blowup from one giant bucket, though stability and overhead change depending on the chosen sorter. State the exact algorithm used rather than merely saying “it can be optimized”.

## 13. Testing and Common Mistakes

### Basic Test Suite

| Data | Parameters | Result / Condition to Verify |
| --- | --- | --- |
| `[]` | `B=100,k=5` | `[]`, no out-of-bounds access |
| `[0]` | `B=100,k=5` | `[0]`, goes to bucket 0 |
| `[99]` | `B=100,k=5` | `[99]`, goes to bucket 4 |
| `[20,19,40,39]` | `B=100,k=5` | `[19,20,39,40]`, bucket boundaries handled accurately |
| `[50,0,50,99,0,0]` | `B=100,k=5` | `[0,0,0,50,50,99]`, preserves multiplicities |
| `[19,18,17,16,15]` | `B=100,k=5` | `[15,16,17,18,19]`, single-bucket skew case |
| `[100]` | `B=100,k=5` | Rejected because 100 is not in `[0,100)` |
| `[-1]` | `B=100,k=5` | Rejected because negative value is out of domain |
| `[5]` | `B=100,k=0` | Rejected because zero buckets |
| `null` | `B=100,k=5` | Rejected per contract |

A test harness can randomly generate many arrays **within the valid domain**, run `bucketSort`, and compare against `Arrays.sort` on a copy. Also verify the source array is **unmodified**, the output is non-decreasing, and the exact input multiset is preserved.

**Performance testing must include diverse distributions:** uniform, left-skewed, right-skewed, single-cluster, heavy duplicates, and reversed within a single bucket. Running one random array and concluding “bucket sort is linear in all cases” is wrong.

### Common Mistakes

1. **Confusing bucket count with bucket width.** Wrong mapping drops values or breaks cross-bucket order.
2. **Forgetting the exclusive upper endpoint.** For `[0,1)`, `x=1` is invalid; for `[0,B)`, `x=B` is invalid.
3. **Non-monotonic mapping.** If a lower-indexed bucket holds a key larger than a later bucket, concatenation will not produce sorted output.
4. **Skipping internal bucket sorting.** Interval distribution does not automatically order elements inside the same bucket.
5. **Concatenating buckets in the wrong order.** Reading bucket 4 before bucket 2 breaks ascending order.
6. **Treating uniform distribution as a correctness condition.** The algorithm stays correct on skewed data; only runtime suffers.
7. **Treating uniform data as sufficient for `O(n)`.** Expected-time analysis also requires independence, proper bucket scaling, and bounded internal-sort cost.
8. **Multiplying directly in `int` when computing indices.** `value*bucketCount` can overflow before division; use a wider integer type.
9. **Having no fallback for oversized buckets.** With insertion sort, a reversed bucket causes quadratic shifts.
10. **Confusing equal-key data with identical records.** If stability is required, preserve and retain duplicate-key record order.
11. **Ignoring empty-bucket overhead.** Creating and scanning `k` buckets still costs `O(k)` even with very few elements.
12. **Failing to distinguish expected vs. worst-case complexity.** The same algorithm can achieve expected `O(n)` yet `Theta(n^2)` worst case with internal insertion sort.

## 14. Self-Check Exercises

**Exercise 1 — Distribution.** Given `B=100` and `k=5`, find the bucket for `0,19,20,39,40,79,80,99`. Explain why `100` is disallowed.

**Exercise 2 — Trace.** Given `a=[42,5,19,80,62,41,21,99,40,20]`, write the contents of all five buckets **before** and **after** internal insertion sort, then state the final output.

**Exercise 3 — Bucket-size bound.** For an array of `n=10` with bucket sizes `[2,2,3,1,2]`, compute `sum_j b_j^2`. If `n=10` yet bucket sizes are `[10,0,0,0,0]`, how does the sum of squares change? What does that imply?

**Exercise 4 — Expectation.** Suppose `n=10` independent elements are uniform on `[0,1)` with `k=5`. Compute `E[sum_j b_j^2]` using the formula learned. When `k=n` and `n` is large, how does the expected bound behave?

**Exercise 5 — Counterexample.** Someone claims “just pick `k=n` buckets and every input sorts in `O(n)`”. Refute this with an input family concentrating in one bucket, consisting of distinct keys in descending order.

**Exercise 6 — Stability.** Given three records `(A,42)`, `(B,42)`, `(C,13)` in input order A, B, C. State the conditions for bucket sort to keep A before B.

**Exercise 7 — Choosing an algorithm.** When keys are integers in a very small domain, which algorithm should you consider instead of bucket sort? When the domain is large and heavily skewed yet a good worst-case bound is required, what would you change in the internal sort or overall algorithm?

### Suggested Answers

1. `0,19` go to bucket 0; `20,39` to bucket 1; `40` to bucket 2; `79` to bucket 3; `80,99` to bucket 4. `100` lies outside the half-open interval `[0,100)`.
2. Before sorting: `[5,19]`; `[21,20]`; `[42,41,40]`; `[62]`; `[80,99]`. After sorting: `[5,19]`; `[20,21]`; `[40,41,42]`; `[62]`; `[80,99]`. Final result `[5,19,20,21,40,41,42,62,80,99]`.
3. `2²+2²+3²+1²+2²=4+4+9+1+4=22`; for `[10,0,0,0,0]`, the sum is `100`. Imbalance increases the internal-sorting cost bound quadratically.
4. `E[sum b_j²]=10+10·9/5=28`. When `k=n`, the expected sum of squares is `2n-1`, yielding expected `O(n)` under the stated assumptions.
5. Take `B=n²`, `k=n`, and descending array `[n-1,n-2,...,0]` for `n≥2`. All keys land in bucket 0; insertion sort on that bucket takes `Theta(n²)`.
6. Map key-42 records into the same bucket, preserve insertion order into the bucket, use a **stable** internal sorter, and concatenate buckets in ascending order.
7. For a small integer domain, consider counting sort. For skewed data requiring a worst-case guarantee, use an internal sorter with `O(m log m)` worst case for large buckets, or switch to a global `O(n log n)` worst-case comparison sort.

## Key Takeaways

Bucket sort consists of **distributing by key domain → sorting each bucket → concatenating buckets in order**. Correctness requires **a bucket mapping consistent with key order** and **properly sorting each bucket**; uniform distribution is not required for correctness. With internal insertion sort, cost is bounded by `O(n+k+sum b_j²)`; if keys are **independent and uniformly distributed** with `k≈n`, runtime can achieve **expected `O(n)`**. Conversely, data clustered into one bucket can push worst-case time to quadratic. In practice, explicitly declare the input domain, bucket count, boundary rules, distribution assumptions, internal sorter, stability, and resource limits.
