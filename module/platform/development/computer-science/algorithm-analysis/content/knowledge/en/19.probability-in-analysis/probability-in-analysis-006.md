# Independence, pairwise independence, and dependence among choices

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Probability in Analysis** chapter. Many randomized algorithms perform a sequence of choices: choosing a pivot, sampling, hashing keys, choosing a bucket, or deciding the next branch. To compute the probability of a sequence of outcomes occurring, we need to know whether the choices are independent of one another.

Three concepts must be distinguished:

- **Mutual independence:** every combination of events or values of variables obeys the product of marginal probabilities.
- **Pairwise independence:** every pair of variables is independent, yet groups of three or more variables can still be dependent.
- **Dependence:** knowing the outcome of one choice changes the probability distribution of another choice.

Mutual independence implies pairwise independence, but the converse is false. This distinction is important when analyzing variance, joint probabilities, and concentration bounds. Some calculations, such as the expectation of a sum, do not require independence; others, such as multiplying probabilities of multiple events or applying standard Chernoff bounds directly, require stronger assumptions.

## 1. Modeling random choices

A randomized algorithm can be viewed as a process generating choices:

\[
X_1,X_2,\ldots,X_n
\]

Each \(X_i\) can represent a decision or outcome, for example:

- The pivot index chosen at step i.
- The bucket to which key i is mapped.
- The element drawn in the i-th sample.
- A random bit used to decide a branch.
- The success/failure outcome of a trial.

Probabilistic analysis must specify the outcome space, the selection rule, and the relationship between draws. Saying only “each choice is random” is not enough to conclude they are independent.

### 1.1. Marginal probability and joint probability

For two random variables X and Y, the marginal distribution of X is:

\[
P(X=x)=\sum_yP(X=x,Y=y)
\]

Similarly for Y. The joint distribution \(P(X=x,Y=y)\) describes the probability that two values appear simultaneously.

Knowing the two marginal distributions is not enough to determine the joint distribution. Many different dependence structures can share the same marginal distributions.

### 1.2. Example of two draws

A program chooses a number from the set {1, 2, 3} and then chooses another number. There are at least two models:

- Sampling with replacement: after the first draw, the element is returned to the set before the second draw.
- Sampling without replacement: the chosen element is removed from the set before the second draw.

In the with-replacement model, if each draw is uniform and uses an independent random source, the two draws are independent. In the without-replacement model, the second outcome depends on the first outcome.

Both are random processes, yet they have different joint distributions and lead to different probabilities.

## 2. Independence of events and random variables

Two events A and B are independent if:

\[
\boxed{P(A\cap B)=P(A)P(B)}
\]

If the probability of A is 0 or 1, the formula should be understood via the definition of probability; one should not interpret it by dividing by zero probability.

An equivalent formulation when \(P(B)>0\) is:

\[
P(A\mid B)=P(A)
\]

Knowing that B occurred does not change the probability of A.

### 2.1. Independence of multiple events

Events \(A_1,\ldots,A_n\) are mutually independent if for every nonempty subset of indices S:

\[
P\left(\bigcap_{i\in S}A_i\right)
=\prod_{i\in S}P(A_i)
\]

The condition must hold for every subset, not only for all n events together and not only for individual pairs.

Pairwise independence requires only:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\]

for every pair with i distinct from j. This is a weaker condition.

### 2.2. Independence of random variables

Two random variables X and Y are independent if for all appropriate value sets:

\[
P(X\in S,Y\in T)=P(X\in S)P(Y\in T)
\]

In the discrete case, this can be written as:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

Variables \(X_1,\ldots,X_n\) are mutually independent if the joint distribution factors into the product of the marginal distributions:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=\prod_{i=1}^{n}P(X_i=x_i)
\]

for every tuple of possible values.

### 2.3. Pairwise independence of variables

Variables are pairwise independent if every pair \((X_i,X_j)\) is independent. That does not force the joint distribution of the entire tuple of variables to factor into a product.

Therefore:

\[
\text{Mutual independence}\Rightarrow
\text{Pairwise independence}
\]

but there is no reverse implication.

## 3. Classic example: pairwise independent but not mutually independent

Flip two fair, independent coins. Let A and B be the two outcome bits, with 0 representing tails and 1 representing heads. Define a third bit:

\[
C=A\oplus B
\]

where \(\oplus\) is the XOR operation: the result equals 1 when the two bits differ.

Four outcomes can occur with equal probability:

| A | B | C = A XOR B | Probability |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1/4 |
| 0 | 1 | 1 | 1/4 |
| 1 | 0 | 1 | 1/4 |
| 1 | 1 | 0 | 1/4 |

Each variable A, B, C is a fair bit:

\[
P(A=0)=P(A=1)=\frac12
\]

and similarly for B, C.

### 3.1. Checking pairwise independence

Consider the pair A, B. The two bits are generated from two independent coins, so A and B are independent.

Consider the pair A, C. From the table, the value pairs (A,C) are:

\[
(0,0),(0,1),(1,1),(1,0)
\]

each with probability 1/4. Therefore:

\[
P(A=a,C=c)=\frac14
=P(A=a)P(C=c)
\]

for all a,c in {0,1}. Thus A and C are independent.

Similarly, B and C are independent. Hence, the three variables are pairwise independent.

### 3.2. Checking mutual independence

If A, B, C were mutually independent, the probability of tuple (0,0,0) would have to be:

\[
P(A=0)P(B=0)P(C=0)
=\frac12\cdot\frac12\cdot\frac12
=\frac18
\]

But from the table:

\[
P(A=0,B=0,C=0)=\frac14
\]

The two values differ. Therefore A, B, C are not mutually independent.

Another view: there is always a deterministic relation:

\[
C=A\oplus B
\]

Once A and B are known, the value of C is completely determined. The three variables have joint dependence even though every pair is independent.

### 3.3. Implications for algorithm analysis

If a proof only checks that every pair of choices is independent, it is not enough to invoke a result that requires all choices to be mutually independent.

Conversely, some results require only pairwise independence. For example, when computing the variance of a sum of indicator variables, zero pairwise covariance is sufficient to cancel the cross terms.

Therefore, when using a probability theorem, one must read the exact assumption of the theorem: mutual independence, pairwise independence, uncorrelatedness, or a controlled form of dependence.

## 4. Sampling with replacement and without replacement

An easy way to see dependence arise in algorithms is sampling from a finite set.

Suppose a set has three elements {1, 2, 3}; we draw twice, and each draw chooses uniformly among the currently available elements.

### 4.1. With replacement

After the first draw, the element is returned to the set. Each draw has probability 1/3 for each element, and the first outcome does not affect the next:

\[
P(X_1=a,X_2=b)=\frac13\cdot\frac13=\frac19
\]

for all a,b in the set.

The probability of choosing the same element twice is:

\[
P(X_1=X_2)=3\cdot\frac19=\frac13
\]

### 4.2. Without replacement

After the first draw, the element is removed from the set. If the first draw chooses 1, the second draw can only choose 2 or 3:

\[
P(X_2=1\mid X_1=1)=0
\]

whereas the marginal probability of the second draw is still 1/3 by symmetry. Since:

\[
P(X_1=1,X_2=1)=0
\neq\frac13\cdot\frac13
\]

the two draws are not independent.

The probability of choosing the same element twice equals 0.

### 4.3. Negative dependence in sampling without replacement

When an element is chosen on the first turn, it can no longer appear on a later turn. Choosing an element reduces the chance of choosing that same element again. This is a form of negative dependence.

Dependence does not necessarily make an algorithm worse. Sampling without replacement can be the right choice when a sample without duplicates is needed. What matters is that the analysis model accurately reflects the sampling rule.

### 4.4. Sampling in algorithms

Examples:

- Randomly choosing a pivot and excluding the pivot from the two recursive regions.
- Sampling a subset of elements to estimate statistics.
- Choosing edges or vertices in a randomized algorithm.
- Assigning tasks to workers without assigning duplicate resources.

If an earlier choice changes the remaining set of options, the steps can be dependent. Conditional probability must be used instead of multiplying marginal probabilities as if they were independent.

## 5. Conditional independence

Two events A and B are conditionally independent given C if, knowing that C occurred and \(P(C)>0\):

\[
P(A\cap B\mid C)
=P(A\mid C)P(B\mid C)
\]

Conditional independence differs from unconditional independence. Two variables may be dependent when C is unknown yet become independent once C is fixed; or they may be unconditionally independent yet become dependent when conditioning on another event.

### 5.1. Why must we distinguish them?

An adaptive algorithm often makes its next choice based on observed history. Once the current state is known, the next choice may have a simple distribution; however, if the state is ignored, choices across multiple steps can be dependent.

For example, a procedure selects a branch based on the outcome of the previous step. Conditioning on the reached state allows describing the probability of the next step clearly. Yet one cannot automatically treat the unconditional sequence of choices as independent.

### 5.2. Conditional probability in chain analysis

The multiplication rule always holds:

\[
P(A_1\cap\cdots\cap A_n)
=P(A_1)\prod_{i=2}^{n}
P(A_i\mid A_1\cap\cdots\cap A_{i-1})
\]

This formula does not require independence. If the events are mutually independent, every conditional probability in the product equals the marginal probability:

\[
P(A_i\mid A_1,\ldots,A_{i-1})=P(A_i)
\]

Then the product simplifies to:

\[
P(A_1\cap\cdots\cap A_n)=\prod_iP(A_i)
\]

This is the exact way to see how the independence assumption simplifies chain probabilities.

### 5.3. Adaptive algorithms

In an adaptive algorithm, the decision at step i may depend on data observed in earlier steps. Instead of claiming the decisions are independent, describe:

- The state before step i.
- The choice distribution conditioned on the state.
- The state update rule.
- The transition probability from one state to another.

A Markov model is one example: the next state depends on the current state according to a transition rule, not necessarily on the entire history once the current state is known. The Markov condition is an assumption about dependence, not a claim that states over time are independent.

## 6. Dependence among choices in algorithms

When analyzing randomized algorithms, a source of dependence often comes from an earlier choice changing the data or choice set for a later step.

### 6.1. Choosing pivots and partitioning data

In randomized Quicksort, a pivot is chosen from the current segment. After partitioning, the two subsegments contain the remaining elements and are disjoint. The sizes, contents, and pivots that can be chosen in later calls depend on earlier pivots.

We can model the next pivot choice as uniform conditioned on the current subsegment. However, one should not automatically conclude that pivot values across the entire recursion tree are independent identically distributed variables over the initial set.

A standard Quicksort proof usually analyzes the probability that a pair of keys is compared or uses random priority orderings. That approach avoids having to assume inaccurately that all observed pivots are independent.

### 6.2. Hashing keys

If each key is assigned a bucket by a random hash function, we need to know the properties of the hash family:

- A hash function with uniform distribution for each key only describes the marginal distribution.
- A universal hash family usually guarantees the collision probability for each pair of keys.
- A pairwise independent family guarantees the hash values of every pair of keys are independent under the appropriate definition.
- Mutual independence of all hash values is a stronger condition.

To compute the expected number of colliding pairs, pairwise collision probabilities can suffice. To control the tail of the distribution, maximum bucket size, or multiple simultaneous events, stronger dependence assumptions must be examined.

### 6.3. Parallel task distribution

If tasks are assigned randomly to workers, the completion times of individual workers can be dependent because they share the total number of tasks or resources. For example, when assigning each task to one of the workers, the task counts across workers are not mutually independent because the total number of tasks is fixed.

The expected number of tasks per worker can still be computed using indicator variables and linearity. However, the probability that a worker is overloaded or that multiple workers are simultaneously overloaded depends on the joint structure of the assignment.

### 6.4. Sampling and deduplication

An algorithm that picks an element and removes that element from the candidate set creates dependent steps. If the algorithm samples with replacement, steps can be independent when the random source is called independently. One must state accurately whether elements are replaced or not.

## 7. Consequences for expectation, variance, and concentration bounds

The degree of independence required depends on the quantity to be computed.

### 7.1. Expectation of a sum does not need independence

For variables with finite expectations:

\[
\mathbb E\left[\sum_iX_i\right]
=\sum_i\mathbb E[X_i]
\]

The formula holds even when variables are dependent. If X_i is the indicator for event A_i:

\[
\mathbb E\left[\sum_iI_{A_i}\right]
=\sum_iP(A_i)
\]

Therefore, to compute the expected number of collisions, used slots, or comparisons, only the marginal probabilities of individual events may be needed.

### 7.2. Variance needs pairwise information

For two variables:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

Where:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]
\]

If X and Y are independent, the covariance equals 0. Pairwise independence of a set of variables ensures every covariance between distinct pairs equals 0. Thus:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
\]

if the variables have finite variances and are pairwise independent.

Mutual independence is a sufficient condition, but not necessary for this variance equality; pairwise uncorrelatedness is also sufficient.

### 7.3. Pairwise independence does not guarantee strong tail bounds

The XOR example in Section 3 gives three indicator variables that are pairwise independent but not mutually independent. The sum S = A+B+C takes only the values:

- S = 0 with probability 1/4.
- S = 2 with probability 3/4.

If three bits are mutually independent Bernoulli variables, the sum follows a binomial distribution and the probability of S = 0 is only 1/8. The two models have the same expectation and variance, yet the probabilities in certain tail regions differ.

Therefore, knowing the expectation and variance or having pairwise independence may not be enough to apply a standard Chernoff bound. One must check the exact assumptions of the concentration theorem being used.

### 7.4. Some tools and assumptions

| Tool | Main assumption | Needs independence? |
|---|---|---|
| Linearity of expectation | Finite expectations exist | No |
| Union bound | Arbitrary events | No |
| Multiplying event probabilities | Events are mutually independent (or equivalent proven condition) | Yes, in simple product form |
| Adding variances | Cross covariances equal 0 | Requires pairwise uncorrelatedness |
| Markov | Non-negative variable, finite expectation | No |
| Chebyshev | Finite variance | Does not require independence, but requires computing variance correctly |
| Standard Chernoff for Bernoulli sums | Usually requires independent variables | Yes, unless using variants for structured dependence |

One should not memorize a theorem while ignoring its assumptions. A bound valid under mutual independence can be false if only pairwise independence is known.

## 8. Example: analyzing event counts with the right level of independence

### 8.1. Expected number of colliding pairs

There are n keys hashed into m buckets. For each pair i,j, set \(I_{ij}=1\) if the two keys are in the same bucket.

If the collision probability of each pair is 1/m:

\[
\mathbb E[I_{ij}]=\frac1m
\]

Total number of colliding pairs:

\[
C=\sum_{i<j}I_{ij}
\]

It follows that:

\[
\mathbb E[C]=\binom n2\frac1m
\]

To obtain this expectation result, we do not need all pair indicators to be mutually independent. We only need the marginal collision probability of each pair to equal 1/m.

### 8.2. Variance of the number of colliding pairs

If we want to compute the variance:

\[
\operatorname{Var}(C)
=\sum_{i<j}\operatorname{Var}(I_{ij})
+2\sum_{(i,j)<(k,l)}
\operatorname{Cov}(I_{ij},I_{kl})
\]

We must examine whether pairs of indicators share a key and to what extent hash values are independent. We cannot drop all covariances merely because each key has a uniform bucket distribution.

### 8.3. Probability of no collisions

If n keys are assigned independently and uniformly to m buckets with replacement, the probability of no collisions (when n ≤ m) is:

\[
P(\text{no collision})
=\frac{m}{m}\cdot\frac{m-1}{m}\cdots
\frac{m-n+1}{m}
\]

\[
=\prod_{i=0}^{n-1}\left(1-\frac{i}{m}\right)
\]

This multiplication relies on conditional probability: after i keys have landed in distinct buckets, m−i unused buckets remain. One must not wrongly write it as a product of independent marginal probabilities; the events “key i does not collide with previous keys” depend on each other.

### 8.4. Distinguishing two questions

- The expected number of colliding pairs can be computed by summing the pairwise collision probabilities.
- The probability of no collisions requires analyzing a conditional chain or the joint distribution.

The two questions are related yet require different information about dependence.

## 9. How to model dependence in proofs

When choices are not independent, there are several approaches.

### 9.1. Using conditional probability

Write the probability of the next step given the prior history:

\[
P(X_i=x\mid X_1=x_1,\ldots,X_{i-1}=x_{i-1})
\]

Then use the multiplication rule or total probability. This is natural for adaptive algorithms.

### 9.2. Conditioning on state

If the current state summarizes sufficient relevant information, compute the probability of the next step conditioned on the state. This technique is commonly used in analyzing Markov processes, random walks, and step-by-step randomized algorithms.

### 9.3. Using indicator variables

If the goal is the expected number of occurring events, write the sum using indicators and add marginal probabilities. This approach often avoids describing a complex joint distribution.

### 9.4. Computing covariances when variance is needed

For a sum of indicator variables, compute the variance as the sum of individual variances plus the covariances. Identify which pairs of events can be dependent; many pairs may be independent or uncorrelated by problem structure.

### 9.5. Using theorems for structured dependence

Some concentration bounds apply to negatively dependent variables, martingale differences, or conditional processes. One should not replace an independence assumption with a vague remark that “the variables are nearly independent”. State the exact condition and corresponding theorem.

## 10. Checking independence assumptions in algorithm design

Before using a probability formula, ask these questions:

1. Does each choice use a fresh source of randomness or reuse an old outcome?
2. Does the choice set change after each step?
3. Are chosen elements replaced?
4. Does the algorithm adapt based on previously observed outcomes?
5. Do two events both depend on a hidden variable or a shared random source?
6. Is only pairwise independence needed or does the theorem require mutual independence?
7. Can independence be proven by analyzing the joint distribution?
8. If not independent, can conditional probability, covariance, or a martingale be used?

### 10.1. A short proof checklist

- Define the variables or events precisely.
- State the outcome space and random generation rule.
- Compute the marginal distributions.
- Compute the necessary joint distribution or conditional probabilities.
- Check the product equality for every pair or every subset as required.
- Select a theorem matching the level of independence proven.
- Separate expectation conclusions from high-probability conclusions.

## 11. Common mistakes

**Equating pairwise independence with mutual independence.** Three XOR variables show that every pair can be independent while the whole tuple is dependent.

**Multiplying marginal probabilities of without-replacement sampling steps.** After each draw, the remaining set changes; conditional probability must be used.

**Assuming random choices are automatically independent.** One choice can change the state and choice set of the next step.

**Using an independence assumption to compute the expectation of a sum.** Linearity does not need independence; adding unnecessary assumptions can complicate the proof or break the model.

**Using pairwise independence for a theorem requiring mutual independence.** Check the assumptions of Chernoff or the specific concentration theorem.

**Omitting covariance in variance.** Covariance terms may be dropped only after proving uncorrelatedness or pairwise independence.

**Confusing conditional independence with unconditional independence.** Two variables may be independent given the state yet dependent unconditionally, or vice versa.

**Inferring that uncorrelatedness means independence.** Independence implies uncorrelatedness when moments exist, but the converse is false in general.

**Modeling pivots in recursion as independent samples over the entire array.** The set of elements in later calls already depends on earlier partitions.

**Not stating the random generation mechanism.** “Random hash”, “uniform choice”, or “sampling” require stating the distribution, replacement, and relationship across calls.

**Inferring a high-probability guarantee from expectation.** Expectation does not by itself control the distribution tail; variance or an appropriate concentration theorem is needed.

## 12. Self-check exercises

**Exercise 1.** State the definition of independence of two events A and B.

**Exercise 2.** Does mutual independence imply pairwise independence? Does the converse hold?

**Exercise 3.** Let A, B be two fair independent bits and C = A XOR B. List the four possible tuples of (A,B,C).

**Exercise 4.** In the XOR example, why are A and C pairwise independent while A, B, C are not mutually independent?

**Exercise 5.** Two draws are sampled uniformly from {1,2,3}. Compare the probability that both draws yield 1 in the with-replacement and without-replacement models.

**Exercise 6.** Write the probability multiplication rule for three events A, B, C using conditional probability.

**Exercise 7.** Why does linearity of expectation not need independence, whereas the variance of a sum includes covariance?

**Exercise 8.** Is pairwise independence sufficient to compute the variance of a sum as the sum of variances? State the moment condition needed.

**Exercise 9.** Why is pairwise independence not enough to apply all standard forms of Chernoff bounds?

**Exercise 10.** In a hash table, why can pairwise collision probabilities be enough to compute the expected number of colliding pairs yet not enough to describe the largest bucket?

**Exercise 11.** In an adaptive algorithm, why must the probability of the next choice usually be written conditioned on history or state?

**Exercise 12.** An algorithm chooses an element and removes it from the candidate set. Are the draws independent? Explain.

### Suggested answers

1. \(P(A\cap B)=P(A)P(B)\).
2. Yes. The converse does not hold; for example, three bits A, B, C with C=A XOR B are pairwise independent but not mutually independent.
3. 000, 011, 101, and 110, each tuple with probability 1/4.
4. Every pair of values has probability 1/4, yet \(P(A=0,B=0,C=0)=1/4\), which differs from the product of marginal probabilities 1/8.
5. With replacement: probability is 1/9. Without replacement: probability is 0.
6. \(P(A\cap B\cap C)=P(A)P(B\mid A)P(C\mid A\cap B)\), provided the conditional probabilities are well-defined.
7. Expectation distributes over addition; variance also depends on covariance between components.
8. Yes, if the variables have finite variances and are pairwise independent, because the covariance of every pair is 0.
9. Standard Chernoff bounds usually require mutual independence or stronger structured dependence conditions. Pairwise independence does not adequately control the tail distribution.
10. Expected number of pairs only needs adding pairwise probabilities. The largest bucket depends simultaneously on many keys and the joint distribution of collisions.
11. Because prior choices alter the state or candidate set, so the distribution of the next choice can change.
12. Typically not independent: the chosen element is no longer in the set, changing the distribution of later draws.

## Conclusion

Mutual independence and pairwise independence are two different assumptions. Mutual independence implies pairwise independence, yet the XOR example shows that pairwise independent variables can still form a dependent tuple. In algorithms, sampling without replacement, adaptive choices, recursive partitioning, and resource allocation can all create dependence across steps.

Determine the choice-generation mechanism accurately before multiplying probabilities or using concentration theorems. Linearity of expectation does not require independence; variance requires examining covariance; standard Chernoff bounds usually require mutual independence or a structured dependence assumption. When independence does not hold, use conditional probability, indicator variables, and state models to keep proofs accurate.
