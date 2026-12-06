# Union bound and bounding multiple events

In a system with many conditions that can cause failures, we are often interested in the probability that **at least one event occurs**. For example, a data packet can be lost on one of several links, a randomized algorithm can fail on one of several trials, or at least two people in a group can share the same birthday. Computing the exact probability of the union of many events sometimes requires knowing the intersections among them very precisely.

The **union bound** allows bounding the probability that at least one event occurs using only the probabilities of the individual events. The strength of this bound is that it does not require assuming the events are independent. When additional information about intersections or independence is available, tighter formulas can be used.

This lesson belongs to the **Probability Fundamentals** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds the mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Express the event "at least one thing occurs" as the union of events.
- Use the addition formula for two events and identify the double-counted intersection.
- State, prove, and apply the union bound for finitely or countably many events.
- Find a simple lower bound from the probabilities of individual events.
- Use intersection terms to improve bounds via the Bonferroni inequality.
- Compute the exact union probability when events are independent.
- Distinguish pairwise independence from mutual independence.
- Bound failure probabilities in algorithms, networks, and systems with multiple risk conditions.

## 1. Union of multiple events

In a probability space \((\Omega,\mathcal{F},P)\), an **event** is a subset of the sample space \(\Omega\). For events \(A_1,A_2,\ldots,A_n\), their union is:

\[
A_1\cup A_2\cup\cdots\cup A_n.
\]

The union occurs when **at least one** of the events occurs. Therefore:

\[
P(A_1\cup\cdots\cup A_n)
\]

is the probability that at least one event in the list occurs.

Equivalent phrasings:

- At least one request fails.
- One or more links are disrupted.
- At least one trial yields an error.
- One of the alert conditions is triggered.

The complement of the union is that no event occurs:

\[
(A_1\cup\cdots\cup A_n)^c
=A_1^c\cap\cdots\cap A_n^c.
\]

Therefore:

\[
P(A_1\cup\cdots\cup A_n)
=1-P(A_1^c\cap\cdots\cap A_n^c).
\]

The complement formula is especially useful when the "does not occur" events are easier to analyze.

### 1.1. Distinguishing "at least one" and "all"

- "At least one event occurs" corresponds to the **union**.
- "All events occur" corresponds to the **intersection**.
- "No event occurs" corresponds to the **intersection of the complements**.

For example, if \(A_i\) is the event that the \(i\)-th link fails, then:

\[
A_1\cup A_2\cup A_3
\]

describes at least one link failing, whereas:

\[
A_1\cap A_2\cap A_3
\]

describes all three links failing.

One must not confuse union with intersection when translating a verbal description into notation.

## 2. Addition formula for two events

For two events \(A,B\), the addition formula of probability is:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A\cap B).
}
\]

If we only add \(P(A)+P(B)\), the intersection \(A\cap B\) is counted twice: once in \(P(A)\), and once in \(P(B)\). Therefore, the intersection must be subtracted exactly once.

### 2.1. Example

Suppose:

\[
P(A)=0.30,\qquad P(B)=0.40,
\]

and:

\[
P(A\cap B)=0.10.
\]

Then:

\[
P(A\cup B)=0.30+0.40-0.10=0.60.
\]

The probability that at least one of the two events occurs is 0.60.

If the intersection is ignored, we obtain 0.70, which is larger than the exact value because the intersection was counted twice.

### 2.2. Case of two disjoint events

Two events are disjoint if:

\[
A\cap B=\varnothing.
\]

Then \(P(A\cap B)=0\), so:

\[
P(A\cup B)=P(A)+P(B).
\]

Only in the disjoint case can probabilities be added directly without subtracting the intersection.

### 2.3. Union bound for two events

Since \(P(A\cap B)\geq0\), the addition formula implies:

\[
\boxed{P(A\cup B)\leq P(A)+P(B).}
\]

On the other hand, the union contains both \(A\) and \(B\), so:

\[
P(A\cup B)\geq P(A),\qquad
P(A\cup B)\geq P(B).
\]

Combining:

\[
\boxed{
\max(P(A),P(B))
\leq P(A\cup B)
\leq \min(1,P(A)+P(B)).
}
\]

This is the simplest bound for the probability of a union.

## 3. Union bound

For finitely many events \(A_1,\ldots,A_n\), the **union bound** states:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}P(A_i).
}
\]

Since probabilities do not exceed 1, we can also write:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq
\min\left(1,\sum_{i=1}^{n}P(A_i)\right).
}
\]

The union bound does not require the events to be independent, pairwise disjoint, or have equal probabilities. It only requires that they are events in the same probability space.

### 3.1. Proof by partitioning into disjoint parts

Set:

\[
B_1=A_1,
\]

and for \(i\geq2\):

\[
B_i=A_i\setminus\bigcup_{j=1}^{i-1}A_j.
\]

Each \(B_i\) is the part of \(A_i\) that has not appeared in earlier events.

The events \(B_1,\ldots,B_n\) are pairwise disjoint and:

\[
\bigcup_{i=1}^{n}B_i
=
\bigcup_{i=1}^{n}A_i.
\]

Since the \(B_i\) are disjoint:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(B_i).
\]

On the other hand, \(B_i\subseteq A_i\), so:

\[
P(B_i)\leq P(A_i).
\]

Summing the inequalities:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=\sum_{i=1}^{n}P(B_i)
\leq\sum_{i=1}^{n}P(A_i).
\]

This completes the proof.

### 3.2. Proof using indicator variables

For each event \(A_i\), define the indicator variable:

\[
\mathbf{1}_{A_i}=
\begin{cases}
1,&\text{if }A_i\text{ occurs},\\
0,&\text{if }A_i\text{ does not occur}.
\end{cases}
\]

If at least one event occurs, the sum of the indicator variables is at least 1. If no event occurs, the sum equals 0. Therefore, for every outcome in the sample space:

\[
\mathbf{1}_{\cup_i A_i}
\leq
\sum_{i=1}^{n}\mathbf{1}_{A_i}.
\]

Taking expectations on both sides and using linearity of expectation:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=E[\mathbf{1}_{\cup_i A_i}]\\
&\leq E\left[\sum_{i=1}^{n}\mathbf{1}_{A_i}\right]\\
&=\sum_{i=1}^{n}E[\mathbf{1}_{A_i}]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

This proof directly connects the union bound with the indicator variable method commonly used in probabilistic algorithm analysis.

### 3.3. Union bound for countably infinitely many events

For a sequence of events \(A_1,A_2,\ldots\), subadditivity of probability gives:

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\leq
\sum_{i=1}^{\infty}P(A_i).
}
\]

If the sum on the right is finite, this is a bound that can provide useful information. If the sum is greater than or equal to 1, the bound remains true but may be no more informative than the basic limit \(P(\cdot)\leq1\).

Both the finite and countable union bounds do not require independence.

## 4. Simple lower bound on the probability of a union

Since:

\[
A_i\subseteq\bigcup_{j=1}^{n}A_j,
\]

we have:

\[
P(A_i)\leq P\left(\bigcup_{j=1}^{n}A_j\right)
\]

for every \(i\). Hence:

\[
\boxed{
\max_{1\leq i\leq n}P(A_i)
\leq
P\left(\bigcup_{i=1}^{n}A_i\right).
}
\]

Combining this lower bound with the union bound:

\[
\boxed{
\max_i P(A_i)
\leq
P\left(\bigcup_i A_i\right)
\leq
\min\left(1,\sum_iP(A_i)\right).
}
\]

This is an evaluation interval requiring only the probabilities of individual events.

### 4.1. Example

Given three events with probabilities:

\[
P(A_1)=0.10,\quad
P(A_2)=0.25,\quad
P(A_3)=0.15.
\]

Without knowing the intersections, we can still conclude:

\[
0.25
\leq
P(A_1\cup A_2\cup A_3)
\leq0.50.
\]

If a safe upper bound is needed, 0.50 is a valid result. If a lower bound is needed, 0.25 is a valid result.

The exact probability of the union cannot be deduced from only the three individual probabilities, because the events can overlap in many different ways.

## 5. When is the union bound tight?

The union bound becomes an equality if the events are pairwise disjoint:

\[
A_i\cap A_j=\varnothing
\quad\text{for all }i\ne j.
\]

Then:

\[
P\left(\bigcup_iA_i\right)=\sum_iP(A_i).
\]

If events overlap, the sum of individual probabilities can count an outcome multiple times and the bound is usually looser than the actual union probability.

### 5.1. Example of overlapping events

Suppose:

\[
P(A)=0.30,\quad P(B)=0.40,\quad P(A\cap B)=0.25.
\]

Then:

\[
P(A\cup B)=0.30+0.40-0.25=0.45.
\]

The union bound only gives:

\[
P(A\cup B)\leq0.70.
\]

The bound 0.70 is still true, but fairly loose because the two events have a large intersection.

### 5.2. The bound can exceed 1

If the sum of individual probabilities is 1.4, writing the union bound directly yields:

\[
P(\cup_iA_i)\leq1.4.
\]

This is true but unhelpful, because probability inherently does not exceed 1. We should use:

\[
P(\cup_iA_i)\leq\min(1,1.4)=1.
\]

A bound greater than 1 is not a probability; it is simply a true yet weak inequality.

## 6. Improving bounds with intersections: Bonferroni

When the probabilities of pairwise intersections are known, the union bound can be improved.

For finitely many events \(A_1,\ldots,A_n\), the first-order Bonferroni inequality gives:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\geq
\sum_{i=1}^{n}P(A_i)
-
\sum_{1\leq i<j\leq n}P(A_i\cap A_j).
}
\]

Combined with the union bound:

\[
\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
\leq P(\cup_iA_i)
\leq\sum_iP(A_i).
\]

We can take the maximum of the lower bound with 0 since probabilities are non-negative.

### 6.1. Why does this lower bound hold?

For each outcome \(\omega\), let \(r\) be the number of events \(A_i\) that occur at that outcome.

- If \(r=0\), both indicator sides equal 0.
- If \(r\geq1\), the sum of indicators of single events is \(r\).
- The sum of indicators of pairwise intersections is \(\binom r2\).

We have:

\[
\mathbf{1}_{\cup_iA_i}
\geq
\sum_i\mathbf{1}_{A_i}
-
\sum_{i<j}\mathbf{1}_{A_i\cap A_j},
\]

because for \(r\geq1\):

\[
1\geq r-\binom r2.
\]

Taking expectations on both sides yields the Bonferroni inequality.

### 6.2. Example with three events

Suppose:

\[
\begin{aligned}
P(A_1)&=0.30,\\
P(A_2)&=0.40,\\
P(A_3)&=0.20,
\end{aligned}
\]

and:

\[
\begin{aligned}
P(A_1\cap A_2)&=0.10,\\
P(A_1\cap A_3)&=0.05,\\
P(A_2\cap A_3)&=0.08.
\end{aligned}
\]

Union bound:

\[
P(A_1\cup A_2\cup A_3)\leq0.90.
\]

Bonferroni bound:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3)
&\geq0.30+0.40+0.20\\
&\quad-0.10-0.05-0.08\\
&=0.67.
\end{aligned}
\]

Therefore:

\[
0.67\leq P(A_1\cup A_2\cup A_3)\leq0.90.
\]

This interval can be narrower than the interval obtained when knowing only individual probabilities.

### 6.3. Full inclusion–exclusion formula

For three events:

\[
\begin{aligned}
P(A\cup B\cup C)
&=P(A)+P(B)+P(C)\\
&\quad-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&\quad+P(A\cap B\cap C).
\end{aligned}
\]

For \(n\) events, the general formula adds the probabilities of single events, subtracts the sum of pairwise intersections, adds the sum of triple intersections, and continues alternating signs up to the intersection of all \(n\) events.

The full formula gives the exact value but requires extensive information about intersections of subsets of events. Bonferroni uses the first few levels to produce bounds when all intersections are not yet known.

## 7. Case of independent events

The union bound does not require independence. However, if the events are **mutually independent**, we can compute the exact probability of the union via the complement.

If \(A_1,\ldots,A_n\) are mutually independent, their complements \(A_1^c,\ldots,A_n^c\) are also mutually independent. Therefore:

\[
P\left(\bigcap_{i=1}^{n}A_i^c\right)
=
\prod_{i=1}^{n}P(A_i^c)
=
\prod_{i=1}^{n}(1-P(A_i)).
\]

Hence:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
=
1-\prod_{i=1}^{n}(1-P(A_i)).
}
\]

### 7.1. Example

Three sensors operate independently. The probabilities that each sensor reports an error are, respectively:

\[
0.02,\quad0.03,\quad0.04.
\]

The probability that at least one sensor reports an error is:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3)
&=1-(1-0.02)(1-0.03)(1-0.04)\\
&=1-(0.98)(0.97)(0.96)\\
&=1-0.912576\\
&=0.087424.
\end{aligned}
\]

The union bound gives:

\[
P(A_1\cup A_2\cup A_3)
\leq0.02+0.03+0.04=0.09.
\]

The union bound is slightly larger than the exact value, yet does not need the independence assumption.

### 7.2. When event probabilities are equal

If \(n\) events are mutually independent and each event has probability \(p\), then:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=1-(1-p)^n.
\]

The union bound gives:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)\leq\min(1,np).
\]

When \(p\) is small and \(np\) is also small, the expression \(1-(1-p)^n\) is usually close to \(np\). This is why the union bound often gives a good estimate when individual event probabilities are small.

### 7.3. Do not infer independence from pairwise independence

For three or more events, pairwise independence does not necessarily imply mutual independence.

For example, consider two independent fair bits \(X,Y\). Let:

- \(A\): bit \(X=0\).
- \(B\): bit \(Y=0\).
- \(C\): the two bits are equal.

Each event has probability \(1/2\). Each pairwise intersection has probability \(1/4\), so the events are pairwise independent. But:

\[
P(A\cap B\cap C)=\frac14
\]

differs from:

\[
P(A)P(B)P(C)=\frac18.
\]

Therefore the three events are not mutually independent. One cannot use the complement product formula for multiple events merely because pairwise independence was verified.

## 8. Application example: birthday collision probability

Suppose there are \(n\) people, and each person's birthday is independent and uniformly distributed over 365 days, ignoring leap years. We want to bound the probability that at least two people share the same birthday.

For each pair of people \(i,j\), define the event:

\[
A_{ij}=\{\text{persons }i\text{ and }j\text{ share a birthday}\}.
\]

Since two birthdays are independent and uniform:

\[
P(A_{ij})=\frac1{365}.
\]

There are:

\[
\binom n2=\frac{n(n-1)}2
\]

pairs of people. The event that at least one pair shares a birthday is the union of all \(A_{ij}\). Applying the union bound:

\[
\boxed{
P(\text{at least one matching pair})
\leq
\min\left(1,\frac{\binom n2}{365}\right).
}
\]

### 8.1. Example with 20 people

There are:

\[
\binom{20}{2}=190
\]

pairs of people. Therefore:

\[
P(\text{birthday collision})
\leq\frac{190}{365}\approx0.5205.
\]

This bound tells us the probability does not exceed roughly 52.05%. It is not the exact probability, because multiple pairs can belong to the same group of people sharing a birthday and the events \(A_{ij}\) overlap.

### 8.2. Meaning as the number of people grows

The number of pairs grows as \(n(n-1)/2\), so the union bound grows roughly quadratically in the number of people:

\[
P(\text{collision})\leq O\left(\frac{n^2}{365}\right).
\]

When the bound exceeds 1, we only have the trivial bound of 1. This does not mean the true probability exceeds 1; it shows that the union bound is no longer tight enough to give useful information.

## 9. Application example: multiple failure points in an algorithm

Suppose a program executes \(n\) checks. Let \(A_i\) be the event that the \(i\)-th check produces a random error. We are interested in the probability that the program has at least one false detection.

If we know:

\[
P(A_i)\leq\varepsilon_i,
\]

then without needing to assume the checks are independent, the union bound gives:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}\varepsilon_i.
\]

If each check has failure probability at most \(\varepsilon\):

\[
P(\text{at least one error})\leq n\varepsilon.
\]

This is a way of allocating an error budget: to keep the overall error probability at most \(\delta\), we can choose individual bounds \(\varepsilon_i\) such that:

\[
\sum_{i=1}^{n}\varepsilon_i\leq\delta.
\]

For example, with 100 checks and wanting the probability that at least one check fails to be at most 0.01. If each check has failure probability at most \(0.0001\), then:

\[
P(\text{at least one error})
\leq100\cdot0.0001=0.01.
\]

This conclusion remains valid when errors are dependent, provided the individual bounds hold.

## 10. Counting occurring events and connection to expectation

Define the random variable:

\[
N=\sum_{i=1}^{n}\mathbf{1}_{A_i},
\]

which is the number of events in the list that actually occur.

Then:

\[
N\geq1
\]

is equivalent to at least one event occurring. Therefore:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)=P(N\geq1).
\]

Since \(N\) is a non-negative integer:

\[
\mathbf{1}_{\{N\geq1\}}\leq N.
\]

Taking expectations:

\[
P(N\geq1)\leq E[N].
\]

By linearity of expectation:

\[
E[N]
=E\left[\sum_{i=1}^{n}\mathbf{1}_{A_i}\right]
=\sum_{i=1}^{n}P(A_i).
\]

Recovering the union bound:

\[
\boxed{
P(N\geq1)\leq E[N]=\sum_{i=1}^{n}P(A_i).
}
\]

This perspective is useful when the problem makes it easier to compute the expected number of failures than the probability of at least one failure.

### 10.1. Example

A system has 5 alert types. The expected number of alerts triggered in a session is:

\[
E[N]=0.12.
\]

Then:

\[
P(\text{at least one alert})\leq0.12.
\]

We do not need to know whether the alerts are independent or dependent. However, \(E[N]=0.12\) does not mean the probability of an alert is exactly 12%; it only gives an upper bound.

## 11. Bounding conditional probabilities

Sometimes we know a condition \(B\) has occurred and want to bound the probability that at least one event \(A_i\) occurs in that situation.

If \(P(B)>0\), we have:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\mid B\right)
\leq
\sum_{i=1}^{n}P(A_i\mid B).
}
\]

This is precisely the union bound applied in the probability space conditioned on \(B\).

For example, after knowing a server is under high load, we want to bound the probability that at least one service is delayed. If we have bounded each delay probability conditioned on the high-load state, we sum those bounds to obtain a bound for the entire event.

One must not replace \(P(A_i\mid B)\) with \(P(A_i)\) without a reason showing that condition \(B\) does not alter the probabilities.

## 12. Process for choosing how to bound union probabilities

When encountering a problem with multiple events, one can follow this order:

1. **Identify the question.** "At least one" is union; "all" is intersection; "none" is intersection of complements.
2. **Name the events.** Each potential failure or condition under consideration must have its own symbol.
3. **Gather individual probabilities.** Determine \(P(A_i)\) or upper bounds \(\varepsilon_i\).
4. **Use the union bound first.** Compute \(\min(1,\sum_iP(A_i))\); no independence assumption needed.
5. **Look for intersection information.** If \(P(A_i\cap A_j)\) is known, use Bonferroni for a lower bound or inclusion–exclusion when sufficient data is available.
6. **Check mutual independence.** If events are truly mutually independent, the complement product formula can be used for exact computation.
7. **Use expectation if convenient.** Counting occurring events and computing \(E[N]\) can recover the union bound.
8. **Interpret tightness.** Clearly state whether this is an exact value, an upper bound, or a lower bound.
9. **Check the value range.** Probabilities must lie in \([0,1]\); upper bounds greater than 1 should be capped at 1.

## 13. Common mistakes

**Confusing union with intersection.** Union represents at least one event; intersection represents all events occurring simultaneously.

**Summing probabilities and calling it the exact value.** The sum \(\sum_iP(A_i)\) is in general only an upper bound. To get the exact value, one needs intersection information or appropriate assumptions.

**Assuming the union bound requires independence.** The union bound holds even when events are completely dependent.

**Subtracting the intersection twice.** For two events, the right formula is \(P(A)+P(B)-P(A\cap B)\). The intersection was added twice, so it is subtracted only once.

**Assuming events are pairwise disjoint just because they describe different causes.** Two differently named causes can still happen at the same time. One must check the actual intersection.

**Using the complement product formula when knowing only pairwise independence.** For three or more events, pairwise independence does not guarantee mutual independence.

**Not capping the upper bound at 1.** Probabilities cannot exceed 1. Use \(\min(1,\sum_iP(A_i))\) for a tighter bound.

**Treating an upper bound as an exact forecast.** The union bound can be quite loose when many events overlap. Clearly state how much information the bound provides.

**Forgetting the condition in conditional probability.** Once \(B\) is known to have occurred, probabilities \(P(A_i\mid B)\) must be used, not unconditional probabilities automatically.

**Adding probabilities from different models.** Probabilities must be defined on the same probability space and under the same observation conditions.

**Confusing expected number of events with probability of at least one event.** \(E[N]\) can exceed 1 and is the average number of occurrences; \(P(N\geq1)\) never exceeds 1. The union bound only gives \(P(N\geq1)\leq E[N]\).

## 14. Self-check exercises

**Exercise 1 — Interpreting union.** Let \(A_i\) be the event that the \(i\)-th server fails. Write the event "at least one of the four servers fails".

**Exercise 2 — Addition formula.** Given \(P(A)=0.35\), \(P(B)=0.25\), \(P(A\cap B)=0.10\). Compute \(P(A\cup B)\).

**Exercise 3 — Union bound.** Three events have probabilities 0.08, 0.12, and 0.15, respectively. Find an upper bound for the probability that at least one event occurs.

**Exercise 4 — Lower bound.** With the data from Exercise 3, find a simple lower bound for the union probability.

**Exercise 5 — Independence not required.** Why does the union bound still hold when events are dependent?

**Exercise 6 — Disjoint events.** Three pairwise disjoint events have probabilities 0.1, 0.2, and 0.3. Compute the probability of their union.

**Exercise 7 — Bonferroni.** Given three events whose individual probabilities sum to 0.8 and whose pairwise intersection probabilities sum to 0.17. Find the first-order Bonferroni lower bound.

**Exercise 8 — Mutual independence.** Three mutually independent events have probabilities 0.1, 0.2, and 0.3. Compute the probability that at least one event occurs.

**Exercise 9 — Birthdays.** With 10 people, assume birthdays are independent and uniform over 365 days. Use the union bound to bound the probability that at least one pair shares a birthday.

**Exercise 10 — Error budget.** A system has 50 checks. Each check has failure probability at most 0.0002. Find an upper bound on the probability that at least one check fails.

**Exercise 11 — Expected error count.** The expected number of failure events in a session is 0.04. Bound the probability of at least one failure without assuming independence.

**Exercise 12 — Conditional probability.** Given \(P(B)>0\), probabilities \(P(A_1\mid B),P(A_2\mid B)\) do not exceed 0.05 and 0.08, respectively. Find an upper bound on the probability that at least one of the two events occurs given \(B\).

**Suggested answers:**

1. \(A_1\cup A_2\cup A_3\cup A_4\).
2. \(0.35+0.25-0.10=0.50\).
3. \(P(A_1\cup A_2\cup A_3)\leq0.08+0.12+0.15=0.35\).
4. The lower bound is \(\max(0.08,0.12,0.15)=0.15\).
5. The proof of the union bound only uses probability additivity on disjoint parts or indicator variable inequalities; it does not use independence.
6. \(0.1+0.2+0.3=0.6\).
7. The lower bound is \(0.8-0.17=0.63\).
8. \(1-(0.9)(0.8)(0.7)=1-0.504=0.496\).
9. There are \(\binom{10}{2}=45\) pairs, so the probability does not exceed \(45/365\approx0.1233\).
10. Does not exceed \(50\cdot0.0002=0.01\).
11. \(P(N\geq1)\leq E[N]=0.04\).
12. \(P(A_1\cup A_2\mid B)\leq0.05+0.08=0.13\).

## 15. Learning conclusion

The union bound bounds the probability that at least one of many events occurs:

\[
P\left(\bigcup_iA_i\right)\leq\min\left(1,\sum_iP(A_i)\right).
\]

This is a general tool because it requires no independence assumption. A simple lower bound is the largest probability among the individual events. If intersections are known, the addition formula and Bonferroni inequality can improve the bound; if events are mutually independent, the complement formula gives the exact union probability.

In computer science, the union bound helps limit the probability of at least one failure across many trials, disruptions in a network, or alert conditions in a system. When presenting results, clearly distinguish exact values from upper/lower bounds, state independence assumptions, and check whether events can overlap.
