# Random Variables, Expectation, and Distinguishing Averages from Individual Outcomes

A service has 90% of requests finishing in **2 ms** and 10% finishing in **202 ms**. The *probabilistic average* response time is:

\[
0.9\times2+0.1\times202=22\text{ ms}.
\]

Yet no request in this model takes **22 ms**: every single request takes either **2 ms** or **202 ms**. The number 22 ms describes the **expectation of the distribution**, not a guaranteed outcome, nor even a possible outcome.

This distinction is central when computing success probabilities, estimating retry counts, forecasting processing times, comparing randomized algorithms, and evaluating system latency. An average summarizes one aspect of the data; understanding individual outcomes and variability requires more information about the distribution.

This lesson belongs to the **Core Mathematics** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. The concepts connect computational thinking, information representation, logic, algorithms, data structures, and complexity with operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish **random experiments**, **outcomes**, **random variables**, and **probability distributions**.
2. Compute the expectation of discrete random variables and understand how it extends to continuous variables.
3. Explain why expectation is neither a prediction for an individual trial nor necessarily the most frequent value.
4. Compute and interpret variance, standard deviation, median, and quantiles in simple examples.
5. Use linearity of expectation and indicator random variables to compute sums cleanly.
6. Distinguish theoretical expectation from sample mean; understand the conditions and limits of the law of large numbers.
7. Analyze examples in networking, caching, randomized algorithms, and performance metric selection.
8. Avoid misconceptions such as "the average will definitely happen", "bad luck means good luck is due", or "two systems with the same average are alike".

## 2. From Experiments to Random Variables

### 2.1. Experiment, Sample Space, and Events

A **random experiment** is a process whose possible outcomes can be described even though the exact outcome is unknown before running it.

Example: toss a coin twice. Distinguishing order and writing `N` for heads and `S` for tails:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

\(\Omega\) is the **sample space**, consisting of elementary outcomes. If the coin is fair and the two tosses are independent, each of the four outcomes has probability \(1/4\).

An **event** is a set of elementary outcomes. For instance, "at least one head" corresponds to:

\[
A=\{NN,NS,SN\},\qquad P(A)=\frac34.
\]

The notation \(P(A)\) is the probability of event \(A\), not the probability of every individual outcome.

### 2.2. A Random Variable Is a Function

A **random variable** is a function assigning a numerical value, usually a real number, to each elementary outcome:

\[
X:\Omega\longrightarrow\mathbb{R}.
\]

Let \(X\) be the **number of heads** in two tosses. Then:

| Outcome \(\omega\) | \(NN\) | \(NS\) | \(SN\) | \(SS\) |
|---|---:|---:|---:|---:|
| \(X(\omega)\) | 2 | 1 | 1 | 0 |
| \(P(\{\omega\})\) | \(1/4\) | \(1/4\) | \(1/4\) | \(1/4\) |

Even though the sample space has four outcomes, **the random variable takes only three values** \(0,1,2\). Two distinct elementary outcomes (\(NS\) and \(SN\)) both yield \(X=1\).

This is an important distinction: **the experiment outcome** is the raw result; **the random variable value** is the quantity we measure or compute from that outcome. We could define another variable, such as \(Y=1\) if at least one head occurs and \(Y=0\) otherwise.

### 2.3. Discrete and Continuous Random Variables

- **Discrete:** values lie in a finite or countable set, such as dropped packet count, attempts until success, or daily error count.
- **Continuous:** modeled by a distribution over a real interval, such as packet arrival time or measurement error; in a model with a density, the probability of *a single exact point* is 0.

A random variable need not fall purely into these two simple types. For example, processing time having **positive probability at one special point** and spreading continuously elsewhere is a mixed distribution. Do not force real data into one category before examining how the data is generated.

## 3. Probability Distributions: Which Values Can Occur and How Likely?

For a discrete variable \(X\), the probability mass function (PMF) is:

\[
p_X(x)=P(X=x).
\]

It must satisfy:

\[
p_X(x)\ge0,\qquad \sum_{x}p_X(x)=1.
\]

For \(X\) = number of heads in two fair coin tosses:

| Value \(x\) | 0 | 1 | 2 |
|---|---:|---:|---:|
| \(P(X=x)\) | \(1/4\) | \(1/2\) | \(1/4\) |

Hence:

\[
P(X\ge1)=P(X=1)+P(X=2)=\frac34.
\]

**Do not assume different values of \(X\) are equally likely.** The three values \(0,1,2\) have probabilities \(1/4,1/2,1/4\), even though all four underlying toss outcomes have probability \(1/4\).

### 3.1. Cumulative Distribution Function

For both discrete and continuous variables, we can define the **cumulative distribution function (CDF)**:

\[
F_X(t)=P(X\le t).
\]

For the heads-count example:

\[
F_X(t)=
\begin{cases}
0,&t<0,\\
1/4,&0\le t<1,\\
3/4,&1\le t<2,\\
1,&t\ge2.
\end{cases}
\]

The CDF gives the probability of **not exceeding threshold** \(t\). In systems, we often ask "What percentage of requests finish within 100 ms?"—a direct question about \(F_X(100)\).

### 3.2. Density of a Continuous Variable

If \(X\) has a **probability density function (PDF)** \(f_X(x)\), the probability of lying in an interval is computed by integration:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx,
\qquad \int_{-\infty}^{+\infty}f_X(x)\,dx=1.
\]

The value \(f_X(x)\) is a **density**, not \(P(X=x)\) directly. For a distribution genuinely defined by a density, \(P(X=x)=0\) for every single point even though \(f_X(x)\) can be positive or exceed 1.

**Example:** \(X\) uniformly distributed on \([0,2]\):

\[
f_X(x)=
\begin{cases}
1/2,&0\le x\le2,\\
0,&\text{otherwise}.
\end{cases}
\]

Thus \(P(0.5\le X\le1.5)=\int_{0.5}^{1.5}\frac12\,dx=\frac12\). Yet \(P(X=1)=0\); do not confuse this with a discrete variable that can attain exactly 1 with positive probability.

## 4. Expectation: Probability-Weighted Average

### 4.1. Definition for Discrete Variables

If a discrete random variable \(X\) takes values \(x_i\) with probabilities \(p_i\), and the sum converges absolutely, its **expectation** (expected value) is:

\[
\boxed{E[X]=\sum_i x_i\,p_i.}
\]

For finite distributions, this calculation is always unambiguous. Expectation is a **weighted sum**, where each weight is the probability of that value.

For two coin tosses:

\[
E[X]=0\times\frac14+1\times\frac12+2\times\frac14=1.
\]

The expected number of heads is 1. That does **not** guarantee the next two tosses will show one head: there is still a \(1/4\) probability of 0 heads and \(1/4\) probability of 2 heads.

For a fair six-sided die, if \(X\) is the rolled face value:

\[
E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

The value **3.5 can never occur in a single roll**, since a die only lands on integers 1 through 6. This is the simplest example showing that expectation **need not lie in the set of possible values**.

### 4.2. Expectation of a Continuous Variable

For a variable with density \(f_X\), expectation is given by:

\[
E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx
\]

when the improper integral exists and is finite. For \(X\) uniform on \([0,2]\):

\[
E[X]=\int_0^2 x\frac12\,dx=1.
\]

Unlike the die, the value 1 **lies inside the observable interval**, yet the probability of observing **exactly 1** is still 0 in the continuous model. Expectation need not be an outcome with positive probability.

### 4.3. Expectation Does Not Always Exist or Remain Finite

Never assume every random variable has a finite expectation. For certain heavy-tailed distributions, the expectation sum or integral can diverge; in some cases expectation is \(+\infty\), or ordinary expectation is undefined when both positive and negative tails diverge.

Therefore, when speaking of "the expectation of \(X\)", implicitly check existence and finiteness, especially with waiting times, file sizes, or long-tailed distributions.

## 5. Expectation, Typical Values, and Single-Trial Outcomes Are Three Different Things

Consider a simple game: pay **4 currency units** to play. With probability \(0.1\), the player wins **30**; with probability \(0.9\), they win nothing. Let \(X\) be **net profit**:

| Outcome | Net profit \(X\) | Probability |
|---|---:|---:|
| Win | \(30-4=26\) | 0.1 |
| Lose | \(0-4=-4\) | 0.9 |

Expectation:

\[
E[X]=26\times0.1+(-4)\times0.9=2.6-3.6=-1.
\]

This means **the expected net profit per round is \(-1\) unit**, not "each round definitely loses 1". Each single round can only **win 26** or **lose 4**. The chance of profiting is \(10\%\); the chance of losing is \(90\%\).

In this example:

- **Expectation (mean):** \(-1\).
- **Median:** \(-4\), because at least half the probability lies at or below \(-4\) and at least half lies at or above \(-4\).
- **Mode:** \(-4\), the most probable value.
- **A single observed outcome:** can only be \(-4\) or \(26\), never \(-1\).

| Concept | Question it answers | Necessarily an actual outcome? |
|---|---|---|
| Expectation \(E[X]\) | What is the average over the **probability distribution**? | No |
| Median | Threshold with at least half the probability on each side | Not necessarily a positive-probability value |
| Mode | Most probable value (when defined and existing) | For discrete variables, yes |
| Quantile | Threshold below which a target probability mass sits | Not necessarily |
| Specific observation | What did the latest trial produce? | Yes, it is an observed value |

**Key point to remember:** Expectation is a property of the **distribution**, not a default value every individual trial approaches within a single run.

## 6. System Example: Cache Response Time and Why Averages Can Mislead

Consider response time \(T\) of a read request:

| State | Time \(T\) | Probability |
|---|---:|---:|
| Cache hit | 2 ms | 0.9 |
| Cache miss, slow backend read | 202 ms | 0.1 |

Assume in this illustrative model every request falls into exactly one of the two cases with the probabilities above. Then:

\[
E[T]=0.9(2)+0.1(202)=22\text{ ms}.
\]

**An expectation of 22 ms does not represent a "typical" request.** Asked "how long will the next request take?", a more informative answer is "90% chance of 2 ms, 10% chance of 202 ms" under this model.

### 6.1. Median, p95, and p99

For random variable \(T\), define the theoretical \(p\)-quantile by:

\[
q_p=\inf\{t:F_T(t)\ge p\},\qquad 0<p<1.
\]

Since \(P(T\le 2)=0.9\):

- **Median \(q_{0.5}\)**: 2 ms.
- **90th percentile \(q_{0.9}\)**: 2 ms under the CDF definition above.
- **p95 \(q_{0.95}\)**: 202 ms.
- **p99 \(q_{0.99}\)**: 202 ms.
- **Expectation**: 22 ms.

The comparison table shows how each metric conveys different information:

| Metric | Value | Interpretation |
|---|---:|---|
| Mean | 22 ms | Weighted average, sensitive to the 10% slow requests |
| Median | 2 ms | At least half of requests take at most 2 ms |
| p95 | 202 ms | At least 95% take at most 202 ms; here the tail is still slow |
| p99 | 202 ms | 99% threshold under the chosen quantile definition |
| \(P(T>100\text{ ms})\) | 10% | Probability of hitting the slow path |

On sample data, statistical libraries may use different interpolation rules for quantiles; therefore **sample quantiles** should state the convention or method used. The quantiles in the table are theoretical quantiles of the given distribution.

### 6.2. Two Systems with the Same Mean Can Behave Very Differently

Compare two services:

- **Service A:** every request takes exactly 22 ms.
- **Service B:** 90% of requests take 2 ms, 10% take 202 ms.

Both have \(E[T]=22\) ms. Yet Service A has rock-steady latency; Service B is much faster most of the time and much slower on a small fraction. If the target is "99% of requests under 50 ms", Service A passes and Service B fails.

**You cannot rely on the mean alone to assess user experience, SLAs, or tail risk.** You also need threshold-exceedance probabilities, quantiles, error rates, and often standard deviation.

### 6.3. The Average of 10 Requests Is Not Fixed at 22 ms

Suppose we observe \(n=10\) requests, with \(K\) cache misses and \(10-K\) cache hits. The sample mean is:

\[
\overline{T}_{10}
=\frac{(10-K)\times2+K\times202}{10}
=2+20K.
\]

| Cache misses \(K\) | Mean of 10 requests |
|---:|---:|
| 0 | 2 ms |
| 1 | 22 ms |
| 2 | 42 ms |
| 3 | 62 ms |

If requests are independent with miss probability 0.1, then \(K\sim\operatorname{Binomial}(10,0.1)\). The probability of **zero misses** is:

\[
P(K=0)=0.9^{10}\approx 0.3487.
\]

Thus about 34.9% of 10-request batches have a mean of only **2 ms** in this model. The expectation of the sample mean is still 22 ms, yet a small batch need not sit near 22 ms.

## 7. Variance and Standard Deviation: Measuring Spread Around the Mean

Knowing the expectation does not tell whether **values are tightly clustered or widely spread**. For a variable \(X\) with finite expectation and finite variance:

\[
\operatorname{Var}(X)
=E\big[(X-E[X])^2\big]
=E[X^2]-(E[X])^2.
\]

The **standard deviation** is:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

If \(X\) is measured in milliseconds, \(\operatorname{Var}(X)\) has units of milliseconds squared, while \(\sigma_X\) is in milliseconds.

For the cache model:

\[
\begin{aligned}
\operatorname{Var}(T)
&=0.9(2-22)^2+0.1(202-22)^2\\
&=0.9(400)+0.1(32400)\\
&=3600\text{ ms}^2,\\
\sigma_T&=60\text{ ms}.
\end{aligned}
\]

Service A has constant \(T=22\) ms, so its variance is **0**; Service B has the same mean yet variance **3600 ms²**. A standard deviation of 60 ms reflects large spread, not that "every observation differs by exactly 60 ms".

### 7.1. Variance Cannot Replace the Full Distribution

Two random variables can share **both the same mean and the same variance** while having very different probabilities of extreme values. Thus even the pair (mean, standard deviation) does not fully determine tail risk. Always inspect the distribution, quantiles, or relevant exceedance probabilities.

### 7.2. Variance Under Linear Transformations

For constants \(a,b\):

\[
E[aX+b]=aE[X]+b
\]

and

\[
\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).
\]

Converting milliseconds to seconds means multiplying by \(a=10^{-3}\): expectation divides by 1000, variance divides by \(10^6\), and standard deviation divides by 1000. Tracking units matters.

## 8. Linearity of Expectation: A Powerful Tool in Algorithm Analysis

For random variables with finite expectations:

\[
\boxed{E[X+Y]=E[X]+E[Y].}
\]

In general:

\[
E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].
\]

**Independence is NOT required** to apply linearity of expectation. This is an enormous advantage when analyzing total error counts, total runtime, and total comparison counts in algorithms.

### 8.1. Example: Number of Dropped Packets

Suppose \(n=100\) packets are sent. Define:

\[
I_i=
\begin{cases}
1,&\text{packet }i\text{ is dropped},\\
0,&\text{otherwise}.
\end{cases}
\]

This is an **indicator random variable**. If packet \(i\) is dropped with probability 0.02, then:

\[
E[I_i]=1(0.02)+0(0.98)=0.02.
\]

Total dropped packets \(L=\sum_{i=1}^{100}I_i\) has expectation:

\[
E[L]=\sum_{i=1}^{100}E[I_i]=100(0.02)=2.
\]

Saying "expected loss is 2 packets" **does not** mean 100 packets will always lose exactly 2. Individual transmissions can lose 0, 1, 2, 3, or more packets across 0–100.

**Notably:** \(E[L]=2\) holds even when packet losses occur in correlated bursts (*burst loss*), provided each packet still has marginal loss probability 0.02. However, the probability of "zero packet loss" and the variance of the total **will depend on the correlation between packets**.

### 8.2. When Is Independence Needed?

Independence is not needed for **expectation of a sum**, yet it is often needed for other calculations.

- For **independent** \(X,Y\) with finite expectations and integrable product: \(E[XY]=E[X]E[Y]\). With dependence, this identity can fail.
- For \(X,Y\) with finite variances:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y).
\]

- If \(X,Y\) are independent, covariance is 0, so the variance of the sum equals the sum of the variances.
- Under burst loss, indicator variables can be positively correlated, making the variance of the sum larger than in the independent case.

**Perfect-dependence example:** let \(Y=X\). Then \(E[X+Y]=2E[X]\) still holds, yet \(\operatorname{Var}(X+Y)=4\operatorname{Var}(X)\), not \(2\operatorname{Var}(X)\) when variance is non-zero.

### 8.3. Expectation of a Nonlinear Function

For a function \(g\), in general:

\[
\boxed{E[g(X)]\ne g(E[X]).}
\]

Example \(g(x)=x^2\) with cache latency \(T\):

\[
E[T^2]=0.9(2^2)+0.1(202^2)=4084\text{ ms}^2,
\]

whereas

\[
(E[T])^2=22^2=484\text{ ms}^2.
\]

The gap \(4084-484=3600\) is precisely the variance of \(T\).

When cost depends nonlinearly on latency or load, evaluating the cost at the **average latency** usually differs from the **true average cost**. For instance, a penalty quadratic in latency penalizes slow requests far more heavily; compute \(E[g(T)]\), do not plug \(E[T]\) into \(g\) first.

## 9. Conditional Expectation and the Law of Total Expectation

When extra information is known, a variable's distribution can shift. The corresponding expectation is **conditional expectation**:

\[
E[X\mid A],
\]

for an event \(A\) with positive probability.

For the cache example:

\[
E[T\mid\text{hit}]=2\text{ ms},
\qquad
E[T\mid\text{miss}]=202\text{ ms}.
\]

By the **law of total expectation**:

\[
E[T]
=P(\text{hit})E[T\mid\text{hit}]
+P(\text{miss})E[T\mid\text{miss}],
\]

\[
E[T]=0.9(2)+0.1(202)=22\text{ ms}.
\]

If the miss rate changes, overall expectation changes even if hit and miss latencies stay unchanged. With miss probability \(q\) in this simple model:

\[
E[T]=2(1-q)+202q=2+200q.
\]

When \(q=0.05\), expectation is 12 ms; when \(q=0.2\), expectation is 42 ms.

**Distinction:** \(E[T\mid\text{miss}]\) is the average **among misses**; \(E[T]\) is the average **across all groups**. Comparing two services without knowing their hit/miss rates or request mix can mislead performance conclusions. When conditions depend on request type, user cohort, or payload size, compare the corresponding conditional distributions.

## 10. Theoretical Expectation vs. Sample Mean: What Does the Law of Large Numbers Say?

### 10.1. Two Kinds of "Average" Often Lumped Together

**Theoretical expectation** is a number determined by the distribution of \(X\):

\[
\mu=E[X].
\]

**Sample mean** is a number computed from specific observed values \(x_1,x_2,\ldots,x_n\):

\[
\overline{x}_n=\frac{x_1+x_2+\cdots+x_n}{n}.
\]

When repeating the same random experiment \(n\) times with observation variables \(X_1,\ldots,X_n\), the sample mean is itself a **random variable**:

\[
\overline{X}_n=\frac1n\sum_{i=1}^nX_i.
\]

If every \(X_i\) shares the same finite expectation \(\mu\), linearity of expectation gives:

\[
E[\overline{X}_n]
=\frac1n\sum_{i=1}^nE[X_i]=\mu.
\]

This does **not** mean \(\overline{X}_n=\mu\) in every sample. It only tells us the *expectation of the sample mean* equals \(\mu\).

### 10.2. Law of Large Numbers

One form of the **law of large numbers** states that if \(X_1,X_2,\ldots\) are **independent, identically distributed** with finite expectation \(\mu\), then the sample mean converges to \(\mu\) in appropriate probabilistic senses as \(n\) grows; under these standard assumptions, the strong law gives **almost sure** convergence.

Practical takeaway:

> When repeating an identically distributed experiment enough times, the average of the observations tends to stabilize near the expectation.

Yet the law of large numbers **does not state**:

- Individual observations will move closer to \(\mu\).
- The average of 10, 100, or any fixed number of trials **must** equal \(\mu\).
- A random sequence will immediately "compensate" for recent unusual results.
- Real data whose distribution shifts over time automatically satisfies i.i.d. assumptions.

In the cache example, even the one-millionth request can still take 202 ms. The law of large numbers governs **the average over many requests**, not the disappearance of slow tail events.

### 10.3. Variability of the Sample Mean

If \(X_1,\ldots,X_n\) are independent, identically distributed with finite variance \(\sigma^2\), then:

\[
\operatorname{Var}(\overline{X}_n)=\frac{\sigma^2}{n},
\qquad
\sigma_{\overline X_n}=\frac{\sigma}{\sqrt n}.
\]

For cache latency \(T\) with \(\sigma=60\) ms:

| Independent observations \(n\) | Std. dev. of sample mean |
|---:|---:|
| 1 | 60 ms |
| 10 | approx. 18.97 ms |
| 100 | 6 ms |
| 10,000 | 0.6 ms |

Thus the sample mean becomes **less variable**, yet sample size must grow **100-fold** to cut the sample mean's standard deviation **10-fold** in this model.

When observations are correlated or not identically distributed, \(\sigma/\sqrt n\) may fail. For instance, 1,000 simultaneous requests hit by the same network outage do not carry the independent information of 1,000 requests spread across system states.

### 10.4. A Simple Probability Bound

Under the same assumptions, **Chebyshev's inequality** gives:

\[
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2},
\quad \varepsilon>0.
\]

For the cache model with \(n=100\), \(\varepsilon=12\) ms:

\[
P(|\overline T_{100}-22|\ge12)
\le\frac{3600}{100\times144}=0.25.
\]

This is an **upper bound** (not necessarily tight), not the exact probability equaling 25%. It illustrates how variance and sample size jointly govern certainty about the sample mean.

### 10.5. Fallacy: "After Losing Many Times, a Win Is Due"

A fair coin is tossed repeatedly and independently. After 10 tails in a row, the probability of heads on the next toss is still:

\[
P(\text{heads on toss 11}\mid \text{first 10 all tails})=\frac12.
\]

The law of large numbers does not force the next toss to "even out" with heads. This is the **gambler's fallacy**: inferring from past outcomes that a new outcome is "due" despite independent trials.

If trials are **not** independent or probabilities shift with conditions, history can carry information; model the conditional probability instead of assuming dependence or independence blindly.

## 11. Bernoulli, Binomial, and Attempts Until Success

### 11.1. Bernoulli: Only Success or Failure

A Bernoulli random variable with parameter \(p\) takes:

\[
X=\begin{cases}
1 & \text{with probability }p,\\
0 & \text{with probability }1-p.
\end{cases}
\]

Expectation:

\[
E[X]=1\times p+0\times(1-p)=p.
\]

Variance:

\[
\operatorname{Var}(X)=p(1-p).
\]

If \(X\) indicates request success with \(p=0.98\), then \(E[X]=0.98\). This is the **expected success rate**, not "one request succeeds 0.98 times".

### 11.2. Total Number of Successes

If \(X_1,\ldots,X_n\) are Bernoulli with parameter \(p\), the sum \(S=\sum_i X_i\) has expectation:

\[
E[S]=np.
\]

If they are also **independent**, \(S\) follows a **binomial** distribution \(\operatorname{Binomial}(n,p)\):

\[
P(S=k)=\binom nk p^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Independence is not needed to obtain **expected value \(np\)**, yet appropriate assumptions are needed to use the binomial probability formula.

Example: 100 requests sent, each succeeding with probability 0.98. Expected successes equal \(98\), though an actual run can yield 96, 97, 98, 99, 100, or fewer. "Expected 98" does not force a single run to hit 98.

### 11.3. Network Retries: Geometric Distribution

Suppose each attempt to send a request succeeds with **constant** probability \(p=0.2\), and outcomes are **independent**. Let \(N\) be the number of attempts **up to and including the first success**.

Then \(N\) has a **geometric** distribution:

\[
P(N=k)=(1-p)^{k-1}p,\qquad k=1,2,3,\ldots
\]

and:

\[
\boxed{E[N]=\frac1p}.
\]

With \(p=0.2\):

\[
E[N]=5.
\]

This does not mean the request **is guaranteed to succeed on the fifth attempt**. Actually:

\[
P(N=1)=0.2,\qquad
P(N=5)=0.8^4\times0.2=0.08192.
\]

Furthermore:

\[
P(N>5)=0.8^5=0.32768.
\]

In this model, nearly 32.8% of cases still **have not succeeded after five attempts**, even though expected attempts equal 5. The **most likely** single value of \(N\) is actually **1**, because \(P(N=k)\) decreases as \(k\) grows.

### 11.4. Capping Retries Changes the Problem

If the service allows at most \(K=3\) attempts, the probability of succeeding at least once is:

\[
P(\text{succeed within 3 attempts})=1-(1-p)^3.
\]

With \(p=0.2\):

\[
1-0.8^3=0.488.
\]

Only about **48.8%** of requests succeed within three attempts. The actual attempts executed are \(M=\min(N,3)\), with expectation:

\[
E[M]=1+(1-p)+(1-p)^2=1+0.8+0.64=2.44.
\]

Never use \(E[N]=5\) as the expected attempt count **when a 3-attempt cap is imposed**—they are two different random variables.

In real networks, retries can depend on load, prior failures, and backoff policies; per-attempt success probabilities are unlikely to be independent or constant. The geometric distribution is an **illustrative model with explicit assumptions**, not a universal law for all retry mechanisms.

## 12. Expectation in Algorithm Analysis

### 12.1. "Expected Runtime" Is Expected Over Which Source of Randomness?

When saying an algorithm runs in expected \(O(n\log n)\) time, identify **what is random**:

- **Randomized algorithm:** Input is fixed, while the algorithm makes internal random choices (e.g., choosing a random pivot), so comparison count varies over those internal choices.
- **Average-case analysis over an input distribution:** The algorithm may be completely deterministic, while inputs are drawn from an assumed probability distribution.
- **System model:** Runtime may fluctuate with caches, network load, OS scheduling, or hardware contention, even for identical inputs.

These three types of expectation are not interchangeable. Always state **the random variable, domain, distribution or assumptions, and measured quantity**.

### 12.2. Quicksort and Worst-Case Behavior

A **randomized-pivot quicksort** has expected \(O(n\log n)\) comparisons in the standard model with distinct keys and properly uniform random pivots.

Even so, sequences of pivot choices still exist that trigger \(O(n^2)\) comparisons. Hence:

\[
\text{Expected }O(n\log n)
\quad\not\Rightarrow\quad
\text{every execution is }O(n\log n).
\]

Expected-time analysis averages over **random choices**; it does not eliminate worst-case executions.

### 12.3. Hash Tables: Distinguishing Expected from Amortized Cost

Hash tables are commonly described as having **expected** \(O(1)\) lookup or update under an appropriate hashing model and controlled load factor. Yet if many keys collide into the same slot, an operation can take much longer; under some collision strategies, worst-case time can be \(O(n)\).

Distinguish:

- **Expected cost:** averaged over a stated probability distribution or internal random choices.
- **Worst-case cost:** maximum across all considered cases.
- **Amortized cost:** cost averaged across **a sequence of operations**, not necessarily involving probability. For instance, a dynamic array occasionally copies data when growing, yet proportional capacity growth can yield \(O(1)\) amortized insertion.

**Amortized \(O(1)\) does not mean every operation is \(O(1)\), nor does it mean expected \(O(1)\).** They are distinct kinds of guarantees.

### 12.4. Expectation Is Not a Deadline Guarantee

If a job has \(E[T]=100\) ms, you **cannot** infer that every run finishes within 100 ms, or even that 99% do. Real-time systems care about **upper bounds** or deadline-miss probabilities.

For non-negative time \(T\ge0\) with finite expectation, **Markov's inequality** states:

\[
P(T\ge a)\le\frac{E[T]}a,\qquad a>0.
\]

For cache latency with \(E[T]=22\) ms:

\[
P(T\ge110\text{ ms})\le\frac{22}{110}=0.2.
\]

This is merely a **20% upper bound**, not an exact 20% probability. In the cache model, the actual probability is 0.1 since only the 202 ms case exceeds 110 ms. Tighter guarantees require knowing more about the distribution, quantiles, or stronger assumptions.

## 13. Estimating Expectation from Real Data

In textbook exercises, probability distributions are given upfront. In running systems, we typically only observe **samples** and must estimate distributions and expectations.

### 13.1. Is the Sample Representative of Reality?

Suppose monitoring logs only successful requests. The average latency from those logs is:

\[
E[T\mid\text{success}],
\]

which need not equal:

\[
E[T\mid\text{all sent requests}].
\]

If failed requests typically hit long timeouts, averaging only successful ones **underestimates** real latency and omits part of the distribution.

Similarly, sampling only during off-peak hours cannot automatically represent peak hours. Clarify:

- **Target population:** all requests, one request type, one user cohort, or one time window?
- **Sampling method:** uniform random, time-based, or filtered by a condition?
- **Unit of observation:** per request, per user, per session, or per server?
- **Weighting:** should a low-traffic server and a high-traffic server carry equal weight?
- **Stationarity:** do hit/miss rates and latencies shift across hours or software releases?

### 13.2. Averages Hide Tail Risk

When measuring performance, also consider:

| Metric | Practical question |
|---|---|
| Mean | What is total expected time or resource consumption? |
| Median | What latency does at least half of traffic experience? |
| p95/p99 | How high are slow tail requests? |
| \(P(T>a)\) | What fraction violates latency target \(a\)? |
| Variance/std | How wide is spread around the mean? |
| Error rate | What fraction of requests fail? |
| Conditional groups | How do slow networks or heavy queries perform? |

For SLA-backed systems, compute deadline-compliance rates from observations while reporting confidence intervals or estimation uncertainty on limited samples. Never treat p99 from a handful of observations as a hard guarantee.

### 13.3. Expected Cost Differs from Cost at Expected Time

When a request incurs a nonlinear cost as a function of time, distinguish:

\[
E[c(T)] \quad\text{vs.}\quad c(E[T]).
\]

Example penalty rule:

\[
c(T)=
\begin{cases}
0,&T\le100\text{ ms},\\
100,&T>100\text{ ms}.
\end{cases}
\]

For the cache model, \(E[c(T)]=0.9(0)+0.1(100)=10\) penalty units per request, whereas \(c(E[T])=c(22)=0\). Plugging **expected latency** into a **threshold penalty rule** ignores slow tail cases and yields the wrong cost estimate.

## 14. Examples in Networking, Databases, and Operating Systems

### 14.1. Networking: Packet Loss and Retries

In networking, we may define variables:

- \(L\): dropped packets out of 100 packets.
- \(N\): transmission attempts until acknowledgment.
- \(T\): total wait time including retries.

Even if expected packet loss is only 2, a short transmission is not guaranteed to lose only 2 packets. If packets drop in **bursts**, consecutive loss and timeout risks can be much higher than in an independent model. When analyzing retries, examine the **distribution of attempt counts** and **backoff schedules**, rather than multiplying single-attempt expectation if per-attempt cost changes across attempts.

### 14.2. Databases: Returned Row Count Is Not a Fixed Constant

Suppose each of \(n\) rows in a table matches a filter with probability \(p\) under a statistical model. Let \(I_i=1\) if row \(i\) matches, else 0. Total matching rows:

\[
R=\sum_{i=1}^n I_i,\quad E[R]=\sum_iP(I_i=1).
\]

If every row has probability \(p\), then \(E[R]=np\) **even when indicators are not independent**. Yet the actual row count of a specific query can differ from \(np\); query optimizers must also inspect value distributions and column correlations to choose execution plans.

Selectivity and cardinality estimates are **distributional estimates**, not promises that every query returns the exact expected row count.

### 14.3. Operating Systems: CPU Wait Time

A process may receive CPU time almost immediately or wait longer when the system is busy. Wait time is a random variable when workload and scheduling policies introduce uncertainty.

Average wait time helps evaluate resource utilization, yet proves neither **maximum latency** nor **fairness** for all processes. When designing a scheduler, consider wait-time distributions, priorities, **starvation**, and hard deadlines.

### 14.4. Decision-Making with Average Costs: Risk Does Not Vanish

Two choices can have **identical expected payoff** while one carries huge variance. Rational decisions also depend on budget, downside risk, deadlines, and risk tolerance.

A player caring solely about **expected value** may decide by \(E[X]\). A service with limited capital facing insolvency risk cares about **the probability of excessive shortfall**, not just expected profit. Expectation is an important summary metric, yet it does not capture every requirement by itself.

## 15. Python Illustrations: Computing Expectation and Simulating Outcomes

Simulation illustrates the difference between **theoretical distribution**, **a single trial**, and **averages over many trials**. It does not replace probabilistic proofs, yet builds intuition and helps catch modeling bugs.

### 15.1. Computing Expectation Directly from a Distribution

~~~python
# Cache latency with two possible values.
values_ms = [2, 202]
probabilities = [0.9, 0.1]

expected_ms = sum(
    x * p for x, p in zip(values_ms, probabilities)
)

variance_ms2 = sum(
    p * (x - expected_ms) ** 2
    for x, p in zip(values_ms, probabilities)
)

print(expected_ms)   # 22.0
print(variance_ms2)  # 3600.0
~~~

To interpret a table as a **valid probability distribution**, weights must be non-negative and sum to 1. In a general-purpose function, also validate matching lengths, finite values, consistent units, and avoid arbitrary rounding without an explicit rule.

### 15.2. Simulating Many Independent Requests

~~~python
import random
import statistics

rng = random.Random(2026)

def simulated_latency_ms() -> int:
    return 2 if rng.random() < 0.9 else 202

for n in (1, 10, 100, 10_000):
    observations = [
        simulated_latency_ms()
        for _ in range(n)
    ]
    sample_mean = statistics.mean(observations)
    observed_slow_rate = sum(x > 100 for x in observations) / n

    print(
        f"n={n:5d}, "
        f"mean={sample_mean:8.3f} ms, "
        f"slow_rate={observed_slow_rate:.3f}"
    )

print("Theoretical expectation: 22 ms")
print("Theoretical slow rate: 0.1")
~~~

The program does not pin sample means to 22 ms. At \(n=1\), the sample mean can only be **2 or 202**. As \(n\) grows, sample means **tend to stabilize** around 22 ms when i.i.d. assumptions hold.

`random.Random(2026)` sets a **seed** so the pseudorandom sequence is reproducible in appropriate environments; a seed does not make a simulation result a theorem or guarantee real-world outcomes. This pseudorandom generator is also **unsuitable for security**, such as keys, tokens, or unpredictable draws.

### 15.3. Sample Means Can Look Very Different from Expectation

With 10 requests:

- With zero misses, all 10 values are 2 ms; sample mean is 2 ms.
- With exactly one miss, sample mean is 22 ms.
- With two misses, sample mean is 42 ms.

With miss probability 0.1 and independent trials, the probability of **exactly one miss** is:

\[
P(K=1)=\binom{10}{1}(0.1)(0.9)^9\approx0.3874.
\]

Thus a 10-request batch has a sample mean of 22 ms only about **38.7%** of the time, even though theoretical expectation is exactly 22 ms. Batches averaging 2 ms or 42 ms are completely consistent with the model.

### 15.4. Use Assumptions to Predict, Use Data to Verify

A practical workflow:

1. Define the measured variable, units, and set of possible outcomes.
2. Specify or estimate probabilities of outcomes.
3. Compute expectation, standard deviation, and key threshold-exceedance probabilities.
4. Simulate when studying distributions of **sums**, **sample means**, or **multi-step processes**.
5. Compare against real observations; if discrepancies are large, audit **assumptions** about independence, stationarity, and sampling.
6. Decide using appropriate metrics: mean, p99, deadline-miss rate, expected cost, or risk limits.

## 16. Common Misinterpretations

| Misconception | Why it is wrong | Accurate interpretation |
|---|---|---|
| "The die's expectation is 3.5, so we'll roll 3.5." | A die only outputs integers 1–6. | 3.5 is the weighted average of the distribution. |
| "Expected loss is 2 packets, so exactly 2 will drop." | Packet loss is random; expectation does not fix individual runs. | 0, 1, 2, or more packets may drop. |
| "Average 22 ms means most requests take 22 ms." | Distributions can be heavily skewed. | Inspect per-value probabilities, median, and tail. |
| "Law of large numbers pulls the next outcome toward the mean." | The law governs long-run averages, not the next single outcome. | An independent next trial keeps the same distribution. |
| "Ten tails in a row means heads must come next." | Confuses independence with compensation. | For a fair independent coin, next heads stays 1/2. |
| "Adding expectations requires independence." | Linearity of expectation needs no independence. | \(E[X+Y]=E[X]+E[Y]\) whenever expectations are finite. |
| "You can multiply expectations for any two variables." | \(E[XY]\ne E[X]E[Y]\) in general. | Requires suitable conditions such as independence. |
| "Expected penalty equals penalty at expected time." | Penalties can be nonlinear or thresholded. | Compute \(E[c(T)]\) from the distribution of \(T\). |
| "Equal means imply equivalent systems." | Variances and tail risks can differ dramatically. | Compare p95/p99, error rates, and threshold violations too. |
| "Expected \(O(n\log n)\) algorithm runs that fast every time." | Expectation does not rule out worst cases. | Distinguish expected, worst-case, and amortized costs. |
| "Averaging successful requests reflects all requests." | Sample may suffer selection bias. | Specify target population and sampling properly. |
| "Capping retries at 3 still leaves expected attempts at 1/p." | The cap defines a different random variable. | Compute expectation for the **capped** process. |

## 17. Practice Exercises with Guided Solutions

### Exercise 1 — Two Coin Tosses

Toss a fair coin **twice independently**; let \(X\) be the number of heads.

**Task:** Give the distribution of \(X\), compute \(E[X]\), and find \(P(X=1)\).

**Solution:** Sample space is \(NN,NS,SN,SS\), each with probability \(1/4\). Hence \(P(X=0)=1/4\), \(P(X=1)=1/2\), \(P(X=2)=1/4\), \(E[X]=1\), and \(P(X=1)=1/2\). Expectation 1 does not guarantee two tosses will show exactly one head.

### Exercise 2 — Die and Unattainable Value

Roll a fair six-sided die; let \(Y\) be the face value.

**Task:** Compute \(E[Y]\) and \(P(Y>E[Y])\). Can the expected value occur in a single roll?

**Solution:**

\[
E[Y]=\frac{1+2+3+4+5+6}{6}=3.5,
\qquad
P(Y>3.5)=P(Y\in\{4,5,6\})=\frac12.
\]

No die face equals 3.5.

### Exercise 3 — Game with Negative Expectation

A player pays **5 units**; with probability \(1/4\) they receive **12**, otherwise nothing. Let \(G\) be net profit.

**Task:** Find the distribution, expectation, and probability of making a profit.

**Solution:** \(G=7\) with probability \(1/4\), \(G=-5\) with probability \(3/4\).

\[
E[G]=7(0.25)+(-5)(0.75)=1.75-3.75=-2.
\]

Probability of profit is \(25\%\). No single play loses exactly 2 units: that is only the expected net profit.

### Exercise 4 — Cache with Reduced Miss Rate

A cache service has hit latency 2 ms and miss latency 202 ms. After an improvement, miss probability drops to **2%**.

**Task:** Compute expected latency, probability of exceeding 100 ms, median, and theoretical p99.

**Solution:**

\[
E[T]=0.98(2)+0.02(202)=6\text{ ms}.
\]

\(P(T>100)=0.02\); median is 2 ms. Since \(F_T(2)=0.98<0.99\), p99 under \(q_p=\inf\{t:F_T(t)\ge p\}\) is **202 ms**. Mean dropped sharply from 22 to 6 ms, yet p99 stays high due to the remaining 2% misses.

### Exercise 5 — Independent vs. Burst Packet Loss

Send 50 packets. Each packet has loss probability 0.02.

**Task:** Compute expected dropped packets. Can you write \(P(\text{no packets dropped})=0.98^{50}\) without further assumptions?

**Solution:** Using indicators, \(E[L]=50(0.02)=1\), **without needing independence**. The formula \(0.98^{50}\approx0.364\) holds only if the 50 packet-loss events are **independent** with loss probability 0.02 each. Under burst loss, the zero-loss probability can differ even though expected dropped packets remain 1.

### Exercise 6 — Average Time vs. Penalty Cost

A request takes 2 ms with probability 0.9 and 202 ms with probability 0.1. The system charges a 100-unit penalty if latency exceeds 100 ms, and 0 otherwise.

**Task:** Compute expected penalty cost. Why must you not plug \(E[T]=22\) into the penalty formula?

**Solution:** Expected penalty \(E[c(T)]=0.9(0)+0.1(100)=10\) units. Evaluating \(c(22)\) gives 0, which is wrong because it ignores the 10% slow requests. The cost rule is a threshold function, so expectation does not pass through it.

### Exercise 7 — Retrying Until Success

Each send succeeds with probability 0.25, independently and constantly across attempts. Let \(N\) be attempts until success.

**Task:** Compute \(E[N]\), \(P(N>3)\), and the probability of succeeding in at most three attempts.

**Solution:**

\[
E[N]=\frac1{0.25}=4,
\]

\[
P(N>3)=0.75^3=0.421875,
\]

\[
P(N\le3)=1-0.75^3=0.578125.
\]

Expectation 4 does not mean the fourth attempt is guaranteed to succeed; over 42% of cases have not succeeded after three attempts.

### Exercise 8 — Dependence and Variance

Let \(X\) be Bernoulli with \(P(X=1)=P(X=0)=0.5\), and set \(Y=X\).

**Task:** Compute \(E[X+Y]\) and \(\operatorname{Var}(X+Y)\). Compare with the case where \(X\) and \(Y\) are independent with the same Bernoulli(0.5) distribution.

**Solution:** \(E[X]=E[Y]=0.5\), so \(E[X+Y]=1\) in both cases. When \(Y=X\):

\[
X+Y=2X,\qquad
\operatorname{Var}(X+Y)=4(0.25)=1.
\]

When independent, \(\operatorname{Var}(X+Y)=0.25+0.25=0.5\). **Same expected sum, different variance.**

### Exercise 9 — Mean of a 10-Request Batch

The cache model has independent miss probability 0.1 per request, hit 2 ms, miss 202 ms.

**Task:** Find the probability that the sample mean of 10 requests equals **2 ms** and equals **22 ms**.

**Solution:** Sample mean equals 2 ms when there are zero misses:

\[
P(\overline T_{10}=2)=0.9^{10}\approx0.3487.
\]

Sample mean equals 22 ms when there is **exactly one miss**:

\[
P(\overline T_{10}=22)
=\binom{10}{1}(0.1)(0.9)^9
\approx0.3874.
\]

These two numbers show that \(E[\overline T_{10}]=22\) does not mean most 10-request batches average exactly 22 ms.

### Exercise 10 — Law of Large Numbers and the Next Outcome

Someone tosses a fair coin independently 100 times: 70 tails, 30 heads.

**Task:** What is the probability of heads on toss 101? Should we claim the next 100 tosses "must" produce more heads to pull the ratio toward 50%?

**Solution:** Probability of heads on toss 101 is still **0.5**, since tosses are independent. Nothing forces subsequent tosses to compensate. The law of large numbers states the long-run ratio approaches the true probability as trials grow under suitable assumptions; it imposes no constraint on a finite subsequent block.

### Exercise 11 — Algorithm Performance Analysis

An algorithm has expected runtime \(O(n\log n)\) and worst-case runtime \(O(n^2)\).

**Task:** Can we guarantee every input and every run finishes in time proportional to \(n\log n\)? What else must be reported if the system has deadlines?

**Solution:** No. State what distribution the expectation is taken over and how worst cases arise. For deadlines, also report **worst-case behavior, actual latency distribution, p99, or deadline-exceedance probability**, depending on system requirements. Never infer an absolute guarantee from expectation.

## 18. Checklist Before Using Expected Values

Before saying "on average it will be ...", ask:

- [ ] **What is the random variable?** Time, error count, retry count, cost, or another metric?
- [ ] **What are the units and range?** Are 0, negative values, infinity, or missing data included?
- [ ] **Where does the distribution come from?** Theoretical model, measurement, or assumption?
- [ ] **Does the expectation exist and stay finite?** Are there long-tail or extreme-value risks?
- [ ] **Are you talking about one outcome or the average of many?** Those two quantities answer different questions.
- [ ] **Are trials independent and identically distributed?** Which formulas depend on those conditions?
- [ ] **Is the average enough for a decision?** Do you also need variance, quantiles, or threshold-violation probabilities?
- [ ] **Was the metric measured on the right population?** Were failures, peak traffic, or sampling bias omitted?
- [ ] **Is the cost nonlinear or thresholded?** Are you confusing \(E[g(X)]\) with \(g(E[X])\)?
- [ ] **Are guarantees phrased accurately?** Never turn "expected" into "guaranteed", "every time", or "in all cases".

**Key takeaway:** expectation summarizes the **probabilistic center** of a random variable. It is invaluable for summing contributions, capacity planning, and average-cost analysis, yet **does not predict individual outcomes**. To judge stability, tail risk, failure probability, or deadlines, combine expectation with **the distribution and problem constraints**. That is how probability connects to computational thinking and reliable system design.
