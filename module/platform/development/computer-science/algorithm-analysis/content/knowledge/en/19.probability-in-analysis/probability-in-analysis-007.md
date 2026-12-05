# Uniform distributions, random permutations, and sampling

In algorithm analysis, probability helps describe random inputs or random choices that cannot be treated as a single fixed case. A common model is choosing an element uniformly from a finite set, generating a random permutation of data, or drawing a random sample from a large set or data stream. For the analysis results to be meaningful, we must specify the sample space, the probability of each outcome, and how the algorithm generates that choice.

A uniform distribution on a finite set \(\Omega\) assigns equal probability to every elementary outcome:

\[
\Pr[X=x]=\frac{1}{|\Omega|}
\quad\text{for all }x\in\Omega.
\]

Therefore, the probability of an event \(A\subseteq\Omega\) is:

\[
\Pr[A]=\frac{|A|}{|\Omega|}.
\]

For permutations, a uniform distribution means that each of the \(n!\) orderings has probability \(1/n!\). The Fisher–Yates algorithm generates this distribution in \(O(n)\) time. For sampling without replacement, we can use partial Fisher–Yates when the set size is known in advance, or use Reservoir Sampling when data arrives as a stream and the total number of elements is not known beforehand.

This lesson belongs to **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms using asymptotic, amortized, and probabilistic models. We will distinguish a uniform distribution from arbitrary random selection, prove the correctness of permutation and sampling algorithms, examine bias caused by random number generators, and then use probabilistic properties to compute expectations in algorithm analysis.

After this lesson, you will be able to:

- Identify the sample space and probability distribution of a selection procedure.
- Compute event probabilities in a finite uniform distribution by counting.
- Distinguish sampling with replacement, sampling without replacement, and ordered sampling.
- Explain why a uniform random permutation must give every ordering probability \(1/n!\).
- Describe and prove the Fisher–Yates algorithm.
- Use partial Fisher–Yates to draw a uniform sample of size \(k\).
- Use Reservoir Sampling to draw a uniform sample from a data stream.
- Recognize bias from modulo operations or incorrect shuffling methods.
- Compute expectations using indicator variables and linearity of expectation.
- Distinguish average-case analysis over random inputs from expectation over internal random choices of the algorithm.

## 1. Sample spaces and uniform distributions

A random experiment can produce multiple outcomes. The set of all possible elementary outcomes is called the sample space, denoted \(\Omega\). A probability distribution specifies how much probability each outcome or event has.

In this lesson, we usually consider finite sample spaces and uniform distributions. If there are \(N=|\Omega|\) elementary outcomes, each outcome has probability:

\[
\Pr[\omega]=\frac{1}{N}.
\]

For an event \(A\), i.e., a subset of \(\Omega\):

\[
\Pr[A]=\sum_{\omega\in A}\Pr[\omega]
=\frac{|A|}{N}.
\]

This counting formula holds only when every elementary outcome in \(\Omega\) has the same probability.

### Example: choosing a number from 1 to 6

If a fair choice produces one of the six numbers \(1,2,\ldots,6\), then:

\[
\Omega=\{1,2,3,4,5,6\}
\]

and each number has probability \(1/6\).

The event “choosing an even number” is:

\[
A=\{2,4,6\}.
\]

Therefore:

\[
\Pr[A]=\frac{3}{6}=\frac12.
\]

### Elementary outcomes and events are not the same

Not every event has the same probability. In the example above, the event “choosing the number 1” has probability \(1/6\), while the event “choosing an even number” has probability \(1/2\). Uniformity applies to the elementary outcomes of the sample space; it does not mean every group of outcomes has equal probability.

When describing a randomized algorithm, state clearly what the elementary outcomes are. If the algorithm chooses a uniform integer, the sample space is the integers in the range. If the algorithm chooses a uniform permutation, the sample space is the set of all permutations.

## 2. Uniformly choosing an integer in a range

Many algorithms need to choose an integer index uniformly in the closed interval \([a,b]\). Set:

\[
M=b-a+1.
\]

The goal is to generate \(J\) such that:

\[
\Pr[J=j]=\frac1M
\quad\text{for all }j\in\{a,\ldots,b\}.
\]

If the random number generator already provides an unbiased integer selection in a range, it can be used directly. If it must be constructed from random bits, care is needed with modulo operations.

### Why can the modulo operation cause bias?

Suppose we draw a number \(X\) uniformly in \(\{0,\ldots,15\}\), then compute:

\[
J=X\bmod 10.
\]

There are 16 input values but only 10 outcomes. The remainders \(0,1,\ldots,5\) appear twice, while \(6,7,8,9\) appear only once. Thus:

\[
\Pr[J=j]=
\begin{cases}
2/16,&0\leq j\leq5,\\
1/16,&6\leq j\leq9.
\end{cases}
\]

The result is not uniform. The reason is that 16 is not divisible by 10.

### Rejection sampling to eliminate bias

One way to generate a uniform integer in \([0,M-1]\) from random bits:

1. Choose the number of bits \(b=\lceil\log_2 M\rceil\).
2. Generate an integer \(X\) uniformly in \([0,2^b-1]\).
3. If \(X\geq M\), discard the result and regenerate.
4. If \(X<M\), return \(X\).

Each accepted value has exactly one representation in the candidate set, so the outcomes \(0,\ldots,M-1\) have equal probabilities after the acceptance condition is applied.

~~~text
UNIFORM-INTEGER(M):
    require M >= 1
    if M == 1:
        return 0

    b = ceil(log2(M))
    repeat:
        x = RANDOM-b-BITS()
    until x < M

    return x
~~~

To choose in \([a,b]\), return \(a+\text{UNIFORM-INTEGER}(b-a+1)\).

If \(M\) is a power of 2, every bit pattern is valid and none needs to be rejected. For arbitrary \(M\), the probability that a single trial is accepted is \(M/2^b\), at least \(1/2\). Therefore, the expected number of trials is less than or equal to \(2\).

### Assumptions about the random number generator

The proofs in this lesson assume each call to the generator returns a uniform and independent result under the probabilistic model. In real programs, a pseudorandom number generator is a deterministic algorithm from a seed; we typically analyze it as an ideal random source when the generator's quality matches the goal. If security is required, an appropriate cryptographic generator must be used. If experimental reproducibility is needed, record the seed and generator version.

## 3. Uniform distribution over permutations

Given \(n\) distinct elements:

\[
A=\{a_1,a_2,\ldots,a_n\}.
\]

A permutation is an ordering of all \(n\) elements. The number of permutations is:

\[
|\mathcal{P}(A)|=n!.
\]

A uniform random permutation must satisfy:

\[
\boxed{
\Pr[\pi]=\frac1{n!}
\quad\text{for all }\pi\in\mathcal{P}(A).
}
\]

It is not enough for each element to have equal probability at each position. Every complete ordering must have the same probability.

### Why does uniformity matter?

A uniform permutation has useful properties:

- Each element has probability \(1/n\) of appearing at any fixed position.
- For two distinct elements \(x,y\), the probability that \(x\) precedes \(y\) equals \(1/2\).
- Each rank of a fixed element has probability \(1/n\).
- No specific ordering is favored by the shuffling procedure.

These properties support expectation analysis of algorithms, such as analyzing the number of comparisons, number of inversions, or average position of an element.

### A uniform permutation differs from performing an arbitrary number of random choices

If we merely perform some number of random swaps, that does not automatically produce a uniform permutation. One must prove the probability of each final permutation. The number of random operations, index selection range, and how the array is updated all affect the resulting distribution.

## 4. Fisher–Yates: generating a uniform random permutation

The Fisher–Yates algorithm shuffles an array in place. At each step, it chooses an element uniformly from the unfixed part and places that element at the last position of the unfixed part.

### Pseudocode

Using indices from \(0\) to \(n-1\):

~~~text
FISHER-YATES(A):
    n = length(A)

    for i = n - 1 down to 1:
        j = RANDOM-INTEGER(0, i)
        swap(A[i], A[j])

    return A
~~~

At step \(i\), index \(j\) is chosen uniformly in \(\{0,1,\ldots,i\}\). After the swap, the element at position \(i\) is fixed; subsequent steps affect only smaller positions.

### Example

Consider the array:

\[
[A,B,C,D].
\]

Suppose the random choices are:

- \(i=3\), choose \(j=1\): swap \(D\) with \(B\), array becomes \([A,D,C,B]\).
- \(i=2\), choose \(j=0\): swap \(C\) with \(A\), array becomes \([C,D,A,B]\).
- \(i=1\), choose \(j=1\): no change, result is \([C,D,A,B]\).

The concrete result depends on the random choices; the algorithm ensures every permutation has the same probability.

### Proof of uniformity

At the first step, \(i=n-1\), there are \(n\) uniform choices. The chosen element becomes the last element. At the next step, there are \(n-1\) uniform choices for the second-to-last position, then \(n-2\), continuing until one element remains.

A complete sequence of choices has probability:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac12
=\frac1{n!}.
\]

Each choice sequence produces exactly one permutation, and each permutation corresponds to exactly one choice sequence: the last element determines the choice at step \(n-1\), the second-to-last element determines the choice at step \(n-2\), and so on.

Therefore, every permutation has probability:

\[
\boxed{\Pr[\pi]=1/n!.}
\]

### Complexity

The loop runs \(n-1\) times. Each iteration needs only one integer generation, one swap, and a constant amount of work.

- Time: \(O(n)\).
- Auxiliary memory: \(O(1)\) if swapped in place.
- Number of random choices: \(n-1\).

If the array cannot be modified, a copy can be created and then shuffled; in that case \(O(n)\) extra memory is needed for the copy.

## 5. A common incorrect shuffling method

An easy-to-write method that does not guarantee a uniform distribution is:

~~~text
BAD-SHUFFLE(A):
    for i = 0 to n - 1:
        j = RANDOM-INTEGER(0, n - 1)
        swap(A[i], A[j])
~~~

At every step, the algorithm picks an index across the entire array, including positions already processed earlier. An element previously placed in a position can be moved again in a later step.

There are \(n^n\) sequences of index choices, whereas there are only \(n!\) permutations. For example, for \(n=3\), there are \(3^3=27\) choice sequences but only \(3!=6\) permutations. Because 27 is not divisible by 6, if every choice sequence has equal probability, the same number of sequences cannot produce each permutation. Hence, the final distribution cannot be uniform.

Fisher–Yates avoids this problem by shrinking the choice range after each step. Each position is fixed exactly once and every choice sequence has the same product probability \(1/n!\).

### Mistakes when using the wrong selection range

- Choosing \(j\) in \([0,n-1]\) at every step.
- Omitting one endpoint of the selection interval.
- Using an integer generator with modulo bias.
- Swapping with elements outside the unfixed region.
- Reusing the same random index across multiple steps without an independence model.

When verifying a shuffling algorithm, write out the selection range at each step clearly and prove the probability of a specific permutation.

## 6. Sampling with replacement and without replacement

Given a set of \(n\) elements and needing \(k\) draws.

### Sampling with replacement

After each choice, the element is returned to the set. An element can appear multiple times.

If each choice is independent and uniform, a specific ordered sequence of \(k\) outcomes has probability:

\[
\frac1{n^k}.
\]

The number of possible sequences is \(n^k\).

For example, rolling a fair die three times is sampling with replacement from six faces. The sequence \((2,2,5)\) has probability \(1/6^3\).

### Ordered sampling without replacement

After each choice, remove the chosen element from the set. An element cannot appear a second time.

The number of ordered sequences is:

\[
n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

If choosing uniformly at each step, each ordered sequence has probability:

\[
\frac1{n(n-1)\cdots(n-k+1)}.
\]

### Unordered sampling without replacement

If we only care about the subset of \(k\) elements, the number of samples is:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

A specific subset sample has probability:

\[
\boxed{\Pr[S]=\frac1{\binom nk}.}
\]

Each subset has exactly \(k!\) orderings, so uniform ordered sampling followed by discarding the order also produces a uniform subset sample.

### Example: choosing 2 elements from 5 elements

- With replacement, ordered: \(5^2=25\) sequences.
- Without replacement, ordered: \(5\cdot4=20\) sequences.
- Without replacement, unordered: \(\binom52=10\) subsets.

These denominators must not be mixed up. Before computing probabilities, specify whether elements can repeat and whether order is considered distinct.

## 7. Partial Fisher–Yates for fixed-size sampling

If \(n\) is known beforehand and only \(k\) elements are needed, there is no need to shuffle the entire array. We perform only the first \(k\) steps of a Fisher–Yates variant that selects from the unprocessed part.

### Pseudocode

~~~text
SAMPLE-K-OF-N(A, k):
    require 0 <= k <= length(A)

    n = length(A)

    for i = 0 to k - 1:
        j = RANDOM-INTEGER(i, n - 1)
        swap(A[i], A[j])

    return A[0 .. k - 1]
~~~

At step \(i\), there are \(n-i\) unchosen elements. We uniformly choose one element among them, place it at position \(i\), and do not revisit the fixed position.

### Proof that the ordered sample is uniform

A specific ordered choice sequence of \(k\) distinct elements has probability:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac1{n-k+1}
=\frac{(n-k)!}{n!}.
\]

Every ordered sequence of \(k\) distinct elements has the same probability. A subset \(S\) of \(k\) elements has exactly \(k!\) orderings, so:

\[
\Pr[S]
=
k!\frac{(n-k)!}{n!}
=
\frac1{\binom nk}.
\]

Therefore, the algorithm returns a uniform subset among all \(\binom nk\) subsets of size \(k\).

### Complexity

- Time: \(O(k)\) selections and swaps.
- Auxiliary memory: \(O(1)\) if the array can be modified in place.
- If the input array must be preserved, copy the array first and then select, requiring \(O(n)\) memory for the copy.

When \(k=n\), the algorithm becomes full Fisher–Yates. When \(k=0\), an empty sample is returned without needing any random choices.

## 8. Reservoir Sampling for data streams

In many problems, data arrives element by element and the total number of elements is not known in advance. The data may be too large to store entirely in memory. Reservoir Sampling maintains a uniform sample of size \(k\) using only \(O(k)\) memory.

### Reservoir Sampling algorithm

Suppose the stream has elements \(x_1,x_2,\ldots,x_n\), and \(n\geq k\).

1. Put the first \(k\) elements into the sample array \(R\).
2. For the \(t\)-th element, from \(t=k+1\) onward, choose an integer \(j\) uniformly in \([1,t]\).
3. If \(j\leq k\), replace \(R[j]\) with \(x_t\). If \(j>k\), ignore \(x_t\).

~~~text
RESERVOIR-SAMPLE(stream, k):
    require k >= 0

    R = first k elements of stream
    t = k

    for each next element x:
        t = t + 1
        j = RANDOM-INTEGER(1, t)

        if j <= k:
            R[j] = x

    return R
~~~

If the stream ends before \(k\) elements arrive, the algorithm returns all elements received. If \(k=0\), the sample is always empty.

### Intuition

After reading \(t\) elements, each element should have probability \(k/t\) of being kept in the sample. The new element is selected into the sample with probability:

\[
\Pr[j\leq k]=\frac{k}{t}.
\]

An old element currently at a specific position in the reservoir is replaced when \(j\) equals that exact position, probability \(1/t\). Hence, its probability of continuing to be kept is \(1-1/t\).

If before reading \(x_t\), an old element had probability \(k/(t-1)\) of being kept, after the new step its probability of remaining in the sample is:

\[
\frac{k}{t-1}\left(1-\frac1t\right)
=
\frac{k}{t}.
\]

This is the intuition for each element's inclusion probability. To prove the entire subset is uniform, we examine the probability of each subset.

### Proof that every subset of size k is uniform

We prove by induction that after reading \(t\) elements, each subset of size \(k\) among the \(t\) elements seen so far has probability:

\[
\frac1{\binom tk}.
\]

When \(t=k\), the reservoir contains exactly the first \(k\) elements, and there is only one subset of size \(k\), so the claim holds.

Consider the step of adding the \(t\)-th element, with \(t>k\), and a target subset \(S\) of \(k\) elements among the \(t\) elements.

**Case 1: \(S\) does not contain the new element \(x_t\).**

The reservoir before this step must equal \(S\) itself. The probability that happens is \(1/\binom{t-1}{k}\). Then, \(x_t\) is not chosen into the reservoir; there are \(t-k\) values of \(j\) from \(1\) to \(t\) such that \(j>k\). Therefore:

\[
\Pr[R_{\mathrm{after}}=S]
=
\frac1{\binom{t-1}{k}}\cdot\frac{t-k}{t}
=
\frac1{\binom tk}.
\]

**Case 2: \(S\) contains the new element \(x_t\).**

The reservoir beforehand must contain the \(k-1\) old elements belonging to \(S\) plus exactly one old element \(y\) not belonging to \(S\). There are \(t-k\) choices for \(y\). Each such prior reservoir set has probability \(1/\binom{t-1}{k}\), and to produce \(S\), the algorithm must pick the exact position currently holding \(y\), probability \(1/t\).

Since the cases of choosing \(y\) are disjoint:

\[
\Pr[R_{\mathrm{after}}=S]
=
\frac{t-k}{\binom{t-1}{k}}\cdot\frac1t
=
\frac1{\binom tk}.
\]

Both cases give the same probability. Hence, every subset of size \(k\) has probability \(1/\binom tk\), and the induction is proved.

### Cost and memory limits

For \(n\) elements in the stream:

- Time: \(O(n)\), since each element is processed once.
- Memory: \(O(k)\), since only a reservoir of at most \(k\) elements is kept.
- Number of random selections: \(n-k\) after the initialization phase.

Reservoir Sampling is suitable for single-pass streams, large data, or unknown sizes. If a uniformly random ordering of the sample is needed, shuffle the reservoir using Fisher–Yates afterward. The Reservoir algorithm above guarantees a uniform subset of chosen elements; the internal order of the reservoir array is not the target of the proof.

## 9. Comparing sampling methods

| Requirement | Method | Time | Auxiliary memory |
|---|---|---:|---:|
| Shuffle entire array | Fisher–Yates | \(O(n)\) | \(O(1)\) in-place |
| Choose \(k\) elements knowing \(n\) | Partial Fisher–Yates | \(O(k)\) | \(O(1)\) in-place |
| Choose \(k\) elements from single-pass stream | Reservoir Sampling | \(O(n)\) | \(O(k)\) |
| Choose independently, duplicates allowed | Generate \(k\) uniform indices | \(O(k)\) | \(O(k)\) if storing results |

### Choosing a method by input conditions

- If all elements need to be shuffled, use Fisher–Yates.
- If the array can be modified, \(n\) is known, and only \(k\) elements are needed, partial Fisher–Yates avoids processing the remainder.
- If data is a stream and cannot be revisited, Reservoir Sampling maintains a uniform sample with memory fixed in \(k\).
- If an element is allowed to appear multiple times, each independent choice can use the same uniform index generator; do not use partial Fisher–Yates because that method removes chosen elements.

### Unit being sampled

If the data has records with duplicate values, distinguish records from values. Uniformly choosing \(k\) records means each record with its own identifier is a unit in the set. If duplicate records are merged into a single distinct value before sampling, the distribution over values can change.

## 10. Using uniform permutations for expectation analysis

A uniform permutation has many symmetry properties. We can use them to compute event probabilities and deduce expected algorithm costs.

### Position of a fixed element

In a uniform permutation of \(n\) elements, a fixed element has probability \(1/n\) of being at each position \(1,\ldots,n\).

Let \(X\) be the position of that element. Then:

\[
\mathbb E[X]
=
\sum_{i=1}^{n}i\Pr[X=i]
=
\frac1n\sum_{i=1}^{n}i
=
\frac{n+1}{2}.
\]

If linearly searching for an element present in an array in uniform random order, the expected number of checks is \((n+1)/2\), when every element is equally likely to be searched and the search stops as soon as the target element is found.

### Relative order of a pair of elements

For two distinct elements \(x,y\), in a uniform permutation there are two symmetric possibilities: \(x\) precedes \(y\), or \(y\) precedes \(x\). Therefore:

\[
\Pr[x\text{ precedes }y]=\frac12.
\]

### Expected number of inversions

An inversion is a pair of indices \(i<j\) where the element at \(i\) is greater than the element at \(j\), under a fixed key order.

For each pair of distinct values, the probability they appear in reverse order is \(1/2\). There are \(\binom n2\) pairs. Let \(I_{ab}\) be the indicator variable for the event that pair \(a,b\) forms an inversion. Total number of inversions:

\[
X=\sum_{a<b}I_{ab}.
\]

By linearity of expectation:

\[
\mathbb E[X]
=
\sum_{a<b}\mathbb E[I_{ab}]
=
\binom n2\frac12
=
\boxed{\frac{n(n-1)}4}.
\]

We do not need to assume the indicator variables are independent to add expectations. Linearity of expectation holds even when the variables are dependent.

### Implications in algorithm analysis

If an algorithm's cost depends on the number of inversions, number of ordered pairs, or element positions, a uniform permutation turns questions about execution time into probability and expectation calculations. However, one must check whether the input truly follows a uniform permutation distribution; data shuffled by a biased procedure does not satisfy this assumption.

## 11. Expectation analysis of a sample without replacement

Uniform sampling without replacement allows computing the expectation of the number of elements with a specific property without enumerating every subset.

Suppose the set has \(N\) elements, among which \(G\) elements are marked. We choose uniformly a subset \(S\) of size \(k\), without replacement.

For each marked element \(x\), define the indicator variable:

\[
I_x=
\begin{cases}
1,&x\in S,\\
0,&x\notin S.
\end{cases}
\]

Because the sample is uniform, the probability a fixed element is chosen is:

\[
\Pr[x\in S]=\frac{k}{N}.
\]

Let \(X\) be the number of marked elements in the sample:

\[
X=\sum_{x\text{ is marked}}I_x.
\]

By linearity of expectation:

\[
\mathbb E[X]
=
\sum_x\mathbb E[I_x]
=
G\frac{k}{N}.
\]

Thus:

\[
\boxed{\mathbb E[X]=\frac{kG}{N}.}
\]

This result holds even though the indicator variables depend on one another due to sampling without replacement.

### Probability that the sample contains no marked elements

There are \(N-G\) unmarked elements. The number of subsets of size \(k\) consisting only of unmarked elements is \(\binom{N-G}{k}\), if \(k\leq N-G\).

Because there are \(\binom Nk\) subsets of size \(k\) in total:

\[
\Pr[X=0]
=
\frac{\binom{N-G}{k}}{\binom Nk}.
\]

If \(k>N-G\), this probability equals \(0\), since it is impossible to choose \(k\) elements while avoiding all \(G\) marked elements.

Therefore:

\[
\Pr[X\geq1]=1-\Pr[X=0].
\]

### Example

A set has \(N=1000\) records, of which \(G=100\) are faulty records. We draw a uniform sample of \(k=10\) records without replacement.

Expected number of faulty records in the sample:

\[
\mathbb E[X]=\frac{10\cdot100}{1000}=1.
\]

Probability of detecting no faulty records:

\[
\Pr[X=0]=\frac{\binom{900}{10}}{\binom{1000}{10}}.
\]

The probability of detecting at least one faulty record is the complement of the probability above. This result can be used to evaluate error-detection capability via sample inspection, though a small sample does not guarantee finding every error.

## 12. Sampling with replacement and the coupon collector problem

A classic example of sampling with replacement is the coupon collector problem.

There are \(n\) types of labels. On each draw, we receive one label uniformly among the \(n\) types and independently of previous draws. We want to know how many draws are needed in expectation to see all \(n\) types.

When \(r\) distinct types have been seen, \(n-r\) unseen types remain. The probability the next draw yields a new type is:

\[
p_r=\frac{n-r}{n}.
\]

The expected number of draws to obtain the next new type is:

\[
\frac1{p_r}=\frac{n}{n-r}.
\]

Summing waiting times across stages \(r=0,\ldots,n-1\):

\[
\mathbb E[T]
=
\sum_{r=0}^{n-1}\frac{n}{n-r}
=
n\sum_{j=1}^{n}\frac1j.
\]

Let the harmonic number be:

\[
H_n=\sum_{j=1}^{n}\frac1j.
\]

We have:

\[
\boxed{\mathbb E[T]=nH_n=\Theta(n\log n).}
\]

Even though each draw costs only one operation, the number of draws to see all types has an expectation greater than linear. This analysis illustrates how to split a process into stages, compute the expected waiting time of each stage, and sum them up.

### Why is it not \(n\) draws?

After many types have been seen, the probability of receiving a new type decreases. When only one unseen type remains, the probability of receiving that exact type on each draw is only \(1/n\), so the expected waiting time for the last stage is \(n\). Earlier stages also contribute a harmonic sum.

## 13. Distinguishing average-case analysis and randomized algorithms

The word “expectation” can appear in two different models.

### Random input, deterministic algorithm

The algorithm does not flip coins itself, but the input \(X\) is assumed to be drawn from a probability distribution. The expected time is:

\[
\mathbb E_X[T(X)].
\]

This is average-case analysis over an input distribution. The conclusion depends on the assumed distribution.

### Fixed input, randomized algorithm

The input \(x\) is kept fixed, but the algorithm makes random choices \(R\). The expected time is:

\[
\mathbb E_R[T(x,R)].
\]

This is the expectation over the algorithm's internal randomness. An algorithm can have good expected time for every fixed input without assuming input data is chosen randomly.

### Both input and algorithm are random

If both the input data \(X\) and the random choices \(R\) are random, the expectation is:

\[
\mathbb E_{X,R}[T(X,R)].
\]

When reporting results, state clearly which source of randomness the expectation is taken over.

### Worst-case expected time over inputs

A quantity commonly used to evaluate a randomized algorithm is:

\[
\max_x\mathbb E_R[T(x,R)].
\]

We fix input \(x\), compute the expectation over the algorithm's random choices, and then take the maximum over all valid inputs. This quantity is stronger than merely averaging over a favorable input distribution.

One must not conclude that worst-case time is small merely from an average result over test data. An algorithm may be fast on the chosen distribution yet still slow on another input.

## 14. Sample quality and sources of bias

An algorithmically uniform sample can still fail to represent the research question if the source set or sampling unit is defined incorrectly.

### Selection bias

If data is taken only from an easily accessible group, the selection probability of elements in that group can be higher than others. The sample is then no longer uniform over the target population.

### Pre-filtering bias

If data is filtered by a condition before sampling, the result is a uniform sample within the filtered set, not within the original set. This may match the goal, but the population represented by the sample must be stated clearly.

### Confusing occurrence probability with selection probability

A value may appear multiple times in the data. If sampling by record, each record has an equal chance; repeated values can appear multiple times. If sampling over the set of distinct values, we are solving a different problem.

### Checking frequencies alone does not prove uniformity

Running the algorithm many times and seeing nearly equal frequencies is not a proof. Statistical testing can detect some biases, but proving uniformity must rely on the algorithm structure and the probability of each choice.

### Equal selection probability does not mean independence

In sampling without replacement, draws depend on each other: after an element is drawn, it is no longer in the set. Each element has marginal probability \(k/N\) of being included in the sample, yet the indicator variables are not independent. When computing probabilities of multiple simultaneous events, one must use the without-replacement model instead of multiplying probabilities as if independent.

## 15. Random number generators in implementation

The proofs of Fisher–Yates and Reservoir Sampling rely on uniform integer selection. If this selection is biased, the uniformity of the overall algorithm is also broken.

### Recommended interface

Ideally, use a function with a clear contract:

~~~text
RANDOM-INTEGER(low, high)
~~~

The function must return each integer in the closed interval with equal probability. State clearly whether endpoints are inclusive; the difference between \([0,i]\) and \([0,i)\) changes probabilities.

### Seeds and reproducibility

When testing or running empirical measurements, a fixed seed helps repeat the same sequence of random choices. When stability needs to be evaluated, run multiple seeds and report how results are aggregated. A fixed seed does not make a shuffle uniform; it only makes the pseudorandom sequence reproducible.

### Pseudorandom generators and ideal models

Theoretical analysis usually assumes random draws are independent and uniform. A pseudorandom generator in real programs produces a deterministic sequence from a seed, so its quality is an implementation assumption. For ordinary problems, use a well-designed standard library; for security goals, use a cryptographic random source. Do not write a simple bit generator yourself and assume all outputs are independent and uniform.

## 16. Workflow for designing and verifying a sampling algorithm

When choosing or implementing a sampling algorithm, answer in order:

1. **Source set:** how many elements are there, and do elements have distinct identifiers?
2. **Sample size:** do we need \(k\) elements or to shuffle the entire set?
3. **With replacement?:** can a chosen element be chosen again?
4. **Order matters?:** is the result a sequence or a subset?
5. **Size information:** is \(n\) known in advance or does data arrive as a stream?
6. **Target distribution:** what probability is required for each sequence, each subset, or each element?
7. **Source of randomness:** is integer selection uniform and independent according to the model?
8. **Proof:** how does each target outcome have the same probability?
9. **Cost:** what are the number of reads, selections, swaps, and auxiliary memory?
10. **Testing:** which boundary cases can be tested and which implementation biases can be detected?

### Quick decision table

| Requirement | Suitable choice |
|---|---|
| Shuffle all \(n\) elements | Fisher–Yates |
| Draw \(k\) elements without replacement, knowing \(n\) | Partial Fisher–Yates |
| Draw \(k\) elements without replacement from stream | Reservoir Sampling |
| Draw \(k\) independent times, duplicates allowed | Uniform index selection each time |
| Want weighted distribution | Use a dedicated weighted sampling model, do not use uniform assumption |

## 17. Common mistakes

**Assuming every random choice is a uniform distribution.** One must define the sample space and prove the probability of each outcome.

**Confusing element probability with subset probability.** Equal marginal probability for every element is not enough to prove every subset has equal probability.

**Using modulo with a non-divisible range.** Source outcomes may not divide evenly among remainders; use rejection sampling or an unbiased integer selection function.

**Shuffling by swapping with an arbitrary index at every turn.** This does not produce a uniform permutation; use Fisher–Yates with a shrinking selection range.

**Using the wrong endpoint.** At step \(i\) of decreasing Fisher–Yates, one must choose \(j\) in \([0,i]\), inclusive of \(i\).

**Using full Fisher–Yates when only a small sample is needed.** Partial Fisher–Yates takes only \(k\) steps if \(n\) is known beforehand.

**Using an array algorithm for a single-pass stream.** Reservoir Sampling keeps \(O(k)\) elements and processes data in one pass.

**Assuming Reservoir Sampling produces a uniform random order.** The basic proof guarantees only a uniform subset; if a uniform order is needed, shuffle the reservoir afterward.

**Confusing sampling with replacement and without replacement.** The number of outcomes and probability of each sequence differ; choose the right model.

**Treating without-replacement choices as independent.** Once an element is drawn, the candidate set changes.

**Using experimental frequencies in place of a proof.** Empirical statistics help detect bugs but do not replace probabilistic arguments.

**Not stating assumptions about the random number generator.** Theoretical analysis requires uniform selection; implementation must use a suitable generator.

## 18. Self-check exercises

### Exercise 1 — Finite uniform distribution

A uniform selection has 12 elementary outcomes. An event contains 3 outcomes. What is the probability of the event?

**Answer:**

\[
\Pr[A]=\frac3{12}=\frac14.
\]

### Exercise 2 — Permutations

How many permutations of \(n\) distinct elements are there? What is the probability of each permutation in a uniform distribution?

**Answer:** There are \(n!\) permutations and each permutation has probability \(1/n!\).

### Exercise 3 — Fisher–Yates

At step \(i\) of decreasing Fisher–Yates, in what range is index \(j\) chosen?

**Answer:** Choose uniformly \(j\in\{0,1,\ldots,i\}\), i.e., the closed interval \([0,i]\).

### Exercise 4 — Proving uniform permutation

Why is the probability of a choice sequence in Fisher–Yates equal to \(1/n!\)?

**Answer:** The steps have \(n,n-1,\ldots,2\) uniform choices respectively. The product of probabilities is \(1/n\cdot1/(n-1)\cdots1/2=1/n!\), and each choice sequence corresponds uniquely to one permutation.

### Exercise 5 — Partial Fisher–Yates

Draw \(k\) elements from \(n\) elements without replacement. How many ordered sequences are there?

**Answer:**

\[
n(n-1)\cdots(n-k+1)=\frac{n!}{(n-k)!}.
\]

### Exercise 6 — Probability of a subset

Why does a subset of size \(k\) have probability \(1/\binom nk\) when partial Fisher–Yates chooses uniformly?

**Answer:** Each subset has exactly \(k!\) orderings, and each ordered sequence has probability \(1/(n(n-1)\cdots(n-k+1))\). Multiplying the two quantities gives \(1/\binom nk\).

### Exercise 7 — Reservoir Sampling

When reading the \(t\)-th element, the algorithm chooses \(j\) uniformly in \([1,t]\). What is the probability the new element is placed into the reservoir?

**Answer:** There are \(k\) values of \(j\) satisfying \(j\leq k\), so the probability is \(k/t\).

### Exercise 8 — Memory of Reservoir

For a stream of \(n\) elements and a sample of size \(k\), what are the time and memory of Reservoir Sampling?

**Answer:** Time \(O(n)\), memory \(O(k)\).

### Exercise 9 — Modulo operation

Why does drawing uniformly in \([0,15]\) and taking modulo 10 not produce uniform numbers in \([0,9]\)?

**Answer:** Remainders 0 through 5 have two preimages, whereas 6 through 9 have only one preimage; probabilities are therefore unequal.

### Exercise 10 — Expected inversions

A uniform permutation has \(n\) distinct elements. What is the expected number of inversions?

**Answer:**

\[
\mathbb E[X]=\binom n2\frac12=\frac{n(n-1)}4.
\]

### Exercise 11 — Sample with marked elements

A set has \(N\) elements, with \(G\) marked elements. Draw a uniform sample without replacement of size \(k\). What is the expected number of marked elements?

**Answer:**

\[
\mathbb E[X]=\frac{kG}{N}.
\]

### Exercise 12 — Two sources of randomness

Distinguish \(\mathbb E_X[T(X)]\) from \(\mathbb E_R[T(x,R)]\).

**Answer:** The first quantity takes expectation over the input distribution \(X\) of a deterministic algorithm. The second keeps input \(x\) fixed and takes expectation over the random choices \(R\) of the algorithm.

## 19. Lesson completion criteria

You have mastered uniform distributions, random permutations, and sampling when you can:

- Identify the sample space and probability of each elementary outcome.
- Compute event probabilities by counting in a uniform distribution.
- Generate uniform integers in a range and explain modulo bias.
- State the condition of a uniform random permutation.
- Describe and prove that Fisher–Yates generates each permutation with probability \(1/n!\).
- Explain why swapping with an arbitrary index does not guarantee a uniform distribution.
- Distinguish sampling with replacement, without replacement, ordered, and unordered.
- Prove partial Fisher–Yates generates a uniform subset of size \(k\).
- Describe and prove Reservoir Sampling on data streams.
- Compute time and memory of shuffling and sampling algorithms.
- Use indicator variables and linearity of expectation to analyze samples.
- Distinguish expectation over random input from expectation over internal random choices.

A uniform distribution is a specific probabilistic assumption, not a generic label for every procedure with a random element. To use it in algorithm analysis, clearly specify the outcome set, prove every target outcome has equal probability, and verify the random number source. Fisher–Yates is suitable for generating uniform permutations; partial Fisher–Yates is suitable when a small sample is needed from a known set; Reservoir Sampling is suitable for data streams. When the model and sampling algorithm are right, symmetry properties and expectations can be used to analyze cost without enumerating every individual case.
