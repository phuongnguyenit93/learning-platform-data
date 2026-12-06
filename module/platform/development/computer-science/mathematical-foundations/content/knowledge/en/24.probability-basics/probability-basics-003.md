# Probability axioms and basic corollaries

Probability provides a way to quantify the likelihood of an event occurring. When rolling a fair die, the probability of rolling a 6 is `1/6`; when drawing a card at random from a standard deck, the probability of drawing a heart is `1/4`. For such calculations to be consistent across all models, probability theory is built from a set of common axioms.

The three Kolmogorov axioms stipulate that the probability of an event is non-negative, the probability of the entire sample space equals 1, and the probability of the union of a family of pairwise disjoint events equals the sum of their probabilities. From these three conditions, we derive many familiar rules: the probability of the empty event, complementary events, monotonicity, the addition formula for two events, the union bound, and the sum rule over a partition.

This lesson belongs to the **Probability Fundamentals** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. These axioms and corollaries help model uncertainty in randomized algorithms, testing, simulation, and data analysis. The focus of the lesson is to understand the structure of a probability space, state the axioms accurately, and prove the basic formulas rather than merely memorizing them.

After this lesson, you will be able to:

- Identify the sample space, events, and the family of events permitted to be assigned probabilities.
- State the three Kolmogorov probability axioms.
- Derive the probabilities of the empty event, complementary events, and nested events.
- Apply the addition formula to any two events.
- Use the union bound to bound the probability of multiple events.
- Compute the probability of an event by partitioning the sample space into disjoint cases.
- Recognize the assumptions required before using counting formulas on equally likely outcomes.

## 1. Probability spaces and basic concepts

A probability model consists of three components:

\[
\boxed{(\Omega,\mathcal F,P)}
\]

Where:

- `Ω` is the **sample space**: the set of all possible outcomes of the experiment.
- `𝓕` is the **family of events**: a collection of subsets of Ω to which we assign probabilities. This family contains Ω and is closed under complementation and countable unions; it is called a sigma-algebra.
- `P` is the **probability function**: mapping each event `A∈𝓕` to a real number `P(A)`.

An element `ω∈Ω` is a single outcome. An event A is the set of outcomes that make condition A hold. Event A occurs when the observed outcome belongs to A.

### Example: rolling a die

For a six-sided die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Some events:

- `A={2,4,6}`: rolling an even number.
- `B={5,6}`: rolling a number greater than 4.
- `C={1,3,5}`: rolling an odd number.
- `∅`: no outcomes satisfy the condition.
- `Ω`: all outcomes satisfy the condition.

Since Ω is finite, in this example we can choose `𝓕` to be the set of all subsets of Ω. In models with an infinite sample space, especially continuous models, not every subset necessarily belongs to the family of events; we only assign probabilities to sets in `𝓕`.

### Operations on events

For two events A and B:

- `A∪B`: A occurs or B occurs, possibly both.
- `A∩B`: both A and B occur together.
- `Aᶜ=Ω\A`: A does not occur, called the complement of A.
- `A\B=A∩Bᶜ`: A occurs but B does not.

Two events A and B are **mutually exclusive** (disjoint) if:

\[
A\cap B=\varnothing.
\]

Then they cannot occur together in a single trial of the experiment.

## 2. The three Kolmogorov probability axioms

A function `P:𝓕→ℝ` is a probability function if it satisfies the following three axioms.

### Axiom 1 – Non-negativity

For every event `A∈𝓕`:

\[
\boxed{P(A)\ge0.}
\]

Probability cannot be negative. This axiom does not say that probability is always positive; an event can have probability equal to 0.

### Axiom 2 – Normalization

The probability of the entire sample space equals 1:

\[
\boxed{P(\Omega)=1.}
\]

An experiment is assumed to produce an outcome in Ω, so the event "some outcome in Ω occurs" is certain.

### Axiom 3 – Countable additivity

If `A₁,A₂,...` is a sequence of pairwise disjoint events, meaning:

\[
A_i\cap A_j=\varnothing\quad\text{when }i\ne j,
\]

then:

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(A_i).
}
\]

For a finite family of pairwise disjoint events, the corresponding formula is:

\[
P(A_1\cup\cdots\cup A_n)
=P(A_1)+\cdots+P(A_n).
\]

The disjointness condition is very important. If the events overlap, directly adding their probabilities will count the overlap multiple times.

### Why is the family of events `𝓕` needed?

In finite models, we usually take `𝓕=2^Ω`, meaning every subset of Ω is an event. For infinite sample spaces, restricting which sets are considered events keeps the probability function consistently defined and ensures that necessary operations remain within the domain of P.

## 3. First corollary: probability of the empty event

We have:

\[
\boxed{P(\varnothing)=0.}
\]

### Proof

The two events Ω and ∅ are disjoint, and:

\[
\Omega\cup\varnothing=\Omega.
\]

By the additivity axiom:

\[
P(\Omega\cup\varnothing)=P(\Omega)+P(\varnothing).
\]

By the normalization axiom, the left-hand side and `P(Ω)` both equal 1:

\[
1=1+P(\varnothing).
\]

Hence `P(∅)=0`.

The empty event is the event with no outcomes satisfying it. It cannot occur, so its probability equals 0.

## 4. Second corollary: probability of the complementary event

For event A, the complementary event `Aᶜ` consists of all outcomes not in A. The two events A and `Aᶜ` are disjoint and their union equals Ω:

\[
A\cap A^c=\varnothing,\qquad A\cup A^c=\Omega.
\]

Applying the additivity and normalization axioms:

\[
P(A)+P(A^c)=P(\Omega)=1.
\]

Therefore:

\[
\boxed{P(A^c)=1-P(A).}
\]

### Example

If the probability that a network request fails is `0.03`, the probability that the request does not fail is:

\[
1-0.03=0.97.
\]

The complement rule often helps compute the probability of an event that is hard to count directly. Instead of counting all cases of "at least one error", we can compute "no errors" and subtract from 1.

### Bounds of probability

From non-negativity and the complement formula:

\[
P(A)\ge0,
\]

\[
1-P(A)=P(A^c)\ge0.
\]

Hence:

\[
\boxed{0\le P(A)\le1.}
\]

This is a corollary; no fourth axiom is needed.

## 5. Third corollary: monotonicity

If two events satisfy:

\[
A\subseteq B,
\]

then:

\[
\boxed{P(A)\le P(B).}
\]

In other words, if every outcome that makes A occur also makes B occur, the probability of A cannot exceed the probability of B.

### Proof

Since `A⊆B`, we can write B as a disjoint union:

\[
B=A\cup(B\setminus A).
\]

By finite additivity:

\[
P(B)=P(A)+P(B\setminus A).
\]

The non-negativity axiom gives `P(B\A)≥0`, so:

\[
P(B)\ge P(A).
\]

### Corollary: probability of the difference of nested events

From the equality above:

\[
\boxed{P(B\setminus A)=P(B)-P(A)\quad\text{when }A\subseteq B.}
\]

For example, the probability that a number chosen at random from 1 to 10 belongs to the set of even numbers is `5/10`. The event "choosing 6" lies inside the event "choosing an even number", so the probability of the first event cannot be greater than the probability of the second event.

## 6. Addition formula for any two events

For two events A and B, the general addition formula is:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

We subtract the probability of the intersection because when adding `P(A)+P(B)`, outcomes belonging to both A and B were counted twice.

### Proof by disjoint partitioning

Decompose the union into three pairwise disjoint parts:

\[
A\cup B=(A\setminus B)\cup(A\cap B)\cup(B\setminus A).
\]

By additivity:

\[
\begin{aligned}
P(A\cup B)={}&P(A\setminus B)+P(A\cap B)\\
&+P(B\setminus A).
\end{aligned}
\]

On the other hand:

\[
P(A)=P(A\setminus B)+P(A\cap B),
\]

\[
P(B)=P(B\setminus A)+P(A\cap B).
\]

Adding the last two equalities causes `P(A∩B)` to appear twice. Subtracting the intersection once, we obtain:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

### Mutually exclusive case

If A and B are mutually exclusive, `A∩B=∅` and `P(A∩B)=0`. Then:

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

This is a special case of the general addition formula.

### Example: die

Roll a fair die. Let:

- A be the event of rolling an even number: `{2,4,6}`.
- B be the event of rolling a number greater than 4: `{5,6}`.

We have:

\[
P(A)=\frac36,\qquad P(B)=\frac26,
\]

\[
A\cap B=\{6\},\qquad P(A\cap B)=\frac16.
\]

Therefore:

\[
\begin{aligned}
P(A\cup B)
&=\frac36+\frac26-\frac16\\
&=\frac46=\frac23.
\end{aligned}
\]

Checking directly, `A∪B={2,4,5,6}` has four outcomes out of six equally likely outcomes, which also gives `4/6`.

## 7. Union bound

For a finite or countable family of events `A₁,A₂,...`, we have:

\[
\boxed{
P\left(\bigcup_i A_i\right)
\le\sum_iP(A_i).
}
\]

This is the **union bound**. It gives an upper bound on the probability that at least one event occurs.

### Proof idea

For two events:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\le P(A)+P(B),
\]

because the probability of the intersection is non-negative. Applying this repeatedly to finite unions gives the inequality for any finite number of events. For a countable sequence, set:

\[
D_1=A_1,\qquad
D_i=A_i\setminus\bigcup_{j=1}^{i-1}A_j\quad(i\ge2).
\]

The `Dᵢ` are pairwise disjoint, their union equals the union of the `Aᵢ`, and `Dᵢ⊆Aᵢ`. Therefore:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(D_i)
\le\sum_{i=1}^{\infty}P(A_i).
\]

The events do not need to be independent to use the union bound.

### Example: multiple components that can fail

A system has 4 components. Let `Aᵢ` be the event that component i fails, with:

\[
P(A_1)=0.01,\quad P(A_2)=0.02,
\]

\[
P(A_3)=0.015,\quad P(A_4)=0.005.
\]

The probability that at least one component fails is bounded above by:

\[
P(A_1\cup A_2\cup A_3\cup A_4)
\le0.01+0.02+0.015+0.005=0.05.
\]

Thus the probability of at least one failure does not exceed 5%. This is an upper bound; the actual probability may be smaller because the failure events can overlap.

### Inclusion–exclusion formula for three events

For three events A, B, and C:

\[
\begin{aligned}
P(A\cup B\cup C)={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

When summing the three individual probabilities, pairwise intersections are counted twice. We subtract the three pairwise intersections, but the triple intersection is then removed too many times; therefore we must add `P(A∩B∩C)` back once. This rule is the next step after the addition formula for two events.

## 8. Summing probabilities over a partition

A **partition** of Ω is a family of events `A₁,...,Aₙ` satisfying:

1. The events are pairwise disjoint.
2. Their union equals all of Ω.

Then:

\[
\Omega=A_1\cup\cdots\cup A_n.
\]

By additivity and normalization:

\[
\boxed{P(A_1)+\cdots+P(A_n)=1.}
\]

For a countable partition, the corresponding sum is a probability series and also equals 1.

### Example: grouping die outcomes

Roll a fair die and divide the outcomes into three events:

- `A₁={1,2}`.
- `A₂={3,4}`.
- `A₃={5,6}`.

The three events are disjoint and their union equals Ω. Each event has probability `2/6=1/3`, so:

\[
P(A_1)+P(A_2)+P(A_3)
=\frac13+\frac13+\frac13=1.
\]

### Law of total probability

If B is an event and `A₁,...,Aₙ` is a partition of Ω, then:

\[
B=(B\cap A_1)\cup\cdots\cup(B\cap A_n).
\]

These intersections are pairwise disjoint. Therefore:

\[
\boxed{P(B)=\sum_{i=1}^{n}P(B\cap A_i).}
\]

If conditional probability is defined and `P(Aᵢ)>0`, we can further write:

\[
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i).
\]

This identity is called the law of total probability. It helps split a complex problem into disjoint cases, such as analyzing failures by device type or grouping inputs by size.

## 9. Equally likely model and counting formula

If a finite sample space consists of N elementary outcomes and all outcomes have equal probability, then for event A:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

This is the classical probability formula. It is not a separate axiom; it is derived from the axioms when elementary outcomes are equally likely.

### Example

A box has 5 red balls and 3 blue balls, and one ball is chosen at random. The sample space consists of 8 distinct balls and each ball is chosen with equal probability. The event of choosing a red ball has 5 favorable outcomes:

\[
P(\text{red})=\frac58.
\]

If each color were treated as a single outcome without considering the number of balls, the two colors would not be equally likely. In that case, one cannot use the ratio of favorable colors to total colors to compute the probability of choosing a red ball.

### Conditions to check

Before using `|A|/|Ω|`, confirm that:

- Ω is finite and non-empty.
- Elementary outcomes are modeled exhaustively.
- All elementary outcomes have the same probability.

If outcomes are not equally likely, we must sum the probabilities of individual outcomes in A or use another appropriate probability model.

## 10. De Morgan's identities for events

Operations on events obey set laws. In particular:

\[
\boxed{(A\cup B)^c=A^c\cap B^c,}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Combined with the complement formula, we have:

\[
P((A\cup B)^c)=1-P(A\cup B).
\]

Therefore, if we need the probability of "not A and not B", we can compute:

\[
P(A^c\cap B^c)=1-P(A\cup B).
\]

With multiple events, De Morgan's laws help convert between "at least one event occurs" and "no event occurs". This is often a more convenient way to compute when the complementary event has a simpler structure.

## 11. Comprehensive example: checking for at least one error

A processing operation has two steps. Let A be the event that the first step fails and B be the event that the second step fails. Suppose:

\[
P(A)=0.04,\quad P(B)=0.03,
\]

\[
P(A\cap B)=0.01.
\]

The probability that at least one step fails:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=0.04+0.03-0.01\\
&=0.06.
\end{aligned}
\]

So the probability of at least one error is 6%. The probability that neither step fails is:

\[
P((A\cup B)^c)=1-0.06=0.94.
\]

One cannot compute `P(A∩B)` as `P(A)P(B)` without an independence assumption. The intersection value 0.01 is given separately in the example.

## 12. Common mistakes

- **Treating the three axioms as formulas usable without conditions:** the additivity axiom applies directly only to pairwise disjoint events.
- **Adding probabilities of two overlapping events:** `P(A∩B)` must be subtracted to avoid double counting.
- **Confusing mutual exclusivity with independence:** mutual exclusivity means impossible to occur together; independence is a different probabilistic condition. The two concepts are not synonymous.
- **Assuming probability 0 always means logical impossibility:** in a continuous sample space, a single outcome can have probability 0 while still belonging to Ω.
- **Using `|A|/|Ω|` when outcomes are not equally likely:** this formula requires all elementary outcomes to have the same probability.
- **Forgetting the complement formula:** `P(Aᶜ)=1−P(A)`, not `1/P(A)`.
- **Using monotonicity in the wrong direction:** if `A⊆B` then `P(A)≤P(B)`.
- **Assuming the probabilities of arbitrary events sum to 1:** the sum equals 1 when the events form a partition of Ω.
- **Treating the union bound as an equality:** unions of events can overlap, so the sum of probabilities is usually only an upper bound.
- **Applying the law of total probability with cases that do not cover Ω:** the events must form a partition.
- **Assuming independence on your own to multiply probabilities:** the basic axioms do not imply independence; a separate assumption or proof is required.
- **Confusing intersection and union:** `A∩B` means both occur together; `A∪B` means at least one occurs.

## 13. Process for solving problems using probability axioms

When solving a basic probability problem, follow these steps:

1. **Describe the experiment:** identify what is performed and what outcome is observed.
2. **Construct the sample space Ω:** list or describe all possible outcomes.
3. **Define the events:** translate the problem's conditions into subsets of Ω.
4. **Check the model:** determine whether the events belong to 𝓕 and whether elementary outcomes are equally likely.
5. **Choose an axiom or corollary:** use non-negativity, normalization, additivity, complement, monotonicity, addition formula, or union bound.
6. **Partition if needed:** split Ω into disjoint cases to sum probabilities.
7. **Avoid unstated assumptions:** do not assume two events are independent and do not assume outcomes are equally likely without justification.
8. **Check the result:** probabilities must lie in `[0,1]`; events partitioning Ω must have probabilities summing to 1.

| Problem clue | Appropriate tool |
|---|---|
| "A does not occur" | `P(Aᶜ)=1−P(A)` |
| `A⊆B` | Monotonicity `P(A)≤P(B)` |
| "A or B" | Addition formula for two events |
| A and B are mutually exclusive | Add probabilities directly |
| "At least one of several errors" | Union bound or complement event |
| Divided into mutually exclusive and exhaustive cases | Partition and law of total probability |
| Finite, equally likely elementary outcomes | Ratio of favorable outcomes |

## 14. Self-check exercises

**Exercise 1 – Axioms.** State the three Kolmogorov axioms. Specify the required condition in the countable additivity axiom.

**Exercise 2 – Empty event.** Use the axioms to prove `P(∅)=0`.

**Exercise 3 – Complementary event.** If the probability of a packet being lost is 0.008, what is the probability that the packet is not lost? State the formula used.

**Exercise 4 – Monotonicity.** Suppose `A⊆B`, `P(A)=0.2`, and `P(B)=0.6`. Compute `P(B\A)` and explain why the result is non-negative.

**Exercise 5 – Addition formula.** Given `P(A)=0.4`, `P(B)=0.5`, and `P(A∩B)=0.15`. Compute `P(A∪B)`.

**Exercise 6 – Mutual exclusivity.** Two events A and B are mutually exclusive, with `P(A)=0.25`, `P(B)=0.35`. Compute the probability of their union and explain why subtracting the intersection is unnecessary.

**Exercise 7 – Union bound.** A program has 5 types of errors with respective probabilities `0.01, 0.02, 0.015, 0.005, 0.01`. Use the union bound to bound the probability that at least one type of error occurs.

**Exercise 8 – Partition.** A die is divided into three outcome groups `{1,2}`, `{3,4}`, `{5,6}`. Verify that this is a partition and compute the sum of probabilities of the three events.

**Exercise 9 – Equally likely.** A box contains 4 red balls, 3 blue balls, and 5 white balls. Choose one ball at random. Compute the probability of choosing a blue ball and state why the ratio of element counts can be used.

**Comprehensive exercise:** A system has three services A, B, C. The probabilities that each service encounters an error are `0.02`, `0.03`, `0.04`, respectively; pairwise intersection probabilities are given as `P(A∩B)=0.005`, `P(A∩C)=0.01`, `P(B∩C)=0.008`; and `P(A∩B∩C)=0.002`. Compute the probability that at least one service fails using the inclusion–exclusion principle for three events. Then use the union bound to give an upper bound and compare it with the exact result. Explain why one cannot multiply the three individual probabilities without knowing whether the services are independent.

The Kolmogorov axioms are the foundation of probability: probability is non-negative, the entire sample space has probability 1, and disjoint events are additive. From these follow the probability of the empty event, complementary events, monotonicity, the addition formula, the union bound, and the partition rule. When applying them, clearly identify relationships among events and verify equally likely or independence assumptions instead of assuming them automatically.
