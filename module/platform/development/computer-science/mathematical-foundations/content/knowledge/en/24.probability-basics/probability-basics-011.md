# Independence vs. mutual exclusivity

## 1. Two concepts answering two different questions

In probability, two events can relate to each other in many ways. Two concepts are often easily confused:

- **Independence**: the occurrence of one event does not change the probability that the other event occurs.
- **Mutual exclusivity**: two events cannot occur together in a single trial of the experiment.

Independence speaks to the degree of probabilistic influence between events. Mutual exclusivity speaks to their ability to occur simultaneously. These two ideas are different: two independent events can still occur together; two mutually exclusive events with positive probabilities are usually not independent.

Properly distinguishing these two concepts helps build accurate probability models, compute probabilities of multiple events, analyze experiments, and assess risks in systems.

## 2. Events and intersection probability

A random experiment has a sample space \(\Omega\), consisting of all possible outcomes. An **event** is a subset of \(\Omega\). Event \(A\) occurs when the outcome of the experiment belongs to \(A\).

For two events \(A,B\):

- \(A\cap B\) is the event that both \(A\) and \(B\) occur together.
- \(A\cup B\) is the event that at least one of the two events occurs.
- \(A^c\) is the event that \(A\) does not occur.
- \(P(A)\) is the probability of \(A\).

The quantity \(P(A\cap B)\) is especially important when distinguishing independence and mutual exclusivity. It indicates the probability that two events occur together.

## 3. Mutually exclusive events

### 3.1. Definition

Two events \(A\) and \(B\) are called **mutually exclusive** if they cannot occur simultaneously:

\[
A\cap B=\varnothing.
\]

Because no outcome belongs to both events, we have

\[
\boxed{P(A\cap B)=0.}
\]

For example, when rolling a six-sided die:

- \(A\): rolling an even number, \(A=\{2,4,6\}\).
- \(B\): rolling an odd number, \(B=\{1,3,5\}\).

A single roll cannot yield a result that is both even and odd. Therefore \(A\cap B=\varnothing\); the two events are mutually exclusive.

### 3.2. Addition rule for two mutually exclusive events

For any two events, the general addition rule is

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

If \(A,B\) are mutually exclusive then \(P(A\cap B)=0\), so the formula simplifies to

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

In the die example, the probability of rolling an even number is \(3/6=1/2\), and the probability of rolling an odd number is also \(1/2\). The two events are mutually exclusive and their union is the entire sample space:

\[
P(A\cup B)=\frac12+\frac12=1.
\]

### 3.3. Multiple mutually exclusive events

A family of events \(A_1,A_2,\ldots,A_n\) is called **pairwise mutually exclusive** if

\[
A_i\cap A_j=\varnothing\quad\text{for all }i\ne j.
\]

Then, the probability of their union equals the sum of their probabilities:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(A_i).
\]

For example, the individual outcomes \(\{1\},\{2\},\ldots,\{6\}\) when rolling a die are six pairwise mutually exclusive events. They partition the sample space, so their probabilities sum to 1.

## 4. Independent events

### 4.1. Definition via intersection probability

Two events \(A\) and \(B\) are called **independent** if

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

If \(A\) is known to have occurred, the probability of \(B\) remains equal to the initial probability of \(B\), provided \(P(A)>0\). This is the interpretation using conditional probability:

\[
P(B\mid A)=P(B).
\]

Similarly, if \(P(B)>0\), we have \(P(A\mid B)=P(A)\). The intersection formula is the general definition, still usable even when an event has probability 0.

### 4.2. Example: tossing a coin twice

Toss a fair coin twice. The sample space is

\[
\Omega=\{HH,HT,TH,TT\},
\]

where \(H\) is heads and \(T\) is tails. The four outcomes have equal probability.

Let:

- \(A\): the first toss is heads, \(A=\{HH,HT\}\).
- \(B\): the second toss is heads, \(B=\{HH,TH\}\).

We have

\[
P(A)=\frac12,\qquad P(B)=\frac12.
\]

Both events occur together when the outcome is \(HH\), so

\[
P(A\cap B)=\frac14
=\frac12\cdot\frac12=P(A)P(B).
\]

Therefore \(A\) and \(B\) are independent. They are not mutually exclusive because \(HH\) belongs to both events.

### 4.3. Example of independence within a single trial

Independence does not require the two events to come from two different trials. Consider a fair die with \(\Omega=\{1,2,3,4,5,6\}\), and set

\[
A=\{1,2,3\},\qquad B=\{1,2,4,5\}.
\]

Then

\[
P(A)=\frac36=\frac12,\qquad
P(B)=\frac46=\frac23.
\]

The intersection of the two events is \(A\cap B=\{1,2\}\), therefore

\[
P(A\cap B)=\frac26=\frac13
=\frac12\cdot\frac23.
\]

The two events are independent even though they are defined from the same roll. They are also not mutually exclusive because they share two common outcomes.

## 5. Why does mutual exclusivity generally not mean independence?

If \(A\) and \(B\) are mutually exclusive then

\[
P(A\cap B)=0.
\]

If they are simultaneously independent then we must have

\[
P(A\cap B)=P(A)P(B).
\]

Combining the two conditions:

\[
P(A)P(B)=0.
\]

Since probabilities are non-negative, this can only happen when \(P(A)=0\) or \(P(B)=0\).

Therefore:

- If two events are mutually exclusive and both have positive probability, they are **not independent**.
- If one of the two events has probability 0, they can be both mutually exclusive and independent according to the probability definition.

The die example from earlier: the events of rolling an even number and rolling an odd number are mutually exclusive, each having probability \(1/2\). If they were independent, their intersection probability would have to be \(1/4\), whereas the actual intersection probability is 0. Hence they are not independent.

This is the key point to remember: knowing that an event is mutually exclusive with another tells us that the other event does not occur when the first occurs. For two events with positive probability, this information changes the conditional probability and makes them dependent.

## 6. Comparison table

| Criterion | Independence | Mutual exclusivity |
|---|---|---|
| Meaning | One event occurring does not change the probability of the other | Two events cannot occur together |
| Condition | \(P(A\cap B)=P(A)P(B)\) | \(A\cap B=\varnothing\), so \(P(A\cap B)=0\) |
| Intersection probability | Can be positive | Equals 0 |
| Can occur together? | Yes, if intersection probability is positive | No |
| Typical relationship when both probabilities are positive | Can be independent | Not independent |
| Addition rule | Use the general formula | \(P(A\cup B)=P(A)+P(B)\) |

A quick check is to look at the intersection probability:

- If \(P(A\cap B)=0\), the two events cannot occur together (in standard discrete models).
- If \(P(A\cap B)=P(A)P(B)\), the two events are independent.
- If \(P(A\cap B)\) differs from both values above, they are neither independent nor mutually exclusive.

## 7. Properties derived from independence

If \(A\) and \(B\) are independent, several related statements also hold:

### 7.1. Their complements remain independent

From \(P(A\cap B)=P(A)P(B)\), we deduce

\[
P(A^c\cap B)
=P(B)-P(A\cap B)
=P(B)(1-P(A))
=P(A^c)P(B).
\]

Hence \(A^c\) and \(B\) are independent. Similar reasoning applies to \(A\) and \(B^c\), as well as \(A^c\) and \(B^c\).

Therefore, if \(A,B\) are independent, the four corresponding pairs of events

\[
(A,B),\quad(A^c,B),\quad(A,B^c),\quad(A^c,B^c)
\]

are all independent.

### 7.2. Probability of the union

For two independent events, substituting \(P(A\cap B)=P(A)P(B)\) into the addition rule gives:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A)P(B)
}.
\]

One must not directly add \(P(A)+P(B)\) unless the two events are mutually exclusive. For two independent events with positive probabilities, the intersection generally must be subtracted to avoid double counting.

### 7.3. Independence and conditional probability

If \(P(B)>0\), by the definition of conditional probability:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Therefore

\[
P(A\mid B)=P(A)
\quad\Longleftrightarrow\quad
P(A\cap B)=P(A)P(B).
\]

This is the verbal check for independence: after knowing \(B\) has occurred, does the probability of \(A\) stay the same?

## 8. Pairwise independence and mutual independence

When there are three or more events, one must distinguish **pairwise independence** from **mutual independence**.

Three events \(A,B,C\) are pairwise independent if every pair is independent:

\[
\begin{aligned}
P(A\cap B)&=P(A)P(B),\\
P(A\cap C)&=P(A)P(C),\\
P(B\cap C)&=P(B)P(C).
\end{aligned}
\]

They are mutually independent if, in addition to the three conditions above, we also have

\[
P(A\cap B\cap C)=P(A)P(B)P(C).
\]

With more events, mutual independence requires the product equality to hold for every non-empty subset of the family of events, not just for every pair.

### Example: pairwise independent but not mutually independent

Toss a fair coin twice, with sample space \(\{HH,HT,TH,TT\}\). Let:

- \(A\): the first toss is heads, \(A=\{HH,HT\}\).
- \(B\): the second toss is heads, \(B=\{HH,TH\}\).
- \(C\): both tosses show the same face, \(C=\{HH,TT\}\).

Each event has probability \(1/2\). The intersection of every pair is \(\{HH\}\), so

\[
P(A\cap B)=P(A\cap C)=P(B\cap C)=\frac14.
\]

The products of the probabilities of each pair also equal \(1/2\cdot1/2=1/4\). Therefore, the three events are pairwise independent.

However,

\[
P(A\cap B\cap C)=\frac14
\]

whereas

\[
P(A)P(B)P(C)=\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

The two values differ, so the three events are not mutually independent. This example shows that checking pairs is not enough when there are three or more events.

## 9. Modeling applications

### 9.1. Repeated trials

When tossing a coin many times, if the tosses do not affect each other and the coin keeps the same distribution, events describing outcomes of different tosses are usually modeled as independent. Then the probability of a specific outcome sequence equals the product of the probabilities of each trial.

For instance, the probability that three consecutive tosses all land heads with a fair coin is

\[
\left(\frac12\right)^3=\frac18.
\]

### 9.2. System reliability

Suppose two components can fail, with events \(F_1,F_2\) indicating each component failing. If the two failures are assumed independent, the probability that both fail together is

\[
P(F_1\cap F_2)=P(F_1)P(F_2).
\]

This assumption is useful when components have separate failure mechanisms. If they both depend on power supply, temperature, or a shared service, failures can be dependent; multiplying the two individual probabilities will yield an incorrect result.

### 9.3. Mutually exclusive states

In a single program run, the states "terminated successfully" and "terminated with error" are usually mutually exclusive if the system has exactly one termination state. Then the probability that the program terminates in one of the two states equals the sum of the two probabilities.

Conversely, two conditions such as "the request comes from an authenticated user" and "the request is sent during business hours" can both be true at the same time. They cannot be treated as mutually exclusive. To know whether they are independent, one must specify the probability distribution or check the intersection probability.

## 10. Process for determining independence or mutual exclusivity

When encountering two events \(A,B\), follow this sequence:

1. Identify the sample space and accurately describe \(A,B\).
2. Find the intersection \(A\cap B\): if there are no common outcomes, the two events are mutually exclusive.
3. Compute \(P(A)\), \(P(B)\), and \(P(A\cap B)\).
4. Compare \(P(A\cap B)\) with \(P(A)P(B)\): if equal, they are independent; if different, they are dependent.
5. If needed, use conditional probability \(P(A\mid B)\) to interpret whether knowing \(B\) occurred changes the probability of \(A\).
6. For three or more events, check intersections of all subsets if needing to conclude mutual independence.

One should not conclude independence just because two events describe two different activities, or conclude mutual exclusivity just because two events have contrasting names. One must rely on the sample space and the actual probabilities of the model.

## 11. Self-check exercises

**Exercise 1.** Roll a die. \(A\) is the event of rolling an even number, \(B\) is the event of rolling an odd number. Are the two events independent or mutually exclusive?

We have \(A\cap B=\varnothing\), so they are mutually exclusive. On the other hand, \(P(A)=P(B)=1/2\), so the product of probabilities equals \(1/4\), while the intersection probability equals 0. Therefore they are not independent.

**Exercise 2.** Toss a fair coin twice. \(A\) is the first toss being heads, \(B\) is the second toss being heads. Are the two events independent?

We have \(P(A)=P(B)=1/2\) and \(P(A\cap B)=1/4\). Since \(1/4=(1/2)(1/2)\), the two events are independent. They are not mutually exclusive because outcome \(HH\) makes both occur together.

**Exercise 3.** Two mutually exclusive events have probabilities 0.3 and 0.4, respectively. Are they independent?

Because they are mutually exclusive, their intersection probability equals 0. If they were independent, the intersection probability would have to be \(0.3\cdot0.4=0.12\). The two values are not equal, so they are not independent.

**Exercise 4.** Two independent events have probabilities 0.2 and 0.5, respectively. Compute the probability that at least one event occurs.

Applying the union formula for two independent events:

\[
P(A\cup B)=0.2+0.5-(0.2)(0.5)=0.6.
\]

**Exercise 5.** Are three pairwise independent events guaranteed to be mutually independent?

No. For example, the three events \(A,B,C\) constructed from two coin tosses in Section 8 are pairwise independent, yet the probability of the intersection of all three equals \(1/4\), which differs from the product of probabilities \(1/8\). One must also check the intersection of all three, and for more events, every subset.

These exercises test three core operations: finding the intersection, comparing the intersection probability with the product of probabilities, and distinguishing pairwise independence from mutual independence.
