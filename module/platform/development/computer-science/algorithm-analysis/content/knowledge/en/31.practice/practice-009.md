# Pinpointing the source of randomness in an expected-value analysis

An expected-value analysis is meaningful only when we explicitly state which quantity is treated as random and what its probability distribution is. In algorithm analysis, randomness can come from the input data, from random choices inside the algorithm, or from the execution environment. These three sources describe three different models. Failing to distinguish them can lead to proving a result valid for random inputs while presenting it as if it held for all inputs of a randomized algorithm.

For instance, linear search on an array where the key's position is chosen uniformly at random has \((n+1)/2\) expected comparisons. The algorithm never flips a coin; randomness lies in the input's key position. Conversely, randomized-pivot quicksort can be analyzed on any fixed array; randomness lies in the pivot choices made by the algorithm. A program running slowly due to CPU scheduling or fluctuating network latency involves the environment, which does not automatically become an expected-value analysis of the algorithm.

This lesson establishes how to declare the source of randomness using probability spaces, random variables, and distributions. We will distinguish expectation over inputs from expectation over an algorithm's random bits, use conditional expectation for step-by-step analysis, and then practice on linear search, randomized quicksort, and universal hashing. Finally, we build a verification checklist to avoid omitting assumptions on independence, adversaries, and random number generation.

## 1. Learning objectives

After this lesson, you can:

- Explicitly state the source of randomness in an expected-value analysis.
- Distinguish random inputs, internal random choices, and environmental variance.
- Model input X and random tape R using probability spaces.
- Write expected running time on a fixed input vs. expectation over an input distribution.
- Distinguish worst-case expected running time from average running time over inputs.
- Use the law of total expectation and conditional expectation to analyze algorithms.
- Analyze the comparison count of linear search when key position is random.
- Prove the expected comparison bound of quicksort with random pivot selection.
- Analyze collision probability of a universal hash family.
- Identify independence assumptions and adversary models.
- Distinguish Las Vegas and Monte Carlo algorithms in how randomness is used.
- Document the randomness source and assumptions needed for others to reproduce the analysis.

## 2. Three places randomness can arise

### 2.1. Randomness in input data

Input X is drawn from a distribution D. The algorithm itself may be completely deterministic: the same input always yields the same execution path.

Expected running time is then:

\[
\mathbb{E}_{X\sim D}[T(X)].
\]

Only X is sampled randomly according to D. The algorithm's choice space need not contain any random bits.

Examples:

- A permutation chosen uniformly among all n! permutations.
- Position of the target element chosen uniformly in the array.
- Keys generated independently from a given distribution.
- Graphs drawn from a random graph model such as G(n,p).

The expected result depends directly on distribution D. Changing the input distribution can change the expected result even though the algorithm code stays identical.

### 2.2. Randomness in the algorithm

A randomized algorithm may draw bits or sample internally to decide the next step. Denote by R the entire random tape or sequence of random choices used by the algorithm.

For a fixed input x, running time is a random variable in R:

\[
\mathbb{E}_{R}[T(x,R)].
\]

This is the key analysis pattern for randomized algorithms: hold the input fixed and take expectation over the algorithm's internal choices.

Examples:

- Quicksort selecting pivots randomly.
- Algorithms taking random samples before processing.
- Algorithms verifying a witness by sampling random positions.
- Hashing algorithms selecting a function from a hash family at initialization.
- Las Vegas algorithms making random steps while always returning the correct answer.

A strong result typically takes the form: for every fixed input x, the expectation over R of running time does not exceed a given bound.

### 2.3. Randomness from the execution environment

Measured machine time can vary due to:

- Operating system CPU scheduling.
- Background tasks.
- Network latency.
- Warm or cold caches.
- Memory contention.
- Server load.
- Storage device noise.

We can denote environmental factors by E and write measured time as \(T(X,R,E)\). However, if the goal is algorithm analysis, do not silently inject E into the probability model.

Take expectation over E only when the question actually concerns system performance under a specific load or scheduling model. If proving quicksort's comparison count, OS latency is not a source of randomness needed for that proof.

### 2.4. Comparison table

| Source of randomness | Sampled variable | Can algorithm be deterministic? | Example |
|---|---|---|---|
| Input | X from D | Yes | Search with uniform key position |
| Internal to algorithm | R from bit/choice distribution | No | Randomized-pivot quicksort |
| Environment | E from operational model | Yes or no | Network latency, CPU scheduling |
| Combined | (X,R), possibly plus E | Depends on model | Random input and random pivot |

One cannot conclude an algorithm has good expected time on all inputs merely because it runs fast on random inputs. Nor can one conclude a randomized algorithm has good expected time on every individual input solely from an experiment over diverse inputs.

## 3. Probability models for algorithm analysis

### 3.1. Probability space

A probability model is described by the triple:

\[
(\Omega,\mathcal{F},\Pr),
\]

where:

- \(\Omega\) is the set of all possible outcomes.
- \(\mathcal{F}\) is the collection of events considered.
- \(\Pr\) assigns probabilities to events.

In discrete algorithm analysis, we can usually describe \(\Omega\) directly and use probabilities over finite choices.

For example, if an algorithm flips a fair coin three times, \(\Omega\) consists of eight equally likely bit strings.

### 3.2. Random variables

A random variable is a function assigning a numerical value to each outcome in the probability space.

Examples:

- \(C\): number of comparisons.
- \(T\): running time in the step-count model.
- \(M\): number of collisions in a hash table.
- \(K\): number of samples taken by the algorithm.
- \(S\): size of memory in use.

The expectation of a discrete random variable C is:

\[
\mathbb{E}[C]
=
\sum_{c}c\Pr[C=c].
\]

We must specify the distribution of C by specifying which source of randomness generates it.

### 3.3. Subscripted expectation notation

To avoid ambiguity, subscript the source of expectation:

\[
\mathbb{E}_{X\sim D}[T(X)]
\]

is expectation over input X.

\[
\mathbb{E}_{R}[T(x,R)]
\]

is expectation over internal randomness R for fixed x.

If both input and algorithm are random:

\[
\mathbb{E}_{X\sim D,R}[T(X,R)].
\]

Subscripted notation immediately tells readers which model is in use.

### 3.4. Nested expectation

If X and R are independent, we can write:

\[
\mathbb{E}_{X,R}[T(X,R)]
=
\mathbb{E}_{X}
\left[
\mathbb{E}_{R}[T(X,R)\mid X]
\right].
\]

Meaning: first fix input X and take expectation over the algorithm; then average that result over the input distribution.

If X and R are not independent, the law of conditional expectation still applies, yet the joint distribution must be modeled accurately. Do not assume independence if input generation and algorithm seeds are coupled.

## 4. Three statements commonly confused

### 4.1. Average over random inputs

For deterministic algorithm A and input \(X\sim D\):

\[
\mathbb{E}_{X\sim D}[T_A(X)]\le f(n).
\]

This statement says average time under distribution D is bounded by f(n).

It does not guarantee every input takes at most f(n) time. Some inputs can be very expensive yet rare under D.

### 4.2. Expectation of a randomized algorithm per input

For randomized algorithm A and fixed input x:

\[
\mathbb{E}_{R}[T_A(x,R)]\le f(|x|).
\]

If the inequality holds for all x, this is a worst-case-input expected-time guarantee over internal randomness.

We can take the maximum over x:

\[
\max_{|x|=n}
\mathbb{E}_{R}[T_A(x,R)].
\]

This is worst-case expected running time over inputs.

### 4.3. Joint expectation over input and algorithm

If the input is also drawn from D and the algorithm also uses R:

\[
\mathbb{E}_{X\sim D,R}[T_A(X,R)].
\]

This is an average over both sources. It can be much smaller than the worst-case guarantee over inputs.

### 4.4. Why cannot max and expectation be swapped?

The two expressions:

\[
\max_x \mathbb{E}_R[T(x,R)]
\]

and:

\[
\mathbb{E}_R[\max_x T(x,R)]
\]

are not necessarily equal.

The first lets each input have its own time distribution and takes expectation; the second picks the worst input after seeing the random outcome R. Those are two different order-of-choice models.

Likewise, averaging over an input distribution D cannot substitute for maximizing over all inputs.

## 5. Template for declaring the randomness source

Before computing expectation, record these components clearly:

| Component | Question to answer |
|---|---|
| Random object | Is X, R, or E the random variable? |
| Distribution | Uniform, independent, conditional, or another distribution? |
| Fixed object | Which input x, key set, or data structure is held fixed? |
| Variable to analyze | Comparison count, time, error, or space? |
| Independence relation | Are samples independent? |
| Adversary | Does the adversary choose input before or after seeing random choices? |
| Result | Expectation over which source and applying to which input class? |

A well-written statement looks like this:

> Fix an arbitrary array of n distinct keys. The algorithm chooses each pivot uniformly within the current subarray, independent of prior choices once conditioned on the current subarray. Expected comparison count is taken over the pivot choices, not averaged over an input distribution.

This is a verifiable and provable model.

## 6. Example 1: Linear search with random key position

### 6.1. Description

There is an array of n elements. Suppose the target key is guaranteed to appear and its position is chosen uniformly among the n positions.

The linear search algorithm is deterministic. The source of randomness lies in the input: the key's occurrence position.

Let X be the key's position, indexed from 1 to n:

\[
\Pr[X=i]=\frac{1}{n}.
\]

Comparison count C equals X.

### 6.2. Computing expectation

We have:

\[
\mathbb{E}[C]
=
\sum_{i=1}^{n}i\Pr[X=i].
\]

Substituting the uniform distribution:

\[
\mathbb{E}[C]
=
\frac{1}{n}\sum_{i=1}^{n}i
=
\frac{n(n+1)}{2n}.
\]

Hence:

\[
\boxed{\mathbb{E}[C]=\frac{n+1}{2}.}
\]

This is expectation over the key's position in the input, not expectation over algorithm randomness.

### 6.3. When the key might be absent

Suppose the probability the key is present is q. If present, its position is chosen uniformly; if absent, the algorithm checks all n elements.

Then:

\[
\mathbb{E}[C]
=
q\frac{n+1}{2}
+
(1-q)n.
\]

The formula shows the result depends on the probability of non-existence. Simply saying “random position” without stating the possibility of absence is incomplete.

### 6.4. Non-uniform position distribution

If the probability the key lies at position i is \(p_i\), with:

\[
\sum_{i=1}^{n}p_i=1,
\]

then:

\[
\mathbb{E}[C]=\sum_{i=1}^{n}i p_i.
\]

If early positions have higher probability, expectation is smaller. If later positions have higher probability, expectation rises.

### 6.5. Correct and incorrect conclusions

Correct conclusion:

- With uniformly distributed key position and guaranteed presence, expected comparison count is \((n+1)/2\).

Incorrect conclusions:

- Linear search always uses about n/2 comparisons.
- Linear search has internal randomness.
- Every input has the same expected comparison count.

## 7. Example 2: Quicksort with random pivot selection

### 7.1. Source of randomness

Fix an array of n distinct keys. Quicksort chooses a pivot uniformly at random from the current subarray.

The input is held fixed. The sole source of randomness in the analysis is the sequence of pivot choices R.

We want to compute the expected number of key comparisons:

\[
\mathbb{E}_R[C(x,R)].
\]

### 7.2. Indexing keys in sorted order

Denote the keys in ascending order as:

\[
z_1<z_2<\cdots<z_n.
\]

Consider key pair \(z_i,z_j\) with \(i<j\).

When are these two keys compared?

In quicksort, two keys are compared if one of the two becomes the first pivot chosen among the set of keys from \(z_i\) to \(z_j\). If a key strictly between them is chosen first, the two keys end up in different partitions and are never directly compared.

### 7.3. Probability a pair is compared

The set of keys between and including the two endpoints has:

\[
j-i+1
\]

elements.

Since pivots are chosen uniformly, every element in this set has equal probability of becoming the first pivot.

The pair \(z_i,z_j\) is compared if the first pivot is \(z_i\) or \(z_j\). There are two favorable choices, so:

\[
\Pr[z_i,z_j\text{ are compared}]
=
\frac{2}{j-i+1}.
\]

### 7.4. Indicator variables

Define the random variable:

\[
I_{ij}=
\begin{cases}
1 & \text{if }z_i,z_j\text{ are compared},\\
0 & \text{otherwise.}
\end{cases}
\]

Total number of comparisons is:

\[
C=\sum_{1\le i<j\le n}I_{ij}.
\]

By linearity of expectation:

\[
\mathbb{E}[C]
=
\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}].
\]

Because the expectation of an indicator equals the event's probability:

\[
\mathbb{E}[I_{ij}]
=
\Pr[I_{ij}=1]
=
\frac{2}{j-i+1}.
\]

It follows that:

\[
\mathbb{E}[C]
=
\sum_{1\le i<j\le n}
\frac{2}{j-i+1}.
\]

### 7.5. Grouping the sum by distance

Set \(d=j-i\). For each d from 1 to n-1, there are n-d pairs separated by d positions.

Therefore:

\[
\mathbb{E}[C]
=
2\sum_{d=1}^{n-1}\frac{n-d}{d+1}.
\]

Let the harmonic number be:

\[
H_n=\sum_{k=1}^{n}\frac{1}{k}.
\]

We obtain:

\[
\boxed{
\mathbb{E}[C]
=
2(n+1)H_n-4n.
}
\]

Since:

\[
H_n=\ln n+O(1),
\]

we get:

\[
\mathbb{E}[C]=O(n\log n).
\]

This result holds for every fixed input with distinct keys; expectation is taken over random pivot choices.

### 7.6. What was randomized?

Not the input ordering. The array could be sorted, reverse-sorted, or in any fixed order. Randomized quicksort picks random pivots to prevent a fixed input structure from forcing consistently skewed partitions.

If instead quicksort picks the first element as pivot and assumes the input is a random permutation, we have a different analysis: a deterministic algorithm whose input is drawn from a permutation distribution. Both approaches may yield similar expected bounds, yet their probability sources differ.

## 8. Example 3: Universal hashing and collision probability

### 8.1. Model

There is a fixed key set S of n distinct keys and a hash table of m slots.

We draw a hash function h at random from a hash family H. Suppose this family satisfies the universal property:

\[
\Pr_{h\sim H}[h(x)=h(y)]\le\frac{1}{m}
\]

for every pair of distinct keys x and y.

The source of randomness is the choice of function h. The key set S is held fixed.

### 8.2. Counting colliding pairs

For each unordered pair \(\{x,y\}\), set:

\[
I_{xy}=
\begin{cases}
1 & \text{if }h(x)=h(y),\\
0 & \text{otherwise.}
\end{cases}
\]

Number of colliding pairs is:

\[
M=\sum_{\{x,y\}\subseteq S}I_{xy}.
\]

There are \(\binom{n}{2}\) key pairs.

By linearity of expectation:

\[
\mathbb{E}[M]
=
\sum_{\{x,y\}\subseteq S}\mathbb{E}[I_{xy}].
\]

From universality:

\[
\mathbb{E}[I_{xy}]
=
\Pr[h(x)=h(y)]
\le\frac{1}{m}.
\]

Hence:

\[
\boxed{
\mathbb{E}[M]\le\frac{\binom{n}{2}}{m}.
}
\]

### 8.3. No need for independence across all pairs

To apply linearity of expectation, the indicator variables \(I_{xy}\) do not need to be mutually independent. Only each variable's individual expectation is needed.

This is a common point of confusion: the expectation of a finite sum always equals the sum of expectations, even when variables are dependent.

If proving the probability of many simultaneous collisions or the variance of M, stronger dependence information may be required.

### 8.4. Scope of the result

The above result assumes the key set is fixed before h is chosen, or at least independent of the choice of h under the model considered.

If an adversary can observe h and then deliberately pick colliding keys, the universal guarantee for fixed key pairs does not automatically protect against such an adaptive adversary.

Therefore, state clearly when the adversary selects data relative to when the algorithm chooses the hash function.

## 9. Law of total expectation and conditional expectation

### 9.1. Law of total expectation

For a random variable C and events partitioning into cases B:

\[
\mathbb{E}[C]
=
\sum_b \mathbb{E}[C\mid B=b]\Pr[B=b].
\]

We can split an algorithm into cases, compute expectation in each case, and average weighted by each case's probability.

### 9.2. Search example with possible absence

Let B be the event the key is present. If:

\[
\Pr[B]=q,
\]

then:

\[
\mathbb{E}[C]
=
\mathbb{E}[C\mid B]\Pr[B]
+
\mathbb{E}[C\mid\neg B]\Pr[\neg B].
\]

With uniform position when present:

\[
\mathbb{E}[C\mid B]=\frac{n+1}{2},
\qquad
\mathbb{E}[C\mid\neg B]=n.
\]

Substituting:

\[
\mathbb{E}[C]
=
q\frac{n+1}{2}+(1-q)n.
\]

### 9.3. Conditional expectation in multi-step algorithms

A randomized algorithm may make choices at each step. We can condition on the history of previous steps, then analyze the next choice.

For example, in quicksort, once the current pivot is known, the two subarrays are determined. We analyze expected remaining comparisons conditioned on the pivot, then average over all possible pivots.

This yields an expectation recurrence.

### 9.4. Linearity of expectation

If:

\[
C=X_1+\cdots+X_k,
\]

then:

\[
\mathbb{E}[C]
=
\mathbb{E}[X_1]+\cdots+\mathbb{E}[X_k].
\]

The \(X_i\) need not be independent.

This property is especially useful when counting how many times an event occurs via indicator variables, such as compared pairs, collisions, or sampled elements.

## 10. Independence, conditioning, and assumptions that must be stated

### 10.1. Independence is not automatic

Many proofs assume independent random draws. For instance, if each pivot selection is a uniform sample from the current subarray, one must describe the conditioning of sampling at each step.

A program might use a pseudorandom number generator with stateful continuity. Outputs are not automatically truly independent variables in the mathematical model.

### 10.2. Conditional independence

Some choices may not be unconditionally independent yet are independent given prior history.

For instance, an algorithm selects a pivot uniformly from the current range. The pivot's distribution depends on the current range, which depends on earlier pivots. Yet conditioned on the current state, the new pivot is still chosen uniformly within that range.

Analysis must use conditional probability matched to the state.

### 10.3. Independence is unnecessary for expectation sums

If only computing the expectation of a sum of indicator variables, linearity suffices.

However, to compute:

- Variance.
- Probability of all events occurring together.
- Strong tail bounds.
- Failure probability across multiple rounds.

then independence, pairwise independence, or a controlled dependence condition may be needed.

Do not invoke a probability theorem requiring independence if the model only establishes marginal probabilities.

## 11. Does the adversary choose input before or after randomness?

### 11.1. Oblivious adversary

The adversary chooses input x before the algorithm generates random bits R.

Then the algorithm runs on x with R. We analyze:

\[
\max_x\mathbb{E}_R[T(x,R)].
\]

This is the standard model when proving a randomized algorithm has good expected time on every fixed input.

### 11.2. Adaptive adversary

An adaptive adversary can observe part or all of the random choices before deciding the next action.

Then the input or operation sequence can depend on R. The joint distribution is no longer a simple product of a fixed input and an independent random tape.

For instance, a hash table with a publicly exposed hash function h. If users can submit keys after learning h, they can deliberately find colliding keys.

### 11.3. How to state the adversary model

A report should state clearly:

- How much does the adversary know about the algorithm?
- Does the adversary know the seed or hash function?
- Does the adversary pick input before or after observing random choices?
- Can the adversary adjust requests based on prior outputs?
- Does the algorithm reseed or refresh its random structures?

Without an explicit adversary model, a probabilistic guarantee can be interpreted more broadly than the proof's scope.

## 12. Las Vegas vs. Monte Carlo

### 12.1. Las Vegas algorithms

A Las Vegas algorithm always returns the correct result, yet its running time can be a random variable.

The typically analyzed quantity is:

\[
\mathbb{E}_R[T(x,R)].
\]

For instance, a structure-search algorithm might try random choices until finding a valid witness. The final answer is always right, while the number of trials varies.

### 12.2. Monte Carlo algorithms

A Monte Carlo algorithm has controlled running time, yet its output may be wrong with small probability.

Quantities to analyze include:

\[
\Pr_R[\text{algorithm answers wrongly on }x].
\]

Both running time and error probability can be analyzed simultaneously.

### 12.3. Repetition to reduce error probability

If a Monte Carlo algorithm has independent per-run error probability at most \(\delta\), and we repeat k times using an appropriate aggregation rule, error probability can decrease with k.

However, error-reduction formulas depend on:

- Are runs independent?
- Is error one-sided or two-sided?
- What is the voting or verification rule?

One cannot simply say “run multiple times” without describing the aggregation rule and independence assumptions.

## 13. Mathematical randomness vs. program random generators

### 13.1. Theoretical model

Proofs typically assume independent, fair random bits, or uniform selection from a finite set.

This provides a clean mathematical model for analysis.

### 13.2. Pseudorandom generators

In programs, a pseudorandom number generator typically produces a deterministic sequence from a seed. If the seed is chosen randomly, probability can be modeled over the seed, yet values in the sequence are not necessarily strictly independent like ideal bits.

When applying a theoretical proof to a real program, state:

- Which generator is used.
- Where the seed comes from.
- Whether seeds are reused.
- Whether output distribution matches algorithm assumptions.
- Whether an adversary could predict the seed.

### 13.3. Reproducing experiments

In experiments, saving the seed lets one reproduce the exact sequence of pseudorandom choices. This is useful for debugging and comparing versions.

To estimate expectation, many independent seeds or a proper sampling procedure are required. Repeating the same seed merely replays the same run, creating no additional independent samples.

## 14. From expectation to tail probability

Expectation does not describe the entire distribution. Two algorithms with the same expected time can have vastly different variance.

If C is a nonnegative step count, Markov's inequality states:

\[
\Pr[C\ge a]\le\frac{\mathbb{E}[C]}{a}
\]

for \(a>0\).

For example, if expected time does not exceed 100 units, we have:

\[
\Pr[T\ge1000]\le0.1.
\]

This is a general bound and can be loose. Tighter tail bounds require stronger assumptions about the distribution or dependence structure.

When a system has strict timing limits, reporting expectation alone may be insufficient; analyze deadline-miss probability or high quantiles.

## 15. Solution template for an expected-value analysis

When tackling a problem, write in this order:

**Step 1: Identify the quantity to analyze.**

For example comparison count C, time T, or collision count M.

**Step 2: Pinpoint the source of randomness.**

Input X, internal choices R, environment E, or a combination.

**Step 3: Identify what is held fixed.**

For example fixed array x, key set S, or graph G.

**Step 4: State the distribution.**

Uniform, Bernoulli, input distribution D, universal hash family, or conditional distribution.

**Step 5: Define random variables.**

Express C, T, or M as functions of the stated random variables.

**Step 6: Compute expectation.**

Use direct summation, indicator variables, law of total expectation, or expectation recurrences.

**Step 7: Check assumptions.**

Independence, conditional independence, uniformity, adversary, and adaptive inputs.

**Step 8: State the exact scope of the result.**

Clarify whether the result holds for fixed inputs, averages over an input distribution, or averages over both sources.

## 16. Randomness source checklist

Before accepting a solution, verify:

| Question | Sign of a complete model |
|---|---|
| Where does randomness lie? | Explicitly states X, R, or E |
| Which variables are held fixed? | Records fixed input or structure |
| What is the distribution? | States probabilities or sampling rules |
| Over which variable is expectation taken? | Uses subscripts on the expectation symbol |
| Are independence assumptions made? | States independence or conditional independence |
| When does the adversary choose? | Before or after seeing randomness |
| What variable is being analyzed? | Comparisons, time, errors, collisions |
| Which input class does the result cover? | A fixed input, all inputs, or distribution D |
| Are experiments reproducible? | Saves seeds and describes the generator |

## 17. Common mistakes

- **Saying “random input” without stating a distribution.** Expectation cannot be computed without knowing case probabilities.
- **Confusing input randomness with internal randomness.** Two models can yield the same formula yet carry different guarantee scopes.
- **Calling average time over inputs worst-case expected time.** A favorable distribution does not represent all inputs.
- **Failing to specify what is held fixed.** Readers cannot tell what object the expectation is conditioned on.
- **Assuming independent draws without proof.** Dependence can invalidate probability bounds.
- **Requiring independence when linearity of expectation suffices.** This adds unnecessary assumptions.
- **Forgetting the absent-key case distribution.** Search expectation changes if the key can be absent.
- **Applying randomized quicksort bounds to all pivot variants.** Proofs depend on the pivot selection rule.
- **Applying universality to an adaptive adversary.** Check when the adversary picks keys relative to the hash function.
- **Treating fixed-seed runs as independent trials.** The same seed usually reproduces the exact same pseudorandom sequence.
- **Treating small expectation as a deadline guarantee.** Tail bounds or quantile analysis are needed.
- **Injecting system noise into algorithm proofs without modeling it.** Environmental variance is not automatically an algorithmic randomness source.
- **Reporting results without stating assumptions.** Results may be applied outside their valid scope.

## 18. Self-check exercises

### Exercise 1: Identifying the source of randomness

A deterministic linear search algorithm runs on an array where the key's position is chosen uniformly. Where does the randomness lie?

**Solution.** The source of randomness lies in the input data, specifically the key's position. The algorithm makes no internal random choices.

### Exercise 2: Computing search expectation

An array has 20 elements, the key is guaranteed present, and its position is uniformly distributed. What is the expected comparison count?

**Solution.**

\[
\mathbb{E}[C]=\frac{20+1}{2}=10.5.
\]

### Exercise 3: Key possibly absent

A key has probability 0.8 of appearing at a uniform position in a 10-element array, and probability 0.2 of being absent. What is the expected number of comparisons?

**Solution.**

\[
\mathbb{E}[C]
=
0.8\frac{11}{2}+0.2(10)
=4.4+2
=6.4.
\]

### Exercise 4: Quicksort

In randomized quicksort, the input is held fixed and pivots are chosen randomly. Over which variable is expectation taken?

**Solution.** Expectation is taken over the pivot choices R, with fixed input x: \(\mathbb{E}_R[C(x,R)]\).

### Exercise 5: Probability of comparing a pair

In randomized quicksort, consider two keys of ranks i and j, with i smaller than j. What is the probability they are compared?

**Solution.** They are compared when the first pivot within the rank range from i to j is either endpoint. The probability equals \(2/(j-i+1)\).

### Exercise 6: Linearity of expectation

There are three dependent indicator variables. Can we add their expectations to compute the expectation of their sum?

**Solution.** Yes. Linearity of expectation does not require independence.

### Exercise 7: Universal hashing

A hash family satisfies pairwise collision probability at most \(1/m\). For n fixed keys, what is the expected bound on the number of colliding pairs?

**Solution.**

\[
\mathbb{E}[M]\le\frac{\binom{n}{2}}{m}.
\]

### Exercise 8: Adaptive adversary

If a user knows the hash function h before submitting keys, does the fixed-pair guarantee automatically defend against a user picking colliding keys?

**Solution.** No. A guarantee for fixed key pairs does not automatically apply when keys are chosen after learning h. An adaptive adversary model and appropriate security assumptions or refreshing mechanisms are needed.

### Exercise 9: Las Vegas

An algorithm always returns the right answer yet its step count depends on random choices. Which class does it belong to?

**Solution.** This is a Las Vegas algorithm. We typically analyze expected running time over internal random choices.

### Exercise 10: Monte Carlo

An algorithm runs at most 1,000 steps yet has error probability at most 0.001 on every fixed input. What probability quantity should be reported?

**Solution.** Error probability over internal random choices, such as \(\Pr_R[\text{wrong answer on }x]\le0.001\).

### Exercise 11: Seed

A program runs 100 times with the same seed and the same input. Can those 100 runs be treated as 100 independent samples for estimating expectation?

**Solution.** No. If the generator is deterministic given the seed and initial state is identical, the runs reproduce the exact same choice sequence. Independent seeds or a proper independent sampling procedure are needed.

## 19. Conclusion

An expected-value analysis must specify the source of randomness, the distribution, and the variables held fixed. Randomness can reside in the input, in the algorithm's internal choices, or in the execution environment. Expectation over inputs is not synonymous with expectation over the algorithm, and neither automatically forms a per-input guarantee.

For linear search, random key position yields expectation \((n+1)/2\). For randomized quicksort, input can remain fixed while pivots serve as the source of randomness; indicator variables for each key pair yield expected comparisons \(2(n+1)H_n-4n=O(n\log n)\). For universal hashing, the hash function is chosen randomly and the key set is fixed, bounding expected colliding pairs by \(\binom{n}{2}/m\).

Before applying a result, check distributions, independence, the adversary model, and random generation mechanics. When presenting expectations, subscript the variable being averaged over. A fully declared probability model lets readers know precisely which scenario a result covers and verify every assumption of the proof.
