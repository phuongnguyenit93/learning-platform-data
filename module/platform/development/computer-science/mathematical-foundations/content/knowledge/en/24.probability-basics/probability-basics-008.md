# Law of total probability

In a random experiment, the probability of an event is sometimes hard to compute directly but easier to compute when we know which case the experiment falls into. For example, the probability that a product is defective depends on the production line that manufactured it; the probability that a bus rider arrives on time depends on traffic conditions; the probability that a test result is positive depends on whether the tested person carries the condition under consideration.

The **law of total probability** allows dividing the sample space into mutually exclusive cases that cover all possibilities, and then summing the probabilities of the target event within each case after multiplying by the probability that the case occurs.

This lesson constructs the formula from a partition, proves it using the additivity of probability, presents how to read tree diagrams, and solves examples involving box selection, manufacturing, and diagnostic testing. We also distinguish the law of total probability from Bayes' theorem and identify the conditions that must be checked before applying it.

## 1. Review of conditional probability

Given two events \(A,B\) in sample space \(\Omega\). If \(P(A)>0\), the conditional probability of \(B\) given that \(A\) has occurred is defined as:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}
\]

From the definition, it follows that:

\[
\boxed{P(A\cap B)=P(B\mid A)P(A)}
\]

This identity interprets the probability that both \(A\) and \(B\) occur together as the probability of \(A\) multiplied by the probability of \(B\) given \(A\).

If \(P(A)=0\), the expression \(P(B\mid A)\) under the definition above is undefined. When using the law of total probability, we will only compute conditional probabilities on cases with positive probability.

## 2. Partitioning the sample space

A set of events \(A_1,A_2,\ldots,A_n\) forms a **partition** of the sample space \(\Omega\) if it satisfies:

1. Each \(A_i\) is an event in \(\Omega\).
2. The events are pairwise mutually exclusive:

\[
A_i\cap A_j=\varnothing\quad\text{when }i\ne j
\]

3. Their union is the entire sample space:

\[
\bigcup_{i=1}^{n}A_i=\Omega
\]

In other words, in each trial of the experiment, exactly one event \(A_i\) occurs.

For example, when selecting a day of the week at random, the three events:

- \(A_1\): the chosen day is Monday through Wednesday.
- \(A_2\): the chosen day is Thursday or Friday.
- \(A_3\): the chosen day is Saturday or Sunday.

form a partition because they do not overlap and cover all seven days.

### Probabilities of the parts in a partition

Since the \(A_i\) are pairwise mutually exclusive and their union equals \(\Omega\), additivity of probability gives:

\[
P(A_1)+P(A_2)+\cdots+P(A_n)=1
\]

If an \(A_i\) has probability 0, it can still be part of the partition, but \(P(B\mid A_i)\) cannot be used under the standard definition. In the formula below, we sum over the parts with positive probability.

## 3. Statement of the law of total probability

Let \(A_1,A_2,\ldots,A_n\) be a partition of \(\Omega\), with \(P(A_i)>0\) for the parts considered. For any event \(B\):

\[
\boxed{
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i)
}
\]

Written out in full:

\[
\begin{aligned}
P(B)={}&P(B\mid A_1)P(A_1)\\
&+P(B\mid A_2)P(A_2)\\
&+\cdots\\
&+P(B\mid A_n)P(A_n)
\end{aligned}
\]

If some parts \(A_i\) have probability 0, the formula is accurately written as:

\[
P(B)=\sum_{i:P(A_i)>0}P(B\mid A_i)P(A_i)
\]

Parts with probability 0 contribute 0 to \(P(B)\).

### Intuitive meaning

We divide the possibilities into cases \(A_1,\ldots,A_n\). In case \(A_i\):

- \(P(A_i)\) is the probability of falling into that case.
- \(P(B\mid A_i)\) is the probability that \(B\) occurs given that we are in that case.
- \(P(B\mid A_i)P(A_i)\) is the probability of both belonging to case \(A_i\) and having \(B\) occur.

Because the cases do not overlap and cover the entire sample space, we sum the contributions to obtain the overall probability of \(B\).

## 4. Proof of the formula

Because \(A_1,\ldots,A_n\) form a partition:

\[
B=B\cap\Omega
=B\cap\left(\bigcup_{i=1}^{n}A_i\right)
\]

Distributing intersection over union:

\[
B=\bigcup_{i=1}^{n}(B\cap A_i)
\]

The events \(B\cap A_i\) are pairwise mutually exclusive because the \(A_i\) are pairwise mutually exclusive. By finite additivity:

\[
P(B)=\sum_{i=1}^{n}P(B\cap A_i)
\]

For each \(i\) with \(P(A_i)>0\), by the definition of conditional probability:

\[
P(B\cap A_i)=P(B\mid A_i)P(A_i)
\]

Substituting into the sum:

\[
\boxed{P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i)}
\]

That is the law of total probability.

For a countably infinite partition \(A_1,A_2,\ldots\), the analogous result follows from countable additivity of probability:

\[
P(B)=\sum_{i=1}^{\infty}P(B\mid A_i)P(A_i)
\]

where terms with \(P(A_i)=0\) are omitted.

## 5. Example 1: choosing a box and drawing a ball

There are two boxes:

- Box \(H_1\) is chosen with probability \(P(H_1)=0.4\), containing 3 red balls and 2 blue balls.
- Box \(H_2\) is chosen with probability \(P(H_2)=0.6\), containing 1 red ball and 4 blue balls.

After choosing a box, draw one ball at random from that box. Compute the probability of drawing a red ball, denoted \(R\).

The two events \(H_1,H_2\) form a partition because exactly one of the two boxes is guaranteed to be chosen.

Probability of drawing a red ball in each case:

\[
P(R\mid H_1)=\frac35=0.6
\]

\[
P(R\mid H_2)=\frac15=0.2
\]

Applying the law of total probability:

\[
\begin{aligned}
P(R)
&=P(R\mid H_1)P(H_1)
+P(R\mid H_2)P(H_2)\\
&=0.6\cdot0.4+0.2\cdot0.6\\
&=0.24+0.12\\
&=\boxed{0.36}
\end{aligned}
\]

Thus the probability of drawing a red ball is \(0.36\), or 36%.

The key point is that the probability of red for each box is multiplied by the probability that that box is chosen. One cannot simply take the arithmetic mean of \(0.6\) and \(0.2\), because the two boxes do not have equal selection probabilities.

## 6. Probability tree diagrams

Tree diagrams help represent cases stage by stage. The first branch represents choosing case \(A_i\); the next branch represents the target outcome given \(A_i\).

For the two-box example:

~~~text
                         Chọn hộp
                       /          \
                 H1 (0.4)          H2 (0.6)
                  /   \             /   \
             Đỏ .6  Xanh .4     Đỏ .2  Xanh .8
~~~

The probability of a path from root to leaf equals the product of the probabilities on the branches:

- Choose \(H_1\) then draw red: \(0.4\cdot0.6=0.24\).
- Choose \(H_2\) then draw red: \(0.6\cdot0.2=0.12\).

These two paths are disjoint and together produce the event of drawing a red ball. Therefore:

\[
P(R)=0.24+0.12=0.36
\]

Rules for reading a tree diagram:

1. Multiply probabilities along a path.
2. Add the probabilities of disjoint paths leading to the target event.

This is an intuitive way to apply the law of total probability in multi-stage experiments.

## 7. Example 2: products from multiple production lines

A factory has three production lines:

| Production line | Share of output | Defect rate |
|---|---:|---:|
| \(D_1\) | 50% | 1% |
| \(D_2\) | 30% | 2% |
| \(D_3\) | 20% | 5% |

Select a product at random from the entire output. Compute the probability that the product is defective \(L\).

The three events \(D_1,D_2,D_3\) form a partition by production line. We have:

\[
P(L\mid D_1)=0.01,\quad
P(L\mid D_2)=0.02,\quad
P(L\mid D_3)=0.05
\]

By the law of total probability:

\[
\begin{aligned}
P(L)
&=0.01\cdot0.50
+0.02\cdot0.30
+0.05\cdot0.20\\
&=0.005+0.006+0.010\\
&=\boxed{0.021}
\end{aligned}
\]

The probability that an arbitrary product is defective is 2.1%.

One cannot take the unweighted average \((1\%+2\%+5\%)/3\), because the three lines contribute different shares of output. The law of total probability automatically weights by output share.

## 8. Example 3: diagnostic testing

Suppose a condition has a prevalence of 1% in a population. A test has:

- Sensitivity 99%: if a person has the condition, the probability of a positive result is 99%.
- False positive rate 5%: if a person does not have the condition, the probability of a positive result is 5%.

Select a person at random. Denote:

- \(D\): the person has the condition.
- \(\overline D\): the person does not have the condition.
- \(+\): positive test result.

We have:

\[
P(D)=0.01,\qquad P(\overline D)=0.99
\]

\[
P(+\mid D)=0.99,\qquad
P(+\mid\overline D)=0.05
\]

The two events \(D,\overline D\) form a partition. The probability of a positive result is:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)
+P(+\mid\overline D)P(\overline D)\\
&=0.99\cdot0.01+0.05\cdot0.99\\
&=0.0099+0.0495\\
&=\boxed{0.0594}
\end{aligned}
\]

Thus the positive rate in the entire population is 5.94%.

This example shows that the overall probability of a positive result is influenced simultaneously by the base rate and the test characteristics. A test with high sensitivity can still produce many false positives when the condition under consideration is rare.

## 9. Distinguishing total probability and Bayes' formula

These two formulas often appear together but answer two different questions.

### Law of total probability: going from causes to outcome

When knowing the probabilities of cases \(A_i\) and the probability of \(B\) in each case, we compute the overall probability of \(B\):

\[
P(B)=\sum_iP(B\mid A_i)P(A_i)
\]

### Bayes: going from outcome back to case

Once \(B\) has been observed, we want to know the probability that case \(A_j\) actually occurred:

\[
\boxed{
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}{P(B)}
}
\]

Substituting the law of total probability into the denominator:

\[
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}
{\sum_iP(B\mid A_i)P(A_i)}
\]

In the diagnostic testing example, the overall positive probability is \(P(+)=0.0594\). If we want to compute the probability that a person actually has the condition given a positive result, we use Bayes:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0.99\cdot0.01}{0.0594}\\
&\approx0.1667
\end{aligned}
\]

The result is about 16.67%. This is a different question from "what percentage of tested people get a positive result?", whose answer is 5.94%.

## 10. Partitioning across multiple stages

In a multi-step experiment, we can construct a partition based on the outcome of the first step, the second step, or a background characteristic.

For example, an order can be classified by:

- Delivery region.
- Shipping carrier.
- Dispatch time window.

If we choose a single attribute that partitions exhaustively, we can compute the probability of late delivery by summing the late delivery probability within each group multiplied by the proportion of orders belonging to that group.

If partitioning by region \(A_1,\ldots,A_k\), with \(T\) being the event of late delivery:

\[
P(T)=\sum_{i=1}^{k}P(T\mid A_i)P(A_i)
\]

If we want to analyze region and shipping carrier simultaneously, we can use intersection events \(A_i\cap C_j\) as parts of a new partition, provided those combinations are pairwise mutually exclusive and cover all possible cases.

One should not directly add groups that can overlap. If an order belongs to both the "Northern region" group and the "delivered by partner X" group, these two groups are not mutually exclusive parts of the same partition.

## 11. Countably infinite partitions

A partition does not necessarily have finitely many parts. If \(A_1,A_2,\ldots\) are pairwise mutually exclusive and:

\[
\bigcup_{i=1}^{\infty}A_i=\Omega
\]

then for any event \(B\):

\[
P(B)=\sum_{i=1}^{\infty}P(B\cap A_i)
\]

And if \(P(A_i)>0\):

\[
P(B)=\sum_{i=1}^{\infty}P(B\mid A_i)P(A_i)
\]

For example, the time an event occurs can be divided into intervals:

\[
[0,1),[1,2),[2,3),\ldots
\]

If the intervals are defined so that they cover the time domain under consideration and do not overlap, they form a countable partition.

In basic practice, finite partitions are usually easier to use; for infinite partitions, one must ensure the probability series sum is well-defined and countable additivity is properly applied.

## 12. Assumptions to check

Before applying the law of total probability, check:

1. **Exhaustiveness:** the events \(A_i\) must cover every possible outcome.
2. **Mutual exclusivity:** no outcome simultaneously belongs to two different parts.
3. **Positive probability conditions:** use \(P(B\mid A_i)\) by definition only when \(P(A_i)>0\).
4. **Correct conditioning event:** \(P(B\mid A_i)\) must be the probability of the target event in case \(A_i\), not \(P(A_i\mid B)\).
5. **Correct weights:** each conditional probability must be multiplied by \(P(A_i)\).
6. **Consistent units and sum:** the \(P(A_i)\) must sum to 1; conditional probabilities lie in \([0,1]\).

If the events \(A_i\) are not mutually exclusive, the sum:

\[
\sum_iP(B\cap A_i)
\]

can count some outcomes multiple times. In that case, the law of total probability does not apply directly to those groups; one must construct a partition or use appropriate inclusion–exclusion.

## 13. Common mistakes

- **Forgetting to verify the partition:** cases must both cover the entire sample space and be pairwise mutually exclusive.
- **Adding conditional probabilities without multiplying by weights:** in general \(P(B)\ne\sum_iP(B\mid A_i)\).
- **Using an unweighted arithmetic mean:** only valid in the case where the parts have equal probability.
- **Reversing the conditioning:** \(P(B\mid A_i)\) is not the same as \(P(A_i\mid B)\).
- **Confusing total probability with Bayes:** total probability computes \(P(B)\); Bayes computes the probability of a case after observing \(B\).
- **Using conditional probability when the condition has probability 0:** omit that part from the sum or use a more suitable conditioning model.
- **Adding overlapping groups:** can cause an outcome to be counted multiple times.
- **Omitting remaining cases:** for instance, considering only "has the condition" while forgetting "does not have the condition".
- **Confusing percentages with decimals:** 5% must be substituted as \(0.05\), not \(5\), in probability multiplications.
- **Misreading tree diagrams:** probabilities along a path are multiplied; disjoint paths leading to the target event are added.

## 14. Problem-solving workflow

A systematic approach:

1. Identify the event \(B\) to compute.
2. Choose a way to split cases \(A_1,\ldots,A_n\) so that they are mutually exclusive and cover all possibilities.
3. Check \(P(A_i)\) and sum them to confirm they equal 1.
4. Compute or read \(P(B\mid A_i)\) in each case.
5. Multiply each conditional probability by the probability of the corresponding case.
6. Add the products to obtain \(P(B)\).
7. Check that the result lies in \([0,1]\), has the right units, and is reasonable given the data.
8. If the question asks for the probability of case \(A_j\) after observing \(B\), continue using Bayes' formula.

A tree diagram often helps verify steps 2 through 6, especially when the experiment has multiple stages.

## 15. Self-check

**Exercise 1.** Three events \(A_1,A_2,A_3\) are pairwise mutually exclusive and their union equals \(\Omega\). What property do they have?

They form a partition of the sample space. Therefore:

\[
P(A_1)+P(A_2)+P(A_3)=1
\]

**Exercise 2.** An event can occur in two cases \(A_1,A_2\), with:

\[
P(A_1)=0.7,\quad P(A_2)=0.3
\]

\[
P(B\mid A_1)=0.2,\quad P(B\mid A_2)=0.5
\]

Compute \(P(B)\).

\[
\begin{aligned}
P(B)&=0.2\cdot0.7+0.5\cdot0.3\\
&=0.14+0.15\\
&=\boxed{0.29}
\end{aligned}
\]

**Exercise 3.** Why cannot the arithmetic mean of \(0.2\) and \(0.5\) be taken in Exercise 2?

Because the two cases have different probabilities of occurring. A weighted average using \(P(A_1)=0.7\) and \(P(A_2)=0.3\) is needed.

**Exercise 4.** A product is made by two lines in proportions of 80% and 20%, respectively. The respective defect rates are 1% and 4%. What is the probability that an arbitrary product is defective?

\[
P(L)=0.01\cdot0.8+0.04\cdot0.2
=0.008+0.008=\boxed{0.016}
\]

The overall defect rate is 1.6%.

**Exercise 5.** Which formula is used to compute the probability of a case \(A_j\) once \(B\) has been observed?

It is Bayes' formula:

\[
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}{P(B)}
\]

The denominator \(P(B)\) can be computed using the law of total probability.

**Exercise 6.** If two events \(A_1,A_2\) overlap, can we directly use:

\[
P(B)=P(B\mid A_1)P(A_1)+P(B\mid A_2)P(A_2)
\]

?

No, because the parts are not mutually exclusive, so some outcomes belonging to both parts may be counted twice. One must construct a partition or handle the intersection using appropriate tools.

The law of total probability is a way to synthesize the probability of an event across mutually exclusive cases that cover all possibilities. Each conditional probability must be multiplied by the probability of the corresponding case, and then the contributions are summed. When the partition is chosen properly, the formula helps analyze multi-stage experiments, manufacturing quality, and test results; combined with Bayes, it also enables reasoning backward from an observed outcome to the case that produced it.
