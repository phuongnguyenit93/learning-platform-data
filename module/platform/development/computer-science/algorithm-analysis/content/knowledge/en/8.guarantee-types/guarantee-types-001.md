# Cost function per input versus over a fixed input size

## Learning Objectives

After this lesson, you can:

- Explain why two inputs of the same size can still cause an algorithm to perform different numbers of operations.
- Construct a cost function for a specific input and identify the set of inputs of the same size.
- Distinguish best-case, worst-case, and average-case cost over a fixed size.
- State the input distribution assumption explicitly when stating average-case complexity.
- Read and write asymptotic guarantees without confusing per-input guarantees, worst-case guarantees, and expectation.

## 1. Why is writing only `T(n)` sometimes not enough?

When analyzing algorithms, we often describe running time as a function of input size, such as `T(n) = O(n log n)`. This notation is very useful, but it can hide an important fact: **size does not fully describe the structure of an input**.

Consider linear search in an array of `n` elements. If the target element is at the first position, the algorithm needs only one comparison. If it is at the end of the array or does not appear, the algorithm may have to check all `n` elements. These three cases have the same size `n`, yet their actual costs differ.

Therefore, we need to distinguish two perspectives:

1. **Cost per input:** what is the specific input, and how much resource does the algorithm consume when processing that exact input?
2. **Cost over a fixed input size:** among all inputs of size `n`, do we want to describe the best case, worst case, average case, or some probabilistic guarantee?

These two perspectives complement each other. The per-input cost function retains information about data structure; functions of input size help us compare algorithms and state general guarantees.

## 2. Input Model and Cost Function

Let `A` be the algorithm under analysis and `x` be a valid input. We need to specify three components before counting cost:

- **Input domain** `I`: the set of all inputs that the algorithm is designed to handle.
- **Size function** `s(x)`: how the scale of input `x` is measured.
- **Cost model:** which operations are counted and how each operation is weighted.

For a deterministic algorithm, denote

\[
T_A(x) = \text{number of time units or operations that A performs on x}.
\]

`T_A` is a function over **inputs**, not just over the integer `n`. If the number of comparisons is used as the unit of measurement, `T_A(x)` returns the number of comparisons. If the RAM model is used, we can count primitive operations such as reads, writes, additions, comparisons, and array accesses. An analysis must clearly state the model being used, because abstract operation counts and actual machine running time are not always strictly proportional.

Input size also needs to be defined carefully. Depending on the problem, size may be:

- The number of elements in an array.
- The number of vertices `V` and edges `E` of a graph.
- The number of bits used to represent an integer.
- The number of characters or bytes of a string or file.
- A tuple of parameters such as `(n, m)` instead of a single number.

One should not assume size is the numerical value of the data by default. For example, an integer `N` encoded in binary requires roughly `log₂(N) + 1` bits. An algorithm that runs in polynomial time in the value `N` can still run in exponential time in the representation length of `N`.

### Set of Inputs of the Same Size

For each integer `n`, define

\[
I_n = \{x \in I \mid s(x)=n\}.
\]

`I_n` is the set of all valid inputs of size exactly `n`. We can view `T_A(x)` over the entire input domain, or restrict attention to `I_n` to compare cases of the same scale.

If size has multiple parameters, we use the corresponding set, for example

\[
I_{n,m}=\{x\in I\mid V(x)=n,\ E(x)=m\}.
\]

Forcing multiple parameters into a single number can lose important information. Graph analysis often needs to keep the number of vertices and the number of edges separate.

## 3. Cost on a Specific Input

The function `T_A(x)` describes the cost of the algorithm when processing the exact input `x`. Two inputs of the same size can yield different results because the algorithm takes different branches, stops at different times, or must handle different data structures.

### Example: Linear Search

Suppose an array `a[1..n]` is scanned from left to right to find the value `k`. We count the number of comparisons between array elements and `k`.

If the first occurrence position of `k` is `j`, the algorithm performs `j` comparisons. If `k` does not appear, the algorithm performs `n` comparisons. Thus, for `n > 0`, the cost can be described as:

\[
T_{\text{linear}}(x)=
\begin{cases}
j, & \text{if the first occurrence position of k is j},\\
n, & \text{if k is not in the array}.
\end{cases}
\]

For an array of 10 elements:

- If `k` is at position 1, the cost is 1 comparison.
- If `k` is at position 7, the cost is 7 comparisons.
- If `k` is not in the array, the cost is 10 comparisons.

The size of all three inputs is 10. The per-input function clearly shows how the position of the target element affects the cost.

In the case of an empty array with `n = 0`: the algorithm performs no comparisons and returns not found. This is why we should define the domain and boundary cases rather than relying on a formula implicitly applied only for `n > 0`.

### Another Example: Insertion Sort

For insertion sort, the cost depends on how disordered the sequence is, not only on the number of elements. One way to measure input structure is the **number of inversions**:

\[
\operatorname{Inv}(x)=\left|\{(i,j)\mid i<j,\ x_i>x_j\}\right|.
\]

Each inversion is a pair of elements in the wrong relative order. In a standard insertion sort implementation, the number of element shifts is proportional to the number of inversions; when loop checks and control are also included, the cost has the form

\[
T_{\text{insertion}}(x)=\Theta(n+\operatorname{Inv}(x)).
\]

An already increasing sequence has `Inv(x) = 0`, so its cost is `Θ(n)`. A decreasing sequence has `n(n-1)/2` inversions, so its cost is `Θ(n²)`. Two sequences have the same `n` but significantly different costs.

Knowledge of `Inv(x)` is useful when we know the input is nearly sorted. In that situation, stating only `O(n²)` from the worst case can be overly pessimistic about the cost of specific inputs.

## 4. Aggregating Cost over a Fixed Size

When we need a function that depends only on `n`, we must decide how to aggregate the values `T_A(x)` for `x ∈ I_n`. Three common ways are best case, worst case, and average case.

### Best-Case Cost

Best-case cost is the minimum cost among inputs of size `n`:

\[
T_{\mathrm{best}}(n)=\min_{x\in I_n}T_A(x).
\]

It answers the question: for size `n`, in which case can the algorithm process fastest?

For linear search, if `n ≥ 1` and the target element is at the first position, then `T_best(n)=1`, so `T_best(n)=Θ(1)`. This result does not mean every input of size `n` is processed in constant time. It only describes the most favorable input.

### Worst-Case Cost

Worst-case cost is the maximum cost among inputs of size `n`:

\[
T_{\mathrm{worst}}(n)=\max_{x\in I_n}T_A(x).
\]

It answers the question: what is the maximum cost the algorithm can possibly pay for any input of size `n`?

For linear search, if the array is non-empty then `T_worst(n)=n`, because the element can be at the end of the array or absent. Therefore, the worst-case guarantee is `Θ(n)` comparisons.

Worst-case analysis is usually appropriate when we need to bound cost for all valid inputs, such as when designing systems with time, memory, or resource limits. A statement `T_worst(n) = O(g(n))` implies that every input of size `n` has cost not exceeding a constant multiple of `g(n)` when `n` is sufficiently large.

### Average-Case Cost

Average-case cost is the expectation of the cost under a chosen probability distribution on `I_n`:

\[
T_{\mathrm{avg}}(n)=\mathbb{E}_{x\sim D_n}[T_A(x)].
\]

Here `D_n` is the distribution over inputs of size `n`. If the input set is finite, we can write

\[
T_{\mathrm{avg}}(n)=\sum_{x\in I_n}P_{D_n}(x)\,T_A(x).
\]

If every input has equal probability, the distribution is uniform and the expectation becomes the arithmetic mean. However, **one must not automatically assume that inputs are uniformly distributed**. In a real application, some cases may occur far more frequently than others.

Returning to linear search, suppose we know for certain that `k` appears and its position is uniformly distributed across the `n` positions. Then:

\[
T_{\mathrm{avg}}(n)=\frac{1}{n}\sum_{j=1}^{n}j
                 =\frac{n+1}{2}
                 =\Theta(n).
\]

If the input might not contain `k`, we must include the probability of the not-found case in the model. Let `q` be the probability that `k` appears; suppose when it appears, its position is uniformly distributed. Then:

\[
T_{\mathrm{avg}}(n)
=q\frac{n+1}{2}+(1-q)n.
\]

Changing `q` or the position distribution can change the expectation. Therefore, the statement “linear search needs about `n/2` comparisons on average” is accurate only when stated together with assumptions about whether the element appears and how its position is distributed.

### Relationship Among the Three Quantities

With non-negative costs and a probability distribution over `I_n`, we have:

\[
T_{\mathrm{best}}(n)\leq T_{\mathrm{avg}}(n)\leq T_{\mathrm{worst}}(n).
\]

The expectation cannot be smaller than the minimum value or larger than the maximum value in the set over which it averages. However, the gap between the three quantities can be very large. Average-case cost can also be close to best-case cost or close to worst-case cost, depending on the input distribution.

| Quantity | How it is defined | Question answered |
|---|---|---|
| Best case | `min` over `I_n` | How much does the most favorable input cost? |
| Worst case | `max` over `I_n` | What is the maximum any input can cost? |
| Average case | Expectation under `D_n` | Under the chosen input model, what is the expected cost? |

## 5. Comparison Example on the Same Size: Insertion Sort

Consider three sequences with the same `n` elements:

```text
Dãy đã tăng:  1, 2, 3, 4, 5, ...
Dãy gần tăng: 1, 3, 2, 4, 5, ...
Dãy giảm:     n, n-1, n-2, ..., 1
```

The already increasing sequence has no inversions. The nearly increasing sequence has only one inversion if only the pair `3, 2` is inverted. The decreasing sequence has the maximum number of inversions. Under the cost model of insertion sort:

| Input structure | Number of inversions | Cost |
|---|---:|---:|
| Already increasing | `0` | `Θ(n)` |
| Only one adjacent pair inverted | `1` | `Θ(n)` |
| Completely decreasing | `n(n-1)/2` | `Θ(n²)` |

If every permutation of `n` distinct elements is equally likely, each pair of positions forms an inversion with probability `1/2`. Therefore, the expected number of inversions is

\[
\mathbb{E}[\operatorname{Inv}(x)]
=\binom{n}{2}\frac{1}{2}
=\frac{n(n-1)}{4}.
\]

It follows that the average-case cost of insertion sort on a random permutation is `Θ(n²)`. This result relies on the assumption that permutations are uniformly distributed. If data comes from a system where nearly increasing sequences make up the majority, the observed cost can be substantially lower.

This example shows that different questions require different descriptions:

- “How much does this specific sequence cost?” requires the function `T_A(x)` or a characteristic such as `Inv(x)`.
- “How is the algorithm guaranteed over all sequences of length `n`?” requires `T_worst(n)`.
- “How much does the algorithm typically cost under a data model?” requires `T_avg(n)` and the distribution `D_n`.

## 6. When Size Requires Multiple Parameters

Some problems cannot be adequately described by a single size. For a graph `G`, let `V` be the number of vertices and `E` be the number of edges. Breadth-first search (BFS) with an adjacency list has cost `Θ(V + E)` in the standard representation model.

Two graphs with the same number of vertices `V` can have very different numbers of edges. If we only write `T(V)`, we ignore a factor that directly affects the number of edge traversals. Writing `T(V,E)` expresses this more accurately.

When aggregating over a fixed size, one must clarify which parameters are held fixed. For example:

- Hold `V` fixed while letting `E` vary: cost changes with edge density.
- Hold both `(V,E)` fixed: compare different graph structures with the same number of vertices and edges.
- Set `N = V + E`: a bound in terms of `N` can be written, provided this conversion suits the goal of the analysis.

The same principle applies to string-processing algorithms that have both string length and alphabet size, or matrix-processing algorithms with different numbers of rows and columns.

## 7. Time, Memory, and Other Resource Costs

Cost functions do not have to measure only time. We can define separate functions for each resource:

- `T_A(x)`: time or number of operations.
- `S_A(x)`: peak auxiliary memory used when processing `x`.
- `IO_A(x)`: number of reads/writes or number of data blocks transferred.
- `C_A(x)`: composite cost under a specific model, such as weighted CPU, memory, and I/O.

For memory, one must distinguish input memory from auxiliary memory used by the algorithm, and state clearly whether total allocations or peak usage at a single point in time is being measured. For I/O, the number of disk accesses can matter more than CPU operation counts when data exceeds main memory.

We can construct corresponding best-case, worst-case, and average-case quantities for `S_A(x)` or `IO_A(x)`. For instance, a recursive algorithm can use different stack depths on inputs of the same size. Thus, a good time guarantee does not automatically imply a good memory guarantee.

## 8. Guarantees That Are Easily Confused

When reading a complexity statement, check the quantifiers and probabilistic assumptions behind it.

### Per-Input Guarantee

A statement of the form

\[
\forall x\in I\text{ with }s(x)\geq n_0,\quad T_A(x)\leq c\,g(s(x))
\]

with constants `c` and `n₀` independent of `x` is a uniform upper bound for all sufficiently large inputs. It is stronger than a statement that speaks only of expectation under a specific distribution.

### Worst-Case Guarantee

The statement `T_worst(n) = O(g(n))` means there exist constants `c > 0` and `n₀` such that for all `n ≥ n₀`, every input of size `n` has cost at most `c g(n)`. The notation `O` expresses an asymptotic upper bound; `Ω` expresses a lower bound; `Θ` expresses an upper and lower bound of the same order.

When saying an algorithm takes `O(n²)` time, one must determine whether that is a worst-case bound, an average-case bound, or a per-input bound. By convention in many texts, if unspecified, the stated time complexity is usually a worst-case bound; however, in technical writing, it should be stated explicitly to avoid misunderstanding.

### Average-Case Guarantee and Empirical Data

The expectation `T_avg(n)` is a mathematical statement based on the distribution `D_n`. Running a program on a sample dataset and taking the average time is only an empirical result on that sample set. It does not automatically prove average-case complexity for all inputs.

For empirical results to be meaningful, one must describe the data source, sampling method, sample size, input generation, execution environment, and measurement method. If the data distribution shifts over time, the measured expectation may also change.

### Randomized Algorithms and Probabilistic Guarantees

For a randomized algorithm, the same input `x` can lead to different running times due to random bits. In that case, write `T_A(x,r)` to represent the cost as a function of input `x` and random outcome `r`.

We must distinguish:

- **Expectation over the algorithm's randomness on a fixed input:** `E_R[T_A(x,R)]`.
- **Worst-case over inputs of the expected time:** `max_{x∈I_n} E_R[T_A(x,R)]`.
- **Expectation over both data and randomness:** `E_{x∼D_n,R}[T_A(x,R)]`.

A high-probability guarantee can be written in the form

\[
P_R(T_A(x,R)\leq g(n))\geq 1-\delta,
\]

for every input `x` of size `n`, if the probability here is taken only over the algorithm's internal randomness. If probability is also taken over the input data, that must be stated explicitly. The parameter `δ` represents the probability of exceeding the allowed threshold.

### Amortized Analysis Is Not Probabilistic Average-Case Cost

Amortized analysis examines the total cost of a sequence of operations and bounds the average cost per operation in that sequence. It does not require assuming that inputs are chosen randomly. Conversely, probabilistic average-case analysis requires a specific probability distribution.

For example, a data structure operation may occasionally be very expensive while the total cost of any sequence of `m` operations remains bounded by `O(m)`. This is an amortized guarantee over a sequence of operations, not a conclusion that an individual operation always takes `O(1)` or has expectation `O(1)` under every distribution.

### How Cost Functions Connect to Other Analysis Techniques

The cost function is the target result; different techniques help us construct and evaluate that function:

- **Correctness** defines the valid input domain and ensures the algorithm returns the right result on that domain. Cost analysis must be based on the exact algorithm and the exact valid input domain defined.
- **Loop analysis** counts the number of iterations on input `x`. For linear search, the loop stops at position `j` if the element is found, so the iteration count depends on `x`; if we only count at most `n` iterations, we are finding a worst-case bound.
- **Recurrence relations** describe the cost of a recursive algorithm in terms of the cost of subcalls. Subproblem sizes may depend on how data is split, so solving recurrences must preserve the assumptions about size and the case being considered.
- **Lower bounds** `L(n)` of a problem describe the cost that every algorithm solving that problem must incur in the chosen model. If an algorithm has worst-case upper bound `O(L(n))` and the problem has lower bound `Ω(L(n))`, the algorithm achieves cost `Θ(L(n))` and is asymptotically optimal in that model.
- **Parallel algorithms** require more quantities than sequential time. Let `W(x)` be the total work and `D(x)` be the critical-path length (span). On `p` processors, parallel time `T_p(x)` must satisfy `T_p(x) ≥ max(W(x)/p, D(x))`; the analysis must also account for synchronization and inter-processor communication if the model includes those costs.

All of these techniques aim at a cost description with clear conditions: which inputs, which size, which resource model, and which type of guarantee.

## 9. Practical Analysis Workflow

When encountering an algorithm whose cost depends on input structure, one can follow this sequence:

1. **Identify the input domain.** Specify validity conditions, data types, and boundary cases.
2. **Choose the size measure.** Use element count, bit count, `(V,E)`, or a parameter tuple suited to the operations the algorithm performs.
3. **Choose the cost model.** Decide whether to count comparisons, assignments, memory accesses, I/O, or empirical time.
4. **Describe cost in terms of the input.** Identify structural characteristics affecting the execution path, such as target element position, number of inversions, number of edges, or recursion depth.
5. **Select the guarantee type.** Use the maximum if a guarantee for all inputs is needed; use expectation when a reliable distribution is available; use probabilistic bounds if the requirement is exceedance probability.
6. **State assumptions and quantifiers.** Clearly write “for all inputs”, “over inputs distributed according to `D_n`”, or “with probability at least `1-δ`”.
7. **Simplify asymptotically.** Once the cost expression is obtained, use `O`, `Ω`, or `Θ` to describe the growth rate at large sizes.

A good statement should tell the reader what cost is being measured, what size is, which set of inputs is being considered, and what kind of guarantee is being made.

## 10. Common Pitfalls

- **Treating all inputs of the same size as identical.** Having the same `n` does not mean having the same structure or the same execution path.
- **Calling the best case typical performance.** The minimum value does not describe the remaining inputs.
- **Saying “on average” without stating a distribution.** Expectation has no complete meaning if how inputs are chosen has not been specified.
- **Taking the average of test data as a proof.** Benchmark results describe only the measured sample and environment.
- **Confusing probabilistic average case with amortized cost.** One concept takes expectation over a distribution; the other bounds cost over a sequence of operations.
- **Using only one parameter when the algorithm depends on multiple parameters.** For graphs, both `V` and `E` are usually important.
- **Not specifying the cost unit.** Operation counts, I/O counts, and seconds on a real machine answer different questions.

## 11. Self-Check

### Question 1

A linear search algorithm processes an array of `n` elements. If the target element is guaranteed to appear at a uniformly distributed position, what is the average cost in number of comparisons?

**Answer:** `((n + 1) / 2) = Θ(n)`. This result depends on the assumption that the element definitely appears and that its occurrence position is uniformly distributed.

### Question 2

Why does the statement “insertion sort has cost `Θ(n²)`” not fully describe the cost per input?

**Answer:** That is usually a worst-case bound description over size. The cost on an individual sequence also depends on the number of inversions. An already increasing sequence needs only `Θ(n)`, whereas a decreasing sequence needs `Θ(n²)`.

### Question 3

A team measures running time on 100 data files and takes the average. Is that result sufficient to claim the average-case complexity of the algorithm?

**Answer:** No. One needs to know whether the selection of the 100 files represents the target input distribution, while also controlling size, environment, and measurement methodology. An empirical average does not by itself establish the mathematical expectation over the entire input set.

### Question 4

For BFS on a graph represented by an adjacency list, why should we write `Θ(V + E)` instead of writing only `Θ(V)`?

**Answer:** BFS must traverse the vertices and the edges stored in the adjacency list. Two graphs with the same `V` but different `E` can require different numbers of operations; both parameters affect the cost.

## Conclusion

The function `T_A(x)` gives the cost of an algorithm on a specific input and preserves the influence of input structure. When aggregating over inputs of the same size `n`, we can take the minimum to describe the best case, the maximum to obtain a worst-case guarantee, or the expectation under a stated distribution for average-case analysis. These statements answer different questions. To evaluate an algorithm accurately, clearly specify the input, size measure, cost model, and guarantee type before simplifying the result with asymptotic notation.
