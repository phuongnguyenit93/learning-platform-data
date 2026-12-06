# Bayes' theorem and the effect of base rates

## 1. Why is Bayes' theorem needed?

In many problems, we observe a symptom and want to infer the cause that could have produced that symptom. For example:

- A filter flags spam, and we want to know whether a flagged email is truly spam.
- A test returns a positive result, and we want to evaluate the likelihood that the tested person has the condition under consideration.
- A monitoring system raises an alert, and we want to estimate the likelihood that an incident actually occurred.

A common question is: if event \(A\) has occurred, what is the probability of observing \(B\), i.e., \(P(B\mid A)\)? However, in inference, we often need the reverse direction: after observing \(B\), what is the probability that \(A\) occurred, i.e., \(P(A\mid B)\)?

These two conditional probabilities address two different questions. Bayes' theorem allows converting from the probability of evidence given the cause to the probability of the cause given the observed evidence. When performing this conversion, we must account for the **base rate** (prior probability) of the cause before observing the evidence.

## 2. Conditional probability and Bayes' formula

For two events \(A,B\) with \(P(B)>0\), the conditional probability of \(A\) given \(B\) is

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Similarly, if \(P(A)>0\),

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

From these two expressions, we have

\[
P(A\cap B)=P(B\mid A)P(A)
\]

and

\[
P(A\cap B)=P(A\mid B)P(B).
\]

Setting both sides equal, we obtain **Bayes' theorem**:

\[
\boxed{
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}
}.
\]

Meaning of the components:

- \(P(A)\): the prior probability of \(A\), determined before observing \(B\).
- \(P(B\mid A)\): the likelihood of observing evidence \(B\) if \(A\) is true.
- \(P(B)\): the probability of observing evidence \(B\) across all situations.
- \(P(A\mid B)\): the posterior probability of \(A\) after observing \(B\).

Bayes combines the base rate with how well the evidence matches. Evidence may appear frequently when \(A\) is true, yet if \(A\) is inherently very rare and the evidence also appears often when \(A\) is false, the posterior probability can still be low.

## 3. Base rate and Bayes' formula with multiple hypotheses

Usually, evidence can be explained by multiple mutually exclusive hypotheses. Suppose \(A_1,A_2,\ldots,A_n\) form a partition of the sample space:

- The events are pairwise disjoint.
- Their union is the entire sample space.
- \(P(B)>0\).

By the law of total probability:

\[
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i).
\]

Substituting into Bayes' formula, we have

\[
\boxed{
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}
{\sum_{i=1}^{n}P(B\mid A_i)P(A_i)}
}.
\]

The denominator is the total probability of producing evidence \(B\) from all hypotheses. Therefore, one cannot consider only the likelihood of \(B\) appearing when one hypothesis is true; one must compare it against the likelihood of \(B\) appearing in the remaining cases.

**Base rate** is the prior probability of a hypothesis before receiving evidence. If a failure occurs in only 1 out of 10,000 transactions, then the base rate of the failure is \(0.0001\). Even if a signal has a high capability of detecting failures, the huge number of non-failure cases can still generate many false alerts.

## 4. Classic example: high-sensitivity test yet low probability of disease after a positive result

Suppose a population has 10,000 people and the parameters of a hypothetical test are as follows:

- The proportion of people with condition \(D\) in the population is \(1\%\).
- Sensitivity is \(99\%\): if a person has \(D\), the probability of a positive result is \(99\%\).
- Specificity is \(95\%\): if a person does not have \(D\), the probability of a negative result is \(95\%\).

We need to compute the probability that a person truly has \(D\) when the test result is positive, i.e., \(P(D\mid +)\).

### 4.1. Converting rates to counts

Out of 10,000 people:

| Actual group | Number of people | Positive | Negative |
|---|---:|---:|---:|
| Has \(D\) | 100 | 99 | 1 |
| Does not have \(D\) | 9,900 | 495 | 9,405 |
| Total | 10,000 | 594 | 9,406 |

Among the 100 people with \(D\), the test correctly detects 99 people. Among the 9,900 people without \(D\), the false positive rate is \(1-0.95=5\%\), so there are \(9,900\times0.05=495\) false positive results.

In total, \(99+495=594\) people receive a positive result. Only 99 of them truly have \(D\).

### 4.2. Applying Bayes' theorem

We have:

\[
P(D)=0.01,\quad
P(+\mid D)=0.99,\quad
P(+\mid \neg D)=0.05.
\]

By total probability:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)\\
&\quad+P(+\mid\neg D)P(\neg D)\\
&=0.99\cdot0.01+0.05\cdot0.99\\
&=0.0594.
\end{aligned}
\]

Therefore:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0.99\cdot0.01}{0.0594}\\
&=\frac{99}{594}\\
&=\frac16\approx16.67\%.
\end{aligned}
\]

A positive result does not mean the probability of having \(D\) is \(99\%\). The \(99\%\) figure is the sensitivity \(P(+\mid D)\), whereas what needs to be found is the posterior probability \(P(D\mid+)\).

### 4.3. Why does the base rate have a strong impact?

In the example above, the group without \(D\) is 99 times larger than the group with \(D\). Only 5% of this large group receives a false positive result, yet the number of false positives (495) is still much larger than the number of true positives (99).

If we keep sensitivity at \(99\%\) but raise specificity to \(99.9\%\), the false positive rate drops to just \(0.1\%\). Then:

\[
P(D\mid+)
=
\frac{0.99\cdot0.01}
{0.99\cdot0.01+0.001\cdot0.99}
\approx90.91\%.
\]

A small change in the false positive rate produces a large change in the posterior probability. This is especially important when the event to be detected is very rare.

## 5. Sensitivity, specificity, and predictive values

In the testing example, we must distinguish four quantities:

| Quantity | Formula | Meaning |
|---|---|---|
| Sensitivity | \(P(+\mid D)\) | Positive rate within the group that truly has \(D\) |
| Specificity | \(P(-\mid\neg D)\) | Negative rate within the group that does not have \(D\) |
| False positive rate | \(P(+\mid\neg D)=1-\text{specificity}\) | Proportion of people without \(D\) who receive a positive result |
| Positive predictive value | \(P(D\mid+)\) | Proportion having \(D\) within the group receiving a positive result |

Sensitivity and specificity are computed when actual status is known. Positive predictive value is computed when the test result is known. They cannot be interchanged.

Similarly, the **negative predictive value** is \(P(\neg D\mid-)\), the probability of not having \(D\) when receiving a negative result. By Bayes' theorem:

\[
P(\neg D\mid-)
=
\frac{P(-\mid\neg D)P(\neg D)}
{P(-\mid D)P(D)+P(-\mid\neg D)P(\neg D)}.
\]

Both positive and negative predictive values depend on the base rate of the tested population.

## 6. Likelihood ratio and updating probability with evidence

Another way to view Bayes' theorem is by comparing the **likelihood ratio**. Given evidence \(B\) and hypothesis \(A\), if the relevant probabilities are in the valid range, the likelihood ratio of \(B\) is

\[
LR(B)=\frac{P(B\mid A)}{P(B\mid\neg A)}.
\]

- If \(LR(B)>1\), evidence \(B\) supports \(A\) more than \(\neg A\).
- If \(LR(B)<1\), evidence \(B\) supports \(\neg A\) more than \(A\).
- If \(LR(B)=1\), the evidence is equally likely to appear under both hypotheses and does not change the ratio between them.

The odds form of Bayes' theorem is

\[
\boxed{
\frac{P(A\mid B)}{P(\neg A\mid B)}
=
\frac{P(A)}{P(\neg A)}
\cdot
\frac{P(B\mid A)}{P(B\mid\neg A)}
}.
\]

Where:

- **Prior odds** is \(P(A)/P(\neg A)\).
- **Likelihood ratio** indicates which hypothesis the evidence favors.
- **Posterior odds** is the odds after updating with the evidence.

With the testing example above:

\[
LR(+)=\frac{0.99}{0.05}=19.8.
\]

The prior odds is \(0.01/0.99=1/99\). Therefore:

\[
\text{Posterior odds}
=\frac1{99}\cdot19.8
=0.2
=\frac15.
\]

Odds of \(1:5\) correspond to probability \(1/(1+5)=1/6\), matching the \(16.67\%\) result computed earlier.

### 6.1. Updating with multiple pieces of evidence

If there are pieces of evidence \(B_1,B_2,\ldots,B_m\), we can update the odds sequentially. In the case where the pieces of evidence are **conditionally independent given the hypothesis** (and also conditionally independent under the opposite hypothesis), the combined likelihood ratio equals the product:

\[
LR(B_1,\ldots,B_m)
=\prod_{i=1}^{m}
\frac{P(B_i\mid A)}{P(B_i\mid\neg A)}.
\]

Therefore,

\[
\text{Posterior odds}
=
\text{Prior odds}\times
\prod_{i=1}^{m}LR(B_i).
\]

One must not multiply likelihood ratios if pieces of evidence depend on each other without modeling that dependence. For example, two alerts generated from the same sensor and the same underlying signal are usually not two independent pieces of evidence.

## 7. Effect of base rates in computer applications

Bayes' theorem is not only used in diagnostic test examples. It also helps interpret results of many classification and rare-event detection systems.

### 7.1. Spam detection

Suppose in a set of emails, only \(2\%\) of emails are spam. A filter has:

\[
P(\text{flagged}\mid\text{spam})=0.95
\]

and

\[
P(\text{flagged}\mid\text{not spam})=0.02.
\]

The probability that a flagged email is truly spam equals

\[
\begin{aligned}
P(\text{spam}\mid\text{flagged})
&=\frac{0.95\cdot0.02}
{0.95\cdot0.02+0.02\cdot0.98}\\
&=\frac{0.019}{0.0386}\\
&\approx49.22\%.
\end{aligned}
\]

Even though the filter detects 95% of spam, only about half of the flagged emails in this hypothetical population are actually spam. The reason is that normal emails outnumber spam significantly.

### 7.2. Rare fault detection in systems

Suppose a monitoring system encounters a critical failure in only \(0.1\%\) of run sessions. An alert has \(99\%\) sensitivity and a \(1\%\) false alarm rate. The probability of a failure when seeing an alert is

\[
\begin{aligned}
P(\text{error}\mid\text{alert})
&=\frac{0.99\cdot0.001}
{0.99\cdot0.001+0.01\cdot0.999}\\
&=\frac{0.00099}{0.01098}\\
&\approx9.02\%.
\end{aligned}
\]

A system with high sensitivity can still produce mostly false alerts when incidents are very rare. Therefore, when evaluating a monitoring system, one should not report sensitivity alone; both the false alarm rate and the base incident rate must be examined.

## 8. Workflow for solving Bayes problems

When encountering a problem of inferring from evidence, one can follow these steps:

1. **Identify the hypothesis:** name the event to be inferred, such as \(D\) for "has failure".
2. **Identify the evidence:** clearly state the observed event, such as \(B\) for "system raises alert".
3. **Find the base rates:** determine \(P(D)\) and \(P(\neg D)\) before observing the evidence.
4. **Find the conditional likelihoods:** determine \(P(B\mid D)\) and \(P(B\mid\neg D)\).
5. **Compute the evidence probability:** use the law of total probability.
6. **Apply Bayes:** compute \(P(D\mid B)\).
7. **Check the meaning:** the posterior probability must lie in \([0,1]\), and conditional probabilities in both directions must be clearly distinguished.

For problems with multiple hypotheses, ensure the hypotheses form a partition or add any missing cases. If hypotheses are not mutually exclusive, the law of total probability in partition form cannot be used directly without adjusting the model.

## 9. Common reasoning mistakes

- **Reversing conditional probabilities:** \(P(B\mid A)\) does not in general equal \(P(A\mid B)\). Sensitivity is not positive predictive value.
- **Ignoring the base rate:** looking only at accuracy or detection rate without accounting for how common the event is.
- **Confusing specificity with false positive rate:** the false positive rate equals \(1-\text{specificity}\).
- **Counting only true positives:** false positives must also be included in the denominator when computing \(P(A\mid B)\).
- **Treating pieces of evidence as independent:** probabilities or likelihood ratios must not be multiplied without an appropriate independence assumption.
- **Using a base rate from the wrong population:** the base rate must match the group of subjects and context under consideration. A model evaluated on a balanced dataset can yield different predictive values when deployed in a population with a very low event rate.

## 10. Self-check exercises

**Exercise 1.** An error occurs in \(2\%\) of requests. A detector has \(90\%\) sensitivity and a \(5\%\) false positive rate. Compute the probability that a request truly has an error when the detector reports an error.

**Exercise 2.** A spam filter correctly flags \(98\%\) of spam and mistakenly flags \(1\%\) of normal emails. If \(5\%\) of emails are spam, compute the probability that a flagged email is truly spam.

**Exercise 3.** Explain why increasing specificity can dramatically increase positive predictive value when the target event is rare.

**Exercise 4.** A piece of evidence has \(P(B\mid A)=0.8\) and \(P(B\mid\neg A)=0.2\). Compute the likelihood ratio of the evidence and explain its meaning.

**Exercise 5.** Two alerts are generated from the same sensor and both depend on one measurement signal. Why should we not automatically multiply the two likelihood ratios as if the two alerts were independent?

**Check answers:**

- Exercise 1:

\[
P(A\mid+)=
\frac{0.90\cdot0.02}
{0.90\cdot0.02+0.05\cdot0.98}
=\frac{0.018}{0.067}
\approx26.87\%.
\]

- Exercise 2:

\[
P(\text{spam}\mid\text{flagged})
=
\frac{0.98\cdot0.05}
{0.98\cdot0.05+0.01\cdot0.95}
\approx83.76\%.
\]

- Exercise 3: When an event is rare, the number of cases without the event is very large. Reducing the false positive rate substantially decreases the number of false alarms, thereby increasing the proportion of true positive cases among total positive results.
- Exercise 4: \(LR(B)=0.8/0.2=4\). Evidence \(B\) is 4 times more likely to appear under \(A\) than under \(\neg A\), so it increases the odds of \(A\) by a factor of 4.
- Exercise 5: The two alerts may carry overlapping information because they depend on the same signal. In that case, the joint probability must be computed conditionally according to the dependency structure; multiplying the two individual likelihood ratios would double-count the evidence.

Bayes' theorem converts the probability of evidence under a hypothesis into the probability of the hypothesis after observing the evidence. The base rate determines the starting point of the inference; combining it with the reliability and false-alarm rate of the evidence helps properly evaluate outcomes in probability, classification, and rare-event detection problems.
