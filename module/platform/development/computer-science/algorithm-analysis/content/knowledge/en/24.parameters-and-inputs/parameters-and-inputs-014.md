# Comparing worst-case guarantees with data-conditional guarantees

A time bound such as \(O(n\log n)\) is usually understood as a guarantee applying to every valid input of size \(n\). However, practical data does not always have arbitrary structure: a sequence may be nearly sorted, a graph may be sparse, the number of distinct values may be small, or query keys may follow a certain distribution. By exploiting these properties, we can prove a better bound for the subset of inputs satisfying the condition.

Two types of statements must be distinguished. **General (worst-case) guarantees** apply to the entire input domain without extra assumptions on data structure. **Data-conditional guarantees** apply only when the input satisfies an explicitly stated property, parameter, or distributional model. A conditional guarantee can express time in terms of inversion count, edge count, ascending run count, distinct value count, or another data feature.

The more specific the condition, the tighter the bound can be for the target cases, yet the narrower the conclusion's scope. A distribution-based average bound does not mean every input runs fast; a high-probability bound still permits some slow runs; and a data property helps only if we know it or can exploit it at reasonable cost. This lesson establishes how to state each guarantee type precisely using sorting, hashing, search, and graphs as examples, and provides a workflow for choosing and reporting bounds properly.

## 1. Two different questions when analyzing an algorithm

When evaluating an algorithm, separate two questions:

1. Is the algorithm correct for every valid input?
2. How much time and memory does the algorithm need on each type of input?

An algorithm can always be correct while its running time varies drastically with data structure. Conversely, a nice time bound under some assumption does not by itself prove the algorithm is correct if the input assumption is violated.

For example, binary search returns the right result when the sequence is sorted. If the sequence is unsorted, the algorithm's precondition no longer holds. Within the scope of sorted sequences, \(O(\log n)\) time applies to every query value, without needing to assume queries are uniformly distributed.

Therefore, when reading a performance statement, determine:

- Which input domain is considered?
- Which data property is assumed?
- Does the bound apply to every input in that domain, on average, or with high probability?
- If probability appears, is it over the input distribution or the algorithm's internal randomness?
- Has the cost of checking, creating, or maintaining the data condition been counted?

## 2. General worst-case guarantees

Let \(X_n\) be the set of all valid inputs of size \(n\), and \(T_A(x)\) be the running time of algorithm \(A\) on input \(x\). A general worst-case guarantee has the form:

\[
\boxed{\forall x\in X_n,\quad T_A(x)\le g(n).}
\]

In other words:

\[
\boxed{T_A^{\mathrm{worst}}(n)
=\max_{x\in X_n}T_A(x)=O(g(n)).}
\]

There is no need to know whether data is nearly sorted, sparse, or uniformly distributed. As long as the input belongs to the valid domain and has size \(n\), the stated bound must hold.

### 2.1. Practical significance

Worst-case guarantees are useful when:

- A maximum time limit is required for every permitted input.
- Inputs may be controlled by users or adversaries.
- A rare yet very slow case still causes serious consequences.
- No reliable input distribution model exists.
- Algorithms must be compared under a standard independent of observed data.

For example, heapsort and mergesort have \(O(n\log n)\) worst-case time bounds in the standard comparison model. This bound holds whether the input sequence is sorted, reversed, or has many repeated values, as long as the algorithm is implemented per the analysis assumptions.

### 2.2. Worst case does not mean every input takes exact g(n)

The statement \(O(g(n))\) is an upper bound. Many inputs can run substantially faster. It merely says no valid input exceeds the stated growth order, ignoring constants and asymptotic thresholds.

An algorithm with an \(O(n^2)\) worst-case bound can still run in \(O(n)\) on favorable data. To express that, we need a more detailed analysis by data property.

## 3. Conditional guarantees on data properties

Suppose \(\phi(x)\) is a property or parameter of the input, such as the number of inversions in a sequence, number of edges in a graph, or number of distinct values. A conditional bound can be written:

\[
\boxed{
\forall x\in X_n\text{ satisfying }C,\quad
T_A(x)\le h(n,\phi(x)),
}
\]

where \(C\) describes the data condition.

Example:

\[
T_A(x)=O(n+I(x)),
\]

where \(I(x)\) is the inversion count of the input sequence. This bound states that time grows with both element count and sequence disorder.

A conditional guarantee can still be a worst-case guarantee within the conditioned data group. It is not necessarily average-case or probabilistic. If the inequality holds for all inputs having property \(C\), we can state:

\[
T_{A,C}^{\mathrm{worst}}(n)
=\max_{x\in X_n:C(x)}T_A(x)
=O\left(\max_{x\in X_n:C(x)}h(n,\phi(x))\right).
\]

### 3.1. Conditions must be stated clearly

One should not write “the algorithm is fast on real data” without describing what properties real data has. Instead, state verifiable or definable properties:

- Inversion count \(I\) does not exceed a threshold.
- The sequence has \(r\) natural monotonic runs.
- The graph has \(m\) edges, with \(m=O(n)\).
- There are \(d\) distinct values among \(n\) records.
- Maximum degree of the graph is \(\Delta\).
- Treewidth of the graph does not exceed \(t\).
- Keys are drawn independently from a specified distribution.

Each condition leads to a different conclusion scope. For instance, \(m=O(n)\) is a sparse-graph condition; it does not mean every graph algorithm runs in linear time.

## 4. Distinguishing parameterized bounds from distributional assumptions

There are two common ways to describe data.

**Structural parameter:** \(\phi(x)\) is determined directly from a specific input. For example, inversion count, edge count, or treewidth. Parameterized bounds can hold for each individual input without probability.

**Distributional model:** inputs are assumed generated according to a distribution \(D_n\). We analyze expectation or probabilities under that distribution. Results depend on whether the distribution matches real data.

The two approaches can be combined. An algorithm may have a bound in parameter \(k\), and then we analyze the distribution of \(k\) to estimate average performance. However, one must not turn an average result into a bound for every input.

## 5. Four common guarantee forms

| Guarantee form | Question answered | Typical notation |
|---|---|---|
| General worst-case | How much does the hardest valid input cost? | \(\max_x T(x)\) |
| Conditional worst-case | Among inputs satisfying \(C\), how much does the hardest case cost? | \(\max_{x:C(x)}T(x)\) |
| Average-case | What is expected time over the input distribution? | \(\mathbb{E}_{x\sim D}[T(x)]\) |
| High-probability | What is the probability of exceeding a time threshold? | \(P(T(x)>g(n,\delta))\le\delta\) |

Additionally, **smoothed analysis** studies expected time after an input undergoes small noise under a specified model. Each guarantee type answers a different question and its conditions must be preserved when interpreting results.

## 6. Example: insertion sort and inversion count

Insertion sort builds a sorted prefix. At step \(i\), the algorithm takes the current element and shifts elements larger than it to the right to insert it into the proper position.

Suppose a sequence has \(n\) elements. An **inversion** is a pair of indices \(i<j\) with \(A[i]>A[j]\). Let:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Inversion count measures how unsorted the sequence is. A non-decreasing sequence has \(I=0\); a strictly decreasing sequence of distinct elements has:

\[
I=\frac{n(n-1)}2.
\]

### 6.1. Time bound by inversion count

In insertion sort, each shift of an element larger than the inserted key corresponds to removing one inversion from the prefix under processing. Total shifts across the entire algorithm do not exceed \(I(A)\).

Each outer loop iteration adds a constant number of checks besides shifts. Since there are \(n-1\) iterations:

\[
T_{\mathrm{insert}}(A)=O(n+I(A)).
\]

Including writing and shifting elements, the total number of operations is bounded by the same order.

### 6.2. General bound derived from conditional bound

Since:

\[
0\le I(A)\le\frac{n(n-1)}2,
\]

we deduce:

\[
T_{\mathrm{insert}}(A)=O(n^2)
\]

for all sequences. This is the general worst-case bound of insertion sort.

Yet if the input is nearly sorted and \(I(A)=O(n)\), the conditional bound becomes:

\[
T_{\mathrm{insert}}(A)=O(n).
\]

The two results do not contradict each other. The first bound applies to all sequences; the second applies to sequences with linear inversion count.

### 6.3. Concrete examples

Consider three sequences with the same \(n=6\):

| Sequence | Inversions \(I\) | Bound \(O(n+I)\) |
|---|---:|---:|
| \(1,2,3,4,5,6\) | 0 | \(O(n)\) |
| \(1,3,2,4,6,5\) | 2 | \(O(n)\) |
| \(6,5,4,3,2,1\) | 15 | \(O(n^2)\) |

Equal sizes yet different data structures lead to different costs. This is a classic example of an input-sensitive algorithm.

## 7. General and conditional guarantees can hold simultaneously

An algorithm can have multiple bounds:

\[
T(A)=O(n+I(A))
\]

and since \(I(A)=O(n^2)\):

\[
T(A)=O(n^2).
\]

The first bound is more informative when \(I(A)\) is known. The second is simpler and applies directly in size \(n\).

When reporting an algorithm, one can state both:

- General worst-case bound: \(O(n^2)\).
- Data-sensitive bound: \(O(n+I)\).
- Consequence on nearly sorted sequences: \(O(n)\) if \(I=O(n)\).

One should not drop the general bound merely because the conditional bound is better. If the condition is not guaranteed, readers still need to know the worst-case limit.

## 8. Example: sparse graphs and dense graphs

For a graph \(G=(V,E)\), set:

\[
n=|V|,\qquad m=|E|.
\]

An adjacency-list traversal visiting every vertex and edge typically runs in:

\[
O(n+m).
\]

This is a bound in two structural features. For sparse graphs \(m=O(n)\), we have:

\[
O(n+m)=O(n).
\]

For the densest simple undirected graph:

\[
m\le\frac{n(n-1)}2=O(n^2),
\]

so the general bound in \(n\) is \(O(n^2)\).

Reporting only \(O(n^2)\) misses the benefit on sparse graphs. Reporting only \(O(n)\) is wrong on dense graphs. The bound \(O(n+m)\) preserves data information and covers both cases.

### 8.1. When does the sparsity condition help?

A graph is called sparse in an input family if edge count grows linearly with vertex count, such as \(m\le cn\) for a constant \(c\). The \(O(n+m)\) bound is then linear.

The condition “sparse graph” must be tied to a specific definition or assumption. Observing only a few graphs with few edges is not enough to prove all future data always satisfies \(m=O(n)\).

## 9. Example: hashing and distributional assumptions

Hash tables are commonly described as supporting lookup, insertion, and deletion in \(O(1)\) expected time, if the load factor is kept constant and the hash function distributes keys evenly enough under the analysis model.

Suppose there are \(n\) keys and \(M\) table slots. Load factor:

\[
\alpha=\frac nM.
\]

In chaining, if keys distribute evenly across slots, the expected number of keys in the list at an accessed slot is \(O(\alpha)\). If \(\alpha=O(1)\), expected lookup time is \(O(1)\) under the simple model.

### 9.1. Hidden conditions in the statement

The statement “hash lookup is \(O(1)\)” often omits important conditions:

- Load factor is bounded.
- Hash function has distributional properties matching the model.
- Hash computation cost is constant or counted separately by key length.
- Key selection or adversary observation of the hash function does not break required independence assumptions.

If many keys collide into the same slot, chaining lookup can take \(O(n)\) in the worst case.

### 9.2. Hash-function randomness vs. input distribution

Two sources of randomness must be distinguished:

1. Input keys are drawn from a distribution \(D\).
2. The algorithm picks a random hash function from a function family.

An expectation proof over hash-function choice for a fixed key set is not the same as an expectation proof over a key distribution. State clearly which random variable expectation is taken over.

## 10. Example: interpolation search and key distribution

Interpolation search estimates a key's position based on key values at the endpoints of the search interval. With numeric keys distributed nearly uniformly over the value range, estimation can bring the algorithm near the target position faster than binary search in an ideal model.

In a model of independent keys uniformly distributed on a numeric interval, standard analyses give expected search time around:

\[
O(\log\log n)
\]

under appropriate assumptions.

However, if keys cluster unevenly or have vastly differing gaps, interpolation can repeatedly pick poor positions and worst-case time can be:

\[
O(n).
\]

Binary search still has an \(O(\log n)\) worst-case bound on sorted arrays without assuming any key-value distribution. Therefore:

- Interpolation search can exploit distributional conditions to improve expectation.
- Binary search has a stronger worst-case guarantee and depends less on data models.

This is a trade-off between expected performance under assumptions and bounds for all inputs.

## 11. Average-case: expectation over input distribution

Let \(D_n\) be a distribution over the set of inputs of size \(n\). Average-case time under this model is:

\[
\boxed{
\mathbb{E}_{x\sim D_n}[T_A(x)]
=\sum_{x\in X_n}P_{D_n}(x)T_A(x).
}
\]

For large or infinite input domains, the sum is understood as the corresponding expectation.

Average-case does not mean taking times on a test dataset and averaging them. It is a mathematical statement about distribution \(D_n\). For the result to be meaningful, the distributional model must be specified or justified.

### 11.1. Rare yet very slow inputs

An algorithm may run fast on most inputs yet very slowly on a small group. If the rare group has sufficiently low probability, expectation can still be small.

That does not eliminate the worst case. If an application cannot tolerate any overly slow run, average-case is insufficient to guarantee requirements.

### 11.2. When the distribution changes, conclusions can change

If data was initially assumed uniformly distributed yet the system later receives purposefully chosen user inputs, the old model may no longer hold. Average-case results must be re-examined when data sources, user behavior, or data-generation pipelines change.

## 12. High-probability: guarantees with high probability

A high-probability statement usually has the form:

\[
\boxed{
P(T_A(x,R)>g(n,\delta))\le\delta,
}
\]

where \(R\) can be internal algorithm randomness, data randomness, or both; \(\delta\) is the target failure probability.

Equivalently:

\[
P(T_A(x,R)\le g(n,\delta))\ge1-\delta.
\]

One must clarify which random source probability is taken over. If input \(x\) is held fixed and only the algorithm is randomized, the result is a guarantee over \(R\). If the input is drawn from \(D_n\), the result also depends on the data model.

### 12.1. “With high probability” needs quantification

A qualitative statement “runs fast with high probability” is insufficient for evaluation. State:

- Time threshold \(g(n,\delta)\).
- Error probability \(\delta\).
- How \(\delta\) depends on \(n\), if applicable.
- Independence or distributional assumptions used in the proof.

For example, \(\delta=n^{-3}\) gives an exceedance probability decaying with input size. A value \(\delta=0.1\) is a weaker guarantee if the application demands very high reliability.

## 13. Smoothed analysis

Smoothed analysis sits between worst-case and average-case. Instead of assuming inputs are completely random, we start from an arbitrary input \(x\), then add small noise under a specified model. We analyze expected time over the noise:

\[
\mathbb{E}_{\eta}[T_A(x+\eta)].
\]

A general statement form takes the supremum over original inputs \(x\) of the post-noise expectation:

\[
\sup_x\mathbb{E}_{\eta}[T_A(x+\eta)].
\]

The noise model must state distribution, amplitude, and how noise acts on the data. One cannot claim an algorithm has good smoothed complexity without defining the perturbation.

Smoothed analysis is useful when real inputs may not be purely random yet typically have measurement errors, numerical noise, or small variations. It helps explain why an algorithm with a bad worst case can still perform well on naturally noisy data.

## 14. Table distinguishing quantifiers

The deepest difference among guarantees lies in quantifiers and expectations:

| Type | Statement | Scope |
|---|---|---|
| Worst-case | \(\forall x\in X_n:T(x)\le g(n)\) | All valid inputs |
| Conditional worst-case | \(\forall x:C(x):T(x)\le h(n,\phi(x))\) | All inputs satisfying condition |
| Average-case | \(\mathbb{E}_{x\sim D_n}[T(x)]\le g(n)\) | Expectation over distribution |
| High-probability | \(P(T>g(n,\delta))\le\delta\) | Threshold exceedance probability |
| Smoothed | \(\sup_x\mathbb{E}_{\eta}[T(x+\eta)]\le g(n,\sigma)\) | Expectation over noise around original input |

One row must not be substituted for another when writing conclusions. For example, \(O(n)\) expectation does not imply \(O(n)\) time for every input.

## 15. General and conditional bounds: how to combine

Suppose algorithm \(A\) satisfies:

\[
T_A(x)\le n^2
\]

for all inputs, and simultaneously:

\[
T_A(x)\le n+I(x)
\]

for a specific data property. Since \(I(x)\le n(n-1)/2\), the second bound also does not exceed \(n^2\) order.

When \(I(x)=O(n)\), we get a linear bound. When \(I(x)=\Theta(n^2)\), the bound becomes quadratic. The conditional bound explains variation with data; the general bound gives an overall limit.

A good reporting practice states all of:

1. General guarantee.
2. Data-property guarantee.
3. Data regime where the property typically occurs.
4. Cost of knowing or exploiting the property.

## 16. Bounds by distinct value count

Suppose a dataset has \(n\) records yet contains only \(d\) distinct values, with \(d\le n\). Some algorithms can exploit \(d\) instead of treating all values as distinct.

For example, if values are integers in a small range \([0,U)\), counting sort can be used in time:

\[
O(n+U)
\]

and memory:

\[
O(U).
\]

If \(U=O(n)\), time is \(O(n)\). Yet if \(U\) is very large compared to \(n\), initializing the count array may be unsuitable.

If there are only \(d\) distinct values, one can combine coordinate compression or structures storing occurrence counts. However, the cost of finding and sorting distinct values must be counted. One cannot automatically replace \(n\) with \(d\) in every algorithm's bound.

## 17. Data properties may cost work to determine

An \(O(n+I)\) bound is very useful if \(I\) is inversion count, yet computing exact \(I\) before sorting is itself a problem. If an \(O(n\log n)\) algorithm must be run merely to learn \(I\) before deciding to use insertion sort, total cost may lose the benefit on nearly sorted sequences.

Three situations exist:

1. **Property already known from data contract:** e.g., the data source guarantees partial sortedness.
2. **Property cheaply estimable:** sampling or checking a few positions can hint at structure, though estimation is not an exact proof.
3. **Property known only after processing:** the algorithm can self-adapt and cost is analyzed directly in the property without precomputing it.

A good adaptive algorithm usually does not need to know the exact parameter before running. It performs operations whose cost is proportional to actual difficulty, just as insertion sort performs shifts proportional to inversions.

## 18. Data conditions can be broken

A conditional guarantee is valid only if the condition is maintained. Examples:

- A system receives sorted data yet an update step breaks ordering.
- A graph is assumed sparse yet a data-import job adds very many edges.
- A hash function is analyzed assuming keys are not chosen by an adaptive adversary, yet the system exposes the seed and allows probing queries.
- Query distribution shifts seasonally or with user behavior.

In system design, there must be a way to check or monitor conditions. If a condition is violated, the system must have a fallback with an appropriate guarantee, such as switching to an algorithm with a stronger worst-case bound.

## 19. Adversaries and user-controlled data

A natural data model can be inappropriate when users have an incentive to pick inputs that slow down the system. Then worst-case analysis or an adaptive-adversary model is more important.

For example, a hash table has good expected time under a randomized hash family and a given key model. If an attacker can craft many colliding keys, performance can degrade sharply. Measures such as secret-keyed hashing, load limits, rehashing, or collision detection can reduce risk.

When using average-case in a public service, ask:

- Who generates the data?
- Does the generator know the algorithm or seed?
- Can someone send many queries to infer internal structure?
- Are input sizes and rates bounded?
- Does the system have a worst-case path to protect resources?

## 20. Time and memory guarantees must be separated

An algorithm can have a good conditional time bound without a corresponding memory improvement. For example, counting sort runs in \(O(n+U)\) time yet needs \(O(U)\) auxiliary memory. If value range \(U\) is large, memory can be the bottleneck even when running time is acceptable.

For an algorithm with parameter \(k\), time bound can be:

\[
T(N,k)=O(f(k)N^c),
\]

while memory is:

\[
S(N,k)=O(g(k)N^d).
\]

Both quantities must be reported separately. Small memory cannot be inferred solely from good runtime.

Similarly, an I/O bound can differ from a CPU bound. If data exceeds main memory, block reads/writes can dominate runtime. Data conditions such as record count, physical order, block size, and access sequentiality must be described separately.

## 21. Data-dependent bounds and empirical cost

Testing on real data can show a property occurs frequently, yet empirical results do not automatically create a theoretical guarantee for all future data.

When measuring a data-sensitive algorithm, record:

- Size \(n\).
- Parameter or property value \(\phi(x)\), if measurable.
- Data generation method and assumed distribution.
- Preprocessing time.
- Main algorithm time.
- Peak memory and key operation counts.
- Number of runs, seeds, and aggregation method.
- Extreme cases tested.

Results should be grouped by data property. For instance, for insertion sort, measuring across inversion levels \(I\) explains performance better than plotting time against \(n\) alone.

If reporting only the mean on a dataset, label it as the empirical mean on that specific dataset, not as theoretical average-case without a distributional model.

## 22. Choosing algorithms by required guarantee level

No single guarantee type is best for every application. The choice depends on consequences of slow runs, reliability of assumptions, and data structure.

| Context | Guarantee to prioritize | Reason |
|---|---|---|
| Public service receiving untrusted inputs | Worst-case or adversary-resistant bounds | Avoid inputs deliberately causing slowdowns |
| Internal data with controlled structure | Data-property conditional bounds | Can exploit known features |
| Simulation with explicit data-generating distribution | Average-case or high-probability | Distribution is part of the model |
| Systems needing latency limits | Worst-case or high percentiles with clear thresholds | Average does not guarantee per-request latency |
| Data with natural noise around base input | Smoothed analysis | Reflects small-perturbation models |

In a real system, multiple algorithms can be combined. For instance, use an adaptive algorithm when favorable data is detected, yet switch to an algorithm with a good worst-case bound when structure crosses a threshold.

## 23. Sorting algorithm selection example

Suppose an \(n\)-element sequence must be sorted:

- Insertion sort has \(O(n+I)\), yet \(O(n^2)\) worst-case.
- Mergesort has \(O(n\log n)\) worst-case and does not depend on inversion count.
- Heapsort has \(O(n\log n)\) worst-case with small auxiliary memory in standard implementations.

If the data source guarantees nearly sorted order and \(I=O(n)\), insertion sort can have linear cost. If data is uncontrolled and \(n\) is large, mergesort or heapsort provides a stronger general bound.

A pragmatic strategy can use a hybrid algorithm: handle small segments with insertion sort and use divide-and-conquer for the rest. When evaluating hybrid algorithms, prove the worst-case bound and show which conditions yield the adaptive benefit.

## 24. Example of a conditional bound that is not an average bound

Suppose an algorithm runs in:

\[
T(x)=O(n+I(x)).
\]

This is a deterministic per-input bound. If we know \(I(x)\le cn\), we conclude every input in that group takes \(O(n)\) time. No probability is needed.

Conversely, if we only know:

\[
\mathbb{E}[I(X)]\le cn
\]

under a random distribution \(X\), then we can only deduce:

\[
\mathbb{E}[T(X)]=O(n)
\]

provided \(T(X)\le C(n+I(X))\) and expectation is taken over the same distribution. This does not guarantee every sample \(X\) has \(I(X)=O(n)\).

The difference lies in the quantifier:

- Per-input condition: for all \(x\) satisfying \(I(x)\le cn\).
- Expectation condition: on average over distribution, \(\mathbb{E}[I(X)]\le cn\).

## 25. Turning a vague assumption into a testable condition

Phrases like “nearly uniform data,” “small graph,” “nearly sorted data,” or “well-distributed keys” are insufficient as proof assumptions.

Convert them into quantitative statements:

- “Nearly sorted” → \(I(A)\le cn\), or monotonic run count \(r\le r_0\).
- “Sparse graph” → \(m\le cn\).
- “Few distinct values” → \(d(A)\le d_0\).
- “Small parameter” → \(k\le k_0\) or time bound \(f(k)n^c\).
- “Uniform distribution” → specify random variable, value range, and probability of each value.
- “Rare collisions” → specify hash family and collision probability bound.

The more quantitative the condition, the easier it is to prove, measure, and monitor.

## 26. Conditional bounds and adaptive algorithms

An adaptive algorithm automatically adjusts work according to input structure. It does not necessarily need a prior input-classification step.

For example, insertion sort naturally performs fewer shifts when the sequence has few inversions. The algorithm can be analyzed in \(I(A)\) even without computing \(I(A)\) beforehand.

Another algorithm might sample to choose a strategy:

1. Read a small fraction of data.
2. Estimate properties such as dispersion or distinct value count.
3. Choose a specialized algorithm.
4. Monitor the condition during execution.
5. If estimation is wrong or the condition breaks, fall back to a safe strategy.

If sampling or classification takes \(P(n)\) time, total time must include:

\[
T_{\mathrm{total}}(n)
=P(n)+T_{\mathrm{selected}}(n).
\]

If strategy selection has only a probabilistic guarantee, overall conclusions must also record misclassification probability and its consequences.

## 27. Distinguishing guaranteed data from observed data

A data contract may guarantee that inputs are sorted or have at most \(k\) exceptions. This is a guaranteed condition and can be used directly in proofs.

A historical dataset shows only that a property usually held. That is an empirical observation, not a commitment for future inputs.

Classify condition sources:

| Condition source | Example | How to use |
|---|---|---|
| Contract or specification | Input data is always ascending | Can serve as proof premise |
| Directly computed structure | Graph has \(m\) edges | Use parameter \(m\) in bound |
| Statistical model | Independent keys, uniform distribution | Use for average-case or probability |
| Empirical observation | 99% of sequences have few inversions | Use for forecasting, not to replace proof |
| Adversarial assumption | Sender does not know hash seed | Valid only if threat model guarantees it |

## 28. Common pitfalls

- **Equating average-case with worst-case bounds.** Small expectation does not bound individual runs.
- **Calling a parameterized bound an average bound.** \(O(n+I)\) can hold per input without needing a probability distribution.
- **Stating vague data conditions.** “Nearly sorted” should be replaced by a quantity such as inversion count or run count.
- **Omitting quantifiers.** State whether the bound holds for all inputs meeting the condition, in expectation, or with probability at least \(1-\delta\).
- **Forgetting the random source.** Expectation can be over data, over the algorithm, or over both.
- **Ignoring cost of determining the property.** A data-classification step can erase the gain of a specialized algorithm.
- **Generalizing from a single test dataset.** Empirical observations do not guarantee future data shares the same structure.
- **Using distributional assumptions when an adaptive adversary exists.** Users can intentionally craft data violating the model.
- **Reporting only time.** Memory, I/O, and preprocessing costs can be bottlenecks.
- **Assuming conditional bounds replace general bounds.** If the condition is not guaranteed, behavior outside that domain still needs to be known.
- **Forgetting correctness conditions.** A time bound under data assumptions does not prove the algorithm is correct when data preconditions are violated.
- **Quoting probability numbers without a model.** Probabilities must be tied to specific random variables and distributions.

## 29. Workflow for writing an algorithm guarantee

When presenting algorithm complexity, follow this workflow:

1. Identify valid inputs and encoding size.
2. State on which input domain the algorithm is always correct.
3. Define the data parameters used.
4. Prove the general worst-case bound.
5. If special structure exists, additionally prove conditional bounds.
6. If using distributions, specify distribution and random variables clearly.
7. If using high-probability, state threshold and \(\delta\).
8. If using smoothed analysis, describe the noise model.
9. Count preprocessing, condition-checking, memory, and I/O costs.
10. State clearly what happens when conditions no longer hold.
11. Distinguish proven results from empirical results.

A good statement allows readers to determine exactly when a bound applies and when a different guarantee is needed.

## 30. Short reporting template

Results can be presented using this template:

| Component | Content to record |
|---|---|
| Input domain | Valid data and size \(n\) |
| Correctness | Which inputs the algorithm is correct on |
| Worst-case | General bound in \(n\) |
| Data property | Parameter \(\phi(x)\) or condition \(C(x)\) |
| Conditional bound | Bound for all inputs satisfying \(C\) |
| Probabilistic model | Input distribution or internal randomness |
| Average/high-probability | Expectation, threshold, and error probability |
| Other resources | Memory, I/O, preprocessing |
| Limitations | Which conditions can be violated |

Example for insertion sort:

- Input domain: totally ordered \(n\)-element sequence.
- Correctness: sorts every sequence correctly.
- Worst-case: \(O(n^2)\).
- Property: inversion count \(I\).
- Conditional bound: \(O(n+I)\).
- When \(I=O(n)\): \(O(n)\) time.
- Auxiliary memory: \(O(1)\) for in-place implementation.

## 31. Self-check exercises

**Question 1.** What quantifier does a general worst-case guarantee have?

**Answer:** For every valid input of size \(n\), running time does not exceed the bound \(g(n)\).

**Question 2.** Is the \(O(n+I)\) bound of insertion sort a conditional guarantee or average-case?

**Answer:** It is a bound by data property \(I\) that can hold for each specific input; no probability distribution assumption is needed.

**Question 3.** If a graph has \(m=O(n)\), what does the bound \(O(n+m)\) become?

**Answer:** \(O(n)\), because edge count grows linearly with vertex count.

**Question 4.** What must average-case specify?

**Answer:** The input distribution \(D_n\) and the expectation taken over that distribution.

**Question 5.** What quantities must high-probability report?

**Answer:** Time threshold, error probability \(\delta\), and the random source considered.

**Question 6.** Why is “nearly sorted data” not yet a quantitative assumption?

**Answer:** One must define the degree of sortedness via a specific parameter, such as inversion count \(I\) or monotonic run count.

**Question 7.** Does an \(O(n)\) average bound guarantee every input runs in \(O(n)\)?

**Answer:** No. Some rare inputs can run slower; expectation describes only the average over the chosen distribution.

---

General guarantees and conditional guarantees differ in input scope and statement quantifiers. Worst-case bounds apply to all valid inputs; data-property bounds apply to all inputs satisfying a defined condition; average-case takes expectation over a distribution; high-probability bounds exceedance probability. Insertion sort illustrates the \(O(n+I)\) bound by inversion count and its \(O(n^2)\) worst-case consequence, while sparse graphs illustrate keeping parameter \(m\) in the \(O(n+m)\) bound. When using a conditional guarantee, explicitly state the condition, data source, condition-checking cost, and fallback when the condition breaks; never turn an average or empirical result into a promise for every input.
