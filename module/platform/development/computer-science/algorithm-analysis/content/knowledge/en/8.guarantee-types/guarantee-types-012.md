# Conclusions that cannot be drawn from a single average value

An algorithm having an average running time of 10 milliseconds does not mean every run finishes within 10 milliseconds. Most runs might take only a few milliseconds while a small number of runs drag on for seconds. Conversely, many runs having nearly identical times can also produce the same average value. Knowing only the average leaves us unaware of the cost distribution, variability, rare cases, or level of guarantee for individual runs.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, evaluating correctness and resources of algorithms requires distinguishing worst-case bounds, average over an input distribution, expectation over random choices, high-probability guarantees, and amortized cost. This lesson focuses on what cannot be concluded from a single average value, how to use additional information about variance and distribution tails, and how to state guarantees so readers know precisely what is guaranteed and under what conditions.

## 1. The Average Is Only One Feature of a Distribution

Let \(X\) be a random variable representing the cost of a single run. \(X\) may be time, number of comparisons, bytes allocated, or number of disk accesses. The mean (expectation) of \(X\) is:

\[
\mu=\mathbb E[X].
\]

If \(X\) takes values \(x_1,\ldots,x_m\) with corresponding probabilities \(p_1,\ldots,p_m\), then:

\[
\mathbb E[X]=\sum_{i=1}^{m}p_i x_i,
\qquad \sum_{i=1}^{m}p_i=1.
\]

Expectation is a useful summary value, yet it does not fully describe the distribution. Many different distributions can share the exact same expectation. They can still differ in:

- Degree of concentration around the mean.
- Median and percentiles such as p90, p95, p99.
- Maximum possible value.
- Probability of exceeding a time or memory threshold.
- Frequency and severity of rare cases.

Therefore, the sentence “average time is 10 ms” provides only one piece of information about the population or measured sample. It does not yet answer operational requirements such as “99% of requests must finish within 50 ms” or “no run may use more than 1 GB of RAM”.

## 2. Different Distributions with the Same Average Yet Different Behavior

Consider three systems handling a request. Time is measured in milliseconds.

| System | Time distribution | Mean |
|---|---|---:|
| A | Every request takes 10 ms | 10 ms |
| B | 90% of requests take 0 ms, 10% take 100 ms | 10 ms |
| C | 99.5% of requests take 0 ms, 0.5% take 2,000 ms | 10 ms |

The three systems have the same mean, yet very different user experience:

- A has stable time with low variability.
- B has a distinct group of slow requests.
- C has most requests very fast, yet occasionally exhibits very high latency.

If only a 10 ms mean is reported, operators cannot distinguish these three situations. For interactive systems, p99 latency or threshold-exceedance probability may matter more than the mean.

The example also shows one cannot deduce the maximum value from the mean. For any fixed mean \(\mu>0\), we can assign a very small probability \(p\) to a large cost \(\mu/p\), while most cases have cost 0. The mean remains \(\mu\), whereas the maximum value grows arbitrarily as \(p\) shrinks.

## 3. Conclusions That Cannot Be Drawn Solely from an Average

Knowing only \(\mathbb E[X]=\mu\), in general we cannot conclude:

1. **Every run has cost at most \(\mu\).** The average is not an upper bound for individual observations.
2. **The median equals \(\mu\).** A distribution can be heavily skewed; the median can be smaller or larger than the mean.
3. **Most runs lie near \(\mu\).** Saying “near” requires defining an interval and having information about dispersion.
4. **Percentiles p95 or p99 have specific values.** Percentiles depend on the shape of the distribution tail.
5. **The worst-case value is bounded by a known constant.** A distribution with finite expectation can still have very large or unbounded support.
6. **The probability of missing a deadline is small.** A single average is not enough to prove a specific SLA level, although a general bound can be derived using Markov's inequality.
7. **Variance or standard deviation has a specific value.** Many distributions with the same mean have different variability.
8. **The algorithm has complexity \(O(f(n))\) in all cases.** Expectation under a distribution does not create a bound for all inputs or all random choices.
9. **Behavior at other sizes follows the same rule.** An average value at one size \(n\) does not determine how cost grows as \(n\) changes.

The conclusions above require additional assumptions, data, or proofs. When lacking them, preserve the level of uncertainty rather than turning an average into a stronger guarantee.

## 4. Distinguishing Types of Averages and Expectations

In algorithm analysis, the word “average” can refer to different averaging operations. One must identify the source of randomness before interpreting results.

### 4.1. Average Under an Input Distribution

For a deterministic algorithm \(A\), the same input always produces the same execution path. Let \(D_n\) be a distribution over valid inputs of size \(n\). The input-averaged time is:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D_n}[T_A(X)].
\]

This value depends on \(D_n\). If all permutations are assumed equally likely, the result may differ from the case of nearly sorted data or data with many duplicate keys.

Therefore, the statement “average time is \(\Theta(n\log n)\)” must be accompanied by a distribution or input model clear enough for others to understand which set the expectation is computed over.

### 4.2. Expectation Over the Algorithm's Internal Randomness

For a randomized algorithm, a fixed input can lead to many different execution paths. Let \(R\) be the internal random choices. For input \(x\), the expected time is:

\[
\mathbb E_R[T_A(x,R)].
\]

For example, randomized Quick Sort chooses pivots randomly. For a fixed input consisting of distinct keys, expectation over pivot choices can be \(\Theta(n\log n)\), yet pivot choices still exist that produce \(\Theta(n^2)\) time.

This expectation is not an average over inputs. It holds the input unchanged and averages over the algorithm's random choices.

### 4.3. Joint Expectation Over Input and Algorithm

If both input data and algorithm are random, we have:

\[
\mathbb E_{X\sim D_n,R}[T_A(X,R)].
\]

To interpret accurately, state both distribution \(D_n\) and how the algorithm generates \(R\). Writing only “expected \(O(n\log n)\)” without identifying the source of randomness can cause readers to misunderstand the guarantee scope.

## 5. Sample Mean Is Not a Known Expectation

In experiments, we often run a program \(m\) times and compute the sample mean:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

This is a statistic computed from collected measurements. It is an estimate of the population expectation if samples are drawn via an appropriate procedure. It is not automatically equal to the true expectation.

For example, measuring 100 requests and seeing an average of 10 ms does not prove that future requests also have an expectation of exactly 10 ms. The sample may not have encountered a rare event, such as a query having to read data from disk or a request triggering a very expensive processing branch.

The reliability of the estimate depends on:

- How samples are chosen and how representative the data is.
- Number of runs.
- Independence or dependence among measurements.
- System stability during measurement.
- Whether the distribution is heavy-tailed or has rare events.

An average measurement should be accompanied by sample count, input generation method, collection period, warm-up handling, and variability. If measurements are dependent due to caching, shared connections, or background load, one cannot assume they are independent samples by default.

## 6. What Additional Information Do Variance and Standard Deviation Provide?

Variance measures dispersion around the expectation:

\[
\operatorname{Var}(X)
=\mathbb E[(X-\mu)^2],
\qquad \mu=\mathbb E[X].
\]

Standard deviation is the square root of variance:

\[
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

If variance is small, values typically cluster more tightly around the mean under the squared distance measure. If variance is large, costs can fluctuate more strongly.

However, variance also does not describe the entire distribution. Two distributions can share the same mean and variance while differing in tail shape. When operational requirements care about extremely rare events, tail analysis or an appropriate probability bound may be needed.

### 6.1. Chebyshev's Inequality

If \(X\) has expectation \(\mu\) and finite variance \(\sigma^2\), then for every \(t>0\):

\[
\Pr(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2}.
\]

This is a general bound: the probability of deviating from the mean by at least \(t\) does not exceed variance divided by \(t^2\). The bound can be loose, yet does not require the distribution to be normal.

For example, if the standard deviation of running time is 2 ms, then for \(t=10\) ms:

\[
\Pr(|X-\mu|\ge10)\le\frac{2^2}{10^2}=0.04.
\]

We can only conclude that the probability of deviating by at least 10 ms is at most 4% under the applicability conditions. One cannot claim the probability equals 4%, nor deduce from variance that the distribution is bell-shaped.

## 7. Markov's Inequality: What Can Be Deduced from an Average

Algorithm costs are usually non-negative random variables. For \(X\ge0\) and \(a>0\), Markov's inequality gives:

\[
\Pr(X\ge a)\le\frac{\mathbb E[X]}{a}.
\]

This is one of the few conclusions about exceedance probability that can be deduced solely from the average and non-negativity.

For example, suppose running time is non-negative and:

\[
\mathbb E[X]\le10\text{ ms}.
\]

When choosing threshold \(a=100\) ms:

\[
\Pr(X\ge100\text{ ms})\le\frac{10}{100}=0.1.
\]

Therefore, the probability that a run takes at least 100 ms is at most 10%. This bound does not say the probability is 10%; the actual probability may be much lower.

### 7.1. Converting an Expected Bound into a Weak Probabilistic Bound

If:

\[
\mathbb E[X]\le c f(n),
\]

then for every \(\delta>0\), Markov gives:

\[
\Pr\left(X\ge\frac{c f(n)}{\delta}\right)\le\delta.
\]

Hence, with probability at least \(1-\delta\), cost is below threshold \(c f(n)/\delta\). This is a probabilistic guarantee deduced from expectation, yet the threshold grows as \(1/\delta\). To get a very small error probability, one must accept a larger threshold.

This shows:

- Expectation \(O(f(n))\) does not automatically mean cost is \(O(f(n))\) with 99% probability.
- It can give a probability bound at threshold \(O(f(n)/\delta)\), if expectation is uniformly bounded as assumed.
- The Markov bound can be quite loose; getting better tails requires additional distribution structure or independence assumptions.

## 8. Chernoff Bounds and Independence Assumptions

In some algorithms, the quantity to analyze is the sum of many independent random variables, such as a sum of Bernoulli variables:

\[
X=X_1+\cdots+X_m,
\]

where each \(X_i\in\{0,1\}\), the variables are independent, and \(\mu=\mathbb E[X]\). Under these conditions, Chernoff bounds give a stronger tail bound than Markov.

For \(\delta>0\), a commonly used upper-tail form is:

\[
\Pr(X\ge(1+\delta)\mu)
\le
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu.
\]

For \(0<\delta<1\), a lower-tail form is:

\[
\Pr(X\le(1-\delta)\mu)
\le e^{-\delta^2\mu/2}.
\]

These bounds decay rapidly in \(\mu\) under appropriate conditions. However, one must not use them merely because the mean is known. Independence and the value range of component variables are crucial assumptions.

For example, if trials depend strongly on one another, the sum can fluctuate far differently from the independent case. When assumptions cannot be proven, use another tool or clearly state the limitations of the conclusion.

## 9. Percentiles and Tail Latency

Percentile p is a threshold that at least a fraction \(p\) of observations do not exceed under the percentile calculation convention used. In system operations, people commonly report:

- **p50:** median; half of observations lie at or below this threshold.
- **p90:** 90% of observations lie at or below this threshold.
- **p95:** 95% of observations lie at or below this threshold.
- **p99:** 99% of observations lie at or below this threshold.

If p99 is 200 ms, that means roughly 99% of observations do not exceed 200 ms in the dataset under the chosen percentile calculation; the remaining roughly 1% can be slower. This is a description of the observed distribution, not an absolute bound for every future request.

### 9.1. Mean and p99 Can Tell Two Different Stories

System C in the earlier example has a mean of 10 ms, yet 0.5% of requests take 2,000 ms. The small mean hides this large tail latency. An operational report should combine:

- Mean to track expected total cost.
- p50 to understand the typical case.
- p95 or p99 to understand the tail.
- SLA threshold exceedance rate to evaluate service targets.
- Sample count and measurement time window to assess reliability.

When sample count is too small, p99 can be unstable because it relies on only a few observations at the end of the distribution. Enough data and an appropriate sampling procedure are needed.

### 9.2. A Percentile Is Not the Maximum Value

Even when p99 is accurately determined, roughly 1% of observations can still be larger. If the requirement is “no run exceeds 1 second”, p99 is insufficient to prove that requirement. A worst-case bound or a guaranteed resource-limiting mechanism is needed.

## 10. Examples in Algorithm Analysis

### 10.1. Hash Tables

With a controlled load factor and the assumption of a well-distributing hash function, hash table lookups typically have \(O(1)\) expected time. That does not mean every lookup performs a constant number of comparisons.

If many keys collide into the same slot, a single lookup may have to scan a chain of length \(n\) keys. Therefore, worst-case time can be \(\Theta(n)\), while expectation under an appropriate hashing model remains \(O(1)\).

From \(O(1)\) expectation, we cannot deduce an \(O(1)\) worst-case bound, nor claim p99 is always a fixed number of comparisons without a probabilistic bound and concrete assumptions about the hash function.

### 10.2. Randomized Quick Sort

Randomized Quick Sort has \(\Theta(n\log n)\) expected comparisons on a fixed input consisting of distinct keys, when pivots are chosen randomly under a suitable model. However, an adverse sequence of pivot choices can still produce \(\Theta(n^2)\) time.

Therefore:

- Expectation describes the average over random choices.
- Worst-case bound describes the most adverse execution path.
- A high-probability guarantee must state the failure probability and corresponding time threshold.

One cannot replace “expectation is \(\Theta(n\log n)\)” with “every run is \(O(n\log n)\)”.

### 10.3. Dynamic Arrays and Amortized Cost

When a dynamic array is full, allocating a new array and copying elements can make a single append cost \(O(n)\). Yet if capacity doubles each time it fills, the total number of copied elements across \(m\) appends is bounded by a geometric series summing to \(O(m)\). Hence, amortized cost per operation is \(O(1)\).

Amortized cost is not probabilistic expectation. It is a guarantee on total cost over all valid operation sequences under the analysis model. An individual operation can still be expensive. Knowing only average amortized cost without understanding the definition and operation-sequence scope does not permit concluding every operation has a constant bound.

## 11. How Must a High-Probability Bound Be Stated?

A high-probability statement must clearly state:

1. Which random variable is under consideration.
2. Whether the source of randomness is input, algorithm, or both.
3. The cost threshold to be guaranteed.
4. The guaranteed probability or failure probability.
5. Whether the guarantee holds for one fixed input, all inputs, or under an input distribution.

For example, a clear statement has the form:

\[
\forall x\in\mathcal I_n,\quad
\Pr_R\left(T_A(x,R)\le c f(n)\right)
\ge1-\delta(n).
\]

Read in words: for every valid input \(x\) of size \(n\), the probability over internal random choices \(R\) that time does not exceed \(c f(n)\) is at least \(1-\delta(n)\).

This statement is stronger than \(O(f(n))\) expectation in that it directly bounds the probability of exceeding a concrete threshold. Yet it still allows a small probability \(\delta(n)\) of times exceeding the threshold. If an absolute guarantee is needed, a bound valid for all execution paths or a hard-limiting mechanism must be used.

## 12. Empirical Data Does Not by Itself Prove Theoretical Guarantees

Suppose we run an algorithm one million times and no run exceeds 100 ms. That is useful empirical evidence for the tested workload, yet does not prove the probability of exceeding 100 ms is 0. A rare event might not have appeared in the sample yet.

If observations are independent and identically distributed, statistics can be used to estimate probabilities or confidence intervals. However, assumptions and methods must be stated. A practical rule is not to report p99 from a few dozen samples and treat it as a solid guarantee; tail percentiles require sufficiently large sample sizes.

For independent observations bounded in interval \([a,b]\), Hoeffding's inequality for the sample mean gives:

\[
\Pr(|\overline X-\mu|\ge\varepsilon)
\le
2\exp\left(-\frac{2m\varepsilon^2}{(b-a)^2}\right).
\]

Here \(m\) is sample count, \(\mu\) is the true expectation, and \(\overline X\) is the sample mean. The formula shows larger sample counts reduce the probability of deviating by more than \(\varepsilon\), yet requires independent data with known bounds. If running time has an unbounded tail, this form of Hoeffding cannot be applied directly.

Experiments should be used to test models, estimate constants, and observe distributions. Theoretical proof remains necessary if the requirement is a guarantee for all inputs or all runs.

## 13. Choosing the Guarantee Matching the Requirement

No single guarantee fits every problem. Start from what the user or system needs:

| Requirement | Appropriate analysis type | What must be specified |
|---|---|---|
| No valid input exceeds limit | Worst-case bound | Input domain, cost model, and bound for all cases |
| Want typical cost under workload | Input-averaged | Input distribution |
| Algorithm has random choices | Algorithmic expectation | Fixed input and distribution of random choices |
| Want to limit exceedance probability | High-probability guarantee | Threshold, failure probability, and input scope |
| Want cost guarantee over operation sequence | Amortized analysis | Which operation sequences are considered and total cost |
| Want behavior on running system | Empirical measurement | Workload, sample count, percentiles, and measurement conditions |

For example, a payment system with response deadlines and high reliability requirements may need both worst-case bounds for critical steps and p99 statistics for operations. An offline search algorithm might prioritize average time if query distribution is well understood. A data structure with occasional expensive operations can be evaluated by amortization if the application executes a sequence of operations.

## 14. Template for Reporting an Average Result Responsibly

Instead of writing:

> The average time of the algorithm is 10 ms, so the algorithm meets the 50 ms limit.

Write:

> On the described workload, measuring \(m\) runs gave a sample mean of 10 ms, p50 of ... ms, p95 of ... ms, and p99 of ... ms. Measurements were conducted under conditions ... . This result describes the tested workload sample; it does not yet prove a 50 ms worst-case bound for all inputs. To provide a probabilistic or absolute guarantee, further distribution analysis or cost bounds are needed.

A complete report should state:

- Measured quantity and units.
- Input size and workload.
- Type of average or expectation.
- Sample count and sampling method.
- Variance or standard deviation when appropriate.
- Percentiles and threshold exceedance rates.
- Independence, value-bound, or distribution assumptions if probabilistic inequalities are used.
- Worst-case bound or failure conditions if strong guarantees are required.

## 15. Common Pitfalls

- **Treating the average as a limit for each run.** Some runs can exceed the average by a huge margin.
- **Deducing the median from expectation.** Skewed distributions can leave the median far from the mean.
- **Ignoring distribution tails.** Rare events can dominate p99, SLA, or reliability.
- **Equating input average with algorithmic expectation.** The source of randomness must be identified.
- **Equating sample mean with population expectation.** Finite samples yield only estimates with error.
- **Using Chernoff without proving independence.** Chernoff bounds require specific assumptions on component variables.
- **Using Markov as if it were exact probability.** Markov gives only an upper bound, which can often be loose.
- **Treating p99 as an absolute bound.** A small fraction of observations can still exceed p99.
- **Confusing amortized cost with probabilistic expectation.** Amortization analyzes total cost of a sequence of operations, needing no random distribution.
- **Claiming asymptotic complexity from a single average value.** A single average point does not determine a growth function in \(n\).

## 16. Self-Check

**Question 1.** Two algorithms both have an average time of 10 ms. Can we conclude their p99 values are equal?

**Answer:** No. The same expectation can accompany different distributions and tails.

**Question 2.** If \(X\ge0\) and \(\mathbb E[X]\le10\) ms, what bound does Markov give for a 100 ms threshold?

**Answer:** \(\Pr(X\ge100\text{ ms})\le10/100=0.1\), i.e., at most 10%.

**Question 3.** Does knowing expected time is \(O(n\log n)\) prove every run is \(O(n\log n)\)?

**Answer:** No. Expectation averages over randomness; rare runs with larger cost can still exist.

**Question 4.** When can Chebyshev's inequality be used?

**Answer:** When expectation and finite variance of the random variable are known; it bounds the probability of deviating from the mean by a given distance.

**Question 5.** Does amortized analysis require assuming inputs are chosen randomly?

**Answer:** No. It proves a total-cost bound over a sequence of operations, typically applying to all valid sequences.

**Question 6.** Does one million measurements with none exceeding 100 ms prove every future run is below 100 ms?

**Answer:** No. Finite samples do not rule out rare events; a theoretical bound or a probabilistic guarantee with clearly stated assumptions and confidence level is needed.

---

An average value is useful for summarizing expected cost, yet does not describe the entirety of an algorithm's behavior. It does not by itself determine the worst case, tail percentiles, variance, deadline exceedance probability, or complexity as a function of input size. When drawing conclusions, clearly state the source of randomness, distribution, guarantee type, and assumptions used; if tail bounds are needed, supplement with variance, probabilistic inequalities, percentiles, or appropriate worst-case bounds.
