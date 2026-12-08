# Building a Brute-Force Solution and Optimizing Based on Problem Structure

> **Chapter:** Fundamentals Practice  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Focus:** Starting from a certainly correct but slow solution, identifying repeated computation, finding mathematical relationships, choosing suitable data structures, and proving that the faster solution preserves exact results.

## Learning Objectives

After this lesson, learners will be able to:

1. Turn an everyday problem into a clear specification of inputs, outputs, and edge cases.
2. Build a **brute-force** solution as a verification baseline and analyze its complexity.
3. Spot repeated computations, reuse intermediate results, and recognize relationships among solutions.
4. Use **prefix sums** combined with a **frequency map (hash map)** to reduce complexity from cubic or quadratic down to linear in a concrete problem.
5. Explain why an optimized algorithm is correct, under which conditions it is effective, and how to cross-check it against brute force with tests.
6. Relate algorithm choices to data structures, memory cost, and data handling in real programs.

**Practice deliverable:** three solutions to the same requirement, a trace table, a correctness argument, time/space analysis, and a differential test suite.

## 1. Why Start with Brute Force?

When facing a new problem, we often do not yet know what structure enables optimization. **Brute force** examines every valid candidate and checks each one against the definition.

Brute force has three benefits:

- **Defines the problem accurately:** forces us to answer "what is a solution?" and "what makes two solutions distinct?".
- **Provides a reference baseline:** on small inputs, the brute-force output serves as an oracle to cross-check the optimized version.
- **Exposes repeated cost:** inspecting the loops reveals what is being recomputed from scratch over and over.

Brute force does not have to be the final program. A good starting point is an easily explained and verifiable solution, followed by optimization **driven by problem characteristics**, rather than guessing that some famous technique must fit.

Throughout this lesson we use the problem of **counting contiguous subarrays whose sum equals a given target**. This example connects index logic, properties of addition, arrays, dictionaries, complexity, and testing.

## 2. Problem Specification and Key Conditions

Given an integer array `a` of `n` elements and an integer `K`, count **the number of non-empty contiguous subarrays** whose elements sum to `K`.

A subarray is determined by an index pair `(l, r)` satisfying:

\[
0 \le l \le r < n
\]

The sum of that subarray is:

\[
S(l,r)=a_l+a_{l+1}+\cdots+a_r
\]

We must return:

\[
\text{answer} =
\bigl|\{(l,r)\mid 0\le l\le r<n,\ S(l,r)=K\}\bigr|
\]

**Conventions to avoid misunderstandings:**

- Count only **contiguous subarrays**, not non-adjacent elements.
- Two subarrays with different index pairs count as **two distinct subarrays**, even if their values are identical.
- Subarrays are allowed to **overlap**; there is no requirement to pick disjoint subarrays.
- The array may contain **positive numbers, negative numbers, and zeros**, and may even be empty.
- The empty subarray is not counted, even when `K = 0`.
- The result is the **count of subarrays**, not the position of any single subarray.

Example:

```text
a = [1, -1, 0, 2, -2]
K = 0

Subarrays with sum 0 (0-based indexing):
(0,1)  -> [1,-1]
(0,2)  -> [1,-1,0]
(0,4)  -> [1,-1,0,2,-2]
(2,2)  -> [0]
(2,4)  -> [0,2,-2]
(3,4)  -> [2,-2]

Result: 6
```

An illustrative constraint set for evaluating performance is `0 ≤ n ≤ 100,000`, `|a[i]| ≤ 10^9`, and `|K| ≤ 10^14`. These are assumptions for this practice exercise, not universal bounds for every variant. Under these bounds, iterating over all subarrays is too expensive; prefix sums and the subarray count also require sufficiently wide integer types in languages with fixed-width integers.

## 3. Solution 1: Direct Brute Force — O(n³)

### 3.1. Idea

Every non-empty subarray corresponds to exactly one index pair `(l,r)`. Therefore:

1. Choose start index `l`.
2. Choose end index `r ≥ l`.
3. Sum elements from `l` to `r`.
4. If the sum equals `K`, increment the counter.

```python
def count_cubic(a: list[int], k: int) -> int:
    n = len(a)
    answer = 0

    for left in range(n):
        for right in range(left, n):
            total = 0
            for i in range(left, right + 1):
                total += a[i]

            if total == k:
                answer += 1

    return answer
```

**Correctness:** Every valid subarray `(l,r)` is visited by the outer two loops **exactly once**. The third loop computes the exact sum of that subarray. The condition `total == k` increments the counter if and only if the subarray satisfies the requirement. Hence the returned value equals the target count.

**Cost:** There are `n(n+1)/2` pairs `(l,r)`. Each pair may sum up to `n` numbers, so overall time complexity is `O(n^3)`; auxiliary memory is `O(1)`. For large inputs, most of the time is spent re-adding elements already summed in other subarrays.

### 3.2. Where Is the Waste?

When `left = 0`, the first three subarrays are:

```text
[ a0 ]              -> sum = a0
[ a0, a1 ]          -> sum = a0 + a1
[ a0, a1, a2 ]      -> sum = a0 + a1 + a2
```

If we already know the sum of `[a0, a1]`, when extending by `a2` we only need to **add one element**. Recomputing `a0 + a1` is duplicate work.

This is the first clue for improvement: when advancing the **endpoint** one step to the right, the new sum equals **the old sum plus the newly added element**.

## 4. Solution 2: Maintaining a Running Sum — O(n²)

Fix `left` and initialize `total = 0`. As `right` increases, update `total += a[right]`. The third loop is eliminated:

```python
def count_quadratic(a: list[int], k: int) -> int:
    n = len(a)
    answer = 0

    for left in range(n):
        total = 0
        for right in range(left, n):
            total += a[right]
            if total == k:
                answer += 1

    return answer
```

**Inner loop invariant:** immediately after `total += a[right]`, `total` equals the sum of `a[left:right+1]`. When `right` increases by one, the invariant still holds because we add the new element. Thus the algorithm still checks every subarray once, and the counting condition is unchanged.

- **Time:** `O(n^2)` because every pair `(left,right)` is still examined, though each check takes `O(1)` to update the sum.
- **Auxiliary space:** `O(1)`, excluding the input array.
- **Applicability:** remains valid with negative numbers and zeros; does not rely on monotonicity of sums.

This milestone shows that an optimization can come from **eliminating repeated computation** before needing a complex data structure.

### 4.1. Another Perspective: Prefix Sums

Define the prefix sum array `P` of `n+1` elements:

\[
P_0=0,\qquad P_j=\sum_{i=0}^{j-1}a_i
\quad (1\le j\le n)
\]

Example:

```text
a = [ 1, -1,  0,  2, -2 ]
P = [ 0,  1,  0,  0,  2,  0 ]
     P0  P1  P2  P3  P4  P5
```

For every subarray `[l,r]`:

\[
S(l,r) = P_{r+1} - P_l
\]

Instead of summing element by element, we take the difference of two prefix sums. Array `P` can be built in `O(n)` time and `O(n)` memory, then all `(l,r)` pairs can be checked in `O(n^2)` time.

**Note:** prefix sums speed up querying the sum of **a single known subarray** to `O(1)`; they do not automatically solve **counting all subarrays** in `O(n)`. To drop another asymptotic degree, we must exploit the structure of the condition `S(l,r) = K`.

## 5. Key Insight: Turning a Subarray Problem into Looking Up Seen Values

Subarray `[l,r]` sums to `K` if and only if:

\[
P_{r+1}-P_l=K
\quad\Longleftrightarrow\quad
P_l=P_{r+1}-K
\]

When processing endpoint `r`, the value `P_{r+1}` is already known. Rather than iterating over every `l`, the question becomes:

> **How many prior prefix sums equal `P_{r+1}-K`?**

Here the problem structure unlocks a faster algorithm. We do not merely care **whether a value has appeared**; we need its **occurrence count**, because each distinct prefix position forms a distinct subarray.

For example, `a = [1,-1,0]` has prefix sums `[0,1,0,0]`. When considering subarrays ending at index 2 with `K = 0`, the current prefix sum is 0. There are **two** earlier prefix sums equal to 0, corresponding to **two subarrays** `[0,2]` and `[2,2]`. Using a `set` that only tracks "seen 0" would miss results. We need a **frequency map**.

### 5.1. Why Is a Hash Map Appropriate?

A `dict` / hash map stores the mapping:

```text
Prefix sum value -> number of times that sum has appeared
```

When processing elements from left to right:

1. Add the current element to the running prefix sum `prefix`.
2. Look up `freq[prefix - K]` to find how many new subarrays end at this element.
3. Add that count to `answer`.
4. **After counting**, increment `freq[prefix]` to serve subsequent endpoints.

Initially we need `freq[0] = 1` because there is one empty prefix sum `P_0 = 0`. This allows counting subarrays starting at index 0.

The order of steps 2 and 4 **must not be swapped**. If the current prefix were recorded before querying, then when `K=0` the algorithm would pair the current prefix position with itself and erroneously count an **empty subarray**, which is excluded by the specification.

### 5.2. Linear-Time Algorithm

```python
def count_fast(a: list[int], k: int) -> int:
    freq: dict[int, int] = {0: 1}
    prefix = 0
    answer = 0

    for value in a:
        prefix += value

        # Earlier prefixes equal to prefix - k
        # produce exactly the new subarrays summing to k.
        answer += freq.get(prefix - k, 0)

        # Record the current prefix AFTER counting.
        freq[prefix] = freq.get(prefix, 0) + 1

    return answer
```

**Characteristic:** we do not need to store the full prefix sum array `P`. Input values can be streamed sequentially; the frequency map retains the required historical state.

### 5.3. Tracing an Example with Negatives and Zero

With `a = [1,-1,0,2,-2]` and `K = 0`, initially `prefix = 0`, `answer = 0`, `freq = {0: 1}`.

| Step, index `r` | `a[r]` | `prefix = P[r+1]` | Target `prefix-K` | Count seen so far | `answer` after step |
|---|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | -1 | 0 | 0 | 1 | 1 |
| 2 | 0 | 0 | 0 | 2 | 3 |
| 3 | 2 | 2 | 2 | 0 | 3 |
| 4 | -2 | 0 | 0 | 3 | **6** |

After each row, `freq` is updated with that row's prefix. At the final step, prefix 0 has been seen 3 times, yielding **three new subarrays** ending at index 4. The total is 6 subarrays, matching the brute-force count in Section 2.

Note that the same prefix value can appear multiple times. **Frequency**, not mere presence, determines the number of solutions.

### 5.4. Proving Correctness with an Invariant

Let `P_j` denote the sum of the first `j` elements, with `P_0=0`. Before the loop iteration processing the element at index `r`, set `j=r`.

**Invariant before each step:**

1. `prefix = P_j`.
2. For every value `x`, `freq[x]` equals the number of indices `i` in `0 ≤ i ≤ j` such that `P_i=x`.
3. `answer` accurately counts every non-empty subarray with sum `K` whose endpoint is less than `j`.

**Initialization:** Before the first element, `j=0`, `prefix=P_0=0`, `freq={0:1}`, and `answer=0`. No subarray ends before index 0; all three clauses hold.

**Maintenance:** Upon reading `a[j]`, update `prefix=P_{j+1}`. Every subarray ending at `j` has the form `[i,j]` with `0 ≤ i ≤ j`. That subarray has sum `K` if and only if `P_i=P_{j+1}-K`. `freq` currently holds the exact count of such indices `i`; adding `freq[prefix-K]` to `answer` counts all new valid subarrays with no omissions or duplicates. Then `P_{j+1}` is added to `freq`, preparing the map for the next step.

**Termination:** Once all `n` elements have been processed, no subarray with an unexamined endpoint remains. By the invariant, `answer` equals the total number of valid subarrays.

This argument explains **why the algorithm is correct**, rather than merely showing that results match a few examples.

## 6. Complexity Analysis and Trade-offs

| Approach | Key Idea | Time | Auxiliary Space |
|---|---|---|---|
| Triple-loop brute force | Re-sum entire subarray for every `(l,r)` | `O(n³)` | `O(1)` |
| Running sum | Fix `l`, extend `r` and accumulate | `O(n²)` | `O(1)` |
| Stored prefix array | Subtract `P[r+1]-P[l]`, still check all pairs | `O(n²)` | `O(n)` |
| Prefix sum + hash map | Count earlier prefixes satisfying difference `K` | **`O(n)` expected** | **`O(n)`** worst case |

The `O(n)` complexity of the final solution assumes average `O(1)` hash map lookups and updates. Adversarial hash behavior can be slower; the analysis above also treats integer arithmetic as constant-time within typical integer bounds.

**There is no free optimization:** brute force uses minimal memory, whereas the hash-map solution may store up to `n+1` distinct prefix values. When data is massive or memory is tight, this trade-off must be weighed.

**Why check numeric type ranges?** The maximum number of non-empty subarrays is:

\[
\frac{n(n+1)}{2}
\]

With `n=100,000`, the maximum count is **5,000,050,000**, exceeding the signed 32-bit integer limit. Furthermore, if each element has magnitude up to `10^9`, prefix sums can reach magnitude `10^{14}`. In Java/C++ and languages with fixed-width integers, sufficiently wide types (such as signed 64-bit integers for these bounds) are required. Python uses arbitrary-precision integers, so the code examples do not overflow in the same way.

### 6.1. What Makes an Optimization Valid?

Several common techniques also look like "single-pass scans", but their **applicability conditions** must be verified:

| Recognized Structure | Potentially Suitable Technique | Conditions / Limits to Check |
|---|---|---|
| Adjacent subarrays share most additions | Running sum | Operation can be updated incrementally when extending the range |
| Subarray sum equals difference of two prefixes | Prefix sums | Ordered data, operation supports inverse subtraction |
| Need count of prefixes equal to a value | Frequency map | Prefix values can be stored and looked up |
| Sum grows monotonically as window expands | Two pointers / sliding window | Requires element assumptions, typically non-negative; counting subarrays still needs care with zeros |
| Data is sorted and condition is monotonic | Two pointers or binary search | Must preserve the positional or ordering semantics required by the problem |
| Overlapping subproblems repeat | Memoization / dynamic programming | Must define valid state and transition relation |

**Do not sort the array and apply two pointers** to the current problem: sorting alters the notion of *contiguous subarrays in the original order*. Nor can you directly apply "shrink the window when the sum is too large" when negative numbers exist: dropping a negative element from the front can increase the sum, breaking the monotonicity argument.

## 7. Common Mistakes When Optimizing

### Mistake 1: Initializing the frequency map empty

Wrong:

```python
freq = {}  # Missing empty prefix P0 = 0
```

If `a=[3]` and `K=3`, the algorithm fails to count `[0,0]`. Correct is:

```python
freq = {0: 1}
```

### Mistake 2: Updating the map before counting

Wrong:

```python
prefix += value
freq[prefix] = freq.get(prefix, 0) + 1
answer += freq.get(prefix - k, 0)
```

When `K=0`, the last line allows choosing the same prefix position for both start and end, corresponding to an empty subarray. For example, `a=[5]`, `K=0` must return 0, but the buggy version returns 1.

### Mistake 3: Using a set instead of a frequency map

Wrong count:

```text
seen = {prefix sums encountered so far}
```

A set only answers "has it appeared yet?", whereas a value can appear multiple times at different indices. For `a=[0,0,0], K=0`, the answer is 6, not 3.

### Mistake 4: Applying sliding window with negative numbers

For instance, `a=[4,-3,2], K=3` has the full array summing to 3. If an algorithm drops `4` as soon as the temporary sum reaches `4 > K`, it misses this solution. With negative numbers, adding elements does not guarantee an increasing sum.

### Mistake 5: Confusing "identical values" with "identical subarrays"

With `a=[1,1,1], K=2`, there are two subarrays summing to 2: `[0,1]` and `[1,2]`. Even though both have values `[1,1]`, they are two valid subarrays at different positions.

### Mistake 6: Looking only at in-RAM operation speed

In real programs, data may come from files, networks, or databases. Time spent reading data, parsing, network transfer, or writing results can dominate total runtime. An `O(n)` algorithm is an important step, but final performance measurement must cover the **entire data path**.

## 8. Testing to Prove the Optimized Version Preserves Results

### 8.1. Core Acceptance Cases

| Array `a` | `K` | Answer | What Is Verified |
|---|---:|---:|---|
| `[]` | 0 | 0 | Empty subarray is not counted |
| `[0]` | 0 | 1 | Single element of length 1 |
| `[0,0,0]` | 0 | 6 | Repeated identical prefix sums |
| `[1,2,3]` | 3 | 2 | Subarrays `[1,2]` and `[3]` |
| `[1,1,1]` | 2 | 2 | Two subarrays with same values at different positions |
| `[-2,-1,-3]` | -3 | 2 | Negative sums |
| `[1,-1,0,2,-2]` | 0 | 6 | Combination of negatives, zero, and repeated prefixes |
| `[2,4]` | 9 | 0 | No solution |
| `[3,-3,3]` | 3 | 3 | Overlapping subarrays, repeated prefixes |

### 8.2. Differential Testing Against Brute Force

When optimizing an algorithm, writing a handful of manual examples is not enough. You can generate many small arrays and compare **three independent solutions at different optimization levels** on the same data:

```python
from itertools import product

# Assume count_cubic, count_quadratic, and count_fast
# have been defined as in earlier sections.

for n in range(6):
    for candidate in product((-1, 0, 1), repeat=n):
        a = list(candidate)
        for k in range(-3, 4):
            slow = count_cubic(a, k)
            medium = count_quadratic(a, k)
            fast = count_fast(a, k)

            assert slow == medium == fast, (
                a, k, slow, medium, fast
            )

print("All cross-checks matched.")
```

This is **exhaustive testing over a small input space**: every array of length 0 to 5 with values in `{-1,0,1}` and every `K` from -3 to 3. These examples do not prove correctness for all inputs, but they are very effective at catching map update ordering bugs, prefix initialization bugs, and zero/negative handling errors.

This lesson does not ask you to run benchmarks to claim unmeasured empirical timings. Complexity comparisons are analytical arguments; if you do run actual measurements, describe the hardware, interpreter, dataset, iteration count, and measurement scope.

### 8.3. Additional Invariant Properties Worth Checking

- The result is non-negative and never exceeds `n(n+1)/2`.
- When `a` is all zeros and `K=0`, the result equals `n(n+1)/2`.
- When `a=[]`, the result is always 0 for any `K`.
- Multiplying every element and `K` by the same **non-zero** integer does not change the count of qualifying subarrays.
- Appending an element to the end of the array preserves all existing subarrays; the count of qualifying subarrays cannot decrease.

These properties are examples of **property-based testing**, helping catch bugs even when the exact answer for a large input is not known beforehand.

## 9. Connecting to How Real Programs Process Data

In real programs, an algorithm does not run in isolation: it lives inside a system with time limits, RAM constraints, and data ingestion patterns.

**Data streams:** the frequency-map solution only needs to read each value in sequence, so it can process an integer stream from a file or network connection as values arrive. However, memory can still grow up to `O(n)` because distinct prefix sums must be retained. "Single-pass" does not mean "constant memory".

**Information representation:** the domain of prefix sums can include negative and very large integers. A directly indexed counting array is not necessarily suitable; a hash map supports integer keys without allocating memory across the entire value range.

**Databases:** if subarray sum queries are answered repeatedly, prefix sums can be stored for fast difference lookups. If many queries arrive with different `K` values, scanning a frequency map per query can cost `O(n)`; building indexes or other preprocessing depends on query volume and memory budget. No single structure is optimal for every query pattern.

**Operating system and performance:** memory access counts, hash map object allocations, file read speed, and data layout all affect actual runtime. Notations like `O(n)` and `O(n²)` describe growth trends with input size, not absolute millisecond timings.

## 10. Hands-On Exercise: Divisibility Variant

### 10.1. Problem Statement

Given an integer array `a` and a positive integer `m`, count the number of non-empty contiguous subarrays whose sum is **divisible by `m`**.

For example, with `a=[2,-2,0]` and `m=3`, the answer is 3: subarrays `[2,-2]`, `[2,-2,0]`, and `[0]`.

Implement following this process:

1. Write the triple-loop brute-force version and explain why it counts accurately.
2. Eliminate the inner summation loop by maintaining a running sum.
3. Let `P_0=0` and `P_j` be the sum of the first `j` elements. Transform the condition that `P_{r+1}-P_l` is divisible by `m` into a relationship between **remainders of two prefix sums**.
4. Choose a data structure to count occurrences of each remainder, determine its initial value, and specify the **lookup/update order**.
5. Analyze time and space complexity, considering both small `m` and large `m`.
6. Write test cases for empty arrays, negative numbers, zeros, `m=1`, and repeated remainders; cross-check results against brute force.

**Mathematical hint:**

\[
P_{r+1}-P_l \text{ is divisible by } m
\quad\Longleftrightarrow\quad
P_{r+1}\bmod m=P_l\bmod m
\]

When implementing with negative numbers, check your language's `mod` rules. If the language's remainder operator can return negative values, normalize the remainder into `[0,m-1]` before using it as a key.

### 10.2. Extension Questions

- If elements are strictly **positive**, for which variants might a sliding window fit? How does the presence of **zero** affect subarray counting?
- If the problem changed to **finding any single subarray** instead of **counting all subarrays**, how could the data structure and stopping condition change?
- If there are one million elements on a machine with very little RAM, what trade-offs arise between the `O(n²), O(1)`-space version and the `O(n), O(n)`-space version?
- If data arrives over a network and results must update after each element, which algorithm supports streaming? What state must be maintained?

### 10.3. Self-Assessment Criteria

| Criterion | Met When |
|---|---|
| Specification | Explicitly states contiguous subarrays, inputs, outputs, and edge cases |
| Brute force | Covers all subarrays without double-counting index pairs |
| Structure recognition | Identifies repeated addition or prefix-difference relationship |
| Optimization | Chooses appropriate data structure and update order |
| Proof | States an invariant and justifies the result after each step |
| Analysis | Accurately states time, space, applicability conditions, and numeric types |
| Testing | Cross-checks against brute force on small inputs plus negative, zero, and empty cases |

## 11. Reusable Workflow for Other Problems

```mermaid
flowchart TD
    A[Read requirements and constraints] --> B[Define solution and check conditions]
    B --> C[Write correct brute force]
    C --> D[Analyze loops and costs]
    D --> E{What structure is revealed?}
    E --> F[Repeated computation: running sum / prefix]
    E --> G[Repeated lookup: hash map / index]
    E --> H[Monotonicity: two pointers / search]
    E --> I[Overlapping subproblems: dynamic programming]
    F --> J[Design improved solution]
    G --> J
    H --> J
    I --> J
    J --> K[Prove invariant and complexity]
    K --> L[Differential test against brute force]
    L --> M[Evaluate practical performance and limits]
```

A useful question after writing any loop is: **"What information from the previous iteration can be retained so we do not recompute it from scratch this time?"**. A second question: **"Can the validity condition for a candidate be rewritten as a lookup or a monotonic relationship?"**. These two questions more often lead to effective improvements than switching programming languages or misapplying libraries.

## Conclusion

For counting subarrays with sum `K`, optimization progressed through three clear ideas: **enumerating every subarray** in `O(n³)`; **maintaining a running sum** to remove repeated addition in `O(n²)`; and **rewriting the subarray sum condition as a difference of two prefixes and counting prefix frequencies with a hash map** to achieve expected `O(n)`.

The core lesson is not memorizing a specific trick. Learners must practice the workflow: specify accurately → write a baseline solution → spot repeated computation or mathematical relationships → choose a data structure → prove correctness → test and evaluate trade-offs. This workflow is a shared foundation for approaching algorithms, data structures, and complexity in real-world problems.
