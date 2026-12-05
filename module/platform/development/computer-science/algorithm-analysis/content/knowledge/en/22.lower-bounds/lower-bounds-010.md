# Reducing a problem with a known lower bound to the target problem

One way to prove a lower bound for a new problem is to show that if there is a sufficiently fast algorithm solving the new problem, we can use it to solve an old problem whose lower bound is already known. When input transformation and result conversion are cheap enough, the new algorithm cannot be faster than what the old problem permits.

This idea is called **reduction**. The reduction direction is crucial: to transfer a lower bound from a source problem \(A\) to a target problem \(B\), we must transform an instance of \(A\) into an instance of \(B\), and then use a solution for \(B\) to recover a solution for \(A\). In short, we must prove \(A\) can be solved using an algorithm for \(B\).

If every algorithm solving \(A\) requires at least \(\Omega(g(n))\) cost units, and the reduction incurs only a cost lower than that order, then the algorithm solving \(B\) must also bear the corresponding bound. For example, sorting \(n\) distinct keys requires \(\Omega(n\log n)\) comparisons. If an algorithm computes the rank of every element faster than that level, we can use the ranks to reconstruct the sorted array, contradicting the sorting lower bound. Therefore, the problem of computing all elements' ranks also requires \(\Omega(n\log n)\) comparisons.

This lesson belongs to the **Computer Science Algorithm Analysis** course, where we evaluate correctness, time, and memory of algorithms using cost models, asymptotic notation, and lower-bound proof methods. We will build the reduction template, analyze conversion costs, distinguish several types of reductions, and apply them to sorting, rank computation, and finding extrema.

After this lesson, you can:

- Correctly identify the source problem and target problem in a reduction.
- Explain why one must reduce from the problem with a known lower bound to the target problem.
- Describe input transformation and output recovery.
- Set up the cost inequality between the source algorithm and target algorithm.
- Check whether reduction cost destroys the lower bound order.
- Transfer the \(\Omega(n\log n)\) bound from sorting to rank computation.
- Transfer the \(\Omega(n)\) bound from finding the minimum to finding both minimum and maximum.
- Distinguish many-one reductions, Turing reductions, and approximation-preserving reductions.
- Keep the computation model, input size, and guarantee type consistent.
- Recognize common mistakes when inferring lower bounds via reductions.

## 1. Source problem and target problem

Suppose we need to prove a problem \(B\) has a lower bound. Maybe we do not yet know how to directly analyze all algorithms solving \(B\), yet we already know how hard a problem \(A\) is.

We call:

- **Source problem \(A\):** the problem with a known lower bound.
- **Target problem \(B\):** the new problem for which we want to prove a lower bound.

A reduction from \(A\) to \(B\) must guarantee that a solution for \(B\) can be used to solve \(A\). Therefore, if \(B\) has a very fast algorithm then \(A\) will also have a fast algorithm, after adding conversion costs.

This relation is often written:

\[
A\leq B
\]

or specifying the reduction type such as \(A\leq_m B\) for many-one reductions. Notation may vary across texts; what matters is that the conversion direction must be stated clearly.

### Reduction direction determines the conclusion

To prove \(B\) is at least as hard as \(A\), transform an instance of \(A\) into an instance of \(B\). If reducing in the opposite direction, we only learn that \(A\) may be no harder than \(B\), and cannot automatically deduce the desired lower bound for \(B\).

One can remember this via the diagram:

~~~text
Thể hiện x của A
       |
       | biến đổi đầu vào f
       v
Thể hiện y = f(x) của B
       |
       | thuật toán giải B
       v
Lời giải cho y
       |
       | biến đổi kết quả g
       v
Lời giải cho x của A
~~~

If the entire chain above solves \(A\), we have constructed an algorithm for \(A\) from an algorithm for \(B\).

### Why is this a way to prove lower bounds?

Suppose \(A\) already has lower bound \(\Omega(g(n))\). If \(B\) has an algorithm with cost so small that the entire reduction procedure solves \(A\) in \(o(g(n))\), we contradict \(A\)'s lower bound. Therefore, the algorithm for \(B\) must be costly enough to avoid contradiction.

## 2. Definition of reduction for computational problems

For decision problems, the output is usually YES or NO. For function problems, the output can be a data structure, a permutation, a path, or an optimal value.

An algorithmic reduction from \(A\) to \(B\) has three components:

1. **Input transformation \(f\):** from a valid instance \(x\) of \(A\), construct a valid instance \(y=f(x)\) of \(B\).
2. **Target solver:** run the algorithm solving \(B\) on \(y\).
3. **Output transformation \(g\):** use \(B\)'s result, together with saved information if needed, to produce a correct solution for \(A\).

Correctness requires that for every valid instance \(x\) of \(A\), the final result must be a valid solution for \(A\). It is not enough if the transformation is correct only on some examples or on favorable random data.

### Reduction must preserve the answer relation

For decision problems, one usually needs:

\[
x\in A_{\mathrm{YES}}
\quad\Longleftrightarrow\quad
f(x)\in B_{\mathrm{YES}}.
\]

This ensures \(B\)'s answer uniquely determines \(A\)'s answer.

For function problems, the corresponding condition is that \(B\)'s solution must contain enough information to transform into a correct solution for \(A\). The outputs of the two problems do not have to be identical.

### Many-one reductions

A many-one reduction creates exactly one instance \(y=f(x)\) of the target problem for each instance \(x\) of the source problem. After solving \(B\) once, we convert the result back to a solution for \(A\).

This is a convenient form for proving lower bounds because the number of calls to the target algorithm is cleanly controlled.

### Turing reductions

A Turing reduction can call the solver for \(B\) multiple times, even choosing the next query based on prior answers. In that case, total cost must account for the number of calls, cost per call, query construction, and answer processing.

If a source algorithm needs \(q(n)\) calls to the target solver, one cannot omit the factor \(q(n)\) when transferring the bound.

## 3. Formula for transferring lower bounds with reduction cost

Suppose \(A\)'s input has size \(n\). The reduction creates an input of \(B\) of size \(m(n)\).

Let:

- \(R(n)\): input transformation cost.
- \(T_B(m(n))\): cost of the algorithm solving \(B\).
- \(P(n)\): cost of converting the result into \(A\)'s solution.
- \(T_A(n)\): cost of the algorithm for \(A\) built from the procedure above.

We have:

\[
T_A(n)
\leq
R(n)+T_B(m(n))+P(n).
\]

If every algorithm solving \(A\) requires at least \(L_A(n)\) cost units, then:

\[
L_A(n)
\leq
R(n)+T_B(m(n))+P(n).
\]

Rearranging:

\[
\boxed{
T_B(m(n))
\geq
L_A(n)-R(n)-P(n).
}
\]

This is the core inequality. The lower bound of \(B\) depends on the bound of \(A\) after subtracting reduction costs.

### When is the exact asymptotic order preserved?

If:

\[
L_A(n)=\Omega(g(n))
\]

and:

\[
R(n)+P(n)=o(g(n)),
\]

then the reduction cost is smaller than the lower bound order. Therefore:

\[
T_B(m(n))=\Omega(g(n))
\]

in parameter \(n\), provided size \(m(n)\) is controlled appropriately.

For example, if \(A\) needs \(\Omega(n\log n)\) comparisons, while the two conversion steps take \(O(n)\) time total and add no comparisons, the linear cost does not destroy the \(\Omega(n\log n)\) bound.

### What if reduction cost is of the same order?

Suppose the source bound is \(\Omega(n\log n)\), yet input transformation already takes \(O(n\log n)\). From the inequality:

\[
T_B(m(n))
\geq
\Omega(n\log n)-O(n\log n)
\]

we cannot conclude a positive \(\Omega(n\log n)\) bound. Two terms of the same order can cancel out in the subtraction.

In this case, the reduction is not strong enough to prove the desired bound. We need to find a cheaper reduction or a stronger source bound.

## 4. Tracking input size after transformation

Lower bounds are usually written in terms of the target problem's input size, not the source problem's parameter. Therefore, one must know the relationship between \(n\) and \(m(n)\).

### Size stays linear

If:

\[
m(n)=\Theta(n),
\]

then the \(\Omega(g(n))\) bound in \(n\) usually converts directly into the corresponding bound in \(m\), after changing variables.

For example \(g(n)=n\log n\), with \(m=\Theta(n)\), we have:

\[
\Omega(n\log n)=\Omega(m\log m).
\]

### Size grows polynomially

If:

\[
m(n)=\Theta(n^c),\qquad c>0,
\]

then \(n=\Theta(m^{1/c})\). The source bound \(\Omega(g(n))\) becomes:

\[
\Omega\left(g(m^{1/c})\right).
\]

For instance, if \(g(n)=n\log n\), the bound transferred to parameter \(m\) is:

\[
\Omega\left(m^{1/c}\log m\right),
\]

ignoring constant factors inside the logarithm.

### Size grows too fast

If the reduction creates a target input much larger than the source input, the bound in terms of target size can weaken considerably. One cannot merely say "size grows polynomially" and conclude the \(\Omega(n\log n)\) order is preserved. One must write \(m(n)\) explicitly and change variables.

### Size and input representation

Input size can be measured by number of elements, number of bits, number of vertices and edges, or encoding string length. Two different representations can change the bound's order. An integer \(N\) has large value yet needs only \(O(\log N)\) bits to encode; one must not treat its bit size as \(N\).

## 5. Example: transferring the sorting bound to rank computation

Consider two problems:

- \(A\): sort \(n\) distinct keys in ascending order.
- \(B\): for each input element \(x_i\), compute its rank in the entire set, i.e., the number of elements smaller than \(x_i\).

We already know in the comparison model, sorting \(n\) distinct keys requires at least:

\[
\left\lceil\log_2(n!)\right\rceil
=
\Omega(n\log n)
\]

comparisons.

We will use this bound to prove that the rank computation problem also requires \(\Omega(n\log n)\) comparisons.

### The reduction

Given sorting input:

\[
x_1,x_2,\ldots,x_n
\]

consisting of distinct keys.

We feed that sequence directly into the rank computation algorithm. No input data transformation is needed; this step costs \(O(n)\) if counting passing or copying data, or can be viewed as costing zero comparisons in the comparison model.

Suppose algorithm \(B\) returns the ranks:

\[
r_1,r_2,\ldots,r_n
\]

where \(r_i\) is the position of \(x_i\) in ascending order, indexed from \(1\) to \(n\).

We construct the result array \(S\) via:

\[
S[r_i]=x_i.
\]

Because the keys are distinct, each rank is unique and the ranks form a permutation of \(1,\ldots,n\). We obtain the exact sorted array.

### Cost analysis

Placing each element at position \(r_i\) needs \(O(n)\) writes or indexing operations, needing no key comparisons.

Let \(C_B(n)\) be the comparison count of the rank computation algorithm. The procedure above creates a sorting algorithm with the same number of key comparisons:

\[
C_{\mathrm{sort}}(n)\leq C_B(n)
\]

if ignoring non-comparison operations; if the model counts all operations, we add \(O(n)\).

By the sorting lower bound:

\[
C_{\mathrm{sort}}(n)=\Omega(n\log n),
\]

hence:

\[
\boxed{
C_B(n)=\Omega(n\log n).
}
\]

If using a general time model and adding \(O(n)\) post-processing operations, we still have:

\[
T_B(n)+O(n)=\Omega(n\log n),
\]

so:

\[
T_B(n)=\Omega(n\log n).
\]

This is a reduction with conversion cost lower than the source bound order, so the bound is preserved.

### Condition on duplicate keys

The argument above uses distinct keys so that ranks are unique. If the rank computation problem has a rule for handling duplicate keys, we can restrict the source problem's inputs to distinct keys. A correct algorithm for the general target problem must still solve these subcases correctly.

## 6. Example: from finding minimum to finding both minimum and maximum

Consider:

- \(A\): find the minimum element among \(n\) distinct numbers.
- \(B\): find simultaneously the minimum and maximum elements.

In the comparison model, finding the minimum element requires at least \(n-1\) comparisons. The reason is that every non-minimum element must lose at least one comparison; if an element has never lost, it can still be the minimum.

### The reduction

Feed the number sequence of \(A\) directly into algorithm \(B\). Algorithm \(B\) returns both minimum and maximum. We simply take the minimum component to answer problem \(A\).

The input transformation needs no comparisons. Post-processing merely selects one result field, taking \(O(1)\).

If \(C_B(n)\) is the comparison count of the algorithm finding both extrema, the resulting minimum-finding algorithm uses no more comparisons:

\[
C_A(n)\leq C_B(n).
\]

Since \(C_A(n)\geq n-1\), we deduce:

\[
\boxed{C_B(n)\geq n-1=\Omega(n).}
\]

This reduction proves a linear lower bound for the problem of finding both extrema.

### A transferred bound may not yet be the best bound

The reduction uses only the hardness of finding the minimum. It does not fully exploit the requirement to find both minimum and maximum. A stronger direct analysis can prove a larger comparison-count bound, for example by examining elements that must be compared to rule out being the minimum or the maximum.

This illustrates an important point: reduction is a tool for transferring known bounds, yet the quality of the bound depends on the chosen source problem. Choosing too weak a source problem may yield only a weak lower bound.

## 7. Reductions for decision problems and function problems

Not every problem answers only YES or NO. One must choose a reduction description matching the output type.

### Decision problems

Examples:

- Does a path from \(s\) to \(t\) exist?
- Does the array contain duplicate elements?
- Is there a subset with sum equal to \(K\)?

A many-one reduction usually builds a target instance preserving the YES/NO answer. When proving a lower bound, both directions of equivalence must be shown:

\[
\text{Answer of }A(x)
=
\text{Answer of }B(f(x)).
\]

If only one direction is proved, cases can arise where the target answer does not suffice to determine the source answer.

### Function problems

Examples:

- Sorting a sequence.
- Returning a minimum spanning tree.
- Finding shortest paths.
- Returning the rank of each element.

For function problems, one must prove \(B\)'s result can be converted into a correct result for \(A\). The conversion may need auxiliary information saved from the input-construction step.

One cannot merely say "\(B\) contains \(A\)'s information" without showing the concrete recovery procedure.

### Optimization problems

If \(A\) and \(B\) are optimization problems, one must ensure the reduction preserves the relationship between solutions and objective values. For some objectives, an optimal solution of \(B\) can convert into an optimal solution of \(A\). For approximation problems, one must preserve the ratio or error in a clearly proved manner.

## 8. Many-one reductions and Turing reductions in time bounds

### Many-one reductions

One source instance produces one target instance, calls the target solver once, and converts the answer. If creation and decoding costs are low, we have the formula:

\[
T_A(n)\leq R(n)+T_B(m(n))+P(n).
\]

This is the easiest form to verify when proving time bounds.

### Turing reductions

A source algorithm may need multiple queries to the target solver. Suppose there are at most \(q(n)\) queries, the \(i\)-th query has size \(m_i\), and total query creation/processing cost is \(R(n)+P(n)\). Then:

\[
T_A(n)
\leq
R(n)+
\sum_{i=1}^{q(n)}T_B(m_i)
+P(n).
\]

If every query has size at most \(m(n)\), we have the coarse bound:

\[
T_A(n)
\leq
R(n)+q(n)\,T_B(m(n))+P(n).
\]

To transfer the bound, one must solve the inequality including the factor \(q(n)\). If the number of calls is large, the bound for each call can weaken.

### Example of the effect of call count

Suppose the source bound is \(\Omega(n^2)\), the reduction algorithm calls the target solver \(n\) times, and non-call cost is \(O(n)\). Then:

\[
n^2
\lesssim
n\,T_B(n)+O(n).
\]

We only deduce:

\[
T_B(n)=\Omega(n),
\]

not \(\Omega(n^2)\).

One must not ignore call count merely because each call uses the same target algorithm.

## 9. Choosing a suitable source problem

A good source problem must satisfy three conditions:

1. Its lower bound has been proved in the computation model under consideration.
2. There is a valid and sufficiently cheap input transformation to the target problem.
3. The target problem's solution allows recovering the source solution at controlled cost.

### Prefer a strong yet model-consistent source bound

If the target problem uses the comparison model, a lower bound in the comparison model usually fits. If the target problem runs on RAM with arithmetic operations, a bound in the query or bit model may not transfer directly.

### Prefer a simple transformation

The fewer operations a transformation uses and the less it increases input size, the clearer the analysis. An identity map on input, adding a linear number of elements, or encoding a structure of comparable size is usually easier to control than a higher-degree construction.

### Check whether hard inputs are preserved

Source lower bounds usually state there is a hard case or every algorithm has a hard case within an input set. The reduction must map the necessary cases into valid target inputs. If it maps only easy cases of \(A\), the lower bound does not transfer as intended.

## 10. Computation models must be consistent

Lower bounds always depend on the cost model. A logically valid reduction can still fail to transfer a bound if it changes the computation model.

### Comparison model

In the comparison model, the algorithm gathers order information about keys only through comparisons. Sorting's lower bound relies on the number of possible permutations and decision tree leaf counts.

When using this bound, key comparisons must be counted. One must not arbitrarily let the target algorithm use arithmetic operations or access bit representations to infer order if the source model forbids it.

### RAM model

In the RAM model, cost can be counted by memory accesses, arithmetic operations, comparisons, and word operations. If a reduction needs to build a large data structure, the time and memory to build that structure must be counted.

### Query model

In the query model, cost is usually the number of times the algorithm queries a bit, element, or input position. A transformation might take little CPU time yet read the entire input, increasing query count. When transferring query bounds, the reads of the reduction itself must also be counted.

### Bit model

If integers can be arbitrarily long, an addition or multiplication does not necessarily take constant time. Bounds in the unit-cost arithmetic model can differ from bounds in the bit model. Clearly state encoding length and cost of numeric operations.

## 11. Time lower bounds and space lower bounds

Reductions can transfer time or space bounds, yet separate arguments are needed for each resource type.

### Time bounds

For time bounds, add preprocessing cost, number of target solver calls, and post-processing:

\[
T_A(n)\leq R(n)+q(n)T_B(m(n))+P(n).
\]

Then use \(A\)'s lower bound to derive a limit for \(T_B\).

### Space bounds

Let \(S_A(n)\) be the memory of the source algorithm, \(S_B(m(n))\) be the memory of the target algorithm, and \(W(n)\) be the auxiliary memory needed for the reduction. If the reduction can be carried out so that:

\[
S_A(n)\leq S_B(m(n))+W(n),
\]

then \(A\)'s memory lower bound can transfer to \(B\) after subtracting \(W(n)\).

However, if the reduction must store the entire input or a large structure, auxiliary memory can consume the entire bound being proved. One must not deduce \(B\)'s memory bound merely from a reduction with small time cost.

### Output bounds

If the target problem must output \(n\) elements, merely writing the output already needs \(\Omega(n)\) operations in a sequential output model. This is a simple kind of bound, yet must be distinguished from internal computation bounds. If the output can be represented implicitly or needs only a reference, the argument of writing \(n\) elements no longer applies.

## 12. Reductions for randomized algorithms

If the target algorithm makes random choices, the reduction must preserve the type of guarantee we want to transfer.

### Zero-error guarantee

If algorithm \(B\) always answers correctly for every possible random choice, using it in a reduction is usually similar to a deterministic algorithm. One still must add expected or worst-case cost depending on the time model.

### High-probability guarantee

If \(B\) is correct with probability at least \(1-\delta\), the constructed source algorithm only achieves a corresponding guarantee after accounting for error probabilities of conversion steps and call counts.

If there are \(q\) calls and each has error probability at most \(\delta\), a union bound gives probability of at least one error at most \(q\delta\), without needing to assume errors are independent.

### Expected versus worst-case

A worst-case lower bound for deterministic algorithms does not automatically become a lower bound of the same form for expected time of randomized algorithms. To prove a bound for randomized algorithms, one needs a theorem suited to the model and guarantee, such as Yao's distributional principle in query problems or a clearly specified model.

When writing a reduction, clearly state whether the target algorithm is assumed deterministic or randomized, and whether the measured cost is worst-case, expected, or high-probability.

## 13. Approximation-preserving reductions

For optimization problems, sometimes we care not only about exact algorithms but also want to prove limits for approximation algorithms.

An approximation-preserving reduction must control how solution quality changes. If algorithm \(B\) returns a solution with approximation ratio \(\alpha\), the transformation must guarantee producing a solution for \(A\) with a ratio derived from \(\alpha\).

Not every reduction valid for exact problems preserves approximation ratios. A transformation may preserve the optimal solution yet turn a near-optimal solution of \(B\) into a very poor solution of \(A\).

To transfer an approximation lower bound:

- State the objective function and optimization direction.
- Specify how to convert solutions.
- Prove the relation between solution values before and after transformation.
- Track approximation factors and additive errors.
- Check size and time of the reduction.

Without proving these conditions, one can only conclude about the exact problem under the constructed reduction, and cannot generalize to approximation.

## 14. Procedure for proving lower bounds via reduction

When encountering a new problem, one can use the following procedure.

1. **Define the target problem:** state input, output, constraints, and computation model.
2. **Choose the source problem:** find a problem with a known lower bound in a compatible model.
3. **Choose the reduction direction:** transform a source instance into a target instance.
4. **Construct the input transformation:** write each step creating target data clearly.
5. **Prove validity:** the new input must satisfy constraints of the target problem.
6. **Construct the output transformation:** show how to recover the source solution from the target solution.
7. **Prove correctness:** for every valid source instance, the resulting answer must be correct.
8. **Analyze size:** determine \(m(n)\), the target input size.
9. **Analyze resources:** compute \(R(n)\), \(P(n)\), call count, and auxiliary memory.
10. **Write the cost inequality:** use \(T_A(n)\leq R(n)+q(n)T_B(m(n))+P(n)\).
11. **Substitute the source bound:** plug \(A\)'s known lower bound into the inequality.
12. **Change variables and conclude:** express the bound in terms of \(B\)'s input size, noting conditions to preserve order.

### Argument template

"Suppose there exists an algorithm \(B\) solving the target problem with cost \(T_B(m)\). We build an algorithm for source problem \(A\): transform the input in \(R(n)\), call algorithm \(B\), and convert the result in \(P(n)\). The target input size is \(m(n)\). Because the source algorithm requires at least \(L_A(n)\) cost:

\[
L_A(n)
\leq R(n)+T_B(m(n))+P(n).
\]

Hence:

\[
T_B(m(n))
\geq L_A(n)-R(n)-P(n).
\]

If \(L_A(n)=\Omega(g(n))\), while \(R(n)+P(n)=o(g(n))\), then \(T_B(m(n))=\Omega(g(n))\)."

## 15. Common mistakes

**Reducing in the wrong direction.** To transfer a bound from \(A\) to \(B\), one must use algorithm \(B\) to solve \(A\). The reverse direction does not yield that conclusion.

**Stating only an idea without describing the transformation.** One must show how to create the target instance and recover the source solution.

**Failing to prove correctness.** A transformation producing valid inputs yet failing to preserve answers is not a valid reduction.

**Ignoring preprocessing and post-processing costs.** Both must be added to total time.

**Ignoring the call count of the target solver.** Turing reductions can make multiple calls; the call-count factor must be counted.

**Failing to track the new input size.** If \(m(n)\) grows polynomially, variables must be changed before stating the bound in \(m\).

**Letting reduction cost be the same order as the source bound.** Subtracting two terms of the same order does not guarantee retaining a lower bound.

**Mixing computation models.** Comparison bounds, query bounds, RAM bounds, and bit bounds cannot be swapped arbitrarily.

**Turning a time bound into a space bound.** The two resource types require separate formulas and analyses.

**Applying a deterministic bound to randomized algorithms without a supporting theorem.** The guarantee type and randomness source must be stated.

**Assuming an exact reduction automatically preserves approximation.** Approximation problems need quantitative relations between solution qualities.

**Choosing too weak a source problem.** A valid reduction can still give only a weak bound; choose a source reflecting the core difficulty of the target problem.

## 16. Self-check exercises

### Exercise 1 — Reduction direction

To use a known lower bound of problem \(A\) to prove a lower bound for \(B\), which direction must we construct?

**Answer:** Reduce \(A\) to \(B\), i.e., use a solver for \(B\) to solve \(A\).

### Exercise 2 — Components of a reduction

State the three main components of an algorithmic reduction.

**Answer:** Input transformation, running the target problem solver, and result transformation to obtain the source problem solution.

### Exercise 3 — Cost formula

If preprocessing costs \(R(n)\), post-processing costs \(P(n)\), and the target solver costs \(T_B(m(n))\), write an upper bound for the constructed source algorithm.

**Answer:**

\[
T_A(n)\leq R(n)+T_B(m(n))+P(n).
\]

### Exercise 4 — Cost lower than the bound order

The source problem has lower bound \(\Omega(n\log n)\). The two conversion steps take \(O(n)\). Which bound transfers to the target problem if size remains linear?

**Answer:** \(\Omega(n\log n)\), because \(O(n)=o(n\log n)\).

### Exercise 5 — Cost of the same order

The source problem has bound \(\Omega(n^2)\), yet preprocessing takes \(O(n^2)\). Can we conclude the target problem has bound \(\Omega(n^2)\) from that reduction?

**Answer:** No. Reduction cost of the same order can absorb the entire source bound; subtraction does not guarantee a positive bound of the same order remains.

### Exercise 6 — Sorting to rank computation

Why can an algorithm computing all elements' ranks be used to sort a sequence of distinct keys?

**Answer:** Place element \(x_i\) at position equal to rank \(r_i\). Because keys are distinct, ranks are unique and form the positions from \(1\) to \(n\).

### Exercise 7 — Sorting bound

What is the comparison-count lower bound of sorting \(n\) distinct keys in asymptotic order?

**Answer:** \(\Omega(n\log n)\), derived from \(n!\) permutations and decision tree height.

### Exercise 8 — Finding minimum and maximum

Finding the minimum needs at least \(n-1\) comparisons. Why does this bound transfer to finding both minimum and maximum?

**Answer:** An algorithm finding both extrema also returns the minimum; simply ignoring the maximum solves the source problem. Therefore the target problem needs at least \(\Omega(n)\) comparisons.

### Exercise 9 — Multi-call reduction

A source reduction has bound \(\Omega(n^2)\), calls the target solver \(n\) times, and has non-call cost \(O(n)\). What minimum bound is deduced for each target call?

**Answer:** From \(n^2\leq nT_B(n)+O(n)\), we deduce \(T_B(n)=\Omega(n)\).

### Exercise 10 — Polynomial size growth

If target size \(m=\Theta(n^3)\) and the source bound is \(\Omega(n\log n)\), what is the corresponding bound in \(m\)?

**Answer:**

\[
\Omega(m^{1/3}\log m).
\]

### Exercise 11 — Computation model

Can we use the sorting lower bound in the comparison model to directly conclude a similar bound for a target algorithm allowed to use operations on bit representations?

**Answer:** Not automatically. One must check whether the reduction and models are compatible; the target algorithm might exploit information the comparison model does not permit.

### Exercise 12 — Memory

A reduction needs to store a full copy of size \(n\) of the input. Can it be used to transfer an \(\Omega(n)\) space bound from source to target without further analysis?

**Answer:** No. The auxiliary memory of the reduction is already \(O(n)\), which can consume the entire source bound. One must design a more memory-efficient reduction or reanalyze how resources add.

## 17. Lesson completion criteria

You have mastered transferring lower bounds via reductions when you can:

- Distinguish source problem and target problem.
- Choose the correct reduction direction from the problem with a bound to the target problem.
- Write clearly the input transformation and output recovery.
- Prove the reduction preserves correctness across all valid instances.
- Set up the total-cost inequality and subtract reduction cost.
- Identify conditions so pre/post-processing costs do not destroy the bound order.
- Track size \(m(n)\) and change variables accurately.
- Transfer the sorting bound to rank computation.
- Transfer the minimum-finding bound to finding both extrema.
- Distinguish many-one reductions and Turing reductions.
- Keep models of time, memory, comparisons, queries, or bits consistent.
- Recognize limits when the target algorithm is randomized or only approximate.

Reduction turns a known lower bound into a tool for a new problem. To conclude correctly, keep the direction \(A\to B\), prove how to recover solutions, count all conversion costs, and track input size after transformation. When reduction cost is lower than the source bound order and computation models are compatible, the hardness of the source problem forces the target problem to have the corresponding lower bound.