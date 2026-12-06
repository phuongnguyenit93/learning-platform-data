# Distinguishing input-averaged analysis from randomized expectation

When analyzing an algorithm, the phrase “average time” can refer to two very different ways of taking an average. We can average over **inputs** according to a chosen distribution, or take expectation over **the random choices that the algorithm itself makes**. These two approaches answer different questions and lead to different guarantees.

For example, linear search on an array may need few comparisons if the target value typically lies near the beginning of the array. This is analysis over an input distribution. Conversely, randomized quicksort can choose a pivot randomly even when the input array is fixed. This is expectation over the algorithm's random choices.

This lesson belongs to the **Computer Science Algorithm Analysis** course, focusing on the correctness, time, and memory of algorithms with respect to input scale. We will model the two sources of randomness separately, build conditional expectation formulas, analyze examples, and learn how to accurately read statements such as “average”, “expected”, and “worst case”.

After the lesson, you can:

- Identify whether a random variable originates from the input or from the algorithm itself.
- Write cost expectation under an input distribution for a deterministic algorithm.
- Write expectation over random choices while holding the input fixed.
- Distinguish expectation over inputs, expectation over random choices, and expectation over both.
- Recognize the differences between expected time, worst-case time, and high-probability guarantees.
- Present analysis results accompanied by clear distribution assumptions and random models.

## 1. Two Different Sources of Randomness

To analyze an algorithm, first determine what varies between runs.

**The first source is the input.** For inputs of the same size \(n\), an algorithm may run fast or slowly depending on input content. We can describe how inputs appear using a probability distribution \(D_n\). Expectation under this distribution is commonly called input-averaged analysis (average-case analysis).

**The second source is the algorithm's random choices.** An algorithm may flip coins, pick a random index, sample, or use a random seed. When holding the input fixed, runs can still have different costs. Expectation over these internal choices is the expected running time of the randomized algorithm on that input.

Both sources can appear together. A randomized algorithm can be run on data drawn from a distribution. In that case, we can take expectation over both the input distribution and the algorithm's random choices.

### Quick Distinction Table

| Question | Quantity being averaged | What is held fixed |
|---|---|---|
| Input-averaged case | Inputs of the same size under distribution \(D_n\) | Algorithm and execution rules |
| Expectation over random choices | Internal random outcomes of the algorithm | Specific input |
| Combined expectation | Both inputs and random choices | Stated algorithm model and distribution |
| Worst case | No averaging; picks the input with largest cost | Input set under consideration |

Key point: a deterministic algorithm has no internal random choices, yet can still have an input-averaged running time. Conversely, a randomized algorithm can have an expected running time on every fixed input, even without assuming inputs are chosen randomly.

## 2. Mathematical Model for the Two Types of Expectation

Let \(x\) be an input of size \(n\). Denote \(T(x)\) as the cost of running the algorithm on that input.

### 2.1. Average Under an Input Distribution

For a deterministic algorithm, cost \(T(x)\) is determined once \(x\) is known. If the input is drawn according to distribution \(D_n\), the average time is:

\[
\boxed{
\mathbb{E}_{x\sim D_n}[T(x)]
=
\sum_{x\in\mathcal{I}_n}D_n(x)\,T(x)
}
\]

Where:

- \(\mathcal{I}_n\) is the set of valid inputs of size \(n\).
- \(D_n(x)\) is the probability that the input equals \(x\).
- The sum of probabilities over all inputs equals \(1\).

If the input set is continuous, the sum is replaced by an integral with respect to the corresponding distribution.

The result depends on \(D_n\). The same algorithm can have different average times under two different input distributions. Therefore, there is no single “average” value without stating how inputs are chosen.

### 2.2. Expectation Over the Algorithm's Random Choices

For a randomized algorithm, let \(\omega\) denote all random choices in a run, such as a sequence of coin flip outcomes or chosen indices.

The cost is written as \(T(x,\omega)\). When input \(x\) is fixed, the expected time is:

\[
\boxed{
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
}
\]

We can omit the conditioning once it is clear that the input is being held fixed:

\[
\mathbb{E}_{\omega}[T(x,\omega)].
\]

This expectation averages only over the possible runs induced by the algorithm's random choices. It does not require assuming the input is random.

### 2.3. Expectation Over Both Sources

If the input is also drawn according to distribution \(D_n\), while the algorithm makes random choices, we have:

\[
\boxed{
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right]
}
\]

By the law of iterated expectations, this expression is also the joint expectation over both inputs and random choices, when the probability model is fully specified.

One must clearly distinguish the order of conditioning: first fix an input \(x\) to take expectation over \(\omega\), and only then average the result according to \(D_n\). This notation clarifies the two sources of variation.

## 3. Example 1: Linear Search and Input Position Distribution

Suppose an array has \(n\) distinct elements and we search for a value guaranteed to be in the array using linear search from left to right.

The algorithm checks sequentially until encountering the target value. If the value is at position \(i\), the number of comparisons is:

\[
T(i)=i.
\]

The worst case needs \(n\) comparisons. The best case needs one comparison.

### Suppose Occurrence Position Is Uniformly Distributed

If the target value's position has equal probability at every position, then:

\[
P(i)=\frac1n,\qquad i=1,\ldots,n.
\]

The average number of comparisons is:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{i=1}^{n}P(i)T(i)\\
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}.
\end{aligned}
\]

Therefore:

\[
\boxed{\mathbb{E}[T]=\Theta(n).}
\]

This is an average over the input position distribution. The algorithm uses no random choices; the same position always leads to the same number of comparisons.

### If Position Probabilities Are Not Uniform

Suppose elements near the front of the array are more likely to be searched. Let \(p_i\) be the probability the target value is at position \(i\), with:

\[
\sum_{i=1}^{n}p_i=1.
\]

Then:

\[
\mathbb{E}[T]=\sum_{i=1}^{n}p_i\,i.
\]

If the distribution concentrates heavily on small positions, the expectation can be significantly lower than \((n+1)/2\). If probability concentrates at the end of the array, the expectation approaches \(n\).

Therefore, the sentence “linear search has average time \(\Theta(n)\)” is complete only when we have stated the distribution or an equivalent assumption about the found position.

### If the Value Might Not Exist

Let \(p_0\) be the probability the value does not appear, and \(p_i\) be the probability it appears at position \(i\). When not found, the algorithm must check all \(n\) elements. Then:

\[
\mathbb{E}[T]
=
p_0n+\sum_{i=1}^{n}p_i i,
\]

with:

\[
p_0+\sum_{i=1}^{n}p_i=1.
\]

This is a more complete formula when the dataset may not contain the query value.

## 4. Example 2: Expectation Over the Algorithm's Random Choices

Consider a procedure that does not depend on input content. It repeatedly flips a fair coin until heads appears; each flip costs one unit of time.

Let \(X\) be the number of flips. Then:

\[
P(X=k)=\left(\frac12\right)^k,
\qquad k=1,2,\ldots
\]

Since there must be \(k-1\) tails before the \(k\)-th flip is heads, the probability is exactly \(2^{-k}\).

The expectation is:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{k=1}^{\infty}kP(X=k)\\
&=\sum_{k=1}^{\infty}\frac{k}{2^k}\\
&=2.
\end{aligned}
\]

Thus the expected number of flips is \(2\), even though there is no fixed bound on the number of flips across all runs. An individual run can still need more than \(2\) flips.

This is expectation over internal random choices. No input distribution was used in the calculation. If the input is held fixed and the procedure does not read it, the expected result remains \(2\) for every input.

This example shows that an expectation guarantee does not mean every run has cost equal to the expectation or bounded by a fixed constant.

## 5. Example 3: Randomized Quicksort on a Fixed Input

Quicksort chooses an element as pivot, partitions elements smaller and larger than the pivot, and recursively sorts the two parts.

In standard quicksort, if the pivot rule is always fixed and the input has a special order, partitioning can become heavily unbalanced. Then, worst-case time can be:

\[
\Theta(n^2).
\]

Randomized quicksort picks the pivot via a random choice within the segment under consideration. We can keep a specific input array unchanged and run the algorithm multiple times with different pivot choices. Time between runs can vary.

For a fixed input consisting of distinct keys, the relative ranks of the keys are already determined. When choosing a pivot uniformly at random within the segment, every element has equal probability of being picked as pivot at each call. The expected number of comparisons of randomized quicksort is:

\[
\mathbb{E}_{\omega}[C(n,\omega)]
=
2(n+1)H_n-4n,
\]

where \(H_n=1+\frac12+\cdots+\frac1n\) is the harmonic number.

Since \(H_n=\Theta(\log n)\), we have:

\[
\boxed{
\mathbb{E}_{\omega}[C(n,\omega)]
=
\Theta(n\log n).
}
\]

This is expectation over the algorithm's random choices on a fixed input. The result does not require input permutations to be chosen uniformly.

### Why Does a Fixed Input Still Have an Expectation?

The word “randomized” in randomized quicksort describes how the algorithm selects pivots. Even though the input array does not change, the sequence of pivots can differ between runs. Hence, the number of comparisons is a random variable in \(\omega\).

If instead we use deterministic quicksort with a fixed pivot rule and average over all input permutations, that is input-averaged analysis. Both analyses can lead to expressions of the same order, yet their reasons and assumptions differ.

## 6. Distinguishing Types of Guarantees for Randomized Algorithms

For randomized algorithms, one must state clearly which type of guarantee is being measured.

### 6.1. Expected Time Per Input

This is:

\[
\mathbb{E}_{\omega}[T(x,\omega)]
\]

with \(x\) fixed.

If we prove:

\[
\mathbb{E}_{\omega}[T(x,\omega)]
\leq c\,g(n)
\]

for every input \(x\) of size \(n\), then the algorithm has a worst-case expected time bound:

\[
\max_{|x|=n}
\mathbb{E}_{\omega}[T(x,\omega)]
=O(g(n)).
\]

This is a stronger guarantee than proving expectation only under a specific input distribution, because it applies to every input of the same size.

### 6.2. Expected Time Under an Input Distribution

If we examine only:

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right],
\]

then the result depends on \(D_n\). Some inputs may have higher expectation, provided those inputs appear infrequently enough under the distribution.

This combines both sources of randomness. If the algorithm is deterministic, the expectation over \(\omega\) disappears.

### 6.3. High-Probability Bound

Another statement takes the form:

\[
P_{\omega}(T(x,\omega)\leq c\,g(n))
\geq 1-\delta.
\]

It states that with probability at least \(1-\delta\), running time does not exceed the stated bound. This is a high-probability guarantee.

A high-probability bound differs from an expected bound. Expectation can be small even while very long runs exist, provided those runs are rare enough. Conversely, a high-probability bound directly controls the probability of exceeding the threshold.

### 6.4. Worst Case Over All Random Choices

We can also ask for the maximum cost that can occur on an input and across all random outcomes:

\[
\max_{\omega}T(x,\omega).
\]

This is a strict guarantee over all runs. It can be much larger than the expectation. An algorithm with good expectation does not necessarily have a good worst-case bound.

### Summary Table

| Type of analysis | General expression | What is guaranteed |
|---|---|---|
| Input-averaged case | \(\mathbb{E}_{x\sim D_n}[T(x)]\) | Average cost under the stated input distribution |
| Expectation over randomized algorithm | \(\mathbb{E}_{\omega}[T(x,\omega)]\) | Expected cost on a fixed input |
| Worst-case expectation of randomized algorithm | \(\max_{|x|=n}\mathbb{E}_{\omega}[T(x,\omega)]\) | Expected bound applying to all inputs of size \(n\) |
| Combined expectation | \(\mathbb{E}_{x,\omega}[T(x,\omega)]\) | Average cost over both input distribution and random choices |
| High probability | \(P(T\leq c g(n))\geq 1-\delta\) | Probability of exceeding threshold is small |
| Worst case over all runs | \(\max_{x,\omega}T(x,\omega)\) | Bound for all inputs and all random choices |

One must not drop the qualifying clause when reporting results. For example, “quicksort runs in \(\Theta(n\log n)\) time” needs to clarify whether that is expected time under random pivot selection or another type of analysis.

## 7. Expectation Is Not a Guarantee for Individual Runs

Suppose an algorithm has running time:

\[
T=
\begin{cases}
1, & \text{with probability } 1-\frac1n,\\
n^2, & \text{with probability } \frac1n.
\end{cases}
\]

The expectation is:

\[
\begin{aligned}
\mathbb{E}[T]
&=\left(1-\frac1n\right)\cdot1
+\frac1n\cdot n^2\\
&=1-\frac1n+n\\
&=\Theta(n).
\end{aligned}
\]

On most runs, the cost is only \(1\), yet there is probability \(1/n\) that the cost is \(n^2\). The expectation still grows linearly because rare but expensive runs have significant impact.

This example shows:

- Expectation is not the cost of a typical run in every sense.
- Expectation does not guarantee that all runs are close to the mean.
- To know dispersion or threshold-exceedance risk, one must examine the distribution, variance, or tail probability.

### Using Markov's Inequality to Derive a Probabilistic Bound

If \(T\) is a non-negative random variable and \(a>0\), Markov's inequality gives:

\[
P(T\geq a)\leq \frac{\mathbb{E}[T]}{a}.
\]

For example, if \(\mathbb{E}[T]\leq 10n\), then:

\[
P(T\geq 100n)\leq \frac{10n}{100n}=0.1.
\]

Thus, linear expectation gives us a simple probabilistic bound, though this bound may not be tight. Other concentration inequalities such as Chebyshev or Chernoff can provide stronger guarantees when additional information on variance, independence, or structure of the random variable is available.

## 8. Distinguishing Las Vegas and Monte Carlo

Two groups of randomized algorithms are commonly distinguished by how they guarantee correctness.

**Las Vegas algorithms** always return the correct result, though running time can be a random variable. Randomized quicksort is an example: pivot selection affects time, yet the algorithm still sorts correctly.

**Monte Carlo algorithms** have running time bounded by design, though they can return an incorrect result with small probability. Some primality testing or structure checking algorithms belong to this group, depending on the variant and guarantee level.

| Characteristic | Las Vegas | Monte Carlo |
|---|---|---|
| Correctness | Result is always correct | Has a controlled probability of error |
| Running time | May be random | Usually bounded by design |
| Quantities commonly analyzed | Expected time and probability of large time | Error probability and running time |
| Illustrative example | Quicksort with random pivot selection | Probabilistic primality test with fixed iteration count |

When reading a result on a randomized algorithm, check whether probability describes running time, correctness, or both. An expected bound on time says nothing directly about the probability of answering incorrectly if the algorithm can err.

## 9. Choosing the Right Input Distribution

Input-averaged analysis is meaningful only when the distribution is described clearly enough. Some common ways of choosing a distribution:

- Uniformly pick any permutation of a set of distinct keys.
- Independently pick each input bit with probability \(1/2\).
- Pick a query position according to frequencies observed in a real system.
- Use the data-generation distribution of a specific application.
- Use a conditional distribution, such as considering only graphs satisfying a certain constraint.

One should not automatically assume “every input of the same size is equally likely”. The input set can be huge, and real-world distributions may concentrate on a small subset of it.

### Example: Linear Search Under Two Distributions

Still considering an array of \(n\) elements where the query value is guaranteed to be present.

**Distribution A — uniform positions.**

\[
P(i)=\frac1n.
\]

Then:

\[
\mathbb{E}[T]=\frac{n+1}{2}=\Theta(n).
\]

**Distribution B — query always at the first position.**

\[
P(1)=1.
\]

Then:

\[
\mathbb{E}[T]=1=\Theta(1).
\]

Same algorithm, same array size, yet the average time differs in asymptotic order because the input distributions differ.

If a real system frequently queries a few high-frequency elements, we can sort the data or use a data structure supporting frequency-based access. However, that decision must be based on a measured distribution or clearly stated application assumptions.

## 10. How to Report an Average or Expected Result

An analysis report should answer at least five questions:

1. **What is the random variable?** Input, random choices of the algorithm, or both?
2. **Which distribution is used?** If averaging over inputs, the distribution must be stated.
3. **What is held fixed?** Specific input, size \(n\), data structure, or random seed?
4. **Which cost quantity is measured?** Number of comparisons, number of operations, time, memory, or I/O count?
5. **What type of guarantee is proven?** Expectation, worst-case bound, high probability, or error probability?

For example, a clear statement is:

“For every fixed array of \(n\) distinct keys, quicksort choosing pivots uniformly at random has an expected number of comparisons of \(\Theta(n\log n)\), where the expectation is taken over the algorithm's pivot choices.”

Another statement is:

“For an array of \(n\) elements with query position uniformly distributed over the \(n\) positions, linear search has an average number of comparisons of \((n+1)/2\).”

Both sentences speak of average or expectation, yet the source of probability is clearly stated so there is no confusion.

## 11. Common Pitfalls

**Calling every expectation an input-averaged time.** Expectation may be taken over internal random choices, an input distribution, or both. One must identify the random variable before writing formulas.

**Saying average without stating a distribution.** Input-averaged results depend on how inputs are chosen. Without a distribution or input model, the statement lacks sufficient basis.

**Assuming random inputs when the algorithm already randomizes itself.** A randomized algorithm can still be analyzed on a fixed input. There is no need to assume data is randomly shuffled to take expectation over the algorithm's choices.

**Equating expectation with the worst case.** A small expectation does not rule out very expensive runs. Worst-case bounds examine maximum cost, whereas expectation examines a probability-weighted average.

**Equating expectation with a high-probability guarantee.** An expectation bound can yield a probabilistic bound via Markov, but usually does not directly provide very high probability levels without additional assumptions.

**Forgetting correctness conditions of randomized algorithms.** Las Vegas is always correct with random time; Monte Carlo can err with small probability. Time analysis and error analysis must be separated.

**Not counting per-configuration cost.** If an algorithm samples or enumerates many configurations, the number of samples is not total time yet. It must be multiplied by the cost to create, check, and update each configuration.

**Using empirical results to replace theoretical distributions.** Measuring many times can estimate expectation in a specific environment, but does not by itself prove a guarantee for all inputs or all random seeds.

## 12. Practical Analysis Workflow

When encountering an algorithm with an average or randomized element, follow this workflow:

1. **Describe the algorithm:** identify which part is deterministic and which part uses random choices.
2. **Identify the input:** state the size and valid input set.
3. **Choose the probability source:** input distribution \(D_n\), random choice space \(\omega\), or both.
4. **Define the cost variable:** number of comparisons, loop iterations, time, or memory.
5. **Write the conditional expectation:** keep the input fixed if analyzing randomization.
6. **Compute expectation under the distribution:** if analyzing average-case, assign probabilities to each case.
7. **Find supplementary guarantees:** worst-case bound, high-probability bound, or error probability if the problem requires it.
8. **State conclusions clearly:** specify the distribution, assumptions, and guarantee type accompanying the complexity notation.

### Formula Templates

For a deterministic algorithm and random input:

\[
\mathbb{E}_{x\sim D_n}[T(x)].
\]

For a randomized algorithm and fixed input:

\[
\mathbb{E}_{\omega}[T(x,\omega)\mid x].
\]

For a randomized algorithm on inputs drawn from a distribution:

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right].
\]

These three formulas help prevent confusion right from the modeling step.

## 13. Self-Check Exercises

### Exercise 1 — Classify the Source of Randomness

A deterministic algorithm performs linear search on an array. Queries are drawn from a known position distribution. Is this input-averaged analysis or expectation over the algorithm's random choices?

**Answer:** Input-averaged analysis. The algorithm has no internal random choices.

### Exercise 2 — Compute Position Expectation

An array has \(n\) distinct elements. The query value is guaranteed to be present and its position is uniformly distributed. Compute the expected number of comparisons of linear search.

**Hint:** Use \(\frac1n\sum_{i=1}^{n}i\).

### Exercise 3 — Non-Uniform Distribution

For linear search, the probability of finding the item at position \(i\) is \(p_i\). Write the formula for the average number of comparisons and state the conditions on the \(p_i\).

**Answer:**

\[
\mathbb{E}[T]=\sum_{i=1}^{n}p_i i,
\qquad p_i\geq 0,\quad \sum_{i=1}^{n}p_i=1.
\]

### Exercise 4 — Expectation on a Fixed Input

Quicksort chooses pivots uniformly at random. If we keep the input array unchanged while running multiple times with different pivot choices, which random variable causes the difference in comparison counts?

**Answer:** The sequence of pivot choices of the algorithm, denoted \(\omega\). Expectation is taken over internal random choices.

### Exercise 5 — Expectation and Probabilistic Bound

A non-negative random variable \(T\) has \(\mathbb{E}[T]\leq 20n\). Use Markov to bound the probability \(T\geq 200n\).

**Answer:**

\[
P(T\geq 200n)\leq \frac{20n}{200n}=0.1.
\]

### Exercise 6 — Two Sources of Randomness

A randomized algorithm is run on data drawn from distribution \(D_n\). Write the expression for expected time over both sources of randomness and explain the order of conditioning.

**Answer:**

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right].
\]

First take expectation over the algorithm's choices on a fixed input, then average the result according to the input distribution.

### Exercise 7 — Las Vegas or Monte Carlo?

An algorithm always answers correctly, yet the number of loop iterations depends on coin flips. Which type does the algorithm belong to? Which quantity needs to be analyzed?

**Answer:** Las Vegas. Expected time and possibly the probability of time exceeding a threshold need to be analyzed.

## 14. Lesson Completion Criteria

You have mastered the distinction between input-averaged analysis and expectation over random choices when you can:

- Identify the probability source in an algorithm model.
- Write the expectation formula under an input distribution for a deterministic algorithm.
- Write expectation over random choices when holding the input fixed.
- Combine two probability sources using conditional expectation.
- Compute the average time of linear search under a position distribution.
- Explain why randomized quicksort has an expectation on a fixed input.
- Distinguish expectation, worst-case bounds, and high-probability bounds.
- Distinguish the time guarantee of Las Vegas from the correctness probability of Monte Carlo.
- Fully report the distribution, cost variable, and assumptions accompanying a result.

Input-averaged analysis describes how an algorithm behaves over a dataset with a specified distribution. Expectation over random choices describes variation across runs of a randomized algorithm on a fixed input. When both sources exist, we can take conditional expectation and then average under the input distribution. Clearly stating the probability source and guarantee type is a prerequisite for algorithm analysis results to be meaningful and verifiable.
