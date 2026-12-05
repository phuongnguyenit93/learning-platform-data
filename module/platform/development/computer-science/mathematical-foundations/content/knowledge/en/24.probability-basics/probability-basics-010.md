# Pairwise vs. mutual independence of events

In a computer system, multiple events can occur within a single operational run: two servers can fail, two packets can be lost, or two random choices can produce specific outcomes. To compute the probability of multiple events occurring together, we need to know whether they probabilistically influence one another. The concept of **independence of events** makes it possible to describe precisely the case where one event occurring does not change the probability of another event.

For two events, we check a single probability product equality. For three or more events, we must distinguish **pairwise independence** from **mutual independence**: checking individual pairs alone is not enough to conclude that the whole group is independent. This distinction is important in probability modeling, randomized algorithm analysis, system reliability, and data processing.

## 1. Independence between two events

Let \(A\) and \(B\) be two events in the same probability space. The two events are called **independent** if:

\[
\boxed{P(A\cap B)=P(A)P(B)}.
\]

Meaning: the probability that both \(A\) and \(B\) occur together equals the product of the individual probabilities of each event.

This is the mathematical definition of independence. One should not rely solely on intuition that two events "seem unrelated"; one must check the model and the probability equality.

### 1.1. Independence and dependence

- If \(P(A\cap B)=P(A)P(B)\), the two events are independent.
- If \(P(A\cap B)\ne P(A)P(B)\), the two events are dependent.

Independence is a symmetric relation:

\[
A\text{ is independent of }B
\iff
B\text{ is independent of }A.
\]

### 1.2. Example: two coin tosses

Toss two fair coins and record them in order:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Assume the four outcomes are equally likely. Let:

- \(A\): the first toss is heads, \(A=\{HH,HT\}\).
- \(B\): the second toss is heads, \(B=\{HH,TH\}\).

We have:

\[
P(A)=\frac24=\frac12,\qquad
P(B)=\frac24=\frac12.
\]

Intersection of the two events:

\[
A\cap B=\{HH\},
\qquad P(A\cap B)=\frac14.
\]

On the other hand:

\[
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Since the two values are equal, \(A\) and \(B\) are independent.

The intuition here is that the outcome of the first toss does not alter the probability of heads on the second toss, under the independent two-toss model.

## 2. Relation to conditional probability

When \(P(B)>0\), the conditional probability of \(A\) given that \(B\) has occurred is defined as:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

If \(A\) and \(B\) are independent:

\[
\begin{aligned}
P(A\mid B)
&=\frac{P(A)P(B)}{P(B)}\\
&=P(A).
\end{aligned}
\]

Therefore, when \(P(B)>0\), two events are independent if and only if:

\[
\boxed{P(A\mid B)=P(A)}.
\]

Similarly, if \(P(A)>0\):

\[
P(B\mid A)=P(B).
\]

In other words, knowing \(B\) occurred does not change the probability of \(A\), and vice versa.

**Note:** the product definition \(P(A\cap B)=P(A)P(B)\) still makes sense when one event has probability 0. In the case \(P(B)=0\), the expression \(P(A\mid B)\) by the formula above is undefined, so the conditional probability equality is not used to define independence.

## 3. Example: two independent trials on two dice

Roll two fair dice independently. Each outcome is an ordered pair:

\[
\Omega=\{(i,j)\mid i,j\in\{1,2,3,4,5,6\}\}.
\]

There are 36 equally likely outcomes.

Let:

- \(A\): the first die shows an even number.
- \(B\): the second die shows a number greater than 4.

We have:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac26=\frac13.
\]

For both events to occur, the first die has 3 even choices and the second die has 2 choices, 5 or 6. There are \(3\cdot2=6\) favorable outcomes:

\[
P(A\cap B)=\frac6{36}=\frac16.
\]

Product of individual probabilities:

\[
P(A)P(B)=\frac12\cdot\frac13=\frac16.
\]

Thus \(A\) and \(B\) are independent.

## 4. Example: two dependent events

Roll only one fair die. Let:

- \(A\): rolling an even number, \(A=\{2,4,6\}\).
- \(B\): rolling a number greater than 3, \(B=\{4,5,6\}\).

Then:

\[
P(A)=\frac12,\qquad P(B)=\frac12.
\]

Intersection:

\[
A\cap B=\{4,6\}
\Rightarrow P(A\cap B)=\frac26=\frac13.
\]

Whereas:

\[
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Because:

\[
\frac13\ne\frac14,
\]

the two events are dependent. Knowing that the outcome is greater than 3 changes the probability that the outcome is even.

## 5. Independence and complementary events

If \(A\) and \(B\) are independent, their complementary events also have corresponding independence relations.

First:

\[
P(A^c)=1-P(A),\qquad P(B^c)=1-P(B).
\]

We have:

\[
\begin{aligned}
P(A^c\cap B)
&=P(B)-P(A\cap B)\\
&=P(B)-P(A)P(B)\\
&=(1-P(A))P(B)\\
&=P(A^c)P(B).
\end{aligned}
\]

Thus \(A^c\) is independent of \(B\). Similarly, \(A\) is independent of \(B^c\).

Finally:

\[
\begin{aligned}
P(A^c\cap B^c)
&=1-P(A\cup B)\\
&=1-P(A)-P(B)+P(A)P(B)\\
&=(1-P(A))(1-P(B))\\
&=P(A^c)P(B^c).
\end{aligned}
\]

Therefore:

\[
\boxed{
A\perp B
\Rightarrow
A^c\perp B,\quad
A\perp B^c,\quad
A^c\perp B^c.
}
\]

The notation \(A\perp B\) here means \(A\) and \(B\) are independent.

## 6. Mutual independence of multiple events

For three events \(A,B,C\), mutual independence requires:

\[
P(A\cap B)=P(A)P(B),
\]

\[
P(A\cap C)=P(A)P(C),
\]

\[
P(B\cap C)=P(B)P(C),
\]

and the additional condition:

\[
\boxed{
P(A\cap B\cap C)=P(A)P(B)P(C).
}
\]

The last condition is essential. Three events are mutually independent when every intersection of a subset of the events has probability equal to the product of the corresponding individual probabilities.

For \(n\) events \(A_1,\ldots,A_n\), they are **mutually independent** if for every non-empty index set \(I\subseteq\{1,\ldots,n\}\):

\[
\boxed{
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
}
\]

Therefore, to test mutual independence of \(n\) events, one must check the intersections of all non-empty subsets, not only pairwise intersections.

### 6.1. Pairwise independence

A family of events \(A_1,\ldots,A_n\) is called **pairwise independent** if every pair of distinct events is independent:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\qquad(i\ne j).
\]

Mutual independence implies pairwise independence, because two-element index sets are part of the subsets that must be checked.

The converse is generally false: a group of events can be pairwise independent yet not mutually independent.

## 7. Example of three events that are pairwise independent but not mutually independent

Consider the sample space consisting of four bit pairs:

\[
\Omega=\{00,01,10,11\},
\]

with each outcome having probability \(1/4\). The two bits can be understood as the outcomes of two independent fair coin tosses.

Define three events:

- \(A\): the first bit equals 1, \(A=\{10,11\}\).
- \(B\): the second bit equals 1, \(B=\{01,11\}\).
- \(C\): the two bits are equal, \(C=\{00,11\}\).

Each event has probability:

\[
P(A)=P(B)=P(C)=\frac12.
\]

### 7.1. Checking pairwise

We have:

\[
A\cap B=\{11\}
\Rightarrow P(A\cap B)=\frac14
=P(A)P(B).
\]

Similarly:

\[
A\cap C=\{11\}
\Rightarrow P(A\cap C)=\frac14
=P(A)P(C),
\]

and:

\[
B\cap C=\{11\}
\Rightarrow P(B\cap C)=\frac14
=P(B)P(C).
\]

Thus all three pairs are independent. The three events are pairwise independent.

### 7.2. Checking the intersection of all three

The intersection of all three is:

\[
A\cap B\cap C=\{11\}.
\]

Therefore:

\[
P(A\cap B\cap C)=\frac14.
\]

But the product of individual probabilities is:

\[
P(A)P(B)P(C)
=\frac12\cdot\frac12\cdot\frac12
=\frac18.
\]

We have:

\[
\frac14\ne\frac18.
\]

Thus the three events are not mutually independent, even though they are pairwise independent.

This example proves that checking all pairs is only sufficient to conclude pairwise independence. To conclude mutual independence, one must also check intersections of three or more events.

## 8. Mutual independence and complementary events

If \(A_1,\ldots,A_n\) are mutually independent, we can replace any number of events with their complements and still obtain a mutually independent family.

For instance, with three mutually independent events:

\[
A_1^c,\ A_2,\ A_3^c
\]

are also mutually independent.

This result is derived by expanding intersections containing complements into differences or unions of the original intersections, and then using probability identities. This property is useful when a problem describes "not occurring" for several events, such as no server failing or no packet being lost.

In particular, if \(A_1,\ldots,A_n\) are mutually independent then:

\[
P\left(\bigcap_{i=1}^{n}A_i^c\right)
=\prod_{i=1}^{n}(1-P(A_i)).
\]

This is the probability that none of the events in the group occur.

## 9. Computing the probability of multiple independent events occurring together

If \(A_1,\ldots,A_n\) are mutually independent:

\[
\boxed{
P(A_1\cap A_2\cap\cdots\cap A_n)
=\prod_{i=1}^{n}P(A_i).
}
\]

For example, suppose three packet transmissions are independent and the probability of losing a packet is \(p=0.02\). The probability that all three packets are lost:

\[
P(L_1\cap L_2\cap L_3)
=0.02^3=0.000008.
\]

The probability that all three packets are received is:

\[
(1-0.02)^3=0.98^3=0.941192.
\]

These multiplications hold only when the independence assumption between transmissions matches the model. If the transmissions share a common cause of failure, such as a shared connection loss, they may be dependent.

## 10. Independence of repeated trials

In the independent Bernoulli trials model, each trial has two outcomes: success or failure. If the probability of success in each trial is \(p\), the probability of failure is \(1-p\).

With \(n\) independent trials:

- The probability of a specific sequence containing \(k\) successes and \(n-k\) failures is:
  \[
  p^k(1-p)^{n-k}.
  \]
- There are \(\binom nk\) ways to choose the positions of the \(k\) successes.
- The probability of having exactly \(k\) successes is:
  \[
  \boxed{
  P(X=k)=\binom nkp^k(1-p)^{n-k}.
  }
  \]

This is the binomial distribution. The formula rests on two assumptions: the trials are independent and the success probability \(p\) remains constant across trials.

## 11. Distinguishing independence and mutual exclusivity

These two concepts are often confused:

- **Mutually exclusive:** two events cannot occur together, \(A\cap B=\varnothing\).
- **Independent:** the probability of the intersection equals the product of the individual probabilities, \(P(A\cap B)=P(A)P(B)\).

If two events are mutually exclusive and both have positive probability, they cannot be independent, because:

\[
P(A\cap B)=0
\]

but:

\[
P(A)P(B)>0.
\]

If one of the two events has probability 0, they can be both mutually exclusive and independent under the product definition.

Example when rolling a die:

- \(A\): rolling an even number.
- \(B\): rolling an odd number.

These two events are mutually exclusive because no outcome is both even and odd. They are not independent because each event has probability \(1/2\), yet their intersection probability is 0 rather than \(1/4\).

## 12. Applications in computer science

### 12.1. System reliability

Suppose a system consists of three components connected in series and operates only if all three components operate. Let \(A_i\) be the event that component \(i\) operates. If the components are independent:

\[
P(\text{system operates})
=P(A_1)P(A_2)P(A_3).
\]

If each component has an operating probability of \(0.99\), the system reliability is:

\[
0.99^3=0.970299.
\]

If components suffer common failures due to a shared power supply or environment, the independence assumption may fail; in that case, the common cause must be modeled.

### 12.2. Randomized algorithms

An algorithm may make multiple random choices. If the choices are independent by design, we can multiply probabilities to compute the likelihood of a specific choice sequence appearing or the probability of a combined event.

For example, if each independent trial has success probability \(p\), the probability that all \(r\) trials succeed is \(p^r\). If the algorithm reuses state or has a dependent random number generator, the model must be checked before applying multiplication.

### 12.3. Sampling and data

When sampling with replacement from a fixed distribution, samples are usually modeled as independent. If sampling without replacement from a finite set, outcomes are usually dependent because each draw changes the remaining set.

For example, selecting two elements from a set of 4 distinct elements:

- With replacement: the second selection still has the same set of choices and can be independent if the selection mechanism is independent.
- Without replacement: the element selected on the first draw is no longer in the set, so the second outcome depends on the first.

### 12.4. Probabilistic testing

If each independent test run has probability \(p\) of detecting a bug, the probability of not detecting the bug after \(n\) runs is:

\[
(1-p)^n.
\]

Therefore, the probability of detecting the bug at least once is:

\[
\boxed{1-(1-p)^n}.
\]

This conclusion relies on the assumption that each run has the same detection probability and is independent. If all runs use the same data or the same faulty state, they may not be independent.

## 13. Process for checking independence

When needing to determine whether two or more events are independent:

1. Clearly identify the sample space and probability model.
2. Write each event as a set of outcomes or a condition.
3. Compute the individual probability of each event.
4. Compute the intersection probabilities under consideration.
5. Compare the intersection probability with the product of individual probabilities.
6. For multiple events, distinguish whether the goal is pairwise independence or mutual independence.
7. Check model assumptions, especially when using independence of repeated trials.

For \(n\) events, checking only pairs allows concluding at most pairwise independence. Intersections of three or more events must not be skipped when the problem requires mutual independence.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming two verbally unrelated events must be independent | Independence is a probabilistic condition, not merely a semantic remark | Check \(P(A\cap B)=P(A)P(B)\) |
| Confusing independence with mutual exclusivity | Mutual exclusivity has empty intersection; independence has intersection equal to product of probabilities | Write out both definitions clearly |
| Checking only pairs and concluding mutual independence | Pairwise independence does not imply mutual independence | Check intersections of all subsets |
| Multiplying probabilities of dependent events | The product formula holds only with corresponding independence | Compute the intersection or use conditional probability |
| Using conditional probability when the condition has probability 0 | Division by \(P(B)\) is undefined | Use the product definition for independence |
| Assuming sampling steps are always independent | Sampling without replacement usually creates dependence | Identify the sampling mechanism |
| Ignoring common failure causes in systems | Components can be affected by a shared factor | Model the dependency or common-cause event |
| Using the binomial formula without checking assumptions | Requires independent trials and constant success probability | Verify both conditions |

## 15. Self-check exercises

**Question 1.** State the definition of independence of two events \(A,B\).

**Question 2.** Two events have \(P(A)=0.4\), \(P(B)=0.5\), and \(P(A\cap B)=0.2\). Are they independent?

**Question 3.** Roll two independent dice. Event \(A\) is the first die showing an even number; \(B\) is the second die showing a number greater than 4. Compute \(P(A\cap B)\) and check independence.

**Question 4.** If \(A,B\) are independent, prove that \(A^c\) and \(B\) are independent.

**Question 5.** State the difference between pairwise independence and mutual independence.

**Question 6.** In the three-bit example in the lesson, why are \(A,B,C\) pairwise independent but not mutually independent?

**Question 7.** Can two mutually exclusive events with positive probabilities be independent? Explain.

**Question 8.** If each independent test run has bug-detection probability \(p=0.1\), what is the probability of detecting the bug at least once after 3 test runs?

### Suggested answers

1. \(A,B\) are independent when \(P(A\cap B)=P(A)P(B)\).
2. Yes, because \(0.2=0.4\cdot0.5\).
3. \(P(A)=1/2\), \(P(B)=1/3\), \(P(A\cap B)=1/6=(1/2)(1/3)\), so they are independent.
4. \(P(A^c\cap B)=P(B)-P(A\cap B)=P(B)(1-P(A))=P(A^c)P(B)\).
5. Pairwise independence checks only all pairs; mutual independence checks intersections of all non-empty subsets.
6. Each pair has intersection probability \(1/4\), equal to the product \(1/2\cdot1/2\); but the intersection of all three has probability \(1/4\), different from the individual product \(1/8\).
7. No. The intersection equals 0 while the product of individual probabilities is positive, so the independence equality does not hold.
8. \(1-(1-0.1)^3=1-0.9^3=0.271\).

## Conclusion

Two events are independent when the probability of their intersection equals the product of their individual probabilities. For multiple events, mutual independence requires the product equality to hold for the intersection of every non-empty subset; pairwise independence checks only pairs and is insufficient to imply mutual independence. Independence allows multiplying probabilities in appropriate models, but assumptions must be verified, especially for sampling without replacement, common-cause failures, and trials sharing state. Properly distinguishing independence, pairwise independence, and mutual exclusivity helps build accurate probability models in computer science.
