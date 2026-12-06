# Distinguishing randomized algorithms from random-input analysis

When analyzing an algorithm, the word “random” can refer to two completely different things:

1. **A randomized algorithm** uses random choices internally during execution, such as choosing a random pivot, sampling, or branching on a random bit.
2. **Random-input analysis** assumes the input data is drawn according to a specified probability distribution, and then computes the average cost of the algorithm over that distribution. The algorithm itself may be completely deterministic.

These two concepts are independent. A deterministic algorithm can still be analyzed on random inputs. A randomized algorithm can still be analyzed on each fixed input, including an input chosen by an adversary. It is also possible to have both random inputs and internal random choices in the algorithm at the same time.

To avoid confusion, we must clearly identify **where the randomness lies**: in the input data, in the algorithm's decisions, or in both. Only then do we choose the quantity to analyze: worst-case time, expected time on a fixed input, average-case time over an input distribution, error probability, or a high-probability guarantee.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, the learning scope is: “Analyze algorithm correctness, time and space using asymptotic notation, loops, recurrences, amortized and probabilistic analysis, lower bounds, complexity, parallel algorithms, I/O costs and empirical measurement.” This content combines correctness, time, and space analysis, asymptotic notation, recurrences, amortized and probabilistic analysis, lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement. This lesson belongs to the **Randomized Algorithms** chapter and focuses on distinguishing an algorithm's random choices from probabilistic assumptions about the input.

After this lesson, you will be able to:

- Identify whether the source of randomness comes from the data or from the algorithm.
- Write the correct expected cost for a deterministic algorithm on a random input.
- Write the correct expected cost of a randomized algorithm on a fixed input.
- Distinguish worst-case time, expected time, and average-case time over an input distribution.
- Explain why a deterministic algorithm can have good average-case time yet poor worst-case time.
- Explain why a randomized algorithm can achieve good expected time on every fixed input.
- Distinguish Las Vegas and Monte Carlo algorithms.
- Analyze the QuickSort example with a deterministic pivot and a random pivot.
- State assumptions about the input distribution, independence, and adversary model clearly.
- Present probabilistic analysis results without conflating expectation and high-probability guarantees.

## 1. Two different sources of randomness

Let us begin by treating the input and the algorithm as two separate components.

Let x be a specific input. For a deterministic algorithm A, the same x always leads to the same sequence of operations and the same cost under the chosen model. We denote:

\[
T_A(x)
\]

as the running time of A on x.

For a randomized algorithm, the execution outcome also depends on the random bits R used during execution. We denote:

\[
T_A(x,R)
\]

as the running time when the input is x and the random choices are R.

The distribution of R is usually modeled using independent, fair bits or a uniform choice over a finite set. This assumption must be stated explicitly in the proof.

### 1.1. Random input

If a deterministic algorithm A receives an input X drawn from a distribution D, the running time becomes a random variable because X is a random variable:

\[
T_A(X)
\]

The average cost over distribution D is:

\[
\boxed{\mathbb{E}_{X\sim D}[T_A(X)]}
\]

The algorithm does not need to generate random numbers. The randomness lies solely in how the data is chosen.

For example: QuickSort always chooses the first element as the pivot. If the input is a uniformly random permutation of n distinct keys, the relative position of the first pivot is random. We can compute the expected number of comparisons over this permutation distribution.

### 1.2. Randomized algorithm on a fixed input

If the input x is held fixed while the algorithm uses random bits R, the running time is a random variable with respect to R:

\[
T_A(x,R)
\]

The expected time on that specific input x is:

\[
\boxed{\mathbb{E}_{R}[T_A(x,R)]}
\]

There is no need to assume the input x is chosen randomly. We can analyze any input that is fixed before the algorithm draws its random choices.

For example: QuickSort chooses a pivot uniformly at random from the current subarray. For any fixed input order consisting of distinct keys, the expected number of comparisons is O(n log n).

### 1.3. Both the input and the algorithm are random

If X is drawn from distribution D and the algorithm also uses R, the cost depends on both:

\[
T_A(X,R)
\]

If X and R are independent, the overall expectation can be written as:

\[
\mathbb{E}_{X\sim D}\left[
  \mathbb{E}_{R}[T_A(X,R)\mid X]
\right]
\]

This is a combined analysis. The result depends on both the input distribution D and the algorithm's random number generation rule.

If X and R are not independent, their joint distribution must be specified. One must not arbitrarily split the expectation into two independent parts when the independence assumption does not hold.

## 2. Table distinguishing the models

Problems can be classified using two independent questions:

- Does the algorithm use internal random choices or not?
- Is the input treated as fixed or drawn according to a probability distribution?

| Algorithm type | Input model | Commonly analyzed quantity |
|---|---|---|
| Deterministic | Fixed input, worst-case considered | \(\max_x T_A(x)\) |
| Deterministic | Input according to distribution D | \(\mathbb{E}_{X\sim D}[T_A(X)]\) |
| Randomized | Each input x fixed beforehand | \(\mathbb{E}_{R}[T_A(x,R)]\), then optionally taking the maximum over x |
| Randomized | Input according to D and algorithm uses R | \(\mathbb{E}_{X,R}[T_A(X,R)]\), with a specified joint distribution |

This table shows that “random” is not a single type of analysis. We must state clearly whether we are randomizing the algorithm, randomizing the input, or both.

### 2.1. Short example to distinguish them

Suppose we have a sequence of n integers.

- If the program always picks the first element as the pivot, the program is deterministic. If we assume the sequence is a random permutation, that is random-input analysis.
- If the program picks the pivot by drawing an index uniformly at random, the program is randomized. We can keep the input sequence fixed and take expectation over the pivot draws.
- If the data is generated randomly and the program also draws the pivot randomly, both sources of randomness are present.

We should not refer to all three cases simply as “the algorithm runs randomly,” because doing so obscures the assumptions required for the proof.

## 3. Average-case analysis over inputs for a deterministic algorithm

For a deterministic algorithm A, the cost on input x is a fixed function \(T_A(x)\). Worst-case analysis considers the input that maximizes the cost:

\[
T_{\text{worst}}(n)=
\max_{x:\,|x|=n}T_A(x)
\]

Average-case analysis requires a distribution D over inputs of size n:

\[
T_{\text{avg},D}(n)=
\mathbb{E}_{X\sim D,\ |X|=n}[T_A(X)]
\]

The same algorithm can have different average-case times if different input distributions are chosen.

### 3.1. The distribution must be stated

The statement “the algorithm has average-case time O(n log n)” is incomplete without stating which distribution the input is drawn from.

Some assumptions that may be encountered:

- All permutations of n distinct elements are equally likely.
- Each element is generated independently from the same distribution.
- Keys are chosen uniformly from a finite domain.
- Graphs are drawn from a specific graph-generation model.
- Real-world data follows a distribution estimated from observations.

These assumptions are not equivalent. For example, “uniform permutation” concerns the ordering of a fixed set of keys; “independent, uniformly distributed keys” concerns the value of each element. The two models can lead to different probabilities.

### 3.2. A good average case does not eliminate the worst case

Suppose an algorithm has O(n log n) average time under distribution D, yet has certain special inputs that make it run in \(\Theta(n^2)\).

The average-case conclusion only states that inputs under D, weighted by their probabilities, produce an expected cost at the proven level. It does not say that every input runs fast.

If an application may receive arbitrary user-submitted data, distribution D might not reflect real-world data. In that case, one must also report the worst-case bound or choose an algorithm with a more suitable guarantee.

### 3.3. Example: direct insertion into an array

The insertion sort algorithm may have to shift many elements when inserting a key toward the front.

- For a sequence already in ascending order, the number of shifts is nearly 0 and the time is \(\Theta(n)\).
- For a sequence in descending order, each new element may have to pass almost all preceding elements; the total number of shifts is \(\Theta(n^2)\).
- For a uniformly random permutation of distinct keys, the expected number of inversions is \(n(n-1)/4\), so the expected number of shifts is of order \(\Theta(n^2)\).

This example shows that average-case time depends on the distribution. “Data usually looks scrambled” is not a sufficiently precise probabilistic model to prove a bound.

## 4. Analyzing a randomized algorithm on a fixed input

For a randomized algorithm A, fix x before drawing the random bits. We consider:

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

This is the expected running time of the algorithm on x. To obtain a guarantee for all inputs of size n, we consider:

\[
\boxed{
T_{\text{expected-worst}}(n)=
\max_{|x|=n}\mathbb{E}_{R}[T_A(x,R)]
}
\]

This notation means: for each fixed input, take the expectation over the random choices; then choose the input with the largest expectation.

If the quantity above is O(f(n)), we have an expected time guarantee of O(f(n)) for every input of size n, under the stated random model.

### 4.1. No random input is needed

The input can be:

- A sorted sequence.
- A reversed sequence.
- Adversarially constructed data.
- A graph with a special structure.
- A deliberately chosen case.

As long as the input is fixed prior to the random choices and the proof takes expectation over the proper source R, we can still perform expected-time analysis.

### 4.2. A single run can be slow

A good expectation does not mean every run is fast. Some sequences of random choices can produce an execution path that takes a long time.

For example, QuickSort with a random pivot has expected time O(n log n) on a fixed input, but if every pivot happens to be the smallest or largest element in the current subarray, the recursion depth and number of comparisons can reach \(\Theta(n^2)\).

Therefore, one must distinguish:

- **Expectation:** the average over the algorithm's random outcomes.
- **High probability:** the probability that the algorithm exceeds a cost threshold is very small.
- **Bound for every run:** every sequence of random bits is bounded by a limit.

These three types of guarantees cannot substitute for one another.

## 5. Central example: deterministic QuickSort and randomized QuickSort

QuickSort is a clear example showing that the same family of algorithms can be analyzed under two different sources of randomness.

Suppose there are n distinct keys. At each partition step, the algorithm chooses a pivot, moves smaller keys to one side and larger keys to the other side, and then recurses on the two subarrays.

### 5.1. Deterministic QuickSort choosing the first element

The deterministic version always chooses the first element of the subarray as the pivot.

If the input is already sorted in ascending order, the pivot at each step is the smallest element of the current subarray. The two subarrays after partitioning have sizes 0 and n-1.

The number of comparisons satisfies:

\[
C(n)=C(n-1)+(n-1),\qquad C(0)=0
\]

Expanding:

\[
\begin{aligned}
C(n)
&=(n-1)+(n-2)+\cdots+1\\
&=\frac{n(n-1)}2
\end{aligned}
\]

Therefore:

\[
\boxed{C(n)=\Theta(n^2)}
\]

This is a fixed input that triggers the worst case for the first-element pivot version.

### 5.2. Deterministic QuickSort on a random permutation

Now still use the version that picks the first element, but assume the input is a uniformly random permutation of n distinct keys.

Because the input order is random, the first element has a uniform rank among positions 1 through n. The pivot can be the smallest, largest, or in the middle with corresponding probabilities.

After partitioning, the relative order within each subarray still retains the symmetry needed to apply the recursive argument. Therefore, the sizes of the two subarrays have the same distribution as when the pivot is chosen uniformly at random by rank.

We can analyze the expectation using a recurrence:

\[
E[C_n]
=
n-1+\frac1n\sum_{k=0}^{n-1}
\left(E[C_k]+E[C_{n-1-k}]\right)
\]

Since the two sums are symmetric:

\[
E[C_n]
=
n-1+\frac2n\sum_{k=0}^{n-1}E[C_k]
\]

The solution has order:

\[
\boxed{E[C_n]=\Theta(n\log n)}
\]

This is **random-input analysis of a deterministic algorithm**. The algorithm draws no random numbers; the randomness assumption lies in the ordering of the data.

### 5.3. Randomized QuickSort on a fixed input

Another version chooses the pivot by drawing an index uniformly at random within the current subarray.

For any fixed input consisting of distinct keys, every pivot rank from smallest to largest has the same probability. Thus, the expectation recurrence has the form:

\[
E[C_n]
=
n-1+\frac1n\sum_{k=0}^{n-1}
\left(E[C_k]+E[C_{n-1-k}]\right)
\]

The solution is still:

\[
\boxed{E[C_n]=\Theta(n\log n)}
\]

This time, the input does not need to be random. The source of randomness lies in the algorithm's pivot selection decision.

### 5.4. Exact formula using indicator variables

The expected number of comparisons of randomized QuickSort can be computed using indicator variables.

Sort the keys in ascending order of rank:

\[
z_1<z_2<\cdots<z_n
\]

For each pair \(i<j\), let:

\[
I_{ij}=
\begin{cases}
1,&\text{if }z_i\text{ and }z_j\text{ are compared}\\
0,&\text{otherwise}
\end{cases}
\]

The total number of comparisons is:

\[
C_n=\sum_{1\leq i<j\leq n}I_{ij}
\]

Two keys \(z_i,z_j\) are compared when one of them is the first pivot chosen among the group of keys with ranks from i to j. If a key lying between them is chosen first, the two keys go into different branches and are never directly compared with each other.

In the group of \(j-i+1\) keys, each key has an equal chance of being chosen first. Only the two endpoints cause the pair i,j to be compared, so:

\[
\Pr(I_{ij}=1)=\frac{2}{j-i+1}
\]

Using linearity of expectation:

\[
\begin{aligned}
E[C_n]
&=\sum_{1\leq i<j\leq n}E[I_{ij}]\\
&=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n
\end{aligned}
\]

Where:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

is the harmonic number and \(H_n=\Theta(\log n)\). Hence:

\[
E[C_n]=\Theta(n\log n)
\]

This formula holds for QuickSort choosing a uniformly random pivot on a fixed input with distinct keys. It also describes the expectation of the first-pivot version when the input is a uniformly random permutation.

### 5.5. Comparing the two conclusions

| Version | Assumption | Conclusion |
|---|---|---|
| First pivot, deterministic | Sorted input | \(\Theta(n^2)\) |
| First pivot, deterministic | Uniformly random permutation | Expected \(\Theta(n\log n)\) |
| Uniformly random pivot | Every fixed input with distinct keys | Expected \(\Theta(n\log n)\) |
| Uniformly random pivot | Random choice sequence always picks an extremum | Can run in \(\Theta(n^2)\) |

The two middle rows have the same expected order but rely on two different probabilistic assumptions. This is precisely what must be stated clearly when presenting results.

## 6. Expected time and high-probability time

An expected bound is a statement about the average of a random variable. It does not automatically tell us the probability that a single run exceeds a specific threshold.

Suppose a random cost T is non-negative and:

\[
\mathbb{E}[T]\leq \mu
\]

Markov's inequality states that for all a > 0:

\[
\Pr(T\geq a\mu)\leq\frac1a
\]

This is one way to convert an expected bound into a probability bound, though it is often quite loose.

A stronger high-probability proof might show:

\[
\Pr(T>c f(n))\leq n^{-k}
\]

for positive constants c,k. Then the probability that the time exceeds c f(n) decreases polynomially in n.

### 6.1. Do not infer a high-probability guarantee solely from expected O

From \(\mathbb{E}[T]=O(n\log n)\), we cannot automatically conclude that every run takes O(n log n) time, or that the probability of a slow run is tiny.

To obtain a high-probability guarantee, one must additionally prove a tail bound using appropriate tools, such as Chernoff bounds, Hoeffding's inequality, or martingale analysis when the applicability conditions are met.

### 6.2. Repeating an algorithm to reduce error probability

For a Monte Carlo algorithm, one can run it independently multiple times to reduce the probability of an incorrect answer, if the problem structure allows combining the results properly.

For example, if each run has error probability at most 1/3 and the runs are independent, taking the majority of an odd number of runs can make the error probability decrease exponentially in the number of repetitions, by Chernoff's inequality.

One must clearly determine:
- Whether the runs are truly independent.
- Whether results are combined by majority, OR, AND, or another check.
- Whether the combination method preserves correctness.
- The additional cost incurred by repetition.

Not every randomized algorithm can have its error reduced by simple majority voting.

## 7. Las Vegas and Monte Carlo algorithms

Randomized algorithms are commonly divided into two groups based on how they handle correctness.

### 7.1. Las Vegas

A Las Vegas algorithm always returns a correct result, but its running time depends on the random choices.

Characteristics:

- For every valid input, the returned result is always correct.
- The number of steps or running time is a random variable.
- One typically analyzes the expected time or the probability of exceeding a threshold.
- An unusually long run may occur, depending on the algorithm.

A randomized search algorithm that includes a step to verify the result before accepting it can be Las Vegas: it may try multiple times, but only returns once the answer has been verified.

### 7.2. Monte Carlo

A Monte Carlo algorithm has a running time bounded under the stated model, but has a nonzero probability of returning an incorrect answer.

A guarantee typically has the form:

\[
\Pr_R[A(x;R)\text{ answers incorrectly}]\leq\delta
\]

for every fixed input x, where \(\delta\) is the maximum error probability.

There are two common types of error:

- **One-sided error:** can only answer incorrectly in one direction; one type of outcome is always verified to be correct.
- **Two-sided error:** can answer incorrectly in both directions, but the error probability is bounded.

### 7.3. Comparison

| Property | Las Vegas | Monte Carlo |
|---|---|---|
| Output | Always correct | May be wrong with bounded probability |
| Time | Random | Usually has a predetermined time bound or a stated expected bound |
| Analyzed quantities | Expected time, probability of running long | Error probability, time, sometimes both |
| Usage | Accepts variable time to maintain absolute correctness | Accepts a small error probability to obtain favorable time or resources |

This naming describes the relationship between correctness and time, not merely whether the program uses a random number generator.

### 7.4. Separating the two guarantees

An algorithm can have both a time guarantee and an error guarantee. For example, one may need to prove simultaneously:

\[
\Pr_R[\text{answers incorrectly}]\leq\delta
\]

and:

\[
\Pr_R[T_A(x,R)>t]\leq\varepsilon
\]

These two probabilities answer two different questions. Error probability is not the probability of running slowly.

## 8. Input distributions and adversary models

When analyzing a randomized algorithm, whether the input is chosen before or after knowing the random choices can change the conclusion.

### 8.1. Adversary fixing the input beforehand

In the oblivious adversary model, the adversary chooses x before the algorithm draws the random bits. Then the algorithm uses R on input x.

The guarantee is usually written as:

\[
\forall x,\quad
\mathbb{E}_{R}[T_A(x,R)]\leq f(|x|)
\]

or:

\[
\forall x,\quad
\Pr_R[A(x;R)\text{ is wrong}]\leq\delta
\]

This is a strong guarantee per fixed input.

### 8.2. Adversary observing random choices

In the adaptive adversary model, the adversary can observe part of the random choices or execution state and then choose the next action.

In that case, the input or sequence of operations can depend on R. One cannot automatically use a proof meant for a fixed input independent of R.

A randomized hashing structure, for instance, may have a good guarantee if the keys are fixed before the secret hash function is chosen. If the adversary knows the hash function first and then chooses keys to cause collisions, the guarantee model is different.

### 8.3. Expectation over input vs. over random bits

The following two expressions are not the same:

\[
\max_x\mathbb{E}_R[T(x,R)]
\]

and:

\[
\mathbb{E}_R\left[\max_xT(x,R)\right]
\]

The first expression allows choosing a fixed input and then taking the expectation over the random bits. The second expression takes the maximum over inputs after a specific outcome R is known, thus describing a stronger adversary capability.

In all cases:

\[
\max_x\mathbb{E}_R[T(x,R)]
\leq
\mathbb{E}_R[\max_xT(x,R)]
\]

One should not swap the maximum and expectation operators in a proof.

## 9. Another example: randomized hashing and random data

Hash tables typically use a hash function to map keys into slots. A collision occurs when two keys are mapped to the same position.

There are two different analysis models.

### 9.1. Random hash function, fixed key set

We fix the key set S beforehand. The algorithm chooses a hash function h from a hash family according to a specified distribution.

The lookup cost or number of collisions becomes a random variable with respect to h:

\[
\mathbb{E}_{h}[T(S,h)]
\]

If the hash family satisfies an appropriate universality property, we can prove an expected bound on the number of collisions or chain length under the specified load model.

Here, the source of randomness is the choice of hash function. The key set does not need to be random.

### 9.2. Fixed hash function, random keys

We choose a fixed hash function h, and then assume the input keys are generated according to distribution D.

The average cost is:

\[
\mathbb{E}_{X\sim D}[T(X,h)]
\]

This is random-input analysis. A specific hash function may perform well on distribution D yet perform very poorly on a deliberately constructed set of keys.

### 9.3. What needs to be reported

When analyzing a hash table, state clearly:

- Which hash family is chosen.
- The distribution for choosing function h.
- Whether the key set is fixed or random.
- The load factor of the table.
- The collision resolution model.
- Whether an adversary knows the hash function before choosing keys.

If these assumptions are missing, the statement “O(1) expected lookup” may be interpreted more broadly than what the proof actually guarantees.

## 10. Expectation analysis using indicator variables

A useful tool when counting randomized operations is the indicator variable.

For an event E, define:

\[
I_E=
\begin{cases}
1,&\text{if E occurs}\\
0,&\text{if E does not occur}
\end{cases}
\]

Then:

\[
\mathbb{E}[I_E]=\Pr(E)
\]

If the total cost is the number of times the events occur:

\[
X=\sum_{i=1}^{m}I_i
\]

then linearity of expectation gives:

\[
\boxed{\mathbb{E}[X]=\sum_{i=1}^{m}\mathbb{E}[I_i]}
\]

An important property is that the indicator variables do not need to be independent to apply linearity of expectation.

### 10.1. Collision counting example

Suppose m keys are mapped independently and uniformly into a table with M slots. For each pair of keys i,j, let \(I_{ij}=1\) if the two keys collide.

If the hash positions are independent and uniform, the probability that a pair collides is:

\[
\Pr(I_{ij}=1)=\frac1M
\]

The total number of colliding pairs is:

\[
X=\sum_{i<j}I_{ij}
\]

Therefore:

\[
\mathbb{E}[X]
=
\binom m2\frac1M
=
\frac{m(m-1)}{2M}
\]

This is an expectation over random hash position choices when the key set is fixed and the hashing model satisfies the stated assumptions.

### 10.2. Independence among all indicator variables is not required

The collision events of pairs can depend on one another. For example, if key A collides with B and B collides with C in a table with finitely many slots, the probability that A collides with C is also affected.

However, to compute the expectation of the sum X, linearity still applies. Independence is typically needed for stronger probability inequalities, not for this step of summing expectations.

## 11. Expectation of total cost and conditional steps

A randomized algorithm may execute multiple steps, each depending on the previous state. In that case, conditional expectation and the law of iterated expectations can be used.

If X is a random variable and Y is information about the state, we have:

\[
\mathbb{E}[X]
=
\mathbb{E}[\mathbb{E}[X\mid Y]]
\]

This allows analyzing the algorithm by its first random choice, and then computing the expected cost of the remaining branches.

### 11.1. Form of an expectation recurrence

For QuickSort, the random pivot determines the sizes of the two subproblems. If the pivot has rank k, the cost consists of n-1 partitioning comparisons and the cost of the two subproblems.

Taking expectation over k gives the recurrence:

\[
E[C_n]=n-1+\frac1n\sum_{k=0}^{n-1}
(E[C_k]+E[C_{n-1-k}])
\]

This is an expectation recurrence: the subproblem states are determined by the random variable k.

### 11.2. Do not replace expectation by picking the average size

A common mistake is taking the expected subproblem size and plugging it into a nonlinear cost function as if:

\[
\mathbb{E}[f(X)]=f(\mathbb{E}[X])
\]

This is generally false.

For example, the cost of a recursion tree depends on the sum of costs of both branches. One must take the expectation of the entire expression over all values of k, or use an appropriate theorem, rather than simply substituting the average branch size into the formula.

## 12. Assumptions about the random number generator

In theoretical proofs, R is usually treated as an ideal random source with the stated distribution. In real programs, we typically use a pseudorandom number generator.

A pseudorandom generator produces a sequence of numbers from an initial state or seed. With the same seed and the same algorithm, the sequence is usually reproducible for debugging and repeating experiments.

### 12.1. Theoretical model and implementation

When proving that the pivot is chosen uniformly, one must ensure that index selection does not introduce modulo bias. For example, taking a random integer and using the remainder modulo the array size can make the probabilities of indices not quite equal if the source number range is not divisible by the size.

One can use rejection-adjusted uniform sampling or a library function that guarantees the appropriate distribution.

### 12.2. Seed and reproducibility

Recording the seed helps reproduce a specific run. This is useful when:

- A run produces an unusual result.
- A benchmark has high variance.
- Two versions of an algorithm need to be compared on the same sequence of choices.
- A bug needs to be reproduced during testing.

If each run uses a different seed without recording it, experimental comparisons can be difficult to explain.

### 12.3. Randomness for performance and randomness for security

A generator sufficient for shuffling pivots for performance goals is not necessarily suitable for security. If an adversary can predict the seed or sequence of numbers, they can try to predict the algorithm's choices.

The random source must be chosen according to the threat model and goal. Theoretical complexity analysis usually assumes independent, uniform choices; the implementation must check whether the generator adequately meets those assumptions.

## 13. Distinguishing correctness from data probability

If a deterministic algorithm is correct on every input, random inputs do not change its correctness. Probability only affects the cost if the running time depends on the data.

Conversely, a Monte Carlo algorithm can return an incorrect answer on a fixed input due to random choices. In that case, we must analyze the error probability with respect to R, rather than merely saying the input is “typical.”

At least three questions should be separated:

1. **Is it correct on every input?** This is deterministic correctness.
2. **With what probability is it correct on each fixed input?** This is the probabilistic guarantee of a randomized algorithm.
3. **What is the average cost under an input distribution?** This is random-input analysis.

An algorithm can have guaranteed exact results yet expected running time; or it can have bounded running time yet a small error probability. Those are distinct properties.

## 14. How to read and present an analysis result

When reading a claim such as “the algorithm runs in O(n log n) on average,” check:

- Is the input fixed or drawn from a distribution?
- If random, which distribution is used?
- Does the algorithm draw random bits or not?
- If so, are the choices independent and uniform?
- Is the expectation taken over X, over R, or both?
- Is the bound over all inputs, averaged over D, or only on a specific dataset?
- Does the adversary choose the input before or after observing random choices?
- Does the claim refer to time, space, number of comparisons, or error probability?
- Is this an expected bound or a high-probability bound?

### 14.1. Presentation template for a deterministic algorithm on random input

A clear conclusion can be written as:

> Algorithm A is deterministic. Assume the input is a permutation chosen uniformly from all n! permutations of n distinct keys. The expected number of comparisons of A is O(n log n). On an arbitrary fixed input, the worst-case time can still be O(n²).

### 14.2. Presentation template for a randomized algorithm on fixed input

A clear conclusion can be written as:

> Algorithm B chooses each pivot uniformly at random within the current subarray. For every fixed input consisting of n distinct keys, the expected number of comparisons over the pivot choices is O(n log n). An unfavorable sequence of choices can still lead to O(n²) comparisons.

Both templates can yield the same expected order but differ in the source of probability and the scope of the guarantee.

## 15. Common reasoning errors

### 15.1. Calling random data a randomized algorithm

A program that does not use randomness is still a deterministic algorithm, even if the input data is generated by a random number generator.

### 15.2. Calling expected time worst-case time

An expected bound does not bound every run. One must explicitly state that sequences of random bits may exist that cause the algorithm to run longer.

### 15.3. Failing to state the input distribution

The average over uniform permutations differs from the average over partially ordered data, data with many duplicate keys, or data collected from a real-world system.

### 15.4. Arbitrarily assuming choices are independent

A proof that relies on probabilistic independence must verify that the generator or sampling mechanism actually satisfies that assumption. Independence cannot be inferred merely because each choice is called “random.”

### 15.5. Swapping the order of maximum and expectation

\[
\max_x\mathbb{E}_R[T(x,R)]
\]

is not synonymous with:

\[
\mathbb{E}_R[\max_xT(x,R)]
\]

The two expressions describe different adversary models.

### 15.6. Using a single run to conclude about expectation

One fast or slow run is not enough to determine expectation. Either a mathematical proof or sufficient experiments with a proper design and variance reporting are required.

### 15.7. Confusing error probability with slow-run probability

An algorithm can always be correct while having random running time; it can also run in fixed time while having an error probability. The two quantities must be measured and proved separately.

## 16. Empirical measurement for the two sources of randomness

Empirical measurement must separate two factors: how inputs are generated and how random choices are made inside the algorithm.

### 16.1. Experiments with a deterministic algorithm

To measure average time over inputs:

1. Clearly choose distribution D, such as a uniform permutation of n distinct keys.
2. Generate many independent inputs according to D.
3. Run the same deterministic algorithm on each input.
4. Record the number of comparisons, number of shifts, or running time.
5. Report the mean, deviation, or appropriate quantiles.
6. Include specially structured inputs to observe the worst case.

Because the algorithm is deterministic, the same input produces the same execution path under the same environment and configuration. Variation across samples comes from the input.

### 16.2. Experiments with a randomized algorithm

To measure expectation over random choices:

1. Fix a set of inputs x.
2. Run the algorithm multiple times with independent seeds.
3. Record the cost and whether the result is right/wrong for each run.
4. Compute the average over the runs.
5. Repeat on multiple fixed inputs, including adverse cases.
6. Record seeds to reproduce notable runs.

Variation across runs on the same x comes from R.

### 16.3. Combined experiments

If both the input and the algorithm are random, a two-level design can be used:

- Generate multiple inputs \(x_1,\ldots,x_m\) according to D.
- For each \(x_i\), run the algorithm with multiple seeds.
- Compute the average within each input to estimate \(\mathbb{E}_R[T(x_i,R)]\).
- Then compute the average across the inputs to estimate the expectation over D.

This approach allows observing variation due to data separately from variation due to random bits.

### 16.4. Do not report only the mean

For randomized algorithms, the mean can hide a few very slow runs. Consider reporting:

- Mean and median.
- 90th, 95th, or 99th percentiles.
- Maximum observed value.
- Standard deviation or confidence intervals.
- Number of runs and how seeds were generated.
- Input structure, distribution, and size.

Empirical statistics do not replace mathematical proofs. They help check assumptions, uncover implementation bugs, and understand practical behavior.

## 17. Procedure for selecting an analysis model

When encountering a problem with a random element, follow this sequence:

1. **Fix the object to be analyzed.** Identify the algorithm, the input, and the cost metric.
2. **Identify the source of randomness.** Data X, algorithm choices R, or both.
3. **State the distribution.** Describe D and the sampling method clearly; if analyzing R, state independence and the distribution of choices.
4. **Determine when the input is chosen.** Is the input fixed before the random bits, or can it depend on observed choices?
5. **Write the cost variable.** Use \(T_A(x)\) for a deterministic algorithm or \(T_A(x,R)\) for a randomized algorithm.
6. **Choose the probability operations.** Take expectation over X, over R, or both; if a worst-case bound is needed, take the maximum in the right order.
7. **Analyze correctness.** If the algorithm is Monte Carlo, determine the error probability; if Las Vegas, prove the result is always correct.
8. **Prove the bound.** Use expectation recurrences, indicator variables, linearity of expectation, or suitable probability inequalities.
9. **Separate expectation from high probability.** If a small slow-run probability is required, prove a separate tail bound.
10. **Cross-check empirically.** Separate input samples and seeds to understand the source of variance.
11. **Report assumptions.** State clearly the scope within which the conclusion is valid and do not extend conclusions beyond the model.

## 18. Self-check exercises

### Exercise 1: Classifying the source of randomness

A program always picks the first element as the pivot. The input is generated by uniformly shuffling a set of keys. Is this a randomized algorithm or random-input analysis?

**Reference answer:** This is a deterministic algorithm analyzed on a random input. The program does not use random bits to choose the pivot.

### Exercise 2: Random pivot on a fixed input

A program picks the pivot uniformly at random in the current subarray. The input is a fixed sorted sequence. Where does the source of randomness in the running time lie?

**Reference answer:** It lies in the algorithm's pivot choices R. The input does not need to be treated as random.

### Exercise 3: Writing the expectation correctly

For a deterministic algorithm A and input X drawn according to D, what is the expression for the average time?

**Reference answer:**

\[
\mathbb{E}_{X\sim D}[T_A(X)]
\]

### Exercise 4: Randomized algorithm on input x

For a randomized algorithm A and fixed input x, what is the expression for the expected time?

**Reference answer:**

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

### Exercise 5: Distinguishing the three models

An algorithm has expected time O(n log n) on each fixed input. Does that assert that every run takes O(n log n)?

**Reference answer:** No. Some sequences of random bits can produce slower runs. An expected bound is not a bound for every individual run.

### Exercise 6: First-pivot QuickSort

For deterministic QuickSort choosing the first element and a sorted input, what is the recurrence for the number of comparisons?

**Reference answer:**

\[
C(n)=C(n-1)+(n-1),\quad C(0)=0
\]

Which yields \(C(n)=n(n-1)/2=\Theta(n^2)\).

### Exercise 7: Randomized QuickSort

Why does choosing a pivot uniformly at random give an expected number of comparisons of O(n log n) on a fixed input with distinct keys?

**Reference answer:** Because every pivot rank has equal probability in each subarray. The expectation recurrence averages the cost over all ways to split the subarray and has solution O(n log n).

### Exercise 8: Las Vegas and Monte Carlo

An algorithm always returns the correct result, but its running time varies with random bits. Which group does it belong to?

**Reference answer:** Las Vegas.

### Exercise 9: Adaptive input

Why might a guarantee on an input fixed before drawing random bits not apply to an adversary that observes random choices before creating the input?

**Reference answer:** Because the input can then depend on the random bits, so the joint distribution and order of input selection have changed. A proof for fixed x does not automatically cover the adaptive model.

### Exercise 10: Indicator variables

If X is the sum of indicator variables \(I_1,\ldots,I_m\), what is the expectation of X? Do the variables need to be independent?

**Reference answer:**

\[
\mathbb{E}[X]=\sum_{i=1}^{m}\mathbb{E}[I_i]
\]

Independence is not needed to use linearity of expectation.

### Exercise 11: Average and high probability

From \(\mathbb{E}[T]=O(n\log n)\), can one conclude that the probability that T exceeds \(n^2\) is negligible according to a specific bound?

**Reference answer:** One cannot conclude a strong tail bound without additionally applying suitable probability inequalities and conditions. Markov can give a coarse bound when the expectation is known.

### Exercise 12: Experimental design

To measure the variance due to random bits alone, what should be done with the input?

**Reference answer:** Fix the same input, run multiple times with independent seeds, and record the cost of each run. Then the procedure can be repeated on other fixed inputs.

## 19. Takeaways

Randomized algorithms and random-input analysis are two different concepts. A randomized algorithm uses random bits R internally during execution; random-input analysis assumes data X is drawn from a distribution D. A deterministic algorithm can still have an average-case time under D, while a randomized algorithm can still be analyzed on each fixed input.

The expressions to distinguish are:

\[
\mathbb{E}_{X\sim D}[T_A(X)]
\]

for a deterministic algorithm on a random input;

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

for a randomized algorithm on a fixed input; and

\[
\mathbb{E}_{X,R}[T_A(X,R)]
\]

when both the input and the algorithm are random according to a stated joint distribution.

QuickSort illustrates the difference: choosing the first pivot on a uniformly random permutation gives expected O(n log n), while choosing a random pivot gives expected O(n log n) on each fixed input with distinct keys. The two conclusions have the same order but rest on two different sources of probability.

When presenting a result, state the source of randomness, distribution, independence assumptions, adversary model, and the quantity over which expectation is taken. Distinguish expected time from high-probability guarantees, distinguish error probability from slow-run probability, and do not use an average-case result to claim that every run is fast.
