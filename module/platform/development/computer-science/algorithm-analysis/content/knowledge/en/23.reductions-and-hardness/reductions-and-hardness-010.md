# Distinguishing no known fast algorithm from proven impossibility

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the chapter **Reductions and Hardness**. When a problem has no known fast algorithm, it is easy to say that the problem “cannot be solved fast”. Yet these two statements are logically different:

- **No known fast algorithm:** the current state of knowledge has not yet provided an algorithm meeting the desired time bound.
- **Proven non-existence of a fast algorithm:** there is a lower-bound theorem proving that every correct algorithm in a specified model must exceed that bound on some inputs.

The lack of a good algorithm is not proof that such an algorithm cannot exist. To conclude impossibility, one needs a proof with a quantifier covering all algorithms within the stated scope, while specifying the computational model and cost metric.

This distinction arises frequently in theoretical computer science. We know strong lower bounds for certain problems in specific models; there are problems proved undecidable; yet many famous questions such as P versus NP remain unsolved. Currently not having found a polynomial-time algorithm for an NP-complete problem does not prove that no polynomial-time algorithm exists.

## 1. Two statements with different meanings

Suppose P is a problem and f(n) is the time threshold we desire.

### 1.1. No known fast algorithm

The statement “no known algorithm running in O(f(n))” describes the state of knowledge at the present time. It may mean:

- No one has found such an algorithm yet.
- Known algorithms are all slower.
- Some attempted approaches have not succeeded.
- Known lower bounds are still weak and have not ruled out faster algorithms.
- An algorithm may exist yet remain undiscovered or unproved.

This is not an impossibility theorem. A new algorithm could appear tomorrow and change the state of knowledge.

### 1.2. Proven non-existence of a fast algorithm in model M

A lower-bound statement has the form:

“For every correct algorithm A in model M, there is an input of size n causing A to require at least c f(n) operations, when n is sufficiently large.”

Quantified form can be written:

\[
\forall A\in\mathcal A(P,M),\quad
T_A(n)=\Omega(f(n))
\]

where \(\mathcal A(P,M)\) is the set of all correct algorithms solving P in model M, and \(T_A(n)\) is the worst-case cost of A.

If this can be proved, we have ruled out every algorithm whose worst-case grows slower than that bound in model M. The conclusion is powerful because it does not depend on any specific implementation.

However, the statement still has scope: if changing model M, changing the cost metric, allowing preprocessing, or altering input assumptions, the lower bound may no longer apply.

### 1.3. Comparison table

| Statement | Nature | Can it be changed by a new algorithm? |
|---|---|---|
| No known O(f(n)) algorithm | State of knowledge | Yes |
| Currently known algorithms are slower than f(n) | Observation about known algorithms | Yes |
| Every algorithm in M requires Ω(f(n)) | Lower-bound theorem | No, if assumptions and model stay fixed |
| Problem is undecidable | Undecidability theorem in a formal model | No, within the scope of the statement |

A new algorithm can resolve a knowledge gap, yet cannot refute a valid theorem in the same model and assumptions. If there appears to be a contradiction, usually the new algorithm uses a different model, solves a different version of the problem, or the earlier lower bound had an unsatisfied assumption.

## 2. “Fast” must be defined before saying fast is impossible

“Fast algorithm” is not an absolute concept. A threshold and measurement method must be chosen.

### 2.1. Fast in asymptotic order

We can ask whether a problem has an algorithm with:

- O(n) time.
- O(n log n) time.
- Polynomial time O(n^k), with k constant.
- Subexponential time, such as \(2^{o(n)}\).
- Linear or near-linear time in encoding size.

An Ω(n log n) lower bound rules out O(n) algorithms in the model considered, yet does not rule out O(n log n) or O(n²) algorithms.

A \(2^{\Omega(n)}\) lower bound is much stronger: it rules out all algorithms with subexponential time in the corresponding sense, within the stated model and assumptions.

### 2.2. Fast in practical time

An O(n^3) algorithm can be asymptotically faster than an O(n^4) algorithm on all sufficiently large sizes, yet an O(n^3) implementation with huge constants can still be slow in practical data ranges.

Conversely, an O(n^2) algorithm can run very quickly on small n and suitable data. Thus, “no fast algorithm in practice” is usually an assessment depending on hardware, time limits, memory, and workload, not a theoretical lower bound if no model has been defined.

### 2.3. Fast in a specific metric

An algorithm can be optimal in number of comparisons yet use much memory; or use few CPU operations yet read many data blocks. When saying no fast algorithm exists, one must specify what is being bounded:

- Sequential time.
- Work or span in parallel computation.
- Number of comparisons.
- Number of memory accesses.
- Number of I/O blocks.
- Auxiliary space.
- Number of queries or communication rounds.

A lower bound on one metric is not automatically a lower bound on all other metrics.

## 3. Computational model determines the scope of the conclusion

A theorem saying “no fast algorithm exists” is always based on a computational model or a class of algorithms.

### 3.1. Comparison model

In the comparison model, an algorithm only discovers order between keys through comparisons. The Ω(n log n) lower bound for comparison-based sorting proves that every algorithm in this model requires at least order n log n comparisons in the worst case.

That does not prove that every way of sorting on every data type requires n log n time.

### 3.2. Word-RAM and integer domains

Word-RAM allows operations on w-bit machine words with cost modeled as O(1). Algorithms can exploit integer arithmetic, bit shifts, or key-indexed table lookups.

Counting Sort runs in O(n+k) when keys lie in an integer domain of size k. If k = O(n), time is O(n). This result does not contradict the comparison sorting lower bound because the two algorithms belong to different models.

### 3.3. Bit model

The bit model charges cost according to the encoding length of data. An integer may occupy B bits; reading or operating on that number may depend on B.

If measuring only by element count n while ignoring B, one might call an algorithm O(n) when the cost of processing very large numbers is not linear in the bit size of the entire input.

### 3.4. I/O and parallel models

In the I/O model, we count block transfers between external memory and RAM. In the parallel model, we may measure work, span, processor count, and synchronization cost.

A sequential lower bound does not automatically prove a lower bound for parallel time. Similarly, a work-optimal algorithm is not necessarily optimal in span or disk accesses.

## 4. Examples: proven lower bounds

There are cases where we genuinely know it is impossible to have an algorithm better than a limit in a specific model.

### 4.1. Comparison sorting

With n distinct keys, there are n! permutations to distinguish. The decision tree of a comparison sort is a binary tree; to have at least n! leaves, height h must satisfy:

\[
2^h\geq n!
\]

Therefore:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

This is a worst-case lower bound for every comparison-based sorting algorithm. Merge Sort and Heap Sort have upper bound O(n log n), so they achieve asymptotic optimality in this model.

Here, “no comparison sort runs in O(n) in the worst case on general inputs” is a proven conclusion. “No sorting algorithm runs in O(n)” is too broad and false in models allowing exploitation of bounded integer domains.

### 4.2. Finding the maximum by comparisons

To find the largest element among n elements, each comparison can eliminate at most one candidate from being the maximum: the losing element.

n−1 candidates must be eliminated, so every correct algorithm needs at least n−1 comparisons. Linear scan performs exactly n−1 comparisons.

This is an exact lower bound in the comparison model, not merely an observation that no algorithm using fewer comparisons has been found.

### 4.3. Reading explicit data

If the input consists of n explicit items and the algorithm must examine all of them to draw a correct conclusion, reading data creates an Ω(n) lower bound on accesses in a model where reading one item has constant cost.

This bound does not apply if the input already has a precomputed summary index and the index construction cost is excluded from the query. Measurement scope must be stated clearly.

## 5. Examples: no known fast algorithm does not mean proven impossibility

### 5.1. P and NP

P is the class of decision problems solvable in polynomial time by a deterministic Turing machine.

NP is the class of decision problems where a “yes” solution can be verified in polynomial time, equivalent to being solvable in polynomial time by a nondeterministic Turing machine.

We know:

\[
P\subseteq NP
\]

Yet the question of whether:

\[
P=NP?
\]

or:

\[
P\neq NP?
\]

remains an open problem.

### 5.2. NP-complete problems

An NP-complete problem belongs to NP and every problem in NP can polynomial-time reduce to it. SAT is a classic example.

If one NP-complete problem has a polynomial-time algorithm, then every problem in NP has a polynomial-time algorithm, implying P = NP.

Conversely, if P not equal to NP is proved, then no NP-complete problem has a general polynomial-time algorithm.

However, currently there is no proof of P = NP or P not equal to NP. Therefore, not yet knowing a polynomial-time algorithm for SAT is not proof that a polynomial-time algorithm does not exist.

### 5.3. What can be stated accurately

One can say:

- No general polynomial-time algorithm is currently known for SAT.
- SAT is NP-complete.
- If SAT has a polynomial-time algorithm then P = NP.
- If P differs from NP then SAT has no polynomial-time algorithm.
- It is currently unknown whether P = NP or P differs from NP is true.

One should not replace these conditional statements with the assertion that “SAT definitely cannot be solved in polynomial time”.

### 5.4. Practical exponential time and polynomiality

An O(2^n) algorithm can solve small or well-structured inputs, yet is not polynomial in n. An O(n^100) algorithm is polynomial in theory yet may be completely impractical.

Complexity class P does not mean “fast in every application”; NP-complete also does not mean “impossible to solve practical instances”. Asymptotic classification must be distinguished from practical performance.

## 6. Undecidability differs from unknown algorithm

A problem can be hard because all known algorithms are slow; it can also be undecidable, meaning there does not exist an algorithm that always halts and answers correctly for all inputs.

### 6.1. Halting problem

The halting problem asks: given a program M and input x, does M halt when run on x?

There does not exist a general algorithm that always halts and decides the correct answer for every pair (M,x). This is an undecidability result.

The conclusion is stronger than a time bound: not merely is no fast algorithm known, there is no general decision algorithm satisfying correctness and guaranteed halting.

### 6.2. Diagonalization proof idea

Suppose there exists a decider H(M,x) that always answers correctly whether M halts on x. We construct a program D receiving program code M:

- D calls H(M,M).
- If H says M halts on its own code, D loops forever.
- If H says M does not halt, D halts immediately.

Consider D run on D's own code:

- If H(D,D) says D halts, by definition D loops forever.
- If H(D,D) says D does not halt, by definition D halts.

Both possibilities contradict the assumption that H always answers correctly. Therefore H does not exist.

This is a proof of non-existence of a general algorithm, not merely that a fast enough program has not yet been found.

### 6.3. Distinguishing three levels

| Level | What is known | Example |
|---|---|---|
| No known fast algorithm | No algorithm achieving the desired threshold yet | Polynomial-time algorithm for SAT is unknown |
| Has a lower bound in a model | Every algorithm in the model needs at least some cost | Comparison sorting needs Ω(n log n) comparisons |
| Undecidable | No general algorithm always halts and answers correctly | Halting problem |

One should not call an NP-complete problem undecidable. NP-completeness is a classification of hardness in polynomial time; NP-complete problems still have finite brute-force algorithms for every input.

## 7. How do reductions transfer a hardness result?

A reduction is a way of transforming an instance of problem A into an instance of problem B so that a solution for B can be used to solve A.

The notation \(A\leq_p B\) usually denotes a many-one reduction computable in polynomial time.

If \(A\leq_p B\) and B has a polynomial-time algorithm, then A also has a polynomial-time algorithm: transform the input and then run solver B.

Therefore:

\[
A\leq_p B,\quad B\in P
\Rightarrow A\in P
\]

This inference direction is critical when using reductions to prove hardness.

### 7.1. Reduction direction when proving B is hard

To prove B is at least as hard as A, we reduce A to B:

\[
A\leq_p B
\]

If A is already known to be hard, a fast algorithm for B would imply a fast algorithm for A. Thus B cannot be easier than A under the reduction considered.

### 7.2. Reverse reduction direction does not prove B is hard

If we only have:

\[
B\leq_p A
\]

then this result says B can be solved using a solver for A. It does not prove A is as hard as B.

Reversing the reduction direction is a common mistake and can invalidate an entire NP-hardness proof.

### 7.3. Reductions and “no fast algorithm” statements

If A is NP-complete and A polynomial-time reduces to B, then B is NP-hard under the corresponding reduction. If B belongs to NP, B is NP-complete.

However, from NP-hard one cannot unconditionally conclude that B has no polynomial-time algorithm, unless adding the hypothesis P differs from NP. If P = NP, NP-complete problems also have polynomial-time algorithms.

Reductions transfer hardness between problems; they do not by themselves settle an unproved hypothesis such as P versus NP.

## 8. Conditional lower bounds and complexity hypotheses

Some lower-bound results are proved under the hypothesis that a foundational problem has no algorithm faster than a certain threshold.

### 8.1. Unconditional and conditional lower bounds

- **Unconditional lower bound in model M:** proved solely from the problem definition and model, without relying on an unsolved complexity hypothesis.
- **Conditional lower bound:** if hypothesis H holds, then there does not exist an algorithm achieving better time than a threshold for the problem considered.

A conditional lower bound is still a valuable mathematical result, yet the scope of the conclusion depends on hypothesis H.

### 8.2. ETH and SETH

The Exponential Time Hypothesis (ETH) conjectures that 3-SAT with n variables has no general \(2^{o(n)}\) algorithm.

The Strong Exponential Time Hypothesis (SETH) is a stronger hypothesis about time bounds for k-SAT as k grows.

These hypotheses are used to prove conditional lower bounds for many other problems via reductions. For example, a result may state that if ETH holds then a graph problem has no \(2^{o(n)}\) algorithm in the stated model and parameter.

One must not omit the “if ETH holds” part when presenting the conclusion. If the underlying hypothesis changes, the conditional lower bound also needs to be re-evaluated.

### 8.3. Why are conditional lower bounds needed?

Many practical problems lack unconditional lower bounds strong enough to rule out fast algorithms. Reducing from a widely studied hardness hypothesis helps explain why the community believes significant improvements are hard.

A conditional lower bound also helps assess near-optimality of algorithms: if the current algorithm runs in O(2^n) and ETH rules out \(2^{o(n)}\), we can know there is no subexponential improvement in n within the scope of the hypothesis, though constants or the exponential base may still be improved.

## 9. When can we conclude “no fast algorithm exists”?

Before writing a strong conclusion, check the following conditions.

### 9.1. Quantifier statement

Does the lower bound apply to every correct algorithm in the class considered, or only to some known algorithms?

If the proof only applies to one algorithm A, the conclusion must speak about A. Do not generalize to all algorithms.

### 9.2. Model and operations

Does the model allow table lookups, integer arithmetic, preprocessing, randomness, or parallelism? A fast algorithm may lie outside the model used in the lower-bound proof.

### 9.3. Input size definition

Is n the number of elements, vertices, variables, bits, or total encoding length? A \(2^{\Omega(n)}\) bound has a different meaning when n is the number of variables than when n is the total input bit count.

### 9.4. Cost type

Does the bound speak about worst-case, expected, average-case, or high-probability? Are preprocessing, space, I/O, and communication costs counted?

### 9.5. Auxiliary hypotheses

Is the result unconditional or based on P differs from NP, ETH, SETH, or another hypothesis? If conditional, state it explicitly.

### 9.6. Problem scope

Does the bound apply to all valid inputs or only to a family of inputs, a value domain, a graph structure, or a probability distribution?

A correct conclusion must preserve all of these conditions.

## 10. From “unknown” to “proved”: a research workflow example

Suppose we study problem P and want to know whether there is an O(n²) algorithm.

1. Search for known algorithms and prove their upper bounds.
2. Check whether existing lower bounds rule out O(n²).
3. Identify the computational model and analysis type of the bounds.
4. Search for a reduction from a problem already known to be hard.
5. If the reduction only yields a conditional bound, state the underlying hypothesis clearly.
6. If the lower bound is still weaker than O(n²), the right conclusion is “no better algorithm is known” or “O(n²) is not yet ruled out”, not “proven impossible”.
7. If an Ω(n²) lower bound has been proved in the same model and analysis type, then \(O(n^{2-\epsilon})\) algorithms with appropriate epsilon can be ruled out.

### 10.1. Gap between upper and lower bounds

Suppose it is currently known that:

\[
\Omega(n)\leq T^*(n)\leq O(n^3)
\]

A large gap between the two sides does not tell whether the true optimum is linear, quadratic, or cubic. It shows that current knowledge has not closed the complexity gap.

Progress can be made by:
- Designing a better algorithm to reduce the upper bound.
- Proving a stronger lower bound.
- Finding a model or parameterization that makes the problem easier to analyze.
- Proving a conditional lower bound from a stated hypothesis.

### 10.2. Having no known algorithm is not a proof

A long list of failed algorithms does not constitute a proof that every algorithm fails. A lower bound needs an argument covering even algorithms not yet invented.

This is the difference between empirical evidence, algorithm-design experience, and mathematical proof.

## 11. Common mistakes

**Equating “unknown” with “non-existent”.** Lack of an algorithm is a knowledge gap; impossibility requires a lower-bound or undecidability theorem.

**Saying “cannot be faster” without stating the model.** Comparison-based lower bounds do not automatically apply to Word-RAM or I/O models.

**Using a lower bound of one algorithm for the whole problem.** A slow implementation does not prove every way of solving the problem is slow.

**Forgetting the quantifier “every algorithm”.** A problem lower bound must cover all correct algorithms within the chosen scope.

**Reversing the reduction direction.** To prove B is hard using A, reduce A to B; the reverse direction is insufficient.

**Inferring unconditionally from NP-hard that no polynomial-time algorithm exists.** That conclusion requires the hypothesis P differs from NP.

**Calling NP-complete undecidable.** NP-complete problems still have brute-force algorithms that always halt; the question is whether a polynomial-time algorithm exists.

**Dropping ETH or SETH conditions.** Conditional lower bounds must preserve the underlying hypothesis.

**Confusing worst-case with expected-case.** A worst-case cost lower bound does not automatically bound expectation under another distribution.

**Ignoring preprocessing and input structure.** A query can be fast thanks to a prebuilt index; preprocessing cost must be counted or disclosed.

**Using benchmarks to prove impossibility.** Timing many implementations cannot rule out all algorithms that could exist.

**Saying polynomial-time algorithms are always practical.** Exponents and constants can make a polynomial-time algorithm unusable at practical scales.

## 12. Procedure for evaluating a hardness claim

When reading or writing the sentence “no fast algorithm exists for problem P”, follow these steps:

1. **Identify the problem:** input, output, correctness condition, and special versions.
2. **Define fast:** O(n), O(n log n), polynomial time, subexponential, or a concrete threshold.
3. **Define size:** number of elements, vertices, variables, or bit length.
4. **Identify the model:** comparison, word-RAM, bit, I/O, parallel, or Turing machine.
5. **Identify the metric:** time, comparisons, space, work, span, or I/O count.
6. **Identify analysis type:** worst-case, expected, average-case, or high-probability.
7. **Find lower bounds:** check whether the bound applies to one algorithm or all algorithms.
8. **Check reductions:** reduction direction, transformation cost, and hardness-preservation conditions.
9. **Check hypotheses:** distinguish unconditional results from results based on ETH, SETH, or P differs from NP.
10. **Compare upper bounds:** determine the gap between the best known algorithm and the lower bound.
11. **Phrase at the right level:** “unknown”, “not yet ruled out”, “has a lower bound in M”, “undecidable”, or “no polynomial-time algorithm if H holds”.
12. **State limits:** do not extend the conclusion to other models or problem versions.

### 12.1. Phrasing selection table

| Available evidence | Appropriate phrasing |
|---|---|
| Only currently known algorithms are slow | “Known algorithms have an upper bound of ...” |
| No algorithm reaching the threshold found yet | “Currently no ... algorithm is known” |
| Lower bound proved for a model | “Every algorithm in model M requires at least ...” |
| Lower bound based on hypothesis H | “If H holds, no ... algorithm exists within the scope of ...” |
| Undecidability proof exists | “No general algorithm always halts and decides ...” |
| Upper and lower bounds match | “The asymptotically optimal complexity in model M is ...” |

## 13. Self-check exercises

**Exercise 1.** Distinguish the statement “no known O(f(n)) algorithm” from “proved every algorithm requires Ω(f(n))”.

**Exercise 2.** Why does the comparison sorting lower bound Ω(n log n) not rule out Counting Sort O(n+k)?

**Exercise 3.** State accurately what is known and unknown about P versus NP.

**Exercise 4.** If SAT has a polynomial-time algorithm, what consequence follows for P and NP?

**Exercise 5.** How does the halting problem differ from an NP-complete problem?

**Exercise 6.** To prove B is at least as hard as A via polynomial-time reductions, which reduction direction is needed?

**Exercise 7.** From A ≤p B and B in P, what do we deduce?

**Exercise 8.** Why must the ETH hypothesis be kept when stating a conditional lower bound?

**Exercise 9.** An algorithm has an Ω(n²) lower bound in the comparison model. Can we conclude it requires Ω(n²) on Word-RAM? Explain.

**Exercise 10.** Why does benchmarking many slow algorithms not prove no fast algorithm exists?

**Exercise 11.** If an Ω(n) lower bound and a best known algorithm O(n³) are known, what optimal complexity can be concluded?

**Exercise 12.** List at least four components that must be specified before claiming no fast algorithm exists.

### Answer hints

1. The first statement describes a state of knowledge; the second is a theorem quantifying over all algorithms in a defined scope.
2. The comparison sorting lower bound applies only to algorithms using comparisons alone. Counting Sort exploits an integer domain and a counting array, so it belongs to a different model.
3. We know P ⊆ NP; it is unknown whether P = NP or P ≠ NP.
4. Since SAT is NP-complete, SAT having a polynomial-time algorithm would imply every problem in NP has a polynomial-time algorithm, so P = NP.
5. The halting problem is undecidable: no general algorithm always halts and answers correctly. NP-complete is hard under polynomial-time reductions yet still has brute-force algorithms that always halt.
6. Reduce A to B: \(A\leq_p B\).
7. A also belongs to P because an input of A can be transformed to B and then solved with B's polynomial-time solver.
8. Because the conclusion is only proved when the underlying hypothesis holds; omitting the condition turns a conditional result into an unsupported unconditional assertion.
9. No. The lower bound only applies in the comparison model; Word-RAM allows other operations that can exploit integer structure.
10. Benchmarks only test a finite set of implementations and data; they do not cover every algorithm that could be invented.
11. Optimal complexity cannot be concluded yet. The gap between Ω(n) and O(n³) remains large.
12. Problem and input version; definition of fast; input size; computational model; metric; worst/expected/high-probability; auxiliary hypotheses; preprocessing scope.

## Conclusion

“No known fast algorithm” is a description of the state of knowledge; “proven non-existence of a fast algorithm” is a lower-bound or undecidability theorem with clear scope and assumptions. One cannot infer from many currently known algorithms being slow that every algorithm must be slow.

A reliable hardness claim must specify the problem, fast threshold, computational model, cost metric, analysis type, and auxiliary hypotheses. Reductions help transfer hardness between problems, yet the reduction direction must be right; NP-hard does not automatically prove no polynomial-time algorithm exists without assuming P differs from NP. Distinguish unconditional results, conditional lower bounds, open problems, and undecidability to express accurately the limits that mathematics has actually proved.
