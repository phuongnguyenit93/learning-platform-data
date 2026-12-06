# Distinguishing theoretical tail bounds from empirical quantiles on finite samples

A theoretical tail bound and an empirical quantile measured from a benchmark may both speak to the possibility of an algorithm running slowly, yet they are two different kinds of results. A tail bound is a mathematical statement about the probability of a random variable under stated assumptions. An empirical quantile is computed from a finite set of runs and only estimates a quantile of the distribution that generated those samples. One thousand runs cannot prove that no slower run exists; it only provides limited evidence about the frequency and magnitude of observed runs.

To read performance results accurately, one must separate three questions: what theoretical guarantee does the algorithm have, which distribution are the measurements sampling from, and how accurately does a finite sample allow drawing conclusions? A theoretical bound may guarantee over all inputs or a fixed input over internal randomness. Measured quantiles typically describe only the workload, hardware, configuration, data, and random generator used in the experiment.

This lesson belongs to the **Probabilistic Bounds** chapter of the course on analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Distinguish theoretical tail bounds from population quantiles and sample quantiles.
- Clearly identify the distribution under consideration: random bits on a fixed input or both inputs and random bits.
- Correctly interpret p50, p95, p99, and extreme tail quantiles.
- Estimate the error of an empirical distribution function using the Dvoretzky–Kiefer–Wolfowitz (DKW) inequality.
- Use order statistics and the binomial distribution to construct confidence intervals for quantiles.
- Understand why observing no rare event does not prove its probability equals 0.
- Design benchmarks with independent samples, clear measurement conditions, and proper timeout handling.

## 1. The running time variable and the distribution to measure

Let \(T\) be the running time of an algorithm. To speak about probability, one must identify what generates the randomness:

- A randomized algorithm running on a fixed input \(x\): the distribution comes solely from random bits, seed, or random choices inside the algorithm.
- An algorithm running on inputs drawn from a workload: the distribution comes from both input \(X\) and random choices \(R\).
- A system running in a changing environment: machine load, cache, CPU scheduling, network, I/O, and OS state can also cause time to vary.

One can write:

\[
T=T(X,R,E)
\]

Where \(X\) is the input, \(R\) is the algorithm's randomness, and \(E\) is the environment state. A benchmark typically samples only a specific distribution of this triple. Without describing how sampling is done, a p99 number lacks full meaning.

### 1.1. Fixed input or workload sampling?

If \(x\) is fixed and multiple seeds are run, we estimate the distribution:

\[
T(x,R)
\]

This is the appropriate way to examine variation due to a randomized algorithm on the same data instance.

If each run uses a new input \(X\), we estimate:

\[
T(X,R)
\]

The result depends on the workload distribution. A workload biased toward small inputs can produce a much lower p99 than a workload with many large inputs, even when the algorithm code does not change.

The two measurements answer two different questions. One should not merge them and call them "the algorithm's quantile" without stating the input distribution.

## 2. Cumulative distribution function and population quantiles

For a non-negative time variable \(T\), the cumulative distribution function (CDF) is:

\[
F(t)=\Pr(T\leq t)
\]

The exceedance probability for threshold \(t\) is:

\[
\Pr(T>t)=1-F(t)
\]

For \(0<p<1\), define the population quantile:

\[
Q_p=\inf\{t:F(t)\geq p\}
\]

For example:

- \(Q_{0.50}\) is the median.
- \(Q_{0.95}\) is p95.
- \(Q_{0.99}\) is p99.
- \(Q_{0.999}\) is p99.9.

A quantile is a property of a distribution. It is not the maximum possible value. A distribution with p99 equal to 10 ms can still have a small probability of taking 100 ms or longer.

With the definition above, if a theoretical bound proves:

\[
\Pr(T>g(n))\leq\delta
\]

then:

\[
F(g(n))\geq1-\delta
\]

and therefore:

\[
\boxed{Q_{1-\delta}\leq g(n)}
\]

This is how a tail bound is turned into a bound for a population quantile. The conclusion holds only under the exact distribution and assumptions used by the tail bound.

## 3. What is a theoretical tail bound?

A theoretical tail bound has the form:

\[
\Pr(T>g(n))\leq\delta(n)
\]

This is a statement about the probability of the threshold-exceedance event. It is proved from the algorithm model and assumptions such as independence, distribution of random choices, value range, or input structure.

For example, if:

\[
\Pr(T(n)>c n\log n)\leq n^{-3}
\]

then under the distribution considered, the probability that time exceeds \(c n\log n\) is at most \(n^{-3}\). The bound may hold for all inputs of size \(n\), or only for a fixed input; one must read the quantifiers in the theorem accurately.

### 3.1. Bound uniform over inputs

A strong guarantee has the form:

\[
\forall x\in\mathcal I_n:\quad
\Pr_R(T(x,R)>g(n))\leq\delta(n)
\]

This means every individual input \(x\) of size \(n\) has exceedance probability at most \(\delta(n)\), with probability taken over random bits.

If only:

\[
\mathbb E_{X,R}[T(X,R)]\leq\mu
\]

is proved with \(X\) following a specific workload, then the result is an average over that workload. One cannot automatically infer a uniform bound for every input.

### 3.2. Theoretical bounds can be conservative

Probabilistic inequalities often use upper-bounding steps to simplify calculations. The final bound can be many times larger than the actual probability. This does not make the bound wrong; it only means the bound is not tight.

Conversely, observing a low p99 in a benchmark does not prove that the theoretical bound can be lowered to the same level. Finite samples may not yet have encountered rare cases or unfavorable workloads.

## 4. Empirical quantiles from finite samples

Suppose \(m\) runs are executed and yield:

\[
T_1,T_2,\ldots,T_m
\]

Sort the values in ascending order:

\[
T_{(1)}\leq T_{(2)}\leq\cdots\leq T_{(m)}
\]

The values \(T_{(i)}\) are called order statistics.

A commonly used definition of sample quantile is:

\[
\widehat Q_p=T_{(\lceil mp\rceil)}
\]

Statistical libraries may use different interpolation conventions, especially when \(mp\) is not an integer. Therefore, when reporting empirical quantiles, state the calculation method.

### 4.1. Example of p95 with 100 samples

With \(m=100\), under the nearest-rank convention:

\[
\widehat Q_{0.95}=T_{(95)}
\]

This value is the 95th element after sorting 100 measurements. It does not claim that exactly 95% of all future runs will not exceed that value. It is an estimate from 100 observations of the distribution being sampled.

If the samples are not independent or not representative of the workload, even this statistical interpretation becomes unreliable.

## 5. Error of the empirical distribution function: the DKW inequality

Define the empirical distribution function:

\[
F_m(t)=\frac1m\sum_{i=1}^{m}\mathbf 1_{\{T_i\leq t\}}
\]

Where each \(T_i\) is an independent sample with the same distribution as \(T\). The Dvoretzky–Kiefer–Wolfowitz inequality gives:

\[
\boxed{
\Pr\left(\sup_t|F_m(t)-F(t)|>\varepsilon\right)
\leq2e^{-2m\varepsilon^2}
}
\]

With probability at least \(1-\delta\):

\[
\sup_t|F_m(t)-F(t)|\leq
\sqrt{\frac{\ln(2/\delta)}{2m}}
\]

This is a simultaneous bound for all thresholds \(t\), not just a threshold chosen after looking at the data. It does not need to know the shape of distribution \(F\), yet requires the samples to be independent and identically distributed.

### 5.1. CDF error example

Suppose there are \(m=1\,000\) independent runs and we want a 95% confidence level, i.e., \(\delta=0.05\). DKW gives:

\[
\varepsilon=
\sqrt{\frac{\ln(40)}{2\,000}}
\approx0.043
\]

With probability at least 95%, the absolute difference between the empirical CDF and the population CDF does not exceed about 4.3 percentage points at any threshold.

This shows 1,000 samples can be useful for describing the middle of the distribution, yet an error of 4.3 percentage points is still too large if the goal is evaluating tail probabilities at the 0.1% or 0.01% level.

### 5.2. DKW and quantiles

If on an event with probability at least \(1-\delta\):

\[
\sup_t|F_m(t)-F(t)|\leq\varepsilon
\]

then, with \(p-\varepsilon\) and \(p+\varepsilon\) lying in \([0,1]\), the population quantiles satisfy the relation:

\[
Q_{p-\varepsilon}
\leq \widehat Q_p
\leq Q_{p+\varepsilon}
\]

under the stated quantile convention and appropriate handling at jump points of the CDF.

This is a confidence interval in cumulative probability. It does not directly give an error in milliseconds. If probability density around the quantile is very low, a small change in probability can correspond to a large change in time.

## 6. Uncertainty of quantiles and order statistics

One way to build a confidence interval for quantile \(Q_p\) uses the binomial distribution.

Suppose \(T_1,\ldots,T_m\) are independent, identically continuously distributed with CDF \(F\). At population quantile \(Q_p\), the probability that a sample does not exceed \(Q_p\) equals \(p\). Let:

\[
B=\#\{i:T_i\leq Q_p\}
\]

Then:

\[
B\sim\operatorname{Binomial}(m,p)
\]

We have:

\[
\Pr(T_{(r)}\leq Q_p\leq T_{(s)})
=\Pr(r\leq B\leq s-1)
\]

Therefore, two ranks \(r,s\) can be chosen such that:

\[
\Pr(r\leq B\leq s-1)\geq1-\delta
\]

Then:

\[
[T_{(r)},T_{(s)}]
\]

is a confidence interval of at least \(1-\delta\) for quantile \(Q_p\), under the continuity and independence assumptions above. The ranks can be found using quantiles of the binomial distribution.

If the data has many tied values, one must use an appropriate population quantile convention and a confidence interval method that accounts for point probability masses. One should not apply continuous formulas mechanically when there are many ties.

### 6.1. Why does p99 need many samples?

For the p99 quantile, only about 1% of the population lies above that quantile. If 100 samples are drawn, the expected number of samples exceeding p99 is only:

\[
100\cdot0.01=1
\]

Therefore, estimating p99 from 100 runs depends heavily on the few largest observations. The sample p99 can be nearly the sample maximum, so uncertainty is large.

If 10,000 samples are drawn, the expected number of observations above p99 is 100. The tail is observed with many more points, though confidence intervals are still needed to evaluate accuracy.

There is no single minimum sample count that works for every problem. The required sample count depends on the quantile level, desired accuracy, distribution shape, and confidence level.

## 7. Not seeing a rare event does not mean probability is 0

Suppose a run has probability \(q\) of exceeding time threshold \(t\):

\[
q=\Pr(T>t)
\]

Perform \(m\) independent runs. The probability of observing no exceedance is:

\[
\Pr(K=0)=(1-q)^m
\]

If there are no exceedances in the sample, we cannot yet conclude \(q=0\). We can only construct an upper bound for \(q\).

### 7.1. Upper bound when observing zero exceedances

To have confidence level \(1-\delta\), choose \(q_U\) such that:

\[
(1-q_U)^m=\delta
\]

It follows that:

\[
\boxed{q_U=1-\delta^{1/m}}
\]

When 0 exceedances are observed, the one-sided upper bound at confidence level \(1-\delta\) for the exceedance probability is \(q_U\), under the model of independent identically distributed runs.

With \(\delta=0.05\), approximately:

\[
q_U\approx\frac{3}{m}
\]

This is the approximate "rule of 3 over m" for the case of observing zero events.

### 7.2. Example with 1,000 runs

If 1,000 runs are executed with none exceeding the threshold, the 95% upper bound is:

\[
q_U=1-0.05^{1/1000}
\approx0.00299
\]

That is, the data is still compatible with an exceedance probability of nearly 0.3%. It is insufficient to claim the probability is less than 0.01%.

To get a 95% upper bound smaller than about \(10^{-5}\), a sample size of roughly:

\[
m\approx\frac{3}{10^{-5}}=300\,000
\]

is needed even when no event is observed. This bound illustrates why measuring a very rare tail requires a large number of runs.

## 8. How many samples to see a high quantile?

Let \(Q_p\) be the population quantile at level \(p\), assuming the CDF is continuous there. The probability that one sample does not exceed \(Q_p\) equals \(p\). The probability that all \(m\) samples do not exceed \(Q_p\) is:

\[
\Pr(T_{(m)}\leq Q_p)=p^m
\]

Therefore, the probability that the sample maximum exceeds quantile \(Q_p\) is:

\[
\Pr(T_{(m)}>Q_p)=1-p^m
\]

To have the sample maximum exceed quantile \(p\) with probability at least \(1-\delta\), we need:

\[
1-p^m\geq1-\delta
\]

or:

\[
\boxed{
m\geq\frac{\ln\delta}{\ln p}
}
\]

### 8.1. Examples of p99 and p99.9

With \(p=0.99\), wanting a 95% chance of observing at least one sample above p99:

\[
m\geq\frac{\ln0.05}{\ln0.99}
\approx298.1
\]

Thus at least 299 samples are needed.

With \(p=0.999\):

\[
m\geq\frac{\ln0.05}{\ln0.999}
\approx2994.2
\]

Thus at least 2,995 samples are needed.

This only guarantees the probability of seeing at least one value above that quantile. It does not guarantee accurately estimating the quantile's value. A stable estimate usually requires substantially more samples.

## 9. Estimating the exceedance probability of a fixed threshold

If time threshold \(t\) is chosen in advance, we can define:

\[
Y_i=\mathbf 1_{\{T_i>t\}}
\]

For independent identically distributed runs:

\[
Y_i\sim\operatorname{Bernoulli}(q)
\]

Where \(q=\Pr(T>t)\). Number of exceedances:

\[
K=\sum_{i=1}^{m}Y_i
\sim\operatorname{Binomial}(m,q)
\]

Natural estimator:

\[
\widehat q=\frac Km
\]

For large sample sizes, binomial confidence intervals such as Wilson or exact Clopper–Pearson intervals can be used. For rare events or \(K=0\), exact one-sided confidence intervals are usually more appropriate than normal approximations.

A simple bound from Hoeffding for Bernoulli variables is:

\[
\Pr(|\widehat q-q|\geq\varepsilon)
\leq2e^{-2m\varepsilon^2}
\]

This bound controls absolute error. If \(q\) is very small, the absolute error may be much larger than \(q\) itself, so it is insufficient for accurately estimating a rare probability in relative terms.

## 10. How can theoretical bounds and empirical quantiles differ?

Suppose a theorem proves:

\[
\Pr(T>100\text{ ms})\leq10^{-4}
\]

In 1,000 benchmark runs, none exceeds 100 ms. The two results do not contradict each other:

- The theorem states that the exceedance probability is at most \(10^{-4}\) under the model.
- The benchmark observed no exceedance in 1,000 samples.
- With 1,000 samples and zero events, the 95% upper bound from the data is still about \(0.003\), larger than \(10^{-4}\).

The benchmark is not yet large enough to directly verify the \(10^{-4}\) tail level, even though the data is consistent with the theorem. Directly testing a rare frequency at that level by observation requires tens of thousands to hundreds of thousands of runs depending on confidence level and actual event counts.

Conversely, if the benchmark observes many exceedances in a specific workload, one must check whether the workload matches the theorem's assumptions. Perhaps the theorem applies to a fixed input while the benchmark varies inputs; or the random generator, implementation, measurement, and environment conditions differ from the model.

## 11. Theoretical bounds are guarantees; sample measurements are evidence

| Aspect | Theoretical tail bound | Empirical quantile |
|---|---|---|
| Source | Mathematical proof | Measured runs |
| Subject | Distribution defined by the model | Distribution sampled in the benchmark |
| Scope | May be uniform over all inputs if theorem guarantees | Only the sampled workload and conditions |
| Error | No sampling error if proof matches assumptions | Has sampling error due to finite samples |
| Result | Exceedance probability at most \(\delta\) | Quantile estimate or exceedance frequency |
| Limitation | May be conservative, depends on assumptions | Does not cover unobserved cases |

A theorem does not automatically guarantee that the measured implementation obeys the proof's cost model. A good benchmark also does not replace a proof for all inputs or all seeds.

## 12. Independent and identically distributed samples

Binomial formulas, DKW, and many standard confidence intervals assume samples are independent and identically distributed (i.i.d.). In algorithm benchmarks, this assumption can be violated:

- Multiple runs share the same cache state or already warmed-up data.
- Consecutive measurements experience the same burst of CPU or I/O load.
- One run modifies shared state affecting the next run.
- Seeds are generated in a correlated manner.
- Multiple small operations inside one run are mistakenly treated as independent samples.

If the target is full-run time quantiles, the sampling unit should be an independent run following a defined protocol. One should not take millions of micro-operation timings inside a single run and treat them as millions of independent runs if they are dependent.

### 12.1. Warm-up and run order

JIT, caches, allocators, network connections, and file systems can make initial runs differ from later runs. One must clearly decide:

- Are warm-up runs excluded from the sample?
- Is the system restarted between measurements?
- Is the run order of versions randomized/interleaved?
- Are background load and hardware stable?
- Is one sample a complete run or a batch?

These choices are not merely technical details; they define the distribution that the empirical quantile describes.

## 13. Timeouts and censored data

If a run is stopped after \(L\) seconds due to timeout, we know:

\[
T>L
\]

We do not know the true completion time. This is a right-censored observation.

Recording a timeout as a time value equal to \(L\) will understate tail quantiles, because the true time could be much larger. The proper way to report is:

- Record the timeout status separately.
- Record the cutoff time \(L\).
- Treat the observation as \(T>L\), not \(T=L\).
- If needing to estimate a censored distribution, use appropriate statistical methods rather than computing ordinary quantiles on truncated values.

If many runs time out, the data may only tell us that the quantile has exceeded the timeout threshold. One cannot derive an exact p99 value from truncated observations without adding assumptions.

## 14. Choosing sample count by goal

The required sample count depends on the question:

| Goal | Approach | What to watch out for |
|---|---|---|
| Estimate median | Draw independent samples and build confidence interval for 0.5 quantile | Usually needs fewer samples than extreme tails |
| Estimate p95 | Use order statistics or DKW | Needs enough samples above and below the quantile |
| Estimate p99.9 | Use many samples and rank-based confidence intervals | Sample maximum is usually insufficient to quantify accurately |
| Bound exceedance probability | Count exceedances and use binomial confidence intervals | For rare events, very many samples are needed |
| Check a theoretical tail bound | Pick threshold from theorem and measure exceedance rate | Observing no event does not prove probability equals 0 |
| Compare two versions | Use appropriate workload and paired measurement design | Must account for dependence between paired measurements |

If wanting CDF error at most \(\varepsilon\) with probability at least \(1-\delta\), DKW requires:

\[
2e^{-2m\varepsilon^2}\leq\delta
\]

It follows that:

\[
\boxed{
m\geq\frac{\ln(2/\delta)}{2\varepsilon^2}
}
\]

For example, to keep CDF error at most 0.01 at 95% confidence level:

\[
m\geq\frac{\ln40}{2(0.01)^2}
\approx18\,445
\]

This is a distribution-free sufficient bound for the entire CDF and may be conservative. If caring only about a single fixed threshold, a specialized binomial confidence interval can be used.

## 15. Comparing two versions using quantiles

Suppose we need to compare versions A and B. One should not simply compare two sample p99 values and immediately conclude which version is better. One must check:

- Do both versions run on the same workload?
- Do measurements share the same hardware and load conditions?
- Are samples independent between versions?
- Do confidence intervals for the quantiles or quantile differences overlap substantially?
- Are there timeouts or dropped data?
- Is the difference stable across multiple seeds and multiple input sets?

If using the same input set and results can be paired per instance, paired-difference analysis can reduce variance due to input difficulty. However, confidence intervals must be built under the paired design; correlated measurements must not be treated as independent samples.

A report should provide sample count, quantiles, confidence intervals, timeout rate, workload, and measurement methodology. Stating only "p99 dropped by 12%" without uncertainty information can create an overly certain impression.

## 16. How far can theoretical probability bounds be verified by measurement?

A theoretical tail bound is usually proved for an abstract model:

- Each comparison or addition has a conventional cost.
- Random bits are independent and follow a defined distribution.
- Inputs belong to a defined class.
- There is no interference from OS, caches, or network load.

Actual time measurement introduces many extra factors. Therefore, to cross-check, one should measure a quantity close to that in the proof, such as number of comparisons, collisions, steps, or trials. Then measure wall-clock time to evaluate implementation cost.

If a theorem bounds the number of comparisons, a benchmark can count comparisons exactly and compare against the bound. If a theorem only bounds expectation, an additional probabilistic bound or appropriate sample analysis is needed to make a statement about the tail.

One should not use a p99 measurement to "confirm" a theorem for all inputs. Measurements can detect contradictions with the model or implementation bugs, yet do not prove a universal statement.

## 17. Procedure for reporting quantiles and tail bounds

When writing a performance report, follow this sequence:

1. Define variable \(T\): time of one operation, one query, or an entire run.
2. State the source of randomness: random bits, seed, workload, or environment.
3. State whether input is fixed or follows a workload distribution.
4. State the theoretical bound as \(\Pr(T>g(n))\leq\delta(n)\), if available.
5. State sample count \(m\), sampling method, and i.i.d. conditions.
6. State the sample quantile convention.
7. Provide confidence intervals or error bounds, not just a point estimate.
8. Report timeout counts and handling of censored observations.
9. Distinguish sample p99 from population p99.
10. State limitations on generalizing to other workloads, hardware, or seeds.

A clear presentation:

> On workload W and configuration H, we measured \(m\) independent runs. Sample p99 is \(q\) ms using the nearest-rank convention. The 95% confidence interval for the quantile is constructed from order statistics. The result describes the time distribution on the stated workload and configuration; it is not a worst-case bound for all inputs.

If there is a theorem, present it separately:

> For every input in class \(\mathcal I_n\), over independent uniform random bits of the algorithm, the probability that time exceeds \(g(n)\) is at most \(\delta(n)\).

The two statements can complement each other, yet do not replace each other.

## 18. Common mistakes

- **Calling sample p99 a theoretical bound.** Sample p99 is only a statistic from a finite number of measurements.
- **Treating the sample maximum as worst-case time.** The sample maximum is merely the largest run observed so far.
- **Omitting the workload distribution.** Quantiles change when the input distribution changes.
- **Treating dependent samples as independent samples.** This makes confidence intervals too narrow and inflates confidence.
- **Ignoring sample count in the high tail.** For p99.9, a few hundred samples are almost never enough to describe the tail.
- **Concluding probability equals 0 when no event is observed.** With \(m\) samples, the upper bound remains positive.
- **Using DKW while forgetting the i.i.d. condition.** DKW requires independent and identically distributed samples.
- **Treating timeout as completion time equal to the threshold.** Timeout only tells us the true time is greater than the threshold.
- **Equating a theoretical bound with wall-clock time.** Operation models and implementation costs can differ.
- **Reporting quantiles without stating the calculation method.** Interpolation conventions and nearest-rank can give different results.
- **Generalizing from a single seed or a single machine.** Results reflect only the sampled conditions.

## 19. Practice exercises

**Exercise 1.** A benchmark has 200 independent runs. Under the nearest-rank convention, which sorted element does sample p99 take? Can it be treated as the exact population p99?

**Suggested answer:** The rank is \(\lceil200\cdot0.99\rceil=198\). This is sample p99 under the chosen convention, not the exact population p99 value. One must consider uncertainty from finite samples and workload representativeness.

**Exercise 2.** An algorithm has 1,000 independent runs and observes none exceeding the threshold. Compute an approximate 95% upper bound for the exceedance probability.

**Suggested answer:** Using \(q_U=1-0.05^{1/1000}\), approximately \(0.00299\), near \(3/1000\). Observing no exceedance does not prove the probability equals 0.

**Exercise 3.** To have a 95% chance of observing at least one sample exceeding the p99.9 quantile, roughly how many independent samples are minimally needed?

**Suggested answer:**

\[
m\geq\frac{\ln0.05}{\ln0.999}\approx2994.2
\]

Thus at least 2,995 samples are needed. This is only the chance of seeing at least one point above p99.9, not yet guaranteeing an accurate estimate of the p99.9 value.

**Exercise 4.** A theorem gives \(\Pr(T>g(n))\leq10^{-4}\). A benchmark runs 1,000 times and observes no exceedance. Do the two results contradict each other?

**Suggested answer:** No. The theorem gives a probability bound under the model. With 1,000 samples and 0 events, the 95% upper bound from the data is about \(0.003\), larger than \(10^{-4}\), so the benchmark is not yet large enough to directly test that tail level. The data does not contradict the theorem.

## Conclusion

A theoretical tail bound is a probabilistic statement proved for a specific model and set of assumptions. An empirical quantile is an estimate from finite samples of the distribution generated by workload, random bits, and measurement environment. DKW and confidence intervals based on order statistics help quantify sampling error; the binomial model shows that observing no rare event still leaves a positive upper bound on its probability. To evaluate p99 or p99.9 reliably, one needs sufficient samples in the tail, appropriate independent samples, a clear quantile convention, and proper timeout handling. A good report always separates theoretical conclusions from empirical evidence and states precisely the scope each conclusion covers.
