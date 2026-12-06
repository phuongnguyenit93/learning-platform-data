# Amplifying success probability via independent repetition

A randomized algorithm may be correct with high probability yet still have a chance of returning an incorrect result. In many problems, we do not need to redesign the underlying algorithm to reduce the error probability; we only need to run it multiple times with independent random choices and combine the results according to an appropriate rule. That technique is called **probability amplification**.

The basic idea is to turn a moderate success guarantee into a stronger guarantee. If each independent run has a probability of being correct greater than \(1/2\) by a fixed margin, the majority-vote result will fail with a probability that decreases exponentially with the number of repetitions. If the algorithm has one-sided error and we can check an answer or a certificate, repetition can make the miss probability decrease exponentially. For numerical estimation algorithms, the median of multiple independent results can amplify the probability of lying within the allowed error interval.

This lesson derives the amplification formulas, proves probability bounds using Hoeffding's and Chernoff's inequalities, distinguishes two-sided error from one-sided error, and analyzes the impact on time, memory, and implementation. The content falls within **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**: we evaluate the correctness, cost, and probabilistic behavior of algorithms as a function of input size. In the **Randomized Algorithms** chapter, the focus is on how to increase reliability in a controlled manner while explicitly stating the independence assumption and additional cost.

## 1. Goal of probability amplification

Let \(A\) be a randomized algorithm solving a problem. For a fixed input \(x\), the algorithm's success probability is taken over its internal random choices:

\[
P(A(x)\text{ answers correctly})\ge p.
\]

We call \(p\) the lower bound on the success probability. If \(p\) is close to 1, the algorithm is already reliable. If \(p\) is only slightly above \(1/2\), we can repeat and combine the results to achieve a higher probability of correctness.

The goal is often stated using an error parameter \(\delta\), with \(0<\delta<1\):

\[
P(\text{final result is wrong})\le\delta.
\]

The smaller \(\delta\) is, the stronger the guarantee. We need to determine a number of repetitions \(k\) sufficient to achieve that bound, and then compute the corresponding execution cost.

### 1.1. Success probability must be understood per input

An algorithmic guarantee typically has the form:

\[
\forall x,\quad P(A(x)\text{ is correct})\ge p.
\]

This means that for each valid input \(x\), the probability is taken over the algorithm's internal randomness and always has the lower bound \(p\). This is a stronger guarantee than stating that the average correctness probability over an input distribution is \(p\).

If only an average guarantee over an input distribution is available, the amplification conclusion also applies only under that distribution, unless a per-input bound can additionally be proved.

### 1.2. Independent success is the key condition

Each repetition must use fresh random choices so that the success events of the runs are independent, once the input is fixed. Running the same program again with the same seed, the same random bit stream, or the same stored random decisions does not produce independent trials.

If the runs are strongly correlated, repeating many times may not improve the probability. For example, if all runs share a bad pivot choice, all may fail together. Therefore, the source of randomness and how it is initialized must be clearly described.

## 2. Independent repetition and majority voting

Suppose a single run answers correctly with probability at least:

\[
p=\frac12+\varepsilon,
\qquad \varepsilon>0.
\]

Run the algorithm independently \(k\) times on the same input:

\[
A_1(x),A_2(x),\ldots,A_k(x).
\]

If each run returns a value in the same answer domain and more than half of the runs answer correctly, the majority result will be correct. When \(k\) is odd, there is no tie.

Define the indicator variables:

\[
I_i=
\begin{cases}
1,&\text{if run }i\text{ answers correctly},\\
0,&\text{if run }i\text{ answers incorrectly}.
\end{cases}
\]

The total number of correct runs is:

\[
X=\sum_{i=1}^{k}I_i.
\]

Because the runs are independent and each has probability of correctness at least \(p\), we have:

\[
\mathbb{E}[X]\ge kp.
\]

A wrong majority result can occur only if:

\[
X\le\frac{k}{2}.
\]

The gap between the expected number of correct runs and the majority threshold is at least:

\[
kp-\frac{k}{2}=k\left(p-\frac12\right)=k\varepsilon.
\]

Therefore, we need to bound the probability that the sum \(X\) deviates below the majority threshold.

## 3. Hoeffding bound for majority voting

For independent random variables \(I_i\) taking values in \([0,1]\), Hoeffding's inequality states:

\[
P\left(X-\mathbb{E}[X]\le-t\right)
\le\exp\left(-\frac{2t^2}{k}\right).
\]

Substituting \(t=k\varepsilon\):

\[
\begin{aligned}
P(\text{majority is wrong})
&\le P\left(X\le\frac{k}{2}\right)\\
&\le\exp\left(-\frac{2(k\varepsilon)^2}{k}\right)\\
&=\boxed{\exp(-2k\varepsilon^2)}.
\end{aligned}
\]

Hence:

\[
\boxed{
P(\text{majority is wrong})\le e^{-2k\varepsilon^2}.
}
\]

This bound decreases exponentially as \(k\) increases. We do not need all runs to have the same success probability; we only need them to be independent and each to have correctness probability at least \(1/2+\varepsilon\).

### 3.1. Choosing the number of repetitions to achieve error probability \(\delta\)

To ensure the error probability does not exceed \(\delta\), we require:

\[
e^{-2k\varepsilon^2}\le\delta.
\]

Taking the natural logarithm:

\[
-2k\varepsilon^2\le\ln\delta.
\]

Since \(\ln\delta<0\), it follows that:

\[
\boxed{
k\ge\frac{\ln(1/\delta)}{2\varepsilon^2}.
}
\]

If tie-free majority voting is needed, choose the smallest odd integer satisfying the bound:

\[
k=
\text{smallest odd integer not less than }
\frac{\ln(1/\delta)}{2\varepsilon^2}.
\]

Consequences:

- If \(\varepsilon\) is a constant, the number of repetitions grows only as \(O(\log(1/\delta))\).
- If the advantage \(\varepsilon\) is small, the number of repetitions grows as \(O(1/\varepsilon^2)\).
- To reduce the error probability exponentially, one only needs to increase the number of repetitions linearly in \(\log(1/\delta)\).

## 4. Example: base algorithm correct with probability \(2/3\)

Suppose a Monte Carlo algorithm has probability of correctness at least:

\[
p=\frac23.
\]

Then:

\[
\varepsilon=\frac23-\frac12=\frac16.
\]

Hoeffding bound for majority voting:

\[
P(\text{wrong})\le
\exp\left(-2k\left(\frac16\right)^2\right)
=e^{-k/18}.
\]

If we want the error probability to be at most \(10^{-6}\), we need:

\[
k\ge18\ln(10^6)\approx248.68.
\]

We choose \(k=249\), which is odd and satisfies the bound. Then:

\[
P(\text{wrong})\le e^{-249/18}<10^{-6}.
\]

The number 249 is a sufficient number of repetitions under the Hoeffding bound, not necessarily the smallest possible achievable in every algorithm. A more exact binomial tail analysis can yield a smaller number of repetitions.

## 5. Exact binomial and Chernoff bounds

If each run is independent and has the same correctness probability \(p\), then:

\[
X\sim\operatorname{Binomial}(k,p).
\]

For odd \(k\), the exact probability that the majority is wrong is:

\[
P(X\le(k-1)/2)
=\sum_{j=0}^{(k-1)/2}
\binom{k}{j}p^j(1-p)^{k-j}.
\]

This is the tail sum of the binomial distribution. We can compute it directly for moderate \(k\) or use Chernoff bounds to avoid summing many terms.

One form of the Chernoff bound for \(p>1/2\) is:

\[
P(X\le k/2)
\le \exp\left(-kD\left(\frac12\middle\|p\right)\right),
\]

where:

\[
D(a\|p)
=a\ln\frac{a}{p}
+(1-a)\ln\frac{1-a}{1-p}
\]

is the binary divergence. With \(a=1/2\):

\[
D\left(\frac12\middle\|p\right)
=-\frac12\ln(4p(1-p)).
\]

Therefore:

\[
P(\text{majority is wrong})
\le\left(2\sqrt{p(1-p)}\right)^k.
\]

When \(p>1/2\), we have \(2\sqrt{p(1-p)}<1\), so the bound still decreases exponentially.

Hoeffding has a simple expression and only requires the lower bound \(p\ge1/2+\varepsilon\). Chernoff can give a tighter bound when the exact success probability is known. When presenting a proof, one must state the exact version of the inequality and the assumptions used.

## 6. Success advantage smaller than \(1/6\)

Not every algorithm is correct with probability \(2/3\). Some algorithms are only slightly better than random guessing:

\[
p=\frac12+\varepsilon
\]

with \(\varepsilon\) very small.

For example, if \(\varepsilon=0.01\) and we want an error probability of at most \(0.01\), the Hoeffding bound requires:

\[
k\ge\frac{\ln100}{2(0.01)^2}
\approx23025.9.
\]

We must choose an odd number of at least 23027 according to this bound. This shows that amplification is still possible, but becomes expensive when the initial advantage is too small.

If the underlying algorithm can be improved to increase \(\varepsilon\), the total cost can drop significantly because the number of repetitions depends on the inverse square of the advantage:

\[
k=O\left(\frac{\log(1/\delta)}{\varepsilon^2}\right).
\]

## 7. When runs have unequal success probabilities

Suppose the \(i\)-th run has correctness probability \(p_i\), with:

\[
p_i\ge\frac12+\varepsilon
\]

for all \(i\), and the runs are independent. Then:

\[
\mathbb{E}[X]=\sum_{i=1}^{k}p_i
\ge k\left(\frac12+\varepsilon\right).
\]

Hoeffding still applies to sums of independent variables bounded in \([0,1]\), so:

\[
P(X\le k/2)\le e^{-2k\varepsilon^2}.
\]

Thus, the runs do not need to be identically distributed. The lower bound on success must be guaranteed for every run, and independence must still be preserved.

If only some runs have a positive advantage while others have a correctness probability below \(1/2\), the bound above cannot be used directly. One must compute a lower bound on the total expectation and re-examine the deviation from the majority threshold.

## 8. Even number of repetitions and tie handling

When \(k\) is even, a strict majority might not occur if the number of correct votes equals the number of wrong votes. There are several ways to handle this:

- Choose an odd \(k\) from the start.
- If tied, perform one additional independent run and decide according to a predefined rule.
- Use a randomized tie-breaking rule, but include the tie probability in the analysis.

Choosing an odd \(k\) is usually the simplest. One should not assume by default that ties always count as success or failure without stating the combining rule explicitly.

If using a rule that runs additional trials until the tie is broken, one must analyze the number of extra runs and ensure the algorithm terminates. In time-bounded designs, a fixed odd number of repetitions makes cost control easier.

## 9. Amplifying algorithms with one-sided error

Some algorithms can only err in one direction. This is a favorable case because we can combine results using OR or AND instead of majority voting.

### 9.1. RP-type one-sided error

For a decision problem with YES or NO answers, an RP-type algorithm has the properties:

- If the input is NO, the algorithm always answers NO.
- If the input is YES, the algorithm answers YES with probability at least \(p\), typically taking \(p=1/2\) as the standard bound.

Run independently \(k\) times and answer YES if at least one run answers YES. When the input is NO, no run can falsely answer YES, so the false-positive probability remains 0.

When the input is YES, the algorithm misses only if all \(k\) runs answer NO:

\[
P(\text{miss})
\le(1-p)^k.
\]

If \(p\ge1/2\):

\[
\boxed{P(\text{miss})\le2^{-k}.}
\]

To make the miss probability at most \(\delta\), choose:

\[
\boxed{k\ge\log_2(1/\delta).}
\]

### 9.2. coRP-type one-sided error

A coRP-type algorithm has the symmetric properties:

- If the input is YES, the algorithm always answers YES.
- If the input is NO, the algorithm answers NO with probability at least \(p\).

Run independently \(k\) times and answer NO if at least one run answers NO. On a YES input, a NO result cannot occur. On a NO input, the algorithm falsely answers YES only if all \(k\) runs miss:

\[
P(\text{wrong})\le(1-p)^k.
\]

With \(p\ge1/2\), the error probability is at most \(2^{-k}\).

### 9.3. Why not use OR for every algorithm?

If an algorithm can answer wrongly in both directions, a single wrong run can cause the OR operation to produce a wrong result. The OR rule preserves a one-sided guarantee only when one type of answer can never occur falsely.

Similarly, the AND operation matches the symmetric error direction of coRP. For two-sided error, majority voting is the standard rule when each run has correctness probability greater than \(1/2\).

## 10. Algorithms with verifiable certificates

Another case is an algorithm that produces a candidate along with a certificate that can be checked by a deterministic algorithm. Examples:

- A path in a graph can be checked by verifying both endpoints and each edge.
- A witness for the validity of a structure can be checked by local conditions.
- A decomposition or analysis can produce a result together with a short proof that a deterministic verifier validates.

Suppose each run produces a valid candidate with probability at least \(p\), and the verifier:

- Accepts every valid candidate.
- Never accepts an invalid candidate.

We can run the algorithm, check the candidate, and repeat if the certificate is invalid. The probability that all \(k\) runs fail to produce a valid candidate does not exceed:

\[
(1-p)^k.
\]

Then, the failure probability after at most \(k\) repetitions decreases exponentially.

The condition that the verifier never accepts an invalid candidate is essential. If the verifier can also err, the verifier's error probability must be incorporated into the proof.

## 11. Amplification for numerical estimation algorithms

Not every output is a YES/NO label. An algorithm may estimate a numerical quantity \(\theta\), such as:

- The number of distinct elements in a data stream.
- The value of a sum or a probability.
- The size of a subset or a graph quantity.
- An approximate value of an objective function.

Suppose a single run returns an estimate \(Y_i\) satisfying:

\[
P(|Y_i-\theta|\le\alpha)\ge p
\]

with \(p>1/2\). We run independently \(k\) times and take the median:

\[
\widetilde{Y}=\operatorname{median}(Y_1,\ldots,Y_k).
\]

If more than half of the estimates lie in the interval:

\[
[\theta-\alpha,\theta+\alpha],
\]

then the median also lies in that interval. Therefore, the median can be off by more than \(\alpha\) only if at least half of the runs are bad estimates.

Applying the Hoeffding bound:

\[
\boxed{
P(|\widetilde{Y}-\theta|>\alpha)
\le e^{-2k(p-1/2)^2}.
}
\]

The median technique amplifies the success probability without averaging numerical values. The mean can be skewed by a few very large outliers; the median is more robust under the condition that more than half of the samples lie in the good interval.

### 11.1. Conditions for the median to have a guarantee

What constitutes a good estimate must be clearly defined. In the example above, a good estimate is one lying within the absolute error interval \(\alpha\). If using relative error, such as:

\[
|Y_i-\theta|\le\alpha|\theta|,
\]

then \(\theta\) and the value domain must ensure the condition is meaningful; the case \(\theta=0\) needs separate handling.

In addition, the estimation runs must be independent or satisfy a dependence condition strong enough to apply the corresponding probability bound. The median cannot automatically fix a common source of bias that pushes all runs in the same direction.

## 12. Choosing the number of repetitions for median estimation

If each run produces a good estimate with probability at least \(p=1/2+\varepsilon\), and we want the probability that the median lies outside the error interval to be at most \(\delta\), use:

\[
e^{-2k\varepsilon^2}\le\delta.
\]

Therefore:

\[
\boxed{
k\ge\frac{\ln(1/\delta)}{2\varepsilon^2}.
}
\]

We usually choose \(k\) odd so that the median is a single observed element, avoiding having to define the average of the two middle values. For even \(k\), the median can still be defined as the average of the two middle elements; if more than half of the samples lie in the good interval, the median under that definition also lies in the interval.

## 13. Comparing combining rules

| Output type and base guarantee | Combining rule | Error probability after \(k\) runs |
|---|---|---|
| Answer with two-sided error, each run correct at least \(1/2+\varepsilon\) | Majority voting | At most \(e^{-2k\varepsilon^2}\) |
| RP: YES may be missed, NO is never falsely returned | OR of YES answers | At most \((1-p)^k\) on YES inputs |
| coRP: NO may be missed, YES is never falsely returned | Accept NO if any run answers NO | At most \((1-p)^k\) on NO inputs |
| Numerical estimate, each run within error bound with probability over \(1/2\) | Median | At most \(e^{-2k(p-1/2)^2}\) |
| Candidate with an exact verifier | Repeat until a valid certificate is found or limit is reached | At most \((1-p)^k\) for failing to find a valid candidate |

One cannot choose a rule based solely on the number of repetitions. One must consider the meaning of the output, the type of error the base algorithm makes, and what information can be verified.

## 14. Does amplification turn a Monte Carlo algorithm into Las Vegas?

No. Probability amplification reduces the probability of answering wrongly or missing, but if the algorithm can still return a wrong answer, it remains a Monte Carlo algorithm.

A Las Vegas algorithm always answers correctly when it terminates, though its running time may be random. An algorithm that generates a candidate and uses an exact verifier can become Las Vegas if it repeats until a verified valid candidate is found and the probability of eventually finding a candidate is 1.

If we allow at most \(k\) runs and return a failure status when no certificate has been found, the attempt-bounded algorithm has a nonzero probability of not completing. It is not equivalent to a Las Vegas algorithm that always terminates with the correct answer.

## 15. Impact on running time

Suppose each run of the base algorithm takes at most \(T(n)\) time on an input of size \(n\). Running sequentially \(k\) times takes time:

\[
T_{\text{total}}(n)=O(kT(n)).
\]

With majority voting and advantage \(\varepsilon\):

\[
T_{\text{total}}(n,\delta)
=O\left(
T(n)\frac{\log(1/\delta)}{\varepsilon^2}
\right).
\]

If \(\varepsilon\) is constant, the cost grows as \(O(T(n)\log(1/\delta))\).

If the base algorithm has expected running time \(E[T(n)]\), the total expected time of \(k\) sequential independent runs is:

\[
\mathbb{E}[T_{\text{total}}]
=k\mathbb{E}[T(n)]
\]

when each run has the same expectation and all \(k\) runs are always executed. If early stopping is used, the expectation must be computed according to the specific stopping rule.

## 16. Impact on memory and parallelizability

Independent repetition can be executed in two ways:

**Sequential execution:** run once, store the result, then run the next. If memory space can be reused, working memory is typically \(O(S(n))\), plus small memory to store results or vote counters.

**Parallel execution:** run multiple copies simultaneously. If each copy requires \(S(n)\) memory, total memory can be \(O(kS(n))\). Wall-clock time can decrease if sufficient processors and resources are available, though synchronization and combining results still incur overhead.

| Execution method | Ideal time | Working memory |
|---|---|---|
| Sequential | \(O(kT(n))\) | Typically \(O(S(n))\) if reused |
| Fully parallel | Close to \(O(T(n))\) with enough resources | Possibly \(O(kS(n))\) |
| In batches of \(b\) parallel runs | Roughly \(O(\lceil k/b\rceil T(n))\), ignoring scheduling overhead | Roughly \(O(bS(n))\) |

This is an idealized model. Actual time also depends on core count, memory contention, bandwidth, task launch overhead, and whether the random number generator can be used independently.

## 17. Using random seeds properly

For runs to be independent, one must ensure random choices are not unintentionally reused:

- Each run receives its own random stream or a generator state split independently through an appropriate mechanism.
- Do not reinitialize the generator with the same fixed seed at the start of each iteration.
- If running in parallel, avoid giving the same generator state to multiple workers.
- When experiment reproducibility is needed, record the root seed and how child seeds are derived so each run can be reproduced.

Using different seeds is necessary in many implementations, but differing seeds alone do not automatically prove mathematical independence. Theoretical analysis typically assumes independent random bits; practical implementations use pseudorandom generators and need to state the appropriate model or generator quality.

## 18. Amplification and time limits

When the base algorithm has variable running time, repeating \(k\) times can make total time harder to predict. One must distinguish:

- Maximum time bound for each run.
- Expected time of each run.
- Probability that one run exceeds a time threshold.
- Probability that the final result is wrong.

Amplifying accuracy does not automatically amplify time guarantees. If a single run has a small probability of hanging or taking too long, repeating many times can increase the risk of encountering at least one long run.

In systems with deadlines, one can set a time limit per run and analyze the truncation probability. However, if truncation alters the base run's success probability, the new success probability must be used in the amplification formula.

## 19. Amplification for algorithms with small error probability \(\epsilon\)

If the base algorithm already has error probability at most \(\epsilon\), meaning correctness probability at least \(1-\epsilon\), with \(0\le\epsilon<1/2\), majority voting can still be used.

The advantage over \(1/2\) is:

\[
\varepsilon'=(1-\epsilon)-\frac12
=\frac12-\epsilon.
\]

Therefore:

\[
P(\text{majority is wrong})
\le\exp\left(-2k\left(\frac12-\epsilon\right)^2\right).
\]

If \(\epsilon\) is very small, the bound drops quickly. However, if the base algorithm already has an extremely low error probability, additional repetitions might not be worth the cost. One must weigh the added cost against the application's reliability requirements.

## 20. Amplification when correctness probability is less than half

If each run is correct with probability \(p<1/2\), majority voting will make the result wrong more often if the output interpretation is kept unchanged.

If it is known that the algorithm has correctness probability \(p<1/2\) on all inputs, and flipping the answer turns a wrong answer into a right one, we can flip the result of each run. The correctness probability after flipping is:

\[
1-p>\frac12.
\]

Then apply majority amplification.

One must not flip the answer if the bias direction is unknown or if the output does not have a simple transformation turning wrong into right. Before amplifying, one must establish that the algorithm has a positive advantage under the chosen combining method.

## 21. Multi-level amplification

Sometimes we construct an amplifier in multiple rounds:

1. Run a small group of independent trials and take the majority.
2. Treat the group's outcome as a new trial with a higher probability of correctness.
3. Repeat multiple independent groups and take the majority again.

If each group has error probability \(\delta_1\), and the groups are independent, majority voting over \(r\) groups with \(\delta_1<1/2\) further reduces the error probability.

However, splitting into multiple levels does not automatically reduce the total number of runs compared to a single vote over all samples. It can be useful when batch processing is needed, memory is limited, or checkable intermediate results are desired. Every level must preserve independence between groups and the probability bound on group outputs.

## 22. Combining results with more than two labels

For problems with more than two possible answers, majority voting can still be used if each run returns the same correct answer with sufficiently large probability and the total probability of wrong answers is less than half. Otherwise, the analysis must consider how wrong votes are distributed.

A simple sufficient condition is:

\[
P(\text{each run answers correctly})\ge\frac12+\varepsilon.
\]

Then, the number of correct votes exceeds half with high probability; if correct votes exceed half, the correct answer is the only label that can hold a strict majority.

If we only know each individual wrong label has small probability but there are very many wrong labels, we must sum the error probabilities and verify the answer selection rule. One cannot bound each label separately and ignore the number of labels.

## 23. Pseudocode example: majority voting

Suppose the base function returns either YES or NO. The combining function runs an odd number \(k\) of times, using an independent random source:

~~~text
AMPLIFY-MAJORITY(x, k):
    yes_count = 0
    no_count = 0

    repeat k times:
        answer = BASE-ALGORITHM(x, fresh_randomness)
        if answer == YES:
            yes_count = yes_count + 1
        else:
            no_count = no_count + 1

    if yes_count > no_count:
        return YES
    else:
        return NO
~~~

With odd \(k\), there are no ties. If the base algorithm is correct with probability at least \(1/2+\varepsilon\) on every input and the runs are independent, the error probability of the procedure above is at most \(e^{-2k\varepsilon^2}\).

Pseudocode does not by itself prove the independence condition. Supplying `fresh_randomness` is part of the model and must be properly implemented in actual code.

## 24. Pseudocode example: median amplification for estimation

Suppose the base function returns a numerical estimate. A run is considered good if its absolute error does not exceed \(\alpha\) with probability at least \(p>1/2\):

~~~text
AMPLIFY-ESTIMATE(x, k):
    estimates = empty list

    repeat k times:
        y = BASE-ESTIMATOR(x, fresh_randomness)
        append y to estimates

    return MEDIAN(estimates)
~~~

If more than half of the estimates lie within the valid error interval around the true value, the median also lies within that interval. The probability of a bad median is bounded by:

\[
e^{-2k(p-1/2)^2}.
\]

To avoid storing all \(k\) estimates, one can use a selection algorithm for the middle element or a suitable data structure. If outputs are large, storage and comparison costs must also be factored into memory and time.

## 25. Choosing the number of repetitions in practice

A procedure for choosing \(k\) may consist of:

1. Determine the lower bound on the success probability of a single run.
2. Identify the error type: two-sided, one-sided, or estimation error.
3. Choose the appropriate combining rule: majority, OR, AND, certificate verification, or median.
4. Determine the target error probability \(\delta\).
5. Use the corresponding bound to solve the inequality for \(k\).
6. Round \(k\) as required, typically choosing an odd number for majority voting.
7. Recompute time, memory, and randomness generation cost.
8. Verify the independence assumption and per-input correctness guarantee.

One should not choose \(k\) merely by intuition such as “running a few times should be enough.” The number of repetitions must be tied to the base success probability and a quantitative error target.

## 26. Probabilistic guarantees vs. observed rates in experiments

If an algorithm is run 100 times and no errors are observed, that does not prove the error probability is 0. A rare error may simply not have appeared in the sample.

Theoretical analysis and empirical measurement answer different questions:

- Theoretical analysis proves the error probability does not exceed a bound under assumptions about the algorithm and random source.
- Experiments provide empirical evidence on the inputs and environments tested.
- A number of successful runs does not replace an independence proof or a probability bound.

When reporting, one must distinguish the proved error probability, the error probability estimated from data, the observed number of runs, and the range of inputs tested.

## 27. Limitations of amplification

Amplification is a powerful technique, but it does not solve every problem:

- If the base correctness probability does not exceed \(1/2\) and there is no way to flip or verify the result, majority voting does not help.
- If the runs are not independent, the exponential decay bound may no longer hold.
- If each run is too expensive, the required number of repetitions may be infeasible.
- If the output has no meaningful combining rule, majority cannot be arbitrarily applied.
- If the algorithm has a common systematic bug, repeating the same bug does not make it disappear.
- If the success probability is guaranteed only on average over an input distribution, one cannot automatically claim a per-input bound.
- If a certificate verifier can falsely accept, verifier-based repetition no longer retains the one-sided guarantee as stated.

Amplification only improves probability under the specified model. It does not replace proving correctness of the base algorithm or checking operating conditions.

## 28. Common mistakes when analyzing amplification

- **Repeating while reusing the same randomness.** Runs may not be independent, so binomial or Hoeffding bounds cannot be applied.
- **Using majority when correctness probability does not exceed \(1/2\).** A positive advantage or a justified result-flipping step is needed.
- **Using OR for two-sided error.** One wrong answer can cause the OR result to be wrong.
- **Confusing the probability of at least one success with the probability of a correct majority.** These are two different events and require separate combining rules.
- **Ignoring ties.** Choose an odd number or define a tie-breaking rule.
- **Failing to fix the input when stating runs are independent.** The guarantee must be conditioned on a given input.
- **Confusing error probability with running time.** Reducing error does not guarantee reducing time or memory.
- **Using Chernoff bounds under wrong conditions.** Independence and distribution form must be checked.
- **Taking the mean instead of the median in estimation problems with large outliers.** The mean does not have the same robustness guarantee when only more than half of the samples are known to be good.
- **Treating error-free experiments as proof of tiny error probability.** Finite samples only provide empirical evidence.
- **Omitting combining cost.** Voting, sorting, or taking the median also consumes resources.
- **Claiming error probability is 0 after finitely many repetitions.** With positive base error probability, finite repetitions usually only make the error smaller, not eliminate it completely.

## 29. Formula summary table

| Scenario | Error probability after \(k\) runs | Repetitions for error at most \(\delta\) |
|---|---|---|
| Majority voting, each run correct at least \(1/2+\varepsilon\) | \(e^{-2k\varepsilon^2}\) | \(k\ge\ln(1/\delta)/(2\varepsilon^2)\) |
| RP or coRP, each run detects the correct side with probability at least \(p\) | \((1-p)^k\) | \(k\ge\ln(1/\delta)/[-\ln(1-p)]\) |
| Estimation, each run within error interval with probability at least \(1/2+\varepsilon\), taking median | \(e^{-2k\varepsilon^2}\) | \(k\ge\ln(1/\delta)/(2\varepsilon^2)\) |
| Identical correctness probability \(p>1/2\), odd \(k\), majority voting | \(\sum_{j=0}^{(k-1)/2}\binom{k}{j}p^j(1-p)^{k-j}\) | Choose \(k\) so that the tail sum is at most \(\delta\) |

Hoeffding bounds are sufficient bounds, not necessarily optimal. When the smallest number of repetitions is needed, the exact binomial tail sum can be computed if \(p\) is known and \(k\) is manageable.

## 30. Self-check exercises

**Question 1.** What success probability condition allows using majority voting for amplification?

**Answer:** Each run must be correct with probability at least \(1/2+\varepsilon\), with \(\varepsilon>0\), and the runs must be independent for a fixed input.

**Question 2.** What is the Hoeffding bound for the probability that the majority is wrong?

**Answer:** \(P(\text{wrong})\le e^{-2k\varepsilon^2}\), for \(k\) independent runs and a success advantage of at least \(\varepsilon\) over \(1/2\).

**Question 3.** To achieve an error probability of at most \(\delta\), what formula should be used to choose \(k\)?

**Answer:** \(k\ge\ln(1/\delta)/(2\varepsilon^2)\), then round up and usually choose an odd number.

**Question 4.** Why can an RP algorithm use the OR of its results?

**Answer:** Because on a NO input, the algorithm never falsely answers YES. On a YES input, it fails only if all runs miss.

**Question 5.** Why does the median amplify an estimator?

**Answer:** If more than half of the estimates lie within the valid error interval, the median also lies within that interval. The probability of having at least half bad samples decreases according to the Hoeffding bound.

**Question 6.** Does independent repetition turn a Monte Carlo algorithm into Las Vegas?

**Answer:** No. It only reduces the error probability. To have a Las Vegas guarantee, the algorithm must always answer correctly upon termination; an exact verifier and a rule repeating until a valid certificate is found can provide that guarantee if termination is guaranteed.

**Question 7.** If the runs use the same seed, can the usual amplification bounds be applied?

**Answer:** Not by default. Reusing the same seed can make the runs correlated or repeat the exact same behavior; independent randomness or a proof of an appropriate dependence condition is required.

---

Probability amplification turns an algorithm with an initial success advantage into a more reliable algorithm by repeating with independent randomness and combining results according to the right rule. For two-sided error, majority voting gives an error bound of \(e^{-2k\varepsilon^2}\); for one-sided error, an appropriate OR or AND can make the miss probability decrease as \((1-p)^k\); for numerical estimation, the median preserves the error interval if more than half of the samples are good. The required number of repetitions grows logarithmically in the inverse target error probability and with the inverse square of the success advantage. When applying it, one must check independence, error type, combining rule, time cost, and memory cost; amplification is a probabilistic guarantee under a model, not a promise that every single run is correct.
