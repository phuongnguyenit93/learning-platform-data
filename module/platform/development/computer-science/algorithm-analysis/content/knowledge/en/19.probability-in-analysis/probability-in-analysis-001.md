# Sample spaces, events, and sources of randomness

## Sample spaces, events, and sources of randomness

Probabilistic analysis describes the cost of an algorithm when part of the data or execution is treated as random. To reason accurately, we must first specify what can happen, how each outcome is described, which sets of outcomes we care about, and where the randomness comes from. The foundational concepts are **sample space**, **event**, **probability**, and **source of randomness**.

A common mistake is saying “random input” or “the algorithm chooses randomly” without specifying the space of possible outcomes. These two models are different: the input may be drawn from a distribution while the algorithm is completely deterministic; conversely, the input may be fixed while the algorithm still uses internal random choices. If both are random, the model must represent both sources and the relationship between them.

This lesson belongs to the **Probability in Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability, while also combining lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Sample spaces and events form the foundation for building models for average-case analysis, expected running time, randomized algorithms, and probability of success.

After this lesson, learners will be able to:

- Identify a random experiment and list the possible outcomes.
- Define a sample space \(\Omega\) and an event \(A\subseteq\Omega\).
- Distinguish between an individual outcome, an event, and a random variable.
- Check the probability axioms and use the addition rule and multiplication rule.
- Compute probabilities by counting when elementary outcomes are equally likely.
- Use conditional probability and independence under the right assumptions.
- Distinguish sources of randomness from the input versus internal randomness of the algorithm.
- Model a randomized algorithm using a fixed input and a sequence of random choices.
- Explain the role of the seed, pseudorandom number generators, and experimental reproducibility.
- Recognize the impact of the adversary model when analyzing randomized algorithms.
- Identify events related to running time, correctness, or number of collisions.
- State probabilistic assumptions clearly before deriving conclusions about performance.

## 1. Random experiments and outcomes

A random experiment is a process that can produce multiple different outcomes, where before running it we do not know for sure which outcome will occur. A probability model describes the set of possible outcomes and how likely those outcomes are.

Examples:

- Flipping a coin: the outcome can be heads or tails.
- Rolling a six-sided die: the outcome can be one of the numbers 1 through 6.
- Randomly choosing an element from an array: the outcome is the index or value of the chosen element.
- Randomly shuffling a sequence of n elements: the outcome is a permutation of the sequence.
- Choosing a random pivot in quicksort: the outcome is the element chosen as the pivot.

We must distinguish an experiment from a specific outcome. “Flipping a coin” is the experiment; “heads” is an outcome. “Choosing a pivot” is the experiment; “the element at the third position is chosen” is an outcome.

### 1.1. Elementary outcomes

An elementary outcome is an outcome treated by the model as a single distinct possibility. The set of all elementary outcomes forms the sample space.

An elementary outcome does not have to be a number. It can be:

- A character string.
- An index.
- A permutation.
- A subset.
- A bit string.
- A state of the algorithm after making random choices.

For example, when randomly choosing an element from an array with three elements A, B, C, we can choose the sample space to be:

\[
\Omega=\{A,B,C\}
\]

If two elements have the same value but lie at different positions, we should use indices to distinguish elementary outcomes. Choosing position 1 and choosing position 2 are two different outcomes, even when the stored values are identical.

### 1.2. Sample space

The sample space, usually denoted \(\Omega\), is the set of all elementary outcomes that can occur in the experiment being modeled.

Examples:

- Flipping a coin once: \(\Omega=\{H,T\}\).
- Rolling a die: \(\Omega=\{1,2,3,4,5,6\}\).
- Choosing an index in an n-element array: \(\Omega=\{0,1,\ldots,n-1\}\).
- Shuffling n distinct elements: \(\Omega\) is the set of all permutations of n elements, with \(n!\) outcomes.
- Generating a bit string of length k: \(\Omega=\{0,1\}^k\), with \(2^k\) outcomes.

The sample space depends on the question. If we only care which element is chosen, we can use the set of elements. If we need to distinguish two records with the same value, we must model using indices or record identifiers.

### 1.3. The model must cover all allowed outcomes

The sample space must include every outcome permitted by the model. If a possibility with positive probability is omitted, the probability calculation may be wrong.

For example, when searching in an array, if the key might not appear, then the outcome space does not consist only of positions 1 through n. We must add the “not found” outcome.

If the algorithm can fail due to running out of memory, I/O errors, or execution cancellation, we may need to include those failure states in the model if they lie within the scope of the analysis. We should not silently discard unfavorable outcomes just to obtain a simpler formula.

## 2. Events as subsets of the sample space

An event is a subset of the sample space. An event occurs when the outcome of the experiment belongs to that set.

If \(\Omega=\{1,2,3,4,5,6\}\) is the outcome of rolling a die, the event “rolling an even number” is:

\[
A=\{2,4,6\}
\]

The event “rolling a number greater than 4” is:

\[
B=\{5,6\}
\]

An elementary outcome is an element of \(\Omega\), whereas an event can contain one or more elementary outcomes.

### 2.1. Simple and compound events

An event containing only one elementary outcome is called a simple event in a discrete model. For example, “choosing exactly position 2” can be \(\{2\}\).

A compound event contains multiple outcomes. For example, “choosing a position in the first half of the array” can be:

\[
A=\{0,1,\ldots,\lfloor n/2\rfloor-1\}
\]

The empty event \(\varnothing\) contains no outcomes and cannot occur. The certain event is the entire sample space \(\Omega\).

### 2.2. Operations on events

Set operations express relationships between events:

- \(A\cup B\): A or B occurs, possibly both together.
- \(A\cap B\): both A and B occur together.
- \(A^c=\Omega\setminus A\): A does not occur.
- \(A\setminus B\): A occurs but B does not occur.

Example with a die:

\[
A=\{2,4,6\},\quad B=\{5,6\}
\]

Then:

\[
A\cup B=\{2,4,5,6\}
\]

\[
A\cap B=\{6\}
\]

\[
A^c=\{1,3,5\}
\]

These operations are especially useful when analyzing errors. If A is “the algorithm returns an incorrect result” and B is “the algorithm exceeds the time limit”, then \(A\cup B\) is the event that the algorithm encounters at least one of the two issues; \(A\cap B\) is the event that both occur together.

### 2.3. Mutually exclusive events

Two events A and B are mutually exclusive if:

\[
A\cap B=\varnothing
\]

They cannot occur simultaneously in a single trial.

For example, when choosing a single index, the event “choosing position 0” and “choosing position 1” are mutually exclusive.

Mutually exclusive should not be confused with independent. Two mutually exclusive events with positive probability are usually not independent: if A has occurred, then B certainly does not occur.

## 3. Probability and the basic axioms

A probability model assigns each event A a number \(P(A)\) in the interval [0,1]. This number expresses the likelihood that the model assigns to A occurring.

A valid probability satisfies the three Kolmogorov axioms:

1. **Non-negativity:** \(P(A)\ge0\) for every event A.
2. **Normalization:** \(P(\Omega)=1\).
3. **Countable additivity:** for pairwise mutually exclusive events \(A_1,A_2,\ldots\), the probability of their union equals the sum of their probabilities.

For two mutually exclusive events:

\[
P(A\cup B)=P(A)+P(B)
\]

From the axioms, we have:

\[
P(\varnothing)=0
\]

and:

\[
P(A^c)=1-P(A)
\]

### 3.1. General addition rule

If A and B can occur together, we must not add their probabilities directly because the intersection will be counted twice.

The correct formula is:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

For example, with a fair die:

- A: rolling an even number, \(P(A)=3/6\).
- B: rolling a number greater than 4, \(P(B)=2/6\).
- \(A\cap B=\{6\}\), so \(P(A\cap B)=1/6\).

Therefore:

\[
P(A\cup B)=\frac{3}{6}+\frac{2}{6}-\frac{1}{6}
=\frac{4}{6}
\]

### 3.2. Multiplication rule and conditional probability

The conditional probability of A given that B has occurred is defined, when \(P(B)>0\), as:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

This yields the multiplication rule:

\[
P(A\cap B)=P(A\mid B)P(B)
\]

It can also be written as:

\[
P(A\cap B)=P(B\mid A)P(A)
\]

This formula is useful when a random step changes the possibilities of a subsequent step. For example, when drawing elements without replacement, the probability on the second draw depends on the outcome of the first draw.

### 3.3. Probability of the union of multiple events

For pairwise mutually exclusive events, the probability of the union is the sum of the probabilities. If they are not mutually exclusive, the intersections must be handled. For multiple events, the inclusion–exclusion principle can be used.

For three events:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C)
\end{aligned}
\]

In algorithm analysis, this formula can be used to compute the probability of at least one type of error, at least one collision, or at least one threshold-exceeding event occurring.

## 4. When can equally likely counting be used?

If the sample space is finite and every elementary outcome has the same probability, the probability of event A is:

\[
P(A)=\frac{|A|}{|\Omega|}
\]

This is the classical counting rule. The equally likely condition is very important.

### 4.1. Example: uniform index selection

An algorithm chooses one of n indices with equal probability:

\[
\Omega=\{0,1,\ldots,n-1\}
\]

Each index has probability 1/n.

If A is the event of choosing one of the first k indices, with \(0\le k\le n\), then:

\[
P(A)=\frac{k}{n}
\]

If k = 0, the event cannot occur. If k = n, the event is certain to occur.

### 4.2. Example: uniform permutation

An algorithm shuffles n distinct elements and every permutation has equal probability. The sample space has:

\[
|\Omega|=n!
\]

If we care about a specific element being first, the number of favorable permutations is \((n-1)!\). Therefore:

\[
P(\text{element }x\text{ is first})
=\frac{(n-1)!}{n!}
=\frac{1}{n}
\]

If we care about the relative order of two elements x and y, in a uniform permutation there is probability 1/2 that x comes before y, assuming x and y are distinct.

### 4.3. Not every outcome in a list is equally likely

A sample space may list the outcomes without automatically giving them equal probabilities.

For example, if an algorithm chooses an index by taking a random integer from 0 to 2^k-1 and taking modulo n, the indices can have different probabilities when n does not divide 2^k. Simply listing n indices is not enough to conclude each index has probability 1/n.

Before using the formula |A|/|Ω|, we must prove that the elementary outcomes are equally likely.

## 5. Discrete and continuous sample spaces

In algorithm analysis, sample spaces are usually discrete because data consists of bit strings, indices, permutations, or choices from finite sets. However, some models use continuous random variables.

### 5.1. Discrete sample spaces

A discrete sample space has finitely many or countably many outcomes. We can assign a probability to each elementary outcome.

Examples:

- Choosing an element in an array.
- Generating a bit.
- Choosing a permutation.
- The number of collisions in a fixed-size hash table.
- The number of steps an algorithm executes.

For a discrete space, the probability of an event is the sum of the probabilities of the outcomes belonging to that event.

### 5.2. Continuous sample spaces

A continuous random variable can take values in a real interval. For example, modeling a uniform random value in [0,1].

With a continuous distribution, the probability of any exact single value is usually 0; probability is computed for intervals or sets with appropriate length/area/volume.

If X is uniformly distributed on [0,1], then:

\[
P(a\le X\le b)=b-a
\]

with \(0\le a\le b\le1\).

We should not count points in a continuous interval as if every point had equal positive probability. We must use a density function or a distribution function.

### 5.3. Continuous models in algorithms

Some analyses treat keys or coordinates as real numbers to simplify calculations. This can be an approximate model for finite numerical data. When implemented on a computer, values are usually represented as floating-point numbers with a finite set of values and rounding error.

If a conclusion depends on the continuity assumption, we must state clearly that it is a mathematical model; do not automatically treat it as an exact description of all computer data.

## 6. Random variables

A random variable is a function that maps each elementary outcome in the sample space to a numerical value.

Random variables are commonly denoted by uppercase letters such as X, Y, or T. Examples:

- X: a randomly chosen index.
- Y: the number of collisions in a hash table.
- T: the number of comparisons of an algorithm.
- S: the amount of memory used.
- I: an indicator variable for an event.

If the experiment chooses an index in \(\{0,\ldots,n-1\}\), the random variable X can return that index itself. If we only care whether the first half is chosen, we can define an indicator variable:

\[
I=
\begin{cases}
1 & \text{if the first half is chosen}\\
0 & \text{otherwise}
\end{cases}
\]

### 6.1. Distribution of a random variable

The distribution describes the probability that the random variable takes each value or falls into each interval.

For a discrete variable X:

\[
P(X=x)
\]

is the probability that X takes value x.

The cumulative distribution function (CDF) is:

\[
F_X(t)=P(X\le t)
\]

For a continuous variable with density f_X, the probability over an interval is computed by integrating the density over that interval.

In algorithm analysis, the distribution of T tells us not only the expected time but also the degree of dispersion and the probability that the time exceeds a threshold.

### 6.2. Indicator variables

For an event A, the indicator variable \(I_A\) is defined as 1 when A occurs and 0 when A does not occur.

Its expectation is:

\[
\mathbb{E}[I_A]=P(A)
\]

Indicator variables help count events. If X is the number of occurrences across n positions, we can write:

\[
X=I_1+I_2+\cdots+I_n
\]

By linearity of expectation:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i]
=\sum_{i=1}^{n}P(A_i)
\]

This result holds even when the indicator variables are not independent.

### 6.3. Why are random variables useful?

An event only answers a yes/no question. A random variable can measure the magnitude of a quantity.

Examples:

- Event A: the algorithm finishes within 1 second.
- Random variable T: the running time.
- Event \(T>1\): the algorithm exceeds the one-second threshold.
- Event \(T=\infty\): the algorithm does not terminate in a model where non-termination is possible.

To analyze performance, we often need the distribution of T, the expectation \(\mathbb{E}[T]\), the variance, or the probability of exceeding a threshold.

## 7. Independence and dependence

Two events A and B are independent if knowing that A occurred does not change the probability of B:

\[
P(A\mid B)=P(A)
\]

when \(P(B)>0\).

This is equivalent to:

\[
P(A\cap B)=P(A)P(B)
\]

Independence is an important assumption in many probabilistic analyses. One must not automatically assume consecutive choices or events are independent.

### 7.1. Example of independence

Flip a fair coin twice, with the two flips not affecting each other.

Sample space:

\[
\Omega=\{HH,HT,TH,TT\}
\]

If each string has probability 1/4:

- A: the first flip is heads, \(P(A)=1/2\).
- B: the second flip is heads, \(P(B)=1/2\).
- \(P(A\cap B)=1/4=P(A)P(B)\).

Therefore A and B are independent.

### 7.2. Example of dependence: drawing without replacement

A box has two red cards and one blue card. Draw two cards consecutively without replacement.

Event A: the first card is red. Event B: the second card is red.

We have:

\[
P(A)=\frac{2}{3}
\]

If the first card is red, one red card and one blue card remain:

\[
P(B\mid A)=\frac{1}{2}
\]

Therefore:

\[
P(A\cap B)=\frac{2}{3}\cdot\frac{1}{2}
=\frac{1}{3}
\]

Whereas:

\[
P(A)P(B)=\frac{2}{3}\cdot\frac{2}{3}
=\frac{4}{9}
\]

The two events are not independent.

### 7.3. Pairwise independence and mutual independence

A collection of multiple random variables is mutually independent if every combination of corresponding events has probability equal to the product of the component probabilities. Pairwise independence is not always enough to imply mutual independence.

In algorithm analysis, when we need to use the product of probabilities of multiple events, we must identify the exact type of independence present. We should not infer mutual independence merely because pairs appear unrelated.

## 8. Multiple random steps and product sample spaces

If an algorithm makes multiple random choices, the overall outcome can be modeled by a tuple of component outcomes.

For example, an algorithm flipping a coin three times has sample space:

\[
\Omega=\{H,T\}^3
\]

Each outcome is a triple. If the flips are independent and the coin is fair, there are \(2^3=8\) equally likely strings.

For two experiments with sample spaces \(\Omega_1\) and \(\Omega_2\), the product sample space is:

\[
\Omega=\Omega_1\times\Omega_2
\]

If the two components are independent, the probability of a pair of outcomes equals the product of the probabilities of each component.

### 8.1. An algorithm's sequence of random choices

One way to model a randomized algorithm is to view it as receiving a bit string or a sequence of choices:

\[
r=(r_1,r_2,\ldots,r_k)
\]

The algorithm combines input x with sequence r to produce an execution. When x is fixed, the variation across runs comes from r.

For example, randomized quicksort may use one pivot choice at each recursive call. The sequence of chosen pivots determines the recursion tree and the number of comparisons.

### 8.2. Execution-path-dependent sample spaces

An algorithm may only need the next random choice if a specific branch is taken. In that case, the actual number of choices can depend on previous choices.

This can be modeled using a sufficiently long sequence of random bits, where the algorithm reads only the bits it needs. Unused bits do not affect the outcome.

This modeling approach keeps a fixed sample space even when the execution path length varies.

## 9. Sources of randomness in algorithm analysis

The phrase “random” can refer to several different sources. We must identify which source is being treated as random to avoid confusion in formulas.

### 9.1. Randomness from input data

Input data is modeled by a distribution. Examples:

- Keys are drawn independently from a domain.
- Query positions are distributed according to usage frequency.
- Graphs are generated according to a probabilistic model.
- Data arrives according to a stochastic process.

The algorithm may be completely deterministic. As the input varies according to the distribution, the running time becomes a random variable with respect to the data.

This is the basis of average-case analysis over an input distribution.

### 9.2. Internal randomness of the algorithm

The algorithm actively makes random choices during execution, for example:

- Choosing a random pivot in quicksort.
- Choosing a random sample for estimation.
- Choosing a starting position in a trial.
- Using randomness to break ties between options.
- Using a hash function with a random seed.

In this model, the input may be fixed. The cost or output of the algorithm is still random due to internal choices.

### 9.3. Randomness from data structures or libraries

A library may use a random seed to:

- Build a hash table resistant to key patterns that cause collisions.
- Create a randomized skip list structure.
- Choose a processing order to reduce bias.
- Sample or shuffle data.

When using a library, the analyst needs to know whether the seed is generated once or per operation, what probabilistic guarantees the algorithm provides, and how results can be reproduced.

### 9.4. Randomness from the environment

The system environment can introduce unpredictable factors such as:

- Thread scheduling.
- Network latency.
- Message arrival order.
- I/O completion time.
- Interference from other processes.

Not every varying factor should be modeled as independent randomness. For example, network load may be correlated over time; I/O latency may depend on request size and cache state.

When analyzing real-world performance, one must specify the environmental scope and the measured distribution or assumed model.

### 9.5. Table distinguishing sources of randomness

| Source | What is treated as random | Example | Can the algorithm be deterministic? |
|---|---|---|---|
| Input | Data or queries | Keys drawn from a distribution | Yes |
| Algorithm internal | Choices made during execution | Random pivot | No, with respect to choice outcomes |
| Data structure/library | Seed or generated structure | Hash seed, skip list | Possibly not |
| Environment | Scheduling, I/O, network | Response time | The algorithm logic can be deterministic |

## 10. Probabilistic model for randomized algorithms

To analyze a randomized algorithm, we usually separate the input x and the random choices r.

Let:

\[
T(x,r)
\]

be the cost when the algorithm runs on input x and uses choice sequence r.

We can study different quantities:

- Fix x, take expectation over r.
- Draw x from a distribution P and compute expectation over x.
- Take joint expectation over both x and r.
- Examine the probability that the algorithm returns an incorrect result.
- Examine the probability that the cost exceeds a threshold.

### 10.1. Fixed input, random choices

For a fixed input x, the expected running time is:

\[
\mathbb{E}_{r}[T(x,r)]
\]

For example, randomized quicksort can run on the same array yet produce different partition trees depending on the pivots.

This expectation result does not require the input to be drawn randomly. It only requires a distribution model for the algorithm's choices.

### 10.2. Random input, deterministic algorithm

If the algorithm is deterministic and the input X is a random variable, the running time is:

\[
T(X)
\]

Expectation:

\[
\mathbb{E}_{X}[T(X)]
\]

For example, a deterministic search algorithm can be analyzed under a distribution of query positions.

### 10.3. Both input and algorithm are random

If both X and R are random, the cost is \(T(X,R)\). If X and R are independent:

\[
P(X=x,R=r)=P(X=x)P(R=r)
\]

and the joint expectation is computed over the product space.

If they are dependent, we must use the joint distribution or conditional probability:

\[
P(X=x,R=r)=P(R=r\mid X=x)P(X=x)
\]

We must not multiply the two marginal probabilities without proving independence.

## 11. Adversaries and the order of input selection

The analysis of a randomized algorithm also depends on who or what chooses the input, and when that choice happens.

### 11.1. Adversary choosing before knowing randomness

In the oblivious adversary model, the input or sequence of operations is chosen before the algorithm's random choices are revealed.

The algorithm can use randomness to avoid a fixed input pattern that causes bad behavior. Expectation analysis usually fixes the input and then takes the expectation over internal randomness.

### 11.2. Adaptive adversary

In the adaptive adversary model, the adversary can observe part of the state or previous outputs and then choose the next operation.

In that case, the sequence of operations can depend on random choices that have already occurred. The distribution of the next step is not necessarily independent of the history.

For example, if the adversary observes the data structure after each insertion and chooses the next key based on the current state, we cannot simply assume a fixed, independent key sequence.

### 11.3. Why does the adversary model matter?

An expectation guarantee that holds for inputs chosen beforehand does not automatically hold for inputs chosen adaptively after observing randomness.

When stating a result, one must specify:

- Does the adversary choose the entire input beforehand or piece by piece?
- Does the adversary see the seed or random choices?
- Which intermediate results does the adversary observe?
- Which source of randomness is the analysis taking expectation over?
- Does the bound hold for every fixed input or for every adaptive strategy?

This is part of the mathematical model, not a secondary implementation detail.

## 12. Seeds and pseudorandom number generators

Ordinary computers do not need to generate a fresh physical source for every call to a random function. Many programs use a pseudorandom number generator (PRNG).

A PRNG is a deterministic algorithm that produces a sequence of seemingly random values based on an initial state called a seed.

### 12.1. Seeds

If the same PRNG algorithm and the same seed are used, the program typically produces the same sequence of values. This is useful for reproducing bugs and experiments.

If each run uses a different seed, runs can produce different sequences. However, one should not assume PRNG outputs are perfectly independent random variables; quality depends on the generator and how it is used.

### 12.2. Experimental reproducibility

When benchmarking or testing a randomized algorithm, one should record:

- The PRNG algorithm and library version.
- The seed.
- The data size and generation method.
- The distribution parameters.
- The number of runs.
- The program version and measurement environment.

If one only writes “ran randomly 100 times”, others may not be able to reproduce the same sequence of choices or data.

### 12.3. PRNGs and entropy sources

A typical PRNG is deterministic once the seed is fixed. The seed can be obtained from a clock, the operating system, or another entropy source.

In algorithm analysis, we usually abstract the PRNG as a source of random choices according to the stated model. In security systems, requirements for unpredictability and entropy quality are stricter; a PRNG meant for simulation is not necessarily suitable for cryptographic purposes.

## 13. Example: choosing a random pivot

Suppose an array has five distinct elements ordered by key:

\[
A=[10,20,30,40,50]
\]

The algorithm chooses a pivot by picking one of the five positions uniformly.

Sample space:

\[
\Omega=\{1,2,3,4,5\}
\]

Each outcome has probability 1/5.

Define the events:

- \(A_1\): choosing the smallest element.
- \(A_2\): choosing the largest element.
- \(A_3\): choosing the median element.

We have:

\[
P(A_1)=P(A_2)=P(A_3)=\frac{1}{5}
\]

The event of choosing a pivot at one of the two ends is:

\[
A_{\mathrm{edge}}=\{1,5\}
\]

so:

\[
P(A_{\mathrm{edge}})=\frac{2}{5}
\]

The event of choosing a pivot at one of the three middle positions is:

\[
A_{\mathrm{middle}}=\{2,3,4\}
\]

and:

\[
P(A_{\mathrm{middle}})=\frac{3}{5}
\]

### 13.1. Events and partitioning cost

A pivot near the middle by rank usually produces two more balanced partitions than the smallest or largest pivot. However, a single pivot choice does not by itself determine the entire quicksort running time; subsequent recursive calls involve other random choices.

To analyze the time, we must define a random variable T as the total number of comparisons or total cost. Then we establish a relationship between T and the partitions produced by the pivot.

### 13.2. Multiple pivot choices

If the algorithm chooses pivots independently and uniformly at each call, the probability of a specific sequence of choices equals the product of the component probabilities, provided the choice spaces and selection rules are defined.

However, the partition sizes in the next call depend on the previous pivot. Therefore, the choice spaces at later steps can differ. One must not treat every recursive call as having the same number of choices or the same distribution when the problem size has changed.

## 14. Example: collision events in a hash table

Suppose N keys are hashed into a table with B buckets. To build a simple model, assume each key is mapped independently and uniformly to one of the B buckets.

The sample space for N keys can be described by the tuple:

\[
\Omega=\{0,1,\ldots,B-1\}^{N}
\]

Each outcome is a sequence of N buckets assigned to the keys.

### 14.1. Event that two keys collide

For two distinct keys i and j, the event:

\[
A_{ij}=\{h(i)=h(j)\}
\]

If hash values are independent and uniform, then:

\[
P(A_{ij})=\frac{1}{B}
\]

This is the probability that a specific pair of keys collides.

### 14.2. Number of colliding pairs

Define the indicator variable \(I_{ij}=1\) if pair i,j collides, and 0 otherwise.

Total number of colliding pairs:

\[
X=\sum_{1\le i<j\le N}I_{ij}
\]

Using linearity of expectation:

\[
\mathbb{E}[X]
=\sum_{1\le i<j\le N}\mathbb{E}[I_{ij}]
\]

There are \(N(N-1)/2\) pairs and each pair has probability 1/B, so:

\[
\mathbb{E}[X]=\frac{N(N-1)}{2B}
\]

This argument does not require the pairwise collision indicator variables to be independent; linearity of expectation still holds.

### 14.3. Limitations of the model

The result above relies on the assumption that hash values are independent and uniform. A real-world hash function may not satisfy this model for every set of keys.

If keys are deliberately chosen to collide, probabilities under the random model do not describe that case unless the adversary's key-selection behavior is also modeled.

## 15. Example: random shuffling and permutation distribution

A shuffling algorithm needs to produce permutations with a desired distribution, usually uniform. For n distinct elements, there are n! permutations.

A standard approach is Fisher–Yates:

    shuffle(A):
        for i = n - 1 down to 1:
            j = random_integer(0, i)
            swap(A[i], A[j])

At each step i, the algorithm chooses an index uniformly from 0 to i and swaps. If the generator provides independent and uniform choices on each corresponding range, each final permutation has probability 1/n!.

### 15.1. Sample space of choices

A sequence of choices has the form:

\[
(j_{n-1},j_{n-2},\ldots,j_1)
\]

with:

\[
0\le j_i\le i
\]

The number of choice sequences is:

\[
n(n-1)\cdots2=n!
\]

Each choice sequence determines exactly one permutation. The Fisher–Yates procedure creates a one-to-one mapping between valid choice sequences and permutations, so if all choice sequences are equally likely, all permutations are equally likely.

### 15.2. Why can random modulo be biased?

If we take a uniform integer in [0,R-1] and compute the remainder modulo n, when R is not divisible by n, some remainders have more preimages than others.

For example, R = 8 and n = 3:

- Remainder 0 comes from 0, 3, 6: three cases.
- Remainder 1 comes from 1, 4, 7: three cases.
- Remainder 2 comes from 2, 5: two cases.

The probabilities are not equal. We must use unbiased sampling, such as rejection sampling or an API that generates integers in a range with bias handled.

## 16. Conditional probability along an execution path

Many steps of an algorithm depend on the state produced by earlier steps. Conditional probability is the tool that describes this dependence accurately.

For example, an algorithm samples without replacement from a set of n elements. After selecting k distinct elements, the choice space at the next step has only n-k elements remaining.

If A is the event “element x is chosen at the next step” and B is the event “x has not been chosen before”, then:

\[
P(A\mid B)=\frac{1}{n-k}
\]

under the model of uniform selection over the remaining elements.

### 16.1. Chain rule

For events A1,...,Ak:

\[
P(A_1\cap\cdots\cap A_k)
=P(A_1)P(A_2\mid A_1)\cdots
P(A_k\mid A_1\cap\cdots\cap A_{k-1})
\]

This formula does not require the events to be independent. It describes the probability of a sequence of outcomes using conditional probabilities.

In algorithms, this is the appropriate way to compute the probability of a sequence of pivots, a sampling sequence, or a sequence of states when each later choice depends on prior history.

### 16.2. Probability tree

A multi-step process can be represented by a tree:

- Each node is a state or choice history.
- Each edge is a next outcome.
- Edge labels are conditional probabilities.
- The probability of a path is the product of probabilities along the path.

The tree helps check that the probabilities of a node's child branches sum to 1 and determine the probabilities of specific execution paths.

## 17. Probability of correctness and running time

In the analysis of randomized algorithms, we may care about two different quantities:

1. The probability that the algorithm returns a correct result.
2. The cost or time the algorithm needs to run.

One algorithm may always return a correct result while its running time is a random variable. Another algorithm may run fast but have a small probability of returning an incorrect result.

### 17.1. Las Vegas algorithms

A Las Vegas algorithm always returns a correct result, but its running time may depend on randomness.

We usually analyze:

\[
\mathbb{E}[T(x,R)]
\]

for a fixed input x and random choices R.

Typical examples are certain randomized search algorithms or randomized data structures that have deterministic correctness, while the number of steps depends on random choices.

### 17.2. Monte Carlo algorithms

A Monte Carlo algorithm has a running time bounded by design, but may return an incorrect result with small probability.

We care about the event E = “incorrect result” and its probability:

\[
P(E)
\]

We must specify the type of error:

- One-sided error: can only report false positives or only false negatives.
- Two-sided error: can err in either direction.
- The error probability may depend on the input or be uniformly bounded across all inputs.

We should not call an algorithm “correct with high probability” without defining the error event and the model under which probability is taken.

### 17.3. Reliability across multiple runs

If a Monte Carlo algorithm has independent error probability p per run, with p < 1/2 and each run targeting the same correct answer, repeating r times and taking the majority can reduce the error probability. The specific reduction depends on the number of runs, the voting rule, and the independence assumption.

If runs share the same seed or use dependent samples, we must not automatically apply formulas for independent trials.

## 18. Defining events to match the analysis question

Before computing a probability, write the event in precise language.

Examples:

- A: the pivot lies in the middle half by rank.
- B: at least one pair of keys hashes to the same bucket.
- C: the algorithm returns an incorrect result.
- D: the number of comparisons exceeds threshold q.
- E: the running time is greater than limit L.
- F: a query finds the key at position i.
- G: the generator produces a specific permutation.

Events should be defined over an already specified sample space. Avoid using the phrase “bad case” without specifying which set of outcomes is considered bad.

### 18.1. Performance events

If T is a random variable representing the number of operations, the event “exceeding threshold q” is:

\[
A=\{T>q\}
\]

The probability:

\[
P(T>q)
\]

can be more useful than the expectation if the system has a latency limit or computational budget.

### 18.2. Correctness events

If R is the random outcome of the algorithm, we can define:

\[
E=\{r:\text{the algorithm on input } x \text{ with } r \text{ returns an incorrect result}\}
\]

Then the error probability on a fixed input x is \(P_R(E)\).

If we want a guarantee for all inputs, we must examine the bound:

\[
\sup_x P_R(E\mid X=x)
\]

or an equivalent statement under the model. A small average error probability over a data distribution does not necessarily guarantee a small error probability on every individual input.

## 19. Probabilistic models and limitations of conclusions

A correct calculation within a model may still fail to describe a real system accurately if the assumptions are unsuitable.

### 19.1. Independence

Assuming choices are independent often simplifies calculations. However, if later choices depend on the state or earlier choices, conditional probability must be used.

### 19.2. Uniform distribution

The uniform selection assumption is common, but must be guaranteed by the number generation algorithm or the input model. A random function with unspecified behavior is not enough to prove uniformity.

### 19.3. Finite sample space

If the model omits system failures, malformed data, or cases where the algorithm does not terminate, the conclusions apply only to the chosen sample space. This scope must be stated.

### 19.4. Adversary model

A probabilistic result may depend on whether the input is chosen before randomness is known or chosen adaptively. The information order must be stated.

### 19.5. Real-world data

Production data may have skewed distributions, correlations, periodicity, or change over time. A uniform distribution assumed in a theoretical problem does not automatically reflect real data.

## 20. Workflow for building a probability model

When starting a probabilistic analysis problem, follow this sequence:

1. Identify the question: do we need error probability, expected time, number of collisions, or threshold-exceedance probability?
2. Identify the experiment or random process.
3. List the possible elementary outcomes.
4. Construct the sample space \(\Omega\).
5. Determine the probability of each outcome or the rule for generating outcomes.
6. Define the events relevant to the question.
7. Check whether the outcomes are equally likely.
8. Determine whether the steps are independent or dependent.
9. Distinguish randomness from the input, the algorithm, and the environment.
10. If there are multiple sources, specify the joint distribution or independence conditions.
11. Determine whether the adversary chooses data beforehand or adaptively.
12. Define random variables for cost or output.
13. Compute probabilities or expectations according to the exact model.
14. State assumptions and limitations when interpreting the results.

### 20.1. Model description template

A model can be written concisely following this template:

- **Input:** is x fixed or drawn from which distribution?
- **Source of randomness:** which choices r does the algorithm use?
- **Sample space:** which outcomes does \(\Omega\) consist of?
- **Distribution:** how are probabilities assigned to outcomes?
- **Event:** what is the event to be analyzed?
- **Random variable:** what does the quantity T or X measure?
- **Dependence assumptions:** are steps independent or do they use conditional probability?
- **Adversary:** is the input chosen before or after observing randomness?
- **Conclusion:** within what scope does the probability bound, expectation, or error probability apply?

## 21. Common mistakes

1. **Incomplete sample space enumeration.** Omitting failure cases or valid outcomes makes the denominator wrong.
2. **Assuming all elementary outcomes are equally likely.** This must be proven, not inferred from listing them.
3. **Confusing an outcome with an event.** An outcome is a single possibility; an event is a set of possibilities.
4. **Confusing mutually exclusive events with independent events.** Mutual exclusivity usually makes two events dependent if both have positive probability.
5. **Adding probabilities while forgetting the intersection.** For non-mutually-exclusive events, the intersection probability must be subtracted.
6. **Multiplying probabilities without checking independence.** Use conditional probability when steps are dependent.
7. **Calling data random without stating a distribution.** Expectation cannot be computed clearly if the model is unspecified.
8. **Confusing input randomness with internal randomness.** Two sources create two different sample spaces.
9. **Treating a PRNG as a physical random source.** A PRNG determines its sequence once the seed and state are fixed.
10. **Omitting the seed in experiments.** Results are hard to reproduce without recording the random generation configuration.
11. **Using modulo without checking bias.** Taking remainders can make indices unequally likely.
12. **Assuming choices are independent when sampling without replacement.** Later step probabilities change with history.
13. **Not distinguishing expectation from threshold-exceedance probability.** A small expectation does not automatically yield a high-probability bound.
14. **Not specifying the adversary.** Guarantees for inputs chosen beforehand may not apply to adaptive inputs.
15. **Ignoring cases where the algorithm returns wrong answers.** An error event must be defined if the algorithm has a nonzero error probability.
16. **Treating theoretical models as guaranteed descriptions of production data.** Assumptions must be checked against real data and environments.

## 22. Self-check exercises

### Exercise 1: Sample space

An algorithm chooses uniformly one of the four indices 0, 1, 2, 3. Write the sample space.

**Answer:**

\[
\Omega=\{0,1,2,3\}
\]

Each outcome has probability 1/4 by the uniform selection assumption.

### Exercise 2: Events

With the sample space in Exercise 1, what is the event of choosing an even index and what is its probability?

**Answer:**

\[
A=\{0,2\}
\]

Because two of the four equally likely indices are favorable:

\[
P(A)=\frac{2}{4}=\frac12
\]

### Exercise 3: Complement

An algorithm chooses uniformly a number from 1 to 10. Event A is choosing a number greater than 7. Compute the probability of A and its complement.

**Answer:**

\[
A=\{8,9,10\},\quad P(A)=3/10
\]

The complement has seven outcomes, so \(P(A^c)=7/10=1-P(A)\).

### Exercise 4: Addition rule

Roll a fair die. A is rolling an even number, B is rolling a number greater than 4. Compute \(P(A\cup B)\).

**Answer:**

A = {2,4,6}, B = {5,6}, intersection = {6}. Therefore:

\[
P(A\cup B)=3/6+2/6-1/6=4/6=2/3
\]

### Exercise 5: Conditional probability

A box has two red cards and one blue card. Draw one red card first without replacement. What is the probability that the second card is red?

**Answer:**

After drawing one red card, one red and one blue remain. The probability the next card is red is 1/2.

### Exercise 6: Independence

Flip a fair coin twice. A is heads on the first flip, B is heads on the second flip. Are A and B independent?

**Answer:**

Yes. \(P(A)=P(B)=1/2\) and \(P(A\cap B)=1/4=P(A)P(B)\).

### Exercise 7: Indicator variable

I equals 1 if a key is chosen among n positions uniformly and 0 otherwise. A is the event of choosing within a specific set of k positions. Compute \(\mathbb{E}[I]\).

**Answer:**

\[
\mathbb{E}[I]=P(A)=k/n
\]

with 0 ≤ k ≤ n.

### Exercise 8: Multiple independent choices

An algorithm flips a fair coin three times. What is the probability all three flips are heads?

**Answer:**

The flips are independent, so:

\[
P(HHH)=\frac12\cdot\frac12\cdot\frac12=\frac18
\]

### Exercise 9: Choosing a pivot

An array has seven distinct elements and the algorithm chooses a pivot uniformly. What is the probability of choosing the element with the fourth rank?

**Answer:**

There are seven equally likely positions and only one position has the fourth rank, so the probability is 1/7.

### Exercise 10: Hash collision

Two keys are mapped independently and uniformly to B buckets. What is the probability they collide?

**Answer:**

After fixing the bucket of the first key, the second key must land in that exact bucket. The probability is 1/B.

### Exercise 11: Source of randomness

The input to quicksort is fixed, but the pivot is chosen randomly. Which source is the expected time taken over?

**Answer:**

The expectation is taken over the internal pivot choices of the algorithm, with the input held fixed.

### Exercise 12: PRNG

Two runs use the same PRNG and the same seed. What typically happens if the program calls the random functions in the same order?

**Answer:**

Because the PRNG is deterministic, it typically generates the same sequence of values and the same random choices. This supports reproducing experiments and bugs.

### Exercise 13: Modulo bias

An integer is chosen uniformly from 0 to 7 and taken modulo 3. Are the probabilities of getting remainders 0, 1, 2 equal?

**Answer:**

No. Three values produce remainder 0, three values produce remainder 1, and two values produce remainder 2. The probabilities are 3/8, 3/8, and 2/8, respectively.

### Exercise 14: Adaptive adversary

If an adversary observes earlier random outcomes and then chooses the next input, can we directly apply the analysis for an input fixed before execution?

**Answer:**

No. The input sequence can depend on the random history. One must model the adaptive strategy and the corresponding conditional probabilities.

## 23. Conclusion on sample spaces, events, and sources of randomness

The sample space \(\Omega\) lists the possible elementary outcomes; an event is a subset of the sample space; probability assigns a value from 0 to 1 to each event according to the axioms. Set operations, the addition rule, the multiplication rule, and conditional probability help describe relationships between events. Random variables map outcomes to measurable quantities, such as the number of comparisons, number of collisions, or running time.

In algorithm analysis, sources of randomness can come from input data, internal choices of the algorithm, data structures/libraries, or the environment. One must separate these sources to determine the right sample space and expectation operation. If multiple steps depend on each other, use conditional probability instead of assuming independence. If results are generated by a PRNG, the seed and generator configuration help reproduce experiments; they do not by themselves prove that the output sequence is perfectly uniform or independent.

A probabilistic conclusion is meaningful only within the scope of the stated model. Before computing an error probability or expected running time, specify what outcomes can occur, which distribution is assumed, which events are being measured, and who has control over choosing the input. This is the foundation so that analyses of expectation, randomized algorithms, and success probabilities can be clearly proven.
