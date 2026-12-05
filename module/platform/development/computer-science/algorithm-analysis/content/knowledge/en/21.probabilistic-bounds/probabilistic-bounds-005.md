# Union bound for events without assuming independence

## Bounding the probability of a union of events without assuming independence

When an algorithm has multiple randomized steps, a global failure often occurs if at least one of several unfavorable events arises. For instance, a check might return the wrong result, a sample might miss a critical element, a query might exceed a time limit, or a pair of keys might collide. To guarantee that the algorithm succeeds, we need to bound the probability of the union of all unfavorable events.

The **union bound** (also known as Boole's inequality) provides a simple bound:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}\Pr(A_i)
}
\]

The inequality holds for any collection of events on the same probability space; the events do not need to be independent, pairwise independent, or mutually exclusive. If each event has probability at most \(\varepsilon_i\), the probability that at least one event occurs does not exceed the sum of the \(\varepsilon_i\), and can always be further bounded by 1.

This lesson belongs to the **Probabilistic Bounds** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies algorithm correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also incorporates lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The union bound is a fundamental tool for turning local probabilistic guarantees into a guarantee for the entire algorithm, even when steps share data or depend on execution history.

After this lesson, learners can:

- State the union bound for finitely many and countably many events.
- Prove the inequality using subadditivity of probability or indicator variables.
- Explain why no independence assumption is needed.
- Bound the probability of at least one failure from individual probability bounds.
- Distinguish the probability of a union from the expected number of occurring events.
- Recognize when the union bound is tight and when it is loose.
- Use conditional probability to handle dependent or adaptive randomized steps.
- Combine the union bound with Markov and other tail bounds.
- Use Bonferroni inequalities when intersection probabilities are also known.
- Allocate an error budget across multiple components of an algorithm.
- Apply the union bound to hash collisions, sampling, randomized testing, and multi-step systems.
- Clearly state the probability model and limitations of conclusions.

## 1. Events and the union of events

A random experiment is described by a sample space \(\Omega\). Each event A is a subset of \(\Omega\). Event A occurs when the outcome of the experiment belongs to A.

For events \(A_1,A_2,\ldots,A_n\), their union is:

\[
A_1\cup A_2\cup\cdots\cup A_n
\]

The union occurs when **at least one** of the component events occurs. Thus:

\[
\omega\in\bigcup_{i=1}^{n}A_i
\quad\Longleftrightarrow\quad
\exists i:\omega\in A_i
\]

In algorithm analysis, we often define:

- \(A_i\): step i encounters an error.
- \(B_i\): the i-th check misses a case that needs detection.
- \(C_{xy}\): key pair x,y collides.
- \(D_i\): task i exceeds the time threshold.
- \(E_i\): the i-th sample does not contain a required element.

If the algorithm fails only when at least one unfavorable event occurs, the global failure event is the union of those events.

### 1.1. A union does not require disjoint events

Two events can occur simultaneously. For example, in the same run, both step 2 and step 5 can fail. The union is still simply the event "at least one error occurs."

When summing individual event probabilities, an outcome where multiple events occur together can be counted multiple times. The union bound accepts this overcounting to produce a simple upper bound.

### 1.2. Distinguishing union and intersection

- \(A\cup B\): A or B or both occur.
- \(A\cap B\): A and B occur together.
- \(A^c\): A does not occur.

The union bound bounds the probability of a union. It does not directly give the probability of an intersection. To bound an intersection, one can use:

\[
P(A\cap B)\le\min(P(A),P(B))
\]

because the intersection is a subset of each event.

### 1.3. Success and failure events

If an algorithm succeeds when no unfavorable event occurs, we have:

\[
\text{Success}
=\left(\bigcup_{i=1}^{n}A_i\right)^c
\]

By the complement rule:

\[
P(\text{Success})
=1-P\left(\bigcup_{i=1}^{n}A_i\right)
\]

Therefore, an upper bound on the probability of the union becomes a lower bound on the probability of success.

## 2. Statement of the union bound

For any finite collection of events \(A_1,\ldots,A_n\):

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i)
}
\]

Since probability does not exceed 1, a more useful form can be written:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le
\min\left(1,\sum_{i=1}^{n}P(A_i)\right)
}
\]

If bounds \(P(A_i)\le\varepsilon_i\) are already known, it follows that:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\min\left(1,\sum_{i=1}^{n}\varepsilon_i\right)
\]

This is the most frequently used form when analyzing an algorithm's error probability.

### 2.1. Direct example

An algorithm has four types of error events with probabilities:

\[
P(A_1)\le0.01,\quad
P(A_2)\le0.02,\quad
P(A_3)\le0.005,\quad
P(A_4)\le0.015
\]

Without needing to know whether the events depend on one another:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3\cup A_4)
&\le0.01+0.02+0.005+0.015\\
&=0.05
\end{aligned}
\]

Thus the probability that at least one type of error occurs is at most 5%. If the algorithm fails only when one of these events occurs, the probability of success is at least 95%.

### 2.2. When the sum of bounds exceeds 1

Suppose there are 20 events, each with probability at most 0.1. The sum of bounds equals 2. The union bound gives:

\[
P\left(\bigcup_i A_i\right)\le2
\]

But probability never exceeds 1, so the more useful result is:

\[
P\left(\bigcup_i A_i\right)\le1
\]

The bound of 1 is valid, yet provides no information about the risk level. This means the union bound can be too loose when the number of events is large or component probabilities are not small enough.

## 3. Proof by subadditivity of probability

For two events A and B:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

Because \(P(A\cap B)\ge0\):

\[
P(A\cup B)\le P(A)+P(B)
\]

Applying this repeatedly to multiple events:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=P\left(\left(\bigcup_{i=1}^{n-1}A_i\right)\cup A_n\right)\\
&\le P\left(\bigcup_{i=1}^{n-1}A_i\right)+P(A_n)\\
&\le\sum_{i=1}^{n}P(A_i)
\end{aligned}
\]

The final step uses induction. This is a concise proof for the finite case.

### 3.1. Meaning of subtracting the intersection

In the two-event formula, the intersection is subtracted because if A and B occur together, adding \(P(A)+P(B)\) counted that outcome twice.

The union bound omits this subtraction. Since the intersection probability is non-negative, omitting the subtraction produces a valid upper bound, even though it may not be tight.

### 3.2. Case of mutually exclusive events

If the events are pairwise mutually exclusive:

\[
A_i\cap A_j=\varnothing\quad(i\ne j)
\]

then the probability of the union equals the sum of probabilities:

\[
P\left(\bigcup_iA_i\right)=\sum_iP(A_i)
\]

In this case, the union bound achieves equality. Independence is not needed; mutually exclusive events are a different structure from independence.

### 3.3. Proof by set containment

For every outcome \(\omega\), if \(\omega\) belongs to the union of the A_i, then it belongs to at least one A_i. Therefore, when counting probability by summing component probabilities, every outcome in the union is counted at least once. Some outcomes may be counted multiple times, so the sum of component probabilities is no less than the probability of the union.

This argument is the set-theoretic intuition behind subadditivity.

## 4. Proof using indicator variables

Another very useful proof in algorithm analysis uses indicator variables.

Define:

\[
I_i=
\begin{cases}
1 & \text{if }A_i\text{ occurs}\\
0 & \text{if }A_i\text{ does not occur}
\end{cases}
\]

Let:

\[
N=\sum_{i=1}^{n}I_i
\]

N is the number of events that occur.

The union event occurs if and only if N is at least 1:

\[
\left\{\bigcup_iA_i\right\}=\{N\ge1\}
\]

For any non-negative integer N:

\[
\mathbf{1}_{\{N\ge1\}}\le N
\]

Taking expectations:

\[
\begin{aligned}
P\left(\bigcup_iA_i\right)
&=E[\mathbf{1}_{\{N\ge1\}}]\\
&\le E[N]\\
&=E\left[\sum_iI_i\right]\\
&=\sum_iE[I_i]\\
&=\sum_iP(A_i)
\end{aligned}
\]

We obtain the union bound.

### 4.1. Where is independence not needed?

Linearity:

\[
E\left[\sum_iI_i\right]=\sum_iE[I_i]
\]

holds even if the indicator variables depend on each other. The proof does not use products of probabilities or factorization of a joint distribution. Therefore, no independence assumption is needed.

### 4.2. Meaning of N

N counts the number of events occurring, whereas the indicator of the union only tells whether at least one event occurs.

For example, if three events occur together then N = 3, while the indicator of the union is still 1. Therefore:

\[
P(N\ge1)\le E[N]
\]

When multiple events often occur simultaneously, the expectation of N can be much larger than the probability of the union. This is one reason the union bound can be loose.

### 4.3. Bounding the number of events exceeding a threshold

Also from N, Markov's inequality gives for all t > 0:

\[
P(N\ge t)\le\frac{E[N]}{t}
=\frac{\sum_iP(A_i)}{t}
\]

The union bound is the threshold case t = 1. If the goal is to bound at least k events occurring, this Markov form can be used.

## 5. Why is no independence assumption needed?

The union bound only uses two facts:

1. The probability of an event is non-negative.
2. The probability of a union is no larger than the sum of component event probabilities.

No step requires:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\]

That is the independence condition for a pair of events.

### 5.1. Example of completely dependent events

Suppose A and B are the same event, so A = B and:

\[
P(A)=P(B)=0.2
\]

Then:

\[
P(A\cup B)=0.2
\]

The union bound gives:

\[
P(A\cup B)\le0.2+0.2=0.4
\]

The bound is valid but twice as loose as the true probability.

### 5.2. Example of oppositely dependent events

Suppose B = A^c and P(A) = 0.4. Then:

\[
P(A\cup B)=1
\]

and:

\[
P(A)+P(B)=0.4+0.6=1
\]

The union bound achieves equality even though the two events are dependent and mutually exclusive.

### 5.3. Example of independent events

If A and B are independent:

\[
P(A\cup B)=P(A)+P(B)-P(A)P(B)
\]

The union bound drops the intersection:

\[
P(A\cup B)\le P(A)+P(B)
\]

Both formulas are correct, though the formula using independence gives a more exact value. The union bound remains valid if independence is unknown or undesired as an assumption.

### 5.4. Independence must not be inferred from the union bound

That a proof uses the union bound says nothing about whether the events are independent. They could be independent, dependent, mutually exclusive, or identical.

What must be checked are the individual event probabilities or their upper bounds, not an independence relationship.

## 6. Finitely many and countably many events

The union bound also holds for a countable sequence of events \(A_1,A_2,\ldots\):

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}P(A_i)
}
\]

The right-hand side can be infinite; in that case the bound is still true but not useful. If the sum of probabilities is finite and small, we get a useful probabilistic guarantee.

### 6.1. Argument from finite unions

Set:

\[
U_n=\bigcup_{i=1}^{n}A_i
\]

As n increases, \(U_n\) is an increasing sequence of events and:

\[
\bigcup_{i=1}^{\infty}A_i
=\bigcup_{n=1}^{\infty}U_n
\]

Continuity from below of probability gives:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\lim_{n\to\infty}P(U_n)
\]

For each n, applying the finite union bound:

\[
P(U_n)\le\sum_{i=1}^{n}P(A_i)
\]

Taking the limit yields the countable inequality.

### 6.2. Example of error events over time

A service runs for infinitely many cycles. Let A_i be the event that cycle i has a critical error. If:

\[
P(A_i)\le\frac{1}{2^{i+2}}
\]

then:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}\frac{1}{2^{i+2}}
=\frac14
\]

This is a bound on the probability of at least one error across the entire sequence of cycles under the given model. The cycles do not need to be independent.

### 6.3. Divergent probability sum

If the sum \(\sum_iP(A_i)\) diverges, the countable union bound only gives an infinite bound and provides no information. That does not mean the union is certain to occur; it only means this bound is not strong enough.

## 7. Bounds for multiple failures of an algorithm

Suppose an algorithm consists of n steps. Step i can fail with event A_i. If the algorithm is wrong when at least one step fails, the global failure event is:

\[
F=\bigcup_{i=1}^{n}A_i
\]

If each step satisfies:

\[
P(A_i)\le\varepsilon_i
\]

then:

\[
P(F)\le\sum_{i=1}^{n}\varepsilon_i
\]

If all steps have the same bound \(\varepsilon\):

\[
\boxed{P(F)\le n\varepsilon}
\]

and:

\[
P(\text{success})\ge1-n\varepsilon
\]

The success bound is only useful when \(n\varepsilon\le1\); otherwise, one can use the trivial lower bound of 0.

### 7.1. Error-budget splitting example

An algorithm has 100 randomized checks. Each check has probability of missing an error at most \(10^{-5}\). Then:

\[
P(\text{at least one miss})
\le100\cdot10^{-5}=10^{-3}
\]

Thus the probability of no misses is at least 0.999.

The checks do not need to be independent. They may share random samples or intermediate data.

### 7.2. Uneven error budgets

If steps differ in importance, it is not necessary to allocate the same \(\varepsilon\). One can choose budgets \(\varepsilon_i\) such that:

\[
\sum_i\varepsilon_i\le\delta
\]

Then the global error probability is at most \(\delta\).

Smaller budgets can be reserved for critical or hard-to-recover steps, provided each probability bound is proved.

### 7.3. Errors of components that are independent in design

Even when components are developed separately, their probabilistic errors are not automatically independent. If they share data, seeds, state, or environment, the events may be dependent.

The union bound allows combining guarantees without having to prove that the components are independent.

## 8. Conditional probability and adaptive steps

In randomized algorithms, later steps often depend on the history of earlier steps. We can still use the union bound.

Suppose \(\mathcal{F}_{i-1}\) represents all information available before step i. If for every possible history:

\[
P(A_i\mid\mathcal{F}_{i-1})\le\varepsilon_i
\]

then taking expectations on both sides:

\[
P(A_i)
=E[P(A_i\mid\mathcal{F}_{i-1})]
\le\varepsilon_i
\]

Then:

\[
P\left(\bigcup_iA_i\right)\le\sum_i\varepsilon_i
\]

This approach handles conditionally random steps without requiring them to be independent.

### 8.1. History-dependent choices

For example, an algorithm chooses a pivot based on the current partition structure. The distribution of the pivot in a later step depends on previous outcomes. If at each step, the probability of choosing a pivot causing a bad event is conditionally bounded by \(\varepsilon_i\), we can bound the probability of at least one bad step by the sum of the bounds.

One must define A_i and the history before step i precisely. One should not assume every step has the same distribution as the first step.

### 8.2. Steps that might not execute

If the algorithm can stop before step i, define A_i as "step i is executed and causes an error." Let \(R_i\) be the event that step i is executed.

If:

\[
P(\text{error at step i}\mid\mathcal{F}_{i-1},R_i)\le\varepsilon_i
\]

then:

\[
\begin{aligned}
P(A_i)
&=E[\mathbf{1}_{R_i}
P(\text{error at step i}\mid\mathcal{F}_{i-1},R_i)]\\
&\le\varepsilon_iP(R_i)\\
&\le\varepsilon_i
\end{aligned}
\]

Therefore the union bound still gives the bound \(\sum_i\varepsilon_i\).

### 8.3. When a conditional bound holds only on average

If only the average error probability over certain histories is known, one must state this carefully. A conditional bound that does not hold across all histories may not provide the desired uniform guarantee.

Identify whether \(\varepsilon_i\) is:

- A bound for every history before step i.
- An average bound over histories.
- A bound that holds only when a state condition is satisfied.

Then derive the corresponding unconditional bound, rather than ignoring the condition.

## 9. Union bound and collision probability

A familiar application is bounding the probability of having at least one colliding pair.

Suppose there are n keys. For each unordered pair \(\{i,j\}\), let A_ij be the event that both keys land in the same bucket. If:

\[
P(A_{ij})\le\frac1m
\]

then there are \(\binom n2\) pairs. The union bound gives:

\[
P(\text{at least one collision})
\le\binom n2\frac1m
\]

Or:

\[
\boxed{
P(\text{any collision})
\le\min\left(1,\frac{n(n-1)}{2m}\right)
}
\]

Pairwise collision events do not need to be independent.

### 9.1. Numerical example

There are n = 20 keys and m = 1,000 buckets. If each pair collides with probability at most 1/1,000:

\[
P(\text{a collision occurs})
\le\frac{\binom{20}{2}}{1000}
=\frac{190}{1000}=0.19
\]

The bound states that the probability of at least one colliding pair is at most 19%. The true probability may be lower.

### 9.2. Why is independence between pairs not needed?

The two collision events A_12 and A_13 both depend on the bucket of key 1. They are not necessarily independent. The union bound only sums individual probabilities, so it still applies.

### 9.3. Choosing m to meet a target

To keep the probability of a collision at most \(\delta\), one can require:

\[
\binom n2\frac1m\le\delta
\]

This gives a sufficient condition:

\[
m\ge\frac{n(n-1)}{2\delta}
\]

This is a sufficient condition from the union bound, not necessarily the optimal size. If a stronger probabilistic structure exists, a better bound can be found.

## 10. Union bound in sampling and randomized testing

An algorithm may check multiple properties or draw multiple samples. If any check misses a bug, the whole procedure may output the wrong conclusion.

Suppose there are k checks, and B_i is the event that check i misses an error. If:

\[
P(B_i)\le\varepsilon_i
\]

then:

\[
P(\text{at least one miss})
\le\sum_{i=1}^{k}\varepsilon_i
\]

### 10.1. Repeated checks

If the same check is run multiple times, the runs may use dependent samples or seeds. If each run has conditional error bound \(\varepsilon_i\), the union bound still applies.

If we want the probability that all checks miss the error, that is an intersection probability:

\[
P(B_1\cap\cdots\cap B_k)
\]

The union bound does not directly compute intersections. In the independent case, probabilities can be multiplied, but independence must be proved according to the model.

### 10.2. Multiple properties to guarantee

Suppose a probabilistic test suite verifies 50 properties simultaneously. If each property has a false-report probability of at most \(2\cdot10^{-4}\), the probability that at least one property is misreported is at most:

\[
50\cdot2\cdot10^{-4}=0.01
\]

Hence the probability that all properties are handled correctly is at least 0.99.

### 10.3. Testing on dependent data

If samples are drawn from the same dataset or share a random state, errors can be correlated. One does not need to assume the samples are independent to apply the union bound; one only needs a probability bound for each error event.

## 11. Union bound for multiple queries or multiple users

A system may have to serve many queries, sessions, or users. If each query has a small probability of exceeding a threshold, the probability that at least one query exceeds the threshold is bounded by the sum of individual probabilities.

Suppose Q_i is the event that query i has latency greater than L:

\[
P(Q_i)\le\varepsilon_i
\]

With N queries:

\[
P(\exists i:Q_i)
\le\sum_{i=1}^{N}\varepsilon_i
\]

If every query has the same bound \(\varepsilon\):

\[
P(\text{some query exceeds L})\le N\varepsilon
\]

### 11.1. Per-request bounds and system-wide bounds

A 99.9% bound for one request does not mean a 99.9% bound for a batch of thousands of requests.

If there are N requests and the per-request error probability is \(\varepsilon\), the union bound gives a batch-wide bound of Nε. As N grows, the per-request error budget must shrink if one wants to keep the batch-wide error probability fixed.

### 11.2. Splitting budgets by group

Queries can be grouped by importance. If group g has N_g requests and each request has bound \(\varepsilon_g\), then:

\[
P(\text{any error})
\le\sum_gN_g\varepsilon_g
\]

Grouping helps manage error budgets, though each component bound still needs to be proved.

## 12. Union bound and multiple loop iterations

A loop may execute at most T times. Let A_i be the event that the i-th iteration violates an invariant or causes an error.

If each iteration has bound:

\[
P(A_i)\le\varepsilon
\]

then:

\[
P(\text{at least one violation})\le T\varepsilon
\]

This holds even if the state of iteration i depends on all previous iterations.

### 12.1. Loops with a fixed iteration count

If T is a constant or deterministically bounded, apply the union bound directly.

For example, an algorithm performs 500 random updates. If each update has violation probability at most \(10^{-7}\), the probability of at least one violation is at most:

\[
500\cdot10^{-7}=5\cdot10^{-5}
\]

### 12.2. Loops with a random iteration count

If the iteration count N is a random variable, one must not mechanically replace T with \(E[N]\). One can split by the event that N exceeds threshold T:

\[
P(\text{error occurs})
\le P(N>T)+P(\text{error in the first T steps})
\]

If each step among the T steps has bound \(\varepsilon\), then:

\[
P(\text{error occurs})
\le P(N>T)+T\varepsilon
\]

This separates the risk of running too many steps from the risk of error within the steps considered.

If there is a conditional probability bound for each step and one can index up to infinity with a converging budget sum, the countable union bound can also be applied.

## 13. Bonferroni bounds: improving when intersection probabilities are known

The union bound only uses individual event probabilities. If pairwise intersection probabilities are also known, a tighter bound can be obtained.

For two events:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

For n events, define:

\[
S_1=\sum_iP(A_i)
\]

and:

\[
S_2=\sum_{i<j}P(A_i\cap A_j)
\]

The second-order Bonferroni inequality gives a lower bound:

\[
\boxed{
S_1-S_2\le P\left(\bigcup_iA_i\right)
}
\]

The first-order upper bound is precisely the union bound:

\[
P\left(\bigcup_iA_i\right)\le S_1
\]

Therefore:

\[
S_1-S_2
\le P\left(\bigcup_iA_i\right)
\le S_1
\]

### 13.1. Meaning

S_1 sums the event probabilities and overcounts the intersections. S_2 subtracts the pairwise intersections. With higher-order intersections, an outcome may be subtracted and added multiple times; Bonferroni inequalities ensure the right bound direction when truncating at an appropriate term.

### 13.2. Example of three events

Suppose:

\[
P(A_1)=P(A_2)=P(A_3)=0.1
\]

and every pairwise intersection has probability 0.02. Then:

\[
S_1=0.3,\quad S_2=3\cdot0.02=0.06
\]

We have:

\[
0.24\le P(A_1\cup A_2\cup A_3)\le0.3
\]

If the triple intersection is also known, the exact inclusion-exclusion formula can be used:

\[
P(A_1\cup A_2\cup A_3)
=S_1-S_2+P(A_1\cap A_2\cap A_3)
\]

### 13.3. When is it worth using?

If events overlap heavily, the union bound can be very loose. If pairwise intersections can be computed or bounded, Bonferroni provides additional information. However, computing intersection probabilities can be much harder than computing individual event probabilities.

## 14. Comparing the union bound with the independence formula

If events \(A_1,\ldots,A_n\) are mutually independent, the probability that none occur is:

\[
P\left(\bigcap_iA_i^c\right)
=\prod_i(1-P(A_i))
\]

Therefore:

\[
P\left(\bigcup_iA_i\right)
=1-\prod_i(1-P(A_i))
\]

This formula is usually more accurate than the union bound, but requires mutual independence.

### 14.1. With small probabilities

If probabilities p_i are all small, the sum \(\sum_i p_i\) can approximate the probability of the union when overlaps have little effect. However, this approximation needs to be justified by the model or intersection bounds.

The union bound remains a valid upper bound without needing approximation.

### 14.2. Pairwise independence is not enough for the product formula

To write:

\[
P\left(\bigcap_iA_i^c\right)=\prod_iP(A_i^c)
\]

mutual independence of the events is required, not just pairwise independence. Pairwise independence does not always imply joint independence for three or more events.

### 14.3. Choosing a tool based on available information

| Available information | Appropriate tool |
|---|---|
| Only individual bounds \(P(A_i)\) known | Union bound |
| Pairwise intersection probabilities known | Second-order Bonferroni |
| Full intersection distribution or equivalent structure known | Inclusion-exclusion |
| Events are mutually independent | Complement product formula |
| Need to bound at least k events occurring | Markov on sum of indicator variables |
| Need a strong tail bound with suitable conditions | Chernoff, Hoeffding, or other concentration tool |

One should not use a stronger tool if its assumptions have not been proved.

## 15. Probability budget allocation

Suppose an algorithm has failure components A_1,...,A_n and the goal is:

\[
P\left(\bigcup_iA_i\right)\le\delta
\]

One strategy is to choose budgets \(\varepsilon_i\) such that:

\[
P(A_i)\le\varepsilon_i,\qquad
\sum_i\varepsilon_i\le\delta
\]

Then the global error probability does not exceed \(\delta\).

### 15.1. Uniform allocation

The simplest method is:

\[
\varepsilon_i=\frac{\delta}{n}
\]

If there are 100 steps and we want the total error probability at most \(10^{-6}\), each step needs an error bound of at most \(10^{-8}\).

### 15.2. Non-uniform allocation

If the cost of reducing the error probability varies across steps, the budget can be allocated unevenly. For example, a cheap checking step can be designed with a very small error probability; a more expensive step can receive a larger budget.

The design problem can be written as:

- Choose parameter \(\theta_i\) for each component.
- Have error bound \(p_i(\theta_i)\).
- Have cost \(c_i(\theta_i)\).
- Minimize total cost \(\sum_i c_i(\theta_i)\).
- Subject to \(\sum_i p_i(\theta_i)\le\delta\).

The union bound turns a global probability requirement into a manageable budget constraint.

### 15.3. Budgets by priority level

A system can set separate budgets for:

- Correctness of results.
- Data integrity.
- Response time.
- Availability.
- Errors in auxiliary steps.

The total budget must still stay within the target limit if one wants to bound the probability of any unfavorable event occurring.

## 16. Union bound in randomized algorithm analysis

A randomized algorithm can fail in several ways. We define unfavorable events to decompose the problem.

For example, an algorithm consists of:

1. Drawing a data sample.
2. Choosing a partition structure.
3. Checking a set of conditions.
4. Merging results from branches.
5. Returning the solution.

Let A_i be the event that step i violates a required condition. If each event has probability bound \(\varepsilon_i\), the probability that the algorithm violates at least one condition does not exceed the sum.

### 16.1. Success guarantee

If the algorithm is guaranteed to be correct when none of the A_i occur, then:

\[
P(\text{algorithm is wrong})
\le\sum_i\varepsilon_i
\]

and:

\[
P(\text{algorithm is right})
\ge1-\sum_i\varepsilon_i
\]

This is how a high-probability success guarantee is proved.

### 16.2. Error decomposition must be exhaustive

The union bound only bounds the listed events. If there remains a cause of failure not included in the union, the conclusion about global failure has not been proved.

Therefore, before applying the inequality, one must prove:

\[
\text{Failure}\subseteq\bigcup_iA_i
\]

If this containment holds, we have:

\[
P(\text{Failure})
\le P\left(\bigcup_iA_i\right)
\le\sum_iP(A_i)
\]

If the containment is not proved, summing the probabilities of known errors is not enough to guarantee the algorithm.

### 16.3. Events may be dependent

Steps may share seeds, state, data, or intermediate results. This does not affect the union bound. It only affects the ability to use exact formulas or concentration bounds that require independence.

## 17. Combining the union bound with other inequalities

The union bound is often the final step after bounding each component probability.

### 17.1. Combining with Markov

If X_i is a non-negative random variable and A_i is the event \(X_i\ge t_i\), Markov gives:

\[
P(A_i)\le\frac{E[X_i]}{t_i}
\]

The union bound implies:

\[
P(\exists i:X_i\ge t_i)
\le\sum_i\frac{E[X_i]}{t_i}
\]

The X_i do not need to be independent.

### 17.2. Combining with Chebyshev

If X_i has expectation \(\mu_i\) and finite variance, Chebyshev gives:

\[
P(|X_i-\mu_i|\ge t_i)
\le\frac{\operatorname{Var}(X_i)}{t_i^2}
\]

Therefore:

\[
P(\exists i:|X_i-\mu_i|\ge t_i)
\le\sum_i\frac{\operatorname{Var}(X_i)}{t_i^2}
\]

The random variables can depend on each other; Chebyshev is applied separately to each variable and then the union bound combines them.

### 17.3. Combining per-step tail bounds

If each step has a tail bound:

\[
P(X_i\ge t_i)\le q_i
\]

then:

\[
P(\exists i:X_i\ge t_i)\le\sum_iq_i
\]

This is useful when needing to guarantee that all components stay below their respective thresholds.

## 18. The union bound is not a lower bound

The union bound gives an upper bound on the probability of a union. It does not say the union must have probability at least equal to the sum of component probabilities.

For example, if A_1 = A_2 = A and P(A)=0.2, then:

\[
P(A_1\cup A_2)=0.2
\]

while the sum of probabilities equals 0.4.

A simple lower bound that always holds is:

\[
P\left(\bigcup_iA_i\right)\ge\max_iP(A_i)
\]

because the union contains every component event.

If intersection probabilities are known, Bonferroni or inclusion-exclusion can be used to get a better lower bound.

### 18.1. Do not infer exact probability

From \(P(A_i)\le\varepsilon_i\), we only have an upper bound on the sum. One cannot conclude that the union probability equals the sum, unless additional conditions hold such as pairwise mutually exclusive events.

### 18.2. Do not infer the probability that events occur together

The union bound does not provide an exact bound for:

\[
P(A_1\cap\cdots\cap A_n)
\]

This is an intersection, not a union. Conditional probability, intersection bounds, or appropriate independence assumptions must be used.

## 19. When is the union bound loose?

The union bound can be loose because an outcome belonging to multiple component events is counted multiple times in the sum.

### 19.1. Nearly identical events

If all A_i are nearly the same event, the union has probability close to that of a single event, while the sum can grow by a factor of n.

### 19.2. Many events occurring simultaneously

If many events often occur together, the expected number of events \(E[N]\) can be substantially larger than the probability \(P(N\ge1)\).

### 19.3. Very large number of events

Even when individual probabilities are very small, the sum may no longer be small as the number of events increases. One must reduce component probabilities, reduce the number of events, or use a stronger structural analysis.

### 19.4. Ways to improve

One can consider:

- Computing pairwise intersections and using Bonferroni.
- Using inclusion-exclusion if the intersection structure is simple enough.
- Exploiting mutual independence if proved.
- Using concentration inequalities if variables have suitable structure.
- Grouping dependent events and analyzing by structure.
- Redefining bad events to avoid counting many nearly equivalent events, provided the failure decomposition remains exhaustive.

One should not make the bound more complicated if the goal only requires a good-enough guarantee and the union bound already meets the requirement.

## 20. Common mistakes

1. **Thinking the union bound requires independence.** The inequality holds for any dependence relationship.
2. **Multiplying probabilities instead of summing.** Products of probabilities relate to intersections of independent events, not unions.
3. **Confusing union with intersection.** Union is at least one event; intersection is all occurring together.
4. **Treating the sum of probabilities as the exact probability of the union.** The sum is generally only an upper bound.
5. **Forgetting to cap probability at 1.** One can write min(1, sum).
6. **Confusing mutually exclusive with independent.** Two mutually exclusive events with positive probability are generally dependent.
7. **Omitting failure events.** The error decomposition must cover every way the algorithm can fail.
8. **Using per-step bounds without identifying the source of randomness.** Each probability must be computed in the same appropriate probability model.
9. **Assuming adaptive steps have a constant distribution.** Conditional probability given history must be used.
10. **Using a fixed-step-count bound when the step count is a random variable.** One must handle the stopping event or bound the step count.
11. **Confusing the expected number of errors with the probability of having an error.** \(E[N]\) is the average number of errors; \(P(N\ge1)\) is the probability of at least one error.
12. **Using the union bound to conclude about intersections.** This inequality bounds unions.
13. **Using pairwise independence as mutual independence.** The complement product formula for many events needs a stronger condition.
14. **Ignoring intersections when a tight bound is needed.** Bonferroni can be used if intersection probabilities are known.
15. **Interpreting a bound greater than 1 as a probability.** Take the min with 1; a bound greater than 1 is simply a vacuous bound.
16. **Failing to prove the success condition.** One must show that if no bad event occurs, the algorithm genuinely succeeds.

## 21. Procedure for applying the union bound

When needing to prove a global probability, the following sequence can be used:

1. Identify precisely the global event to bound.
2. List the component events A_i.
3. Prove that the global event is the union or a subset of the union of the A_i.
4. Identify the probability space and source of randomness.
5. Compute or bound each \(P(A_i)\) individually.
6. If a step depends on history, use conditional probability to obtain an unconditional bound.
7. Sum the component bounds.
8. Take the min with 1 if necessary.
9. Convert the failure bound into a success bound by taking the complement.
10. Check whether the total budget meets the target \(\delta\).
11. If the bound is too loose, consider pairwise intersections, Bonferroni, or an appropriate concentration tool.
12. State limitations clearly: the union bound does not prove independence and does not give the exact probability.

### 21.1. Proof template

A short proof can be written as:

- Let A_i be the i-th component event.
- By definition of failure, \(F\subseteq\bigcup_iA_i\).
- For each i, prove \(P(A_i)\le\varepsilon_i\).
- Apply the union bound:

\[
\begin{aligned}
P(F)
&\le P\left(\bigcup_iA_i\right)\\
&\le\sum_iP(A_i)\\
&\le\sum_i\varepsilon_i\\
&\le\delta
\end{aligned}
\]

- Conclude \(P(\text{Success})\ge1-\delta\) if Success is the complement event of Failure.

## 22. Self-check exercises

### Exercise 1: Stating the union bound

For two events A and B, what is the union bound?

**Answer:**

\[
P(A\cup B)\le P(A)+P(B)
\]

Independence is not required.

### Exercise 2: Four error events

There are four events with probabilities at most 0.01, 0.02, 0.03, and 0.04. Bound the probability that at least one event occurs.

**Answer:**

\[
P(\cup_iA_i)\le0.01+0.02+0.03+0.04=0.10
\]

### Exercise 3: Multiple steps with the same bound

An algorithm has 200 steps, each with error probability at most \(10^{-6}\). Bound the probability of any error.

**Answer:**

\[
P(\text{any error})\le200\cdot10^{-6}=2\cdot10^{-4}
\]

### Exercise 4: Success probability bound

If the global error probability is at most 0.002, what is the lower bound on the success probability?

**Answer:**

\[
P(\text{Success})\ge1-0.002=0.998
\]

### Exercise 5: Complete dependence

A and B are the same event with probability 0.3. Compute the union probability and the union bound.

**Answer:**

\[
P(A\cup B)=0.3
\]

The union bound gives \(P(A\cup B)\le0.6\). The bound is valid but loose.

### Exercise 6: Mutually exclusive events

A and B are mutually exclusive, with probabilities 0.2 and 0.5. Compute the union probability.

**Answer:**

\[
P(A\cup B)=0.2+0.5=0.7
\]

The union bound achieves equality.

### Exercise 7: No independence needed

Why can the union bound be applied to mutually dependent algorithm steps?

**Answer:**

Because the proof only uses subadditivity of probability or linearity of expectation of indicator variables; it does not use any independence condition.

### Exercise 8: Expected number of events

There are 5 events with probabilities 0.1, 0.2, 0.05, 0.15, and 0.1 respectively. What is the expected number of events that occur?

**Answer:**

\[
E[N]=0.1+0.2+0.05+0.15+0.1=0.6
\]

Hence \(P(N\ge1)\le0.6\).

### Exercise 9: Number of colliding pairs

There are 10 keys, and each pair collides with probability at most 1/100. Bound the probability that at least one collision occurs.

**Answer:**

There are \(\binom{10}{2}=45\) pairs:

\[
P(\text{collision})\le45/100=0.45
\]

### Exercise 10: Adaptive steps

If the conditional error probability of step i given every prior history is at most \(\varepsilon_i\), can the total error probability be bounded by the sum of the \(\varepsilon_i\)?

**Answer:**

Yes. Take the expectation of the conditional bound to obtain \(P(A_i)\le\varepsilon_i\), then apply the union bound.

### Exercise 11: Random step count

An algorithm runs for at most T steps with probability 0.99. Each step has error probability at most \(\varepsilon\). Bound the probability of an error in T steps or running past T steps.

**Answer:**

\[
P(\text{error or more than T steps})
\le0.01+T\varepsilon
\]

Because the probability of running past T steps is at most 0.01 and the union bound for the first T steps is at most Tε.

### Exercise 12: Bonferroni

For three events, the sum of individual probabilities is S_1 = 0.4 and the sum of pairwise intersection probabilities is S_2 = 0.1. Give an interval bound for the union probability.

**Answer:**

\[
0.4-0.1\le P(\cup_iA_i)\le0.4
\]

That is, the union probability lies in [0.3, 0.4].

### Exercise 13: Error budget

An algorithm has 8 components. To keep the global error probability at most \(8\cdot10^{-5}\), what budget can be allocated evenly to each component?

**Answer:**

\[
\varepsilon_i=\frac{8\cdot10^{-5}}8=10^{-5}
\]

Each component needs an error probability of at most \(10^{-5}\).

### Exercise 14: Sum of bounds greater than 1

There are 15 events, each with probability at most 0.2. The raw union bound gives 3. What is the most useful probability bound?

**Answer:**

\[
P(\cup_iA_i)\le\min(1,3)=1
\]

This bound is valid but gives no useful information about the union probability.

## 23. Conclusion on bounding the probability of a union of events

The union bound allows bounding the probability that at least one of many events occurs by the sum of the probabilities of each event:

\[
P\left(\bigcup_iA_i\right)\le\sum_iP(A_i)
\]

It holds for finitely or countably many events and requires no independence assumption. It can be proved by subadditivity of probability or by indicator variables: the indicator of the union does not exceed the sum of component indicators.

In algorithm analysis, the union bound turns local guarantees into a global guarantee. If each step has error probability at most \(\varepsilon_i\), the probability of at least one error does not exceed the sum of these budgets. The argument remains valid when steps are dependent or chosen based on history, provided individual probability bounds are proved in the corresponding model.

The union bound can be loose because events overlap and are counted multiple times. If intersection probabilities are known, Bonferroni or inclusion-exclusion can be used; if there is mutual independence, the complement product formula can be used. When only component probability bounds are available, the union bound is a safe and simple choice.

A complete proof must identify the unfavorable events, prove they cover all ways the algorithm can fail, state the source of randomness, and compute each component bound. The sum of bounds must stay within the desired error budget. When these conditions are clearly stated, one can provide a probabilistic guarantee for the entire algorithm without assuming the steps are independent.
