# Geometric distribution and waiting time to first success

The geometric distribution describes the number of independent trials needed until the first success is encountered, when the probability of success on each trial always equals \(p\). This is the fundamental probability model for analyzing randomized algorithms that can repeat a step until a valid result is found.

If each trial succeeds with probability \(p\), the probability of having to wait more than \(k\) trials is:

\[
P(X>k)=(1-p)^k.
\]

The expected number of trials is:

\[
E[X]=\frac{1}{p},
\]

and the variance is:

\[
\operatorname{Var}(X)=\frac{1-p}{p^2}.
\]

These formulas give the average cost of repeating a randomized step. However, expectation does not describe all variability: we also need tail probabilities to answer how long the algorithm might have to run with small probability.

This lesson belongs to the **Probability in Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability, while also considering lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The focus here is modeling waiting time to success, computing expectation and variance, exploiting memorylessness, and converting probabilistic results into expected time bounds or high-probability bounds for algorithms.

## 1. Bernoulli repeated trials model

A Bernoulli trial has two outcomes:

- Success, occurring with probability \(p\).
- Failure, occurring with probability \(q=1-p\).

In the geometric model, we perform consecutive trials with the assumptions:

1. Trials are independent of one another.
2. Success probability on each trial is constant and equals \(p\).
3. Stop immediately after the first success.
4. \(0<p\le1\), so that success can occur.

Let \(X\) be the number of trials until the first success. Then \(X\) takes the values:

\[
X\in\{1,2,3,\ldots\}.
\]

This is the common convention in algorithm analysis: if the first trial succeeds, the number of trials is 1.

### 1.1. Intuitive example

Suppose an algorithm generates a random candidate, then checks the candidate. Each generation and check:

- Has probability \(p=1/4\) of producing a valid candidate.
- Has probability \(3/4\) of having to discard the candidate and retry.
- Generations are independent.

Some possible outcome sequences are:

~~~text
S                 -> X = 1
F, S              -> X = 2
F, F, S           -> X = 3
F, F, F, S        -> X = 4
~~~

Where S is success and F is failure. The algorithm does not know in advance when the success will occur; the geometric distribution describes the exact number of trials needed to wait.

### 1.2. Two counting conventions to distinguish

Some texts define the random variable as the number of failures before the first success. Call that variable \(Y\). Then:

\[
Y\in\{0,1,2,\ldots\},
\qquad
X=Y+1.
\]

The two variables differ by only one unit:

| Quantity | \(X\): trials until success | \(Y\): failures before success |
|---|---:|---:|
| Minimum value | 1 | 0 |
| Probability mass function | \(p(1-p)^{k-1}\), \(k\ge1\) | \(p(1-p)^k\), \(k\ge0\) |
| Expectation | \(1/p\) | \((1-p)/p\) |
| Variance | \((1-p)/p^2\) | \((1-p)/p^2\) |

When solving a problem, determine whether the variable counts trials or failures. Confusing the two conventions shifts the expectation by exactly one unit.

## 2. Probability mass function

For \(X=k\), we need:

- The first \(k-1\) trials all fail.
- The \(k\)-th trial succeeds.

Because trials are independent:

\[
\begin{aligned}
P(X=k)
&=q^{k-1}p\\
&=(1-p)^{k-1}p,
\qquad k=1,2,\ldots
\end{aligned}
\]

Therefore:

\[
\boxed{
P(X=k)=p(1-p)^{k-1},\quad k\ge1.
}
\]

### 2.1. Checking total probability

The sum of probabilities must equal 1:

\[
\begin{aligned}
\sum_{k=1}^{\infty}P(X=k)
&=\sum_{k=1}^{\infty}pq^{k-1}\\
&=p\sum_{j=0}^{\infty}q^j\\
&=p\cdot\frac{1}{1-q}\\
&=p\cdot\frac{1}{p}\\
&=1.
\end{aligned}
\]

Here we used the infinite geometric series sum, with \(0\le q<1\).

### 2.2. Probability of succeeding on exactly the k-th trial

For example, with \(p=0.2\), the probability of succeeding on exactly the 3rd trial is:

\[
P(X=3)=0.2(0.8)^2=0.128.
\]

This is not the probability of having succeeded within 3 trials. It is the probability that the first two trials fail and the third succeeds.

## 3. Cumulative distribution function and probability of waiting long

The cumulative distribution function (CDF) gives the probability that success occurs no later than trial \(k\):

\[
F_X(k)=P(X\le k).
\]

For \(k\) a non-negative integer:

\[
\begin{aligned}
P(X\le k)
&=1-P(X>k)\\
&=1-q^k.
\end{aligned}
\]

Therefore:

\[
\boxed{
P(X\le k)=1-(1-p)^k,\quad k\ge0.
}
\]

The probability of not having succeeded after \(k\) trials is:

\[
\boxed{
P(X>k)=q^k=(1-p)^k.
}
\]

This is the most important tail formula when analyzing waiting times.

### 3.1. Example: probability of completing within a trial budget

Suppose each trial has success probability \(p=0.2\). After 10 trials:

\[
P(X>10)=0.8^{10}\approx0.1074.
\]

Therefore:

\[
P(X\le10)=1-0.8^{10}\approx0.8926.
\]

There is about an 89.26% chance the algorithm has succeeded within at most 10 trials, under the assumed model.

This result should not be interpreted as claiming the algorithm is guaranteed to finish within 10 trials. There remains roughly a 10.74% probability of having to continue.

### 3.2. Probability of waiting at least r more trials

If \(k\) trials have already been attempted without success, the probability of needing more than \(r\) additional trials will be analyzed using memorylessness in a later section. In the independent model, the result equals \(q^r\), independent of how many failures have occurred.

## 4. Expected number of trials

The expectation \(E[X]\) is the average number of trials when repeating the experiment very many times under the same model. For the geometric distribution:

\[
\boxed{E[X]=\frac{1}{p}.}
\]

There are two ways to derive this formula.

### 4.1. Method 1: Using the tail sum

For a non-negative integer random variable, the expectation can be written as the sum of tail probabilities:

\[
E[X]=\sum_{k=0}^{\infty}P(X>k).
\]

Since \(P(X>k)=q^k\):

\[
\begin{aligned}
E[X]
&=\sum_{k=0}^{\infty}q^k\\
&=\frac{1}{1-q}\\
&=\frac{1}{p}.
\end{aligned}
\]

This method is very useful in algorithm analysis because sometimes we can directly bound the probability that the algorithm has not terminated without knowing the full probability mass function.

### 4.2. Method 2: Using a recursive equation

Let \(E\) be the expected number of trials from the start.

The first trial is always executed, contributing 1. Afterward:

- With probability \(p\), it succeeds and stops.
- With probability \(q\), it fails and the problem returns to the initial state, with remaining expectation still \(E\).

Therefore:

\[
E=1+qE.
\]

It follows that:

\[
pE=1
\quad\Longrightarrow\quad
\boxed{E=\frac{1}{p}.}
\]

This equation is an example of first-step analysis of expectation.

### 4.3. Interpretation by scale of p

| Success probability per trial \(p\) | Expected number of trials \(1/p\) |
|---:|---:|
| 1 | 1 |
| \(1/2\) | 2 |
| \(1/4\) | 4 |
| \(1/10\) | 10 |
| \(1/100\) | 100 |
| \(1/n\) | \(n\) |
| \(1/n^2\) | \(n^2\) |

If the success probability depends on input size \(n\), the expectation also depends on \(n\). For example, \(p(n)=1/n\) leads to \(E[X]=n\); \(p(n)=1/n^2\) leads to \(E[X]=n^2\).

## 5. Variance and standard deviation

Expectation only gives the average. To describe dispersion around the average, we use variance:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2.
\]

For the geometric distribution under the trial-counting convention:

\[
\boxed{
\operatorname{Var}(X)=\frac{1-p}{p^2}.
}
\]

The standard deviation is:

\[
\boxed{
\sigma_X=\frac{\sqrt{1-p}}{p}.
}
\]

### 5.1. Deriving variance via generating functions

With \(P(X=k)=pq^{k-1}\), the probability generating function is:

\[
G_X(z)=E[z^X]
=\sum_{k=1}^{\infty}pq^{k-1}z^k
=\frac{pz}{1-qz}.
\]

Differentiating:

\[
G'_X(z)=\frac{p}{(1-qz)^2}.
\]

At \(z=1\):

\[
E[X]=G'_X(1)=\frac{p}{(1-q)^2}=\frac{1}{p}.
\]

Second derivative:

\[
G''_X(z)=\frac{2pq}{(1-qz)^3}.
\]

It follows that:

\[
E[X(X-1)]=G''_X(1)=\frac{2q}{p^2}.
\]

Since \(X^2=X(X-1)+X\):

\[
E[X^2]=\frac{2q}{p^2}+\frac{1}{p}
=\frac{2-p}{p^2}.
\]

Therefore:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\frac{2-p}{p^2}-\frac{1}{p^2}\\
&=\frac{1-p}{p^2}.
\end{aligned}
\]

### 5.2. Example

With \(p=1/4\):

\[
E[X]=4,
\]

\[
\operatorname{Var}(X)
=\frac{3/4}{(1/4)^2}=12,
\]

and:

\[
\sigma_X=\sqrt{12}\approx3.464.
\]

The standard deviation is quite large relative to the expectation. Therefore, knowing the average is 4 does not mean most runs finish right around the 4th trial. One must also examine the distribution and tail probabilities.

## 6. Memoryless property

The geometric distribution has the memoryless property: if trials are independent and the success probability is constant, having already failed many times does not change the distribution of the remaining waiting count. The conditional proof below considers \(0<p<1\), so that the event of having failed \(m\) times has positive probability. If \(p=1\), success occurs immediately on the first trial and there is no remaining waiting time after a failure.

For \(m,n\ge0\):

\[
P(X>m+n\mid X>m)=P(X>n).
\]

Proof:

\[
\begin{aligned}
P(X>m+n\mid X>m)
&=\frac{P(X>m+n)}{P(X>m)}\\
&=\frac{q^{m+n}}{q^m}\\
&=q^n\\
&=P(X>n).
\end{aligned}
\]

This means: after having failed \(m\) times, the probability of having to wait more than \(n\) additional trials is identical to the initial probability of having to wait more than \(n\) trials.

### 6.1. Example with a retry algorithm

An algorithm has a 10% success probability on each independent trial.

Suppose it has already failed 20 times. The probability of needing more than 5 additional trials is still:

\[
0.9^5\approx0.59049.
\]

This number is the same as the initial probability of having to wait more than 5 trials. The twenty prior failures do not make the next trial less favorable under the independent model.

### 6.2. Memorylessness does not mean all runs are alike

Memorylessness is a conditional probability identity. It does not say that already spent time is refunded, nor does it guarantee the next trial succeeds.

It only says that the distribution of the **remaining waiting time** equals the distribution of the waiting time from the beginning, when the model's assumptions continue to hold.

## 7. Tail bounds and high-probability running time

In algorithm analysis, expectation is often not enough. An application may need to know the probability that the running time exceeds a budget \(k\).

For the geometric distribution:

\[
P(X>k)=(1-p)^k.
\]

We have the inequality:

\[
1-p\le e^{-p}
\quad\text{for }0\le p\le1.
\]

Therefore:

\[
\boxed{
P(X>k)\le e^{-pk}.
}
\]

This is the exponential tail bound. The probability of waiting long decreases exponentially as the number of trials increases.

### 7.1. Choosing the number of trials so failure probability is at most delta

To make the probability of not having succeeded after \(k\) trials at most \(\delta\), require:

\[
(1-p)^k\le\delta.
\]

With \(0<p<1\) and \(0<\delta<1\), taking logarithms:

\[
k\ln(1-p)\le\ln\delta.
\]

Since \(\ln(1-p)<0\), dividing both sides reverses the inequality:

\[
k\ge\frac{\ln\delta}{\ln(1-p)}.
\]

The smallest integer number of trials satisfying the condition is:

\[
\boxed{
k_\delta=
\left\lceil
\frac{\ln\delta}{\ln(1-p)}
\right\rceil.
}
\]

Using the simpler exponential bound, we can choose:

\[
\boxed{
k\ge\frac{1}{p}\ln\frac{1}{\delta}.
}
\]

Then \(P(X>k)\le\delta\).

### 7.2. High-probability time notation

If a single trial has cost at most \(t(n)\), then after \(k\) trials the total cost does not exceed \(k\,t(n)\). Choose:

\[
k=O\left(\frac{1}{p}\log\frac{1}{\delta}\right)
\]

to obtain:

\[
P\left(
T>
O\left(
\frac{t(n)}{p}\log\frac{1}{\delta}
\right)
\right)\le\delta.
\]

This is a form of high-probability time bound. It is stronger than stating only expectation because it gives a time level that the algorithm exceeds with only very small probability.

### 7.3. Example

Suppose \(p=0.1\), and we want the probability of not having succeeded to be less than or equal to \(0.01\).

Using the exponential bound:

\[
k\ge\frac{1}{0.1}\ln(100)
\approx46.052.
\]

Choosing \(k=47\) trials suffices under this bound. The exact bound from the logarithm of \(1-p\) may yield a smaller count, but the exponential bound is easy to use and usually good enough.

## 8. Applications in randomized algorithms

The geometric distribution appears when an algorithm repeats independent trials, each having a controlled success probability.

### 8.1. Las Vegas algorithms with a retry step

A Las Vegas algorithm always answers correctly, yet its running time is a random variable. A common pattern:

1. Generate a random choice.
2. Check the choice.
3. If the choice is valid, continue or return the result.
4. If invalid, discard the choice and try again.

If each trial succeeds independently with probability \(p\), the number of trials to success follows a geometric distribution. Hence:

\[
E[\text{number of trials}]=\frac{1}{p}.
\]

If each trial has cost at most \(t(n)\), the expected time is bounded by:

\[
E[T(n)]\le\frac{t(n)}{p}.
\]

This is how probability is converted into expected running-time analysis.

### 8.2. Finding a candidate satisfying a condition

Suppose an algorithm randomly samples a configuration from a candidate set. Each independent sample has probability at least \(p\) of satisfying the condition.

If sampling with replacement and each draw uses the same distribution, the waiting time to a valid sample follows a geometric model when the probability equals \(p\). If the probability is only guaranteed to be at least \(p\), we can use tail bounds and expectation bounds under the minimum success probability.

Note the sampling conditions:

- Sampling with replacement usually yields independent trials if each uses an independent random generator.
- Sampling without replacement alters the candidate set; the success probability may change after each draw.
- If a failure modifies the algorithm's state, the probability of the next trial may no longer equal \(p\).

One must not call every retry procedure a geometric distribution if the success probability does not remain constant or the trials are not independent.

### 8.3. Randomized restart

A search algorithm can run from a random starting state. If a single run has probability \(p\) of finding a solution within time budget \(t(n)\), we can restart after the budget expires.

If runs are independent and each succeeds with probability \(p\), the number of restarts until success is geometric:

\[
E[N]=\frac{1}{p}.
\]

The maximum expected time under the model where each run costs \(t(n)\) is:

\[
E[T]\le\frac{t(n)}{p}.
\]

Restarting can help turn an algorithm with widely varying running time into a procedure with a clear per-trial time bound. However, choosing the restart budget requires balancing single-run success probability against reinitialization cost.

## 9. When success probability is only lower-bounded

In many algorithms, success probability may depend on state. We do not necessarily need a fixed probability, provided each trial has conditional success probability at least \(p\), regardless of prior failure history.

Specifically, let \(F_i\) be the event of failure at the \(i\)-th trial. Suppose:

\[
P(F_i\mid F_1,\ldots,F_{i-1})\le1-p.
\]

Then:

\[
\begin{aligned}
P(F_1\cap\cdots\cap F_k)
&=\prod_{i=1}^{k}
P(F_i\mid F_1,\ldots,F_{i-1})\\
&\le(1-p)^k.
\end{aligned}
\]

Therefore:

\[
P(\text{not yet succeeded after }k\text{ trials})
\le(1-p)^k
\le e^{-pk}.
\]

This is a useful extension: trials do not need to be completely independent, yet the conditional failure probability at each step must be upper-bounded by \(1-p\).

### 9.1. Expectation bound from minimum success probability

Let \(N\) be the number of trials until success. Using the tail sum:

\[
E[N]=\sum_{k=0}^{\infty}P(N>k).
\]

By the bound just proved:

\[
\begin{aligned}
E[N]
&\le\sum_{k=0}^{\infty}(1-p)^k\\
&=\frac{1}{p}.
\end{aligned}
\]

Therefore:

\[
\boxed{E[N]\le\frac{1}{p}.}
\]

This result holds even when the per-trial success probability varies, as long as the conditional success probability is always at least \(p\).

### 9.2. When success probability has no positive lower bound

If the conditional success probability can approach 0, we cannot conclude a finite expectation bound of the form \(1/p\) with fixed \(p\).

For example, if the success probability at trial \(i\) is \(p_i\) and trials are independent:

\[
P(N>k)=\prod_{i=1}^{k}(1-p_i).
\]

The expectation is:

\[
E[N]=\sum_{k=0}^{\infty}
\prod_{i=1}^{k}(1-p_i),
\]

if the sum converges. One must analyze the specific sequence \(p_i\); it cannot be replaced with a fixed probability without justification.

## 10. Per-trial time may vary

In practical algorithms, each trial does not always have the same cost. It may be necessary to separate the number of trials \(N\) and the cost \(C_i\) of the \(i\)-th trial:

\[
T=\sum_{i=1}^{N}C_i.
\]

If all trials have cost at most \(t(n)\), we immediately have:

\[
T\le N\,t(n).
\]

Taking expectation:

\[
E[T]\le t(n)E[N]\le\frac{t(n)}{p}.
\]

If each trial's cost is a random variable with expectation \(c\), and trial costs are independent of the stopping rule under appropriate assumptions, Wald's identity can be used to deduce:

\[
E[T]=cE[N]=\frac{c}{p}.
\]

However, one must not automatically multiply \(E[C]\) by \(E[N]\) if a trial's cost depends on whether that trial succeeds or fails, or depends on history altering the stopping time. When correlation exists, compute directly:

\[
E[T]
=
\sum_{i\ge1}
E[C_i\mathbf{1}_{\{N\ge i\}}],
\]

where \(\mathbf{1}_{\{N\ge i\}}\) equals 1 when the \(i\)-th trial is executed.

### 10.1. Example: different costs between success and failure

Suppose each trial has cost:

- \(c_s\) if it succeeds.
- \(c_f\) if it fails.

With independent trials and success probability \(p\), the expected number of failures before success is \(q/p\). Therefore:

\[
E[T]
=
c_f\frac{q}{p}+c_s.
\]

This formula separates the cost of the final successful trial from the cost of prior failed trials. If \(c_s=c_f=c\), it becomes \(c/p\).

## 11. Distinguishing the geometric distribution from other waiting models

Not every waiting time follows a geometric distribution.

### 11.1. Binomial distribution

The binomial distribution counts the **number of successes** in a fixed number of trials \(n\). The geometric distribution counts the **number of trials until the first success**.

| Model | Number of trials | Quantity counted |
|---|---|---|
| Binomial | Fixed \(n\) | Number of successes |
| Geometric | Continue until first success | Number of trials to wait |

### 11.2. Pascal / negative binomial distribution

If one must wait until \(r\) successes occur, the number of trials follows a Pascal (negative binomial) distribution, no longer simple geometric when \(r>1\).

With independent Bernoulli trials of success probability \(p\), the number of trials \(N_r\) until the \(r\)-th success has:

\[
E[N_r]=\frac{r}{p},
\qquad
\operatorname{Var}(N_r)=\frac{r(1-p)}{p^2}.
\]

The geometric distribution is the special case \(r=1\).

### 11.3. Coupon collector problem

In the coupon collector problem, each sample can produce a new type or an already seen type. The probability of receiving a new type changes with the number of collected types.

Because the success probability is not constant, the total waiting time is usually a sum of geometric variables with different parameters, rather than a single geometric variable.

With \(n\) equally likely types, the expected number of samples to collect all is:

\[
E[T]=nH_n,
\]

where \(H_n=1+\frac12+\cdots+\frac1n\) is the harmonic number.

### 11.4. Sampling without replacement

If selecting candidates from a finite set without replacement, the success probability changes after each failure. Waiting time may follow a hypergeometric model or another finite model.

Only when the success probability is held constant and the trials are independent do we use the geometric distribution directly.

## 12. Example: analyzing a retry algorithm

Consider an algorithm that generates a random structure and checks whether the structure satisfies a condition.

Suppose:

- Each generation and check costs at most \(O(n^2)\).
- Each independent structure has probability at least \(p(n)=1/n\) of satisfying the condition.
- When the structure is invalid, the algorithm discards it and regenerates.
- When valid, the algorithm stops and returns the structure.

### 12.1. Expected time

The expected number of trials does not exceed:

\[
E[N]\le\frac{1}{p(n)}=n.
\]

Each trial costs \(O(n^2)\), so:

\[
E[T(n)]\le O(n^2)\cdot n
=O(n^3).
\]

This is the expected time bound of the algorithm.

### 12.2. High-probability bound

To ensure the probability of not yet finding a valid structure after \(k\) trials does not exceed \(n^{-c}\), choose:

\[
k\ge\frac{1}{p(n)}\ln(n^c)
=cn\ln n.
\]

Then:

\[
P(N>cn\ln n)\le n^{-c}.
\]

Since each trial costs \(O(n^2)\), with probability at least \(1-n^{-c}\), the time does not exceed:

\[
O(n^3\log n).
\]

This result differs from the \(O(n^3)\) expectation bound: the high-probability bound has an extra \(\log n\) factor to make the threshold-exceedance probability small in \(n\).

## 13. Simulation and empirical checking

The geometric model can be checked by simulation:

1. Choose success probability \(p\).
2. Repeat many independent experiments.
3. In each experiment, generate Bernoulli outcomes until success.
4. Record the trial count \(X\).
5. Compare observed mean and frequencies with theoretical formulas.

Pseudocode:

~~~text
SIMULATE_GEOMETRIC(p, repetitions):
    samples = empty list

    repeat repetitions times:
        trials = 0

        while true:
            trials = trials + 1

            if random_bernoulli(p) == SUCCESS:
                break

        append trials to samples

    return samples
~~~

Quantities that can be compared:

- Sample mean against \(1/p\).
- Sample variance against \((1-p)/p^2\).
- Frequency of \(X>k\) against \((1-p)^k\).
- Frequency of succeeding within at most \(k\) trials against \(1-(1-p)^k\).

Simulation is useful for detecting implementation bugs or checking intuition. It does not replace a proof: a finite number of simulations can produce random error and does not prove a bound holds for all inputs.

## 14. Assumptions to check before using the geometric distribution

Before applying the formulas, confirm:

1. **Definition of success:** which event is success? Is there a clear verification criterion?
2. **Success probability:** is \(p\) constant, or does it at least have a positive lower bound?
3. **Independence:** does the outcome of a later trial depend on earlier outcomes?
4. **Stopping rule:** does the algorithm stop at the first success or require multiple successes?
5. **Per-trial cost:** does each trial have fixed, bounded, or random cost?
6. **Does state change:** does a failure alter the distribution of the next trial?
7. **Is never succeeding possible:** if \(p=0\), the waiting time is infinite.
8. **Quantity to report:** expectation, variance, tail probability, or high-probability bound?

If probability is constant and trials are independent, use the geometric distribution directly. If only a conditional success probability of at least \(p\) is available, use the corresponding tail and expectation bounds. If probability changes without a lower bound, analyze the product of failure probabilities step by step.

## 15. Common mistakes

- **Confusing number of trials with number of failures.** The two variables differ by one unit; state the convention clearly.
- **Using \(p\) instead of \(1-p\) in failure probability.** The probability of waiting more than \(k\) trials is \((1-p)^k\).
- **Writing \(P(X=k)=p(1-p)^k\) for the trial-counting variable.** That formula corresponds to the number of failures before success.
- **Thinking expectation is a hard limit.** \(E[X]=1/p\) does not mean every run finishes within \(1/p\) trials.
- **Ignoring tail probabilities.** When a guarantee on budget-exceedance probability is needed, compute \(P(X>k)\).
- **Assuming independence without checking.** Sampling without replacement or updating state can cause probabilities to change.
- **Using the geometric distribution for multiple successes.** Waiting until the \(r\)-th success usually requires the Pascal distribution.
- **Confusing with coupon collector.** The probability of receiving a new type changes with state, so waiting time is not a single geometric variable.
- **Multiplying two expectations arbitrarily.** \(E[N]E[C]\) can be used only under appropriate conditions on independence or stopping theorems.
- **Not considering \(p=0\).** Without a positive success probability, finite waiting time cannot be inferred.
- **Ignoring restart cost.** If restarting has its own cost, add it to the per-trial cost.
- **Using simulation instead of proof.** Empirical data only checks observed behavior, not prove probabilistic bounds.

## 16. Self-check exercises

1. Define variable \(X\) as the number of trials until the first success. What values does \(X\) take?
2. Write the probability mass function \(P(X=k)\).
3. What is the probability of not having succeeded after \(k\) trials?
4. Compute \(E[X]\) when \(p=0.25\).
5. Compute the variance when \(p=0.5\).
6. Prove the memoryless property of the geometric distribution.
7. With \(p=0.1\), write an upper bound on the probability of not having succeeded after \(k\) trials.
8. To keep the probability of not having succeeded at most \(\delta\), what is the minimum \(k\) to choose by the exact formula?
9. If each trial has cost at most \(t(n)\), bound the expected time.
10. If the conditional success probability on each trial is always at least \(p\), yet not independent, what tail bound do we still have?
11. Distinguish the geometric distribution from the binomial distribution.
12. Why does the coupon collector problem not have a single geometric distribution?
13. If the success probability equals 0, does the waiting time have a finite expectation?
14. When trial cost depends on success or failure, what must be analyzed?

**Suggested answers**

1. \(X\in\{1,2,3,\ldots\}\).
2. \(P(X=k)=p(1-p)^{k-1}\), for \(k\ge1\).
3. \(P(X>k)=(1-p)^k\).
4. \(E[X]=1/0.25=4\).
5. \((1-p)/p^2=0.5/0.25=2\).
6. Use the ratio \(P(X>m+n)/P(X>m)=(1-p)^n=P(X>n)\).
7. \(P(X>k)=0.9^k\le e^{-0.1k}\).
8. \(k_\delta=\left\lceil\ln(\delta)/\ln(1-p)\right\rceil\).
9. \(E[T]\le t(n)/p\).
10. \(P(N>k)\le(1-p)^k\le e^{-pk}\).
11. Binomial counts successes in a fixed number of trials; geometric counts trials until the first success.
12. The probability of receiving a new type decreases as more types are collected, so it is not constant.
13. No. If \(p=0\), success never occurs and the waiting time is infinite.
14. One must compute the expected total cost conditioned on the trials actually executed; do not automatically multiply two expectations.

## 17. Key takeaways

The geometric distribution describes the number of independent trials needed to wait until the first success, with constant success probability \(p\):

\[
P(X=k)=p(1-p)^{k-1},\quad k\ge1.
\]

Key formulas:

\[
E[X]=\frac1p,
\qquad
\operatorname{Var}(X)=\frac{1-p}{p^2},
\]

\[
P(X>k)=(1-p)^k\le e^{-pk}.
\]

Memorylessness allows treating the remaining wait as a fresh experiment. In algorithm analysis, if each trial costs at most \(t(n)\), expected time does not exceed \(t(n)/p\); to make the probability of not having succeeded smaller than \(\delta\), \(O((1/p)\log(1/\delta))\) trials can be used. Always check assumptions of independence, success probability, stopping rule, and per-trial cost before applying the model.
