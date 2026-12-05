# Geometric distribution and trials until first success

In many random processes, we repeat the same trial until we receive a successful outcome for the first time. A packet is retransmitted until acknowledged, an algorithm tests candidates until a solution is found, or a sensor samples until a signal is detected. A natural question is: how many trials must we wait for the first success?

The **geometric distribution** models the number of trials until the first success when each trial has the same probability of success and the trials are independent. It is a fundamental discrete distribution with a simple probability formula, an easily computed expected value, and a remarkable property called **memorylessness**.

This lesson belongs to the **Probability Distributions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures.

After this lesson, learners can:

- Identify when a process can be modeled by a geometric distribution.
- Distinguish the number of trials until the first success from the number of failures before the first success.
- Write the probability mass function, cumulative distribution function, and the probability of waiting longer than a given number of trials.
- Compute the expected value, variance, and quantiles of the waiting time.
- Prove and explain the memoryless property.
- Use the geometric distribution to evaluate the number of trials, retransmissions, and waiting time in algorithms.
- Simulate a geometric random variable and check empirical results.
- Recognize the assumptions under which the geometric model is no longer appropriate.

## 1. Repeated Bernoulli trial model

A **Bernoulli trial** has exactly two outcomes as classified by the problem:

- Success, denoted \(S\).
- Failure, denoted \(F\).

Let \(p\) be the probability of success in a single trial. Then the probability of failure is:

\[
q=1-p.
\]

We consider a sequence of trials satisfying:

1. The trials are independent of each other.
2. The probability of success on each trial equals \(p\).
3. The process continues until the first success.

The first condition ensures that outcomes of previous trials do not change the success probability of the next trial. The second condition ensures that the probability does not change over time. Both are required for the standard geometric model.

### 1.1. Random variable counting the number of trials

Define:

\[
X=\text{number of trials until the first success}.
\]

If it succeeds on the very first trial, \(X=1\). If the first fails and the second succeeds, \(X=2\). If it has to fail three times before succeeding, \(X=4\).

Therefore, the domain of values is:

\[
X\in\{1,2,3,\ldots\}.
\]

For \(0<p\leq1\), \(X\) has a **geometric distribution with parameter \(p\)**, denoted:

\[
X\sim\operatorname{Geom}(p).
\]

In this lesson, the notation \(\operatorname{Geom}(p)\) always counts the number of trials, including the first successful trial.

### 1.2. Two common definitions

Some references define a geometric variable as the number of failures before the first success. In that case, the variable has the domain \(\{0,1,2,\ldots\}\).

| Counting convention | Variable | Domain of values | Mean value |
|---|---|---|---|
| Number of trials, including the success | \(X\) | \(1,2,\ldots\) | \(1/p\) |
| Number of failures before success | \(Y=X-1\) | \(0,1,\ldots\) | \((1-p)/p\) |

Both conventions describe the same random process, differing only in where counting starts. When reading formulas in books or libraries, check the convention to avoid an off-by-one discrepancy.

## 2. Probability mass function

For \(X=k\), we need:

- The first \(k-1\) trials all fail.
- The \(k\)-th trial succeeds.

Because the trials are independent, the probability of that outcome sequence is the product of the probabilities:

\[
P(X=k)=
\underbrace{q\cdot q\cdots q}_{k-1\text{ times}}\cdot p.
\]

Hence:

\[
\boxed{
P(X=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
}
\]

This is the **probability mass function** (PMF).

### 2.1. Example computing the probability at exactly the \(k\)-th trial

Suppose each trial succeeds with probability:

\[
p=0.2,\qquad q=0.8.
\]

The probability of succeeding for the first time on the fourth trial is:

\[
\begin{aligned}
P(X=4)
&=(0.8)^3(0.2)\\
&=0.1024.
\end{aligned}
\]

There is a 10.24% chance that the process fails on the first three trials and succeeds on the fourth trial.

### 2.2. Checking that total probability equals 1

A valid probability distribution must have the sum of probabilities over all values equal to 1:

\[
\begin{aligned}
\sum_{k=1}^{\infty}P(X=k)
&=\sum_{k=1}^{\infty}q^{k-1}p\\
&=p\sum_{j=0}^{\infty}q^j.
\end{aligned}
\]

For \(0<p\leq1\), we have \(0\leq q<1\). The geometric series sum is:

\[
\sum_{j=0}^{\infty}q^j=\frac{1}{1-q}=\frac1p.
\]

Therefore:

\[
\sum_{k=1}^{\infty}P(X=k)=p\cdot\frac1p=1.
\]

This confirms that the PMF allocates the entire probability mass across finite waiting possibilities.

### 2.3. Decay rule over trial numbers

For two consecutive values:

\[
P(X=k+1)=qP(X=k).
\]

If \(p\) is fixed and \(0<p<1\), the probability of succeeding for the first time at a later trial decreases geometrically. Each shift to one position later multiplies the probability by \(q=1-p\).

## 3. Cumulative distribution function

The cumulative distribution function (CDF) is:

\[
F_X(k)=P(X\leq k).
\]

The event \(X\leq k\) means that success appears within at most \(k\) trials.

We can compute this by summing the PMF:

\[
\begin{aligned}
P(X\leq k)
&=\sum_{j=1}^{k}q^{j-1}p\\
&=p(1+q+\cdots+q^{k-1})\\
&=1-q^k.
\end{aligned}
\]

Thus, for any integer \(k\geq1\):

\[
\boxed{
P(X\leq k)=1-(1-p)^k.
}
\]

If writing the CDF on the real number line:

\[
F_X(x)=
\begin{cases}
0,&x<1,\\
1-(1-p)^{\lfloor x\rfloor},&x\geq1.
\end{cases}
\]

This function is a step function because \(X\) only takes positive integer values.

### 3.1. Example: probability of succeeding within at most five trials

With \(p=0.2\):

\[
\begin{aligned}
P(X\leq5)
&=1-(1-0.2)^5\\
&=1-0.8^5\\
&=1-0.32768\\
&=0.67232.
\end{aligned}
\]

The probability of having a success within at most five trials is 67.232%.

## 4. Probability of having to wait longer

Sometimes the question is not “will it succeed before the \(k\)-th trial?” but “will we have to wait more than \(k\) trials?”.

The event \(X>k\) means that the first \(k\) trials all fail. By independence:

\[
\boxed{
P(X>k)=q^k=(1-p)^k,\qquad k=0,1,2,\ldots
}
\]

Similarly:

\[
P(X\geq k)=q^{k-1},\qquad k=1,2,\ldots
\]

We must distinguish the two expressions:

- \(P(X>k)\): failing in the first \(k\) trials.
- \(P(X\geq k)\): failing in the first \(k-1\) trials, so the earliest possible success is trial \(k\).

### 4.1. Example

With \(p=0.2\), the probability of having to wait more than five trials is:

\[
P(X>5)=0.8^5=0.32768.
\]

Therefore:

\[
P(X\leq5)=1-P(X>5)=0.67232.
\]

The two results sum to 1, as must hold for complementary events.

### 4.2. Exponential bound for waiting long

For \(0<p<1\), the inequality:

\[
1-p\leq e^{-p}
\]

gives:

\[
\boxed{
P(X>k)=(1-p)^k\leq e^{-pk}.
}
\]

This bound is useful when wanting to choose a number of trials large enough so that the probability of still not succeeding is below a threshold \(\delta\).

To guarantee:

\[
P(X>k)\leq\delta,
\]

it suffices to choose \(k\) such that:

\[
e^{-pk}\leq\delta.
\]

For \(0<\delta<1\), a sufficient condition is:

\[
k\geq\frac{\ln(1/\delta)}p.
\]

The exponential bound is often simple to analyze, although it can be looser than the exact formula \(q^k\).

## 5. Expected value: average number of trials

For a positive integer random variable, there is the tail-sum formula:

\[
E[X]=\sum_{k=0}^{\infty}P(X>k).
\]

In the geometric distribution:

\[
P(X>k)=q^k.
\]

Therefore:

\[
\begin{aligned}
E[X]
&=\sum_{k=0}^{\infty}q^k\\
&=\frac1{1-q}\\
&=\frac1p.
\end{aligned}
\]

Thus:

\[
\boxed{E[X]=\frac1p.}
\]

The result has a direct interpretation: if the probability of success each time is 0.2, the average number of trials until the first success is 5.

### 5.1. Example comparing success probabilities

| Success probability \(p\) | Expected number of trials \(1/p\) |
|---:|---:|
| 0.5 | 2 |
| 0.25 | 4 |
| 0.2 | 5 |
| 0.1 | 10 |
| 0.02 | 50 |
| 0.01 | 100 |

When the probability of success is halved, the expected number of trials doubles.

### 5.2. Expected value is not a guaranteed deadline

If \(E[X]=5\), that does not mean success is guaranteed within five trials. Some runs may succeed immediately, while others may require dozens of trials.

The geometric distribution has an infinitely long tail when \(0<p<1\). For any finite integer \(k\), the probability of waiting longer than \(k\) remains positive:

\[
P(X>k)=q^k>0.
\]

Therefore, the expected value describes the average over many runs, not a maximum limit of a single run.

## 6. Variance and dispersion

Variance measures the degree of variation around the expected value. For the geometric distribution counting the number of trials:

\[
\boxed{
\operatorname{Var}(X)=\frac{1-p}{p^2}
=\frac q{p^2}.
}
\]

The standard deviation is:

\[
\boxed{
\sigma_X=\frac{\sqrt{1-p}}p.
}
\]

### 6.1. Derivation using the probability generating function

The probability generating function (PGF) of \(X\) is:

\[
\begin{aligned}
G_X(z)
&=E[z^X]\\
&=\sum_{k=1}^{\infty}z^kq^{k-1}p\\
&=\frac{pz}{1-qz},
\end{aligned}
\]

with an appropriate radius of convergence.

Derivatives at \(z=1\) give:

\[
G_X'(1)=E[X]=\frac1p
\]

and:

\[
G_X''(1)=E[X(X-1)]=\frac{2q}{p^2}.
\]

Using:

\[
E[X^2]=E[X(X-1)]+E[X],
\]

we obtain:

\[
E[X^2]=\frac{2q}{p^2}+\frac1p
=\frac{2-p}{p^2}.
\]

Since:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2,
\]

we have:

\[
\operatorname{Var}(X)
=\frac{2-p}{p^2}-\frac1{p^2}
=\frac{1-p}{p^2}.
\]

### 6.2. Example with \(p=0.2\)

We have:

\[
E[X]=\frac1{0.2}=5.
\]

Variance:

\[
\operatorname{Var}(X)=\frac{0.8}{0.2^2}=20.
\]

Standard deviation:

\[
\sigma_X=\sqrt{20}\approx4.472.
\]

The standard deviation is quite large compared to the expected value, showing that waiting time can fluctuate considerably.

## 7. Memoryless property

A special property of the geometric distribution is the **memoryless property**.

After having failed \(m\) times, the number of additional trials needed to wait until success has the same distribution as at the beginning. The process does not “remember” the number of failures already experienced.

For \(m,n\geq0\):

\[
\boxed{
P(X>m+n\mid X>m)=P(X>n).
}
\]

### 7.1. Proof

By definition of conditional probability:

\[
P(X>m+n\mid X>m)
=
\frac{P(X>m+n\cap X>m)}{P(X>m)}.
\]

Since \(X>m+n\) implies \(X>m\), the intersection in the numerator is simply \(X>m+n\). Therefore:

\[
\begin{aligned}
P(X>m+n\mid X>m)
&=\frac{P(X>m+n)}{P(X>m)}\\
&=\frac{q^{m+n}}{q^m}\\
&=q^n\\
&=P(X>n).
\end{aligned}
\]

Thus the memoryless property is proved.

### 7.2. Interpretation with a scenario

Suppose each packet transmission has an acknowledgment probability of 0.1, independent of previous transmissions.

After 8 transmissions without receiving an acknowledgment, the probability of having to send more than 5 additional times is still:

\[
P(X>5)=0.9^5.
\]

It is not \(P(X>13)\), because it is already given that the first 8 times failed. Once conditioned on waiting at least 8 times, the additional wait has the distribution of a fresh process.

Memorylessness does not mean history does not matter in every system. It holds because the model assumes a fixed probability of success on each trial and independent trials.

### 7.3. Conditional form for the remaining number of trials

Given \(X>m\), the additional number of trials until success is \(X-m\). For \(k\geq1\):

\[
P(X-m=k\mid X>m)
=
P(X=k).
\]

Therefore:

\[
X-m\mid(X>m)\sim\operatorname{Geom}(p).
\]

This is a fuller statement: not only the tail probability, but the entire distribution of the remaining waiting time is identical to the initial distribution.

## 8. Constant success hazard rate

Another way to view memorylessness is the **hazard rate**.

The probability of succeeding on trial \(k\), given that it has not succeeded before that trial, is:

\[
P(X=k\mid X\geq k).
\]

We have:

\[
P(X=k)=q^{k-1}p,\qquad
P(X\geq k)=q^{k-1}.
\]

Hence:

\[
\boxed{
P(X=k\mid X\geq k)=p.
}
\]

At each trial, if the process has still not succeeded, the probability of succeeding on the very next trial is always equal to \(p\), regardless of how long one has already waited.

This explains why the geometric distribution is memoryless. In many other waiting-time models, the hazard may increase or decrease over time, causing the memoryless property to no longer hold.

## 9. Finding the number of trials needed to reach a probability level

A practical question is at most how many trials are needed so that the probability of having succeeded reaches at least a level \(\alpha\).

We need to find the smallest integer \(k\) such that:

\[
P(X\leq k)\geq\alpha.
\]

Using the CDF:

\[
1-q^k\geq\alpha.
\]

It follows that:

\[
q^k\leq1-\alpha.
\]

For \(0<p<1\), taking the logarithm:

\[
k\ln q\leq\ln(1-\alpha).
\]

Because \(\ln q<0\), dividing both sides by \(\ln q\) reverses the inequality direction:

\[
k\geq\frac{\ln(1-\alpha)}{\ln q}.
\]

Thus the minimum number of trials is:

\[
\boxed{
k_{\min}
=
\left\lceil
\frac{\ln(1-\alpha)}{\ln(1-p)}
\right\rceil.
}
\]

The formula applies for \(0<p<1\) and \(0<\alpha<1\). If \(p=1\), only one trial is needed.

### 9.1. Example: achieving at least 95% chance of success

Suppose \(p=0.1\) and we want the probability of success within at most \(k\) trials to reach at least 95%.

\[
\begin{aligned}
k_{\min}
&=\left\lceil
\frac{\ln(0.05)}{\ln(0.9)}
\right\rceil\\
&=\lceil28.43\ldots\rceil\\
&=29.
\end{aligned}
\]

Check:

\[
P(X\leq29)=1-0.9^{29}\approx0.9529.
\]

In 28 trials, the probability of still not succeeding is \(0.9^{28}\), so the success probability has not yet reached 95%. Therefore 29 is the smallest number of trials satisfying the requirement.

### 9.2. Median of waiting time

The median is the smallest number of trials \(k\) such that:

\[
P(X\leq k)\geq0.5.
\]

It can differ from the expected value \(1/p\). For example, with \(p=0.2\), the median is:

\[
k_{\text{med}}
=
\left\lceil
\frac{\ln(0.5)}{\ln(0.8)}
\right\rceil
=4,
\]

whereas the expected value is 5.

When a distribution is right-skewed and has a long tail, the median often describes a typical run differently from the expected value.

## 10. Geometric distribution and number of failures

Set:

\[
Y=\text{number of failures before the first success}.
\]

Then:

\[
Y=X-1
\]

and the domain of values is:

\[
Y\in\{0,1,2,\ldots\}.
\]

For \(Y=k\), we need \(k\) failures followed by one success. Therefore:

\[
\boxed{
P(Y=k)=q^kp,\qquad k=0,1,2,\ldots
}
\]

Expected value:

\[
\boxed{E[Y]=\frac qp=\frac{1-p}{p}.}
\]

Variance does not change when subtracting a constant:

\[
\boxed{\operatorname{Var}(Y)=\frac q{p^2}.}
\]

### 10.1. Example

With \(p=0.2\), the expected number of failures before success is:

\[
E[Y]=\frac{0.8}{0.2}=4.
\]

The expected number of trials including the success is:

\[
E[X]=E[Y]+1=5.
\]

The two results do not contradict each other. One counts the number of failures, and the other also counts the final success.

### 10.2. Formula comparison table

| Quantity | Counting trials \(X\) | Counting failures \(Y\) |
|---|---|---|
| Domain of values | \(1,2,\ldots\) | \(0,1,\ldots\) |
| PMF | \(q^{k-1}p\) | \(q^kp\) |
| Expected value | \(1/p\) | \(q/p\) |
| Variance | \(q/p^2\) | \(q/p^2\) |
| Tail probability | \(P(X>k)=q^k\) | \(P(Y\geq k)=q^k\) |

Always identify what the variable is counting before applying a formula.

## 11. Simulating the geometric distribution

A geometric variable can be simulated by repeating Bernoulli trials until success.

### 11.1. Pseudocode

~~~text
sampleGeometric(p):
    trials = 0

    repeat:
        trials = trials + 1
        success = BernoulliTrial(p)
    until success

    return trials
~~~

Each call to the function returns the number of trials, including the successful trial.

### 11.2. Python implementation

~~~python
import random


def sample_geometric(p):
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")

    trials = 0

    while True:
        trials += 1
        if random.random() < p:
            return trials


p = 0.2
samples = [sample_geometric(p) for _ in range(100_000)]

sample_mean = sum(samples) / len(samples)
theoretical_mean = 1 / p

print("Sample mean:", sample_mean)
print("Theoretical mean:", theoretical_mean)
~~~

Simulation results will vary depending on the random number generator, but when the sample size is large enough, the sample mean is usually close to \(1/p\).

### 11.3. Comparing frequencies with theoretical PMF

One can count the frequencies of trial count \(k\) in the sample and compare them with:

\[
P(X=k)=q^{k-1}p.
\]

For example, with \(p=0.2\):

| \(k\) | Theoretical probability |
|---:|---:|
| 1 | 0.20000 |
| 2 | 0.16000 |
| 3 | 0.12800 |
| 4 | 0.10240 |
| 5 | 0.08192 |

The probabilities decrease by a factor of 0.8. Empirical frequencies will fluctuate around these values.

### 11.4. Limitations of simulation

- A finite simulation run cannot confirm a distribution exactly.
- Simulation results need to use an appropriate source of randomness.
- When \(p\) is very small, a single sample may require many loop iterations; average runtime grows as \(1/p\).
- For \(p=0\), the loop never terminates, so the function must reject this parameter.

## 12. Applications in computer science

### 12.1. Packet retransmission

Suppose each retransmission of a packet has probability \(p\) of receiving a successful acknowledgment, independent of previous attempts. The number of transmissions until the first acknowledgment is received follows a geometric distribution.

If \(p=0.9\), the expected number of transmissions is:

\[
E[X]=\frac1{0.9}\approx1.111.
\]

However, if the success probability depends on network quality that varies over time, a geometric model with fixed \(p\) may no longer be appropriate.

### 12.2. Randomized trial for finding a solution

An algorithm generates random candidates. Each candidate independently has probability \(p\) of passing the verification condition. The number of candidates that need to be tested until encountering the first valid candidate has expected value \(1/p\).

For example, if each candidate has probability 0.01 of meeting the requirement, the average number of candidates to test is 100.

One must distinguish the assumption of candidate independence from the reality that a generator may produce correlated or repeated candidates.

### 12.3. Probing and system testing

A randomized check detects a bug with probability \(p\) on each independent check. The number of checks until the first detection can be modeled by the geometric distribution.

The expected value \(1/p\) helps estimate the number of checks needed, while the CDF gives the probability of detecting the bug within a given budget of checks.

### 12.4. Model limitations when there is a retry cap

A real system may allow at most \(M\) attempts before stopping. Then the observed waiting time may be censored or capped:

- If it succeeds within \(M\) attempts, we record the actual number of trials.
- If it does not succeed after \(M\) attempts, we record that it did not succeed within the allowed limit.

A capped number of trials should not be automatically treated as a standard geometric variable; one must additionally model the out-of-attempts state or an appropriate observed variable.

## 13. When should the geometric distribution not be used?

The geometric distribution relies on a fixed probability of success and independent trials. If these assumptions do not hold, the formulas for PMF, expected value, and memorylessness can be wrong.

### 13.1. Success probability changing over time

If the probability of success on trial \(k\) is \(p_k\), the probability of first succeeding at \(k\) is:

\[
P(X=k)=
\left(\prod_{i=1}^{k-1}(1-p_i)\right)p_k,
\]

assuming the trials are independent but the probabilities may differ.

This expression only simplifies to \(q^{k-1}p\) when every \(p_i=p\).

### 13.2. Dependent trials

If a previous failure changes the subsequent success probability, one cannot simply multiply failure probabilities by the same \(q\).

For example, a system might self-recover after each error, causing the success probability to gradually increase; or a device might heat up after each attempt, causing the success probability to gradually decrease.

### 13.3. Multiple types of success

If the process stops upon encountering one of several types of outcomes, they can be grouped into “success” if the combined probability is fixed and the trials are independent. If different success types carry different meanings or affect subsequent states, a more detailed model is needed.

### 13.4. Non-constant time between trials

The geometric distribution counts the **number of trials**, not directly continuous time. If trials are spaced by varying time intervals, the number of trials until success may still be geometric, but the actual time until success does not necessarily follow a geometric or exponential distribution.

In a continuous-time model with a constant occurrence rate, the exponential distribution is usually the corresponding model for waiting time.

## 14. Connection to the negative binomial distribution

The geometric distribution describes the number of trials until the first success. If instead we continue until reaching \(r\) successes, the total number of trials follows a **negative binomial distribution**.

When \(r=1\), the negative binomial distribution becomes the geometric distribution under the trial-counting convention.

This shows that the geometric distribution is the simplest case of a family of models counting trials until reaching a target number of successes.

Examples:

- Waiting for the first packet to be acknowledged: geometric distribution.
- Waiting for 5 packets to be successfully acknowledged: negative binomial distribution.

## 15. Procedure for solving geometric distribution problems

When encountering a waiting-time-to-first-success problem, follow these steps:

1. **Identify the trial.** Each trial has two types of outcomes by success/failure criteria.
2. **Check assumptions.** Are the trials independent and is the success probability fixed?
3. **Identify the counting convention.** Does the variable count trials including the success, or only failures?
4. **Set parameters.** Let \(p\) be the success probability, \(q=1-p\).
5. **Choose the formula.** PMF for an exact trial, CDF for at most \(k\) trials, tail probability for waiting longer than \(k\) trials.
6. **Compute central quantities.** Expected value \(1/p\), variance \(q/p^2\) if counting trials.
7. **Consider memorylessness.** Only use when the model preserves constant probability and independence.
8. **Interpret results in context.** Distinguish average, deadline-attainment probability, and hard limits.
9. **Check domains.** \(0<p\leq1\), probability in \([0,1]\), and variable \(X\) takes positive integers.

## 16. Common mistakes

**Confusing the number of trials with the number of failures.** If \(X\) counts the success as well, the domain starts at 1 and \(E[X]=1/p\). If \(Y\) counts failures, the domain starts at 0 and \(E[Y]=(1-p)/p\).

**Forgetting to multiply by the success probability on the last trial.** To succeed for the first time at \(k\), there must be \(k-1\) failures and then one success: \(q^{k-1}p\).

**Using \(q^k\) as the probability of succeeding on exactly trial \(k\).** \(q^k\) is the probability of failing in the first \(k\) trials, i.e., \(P(X>k)\).

**Confusing \(P(X>k)\) with \(P(X\geq k)\).** The two expressions differ by one exponent because one requires failing \(k\) times, while the other only requires failing \(k-1\) times.

**Assuming trials must have success probability 1/2.** The parameter \(p\) can be any value in \((0,1]\).

**Using the geometric formula when probability changes.** If \(p_k\) changes across trials, one must use the product of the corresponding failure probabilities.

**Assuming independence without checking.** One failure might alter the state or probability of the next attempt.

**Interpreting expected value as the maximum number of trials.** \(1/p\) is the average, not a guaranteed deadline.

**Applying memorylessness to every process.** Memorylessness is a special property of the geometric distribution in an independent, constant-probability repeated Bernoulli model.

**Using \(p=0\) in the expected value formula.** When \(p=0\), success never occurs; finite waiting time has no standard geometric distribution and \(1/p\) is undefined.

**Ignoring library conventions.** One library may return the number of failures before success, while another reference counts the success trial as well.

## 17. Self-check exercises

**Exercise 1 — Parameter identification.** A packet transmission is acknowledged with probability 0.25, independently across transmissions. Determine \(p\), \(q\), and the domain of the number of transmissions until the first acknowledgment.

**Exercise 2 — PMF.** With \(p=0.3\), compute the probability of succeeding for the first time on the fourth trial.

**Exercise 3 — CDF.** With \(p=0.2\), compute the probability of having a success within at most three trials.

**Exercise 4 — Tail probability.** With \(p=0.1\), compute the probability of having to wait more than five trials.

**Exercise 5 — Expected value.** A trial has a success probability of 0.04. Compute the expected number of trials until the first success.

**Exercise 6 — Variance.** With \(p=0.5\), compute the variance and standard deviation of the number of trials until the first success.

**Exercise 7 — Counting conventions.** A process has \(p=0.2\). Compute the expected number of failures before success and the expected number of trials including success.

**Exercise 8 — Memorylessness.** With \(p=0.1\), given that 7 failures have already occurred, compute the probability of needing more than 4 additional trials to succeed.

**Exercise 9 — Reaching a probability threshold.** With \(p=0.2\), at least how many trials are needed so that the probability of succeeding within that limit reaches at least 90%?

**Exercise 10 — Tail bound.** With \(p=0.05\), use \(P(X>k)\leq e^{-pk}\) to find an integer \(k\) sufficient to guarantee the probability of waiting more than \(k\) trials does not exceed 0.01.

**Exercise 11 — Checking assumptions.** A device has a success probability that increases after each failure. Can the geometric PMF \(q^{k-1}p\) with a fixed \(p\) be used directly? Explain.

**Exercise 12 — Simulation.** Write a pseudocode function returning the number of trials until the first success. State the parameter condition for the algorithm to terminate with probability 1.

**Suggested answers:**

1. \(p=0.25\), \(q=0.75\), \(X\in\{1,2,3,\ldots\}\).
2. \(P(X=4)=0.7^3\cdot0.3=0.1029\).
3. \(P(X\leq3)=1-0.8^3=0.488\).
4. \(P(X>5)=0.9^5=0.59049\).
5. \(E[X]=1/0.04=25\) trials.
6. \(\operatorname{Var}(X)=0.5/0.5^2=2\); standard deviation \(\sqrt2\).
7. \(E[Y]=0.8/0.2=4\) failures; \(E[X]=5\) trials.
8. By memorylessness, the probability equals \(P(X>4)=0.9^4=0.6561\).
9. Need \(k=\left\lceil\ln(0.1)/\ln(0.8)\right\rceil=11\) trials.
10. Need \(e^{-0.05k}\leq0.01\), so \(k\geq\ln(100)/0.05\approx92.11\); choose \(k=93\).
11. No. The probability changes with the number of trials, so a model with parameters \(p_k\) or an appropriate state-based model is needed.
12. Repeat Bernoulli trials with probability \(p\), increment a counter each time, and stop upon success. For \(0<p\leq1\), the algorithm terminates with probability 1; if \(p=0\), it never terminates.

## 18. Learning conclusion

The geometric distribution describes the number of independent trials that must be performed until the first success, when the success probability \(p\) is constant. With variable \(X\) counting the success trial as well:

\[
P(X=k)=(1-p)^{k-1}p,\qquad k\geq1.
\]

The key formulas are:

\[
P(X\leq k)=1-(1-p)^k,
\]

\[
P(X>k)=(1-p)^k,
\]

\[
E[X]=\frac1p,\qquad
\operatorname{Var}(X)=\frac{1-p}{p^2}.
\]

The memoryless property states that after a number of failures, the distribution of the additional number of trials remains the same as at the start. This arises from the fixed success probability and independence across trials.

In computer science, the geometric model supports estimating retransmissions, random candidate testing, and system probing. Before applying it, verify that the trial has a stable success probability, the trials are independent, and whether the counting variable convention includes the successful trial.