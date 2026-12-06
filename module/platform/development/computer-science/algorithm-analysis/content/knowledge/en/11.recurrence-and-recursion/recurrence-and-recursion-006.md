# Recurrences for worst-case branches versus conditionally chosen branches

## Recurrences for worst-case branches versus conditionally chosen branches

When a recursive algorithm encounters a conditional, the program may invoke only one of several possible recursive calls. For instance, binary search compares the search key with the middle element and then proceeds only to the left half or the right half. The actual path is determined by the input data. To analyze the worst case, we must find the input that causes the chosen path to have the largest total cost.

This is the difference between **the recurrence for a specific execution** and **the recurrence describing the worst case**. A single execution follows only the branch selected by the condition. The worst-case recurrence takes the maximum over branches that can genuinely occur on valid inputs. If an algorithm executes multiple recursive calls in the same run, the costs of those calls usually must be added; do not confuse this addition with taking the maximum across mutually exclusive branches.

This lesson belongs to the **Recursion and Recurrences** chapter of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies algorithm correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners can:

- Write a recurrence for an execution path selected by a condition.
- Construct a worst-case recurrence by taking the maximum over feasible branches.
- Distinguish mutually exclusive branches from multiple recursive calls executed in the same run.
- Identify initial conditions, non-recursive call costs, and input domains of a recurrence.
- Analyze recurrences with differing subproblem sizes.
- Explain why the largest branch is not always feasible or repeatable.
- Apply the model to binary search, search trees, and Quicksort.
- Distinguish worst-case bounds from expected time when the chosen branch depends on data or randomness.

## 1. From execution path to recurrence relation

A recurrence relation describes the cost of a problem of size n in terms of the costs of one or more smaller problems. A general form can be written as:

\[
T(n)=\text{non-recursive call cost}
+\text{child call costs}
\]

To set up the recurrence properly, four questions must be answered:

1. What state is passed to the next call?
2. What is the size of the subproblem?
3. How many child calls are actually executed in one run?
4. Besides child calls, how much work does the program perform?

For example, a function that reduces n by 1 in each call:

    function descend(n):
        if n <= 0:
            return
        do_constant_work()
        descend(n - 1)

If each call outside the base case takes a constant amount of work, we have:

\[
T(n)=T(n-1)+\Theta(1),\quad n>0
\]

with:

\[
T(0)=\Theta(1)
\]

Unrolling:

\[
T(n)=T(n-1)+c
\]

\[
=T(n-2)+2c
\]

\[
=\cdots=T(0)+nc
\]

Hence:

\[
T(n)=\Theta(n)
\]

The recurrence reflects a single recursive path: each call creates exactly one subsequent call.

### 1.1. State may require more information than n

Size n does not always describe the full state. A function may depend on an array segment, current position, remaining element count, operation budget, or a data property.

We can write:

\[
T(n,x)
\]

where n is the size and x is additional state. If the branch condition depends on x, two inputs of the same size n can still choose different child calls.

Example:

    function search(A, low, high, target):
        if low > high:
            return not_found

        mid = floor((low + high) / 2)

        if A[mid] == target:
            return mid
        if target < A[mid]:
            return search(A, low, mid - 1, target)
        else:
            return search(A, mid + 1, high, target)

Two inputs with the same search segment length can go left or right. The new segment size is roughly half, yet the concrete state and comparison outcome determine the branch.

When only complexity in terms of n is needed, we usually eliminate state details by finding the maximum bound over all valid states of size n.

## 2. Recurrence for a conditionally chosen branch

Consider a function with two branches, each executing exactly one recursive call:

    function solve(state):
        if base_case(state):
            return answer

        if condition(state):
            do_A()
            return solve(next_A(state))
        else:
            do_B()
            return solve(next_B(state))

For a concrete state x, only one of the two branches is executed. The cost of that run has the form:

\[
T(x)=
\begin{cases}
c_A(x)+T(x_A),&\text{if condition}(x)\text{ is true}\\
c_B(x)+T(x_B),&\text{if condition}(x)\text{ is false}
\end{cases}
\]

where x_A and x_B are the states passed to the next call. This describes the actual execution path, not yet the worst-case recurrence by size.

### 2.1. Conditions decide which branch runs

If the condition depends on data, one cannot assume the program gets to pick the most expensive branch on every run. For a fixed input, the condition's value is determined by the state and only one branch is executed.

Example:

    if target < A[mid]:
        search_left()
    else:
        search_right()

If target is less than A[mid], the program goes left. Otherwise, the program goes right. We do not add the costs of search_left and search_right in a single run.

To find the worst case, we ask: among all valid inputs of size n, which input produces the execution path with the highest cost?

### 2.2. Defining the worst-case function over inputs

Let \(\mathcal{I}_n\) be the set of valid inputs of size n. If T(x) is the running time on input x, define:

\[
W(n)=\max_{x\in\mathcal{I}_n}T(x)
\]

For branch A, let \(\mathcal{I}_{n,A}\) be the set of inputs of size n causing the condition to choose A. Similarly, \(\mathcal{I}_{n,B}\) is the set of inputs causing the program to choose B.

When both sets are non-empty, the worst-case recurrence has the general form:

\[
\begin{aligned}
W(n)=\max\{&
\max_{x\in\mathcal{I}_{n,A}}
[c_A(x)+T(x_A)],\\
&
\max_{x\in\mathcal{I}_{n,B}}
[c_B(x)+T(x_B)]
\}
\end{aligned}
\]

This formulation preserves the relationship between the condition, subproblem size, and next state. In many problems, we can bound costs and subproblem sizes using functions of n alone to obtain a simpler recurrence.

If a branch cannot occur on any valid input of size n, that branch must not be included in the exact maximization.

### 2.3. Common simplified form

Suppose:

- Branch A has non-recursive cost at most \(c_A(n)\), then solves a problem of size at most \(n_A(n)\).
- Branch B has non-recursive cost at most \(c_B(n)\), then solves a problem of size at most \(n_B(n)\).
- Both branches can occur.

An upper bound for the worst case is:

\[
W(n)\le
\max\left\{
c_A(n)+W(n_A(n)),
c_B(n)+W(n_B(n))
\right\}
\]

If these bounds are tight and inputs exist that attain or approach the corresponding branches, a Θ recurrence can be written using the maximum.

In many texts, the simplified form is written:

\[
W(n)=
\max\{W_A(n),W_B(n)\}+g(n)
\]

This form is appropriate when the non-recursive costs of both branches are of the same order g(n), but should not be used if branch costs differ significantly. In that case keep \(c_A\) and \(c_B\) separate.

## 3. Why use max instead of addition?

Maximum appears when branches are mutually exclusive choices in a single execution. Addition appears when the same execution must complete multiple child calls.

### 3.1. Choosing only one branch

    if condition:
        solve(left_part)
    else:
        solve(right_part)

A single run calls either solve(left_part) or solve(right_part). If the two calls have costs T_L and T_R respectively, the worst-case bound across inputs that can choose either branch is:

\[
W(n)=\max\{W_L(n),W_R(n)\}+g(n)
\]

where g(n) is the cost of checking and common work.

Do not write \(W_L(n)+W_R(n)\), because the two calls do not happen together.

### 3.2. Executing both child calls

    left_result = solve(left_part)
    right_result = solve(right_part)
    return combine(left_result, right_result)

Both calls execute sequentially. The time of a single run is:

\[
T(n)=T(n_L)+T(n_R)+g(n)
\]

If partition sizes depend on input, the worst-case recurrence is:

\[
W(n)=
\max_{\text{valid partition}}
\{W(n_L)+W(n_R)+g(n)\}
\]

Here addition sits inside the maximum: for a given partition, both subproblems must be solved; then we pick the feasible partition causing the largest cost.

### 3.3. Comparison table

| Program structure | Child calls in one run | How to combine costs |
|---|---|---|
| if/else, each branch has one call | One call | max over feasible branches for worst case |
| if/else, each branch has multiple calls | Calls within the chosen branch | Add within each branch, then take max across branches |
| Two consecutive calls after condition | Both calls | Add costs of both calls |
| Two calls running in parallel | Both are launched | Parallel time usually depends on max, memory depends on sum of concurrent states |
| Single recursive call | One call | Child cost plus non-recursive cost |

Read the control structure before choosing an operation. Simply seeing two T(n/2) expressions in source code is not enough to decide between adding and taking max.

## 4. Example 1: Binary search

Binary search on a sorted array. After checking the middle element, the algorithm continues only on the left half or the right half.

For a segment with n elements, the remaining portion has size at most:

\[
\left\lceil\frac{n-1}{2}\right\rceil
\]

Non-recursive cost is Θ(1). The worst-case recurrence can be written:

\[
W(n)=W\left(\left\lceil\frac{n-1}{2}\right\rceil\right)+\Theta(1)
\]

with \(W(0)=\Theta(1)\).

We can bound simply as:

\[
W(n)\le W(\lceil n/2\rceil)+c
\]

Each call reduces size by at least nearly half. After k levels, size is at most about \(n/2^k\). Stop when:

\[
\frac{n}{2^k}\le1
\]

Hence:

\[
2^k\ge n
\quad\Longrightarrow\quad
k\ge\log_2 n
\]

Thus depth is Θ(log n). Each level costs Θ(1), so:

\[
\boxed{W(n)=\Theta(\log n)}
\]

### 4.1. Why not add the two halves?

Binary search code does not search both halves simultaneously. The comparison discards one half and keeps only the remaining half. Therefore the recurrence has one call on the chosen branch, not:

\[
W(n)=W(n/2)+W(n/2)+\Theta(1)
\]

A recurrence with two n/2 calls would describe a different algorithm, such as one that has to search in both halves.

### 4.2. Two branches with slightly different sizes

For odd or even n, the left and right halves may differ by one element. If their sizes are denoted \(n_L\) and \(n_R\) respectively, we have:

\[
W(n)=\max\{W(n_L),W(n_R)\}+\Theta(1)
\]

in which only one of the two sizes is chosen in a single run. Since both are at most \(\lceil n/2\rceil\), the upper bound remains Θ(log n). If an input exists causing the search path to continue through Θ(log n) levels, the lower bound is also Ω(log n).

## 5. Example 2: Branch reducing by one or reducing by half

Consider an abstract procedure whose state has a size n. Depending on a data property, the procedure chooses one of two reductions:

    function reduce(state, n):
        if n <= 1:
            return

        if first_item_has_property(state):
            reduce(remove_one_item(state), n - 1)
        else:
            reduce(keep_half(state), floor(n / 2))

        do_constant_work()

Suppose both branches can occur on valid inputs, each call has additional Θ(1) work, and there is a family of inputs where branch A's property remains true after each removal of one item.

The worst-case recurrence by size is:

\[
W(n)=
\max\{W(n-1),W(\lfloor n/2\rfloor)\}
+\Theta(1)
\]

with \(W(1)=\Theta(1)\).

Since n - 1 is no smaller than floor(n/2) for sufficiently large n, if W is non-decreasing in size then the n - 1 branch dominates the maximum. We obtain:

\[
W(n)=W(n-1)+\Theta(1)
\]

and:

\[
\boxed{W(n)=\Theta(n)}
\]

This means an input can cause the procedure to repeatedly choose the branch reducing by one unit, creating a linearly long recursive path.

### 5.1. Why check whether a branch can repeat?

Merely seeing a branch of size n - 1 does not permit concluding a Θ(n) worst case. The condition might allow that branch to occur only once, or after entering that branch the state might be forced to switch to another type.

For example, if branch A is feasible only at the initial state, while every subsequent state forces choosing B with halved size, the longest possible path is:

\[
n\longrightarrow n-1\longrightarrow
\left\lfloor\frac{n-1}{2}\right\rfloor
\longrightarrow\cdots
\]

The depth is then Θ(log n), not Θ(n).

A recurrence in n is accurate only when the state is modeled well enough to know which branches can occur next. If feasibility depends on history or data structure, expand the state or prove a conservative upper bound.

## 6. Example 3: Search trees and chosen branches

Consider searching for a key in a binary search tree. At each node, the algorithm compares the target key with the current node's key and goes only left or right.

If the tree is balanced, height is Θ(log n). Each step moves down one level and performs O(1) comparisons, so:

\[
W(n)=W(\lfloor n/2\rfloor)+\Theta(1)
\]

and:

\[
W(n)=\Theta(\log n)
\]

If the tree degenerates into a chain, the chosen branch can traverse n nodes. Then:

\[
W(n)=W(n-1)+\Theta(1)
\]

and:

\[
W(n)=\Theta(n)
\]

The comparison condition still selects only one branch at each node. The difference in running time comes from the tree size and shape, i.e., the state to which the chosen branch leads.

### 6.1. Assumptions about tree structure must be stated

One cannot claim every binary search tree has a halving recurrence. Only trees guaranteed to be balanced have O(log n) height. A general binary search tree can become skewed and have Θ(n) height.

Therefore, the recurrence must reflect structural assumptions:

- Balanced tree: subproblem size is bounded by a fixed fraction of n.
- Unbalanced tree: the chosen branch's size can be n - 1.
- Random tree: expectation can be analyzed under the tree-shape distribution, if the input model is clearly stated.

## 7. Example 4: Quicksort and multiple child calls

Quicksort partitions the array around a pivot and then sorts both the left segment and the right segment. Unlike binary search, after the partition step, both child calls are executed.

If the pivot has k elements smaller than it, the sizes of the two segments are k and n - k - 1. The partition step costs Θ(n). The recurrence for a single run is:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

If k depends on the input or pivot selection, and every pivot position in the maximization range can occur on valid inputs, the worst case takes the maximum over those positions:

\[
W(n)=
\max_{0\le k<n}
\{W(k)+W(n-k-1)\}
+\Theta(n)
\]

When the pivot always creates one empty segment and one segment of n - 1 elements:

\[
W(n)=W(n-1)+\Theta(n)
\]

Unrolling:

\[
W(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
\]

Hence:

\[
\boxed{W(n)=\Theta(n^2)}
\]

If each split is nearly balanced, the recurrence is:

\[
T(n)=2T(n/2)+\Theta(n)
\]

and has solution Θ(n log n).

Key point: Quicksort invokes both branches, so their costs are added. The maximum sits outside to select the partition causing the worst-case time.

## 8. Feasible branches versus infeasible branches

A common mistake when setting up recurrences is taking the maximum over all imaginable expressions, including branches that cannot occur given the conditions or input constraints.

Suppose the code has the form:

    if n is even:
        solve(size = n - 1)
    else:
        solve(size = floor(n / 2))

For a fixed n, only one branch can run. If n is even, branch n - 1 is chosen; if n is odd, branch floor(n/2) is chosen.

One cannot write accurately:

\[
W(n)=\max\{W(n-1),W(\lfloor n/2\rfloor)\}+\Theta(1)
\]

for all n, because the chosen branch is determined directly by parity. The cost function may need to be split by cases:

\[
W(n)=
\begin{cases}
W(n-1)+\Theta(1),&n\text{ is even}\\
W(\lfloor n/2\rfloor)+\Theta(1),&n\text{ is odd}
\end{cases}
\]

This is a recurrence in n for a branching rule determined by n. If the input also carries data state, that state must be included in the model.

### 8.1. When max is a safe upper bound but not tight

We can take the maximum over a broader set of branches than those truly feasible to obtain a conservative upper bound. This is sometimes useful when the state has not been fully modeled.

However, the resulting bound can be loose. If branch n - 1 is included even though it cannot repeat, the recurrence might give O(n) while the actual algorithm needs only O(log n).

Distinguish:

- **Exact recurrence:** considers only branches that can occur and valid next states.
- **Upper-bound recurrence:** may consider a broader set to prove cost does not exceed a certain level.
- **Tight recurrence:** besides an upper bound, requires proving that inputs exist attaining or approaching that rate.

### 8.2. Identifying reachable states

When the condition depends on data, we can describe the set of states reachable after each call. Example:

- An element has been removed from the array.
- An index interval has been narrowed.
- A state bit has transitioned from 0 to 1.
- A budget or retry count has decreased.

If a branch transitions the state into a region where that branch is no longer feasible, we must not repeat that branch in the worst-case recurrence.

Sometimes multiple recurrence functions are needed for different state types. For example, \(W_0(n)\) describes states before an event occurs, while \(W_1(n)\) describes states after the event has occurred. The recurrences can be:

\[
W_0(n)=\max\{W_0(n-1),W_1(\lfloor n/2\rfloor)\}+c
\]

\[
W_1(n)=W_1(\lfloor n/2\rfloor)+c
\]

This modeling preserves essential information that a single function of n alone would lose.

## 9. Branch recurrences and expectation

The worst-case recurrence takes the largest value over valid inputs or choices. If a branch is chosen according to a random variable, we may need expected-value analysis instead of maximum.

Suppose at each call:

- Branch A is chosen with probability p and creates a subproblem of size n_A.
- Branch B is chosen with probability 1 - p and creates a subproblem of size n_B.
- Non-recursive cost is c(n).

If the probabilities and post-call state distributions are fully specified, one form of expected recurrence is:

\[
E(n)=pE(n_A)+(1-p)E(n_B)+c(n)
\]

This is only the simple form when p and subproblem sizes are fixed or suitably distributed. If probabilities depend on state, conditional expectation on that state is required.

### 9.1. Do not replace max with average without a distribution

In the worst case:

\[
W(n)=\max\{W_A(n),W_B(n)\}
\]

when two branches are mutually exclusive and both feasible.

In the expected case:

\[
E(n)=pE_A(n)+(1-p)E_B(n)
\]

A weighted average requires probability p. Without a distribution or probabilistic assumption, one cannot arbitrarily choose p = 1/2.

For example, one branch costs n² but occurs only with very small probability; the other branch costs n. The worst-case bound can be Θ(n²), whereas the expectation can be smaller, depending on the probability of the expensive branch.

### 9.2. Expectation of data-chosen branches

Even deterministic algorithms can have expected running time if inputs are drawn randomly from a distribution. Then the branch-selection probabilities come from the input distribution, not from random choices inside the algorithm.

For instance, linear search stops upon finding the target element. If the target position is uniformly distributed, the expected number of comparisons is (n + 1)/2. If the element tends to lie near the end, expectation is larger. The position distribution must be stated before writing the corresponding expectation recurrence or sum.

## 10. Solving branch recurrences by unrolling

When a recurrence has one selected child call, we can often unroll along the path.

### 10.1. Decreasing by one unit each time

\[
W(n)=W(n-1)+c,\qquad W(0)=d
\]

Unrolling n times:

\[
W(n)=d+nc
\]

Therefore:

\[
W(n)=\Theta(n)
\]

### 10.2. Halving each time

\[
W(n)=W(\lfloor n/2\rfloor)+c,\qquad W(1)=d
\]

After k steps:

\[
n_k\le\frac{n}{2^k}
\]

Stop when \(n_k\le1\), so k = Θ(log n). Each level costs c, therefore:

\[
W(n)=\Theta(\log n)
\]

### 10.3. Size decreasing by a fixed ratio

If:

\[
W(n)=W(\lfloor \alpha n\rfloor)+\Theta(1)
\]

with constant \(0<\alpha<1\), size decreases geometrically:

\[
n,\ \alpha n,\ \alpha^2n,\ldots
\]

The number of levels k satisfies:

\[
\alpha^k n\le1
\]

Taking logarithms:

\[
k\ge\frac{\log n}{\log(1/\alpha)}
\]

Because \(\alpha\) is fixed, the number of levels is Θ(log n), so W(n) = Θ(log n).

### 10.4. Chosen branch has non-recursive cost growing with n

If:

\[
W(n)=W(n-1)+\Theta(n)
\]

then:

\[
W(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
\]

Hence:

\[
W(n)=\Theta(n^2)
\]

Subproblem size alone does not determine complexity; the cost of work performed at each level must also be summed.

## 11. Upper bounding by choosing the largest branch

When it is not possible to determine exactly which branch will be selected at every state, an upper bound can be built by examining all feasible branches and choosing the one with the largest continuation cost.

Example:

\[
W(n)\le
\max\{W(n-1),W(\lfloor n/2\rfloor)\}+c
\]

If W is non-decreasing in n, we have:

\[
W(\lfloor n/2\rfloor)\le W(n-1)
\]

for sufficiently large n. Hence:

\[
W(n)\le W(n-1)+c
\]

and we deduce W(n) = O(n).

To conclude Θ(n), an additional lower-bound argument is needed: a valid input exists that causes the reduce-by-one branch to be chosen enough times, or an execution path requires Ω(n) steps.

Without proving that, the safe conclusion is only O(n), not Θ(n).

### 11.1. Monotonicity of the worst-case function

The worst-case function W(n) is usually non-decreasing in n in input models that allow any smaller case to be extended into a larger input with at least corresponding cost. However, do not assume this holds in every problem with special constraints.

If monotonicity is needed to compare W(n/2) with W(n-1), state the reason or use a proven enclosing bound.

### 11.2. Do not take the max of subproblem sizes alone

A branch with a larger child size does not necessarily have a larger total cost if non-recursive costs differ.

Example:

\[
W_A(n)=W(n-1)+1
\]

\[
W_B(n)=W(\lfloor n/2\rfloor)+n^2
\]

Even though branch A creates a larger subproblem, branch B has non-recursive cost n². The true recurrence must compare the total cost of each branch:

\[
W(n)=\max\{
W(n-1)+1,\ 
W(\lfloor n/2\rfloor)+n^2
\}
\]

One cannot look only at n_A and n_B to pick the branch.

## 12. When a branch spawns multiple child calls

A conditional branch can create multiple recursive calls. Then, add the costs of the calls within the chosen branch, then take the maximum across branches.

Example:

    if mode == A:
        solve(left)
        solve(right)
    else:
        solve(one_side)

Suppose branch A creates two subproblems of sizes n₁ and n₂, while branch B creates one subproblem of size m. The worst-case recurrence has the form:

\[
W(n)=\max\{
W(n_1)+W(n_2)+g_A(n),\
W(m)+g_B(n)
\}
\]

This structure has both addition and maximization. Addition expresses that two calls execute in branch A; maximization picks whichever of A or B causes the larger cost in the worst case.

If branch A executes its two calls in parallel, ideal completion time can be close to the max of the two child times plus coordination overhead, yet memory may need to hold the state of both branches concurrently. That is a parallel analysis model and resource assumptions must be stated clearly.

## 13. Worst-case branch recursion in familiar algorithms

### 13.1. Searching in a linked list

Search for a key in a linked list starting from the head node. Each step moves to the next node only if the current key does not match.

If found at the head node, only Θ(1) is needed. If the element is at the end or absent, n nodes must be traversed:

\[
W(n)=W(n-1)+\Theta(1)=\Theta(n)
\]

This is an example where one branch stops immediately and the other continues on a smaller state. The worst case is the longest continuation chain.

### 13.2. Searching in an unbalanced binary tree

Each comparison selects either a left or right child. If the tree is balanced, depth is O(log n). If the tree is skewed, depth is O(n). The recurrence depends on the actual height of the tree:

\[
W(h)=W(h-1)+\Theta(1)
\]

where h is the height. Therefore W(h) = Θ(h), which in terms of n can be Θ(log n) or Θ(n) depending on tree structure.

### 13.3. Quickselect

Quickselect partitions around a pivot but recurses into only one side containing the target rank element. If the size of the chosen side is k, the time of a single run has the form:

\[
T(n)=T(k)+\Theta(n)
\]

The worst case can repeatedly pick the side of size n - 1:

\[
W(n)=W(n-1)+\Theta(n)=\Theta(n^2)
\]

If the pivot is randomized under appropriate distributional assumptions, expected time can be Θ(n). Expected bounds do not replace worst-case bounds; they use different analyses.

### 13.4. Binary search on a tree or array

Each comparison chooses one of two sides, yet only one side is processed. If the structure guarantees each side has size at most a fixed fraction less than 1 of n, depth is Θ(log n). Without a balance guarantee, the chosen branch can retain nearly all the data and lead to Θ(n).

## 14. Procedure for setting up recurrences for worst-case branches

The following procedure can be used for a conditional recursive algorithm:

1. Identify the complete state of a call, including size and data attributes that affect conditions.
2. Identify base cases and the cost at base cases.
3. List each conditional branch that can occur on valid inputs.
4. For each branch, determine non-recursive cost, child call count, and size or state of each call.
5. If branches are mutually exclusive, take the maximum among the total costs of each branch when analyzing the worst case.
6. If a branch executes multiple child calls, sum the costs of those calls before comparing with other branches.
7. Check whether branches are genuinely feasible and whether they can repeat in subsequent calls.
8. Solve the recurrence via unrolling, recursion tree, substitution, or an appropriate theorem.
9. Prove a lower bound if concluding Θ, not just O.
10. If expected time is needed, specify the probability distribution and set up a separate expectation recurrence.

A recurrence is a model of program behavior. A correct expression must accurately reflect the calls that occur, the states they receive, and the work outside them.

## 15. Common mistakes

1. **Adding two if/else branches.** One run chooses only one branch; worst case takes the maximum over feasible branches.
2. **Taking max when the program executes both calls.** If two calls both run sequentially, their costs must be added.
3. **Taking max over an impossible branch.** Conditions and state constraints can eliminate a branch at certain sizes.
4. **Comparing only subproblem sizes.** Non-recursive costs of branches can also differ.
5. **Omitting data state.** The same n with different data attributes can choose different branches.
6. **Assuming the worst-case branch is repeatable.** A branch may be feasible only once due to state changes.
7. **Confusing worst-case recurrences with expected recurrences.** Expectation requires explicit probabilities or input distributions.
8. **Using the Master theorem mechanically.** Recurrences with max, uneven sizes, or data-dependent states may not fit the standard form.
9. **Concluding Θ from an upper bound alone.** One must prove an execution path or input family attains the corresponding lower bound.
10. **Forgetting base cases.** A recurrence needs an n domain and values when the problem is small enough.
11. **Ignoring condition-checking cost.** Comparisons, partitioning, or state updates can take O(n), not always O(1).
12. **Equating total call count with depth.** Time and stack memory can depend on different quantities.

## 16. Self-check exercises

### Exercise 1: Only one branch is called

A function has the form:

    if condition:
        solve(problem_of_size(n - 1))
    else:
        solve(problem_of_size(floor(n / 2)))
    constant_work()

Suppose both branches are feasible at all sizes and can repeat, with each call costing constant work. Write the worst-case recurrence and determine its order.

**Answer:**

\[
W(n)=\max\{W(n-1),W(\lfloor n/2\rfloor)\}+\Theta(1)
\]

The n - 1 branch can repeat and dominates, so:

\[
W(n)=W(n-1)+\Theta(1)=\Theta(n)
\]

### Exercise 2: Binary search

An algorithm compares the middle element and recurses only on the appropriate half segment. Write the worst-case recurrence and solve.

**Answer:**

\[
W(n)=W(\lceil n/2\rceil)+\Theta(1)
\]

with W(1) = Θ(1). Size halves at each level, and there are Θ(log n) levels:

\[
W(n)=\Theta(\log n)
\]

### Exercise 3: Both calls are executed

A function always solves two subproblems of size n/2 and then does Θ(n) work. Write the recurrence.

**Answer:**

Both calls are executed:

\[
T(n)=2T(n/2)+\Theta(n)
\]

By the Master theorem, T(n) = Θ(n log n).

### Exercise 4: Worst-case Quicksort

Quicksort partitions into two segments of sizes k and n - k - 1, then recurses on both. Write the worst-case recurrence and identify the extreme pivot case.

**Answer:**

\[
W(n)=\max_{0\le k<n}
\{W(k)+W(n-k-1)\}+\Theta(n)
\]

When k = 0 or k = n - 1:

\[
W(n)=W(n-1)+\Theta(n)=\Theta(n^2)
\]

### Exercise 5: Large branch that does not repeat

On the first call, an algorithm can create a subproblem of size n - 1. After that branch, the state forces all subsequent calls to halve. Why can we not automatically conclude Θ(n) depth?

**Answer:**

The reduce-by-one branch occurs only once. The subsequent path has the form n → n - 1 → floor((n - 1)/2) → ... and thereafter decreases by a factor. Depth is only Θ(log n), plus one initial call. State must be kept in the model to know which branches remain feasible.

### Exercise 6: Comparing max and sum

An if branch calls solve(A) then solve(B) sequentially; an else branch calls only solve(C). Write the worst-case recurrence form.

**Answer:**

If the non-recursive costs of the two branches are g_A and g_B:

\[
W(n)=\max\{
W(A)+W(B)+g_A(n),\
W(C)+g_B(n)
\}
\]

Add the two calls in the if branch because both run; take max between if and else because they are mutually exclusive.

### Exercise 7: Expected recurrence

An algorithm picks branch A with probability 1/4, creating a subproblem of size n/2; picks branch B with probability 3/4, creating a subproblem of size n - 1. Each step costs Θ(1). Write the expected recurrence assuming probabilities and next states match the description.

**Answer:**

\[
E(n)=\frac14E(\lfloor n/2\rfloor)
+\frac34E(n-1)+\Theta(1)
\]

This is an expectation recurrence. A worst-case recurrence if both branches are feasible would take the maximum instead of the weighted average.

### Exercise 8: Branches with different non-recursive costs

One branch calls a problem of size n - 1 with non-recursive cost Θ(1); the other branch calls a problem of size n/2 but needs Θ(n²) work before calling. Write the worst-case recurrence.

**Answer:**

\[
W(n)=\max\{
W(n-1)+\Theta(1),\
W(\lfloor n/2\rfloor)+\Theta(n^2)
\}
\]

One cannot simply pick the branch with the larger subproblem. One must compare the total cost of the entire branch.

### Exercise 9: Branching by parity

A function always reduces n by 1 if n is even and reduces n to floor(n/2) if n is odd. Write the recurrence in n.

**Answer:**

\[
W(n)=
\begin{cases}
W(n-1)+\Theta(1),&n\text{ is even}\\
W(\lfloor n/2\rfloor)+\Theta(1),&n\text{ is odd}
\end{cases}
\]

Do not immediately replace with the max of the two branches for each n, because the condition uniquely determines the chosen branch.

## 17. Conclusion on recurrences for chosen branches

A correct recurrence must describe the recursive calls that actually occur on an execution path. When a condition selects one of several mutually exclusive branches, the time of a run follows the chosen branch; the worst case takes the maximum over feasible branches and over inputs that can produce them.

If a branch executes multiple child calls, the costs of those calls must be summed before comparing with another branch. If the chosen branch depends on data state, enough information must be retained to know which branches can occur and how many times they can repeat. An upper bound may consider more branches than reality, yet concluding Θ requires also proving a lower bound.

When analyzing a recursive algorithm, clearly separate control structure, state, subproblem sizes, non-recursive cost, and the type of guarantee needed. Doing so avoids confusing a specific run, the worst case, and expected running time, while establishing a solid foundation for solving more complex recurrence relations.
