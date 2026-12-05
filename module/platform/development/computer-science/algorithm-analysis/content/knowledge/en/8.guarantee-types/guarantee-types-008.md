# Expected bounds versus high-probability bounds

## Expected bounds differ from high-probability bounds

When analyzing a randomized algorithm, running time can vary between executions even when the input does not change. One run may be very fast, while another run may take many more steps. Therefore, writing down just one time figure without clearly stating how it is measured leaves performance information incomplete.

Two common ways of describing this are **expected bounds** and **high-probability bounds**:

- An expected bound limits the average value of a resource over the probability space under consideration.
- A high-probability bound limits the resource with probability at least \(1-\delta(n)\), where the failure probability \(\delta(n)\) decreases as input size grows.

These two types of guarantees answer two different questions. Expectation controls the average across many runs; a high-probability bound controls the vast majority of runs and shows how rare threshold-exceeding runs are. An expected bound does not automatically give a high-probability bound of the same order, and a high-probability bound does not automatically control the expectation if rare cases have extremely large cost.

This lesson belongs to the **Types of Guarantees** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After the lesson, learners can:

- Distinguish expected bounds from high-probability bounds.
- Identify the probability space: algorithm randomness, input randomness, or both.
- Precisely state a guarantee with failure probability \(\delta(n)\).
- Use Markov's inequality to derive a probabilistic bound from expectation.
- Explain why Markov usually does not yield a bound of the same order as expectation.
- Use heavy-tailed distribution examples to distinguish the two guarantee types.
- Recognize the roles of Chernoff, Chebyshev, and the union bound.
- Distinguish running-time guarantees from the probability that an algorithm answers correctly.

## 1. Randomized Running Time Is a Random Variable

For a deterministic algorithm and a fixed input, the number of execution steps is typically fixed. For a randomized algorithm, the algorithm also uses random choices such as pivot selection, sampling, hashing, or coin flips. When keeping the input unchanged while varying random choices, the step count can differ.

We denote:

\[
T(x;R)
\]

as the running time on input x when the algorithm uses random outcome R. If the input size is n, one may write \(T(n)\) compactly when context has already determined the input and probability space.

For a fixed input x, T is a random variable in R. We can study:

- Expected value \(\mathbb{E}_R[T(x;R)]\).
- Exceedance probability \(\Pr_R(T(x;R)>t)\).
- Percentiles, such as the threshold that 99% of runs do not exceed.
- Worst-case bound over all possible random choices.

It must be clearly stated which variable is treated as random. If the input is also drawn from a distribution, the expectation notation can include both input randomness X and algorithm randomness R:

\[
\mathbb{E}_{X,R}[T(X;R)]
\]

This quantity differs from a guarantee for every fixed input:

\[
\forall x,\quad
\mathbb{E}_R[T(x;R)]\le f(|x|)
\]

The second guarantee is stronger in input scope: it requires the expected bound to hold for every individual valid input, not just on average over a specific data distribution.

## 2. Expected Bounds

An expected bound on running time has the form:

\[
\mathbb{E}[T(n)] = O(f(n))
\]

This means there exist a constant C and threshold \(n_0\) such that:

\[
\mathbb{E}[T(n)]\le C f(n)
\]

for all sufficiently large n.

Expectation is computed by multiplying each possible value of T by its corresponding probability and summing. For a discrete random variable:

\[
\mathbb{E}[T]
=
\sum_t t\Pr(T=t)
\]

For a continuous non-negative random variable, one can use density integration or the tail integral formula:

\[
\mathbb{E}[T]
=
\int_0^\infty \Pr(T>t)\,dt
\]

The tail formula also shows that expectation depends on the entire distribution, including the tail with small probability but very large values.

### 2.1. Example of Computing Expectation

Suppose an algorithm has running time:

- 10 steps with probability 0.8.
- 50 steps with probability 0.2.

The expectation is:

\[
\mathbb{E}[T]
=10\cdot0.8+50\cdot0.2
=18
\]

The number 18 describes the average across many runs in the same probability model. It neither says a specific run will take 18 steps, nor says every run completes within 18 steps.

### 2.2. Expectation Is Not a Typical Run

An average value can be pulled up by a small number of very expensive cases. Conversely, a small average does not guarantee every run is fast.

For example, if T equals 1 with probability 0.99 and equals 1,000 with probability 0.01, then:

\[
\mathbb{E}[T]=1\cdot0.99+1000\cdot0.01=10.99
\]

Most runs take only one step, yet a small fraction take up to 1,000 steps. The expectation reflects both groups.

### 2.3. Expected Bound Over a Fixed Input

In randomized algorithm analysis, a meaningful statement typically takes the form:

\[
\forall x,\quad
\mathbb{E}_R[T(x;R)] = O(f(|x|))
\]

This says that for every valid input x, if the algorithm is run many times while varying random choices, the average time is bounded in terms of f.

If one proves only:

\[
\mathbb{E}_{X,R}[T(X;R)]=O(f(n))
\]

then the conclusion depends on the input distribution X. Certain types of inputs may have substantially larger expected times, provided those types are rare enough in the chosen distribution.

## 3. High-Probability Bounds

A high-probability bound limits a resource with probability at least \(1-\delta(n)\).

We can write:

\[
\Pr(T(n)\le C f(n))\ge1-\delta(n)
\]

where C is a positive constant and \(\delta(n)\) is the failure probability of the guarantee.

A common convention calls an event occurring **with high probability** if there exists a constant c > 0 such that:

\[
\Pr(\text{event})\ge1-\frac{1}{n^c}
\]

Some texts use a stronger convention or explicitly specify a concrete function \(\delta(n)\). Therefore, when stating results, it is best to write the exact failure probability rather than using only the phrase “with high probability”.

For example:

\[
\Pr(T(n)\le 10n\log n)
\ge1-\frac{1}{n^3}
\]

This means that with probability at least \(1-n^{-3}\), running time does not exceed \(10n\log n\). This statement makes no commitment regarding runs belonging to the failure event, other than that their total probability does not exceed \(n^{-3}\).

### 3.1. Failure Probability Must Be Tied to a Clear Event

One can define:

\[
E=\{T(n)>C f(n)\}
\]

Then, the high-probability bound is equivalent to:

\[
\Pr(E)\le\delta(n)
\]

The event E must be described accurately. If running time is being considered, E is the event of exceeding the time threshold. If correctness is being considered, E may be the event that the algorithm gives an incorrect answer. These two kinds of failure probability are not the same.

### 3.2. Guarantee for All Inputs or Under a Distribution?

A strong guarantee typically has the form:

\[
\forall x,\quad
\Pr_R(T(x;R)\le C f(|x|))
\ge1-\delta(|x|)
\]

Probability is taken only over the algorithm's random choices, while input x is held fixed.

Another statement may be:

\[
\Pr_{X,R}(T(X;R)\le C f(n))
\ge1-\delta(n)
\]

This statement takes probability over the input distribution as well. It can hold even when specific inputs exist that cause the algorithm to frequently run slowly.

When reading a theorem or performance report, check whether probability is taken over:

- The algorithm's random bits.
- An input distribution.
- Both sources of randomness.
- A simultaneous set of events, such as all queries in a session.

Omitting the probability space can make a guarantee appear stronger than it actually is.

## 4. An Expected Bound Does Not Automatically Give a High-Probability Bound of the Same Order

An expected bound controls the mean, yet does not directly limit the probability of exceeding a threshold near the mean. The tail of the distribution can contain very expensive runs.

Consider the random variable T depending on n:

\[
T(n)=
\begin{cases}
\lceil n\ln n\rceil,
& \text{with probability }1/\ln n\\
0,
& \text{with probability }1-1/\ln n
\end{cases}
\]

for n large enough that \(\ln n>1\).

The expectation is:

\[
\begin{aligned}
\mathbb{E}[T(n)]
&=\frac{\lceil n\ln n\rceil}{\ln n}\\
&=O(n)
\end{aligned}
\]

Thus, T has an expected bound of O(n).

However, for any fixed constant C, when n is sufficiently large:

\[
\lceil n\ln n\rceil>Cn
\]

Therefore:

\[
\Pr(T(n)>Cn)=\frac{1}{\ln n}
\]

This probability decreases very slowly. For every constant c > 0, \(1/\ln n\) is greater than \(1/n^c\) when n is sufficiently large. Thus, one cannot conclude T = O(n) with high probability under the polynomially small failure probability convention.

This example proves:

\[
\mathbb{E}[T(n)]=O(n)
\]

is not sufficient to deduce:

\[
\Pr(T(n)=O(n))\ge1-\frac{1}{n^c}
\]

for a positive constant c.

### 4.1. Converting an Expected Bound into a Probabilistic Bound by Raising the Threshold

Even without preserving the same order, we can still derive a weaker probabilistic bound using Markov's inequality. If:

\[
\mathbb{E}[T(n)]\le C f(n)
\]

then for a threshold \(a>0\):

\[
\Pr(T(n)\ge a)
\le\frac{\mathbb{E}[T(n)]}{a}
\]

Choosing:

\[
a=\frac{C f(n)}{\delta}
\]

we obtain:

\[
\Pr\left(T(n)\ge\frac{C f(n)}{\delta}\right)
\le\delta
\]

Equivalently, with probability at least \(1-\delta\):

\[
T(n)<\frac{C f(n)}{\delta}
\]

If we want failure probability at most \(n^{-c}\), we can choose \(\delta=n^{-c}\), in which case:

\[
T(n)=O(n^c f(n))
\]

with probability at least \(1-n^{-c}\), according to the Markov bound and suitable constants.

This threshold can be larger than the expected bound by a polynomial factor. Keeping the bound at the same order or adding only a logarithmic factor usually requires stronger information about the distribution.

## 5. Markov's Inequality

Markov's inequality is the basic tool for converting an expected bound into a probabilistic bound for non-negative random variables.

If X >= 0 and a > 0, then:

\[
\boxed{
\Pr(X\ge a)\le\frac{\mathbb{E}[X]}{a}
}
\]

The proof idea is very simple. On the event X >= a, the value of X is at least a. Therefore:

\[
X\ge a\cdot\mathbf{1}_{\{X\ge a\}}
\]

Taking expectations on both sides:

\[
\mathbb{E}[X]
\ge
a\Pr(X\ge a)
\]

Markov's inequality follows.

### 5.1. Application Example

Suppose:

\[
\mathbb{E}[T(n)]\le 20n
\]

We want to limit the probability that time exceeds 200n:

\[
\Pr(T(n)\ge200n)
\le
\frac{20n}{200n}
=0.1
\]

Thus the probability that running time reaches at least 200n is at most 10%. Equivalently, the probability that T(n) is less than 200n is at least 90%.

If we use a threshold of 2,000n:

\[
\Pr(T(n)\ge2000n)
\le\frac{20n}{2000n}=0.01
\]

We get an exceedance probability of at most 1%, yet must accept a threshold 100 times larger than the given expected bound.

### 5.2. Markov Does Not Require Independence

Markov only requires X to be non-negative and have finite expectation. It needs no independent trials, no full knowledge of the distribution, and no finite-variance assumption.

In return, the Markov bound can be loose. It uses only the expected value and thus cannot exploit concentration structure of the distribution.

### 5.3. When Is Markov Useful?

Markov is appropriate when:

- Only the expectation is known and no variance or distribution structure information is available yet.
- A simple, general probabilistic guarantee is desired.
- An average bound needs to be turned into a coarse threshold bound.
- One wants to prove a tail probability does not exceed a given value.

If variance, independence, or bounds on individual component variables are also known, tighter inequalities can be used.

## 6. Why Does a High-Probability Bound Not Automatically Give an Expected Bound?

The converse also fails to hold if rare cases with very large cost are not controlled.

Consider the random variable:

\[
X(n)=
\begin{cases}
1,& \text{with probability }1-1/n\\
n^3,& \text{with probability }1/n
\end{cases}
\]

We have:

\[
\Pr(X(n)\le1)=1-\frac1n
\]

Therefore, X <= 1 with high probability under the convention \(1-n^{-c}\) with c = 1.

Yet the expectation is:

\[
\begin{aligned}
\mathbb{E}[X(n)]
&=1\left(1-\frac1n\right)+n^3\frac1n\\
&=1-\frac1n+n^2\\
&=\Theta(n^2)
\end{aligned}
\]

Thus, X has an O(1) bound with high probability, yet its expectation is Θ(n²).

The probability piece of just 1/n looks small, yet the cost on that piece is as huge as n³. The product of probability and cost produces an n² contribution to the expectation.

### 6.1. When Can Expectation Be Derived from a Probabilistic Bound?

Suppose X is non-negative, X <= a with probability at least 1 - δ, and we always have X <= M. Then:

\[
\mathbb{E}[X]
\le a(1-\delta)+M\delta
\le a+\delta M
\]

If M is uncontrolled, the \(\delta M\) term can be huge. Therefore, a high-probability bound must be combined with an upper bound on the failure case or a full tail description to deduce a useful expectation.

Another way is integrating the tail function:

\[
\mathbb{E}[X]=\int_0^\infty\Pr(X>t)\,dt
\]

Knowing only the probability of exceeding a single threshold a gives just one point on the tail curve. To compute expectation, one must control the area beneath that entire curve.

## 7. Concentration Bounds: Stronger Than Markov with Added Assumptions

A high-probability bound is often proven using concentration inequalities. They show how unlikely a sum or function of many random variables is to deviate far from its expectation.

No single inequality works for every distribution. Each tool comes with its own assumptions.

### 7.1. Chebyshev's Inequality

If X has expectation \(\mu\) and finite variance \(\sigma^2\), then for every t > 0:

\[
\boxed{
\Pr(|X-\mu|\ge t)
\le\frac{\sigma^2}{t^2}
}
\]

Chebyshev controls deviation from expectation using variance. It does not require component variables to be independent, because the statement considers a single variable X that already has a variance.

If \(\sigma^2=O(n)\), choosing \(t=n^{2/3}\) gives:

\[
\Pr(|X-\mu|\ge n^{2/3})=O(n^{-1/3})
\]

This bound gives a large-deviation probability decreasing as a power of n, though the deviation width \(n^{2/3}\) may not be optimal.

### 7.2. Chernoff Bounds

Chernoff typically applies to sums of independent Bernoulli variables or variables satisfying appropriate dependence conditions.

Let:

\[
X=X_1+\cdots+X_n
\]

where the \(X_i\) are independent and take values 0 or 1. Set \(\mu=\mathbb{E}[X]\). For \(0<\varepsilon\le1\), one form of the Chernoff bound is:

\[
\Pr(|X-\mu|\ge\varepsilon\mu)
\le
2\exp\left(-\frac{\varepsilon^2\mu}{3}\right)
\]

When \(\mu=\Theta(n)\) and \(\varepsilon\) is a positive constant, the probability of a relative deviation of at least \(\varepsilon\) decreases exponentially in n.

Specifically, if X is the number of successes in n independent trials, each succeeding with probability 1/2, then:

\[
\mu=n/2
\]

For a fixed \(\varepsilon\) in (0,1], Chernoff gives:

\[
\Pr(|X-n/2|\ge\varepsilon n/2)
\le2\exp(-\varepsilon^2 n/6)
\]

This is a much stronger bound than one decreasing only as 1/n. For sufficiently large n, the failure probability is smaller than any fixed inverse polynomial.

### 7.3. Azuma and McDiarmid Inequalities

Some algorithms create step-by-step dependent quantities rather than sums of independent variables. When there is a martingale process with bounded step changes, Azuma's inequality can control the probability of deviating from expectation.

McDiarmid's inequality applies to functions of multiple independent variables when changing one input variable alters the function value by only a bounded amount.

These tools are useful when analyzing:

- Number of collisions of a hash structure.
- Number of sampled or selected elements.
- Size of a random cut.
- Cost of an algorithm with dependent steps where each step's impact is bounded.

One should not apply a concentration bound simply because the variable under consideration looks random. One must verify the exact independence, boundedness, variance, or martingale conditions of the theorem.

## 8. Union Bound and Simultaneous Guarantees

An algorithm or system may need multiple events to hold simultaneously. For example, n queries must all complete below a time threshold. If each query has a small failure probability, we need to control the probability that at least one query fails.

The **union bound** states:

\[
\Pr\left(\bigcup_{i=1}^{k}E_i\right)
\le
\sum_{i=1}^{k}\Pr(E_i)
\]

This theorem does not require the events to be independent.

If each event \(E_i\) has probability at most \(\delta/k\), then:

\[
\Pr(\text{at least one event fails})
\le\delta
\]

Thus, the probability that all k events succeed is at least \(1-\delta\).

### 8.1. Example with Multiple Queries

Suppose a system processes k queries. For each query i:

\[
\Pr(E_i)\le n^{-4}
\]

Where E_i is the event that query i exceeds the time limit. By the union bound:

\[
\Pr\left(\bigcup_{i=1}^{k}E_i\right)
\le kn^{-4}
\]

If k <= n, the probability that at least one query exceeds the threshold is at most:

\[
n^{-3}
\]

Therefore, with probability at least \(1-n^{-3}\), all queries fall within the stated limit.

### 8.2. Why Allocate a Probability Budget?

If k events must be guaranteed simultaneously with total failure probability at most δ, we can allocate a budget:

\[
\delta_1+\cdots+\delta_k\le\delta
\]

and prove:

\[
\Pr(E_i)\le\delta_i
\]

An equal split \(\delta_i=\delta/k\) is the simplest choice. In some systems, events differ in importance or proof cost, so the budget may be allocated unequally.

The union bound gives a general bound. If events are independent or have special structure, better bounds can be proven.

## 9. Combining Expectation and High Probability

In many analyses, we can prove both an expected bound and a high-probability bound. Each bound offers a different perspective on performance.

A report might state:

\[
\mathbb{E}[T(n)]=O(n\log n)
\]

and simultaneously:

\[
\Pr(T(n)\le Cn\log n)
\ge1-n^{-3}
\]

The first statement bounds the average. The second says most runs lie within the given threshold, with polynomially small failure probability.

If the high-probability bound has a larger threshold, for example \(O(n\log^2 n)\), that can still be useful when wanting a stable guarantee for individual runs.

### 9.1. Expected Bound Together with Markov

From an O(n log n) expectation, Markov can give:

\[
\Pr(T(n)\ge n^{1+c}\log n)\le O(n^{-c})
\]

for fixed c > 0 and suitable constants.

This is a bound with small failure probability, yet the threshold is much larger than n log n. If a threshold close to expectation is needed, more must be learned about the distribution of T.

### 9.2. Concentration Bounds Can Keep Thresholds Close to Expectation

If T is a sum of many independent variables and satisfies suitable conditions for Chernoff, we can prove:

\[
\Pr(T>(1+\varepsilon)\mathbb{E}[T])
\le e^{-\Omega(\mathbb{E}[T])}
\]

under the corresponding applicability conditions.

When expectation grows at least logarithmically in n, failure probability can decrease as an inverse polynomial or faster. In cases where expectation grows linearly, failure probability often decreases exponentially.

Concentration bounds do not automatically hold for every randomized running time. One must prove the time variable has structure matching the theorem used.

## 10. Distinguishing Time Guarantees and Correctness Guarantees

A randomized algorithm may use randomness for two purposes:

1. Choosing how to execute to improve running time.
2. Producing results with non-zero error probability.

These two purposes lead to different types of guarantees.

### 10.1. Las Vegas Algorithms

A Las Vegas algorithm always returns the correct result, while running time is a random variable.

We can prove:

\[
\Pr(\text{wrong output})=0
\]

and simultaneously:

\[
\mathbb{E}[T(n)]=O(f(n))
\]

A stronger analysis can add a high-probability bound for T(n). A correctness guarantee does not substitute for time analysis; both must be stated.

### 10.2. Monte Carlo Algorithms

A Monte Carlo algorithm has bounded or controlled running time, yet may give a wrong answer with small probability.

For example, a property-testing algorithm may run in O(f(n)) steps and have probability of giving a wrong answer at most \(n^{-3}\). This is a probabilistic bound for **output accuracy**, not necessarily a probabilistic bound for running time.

A complete statement may need both:

\[
\Pr(\text{correct output})\ge1-\delta_1(n)
\]

and:

\[
\Pr(T(n)\le C f(n))\ge1-\delta_2(n)
\]

If we want both properties to hold together, use the union bound:

\[
\Pr(\text{correct output and time within threshold})
\ge1-\delta_1(n)-\delta_2(n)
\]

One should not call the probability of answering correctly the probability of running fast; those are two separate events.

## 11. Examples in Randomized Algorithms

### 11.1. Random Pivot Selection in QuickSort

QuickSort selects a pivot and partitions the array into elements smaller and larger than the pivot. If the pivot is chosen randomly, the sizes of the two parts can vary across runs.

For every fixed input, the expected number of comparisons of a standard randomized QuickSort variant is O(n log n). This conclusion takes expectation over random pivot selection.

To obtain a high-probability bound, we additionally need to prove that the number of comparisons exceeding a threshold like Cn log n is rare. Knowing only O(n log n) expectation is not enough to immediately conclude that the probability of exceeding that threshold is a small inverse polynomial. Appropriate tail analysis or concentration bounds provide a stronger guarantee.

### 11.2. Randomized Hashing

Suppose a hash function is chosen randomly from a hash family. The number of collisions or chain length in a hash table becomes a random quantity.

The expected number of elements in one bucket may be small, yet that does not automatically guarantee every bucket is small with high probability. To guarantee all buckets simultaneously, we typically need:

- A tail bound for the number of elements in a single bucket.
- A union bound over the number of buckets.
- Exact assumptions on the hash family and degree of independence.

An expected bound for one bucket and a high-probability bound for the largest bucket are two different goals.

### 11.3. Sampling

Suppose independent samples are drawn to estimate the proportion p of a property. The average number of successful samples is \(\mu=mp\), where m is the number of samples.

Expectation gives the average number of successes. If we need to ensure the estimate lies close to p with high probability, we need a concentration bound for sums of Bernoulli variables, such as Chernoff or Hoeffding.

To achieve error probability smaller than δ, sample size m usually must grow as log(1/δ) alongside accuracy parameters. Knowing only the expected number of successes is insufficient to claim the estimation error is small.

## 12. Choosing the Appropriate Guarantee Type

No single guarantee type is best for all goals. One must choose according to the question to be answered and acceptable risk level.

| Goal | Guarantee to focus on |
|---|---|
| Average performance over many runs | Expected bound |
| Bound the majority of runs | High-probability bound |
| No run exceeds threshold | Deterministic worst-case bound |
| Accuracy of randomized output | Error probability |
| Multiple queries all meet SLA | Simultaneous probability bound and union bound |
| Analyze data from a specific distribution | Expectation or probability under that distribution |

In real systems, a low expected bound can suit long-term throughput. Yet if responses within strict deadlines are required for individual requests, high percentiles or high-probability bounds are usually more important.

### 12.1. Percentiles and SLAs

The 99th percentile of response time is a threshold that at least 99% of requests finish without exceeding. It provides information about the majority of requests and is close to expressing high probability at a fixed probability level.

However, “99%” is a fixed probability, not necessarily increasing with n. If theory requires success probability at least \(1-n^{-c}\), we have a guarantee scaling with input size. Both types of thresholds can serve different purposes.

A good operational report should state:

- Mean or expectation.
- Key percentiles such as p95, p99.
- Threshold exceedance rate.
- Input scope and measurement environment.
- Sampling method and repetition count.

### 12.2. Worst-Case Guarantees Still Have Their Own Role

High-probability bounds permit a small failure probability. In some safety-critical or hard real-time systems, even a very small probability may be unacceptable. In those cases, a worst-case bound or deterministic resource-limiting mechanism is needed.

An expected bound also does not replace a worst-case bound. An algorithm can have good expectation yet still have certain inputs or sequences of random choices causing very large running time.

## 13. Workflow for Proving a High-Probability Bound

When needing to prove an algorithm runs below a threshold with high probability, follow this sequence:

1. **Identify the random quantity:** time, number of comparisons, number of collisions, memory, or output error.
2. **Identify the probability space:** algorithm randomness, input randomness, or both.
3. **State the success event:** for example, \(T(n)\le C f(n)\).
4. **State the target failure probability:** \(\delta(n)\), such as \(n^{-3}\) or \(e^{-\alpha n}\).
5. **Compute expectation and auxiliary information:** variance, independence, bounds on individual variables, or martingale conditions.
6. **Choose an appropriate inequality:** Markov if only expectation is known; Chebyshev if variance is known; Chernoff or another concentration tool if suitable structure exists.
7. **If multiple events must hold together, use the union bound** and allocate the failure budget.
8. **Verify theorem assumptions** before applying them.
9. **State the result with full threshold, constants, and probability**, and state the input domain to which the guarantee applies.

A good proof does not just write “with high probability”. It must tell over which random variable probability is taken, how failure probability decreases, and what the concrete resource threshold is.

## 14. Common Pitfalls

1. **Equating expectation with a typical run.** The mean can be affected by rare but very expensive cases.
2. **Directly deducing a high-probability bound of the same order from expectation.** Markov typically scales the threshold by \(1/\delta\).
3. **Ignoring distribution tails.** Small probability times huge cost can still contribute heavily to expectation.
4. **Assuming a high-probability bound always implies an expected bound.** Cost in the failure event must be controlled.
5. **Not stating the probability space.** Expectation over inputs and expectation over the algorithm's random choices are two different statements.
6. **Confusing correctness probability with fast-execution probability.** A Monte Carlo algorithm may have small error probability; that says nothing by itself about running time.
7. **Using Chernoff without checking independence or related assumptions.** Each concentration inequality has specific applicability conditions.
8. **Forgetting the union bound when multiple events exist.** Individual guarantees do not automatically form a simultaneous guarantee with the same probability.
9. **Not quantifying failure probability.** “Very rare” is no substitute for a function \(\delta(n)\).
10. **Equating a high-probability bound with a worst-case bound.** A bound with positive failure probability still permits cases exceeding the threshold.

## 15. Self-Check Exercises

### Exercise 1: Computing Expectation

An algorithm needs 20 steps with probability 0.7 and 100 steps with probability 0.3. Compute the expected number of steps.

**Answer:**

\[
\mathbb{E}[T]=20\cdot0.7+100\cdot0.3=44
\]

The expectation is 44 steps. This does not mean every run needs exactly 44 steps.

### Exercise 2: Applying Markov

A non-negative random variable T has expectation at most 50. Use Markov to bound the probability T >= 500.

**Answer:**

\[
\Pr(T\ge500)
\le\frac{\mathbb{E}[T]}{500}
\le\frac{50}{500}=0.1
\]

The probability of exceeding or equaling 500 is at most 10%.

### Exercise 3: Changing the Probability Level

Given \(\mathbb{E}[T(n)]\le 8n\). Use Markov to find a threshold guaranteeing failure probability at most \(1/n^2\).

**Answer:**

Choose threshold:

\[
a=\frac{8n}{1/n^2}=8n^3
\]

Then:

\[
\Pr(T(n)\ge8n^3)\le\frac{1}{n^2}
\]

Therefore T(n) < 8n³ with probability at least \(1-1/n^2\).

### Exercise 4: O(n) Expectation Yet No O(n) High-Probability Bound

Let T(n) equal \(\lceil n\ln n\rceil\) with probability \(1/\ln n\), and equal 0 in remaining cases. Compute the expectation and the probability T(n) > Cn for fixed C.

**Answer:**

\[
\mathbb{E}[T(n)]
=
\frac{\lceil n\ln n\rceil}{\ln n}
=O(n)
\]

When n is large enough that \(\ln n>C\):

\[
\Pr(T(n)>Cn)=\frac1{\ln n}
\]

The failure probability decreases slower than every \(n^{-c}\) for c > 0. Therefore, the O(n) expected bound does not guarantee an O(n) bound with high probability under the polynomially small failure probability convention.

### Exercise 5: High-Probability Bound Yet Large Expectation

Let X(n) equal 1 with probability \(1-1/n\), and equal n³ with probability 1/n. Determine the high-probability bound and the expectation.

**Answer:**

\[
\Pr(X(n)\le1)=1-\frac1n
\]

Yet:

\[
\mathbb{E}[X(n)]
=1-\frac1n+n^2
=\Theta(n^2)
\]

Thus X has an O(1) bound with high probability, yet its expectation is not O(1).

### Exercise 6: Using the Union Bound

There are 100 events, each with failure probability at most 0.0001. Use the union bound to bound the probability that at least one event fails.

**Answer:**

\[
\Pr(\text{at least one failure})
\le100\cdot0.0001=0.01
\]

The probability of at least one failure is at most 1%, so the probability that all events succeed is at least 99%.

### Exercise 7: Choosing the Right Tool

A quantity X is the sum of n independent Bernoulli variables. One needs to prove X is close to its expectation with very high probability. Which tool should be considered?

**Answer:**

Chernoff's inequality can be used because X is a sum of independent Bernoulli variables. One needs to determine the expectation \(\mu\), relative deviation \(\varepsilon\), and check the conditions of the applied bound form. If only expectation is known without independence or distribution information, Markov is a more general choice though usually looser.

## 16. Conclusion on the Two Types of Guarantees

An expected bound describes the average of a resource over a defined probability space. A high-probability bound describes a resource threshold that the majority of runs do not exceed, along with a quantified failure probability.

Markov allows converting an expected bound into a probabilistic bound, yet typically requires raising the threshold by the inverse of the failure probability. Keeping thresholds close to expectation requires exploiting further distribution structure via Chebyshev, Chernoff, Azuma, McDiarmid, or other suitable tools. In the reverse direction, a high-probability bound is insufficient to deduce expectation if costs in rare cases are unbounded.

When reading or presenting an algorithm guarantee, clearly state the measured quantity, probability space, input scope, resource threshold, and failure probability. Distinguishing these factors helps accurately assess an algorithm's reliability and choose guarantees matching operational requirements.
