# Sampling With Replacement and Without Replacement

**Random sampling** is the process of selecting a number of elements from a **population** according to a well-defined probability rule. In randomized algorithms, the two fundamental models are **sampling with replacement** and **sampling without replacement**. Changing just one small rule — whether an element is returned to the eligible pool or not — substantially alters the output distribution, independence, the maximum number of elements that can be drawn, and the implementation algorithms.

This lesson focuses on **uniform sampling**: each valid position in the source has the same chance of being chosen. To distinguish objects cleanly, we use two concepts:

- **Population**: n distinct positions/indices \(0,1,\ldots,n-1\). Two positions may hold the **same value** yet remain two different source elements.
- **Sample size** k: the number of draws or positions to pick. In the **with-replacement** model, k may exceed n. In the **without-replacement** model, we must have \(0\le k\le n\).

After understanding the probability distributions, we will implement **sampling with replacement**, **partial Fisher–Yates shuffle**, **reservoir sampling for streaming data**, and **Floyd’s algorithm for picking k distinct indices**, analyze each method’s uniformity, compute probabilities and variances, note non-uniform cases (*weighted sampling*), provide **standalone Java 17+ code** with fixed random seeds, deterministic run outputs, and exhaustive verification tests for small cases.

## 1. Problem model and terminology

Suppose we have a source list:

~~~text
index:    0  1  2  3  4
value:    A  B  C  D  E
~~~

The population has **n=5 distinct positions**. We want to take k elements.

**With replacement:** after picking a position, that position remains eligible to appear in subsequent draws. For example, taking k=4:

~~~text
[A, C, A, E]
~~~

The value A was selected twice, completely valid.

**Without replacement:** after picking a position, that position is excluded from the remaining eligible positions within the same sampling run. For example:

~~~text
[D, A, C]
~~~

Three distinct positions. If the source only has 5 positions, 6 distinct positions cannot be drawn.

### “Replacement” does not mean mutating the original list

The two models are **selection rules**, not a requirement to physically delete or insert list elements.

- Sampling with replacement can simply call `rng.nextInt(n)` multiple times.
- Sampling without replacement can permute a **copy** of the list or maintain a `Set<Integer>` of chosen indices.
- Both can **leave the source unmodified**, as in the Java code of this lesson.

### Ordered samples vs. unordered samples

If the result is a sequence in draw order, `[A,B]` and `[B,A]` are **two distinct outcomes**.

If only the **set of chosen positions** matters, `{A,B}` and `{B,A}` are **one outcome**. This must be agreed upon before counting outcomes or checking distributions.

In this lesson, `withReplacement` and `withoutReplacement` return **sequences in selection order**; `floydIndices` returns **an ascending-sorted set of indices** (not guaranteeing draw order). `reservoirSample` returns a list holding a uniform sample set, yet **the order inside the reservoir is not the original arrival order and must not be treated as a uniform random permutation**.

## 2. Sampling with replacement: independence across draws

With a population of n positions, each round draws an index:

\[
I_t\sim\mathrm{Uniform}\{0,\ldots,n-1\}.
\]

Because the eligible set **does not change** after picking, when using independent random draws:

\[
\boxed{P(I_t=i)=1/n\quad\text{at every draw }t.}
\]

And:

\[
\boxed{P(I_1=i_1,\ldots,I_k=i_k)=\left(\frac1n\right)^k.}
\]

A sequence of length k has **n^k ordered possibilities**, each sequence having probability \(1/n^k\).

### Example n=3, k=2

With population [A,B,C], there are exactly **9 outcome sequences**:

~~~text
(A,A) (A,B) (A,C)
(B,A) (B,B) (B,C)
(C,A) (C,B) (C,C)
~~~

Each sequence has probability **1/9**.

Three outcomes (A,A), (B,B), (C,C) have repeats; thus the probability that two draws match is:

\[
\boxed{P(I_1=I_2)=3/9=1/3.}
\]

That is a proper property of sampling with replacement, **not a bug in the RNG**.

### When k is greater than n

With n=5 and k=9, the with-replacement model remains valid. By the pigeonhole principle, among 9 draws at least one position must be picked more than once.

Sampling with replacement is commonly suited for:

- Simulating independent trials from the same distribution.
- Performing **bootstrap** resampling on a dataset.
- Selecting test items repeatedly without excluding already used choices.
- Monte Carlo estimation based on independent identically distributed observations.

## 3. Sampling without replacement: dependence across draws

With **uniform sampling without replacement**, we draw uniformly from the **remaining** positions:

- First draw: n choices, each with probability 1/n.
- Second draw: n−1 remaining choices, conditional probability 1/(n−1).
- Third draw: n−2 remaining choices.
- Continuing up to draw k, with k≤n.

For an ordered sequence of **k distinct indices**, the probability is:

\[
\boxed{
P(I_1=i_1,\ldots,I_k=i_k)
=\frac1{n(n-1)\cdots(n-k+1)}.
}
\]

The number of ordered sequences is:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}.}
\]

Each valid sequence has probability \(1/P(n,k)\).

If selection order does not matter, the number of k-element subsets is:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

Each subset is chosen with probability:

\[
\boxed{1/\binom nk}.
\]

Because a k-element subset has exactly k! draw orders and every valid order is equally likely, sequential uniform drawing **produces uniform subsets**.

### Example n=3, k=2

Ordered sequences:

~~~text
(A,B) (A,C)
(B,A) (B,C)
(C,A) (C,B)
~~~

There are **3×2=6** sequences, each with probability 1/6.

Unordered sets:

~~~text
{A,B} {A,C} {B,C}
~~~

There are 3 sets, each with probability **1/3**.

**Key point:** two draws are no longer **independent**. If the first draw is A, the probability the second draw is also A is 0, no longer 1/3.

## 4. Comparison table of the two rules

| Criterion | With replacement | Without replacement |
|---|---|---|
| Can one position appear multiple times? | Yes | No |
| Sample size bounds | k≥0, source must be nonempty if k>0 | 0≤k≤n |
| Distribution per draw | 1/n over all n positions | 1/(number of unchosen positions) |
| Are draws independent? | Yes under independent draw model | No |
| Number of ordered sequences | \(n^k\) | \(n!/(n-k)!\) |
| Number of k-element subsets | Not the right count for sequences allowing repeats | \(\binom nk\) |
| Guaranteed to pick all positions once if k=n? | Not guaranteed | Yes, guaranteed |
| Common algorithms | k random index draws | Partial Fisher–Yates, reservoir, Floyd |
| Streaming data with unknown n | May need buffer/different access definition | Reservoir uses O(k) memory |
| Example applications | Bootstrap, independent draws, simulation | Dataset splitting, non-repeating participant selection, survey sampling |

### With replacement, “ignoring order” yields a **multiset**

If only the chosen values/counts matter, a with-replacement sample is a **multiset**, not an ordinary subset. Multisets do not have equal probabilities.

For k=2, n=3:

- Multiset {A,A} corresponds to only **one** sequence (A,A), probability 1/9.
- Multiset {A,B} corresponds to **two** sequences (A,B) and (B,A), probability 2/9.

With occurrence counts \(c_1,\ldots,c_n\), summing to \(c_i=k\), the probability of the corresponding multiset is:

\[
\boxed{\frac{k!}{c_1!\cdots c_n!}\frac1{n^k}.}
\]

Do not claim “every k-element multiset is equiprobable” just because each with-replacement draw is uniform.

## 5. Probability that an element appears in the sample

Consider a **specific source position** i.

### With replacement

The probability of **not** picking i in one draw is \(1-1/n\). By independence across draws:

\[
P(\text{i never appears})
=\left(1-\frac1n\right)^k.
\]

Therefore:

\[
\boxed{
P(\text{i appears at least once})
=1-\left(1-\frac1n\right)^k.
}
\]

The number of times i appears in k draws follows a binomial distribution:

\[
C_i\sim\operatorname{Binomial}(k,1/n),
\]

with:

\[
E[C_i]=\frac kn,\quad
\operatorname{Var}(C_i)=k\frac1n\left(1-\frac1n\right).
\]

### Without replacement

Since all k-position subsets are equiprobable, the probability i is chosen is:

\[
P(i\in S)
=\frac{\binom{n-1}{k-1}}{\binom nk}
=\boxed{\frac kn}.
\]

The indicator variable \(Z_i=1\) if i is selected, and 0 otherwise, has:

\[
E[Z_i]=k/n.
\]

Because a position cannot be chosen twice, there is **no “occurrence count” > 1** for a specific position.

### Example n=5, k=2

With replacement:

\[
P(i\text{ appears})=1-(4/5)^2=9/25=0.36.
\]

Without replacement:

\[
P(i\text{ appears})=2/5=0.4.
\]

The difference makes sense: with the same two draws, the with-replacement model sometimes “spends” a draw re-picking the exact same element.

## 6. Number of distinct elements and the duplicate-sample problem

With replacement from n positions, let \(D\) be the **number of distinct source positions** that appeared after k draws.

Let \(Z_i=1\) if position i was ever picked. Then:

\[
D=\sum_{i=0}^{n-1}Z_i.
\]

By linearity of expectation:

\[
\boxed{
E[D]=n\left[1-\left(1-\frac1n\right)^k\right].
}
\]

This formula **does not require the Z_i to be independent**, since the expectation of a sum always equals the sum of expectations when expectations exist.

Without replacement and k≤n:

\[
\boxed{D=k}
\]

when counting distinct **source positions**.

### Probability of zero repeats under replacement

If k≤n:

\[
\boxed{
P(\text{all k draws are distinct})
=\frac{n(n-1)\cdots(n-k+1)}{n^k}
=\prod_{j=0}^{k-1}\left(1-\frac jn\right).
}
\]

If k>n then this probability is 0. The probability of at least one repeat is 1 minus the no-repeat probability.

### Connection to the birthday paradox

Even when k is much smaller than n, the collision probability can be substantial. The exact same probability structure appears in the **birthday paradox**: picking k independent “birthdays” out of n possibilities and asking whether any pair collides.

In practice, if you must guarantee **no duplicate positions**, do not rely on “k is small relative to n” when the specification demands strict uniqueness. Use a proper **without-replacement** algorithm.

## 7. Sampling with replacement: O(k) algorithm

For a random-access array/list `population` of length n, each step:

1. Draw index j uniformly in \([0,n)\).
2. Append `population[j]` to the result.
3. **Do not remove or mark** the chosen position.
4. Repeat k times.

Pseudocode:

~~~text
sampleWithReplacement(population, k, rng):
    require k >= 0
    if k > 0: require population.length > 0

    result = []
    repeat k times:
        j = rng.uniformInt(0, population.length - 1)
        result.add(population[j])

    return result
~~~

**Correctness:** at each step, j is drawn uniformly from n indices and the source is untouched, so each index has probability 1/n. If the generator provides ideal independent draws, the output sequence has the exact product distribution \(1/n^k\).

**Complexity:** O(k) time and O(k) memory for the result; no need to copy the entire population.

### Drawing indices without bias

In Java:

~~~java
int j = random.nextInt(population.size());
~~~

returns j in `0..n-1` uniformly per API contract. Avoid writing:

~~~java
int j = Math.abs(random.nextInt()) % n;
~~~

because:

- `Math.abs(Integer.MIN_VALUE)` stays negative due to int overflow.
- Direct modulo division can cause **modulo bias** when the source range is not divisible by n.
- You are introducing subtle bugs instead of using `nextInt(bound)`.

To make tests reproducible, pass a `Random` with a **fixed seed** into the function. In cases requiring unpredictability or security impact, use **SecureRandom** instead of Random; see later sections.

## 8. Without replacement via partial Fisher–Yates

If data is already in a `List<T>` of length n and you want k≤n elements with **distinct indices**, an easy-to-verify solution is **partial Fisher–Yates shuffle**.

Algorithm on a **copy** of the list:

~~~text
sampleWithoutReplacement(population, k, rng):
    require 0 <= k <= n
    a = copy(population)

    for i = 0 .. k-1:
        j = uniformly random integer in [i, n-1]
        swap(a[i], a[j])

    return copy(a[0 .. k-1])
~~~

After step i, the element at position i is locked and never touched in subsequent steps. Position j is drawn from the **unfixed** positions \([i,n-1]\).

### Proof of uniformity

- Step 0: any element has probability 1/n of being placed at a[0].
- Step 1: after a[0] is fixed, any remaining element has probability 1/(n−1) of entering a[1].
- ...
- Step k−1: each remaining element has probability 1/(n−k+1).

Thus every **sequence of k distinct source indices** has probability:

\[
\boxed{\frac1{n(n-1)\cdots(n-k+1)}}.
\]

Hence every **k-position subset** is also equiprobable once order is ignored.

### Hand trace on [A,B,C,D,E]

Suppose k=3:

~~~text
Initial:   [A,B,C,D,E]
i=0, j=4:  [E,B,C,D,A]  -> lock E
i=1, j=3:  [E,D,C,B,A]  -> lock D
i=2, j=2:  [E,D,C,B,A]  -> lock C

Result in draw order: [E,D,C]
~~~

This is just **one illustrative path**. With the seed used in the Java program, the concrete output may differ because the sequence of j indices depends on the PRNG.

### Cost

- Copying source of length n: **O(n)** time and space.
- Permuting first k positions: O(k) time.
- Copying k results: O(k) output space.

Total for the non-mutating version:

\[
\boxed{\text{O(n+k) time, O(n+k) space including output}.}
\]

Since k≤n, this is often shortened to O(n) time/space; writing O(n+k) highlights the copying cost. If **mutating the source is allowed**, partial Fisher–Yates can run in place with O(k) swaps and O(k) output space. This lesson uses a copy to **avoid side effects** for the caller.

## 9. Without replacement does not mean distinct values

This is a very common semantic mistake.

Source:

~~~text
index:  0  1  2  3
value:  A  A  B  C
~~~

Positions **0 and 1** contain the same value A yet are **two different source items**.

If sampling without replacement picks **indices [0,1]**, the value result is:

~~~text
[A, A]
~~~

This result is **completely valid** for without-replacement sampling by **position**: no position was picked twice.

If the business requirement is **distinct values by `equals`**, a different problem must be defined, such as:

1. Deduplicate values first to build a population of **distinct values**, then sample.
2. Or group by identifier (*id*) if elements share attributes yet represent different real-world entities.
3. Redefine the target distribution: uniform over **positions** is not uniform over **distinct values** when multiplicities exist.

Do not fail a test claiming “without-replacement sampling is buggy” just because `new HashSet<>(selectedValues).size()<k` when the source has duplicate values. When testing the without-replacement invariant, check **source indices** or unique IDs, not just value `equals`.

## 10. Fisher–Yates and flawed approaches

### A. Sorting with a random comparator

A tempting yet **wrong** snippet:

~~~java
list.sort((a, b) -> random.nextBoolean() ? -1 : 1);
~~~

A sort comparator must obey consistent ordering properties such as **antisymmetry** and **transitivity**. A random comparator can violate them, causing the sorting algorithm to give unreliable results or even throw exceptions.

For uniform permutations, use **Fisher–Yates**, not “random sort”.

### B. Swapping with any arbitrary position in the whole array each time

If at every i you draw j from \([0,n)\) instead of \([i,n)\), the “swap n times with arbitrary index” method **does not** generate all permutations with equal probability in general.

Partial Fisher–Yates must pick **from the unfixed part** and exclude already chosen positions from future steps.

### C. Drawing without replacement via rejection

One can repeatedly draw randomly from [0,n) and accept j only if not yet seen. When k is small relative to n, this is usually fast and uniform if draws are truly uniform, yet as k approaches n the number of **rejected duplicate draws** grows rapidly.

The expected number of trials to collect k distinct indices is:

\[
\boxed{
E[\text{draws}]=
\sum_{t=0}^{k-1}\frac{n}{n-t}.
}
\]

For k=n, that is \(n H_n=\Theta(n\log n)\), not O(n) like Fisher–Yates. Hence rejection sampling should not be the default when k is large.

## 11. Reservoir sampling: sampling without replacement from a stream

When data arrives as a **stream** or `Iterable<T>` whose total element count n is unknown beforehand, we cannot easily draw a random index in [0,n) before reading the entire stream.

**Reservoir sampling** selects **k uniform positions without replacement** using only **O(k) memory** and **a single pass** over the source.

Standard rule:

1. Put the **first k elements** into the reservoir.
2. Upon encountering the t-th element, counting from t=1, with t>k:
   - Draw `j` uniformly in \([0,t-1]\).
   - If `j<k`, **replace** the element at `reservoir[j]` with the t-th element.
   - If `j>=k`, discard the new element.
3. After reading all n elements, the reservoir contains a **uniform k-position subset**.

Pseudocode:

~~~text
reservoirSample(stream, k):
    require k >= 0
    reservoir = []
    seen = 0

    for item in stream:
        seen += 1

        if seen <= k:
            reservoir.add(item)
        else:
            j = random integer in [0, seen-1]
            if j < k:
                reservoir[j] = item

    if seen < k:
        reject "stream shorter than sample size"

    return reservoir
~~~

### Example k=2

Stream [A,B,C,D,E]:

- After A,B: reservoir=[A,B].
- Seeing C (3rd element): pick j∈[0,2]; with probability 2/3, C replaces an element in the reservoir.
- Seeing D (4th element): pick j∈[0,3]; with probability 2/4, D enters the reservoir.
- Seeing E (5th element): pick j∈[0,4]; with probability 2/5, E enters the reservoir.

No element is picked **twice**, because the stream visits each source position once and the reservoir holds only elements at current or past source positions.

### Proof of k/n inclusion probability

Consider the element at position t.

If t≤k, it starts in the reservoir with certainty; when processing the r-th element for r>k, the probability it is **not replaced** is \(1-1/r=(r-1)/r\). Its probability of surviving until the end n:

\[
\prod_{r=k+1}^{n}\frac{r-1}{r}=\frac kn.
\]

If t>k, when it arrives, it is kept with probability k/t. It then survives to n with probability:

\[
\prod_{r=t+1}^{n}\frac{r-1}{r}=\frac tn.
\]

Final probability:

\[
\frac kt\cdot\frac tn=\boxed{\frac kn}.
\]

Thus every position has inclusion probability k/n.

### Stronger proof: every subset is equiprobable

Equal **inclusion probabilities** alone do not prove all subsets are equally likely. Reservoir sampling has a stronger inductive proof:

Assume after t elements, every k-position subset has probability \(1/\binom tk\).

- For a subset S **not containing the new element**, S occurs when the prior reservoir was S and the new element replaced nobody. Probability:
  \[
  \frac1{\binom tk}\frac{t+1-k}{t+1}
  =\frac1{\binom{t+1}k}.
  \]
- For a subset S **containing the new element**, write S=T∪{new}, \(|T|=k-1\). There are t−k+1 choices of old element x not in T so that the prior reservoir was T∪{x}. Each prior state had probability \(1/\binom tk\), and the chance x gets replaced by new is \(1/(t+1)\). Total:
  \[
  \frac{t-k+1}{\binom tk(t+1)}
  =\frac1{\binom{t+1}k}.
  \]

Hence at every step t≥k, the reservoir is a **uniform k-position subset** of the first t elements.

### Limitations to state clearly

- Must read the **entire stream** to obtain a uniform sample of the full stream.
- Time **O(n)**, space **O(k)**; suitable when n is large and k is small.
- If the stream is shorter than k, k distinct positions cannot be returned; must error or follow a documented short-return policy.
- The reservoir list is **not necessarily in source order**.
- The illustrative Java implementation uses an `int` counter; if the stream exceeds `Integer.MAX_VALUE` elements, change the counter to long and use proper bounded long index generation without overflow.

## 12. Floyd’s algorithm: picking k indices in a large range

If the goal is to pick k distinct indices in \([0,n)\), where n is known yet n can be huge compared to k, copying the whole population for partial Fisher–Yates takes O(n) space.

**Floyd’s algorithm** (*Floyd’s algorithm for random sampling*) can generate **a uniform k-index subset** in **O(k)** expected space using a `HashSet`.

Procedure, for integer n and k, 0≤k≤n:

~~~text
selected = empty set

for j = n-k .. n-1:
    t = uniform random integer in [0,j]

    if t not in selected:
        selected.add(t)
    else:
        selected.add(j)

return selected
~~~

After the final iteration, there are exactly k distinct indices.

### Example n=5, k=2

Loop runs j=3 then j=4:

- At j=3, pick t∈[0,3], add t.
- At j=4, pick t∈[0,4]. If t is not yet selected, add t; if t is already selected, add j=4.

The total number of primitive choice pairs for t is **4×5=20**, each with probability 1/20. There are \(\binom52=10\) two-element subsets, and the algorithm maps exactly **2 paths** to each subset, so each subset occurs with probability 2/20=1/10.

### Output order is not selection order

The Java version returns indices **sorted ascending** for readability:

~~~text
[0, 1, 8, 9]
~~~

This is an **index set** displayed in ascending order. Do not infer “element 0 was drawn before element 1”. If the application needs a **uniform selection order**, shuffle the k chosen indices using Fisher–Yates afterwards.

### Complexity

Assuming `HashSet` operations take O(1) expected time:

- Selecting k indices: O(k) expected time.
- Space: O(k).
- If returning an **ascending-sorted** list: add O(k log k) for sorting.

Thus the demo uses Floyd when k is small and n is large, **without holding all n elements**. However, if the source consists of non-random-access items, Floyd only produces **indices**; fetching values at those indices from a stream still requires traversing data/proper storage design.

## 13. Choosing an algorithm based on input

| Requirement | Suggested method | Time | Auxiliary space, excluding output |
|---|---|---|---|
| k independent draws, with replacement, List access | `nextInt(n)` k times | O(k) | O(1) |
| k≤n, without replacement, List copyable | Partial Fisher–Yates | O(n+k) | O(n) |
| k≤n, without replacement, source mutable | In-place partial Fisher–Yates | O(k) swaps | O(1) |
| n unknown, one-way stream data | Reservoir sampling | O(n) | O(k) |
| Need only k indices from [0,n), k≪n | Floyd + HashSet | O(k) expected; sort O(k log k) | O(k) |
| Select all n positions once in random order | Full Fisher–Yates | O(n) | O(1) if in-place |
| Need **weighted probability** sampling | Appropriate weighted algorithm | Depends on method | Depends on method |
| Infinite input that cannot be read completely | Redefine “sample of whole stream” | No uniform sample over countably infinite whole | Depends on definition |

**No single method is always optimal**: choice depends on whether data supports random access, whether n is known, whether k/n is small or large, whether source mutation is permitted, whether order or only set matters, and randomness security requirements.

## 14. Independence, dependence, and estimator variance

An important reason to distinguish the two models is not merely “repeats vs. no repeats”, but also the **statistical error of estimators**.

Suppose a finite population has n real values:

\[
z_1,z_2,\ldots,z_n.
\]

Population mean:

\[
\mu=\frac1n\sum_{i=1}^n z_i.
\]

Define population variance with **denominator n**:

\[
\sigma^2=\frac1n\sum_{i=1}^n(z_i-\mu)^2.
\]

Draw k values and compute the sample mean \(\bar z\).

### With replacement

Draws are i.i.d. uniform, so:

\[
E[\bar z]=\mu,\qquad
\boxed{\operatorname{Var}(\bar z)=\frac{\sigma^2}{k}}
\]

for k≥1.

### Without replacement

Draws are **not independent**: picking one value reduces how many times it can appear in the sample. With uniform sampling without replacement and n>1:

\[
E[\bar z]=\mu,
\]

\[
\boxed{
\operatorname{Var}(\bar z)
=\frac{\sigma^2}{k}\frac{n-k}{n-1}.
}
\]

The factor:

\[
\boxed{\frac{n-k}{n-1}}
\]

is a form of the **finite population correction** when \(\sigma^2\) is defined with denominator n. Under the variance convention \(S^2=\sum(z_i-\mu)^2/(n-1)\), the equivalent formula is:

\[
\boxed{\operatorname{Var}(\bar z)=\frac{S^2}{k}\left(1-\frac kn\right)}.
\]

Do not mix the n and n−1 denominator conventions and misapply the correction factor.

### Numerical example n=4, k=2

Population [2,4,6,8]:

\[
\mu=5,\qquad
\sigma^2=((2-5)^2+(4-5)^2+(6-5)^2+(8-5)^2)/4=5.
\]

With replacement:

\[
\operatorname{Var}(\bar z)=5/2=2.5.
\]

Without replacement:

\[
\operatorname{Var}(\bar z)=\frac52\frac{4-2}{4-1}
=\frac53\approx1.6667.
\]

When k=n without replacement, every source element is taken once, so \(\bar z=\mu\) with certainty, **variance equals 0**. With replacement, k=n does not guarantee seeing every position, so sampling error remains (unless all population values are equal).

**Case n=1:** population variance is 0; the formula with denominator n−1 does not directly apply. Without replacement, k can only be 0 or 1; when k=1, the sample mean equals the single element.

## 15. Uniform sampling vs. weighted sampling

The algorithms above default to **each source position having equal weight**.

If position i has weight \(w_i>0\), **weighted sampling** must clearly define:

- With replacement: each draw selects i with probability \(w_i/\sum_jw_j\), draws independent when weights are fixed.
- Without replacement: after picking a position, it is removed; if drawing sequentially proportional to remaining weights, the probability of picking i next is \(w_i/\sum_{\text{remaining}}w_j\).
- There are multiple definitions of “weighted sampling without replacement”; the **inclusion probability in the final sample** is generally not simply \(k w_i/\sum_jw_j\).

### Example with weights 1,2,3

If three positions A,B,C have weights [1,2,3], the first with-replacement draw picks A,B,C with probabilities 1/6,2/6,3/6 respectively.

If drawing **weighted without replacement** and the first draw picks C, the second draw has only A,B left with probabilities 1/3 and 2/3. C is **not** eligible in the second draw.

### Appropriate algorithms

- With replacement: use cumulative distribution + binary search, or the **alias method** when drawing very many times from the same distribution.
- Without replacement under sequential weight-proportional drawing: use appropriate **random priority keys** (e.g., exponential race with keys \(-\ln(U_i)/w_i\), \(U_i\in(0,1]\), taking the k smallest keys) or a structure maintaining total weight.
- Do not apply **uniform** Fisher–Yates and expect it to reflect weights automatically.

**Negative weights, NaN, infinity, and zero total weight must be handled** before calling a weighted algorithm. Picking the wrong weighted model can introduce severe bias even when the random code is completely bug-free.

## 16. Reproducibility, randomness sources, and security

### Fixed seeds for testing

In Java:

~~~java
Random random = new Random(2026L);
~~~

Produces a **reproducible** pseudorandom sequence per the `java.util.Random` algorithm. This is useful for:

- Examples in documentation with deterministic outputs.
- Automated testing and bug reproduction.
- Comparing two implementations under the same test assumptions.

However, **do not pass the same Random object and expect different algorithms to return the same sample**: each algorithm consumes a different number of PRNG calls. For instance, use a **fresh Random with the same seed** for each strategy to keep results independent and stable.

### A fixed seed does not guarantee statistical quality or security

`java.util.Random` is a **pseudorandom** generator; suitable for learning, simulation, and many routine tasks, yet not designed for scenarios where an adversary attempts to predict outputs.

When selecting authentication codes, drawing high-value rewards, generating tokens, or scenarios needing unpredictability, use **`java.security.SecureRandom`** and design the entire security workflow accordingly.

**Mathematical independence** in the with-replacement model is an assumption about an ideal distribution. A computer PRNG with a finite seed is **deterministic**; saying “independent draws” in proofs refers to the probability model the generator approximates, not a claim that bits are genuinely independent in an infinite mathematical sense.

### Avoiding modulo bias

When needing a uniform index in \([0,n)\), prefer the API `rng.nextInt(n)` rather than `randomNumber % n`. A proper bounded generator API handles the case where the PRNG range is not divisible by n, typically via an appropriate rejection technique.

## 17. Java 17+: four sampling methods and independent tests

The program **SamplingReplacementDemo.java** below implements:

1. **`withReplacement`**: draws k times independently from n positions, allowing repeats and k>n.
2. **`withoutReplacement`**: partial Fisher–Yates on a copy of the list, returning k distinct positions in draw order.
3. **`reservoirSample`**: sampling without replacement from an `Iterable` in a single pass, holding only O(k) elements.
4. **`floydIndices`**: picking k distinct indices from [0,n) without allocating n elements, returning sorted ascending results.
5. **Exhaustive enumeration tests** for small cases: n=4,k=2 for partial Fisher–Yates, n=5,k=2 for reservoir and Floyd.
6. **600 randomized test cases** checking length, valid membership, index uniqueness, and non-mutation of the input source.

The code is designed for learning **uniform sampling over source positions**; it does not handle weighted sampling or cryptographic security requirements.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.Set;

public class SamplingReplacementDemo {

    // Uniform draws WITH replacement. Repeated positions are allowed.
    static <T> List<T> withReplacement(
            List<T> population, int k, Random rng) {
        Objects.requireNonNull(population, "population");
        Objects.requireNonNull(rng, "rng");

        if (k < 0) {
            throw new IllegalArgumentException(
                "sample size must be nonnegative"
            );
        }
        if (k > 0 && population.isEmpty()) {
            throw new IllegalArgumentException(
                "cannot draw from an empty population"
            );
        }

        List<T> result = new ArrayList<>(k);
        for (int i = 0; i < k; i++) {
            int index = rng.nextInt(population.size());
            result.add(population.get(index));
        }
        return result;
    }

    // Uniform ordered k-tuple WITHOUT replacement.
    // Copy the source so the caller's List is not rearranged.
    static <T> List<T> withoutReplacement(
            List<T> population, int k, Random rng) {
        Objects.requireNonNull(population, "population");
        Objects.requireNonNull(rng, "rng");

        int n = population.size();
        if (k < 0 || k > n) {
            throw new IllegalArgumentException(
                "sample size must be between 0 and population size"
            );
        }

        List<T> copy = new ArrayList<>(population);
        for (int i = 0; i < k; i++) {
            int j = i + rng.nextInt(n - i);
            Collections.swap(copy, i, j);
        }
        return new ArrayList<>(copy.subList(0, k));
    }

    // Uniform k-subset from an Iterable in one pass and O(k) memory.
    // The returned List is not guaranteed to preserve source order.
    static <T> List<T> reservoirSample(
            Iterable<T> source, int k, Random rng) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(rng, "rng");

        if (k < 0) {
            throw new IllegalArgumentException(
                "sample size must be nonnegative"
            );
        }
        if (k == 0) {
            return new ArrayList<>();
        }

        List<T> sample = new ArrayList<>(k);
        int seen = 0;
        for (T item : source) {
            if (seen == Integer.MAX_VALUE) {
                throw new IllegalArgumentException(
                    "stream too long for int-index demonstration"
                );
            }
            seen++;

            if (seen <= k) {
                sample.add(item);
            } else {
                int j = rng.nextInt(seen); // [0, seen)
                if (j < k) {
                    sample.set(j, item);
                }
            }
        }

        if (seen < k) {
            throw new IllegalArgumentException(
                "stream shorter than requested sample size"
            );
        }
        return sample;
    }

    // Floyd: uniformly sample an UNORDERED k-subset of [0, n).
    // Sorting is for stable presentation, not selection order.
    static List<Integer> floydIndices(
            int n, int k, Random rng) {
        Objects.requireNonNull(rng, "rng");
        if (n < 0 || k < 0 || k > n) {
            throw new IllegalArgumentException(
                "sample size must be between 0 and population size"
            );
        }

        Set<Integer> selected = new HashSet<>();
        for (int j = n - k; j < n; j++) {
            int candidate = rng.nextInt(j + 1);
            if (!selected.add(candidate)) {
                selected.add(j);
            }
        }

        List<Integer> result = new ArrayList<>(selected);
        Collections.sort(result);
        return result;
    }

    static void ensure(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    // Verify the 4*3 equally likely random-index paths
    // map to all 4P2 ordered distinct outputs exactly once.
    static void verifyPartialShuffleExhaustively() {
        boolean[][] visited = new boolean[4][4];
        int paths = 0;

        for (int j0 = 0; j0 < 4; j0++) {
            for (int j1 = 1; j1 < 4; j1++) {
                int[] items = {0, 1, 2, 3};
                int t = items[0];
                items[0] = items[j0];
                items[j0] = t;
                t = items[1];
                items[1] = items[j1];
                items[j1] = t;

                int a = items[0];
                int b = items[1];
                ensure(a != b, "duplicate in partial shuffle");
                ensure(!visited[a][b],
                    "ordered result reached more than once");
                visited[a][b] = true;
                paths++;
            }
        }

        ensure(paths == 12, "wrong number of shuffle paths");
        for (int a = 0; a < 4; a++) {
            for (int b = 0; b < 4; b++) {
                ensure(visited[a][b] == (a != b),
                    "missing or invalid ordered output");
            }
        }
        System.out.println(
            "Partial shuffle enumeration: PASS (12 ordered outcomes)"
        );
    }

    // For n=5,k=2, exactly 3*4*5=60 equiprobable
    // random-index sequences. Each of 10 subsets must
    // arise from exactly 6 sequences.
    static void verifyReservoirExhaustively() {
        int[][] frequency = new int[5][5];

        for (int j3 = 0; j3 < 3; j3++) {
            for (int j4 = 0; j4 < 4; j4++) {
                for (int j5 = 0; j5 < 5; j5++) {
                    int[] reservoir = {0, 1};
                    if (j3 < 2) reservoir[j3] = 2;
                    if (j4 < 2) reservoir[j4] = 3;
                    if (j5 < 2) reservoir[j5] = 4;

                    int a = Math.min(reservoir[0], reservoir[1]);
                    int b = Math.max(reservoir[0], reservoir[1]);
                    ensure(a != b, "duplicate reservoir index");
                    frequency[a][b]++;
                }
            }
        }

        int subsets = 0;
        for (int a = 0; a < 5; a++) {
            for (int b = a + 1; b < 5; b++) {
                ensure(frequency[a][b] == 6,
                    "reservoir subset not uniformly represented");
                subsets++;
            }
        }
        ensure(subsets == 10, "wrong subset count");
        System.out.println(
            "Reservoir enumeration: PASS (10 subsets, 6 paths each)"
        );
    }

    // For n=5,k=2, Floyd uses 4*5=20 equiprobable
    // random-index paths; each of 10 subsets has 2 paths.
    static void verifyFloydExhaustively() {
        int[][] frequency = new int[5][5];

        for (int j3 = 0; j3 < 4; j3++) {
            for (int j4 = 0; j4 < 5; j4++) {
                Set<Integer> selected = new HashSet<>();
                selected.add(j3);
                if (!selected.add(j4)) {
                    selected.add(4);
                }

                List<Integer> sorted = new ArrayList<>(selected);
                Collections.sort(sorted);
                ensure(sorted.size() == 2,
                    "Floyd did not choose two distinct indices");
                frequency[sorted.get(0)][sorted.get(1)]++;
            }
        }

        int subsets = 0;
        for (int a = 0; a < 5; a++) {
            for (int b = a + 1; b < 5; b++) {
                ensure(frequency[a][b] == 2,
                    "Floyd subset not uniformly represented");
                subsets++;
            }
        }
        ensure(subsets == 10, "wrong subset count");
        System.out.println(
            "Floyd enumeration: PASS (10 subsets, 2 paths each)"
        );
    }

    static void verifyRandomizedInvariants() {
        Random test = new Random(42L);
        int cases = 600;

        for (int t = 0; t < cases; t++) {
            int n = test.nextInt(13);
            int k = test.nextInt(n + 1);
            int draws = n == 0 ? 0 : test.nextInt(19);

            List<Integer> source = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                source.add(i);
            }
            List<Integer> before = new ArrayList<>(source);

            List<Integer> without = withoutReplacement(
                source, k, new Random(test.nextLong())
            );
            List<Integer> streaming = reservoirSample(
                source, k, new Random(test.nextLong())
            );
            List<Integer> floyd = floydIndices(
                n, k, new Random(test.nextLong())
            );
            List<Integer> with = withReplacement(
                source, draws, new Random(test.nextLong())
            );

            ensure(without.size() == k
                    && streaming.size() == k
                    && floyd.size() == k
                    && with.size() == draws,
                "wrong sample size");
            ensure(new HashSet<>(without).size() == k,
                "partial shuffle repeated a source index");
            ensure(new HashSet<>(streaming).size() == k,
                "reservoir repeated a source index");
            ensure(new HashSet<>(floyd).size() == k,
                "Floyd repeated a source index");

            for (int value : without) {
                ensure(source.contains(value), "invalid shuffle value");
            }
            for (int value : streaming) {
                ensure(source.contains(value), "invalid reservoir value");
            }
            for (int value : floyd) {
                ensure(source.contains(value), "invalid Floyd value");
            }
            for (int value : with) {
                ensure(source.contains(value), "invalid with-replacement value");
            }
            ensure(source.equals(before), "source was changed");

            for (int i = 1; i < floyd.size(); i++) {
                ensure(floyd.get(i - 1) < floyd.get(i),
                    "Floyd output is not sorted distinct");
            }
        }

        System.out.println(
            "Randomized sample invariants: PASS (" + cases + " cases)"
        );
    }

    public static void main(String[] args) {
        List<String> population =
            List.of("A", "B", "C", "D", "E");

        List<String> with =
            withReplacement(population, 9, new Random(2026L));
        List<String> without =
            withoutReplacement(population, 3, new Random(2026L));
        List<String> streaming =
            reservoirSample(population, 3, new Random(2026L));
        List<Integer> indices =
            floydIndices(10, 4, new Random(2026L));

        System.out.println("Population: " + population);
        System.out.println("With replacement (9): " + with);
        System.out.println("Without replacement (3): " + without);
        System.out.println("Reservoir streaming (3): " + streaming);
        System.out.println(
            "Floyd indices (10 choose 4, sorted): " + indices
        );
        System.out.println(
            "With replacement allows k>n: "
                + (with.size() > population.size())
        );
        System.out.println(
            "Without replacement unique source positions: "
                + (new HashSet<>(without).size() == without.size())
        );
        System.out.println(
            "Empty population, zero draws: "
                + withReplacement(List.of(), 0, new Random(1L))
        );

        verifyPartialShuffleExhaustively();
        verifyReservoirExhaustively();
        verifyFloydExhaustively();
        verifyRandomizedInvariants();

        try {
            withReplacement(List.of(), 1, new Random(1L));
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Empty population rejected: " + e.getMessage()
            );
        }
        try {
            withoutReplacement(population, 6, new Random(1L));
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Oversized no-replacement sample rejected: "
                    + e.getMessage()
            );
        }
        try {
            reservoirSample(List.of("A", "B"), 3, new Random(1L));
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Short stream rejected: " + e.getMessage()
            );
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 SamplingReplacementDemo.java
java SamplingReplacementDemo
~~~

**Deterministic stdout with the seeds in the program:**

~~~text
Population: [A, B, C, D, E]
With replacement (9): [E, A, C, A, E, D, D, B, E]
Without replacement (3): [E, B, D]
Reservoir streaming (3): [E, B, D]
Floyd indices (10 choose 4, sorted): [0, 1, 8, 9]
With replacement allows k>n: true
Without replacement unique source positions: true
Empty population, zero draws: []
Partial shuffle enumeration: PASS (12 ordered outcomes)
Reservoir enumeration: PASS (10 subsets, 6 paths each)
Floyd enumeration: PASS (10 subsets, 2 paths each)
Randomized sample invariants: PASS (600 cases)
Empty population rejected: cannot draw from an empty population
Oversized no-replacement sample rejected: sample size must be between 0 and population size
Short stream rejected: stream shorter than requested sample size
~~~

**Note on the example:** `withoutReplacement` and `reservoirSample` happened to return the same `[E,B,D]` with the same seed 2026 in the example. That **does not** mean the two algorithms return the same result for every seed, nor that the reservoir order is a uniform random permutation. What must match is the **distribution over the chosen index set**, not individual outcomes from the same seed.

## 18. Explaining key parts of the Java code

### A. With replacement

The function draws k indices in `[0,n)`, never mutating the source or recording chosen positions. This is why elements can appear multiple times.

With k=0, the function returns an empty list **even when the population is empty**. With k>0 and n=0, it throws an error instead of calling `rng.nextInt(0)`.

### B. Partial Fisher–Yates

The function creates `new ArrayList<>(population)` to avoid mutating the input. Once a[i] is locked in iteration i, later iterations only draw positions from i+1 onward, so a selected position can never return.

The code returns a **copy of the subList**, not a view backed by the internal list that might later mutate. There is no `HashSet` in partial shuffle; index uniqueness comes from the **permutation structure**.

### C. Reservoir

The function holds only k elements without knowing n beforehand. After seeing `seen` elements, a new element is kept with probability k/seen when seen>k.

If k=0, the code returns empty immediately without reading the stream; this is a valid **API policy** because a size-0 sample does not require knowing n. If k>stream length, the code throws **after exhausting the stream**. For non-repeatable sources, callers should know a failing call consumes the stream.

### D. Floyd

The function returns only indices, not source values. Because it uses a `HashSet`, uniformity is over **sets** of indices, not HashSet iteration order. Results are sorted with `Collections.sort` for deterministic presentation.

With nonnegative `int` n and 0≤k≤n, the loop j runs from n−k to n−1; `j+1` always lies in `[1,n]` and is a valid bound for `Random.nextInt`. It never allocates an array of size n; that is why it fits large n and small k.

### E. Structural tests

`verifyPartialShuffleExhaustively` does not rely on “running Random many times”. It **enumerates 12 index paths** of partial shuffle for n=4,k=2 and verifies each distinct index tuple appears exactly once.

`verifyReservoirExhaustively` enumerates **3×4×5=60** random decision sequences for n=5,k=2; verifying each of the \(\binom52=10\) subsets has **exactly 6 paths**.

`verifyFloydExhaustively` enumerates **4×5=20** decision sequences for n=5,k=2; verifying each subset has **exactly 2 paths**.

`verifyRandomizedInvariants` also tests 600 combinations of n,k and different seeds, checking size, source membership, no repeated **indices** in the three without-replacement methods, sorted Floyd output, and unchanged source.

**Exhaustive tests only prove correctness for the enumerated small n,k cases.** Correctness for general n,k rests on the **probabilistic proofs and invariants** in earlier sections.

## 19. Verifying uniformity and avoiding “lucky testing”

Outputs from a PRNG can look random while the algorithm remains biased. For example, sorting with a random comparator can favor some orderings over others.

A strong QA strategy combines:

1. **Distribution proof:** such as probability \(1/P(n,k)\) for partial Fisher–Yates and \(\binom nk^{-1}\) for reservoir/Floyd.
2. **Exhaustive enumeration of small random choices:** counting exact frequencies of each outcome.
3. **Invariant checks:** exact size, valid indices, no duplicate indices if without replacement, source unmodified if promised by the API.
4. **Statistical tests across multiple seeds:** empirical frequencies should stay near the theoretical distribution within reasonable sampling error; such tests are **empirical evidence**, not a proof.
5. **Boundary tests:** n=0, n=1, k=0, k=1, k=n, k>n, source with duplicate values, very large source, short stream, and invalid inputs.

### Example of checking inclusion frequencies

For n=5, k=2, uniform sampling without replacement gives each index selection probability **2/5=0.4**. If you perform many independent sampling runs and count how often an index appears, the empirical rate will **fluctuate around 0.4**.

Do not assert that all indices are picked strictly equally in finite trials. Statistical outputs are random, so **frequency discrepancies do not automatically prove an algorithm is buggy**. Conversely, rates near 0.4 in a few runs do not prove a method uniform without a sound argument.

### How do exhaustive tests differ from randomized tests?

An exhaustive test for n=5,k=2 inspects **every random decision path** in the small problem, confirming all 10 subsets have the exact same path count; a randomized test visits only a finite sample of paths. Combining both is usually more effective than merely running millions of Monte Carlo trials.

## 20. Use in bootstrapping, data splitting, and randomized algorithms

### Bootstrap

**Bootstrap** usually samples **with replacement**, with size equal to the original observation count n, to simulate multiple resampled datasets. Because replacement is used, an observation can appear multiple times and another may not appear at all in a bootstrap sample.

The expected number of **distinct observation positions** in a bootstrap sample with k=n is:

\[
n\left[1-\left(1-\frac1n\right)^n\right]
\approx n(1-e^{-1})\approx0.632n
\]

for large n. This is the source of the rule-of-thumb **63.2% distinct observations** in traditional bootstrapping.

### Train/test splitting

When splitting data rows into train/test so that **each position goes to only one side**, one typically uses **without-replacement shuffling** or picks test indices without replacement and takes the complement for train. Drawing with replacement does not directly partition all data since rows can repeat and be omitted.

Group and time constraints must also be considered to avoid data leakage: uniform row-level selection may be insufficient if multiple rows share a user or represent timestamps of a time series.

### Randomized algorithms

In randomized algorithms like pivot selection in Quickselect/Quicksort, we pick **one pivot** from the active range; when the algorithm recurses on a subrange, it is not simply “sampling k without replacement over the whole array”. The candidate pool at each step must be specified.

If a problem uses k distinct random elements for testing, whether the distribution is over **sets** or **sequences** can affect correctness/expected complexity. Do not swap without-replacement sampling with with-replacement if the solution relies on uniqueness.

### A/B testing and user selection

If you want to select k **distinct** users for a survey, sample by **user ID** without replacement, not over a table containing many transaction rows per user. Drawing uniformly over transaction rows gives users with more rows a higher probability of being selected.

This shows choosing the right **sampling unit** matters even more than implementing the random technique properly.

## 21. Boundaries and common mistakes

| Case | With replacement | Without replacement |
|---|---|---|
| n=0, k=0 | Return [] | Return [] |
| n=0, k>0 | No position to draw → error | Cannot select → error |
| n=1, k=1 | Select the sole position | Select the sole position |
| n=1, k=10 | Valid, repeat one position 10 times | Invalid |
| k=0, n>0 | Empty sample | Empty sample |
| k=n | May repeat and omit positions | Must include every position once |
| k>n | Valid for n>0 | Error |
| Data with two positions having same value | Can re-draw same position | Can display same value from distinct positions |
| Source is a stream of unknown n | Needs suitable access/draw definition | Single-pass reservoir |
| Very large n, small k | Draw k indices | Floyd to avoid n-element array |
| Uniform selection order required | With-replacement draws in order | Partial Fisher–Yates |
| Only unordered subset needed | With replacement yields multiset | Reservoir/Floyd/partial shuffle ignoring order |

### List of mistakes to avoid

1. **Confusing without replacement with “values must be distinct”** when two source positions hold the same value.
2. **Using with-replacement when k distinct elements are required**, then deduplicating afterwards without adjusting the distribution.
3. **Assuming two without-replacement draws are independent**, getting conditional probabilities wrong.
4. **Assuming all with-replacement multisets are equiprobable**, ignoring permutation counts per multiset.
5. **Applying \(1/\binom nk\) to ordered samples**, using the wrong sample space.
6. **Applying \(1/n^k\) to without-replacement samples**, using the wrong denominator after each draw.
7. **Allowing k>n without replacement**, returning an undersized sample or infinite loop.
8. **Calling `nextInt(0)`** when source is empty and k>0.
9. **Using `random.nextInt() % n` and ignoring modulo bias** or negative values.
10. **Using `Math.abs(Integer.MIN_VALUE)`**, which stays negative.
11. **Sorting with a random comparator**, violating comparator contracts.
12. **Swapping each position i with all of [0,n) instead of the unfixed part**, biasing permutations.
13. **Using a HashSet to deduplicate while forgetting rejection probability/complexity when k approaches n**.
14. **Mutating the source list without permission or notice**, breaking downstream steps.
15. **Returning a `subList` view as a long-lived result while the underlying list changes**, causing unexpected side effects.
16. **Reservoir replacing with an out-of-range index**: must draw j in [0,seen−1].
17. **Reservoir starting with fewer than k elements even when the stream is long enough**, skewing distribution.
18. **Reservoir always keeping the new element**, over-weighting later elements.
19. **Reservoir writing the new element into all slots simultaneously**, breaking without-replacement.
20. **Misinterpreting reservoir order as arrival order or a uniform permutation**, neither guaranteed by the algorithm.
21. **Failing to check stream shorter than k**, returning a short sample when the API promises exact k.
22. **Letting the `seen` counter overflow**, calling `nextInt` with an invalid or negative bound.
23. **Floyd using `nextInt(n)` every iteration instead of `nextInt(j+1)`**, altering the distribution.
24. **Floyd failing to handle HashSet collisions by adding j**, yielding fewer than k indices.
25. **Thinking sorted Floyd output is the draw order**, misunderstanding sample order.
26. **Using uniform Fisher–Yates for weighted problems**, failing the desired distribution.
27. **Assuming weighted without replacement has inclusion probability \(k w_i/\sum w\)** in every model, false in general.
28. **Testing only uniqueness without checking probabilities**: always returning [0,1,...,k−1] is unique yet not uniformly random.
29. **Using Random(seed) for security tokens**, allowing adversaries to predict values given enough info.
30. **Comparing simulated frequencies to exact theoretical values without statistical margin**, causing false failures.
31. **Ignoring sampling unit semantics**, drawing by record instead of by target user/entity.
32. **Mixing population variance formulas with denominator n and n−1**, misapplying finite population correction.
33. **Holding all elements in memory when the source is a large stream**, wasting reservoir’s advantage.
34. **Using Floyd to pick indices when the source lacks random access**, requiring stream scan to retrieve values and re-analysis of cost.
35. **Leaving k=0 policy unspecified**, causing inconsistent API behavior.

## 22. Practice exercises and self-check questions

**Exercise 1.** Population has n=3 positions, draw k=2 with replacement. How many outcome sequences are there?

*Answer:* \(3^2=9\).

**Exercise 2.** Same n=3,k=2 without replacement. How many ordered sequences are there?

*Answer:* \(3\cdot2=6\).

**Exercise 3.** Same as Exercise 2, how many unordered subsets?

*Answer:* \(\binom32=3\).

**Exercise 4.** Is with-replacement sample [A,A] valid?

*Answer:* Yes, because a chosen position is allowed to appear again.

**Exercise 5.** Can a without-replacement sample from [A,A,B] have values [A,A]?

*Answer:* Yes, if the two A’s are at **two different source positions**.

**Exercise 6.** For n=5,k=2, what is the probability a fixed position appears at least once with replacement?

*Answer:* \(1-(4/5)^2=9/25\).

**Exercise 7.** For n=5,k=2 without replacement, what is the inclusion probability of a fixed position?

*Answer:* **2/5**.

**Exercise 8.** If k>n, which method remains valid?

*Answer:* **With replacement** if n>0; without replacement must reject.

**Exercise 9.** Drawing k times with replacement, what is the probability all positions are distinct for k≤n?

*Answer:* \(n(n-1)\cdots(n-k+1)/n^k\).

**Exercise 10.** Expected number of distinct positions in k with-replacement draws?

*Answer:* \(n[1-(1-1/n)^k]\).

**Exercise 11.** Why does partial Fisher–Yates pick j from [i,n) instead of [0,n)?

*Answer:* Elements before i are already fixed; drawing from the unfixed part guarantees no repeats and uniformity.

**Exercise 12.** Why is sorting with a random comparator not a valid shuffle?

*Answer:* The comparator can violate consistency/transitivity of order relations and does not guarantee equiprobable permutations.

**Exercise 13.** Given a stream of unknown n, needing k elements without replacement in O(k) space, what do you use?

*Answer:* **Reservoir sampling**.

**Exercise 14.** At the t-th element (t>k) in reservoir sampling, what is the probability the new element is kept?

*Answer:* **k/t**.

**Exercise 15.** What is the probability each position of an n-element stream ends up in the final reservoir?

*Answer:* **k/n**.

**Exercise 16.** Does Floyd’s algorithm need to allocate an n-element array?

*Answer:* No; only an O(k) HashSet is needed to pick k indices in [0,n).

**Exercise 17.** Does Floyd’s sorted returned list indicate selection order?

*Answer:* No, it is only **display order of the index set**.

**Exercise 18.** For population [2,4,6,8] and k=2, what is the variance of the sample mean with replacement?

*Answer:* **2.5** with \(\sigma^2=5\).

**Exercise 19.** Same population and k without replacement, what is the sample mean variance?

*Answer:* **5/3**, by finite population correction.

**Exercise 20.** When k=n without replacement, does the sample mean have sampling error?

*Answer:* No; the sample contains every position once, so its mean equals the population mean.

**Exercise 21.** If 100 distinct users are needed and one user has many transaction records, what should the sampling unit be?

*Answer:* **Unique user ID**, not individual transaction rows.

**Exercise 22.** If each user has a different selection weight, is uniform partial Fisher–Yates valid?

*Answer:* No; a **weighted sampling** algorithm with the defined probability rule is needed.

**Exercise 23.** For reproducible results in learning/Java tests, what do you use?

*Answer:* `new Random(seed)` and pass rng through methods.

**Exercise 24.** To generate hard-to-predict values for security scenarios, should you use Random with a fixed seed?

*Answer:* No; consider **SecureRandom** with proper security procedures.

**Exercise 25.** Reservoir and Floyd both return each subset uniformly; must they return the same result for an identical seed?

*Answer:* No. They make different PRNG calls and state transitions; equivalence is in **distribution**, not single-seed outcomes.

**Exercise 26.** Are checking `sample.size()==k` and `new HashSet(sample).size()==k` enough to prove uniform without-replacement sampling?

*Answer:* No. That only verifies size/uniqueness; a **proof or distribution test** is required to assess uniformity.

**Summary:** Sampling **with replacement** draws k times independently from n positions, each sequence having probability \(1/n^k\); k can exceed n and positions can repeat. Sampling **without replacement** yields k distinct positions, k≤n, with every distinct k-tuple having probability \(1/P(n,k)\) and every k-subset having probability \(1/\binom nk\). When random access is available, use **partial Fisher–Yates**; when the source is a stream of unknown n, use **reservoir sampling**; when only k indices from a huge range n are needed, use **Floyd**. Always separate **source positions from values**, **draw order from subsets**, **uniform models from weighted models**, handle n=0/k=0/k>n boundaries, and draw indices via APIs avoiding modulo bias. Uniformity proofs together with exhaustive small-case oracles form the foundation for trusting randomized algorithms, rather than eyeballing a few random-looking samples.
