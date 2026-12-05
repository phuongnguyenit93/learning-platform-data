# Ordinary induction, strong induction, and strengthening the inductive hypothesis

Mathematical induction is a method for proving a statement holds for all integers in a domain starting from a specified value. In algorithm analysis, induction is used to prove formulas, time and memory bounds, the correctness of recursive algorithms, as well as properties maintained as problem size grows.

Two common presentations are **ordinary induction** and **strong induction**. The two methods have equivalent proving power over the set of non-negative integers, but the assumption made in the inductive step differs. An important skill is choosing a sufficiently strong inductive statement: if the hypothesis only describes part of the necessary information, the inductive step may fail to prove the conclusion even though the conclusion is still true.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The learning scope also integrates lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Induction is a foundational tool for reasoning about these properties with respect to input size.

## 1. The idea of mathematical induction

Suppose we need to prove the statement \(P(n)\) holds for all integers \(n\ge n_0\). The idea of induction is to prove two things:

1. The statement holds at the starting point \(n_0\).
2. Whenever the statement holds at a value \(k\), it also holds at the next value \(k+1\).

If these two things are proved, we deduce that \(P(n)\) holds for all \(n\ge n_0\).

We can imagine the statements as consecutive links in a chain. The base case confirms the first link; the inductive step states that each link implies the next link. Therefore, there is no first position where the statement is false.

Crucially, induction proves a statement with a "for all" quantifier over an integer domain. It does not merely check the first few values. Testing small cases can help find a pattern or detect a counterexample, but it cannot replace an inductive proof.

## 2. Ordinary induction

### 2.1. Proof structure

To prove \(P(n)\) holds for all \(n\ge n_0\), ordinary induction consists of two parts.

**Base case:**

Prove:

\[
P(n_0).
\]

**Inductive step:**

Take an arbitrary integer \(k\ge n_0\). Assume \(P(k)\) holds, then prove:

\[
P(k)\Longrightarrow P(k+1).
\]

The assumption \(P(k)\) is called the **inductive hypothesis**. In the inductive step, we are allowed to use this hypothesis to prove the next case. We must not assume \(P(k+1)\) upfront, because that is precisely what needs to be proved.

When both parts are complete, conclude:

\[
\forall n\ge n_0,\quad P(n).
\]

### 2.2. Example: sum of the first positive integers

Prove:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},
\qquad n\ge1.
\]

Let:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

**Base case.** With \(n=1\):

\[
1=\frac{1(1+1)}{2}=1.
\]

Thus \(P(1)\) holds.

**Inductive step.** Assume \(P(k)\) holds, meaning:

\[
1+2+\cdots+k=\frac{k(k+1)}{2}.
\]

We need to prove the formula for \(k+1\):

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

This is precisely the formula obtained when substituting \(n=k+1\). Therefore \(P(k)\Rightarrow P(k+1)\).

From the base case and the inductive step, the formula holds for all \(n\ge1\).

### 2.3. Example: geometric sum

Prove:

\[
1+2+4+\cdots+2^{n-1}=2^n-1,
\qquad n\ge1.
\]

Let \(P(n)\) be the equality above.

With \(n=1\), the left-hand side equals 1 and the right-hand side equals \(2-1=1\), so the base case holds.

Assume:

\[
1+2+\cdots+2^{k-1}=2^k-1.
\]

Add the next term \(2^k\) to both sides of the sum:

\[
1+2+\cdots+2^{k-1}+2^k
=(2^k-1)+2^k
=2^{k+1}-1.
\]

Thus \(P(k+1)\) holds. The equality is proved.

### 2.4. Induction with multiple base cases

A single base case is not always enough. If the formula or algorithm at step \(k+1\) depends on the two preceding cases, we usually have to prove the first two cases.

For example, the Fibonacci sequence has:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

If proving a property of all \(F_n\), we need to handle both \(F_0\) and \(F_1\) before using the recurrence relation. Proving only one base case and applying the step \(k\to k+1\) is insufficient if that step requires information at \(k-1\).

We can use ordinary induction with a statement designed to contain information about two consecutive indices. This is an important approach when choosing a sufficiently strong hypothesis, presented in section 5.

## 3. Strong induction

### 3.1. Proof structure

Strong induction also proves \(P(n)\) over the integers from \(n_0\) onward. The difference lies in the inductive hypothesis.

**Base case:** prove the necessary initial cases, starting from \(P(n_0)\).

**Strong inductive step:** take \(k\ge n_0\), assume all statements up to or equal to \(k\) hold:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Use all of those assumptions to prove \(P(k+1)\).

In other words, strong induction allows using all cases smaller than the case being proved, rather than only using the immediately preceding case.

### 3.2. Example: every integer greater than 1 has a prime factorization

We prove that every integer \(n>1\) is either prime or can be written as a product of prime numbers.

Let \(P(n)\) be the statement: "\(n\) is prime or \(n\) has a factorization into a product of prime numbers".

**Base case.** For \(n=2\), the number 2 is prime, so \(P(2)\) holds.

**Strong inductive step.** Assume \(P(j)\) holds for all integers \(j\) satisfying \(2\le j\le k\). Consider \(k+1\).

- If \(k+1\) is prime, the conclusion holds immediately.
- If \(k+1\) is not prime, by the definition of a composite number, there exist two integers \(a,b\) such that:
  \[
  k+1=ab,\qquad 1<a<k+1,\quad 1<b<k+1.
  \]
  Because \(a,b\) both lie in the range from 2 to \(k\), the strong inductive hypothesis tells us each number can be factored into a product of prime numbers. Substituting those factorizations into \(ab\), we obtain a factorization of \(k+1\) into a product of prime numbers.

Thus \(P(k+1)\) holds. By strong induction, every integer greater than 1 has a factorization into a product of prime numbers.

The key point is that the two factors \(a,b\) can be smaller than \(k\) by many units. An assumption knowing only \(P(k)\) does not directly provide information about \(P(a)\) and \(P(b)\). Strong induction is suitable because it allows using all smaller cases.

### 3.3. Example: proving correctness of Merge Sort

Merge Sort splits an array into two halves, recursively sorts each half, and then merges the two sorted halves.

We need to prove the statement:

\[
P(n):\quad
\text{MergeSort correctly sorts every array of }n\text{ elements.}
\]

Here "correctly sorts" has two requirements:

1. The result is in non-decreasing order.
2. The result contains the exact original elements, including the number of occurrences of each value.

**Base case.** An array with 0 or 1 element is already sorted and does not change the multiset of elements. Therefore \(P(0)\) and \(P(1)\) hold.

**Strong inductive step.** Assume \(P(j)\) holds for all \(0\le j<n\). Consider an array with \(n\ge2\) elements.

Merge Sort splits the array into two subarrays of sizes smaller than \(n\). By the strong inductive hypothesis, the two recursive calls correctly sort the two subarrays. The step of merging two sorted sequences produces a sequence in non-decreasing order and preserves all elements of both sequences. Therefore, the result is a permutation of the original array and is correctly sorted.

It follows that \(P(n)\) holds. By strong induction, Merge Sort is correct for all non-negative array sizes.

This example shows that strong induction is natural for recursive algorithms whose subproblems are smaller but whose sizes are not necessarily \(n-1\). Each call only needs to reduce the size; the strong hypothesis covers all smaller sizes.

## 4. Relationship between ordinary induction and strong induction

Ordinary induction and strong induction have the same proving power for statements over an integer domain starting from \(n_0\). Strong induction does not prove a class of statements that ordinary induction cannot prove; it simply organizes the hypothesis in a more convenient way.

We can convert strong induction into ordinary induction by defining a cumulative statement:

\[
Q(k):\quad P(n_0)\land P(n_0+1)\land\cdots\land P(k).
\]

The base case is \(Q(n_0)\), corresponding to \(P(n_0)\).

Assume \(Q(k)\) holds. This means all statements from \(P(n_0)\) to \(P(k)\) hold. If the strong inductive step shows that those statements imply \(P(k+1)\), we deduce:

\[
Q(k+1)=Q(k)\land P(k+1).
\]

Thus \(Q(k)\Rightarrow Q(k+1)\), and ordinary induction can be applied to \(Q\). When \(Q(k)\) holds, its last component alone gives \(P(k)\).

Conversely, ordinary induction is a special case of strong induction: in the strong inductive step, we only need to use the assumption \(P(k)\) among the assumptions \(P(n_0),\ldots,P(k)\).

### 4.1. Which method to choose?

| Situation | Usually convenient approach |
|---|---|
| The next step depends only on the immediately preceding case | Ordinary induction |
| The next step depends on multiple preceding cases | Strong induction or a combined statement |
| A recursive problem splits into different smaller sizes | Strong induction |
| Need to prove a summation formula or sequential inequality | Ordinary induction |
| Need to analyze a structure built from smaller structures | Strong induction or structural induction |

There is no need to use strong induction just because it looks more general. Choose the approach that makes the inductive hypothesis match directly what the proof step needs to use.

## 5. Choosing a sufficiently strong inductive hypothesis

One of the common reasons an inductive proof gets stuck is that the chosen statement is too weak. The statement may be true for all cases, but its hypothesis does not provide enough information to prove the next case.

The remedy is **strengthening the statement**: adding related properties that we can prove simultaneously and need to use in the inductive step.

### 5.1. Example: upper bound for the Fibonacci sequence

Consider the sequence:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}.
\]

We want to prove:

\[
F_n\le 2^n,\qquad n\ge0.
\]

If we only set \(P(n):F_n\le2^n\), the ordinary inductive step from \(k\) to \(k+1\) will need:

\[
F_{k+1}=F_k+F_{k-1}.
\]

The hypothesis \(P(k)\) only provides a bound for \(F_k\), not yet a bound for \(F_{k-1}\). Therefore, the proof is missing a piece of information.

There are two ways to handle this.

**Method 1 — Use strong induction.**

Assume \(F_j\le2^j\) for all \(0\le j\le k\). Then:

\[
\begin{aligned}
F_{k+1}
&=F_k+F_{k-1}\\
&\le2^k+2^{k-1}\\
&\le2^{k+1}.
\end{aligned}
\]

The base cases \(F_0=0\le1\) and \(F_1=1\le2\) both hold. Therefore the bound is proved.

**Method 2 — Strengthen the statement to use ordinary induction.**

Let:

\[
Q(k):\quad
F_k\le2^k
\quad\land\quad
F_{k-1}\le2^{k-1},
\qquad k\ge1.
\]

For \(k=1\), we have \(F_1=1\le2\) and \(F_0=0\le1\), so \(Q(1)\) holds.

Assume \(Q(k)\) holds. Then:

\[
F_{k+1}=F_k+F_{k-1}
\le2^k+2^{k-1}
\le2^{k+1}.
\]

At the same time, the second component of \(Q(k+1)\) is precisely \(F_k\le2^k\), already available from the hypothesis. Therefore \(Q(k+1)\) holds.

By ordinary induction, \(Q(k)\) holds for all \(k\ge1\), which implies \(F_n\le2^n\).

Both methods are valid. The first method expands the hypothesis to all preceding cases; the second method combines the necessary information into a single statement.

### 5.2. Example: proving a sorting output is a permutation of the input

Suppose we want to prove a sorting algorithm returns a non-decreasing sequence. If the statement only says "the result is sorted", it does not prevent the algorithm from returning an empty sequence or a sequence containing only a smallest element.

The proper specification must have both properties:

- The result is sorted.
- The result is a permutation of the input, meaning each value appears the exact same number of times as originally.

When proving a divide-and-conquer algorithm, both of these properties need to be maintained through the combine step. Adding the permutation condition makes the hypothesis stronger, while also making the conclusion strong enough to prove that the algorithm solves the sorting problem correctly.

This is a general principle: **a sufficiently strong hypothesis must include the intermediate properties needed to deduce the full postcondition**, not only an easily proved part.

### 5.3. Example: adding an auxiliary term to a recurrence bound

When proving a bound for a recurrence relation, the hypothesis may need an auxiliary term to absorb extra generated cost.

Consider the recurrence on powers of 2:

\[
T(1)=1,\qquad
T(n)=2T(n/2)+n,\quad n\ge2.
\]

We want to prove \(T(n)=O(n\log_2 n)\). We can set a concrete statement:

\[
P(n):\quad T(n)\le2n\log_2 n,
\qquad n\ge2.
\]

For \(n=2\), we have \(T(2)=2T(1)+2=4\), which equals \(2\cdot2\cdot1=4\).

Assume \(P(n/2)\) holds, with \(n\ge4\) being a power of 2. Then:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le2\left(2\frac n2\log_2\frac n2\right)+n\\
&=2n(\log_2 n-1)+n\\
&=2n\log_2 n-n\\
&\le2n\log_2 n.
\end{aligned}
\]

Thus the bound is maintained and \(T(n)=O(n\log n)\).

In other recurrences, a hypothesis of the form \(T(n)\le c f(n)\) alone may be insufficient due to extra terms or rounding effects. In that case, a stronger bound may be needed, such as:

\[
T(n)\le c f(n)-d g(n)
\]

or:

\[
T(n)\le c f(n)+d h(n),
\]

with constants chosen so that the inductive step closes. Adding a term is not an arbitrary trick; one must prove that the new bound holds at the base case and is maintained.

## 6. Induction in proving algorithm correctness

Induction appears naturally when the input size decreases across recursive calls or when an algorithm builds a result incrementally.

### 6.1. Recursive algorithms

To prove a recursive algorithm is correct, one usually performs:

1. Identify the parameter measuring problem size.
2. Choose a statement \(P(n)\) describing the correct result for all inputs of size \(n\).
3. Prove the base case corresponding to the stopping branch of the algorithm.
4. Assume the recursive calls on smaller problems return correct results.
5. Prove that the combine step turns the subresults into the correct result for the current problem.

If recursive calls can produce multiple different subproblem sizes, strong induction is usually convenient. One must verify that each subproblem size is strictly smaller than the current size so that the hypothesis applies.

### 6.2. Loops and induction on the number of iterations

Loop correctness is usually proved using a loop invariant. Proving an invariant itself has an inductive structure:

- Base: the invariant holds before the first iteration.
- Inductive step: if it holds before an iteration, it still holds after that iteration.
- Termination: when the loop condition is false, the invariant together with the stopping condition implies the postcondition.

This can be viewed as induction on the number of iterations executed. However, one must distinguish the role of an invariant from a variant quantity: the invariant proves partial correctness, while a strictly decreasing variant quantity is used to prove that the loop terminates.

### 6.3. Recursive data structures

For trees, linked lists, or recursive expressions, induction can be carried out on the structure:

- The empty structure is the base case.
- If the property holds for the substructures, prove the property holds for the structure built from them.

This is structural induction. It shares the same spirit as strong induction: proving a larger object from smaller objects that have already been processed.

## 7. Induction to prove time and memory bounds

Besides correctness, induction is also used to prove that a function is an upper bound or lower bound of a recurrence relation.

Basic procedure:

1. Propose a bound \(T(n)\le f(n)\) or \(T(n)\ge f(n)\).
2. Check the base cases.
3. Substitute the inductive hypothesis into the recurrence relation.
4. Transform to obtain the bound to be proved.
5. Choose sufficiently large constants or add auxiliary terms if needed.

The example in section 5.3 proved an \(O(n\log n)\) bound for a halving recurrence. A similar proof can be used for recursion memory, number of function calls, number of nodes in a recursion tree, or total cost across levels.

Note that an upper bound is not automatically a tight bound. Proving \(T(n)=O(n\log n)\) is not enough to conclude \(T(n)=\Theta(n\log n)\); to get \(\Theta\), one must also prove a lower bound \(\Omega(n\log n)\).

## 8. Choosing the induction domain and base cases

A valid proof must clearly specify the domain of values of the parameter.

### 8.1. Starting from an appropriate value

If the input has a minimum size of 0, the statement may need to be proved from \(n=0\). If the algorithm only accepts positive sizes, it can start from \(n=1\). Do not arbitrarily skip small cases because they may be valid inputs.

### 8.2. Multiple base cases

If a recurrence depends on two preceding cases, prove two base cases. If an algorithm has multiple stopping branches, each branch needs to be covered by an appropriate base case.

For example, with the recurrence:

\[
T(n)=T(n-1)+T(n-2)+1,
\]

at least two initial values need to be handled before applying the inductive step for \(n\ge2\).

### 8.3. Induction over non-consecutive values

Some algorithms only process sizes that are powers of 2. In that case, one can set \(n=2^k\) and induct on \(k\), rather than inducting directly over every integer \(n\).

Similarly, if a parameter changes by multiples of a constant or along an increasing sequence, choose the induction index so that the transition step accurately reflects how the algorithm progresses.

## 9. How to avoid reasoning errors

### 9.1. Failing to check the base case

The inductive step may be true while the statement is still false if the starting case does not hold. Always check the first value and all necessary base cases.

### 9.2. Using the hypothesis outside its scope

In ordinary induction, only \(P(k)\) may be assumed in the step from \(k\) to \(k+1\). In strong induction, \(P(j)\) may be assumed for all indices in the stated domain up to \(k\). One must not use a case larger than \(k\) or an unproved conclusion.

### 9.3. Failing to prove the next case

Checking that \(P(k)\) holds does not prove \(P(k+1)\). One must write out clearly the transformation from the inductive hypothesis to the conclusion.

### 9.4. Hypothesis too weak

If the recurrence formula requires two preceding values while the hypothesis only gives one, or the combine step needs to preserve an additional property that the statement does not mention, strengthen the statement or use strong induction.

### 9.5. Hypothesis too strong and failing at the base case

Adding properties can help the inductive step, but the new statement must still hold at all base cases. If not, adjust the induction domain or choose another strong property.

### 9.6. Confusing test results with a proof

Checking many small values can detect bugs, but it does not prove a statement holds for all \(n\). Induction must reason for an arbitrary index \(k\) in the domain, not just for a list of examples.

### 9.7. Failing to clearly identify the induction variable

When an algorithm has multiple parameters such as number of elements, number of vertices, and tree depth, one needs to choose an appropriate induction variable. If proving by the number of elements while the recursive call only reduces depth, the inductive step may not match. One may need to use a different measure or combine multiple parameters.

## 10. Template for writing an inductive proof

The following template can be used to present clearly and make verification easy.

**Statement to prove**

\[
P(n):\quad \text{[exact statement]}
\]

**Domain of applicability:** \(n\ge n_0\), where \(n\) is an integer.

**Base case:** Substitute \(n=n_0\) into \(P(n)\), compute or argue to prove the statement holds. If multiple base cases are needed, list them completely.

**Inductive hypothesis:** Assume \(P(k)\) holds for \(k\ge n_0\). If using strong induction, state explicitly that \(P(j)\) holds for all \(n_0\le j\le k\).

**Inductive step:** Use the exact stated assumptions to prove \(P(k+1)\). Explain each transformation step and point out where the hypothesis is used.

**Conclusion:** By the corresponding principle of induction, \(P(n)\) holds for all \(n\) in the specified domain.

For algorithm problems, one should add:

- Precondition and postcondition.
- Meaning of the inductive statement with respect to the algorithm's state or output.
- Relationship between the current problem size and the sizes of the subproblems.
- Stopping basis of the algorithm and why each call gets closer to the base case.

## 11. Self-check exercises

1. State the two proof obligations of ordinary induction.
2. In strong induction, which statements are included in the inductive hypothesis in the step of proving \(P(k+1)\)?
3. Why does proving properties of the Fibonacci sequence usually require two base cases?
4. In proving that every integer greater than 1 has a prime factorization, why is strong induction suitable?
5. If the inductive step requires both \(P(k)\) and \(P(k-1)\), how can this be handled?
6. When proving Merge Sort is correct for an array of \(n\) elements, why is a hypothesis about all sizes smaller than \(n\) convenient?
7. A proof has a valid inductive step but omits the base case. Can we conclude the statement holds for all \(n\)?
8. Does proving an upper bound \(O(f(n))\) for a recurrence automatically prove a tight bound \(\Theta(f(n))\)?

**Suggested answers**

1. Prove the statement holds at the base case and prove \(P(k)\Rightarrow P(k+1)\) for arbitrary \(k\) in the domain.
2. Assume \(P(n_0),P(n_0+1),\ldots,P(k)\) all hold, then use them to prove \(P(k+1)\).
3. Because the Fibonacci formula uses two preceding values, having two initial values is necessary to start the argument.
4. A composite number can split into any two factors smaller than it, not necessarily the immediately preceding number; the strong hypothesis provides the property for both factors.
5. Use strong induction or strengthen the statement to simultaneously contain the properties of two consecutive indices.
6. Both subarrays after splitting have sizes smaller than \(n\), so the strong hypothesis applies to both calls.
7. No. If the base case does not hold or has not been proved, the chain of reasoning has no confirmed starting point.
8. No. An upper bound only proves \(T(n)=O(f(n))\); a lower bound \(\Omega(f(n))\) is also needed to conclude \(\Theta(f(n))\).

## 12. Key takeaways

Ordinary induction uses one assumption at the current index to prove the next index. Strong induction uses all cases smaller than or equal to the current index, so it is suitable for multi-branch recurrences and recursive algorithms that split a problem into different subproblem sizes. The two methods are equivalent in proving power, but the choice of hypothesis greatly affects the clarity of the solution.

When the inductive step does not close, check whether the stated statement contains enough necessary information. You can switch to strong induction or add intermediate properties to create a sufficiently strong hypothesis. Afterward, you must still thoroughly check the base cases, the scope of the hypothesis, and the step of deriving the next case.
