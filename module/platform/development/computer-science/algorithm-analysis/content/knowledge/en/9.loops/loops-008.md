# Loops with break, return, and conditional branches

## Loops with break, return, and conditional branches

When analyzing a loop, the loop body does not always execute all iterations up to the initial control bound. A conditional branch may skip part of the work; a break statement may terminate the current loop; a return statement may terminate the entire function as soon as a condition is met. Therefore, the number of loop iterations and the cost per iteration depend on the execution path through which the input guides the program.

To analyze properly, we need to identify the possible execution paths, the cost along each path, and the conditions causing the program to take that path. A best-case bound describes the least expensive execution path; a worst-case bound considers the most expensive execution path over the input domain; an expected bound requires a clearly stated probability distribution.

This lesson belongs to the **Loops** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies algorithm correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, the learner can:

- Count condition checks and loop body executions when conditional branches are present.
- Analyze the cost of if/else branches without mistakenly adding mutually exclusive branches.
- Determine the scope of effect of break and return.
- Compute costs when a loop stops early based on the position found or termination condition.
- Analyze nested loops with break in the inner loop and cases that exit the entire function.
- Distinguish best-case, worst-case, input-specific, and distribution-based expected bounds.
- Write time expressions in terms of actual iterations, number of checks, and cost per branch.

## 1. Execution-path cost model

In the basic analysis model, we count primitive operations such as comparisons, assignments, element accesses, arithmetic operations, and function calls with known costs. A conditional code segment can traverse several different execution paths, and each path has its own total cost.

Consider the program:

    for i = 0 to n - 1:
        if A[i] >= 0:
            process_positive(A[i])
        else:
            process_negative(A[i])

The loop executes n iterations. In each iteration, the program checks the condition and executes exactly one of the two branches. If both processing procedures have O(1) cost, the total time is Θ(n).

If the first branch has O(1) cost while the second branch has O(i) cost, then the cost of iteration i depends on the chosen branch. We cannot simply count n iterations and assume each iteration has constant cost.

A general representation is:

\[
T(n)=\sum_{i=0}^{n-1}\bigl(c_{\mathrm{test}}(i)+c_{\mathrm{branch}}(i)\bigr)
\]

where c_test is the cost of checking the condition and c_branch is the cost of the branch actually executed at iteration i.

### 1.1. What is an execution path?

An execution path is the sequence of branches, loops, and statements that the program actually traverses for a specific input and state.

Example:

    if x < 0:
        normalize_negative(x)
    else:
        normalize_nonnegative(x)
    finish()

There are two main paths:

- If x < 0: check the condition, run normalize_negative, then run finish.
- If x >= 0: check the condition, run normalize_nonnegative, then run finish.

The two normalize branches are mutually exclusive. A single execution does not run both branches.

When analyzing time, we usually find the path with the largest cost for a worst-case bound, the path with the smallest cost for a best-case bound, or take a weighted average if a probability distribution is given.

### 1.2. Condition-checking cost

For the loop:

    i = 0
    while i < n:
        work()
        i = i + 1

If the body runs n times, the expression i < n is checked n + 1 times: once before each iteration and one final time to confirm the loop terminates.

The checking cost is O(n), of the same order as the n body iterations if each check has O(1) cost. In many asymptotic analyses, this part can be absorbed into the Θ(n) total, yet when exact counting is needed or when analyzing a loop with multiple exits, the number of checks must be distinguished from the number of body runs.

## 2. Analyzing if and else branches

### 2.1. Mutually exclusive branches

Consider:

    if condition:
        branch_A()
    else:
        branch_B()

Suppose the checking cost is c₀, and the costs of the two branches are T_A(n) and T_B(n) respectively.

For a specific input, the time is:

\[
T(n)=
\begin{cases}
c_0+T_A(n),&\text{if condition is true}\\
c_0+T_B(n),&\text{if condition is false}
\end{cases}
\]

When both branches are feasible on the input domain, the worst-case bound of this segment is:

\[
T_{\mathrm{worst}}(n)
=
\Theta\left(c_0+\max(T_A(n),T_B(n))\right)
\]

The best-case bound over feasible branches is:

\[
T_{\mathrm{best}}(n)
=
\Theta\left(c_0+\min(T_A(n),T_B(n))\right)
\]

When both branches can occur on the considered input domain and the costs are described accurately, max and min can be used to determine the corresponding bounds.

Example:

    if mode == "fast":
        run_fast()
    else:
        run_full_scan()

Suppose run_fast takes Θ(n), while run_full_scan takes Θ(n²). When both types of input are valid:

- Case choosing the fast branch: Θ(n).
- Case choosing the full scan branch: Θ(n²).
- Worst-case bound: Θ(n²).
- Best-case bound across the two branches: Θ(n).

Do not add Θ(n) + Θ(n²) as if both branches ran in a single execution.

### 2.2. Two independent if statements

Unlike if/else, two separate if statements can both run:

    if condition_A:
        task_A()

    if condition_B:
        task_B()

In the worst case, both conditions are true. If the costs of the two tasks are T_A(n) and T_B(n), an upper bound can be:

\[
T(n)=O(T_A(n)+T_B(n)+1)
\]

For example, if both branches contain linear loops, the total cost is still Θ(n), even though there are two loops. If the first loop is Θ(n) and the second is Θ(n²), the total is Θ(n²).

What must be checked is whether the two branches are mutually exclusive by program structure, and whether the conditions can be true simultaneously.

### 2.3. Nested branches

Consider:

    if A:
        if B:
            task_1()
        else:
            task_2()
    else:
        task_3()

A single run follows only one path from the root to a leaf branch. The worst-case bound is the cost of the most expensive valid path, plus the cost of the conditions checked along that path.

Do not add all of task_1, task_2, and task_3. They do not all execute in one run.

However, if the branches share common code segments after the conditional, the cost of that shared part must be added. A safe method is to draw or list every possible execution path, then sum the operations along each path.

## 3. Conditional branches inside a loop

Consider:

    for i = 0 to n - 1:
        if A[i] == target:
            count = count + 1
        else:
            count = count + 2

The loop runs n iterations and each iteration runs one branch of O(1) cost. Thus:

\[
T(n)=\Theta(n)
\]

Even though the chosen branch varies with data, the time bound does not change if both branches have constant cost.

### 3.1. Branch cost varying with i

Consider:

    for i = 1 to n:
        if condition(i):
            work(i)          // O(i)
        else:
            constant_work()  // O(1)

At iteration i, the maximum cost is O(i). Worst-case total bound:

\[
T(n)=O\left(\sum_{i=1}^{n}i\right)
=O(n^2)
\]

If the condition is always false, the cost is only Θ(n). If the condition is true at every iteration, the cost is Θ(n²).

If the condition is true at a set of indices S, the total cost has the form:

\[
T(n)=\Theta(n)+O\left(\sum_{i\in S}i\right)
\]

This expression clearly shows how the cost depends on the positions and number of iterations entering the expensive branch.

### 3.2. Branch entry count as a useful parameter

Sometimes cost can be described by how many iterations execute the expensive branch. Let k be the number of iterations among the n loop repetitions where the condition is true.

If the expensive branch has cost c₁ and the cheap branch has cost c₀, both constants, then:

\[
T(n,k)=\Theta(n-k)+\Theta(k)=\Theta(n)
\]

The count k does not change the overall order, yet it remains useful when detailed operation counts are needed or when the expensive branch has cost depending on n.

If each entry into the expensive branch requires Θ(n) operations, we have:

\[
T(n,k)=\Theta(n)+\Theta(kn)
\]

and the bound can range from Θ(n) to Θ(n²), depending on k.

## 4. The break statement terminates the current loop

The break statement immediately terminates the nearest enclosing loop containing it. The program continues at the first statement after that loop.

Consider linear search:

    for i = 0 to n - 1:
        if A[i] == target:
            break
        inspect(A[i])

If the element is found at position k, zero-indexed, the program checks positions 0, 1, ..., k and exits.

The number of checks equals k + 1. The number of inspect executions is k if that operation lies after the break condition.

If the element is not found, the loop checks n elements and executes inspect n times.

### 4.1. Best-case and worst-case bounds

For linear search with break:

- Best case: the element is at the first position, needing only one comparison, Θ(1).
- Worst case: the element is at the end or absent, needing n comparisons, Θ(n).

Therefore, when analyzing worst-case time:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

Having break does not automatically make an algorithm O(1). It only allows early termination on inputs where the stopping condition is met.

### 4.2. Counting checks and body executions

Code:

    for i = 0 to n - 1:
        if A[i] == target:
            break
        process(A[i])

If found at position k:

| Work | Count |
|---|---:|
| Read A[i] for comparison | k + 1 |
| Check A[i] == target | k + 1 |
| Run process(A[i]) | k |
| Increment i after a non-stopping iteration | k times, depending on loop model |

Because the break condition is checked at the found position, the body after the condition does not run in that iteration.

If not found, the comparison runs n times and process also runs n times. In asymptotic analysis, both worst-case outcomes are Θ(n).

### 4.3. Early stopping on other conditions

Not only search uses break. A loop can stop when:

- A solution has been found.
- Invalid data is detected.
- A quality threshold is reached.
- No further improvement occurs after several iterations.
- A guaranteed condition has been satisfied.

To analyze, let k be the actual number of iterations until break occurs. When each iteration has constant cost:

\[
T(n,k)=\Theta(k+1)
\]

The worst-case bound depends on the largest value of k that can occur on valid inputs.

## 5. Expected iteration count when break is data-dependent

The worst-case bound of linear search is Θ(n), yet if the distribution of the element's position is known, we can compute the expectation.

Suppose the target element is guaranteed to exist and its position is uniformly distributed across the n positions. The number of comparisons K can take values 1 through n with equal probability.

The expectation is:

\[
\begin{aligned}
\mathbb{E}[K]
&=\frac{1}{n}\sum_{k=1}^{n}k\\
&=\frac{1}{n}\cdot\frac{n(n+1)}{2}\\
&=\frac{n+1}{2}
\end{aligned}
\]

Therefore:

\[
\mathbb{E}[K]=\Theta(n)
\]

Although the expectation has the same order as the worst-case bound, the average coefficient is roughly half as large.

### 5.1. Case where the target may not be found

Suppose the probability that the element exists is p. When it exists, its position is uniformly distributed across the n positions. When it does not exist, the algorithm must check all n elements.

The expected number of comparisons is:

\[
\mathbb{E}[K]
=
p\cdot\frac{n+1}{2}
+(1-p)\cdot n
\]

If p is a constant independent of n, the expectation is still Θ(n). If p varies with n, the formula allows evaluating the effect of the distribution.

### 5.2. Without a distribution there is no unique average bound

The phrase "average time" has no clear meaning unless it is stated which distribution the inputs are drawn from or what randomness is averaged over.

For the exact same search algorithm:

- If the target is always at the first position, the time is Θ(1).
- If the position is uniform in the array, the expectation is Θ(n).
- If the target is always absent, the time is Θ(n).

A worst-case bound needs no probability distribution. An expected bound requires specifying a probability space.

## 6. The return statement terminates the function call

The return statement ends the current function call and returns control to the caller. If return lies inside one or more loops of the function, all of those loops within the same function call terminate.

Example:

    function find(A, target):
        for i = 0 to n - 1:
            if A[i] == target:
                return i
        return -1

When target is found, the function immediately returns index i. No subsequent iterations occur and the final return -1 statement is not executed.

If not found, the loop runs to completion and the function returns -1.

Best-case cost is Θ(1) and worst-case cost is Θ(n), similar to linear search with break. The important difference is that return ends the entire function, whereas break only exits the nearest loop.

### 6.1. Return in a helper function does not end the calling function

Consider:

    function check_one(x):
        if x < 0:
            return false
        return true

    function count_valid(A):
        count = 0
        for i = 0 to n - 1:
            if check_one(A[i]):
                count = count + 1
        return count

The return statement in check_one only terminates the current call to check_one. After the helper function returns its result, count_valid continues its loop.

When analyzing, distinguish the function scope containing return. One cannot conclude an outer loop stops merely because a function called inside the loop contains a return statement.

### 6.2. Return inside nested loops

    function find_pair(A, target):
        for i = 0 to n - 1:
            for j = i + 1 to n - 1:
                if A[i] + A[j] == target:
                    return (i, j)
        return none

If the first pair is found early, the function returns before inspecting all pairs. If no matching pair exists, the number of pairs examined is:

\[
\sum_{i=0}^{n-1}(n-i-1)
=
\frac{n(n-1)}{2}
\]

Therefore:

- Best case: Θ(1) if the first checked pair satisfies the condition.
- Worst case: Θ(n²) if no pair exists or a pair only appears at the end of the traversal order.
- Worst-case bound: Θ(n²).

Return can shorten the rest of the algorithm, yet the worst-case bound must still consider the case where no early stopping condition triggers.

## 7. Break inside nested loops

An unlabeled break usually exits only the nearest loop containing it.

Consider:

    for i = 0 to n - 1:
        for j = 0 to n - 1:
            if A[i][j] == target:
                break
            process(A[i][j])

When target is found in a row, the j loop stops. The program then continues the i loop at the next row. Therefore, finding an element does not terminate the entire matrix traversal.

### 7.1. Worst case

If target does not appear, each row checks n elements. There are n rows:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

If target appears at the first position of every row or the break condition is always true at j = 0, each row performs only one check. Then the total cost is Θ(n), because the outer loop still runs n iterations.

If target appears at the last position of each row, each row needs n checks, so the total is still Θ(n²).

### 7.2. Comparison table of exit scopes

| Construct | Effect when condition is true |
|---|---|
| break in loop j | Exits nearest loop j, continues loop i |
| return in loop j | Terminates the function call containing both loops |
| continue in loop j | Skips the rest of the current j iteration, moves to next j |
| Stop flag checked in loop i | Can cause loop i to exit at the flag check |
| Labeled break in languages supporting it | Exits the specified loop or block per language syntax |

Do not infer exit scope merely from indentation. Determine the exact nearest loop or function affected by the control statement.

### 7.3. Exiting multiple loops using a flag

A common way to exit multiple loops is using a flag variable:

    found = false
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            if A[i][j] == target:
                found = true
                break
        if found:
            break

The first break exits loop j. Then loop i checks the flag and breaks. Both loops terminate.

If the flag is checked at the end of each outer iteration, the flag-checking cost is O(n), which does not change the worst-case bound Θ(n²). In the case where the target is found right in the first cell, total cost can be Θ(1) because the outer loop also stops right after checking the flag.

Some languages support labeled break or block-exit mechanisms. Syntax differs, yet in analysis one still needs to determine the exited scope.

## 8. Continue and branches skipping the remainder of the body

Although the focus is on break and return, continue also affects the execution path. It skips the rest of the current iteration and moves to the next iteration of the nearest enclosing loop.

Example:

    for i = 0 to n - 1:
        if A[i] < 0:
            continue
        process(A[i])

The loop still executes n iterations; the condition A[i] < 0 is checked n times. However, process runs only for non-negative elements.

Let k be the number of non-negative elements. If process has cost c, the total cost has the form:

\[
T(n,k)=\Theta(n)+\Theta(kc)
\]

If c = O(1), the total is still Θ(n). If process has cost depending on n, k can affect the time order.

Continue does not terminate the loop. It only changes which part of the work is performed in each iteration.

## 9. Combining break, continue, and conditional branches

A loop can contain multiple control statements:

    for i = 0 to n - 1:
        if A[i] is invalid:
            continue

        if A[i] == target:
            break

        process(A[i])

There are three paths per iteration:

1. Element is invalid: skip the rest and move to the next iteration.
2. Element is valid and equals target: exit the loop.
3. Element is valid and differs from target: run process and continue.

Let k be the first position containing target, if it exists. The number of element checks is at most k + 1; the number of process calls equals the number of valid elements before k. If target does not exist, the loop inspects all n elements.

To formulate the cost expression, iterations can be partitioned into groups:

- N_invalid: number of iterations hitting continue.
- N_match: number of iterations causing break, at most one iteration.
- N_process: number of iterations executing process.

The total cost is the sum of condition costs across all iterations plus the cost of process on the iterations in the last group.

This grouping approach is useful when each kind of element has a different processing cost.

## 10. Best-case, worst-case, and expected bounds

A code segment with break or return typically has running time depending on the position where the stopping condition is met. Therefore, the type of bound being analyzed must be explicitly stated.

| Analysis type | Question | What assumption is needed? |
|---|---|---|
| Best case | Which valid input makes the algorithm stop fastest? | Set of valid inputs |
| Worst case | Which valid input makes the algorithm take the most steps? | Set of valid inputs |
| Per-input specific | Given a known structure or stop position, how much does it cost? | Input characteristics |
| Expected | Averaged over which runs or inputs? | Probability distribution |
| High probability | With at least what probability does time not exceed a threshold? | Probability space and failure probability |

### 10.1. Do not call the best-case bound the general running time

If a search algorithm can stop on the first comparison, we have a Θ(1) best case. However, that does not mean the algorithm runs in Θ(1) on every input.

Without additional assumptions about the data, the worst-case bound remains Θ(n).

### 10.2. Expected bounds require a distribution

For found position K, the expectation is:

\[
\mathbb{E}[K]=\sum_{k=1}^{n}k\Pr(K=k)
\]

If every position has equal probability, the expectation is (n + 1)/2. If positions near the end have higher probability, the expectation can be close to n. If the target is usually at the beginning, the expectation can be much smaller.

One cannot calculate an average figure solely from a code snippet without stating assumptions on the distribution of positions or data.

### 10.3. Worst-case bounds remain useful despite early stopping

Break and return can reduce time on many inputs, yet worst-case analysis still reveals the resource limit that must be provisioned for. In systems with time or memory limit requirements, the worst-case bound is usually an important part of the performance specification.

## 11. Complete analysis examples

### 11.1. Finding the first element satisfying a condition

    function first_positive(A):
        for i = 0 to n - 1:
            if A[i] > 0:
                return i
        return -1

Let k be the position of the first positive element, if one exists.

- If k exists, the algorithm checks k + 1 elements and returns.
- If there is no positive element, the algorithm checks n elements.
- Each check has cost O(1).

Therefore:

\[
T(n,k)=\Theta(\min(k+1,n))
\]

under the convention k = n when no matching element exists. The best-case bound is Θ(1), and the worst-case bound is Θ(n).

### 11.2. Counting valid elements, stopping at a threshold

    count = 0
    for i = 0 to n - 1:
        if valid(A[i]):
            count = count + 1
        if count == limit:
            break

If the algorithm stops after encountering limit valid elements, the iteration count depends on the position of the limit-th valid element.

Let k be the index of the limit-th valid element, if it exists. Then the algorithm checks up to k and stops. If there are fewer than limit valid elements, the algorithm runs all n iterations.

- Best case: the first elements are all valid, stopping after limit iterations, Θ(limit).
- Worst case: the limit-th valid element is at the end or absent, Θ(n).
- If limit is a constant, the best-case bound can be Θ(1), yet the worst-case bound remains Θ(n) if data can lack valid elements.

### 11.3. Traversing a matrix and returning when found

    function find_in_matrix(A, target):
        for i = 0 to n - 1:
            for j = 0 to m - 1:
                if A[i][j] == target:
                    return (i, j)
        return none

If found at row i, column j in row-major traversal order, the number of cells checked is:

\[
K=im+j+1
\]

If not found, the number of cells checked is nm.

Therefore:

\[
T(n,m)=O(nm)
\]

and in the case where no matching element exists, the time is Θ(nm). If the element is in the very first cell, the time is Θ(1).

Return ends both loops in the same function, so subsequent rows are not continued once found.

## 12. Correctness when using early-stopping statements

Time analysis is only part of the picture. Break and return also alter the set of executed operations, so one must ensure early stopping does not omit required results.

### 12.1. Stopping conditions must be strong enough

In linear search, if scanning in order and encountering an element equal to target, returning that index is correct when the goal is to find any position with value target.

If the goal is to find the first occurrence, scanning from the beginning and returning on the first match also guarantees correctness.

If the goal is to find the last occurrence, returning on the first match is wrong. One must continue traversing, update the result, or traverse from the end depending on the requirement.

### 12.2. Loop invariants

For linear search to find the first occurrence, an invariant can be:

"Before starting iteration i, no position in the range from 0 to i - 1 contains target."

If A[i] == target, the invariant tells us that every position before i does not match. Therefore returning i gives the first result.

If the loop finishes without returning, we have checked every position and no element equals target, so returning -1 is correct.

The invariant explains why early stopping is valid, while precisely defining the meaning of the result.

### 12.3. Return and state requiring updates

If a loop updates a sum or count, returning early is correct only if the unvisited elements can no longer affect the required result.

For example, returning immediately when a sum exceeds a threshold is valid if the question is merely "whether the sum exceeds the threshold" and all remaining elements are non-negative. If later elements can be negative, the sum can decrease; stopping early can produce the wrong conclusion.

Stopping conditions must be proven based on data properties, not merely observed over a few runs.

## 13. Impact on memory and other resources

Break and return usually do not change the auxiliary memory order if they merely terminate a loop. However, they can affect the number of allocated objects or memory regions if allocation occurs inside a branch or loop.

Example:

    for i = 0 to n - 1:
        if should_stop(i):
            break
        buffer.append(make_item(i))

If stopping after k iterations, the number of elements appended to buffer is k. Auxiliary memory can be Θ(k), instead of Θ(n) in the case where the full loop runs.

If make_item allocates structures whose sizes depend on i, total memory or total bytes allocated may require a separate summation. Time and memory analysis must use the same execution paths yet may have different cost functions.

Other resources such as disk reads, network requests, or database queries can also decrease thanks to early stopping. When the model requires it, count each resource type separately.

## 14. Common errors

1. **Adding the costs of both if and else.** The two branches are mutually exclusive; a single execution takes only one branch.
2. **Confusing two independent if statements with if/else.** Two separate ifs can both run, so their costs may have to be added.
3. **Assuming break exits all nested loops.** An unlabeled break usually exits only the nearest enclosing loop.
4. **Assuming return in a helper function terminates the calling function.** Return only ends the function call containing it.
5. **Omitting the final condition check.** A while loop usually checks its condition one extra time upon termination.
6. **Concluding break reduces the worst-case bound.** If the stopping condition can fail to trigger until the end, the worst-case bound remains the same as the full loop.
7. **Calling the best case the general time.** Θ(1) on a favorable input does not replace the Θ(n) worst-case bound.
8. **Computing expectation without stating a distribution.** The stopping position or branch outcome must have a probabilistic model.
9. **Forgetting condition costs.** Each iteration may check multiple conditions before break or return.
10. **Stopping early without proving correctness.** An invariant or argument is needed showing unvisited elements cannot change the answer.
11. **Failing to distinguish loop iterations from processed body iterations.** The iteration triggering break may check the condition yet skip the remainder of the body.
12. **Ignoring memory created before stopping.** Early stopping can reduce allocations, yet already allocated resources persist according to their lifetime.

## 15. Self-check exercises

### Exercise 1: Mutually exclusive branches

A loop runs n iterations. Each iteration runs exactly one of two branches: branch A has cost Θ(1), and branch B has cost Θ(n). What is the worst-case bound of the entire loop?

**Answer:**

Each iteration costs at most Θ(n). There are n iterations:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

Do not add both branches in a single iteration because if/else runs only one branch.

### Exercise 2: Break in linear search

An array has n elements. The algorithm checks from the start and breaks as soon as target is found. If target is at index 4, calculate the number of comparisons.

**Answer:**

The checked indices are 0, 1, 2, 3, 4. There are 5 comparisons, i.e., k + 1 with k = 4.

### Exercise 3: Break only exits the inner loop

Two loops both run from 0 to n - 1. In each row i, the break condition is always true at j = 0. How many times is the break condition checked?

**Answer:**

Each row checks only once at j = 0, then breaks out of the inner loop. The outer loop still runs n rows. Total number of checks is n, so the cost is Θ(n).

### Exercise 4: Return in nested loops

A function checks all pairs (i,j) and returns as soon as a pair satisfying a condition is found. If no pair satisfies it, what order is the number of pairs checked?

**Answer:**

There are:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

pairs. Therefore the worst-case bound is Θ(n²). Return only helps stop early when a matching pair exists.

### Exercise 5: Expected found position

Target is guaranteed to exist and its position is uniformly distributed across n positions. Calculate the expected number of comparisons of linear search.

**Answer:**

\[
\mathbb{E}[K]
=\frac{1}{n}\sum_{k=1}^{n}k
=\frac{n+1}{2}
=\Theta(n)
\]

### Exercise 6: Continue and processing count

A loop runs n iterations. Every negative element hits continue; there are k non-negative elements and each process call takes Θ(1). What is the order of total time?

**Answer:**

The condition is checked n times and process runs k times:

\[
T(n,k)=\Theta(n)+\Theta(k)=\Theta(n)
\]

since 0 <= k <= n.

### Exercise 7: Finding the first positive element

An algorithm scans an array from left to right and returns upon encountering the first positive element. State the best-case bound, worst-case bound, and the conditions achieving each bound.

**Answer:**

- Best case Θ(1): the first element is positive.
- Worst case Θ(n): there is no positive element or the first positive element is at the end of the array.

### Exercise 8: Checking correctness of early stopping

An algorithm sums elements from left to right and breaks when the current sum exceeds 100. Which condition makes early stopping guarantee that the final sum still exceeds 100?

**Answer:**

One must know that all remaining elements are non-negative. Once the sum exceeds 100, subsequent elements cannot reduce the sum to 100 or below. If negative elements can exist, stopping early can be wrong because the final sum could decrease.

## 16. Procedure for analyzing loops with branches and stop statements

When encountering a loop with conditions, break, or return, proceed in order:

1. Determine the maximum number of iterations according to the initial loop condition.
2. List the branches that can run in each iteration and distinguish mutually exclusive branches from independent conditions.
3. Record condition-checking costs and individual branch costs.
4. Determine whether control statements affect the nearest loop or terminate the entire function.
5. Introduce parameter k for the actual iterations until stopping, if early stopping depends on input.
6. Compute cost in terms of k and the executed iterations; do not include body parts skipped after break or return.
7. Examine best-case, worst-case, and expected bounds separately; compute expectation only when a clear probability distribution exists.
8. For nested loops, check whether break lets the outer loop continue.
9. Prove that early stopping still preserves correctness of the result.
10. If there are allocations or I/O inside the loop, count those resources as well based on actual iterations.

Conditional branches determine which work gets executed; break and return determine which part of the program continues executing after an event. Accurate analysis must track execution paths and the scope of control statements. By clearly separating number of checks, processed iterations, stopping position, and guarantee type under consideration, we can state accurate time and memory bounds for best-case, worst-case, and expected scenarios.
