# Retry algorithms and cost by success probability

A randomized algorithm can generate a candidate, check that candidate, and retry if it does not satisfy the requirements. This pattern appears in rejection sampling, searching for a candidate satisfying a condition, randomized data structure initialization, communication protocols with retransmission, and many Las Vegas algorithms. A single attempt may fail, but if the success probability is sufficiently large and the attempts have suitable properties, the total expected time can still be well bounded.

Suppose each attempt succeeds with probability \(p\), fails with probability \(q=1-p\), and the attempts are independent and identically distributed. The number of attempts until the first success follows a geometric distribution:

\[
\mathbb E[T]=\frac1p,\qquad
\operatorname{Var}(T)=\frac{1-p}{p^2}.
\]

If each attempt has average cost \(c\), the expected cost until success is \(c/p\), in the case where the cost of each attempt is independent of its outcome. When the success probability is small, the algorithm may have to try many times; therefore, reporting only the cost of a single attempt underestimates the actual cost.

This lesson belongs to the **Randomized Algorithms** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on success probability, number of attempts, expected cost, bounded retry policies, probability of completion within a budget, and the conditions required to use the geometric model.

## 1. Single-attempt model

A retry algorithm typically has four steps:

1. Generate a choice or candidate randomly.
2. Check whether the candidate satisfies the condition.
3. If successful, return the result and stop.
4. If failed, start another attempt.

Examples:

- Generate a random position until an empty slot is found.
- Generate a sample until the sample satisfies constraints.
- Try a random hash key or configuration until no forbidden conflict occurs.
- Generate a candidate solution and check it with a verifier.
- Retransmit a packet when no acknowledgment has been received.

We need to define "success" clearly. It may mean finding a valid object, producing a conflict-free configuration, receiving an acknowledgment, or passing a check. If the algorithm cannot detect whether an attempt succeeded, it cannot simply stop or retry on this condition.

Let \(S_i\) be the event that the \(i\)-th attempt succeeds and \(F_i\) be the event that it fails. With a homogeneous model:

\[
\Pr(S_i)=p,\qquad
\Pr(F_i)=q=1-p.
\]

Assume \(0<p\leq1\). If \(p=0\), no attempt can succeed under the model; the retry loop has no chance of terminating.

## 2. Number of attempts until the first success

Let \(T\) be the number of attempts performed up to and including the first success. Then:

- \(T=1\) if the first attempt succeeds.
- \(T=2\) if the first attempt fails and the second succeeds.
- \(T=k\) if the first \(k-1\) attempts fail and the \(k\)-th succeeds.

With independent attempts having success probability \(p\):

\[
\Pr(T=k)=q^{k-1}p,\qquad k=1,2,\ldots
\]

This is the geometric distribution under the convention of counting the number of attempts, including the successful one.

For example, if \(p=1/4\), the probability of succeeding specifically on the third attempt is:

\[
\Pr(T=3)=\left(\frac34\right)^2\frac14
=\frac9{64}.
\]

## 3. Probability of succeeding within at most \(r\) attempts

The algorithm succeeds within at most \(r\) attempts if not all \(r\) attempts fail.

Probability of failing in all \(r\) attempts:

\[
\Pr(T>r)=q^r=(1-p)^r.
\]

Therefore:

\[
\boxed{
\Pr(T\leq r)=1-(1-p)^r.
}
\]

As \(r\) increases, the completion probability increases and approaches 1 if \(p>0\).

If we require a success probability of at least \(1-\delta\), with \(0<\delta<1\), we need:

\[
1-(1-p)^r\geq1-\delta.
\]

Equivalently:

\[
(1-p)^r\leq\delta.
\]

For \(0<p<1\), taking logarithms:

\[
r\ln(1-p)\leq\ln\delta.
\]

Because \(\ln(1-p)<0\), the direction of the inequality must be reversed when dividing:

\[
\boxed{
r\geq\frac{\ln\delta}{\ln(1-p)}.
}
\]

The smallest integer number of attempts meeting the target is:

\[
r_{\min}=
\left\lceil
\frac{\ln\delta}{\ln(1-p)}
\right\rceil.
\]

If \(p=1\), only one attempt is needed. If \(p=0\), no finite number of attempts achieves positive success probability.

## 4. Expected number of attempts

The expectation can be derived from the geometric distribution:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{k=1}^{\infty}kq^{k-1}p\\
&=p\sum_{k=1}^{\infty}kq^{k-1}\\
&=\frac{p}{(1-q)^2}\\
&=\frac1p.
\end{aligned}
\]

We use \(1-q=p\) and the differentiated geometric series sum:

\[
\sum_{k=1}^{\infty}kq^{k-1}
=\frac1{(1-q)^2},\qquad 0\leq q<1.
\]

Another easier-to-remember way is to use the number of failures before success. Let \(R=T-1\). The expected number of failures is:

\[
\mathbb E[R]=\frac{q}{p}.
\]

Therefore:

\[
\mathbb E[T]=1+\frac qp
=\frac{p+q}{p}
=\frac1p.
\]

This result shows that the smaller the success probability, the larger the expected number of attempts.

## 5. Variance and variability

For the geometric distribution under the convention \(T=1,2,\ldots\):

\[
\boxed{
\operatorname{Var}(T)=\frac{1-p}{p^2}
=\frac q{p^2}.
}
\]

Standard deviation:

\[
\sigma_T=\frac{\sqrt q}{p}.
\]

When \(p\) is small, both the expectation and the standard deviation are large. Therefore, two systems with the same average running time can still have different levels of variability if their runtime distributions differ.

Examples:

| Success probability \(p\) | Expected attempts \(1/p\) | Variance \(q/p^2\) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 1/2 | 2 | 2 |
| 1/4 | 4 | 12 |
| 1/10 | 10 | 90 |
| 1/100 | 100 | 9,900 |

One should not look only at the expectation when a system has latency limits. Variance, probability of exceeding a budget, and high percentiles can also be important.

## 6. Expected number of failures

Let \(R\) be the number of failures before the first success. Because \(R=T-1\):

\[
\boxed{
\mathbb E[R]=\frac{1-p}{p}.
}
\]

If the success probability is \(p=0.2\), the expected total number of attempts is 5, of which the expected number of failures is 4.

Distinguish the two quantities:

- Total attempts include the successful attempt.
- Retries often count only the failed attempts before the successful one.

Therefore, when a reference mentions "expected number of retries", one must check whether it is using \(1/p\) or \((1-p)/p\).

## 7. Expected cost when each attempt has the same cost

Suppose each attempt takes exactly \(c\) units of time or work. The algorithm stops immediately after the first success. Total cost:

\[
C=cT.
\]

By linearity of expectation:

\[
\boxed{
\mathbb E[C]=c\mathbb E[T]=\frac cp.
}
\]

If \(c=O(f(n))\) and \(p\) depends on the input size \(n\), then:

\[
\mathbb E[C]=O\left(\frac{f(n)}{p(n)}\right).
\]

Example:

- Generating and checking one candidate takes \(O(n)\).
- The probability that a candidate is valid is \(p(n)=1/n\).

Then:

\[
\mathbb E[C]=O(n)\cdot n=O(n^2).
\]

One cannot conclude the algorithm has \(O(n)\) expected time merely because one attempt takes \(O(n)\).

## 8. Different costs for success and failure

In practice, a failed attempt may exit early, whereas a successful attempt must perform an extra verification step or save the result.

Suppose:

- Each successful attempt has average cost \(c_s\).
- Each failed attempt has average cost \(c_f\).
- A successful outcome has probability \(p\), and a failed outcome has probability \(q=1-p\).
- The outcome/cost pairs of the attempts are independent and identically distributed.

Before succeeding, the expected number of failures is \(q/p\). There is exactly one successful attempt. Therefore:

\[
\boxed{
\mathbb E[C]
=c_s+\frac qp c_f.
}
\]

Equivalently:

\[
\mathbb E[C]=\frac{pc_s+qc_f}{p}.
\]

If \(c_s=c_f=c\), we recover \(c/p\).

If the cost of an attempt depends on whether it succeeds or fails, one must not take an arbitrary average cost and divide by \(p\). One must compute the conditional average by outcome as in the formula above.

## 9. Attempt cost varying by attempt number

It is possible that the \(i\)-th attempt has a deterministic cost \(c_i\), for example because data size or waiting time grows progressively. With fixed success probability \(p\), the \(i\)-th attempt is executed only if the previous \(i-1\) attempts failed.

Probability that attempt \(i\) is started:

\[
\Pr(T\geq i)=q^{i-1}.
\]

Therefore:

\[
\boxed{
\mathbb E[C]
=\sum_{i=1}^{\infty}q^{i-1}c_i.
}
\]

If each attempt has cost \(c_i=c\), the sum is:

\[
\sum_{i=1}^{\infty}q^{i-1}c
=\frac c{1-q}
=\frac cp.
\]

If cost grows with the attempt number, the series can be much larger or even diverge. For example, if cost grows geometrically \(c_i=c_0a^{i-1}\), then:

\[
\mathbb E[C]
=c_0\sum_{i=1}^{\infty}(aq)^{i-1}.
\]

The series converges when \(aq<1\), and in that case:

\[
\mathbb E[C]=\frac{c_0}{1-aq}.
\]

If \(aq\geq1\), the expected cost is infinite in this model, even though the probability of eventual success is still 1 when \(p>0\).

## 10. Bounded retries

An algorithm does not necessarily have to keep trying until success. It can stop after at most \(r\) attempts and return a failure status, report an error, or switch to a fallback algorithm.

Let:

\[
T_r=\min(T,r)
\]

be the actual number of attempts when capped at a maximum of \(r\).

We have:

\[
\Pr(T_r\geq i)=q^{i-1},
\qquad i=1,\ldots,r.
\]

By the formula for expectation via survival probabilities:

\[
\begin{aligned}
\mathbb E[T_r]
&=\sum_{i=1}^{r}\Pr(T_r\geq i)\\
&=\sum_{i=1}^{r}q^{i-1}\\
&=\frac{1-q^r}{1-q}.
\end{aligned}
\]

Since \(1-q=p\):

\[
\boxed{
\mathbb E[T_r]=\frac{1-q^r}{p}.
}
\]

Probability of exhausting the limit without succeeding:

\[
\boxed{\Pr(\text{exhausted attempts and failed})=q^r.}
\]

If the cost per attempt is \(c\), the expected attempt cost is:

\[
\boxed{
\mathbb E[C_{\mathrm{attempts}}]
=c\frac{1-q^r}{p}.
}
\]

Limiting the number of attempts creates a trade-off: the maximum cost is bounded, but there remains a probability of not completing.

## 11. Combining retries with a fallback plan

After \(r\) failures, the algorithm can run a fallback plan with cost \(C_b\). Then:

\[
C=cT_r+\mathbf 1_{\{T>r\}}C_b.
\]

Taking expectation:

\[
\boxed{
\mathbb E[C]
=c\frac{1-q^r}{p}+q^r C_b.
}
\]

If the fallback cost also depends on the state after \(r\) failures, replace \(C_b\) with the conditional expectation:

\[
\mathbb E[C]
=c\frac{1-q^r}{p}
+q^r\mathbb E[C_b\mid T>r].
\]

For example, an algorithm tries generating a random configuration at most 20 times. If it still fails, it switches to a slower deterministic algorithm that is guaranteed to find a configuration if one exists.

This is a useful design pattern when wanting to combine the good average speed of a randomized algorithm with a time bound or the certainty of a fallback plan.

## 12. Choosing the number of attempts from an allowable error probability

Suppose the failure probability is required not to exceed \(\delta\). We need:

\[
q^r\leq\delta.
\]

For \(0<p<1\):

\[
r\geq\frac{\ln\delta}{\ln q}.
\]

Choose:

\[
r=\left\lceil\frac{\ln\delta}{\ln(1-p)}\right\rceil.
\]

When \(p\) is small, we have the inequality:

\[
(1-p)^r\leq e^{-pr}.
\]

Therefore, a sufficiently safe choice is:

\[
\boxed{
r\geq\frac{\ln(1/\delta)}p.
}
\]

This is a simple bound, usually slightly conservative compared to the exact logarithmic formula.

For example, if each attempt succeeds with probability at least \(0.1\), and we want the failure probability after the cap to be at most \(0.001\), we can choose:

\[
r\geq\frac{\ln 1000}{0.1}\approx69.08.
\]

Choosing 70 attempts guarantees a failure probability smaller than the target by the exponential bound. If \(p\) is known exactly, the logarithmic formula can be used to find the smallest number of attempts.

## 13. Success probability varying across attempts

Not all attempts have the same success probability. Let \(p_i\) be the probability that the \(i\)-th attempt succeeds conditioned on all previous attempts having failed:

\[
p_i=\Pr(S_i\mid F_1,\ldots,F_{i-1}).
\]

Set:

\[
q_i=1-p_i.
\]

Probability of still having to try up to attempt \(i\):

\[
s_i=\Pr(T\geq i)
=\prod_{j=1}^{i-1}q_j,
\]

with the convention \(s_1=1\).

Probability of succeeding specifically at attempt \(i\):

\[
\Pr(T=i)=s_i p_i.
\]

Probability of not having succeeded after \(r\) attempts:

\[
\boxed{
\Pr(T>r)=\prod_{i=1}^{r}(1-p_i).
}
\]

Expected number of attempts until success, if the sequence can continue indefinitely:

\[
\boxed{
\mathbb E[T]=\sum_{i=1}^{\infty}s_i
=\sum_{i=1}^{\infty}
\prod_{j=1}^{i-1}(1-p_j).
}
\]

If the deterministic cost of attempt \(i\) is \(c_i\), the expected total cost is:

\[
\boxed{
\mathbb E[C]=\sum_{i=1}^{\infty}s_i c_i,
}
\]

provided the expectation series converges.

## 14. Conditional success probability and adaptive state

Defining conditional \(p_i\) is very useful when the algorithm changes state after each failure.

Examples:

- Each attempt eliminates a failed candidate.
- The algorithm updates parameters or selects a new search region.
- Each retransmission uses a different route.
- A randomized search algorithm remembers visited states.

In these cases, the attempts are not necessarily independent. However, if the conditional success probability \(p_i\) after any failure history is known, the survival probability product formula still holds.

If there is a uniform lower bound:

\[
p_i\geq p_{\min}>0
\]

for all attempts and all valid failure histories, then:

\[
s_i\leq(1-p_{\min})^{i-1}.
\]

It follows that:

\[
\boxed{\mathbb E[T]\leq\frac1{p_{\min}}.}
\]

If each attempt costs at most \(c_{\max}\), then:

\[
\boxed{\mathbb E[C]\leq\frac{c_{\max}}{p_{\min}}.}
\]

This is a way to prove finite expectation without assuming complete independence.

## 15. Almost sure success yet infinite expectation

An eventual success probability of 1 is not sufficient to conclude that the expected number of attempts is finite.

Consider a model with conditional success probabilities:

\[
p_i=\frac1{i+1},\qquad i=1,2,\ldots
\]

Then:

\[
q_i=\frac i{i+1}.
\]

Probability of failing across \(r\) attempts:

\[
\begin{aligned}
\Pr(T>r)
&=\prod_{i=1}^{r}\frac i{i+1}\\
&=\frac1{r+1}.
\end{aligned}
\]

As \(r\to\infty\), this probability goes to 0. Therefore, the algorithm eventually succeeds with probability 1.

However:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{i=1}^{\infty}\Pr(T\geq i)\\
&=1+\sum_{r=1}^{\infty}\frac1{r+1}\\
&=\infty.
\end{aligned}
\]

Because the harmonic series diverges, the expected number of attempts is infinite. This example shows why we must distinguish:

- **Almost sure termination:** the probability of never succeeding is 0.
- **Finite expected time:** the sum of probabilities of still running at each step converges.

The two properties are not equivalent.

## 16. Example: rejection sampling

Suppose an algorithm generates candidates uniformly from a set \(U\) of \(N\) elements. Only \(K\) elements satisfy the desired condition.

In each generation step:

1. Pick a candidate uniformly from \(U\).
2. Check whether the candidate belongs to the valid set.
3. Accept if valid; otherwise discard and regenerate.

Acceptance probability:

\[
p=\frac KN.
\]

Expected number of generations:

\[
\boxed{\mathbb E[T]=\frac NK.}
\]

Expected number of rejections:

\[
\boxed{\mathbb E[R]=\frac{N-K}{K}.}
\]

If generating and checking each candidate costs \(c\), expected cost:

\[
\mathbb E[C]=c\frac NK.
\]

When the valid set is very small compared to the entire candidate set, \(K/N\) is small and rejection sampling can be very expensive. In that case, one should look for a way to generate directly from the valid set if possible.

## 17. Sampling with and without replacement in retries

If each attempt samples uniformly with replacement from \(N\) elements and there are \(K\) successful elements, the success probability per attempt is:

\[
p=\frac KN.
\]

The draws are independent, so the number of attempts is geometrically distributed with expectation \(N/K\).

If sampling without replacement, the success probability changes after each draw. If the population has \(K\) successful elements, the process is guaranteed to encounter a success after at most \(N-K+1\) attempts, because it cannot exhaust all \(N-K\) failing elements without leaving a successful element.

If the order of the elements is an equiprobable random permutation, the position of the first successful element has expectation:

\[
\boxed{\mathbb E[T]=\frac{N+1}{K+1}.}
\]

This result differs from \(N/K\) for sampling with replacement. When \(K\) is small, sampling without replacement avoids re-drawing a failed element encountered earlier.

## 18. Example: finding an empty slot by random selection

Suppose a table has \(N\) slots, of which \(K\) slots are currently empty. An algorithm picks a slot at random and checks whether it is empty. If the slot is already occupied, the algorithm retries.

If each selection is independent and with replacement:

\[
p=\frac KN.
\]

Expected number of attempts:

\[
\mathbb E[T]=\frac NK.
\]

If the table fills up gradually during execution, \(K\) decreases after each allocation. The success probability is no longer fixed. An analysis using \(p=K_0/N\) for the entire process can be wrong because it ignores the changing state.

When many slots must be allocated and re-picking already checked slots is not allowed, one can use a random permutation or a structure storing the remaining empty slots. Data representation can eliminate many failed attempts.

## 19. Example: Las Vegas algorithms

A Las Vegas algorithm always returns the correct result upon termination, but its running time depends on random choices.

A possible implementation:

1. Generate a candidate randomly.
2. Check whether the candidate is a valid solution.
3. If valid, return it.
4. If not, retry.

If the success probability per attempt is \(p(n)\) and the cost of one attempt is \(c(n)\), the expected time is:

\[
\mathbb E[T(n)]=\frac{c(n)}{p(n)}
\]

in the model where each attempt's cost is independent of the outcome.

An important condition is that the algorithm must have a way to verify a candidate. If it could return a wrong answer without detecting it, retrying would no longer guarantee an always-correct result.

If \(p(n)\) has an inverse polynomial lower bound:

\[
p(n)\geq\frac1{\operatorname{poly}(n)},
\]

and the cost of each attempt is polynomial, the expected time is also polynomial. If \(p(n)\) is exponentially small, the expected time can be exponentially large.

## 20. Distinguishing Las Vegas and Monte Carlo

Two common classes of randomized algorithms:

| Property | Las Vegas | Monte Carlo |
|---|---|---|
| Correctness upon termination | Always correct | May err with bounded probability |
| Running time | Random | Usually has a deterministic time bound |
| Risk handling | Can retry until a correct result is found | Accepts error probability or repeats to reduce error |
| Quantities analyzed | Expected running time, tail probability | Error probability and running time |

A Monte Carlo algorithm can be repeated independently to reduce its error probability. However, repetition helps when there is a way to combine results or check correctness.

If an algorithm has one-sided error and can verify a positive candidate, it can be rerun until a valid witness is found. If it has two-sided error and no verifier, taking the result of the last run does not automatically turn the algorithm into a Las Vegas algorithm.

## 21. Repeating to reduce error probability

Suppose an independent algorithm has error probability \(e<1/2\). Run it \(r\) independent times and take the majority vote.

If each run has the same error probability and errors are independent, the probability that the majority is wrong can be bounded by Chernoff's inequality:

\[
\Pr(\text{majority is wrong})
\leq
\exp\left(-2r\left(\frac12-e\right)^2\right).
\]

Therefore, to ensure the error probability is at most \(\delta\), a sufficient bound is:

\[
r\geq
\frac{\ln(1/\delta)}
{2(1/2-e)^2}.
\]

This is repetition to reduce error via voting, which differs from retrying until the first success. In the retry case, the algorithm recognizes failure and stops upon encountering success; in voting, it must run the full number of times and combine the results.

## 22. Success probability must be proved

One cannot simply say "pick randomly so it will eventually succeed." One must prove a bound for \(p\).

Common methods:

- Count the number of successful outcomes over the total number of equiprobable outcomes.
- Use symmetry to determine the probability of a choice.
- Use conditional probability after each failure.
- Use probability inequalities to lower-bound the success probability.
- Analyze the data structure and state to prove the number of valid candidates.

If the success probability depends on the input, the bound in terms of \(n\) must be stated explicitly. A bound \(p(n)\geq c\) for a constant \(c>0\) gives \(O(1)\) expected attempts. A bound \(p(n)\geq1/n^d\) gives \(O(n^d)\) expected attempts.

If only the average success probability over an input distribution is known, the conclusion is an expectation over that distribution. It is not necessarily a bound for every individual input.

## 23. Very small success probability

Suppose:

\[
p(n)=2^{-n}.
\]

Then:

\[
\mathbb E[T(n)]=2^n.
\]

Each attempt may be very cheap, but the expected number of attempts grows exponentially. Such an algorithm does not have polynomial expected time just because a single attempt is polynomial.

Conversely, if:

\[
p(n)=\frac1{n^d}
\]

and one attempt costs \(O(n^k)\), then:

\[
\mathbb E[C(n)]=O(n^{k+d}).
\]

This is why a lower bound on success probability is just as important as analyzing the cost of a single attempt.

## 24. Tail bounds on the number of attempts

With a fixed success probability \(p\), we have:

\[
\Pr(T>r)=q^r.
\]

Because \(q=1-p\leq e^{-p}\):

\[
\boxed{
\Pr(T>r)\leq e^{-pr}.
}
\]

This bound shows that the probability of having to try more than \(r\) times decays exponentially.

If we want:

\[
\Pr(T>r)\leq n^{-c},
\]

it suffices to choose:

\[
r\geq\frac{c\ln n}{p}.
\]

When \(p\) is a constant, \(O(\log n)\) attempts suffice for the probability of exceeding the limit to decay polynomially in \(n\).

The expectation \(1/p\) and the tail bound \(e^{-pr}\) answer two different questions:

- Expectation: on average, how many attempts are needed.
- Tail bound: what is the probability of having to try longer than a specific threshold.

## 25. Backoff policies and waiting cost

In distributed systems, re-sending immediately after each failure can increase load and cause many clients to keep colliding. Exponential backoff increases the waiting time after each failure.

Suppose after the \(i\)-th failure, the system waits \(d_i\) before the next attempt. With independent failure probability \(q\), the \(i\)-th wait occurs only if all first \(i\) attempts fail:

\[
\Pr(\text{must wait }d_i)=q^i.
\]

Therefore:

\[
\boxed{
\mathbb E[W]=\sum_{i=1}^{\infty}q^i d_i.
}
\]

If:

\[
d_i=d_0a^{i-1},\qquad a>1,
\]

then:

\[
\mathbb E[W]
=d_0q\sum_{i=1}^{\infty}(aq)^{i-1}.
\]

The series converges when \(aq<1\), and:

\[
\mathbb E[W]=\frac{d_0q}{1-aq}.
\]

If \(aq\geq1\), the expected waiting time is infinite in this unbounded backoff model. Therefore, exponential backoff needs a retry limit, a time cap, or a stopping policy suited to system requirements.

In implementations, backoff often includes jitter (random noise) so that multiple clients do not wake up at the same time. With jitter, one must use the expectation of the conditional waiting time instead of a fixed sequence \(d_i\).

## 26. Bounded retries and latency limits

A practical system typically sets:

- Maximum number of attempts.
- Maximum waiting time between attempts.
- Overall deadline for the entire operation.
- Fallback plan when attempts are exhausted.

If each attempt has maximum cost \(c_{\max}\), there are at most \(r\) attempts, and total waiting time is at most \(W_{\max}\), execution time is bounded by:

\[
C_{\max}\leq r c_{\max}+W_{\max}+C_{\mathrm{fallback,max}}.
\]

This is a hard bound if each component has a hard bound. It differs from the expected bound \(c/p\), which does not prevent a rare long sequence.

If a deadline cuts off an attempt midway, the cost model must account for the work performed before stopping. One cannot always treat every attempt as atomic with a fixed cost.

## 27. Success probability can increase or decrease over time

A retry strategy can improve success probability after each failure, for example by eliminating an already checked region. Conversely, the probability can decrease as valid resources are depleted.

If \(p_i\) is the conditional success probability on attempt \(i\), the probability of eventual success after \(r\) attempts is:

\[
1-\prod_{i=1}^{r}(1-p_i).
\]

When \(p_i\) increases with \(i\), the formula still holds. One must not replace all \(p_i\) with \(p_1\) or the arithmetic mean without proving an appropriate bound.

If all \(p_i\geq p_{\min}\), we have the bound:

\[
\Pr(T>r)\leq(1-p_{\min})^r.
\]

If only an average \(p_i\) in some sense is known, one must examine dependencies and conditioning history before deducing survival probabilities.

## 28. Comparing retries with sampling without replacement

Suppose there are \(N\) candidates, of which \(K\) candidates succeed.

**With replacement:** each selection is independent, success probability \(p=K/N\). The expected number of attempts is \(N/K\), but a failed candidate may be tried repeatedly.

**Without replacement:** each candidate is examined at most once. If chosen in random order, the position of the first success has expectation \((N+1)/(K+1)\), and the process is guaranteed to succeed no later than attempt \(N-K+1\).

Sampling without replacement reduces wasted repetition when the candidate set is finite and examined candidates can be marked. However, it may require memory or data structures to avoid duplicate selection. If the population is too large or cannot be stored, sampling with replacement may be simpler.

## 29. Impact on time, memory, and I/O

Retry analysis does not consist solely of iteration counts:

- **CPU time:** cost of generating candidates, checking, updating state, and retrying.
- **Memory:** list of tried candidates, deduplication set, RNG state, or buffers.
- **I/O:** re-reading data, sending packets, logging, or accessing remote resources.
- **Synchronization:** multiple processes may retry concurrently and contend for the same resource.

If an attempt generates large data and then fails, cleanup cost is also part of the actual cost. If a later attempt reuses intermediate results, cost may decrease; then attempts no longer have the same cost and one must use a sum weighted by survival probabilities.

In distributed systems, a request may already have been processed by the server while the response was lost. Retransmitting may execute the action a second time. Therefore, retries require an idempotency key or a deduplication mechanism if the action is not allowed to repeat.

## 30. Pseudocode for unbounded retry

~~~text
RETRY-UNTIL-SUCCESS():
    while true:
        candidate = GENERATE-CANDIDATE()
        if VERIFY(candidate):
            return candidate
~~~

For the algorithm to be meaningful:

- GENERATE-CANDIDATE must have a well-defined distribution in the model.
- VERIFY must accurately recognize valid candidates.
- Positive success probability must be proved.
- If used to prove finite expected time, a sufficiently strong lower bound on conditional success probability is needed.

If the success probability is positive but very small, the algorithm still terminates almost surely in the independent model, yet the expectation may be too large for practical use.

## 31. Pseudocode for bounded retry and fallback

~~~text
RETRY-WITH-LIMIT(r):
    for attempt = 1 to r:
        candidate = GENERATE-CANDIDATE()
        if VERIFY(candidate):
            return SUCCESS(candidate)

    return FALLBACK-OR-FAILURE()
~~~

If each attempt is independent with success probability \(p\), the probability of reaching the fallback plan is:

\[
q^r=(1-p)^r.
\]

If the fallback plan always returns the correct answer and has finite time, the overall algorithm can have a maximum time bound. If the fallback plan only reports failure, the algorithm's output may be incomplete, though this probability is bounded by \(q^r\).

## 32. Numerical example of expected cost

A configuration-generation algorithm has:

- Probability of a valid configuration per attempt: \(p=0.05\).
- Cost to generate and check one configuration: \(c=4\) milliseconds.

Expected number of attempts:

\[
\mathbb E[T]=\frac1{0.05}=20.
\]

Expected time:

\[
\mathbb E[C]=20\cdot4=80\text{ ms}.
\]

If capped at a maximum of 60 attempts, failure probability:

\[
\Pr(T>60)=0.95^{60}\approx0.0461.
\]

Probability of succeeding within 60 attempts:

\[
1-0.95^{60}\approx0.9539.
\]

Expected number of attempts when capped at 60:

\[
\mathbb E[T_{60}]
=\frac{1-0.95^{60}}{0.05}
\approx19.08.
\]

Expected attempt time is approximately:

\[
4\cdot19.08\approx76.3\text{ ms}.
\]

If all 60 attempts are exhausted, the algorithm may switch to a fallback plan. One must add the fallback cost weighted by probability \(0.95^{60}\).

## 33. Comparing expectation and time percentiles

With \(p=0.1\), the expected number of attempts is 10. However, the probability of needing more than 10 attempts is still:

\[
\Pr(T>10)=0.9^{10}\approx0.3487.
\]

Nearly 35% of attempt sequences may need more than 10 attempts. Thus, an expectation of 10 does not mean almost all runs finish within 10 attempts.

To achieve at least 99% completion probability, we need:

\[
r\geq\frac{\ln0.01}{\ln0.9}\approx43.71.
\]

Choose 44 attempts. This number of attempts is much larger than the expectation, but guarantees a failure probability below 1%.

When designing a service, one must determine whether the target is:

- Average time.
- 95th, 99th, or higher percentile.
- Probability of exceeding a deadline.
- Maximum time bound.

An algorithm with a low expectation can still be unsuitable if the tail of the distribution is too long.

## 34. Worst-case input vs. distributional analysis

Suppose \(p(x)\) is the success probability when the input is \(x\). Conditional expected time given the input:

\[
\mathbb E[T\mid x]=\frac1{p(x)}
\]

in the homogeneous per-attempt model.

If inputs are drawn from a distribution \(\mathcal D\), the overall expected time is:

\[
\mathbb E_{x\sim\mathcal D}
\left[\mathbb E[T\mid x]\right]
=\mathbb E_{x\sim\mathcal D}\left[\frac1{p(x)}\right].
\]

This expression cannot be replaced by:

\[
\frac1{\mathbb E_{x\sim\mathcal D}[p(x)]}
\]

in general. The reciprocal function is nonlinear; inputs with very small success probability can increase expected time dramatically.

If a guarantee is needed for every input, find:

\[
p_{\min}(n)=\min_{x:\,|x|=n}p(x).
\]

When \(p_{\min}(n)>0\), we have:

\[
\mathbb E[T\mid x]\leq\frac1{p_{\min}(n)}
\]

for every input of size \(n\).

## 35. Lower bound on the time of a retry algorithm

If each attempt has only success probability \(p\), every algorithm must observe enough information to distinguish a successful attempt from a failed one. In the model of independent attempts stopping at the first success, the number of attempts is geometrically distributed; hence:

\[
\mathbb E[T]=\frac1p.
\]

This is not a lower bound for all algorithms solving the same problem. Another algorithm might directly construct a valid solution, improve \(p\), or avoid retrying. The formula is the exact cost of this specific independent-repetition strategy itself.

When comparing against a deterministic algorithm or another randomized algorithm, one must compare under the same input model, the same correctness requirements, and the same verification cost.

## 36. Empirically measuring success probability

To estimate \(p\), one can run \(M\) independent attempts and record \(X\) successes:

\[
\widehat p=\frac XM.
\]

This estimator has expectation \(p\) and variance:

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}M.
\]

Estimated standard error:

\[
SE(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}M}.
\]

If the number of successes is very small or 0, a normal approximation may be inappropriate. One must use a binomial confidence interval or appropriate probability bounds instead of concluding \(p=0\) from a single unsuccessful sample.

When estimating expected time, one should measure separately:

- Candidate generation time.
- Verification time.
- Number of attempts until success.
- Waiting time and I/O cost.
- Retry rate by input and state.

A single total-time measurement makes it hard to identify what makes the algorithm slow.

## 37. Risks when using empirical measurements

- **Sample too small:** not observing a rare failure does not mean the failure probability is 0.
- **Unrepresentative inputs:** success probability may vary with data distribution.
- **Non-independent trials:** the RNG or shared state can introduce correlation.
- **Measuring only successful attempts:** omitting failed attempts causes average time to be underestimated.
- **Excluding waiting time:** retries in networked systems can be dominated by backoff.
- **Omitting verification cost:** candidates must be checked before acceptance.
- **Using mean instead of percentiles:** long-tailed times can hurt real-world experience even with a low mean.

## 38. Procedure for analyzing a retry algorithm

When encountering an algorithm with a retry loop:

1. **Define success:** what condition makes the algorithm stop?
2. **Describe one attempt:** what is generated, what is checked, what costs are incurred?
3. **Compute probability:** find \(p\) or conditional probabilities \(p_i\).
4. **Check assumptions:** are attempts independent, identical, or state-dependent?
5. **Compute attempt-count distribution:** geometric if \(p\) is fixed; product of survival probabilities if \(p_i\) varies.
6. **Compute expectation:** use \(1/p\) or the sum of probabilities of still needing to try.
7. **Compute cost:** multiply by cost per attempt only when assumptions hold; if cost varies, sum weighted by the probability the attempt is executed.
8. **Examine state potential:** if failure eliminates candidates or alters the structure, incorporate that state into \(p_i\) and cost.
9. **Specify stopping policy:** unbounded, maximum \(r\), deadline, or fallback plan.
10. **Compute failure probability:** for fixed \(p\), it is \(q^r\); for \(p_i\), it is the product of \(1-p_i\).
11. **Analyze the tail:** compute probability of exceeding budget, not just expectation.
12. **Account for memory and I/O:** tried state, regenerated data, retransmitted messages, and cleanup costs.
13. **Check correctness:** does the verifier accurately recognize success?
14. **Measure empirically:** estimate \(p\), runtime distribution, and percentiles on representative data.

## 39. Common mistakes

- **Counting only the cost of a single attempt:** one must account for expected attempts or bounded cost.
- **Using \(1/p\) when attempts are non-homogeneous:** one must use the product of survival probabilities and sum for expectation.
- **Confusing number of attempts with number of retries:** \(1/p\) includes the successful attempt, while expected failures is \((1-p)/p\).
- **Assuming positive success probability is enough:** a sufficiently strong bound is needed if finite or polynomial expectation is desired.
- **Confusing almost sure termination with finite expectation:** termination probability 1 does not guarantee finite expected attempts.
- **Ignoring different costs for success and failure:** use \(c_s+(q/p)c_f\) when the two conditional costs differ.
- **Ignoring cost increasing with attempt number:** one must sum \(q^{i-1}c_i\), not multiply by a fixed cost if cost varies.
- **Forgetting the probability of exhausting the limit:** after \(r\) attempts, the probability of not succeeding is \(q^r\).
- **Setting attempt limits by intuition:** use the error probability target \(\delta\) to compute \(r\).
- **Assuming retries are always safe:** retransmission can execute an action twice if the system is not idempotent.
- **Confusing Las Vegas with Monte Carlo:** one is always correct upon termination, while the other allows error probability.
- **Using expectation as a maximum latency bound:** one must analyze tail probabilities or cap the number of attempts.
- **Ignoring changing state:** eliminating failed candidates can make \(p_i\) increase; depleting resources can make \(p_i\) decrease.
- **Estimating \(p\) from too few runs:** observing no successes does not prove probability 0.

## 40. Self-check

**Question 1.** If each independent attempt has success probability \(p\), what is the expected number of attempts until the first success?

**Answer:** \(1/p\), following the geometric distribution counting the successful attempt as well.

**Question 2.** What is the expected number of failures before the first success?

**Answer:** \((1-p)/p\).

**Question 3.** What is the probability of not having succeeded after \(r\) attempts?

**Answer:** \((1-p)^r\).

**Question 4.** If each attempt costs \(c\) and is independent of the outcome, what is the expected cost until success?

**Answer:** \(c/p\).

**Question 5.** If success cost is \(c_s\) and failure cost is \(c_f\), what is the expected total cost?

**Answer:** \(c_s+((1-p)/p)c_f\), for independent and identically distributed attempts.

**Question 6.** When success probability varies across attempts, what is the probability of not having succeeded after \(r\) attempts?

**Answer:** \(\prod_{i=1}^{r}(1-p_i)\), where \(p_i\) is the conditional success probability after previous attempts failed.

**Question 7.** Why does almost sure termination not imply finite expected time?

**Answer:** The survival probability can approach 0 while the sum of survival probabilities still diverges; in that case, the algorithm terminates with probability 1, yet the expected number of attempts is infinite.

**Question 8.** To ensure the failure probability after at most \(r\) attempts is at most \(\delta\), what condition is needed?

**Answer:** \((1-p)^r\leq\delta\), equivalently \(r\geq\ln(\delta)/\ln(1-p)\) when \(0<p<1\).

## Conclusion

Retry algorithms must be analyzed using both success probability and the cost of each attempt. For independent attempts with the same success probability \(p\), the number of attempts until success follows a geometric distribution with expectation \(1/p\), and the probability of failing after \(r\) attempts is \((1-p)^r\). If each attempt has cost \(c\) independent of outcome, the expected cost is \(c/p\); if success and failure costs differ, conditional costs must be used. When probability changes with state, use conditional success probabilities \(p_i\) and sum survival probabilities. Bounded retries allow controlling error probability and maximum time, but fallback costs must also be included. A complete analysis must distinguish almost sure termination from finite expectation, Las Vegas from Monte Carlo, expectation from tail probability, while accounting for verification cost, memory, I/O, and the effects of retransmission.
