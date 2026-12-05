# Proving properties using induction and invariants

In computer science, we often need to prove that a property holds for all input sizes, all steps of an algorithm, or all data structures constructed according to a recursive rule. For instance, we want to prove that a summation formula holds for all non-negative integers, an array traversal algorithm always keeps the largest value of the traversed portion, or binary search never misses the target element.

Two important tools for those tasks are **mathematical induction** and **invariants**. Induction proves that a proposition holds for an entire sequence of cases built step by step; an invariant describes a property that is always preserved throughout execution. A loop invariant is usually proved by induction on the number of iterations.

## 1. Principle of mathematical induction

Mathematical induction is a method for proving that a proposition \(P(n)\) holds for all integers \(n\ge n_0\).

We need two steps:

1. **Base case:** prove that \(P(n_0)\) is true.
2. **Inductive step:** for an arbitrary integer \(k\ge n_0\), assume \(P(k)\) is true and from that assumption prove \(P(k+1)\) is true.

When both steps are completed, conclude:

\[
\boxed{P(n)\text{ holds for all }n\ge n_0.}
\]

The proposition \(P(k)\) assumed true in the inductive step is called the **inductive hypothesis**.

### 1.1. Why is induction valid?

We have proved the first case \(P(n_0)\). The inductive step tells us that if one case is true, then the next case is also true. Therefore:

\[
P(n_0)\Rightarrow P(n_0+1)
\Rightarrow P(n_0+2)\Rightarrow\cdots.
\]

Every integer \(n\ge n_0\) is a finite number of steps away from \(n_0\), so the proposition holds at every such number.

One can visualize induction like a row of dominoes: the first domino falls and each domino causes the next domino to fall. Both conditions are needed; proving only the propagation step without proving the base case is not enough.

## 2. Example: proving a summation formula

Prove that for all \(n\ge1\):

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2.}
\]

Let:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

**Step 1 — Base case:** For \(n=1\):

\[
1=\frac{1(1+1)}2=1.
\]

Thus \(P(1)\) holds.

**Step 2 — Inductive hypothesis:** Assume for some \(k\ge1\):

\[
1+2+\cdots+k=\frac{k(k+1)}2.
\]

**Step 3 — Prove the next case:**

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

This is precisely the formula to be proved for \(n=k+1\). Thus by induction, the formula holds for all \(n\ge1\).

The key point is that we only use the inductive hypothesis for the sum up to \(k\), then add the next term to obtain the sum up to \(k+1\).

## 3. Example: proving divisibility

Prove:

\[
3^n-1
\]

is divisible by 2 for all \(n\ge0\).

Let \(P(n)\) be the proposition \(2\mid(3^n-1)\).

**Base case:** For \(n=0\):

\[
3^0-1=0,
\]

and 0 is divisible by 2.

**Inductive hypothesis:** Assume \(3^k-1=2m\) for some integer \(m\).

**Inductive step:**

\[
\begin{aligned}
3^{k+1}-1
&=3\cdot3^k-1\\
&=3(3^k-1)+2\\
&=3(2m)+2\\
&=2(3m+1).
\end{aligned}
\]

The last expression is divisible by 2, so \(P(k+1)\) holds. Conclude that \(3^n-1\) is divisible by 2 for all \(n\ge0\).

## 4. Strong induction

In ordinary induction, to prove \(P(k+1)\), we only assume \(P(k)\). In **strong induction**, we are allowed to assume all previous propositions are true:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Then use these assumptions to prove \(P(k+1)\).

Strong induction is suitable when the new case may depend on multiple smaller cases, not just the case immediately before it.

### 4.1. Example: every integer greater than 1 has a prime factorization

Proposition: every integer \(n\ge2\) is either a prime number or can be written as a product of prime numbers.

**Base case:** \(n=2\) is a prime number, so the proposition holds.

**Strong inductive step:** Assume the proposition holds for all integers \(m\) satisfying \(2\le m\le k\). Consider \(k+1\):

- If \(k+1\) is prime, we already have the conclusion.
- If \(k+1\) is composite, there exist integers \(a,b\) such that:
  \[
  k+1=ab,\qquad 2\le a,b\le k.
  \]
  By the strong inductive hypothesis, both \(a\) and \(b\) are products of prime numbers. Therefore \(k+1=ab\) is also a product of prime numbers.

Thus the proposition holds for \(k+1\). By strong induction, every integer \(n\ge2\) has a prime factorization.

## 5. Induction on recursive structures

Not every object to be proved is indexed by integers. Many structures in computer science are defined recursively:

- Lists: the empty list or an element prepended to another list.
- Trees: a leaf node or a node with subtrees.
- Expressions: constants, variables, or operations applied to subexpressions.
- Logical formulas: atomic propositions or combinations of smaller formulas.

**Structural induction** proves a property by checking the base constructors and proving that the property is preserved through each recursive construction rule.

### 5.1. Example: non-negative list length

Consider a simple list type:

- Nil is the empty list.
- Cons(x, L) is a list with head element \(x\) and tail \(L\).

Length definition:

\[
\operatorname{len}(\text{Nil})=0,
\]

\[
\operatorname{len}(\operatorname{Cons}(x,L))
=1+\operatorname{len}(L).
\]

We prove \(\operatorname{len}(L)\ge0\) for every list \(L\).

- **Base case:** For Nil, the length is 0, which is non-negative.
- **Structural step:** Assume \(\operatorname{len}(L)\ge0\). Then:
  \[
  \operatorname{len}(\operatorname{Cons}(x,L))
  =1+\operatorname{len}(L)\ge1\ge0.
  \]

Thus the length of every list is non-negative.

## 6. Proving algorithm correctness

An algorithm takes input, performs computation steps, and produces output. To prove an algorithm correct, we need to clearly specify:

- **Precondition:** what must be true before running.
- **Postcondition:** what must be true when the algorithm finishes.
- **Stepwise correctness:** each operation preserves the conditions necessary to eventually reach the postcondition.
- **Termination:** whether the algorithm actually stops.

In program logic, a Hoare triple is written:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

Where \(P\) is the precondition, \(C\) is the program or statement, and \(Q\) is the postcondition.

Basic meaning: if \(P\) holds before executing \(C\), and \(C\) terminates, then \(Q\) holds after executing \(C\). This is **partial correctness**.

If we additionally prove that \(C\) always terminates for all inputs satisfying \(P\), we have **total correctness**.

## 7. Loop invariants

A **loop invariant** is a proposition that is always true at a defined point in a loop, typically immediately before checking the loop condition.

A useful invariant must:

1. Hold before the first iteration.
2. Be maintained after each execution of the loop body.
3. When the loop terminates, combine with the stopping condition to imply the postcondition.

These three proof obligations are usually called:

- Initialization.
- Maintenance.
- Termination.

Note: the “termination” step in the invariant proof workflow deduces the result when the loop stops; it does not by itself prove that the loop is guaranteed to stop. To prove stopping, a variant function is usually needed as well.

### 7.1. An invariant is induction on the iteration count

Let \(I(k)\) be the invariant proposition holding after \(k\) iterations.

- Initialization proves \(I(0)\).
- Maintenance proves \(I(k)\Rightarrow I(k+1)\).

By the principle of induction:

\[
I(k)\text{ holds for all iteration counts }k
\]

executed. Therefore, a loop invariant can be viewed as an inductive proof tied to the program state.

## 8. Example: proving a summation loop

Consider an algorithm that computes the sum of integers from 1 to \(n\), with \(n\ge0\):

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

We want to prove that when the algorithm finishes:

\[
\text{sum}=\sum_{j=1}^{n}j
=\frac{n(n+1)}2.
\]

### 8.1. Choosing the invariant

Immediately before checking the condition i <= n, choose:

\[
\boxed{
I:\quad
\text{sum}=\sum_{j=1}^{i-1}j
\quad\land\quad
1\le i\le n+1.
}
\]

Meaning: sum holds the sum of exactly the processed elements, from 1 to \(i-1\).

### 8.2. Initialization

Before the first iteration:

\[
\text{sum}=0,\qquad i=1.
\]

Empty sum:

\[
\sum_{j=1}^{0}j=0.
\]

Therefore:

\[
\text{sum}=\sum_{j=1}^{i-1}j
\]

and \(1\le1\le n+1\) because \(n\ge0\). The invariant holds before the first iteration.

### 8.3. Maintenance

Assume the invariant holds and the loop condition \(i\le n\) is currently true. The loop body executes:

\[
\text{sum}'=\text{sum}+i,\qquad i'=i+1.
\]

By the invariant assumption:

\[
\text{sum}=\sum_{j=1}^{i-1}j.
\]

It follows that:

\[
\text{sum}'
=\sum_{j=1}^{i-1}j+i
=\sum_{j=1}^{i}j
=\sum_{j=1}^{i'-1}j.
\]

At the same time \(1\le i'=i+1\le n+1\). Thus the invariant still holds after the iteration.

### 8.4. Termination

The loop stops when the condition \(i\le n\) is false, i.e., \(i>n\). Combined with the invariant \(i\le n+1\), we have:

\[
i=n+1.
\]

Substituting into the invariant:

\[
\text{sum}
=\sum_{j=1}^{i-1}j
=\sum_{j=1}^{n}j
=\frac{n(n+1)}2.
\]

Thus if the loop terminates, the returned value is the desired sum.

### 8.5. Proving loop termination

In each iteration, \(i\) increases by 1. One can choose the variant function:

\[
V=n-i+1.
\]

When the loop condition holds, \(i\le n\), so \(V\ge1\). After each iteration:

\[
V'=n-(i+1)+1=V-1.
\]

The variant function is a non-negative integer and decreases strictly on every iteration, so it eventually reaches 0 and the loop stops. Combined with the invariant proof, the algorithm is totally correct.

## 9. Example: finding the maximum element of an array

Given a non-empty array \(A[0\ldots n-1]\). Algorithm:

~~~text
best = A[0]
i = 1
while i < n:
    if A[i] > best:
        best = A[i]
    i = i + 1
return best
~~~

We want to prove the result is the largest value in the array.

Choose the invariant at the start of each check:

\[
\boxed{
best=\max\{A[0],A[1],\ldots,A[i-1]\},
\qquad 1\le i\le n.
}
\]

**Initialization:** Before the loop, \(i=1\) and best = A[0]. Hence best is the largest value of the segment consisting only of \(A[0]\).

**Maintenance:** Assume the invariant holds. When processing \(A[i]\):

- If \(A[i]>best\), update best = A[i].
- Otherwise, best remains greater than or equal to \(A[i]\).

In both cases, after incrementing \(i\) to \(i+1\), best is the largest value of the segment from \(A[0]\) to \(A[i]\). The invariant is maintained.

**Termination:** The loop stops when \(i=n\). The invariant gives:

\[
best=\max\{A[0],\ldots,A[n-1]\}.
\]

**Halting:** The variant function \(V=n-i\) is a non-negative integer while the loop is running and decreases by 1 after each iteration. Therefore the loop terminates.

## 10. Example: invariant of binary search

Suppose the array \(A[0\ldots n-1]\) is already sorted in non-decreasing order. We want to find the value \(x\).

~~~text
lo = 0
hi = n - 1
while lo <= hi:
    mid = lo + (hi - lo) // 2
    if A[mid] < x:
        lo = mid + 1
    else if A[mid] > x:
        hi = mid - 1
    else:
        return mid
return NOT_FOUND
~~~

A suitable invariant:

\[
\boxed{
\text{If }x\text{ appears in }A,\text{ then there is at least one position}\\
j\in[lo,hi]\text{ such that }A[j]=x.
}
\]

If the interval \([lo,hi]\) is empty, the invariant states that \(x\) does not appear in the array.

**Initialization:** Initially \([lo,hi]=[0,n-1]\), containing all valid indices. If \(x\) is in the array, its position lies in this interval.

**Maintenance:**

- If \(A[mid]<x\), since the array is sorted, every element at position \(j\le mid\) is smaller than \(x\). If \(x\) exists, its position must be greater than mid; updating lo = mid + 1 does not eliminate any solution.
- If \(A[mid]>x\), every element at position \(j\ge mid\) is greater than \(x\). If \(x\) exists, its position must be smaller than mid; updating hi = mid - 1 does not eliminate any solution.
- If \(A[mid]=x\), the algorithm returns a valid position.

**Termination:** If the loop stops without having returned, we have \(lo>hi\), so the search interval is empty. By the invariant, \(x\) does not appear in the array. The result NOT_FOUND is correct.

**Halting:** While the loop is running, the length of the index interval is:

\[
V=hi-lo+1\ge1.
\]

Each step removes mid along with at least half of the remaining interval, so \(V\) decreases strictly and eventually equals 0. The algorithm terminates.

This example shows that an invariant does not merely track a single variable; it can describe the relationship between program state and input data.

## 11. Variant functions and proving algorithm termination

An invariant helps prove that an algorithm does not produce a wrong result, yet a loop can still run forever. To prove termination, we usually choose a **variant function**, sometimes called a ranking function.

A variant function \(V\) needs to satisfy:

1. Take values in a well-ordered set, usually the non-negative integers.
2. In each iteration, if the loop condition still holds, \(V\) decreases strictly.

There exists no infinite strictly decreasing sequence of non-negative integers. Therefore the loop must stop.

Examples:

| Algorithm | Suggested variant function |
|---|---|
| Traverse from \(i=0\) to \(n-1\) | \(n-i\) |
| Decrement counter \(k\) to 0 | \(k\) |
| Halve the search interval | Number of elements remaining in the interval |
| Euclidean algorithm | Positive remainder at the current step |

The variant function must be proved to decrease in every branch that can continue the loop. Merely observing that it “seems to get smaller” is not enough.

## 12. Invariants and Hoare triples

For the loop while B do C, a commonly used Hoare rule is:

\[
\frac{\{I\land B\}\ C\ \{I\}}
{\{I\}\ \text{while }B\text{ do }C\ \{I\land\neg B\}}.
\]

Where:

- \(I\) is the invariant.
- \(B\) is the loop continuation condition.
- \(C\) is the loop body.

This rule expresses two obligations:

- If the invariant holds and the loop condition holds, running the loop body preserves the invariant.
- When the loop terminates, the invariant still holds and the loop condition is false.

To obtain total correctness, one must additionally prove that the loop terminates using a variant function.

For a program with multiple statements, we can compose Hoare triples using the sequence rule. This approach turns algorithm verification into checkable local obligations.

## 13. Proving recursive algorithms by induction

A recursive algorithm solves a problem by calling itself on smaller inputs. Induction is usually the natural tool for proving correctness.

Example factorial function:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Specification:

\[
0!=1,\qquad n!=n(n-1)!\quad(n\ge1).
\]

We prove factorial(n) returns \(n!\) for all \(n\ge0\).

**Base case:** For \(n=0\), the program returns 1, which equals \(0!\).

**Inductive step:** Assume the call factorial(n-1) returns \((n-1)!\). For \(n\ge1\), the program returns:

\[
n\cdot(n-1)!=n!.
\]

Thus the result holds for \(n\). By induction, the algorithm returns the exact factorial.

To prove that a recursive algorithm terminates, an argument that decreases strictly on every call is also needed, here \(n\), which eventually reaches the base case \(n=0\).

## 14. How to find a useful invariant

Choosing an invariant is often harder than proving it. One can start from the postcondition and work backward:

1. **Write the desired result:** what must the algorithm return?
2. **Inspect the state at termination:** which variables will hold the information to deduce the result?
3. **Generalize to mid-loop states:** which processed portion of the data must that information hold for?
4. **Fix the checking point:** state the invariant at the start or end of the loop body and keep the convention consistent.
5. **Test the base case:** substitute the state before the first iteration into the proposition.
6. **Test one step:** assume the invariant holds, execute one iteration, and check whether the proposition still holds.
7. **Use the stopping condition:** combine the negation of the loop condition with the invariant to deduce the postcondition.
8. **Choose a variant function:** if termination must be proved, find a non-negative integer quantity that decreases after each iteration.

A good invariant is strong enough to imply the postcondition, yet not so complex that proving maintenance becomes difficult.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Proving only the inductive step and forgetting the base case | There is no starting point to deduce subsequent cases | Check \(P(n_0)\) first |
| Using the inductive hypothesis as the conclusion to be proved | Circular reasoning does not create a proof | State \(P(k)\) clearly as an assumption and deduce only \(P(k+1)\) |
| Choosing the wrong index domain | The proposition may not hold at the chosen base case | Determine \(n_0\) and the scope of the conclusion accurately |
| Using ordinary induction when the new step depends on multiple prior cases | The hypothesis \(P(k)\) may not be enough | Use strong induction if needed |
| Checking only a few examples and concluding in general | Finite examples do not prove all cases | Write a complete base case and inductive step |
| Choosing an invariant that cannot imply the postcondition | The invariant may be true yet too weak | Start from the postcondition and work backward |
| Not checking the invariant before the first iteration | An invariant false from the start cannot be used | Prove initialization |
| Proving only initialization and forgetting maintenance | The loop may break the property | Prove each step preserves the invariant |
| Confusing loop exit reasoning with proving algorithm termination | The stopping condition only tells what holds if the loop stops | Use a strictly decreasing variant function |
| Using a variant function that can be negative or non-decreasing | Does not rule out infinite loops | Choose a non-negative integer and prove it decreases |
| Ignoring input conditions | The proof may only hold for a subset of data | State preconditions clearly |
| Not considering empty-array or boundary-size cases | The algorithm may access a non-existent element | Put a non-empty condition in the precondition or handle separately |

## 16. Self-check exercises

**Question 1.** State the two steps of mathematical induction.

**Question 2.** Distinguish ordinary induction and strong induction.

**Question 3.** Use induction to prove:

\[
1+3+5+\cdots+(2n-1)=n^2,\qquad n\ge1.
\]

**Question 4.** Which objects in computer science is structural induction suited for?

**Question 5.** What is a loop invariant? State the three basic proof obligations.

**Question 6.** For the loop computing the sum from 1 to \(n\), write an invariant at the start of each condition check.

**Question 7.** Why does proving an invariant not automatically prove that the loop terminates?

**Question 8.** What two properties must a variant function have to prove a loop stops?

**Question 9.** In binary search, which invariant helps prove that the target value is not missed?

**Question 10.** Distinguish partial correctness and total correctness.

### Suggested answers

1. Prove the proposition at the base case; then assume \(P(k)\) holds and prove \(P(k+1)\).
2. Ordinary induction assumes the single immediately preceding case; strong induction assumes all preceding cases.
3. Base case \(n=1\): \(1=1^2\). Assume the sum up to \(2k-1\) equals \(k^2\). Adding the next term \(2(k+1)-1=2k+1\): \(k^2+2k+1=(k+1)^2\).
4. Lists, trees, expressions, logical formulas, and structures defined by recursive rules.
5. It is a proposition kept true at a position in a loop; one must prove initialization, maintenance, and termination to deduce the postcondition.
6. \(\text{sum}=\sum_{j=1}^{i-1}j\) and \(1\le i\le n+1\).
7. An invariant only shows that the property is preserved if steps are taken; it does not rule out the possibility that the loop runs infinitely.
8. Its values lie in a well-ordered set, usually non-negative integers; it decreases strictly in every iteration.
9. If the target value exists, then at least one position of it remains inside the current index interval \([lo,hi]\).
10. Partial correctness guarantees the postcondition if the program terminates; total correctness also guarantees that the program terminates.

## Conclusion

Mathematical induction proves a property holds across cases built step by step; strong induction and structural induction extend this method to complex dependencies and recursive data. A loop invariant is a proposition properly initialized and maintained after every iteration; combining the invariant with the stopping condition helps deduce the postcondition. Variant functions add termination proofs, thereby clearly distinguishing partial and total correctness. These techniques form the foundation for proving formulas, iterative algorithms, search, structural traversal, and recursive programs.
