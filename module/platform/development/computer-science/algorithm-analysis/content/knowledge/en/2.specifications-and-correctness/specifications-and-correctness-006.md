# Induction for proving correctness of recursive algorithms

*Chapter: Specification and Correctness*

A recursive algorithm solves a problem by reducing it to one or more smaller subproblems, calling itself on those subproblems, and combining the results. This style is often concise, yet to conclude that the algorithm is correct, we must prove that every call receives valid data, base cases return accurate results, and the recursive step preserves what needs to be proved.

Mathematical induction is the natural tool for this task. The core idea is proving that a proposition holds at the smallest case, then proving that if the proposition holds for smaller cases, it also holds for the current case. When pairing an inductive argument with a quantity that strictly decreases in each call, we can prove both the result and that the algorithm terminates.

This lesson belongs to the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module examines correctness together with time and memory of algorithms, using specifications, asymptotic notation, recurrence relations, amortized analysis, and probability, while also evaluating lower bounds, hardness, parallel processing, I/O costs, and empirical measurement. In this lesson, the focus is formal reasoning to determine whether a recursive algorithm fulfills its specification before analyzing its performance.

## 1. Problem specification is the starting point of a proof

An algorithm cannot be proved correct without clearly stating what it must do. A basic specification consists of:

- **Precondition:** the condition that must hold for the data before the algorithm runs.
- **Postcondition:** the condition that the result must satisfy when the algorithm finishes.
- **Allowed results:** for problems with multiple valid answers, it must be stated clearly which answers the algorithm is allowed to return.

A specification can be written as a Hoare triple:

\[
\{P\}\ A\ \{Q\}
\]

Where \(P\) is the precondition, \(A\) is the algorithm, and \(Q\) is the postcondition. This notation means: if \(P\) holds before running \(A\), and \(A\) terminates, then \(Q\) holds after running.

For example, the specification of a factorial function might be:

- Precondition: \(n\) is a non-negative integer.
- Postcondition: the function returns \(n!\), with \(0!=1\) and \(n!=n(n-1)!\) when \(n>0\).

The specification of a search function in an ascending array might be:

- Precondition: array \(a\) is sorted in non-decreasing order; indices \(lo\) and \(hi\) satisfy \(0\le lo\le hi\le |a|\).
- Postcondition: returns an index \(i\) in the examined segment such that \(a[i]=x\), if a matching element exists; returns \(-1\) when no element equals \(x\) in the segment.

The specification must match the scope of the call. If a recursive function processes only a subsegment, the postcondition should speak about that subsegment, rather than automatically claiming anything about the entire array.

## 2. Mathematical induction and how it is used in programming

Mathematical induction proves a proposition \(P(n)\) for every integer \(n\) from a starting value \(n_0\).

### 2.1. Simple induction

A simple induction proof has two parts:

1. **Base case:** prove \(P(n_0)\) holds.
2. **Inductive step:** for an arbitrary \(k\ge n_0\), assume \(P(k)\) holds and prove \(P(k+1)\) holds.

Once both parts are proved, it follows that \(P(n)\) holds for all \(n\ge n_0\).

The assumption \(P(k)\) in the inductive step is called the **inductive hypothesis**. We are allowed to use it to prove the next case, but must not assume what needs to be proved for \(k+1\).

### 2.2. Strong induction

In strong induction, to prove \(P(n)\), we assume \(P(j)\) holds for all \(j\) satisfying \(n_0\le j<n\), and then prove \(P(n)\). The base case may require multiple cases, depending on how the algorithm reduces problem size.

Strong induction is useful when a recursive call can move from \(n\) to multiple smaller sizes, not necessarily just to \(n-1\). For example, a function may call with \(n-2\) and \(n-3\); to prove the result at \(n\), we need to know the corresponding smaller cases all hold.

Simple induction and strong induction have equivalent logical power over non-negative integers, yet different presentations can make a proof easier to read.

### 2.3. Choosing the inductive proposition

The proposition \(P(n)\) must describe precisely what we want to prove about a call of size \(n\). A proposition that is too weak may not suffice to deduce the postcondition in the combining step; a proposition that is too strong may be false even though the algorithm is correct.

For example, for a function summing the first \(n\) elements of an array, a suitable proposition is:

\[
P(n):\quad sum(a,n)=\sum_{i=0}^{n-1}a[i]
\]

This proposition speaks about the exact prefix of \(n\) elements. It allows using the result of the call with \(n-1\) to prove the result for \(n\).

## 3. Template for proving a recursive algorithm

For a recursive function receiving size parameter \(n\), a proof can be organized in the following sequence.

**Step 1 — State the specification.** State the precondition, postcondition, parameter value domains, and meaning of the returned result.

**Step 2 — Choose the inductive proposition.** Let \(P(n)\) be the statement that a call of size \(n\), when satisfying the precondition, returns a result satisfying the postcondition.

**Step 3 — Prove the base cases.** Check every branch that does not make a recursive call. Directly verify the returned result against the specification.

**Step 4 — State the inductive hypothesis.** Assume calls on appropriate smaller sizes are correct. If there is only a call on \(n-1\), simple induction usually suffices; if there are multiple smaller sizes, use strong induction.

**Step 5 — Check the recursive calls.** Prove that the arguments of each call satisfy the precondition and have size within the scope of the inductive hypothesis.

**Step 6 — Prove the combining step.** Use the correct results from the subcalls and the logic of the remaining code to deduce the postcondition for the current problem.

**Step 7 — Prove termination.** Choose a non-negative integer quantity, commonly called a variant function or measure, and prove that it strictly decreases in each recursive call. A strictly decreasing sequence of non-negative integers cannot continue infinitely.

The last two parts play different roles: the combining step proves the result is correct if the call terminates; the decreasing measure proves calls do not continue infinitely.

## 4. Partial correctness and total correctness

In program verification, two properties must be distinguished:

- **Partial correctness:** if the algorithm terminates on an input satisfying the precondition, the result satisfies the postcondition.
- **Total correctness:** the algorithm terminates on all inputs satisfying the precondition, and the result upon termination satisfies the postcondition.

Induction on input size is commonly used to prove partial correctness. For total correctness, a termination argument must be added, such as proving the recursive parameter decreases toward a base case.

A function can compute the right result whenever it returns yet still fail to be a totally correct algorithm if some input makes it recurse forever. Conversely, a function that always terminates yet returns a wrong result is also incorrect. Therefore, these two requirements must not be merged into a single check.

## 5. Example 1: Proving the factorial function

Consider the function:

~~~python
def giai_thua(n):
    if n == 0:
        return 1
    return n * giai_thua(n - 1)
~~~

### Specification

- Precondition: \(n\in\mathbb{N}\), i.e., \(n\ge 0\).
- Postcondition: the function returns \(n!\).
- Mathematical definition: \(0!=1\); for \(n>0\), \(n!=n(n-1)!\).

### Proof by induction

Let \(P(n)\): the call **giai_thua(n)** returns \(n!\).

**Base case \(n=0\).** When \(n=0\), the function enters the base branch and returns \(1\). By definition, \(0!=1\). Hence \(P(0)\) holds.

**Inductive step.** Assume \(P(k)\) holds for some integer \(k\ge0\), meaning the call **giai_thua(k)** returns \(k!\). Consider input \(k+1\). Since \(k+1>0\), the function returns:

\[
(k+1)\cdot giai\_thua(k)
=(k+1)\cdot k!
=(k+1)!
\]

The last equality holds by the definition of factorial. Hence \(P(k+1)\) holds.

By induction, the function returns \(n!\) for all \(n\ge0\), provided the call terminates.

### Proof of termination

Choose measure \(m(n)=n\). For \(n>0\), the next call receives \(n-1\), a non-negative integer smaller than \(n\). After finitely many decreases, the parameter reaches \(0\) and the function stops at the base branch. Therefore the function terminates on every input satisfying the precondition.

We have proved both the result and termination, so the function is totally correct under the stated specification.

### What happens if the input condition is missing?

If \(n<0\) is allowed, the call \(n-1\) keeps producing smaller negative values and never reaches \(0\). The termination argument no longer holds. This is why preconditions are not decorative: they define the input domain on which the proof is valid.

## 6. Example 2: Proving the array prefix sum function

Consider the function returning the sum of the first \(n\) elements in an array:

~~~python
def tong_tien_to(a, n):
    if n == 0:
        return 0
    return tong_tien_to(a, n - 1) + a[n - 1]
~~~

### Specification

- Precondition: \(a\) is a readable array; \(0\le n\le |a|\).
- Postcondition: the result equals the sum of elements at indices from \(0\) to \(n-1\).

\[
P(n):\quad tong\_tien\_to(a,n)
=\sum_{i=0}^{n-1}a[i]
\]

For \(n=0\), the empty sum is defined to equal \(0\).

### Proof

**Base case \(n=0\).** The function returns \(0\). The sum of an empty segment also equals \(0\), so \(P(0)\) holds.

**Inductive step.** Assume \(P(k)\) holds for \(0\le k<|a|\). Consider \(n=k+1\). Since \(n>0\), the function calls **tong_tien_to(a, k)** and adds \(a[k]\). By the inductive hypothesis:

\[
\begin{aligned}
tong\_tien\_to(a,k+1)
&=tong\_tien\_to(a,k)+a[k]\\
&=\sum_{i=0}^{k-1}a[i]+a[k]\\
&=\sum_{i=0}^{k}a[i]
\end{aligned}
\]

That is precisely the sum of the first \(k+1\) elements. Therefore \(P(k+1)\) holds.

**Termination.** The measure \(m(n)=n\) decreases from \(n\) to \(n-1\), always non-negative within the precondition domain. After finitely many calls, \(n=0\). Thus the function is totally correct.

This example also shows why index bounds must be checked: in the recursive branch, \(n>0\) and \(n\le |a|\), so \(0\le n-1<|a|\). Element \(a[n-1]\) is always within the array.

## 7. Example 3: Proving recursive binary search

Binary search exploits the sorted array property to eliminate half of the search interval after each step. To avoid confusion at the two ends of the interval, we represent the interval as half-open \([lo,hi)\): including index \(lo\), while excluding \(hi\).

~~~python
def tim_nhi_phan(a, x, lo, hi):
    if lo == hi:
        return -1

    mid = (lo + hi) // 2
    if a[mid] == x:
        return mid
    if a[mid] < x:
        return tim_nhi_phan(a, x, mid + 1, hi)
    return tim_nhi_phan(a, x, lo, mid)
~~~

### Specification

- Precondition: \(a\) is sorted in non-decreasing order; \(0\le lo\le hi\le |a|\).
- Postcondition: if the function returns \(r\ne-1\), then \(lo\le r<hi\) and \(a[r]=x\); if the function returns \(-1\), no index \(i\) in \([lo,hi)\) satisfies \(a[i]=x\).
- If multiple elements equal \(x\), any matching index in the interval is acceptable.

Let \(P(n)\) be the statement that the function returns a result satisfying the postcondition when the search interval has length \(n=hi-lo\), under the given precondition.

### Base case

When \(n=0\), we have \(lo=hi\), so the search interval is empty. No index in the interval has value \(x\). The function returns \(-1\), matching the postcondition. Hence \(P(0)\) holds.

### Inductive step

Assume \(P(j)\) holds for all lengths \(j<n\). Consider an interval of length \(n>0\). Then \(lo<hi\), so:

\[
lo\le mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor<hi
\]

The function can safely read \(a[mid]\) because the middle index lies within the valid interval.

There are three cases:

**Case 1: \(a[mid]=x\).** The function returns \(mid\). We already know \(lo\le mid<hi\) and \(a[mid]=x\), so the postcondition holds.

**Case 2: \(a[mid]<x\).** Because the array is non-decreasing, every index \(i\le mid\) has \(a[i]\le a[mid]<x\). Hence there can be no answer in the part from \(lo\) to \(mid\). If there is an element equal to \(x\) in the original interval, it must lie in \([mid+1,hi)\). The function recurses on this exact interval.

The length of the new interval is:

\[
hi-(mid+1)<hi-lo=n
\]

The new interval still lies inside the array and remains sorted in non-decreasing order. By the inductive hypothesis, the subcall returns a valid index if an answer exists in the new interval, and returns \(-1\) if not. Since the discarded part cannot contain \(x\), that result is also correct for the original interval.

**Case 3: \(a[mid]>x\).** Because the array is non-decreasing, every index \(i\ge mid\) has \(a[i]\ge a[mid]>x\). There can be no answer at or to the right of \(mid\). If there is an answer in the original interval, it must lie in \([lo,mid)\). The function recurses on this interval.

The length of the new interval is:

\[
mid-lo<hi-lo=n
\]

The new interval is still valid and sorted. By the inductive hypothesis, the subcall's result satisfies the postcondition for the new interval. Since the discarded part cannot contain \(x\), the result is also correct for the original interval.

The three cases cover all comparison possibilities between \(a[mid]\) and \(x\). Thus \(P(n)\) holds. By strong induction, the function returns the correct result for every valid interval.

### Proof of termination

Choose measure \(m=hi-lo\). When \(m=0\), the function stops. When \(m>0\), the next call receives a strictly shorter interval, as proved in both recursive cases. Length is always a non-negative integer, so it cannot decrease forever. The function terminates.

Therefore, recursive binary search is totally correct according to the specification. This proof also explains why the exact half-open interval must be used in both calls: changing an endpoint incorrectly can skip elements or produce a call with the same length, breaking correctness or the termination argument.

## 8. Strong induction for recursion with multiple subcalls

A function can make recursive calls on multiple smaller sizes. For example, Fibonacci numbers are defined as:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\quad(n\ge2)
\]

Corresponding function:

~~~python
def fibonacci(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

Let \(P(n)\): **fibonacci(n)** returns \(F(n)\).

- Base cases: for \(n=0\), the function returns \(0=F(0)\); for \(n=1\), the function returns \(1=F(1)\).
- Strong inductive hypothesis: assume \(P(j)\) holds for all \(0\le j<n\).
- Inductive step: for \(n\ge2\), both \(n-1\) and \(n-2\) are smaller than \(n\). By the hypothesis, the two calls return \(F(n-1)\) and \(F(n-2)\). The function adds them, yielding \(F(n)\) by definition.

To prove termination, use measure \(n\). When \(n\ge2\), both calls have arguments smaller than \(n\) and non-negative. Branches eventually reach \(0\) or \(1\), so the function terminates.

This is a proof of correctness, not a proof of good performance. The function above recomputes the same subproblems many times, so running time can grow very rapidly. Induction proves the returned result is the Fibonacci number; it does not by itself prove the algorithm has optimal time or memory. Performance can be improved by memoizing computed results or using a loop, yet that is a separate analysis question.

## 9. Induction on recursive data structures

Problem size is not always a simple integer like \(n\). When a recursive algorithm processes trees, linked lists, or nested expressions, we can use **structural induction**.

A binary tree is commonly defined recursively:

- An empty tree is a tree.
- A node together with a left subtree and a right subtree is a tree.

To prove a property \(P(T)\) for every binary tree:

1. Prove \(P(T)\) holds for the empty tree.
2. Assume \(P(L)\) and \(P(R)\) hold for the left and right subtrees.
3. Prove \(P(T)\) holds when forming a new tree with a root and subtrees \(L,R\).

For example, a node-counting function can be defined as:

~~~python
def dem_nut(root):
    if root is None:
        return 0
    return 1 + dem_nut(root.left) + dem_nut(root.right)
~~~

The proposition to prove is that the function returns the number of nodes in the tree. For an empty tree, the function returns \(0\), matching the node count. For a non-empty tree, assume the two calls on the subtrees return their exact respective node counts. The current tree has one root node, so the total node count equals \(1\) plus the left subtree count and the right subtree count. The function returns that exact value.

To prove termination, use the number of nodes in the tree as the measure. Each subtree has fewer nodes than the original non-empty tree. Because node count is a non-negative integer, calls eventually reach empty trees.

Structural induction is appropriate when data shape is defined by recursive construction rules. It avoids forcing a complex structure into a single parameter that does not directly reflect how the problem is broken down.

## 10. Proving correctness of recursive helper functions

An algorithm may consist of a main function and one or more helper functions. In that case, prove the contract of the helper function first, then use that contract in the proof of the main function.

For example, a sorting function may call a function that merges two sorted segments. The proof can be split into:

- Prove that the merge function takes two sorted sequences and produces a sorted sequence containing the exact elements of both sequences.
- Prove that the two recursive calls properly sort the two halves of the input.
- Use correctness of the merge function to deduce that the current segment is sorted and preserves the element multiset.
- Prove that the sizes of the halves are smaller than the original segment and base cases handle segments of at most one element.

This decomposition clarifies the boundaries between proofs. One should not write “the merge function works correctly” if its correctness has not been established or stated as a justified assumption.

If two functions call each other mutually, it may be necessary to prove a group of propositions simultaneously. Then, the corresponding contracts must be stated clearly and each call must be proved to rely only on properties validly assumed in the joint inductive argument.

## 11. Variant functions and relation to recurrence relations

In algorithm analysis, recurrence relations usually describe time or operation counts, such as:

\[
T(n)=T(n-1)+O(1)
\]

or:

\[
T(n)=2T(n/2)+O(n)
\]

This is a cost model. It does not replace a correctness proof. An algorithm can have a clean time recurrence while computing wrong results; a correct algorithm can be very slow.

To prove termination, we usually use a **variant function** \(m(x)\) on state \(x\), satisfying:

1. \(m(x)\) is a non-negative integer for every valid state.
2. On each recursive call, the \(m\) value of the new state is strictly smaller than the current value.
3. When the state reaches a base value, the algorithm makes no further recursive calls.

Examples:

| Algorithm | Possible measure | Why does it decrease? |
|---|---|---|
| Recursive factorial | \(n\) | New call uses \(n-1\) |
| Array prefix sum | \(n\) | New call processes one fewer element |
| Binary search | \(hi-lo\) | Each call keeps a smaller half of the segment |
| Tree node count | Number of nodes in subtree | Each subtree is smaller than the current tree |
| Recursive Fibonacci | \(n\) | Calls use \(n-1\) and \(n-2\) |

It is not mandatory to pick the exact data size as the measure. What is required is that the measure has a lower bound, strictly decreases at each recursive step, and cannot decrease infinitely.

## 12. Common mistakes when writing proofs

| Mistake | Why it is invalid | How to fix |
|---|---|---|
| Testing only a few small inputs | Trial runs do not prove all inputs | Use a base case and inductive step for general size |
| Using what is to be proved as the hypothesis | Circular reasoning, no valid deduction step | Only assume smaller cases according to the inductive hypothesis |
| Forgetting to check preconditions of subcalls | Subcalls might receive data outside the specification domain | Prove all recursive arguments remain valid |
| Proving only the result, omitting termination | Function may recurse infinitely | Add a strictly decreasing non-negative integer measure |
| Proving only termination | Function may stop yet return a wrong result | Prove the postcondition in base and inductive steps |
| Skipping a conditional branch | One execution path can fail undetected | List all cases exhaustively and prove each one |
| Choosing a proposition that is too weak | Hypothesis is insufficient to deduce the postcondition in the combining step | Add necessary information to the inductive proposition |
| Confusing total calls with recursion depth | Two quantities describe different aspects | Analyze the call tree and active call stack separately |
| Confusing correctness proof with speed proof | Correctness tells nothing about running cost | After proving correctness, analyze time and space separately |

A common mistake in binary search is failing to clarify whether the interval is closed or half-open. If the interval is defined as \([lo,hi)\), the left and right branches must produce corresponding subintervals without skipping elements or looping infinitely. Writing out boundary invariants clearly helps avoid off-by-one errors.

## 13. Template for presenting a complete proof

When writing solutions or technical documents, the following structure can be used:

**Theorem.** State precisely which specification the function or algorithm satisfies and on which input domain.

**Inductive proposition.** Define \(P(n)\), or \(P(T)\) if using structural induction.

**Base cases.** List each base case, the algorithm's output, and compare against the specification.

**Inductive hypothesis.** State clearly which smaller cases are assumed to hold.

**Inductive step.** Analyze each branch of the algorithm. For each subcall, check the precondition, apply the inductive hypothesis, and deduce the postcondition for the current call.

**Termination.** Choose a measure, prove non-negativity and strict decrease, and identify the stopping case.

**Conclusion.** Combine partial correctness with termination to conclude total correctness.

When a function has multiple parameters, the inductive proposition can be stated in terms of an aggregate quantity such as interval length, tree node count, or total size of data parts. Ensure every subcall decreases that quantity. If one parameter decreases while another increases, one cannot look only at the first parameter and conclude.

## 14. Self-check exercises

### Exercise 1 — Choosing an inductive proposition

A function takes array \(a\) and number \(n\), returning the maximum element among the first \(n\) elements. When \(n>1\), the function calls itself on \(n-1\) elements and compares the result with \(a[n-1]\). Write a suitable inductive proposition.

**Suggested answer:** \(P(n)\): for \(1\le n\le |a|\), the function returns a value equal to the largest element in the set \(\{a[0],\ldots,a[n-1]\}\). There must be a base case \(n=1\), returning \(a[0]\). In the inductive step, take the larger value between the maximum of the first \(n-1\) elements and the \(n\)-th element.

### Exercise 2 — Finding flaws in a proof

Someone writes: “For \(n=0\), the function returns the right value. Assume the function is correct for \(n\), so the function is correct for \(n+1\) because the program makes a recursive call.” What is missing from this proof?

**Suggested answer:** Saying “because the program makes a recursive call” does not prove the result. One must show the call's argument is a valid smaller case, apply the inductive hypothesis to the subcall's result, and prove that the calculation or combining step produces the right postcondition at \(n+1\). Termination must also be proved.

### Exercise 3 — Choosing a measure

A function processes a binary tree by recursing on the left subtree and right subtree. State a measure proving termination.

**Suggested answer:** Choose the number of nodes in the current tree. For a non-empty tree, each subtree has fewer nodes than the original tree. Node count is a non-negative integer and the empty tree is the base case.

### Exercise 4 — Strong induction

A function computes \(G(n)\) with two base cases \(G(0)\), \(G(1)\), and when \(n\ge2\) calls \(G(n-1)\) and \(G(n-2)\). Which inductive hypothesis should be used?

**Suggested answer:** Strong induction is convenient: assume \(G(j)\) is correct for all \(0\le j<n\), then use the two cases \(n-1\) and \(n-2\) to prove case \(n\).

### Exercise 5 — Correctness and performance

A recursive Fibonacci function does not store intermediate results. What does the inductive proof tell us and what does it not tell us?

**Suggested answer:** The inductive proof confirms that the function returns the right Fibonacci number by definition. It does not by itself tell whether running time or memory is optimal. To evaluate performance, one must separately analyze the number of calls, time recurrence, and stack depth.

## 15. Conclusion

Induction turns the recursive structure of a program into a verifiable argument: base cases hold, smaller calls satisfy the specification, and the combining step brings the result in line with the current problem's requirements. Simple induction fits when size decreases by one unit; strong induction is convenient when there are multiple calls on smaller sizes; structural induction fits trees and recursively constructed data.

To prove a recursive algorithm totally correct, two separate results are needed: partial correctness and termination. An inductive proposition proves the result, while a strictly decreasing non-negative integer measure proves calls cannot continue indefinitely. Only after establishing correctness do we have a reliable basis for analyzing the algorithm's time, memory, and scalability.
