# Expectation over internal randomness for a fixed input

A randomized algorithm may run fast on most executions yet slower on others, even when the input does not change. When analyzing this kind of algorithm, we must clearly identify which factor is treated as random. In this lesson, the input is fixed beforehand; only the internal random choices of the algorithm vary across runs. We take the expectation of the cost over those random choices.

This perspective differs from average-case analysis over a set of random inputs. If a sorting algorithm runs on the same fixed array while choosing pivots randomly, running time can vary between executions. The expectation under consideration is the average over the chosen pivots, not the average over many input arrays.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, probability, recurrence relations, amortized analysis, and resource models. Expectation guarantees help describe the cost of randomized algorithms once the input data has been fixed. They are especially useful when an algorithm uses sampling, pivot selection, randomized hashing, or randomized trials.

After the lesson, you can:

- Model a randomized algorithm on a fixed input using random variables.
- Write the cost expectation over random bits or internal random choices.
- Distinguish expectation over the algorithm's randomness from average case over an input distribution.
- Understand the meaning of an expected-time guarantee for every fixed input.
- Compute the expectation of the number of trials using the geometric distribution.
- Analyze the expected number of comparisons of Quicksort with random pivot selection.
- Distinguish Las Vegas and Monte Carlo algorithms, and understand the limitations of a conclusion based solely on expectation.

## 1. Fix the Input, Let the Algorithm Generate Randomness

A randomized algorithm receives an input \(x\) and uses random choices during execution. We can model it by:

\[
A(x;r)
\]

Where:

- \(x\) is the input.
- \(r\) is the sequence of random bits or all random choices of the run.
- \(A(x;r)\) is the actual behavior of the algorithm when using input \(x\) and random sequence \(r\).

Let \(C(x;r)\) be the cost of that run. The cost may be time, number of comparisons, number of memory accesses, memory usage, or another non-negative quantity.

When the input \(x\) is fixed, the cost remains a random variable because it depends on \(r\). The expectation to examine is:

\[
\mathbb{E}_{r}[C(x;r)]
\]

The subscript \(r\) emphasizes that we average over the algorithm's internal randomness. The input \(x\) is not resampled.

### 1.1. Probability Space

Suppose the algorithm uses a random choice that can take values \(r_1,r_2,\ldots\), with corresponding probabilities \(p_1,p_2,\ldots\). With a fixed input, the expected cost is:

\[
\mathbb{E}_{r}[C(x;r)]
=
\sum_j p_j C(x;r_j)
\]

If the algorithm uses multiple random steps, \(r\) represents that entire sequence of choices. We do not necessarily have to list every bit string; we can define random variables for individual decisions or groups of operations and compute expectations using probability rules.

For example, an algorithm selects a random element in an array as the pivot. For the same array, a different element may be chosen as the pivot in different runs. The partitioning cost and subproblems depend on the pivot, so the total number of comparisons is a random variable.

### 1.2. A Fixed Input Can Be Very Unfavorable

A fixed input does not mean the input must be favorable. We may pick any valid input, including an ordering that causes a deterministic algorithm to run very slowly.

The difference is that the algorithm can still use randomness to avoid getting stuck in bad behavior on that input. When proving an expectation guarantee for all inputs, we must keep \(x\) arbitrary yet fixed throughout the expectation calculation.

## 2. Expectation Guarantee for a Single Input

An algorithm has an expected time guarantee of \(O(f(n))\) over all inputs if there exist a constant \(c>0\) and threshold \(n_0\) such that:

\[
\mathbb{E}_{r}[T_A(x;r)]\leq c f(n)
\]

for every valid input \(x\) of size \(n\geq n_0\).

Here, the same pair of constants must apply to all inputs of the corresponding size. The expectation is computed solely over internal randomness after choosing the input.

This can be expressed as **worst-case expected time over inputs**:

\[
\max_{|x|=n}\mathbb{E}_{r}[T_A(x;r)]
\]

With a finite input domain at each size, we can use the maximum; in general models, use supremum if needed. This expression takes the expectation first, then considers the input causing the largest expectation.

### 2.1. Distinguishing from Input-Distribution Average Case

If the input \(X\) is also a random variable with distribution \(D\), we can consider:

\[
\mathbb{E}_{X\sim D}\left[\mathbb{E}_{r}[T_A(X;r)]\right]
\]

This is the expectation over both sources of randomness: input and algorithmic choices. It differs from:

\[
\max_{|x|=n}\mathbb{E}_{r}[T_A(x;r)]
\]

The following table summarizes the two models:

| Model | What is randomized? | Question |
|---|---|---|
| Expectation on a fixed input | Random choices of the algorithm | For a specific input, how much does the algorithm cost on average across runs? |
| Input-averaged analysis | Input under a given distribution; possibly internal randomness as well | For data generated from that distribution, what is the average cost? |
| Worst-case over input, expectation over algorithm | Most adverse input chosen; algorithm still uses randomness | Which input yields the largest expected cost? |

An average-case result over an input distribution can look good because the distribution rarely generates hard cases. It does not automatically guarantee good performance for every fixed input. Conversely, if we prove a uniform expectation bound for all inputs, that result does not require assuming data is generated randomly.

### 2.2. Order of Taking Maximum and Expectation

The following two expressions must not be confused:

\[
\max_x \mathbb{E}_{r}[T(x;r)]
\]

and:

\[
\mathbb{E}_{r}\left[\max_x T(x;r)\right]
\]

The first expression lets each input have its own cost distribution and then picks the input with the largest expectation. The second expression, for each random string, picks the input causing the largest cost and then takes the expectation. In general, they are not equal; the second expression can be larger.

In expectation guarantees for fixed inputs, the standard formulation chooses the input first, takes the expectation over the algorithm's randomness, and then takes the worst case over inputs.

### 2.3. Fixed Input Model and Adversary

We usually assume the input is chosen before the algorithm's random bits are generated. This is an adversary model that does not observe the random choices beforehand.

If an adversary can observe the random bits and then decide the input or alter data while the algorithm runs, the model is different. A guarantee proven for a fixed input does not necessarily remain true against such an adaptive adversary. In that case, one must clearly state what information the adversary can observe and re-prove under the new model.

## 3. Computing the Expectation of Cost

For a discrete random variable \(C\) taking values \(c_i\) with probabilities \(p_i\), the expectation is:

\[
\mathbb{E}[C]=\sum_i p_i c_i
\]

In algorithms, \(C\) typically counts the number of operations. We can decompose cost into indicator variables to avoid enumerating all execution paths.

### 3.1. Indicator Variables

For an event \(E\), define the indicator variable:

\[
I_E=
\begin{cases}
1 & \text{if }E\text{ occurs}\\
0 & \text{if }E\text{ does not occur}
\end{cases}
\]

Then:

\[
\mathbb{E}[I_E]=\Pr(E)
\]

If the total cost is the number of times a collection of events occurs, we can write:

\[
C=I_1+I_2+\cdots+I_m
\]

By linearity of expectation:

\[
\mathbb{E}[C]
=
\mathbb{E}[I_1]+\cdots+\mathbb{E}[I_m]
=
\sum_{j=1}^{m}\Pr(E_j)
\]

Crucially, linearity of expectation does not require the indicator variables to be independent. It only requires a finite number of terms or appropriate convergence conditions.

### 3.2. Example: Picking a Random Position

A fixed array has \(n\) positions, of which exactly \(m\) positions contain elements satisfying a condition. The algorithm picks an index uniformly at random, checks that position, and repeats with independent choices until a valid position is found.

The input does not change: the set of \(m\) good positions is fixed. The probability of success on each trial is:

\[
p=\frac{m}{n}
\]

Let \(X\) be the number of trials until the first success. Then \(X\) follows a geometric distribution:

\[
\Pr(X=k)=(1-p)^{k-1}p,\quad k=1,2,\ldots
\]

Expectation:

\[
\mathbb{E}[X]=\frac{1}{p}=\frac{n}{m}
\]

If each trial takes \(O(1)\), the expected time is \(O(n/m)\).

This result holds for any fixed arrangement of the \(m\) good positions, because each index choice is uniformly random. Whether the good positions lie at the beginning, at the end, or interspersed does not change the success probability.

The condition \(m\geq1\) is essential. If \(m=0\), there are no positions satisfying the condition and the loop cannot succeed.

## 4. Geometric Distribution Example and Probability Tails

In the example above, the probability of not having succeeded after \(k\) trials is:

\[
\Pr(X>k)=(1-p)^k
\]

Since \(0<p\leq1\), this expression approaches 0 as \(k\) increases. Hence, the algorithm terminates with probability 1.

However, the number of trials has no fixed finite upper bound: for any \(k\), there is still positive probability \((1-p)^k\) of needing more than \(k\) trials. Therefore:

- The algorithm terminates almost surely.
- The expected number of trials is finite and equals \(1/p\).
- There is no finite worst-case bound on the number of trials across all sequences of random choices.

All three statements can hold simultaneously.

### 4.1. Probability of Success After a Number of Trials

The probability of finding a good position in at most \(k\) trials is:

\[
\Pr(X\leq k)=1-(1-p)^k
\]

If we want the failure probability to be at most \(\delta\), we need to choose \(k\) such that:

\[
(1-p)^k\leq\delta
\]

Taking logarithms on both sides:

\[
k\geq\frac{\ln\delta}{\ln(1-p)}
\]

Since both logarithms are negative when \(0<\delta<1\) and \(0<p<1\), the right-hand side is positive. The formula tells us how many trials are needed to achieve the desired confidence level.

This is a probabilistic guarantee after a finite number of trials, distinct from the expectation \(1/p\). Expectation and probability of exceeding a threshold are two different ways of describing a cost distribution.

## 5. Main Example: Expected Comparisons of Randomized Quicksort

Quicksort chooses a pivot, partitions the array into elements smaller and larger than the pivot, and recurses on both parts. If the pivot is chosen uniformly at random within each subarray, the number of comparisons becomes a random variable.

We will prove that the expected number of comparisons is \(O(n\log n)\) for **every fixed input array with distinct keys**.

### 5.1. Ranking the Keys

Let the keys in increasing order be:

\[
z_1<z_2<\cdots<z_n
\]

The initial order in the array can be arbitrary and is fixed. Quicksort picks a pivot uniformly at random within each subarray.

For each pair of keys \(z_i,z_j\), where \(i<j\), define:

\[
X_{ij}=
\begin{cases}
1 & \text{if Quicksort compares }z_i\text{ with }z_j\\
0 & \text{otherwise}
\end{cases}
\]

The total number of comparisons between pairs of keys is:

\[
C=\sum_{1\leq i<j\leq n}X_{ij}
\]

Therefore, by linearity of expectation:

\[
\mathbb{E}[C]
=
\sum_{1\leq i<j\leq n}\mathbb{E}[X_{ij}]
=
\sum_{1\leq i<j\leq n}\Pr(X_{ij}=1)
\]

We only need to compute the probability that each pair is compared.

### 5.2. When Is a Pair Compared?

Consider two keys \(z_i\) and \(z_j\), with \(i<j\). The keys lying between them in value order are:

\[
z_i,z_{i+1},\ldots,z_j
\]

The pair \(z_i,z_j\) is compared if and only if one of these two keys is the first pivot chosen from the group of keys from \(z_i\) to \(z_j\).

Reason:

- If \(z_i\) or \(z_j\) is chosen before all intermediate keys, that pivot is compared with the other key during the partitioning step.
- If an intermediate key is chosen first, it partitions the two endpoints into two separate branches. Thereafter \(z_i\) and \(z_j\) are no longer in the same subarray and will never be compared with each other.

Since the pivot is chosen uniformly at random from the group of \(j-i+1\) keys, the probability that the first key chosen is one of the two endpoints is:

\[
\Pr(X_{ij}=1)=\frac{2}{j-i+1}
\]

This probability depends only on the rank gap between the two keys, not on the initial ordering of the array.

### 5.3. Summing Probabilities Over All Pairs

Substituting into the expected sum:

\[
\mathbb{E}[C]
=
\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\]

We can group pairs by distance \(d=j-i\). For each \(d\), there are \(n-d\) pairs. Therefore:

\[
\mathbb{E}[C]
=
2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Let the harmonic number be:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

Simplifying the sum yields:

\[
\mathbb{E}[C]=2(n+1)H_n-4n
\]

Since:

\[
H_n=\Theta(\log n)
\]

we have:

\[
\mathbb{E}[C]=\Theta(n\log n)
\]

Thus, for every fixed array of \(n\) distinct keys, Quicksort with random pivot selection has \(O(n\log n)\) expected comparisons.

### 5.4. What Has Been Proven?

The proof above does not assume the input array is a random permutation. We can fix any ordering before the algorithm runs; the probability here comes solely from pivot selection.

This is an expectation guarantee over internal randomness for a fixed input. If instead we assume the input array is a random permutation and use deterministic Quicksort, that is a different input-averaged analysis model.

With duplicate keys, how they are handled must be specified clearly. One can attach unique indices to create a total order or use three-way partitioning to handle equal keys. The pair proof above is presented for distinct keys so the probabilities are unambiguous.

## 6. Good Expectation Does Not Eliminate Very Slow Runs

Randomized Quicksort has \(O(n\log n)\) expected time, yet there still exist sequences of pivot choices that produce heavily skewed partitions at many levels. In that case, the total number of comparisons can be \(\Theta(n^2)\).

Therefore, one must distinguish:

| Guarantee | Meaning |
|---|---|
| Worst-case time over all random sequences | Bound applies to both favorable and unfavorable pivot choices |
| Expected time on a fixed input | Average over random choices, for the chosen input |
| Time with high probability | Probability that cost exceeds a specific bound is very small |
| Input-averaged time | Average over a clearly stated data distribution |

A good expectation guarantee does not mean every run is close to the expected value. A distribution can have most runs fast while a small number of runs are very slow.

### 6.1. Deriving a Simple Probabilistic Bound from Expectation

For a non-negative random variable \(T\), Markov's inequality states:

\[
\Pr(T\geq a)\leq\frac{\mathbb{E}[T]}{a}
\]

for \(a>0\).

If \(\mathbb{E}[T]\leq c f(n)\), setting \(a=kcf(n)\) gives:

\[
\Pr(T\geq kcf(n))\leq\frac1k
\]

For example, the probability that running time exceeds \(10cf(n)\) is at most \(1/10\). This is a general bound, though it can be fairly weak. To obtain stronger probabilistic bounds, we typically need to further analyze variance, independence, or use concentration inequalities like Chernoff or Hoeffding when their applicability conditions are met.

One must not deduce a strong “with high probability” guarantee solely from the statement that expected time is \(O(f(n))\).

## 7. Las Vegas and Monte Carlo

Two classes of randomized algorithms are commonly distinguished by how randomness affects correctness.

### 7.1. Las Vegas Algorithms

A Las Vegas algorithm always returns the correct result upon termination, while running time or resource usage may depend on random choices.

For example, Quicksort with random pivot selection still correctly sorts every valid input. Pivot choices affect only the partition structure and the number of comparisons. We analyze expected time to describe the cost.

An algorithm that repeatedly samples until finding an element satisfying a condition is also Las Vegas if the stopping condition ensures the result is verified accurately. Running time may have no finite worst-case bound, yet it may terminate with probability 1 and have finite expectation.

### 7.2. Monte Carlo Algorithms

A Monte Carlo algorithm has a running time bounded by design, but may give a wrong answer with small probability.

We commonly state:

\[
\Pr(\text{wrong result})\leq\delta
\]

where \(\delta\) is a controlled error probability. Independent repetition and combining results can reduce error probability, depending on the algorithm's structure.

For Monte Carlo, we must analyze both cost and probability of correctness. For Las Vegas, the result is always correct when the algorithm finishes, while the main random quantity is usually time.

### 7.3. Do Not Conflate the Two Guarantee Types

| Property | Las Vegas | Monte Carlo |
|---|---|---|
| Correctness of result | Always correct upon termination | May err with bounded probability |
| Time | Random; usually analyzed by expectation | Usually has a fixed time bound |
| Primary probabilistic quantity | Cost or time | Error probability, sometimes also cost |
| Example | Quicksort with random pivot | Randomized testing algorithm with controlled error probability |

An algorithm can be described using multiple guarantees at once, such as expected time and error probability. Each quantity must be stated explicitly rather than just calling it “randomized” in general.

## 8. Linearity of Expectation in Algorithm Analysis

Linearity of expectation is an especially useful tool because it allows breaking a complex cost into small pieces.

If:

\[
C=X_1+X_2+\cdots+X_m
\]

then:

\[
\mathbb{E}[C]=\sum_{i=1}^{m}\mathbb{E}[X_i]
\]

This holds even when the \(X_i\) depend on each other.

### 8.1. Example: Number of Collisions in Hashing

Suppose \(n\) fixed keys are mapped independently and uniformly at random into \(m\) hash slots. For each pair of keys, set an indicator variable to 1 if both keys land in the same slot.

The probability a pair collides is \(1/m\). Let \(X\) be the total number of colliding pairs:

\[
X=\sum_{1\leq i<j\leq n}X_{ij}
\]

By linearity:

\[
\mathbb{E}[X]
=
\binom n2\frac1m
=
\frac{n(n-1)}{2m}
\]

The result is the expectation over random hashing, while the set of keys is fixed. We do not need to assume that collision events between pairs are independent; in fact, many events depend on each other because they share a key.

This example also shows that the specific random model must be stated. If the hash function is not uniformly distributed or hash values depend on one another differently, the probability \(1/m\) may no longer hold.

### 8.2. When Do Dependencies Need to Be Computed?

Linearity of expectation does not require independence. However, if one wants to compute variance, joint probabilities, or apply a concentration inequality, dependence relationships can be crucial.

Therefore, in expectation problems, prefer expressing total cost using indicator variables. Only the probabilities of individual events are needed to compute the total expectation. When the question shifts to dispersion or exceedance probability, additional information about dependencies is required.

## 9. Expectation of Time, Memory, and Other Resources

Nothing forces the random variable to be running time. We can take the expectation of:

- Number of comparisons.
- Number of memory accesses.
- Number of data block reads or writes.
- Amount of memory held simultaneously.
- Number of messages sent between processors.
- Energy consumption under a specific measurement model.

However, the measured quantity must be clearly defined. For example, peak memory is the maximum value throughout a run; expected peak memory differs from time-averaged memory.

If \(M(x;r)\) is peak memory on fixed input \(x\), we can examine:

\[
\mathbb{E}_r[M(x;r)]
\]

If the goal is to guarantee memory never exceeds a limit, expectation may not suffice. A rare run can still exceed the limit even when expected memory is small. In that case, a worst-case bound or an exceedance-probability bound is needed.

## 10. How to Present a Complete Expectation Proof

A good argument needs to clarify the model before calculating. The following workflow can be used:

1. **Fix the input.** State that \(x\) is an arbitrary valid input of size \(n\).
2. **Identify the source of randomness.** State what the algorithm chooses randomly, under which distribution, and whether choices are independent.
3. **Define the cost variable.** For example, \(T(x;r)\) is the number of comparisons or steps.
4. **Choose a decomposition method.** Use indicator variables, geometric distribution, expectation recurrences, or summation over states.
5. **Compute the expectation.** Use the definition, linearity, or appropriate probability rules.
6. **Provide a uniform bound.** If a guarantee for all inputs is needed, prove the bound does not depend on the specific structure of \(x\).
7. **State the exact guarantee type.** Is it expectation, high probability, worst-case bound, or average over an input distribution?
8. **Check boundary cases.** Determine what happens if success probability is 0, the input is empty, or a branch cannot terminate.

A proof that merely says “because it chooses randomly, it is fast on average” is not enough. One must state the distribution, random variables, and computation producing the bound.

## 11. Common Pitfalls

**Confusing internal randomness with random input.** A fixed array and a random pivot is a different model from a randomly generated array run on a deterministic algorithm.

**Failing to keep the input fixed in the proof.** If the input changes across runs, one may unknowingly be taking expectation over both data and algorithmic choices.

**Computing only a representative case.** To get a guarantee for every fixed input, one must prove a uniform bound, not just for one favorable ordering.

**Assuming expectation is the time of a typical run.** Expectation is a probability-weighted mean; distributions can be skewed and heavy-tailed.

**Assuming finite expectation implies a finite worst-case bound.** The geometric distribution has finite expectation, yet the number of trials is not upper-bounded by any fixed constant.

**Requiring independence when only using linearity.** Linearity of expectation still holds for dependent variables. Independence is usually needed for stronger conclusions.

**Using an expectation bound as a high-probability bound.** To claim that exceedance probability is small, one must apply Markov or an appropriate probabilistic tool and state the conditions.

**Not specifying whether an adversary sees the random bits.** A guarantee for an input fixed before generating randomness may not apply to an input chosen adaptively after observing those choices.

## 12. Self-Check Exercises

### Exercise 1: Identify the Source of Randomness

An array has been fixed. Quicksort chooses a pivot uniformly at random in each subarray. In the expected-time analysis, which quantity is randomized?

**Reference Answer:** The algorithm's pivot choices. The input array is held fixed; the number of comparisons varies with the pivot sequence.

### Exercise 2: Expected Number of Trials

A fixed set has \(m\) good elements out of \(n\) total elements. Each time, the algorithm picks an element uniformly at random, independently of previous trials, until a good element is chosen. Compute the expected number of trials.

**Reference Answer:** The probability of success on each trial is \(p=m/n\). The number of trials follows a geometric distribution, so the expectation is \(1/p=n/m\), under the condition \(m\geq1\).

### Exercise 3: Expectation and Worst Case

An algorithm has expected time \(O(n\log n)\) on every fixed input. Can we conclude that every run takes \(O(n\log n)\)?

**Reference Answer:** No. Some random sequences can still cause \(\Theta(n^2)\) time. An expected bound is an average over random choices, not a bound for every run.

### Exercise 4: Indicator Variables

There are \(n\) fixed keys hashed independently and uniformly into \(m\) slots. Let \(X\) be the number of colliding pairs of keys. Compute \(\mathbb{E}[X]\).

**Reference Answer:** Each pair collides with probability \(1/m\). There are \(\binom n2\) pairs, so by linearity of expectation:

\[
\mathbb{E}[X]=\binom n2\frac1m
\]

### Exercise 5: Expectation vs. Input Average

A deterministic algorithm runs fast on most permutations but slowly on a few special permutations. Another algorithm uses random pivots on a fixed permutation. What is each expectation analysis averaging over?

**Reference Answer:** The first case may average over the distribution of input permutations. The second case averages over the algorithm's random pivot choices while the input permutation is held fixed.

### Exercise 6: From Expectation to Probability

A non-negative random variable \(T\) has \(\mathbb{E}[T]\leq 100\). Use Markov's inequality to bound \(\Pr(T\geq1000)\).

**Reference Answer:**

\[
\Pr(T\geq1000)\leq\frac{\mathbb{E}[T]}{1000}
\leq\frac{100}{1000}=0.1
\]

This bound does not claim the probability equals 0.1; it only tells us the probability does not exceed 0.1.

## 13. Key Takeaways

Expectation over internal randomness is computed when the input is already fixed. For input \(x\), cost \(C(x;r)\) varies with the random choice sequence \(r\), and the quantity to analyze is \(\mathbb{E}_r[C(x;r)]\). A uniform guarantee for all inputs takes the form \(\max_{|x|=n}\mathbb{E}_r[T(x;r)]\), differing from an average over an input distribution.

Indicator variables and linearity of expectation help analyze costs without needing to assume all events are independent. The geometric distribution gives the expected number of trials; randomized Quicksort illustrates how to prove \(O(n\log n)\) comparisons on each fixed input. Finally, distinguish expectation from worst-case bounds and high-probability guarantees: a good average value does not eliminate rare slow runs.
