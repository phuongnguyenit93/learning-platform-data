# Applying expectation to trial counts and waiting times

In many random processes, we do not know exactly when an event will occur. A request may need to be resent several times before succeeding, an algorithm may try many candidates before finding a suitable result, or a system may have to wait for enough data before moving to the next step. Instead of enumerating every possible time point, we are often interested in the **average number of trials** or the **expected waiting time**.

Expectation turns an iterative process into a computable quantity. For independent Bernoulli trials with constant success probability, the waiting time follows a geometric distribution. When multiple successes are required, we use the negative binomial distribution. For stateful processes such as waiting for two consecutive successes or collecting all types of items, we can set up expectation equations by state.

## 1. Expected number of trials until the first success

Suppose an experiment is repeated until success. Each trial:

- Has only two outcomes: success or failure.
- Has success probability \(p\), with \(0<p\leq1\).
- Is independent of previous trials.
- Has the same success probability \(p\) on every trial.

Let \(T\) be the number of trials needed until the first success occurs. Then \(T\) takes the values \(1,2,3,\ldots\).

For \(T=k\), there must be \(k-1\) consecutive failures followed by one success. Setting \(q=1-p\), we have:

\[
\boxed{P(T=k)=q^{k-1}p,\qquad k\geq1.}
\]

This is the **geometric distribution** under the convention that counts the successful trial as well. Some texts define a geometric variable as the number of failures before the first success; in that case the variable takes values \(0,1,2,\ldots\) and its expectation differs by one unit.

## 2. Computing expected waiting time via tail probabilities

For a non-negative integer random variable \(T\), we have the tail-sum formula:

\[
\mathbb{E}[T]=\sum_{k=0}^{\infty}P(T>k),
\]

provided the series converges. The idea is that the \((k+1)\)-th trial is performed only if after the first \(k\) trials there has still been no success.

In the Bernoulli model:

\[
P(T>k)=q^k,
\]

because all first \(k\) trials must fail. Therefore:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{k=0}^{\infty}q^k\\
&=1+q+q^2+\cdots\\
&=\frac{1}{1-q}\\
&=\boxed{\frac{1}{p}}.
\end{aligned}
\]

Thus the expected number of trials until the first success is:

\[
\boxed{\mathbb{E}[T]=\frac1p}.
\]

This result is intuitive: if the success probability each time is 0.2, then on average 5 trials are needed to get the first success. This does not mean the fifth trial is guaranteed to succeed; a single run might succeed on the first trial or take much longer.

### Example

A request sent to a service has probability \(p=0.25\) of being processed successfully. Suppose each transmission is independent and this probability is constant. The expected number of transmissions until success is:

\[
\mathbb{E}[T]=\frac{1}{0.25}=4.
\]

We expect to need 4 transmissions, including the successful one.

## 3. Probability of waiting no more than a given number of trials

Besides the expectation, we can compute the probability of succeeding within a limit on the number of trials.

The event \(T\leq n\) means there has been at least one success in the first \(n\) trials. The complementary event is that all \(n\) trials fail:

\[
\boxed{
P(T\leq n)=1-(1-p)^n
}.
\]

Similarly:

\[
P(T>n)=(1-p)^n.
\]

If we want to determine the minimum number of trials \(n\) so that the probability of success reaches at least \(1-\alpha\), we need:

\[
1-(1-p)^n\geq1-\alpha.
\]

With \(0<p<1\) and \(0<\alpha<1\), rearranging gives:

\[
n\geq\frac{\ln\alpha}{\ln(1-p)}.
\]

Since the number of trials is an integer, the minimum number of trials is:

\[
\boxed{
n_{\min}=
\left\lceil\frac{\ln\alpha}{\ln(1-p)}\right\rceil
}.
\]

### Example: Achieving at least 95% probability of success

A trial has success probability \(p=0.2\). We want the probability of at least one success to be 95% or higher. Set \(\alpha=0.05\):

\[
n_{\min}
=\left\lceil\frac{\ln(0.05)}{\ln(0.8)}\right\rceil
=\lceil13.43\ldots\rceil
=14.
\]

Check:

\[
P(T\leq14)=1-0.8^{14}\approx0.956.
\]

With 13 trials:

\[
P(T\leq13)=1-0.8^{13}\approx0.945.
\]

Therefore, at least 14 trials are needed to achieve the stated goal.

## 4. Variance of the number of trials until the first success

For \(T\) having a geometric distribution counting the successful trial as well, the variance is:

\[
\boxed{
\operatorname{Var}(T)=\frac{1-p}{p^2}
}.
\]

Standard deviation:

\[
\sigma_T=\frac{\sqrt{1-p}}{p}.
\]

The variance tells us how widely the number of trials can spread around the expectation. When \(p\) is small, not only is the expectation \(1/p\) large, but the variability also grows rapidly.

For example, with \(p=0.25\):

\[
\mathbb{E}[T]=4,\qquad
\operatorname{Var}(T)=\frac{0.75}{0.25^2}=12.
\]

The standard deviation is \(\sqrt{12}\approx3.46\) trials. Therefore, merely knowing the expectation equals 4 does not fully describe the uncertainty of the waiting time.

## 5. Waiting until \(r\) successes are achieved

Some processes require more than one success. For instance, a system completes only after receiving 3 valid responses, or an algorithm iterates until it collects 5 qualifying samples.

Assume independent Bernoulli trials with the same success probability \(p\). Let \(T_r\) be the number of trials needed to reach the \(r\)-th success.

For \(T_r=k\):

- In the first \(k-1\) trials there must be exactly \(r-1\) successes.
- The \(k\)-th trial must succeed.

There are \(\binom{k-1}{r-1}\) ways to arrange \(r-1\) successes in the first \(k-1\) positions. Therefore:

\[
\boxed{
P(T_r=k)
=\binom{k-1}{r-1}p^r(1-p)^{k-r},
\quad k=r,r+1,\ldots
}.
\]

This is the **negative binomial distribution** under the convention that counts the total number of trials until the \(r\)-th success.

### Expectation and variance

We can view \(T_r\) as the sum of waiting times between consecutive successes:

\[
T_r=G_1+G_2+\cdots+G_r,
\]

where each \(G_i\) is the number of trials after the previous success (or from the start) until the next success. By independence of the Bernoulli trials, these waiting intervals are independent and identically geometrically distributed with parameter \(p\).

Therefore:

\[
\boxed{\mathbb{E}[T_r]=\frac{r}{p}}
\]

and:

\[
\boxed{
\operatorname{Var}(T_r)=\frac{r(1-p)}{p^2}
}.
\]

### Example: Waiting for three successful responses

A service processes each request successfully with probability \(p=0.6\). The trials are independent and the system needs 3 successful responses. The expected number of trials is:

\[
\mathbb{E}[T_3]=\frac{3}{0.6}=5.
\]

Variance:

\[
\operatorname{Var}(T_3)
=\frac{3\cdot0.4}{0.6^2}
=\frac{10}{3}.
\]

## 6. Converting trial counts into waiting time

The expected number of trials is not yet the actual time if each trial takes an amount of time. Suppose each trial takes exactly \(c\) time units and trials are performed back-to-back with no extra waiting time. If \(T\) is the number of trials until the first success, the total time is:

\[
W=cT.
\]

By linearity of expectation:

\[
\boxed{\mathbb{E}[W]=c\mathbb{E}[T]=\frac{c}{p}}.
\]

### Example: Reconnection attempts

An application sends a connection request. Each attempt takes 2 seconds, the probability of a successful connection is \(0.4\), the attempts are independent, and the time per attempt is constant. Then:

\[
\mathbb{E}[T]=\frac1{0.4}=2.5
\]

and:

\[
\mathbb{E}[W]=2\cdot2.5=5\text{ seconds}.
\]

The value 5 seconds is the average waiting time under the model. It is not a maximum bound; if failures keep occurring, the waiting time can be longer.

### Duration of each trial is a random variable

Let \(C_i\) be the duration of the \(i\)-th trial. If the durations have the same expectation \(c\), are independent of the success/failure outcome, and are independent of prior history, then:

\[
W=\sum_{i=1}^{T}C_i.
\]

We can write:

\[
W=\sum_{i=1}^{\infty}C_i\mathbf{1}_{\{T\geq i\}}.
\]

The event \(T\geq i\) means the first \(i-1\) trials all failed, so it has probability \(q^{i-1}\). By the independence assumption between duration and outcome:

\[
\begin{aligned}
\mathbb{E}[W]
&=\sum_{i=1}^{\infty}
\mathbb{E}[C_i]P(T\geq i)\\
&=c\sum_{i=1}^{\infty}q^{i-1}\\
&=\boxed{\frac{c}{p}}.
\end{aligned}
\]

If the duration of a trial depends on whether that trial succeeds or fails, or depends on prior history, one cannot automatically multiply \(c/p\). In that case, one must compute the expectation case by case or build an appropriate state model.

### Varying wait times between trials

Suppose the \(i\)-th trial is only executed if the previous \(i-1\) trials fail, and the duration of the \(i\)-th trial has expectation \(c_i\), independent of the trial outcomes. Then:

\[
\boxed{
\mathbb{E}[W]
=\sum_{i=1}^{\infty}q^{i-1}c_i
}.
\]

This formula is useful when a system uses increasing wait times between retries, such as an *exponential backoff* mechanism. One must clearly define whether \(c_i\) is the duration of the transmission, the wait time before transmission, or the total duration of a cycle; the model must consistently use the same measure.

## 7. Waiting for a pattern of multiple consecutive successes

Not every waiting problem follows a geometric distribution. If the success condition depends on the outcomes of previous trials, the opportunities for success can no longer be modeled as simple independent trials with a single probability for the target event.

For example, flip a fair coin repeatedly until two consecutive heads appear. Let:

- State 0: currently there are no consecutive heads at the end of the sequence.
- State 1: the most recent flip was heads, so there is one consecutive head so far.
- Terminal state: HH has appeared.

Let \(E_0\) be the expected number of flips still needed from state 0, and \(E_1\) be the expected number of flips still needed from state 1.

From state 0, we must flip once:

- With probability \(1/2\), it lands tails and returns to state 0.
- With probability \(1/2\), it lands heads and transitions to state 1.

Therefore:

\[
E_0=1+\frac12E_0+\frac12E_1.
\]

From state 1:

- With probability \(1/2\), it lands heads and finishes, with no flips remaining.
- With probability \(1/2\), it lands tails and returns to state 0.

Hence:

\[
E_1=1+\frac12E_0.
\]

Substituting the second equation into the first:

\[
\begin{aligned}
E_0
&=1+\frac12E_0+\frac12\left(1+\frac12E_0\right),\\
\frac14E_0&=\frac32,\\
E_0&=\boxed{6}.
\end{aligned}
\]

Thus the expected number of flips until two consecutive heads appear is 6. The result is larger than 4, which is the expected number of flips to get two heads in total, because the two heads must appear consecutively.

The method of setting up equations by state can be applied to longer patterns, symbol sequences, communication protocols, or algorithms waiting for a specific configuration.

## 8. Application: Collecting all types of items

A classic waiting problem is the **coupon collector problem**. There are \(n\) types of coupons; each time a coupon is received, every type has probability \(1/n\), independently across draws. We want to know how many draws are expected to collect all \(n\) types.

When we already have \(k\) distinct types, there are \(n-k\) types not yet obtained. The probability that the next draw yields a new type is:

\[
p_k=\frac{n-k}{n}.
\]

The expected number of draws to obtain one more new type, starting from the state of having \(k\) types, is:

\[
\frac{1}{p_k}=\frac{n}{n-k}.
\]

To collect all types, we go through stages from \(k=0\) to \(k=n-1\). By linearity of expectation:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{k=0}^{n-1}\frac{n}{n-k}\\
&=n\left(1+\frac12+\frac13+\cdots+\frac1n\right).
\end{aligned}
\]

Let \(H_n=\sum_{j=1}^{n}1/j\) be the \(n\)-th harmonic number; we have:

\[
\boxed{\mathbb{E}[T]=nH_n}.
\]

For large \(n\):

\[
H_n\approx\ln n+\gamma,
\]

where \(\gamma\) is the Euler–Mascheroni constant. Therefore:

\[
\mathbb{E}[T]\approx n\ln n+\gamma n.
\]

### Example

A system has 4 message types, and each observation receives one type with equal probability. The expected number of observations to see all four types is:

\[
\begin{aligned}
\mathbb{E}[T]
&=4\left(1+\frac12+\frac13+\frac14\right)\\
&=4\cdot\frac{25}{12}\\
&=\frac{25}{3}\approx8.33.
\end{aligned}
\]

Even though there are only 4 types, the expected number of observations is greater than 8 because repeated occurrences of already-seen types do not help complete the collection.

## 9. Expected waiting time when success probability changes by state

In some systems, the probability of success on the next trial depends on the current state. For example, an algorithm may narrow the search space after each trial; a protocol may adjust its retry strategy; or a process may have multiple progress states.

We can let \(E_s\) be the remaining expected time to reach the goal when the system is in state \(s\). If from state \(s\), one step consumes one unit of time and transitions to state \(t\) with probability \(P(s,t)\), the expectation equation is:

\[
\boxed{
E_s=1+\sum_{t\text{ non-terminal}}P(s,t)E_t
}.
\]

Terminal states have 0 remaining waiting time and thus do not need to be included in the sum. If each step has a different duration, replace the number 1 with the expected duration of the step at state \(s\).

This is a system of linear equations in the \(E_s\). When the number of states is finite and the goal can be reached with probability 1 in finite expected time, we can solve the system to find the waiting time from each state.

The earlier example of flipping a coin repeatedly waiting for HH is a small state model. Correctly identifying the information to store in the state is crucial: the state must be sufficient to predict the distribution of the next step without needing the entire past history.

## 10. Computing trial counts and waiting times in Python

The basic formulas can be computed directly:

~~~python
from math import ceil, log


def expected_trials_until_success(p):
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")
    return 1 / p


def probability_success_within(n, p):
    if n < 0 or not 0 <= p <= 1:
        raise ValueError("n must be non-negative and p in [0, 1]")
    return 1 - (1 - p) ** n


def trials_for_target_probability(p, target):
    if not 0 < p <= 1 or not 0 < target < 1:
        raise ValueError("p must be in (0, 1] and target in (0, 1)")
    if p == 1:
        return 1
    return ceil(log(1 - target) / log(1 - p))


p = 0.2
print(expected_trials_until_success(p))       # 5.0
print(probability_success_within(14, p))      # about 0.956
print(trials_for_target_probability(p, 0.95)) # 14
~~~

The code uses analytical formulas, not random simulation. When \(p\) is very small or the number of trials is very large, exponentiation may encounter floating-point precision issues; in numerical applications one must choose an appropriately stable computation method.

We can also simulate to observe the waiting time distribution:

~~~python
import random


def simulate_waiting_time(p, trials=10000):
    total = 0
    for _ in range(trials):
        count = 0
        while random.random() >= p:
            count += 1
        count += 1  # Include the successful trial.
        total += count
    return total / trials


print(simulate_waiting_time(0.25))
~~~

The simulated value will fluctuate around the theoretical expectation \(1/p=4\). Increasing the number of simulations usually makes the empirical average more stable, but does not guarantee that a specific simulation run must equal the exact expectation.

## 11. Assumptions to check

The formulas \(1/p\), \(r/p\), and the geometric or negative binomial distributions rely on a Bernoulli model with constant success probability. Before applying them, consider:

1. **Does the probability remain constant?** If the probability changes after each trial, the basic geometric formula no longer applies directly.
2. **Are the trials independent?** If a failure alters the state or the success probability of the next trial, a dependent model or state model is needed.
3. **How is success defined?** The stopping condition must be clearly specified: first success, \(r\) successes, or a consecutive pattern.
4. **What is the duration of each trial?** Number of trials and actual time are two different quantities.
5. **Is there waiting time between trials?** If so, that waiting time must be included in the total duration.
6. **Can the goal fail to ever be reached?** If the probability of reaching the goal is less than 1, the waiting time can be infinite with positive probability and the expectation can be infinite.

In the case \(p=0\), success cannot occur in the fixed Bernoulli model, so the waiting time is infinite. In the case \(p=1\), success occurs on the very first trial and \(T=1\).

## 12. Common mistakes

- **Counting failures instead of total trials:** if \(T\) includes the successful trial, then \(\mathbb{E}[T]=1/p\); the number of failures before success has expectation \((1-p)/p\).
- **Confusing expectation with a maximum bound:** \(1/p\) is the average, not the maximum number of trials.
- **Using \(1/p\) for multiple successes:** to reach the \(r\)-th success, the expectation is \(r/p\) in an i.i.d. Bernoulli model.
- **Using the geometric formula for consecutive conditions:** waiting for any two successes differs from waiting for two consecutive successes.
- **Assuming independence when sampling without replacement:** the success probability changes after each selection.
- **Multiplying expected trial count by duration without stating assumptions:** the formula \(\mathbb{E}[W]=c/p\) requires a fixed duration or appropriate independence assumptions.
- **Treating waiting stages as having equal probability:** in the coupon collector problem, the probability of receiving a new type decreases as the number of collected types increases.
- **Ignoring auxiliary waiting time:** backoff, retransmission, or post-failure processing time can make actual time differ from pure transmission time.

## 13. Self-check exercises

**Problem 1.** An independent trial has success probability \(p=0.1\). What is the expected number of trials until the first success?

**Answer:**

\[
\mathbb{E}[T]=\frac{1}{0.1}=10.
\]

**Problem 2.** With a per-trial success probability of \(p=0.3\), what is the probability of at least one success in 5 trials?

**Answer:**

\[
P(T\leq5)=1-0.7^5=0.83193.
\]

**Problem 3.** An operation takes a fixed 0.5 seconds each time and has a success probability of 0.2. The trials are independent, with no idle time between them. What is the expected waiting time until success?

**Answer:**

\[
\mathbb{E}[W]=\frac{0.5}{0.2}=2.5\text{ seconds}.
\]

**Problem 4.** A process requires 4 successes. Each independent trial has success probability 0.8. What is the expected number of trials?

**Answer:**

\[
\mathbb{E}[T_4]=\frac{4}{0.8}=5.
\]

**Problem 5.** Flip a fair coin repeatedly until two consecutive heads appear. What is the expected number of flips?

**Answer:** Let \(E_0\) be the expectation when there are no consecutive heads at the end of the sequence, and \(E_1\) be the expectation when there is one consecutive head:

\[
E_0=1+\frac12E_0+\frac12E_1,\qquad
E_1=1+\frac12E_0.
\]

Solving the system gives \(E_0=6\) flips.

**Problem 6.** There are 3 types of cards; each draw is independent and each type has probability \(1/3\). What is the expected number of draws to collect all three types?

**Answer:**

\[
\mathbb{E}[T]
=3\left(1+\frac12+\frac13\right)
=\frac{11}{2}=5.5.
\]

**Problem 7.** A trial has success probability 0.25. At least how many independent trials are needed for the probability of at least one success to reach 90% or more?

**Answer:**

\[
n_{\min}
=\left\lceil\frac{\ln(0.1)}{\ln(0.75)}\right\rceil
=9.
\]

Checking \(1-0.75^9\approx0.9249\), while \(1-0.75^8\approx0.8999\), so 9 trials is the minimum.

Expectation helps estimate trial counts and waiting times of a random process. To use the right formulas, one must clearly identify the stopping condition, success probability, independence, and duration of each trial. For processes with multiple states or consecutive conditions, expectation equations by state extend the analysis beyond the simple geometric model.
