# Monte Carlo: bounded resources with error probability

*Chapter: Randomized Algorithms*

A randomized algorithm may use random bits to draw samples, pick pivots, take fingerprints, or decide execution branches. The output of a single run can therefore differ even for the same input. With a **Monte Carlo** algorithm, we impose a clear resource bound, such as the number of iterations, number of checks, or running time, and accept that the output may be wrong with a controlled probability.

A Monte Carlo guarantee typically takes the form: for every valid input of size \(n\), the algorithm uses at most \(R(n,\delta)\) resources and the probability of answering incorrectly does not exceed \(\delta\). The resource bound and the error probability are two separate parts of the specification. Increasing the number of samples usually decreases the error probability, while simultaneously increasing time and sometimes memory as well.

Some algorithms have **one-sided error**: one type of conclusion is always right, while the other type may be wrong with small probability. Other algorithms have **two-sided error**, in which both positive and negative outcomes can be wrong. When trials are independent, we can amplify confidence by repeating and combining results. The union bound helps allocate an error budget when a program invokes multiple randomized checks.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and space using asymptotic notation, loop analysis, recurrences, amortized and probabilistic analysis; while also combining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. The Monte Carlo topic connects probabilistic analysis with time bounds, memory bounds, and confidence levels of results.

## 1. Characteristics of a Monte Carlo algorithm

A Monte Carlo algorithm has three components:

1. **Input:** the data the algorithm must solve.
2. **Source of randomness:** random bits, sampling, or internal random choices.
3. **Resource budget:** limits on iterations, checks, samples, time, or memory.

Once the budget is exhausted, the algorithm must return a result according to a defined rule. The result may be wrong, but the error probability must be bounded.

A typical specification is:

\[
\Pr_R[A(x;R)\ne f(x)]\le\delta
\]

and:

\[
\operatorname{Resource}(A,x,R)\le B(n,\delta)
\]

for every valid input \(x\) of size \(n\) and every permitted random bit string \(R\). Here:

- \(f(x)\) is the correct answer.
- \(A(x;R)\) is the algorithm's output when using randomness \(R\).
- \(\delta\) is the maximum error probability.
- \(B(n,\delta)\) is the resource budget.

In some literature, Monte Carlo running time is described as polynomial time with bounded error probability. When deploying systems, one should explicitly state whether the resource bound is worst-case over all random choices or only expected. An expected time bound does not automatically create a hard deadline.

## 2. Resource bound and error probability are two independent axes

Suppose an algorithm can take additional samples to increase confidence. Let \(r\) be the number of samples:

- Increasing \(r\) usually decreases the error probability.
- Time usually increases with \(r\).
- Memory may increase with \(r\) if all samples are stored; if processed sequentially and old samples are discarded, memory can remain constant with respect to \(r\).

We can express the design requirement as a pair:

\[
(\text{resource budget},\ \text{maximum error probability}).
\]

For example, a check might require:

\[
\Pr(\text{error})\le10^{-6}
\]

and use at most \(r\) evaluations of an expression. To prove the specification, one must show both the number of evaluations and the corresponding error probability.

One should not merely say “the algorithm is very reliable” or “runs fast.” State the value of \(\delta\), how the number of rounds is chosen, and the time/space bounds.

## 3. One-sided error and two-sided error

Suppose a decision problem has a correct answer of YES or NO.

### 3.1. One-sided error

With one-sided error, one of the two input types is always handled correctly:

- **No false positives:** if the algorithm returns YES then the answer is definitely YES; when the answer is NO, the algorithm may mistakenly return YES with a small probability.
- **No false negatives:** if the algorithm returns NO then the answer is definitely NO; when the answer is YES, the algorithm may mistakenly return NO with a small probability.

The term “one-sided” indicates that errors can only occur in one direction.

For example, polynomial identity testing by sampling can have the property: if a point is found where the polynomial is nonzero, we are certain the polynomial is not the zero polynomial; if every sampled point evaluates to 0, we may mistakenly conclude that the polynomial is identically zero.

### 3.2. Two-sided error

With two-sided error, the algorithm can answer incorrectly in both cases:

- A YES input may receive NO.
- A NO input may receive YES.

We usually set a common bound:

\[
\Pr(\text{error}\mid x)\le\varepsilon
\]

for every input \(x\), or state two separate bounds for false positives and false negatives.

When repeating independently and taking the majority, two-sided error can decrease rapidly. However, the combination rule must match the semantics of each trial and must have an independence assumption.

## 4. Error probability conditioned on the input

A strong guarantee typically requires:

\[
\boxed{
\forall x\in\mathcal X_n,\quad
\Pr_R[A(x;R)\ne f(x)]\le\delta.
}
\]

This means that for each individual valid input of size \(n\), the error probability over internal randomness does not exceed \(\delta\).

This differs from an average statement over an input distribution \(X\):

\[
\Pr_{X,R}[A(X;R)\ne f(X)]\le\delta.
\]

The second statement can hide a class of hard inputs if that class is rare in the distribution. When specifying an algorithm, one must clarify whether the probability bound holds for every fixed input or only on average over a distribution.

## 5. Confidence amplification by independent repetition

Suppose a check has an error probability not exceeding \(\varepsilon\), with \(0<\varepsilon<1\). We perform \(r\) independent trials using fresh random choices.

If a result is only accepted when all trials produce a certain indicator, or an error only occurs when all trials miss, the error probability can decrease exponentially:

\[
\boxed{\Pr(\text{error after }r\text{ trials})\le\varepsilon^r.}
\]

For example, if each trial has a miss probability of at most \(1/4\), then after \(r\) independent trials:

\[
\Pr(\text{all miss})\le\left(\frac14\right)^r.
\]

To achieve an error probability of at most \(\delta\), choose:

\[
\varepsilon^r\le\delta.
\]

With \(0<\varepsilon<1\):

\[
\boxed{
r\ge\frac{\ln\delta}{\ln\varepsilon}.
}
\]

Since \(\ln\varepsilon<0\), when dividing the inequality one must maintain the correct direction; in implementation, round up to an integer.

Independent repetition only amplifies the bound in this way if the trials genuinely use independent randomness and the combined error event has the analyzed form. Repeating the same seed or reusing the same sample may fail to reduce the error probability.

## 6. Combining results for one-sided error

Suppose an algorithm can miss a YES instance with probability at most \(\varepsilon\), but never wrongly returns YES when the input is NO.

Run \(r\) independent times:

- If any run detects YES, return YES.
- Return NO only if all runs return NO.

If the true answer is NO, every run returns NO so the result is guaranteed correct.

If the true answer is YES, the algorithm errs only when all \(r\) runs miss. By independence:

\[
\Pr(\text{error}\mid YES)\le\varepsilon^r.
\]

This is the natural amplification method for a “failure to detect” type of one-sided error.

If the one-sided error goes in the opposite direction, we reverse the combination rule: one certain NO result can be enough to return NO; return YES only when none of the trials reject.

## 7. Combining results for two-sided error

Suppose each independent run has an error probability not exceeding \(\varepsilon<1/2\). Run an odd number of times \(r\) and return the majority result.

For the majority to be wrong, at least \((r+1)/2\) runs must be wrong. Therefore:

\[
\Pr(\text{majority is wrong})
\le
\sum_{j=\lceil r/2\rceil}^{r}
\binom rj\varepsilon^j(1-\varepsilon)^{r-j}.
\]

This is the binomial bound when each trial has error probability at most \(\varepsilon\) and is independent.

A simpler bound from Hoeffding's inequality is:

\[
\boxed{
\Pr(\text{majority is wrong})
\le
\exp\left(-2r\left(\frac12-\varepsilon\right)^2\right).
}
\]

If \(\varepsilon\le1/3\), we have:

\[
\Pr(\text{majority is wrong})\le e^{-r/18}.
\]

Thus \(r=O(\log(1/\delta))\) repetitions suffice to reduce the error probability to \(\delta\), when the single-trial error is bounded by a constant strictly less than \(1/2\).

## 8. Example: polynomial identity testing by sampling

Given a multivariate polynomial \(P(x_1,\ldots,x_s)\) over a finite field \(\mathbb F\). We want to test:

\[
P\equiv0?
\]

If expanding and comparing all coefficients is too expensive, we can pick a random point and evaluate the polynomial at that point.

Algorithm:

1. Independently choose each coordinate \(a_i\) uniformly from a finite subset \(S\subseteq\mathbb F\).
2. Compute \(P(a_1,\ldots,a_s)\).
3. If the value is nonzero, conclude \(P\not\equiv0\).
4. If the value is 0, conclude \(P\equiv0\) according to the Monte Carlo test.

If \(P\equiv0\), every evaluation gives 0 so the algorithm always concludes correctly.

If \(P\) is not the zero polynomial and has total degree at most \(d\), the Schwartz–Zippel lemma gives:

\[
\boxed{
\Pr[P(a_1,\ldots,a_s)=0]\le\frac d{|S|}.
}
\]

Assume \(d<|S|\). The algorithm has one-sided error: it cannot conclude \(P\not\equiv0\) when \(P\equiv0\); yet it can mistakenly conclude \(P\equiv0\) when the polynomial is actually nonzero.

### 8.1. Repeating with multiple points

Choose \(r\) independent points:

- If at least one point yields a nonzero value, conclude \(P\not\equiv0\).
- Conclude \(P\equiv0\) only when all \(r\) trials evaluate to 0.

For a nonzero polynomial, the probability that all trials miss is bounded:

\[
\Pr(\text{error})\le\left(\frac d{|S|}\right)^r.
\]

To make the error probability at most \(\delta\), choose:

\[
r\ge
\frac{\ln\delta}{\ln(d/|S|)}.
\]

### 8.2. Resources

Let \(T_P\) be the cost of evaluating the polynomial once using the chosen representation. When executing \(r\) times:

\[
T_{\mathrm{total}}=O(rT_P).
\]

If points are processed one at a time and workspace is reused, extra memory can be just the space for one point and one evaluation, rather than storing all \(r\) points.

We have a clear trade-off:

- Increasing \(r\) reduces the error probability exponentially.
- Time increases linearly with \(r\).
- Memory can be kept nearly constant if processed sequentially.

## 9. Numerical example of an error budget

Suppose a check has a miss probability not exceeding:

\[
\varepsilon=\frac14.
\]

We want the miss probability after repetition not to exceed:

\[
\delta=10^{-6}.
\]

We need:

\[
\left(\frac14\right)^r\le10^{-6}.
\]

Taking logs:

\[
r\ge\frac{\ln(10^{-6})}{\ln(1/4)}
\approx9.97.
\]

Choosing \(r=10\) independent trials is sufficient by this bound:

\[
\left(\frac14\right)^{10}
=\frac1{1\,048\,576}
<10^{-6}.
\]

If each trial costs \(T_0\), the total time of the check is \(O(10T_0)\), which is still the same asymptotic order in the input but with a larger constant factor.

## 10. The union bound

Given error events \(E_1,\ldots,E_q\). Without needing an independence assumption, we always have:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{q}E_i\right)
\le\sum_{i=1}^{q}\Pr(E_i).
}
\]

This is the union bound. It bounds the probability of at least one error by the sum of individual error probabilities.

If a program performs \(q\) checks and each check has error probability at most \(\delta/q\), then:

\[
\Pr(\text{at least one error})\le
q\cdot\frac{\delta}{q}=\delta.
\]

The union bound is often not tight, but it is very easy to use and does not require independence. Even when error events are dependent, it can still be applied.

## 11. Allocating an error budget across multiple calls

Suppose a system invokes \(q\) randomized subroutines. The \(i\)-th call has error probability at most \(\delta_i\). The probability of having at least one wrong result is bounded by:

\[
\Pr(\text{an error occurs})\le\sum_{i=1}^{q}\delta_i.
\]

For the whole system to have error probability at most \(\delta\), it suffices to choose:

\[
\boxed{\sum_{i=1}^{q}\delta_i\le\delta.}
\]

The budget does not have to be split evenly. If the \(i\)-th call has different amplification costs, one can allocate \(\delta_i\) according to importance and cost.

For example, a critical check is given a smaller error budget, while an auxiliary check can use a larger budget. However, the sum of bounds must still not exceed the global budget.

## 12. Union bound when calls are adaptive

In an interactive program, a later call may be chosen based on the output of an earlier call. In that case, one must not arbitrarily assume the error events are independent.

The union bound still holds for arbitrary events. However, to use the bound \(\Pr(E_i)\le\delta_i\), one must ensure that this bound still holds in the context in which the \(i\)-th call is executed.

A strong way to state this is:

\[
\Pr(E_i\mid H_{i-1})\le\delta_i
\]

for every history \(H_{i-1}\) that can occur before the \(i\)-th call. Then:

\[
\Pr(E_i)
=\mathbb E[\Pr(E_i\mid H_{i-1})]
\le\delta_i.
\]

Then apply the union bound:

\[
\Pr\left(\bigcup_iE_i\right)\le\sum_i\delta_i.
\]

Conditioning on history helps handle adaptive query selection, provided the conditional probability bound is actually proved.

## 13. Monte Carlo and Las Vegas

The two groups of randomized algorithms are commonly distinguished as follows:

| Characteristic | Monte Carlo | Las Vegas |
|---|---|---|
| Correctness | May be wrong with bounded probability | Result is always correct |
| Resources | Usually has clear time or round bounds | Time can be a random variable |
| Primary guarantee | Error probability and resource budget | Expectation or distribution of completion time |
| Handling | Answers after budget, accepting small error | Continues until a correct result is obtained |

For example, a polynomial test that samples a fixed number of points and then draws a conclusion can be Monte Carlo: time is bounded by the number of evaluations, but there is a miss probability.

An algorithm that makes random choices until it finds a structure satisfying a condition, and then verifies that structure before returning it, can be Las Vegas: the verified result is correct, but the number of trials can be random.

Not every randomized algorithm falls into one of these two simple forms; a system can have both a probabilistic error bound and an expected time. When describing it, state exactly which guarantee is proved.

## 14. What must a resource bound include?

A resource budget should state clearly which component is being counted:

- **Number of rounds or samples:** number of samplings, evaluations, pivot trials, or checks.
- **CPU time:** number of operations in the RAM model or bit cost.
- **Memory:** number of elements, number of bits, or workspace size.
- **I/O:** number of block reads/writes or bytes transferred.
- **Communication:** number of messages and total data exchanged in distributed algorithms.

For example, if an algorithm performs \(r\) rounds, each scanning \(n\) elements:

\[
T(n,r)=O(rn).
\]

If \(r=O(\log(1/\delta))\), we have:

\[
T(n,\delta)=O(n\log(1/\delta)).
\]

If only the number of rounds is increased without storing old results, memory may be \(O(n)\) or \(O(1)\) beyond the data depending on the algorithm. If all samples are stored, memory can grow to \(O(rn)\). One must analyze the actual implementation rather than inferring memory from time.

## 15. Error probability and input size

Error probability often depends on both the input size \(n\) and the budget parameter \(r\):

\[
\Pr(\text{error})\le\varepsilon(n,r).
\]

An algorithm may have:

- Constant error, such as \(\varepsilon\le1/3\).
- Error decreasing with \(n\), such as \(\varepsilon(n)=1/n^c\).
- User-requested error, such as \(\delta=10^{-9}\), achieved by increasing the number of trials.

When choosing parameters, one must check that the bound is actually strictly less than 1. With Schwartz–Zippel, the single-trial bound is \(d/|S|\); if \(|S|\le d\), the bound provides no useful guarantee. One must choose a sampling domain larger than the polynomial degree or use a more suitable field/method.

If \(\delta\) depends on \(n\), the number of repetitions may also depend on \(n\). For example, to achieve \(\delta=n^{-c}\) from a check with constant error \(\varepsilon<1\), the number of repetitions is usually \(O(\log n)\).

## 16. Limitations of stated error probabilities

A number like \(10^{-9}\) is only meaningful when it is clear:

1. Whether the bound applies to all inputs or only under an input distribution.
2. Over which random source the probability is taken.
3. Whether the repetitions are independent or not.
4. Whether the bound applies to a single call or the entire system.
5. Whether the model accounts for implementation bugs, hardware faults, and numerical errors or only algorithmic error.

An algorithmic probability proof does not automatically include hardware faults, random number generation bugs, overflow errors, or implementation bugs. If those factors matter, they must be modeled separately.

## 17. Random number generator design and independence

Amplification proofs usually require independent trials or at least an appropriate conditional probability bound.

In real programs:

- Use a random source appropriate for the security or simulation requirements.
- Do not reuse the same random value when the proof requires independent trials.
- If using a pseudorandom generator, distinguish the mathematical guarantees of an ideal random model from the properties of the specific generator.
- Record seeds in experiments to reproduce errors, but do not use a single fixed seed to claim an error probability for all runs.

A pseudorandom generator that is good for experiments does not automatically replace the independence assumption in a probabilistic proof. For cryptographic applications, requirements on the random source are even stricter and require an appropriate security model.

## 18. How to choose time and error budgets

A design process can start from user requirements:

1. Determine the global error probability \(\delta\).
2. Determine the number of checks or randomized components invoked.
3. Split the \(\delta\) budget among components, using the union bound if appropriate.
4. Compute the number of repetitions needed for each component.
5. Multiply the number of repetitions by the single-trial cost to derive time.
6. Compute memory and I/O according to how samples are stored.
7. Verify that the resource bounds meet operational limits.
8. If they are not met, consider another algorithm, a larger sampling domain, or a different error level.

For example, if there are \(q\) identical checks and we want the whole system's error probability not to exceed \(\delta\), we can allocate to each check:

\[
\delta_i=\frac{\delta}{q}.
\]

If each trial has error \(\varepsilon\), the number of repetitions for each check must satisfy:

\[
\varepsilon^r\le\frac{\delta}{q}
\]

for the independent-repetition one-sided amplification mechanism.

## 19. Common errors

| Error | Why it is wrong | How to fix |
|---|---|---|
| Stating only error probability without number of rounds | Cannot deduce the time budget | State the number of trials and cost per trial |
| Calling an algorithm with expected time bounded-time Monte Carlo | Expectation is not a bound for every run | Clarify worst-case vs. expected resources |
| Confusing one-sided error with two-sided error | Result combination rules differ | Specify which of false positive/false negative can occur |
| Repeating the same sample | Trials are not independent; multiplying probabilities can be wrong | Use fresh randomness or prove a conditional bound |
| Using majority when each trial errs with probability at least 1/2 | Majority has no statistical advantage | Require bound \(\varepsilon<1/2\) |
| Forgetting union bound for multiple calls | System-wide error probability can exceed individual errors | Allocate the total error budget |
| Applying union bound with wrong bounds after adaptive history | Per-call bound can change depending on history | Prove conditional probability bounds |
| Treating algorithmic error probability as covering all system errors | Proofs usually model only algorithmic randomness | Clarify the scope of errors counted |
| Not checking \(\varepsilon<1\) or \(\varepsilon<1/2\) | Amplification formulas can be useless | Check conditions before choosing round count |
| Optimizing only time while ignoring memory/I/O | Overall budget may be violated | Analyze each resource type |

## 20. Procedure for analyzing a Monte Carlo algorithm

When reading or designing an algorithm, follow these steps:

1. **Identify the problem and correct answer.** State the YES/NO condition or required return value.
2. **Identify the source of randomness.** Input, internal choices, or both.
3. **Specify the error type.** One-sided or two-sided; which false positives and false negatives can occur.
4. **Define the error event.** Write down the exact event whose probability must be bounded.
5. **Compute the single-trial probability.** Use an appropriate theorem, distribution, or counting argument.
6. **Choose the combination mechanism.** OR/AND for one-sided, majority for two-sided when assumptions fit.
7. **Choose the number of repetitions.** Solve the inequality to achieve \(\delta\).
8. **Bound resources.** Compute time, memory, I/O, and number of calls.
9. **Extend to the whole system.** Use the union bound or conditional bounds for multiple calls.
10. **Check independence assumptions.** Do not multiply probabilities without justification.
11. **State the guarantee scope.** Every fixed input or average over a distribution.
12. **Cross-check empirically.** Measure rounds, time, and error frequency on test data; do not treat measurement as a substitute for proof.

## 21. Self-check exercises

### Exercise 1

A check has an error probability not exceeding \(1/5\). If repeated independently 3 times and it only errs when all three trials err, what is the maximum error probability?

**Answer:**

\[
\left(\frac15\right)^3=\frac1{125}.
\]

### Exercise 2

An algorithm has one-sided error: if it returns YES then the result is definitely correct, but when the true answer is YES it can return NO with probability \(1/4\). If run 4 times independently and YES is returned whenever any run returns YES, what is the maximum probability of missing a YES answer?

**Answer:**

\[
\left(\frac14\right)^4=\frac1{256}.
\]

### Exercise 3

A two-sided algorithm has a per-run error probability not exceeding \(1/3\). Repeating an odd number of times and taking the majority can use what bound?

**Answer:** Hoeffding gives the bound:

\[
\Pr(\text{majority is wrong})\le e^{-r/18}.
\]

### Exercise 4

There are 20 checks, each with error probability not exceeding \(10^{-5}\). Using the union bound, the probability of having at least one error does not exceed what value?

**Answer:**

\[
20\cdot10^{-5}=2\cdot10^{-4}.
\]

### Exercise 5

With Schwartz–Zippel, a nonzero polynomial has total degree at most \(d=4\), and the sampling set has \(|S|=100\). What is the single-trial error bound?

**Answer:**

\[
\Pr(P(a)=0)\le\frac4{100}=0.04.
\]

### Exercise 6

If the test in Exercise 5 is repeated independently 3 times and the polynomial is accepted as identically zero only when all three trials evaluate to 0, the probability of false acceptance is bounded by what?

**Answer:**

\[
(0.04)^3=0.000064.
\]

### Exercise 7

Why is an algorithm with expected time \(O(n)\) not necessarily a Monte Carlo algorithm with time bounded by \(O(n)\) for all random bit strings?

**Answer:** Expectation only bounds the average over randomness. Some bit strings can still produce much larger running times. To obtain a worst-case resource bound, one must prove a limit for all random choices or set an explicit stopping budget.

## 22. Conclusion

Monte Carlo algorithms use randomness while bounding resources and controlling the probability of returning an incorrect answer. A complete specification must state the error type, maximum error probability, source of randomness, number of trials, and time/memory bounds. One-sided error is typically amplified by repeating and combining with appropriate OR/AND; two-sided error can be reduced by majority voting when each trial has a correctness probability greater than \(1/2\).

The Schwartz–Zippel example shows that a test can have one-sided error \(\le d/|S|\), and repeating \(r\) independent points reduces the error probability to \((d/|S|)^r\) with time cost increasing linearly in \(r\). The union bound helps allocate an error budget across multiple calls, even when they are dependent, provided individual probability bounds are proved correctly. Always distinguish Monte Carlo from Las Vegas, worst-case resource bounds from expected time, and algorithmic error probability from implementation or hardware faults.
