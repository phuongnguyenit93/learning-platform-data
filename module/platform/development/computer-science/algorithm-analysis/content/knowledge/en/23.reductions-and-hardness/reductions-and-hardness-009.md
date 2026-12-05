# Why NP-completeness is not an unconditional exponential lower bound

## Learning objectives

After this lesson, you can:

- Define P, NP, NP-hard, and NP-complete for decision problems.
- Explain the role of polynomial-time reductions in comparing problem hardness.
- Prove that if an NP-complete problem has an exact polynomial-time algorithm then \(P=NP\).
- Distinguish the conditional consequence \(P\ne NP\) from a concrete lower bound of the form \(2^{\Omega(n)}\).
- Explain why the binary encoding length of an integer differs from its numerical value.
- Distinguish polynomial, pseudo-polynomial, superpolynomial, and exponential running times.
- Analyze the dynamic programming examples of Subset Sum and Knapsack.
- Distinguish weakly NP-complete and strongly NP-complete in problems with integers.
- Understand the role of ETH and SETH as conditional hardness hypotheses.
- Read a reduction result without over-concluding about the running time of all algorithms.

## 1. The lower-bound question must be posed properly

An NP-complete problem is usually considered very hard. Many known general algorithms for these problems take exponential time, such as trying every subset or every variable assignment. However, from a problem being NP-complete one cannot conclude that every algorithm must take exponential time.

To understand the limits of the conclusion, three statements must be distinguished:

1. **NP-complete:** the problem belongs to NP and every problem in NP reduces to it via polynomial-time reductions.
2. **If \(P\ne NP\):** there does not exist a deterministic polynomial-time algorithm solving the NP-complete problem exactly.
3. **Exponential lower bound:** every algorithm in the stated model requires at least \(2^{cn}\) steps for a constant \(c>0\), when input size is sufficiently large.

The first statement is a hardness classification via reductions. The second statement depends on the hypothesis \(P\ne NP\), which is currently unproved. The third statement is much stronger and does not follow automatically from the first two statements.

An algorithm can run in superpolynomial yet subexponential time, for example:

\[
T(n)=2^{\sqrt n}.
\]

This function grows faster than any fixed polynomial, yet:

\[
2^{\sqrt n}=2^{o(n)}.
\]

Therefore, even assuming no polynomial-time algorithm exists, we have still not ruled out such a subexponential algorithm.

## 2. Input length is the measure of polynomial time

In complexity theory, running time is usually measured in the encoding length of the input, denoted \(L\), rather than directly in the largest numerical value appearing in the input.

For example, a positive integer \(W\) has:

- Binary encoding of length \(\lfloor\log_2W\rfloor+1\) bits.
- Unary encoding of length \(W\) symbols, if represented by a repeated symbol.

Thus, the same numerical value can have very different representation lengths.

If \(W=2^{40}\), binary encoding needs about 41 bits, while unary encoding needs about \(2^{40}\) symbols. An algorithm running in \(O(W)\) can be very fast in unary length yet very slow in binary length.

The definition of polynomial time must be based on \(L\):

\[
T(L)=O(L^c)
\]

with a constant \(c\) independent of the input.

If an algorithm has time \(O(nW)\), one cannot just look at the exponent of \(n\) and call it polynomial. One must check how \(W\) is encoded and how large it can be relative to \(L\).

## 3. The classes P and NP

### 3.1. Class P

P is the set of decision problems solvable by a deterministic algorithm in polynomial time in the input length.

A decision problem has a Yes or No answer. Examples:

- Does there exist a path from \(s\) to \(t\) of length at most \(K\)?
- Does there exist a spanning tree with total weight at most \(B\)?
- Does there exist an ordering satisfying the given constraints?

If there is an exact solving algorithm with time \(O(L^3)\), the problem belongs to P.

### 3.2. Class NP

NP is the set of decision problems such that for each Yes answer, there exists a certificate of polynomial length verifiable in polynomial time.

Example with the Clique problem:

- Input is a graph \(G\) and an integer \(k\).
- Question: does the graph have a clique of at least \(k\) vertices?
- Certificate is a list of \(k\) vertices.
- We check whether every pair of vertices in the list has an edge between them.

Verifying the certificate takes polynomial time in the input size.

P lies inside NP:

\[
P\subseteq NP.
\]

If a problem can be solved in polynomial time, we can also verify the answer in polynomial time.

The famous question is whether:

\[
P=NP
\]

or:

\[
P\ne NP.
\]

This is a major open problem of theoretical computer science.

## 4. NP-hard and NP-complete

### 4.1. Polynomial-time reduction

Given two decision problems \(A\) and \(B\). We say \(A\) polynomial-time reduces to \(B\), denoted:

\[
A\leq_p B,
\]

if there exists a transformation \(f\) computable in polynomial time such that:

\[
x\in A
\iff
f(x)\in B.
\]

That means we can transform an input of \(A\) into an input of \(B\), then use the solution for \(B\) to solve \(A\).

The direction of reduction is very important:

- \(A\leq_p B\) indicates \(B\) is at least as hard as \(A\) in the sense of polynomial-time solvability.
- If \(B\) has a polynomial-time algorithm then \(A\) also has a polynomial-time algorithm.
- To prove \(B\) is NP-hard, one usually reduces a problem already known to be NP-hard into \(B\).

The reduction does not necessarily preserve exact step counts. It only guarantees that the transformation and output size grow at most polynomially.

### 4.2. NP-hard

A problem \(B\) is NP-hard if every problem \(A\in NP\) can polynomial-time reduce to \(B\):

\[
\forall A\in NP,\quad A\leq_p B.
\]

An NP-hard problem does not have to belong to NP. For example, an optimization problem or a problem without a Yes certificate verifiable in polynomial time can still be NP-hard under an appropriate reduction definition.

### 4.3. NP-complete

A decision problem \(B\) is NP-complete if:

1. \(B\in NP\).
2. \(B\) is NP-hard.

Thus, NP-complete is the group of decision problems that both have certificates verifiable in polynomial time and represent the hardness of the entire class NP via polynomial-time reductions.

## 5. Exact consequence of NP-completeness

Suppose \(C\) is an NP-complete problem.

If there exists a deterministic polynomial-time algorithm solving \(C\), then every problem \(A\in NP\) is also solvable in polynomial time:

1. Since \(C\) is NP-hard, there is a polynomial-time reduction \(A\leq_p C\).
2. Transform input \(x\) into \(f(x)\) in polynomial time.
3. Run the polynomial-time algorithm solving \(C\) on \(f(x)\).
4. By correctness of the reduction, obtain the answer for \(A\).

The composition of two polynomial-time algorithms remains polynomial. Therefore:

\[
C\in P\implies P=NP.
\]

Conversely, if \(P=NP\), every problem in NP, including every NP-complete problem, belongs to P.

Hence, for an NP-complete problem \(C\):

\[
C\in P\iff P=NP.
\]

This is the strong and exact conclusion provided by the NP-completeness classification. It does not state a concrete time lower bound such as \(2^{n/2}\) or \(2^{cn}\).

## 6. Why does P not equal NP not yet give an exponential lower bound?

Suppose \(P\ne NP\). Then an NP-complete problem cannot have a deterministic polynomial-time algorithm.

This rules out bounds of the form:

\[
O(n^2),\quad O(n^{10}),\quad O(n^{1000})
\]

for every fixed exponent, if that is the worst-case time of an exact algorithm on all inputs.

Yet there are still many functions growing faster than polynomials and slower than linear exponentials. Examples:

\[
2^{\sqrt n},\qquad
2^{n/\log n},\qquad
n^{\log n}.
\]

These functions are not polynomial in \(n\), yet they also do not have the form \(2^{\Omega(n)}\).

Therefore, the statement:

> If \(P\ne NP\), every NP-complete problem requires \(2^{\Omega(n)}\) time.

is a conclusion going beyond what is known. \(P\ne NP\) only rules out polynomial-time algorithms; it does not provide a specific superpolynomial growth rate.

A linear exponential lower bound requires a stronger hypothesis or a new proof.

In standard general computational models, there is currently no unconditional proof that a specific NP-complete problem requires \(2^{\Omega(n)}\) time across all deterministic algorithms. Strong lower bounds can be proved in certain restricted models, yet one must then state the model's restrictions clearly; one cannot automatically transfer that result into a lower bound for all algorithms.

## 7. Distinguishing superpolynomial and exponential

Common concepts:

| Time type | Example | Remark |
|---|---|---|
| Polynomial | \(n^3\) | Of the form \(n^{O(1)}\) |
| Pseudo-polynomial | \(nW\) | Polynomial in numerical value \(W\), not necessarily in bit count |
| Subexponential superpolynomial | \(2^{\sqrt n}\) | Larger than any fixed polynomial yet is \(2^{o(n)}\) |
| Linear exponential | \(2^{cn}\), \(c>0\) | Grows exponentially in a linear function of \(n\) |
| Factorial | \(n!\) | By Stirling, eventually exceeds \(2^{cn}\) for every fixed constant \(c>0\) |

In practice, the phrase “exponential-time algorithm” is sometimes used loosely to refer to non-polynomial algorithms. In lower-bound proofs, one must write out the mathematical form clearly rather than relying on informal usage.

For instance, the following two statements differ:

\[
T(n)\notin n^{O(1)}
\]

and:

\[
T(n)\geq2^{cn}
\]

for a constant \(c>0\).

The second statement is much stronger.

## 8. What is a pseudo-polynomial algorithm?

A pseudo-polynomial algorithm has running time polynomial in the number of elements and the magnitude of numerical values in the input, yet not necessarily polynomial in the binary encoding length.

Example:

\[
T(n,W)=O(nW).
\]

If \(W\) is binary-encoded, its representation length is only:

\[
\Theta(\log W).
\]

Therefore, \(O(nW)\) can be exponential in the number of bits used to represent \(W\).

A pseudo-polynomial algorithm is not always slow. If \(W\) is bounded by a polynomial in the input size, the algorithm can become genuinely polynomial.

The distinction lies in the relationship between numerical value and its encoding length.

## 9. Example: dynamic programming for Subset Sum

The Subset Sum problem:

- Given \(n\) positive integers \(a_1,\ldots,a_n\).
- Given a target \(T\).
- Ask whether any subset has sum equal to \(T\)?

A familiar dynamic programming sets:

\[
dp[s]=
\begin{cases}
true,&\text{if there is a subset reaching sum }s,\\
false,&\text{otherwise.}
\end{cases}
\]

Initialization:

\[
dp[0]=true
\]

and all other states are false.

For each number \(a_i\), update sums in decreasing order:

~~~text
subsetSum(a[1..n], T):
    dp[0..T] = false
    dp[0] = true

    for x in a:
        for s from T down to x:
            dp[s] = dp[s] OR dp[s - x]

    return dp[T]
~~~

The downward loop ensures each element is used at most once in that update pass.

There are \(n\) elements and \(T+1\) sum states. Thus:

\[
T_{\text{DP}}=O(nT),
\qquad
S_{\text{DP}}=O(T).
\]

This is a pseudo-polynomial algorithm in the target \(T\).

If \(T\) is unary-encoded, the input length is already at least proportional to \(T\), so \(O(nT)\) is polynomial in unary length.

If \(T\) is binary-encoded, the length of \(T\) is only \(O(\log T)\). When \(T\) is very large relative to its representation bit count, \(O(nT)\) can be superpolynomial in the input length.

## 10. Numerical example of binary encoding

Suppose the target is:

\[
T=2^{40}.
\]

The value \(T\) needs about 41 bits in binary encoding, yet a DP array with \(T+1\) states will have over one trillion positions.

If the number of elements is \(n\), the dynamic programming time is:

\[
O(n2^{40}).
\]

This cost depends on the value \(T\), not merely on the number of bits representing \(T\).

With unary encoding, writing out \(2^{40}\) symbols itself creates a huge input. Then, the \(O(nT)\) algorithm is polynomial in the unary input size.

This example shows why one must specify the encoding before concluding an algorithm is polynomial.

## 11. Knapsack and pseudo-polynomial time

The 0/1 Knapsack problem has:

- \(n\) items.
- Weights \(w_i\).
- Values \(v_i\).
- Knapsack capacity \(W\).

The goal is to maximize total value while total weight does not exceed \(W\).

Dynamic programming by capacity can run in:

\[
O(nW)
\]

time and:

\[
O(W)
\]

space with a one-dimensional array.

If \(W\) is binary-encoded, the number of bits to represent \(W\) is \(O(\log W)\). Thus, the \(O(nW)\) bound is pseudo-polynomial.

The corresponding decision problem, such as asking whether value at least \(V\) can be achieved within capacity \(W\), is NP-complete. The dynamic programming algorithm does not contradict NP-completeness because its time depends on the numerical value \(W\), which can be exponential in the encoding length.

## 12. Weakly NP-complete and strongly NP-complete

For problems with integers, two types are usually distinguished.

### 12.1. Weakly NP-complete

A problem is called weakly NP-complete when it is NP-complete yet has a known pseudo-polynomial algorithm.

Typical examples:

- Subset Sum.
- Partition.
- 0/1 Knapsack decision problem.

If numbers are unary-encoded or polynomially bounded in the input size, pseudo-polynomial algorithms can become polynomial-time algorithms.

This explains why integer encoding is part of the complexity model.

### 12.2. Strongly NP-complete

A strongly NP-complete problem remains NP-complete even when numerical values are bounded polynomially in the input size, equivalent to not being able to make number magnitude the sole source of hardness by switching to unary.

A typical example is 3-Partition.

If a strongly NP-complete problem had a pseudo-polynomial algorithm in the numerical values, then when values are polynomially bounded that algorithm would run in polynomial time. This implies \(P=NP\).

Therefore, unless \(P=NP\), a strongly NP-complete problem cannot have a pseudo-polynomial algorithm of the corresponding form.

Remember: “weak” and “strong” are classifications commonly used for problems with integer parameters. One should not apply them mechanically to every NP-complete problem.

## 13. Why does a pseudo-polynomial algorithm not settle P versus NP?

Suppose Subset Sum has an \(O(nT)\) algorithm. This does not prove Subset Sum belongs to P under binary encoding, because \(T\) can be exponential in the number of input bits.

To belong to P, a bound of the form is needed:

\[
O(L^c)
\]

where \(L\) is the total input length and \(c\) is a constant.

If we only have:

\[
O(nT),
\]

we need an additional condition such as:

\[
T\leq L^d
\]

for a constant \(d\), in which case:

\[
O(nT)\leq O(L^{d+1})
\]

if \(n\leq L\).

Without a condition bounding numerical values, \(O(nT)\) does not guarantee polynomiality in \(L\).

Conversely, a pseudo-polynomial algorithm remains very useful on practical data if total weight, capacity, or target is small. Worst-case complexity classification does not say an algorithm cannot perform well on an important class of inputs.

## 14. Polynomial-time reductions only preserve polynomiality

Suppose \(A\leq_p B\). There is a transformation \(f\) running in polynomial time and producing an input of length not exceeding a polynomial in the original input length.

If \(B\) has a polynomial-time algorithm, we solve \(A\) by:

1. Computing \(f(x)\).
2. Running the algorithm solving \(B\) on \(f(x)\).
3. Returning the corresponding result.

This proves the property:

\[
B\in P\implies A\in P.
\]

However, a polynomial-time reduction does not necessarily preserve exponential time bounds in the same parameter.

For example, if the output length of the reduction is \(N=O(n^3)\), a \(2^{o(N)}\) algorithm for the target problem only gives a bound around \(2^{o(n^3)}\) after composition. This bound is not necessarily \(2^{o(n)}\).

Therefore, when transferring an exponential lower-bound hypothesis through a reduction, one must track:

- Source input size.
- Output size of the reduction.
- Structural parameters such as number of variables, vertices, or elements.
- Parameter growth across the transformation.

A polynomial-time reduction suffices to transfer NP-hardness, yet does not necessarily suffice to transfer an exponential lower bound in a specific parameter.

## 15. ETH: Exponential Time Hypothesis

The Exponential Time Hypothesis (ETH) is the conjecture that 3-SAT has no deterministic algorithm solving it exactly in time:

\[
2^{o(n)}
\]

where \(n\) is the number of variables of the formula.

In other words, ETH assumes there exists a linear-exponential lower barrier in the number of variables for 3-SAT, under standard phrasing.

ETH has not been proved. It is stronger than the statement \(P\ne NP\) regarding running speed: \(P\ne NP\) only rules out polynomials, whereas ETH rules out a class of subexponential algorithms for 3-SAT.

If there is a reduction from 3-SAT to another problem whose parameter size is controlled tightly enough, ETH can imply a conditional lower bound for that problem.

One must not call an ETH bound an unconditional lower bound. It must always be explicitly stated as a conclusion under the ETH hypothesis.

## 16. SETH: Strong Exponential Time Hypothesis

The Strong Exponential Time Hypothesis (SETH) is a hypothesis stronger than ETH, concerning the complexity of \(k\)-SAT as \(k\) grows.

An intuitive phrasing is: for every \(\varepsilon>0\), there exists a sufficiently large \(k\) such that no algorithm solves \(k\)-SAT in time:

\[
O(2^{(1-\varepsilon)n})
\]

where \(n\) is the number of variables.

SETH is used to prove conditional lower bounds for many problems, especially when reductions preserve input size or parameters well enough.

Both ETH and SETH are hypotheses. They provide a foundation for conditional “cannot be faster” results, yet do not turn an NP-completeness result into an unconditional proof.

## 17. Three tiers of conclusions to separate

| Result | What is concluded | Status |
|---|---|---|
| Problem \(C\) is NP-complete | Every NP problem polynomial-time reduces to \(C\) | Theorem if classification proof is valid |
| \(P\ne NP\) | \(C\) has no deterministic polynomial-time algorithm | Conditional consequence |
| ETH or SETH | Certain subexponential algorithms are ruled out in a specific parameter | Conditional consequence from hypothesis |

An academic write-up needs to state clearly which tier of conclusion is being used.

For example, the sentence “3-SAT is NP-complete so it requires exponential time” is inaccurate. It can be replaced by:

“3-SAT is NP-complete. If \(P\ne NP\), there is no deterministic polynomial-time algorithm solving 3-SAT exactly. A linear-exponential lower bound in the number of variables is typically stated under the ETH hypothesis.”

## 18. Exponential algorithms are upper bounds, not lower bounds

An algorithm trying all \(2^n\) variable assignments for SAT gives an upper bound:

\[
T(n)=O(2^n\operatorname{poly}(n)).
\]

This is a concrete algorithm. It proves the problem can be solved in time not exceeding that bound.

It does not prove every algorithm must run at least \(2^n\).

To prove a lower bound, an argument applying to all algorithms in the stated model is needed. A brute-force algorithm only provides an upper bound.

For many NP-complete problems, there exist exact algorithms faster than pure brute force, such as reducing the exponential base, branching, dynamic programming, meet-in-the-middle, or exploiting input structure. These improvements may still be exponential yet show why one should not equate a simple upper bound with an optimal lower bound.

## 19. Worst-case hardness does not mean every input is hard

NP-completeness is a worst-case classification through reductions. It does not say every input of the problem is hard.

A SAT solver can solve many practical formulas very quickly thanks to:

- Constraint simplification.
- Propagation.
- Variable selection heuristics.
- Clause learning.
- Special data structure.
- Preprocessing and problem decomposition.

Hard inputs can still exist that force the algorithm to take a long time. Worst-case hardness focuses on such inputs.

When evaluating applications, one should separate:

- Theoretical worst-case bounds.
- Average time under a stated input distribution.
- Performance on real-world datasets.
- Parameterized time in a small feature.
- Solution quality if using an approximation algorithm.

There is no contradiction between a problem being NP-complete and a practical solver performing well on many cases.

## 20. Parameterized algorithms and the role of parameters

A problem can be hard in overall size \(L\), yet easy when a parameter \(k\) is small.

A fixed-parameter tractable (FPT) algorithm has running time:

\[
T(L,k)=f(k)L^c
\]

where \(c\) is a constant independent of \(k\), while \(f(k)\) can be exponential.

Example:

\[
T(L,k)=2^kL^3.
\]

If \(k\) is small, the algorithm can run fast even though the problem is NP-hard in overall size.

One must distinguish:

- \(2^kL^3\) is polynomial in \(L\) when \(k\) is fixed.
- If \(k\) can grow with \(L\), total time can be exponential.
- FPT does not prove the problem belongs to P when \(k\) is an unbounded part of the input.

Parameterized analysis is a more accurate way to describe problems whose hardness concentrates in a small feature.

## 21. When does a pseudo-polynomial bound become polynomial?

Suppose an algorithm has time:

\[
T(n,W)=O(nW).
\]

If there is a guarantee:

\[
W\leq n^c
\]

with constant \(c\), then:

\[
T(n,W)=O(n^{c+1}),
\]

which is polynomial in \(n\).

If the input has length \(L\) and \(n\leq L\), while \(W\leq L^c\), we have:

\[
T(L)=O(L^{c+1}).
\]

However, if \(W\) is binary-encoded and can reach \(2^{\Theta(L)}\) in a suitable input model, then \(O(nW)\) is no longer polynomial in \(L\).

Therefore, when reading a pseudo-polynomial algorithm, look for conditions bounding numerical values. If the numerical domain is polynomially bounded, the algorithm can be efficient in the sense of P; otherwise, there is only a pseudo-polynomial guarantee.

## 22. An example of input-length analysis

Suppose a Subset Sum input consists of \(n\) positive integers and target \(T\), all binary-encoded.

One way to estimate length is:

\[
L=
\Theta\left(
n+\sum_{i=1}^{n}\log(a_i+1)+\log(T+1)
\right).
\]

Dynamic programming \(O(nT)\) depends on \(T\), whereas \(L\) depends on \(\log T\).

If:

\[
T=2^b,
\]

then the number of bits representing \(T\) is \(b+1\), while the number of DP states is approximately \(2^b\).

Thus:

\[
O(nT)=O(n2^b).
\]

As \(b\) increases, the number of states grows exponentially in the number of bits representing the target. This is why the algorithm is called pseudo-polynomial.

If changing encoding to unary, the input length contains a number of symbols proportional to \(T\). Then, the \(O(nT)\) DP table is polynomial in unary size.

## 23. Procedure for reading an NP-completeness claim

When encountering the claim “this problem is hard”, check:

1. Is the problem stated in decision or optimization form?
2. If decision, what is the Yes certificate and in what time is it verified?
3. Does the problem belong to NP, NP-hard, or NP-complete?
4. From which problem does the reduction originate and in which direction does it go?
5. Does the reduction run in polynomial time?
6. How much does the output size of the reduction grow?
7. Is algorithm time measured in bit count or numerical value?
8. Is the stated algorithm polynomial, pseudo-polynomial, or exponential?
9. Is the lower-bound conclusion based on \(P\ne NP\), ETH, SETH, or an unconditional theorem?
10. If parameterized, is the bound measured in \(L\), \(k\), or both?
11. Does the bound speak about worst-case, average-case, or a specific distribution?
12. Are special input structures or approximation algorithms considered?

This procedure helps avoid turning a reduction result into a claim stronger than what the evidence actually supports.

## 24. Common mistakes

- **Saying NP-complete is synonymous with exponential.** NP-complete only indicates relative hardness via polynomial-time reductions.
- **Using \(P\ne NP\) to assert \(2^{\Omega(n)}\).** This hypothesis only rules out polynomial-time algorithms.
- **Forgetting to measure in encoding length.** Polynomial in numerical value is not necessarily polynomial in bit count.
- **Calling \(O(nW)\) polynomial without stating the encoding of \(W\).** This may only be pseudo-polynomial time.
- **Confusing a brute-force algorithm with a lower bound.** Brute force gives an upper bound, not proof that every algorithm needs the same time.
- **Reversing the reduction direction.** To prove \(B\) is hard, one usually needs to reduce a known hard problem \(A\) to \(B\).
- **Assuming every NP-hard problem belongs to NP.** NP-hard does not require the NP membership condition.
- **Ignoring the output size of a reduction.** Exponential bounds do not automatically transfer across arbitrary polynomial-time reductions.
- **Treating ETH or SETH as proved theorems.** These are hypotheses.
- **Equating worst-case with practical performance.** Many real-world inputs can be solved quickly.
- **Confusing weakly with strongly NP-complete.** Pseudo-polynomial algorithms are an important indicator in classifying integer problems.
- **Forgetting parameterization.** An \(f(k)L^c\) algorithm can be useful when parameter \(k\) is small.

## 25. Self-check

### Question 1

If an NP-complete problem has an exact deterministic polynomial-time algorithm, what happens?

**Answer:** Then every problem in NP is also solvable in polynomial time via polynomial-time reductions. It follows that \(P=NP\).

### Question 2

Assuming \(P\ne NP\), can we conclude that every algorithm solving an NP-complete problem needs \(2^{\Omega(n)}\) time?

**Answer:** No. \(P\ne NP\) only rules out polynomial time. A subexponential superpolynomial algorithm such as \(2^{\sqrt n}\) is still not ruled out by this hypothesis.

### Question 3

Why is the Subset Sum algorithm \(O(nT)\) called pseudo-polynomial when \(T\) is binary-encoded?

**Answer:** Because the encoding length of \(T\) is only \(O(\log T)\), while the running time depends directly on the value \(T\). The value \(T\) can be exponential in the number of representation bits.

### Question 4

If \(T\leq L^3\), can the \(O(nT)\) algorithm be polynomial in \(L\)?

**Answer:** Yes. Since \(n\leq L\), we have \(O(nT)\leq O(L^4)\).

### Question 5

How does ETH differ from \(P\ne NP\)?

**Answer:** \(P\ne NP\) rules out polynomial-time algorithms for NP-complete problems. ETH assumes something stronger about running speed: 3-SAT has no \(2^{o(n)}\) algorithm in the number of variables.

### Question 6

Does a polynomial-time reduction suffice to transfer every exponential lower bound in a parameter?

**Answer:** No. One must track the size or parameter growth across the reduction. A reduction can inflate the input from \(n\) to \(n^3\), causing a \(2^{o(N)}\) bound in the target problem not to transfer into \(2^{o(n)}\) in the source problem.

## Conclusion

NP-completeness describes the relative hardness of problems through polynomial-time reductions. If an NP-complete problem has an exact deterministic polynomial-time algorithm then \(P=NP\); thus, under the hypothesis \(P\ne NP\), there is no polynomial-time algorithm for it. However, this conclusion does not prove an exponential lower bound \(2^{\Omega(n)}\): subexponential superpolynomial algorithms remain unruled out. Pseudo-polynomial algorithms such as Subset Sum dynamic programming \(O(nT)\) show that binary encoding length and numerical value must be distinguished. ETH and SETH provide conditional exponential lower bounds, while polynomial-time reductions only transfer relative hardness unless parameter size growth is additionally controlled. When evaluating hardness, state clearly the computational model, encoding, parameters, type of bound, and hypotheses used.
