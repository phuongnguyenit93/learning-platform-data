# Trading guarantee strength via repetition counts or internal parameters

A randomized algorithm typically comes with an initial guarantee, such as answering correctly with probability at least \(2/3\), failing with probability at most \(1/3\), or an estimate deviating beyond threshold \(\varepsilon\) with probability at most \(\delta\). In many applications, that guarantee is not yet small enough. We want to reduce the error probability to \(10^{-6}\), \(n^{-5}\), or another threshold required by the application.

A common technique is **amplification**: running the algorithm multiple times with independent random choices and then combining the results, or increasing an internal parameter such as the number of samples, trial rounds, or checks. If each run has a sufficiently large success probability and the runs have an appropriate independence relationship, the probability that all runs fail can decay exponentially in the number of repetitions.

Increasing the repetition count usually increases running time and computational work. Increasing the number of samples can increase memory, I/O, or data-transfer cost. Therefore, one must translate the probability requirement into a specific parameter value, prove the error bound after changing the parameter, and compute the corresponding cost.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Probabilistic Bounds** chapter and focuses on how to trade guarantee strength using repetition counts or internal parameters.

After this lesson, you can:

- Identify the initial error probability and the target error level.
- Amplify a Monte Carlo algorithm using multiple independent runs.
- Use majority voting to reduce two-sided error when each run has correctness probability greater than one half.
- Combine with OR or AND appropriately for algorithms with one-sided error.
- Compute the number of repetitions needed to achieve error probability \(\delta\).
- Increase the number of samples or internal parameters based on Hoeffding and Chernoff bounds.
- Distinguish independence needed for amplification from independence not needed for the union bound.
- Allocate error budgets across multiple queries or multiple steps.
- Analyze sequential, parallel, memory, and I/O costs after amplification.
- Present the new guarantee level accurately together with its assumptions.

## 1. Initial guarantee and target

Suppose a randomized algorithm A takes a fixed input x and returns an answer. The internal random choices of the algorithm are denoted by R.

If A is a Monte Carlo algorithm, it may have a nonzero probability of returning a wrong answer. We assume it has been proved that:

\[
\Pr_R[A(x;R)\text{ is wrong}]\leq\varepsilon
\]

for every valid input x. Here \(\varepsilon\) is an upper bound on the error probability of a single run.

We want to construct a new algorithm A' such that:

\[
\Pr[A'(x)\text{ is wrong}]\leq\delta
\]

where \(\delta\) is the target error level and is usually smaller than \(\varepsilon\).

For example:

- One run has error probability at most \(1/3\).
- The application requires error probability at most \(10^{-6}\).
- We need to determine the number of independent runs and the rule for combining results to reach the target.

### 1.1. Error probability and reliability

If an algorithm has error probability at most \(\delta\), we can say the reliability of the result is at least:

\[
1-\delta
\]

Two phrasings must be distinguished:

- Error probability is at most \(\delta\).
- Correctness probability is at least \(1-\delta\).

These are equivalent ways of writing when the algorithm always returns an answer in the output domain and "right" and "wrong" cover all possibilities.

If the algorithm can return an undefined status or refuse to answer, one must specify whether that status counts as an error, a failure, or a separate outcome. One should not arbitrarily drop this status from the denominator when computing probability.

### 1.2. Which inputs must the guarantee apply to?

An amplification bound usually needs the form:

\[
\forall x,\quad
\Pr_R[A(x;R)\text{ is wrong}]\leq\varepsilon
\]

That is, the bound holds for each fixed input x. If only the average error probability over an input distribution D is known, the amplified result is also only guaranteed under that distribution model, unless there is an additional per-input proof.

When choosing parameters, preserve the scope of the original theorem. Do not turn an average guarantee over data into a guarantee for all data merely by running the algorithm multiple times.

## 2. Amplification via independent repetition

Suppose one run of A has failure probability at most \(\varepsilon\), with:

\[
0\leq\varepsilon<1
\]

Run A independently r times on the same input x, using independent random-bit sequences:

\[
A_1(x),A_2(x),\ldots,A_r(x)
\]

If the algorithm has one-sided error or a clear success condition, we can combine results using an appropriate rule. The simplest case is when each run can tell whether it succeeded or failed.

### 2.1. Needing only one success

Suppose one run succeeds with probability at least p, where \(0<p<1\). Run independently r times and succeed if there is at least one success. If \(p=1\), one trial is already enough.

The probability that all r runs fail does not exceed:

\[
(1-p)^r
\]

Therefore:

\[
\boxed{
\Pr(\text{no successful run})
\leq(1-p)^r
}
\]

To keep the failure probability at most \(\delta\), require:

\[
(1-p)^r\leq\delta
\]

Taking logarithms:

\[
r\ln(1-p)\leq\ln\delta
\]

Because \(\ln(1-p)<0\), dividing both sides flips the inequality:

\[
r\geq
\frac{\ln\delta}{\ln(1-p)}
=
\frac{\ln(1/\delta)}{-\ln(1-p)}
\]

Thus one can choose:

\[
\boxed{
r=
\left\lceil
\frac{\ln(1/\delta)}{-\ln(1-p)}
\right\rceil
}
\]

If p is a positive constant, the number of repetitions is:

\[
r=O(\log(1/\delta))
\]

This is amplification via the failure probability of a success-detectable trial.

### 2.2. Example with success probability one half

Suppose each trial succeeds with probability at least \(p=1/2\). We want the probability of no successful run to be at most \(1/1000\).

We need:

\[
\left(\frac12\right)^r\leq\frac1{1000}
\]

Since \(2^{10}=1024\), choosing r = 10 suffices:

\[
2^{-10}=\frac1{1024}<\frac1{1000}
\]

If a tighter requirement is given, increase r logarithmically in the inverse target probability.

### 2.3. Early stopping upon success

If the algorithm recognizes a successful outcome and trials are independent, it can stop as soon as the first success is encountered. With a cap of at most r trials, the probability of no success still does not exceed \((1-p)^r\).

If each trial succeeds with probability exactly p and costs c, an unbounded number of trials follows a geometric distribution with expectation \(1/p\). With cap r, the actual number of trials is \(\min(G,r)\), where G is the count until the first success.

Early stopping can reduce average cost, yet the worst-case time bound remains r runs. If one run costs at most T, the work bound is O(rT).

## 3. Amplifying Monte Carlo algorithms by majority vote

Not every Monte Carlo algorithm can tell whether a single run succeeded or failed. Many algorithms always return YES or NO, yet sometimes the answer is wrong.

For a decision problem, suppose a single run answers correctly with probability at least:

\[
\Pr(\text{correct})\geq\frac12+\gamma
\]

where \(\gamma>0\) is the advantage over one half. We run independently r times and answer by majority vote.

Choose odd r so there is no tie. If r is even, a tie-breaking rule must be specified and included in the analysis.

### 3.1. Indicator variables for each run

Set:

\[
X_i=
\begin{cases}
1,&\text{if run }i\text{ answers correctly}\\
0,&\text{if run }i\text{ answers wrongly}
\end{cases}
\]

The number of correct runs is:

\[
S=\sum_{i=1}^{r}X_i
\]

If each run is independent and the probability of being correct is at least \(1/2+\gamma\), then:

\[
\mathbb{E}[S]\geq
r\left(\frac12+\gamma\right)
\]

The majority is wrong when the number of correct answers does not exceed one half:

\[
S\leq\frac r2
\]

This is the event that the total number of correct answers falls below the expectation by at least an amount proportional to r.

### 3.2. Using Hoeffding's inequality

For independent indicator variables bounded in [0,1], Hoeffding's inequality gives:

\[
\Pr\left(
S-\mathbb{E}[S]\leq-r\gamma
\right)
\leq e^{-2r\gamma^2}
\]

Because the wrong-majority event lies inside this tail, we have:

\[
\boxed{
\Pr(\text{majority is wrong})
\leq e^{-2r\gamma^2}
}
\]

If each run has error probability at most \(\varepsilon<1/2\), we can set:

\[
\gamma=\frac12-\varepsilon
\]

and obtain:

\[
\boxed{
\Pr(\text{majority is wrong})
\leq
e^{-2r(1/2-\varepsilon)^2}
}
\]

To keep the error probability at most \(\delta\), choose:

\[
\boxed{
r\geq
\frac{\ln(1/\delta)}
{2(1/2-\varepsilon)^2}
}
\]

Then round up to the nearest odd integer.

### 3.3. Order of the repetition count

If \(\varepsilon\) is a constant strictly less than \(1/2\), then the bias \(\gamma=1/2-\varepsilon\) is a positive constant. Then:

\[
r=O(\log(1/\delta))
\]

If the bias \(\gamma\) is very small, the number of repetitions grows as \(1/\gamma^2\):

\[
r=O\left(\frac{\log(1/\delta)}{\gamma^2}\right)
\]

Therefore, not only the initial error probability, but also the distance of the correctness probability from 1/2 determines the cost of amplification.

### 3.4. Example with initial error one third

Suppose:

\[
\varepsilon=\frac13
\]

Then:

\[
\gamma=\frac12-\frac13=\frac16
\]

The Hoeffding bound becomes:

\[
\Pr(\text{majority is wrong})
\leq e^{-r/18}
\]

To keep error probability at most \(\delta\), it suffices to choose:

\[
r\geq18\ln(1/\delta)
\]

This is a sufficient bound, not necessarily the smallest repetition count. If sharper parameters are needed, one can compute the binomial tail sum.

### 3.5. Exact binomial bound

If each independent run has error probability exactly \(\varepsilon\), the number of wrong runs Y follows a binomial distribution:

\[
Y\sim\operatorname{Binomial}(r,\varepsilon)
\]

For odd r, the majority is wrong when:

\[
Y\geq\frac{r+1}{2}
\]

The exact error probability is:

\[
\Pr(\text{majority is wrong})
=
\sum_{j=(r+1)/2}^{r}
\binom rj
\varepsilon^j(1-\varepsilon)^{r-j}
\]

One can use this formula to compute the smallest repetition count for a specific pair \((\varepsilon,\delta)\). Hoeffding's bound is usually more convenient for proving asymptotic order.

## 4. Why is independence important?

Majority amplification relies on the runs producing independent indicator variables, or at least satisfying a probabilistic condition strong enough to apply a tail inequality.

If the same algorithm is run multiple times using the exact same seed, the runs may repeat the exact same sequence of decisions. Then, if the first run is wrong, all runs are wrong; the repetition count does not reduce the error probability.

### 4.1. Example of complete dependence

Suppose an algorithm has error probability \(1/3\). We run it three times, but all three runs share the same random-bit string.

If that string produces a wrong output, all three outputs are wrong. The probability of a wrong majority remains \(1/3\), not decreasing according to the binomial formula.

### 4.2. Using independent seeds

One implementation approach is generating an independent seed for each run, or using a generator with a stream-splitting mechanism designed to produce independent sequences under the chosen model.

Merely changing the seed via an arbitrary rule does not automatically prove independence. In theoretical analysis, state the assumption on random bits; in implementation, choose an appropriate generator and stream-splitting method.

### 4.3. Conditional independence

Some algorithms run trials within the same process and previous state affects later trials. Then outcomes cannot be assumed independent by default.

One can still prove a bound using conditional probability: if at each trial, regardless of prior history, the probability of success remains at least p, then the probability of r consecutive failures does not exceed \((1-p)^r\).

This is a sufficient condition different from full independence. It must be proved from the algorithm's mechanism.

## 5. Amplifying one-sided error using OR or AND

For a Monte Carlo algorithm with one-sided error, combining results by majority vote is usually unnecessary. One can use OR or AND to preserve the always-correct side and reduce error probability on the other side.

Consider a decision problem whose true answer is YES or NO.

### 5.1. Might miss YES answers (false-negative error)

Suppose algorithm A has the property:

- If the true answer is NO, A always returns NO.
- If the true answer is YES, A returns YES with probability at least \(1-\varepsilon\), but may wrongly return NO with probability at most \(\varepsilon\).

This is a false-negative error; there are no false-positive errors.

Run independently r times and return YES if **at least one run** returns YES. Only return NO if all r runs return NO.

- When the true answer is NO, every run returns NO, so the combined result is always right.
- When the true answer is YES, the combined result is wrong only when all r runs miss YES.

Because the runs are independent:

\[
\Pr(\text{wrong result}\mid YES)
\leq\varepsilon^r
\]

Therefore the error probability after amplification does not exceed:

\[
\boxed{\varepsilon^r}
\]

### 5.2. Might produce false YES answers (false-positive error)

Suppose algorithm A has the property:

- If the true answer is YES, A always returns YES.
- If the true answer is NO, A returns NO with probability at least \(1-\varepsilon\), but may wrongly return YES with probability at most \(\varepsilon\).

This is a false-positive error; there are no false-negative errors.

Run independently r times and return YES only if **all runs** return YES. If at least one run returns NO, return NO.

- When the true answer is YES, every run returns YES, so the combined result is always right.
- When the true answer is NO, the combined result is wrong only when all r runs wrongly return YES.

Therefore:

\[
\Pr(\text{wrong result}\mid NO)
\leq\varepsilon^r
\]

### 5.3. Table for choosing the combination operator

| Side that can err | Combination operator | When to return YES? | Error probability after r runs |
|---|---|---|---|
| Can miss YES, cannot produce false YES | OR | At least one run is YES | \(\varepsilon^r\) |
| Can produce false YES, cannot miss YES | AND | All runs are YES | \(\varepsilon^r\) |

The crucial point is to identify accurately which side can err before choosing OR or AND. Using the wrong combination operator can destroy the one-sided guarantee.

### 5.4. Choosing the repetition count

To achieve:

\[
\varepsilon^r\leq\delta
\]

with \(0<\varepsilon<1\), choose:

\[
\boxed{
r\geq\frac{\ln(1/\delta)}{\ln(1/\varepsilon)}
}
\]

The repetition count remains O(log(1/δ)) when ε is a constant less than 1.

## 6. Increasing an internal parameter instead of re-running the whole algorithm

It is not always necessary to re-run the entire algorithm. Many algorithms have a parameter k controlling the number of samples, verification rounds, trials, or size of the random set used.

Suppose algorithm A(k) has error bound:

\[
\Pr(A(k)\text{ is wrong})\leq f(k)
\]

where f(k) decreases as k increases. To achieve error level δ, solve the inequality:

\[
f(k)\leq\delta
\]

then choose the smallest k satisfying the condition, if the goal is to reduce cost.

### 6.1. Example of exponentially decaying error bound

Suppose:

\[
\Pr(A(k)\text{ is wrong})\leq a^k
\]

with \(0<a<1\). We need:

\[
a^k\leq\delta
\]

It follows that:

\[
k\geq\frac{\ln(1/\delta)}{\ln(1/a)}
\]

Therefore:

\[
k=O(\log(1/\delta))
\]

If the cost per unit of k is O(1), time increases as O(log(1/δ)). If the cost per step is g(n), total time may be O(g(n) log(1/δ)).

### 6.2. Example of sample count in probability estimation

Suppose we need to estimate the probability p of an event by taking m independent Bernoulli samples:

\[
X_1,X_2,\ldots,X_m
\]

Each \(X_i\) equals 1 if the event occurs and 0 otherwise. The sample-mean estimator is:

\[
\hat p=\frac1m\sum_{i=1}^{m}X_i
\]

We have \(\mathbb{E}[\hat p]=p\). Hoeffding's inequality gives:

\[
\Pr(|\hat p-p|\geq\alpha)
\leq2e^{-2m\alpha^2}
\]

To keep absolute error at most \(\alpha\) with probability at least \(1-\delta\), set:

\[
2e^{-2m\alpha^2}\leq\delta
\]

Taking logarithms:

\[
m\geq
\frac{\ln(2/\delta)}{2\alpha^2}
\]

Thus one can choose:

\[
\boxed{
m=
\left\lceil
\frac{\ln(2/\delta)}{2\alpha^2}
\right\rceil
}
\]

The sample count grows as \(1/\alpha^2\) when higher accuracy is needed and grows as \(\log(1/\delta)\) when higher confidence is needed.

### 6.3. Parameter calculation example

Suppose we want absolute error at most 0.05 with probability at least 0.99. Then:

\[
\alpha=0.05,\qquad\delta=0.01
\]

A sufficient bound is:

\[
m\geq
\frac{\ln(200)}{2(0.05)^2}
\]

Since \(\ln(200)\) is approximately 5.30 and \(2(0.05)^2=0.005\), we need roughly:

\[
m\geq1060
\]

Round up to an appropriate integer. This is a sufficient bound from Hoeffding, not necessarily the optimal sample count for every distribution.

### 6.4. Chernoff bound for relative error

Hoeffding is convenient when absolute error is needed. If probability p is small and the application cares about relative error compared to p, the Chernoff bound usually gives a more natural way to choose sample count.

Let:

\[
S=\sum_{i=1}^{m}X_i,\qquad \mu=\mathbb{E}[S]=mp
\]

For independent Bernoulli variables and \(0<\eta\leq1\), one form of the Chernoff bound is:

\[
\Pr(|S-\mu|\geq\eta\mu)
\leq2e^{-\mu\eta^2/3}
\]

Since \(\hat p=S/m\), the event above is equivalent to relative error \(|\hat p-p|\geq\eta p\). To keep this probability at most \(\delta\), it suffices to choose:

\[
2e^{-mp\eta^2/3}\leq\delta
\]

or:

\[
\boxed{
m\geq\frac{3\ln(2/\delta)}{p\eta^2}
}
\]

This condition shows that when p is small, more samples are needed to observe enough occurrences of the rare event. Hoeffding and Chernoff apply to different objectives: absolute error and relative error. Choose the bound matching the quantity required by the application.

## 7. Choosing between repetition and increasing a parameter

Both approaches can yield the same form of probability bound, yet their costs and implementation structures differ.

**Repeating the entire algorithm** is suitable when:

- A single run already has a clear error bound.
- State can be reinitialized.
- Runs can use independent random bits.
- Results from multiple runs have a valid combination rule.

**Increasing an internal parameter** is suitable when:

- The algorithm already has an error bound in terms of sample count or rounds.
- Increasing the parameter is cheaper than restarting the whole algorithm.
- Internal steps share data or can accumulate information.
- Direct control over accuracy and confidence is desired.

### 7.1. Cost comparison example

Suppose one run of the algorithm takes O(n) time and has error probability at most 1/3.

If run independently r times and taking the majority, sequential time is:

\[
O(rn)
\]

With r = O(log(1/δ)), we have:

\[
O(n\log(1/\delta))
\]

If the algorithm has a parameter k achieving error bound \(e^{-ck}\) in time O(nk), choosing k = O(log(1/δ)) also gives the same time order.

However, if increasing k only increases the number of samples at O(1) cost per sample and the estimate can be updated online, memory may only need O(1) beyond statistical state.

### 7.2. Not every parameter reduces error when increased

A parameter is only useful for amplification when we have a theorem proving the error bound decreases with the parameter. Increasing the number of loop iterations can increase the chance of success, yet can also increase accumulated error if each iteration adds an opportunity to err.

One must identify the exact failure event and prove the function f(k) before choosing k.

## 8. Allocating error budgets across multiple queries

An algorithm may be called multiple times within the same application. If each call has error probability δ, one cannot conclude that the probability the entire system has at least one error is also only δ.

Suppose there are N queries and event \(E_i\) is that query i answers wrongly. The union bound gives:

\[
\Pr\left(\bigcup_{i=1}^{N}E_i\right)
\leq\sum_{i=1}^{N}\Pr(E_i)
\]

If each query has error probability at most δ_i:

\[
\Pr(\text{at least one error})
\leq\sum_{i=1}^{N}\delta_i
\]

To keep the total error probability at most δ, one can allocate:

\[
\sum_{i=1}^{N}\delta_i\leq\delta
\]

### 8.1. Uniform allocation

A simple method is to set:

\[
\delta_i=\frac{\delta}{N}
\]

Then:

\[
\Pr(\text{at least one error})\leq\delta
\]

If each query needs O(log(1/δ_i)) repetitions, the number of repetitions per query is:

\[
O(\log(N/\delta))
\]

### 8.2. Non-uniform allocation

If queries have different importance or cost, different δ_i can be chosen, provided the sum does not exceed δ.

For example, an important query can receive a smaller error budget, though that may increase the repetition count and time of that query.

Optimizing the allocation is a trade-off between cost and risk. Allocation should not be arbitrary if the application has an overall guarantee requirement.

### 8.3. Events do not need to be independent to use the union bound

The union bound does not require the events E_i to be independent. This differs from majority amplification or the product of failure probabilities across trials.

- To multiply failure probabilities across multiple repetitions, independence or an appropriate conditional probability bound is needed.
- To add error probabilities across multiple queries via the union bound, independence is not needed.

## 9. Multiple stages in an algorithm

An algorithm can consist of multiple randomized components: sampling, candidate selection, testing, and verification. If each component can cause an error, the error budget must be allocated across the entire pipeline.

Suppose the error events are E1,...,Em. We have:

\[
\Pr(\text{at least one stage fails})
\leq\sum_{i=1}^{m}\Pr(E_i)
\]

If bounds \(\delta_i\) are chosen so the sum does not exceed δ, the error probability of the entire algorithm does not exceed δ.

### 9.1. Component bounds may depend on size

A stage may need higher reliability because it processes many elements or is called many times. In that case, the error budget should depend on the call count.

For example, if a check step is called n times and each call has maximum error \(\delta/n\), the union bound gives a total bound of at most δ.

### 9.2. Combining with loops

If the algorithm repeats a trial until a condition is met, distinguish:

- Probability of failing to find a candidate after r rounds.
- Probability that an accepted candidate is wrong.
- Probability that the entire algorithm exceeds a time limit.

These are different events. A separate probability budget may be needed for each type.

### 9.3. Errors in early stopping

If the algorithm stops immediately when a randomized check reports success, one must prove that the check cannot wrongly accept, or that the false-acceptance probability has been included in the error budget.

Early stopping can reduce time, yet does not automatically preserve correctness if the acceptance condition has not been verified.

## 10. Majority amplification: numerical example

Suppose each independent run answers correctly with probability at least 2/3. We take the majority across r runs, with r odd.

We have:

\[
\gamma=\frac23-\frac12=\frac16
\]

By Hoeffding:

\[
\Pr(\text{majority is wrong})\leq e^{-r/18}
\]

To keep error at most \(10^{-6}\):

\[
e^{-r/18}\leq10^{-6}
\]

It follows that:

\[
r\geq18\ln(10^6)
\]

Since \(\ln(10^6)=6\ln10\) is approximately 13.82, we need:

\[
r\geq248.7
\]

Choosing an odd integer at least equal to this bound, such as r = 249, is sufficient by Hoeffding's bound.

This bound can be conservative. If the smallest repetition count is needed, compute the binomial tail sum:

\[
\sum_{j=(r+1)/2}^{r}
\binom rj
\left(\frac13\right)^j
\left(\frac23\right)^{r-j}
\]

and find the smallest r making the sum at most \(10^{-6}\).

### 10.1. Interpreting the result

One should not interpret "249 runs make the error probability equal to \(10^{-6}\)." The right conclusion is that the proved bound guarantees the error probability **does not exceed** the target level.

A probability bound is a guarantee over the distribution of random bits under the independence assumption, not a prediction that every empirical dataset will observe that exact error rate.

## 11. Impact on time, memory, and I/O

Amplification improves probability, yet costs additional resources.

Suppose a single run has:

- Maximum time T(n).
- Memory M(n).
- Input data size n.
- Output or result-state size B(n).

### 11.1. Sequential execution

If r copies are run sequentially, the worst-case time bound is:

\[
O(rT(n))
\]

If each copy uses memory M(n) and releases it before the next run, memory may remain O(M(n)) aside from storing the aggregated result.

If all r results must be kept to take the majority, memory can grow to O(rB(n)). This can be reduced by counting votes online if outputs belong to a small domain.

### 11.2. Parallel execution

If r processors are available and runs are independent, ideal parallel time can be near T(n), plus startup and result-aggregation overhead.

However:

- Total work remains O(rT(n)).
- Total memory may be O(rM(n)).
- r independent streams of random bits are required.
- Practical speedup is limited by core count, memory bandwidth, and coordination overhead.

Reducing wall-clock time does not reduce total computational work.

### 11.3. I/O and large data

If each repetition re-reads the entire dataset from disk, I/O cost can grow nearly linearly with r. Data can be kept in memory and reused if the algorithm does not mutate the input state.

If runs produce large outputs, one must account for the cost of writing and transmitting all results. For majority over YES/NO answers, only two counters need to be kept rather than storing the entire history.

### 11.4. Increasing sample count

For mean estimation, increasing by m samples usually increases sampling time by O(m). If processed online, only the sum and sample count need to be stored, so auxiliary memory is O(1). If every sample must be kept for reanalysis, memory is O(m).

Increasing confidence by adding samples is not free; the sample count must be included in the final complexity.

## 12. When does amplification fail to improve guarantees?

Several commonly overlooked conditions can prevent amplification from working as expected.

### 12.1. Correctness probability does not exceed one half

If a single run has correctness probability equal to 1/2 with no extra information, the majority of independent runs creates no bias toward the right answer. Hoeffding's bound with \(\gamma=0\) does not decrease with r.

To use majority voting, there must be a positive bias:

\[
\Pr(\text{correct})\geq\frac12+\gamma
\]

with \(\gamma>0\).

### 12.2. Dependent runs

If runs share the same random bits or are strongly correlated, the error probability does not necessarily decay exponentially.

One must prove independence or a conditional probability condition sufficient to control consecutive failures.

### 12.3. Combination rule does not preserve the answer

If the algorithm returns a complex structure instead of YES/NO, "taking the majority" may have no clear meaning. One needs a check or combiner capable of identifying which result is supported and proving it correct.

One must not take a field-by-field majority of a structure and assume the combined structure is valid.

### 12.4. Non-uniform initial error bound

If the error bound holds only on average over an input distribution, some inputs can have higher error probabilities. Independent repetition still amplifies the average error probability over that distribution, yet does not create a uniform guarantee for every individual input.

### 12.5. Uncontrolled per-run cost

If a single run can take infinite expected time, running r times does not automatically produce finite expected time. Amplifying correctness probability and amplifying time guarantees are two issues that require separate analysis.

## 13. Choosing parameters according to application requirements

An application usually has three parameters:

- Maximum error level or failure probability δ.
- Required accuracy, such as absolute error α.
- Time, memory, or query-count budget.

These requirements must be translated into internal parameters.

### 13.1. Decision problem with two-sided error

If each run errs with probability at most \(\varepsilon<1/2\), use majority voting and choose:

\[
r\geq
\frac{\ln(1/\delta)}
{2(1/2-\varepsilon)^2}
\]

Round up to an odd integer. Sequential time grows with r.

### 13.2. Problem with one-sided error

If a single run can err with probability \(\varepsilon\) in only one direction and there is an OR/AND operation preserving the always-correct side, choose:

\[
r\geq
\frac{\ln(1/\delta)}{\ln(1/\varepsilon)}
\]

### 13.3. Mean estimation

If absolute error α and error probability δ are needed, by Hoeffding one can choose:

\[
m\geq
\frac{\ln(2/\delta)}{2\alpha^2}
\]

### 13.4. Multiple queries

If there are N queries and we want the system-wide error probability not to exceed δ, we can set each query's budget to \(\delta/N\). Then replace δ in the amplification formula with \(\delta/N\).

### 13.5. Time constraints

If the required repetition count exceeds the time budget, consider:

- Using a base algorithm with higher correctness probability.
- Using a tighter error bound if provable.
- Increasing core count for parallel execution.
- Accepting a larger error level δ if application requirements permit.
- Using a more efficient internal parameter instead of re-running the entire algorithm.

One must not arbitrarily relax the target error level; that is a requirement of the problem or application.

## 14. Empirically measuring the guarantee after amplification

Experiments can verify implementation and observe costs, yet do not replace a probabilistic proof.

A suitable measurement design should:

1. Fix the input when wanting to measure variation due to random bits.
2. Use independent seeds for runs.
3. Record repetition count r or parameter m.
4. Record right/wrong outcomes using a reliable verifier.
5. Record per-run time and total time.
6. Record peak memory and I/O bytes if relevant.
7. Separate results by input type or size.
8. Report run count, observed errors, and appropriate confidence intervals.

### 14.1. Observing zero errors does not mean error probability is 0

If running N times without seeing an error, that does not prove the true error probability equals 0. It only shows the observed sample recorded no errors.

For a Bernoulli trial, statistical bounds can be used to describe error probabilities compatible with the observed data. However, the confidence level and independence assumption of the samples must be stated.

### 14.2. Recording seeds and versions

For reproducibility, save:

- Seed or random-stream identifier.
- Algorithm version.
- Amplification parameter.
- Input and input generation method.
- Hardware/software configuration.
- Verification results and running times.

If sharing a seed across repetitions, verify that stream generation does not make runs dependent in a way that breaks the proof.

## 15. Procedure for amplifying a probabilistic guarantee

When needing to trade guarantee strength, follow this sequence:

1. **Identify the failure event.** State clearly which outcome counts as wrong or failed.
2. **Write the initial bound.** For example, error probability at most ε or success probability at least p.
3. **Identify the error type.** One-sided error, two-sided error, or deviation estimation.
4. **Choose the combination rule.** Use OR, AND, majority, or a rule suited to the output structure.
5. **Check independence.** Confirm runs use independent random bits or have an appropriate conditional probability bound.
6. **Write the post-amplification probability.** Use product of failure probabilities, binomial tail sum, or Hoeffding/Chernoff bounds.
7. **Solve the inequality for the parameter.** Find the smallest r or m sufficient to achieve δ.
8. **Allocate error budgets.** If there are multiple queries or stages, ensure the sum of δ_i does not exceed the global budget.
9. **Compute costs.** Add time, memory, sample count, I/O, and result-aggregation costs.
10. **Check against application limits.** Verify whether the parameter is feasible within the resource budget.
11. **Measure empirically.** Use independent seeds, check results, and report both observed errors and running time.
12. **Restate the guarantee.** Clearly state the new error probability, input scope, independence assumptions, and corresponding cost.

## 16. Self-check exercises

### Exercise 1: Repeating until one success

An independent trial has success probability at least 1/4. How many trials are needed so that the probability all fail is at most \(1/64\)?

**Reference answer:**

\[
(3/4)^r\leq1/64
\]

It follows that:

\[
r\geq\frac{\ln64}{-\ln(3/4)}\approx14.46
\]

Thus r = 15 is the smallest integer sufficient to satisfy the inequality.

### Exercise 2: Majority with correctness probability 2/3

An algorithm answers correctly with probability at least 2/3 per independent run. What is the bias \(\gamma\) above 1/2?

**Reference answer:**

\[
\gamma=2/3-1/2=1/6
\]

### Exercise 3: Hoeffding bound

With correctness probability at least \(1/2+\gamma\), what is the majority error bound after r runs?

**Reference answer:**

\[
\Pr(\text{majority is wrong})\leq e^{-2r\gamma^2}
\]

### Exercise 4: Computing repetition count from error level

If the post-majority error probability needs to be at most δ, what is a sufficient expression for r?

**Reference answer:**

\[
r\geq\frac{\ln(1/\delta)}{2\gamma^2}
\]

Round up to an odd integer.

### Exercise 5: Choosing OR or AND

An algorithm never returns YES when the true answer is NO, but can miss YES. Should multiple runs be combined with OR or AND?

**Reference answer:** Use OR: return YES if at least one run returns YES. This preserves zero false positives and reduces the miss probability as \(\varepsilon^r\) if runs are independent.

### Exercise 6: False-positive error

An algorithm always returns YES when the true answer is YES, but can wrongly return YES when the true answer is NO. Which rule should be used?

**Reference answer:** Return YES only if all runs return YES; equivalently return NO if at least one run returns NO. False-positive probability decreases as \(\varepsilon^r\).

### Exercise 7: Independence

Three runs use the same seed and produce the same result. Can the binomial bound be used as if the three runs were independent?

**Reference answer:** No. Using the same random-bit string can make outcomes completely dependent. Independent seeds/streams or another conditional probability proof are needed.

### Exercise 8: Sample count via Hoeffding

To estimate a Bernoulli mean with absolute error α and error probability at most δ, what inequality must sample count m satisfy?

**Reference answer:**

\[
m\geq\frac{\ln(2/\delta)}{2\alpha^2}
\]

### Exercise 9: Multiple queries

There are N queries, each with maximum error probability \(\delta/N\). What is the bound on the probability that at least one query is wrong?

**Reference answer:** By the union bound, at most N times \(\delta/N\), which is δ. The queries do not need to be assumed independent.

### Exercise 10: Sequential cost

One run takes O(T(n)) time. If amplified by r sequential runs, what is the worst-case time?

**Reference answer:** O(rT(n)), excluding initialization and result-aggregation costs if those costs are of a different order.

### Exercise 11: Correctness probability equal to one half

If each independent run is correct with probability equal to 1/2, does taking the majority make the correctness probability approach 1?

**Reference answer:** No. There is no positive bias over 1/2; the runs carry no information leaning toward the correct answer.

### Exercise 12: Error allocation

A pipeline has four stages, each with error probability at most \(\delta/4\). What is the bound on the probability that the entire pipeline has at least one error?

**Reference answer:** By the union bound, at most the sum of the four bounds, which is δ. The stages do not need to be independent.

## 17. Key takeaways

Amplification allows turning an initial probabilistic guarantee into a smaller error level via independent repetition or increasing an internal parameter. For a trial succeeding with probability at least p, the probability of no success after r independent trials does not exceed:

\[
(1-p)^r
\]

For a two-sided algorithm with correctness probability at least \(1/2+\gamma\), taking the majority over r independent runs gives the bound:

\[
\Pr(\text{majority is wrong})\leq e^{-2r\gamma^2}
\]

For one-sided error, the appropriate OR or AND reduces error probability to \(\varepsilon^r\). For estimating a Bernoulli mean, increasing sample count according to:

\[
m\geq\frac{\ln(2/\delta)}{2\alpha^2}
\]

suffices to guarantee absolute error at most α with probability at least \(1-\delta\), by Hoeffding.

Every amplification conclusion depends on assumptions about independence or conditional probability bounds, the combination rule, and the input scope of the initial guarantee. When there are multiple queries or multiple stages, allocate error budgets and use the union bound to control global risk.

Finally, reducing error probability increases resource usage. Sequential time, parallel work, memory, sample count, and I/O must be accounted for. A complete analysis result must state both the new guarantee level and the cost paid to achieve it.
