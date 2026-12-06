# Termination with probability 1 does not guarantee finite expected time

A randomized algorithm can terminate with probability 1 and yet still have an infinite expected running time. These two statements describe two different properties:

- **Almost-sure termination**: the probability that the algorithm runs forever is 0.
- **Finite expected running time**: averaged over the random choices, the number of steps executed has a finite value.

Almost-sure termination only says that the infinite runs belong to a set of probability 0. It does not restrict how fast the probability that the algorithm has not yet stopped after t steps decreases. If the non-termination probability decreases too slowly, the total expected time can still be infinite.

This lesson demonstrates the distinction using the tail-sum formula for random variables, constructs concrete counterexamples, and states sufficient conditions for finite expected time. This is an important point when evaluating randomized algorithms, Las Vegas algorithms, retry loops, and search processes that may continue for an unbounded amount of time.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Randomized Algorithms** chapter and focuses on the relationship between termination probability, running-time distribution tails, and expectation.

After this lesson, you can:

- Define running time as a random variable that can take an infinite value.
- Distinguish termination with probability 1 from having finite expected running time.
- Use the tail-sum probability formula to compute expected running time.
- Prove that an algorithm terminates almost surely yet has infinite expected time.
- Analyze a retry process whose success probability varies by round.
- Recognize sufficient conditions such as a uniform positive lower bound on success probability.
- Distinguish expected bounds from high-probability bounds and per-run time limits.
- Properly evaluate timing guarantees of Las Vegas algorithms.
- Design measurements that do not confuse timeout-truncated running time with actual running time.
- Clearly state probabilistic assumptions and the scope of conclusions.

## 1. Running time is a random variable

For a fixed input x, a deterministic algorithm has a fixed running time \(T_A(x)\) under the operation-counting model. For a randomized algorithm, the running time also depends on the random bit string R:

\[
T_A(x,R)
\]

When x is fixed while R varies, the algorithm may take different branches, try a different number of times, or execute a different number of loop iterations. Therefore, running time is a random variable.

To describe algorithms that may never halt, we allow running time to take values in:

\[
T\in\{0,1,2,\ldots\}\cup\{\infty\}
\]

If the algorithm halts after exactly t operations, then \(T=t\). If it never halts, then \(T=\infty\).

### 1.1. Termination with probability 1

An algorithm terminates almost surely if:

\[
\boxed{\Pr(T<\infty)=1}
\]

Equivalently:

\[
\Pr(T=\infty)=0
\]

Saying “with probability 1” does not mean every random bit string makes the algorithm halt. There can still exist some infinite random strings that cause the algorithm not to halt, as long as the set of those strings has probability 0.

### 1.2. Finite expected time

The expected running time is:

\[
\mathbb{E}[T]
\]

The expectation is finite if:

\[
\boxed{\mathbb{E}[T]<\infty}
\]

This is a stronger guarantee than almost-sure termination. It controls the total contribution of even very long runs, which may occur with small probability.

### 1.3. The two statements are not equivalent

We have the implication:

\[
\mathbb{E}[T]<\infty
\quad\Longrightarrow\quad
\Pr(T<\infty)=1
\]

But the converse does not hold in general:

\[
\Pr(T<\infty)=1
\quad\centernot\Longrightarrow\quad
\mathbb{E}[T]<\infty
\]

The main goal of this lesson is to understand why the converse fails and what additional conditions are needed to prove finite expectation.

## 2. Tail-sum probability formula

For T a nonnegative integer-valued random variable that may take the value infinity, we have the formula:

\[
\boxed{
\mathbb{E}[T]=
\sum_{t=0}^{\infty}\Pr(T>t)
}
\]

This formula is also called the *tail-sum formula*.

It shows that the expectation does not depend only on whether the algorithm terminates. The expectation depends on the sum of probabilities that the algorithm is still running after each time mark.

### 2.1. Why is the formula true?

For each execution outcome with finite time T, we can write:

\[
T=\sum_{t=0}^{\infty}\mathbf{1}_{\{T>t\}}
\]

Where \(\mathbf{1}_{\{T>t\}}\) equals 1 if T is greater than t and 0 otherwise.

For example, if T=3 then:

\[
T=1+1+1+0+0+\cdots=3
\]

If T is infinite, the sum of the indicator variables is also infinite.

Taking the expectation of both sides and using linearity of expectation for a sum of nonnegative variables:

\[
\begin{aligned}
\mathbb{E}[T]
&=\mathbb{E}\left[
\sum_{t=0}^{\infty}\mathbf{1}_{\{T>t\}}
\right]\\
&=\sum_{t=0}^{\infty}
\mathbb{E}[\mathbf{1}_{\{T>t\}}]\\
&=\sum_{t=0}^{\infty}\Pr(T>t)
\end{aligned}
\]

The formula still makes sense when the sum diverges; in that case the expectation is infinite.

### 2.2. Almost-sure termination condition via tail probabilities

The event \(T>t\) means the algorithm has not yet stopped after t operations. As t increases, these events are nested:

\[
\{T>t+1\}\subseteq\{T>t\}
\]

Therefore, the non-termination probability is non-increasing in t.

The probability that the algorithm runs infinitely is the limit:

\[
\Pr(T=\infty)=
\lim_{t\to\infty}\Pr(T>t)
\]

Thus, almost-sure termination is equivalent to:

\[
\boxed{
\lim_{t\to\infty}\Pr(T>t)=0
}
\]

Meanwhile, finite expectation requires a stronger condition:

\[
\boxed{
\sum_{t=0}^{\infty}\Pr(T>t)<\infty
}
\]

A sequence of nonnegative numbers can approach 0 while its sum still diverges. This is precisely the gap between the two concepts.

### 2.3. Examples of two tail shapes

If:

\[
\Pr(T>t)\leq c\rho^t
\quad\text{for }0<\rho<1
\]

then the tail sum is bounded by a convergent geometric series. The expectation is finite.

Conversely, if:

\[
\Pr(T>t)\approx\frac{c}{t+1}
\]

then the non-termination probability approaches 0, but the tail sum has the form of the harmonic series and diverges. The algorithm terminates almost surely, yet the expected time is infinite.

## 3. Finite expectation implies almost-sure termination

We prove the valid direction by contradiction.

Suppose:

\[
\Pr(T=\infty)=p>0
\]

For every positive integer m, on the event \(T=\infty\), we certainly have \(T\geq m\). Therefore:

\[
\mathbb{E}[T]\geq m\Pr(T=\infty)=mp
\]

Since p is positive and m can be arbitrarily large, the expectation cannot be bounded by any finite number:

\[
\mathbb{E}[T]=\infty
\]

Taking the contrapositive, if the expectation is finite then the probability that T is infinite must be 0:

\[
\boxed{
\mathbb{E}[T]<\infty
\Rightarrow
\Pr(T=\infty)=0
}
\]

This proof does not require assuming the random steps are independent. It only requires T to be a nonnegative random variable.

### 3.1. Infinite expectation can arise in two ways

If \(\mathbb{E}[T]=\infty\), either of the following can happen:

- The algorithm fails to halt with positive probability.
- The algorithm terminates with probability 1, but the probabilities of very long runs decrease too slowly.

The second case is more subtle. One cannot conclude that an algorithm fails to halt solely from the fact that its expected time is infinite.

## 4. Counterexample using a fair coin

We construct a very simple algorithm:

1. Flip a fair coin until the first heads appears.
2. Let K be the number of flips performed.
3. Then run a finite loop of exactly \(2^K\) operations.
4. Halt.

Pseudocode:

    k = 0

    repeat:
        flip = fair_coin()
        k = k + 1
    until flip == HEAD

    for i = 1 to 2^k:
        do_one_constant_time_operation()

    halt

This is a realizable randomized algorithm in the model using fair random bits.

### 4.1. Distribution of K

For K to equal k, the first k-1 flips must be tails and the k-th flip must be heads.

Because the coin is fair and the flips are independent:

\[
\Pr(K=k)=\left(\frac12\right)^k
\quad(k=1,2,\ldots)
\]

Total probability:

\[
\sum_{k=1}^{\infty}\Pr(K=k)
=
\sum_{k=1}^{\infty}2^{-k}=1
\]

Therefore K is finite with probability 1.

Another way to see this: the probability of still not seeing heads after m flips is:

\[
\Pr(K>m)=2^{-m}
\]

As m goes to infinity:

\[
\lim_{m\to\infty}2^{-m}=0
\]

Thus, the coin-flipping loop terminates almost surely.

### 4.2. The entire algorithm terminates almost surely

With probability 1, K is a finite integer.

For each finite value K, the number of operations in the second loop is \(2^K\), which is also a finite number.

Hence, the entire algorithm terminates with probability 1:

\[
\boxed{\Pr(T<\infty)=1}
\]

There is a special bit string consisting entirely of tails that causes the algorithm to keep flipping forever. However, the probability of an infinite all-tails string is:

\[
\lim_{m\to\infty}2^{-m}=0
\]

This non-terminating set of runs has probability 0.

### 4.3. Yet the expected time is infinite

The second loop alone executes \(2^K\) operations. Therefore:

\[
T\geq 2^K
\]

The expectation of this operation count is:

\[
\begin{aligned}
\mathbb{E}[2^K]
&=\sum_{k=1}^{\infty}
2^k\Pr(K=k)\\
&=\sum_{k=1}^{\infty}2^k2^{-k}\\
&=\sum_{k=1}^{\infty}1\\
&=\infty
\end{aligned}
\]

It follows that:

\[
\boxed{\mathbb{E}[T]=\infty}
\]

Thus the algorithm terminates with probability 1, yet does not have finite expected running time.

### 4.4. Intuition behind the example

Large values of K are very rare. The probability of K=k drops as \(2^{-k}\). However, when K=k, the algorithm must run \(2^k\) operations.

The probability halves each time k increases by one, while the cost doubles. The product of probability and cost at each level is always 1. There are infinitely many levels k, so the total expectation diverges.

The key point is not that a run has a large probability of becoming infinite. Almost every run has a finite K. The issue is that extremely long runs, though rare, still contribute an unbounded expected total.

## 5. Counterexample with decreasing success probability

A direct retry process can be constructed without needing a \(2^K\) loop.

In round i, the algorithm succeeds and stops with conditional probability:

\[
p_i=\frac{1}{i+1}
\]

If it fails, the algorithm proceeds to round i+1.

Let T be the number of rounds until success.

### 5.1. Probability of not yet stopping after n rounds

For T to be greater than n, the algorithm must fail in all of the first n rounds:

\[
\begin{aligned}
\Pr(T>n)
&=\prod_{i=1}^{n}(1-p_i)\\
&=\prod_{i=1}^{n}
\left(1-\frac{1}{i+1}\right)\\
&=\prod_{i=1}^{n}\frac{i}{i+1}
\end{aligned}
\]

This product telescopes:

\[
\Pr(T>n)=
\frac12\cdot\frac23\cdot\frac34
\cdots\frac{n}{n+1}
=
\frac{1}{n+1}
\]

### 5.2. Probability of never stopping

Taking the limit:

\[
\Pr(T=\infty)
=
\lim_{n\to\infty}\Pr(T>n)
=
\lim_{n\to\infty}\frac{1}{n+1}
=0
\]

The algorithm terminates almost surely.

### 5.3. Expected number of rounds

Using the tail-sum formula:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{n=0}^{\infty}\Pr(T>n)\\
&=\sum_{n=0}^{\infty}\frac{1}{n+1}\\
&=1+\frac12+\frac13+\cdots\\
&=\infty
\end{aligned}
\]

Once again, almost-sure termination does not guarantee finite expectation.

### 5.4. Meaning of decreasing success probability

In early rounds, the success probability is relatively large. But later on, it becomes harder for the algorithm to stop in the next round.

The survival probability after n rounds decays as \(1/(n+1)\), enough to approach 0, but not fast enough for the sum of survival probabilities to converge.

This is a useful model for analyzing retry algorithms, randomized searches, or processes whose chance of success depends on state.

## 6. Comparison with retrying at a fixed success probability

Now consider an independent retry algorithm. Each round succeeds with fixed probability p, where \(0<p\leq1\). If it fails, the algorithm retries with the same success probability.

Let T be the number of rounds until success.

### 6.1. Geometric distribution

The probability of needing exactly k rounds is:

\[
\Pr(T=k)=(1-p)^{k-1}p
\]

The probability of still not succeeding after n rounds:

\[
\Pr(T>n)=(1-p)^n
\]

Since \(0\leq1-p<1\):

\[
\lim_{n\to\infty}(1-p)^n=0
\]

The algorithm terminates almost surely.

### 6.2. Finite expectation

Using the tail sum:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{n=0}^{\infty}(1-p)^n\\
&=\frac{1}{1-(1-p)}\\
&=\boxed{\frac1p}
\end{aligned}
\]

With a fixed positive success probability, the expected number of rounds is finite.

### 6.3. Uniform lower-bound condition

The success probability does not have to equal p exactly in every round. A more general sufficient condition is: given any prior failure history, the probability of success in the next round is always at least p, where p is a positive constant independent of the round number.

Then:

\[
\Pr(T>n)\leq(1-p)^n
\]

and:

\[
\mathbb{E}[T]\leq
\sum_{n=0}^{\infty}(1-p)^n
=\frac1p
\]

This condition produces a geometric tail bound and guarantees finite expectation.

### 6.4. Comparing the two processes

| Process | Probability of not stopping after n rounds | Almost-sure termination? | Expectation |
|---|---:|---|---:|
| Fixed success p | \((1-p)^n\) | Yes | \(1/p\) |
| Round i success is \(1/(i+1)\) | \(1/(n+1)\) | Yes | Infinite |

Both terminate almost surely. The difference lies in the decay rate of the non-termination probability.

## 7. Distribution tails determine expectation

The tail-sum formula allows us to read directly what happens to the expectation.

### 7.1. Geometric tail

If the non-termination probability decays as:

\[
\Pr(T>t)\leq C\rho^t
\quad\text{for }0<\rho<1
\]

then:

\[
\mathbb{E}[T]
\leq
\sum_{t=0}^{\infty}C\rho^t
=
\frac{C}{1-\rho}
\]

The expectation is finite.

### 7.2. Polynomial tail

Suppose for sufficiently large t:

\[
\Pr(T>t)\leq\frac{C}{t^\alpha}
\]

The tail sum has the same convergence behavior as the series:

\[
\sum_{t=1}^{\infty}\frac1{t^\alpha}
\]

Therefore:

- If \(\alpha>1\), this bound suffices to prove finite expectation.
- If \(\alpha=1\), a bound of the form \(C/t\) is not enough to prove finite expectation; if the tail is truly of order \(\Theta(1/t)\), the expectation is infinite.
- If \(0<\alpha<1\), a \(\Theta(1/t^\alpha)\) tail yields infinite expectation.

One must distinguish an upper bound from a two-sided asymptotic description. If we only know \(\Pr(T>t)=O(1/t)\), we cannot yet conclude infinite expectation; the probability might decay faster. To conclude divergence, we need a sufficiently strong lower bound, such as \(\Pr(T>t)\geq c/t\) for sufficiently large t.

### 7.3. Tail decays to 0 yet sum diverges

The two requirements are:

\[
\Pr(T>t)\longrightarrow0
\]

and:

\[
\sum_{t=0}^{\infty}\Pr(T>t)<\infty
\]

The first requirement only says the probability of running forever is 0. Only the second requirement controls the expectation.

One must not replace the series convergence condition with the condition that the limit equals 0.

## 8. Expected time and probability of completing before a deadline

An application may not need the exact expectation, but rather the probability of completing before a deadline B:

\[
\Pr(T\leq B)
\]

Equivalently, we can look at the probability of not having completed at time B:

\[
\Pr(T>B)
\]

Almost-sure termination only guarantees that this probability approaches 0 as B goes to infinity. It does not tell us how small the probability is at a specific deadline.

### 8.1. Deadline bounds and expectation bounds are different

An algorithm can have a very high probability of completing before B and still have an extremely heavy tail that makes the expectation infinite.

Conversely, a time variable with finite expectation can still have a small probability of exceeding a large threshold. Finite expectation does not create a hard cap for every run.

### 8.2. Markov's inequality when expectation is finite

If T is nonnegative and \(\mathbb{E}[T]<\infty\), Markov's inequality gives:

\[
\Pr(T\geq a)\leq\frac{\mathbb{E}[T]}{a}
\]

This bound requires finite expectation. One cannot use an assumed finite expectation to apply Markov's inequality to a counterexample with infinite expectation.

### 8.3. High probability requires a tail bound

To prove an algorithm completes in time f(n) with probability at least \(1-\delta(n)\), one must prove:

\[
\Pr(T>f(n))\leq\delta(n)
\]

This is a high-probability statement at threshold f(n). To prove finite expectation, we still need to control the entire tail sum, not just a single point.

If we have a sufficiently strong tail bound for all t, we can sum the probabilities to deduce the expectation. Having only a bound at a single deadline is not enough.

## 9. Relationship to Las Vegas algorithms

A Las Vegas algorithm is a randomized algorithm that always returns the correct result when it terminates; its running time depends on random choices.

In many complexity texts, the performance guarantee of a Las Vegas algorithm is stated via finite expected running time, often an O(f(n)) bound in terms of the input. Therefore, three properties must be separated:

1. **Result correctness:** every returned result is correct.
2. **Almost-sure termination:** the probability of never returning a result is 0.
3. **Finite expected running time:** the average number of operations is finite and can be bounded in terms of input size.

The first two properties do not automatically imply the third.

### 9.1. Example of a correct algorithm with infinite expectation

Suppose an algorithm generates a candidate witness using the coin-flipping procedure in section 4. After generating the candidate, it checks the witness with a deterministic verifier and only returns the result if the witness is valid.

If the candidate-generation process always terminates almost surely and every accepted candidate is correct, the result can be correct whenever returned. However, if the candidate-generation part has infinite expected time, the algorithm still does not have a finite expected running-time guarantee.

### 9.2. What must be proved to call an algorithm efficient

One should not merely write “the Las Vegas algorithm terminates with probability 1” and conclude expected time O(f(n)).

One must directly prove one of the appropriate forms:

\[
\mathbb{E}_R[T_A(x,R)]\leq c f(|x|)
\]

for every fixed input x, or a tail-sum bound strong enough to imply this inequality.

If the expectation is infinite, the algorithm may still be correct and terminate almost surely, yet fail to meet the finite expected time guarantee.

## 10. Input size and expected complexity

When analyzing an algorithm by input size n, running time is a random variable \(T(n,R)\) or \(T(x,R)\) with \(|x|=n\).

An expected time guarantee must have the form:

\[
\mathbb{E}_R[T(x,R)]\leq f(n)
\quad\text{for all }x,\ |x|=n
\]

or an average-case statement over a specified input distribution.

If for some valid input x the expectation is infinite, we cannot conclude a uniform finite expected bound across all inputs of size n.

### 10.1. Expectation over inputs vs. random bits

If the input X is also random, one must specify which source the expectation is taken over:

\[
\mathbb{E}_{X,R}[T(X,R)]
\]

A finite overall expectation over an input distribution does not necessarily prove finite expectation on every individual input x. Some inputs might have infinite expectation while occurring with probability 0 under distribution D; in that case one must check measurability and the exact definition of the model.

If a per-input guarantee is required, one must consider:

\[
\max_{|x|=n}\mathbb{E}_R[T(x,R)]
\]

One must not replace a per-input guarantee with a distributional average without explicitly stating the change in assumptions.

### 10.2. Expected complexity is not worst-case complexity

An algorithm can have:

- Infinite worst-case time if there exists a non-terminating random string.
- Almost-sure termination.
- Finite expected time.
- Or almost-sure termination yet infinite expected time.

One must clearly specify which type of guarantee is being analyzed. If the algorithm can run forever on a probability-0 bit string, the worst-case over all random tapes can be infinite even with almost-sure termination.

## 11. Sufficient conditions for finite expectation

Almost-sure termination is not enough. We need a condition that controls the sum of non-termination probabilities.

Some common sufficient conditions:

### 11.1. Uniform positive lower bound on stopping probability

If in every round, regardless of prior history, the probability of stopping in the next round is at least p > 0, then:

\[
\Pr(T>n)\leq(1-p)^n
\]

The tail sum is a convergent geometric series:

\[
\mathbb{E}[T]\leq\frac1p
\]

This is a simple and powerful condition for analyzing retry loops.

### 11.2. Tail probability decays fast enough

If there exist constants C > 0 and \(\epsilon>0\) such that:

\[
\Pr(T>t)\leq
\frac{C}{(t+1)^{1+\epsilon}}
\]

for all sufficiently large t, then the tail sum converges and the expectation is finite.

### 11.3. Bounded step count

If every run stops after at most B operations:

\[
T\leq B
\]

then:

\[
\mathbb{E}[T]\leq B
\]

This is a stronger guarantee than almost-sure termination: it bounds every single run.

### 11.4. Decomposition into phases

If the algorithm consists of phases \(T_1,T_2,\ldots,T_m\) and:

\[
T\leq T_1+\cdots+T_m
\]

then by linearity of expectation:

\[
\mathbb{E}[T]\leq
\sum_{i=1}^{m}\mathbb{E}[T_i]
\]

If m is finite and each expectation on the right-hand side is finite, the total expectation is finite. With infinitely many phases, one must check whether the sum of expectations converges.

## 12. Procedure for proving finite expected running time

When analyzing a randomized algorithm with loops or retries, follow these steps:

1. **Define the time T.** Clearly state whether it counts rounds, operations, or machine steps.
2. **Identify the non-termination event.** Write \(\Pr(T>t)\) in terms of the state after t steps.
3. **Prove almost-sure termination.** Check the limit \(\Pr(T>t)\to0\).
4. **Compute expectation via the tail sum.** Examine \(\sum_{t\geq0}\Pr(T>t)\).
5. **Check convergence.** Do not stop at showing the tail probability goes to 0.
6. **Find a tail bound.** Use geometric series, p-series, indicator variables, probabilistic recurrences, or appropriate inequalities.
7. **Separate fixed input from random input.** Clarify whether the expectation is over random bits, an input distribution, or both.
8. **Account for per-round cost.** If round i costs c_i, total time is not just the number of rounds; costs must be summed per round.
9. **Check rare but very expensive cases.** A small probability multiplied by a huge cost can cause the expectation to diverge.
10. **State conclusions precisely.** Separately state almost-sure termination, finite expectation, and high-probability bounds if any.

## 13. Empirical measurement and timeout limits

A practical program is often run with a time limit. If the limit is exceeded, the experiment terminates the process and records a timeout.

This produces a truncated time variable:

\[
T_B=\min(T,B)
\]

Where B is the experiment deadline.

For every finite B:

\[
T_B\leq B
\]

so:

\[
\mathbb{E}[T_B]\leq B
\]

But that does not prove \(\mathbb{E}[T]\) is finite. As B increases, the average of the truncated time may keep growing without bound.

### 13.1. Do not discard timeouts

If an experiment only averages over completed runs and discards timed-out runs, we are estimating the conditional time:

\[
\mathbb{E}[T\mid T\leq B]
\]

This quantity is not the original expected running time. If the discarded runs are the longest ones, the reported result can be significantly optimistic.

One must report separately:

- Number of completed runs.
- Number of timeouts.
- Deadline B.
- Average over completed runs.
- How incomplete runs are handled.
- Distribution of seeds and inputs.

### 13.2. Increasing timeout does not prove convergence

If the truncated average time increases as B increases, that may be a sign of a heavy tail. However, a finite number of experiments cannot by themselves prove that the expectation is infinite.

For a theoretical conclusion, one needs a proof of the distribution or tail bound. Experiments help detect anomalous behavior and test models.

### 13.3. Seeds and reproducibility

Recording seeds allows reproducing very long or timed-out runs. For each run, one should store the input, seed, number of steps executed, final state, and time limit.

If a pseudorandom generator has a finite seed space, experiments only explore sequences produced by that generator. That differs from the theoretical model using an ideal random bit source; the model being evaluated must be clearly stated.

## 14. Common reasoning mistakes

### 14.1. Seeing non-termination probability go to 0 and concluding finite expectation

A limit of 0 only proves almost-sure termination. One must sum all tail probabilities and check whether the sum converges.

### 14.2. Looking only at the probability of a single attempt

A round having a small failure probability is not enough to conclude the expected time of a retry sequence. One must examine the survival probability across many rounds and the cost of those rounds.

### 14.3. Assuming constant success probability

If success probability depends on the round number or state, the geometric formula \(1/p\) does not directly apply. Conditional probabilities per round must be used.

### 14.4. Ignoring cost after the stopping condition is met

An algorithm may finish a sampling phase and then perform an amount of work depending on the random outcome. The expectation of this extra work can be infinite even though the sampling phase terminates almost surely.

The coin example in section 4 has exactly this structure: K is almost surely finite, yet the subsequent cost is \(2^K\).

### 14.5. Confusing finite expectation with a hard time limit

Finite expectation does not mean every run is bounded by the same step count. The distribution can have unbounded support while its tail sum still converges.

### 14.6. Confusing timeout with self-termination

A process killed by the system at deadline B does not mean the algorithm terminated on its own. Normal completion must be distinguished from cancellation due to timeout.

## 15. Application example: randomized search and retry

Suppose an algorithm tries generating a candidate and then checks it. If the candidate meets the condition, the algorithm returns the result; otherwise, it retries.

Let \(p_i\) be the conditional probability of success on attempt i given that the algorithm failed on all previous attempts. Then:

\[
\Pr(T>n)=\prod_{i=1}^{n}(1-p_i)
\]

if each round continues precisely upon failure and the conditional probabilities are specified given the history.

Almost-sure termination holds when:

\[
\lim_{n\to\infty}
\prod_{i=1}^{n}(1-p_i)=0
\]

If the cost per round is one unit, the expected number of rounds is:

\[
\mathbb{E}[T]=
\sum_{n=0}^{\infty}
\prod_{i=1}^{n}(1-p_i)
\]

With the convention that the empty product for n=0 equals 1.

If the cost of round i is \(c_i\), the expected total cost can be computed by:

\[
\mathbb{E}[C]
=
\sum_{i=1}^{\infty}
c_i\Pr(T\geq i)
\]

where the algorithm pays the cost of round i only if it has survived up to that round. This formula shows that both the number of rounds and the cost per round matter.

### 15.1. An easy-to-use sufficient bound

If \(p_i\geq p>0\) for all i and all histories, the survival probability decays at least geometrically:

\[
\Pr(T>n)\leq(1-p)^n
\]

If the cost per round does not exceed a constant c, then:

\[
\mathbb{E}[C]\leq
c\sum_{n=0}^{\infty}(1-p)^n
=\frac{c}{p}
\]

### 15.2. When probabilities decrease

If \(p_i=1/(i+1)\), the survival probability is \(1/(n+1)\), and the expected total number of rounds is infinite.

If the cost per round also increases with i, the expectation can diverge even faster. Therefore, one must not only check that the algorithm eventually succeeds with probability 1; one must check both the decay rate of the survival probability and the cost at each stage.

## 16. Summary

Almost-sure termination means:

\[
\Pr(T<\infty)=1
\]

Finite expected time means:

\[
\mathbb{E}[T]<\infty
\]

The implication from finite expectation to almost-sure termination is valid, but the converse is false.

For nonnegative integer-valued running time:

\[
\mathbb{E}[T]=
\sum_{t=0}^{\infty}\Pr(T>t)
\]

Almost-sure termination requires only that the tail probability approaches 0. Finite expectation requires the sum of tail probabilities to converge. A tail decaying like \(1/t\) can approach 0 while still producing a divergent sum.

The example of flipping a coin until the first heads and then executing \(2^K\) operations terminates almost surely because K is finite with probability 1, yet:

\[
\mathbb{E}[2^K]
=\sum_{k=1}^{\infty}2^k2^{-k}
=\infty
\]

Conversely, if each round has a conditional success probability of at least a uniform positive p, the non-termination probability decreases geometrically and the expected number of rounds does not exceed \(1/p\).

When analyzing randomized algorithms, separately prove correctness, almost-sure termination, expected time, and probability of completing before a deadline. Do not use “eventually terminates with probability 1” to conclude that an algorithm has finite expected running time or good asymptotic performance.
