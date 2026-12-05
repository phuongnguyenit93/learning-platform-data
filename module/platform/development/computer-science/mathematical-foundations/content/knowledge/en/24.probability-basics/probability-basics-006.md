# Conditional probability and conditioning requirements

In many problems, we know an additional piece of information before evaluating the likelihood of an event occurring. For example, the probability that a flight is delayed can change when bad weather is known; the probability that a product is defective can change when it is known to come from a specific production line. Once an event \(B\) is known to have occurred, we need to compute the probability of event \(A\) in the context of that new information. This is **conditional probability**.

The condition \(B\) changes the set of outcomes under consideration. We care only about outcomes belonging to \(B\), and then determine the portion among them that simultaneously belong to \(A\). This perspective helps model information updating, risk assessment, data analysis, and reasoning in systems with multiple conditions.

## 1. Sample spaces and events

A random experiment has a **sample space** \(\Omega\), which is the set of all possible outcomes. An **event** is a subset of \(\Omega\).

For example, when rolling a fair die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Let:

- \(A\): the event of rolling a number greater than 3, so \(A=\{4,5,6\}\).
- \(B\): the event of rolling an even number, so \(B=\{2,4,6\}\).

The intersection \(A\cap B=\{4,6\}\) is the event that both A and B occur together. The union \(A\cup B\) is the event that at least one of the two events occurs.

In the equally likely outcomes model, the probability of an event \(A\) is:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

For a fair die, \(P(A)=3/6=1/2\) and \(P(B)=3/6=1/2\).

## 2. Definition of conditional probability

Suppose \(A\) and \(B\) are two events, where \(P(B)>0\). The **probability of A given that B has occurred**, denoted \(P(A\mid B)\), is defined by:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
}
\]

In the formula:

- \(B\) is the conditioning event, i.e., the information known to be true.
- \(A\) is the event we want to evaluate after knowing B.
- \(A\cap B\) is the case where both condition B and event A are true.
- \(P(B)\) is the probability of the set of outcomes still under consideration after applying the condition.

The condition \(P(B)>0\) ensures the division is well-defined. If \(P(B)=0\), this basic formula is undefined.

### Interpretation via a reduced sample space

Once B is known to have occurred, outcomes outside B are no longer consistent with the current information. We treat B as the new outcome space. In this space, A only occurs in the intersection \(A\cap B\).

With equally likely outcomes:

\[
P(A\mid B)=\frac{|A\cap B|}{|B|}.
\]

Therefore, the denominator is the number of outcomes satisfying condition B, not the initial total number of outcomes.

### Example with a die

Continuing the example above, \(A=\{4,5,6\}\) and \(B=\{2,4,6\}\). We have:

\[
A\cap B=\{4,6\}.
\]

Once the outcome is known to be even, only three possibilities remain: 2, 4, and 6. Among these, two outcomes are greater than 3:

\[
P(A\mid B)
=\frac{|A\cap B|}{|B|}
=\frac{2}{3}.
\]

The initial probability was \(P(A)=1/2\), but after knowing B occurred, the probability increases to \(2/3\). The conditioning information changed the evaluation.

## 3. Conditional probability is not symmetric

In general:

\[
P(A\mid B)\neq P(B\mid A).
\]

The reason is that the two probabilities use two different conditioning sets and have different denominators:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)},\qquad
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

For example, still with a die:

- \(A=\{1,2,3,4,5\}\): outcome is not 6.
- \(B=\{4,5,6\}\): outcome is at least 4.
- \(A\cap B=\{4,5\}\).

Given B:

\[
P(A\mid B)=\frac{2}{3}.
\]

Given A:

\[
P(B\mid A)=\frac{2}{5}.
\]

The two values differ because the known conditions differ. When reading the notation, always identify the event to the right of the vertical bar as the condition.

## 4. Basic properties

For \(P(B)>0\), the function \(P(\cdot\mid B)\) satisfies the properties of a probability:

1. **Non-negativity:** \(P(A\mid B)\geq0\).
2. **Entire conditioned space:** \(P(\Omega\mid B)=1\).
3. **Empty event:** \(P(\varnothing\mid B)=0\).
4. **Complementary event:** \(P(A^c\mid B)=1-P(A\mid B)\).
5. **Additivity on disjoint events:** if \(A_1\cap A_2=\varnothing\), then

\[
P(A_1\cup A_2\mid B)
=P(A_1\mid B)+P(A_2\mid B).
\]

In general, conditional probability also satisfies countable additivity on families of pairwise disjoint events.

We can verify the complement property directly:

\[
\begin{aligned}
P(A^c\mid B)
&=\frac{P(A^c\cap B)}{P(B)}\\
&=\frac{P(B)-P(A\cap B)}{P(B)}\\
&=1-P(A\mid B).
\end{aligned}
\]

Here \(B\) is split into two disjoint parts: the part belonging to A and the part not belonging to A.

## 5. Multiplication rule of probability

From the definition of conditional probability, multiplying both sides by \(P(B)\) yields:

\[
\boxed{
P(A\cap B)=P(A\mid B)P(B)
}
\]

This is the **multiplication rule**. It expresses the probability that both events occur together as the conditional probability of A given B has occurred multiplied by the probability that B occurs.

If \(P(A)>0\), we can also write:

\[
P(A\cap B)=P(B\mid A)P(A).
\]

Both expressions are equal because they both represent \(P(A\cap B)\).

### Example: Drawing two balls without replacement

A box has 3 red balls and 2 blue balls. Draw two balls randomly in succession, without replacing the first ball. Let:

- \(A\): the first ball is red.
- \(B\): the second ball is red.

We have:

\[
P(A)=\frac{3}{5}.
\]

Once the first ball is known to be red, the box has 2 red balls remaining out of 4 total balls. Therefore:

\[
P(B\mid A)=\frac{2}{4}=\frac{1}{2}.
\]

Applying the multiplication rule:

\[
P(A\cap B)
=P(A)P(B\mid A)
=\frac{3}{5}\cdot\frac{1}{2}
=\frac{3}{10}.
\]

The probability of drawing two red balls is \(3/10\).

This example shows that the probability on the second draw depends on the outcome of the first draw because drawing without replacement changes the composition of the box.

## 6. Chain rule for multiple events

For events \(A_1,A_2,\ldots,A_n\), if the necessary conditional probabilities are defined, the multiplication rule extends to:

\[
\boxed{
\begin{aligned}
P(A_1\cap\cdots\cap A_n)
={}&P(A_1)\\
&\cdot P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\\
&\cdots\\
&\cdot P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
}
\]

This is the **chain rule**. It decomposes the probability of a sequence of events into an initial probability and conditional probabilities given the history that has occurred.

For example, in a three-stage inspection process, the probability that all three stages pass can be written:

\[
P(A_1)P(A_2\mid A_1)
P(A_3\mid A_1\cap A_2).
\]

There is no need to assume the stages are independent. Each step is evaluated under the condition that all preceding steps passed.

## 7. Partition of the sample space and law of total probability

A family of events \(B_1,B_2,\ldots,B_n\) is a **partition** of the sample space if:

- The events are pairwise disjoint: \(B_i\cap B_j=\varnothing\) when \(i\neq j\).
- Their union equals the entire sample space: \(\bigcup_{i=1}^{n}B_i=\Omega\).
- Each conditioning event has positive probability when used in conditional formulas.

Then, for any event A:

\[
A=(A\cap B_1)\cup\cdots\cup(A\cap B_n),
\]

and these intersections are pairwise disjoint. By additivity and the multiplication rule:

\[
\boxed{
P(A)=\sum_{i=1}^{n}P(A\mid B_i)P(B_i)
}.
\]

This is the **law of total probability**. The formula splits an event into conditional cases that are mutually exclusive and cover all possibilities.

### Example: Products from two production lines

A factory has two production lines:

- Line 1 produces 60% of the output, with a defect rate of 2%.
- Line 2 produces 40% of the output, with a defect rate of 5%.

Select a product at random. Let \(D_1,D_2\) be the events that the product comes from line 1 or 2; let \(L\) be the event that the product is defective.

We have:

\[
P(D_1)=0.6,\quad P(D_2)=0.4,
\]

\[
P(L\mid D_1)=0.02,\quad
P(L\mid D_2)=0.05.
\]

The two lines form a partition of the product source. By the law of total probability:

\[
\begin{aligned}
P(L)
&=P(L\mid D_1)P(D_1)
 +P(L\mid D_2)P(D_2)\\
&=0.02\cdot0.6+0.05\cdot0.4\\
&=0.012+0.020\\
&=0.032.
\end{aligned}
\]

The overall defect rate is 3.2%.

## 8. Bayes' theorem: reversing the conditioning

Sometimes we know outcome A and want to infer backwards which condition is likely to have produced that outcome. Bayes' theorem allows computing \(P(B\mid A)\) from \(P(A\mid B)\):

\[
P(B\mid A)=\frac{P(A\mid B)P(B)}{P(A)},
\]

with \(P(A)>0\). If \(B_1,\ldots,B_n\) is a partition and \(A\) is an observed event:

\[
\boxed{
P(B_j\mid A)
=\frac{P(A\mid B_j)P(B_j)}
{\sum_{i=1}^{n}P(A\mid B_i)P(B_i)}
}.
\]

The numerator is the probability of having both condition \(B_j\) and observing A. The denominator is the probability of A across all possible cases.

### Example: Interpreting a test result

Suppose a disease has a prevalence rate of 1% in a population. A test has:

- Sensitivity 99%: a person with the disease has a 99% probability of testing positive.
- Specificity 95%: a person without the disease has a 95% probability of testing negative.

Let \(D\) be the event that a person has the disease, and \(+\) be the event of a positive test. We have:

\[
P(D)=0.01,\quad P(D^c)=0.99,
\]

\[
P(+\mid D)=0.99,\quad
P(+\mid D^c)=1-0.95=0.05.
\]

First, compute the probability of a positive test:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)+P(+\mid D^c)P(D^c)\\
&=0.99\cdot0.01+0.05\cdot0.99\\
&=0.0099+0.0495\\
&=0.0594.
\end{aligned}
\]

Applying Bayes' theorem:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0.99\cdot0.01}{0.0594}\\
&=\frac{1}{6}\approx0.1667.
\end{aligned}
\]

Thus, in this hypothetical model, the probability that a person actually has the disease given a positive result is about 16.67%. This result is much lower than the 99% sensitivity because the initial prevalence is low and there is still a false positive rate in the disease-free group.

This example illustrates the difference between \(P(+\mid D)\) and \(P(D\mid +)\). Two reversed conditional probabilities cannot be substituted for one another.

## 9. Independence and conditional probability

Two events A and B are called **independent** if knowing that one event occurred does not change the probability of the other event. When \(P(B)>0\), this is equivalent to:

\[
\boxed{P(A\mid B)=P(A)}.
\]

The commonly used symmetric definition is:

\[
\boxed{P(A\cap B)=P(A)P(B)}.
\]

If A and B are independent, we also have \(P(B\mid A)=P(B)\) when \(P(A)>0\).

### Example: Two independent coin tosses

Toss a fair coin twice. Let:

- \(A\): the first toss lands heads.
- \(B\): the second toss lands heads.

The two tosses are independent, so:

\[
P(A)=P(B)=\frac{1}{2},\qquad
P(B\mid A)=\frac{1}{2}.
\]

Therefore:

\[
P(A\cap B)=\frac{1}{2}\cdot\frac{1}{2}
=\frac{1}{4}.
\]

### When events are dependent

In the example of drawing balls without replacement, the probability that the second ball is red after the first ball is red is \(1/2\), whereas the probability that the first ball is red is \(3/5\). Since:

\[
P(B\mid A)=\frac{1}{2}\neq\frac{3}{5}=P(B),
\]

the two events are not independent.

One should not conclude that two events are independent simply because they describe two different times or two different groups of objects. One must verify using the probability formula.

## 10. Conditioning on a probability-0 event

The basic definition:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

applies directly only when \(P(B)>0\). If \(P(B)=0\), the denominator equals 0 so the expression is undefined.

In finite discrete models where every outcome has positive probability, a non-empty event has positive probability. However, in continuous models, a single outcome can have probability 0 even though it can still occur. For instance, for a real number chosen uniformly on the interval \([0,1]\), the probability of obtaining one exact fixed value equals 0.

When it is necessary to condition on a specific continuous value, we usually use probability densities, and conditional probability is constructed via advanced theory. One cannot simply substitute a probability-0 event into the division formula above. That material lies beyond the elementary definition used in this lesson.

## 11. Workflow for solving conditional probability problems

When solving a problem, one can follow this sequence:

1. Identify the experiment, sample space, and relevant events.
2. Clearly identify which event is the known condition, usually denoted to the right of the vertical bar.
3. Find the intersection between the event to compute and the conditioning event.
4. Check whether the probability of the condition is positive.
5. Apply \(P(A\mid B)=P(A\cap B)/P(B)\), or the multiplication rule if the problem asks for the joint probability.
6. If the condition belongs to a partition, consider the law of total probability or Bayes' theorem.
7. Check whether the result lies in \([0,1]\) and properly reflects the condition.

### Table distinguishing the formulas

| Goal | Formula | Meaning |
|---|---|---|
| Probability of A given B | \(P(A\mid B)=P(A\cap B)/P(B)\) | Restrict to condition B |
| Probability of both A and B | \(P(A\cap B)=P(A\mid B)P(B)\) | Multiplication rule |
| Probability of A across cases \(B_i\) | \(P(A)=\sum_iP(A\mid B_i)P(B_i)\) | Law of total probability |
| Probability of B after observing A | \(P(B\mid A)=P(A\mid B)P(B)/P(A)\) | Bayes' theorem |
| A and B are independent | \(P(A\cap B)=P(A)P(B)\) | Information B does not change probability of A |

## 12. Applications in computer science

- **Data classification:** Bayesian classifiers use conditional probability to evaluate the likelihood of a label once features have been observed.
- **Fault detection:** the failure probability of a component can be updated when the supplier, production batch, or prior test results are known.
- **Networks and systems:** the probability that a service fails can be evaluated given that a dependent service has stopped operating.
- **Analysis of randomized algorithms:** the probability that an execution branch is chosen can be computed given that input data belongs to a certain group.
- **Belief updating:** Bayes' theorem combines prior information with observed data to compute posterior probabilities.

In these applications, correctly identifying the conditioning event is crucial. If the wrong denominator is chosen or the reversed conditional probability is misused, the conclusion can be wrong even when the arithmetic is accurate.

## 13. Common mistakes

- **Swapping the two events:** \(P(A\mid B)\) means A is evaluated given B has occurred; not B given A has occurred.
- **Using \(P(A)\) as the denominator:** the right denominator is \(P(B)\), the probability of the condition.
- **Forgetting to take the intersection:** the numerator must be \(P(A\cap B)\), not just \(P(A)\).
- **Assuming conditional probability always equals the unconditional probability:** that holds only in the independent case (with a positive-probability condition).
- **Assuming conditional probability is symmetric:** in general \(P(A\mid B)\) differs from \(P(B\mid A)\).
- **Using Bayes without base-rate probabilities:** \(P(B)\) and the probability of observing A across cases are needed to compute the denominator.
- **Dividing by a conditioning probability of 0:** the basic formula is undefined in this case.
- **Interpreting probability as causal relationship:** knowing B changes the probability of A does not by itself prove B causes A.

## 14. Self-check exercises

**Exercise 1.** Roll a fair die. Let A be the event of rolling a number greater than 4 and B be the event of rolling an even number. Compute \(P(A\mid B)\).

**Answer:** \(A=\{5,6\}\), \(B=\{2,4,6\}\), \(A\cap B=\{6\}\). Therefore:

\[
P(A\mid B)=\frac{1}{3}.
\]

**Exercise 2.** A box has 4 red balls and 3 blue balls. Draw two balls sequentially without replacement. Compute the probability that the second ball is red given that the first ball is blue.

**Answer:** After drawing one blue ball, there remain 4 red balls out of 6 total balls:

\[
P(\text{red on draw 2}\mid\text{blue on draw 1})=\frac{4}{6}=\frac{2}{3}.
\]

**Exercise 3.** Given \(P(A)=0.4\), \(P(B)=0.5\), \(P(A\cap B)=0.2\). Compute \(P(A\mid B)\) and state whether A and B are independent.

**Answer:**

\[
P(A\mid B)=\frac{0.2}{0.5}=0.4.
\]

Because \(P(A\cap B)=0.4\cdot0.5=0.2=P(A)P(B)\), the two events are independent.

**Exercise 4.** A product comes from line 1 with probability 0.7 and line 2 with probability 0.3. The defect rates are 1% and 4%, respectively. Compute the probability that a randomly selected product is defective.

**Answer:**

\[
P(L)=0.01\cdot0.7+0.04\cdot0.3=0.019.
\]

The probability that the product is defective is 1.9%.

**Exercise 5.** Using the data from Exercise 4, if the selected product is defective, what is the probability that it came from line 2?

**Answer:** By Bayes' theorem:

\[
P(D_2\mid L)
=\frac{P(L\mid D_2)P(D_2)}{P(L)}
=\frac{0.04\cdot0.3}{0.019}
\approx0.6316.
\]

The posterior probability is approximately 63.16%.

**Exercise 6.** If \(P(B)=0\), can \(P(A\mid B)\) be computed using the basic formula?

**Answer:** No. The denominator is 0 so the formula is undefined. An advanced conditional probability model is needed if the problem requires conditioning on a probability-0 event.

When using conditional probability, carefully read the known information, determine the remaining relevant outcome space, and put the right conditioning event in the denominator. From this definition, the multiplication rule, law of total probability, and Bayes' theorem can all be constructed consistently.
