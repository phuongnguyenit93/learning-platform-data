# Specifying the source of randomness, quantification domain, and guarantee scope

When saying an algorithm runs in \(O(n\log n)\), we still do not know what that statement is guaranteeing. Is this worst-case time, average over an input distribution, expectation over the algorithm's random choices, or amortized cost over a sequence of operations? A randomized algorithm may run fast in expectation yet still have some very slow runs. A data structure can have \(O(1)\) amortized cost per operation even though an individual operation costs \(O(n)\).

To state complexity accurately, one must clearly specify the **source of randomness**, **quantification domain**, and **guarantee scope**. The source of randomness tells whether probability is taken over inputs or over the algorithm's internal choices. The quantification domain tells whether the statement applies to all inputs, an input distribution, all sequences of operations, or just a single run. The guarantee scope tells whether we are talking about time, memory, probability of correctness, individual operations, or total cost of an entire sequence.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. This lesson builds the skill of reading and writing guarantees without confusing worst-case, average-case, expected, high-probability, and amortized bounds.

## 1. What Information Does a Complexity Statement Need?

Let:

- \(n\) be the input size.
- \(x\) be a specific input belonging to the set of valid inputs \(I_n\).
- \(R\) be the algorithm's internal random choices.
- \(T_A(x;R)\) be the running time of algorithm \(A\) on input \(x\), when the random choices take value \(R\).
- \(D_n\) be a probability distribution over inputs of size \(n\).

A statement such as “the algorithm has expected time \(O(f(n))\)” is incomplete without telling which random variable the expectation is taken over.

The following table of questions can be used to define the scope:

| Question | Possibilities to distinguish |
|---|---|
| How is the input chosen? | All valid inputs; input under distribution \(D_n\); input chosen by adversary |
| Where is the source of randomness? | None; random input data; algorithm flips coins or picks pivots itself |
| Quantified over what? | All inputs; average under distribution; expectation over random bits; all operation sequences |
| Which quantity is measured? | Time, memory, number of comparisons, number of I/O operations, error probability |
| Which time scope? | One run; one operation; amortized average over sequence; entire process |
| Applicability conditions? | All sufficiently large \(n\); load limits; hash function assumptions; adversary model |

A good presentation can directly answer these questions in one or two sentences. For example:

> For every fixed input array of \(n\) distinct elements, if each step picks a pivot independently and uniformly within the current segment, the expected number of comparisons of the algorithm is \(O(n\log n)\), where the expectation is taken over the pivot choices.

This sentence states that the input is held fixed, the source of randomness is the pivot, the measured quantity is the number of comparisons, and the guarantee is expectation over pivot choices.

## 2. Worst-Case Guarantees

### 2.1. Definition

For a deterministic algorithm, the worst-case time at size \(n\) is:

\[
T_{\mathrm{worst}}(n)
=\max_{x\in I_n}T_A(x).
\]

The statement \(T_{\mathrm{worst}}(n)=O(f(n))\) means there exist constants \(c>0\) and \(n_0\) such that:

\[
\forall n\ge n_0,\ \forall x\in I_n:
\quad T_A(x)\le c f(n).
\]

This is a uniform guarantee over all valid inputs of size \(n\). It does not require assuming inputs are typical or follow any probability distribution.

### 2.2. Example: Linear Search

Linear search checks elements sequentially until finding the key or reaching the end of the array.

- If the key is at the first position, the algorithm may inspect only one element.
- If the key is at the end or absent, the algorithm may inspect all \(n\) elements.

Therefore, the worst-case number of comparisons is \(\Theta(n)\). This statement applies to every input array of \(n\) elements, whether the key is found or not, when taking the worst case over both key position and data values.

### 2.3. Advantages and Limitations

Worst-case guarantees are useful when a system needs predictable resource bounds, such as a service that must meet deadlines or handle inputs supplied by untrusted users.

However, a worst-case bound may not describe typical performance. If bad inputs are very rare or real data structures have special properties, the worst-case bound can be quite conservative. That does not make the bound wrong; it simply answers a more cautious question.

## 3. Input-Distribution Average-Case Guarantees

### 3.1. Definition

Average-case requires a probability distribution \(D_n\) over inputs of size \(n\). Average time is defined as:

\[
T_{\mathrm{avg}}(n)
=\mathbb{E}_{X\sim D_n}[T_A(X)].
\]

The statement \(T_{\mathrm{avg}}(n)=O(f(n))\) means the expected time when inputs are drawn according to \(D_n\) has bound \(O(f(n))\).

The source of randomness here is **drawing the input according to distribution \(D_n\)**. The algorithm itself can be completely deterministic. Without stating \(D_n\), the phrase “average time” does not define a unique mathematical quantity.

### 3.2. Example: Linear Search on Uniform Key Position

Suppose an array has \(n\) elements and the key is guaranteed to appear exactly once. Suppose the key's position is uniformly distributed across the \(n\) positions. The number of comparisons is the key's position, so:

\[
\begin{aligned}
\mathbb{E}[C]
&=\frac{1}{n}\sum_{i=1}^{n}i\\
&=\frac{n+1}{2}\\
&=\Theta(n).
\end{aligned}
\]

This result relies on the assumption that key position is uniform. If the key usually lies near the front of the array, average cost can be lower; if the key usually lies near the end, cost can be higher. If the key can be absent, that case and its probability must be included in the distribution.

### 3.3. Why Must the Distribution Be Stated?

The same deterministic algorithm can have many different average times under different input distributions. For instance, a sorting algorithm may perform very well on nearly sorted data, yet incur a lot of work on reversed data.

Therefore, one should not simply write “the algorithm runs in \(O(n\log n)\) on average” without specifying whether the average is over uniform permutations, an empirical dataset, or another input model.

The distribution must describe clearly enough the factors affecting cost, such as:

- Whether every permutation has equal probability.
- Whether values are independent and identically distributed.
- Whether the search key can be absent.
- Whether input size is held fixed or is also a random variable.
- What the probabilities of rare cases are.

## 4. Expected Guarantees of Randomized Algorithms

### 4.1. Definition

A randomized algorithm can generate randomness itself while processing a fixed input. Then, for each input \(x\), running time \(T_A(x;R)\) is a random variable in internal choices \(R\).

An algorithmic expected-time guarantee typically takes the form:

\[
\forall x\in I_n:\quad
\mathbb{E}_{R}[T_A(x;R)]
\le c f(n).
\]

The key point is that input \(x\) is held fixed in the statement; expectation is taken over the algorithm's source of randomness.

This is a stronger statement than averaging over a single specific input distribution. It requires the expected bound to hold for every valid input, under the stated assumptions on the random source.

### 4.2. Example: Randomized Quicksort

Quicksort chooses a pivot, partitions the array into elements smaller and larger than the pivot, and recursively sorts both parts.

If the pivot is chosen uniformly at random within the current segment, then for every fixed input array of \(n\) distinct keys, the expected number of comparisons is:

\[
\mathbb{E}_{R}[C(x;R)]=O(n\log n).
\]

Here:

- Input \(x\) is fixed before running.
- \(R\) is the sequence of random pivot choices.
- Expectation is computed over pivot choices.
- The quantity analyzed is the number of comparisons.

A specific run can still pick very bad pivots consecutively and perform \(\Theta(n^2)\) comparisons. Therefore, \(O(n\log n)\) expected does not mean every run takes \(O(n\log n)\).

For randomized algorithms, at least two ways of taking a maximum must be distinguished:

- **Worst-case expected time over inputs:** \(\max_{x\in I_n}\mathbb{E}_{R}[T_A(x;R)]\). For randomized Quicksort, this quantity is \(O(n\log n)\) when counting comparisons.
- **Worst-case time over both inputs and random choices:** \(\max_{x\in I_n,\,R}T_A(x;R)\). For Quicksort, this quantity can be \(\Theta(n^2)\).

Some texts use the phrase “worst-case” for the first quantity, while other contexts refer to the second quantity. When internal randomness is present, write the formula or clearly explain what the maximum is taken over.

### 4.3. Expectation Is Not the Time of Every Run

Suppose running time equals 1 unit with very high probability, yet equals \(n^3\) with very small probability. Expectation may still stay below some bound, yet a rare run can still take a huge amount of time.

Expectation is a probability-weighted mean:

\[
\mathbb{E}[T]=\sum_t t\Pr[T=t]
\]

in the discrete random variable case. It neither guarantees every outcome is near the mean, nor directly limits the probability of exceeding a concrete threshold.

If a system needs a limit for individual runs or a very small probability of missing deadlines, a high-probability statement or an appropriate worst-case bound is needed.

## 5. Distinguishing Input Average from Expectation Over Internal Randomness

The two types of expectation can look similar in formulas, yet the random variable and quantification domain differ.

| Guarantee type | Random variable | Input |
|---|---|---|
| Input-averaged | \(X\sim D_n\) | Drawn from distribution \(D_n\) |
| Algorithmic expectation | \(R\) is random bits or internal choices | Held fixed for each \(x\) |
| Joint expectation | Both \(X\) and \(R\) | Input from \(D_n\), algorithm also randomized |

### 5.1. Input Average of a Deterministic Algorithm

A deterministic algorithm can have \(O(n\log n)\) average time over uniform permutations, even if its worst case is \(O(n^2)\). Probability comes solely from how input permutations are chosen.

### 5.2. Expectation of a Randomized Algorithm on Each Input

A randomized algorithm can guarantee \(O(n\log n)\) expectation for every fixed input. In that case, no assumption is needed that inputs are chosen randomly.

### 5.3. Joint Expectation

If input \(X\sim D_n\) and the algorithm uses randomness \(R\), we can consider:

\[
\mathbb{E}_{X\sim D_n}
\left[
\mathbb{E}_{R}[T_A(X;R)\mid X]
\right].
\]

This is the expectation over both the input distribution and internal choices. Reporting only this value does not allow concluding that the bound holds for each fixed input. Some inputs may have high expected cost while having low occurrence probability in \(D_n\).

When writing results, state clearly whether expectation is taken over \(X\), over \(R\), or over both.

## 6. High-Probability Guarantees

### 6.1. Definition

A high-probability guarantee states that a good event occurs with probability very close to 1. For example, an algorithm runs in \(O(f(n))\) time with high probability if there exist constants \(c_1,c_2>0\) such that:

\[
\Pr_R[T_A(x;R)\le c_1 f(n)]
\ge 1-\frac{1}{n^{c_2}}
\]

for all inputs \(x\) in the stated domain and sufficiently large \(n\).

The exponent in the failure probability can be chosen according to the specific theorem. A more general notation is:

\[
\Pr_R[T_A(x;R)>c f(n)]\le\delta(n),
\]

where \(\delta(n)\) is the failure probability and must be clearly described. Usually \(\delta(n)\) decreases to 0 as \(n\) increases, yet the rate of decrease matters in practice: \(1/n\), \(1/n^3\), and \(2^{-n}\) are different levels.

### 6.2. Source of Probability Must Be Stated

High probability can be computed over:

- The algorithm's random choices, with fixed input.
- Inputs drawn from a specified distribution.
- Both inputs and internal choices.

For instance, the sentence “the structure has height \(O(\log n)\) with high probability” is not clear enough. One must state whether probability is over coin flips building the structure, over the input key set, or over both.

### 6.3. High Probability Differs from Expectation

Expectation bounds a weighted average. High probability bounds the probability of exceeding a concrete threshold.

For example, if:

\[
\mathbb{E}[T]\le 100,
\]

then by Markov's inequality, for \(a>0\):

\[
\Pr[T\ge a]\le\frac{100}{a}.
\]

Choosing \(a=100n\) yields only a probability bound of at most \(1/n\). This is a valid inference when \(T\) is non-negative, yet the resulting bound can be loose. A stronger probability concentration theorem can yield a faster-decaying failure probability.

Therefore, one should not turn an expected guarantee into a high-probability guarantee at the same threshold without additional proof.

### 6.4. Correctness Probability and Fast-Execution Probability Are Two Different Quantities

An algorithm may:

- Return the right result with high probability yet have a bad running-time bound.
- Always return the right result yet have a random running time.
- Have stable running time yet have a non-zero probability of returning a wrong result.

When publishing a guarantee, specify clearly whether probability applies to correctness, time, memory, or another event.

## 7. Amortized Guarantees Over a Sequence of Operations

### 7.1. Definition

Amortized analysis examines the total cost of a sequence of operations, rather than only examining the maximum cost of an individual operation.

Let \(\sigma=(op_1,\ldots,op_m)\) be a sequence of \(m\) valid operations, and \(c_i\) be the actual cost of the \(i\)-th operation. A total-cost guarantee has the form:

\[
\forall \sigma\in\Sigma_m:\quad
\sum_{i=1}^{m}c_i=O(m).
\]

Then, the average amortized cost per operation is \(O(1)\).

The word “average” in this sentence does not necessarily mean taking expectation under a probability distribution. This is the average cost over a sequence of operations, with a guarantee that can hold for every valid sequence.

### 7.2. Example: Dynamic Array Doubling Capacity

Suppose a dynamic array doubles its capacity whenever full. Appending an element usually writes just one new element, costing \(O(1)\). When the array is full, the program allocates a larger region and copies the old elements; that operation can cost \(O(n)\).

Even though one append can be expensive, the total cost of \(m\) consecutive appends remains \(O(m)\), provided capacity grows geometrically and each expansion copies the stored elements.

The copies have sizes approximately:

\[
1+2+4+\cdots+2^k<2^{k+1}.
\]

If the final number of elements is \(m\), the total number of copied elements is \(O(m)\). Adding \(m\) element writes gives \(O(m)\) total cost.

Thus, appending has \(O(1)\) amortized cost over a sequence of operations, which does not mean every single operation runs in \(O(1)\) worst-case time.

### 7.3. Three Methods of Amortized Analysis

**Aggregate method:** directly compute the total cost of \(m\) operations and divide by \(m\). If total is \(O(m)\), amortized cost is \(O(1)\) per operation.

**Accounting method:** assign each operation an amortized fee. Cheap operations can overpay to accumulate credit, used to pay for expensive operations later. Credit balance must stay non-negative at all times.

**Potential method:** define a potential function \(\Phi_i\) for the data structure state after the \(i\)-th operation. The amortized cost of operation \(i\) is:

\[
\widehat c_i=c_i+\Phi_i-\Phi_{i-1}.
\]

Summing from operation 1 to \(m\):

\[
\sum_{i=1}^{m}\widehat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0.
\]

If \(\Phi_0=0\) and \(\Phi_m\ge0\), we deduce:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\widehat c_i.
\]

Therefore, if total amortized cost is bounded by \(O(m)\), total actual cost is also bounded by \(O(m)\).

### 7.4. Amortization Is Not Expectation

An amortized proof can apply to every valid sequence of operations, including sequences chosen by an adversary, without needing any coin flips. One must not conclude “every operation runs in \(O(1)\) with high probability” from an \(O(1)\) amortized proof.

If a data structure is randomized, there may be expected or high-probability amortized analysis. In that case, both factors must be stated: total cost over the sequence of operations and the source of randomness that probability or expectation relies on.

## 8. Quantification Domain and Quantifier Order

Quantifier order is the core of a guarantee.

### 8.1. Worst-Case Bound

\[
\forall x\in I_n:\quad T(x)\le c f(n).
\]

Every valid input must satisfy the bound.

### 8.2. Algorithmic Expectation for Each Input

\[
\forall x\in I_n:\quad
\mathbb{E}_{R}[T(x;R)]\le c f(n).
\]

For each fixed input, take expectation over internal randomness and require the bound to hold.

### 8.3. Average Under an Input Distribution

\[
\mathbb{E}_{X\sim D_n}[T(X)]\le c f(n).
\]

Only the average bound under distribution \(D_n\) is required. This does not require every input to have small cost.

### 8.4. High Probability for Each Input

\[
\forall x\in I_n:\quad
\Pr_R[T(x;R)\le c f(n)]\ge1-\delta(n).
\]

The input is fixed beforehand; probability is taken over the algorithm's random choices.

These formulas are not interchangeable. In particular, an average statement under \(D_n\) does not automatically give a bound for all \(x\), and an expected bound does not automatically give a high-probability bound at the same threshold.

## 9. Adversary Models When the Algorithm Has Randomness

For randomized algorithms, how an adversary selects inputs can affect the guarantee.

### 9.1. Adversary Does Not Know Random Bits

In the oblivious adversary model, the input or sequence of operations is chosen before the algorithm's random choices are known. The algorithm can use randomness to defend against adverse input structures.

A guarantee of the form:

\[
\forall x:\quad \mathbb{E}_{R}[T(x;R)]\le O(f(n))
\]

is normally understood to hold for every fixed input, with expectation over \(R\).

### 9.2. Adaptive Adversary

In the adaptive adversary model, the adversary can choose the next operation based on what has been observed from execution. If the adversary observes information about random choices or internal states, future sequences of operations can depend on \(R\).

In that case, one cannot automatically use a proof valid only for pre-fixed sequences. One must state what the adversary observes and which model the proof is designed for.

For example, a random hash function can distribute keys well if the key set is fixed independently of the hash function. If an adversary learns the chosen hash function and can actively craft colliding keys, the independence assumption no longer holds.

### 9.3. Describing the Adversary Is Part of the Theorem

When reading a result on randomized algorithms, check:

- Does the adversary choose the entire input upfront or pick pieces during execution?
- Does the adversary know the algorithm, and does it know the specific seed or hash function?
- Which intermediate outputs does the adversary observe?
- Can the adversary modify the input after observing?
- Is the guarantee expected, high-probability, or worst-case against the adversary?

A statement “valid for all inputs” still needs to clarify whether “input” is chosen independently of internal randomness or can depend on information the adversary observes.

## 10. Time Guarantees and Correctness Guarantees

Time complexity says nothing about the probability that an algorithm returns the right result. For randomized algorithms, these two types of guarantees must be separated.

### 10.1. Las Vegas Algorithms

A Las Vegas algorithm always returns the right result, yet running time can be a random variable. For instance, an algorithm may repeat until obtaining a configuration satisfying a condition. We analyze expectation or high probability of running time, while correctness is guaranteed for every terminating run.

Typical statement:

- Result is always correct.
- Expected running time is \(O(f(n))\).

One must also check whether the algorithm terminates with probability 1 and whether expected time is finite.

### 10.2. Monte Carlo Algorithms

A Monte Carlo algorithm has a bound on time or steps, yet may return a wrong result with small probability.

A statement may be:

\[
\Pr_R[\text{algorithm answers incorrectly on }x]\le\varepsilon.
\]

Here probability applies to correctness, not time. It is possible to simultaneously have a deterministic time bound and an error probability bound.

### 10.3. Do Not Mix Error Probability with Slow-Execution Probability

An algorithm may run in \(O(n^3)\) time on every run yet answer incorrectly with probability \(1/1000\). Another algorithm is always correct yet has expected time \(O(n^2)\) with some very slow runs.

These two statements measure two different risks. When writing system specifications, time limits and error probabilities should be stated separately.

## 11. Comparison Table of Guarantee Types

| Guarantee type | Source of randomness | Quantification domain | Meaning |
|---|---|---|---|
| Worst-case | No probability needed | All valid inputs | Bounds maximum cost |
| Average-case | Input distribution \(D_n\) | Average under \(D_n\) | Average cost of sampled inputs |
| Expected randomized | Internal randomness \(R\) | For each fixed input | Average time across randomized runs |
| High probability | Probability source must be stated | Probability of good event | Exceedance probability is bounded |
| Amortized | Does not require randomness | All valid operation sequences | Bounds total cost over sequence |

Multiple guarantee types can appear together in one result. For example, a randomized data structure can have \(O(\log n)\) expected operation time and \(O(m\log n)\) amortized total cost over a sequence of \(m\) operations. In that case, one must clarify whether expectation is over structure construction, over operations, or over both.

## 12. How to Write a Complete Guarantee

The following template can be used to avoid ambiguous statements.

**Step 1 — State the quantity:** number of comparisons, time, memory, number of accesses, or error probability.

**Step 2 — State the size:** \(n\) is number of elements, vertices, bits, or operation-sequence length.

**Step 3 — State the source of randomness:** input under \(D_n\), internal choices \(R\), or no source of randomness.

**Step 4 — State the quantification domain:** all fixed inputs, inputs drawn under a distribution, all operation sequences, or probability across runs.

**Step 5 — State the scope:** per operation or total sequence; single run or expectation; upper bound, lower bound, or tight bound.

**Step 6 — State the assumptions:** key distribution, load factor, adversary model, independence of random choices, or resource limits.

Example of a good statement:

> For every fixed array of \(n\) distinct keys, Quicksort choosing pivots independently and uniformly within the current segment has \(O(n\log n)\) expected comparisons, where expectation is taken over pivot choices. An individual run can still use \(\Theta(n^2)\) comparisons.

Example of an insufficient statement:

> Quicksort is fast \(O(n\log n)\) on average.

The second statement fails to state whether the average is over input permutations or over random pivots, and fails to state the quantity being counted.

## 13. Common Pitfalls

- **Saying “average” without stating a distribution.** Average over input data requires a specific distribution.
- **Saying “expected” without stating the random variable.** One must say expectation over input, algorithm's random bits, or both.
- **Confusing expected with high probability.** An expected bound does not guarantee every run is close to the mean.
- **Confusing amortized with average-case.** Amortization is total cost over a sequence of operations; average-case is expectation under an input distribution.
- **Using a per-input expectation bound while only having proven an average under a distribution.** The two quantification domains are different.
- **Ignoring the adversary model.** Guarantees for pre-chosen inputs may not apply when the adversary is adaptive.
- **Confusing correctness probability with fast-execution probability.** These are two different events.
- **Assuming amortized \(O(1)\) means every operation is worst-case \(O(1)\).** Some individual operations can still cost \(O(n)\).
- **Ignoring theorem conditions.** Assumptions on independence, uniform distribution, load factor, or size limits are part of the guarantee.

## 14. Self-Check Exercises

1. A deterministic algorithm has average time \(O(n)\). What additional information is needed for this statement to be meaningful?
2. Distinguish \(\mathbb{E}_{X\sim D_n}[T(X)]\) and \(\mathbb{E}_{R}[T(x;R)]\).
3. Randomized Quicksort has expected comparison count \(O(n\log n)\) on each fixed input. Does this mean every run takes \(O(n\log n)\)?
4. What components must a high-probability guarantee state?
5. Why does expected \(O(n)\) not automatically mean running time exceeds \(10n\) with extremely small probability?
6. A dynamic array has \(O(1)\) amortized append. Can a single append cost \(O(n)\)? Why?
7. Does amortized analysis necessarily use probability?
8. How can an adaptive adversary alter the applicability of a randomized algorithm's guarantee?
9. Distinguish Las Vegas and Monte Carlo algorithms by correctness and running time.
10. When a paper says “\(O(1)\) expected”, list at least four questions to check before applying the result.

**Suggested Answers**

1. One must state the distribution \(D_n\) over inputs of size \(n\), or clarify another source of randomness if any.
2. The first averages over random inputs from \(D_n\); the second holds input \(x\) fixed and averages over the algorithm's internal choices.
3. No. A specific run can pick bad pivots and require \(\Theta(n^2)\) comparisons.
4. State the guaranteed event, cost threshold, failure probability \(\delta(n)\), probability source, and applicable input domain.
5. Expectation can be influenced by rare but very expensive cases; obtaining a tail bound requires a probabilistic inequality or suitable concentration theorem.
6. Yes. When the array is full, appending may allocate a new array and copy \(n\) elements; total cost over a sequence of operations remains linear.
7. No. One can prove total cost over every sequence of operations using the aggregate, accounting, or potential method without using probability.
8. An adaptive adversary can pick the next operation based on observed information, making the input sequence depend on random choices; a proof for fixed sequences may no longer apply.
9. Las Vegas is always correct upon termination though time may be random; Monte Carlo has a time bound yet has a probability of answering incorrectly.
10. Expectation over which variable; fixed input or under a distribution; what is the quantification domain; is the measured quantity time or operation counts; is the scope per operation or whole sequence; which adversary model and assumptions are used.

## 15. Key Takeaways

A complexity guarantee has clear meaning only when the source of randomness, quantification domain, and measurement scope are known. Worst-case bounds cost over all valid inputs; average-case averages under an input distribution; randomized expectation takes expectation over internal choices for a fixed input; high probability limits exceedance probability; amortized bounds total cost over a sequence of operations.

When reading or writing a theorem, identify the random variable, quantification order, adversary model, measured quantity, and whether the guarantee applies to a single run, a single operation, or an entire sequence. Precise phrasing prevents turning an average result into a promise for all runs, or mistaking amortized cost for a probabilistic guarantee.
