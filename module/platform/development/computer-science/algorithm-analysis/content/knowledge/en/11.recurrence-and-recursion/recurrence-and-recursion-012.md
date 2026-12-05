# Verifying progress and termination before analyzing running time

To analyze the running time of an algorithm, we must first determine whether the algorithm terminates. A loop may execute infinitely many times; a recursive function may keep calling itself without ever reaching a base case. In those situations, solving a finite-time recurrence formula has no meaning for the run under consideration.

Proving termination begins with identifying a quantity that reflects state progress. That quantity must lie in an ordered domain that cannot decrease infinitely, and must strictly decrease after every non-terminating step. For loops, this quantity is commonly called a loop variant; for recursion, it is often a ranking function of the call. Only once termination is proved do we have a basis to count steps, set up a time recurrence, and solve the recurrence.

This lesson belongs to the **Recursion and Recurrences** chapter of the course on analyzing algorithm correctness, time, and space. The course uses asymptotic notation, loop analysis, recurrence relations, amortization, and probability to evaluate time and space by input scale. This lesson focuses on the prerequisite condition: verifying that an algorithm makes progress and terminates on its stated input domain. After this lesson, learners will be able to:

- Distinguish partial correctness from total correctness.
- Construct a loop variant or a ranking function for a recursive algorithm.
- Use well-founded order on natural numbers and lexicographical order to prove no infinite sequence of steps can exist.
- Check base cases, input domains, and progress conditions of recursive calls.
- Prove termination of loops and algorithms such as binary search and Euclid's algorithm.
- Recognize algorithms that do not terminate or terminate only under certain assumptions.
- Explain why termination must be proved before setting up and solving a time recurrence.

## 1. Termination is part of correctness

An algorithm specification typically has:

- **Precondition:** condition that must hold before the algorithm runs.
- **Postcondition:** condition that must hold when the algorithm finishes.

A program may guarantee that if it finishes then the result is correct, yet still run forever on some inputs. This is the difference between two concepts:

**Partial correctness:** if the program terminates on an input satisfying the precondition, the returned result satisfies the postcondition.

**Total correctness:** the program terminates on every input satisfying the precondition and the returned result satisfies the postcondition.

Termination is a mandatory component of total correctness. For example, a function may return the right value in the base case, yet if it never reaches the base case then that does not help guarantee the algorithm is correct on the initial input.

### 1.1. Example: a loop that may not terminate

~~~text
i = 0
while i < n:
    process(i)
    i = i - 1
~~~

If \(n>0\), variable \(i\) starts at 0 and decreases. The condition \(i<n\) remains true after every iteration, so the loop never terminates in the unbounded integer model.

Conversely, if updated by \(i=i+1\), the loop will terminate for \(n\geq0\), because after \(n\) iterations we have \(i=n\) and the condition \(i<n\) is false.

Looking solely at the loop body or the number of operations in one iteration is not enough to conclude running time. One must prove that the stopping condition will eventually be satisfied.

## 2. Loop variants and ranking functions

A common way to prove termination is finding a function mapping the current state into a well-ordered set. Such a function is called a **ranking function** or, in loop analysis, a **loop variant**.

A simple variant has the form:

\[
V:\text{States}\rightarrow\mathbb{N}
\]

with \(\mathbb{N}=\{0,1,2,\ldots\}\). We must prove:

1. The initial value \(V(s_0)\) is finite.
2. At every state where the loop or recursion continues, \(V(s)\geq0\).
3. After each non-terminating step, the new value decreases strictly:

\[
V(s_{i+1})<V(s_i)
\]

There is no infinite strictly decreasing sequence of non-negative integers. Each step decreases by at least 1, so if the initial value is \(v_0\), the number of non-terminating steps does not exceed \(v_0\). Hence the algorithm must terminate.

This is a proof by **well-founded order**. The crucial property is not merely that a variable “looks like it is shrinking,” but that it cannot decrease infinitely within the chosen value domain.

### 2.1. Why decreasing alone is insufficient?

Consider the sequence:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

This sequence strictly decreases yet never reaches 0 in finitely many steps. Therefore, if a variant is allowed to take non-negative real values, strict decrease alone is insufficient to prove termination.

One fix is using a non-negative integer variant, or proving each step decreases by at least a fixed positive amount. With real numbers, a sequence can decrease infinitely many times while remaining bounded below.

For example, if a loop updates \(x\leftarrow x/2\) on real numbers and continues while \(x>0\), mathematically \(x\) never equals 0 after finitely many divisions. In floating-point computers, the value may underflow to 0 or a subnormal number, yet that is number-representation-dependent behavior and does not replace a proof in the mathematical model.

## 3. Choosing a well-ordered domain

Natural numbers are the simplest domain for building a variant, yet not every algorithm has a single variable that obviously decreases. Other well-ordered sets can be used.

A well-ordered set is an ordered set in which every non-empty subset has a least element. Going downward in that order, there exists no infinite strictly decreasing chain.

Common choices:

- A natural number representing the number of unprocessed elements.
- A non-negative integer representing distance to the target.
- A tuple of multiple natural numbers, compared in lexicographical order.
- A finite structure whose size or complexity decreases after each step.

In multi-phase problems, a single variant may not decrease at every step. For instance, an outer loop decreases variable \(i\), yet each time the inner loop starts it resets \(j\) to a large value. Then a tuple ordered lexicographically can be used.

### 3.1. Lexicographical order

For two pairs of natural numbers \((a,b)\) and \((c,d)\), we say:

\[
(a,b)<_{\mathrm{lex}}(c,d)
\]

if \(a<c\), or \(a=c\) and \(b<d\).

In other words, compare the first component first. Only when the two first components are equal do we compare the second component.

Lexicographical order on a finite tuple of natural numbers is a well-order. Thus, if each step strictly decreases the tuple in this order and every component remains a natural number, no infinite sequence of steps can occur.

## 4. Proving termination of a countdown loop

Consider:

~~~text
Countdown(n):
    i = n
    while i > 0:
        process(i)
        i = i - 1
~~~

Suppose the precondition is \(n\in\mathbb{N}\). Choose the variant:

\[
V(i)=i
\]

While the loop continues, the condition \(i>0\) ensures \(V(i)\) is a positive integer. After each iteration:

\[
V(i-1)=i-1<V(i)
\]

The variant's value remains non-negative. Hence the loop must terminate. There are exactly \(n\) iterations if the loop body does not modify \(i\) in any other way.

### 4.1. From termination proof to time bound

Because each iteration decreases \(i\) by exactly 1, starting at \(n\) and stopping at 0, the exact number of iterations is \(n\). If work per iteration is \(O(1)\), total running time is:

\[
T(n)=\Theta(n)
\]

Here, the termination proof and time analysis use the same variant. The termination proof shows the number of iterations is finite; the specific rate of decrease gives the bound on iteration count.

If the variant is only proved to decrease strictly without a minimum per-step unit reduction, we can conclude termination in the natural numbers yet may not obtain the desired time bound in terms of input size. To analyze time, one must quantify the step count or build an upper bound on the number of reductions.

## 5. Nested loops with a lexicographical variant

Consider an outer loop counting down from \(n\) to 1; for each value of \(i\), an inner loop counts down from \(m\) to 1:

~~~text
i = n
j = m
while i > 0:
    if j > 0:
        process(i, j)
        j = j - 1
    else:
        i = i - 1
        j = m
~~~

Variable \(j\) can increase from 0 back to \(m\), so \(j\) cannot serve as a single variant decreasing at every step. Variable \(i\) stays constant inside the inner loop, yet decreases when the inner loop finishes.

Choose the variant tuple:

\[
V(i,j)=(i,j)
\]

and compare in lexicographical order.

- If \(j>0\), the next step keeps \(i\) unchanged and decreases \(j\) by one unit. The new pair is smaller in the second component.
- If \(j=0\), the next step decreases \(i\) by one unit. Even though \(j\) is reset to \(m\), the first component has decreased, so the new pair is still smaller in lexicographical order.

While the loop continues, both \(i\) and \(j\) are non-negative integers. Since the pair \((i,j)\) strictly decreases under a well-order, the loop terminates.

If \(m,n\) are non-negative integers and each pair \((i,j)\) with \(1\leq i\leq n\), \(1\leq j\leq m\) is processed once, the number of calls to process is \(nm\). Additionally, the loop performs one iteration each time it detects \(j=0\) to decrement \(i\) and reset \(j\), so the total number of body checks is \(n(m+1)\). Therefore, with constant cost per iteration:

\[
T(n,m)=\Theta(n(m+1))
\]

When \(m\geq1\), the expression above is equivalent to \(\Theta(nm)\); if \(m=0\), the loop still needs \(\Theta(n)\) control iterations to decrement \(i\). This example shows that a lexicographical variant both proves termination and reveals the iteration structure of nested loops.

## 6. Proving recursion reaches a base case

For a recursive function, two things must be checked:

1. The base case exists and is handled properly.
2. Every recursive call from a valid input moves closer to a base case according to a well-ordered variant.

Consider the factorial function:

~~~text
Factorial(n):
    if n == 0:
        return 1
    return n * Factorial(n - 1)
~~~

The precondition is \(n\in\mathbb{N}\). Choose variant \(V(n)=n\). If \(n>0\), the child call receives \(n-1\), a natural number smaller than \(n\). Therefore, after finitely many calls, the argument reaches 0 and the function terminates.

The input domain condition is crucial. If \(n<0\) were allowed, the call \(n-1\) would continue decreasing and never reach 0. The function does not terminate on negative integers. A proof is valid only when the precondition is stated clearly.

### 6.1. Proof by induction on the variant

An equivalent presentation is induction on \(n\):

- **Base case:** for \(n=0\), the function returns immediately.
- **Inductive step:** assume the call with \(n-1\) terminates. For \(n>0\), the call at \(n\) invokes the function with \(n-1\), so the child call terminates by the inductive hypothesis; then the parent call performs the multiplication and returns.

This is strong induction on a decreasing quantity. When subproblems can have various sizes, assume termination for all smaller sizes rather than only the immediate predecessor.

## 7. Example: binary search

Binary search maintains an index range that may contain the target value:

~~~text
BinarySearch(A, target):
    lo = 0
    hi = length(A) - 1
    while lo <= hi:
        mid = lo + floor((hi - lo) / 2)
        if A[mid] == target:
            return mid
        if A[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return NOT_FOUND
~~~

Choose the variant to be the number of elements in the search range:

\[
V=\max(0,hi-lo+1)
\]

While the loop continues, \(lo\leq hi\), so \(V=hi-lo+1\) is a positive integer. If the middle element is not the answer:

- If \(A[mid]<target\), update \(lo=mid+1\), eliminating \(mid\) and all positions to the left.
- If \(A[mid]>target\), update \(hi=mid-1\), eliminating \(mid\) and all positions to the right.

In both cases, the new range has fewer elements than the old range. Because \(V\) is a non-negative integer and strictly decreases, the loop terminates.

In fact, after each unsuccessful comparison, the remaining segment size does not exceed half of the old size, ignoring rounding. Hence the iteration count is \(O(\log n)\). There exist inputs that require continuing to halve until the range is empty or has one element left, so the worst-case bound is \(\Theta(\log n)\).

The termination proof relies on the segment strictly shrinking. The logarithmic bound proof is stronger because it shows the segment shrinks by a specific ratio.

## 8. Example: Euclid's algorithm

Euclid's algorithm computes the greatest common divisor:

~~~text
GCD(a, b):
    if b == 0:
        return a
    return GCD(b, a mod b)
~~~

Suppose the precondition is that \(a,b\) are non-negative integers. If \(b=0\), the algorithm terminates. If \(b>0\), integer division with remainder gives:

\[
0\leq a\bmod b<b
\]

The next call is \(GCD(b,r)\), where \(r=a\bmod b\). Choose the variant to be the second argument:

\[
V(a,b)=b
\]

At every non-terminating call, \(b>0\) and the new second argument \(r\) is a non-negative integer smaller than \(b\). Thus the variant strictly decreases and the algorithm must terminate.

To analyze running time, a quantitative argument on step count is also needed. For \(a,b>0\), a tighter result shows the worst-case number of divisions is \(O(\log\min(a,b))\). If \(b=0\), the algorithm stops immediately; if \(a=0\) and \(b>0\), the algorithm makes one more call with second argument 0 and then stops. Therefore cases with at least one argument equal to 0 all take constant time. The termination proof guarantees only finitely many steps; by itself it does not prove the logarithmic bound.

If \(a=b=0\), the first call has \(b=0\) and the function returns 0 per the pseudocode. However, the mathematical meaning of \(\gcd(0,0)\) depends on convention. The specification should state clearly whether this pair is allowed and how the return value is defined.

## 9. Multi-branch recursion: every child call must make progress

A call can create multiple subproblems. The termination proof must apply to every branch called, not just one convenient branch.

Example:

~~~text
Solve(n):
    if n <= 1:
        return
    Solve(n - 1)
    Solve(n - 2)
~~~

With precondition \(n\in\mathbb{N}\), every child call created when \(n>1\) has an argument smaller than \(n\) and still non-negative. Using variant \(V(n)=n\), both branches decrease. The tree can branch heavily, yet every path has finite depth at most \(n\), so the call tree is finite.

If a branch calls again with the same size or a larger size, the chosen variant may fail to prove termination. That does not automatically prove the algorithm does not terminate; another variant might need to be found. Yet if a valid execution path repeats infinitely, the algorithm does not terminate on the input producing that path.

For a tree with finite branching at every node and depth bounded by a finite number, the total number of nodes is also finite. This is the basis for deducing from a variant decreasing in the natural numbers that the entire recursive process is finite, provided each call creates finitely many child calls.

## 10. Mutual recursion and multiple state types

Two functions can call each other:

~~~text
Even(n):
    if n == 0:
        return true
    return Odd(n - 1)

Odd(n):
    if n == 0:
        return false
    return Even(n - 1)
~~~

Looking solely at function names is not enough to prove termination. Consider the state consisting of both function name and argument. Choose variant \(V(n)=n\), regardless of whether currently in Even or Odd. Each call switches to the other function while decreasing the argument by one unit. For \(n\in\mathbb{N}\), the process reaches the base case after exactly \(n\) call transitions.

In more complex mutually recursive systems, one may need a variant combining function type and data. For example, a tuple \((p,n)\) can be compared lexicographically: moving to a phase of lower priority order, or staying in the same phase and reducing size. The goal is ensuring every edge in the call graph decreases the same well-order.

## 11. When a variant does not decrease at every step

Not every state variable decreases on each operation. An algorithm may increase one quantity while decreasing another. Then, choose a variant that reflects overall progress.

For example, an algorithm processes elements in two phases:

- Phase 1 inserts elements into a queue.
- Phase 2 removes elements and processes them.

The number of elements in the queue may increase in the early phase and then decrease in the later phase. Using queue size alone as a variant may fail to prove termination. One can use a tuple of the number of ungenerated elements and the number of waiting elements, if each step decreases this tuple under an appropriate lexicographical order.

Another approach is building a variant from the remaining work in the whole system, including both queued work and ungenerated work. The variant must be defined so that every state transition strictly decreases it.

Do not arbitrarily add arbitrary quantities. Prove that the chosen formula is always non-negative and genuinely decreases at every non-terminating step.

## 12. Distinguishing termination proofs from time-bound proofs

Termination proofs and time analysis are related yet answer two different questions.

**Termination proof:** does there exist a finite number of steps after which the algorithm stops?

**Time analysis:** how does step count or total cost grow with input size?

For example, if a loop decreases a positive integer \(x\) by some function and we prove \(x\) strictly decreases, we know the loop terminates. Yet to get a time bound, we need to know the amount of decrease:

- If \(x\leftarrow x-1\), step count can be \(\Theta(x_0)\).
- If \(x\leftarrow\lfloor x/2\rfloor\), step count is \(\Theta(\log x_0)\).
- If each step subtracts a data-dependent number, step count must be analyzed from that rule.

A variant can prove termination yet yield a very loose upper bound. For instance, if each step decreases by at least 1 from an initial value \(n^3\), we get bound \(O(n^3)\), even when the algorithm actually shrinks much faster. Tight bounds require more accurate modeling.

## 13. Why check termination before solving a recurrence?

A time recurrence formula is usually written:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+g(n)
\]

where \(n_i\) are subproblem sizes and \(g(n)\) is cost outside child calls. This formula assumes:

1. Every child call is well-defined and has a valid size.
2. All child calls terminate.
3. The number of child calls at a node is finite.
4. Local cost \(g(n)\) is finite.
5. Decomposition eventually reaches base cases.

If a call never reaches a base case, its total time is not an ordinary finite solution of the recurrence. If a call creates infinitely many child calls, summing finitely many terms also fails to describe the process.

### 13.1. Example of a recurrence without progress

~~~text
Bad(n):
    if n == 0:
        return
    Bad(n)
~~~

For \(n\neq0\), the function calls itself with the same argument. There is no size reduction and no path to the base case. A formal equation like \(T(n)=T(n)+O(1)\) has no finite running-time solution matching this execution.

### 13.2. Recurrence with progress

~~~text
Good(n):
    if n <= 1:
        return
    Good(floor(n / 2))
~~~

For \(n\in\mathbb{N}\), the argument decreases to 1 after \(O(\log n)\) calls. When each call does constant work:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
\]

Solving the recurrence gives:

\[
T(n)=\Theta(\log n)
\]

Here, the shrinking argument proves termination; the halving rule quantifies the number of levels; constant cost per level gives the time bound.

## 14. Strong induction and well-ordering in recursion proofs

When proving a recursive function terminates and returns the correct result, strong induction on the variant can be used:

1. Determine the domain of the variant, usually natural numbers.
2. Prove base cases terminate and satisfy the postcondition.
3. Consider a state with variant \(v>v_{\min}\).
4. Prove all child calls have variants strictly smaller than \(v\).
5. Use the strong inductive hypothesis to conclude all child calls terminate and are correct.
6. Prove the combining part of the current call produces a result satisfying the postcondition.

Strong induction is suited when child calls can drop by multiple levels, such as from \(n\) to \(\lfloor n/2\rfloor\), or create multiple different child sizes. Calls do not need to drop by exactly one unit; they just all need to be smaller in the well-order.

With a lexicographical order, the inductive step is interpreted under that order. If pair \((a,b)\) decreases because \(a\) is smaller, we do not need to require component \(b\) to also decrease.

## 15. Termination in machine arithmetic models

The proofs above typically assume integers of unlimited precision. Real computers use number types with finite range, so operations can overflow or wrap around.

Example:

~~~text
i = 0
while i <= LIMIT:
    process(i)
    i = i + 1
~~~

If the number type is bounded and incrementing at the maximum value wraps to a negative number, the condition can remain true and the loop fails to terminate as the mathematical integer model predicted.

Similarly, computing a midpoint, adding sizes, or updating indices can overflow before the variant decreases as proved. When implementing, one must:

- Choose a number type with sufficient range for all valid states.
- Avoid operations that can overflow before checking conditions.
- Use safe update formulas, such as computing midpoint via \(lo+\lfloor(hi-lo)/2\rfloor\) when the value range and subtraction are controlled.
- Handle negative values, maximum values, and inputs outside the precondition domain.

A mathematical proof and an executing program correspond only when the program's operations obey the model used in the proof.

## 16. Common mistakes when proving termination

- **Saying only that a variable “moves toward 0”.** One must specify a well-ordered domain and strict decrease.
- **Using non-negative real numbers as a variant without a fixed reduction lower bound.** A real sequence can decrease infinitely many times without reaching the stopping threshold.
- **Forgetting preconditions.** Factorial reducing \(n\) only hits base case 0 on \(n\in\mathbb{N}\), not all integers.
- **Checking one recursive branch while skipping another.** Every generated child call must make progress.
- **Using a variable that changes in both directions.** One variable can increase while the loop still progresses; choose an appropriate combined variant.
- **Confusing termination with speed.** Stopping after finitely many steps does not mean step count is polynomial or small.
- **Solving a recurrence before verifying base cases.** A time recurrence needs a valid size domain and stopping point.
- **Ignoring integer overflow.** A variant may decrease in mathematical arithmetic yet fail to decrease in machine number types.
- **Inferring a tight bound from a loose variant.** A variant gives a bound on step count, yet may not reflect the actual iteration count.

## 17. Procedure for verifying progress and termination

Before analyzing the running time of a loop or recursive algorithm, follow this procedure:

1. **State the input domain:** types and bounds of parameters, including edge cases.
2. **Identify state:** which variables change across each step or call.
3. **Identify termination conditions:** base cases, false loop condition, or return conditions.
4. **Choose a variant:** a natural number or well-ordered tuple reflecting remaining work.
5. **Prove non-negativity:** the variant is valid in every continuing state.
6. **Prove strict decrease:** every step or child call makes the variant strictly smaller.
7. **Conclude termination:** use the well-ordering property to rule out infinite step sequences.
8. **Quantify the decrease:** find a step-count bound, such as reducing by 1 or halving.
9. **Set up the time recurrence:** only after verifying child calls terminate and base cases are valid.
10. **Check the machine model:** ensure overflow, division, and data types do not break the argument.

If a variant has not yet been found, do not assume the algorithm does not terminate. One may need to understand the state structure better, find a lexicographical order, or prove another invariant. Yet until a valid proof is given, termination remains unestablished.

## 18. Practice exercises

**Exercise 1.** Consider the loop:

~~~text
x = n
while x > 0:
    x = x - 3
~~~

With precondition \(n\in\mathbb{N}\), choose a variant and prove the loop terminates. What is the order of the maximum iteration count?

**Answer hint:** Choose \(V(x)=x\). While the loop continues, \(x>0\); after each iteration, \(x\) decreases by 3. If \(x\) becomes negative then the condition is false. Iteration count is \(\lceil n/3\rceil\) when \(n>0\), so running time is \(\Theta(n)\) if each iteration has constant cost.

**Exercise 2.** A recursive function calls itself with \(n-2\) until \(n\leq0\). On input domain \(n\in\mathbb{N}\), prove termination and estimate depth.

**Answer hint:** Choose \(V(n)=n\). When \(n>0\), the new argument \(n-2<n\) and remains an integer; if negative, the condition \(n\leq0\) terminates. Each call decreases by 2, so depth is \(\Theta(n)\) as \(n\) grows.

**Exercise 3.** In a loop with state \((i,j)\), if \(j>0\) then decrement \(j\); if \(j=0\) then decrement \(i\) and reset \(j=m\). Why is \(j\) not a suitable variant, whereas the pair \((i,j)\) under lexicographical order is?

**Answer hint:** \(j\) can increase from 0 to \(m\), so it does not decrease at every step. Under lexicographical order, if \(j>0\), the first component stays the same and the second component decreases; if \(j=0\), the first component \(i\) decreases so the new pair is smaller regardless of resetting \(j\). Both components remain natural numbers.

**Exercise 4.** A recursive algorithm has an expected time recurrence \(T(n)=2T(n-1)+O(1)\), yet one child call receives \(n\) again instead of \(n-1\). Why can standard recurrence solving not be applied directly to conclude finite time?

**Answer hint:** The branch calling size \(n\) makes no progress and can create an infinite call chain before other branches execute. Every child call must be proved to decrease in a well-order and reach a base case. Otherwise, the recurrence does not describe a finite call tree and finite running time cannot be deduced by solving the recurrence normally.

## Conclusion

Proving progress and termination must precede analyzing the running time of a loop or recursion. A valid variant lies in a well-ordered domain and strictly decreases after every non-terminating step, thereby ruling out infinite execution chains. For recursive algorithms, every child call must progress toward a base case; for loops, the variant must reflect remaining work even when some state variables increase again. Only after proving termination do we quantify the decrease, set up the recurrence, and solve for time bounds. This approach ensures the complexity formula under analysis genuinely describes a finite computation on the specified input domain.
