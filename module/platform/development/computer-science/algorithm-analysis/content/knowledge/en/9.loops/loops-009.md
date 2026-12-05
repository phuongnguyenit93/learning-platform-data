# Mutually exclusive branches versus blocks executed together

## Learning objectives

After this lesson, you can:

- Distinguish mutually exclusive branches in if/else, else-if, and switch constructs from independent if statements.
- Identify which code blocks definitely execute and which execute only when conditions are satisfied.
- Compute the cost of sequential blocks by adding their work.
- Analyze mutually exclusive branches by the cost of each path and choose the most expensive path for worst-case guarantees.
- Compute expected cost when the probabilities of entering each branch are known.
- Analyze conditions, short-circuit logical operators, and early-termination statements.
- Combine conditional branches with loops without undercounting or double-counting work.

## 1. Why must code blocks be distinguished?

When reading source code, two program segments may look similar yet perform different amounts of work. The difference usually lies in the control structure:

- A sequence of statements executes all blocks in order.
- An if/else construct selects one of the branches, so the branch bodies are mutually exclusive within a single execution of the construct.
- Two separate if statements can both be true, so both bodies can execute.
- A branch may end with return, break, or continue, changing which blocks execute afterward.

Complexity analysis must accurately describe the program's actual paths. If mutually exclusive branches are mistaken for blocks that always run together, costs can be overcounted. If two separate if statements are mistaken for mutually exclusive branches, work that the program actually performs can be missed.

This lesson focuses on reading control flow, counting executions, and translating source code structures into cost expressions.

## 2. Sequential blocks: every part executes

Consider two code blocks placed sequentially:

~~~text
BLOCK-A()
BLOCK-B()
~~~

Without early-exit statements or exceptions interrupting control flow, the program executes both A and then B.

Let:

- \(T_A(n)\) be the running time of A.
- \(T_B(n)\) be the running time of B.
- \(C(n)\) be control cost or other fixed costs.

Total time has the form:

\[
T(n)=T_A(n)+T_B(n)+C(n).
\]

If \(T_A(n)=\Theta(n)\) and \(T_B(n)=\Theta(n^2)\), then:

\[
T(n)=\Theta(n+n^2)=\Theta(n^2).
\]

If both blocks take \(\Theta(n)\), the sum is \(\Theta(2n)=\Theta(n)\). The factor of 2 does not change the asymptotic order, yet both blocks still execute and can noticeably affect actual running time.

### Example: two array passes

~~~text
sum = 0
for x in A:
    sum = sum + x

maxValue = A[0]
for x in A:
    if x > maxValue:
        maxValue = x
~~~

Suppose the array has \(n\) elements and is non-empty. The first pass computes the sum, and the next finds the maximum. Both loops run, each taking \(\Theta(n)\) time.

Therefore:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

One must not pick one of the two loops as if they were alternatives. The program executes both.

## 3. Mutually exclusive branches: only one branch body is selected

An if/else construct has the form:

~~~text
if condition:
    BLOCK-A()
else:
    BLOCK-B()
~~~

During a single pass through this construct, if the condition is evaluated normally, the program runs only A or B. The two branch bodies are mutually exclusive.

Let \(T_C(n)\) be the cost of evaluating the condition. The cost along each path is:

\[
T_A^{path}(n)=T_C(n)+T_A(n)
\]

or:

\[
T_B^{path}(n)=T_C(n)+T_B(n).
\]

A safe upper bound for the worst-case time of the construct is:

\[
T_{\mathrm{worst}}(n)
=
T_C(n)+\max(T_A(n),T_B(n)).
\]

If the condition cost is \(O(1)\), we often write concisely:

\[
T_{\mathrm{worst}}(n)=O(\max(T_A(n),T_B(n))).
\]

Here we take the maximum because each execution follows only one of the two paths.

In the formula above, \(T_C\), \(T_A\), and \(T_B\) are understood as appropriate cost bounds for the check and the two branch bodies. If condition cost varies with input, one can take the worst-case bound of the condition plus the larger bound of the two bodies to obtain a safe upper bound.

### Example: processing two types of data

~~~text
if inputIsSorted:
    binarySearch(A, target)
else:
    linearSearch(A, target)
~~~

Suppose:

- Binary search requires \(O(\log n)\).
- Linear search requires \(O(n)\).
- The condition inputIsSorted is checked in \(O(1)\), because this information is already available.

Time by branch:

| Case | Work | Time |
|---|---|---:|
| Sorted array | Binary search | \(O(\log n)\) |
| Unsorted array | Linear search | \(O(n)\) |

The worst-case bound of the construct is \(O(n)\), because the linear branch takes more time. However, if the application frequently receives sorted data, actual time may be close to the \(O(\log n)\) branch. To conclude about average time, the frequency or distribution of the two input types must be known.

## 4. An else-if chain also selects one branch

A multi-way selection construct typically has the form:

~~~text
if condition1:
    BLOCK-A()
else if condition2:
    BLOCK-B()
else if condition3:
    BLOCK-C()
else:
    BLOCK-D()
~~~

Only the body of the first branch whose condition is true executes. If no condition is true, the final else body executes.

The important point is that conditions are checked in order. To reach the third branch, the program must evaluate condition1 as false, condition2 as false, and only then evaluate condition3.

Let \(C_i(n)\) be the cost of checking the \(i\)-th condition, and \(T_i(n)\) be the cost of branch body \(i\). The cost of the path selecting branch \(j\) is:

\[
P_j(n)=\sum_{i=1}^{j}C_i(n)+T_j(n).
\]

For the final else branch, the cost is:

\[
P_{\mathrm{else}}(n)
=
\sum_{i=1}^{r}C_i(n)+T_{\mathrm{else}}(n),
\]

where \(r\) is the number of conditions before else.

The worst-case bound is the largest cost among feasible paths:

\[
T_{\mathrm{worst}}(n)=\max_j P_j(n).
\]

If each condition has \(O(1)\) cost and there is a fixed number of branches, the condition checks usually do not change the asymptotic order of the dominant branch body. Yet if a condition must scan data or perform an expensive calculation, that cost must not be ignored.

### Example: classification by thresholds

~~~text
if score >= 90:
    award("A")
else if score >= 75:
    award("B")
else if score >= 60:
    award("C")
else:
    award("D")
~~~

Each run awards only one result type. The conditions are checked sequentially until a true condition is encountered. If each comparison and award operation has constant cost, the entire construct is \(O(1)\).

Whether the first branch is selected frequently or the last branch is selected frequently, the worst-case bound remains constant because the number of conditions is fixed. Branch frequencies are needed only when analyzing expectation or empirical performance.

### switch and fall-through rules

A switch/case construct typically selects a branch based on the value of an expression:

~~~text
switch command:
    case "ADD":
        addItem()
        break
    case "REMOVE":
        removeItem()
        break
    default:
        reportUnknown()
~~~

If every case ends with break, return, or an equivalent branch-terminating mechanism, only one case body runs in that selection. The worst-case cost is the cost of evaluating the expression and selecting the case plus the cost of the most expensive case body among feasible cases.

Some languages allow fall-through: without break or a branch-terminating statement, execution can continue into the body of the next case. Then the case bodies are no longer completely mutually exclusive. One must read the exact language semantics and source code; one cannot merely see the switch keyword and assume every implementation executes exactly one body.

Even when cases are mutually exclusive, one should not assume case selection is always O(1). Some constructs may compile to jump tables or lookups, yet how it is implemented depends on the language, compiler, value domain, and number of cases. If guarantees are needed, use the specified cost or analyze the concrete implementation.

## 5. Two separate if statements can both execute

Consider the construct:

~~~text
if condition1:
    BLOCK-A()

if condition2:
    BLOCK-B()
~~~

This is not an if/else construct. After executing or skipping A, the program still evaluates condition2. If both conditions are true, both A and B run.

The cost can be expressed as:

\[
T(n)=C_1(n)+I_1T_A(n)+C_2(n)+I_2T_B(n),
\]

where \(I_i=1\) if the \(i\)-th condition is true and \(I_i=0\) if false. For a specific input, this expression tells exactly which statement bodies execute.

If both conditions can be true simultaneously, a worst-case bound can be:

\[
T_{\mathrm{worst}}(n)
=
O(C_1+C_2+T_A+T_B).
\]

If the second condition is always false whenever the first condition is true, the two bodies may be logically mutually exclusive, yet the code still checks both conditions. To rely on a mutual-exclusion relationship in reasoning, that relationship must be proven from the specification or input constraints.

### Example: two separate tasks

~~~text
if shouldCalculateSum:
    calculateSum(A)

if shouldFindMaximum:
    findMaximum(A)
~~~

If both flags are true, the program computes the sum and finds the maximum. For an array of \(n\) elements, each task linear, the total time when both execute is:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

This has the same asymptotic order as a single linear task, yet the operation count and actual running time are nearly double compared to running just one task. Big-O can obscure this constant-factor difference.

If one task costs \(\Theta(n^2)\) and the other costs \(\Theta(n)\), running both gives \(\Theta(n^2+n)=\Theta(n^2)\). When only one branch is selected, the chosen path determines the work of that run.

## 6. Direct comparison of the three constructs

| Construct | Blocks that can run in one pass | Cost formulation |
|---|---|---|
| Two sequential blocks | Both A and B | \(T_A+T_B\) |
| if/else | A or B | Condition cost plus one branch's cost |
| Two separate ifs | A, B, both, or neither | Sum costs of all blocks whose conditions are true |
| if/else if/else | Body of the first true branch | Costs of checked conditions plus chosen branch body |
| switch without fall-through | One selected case body | Case selection cost plus case body cost |

One point about asymptotic notation should be noted: for a finite number of blocks with non-negative costs, the sum and the maximum have the same order:

\[
\max(T_A,T_B)
\leq T_A+T_B
\leq 2\max(T_A,T_B).
\]

Therefore, when considering only Big-O in \(n\), the sum of a fixed number of functions usually has the same order as the largest function. Yet cost formulation must still reflect the actual control flow. The distinction matters greatly when computing operation counts, constants, expected time, a number of blocks growing with \(n\), or when blocks have required side effects.

## 7. Conditions also have a cost

A common mistake is counting only branch bodies while ignoring condition evaluation. This is valid only if conditions have constant cost or their cost has already been accounted for elsewhere.

Example:

~~~text
if contains(A, target):
    processResult()
~~~

If contains searches linearly on an \(n\)-element array, the condition alone takes \(O(n)\). One cannot conclude the entire construct is \(O(1)\) simply because processResult is a constant operation.

Total cost is:

\[
T(n)=T_{\mathrm{contains}}(n)+T_{\mathrm{process}}(n).
\]

If contains is \(O(n)\) and processing is \(O(1)\), the total is \(O(n)\).

### Multiple conditions in else-if

In an else-if chain, the last branch must pass through the preceding checks. If each condition is a linear search, there are \(r\) conditions, and each search can take \(O(n)\), then the path to the last branch can take \(O(rn)\).

If \(r\) is constant, the bound is still \(O(n)\). If \(r\) grows with \(n\), the cost can grow to \(O(rn)\), and the number of conditions cannot be treated as constant.

## 8. Short-circuit logical operators are a form of branching

In many languages, logical expressions using AND or OR operators are evaluated via short-circuiting:

- For A AND B, if A is false then B need not be evaluated.
- For A OR B, if A is true then B need not be evaluated.

Example:

~~~text
if index < length(A) AND A[index] == target:
    report(index)
~~~

The second condition is checked only when index is less than the length of A. This both saves work and prevents out-of-bounds index access.

Let \(T_A\) and \(T_B\) be the evaluation costs of the two parts. For AND, the time on a single evaluation is:

\[
T=T_A+
\begin{cases}
T_B,&A\text{ true},\\
0,&A\text{ false}.
\end{cases}
\]

In the worst case, if A is true and B is evaluated, the cost is \(T_A+T_B\). If A is often false, expected cost can be lower, yet the probability that A is true is needed to compute it.

Do not assume every language has the same evaluation order and short-circuit rules for all operators. Rely on the semantics of the language being used.

## 9. Expected cost of branches

A worst-case bound chooses the most expensive path among feasible paths. If the probability of each branch being selected is known, we can compute expected time.

For if/else, let \(p\) be the probability of choosing branch A. If the condition-checking cost is \(C\), the expected time is:

\[
\mathbb E[T]
=
C+pT_A+(1-p)T_B.
\]

For else-if, the probability of a later branch depends on all previous conditions being false. Therefore, path probabilities must be used, rather than treating all conditions as independent choices.

### Example: two branches with different frequencies

Suppose:

- Branch A runs in 1 time unit.
- Branch B runs in 100 time units.
- A is chosen with probability 0.9, B with probability 0.1.
- Condition-checking cost is ignored as a small constant.

Then:

\[
\mathbb E[T]
=0.9\cdot1+0.1\cdot100
=10.9.
\]

The worst-case bound is 100 units. The two numbers answer two different questions:

- The worst-case bound holds for every input in the domain.
- The expectation describes average time under the assumed distribution.

If the distribution changes, the expectation also changes. Average time cannot be inferred solely from the if/else structure.

### Two separate ifs and joint probability

For two separate if statements, let \(p_A=P(A\text{ true})\), \(p_B=P(B\text{ true})\). Since both conditions are checked, let \(C_A,C_B\) be the checking costs and \(T_A,T_B\) be the branch body costs when executed. The expected total time is:

\[
\mathbb E[T]
=\mathbb E[C_A]+\mathbb E[C_B]
+p_A\mathbb E[T_A\mid A]
+p_B\mathbb E[T_B\mid B].
\]

This formula remains true even when the two conditions are correlated, by linearity of expectation. However, the probability that both execute together is \(P(A\cap B)\), which matters when we want to know how often both tasks execute simultaneously or when analyzing shared resources.

## 10. Branches inside loops

When a conditional branch lies inside a loop, the cost must be computed across the iteration count and the path taken in each iteration.

### One mutually exclusive branch inside a loop

~~~text
for i = 1 to n:
    if condition(i):
        processA(i)
    else:
        processB(i)
~~~

Let \(T_A(i)\) and \(T_B(i)\) be the costs of the two bodies at iteration \(i\). Each iteration runs only one body. An upper bound for the total cost is:

\[
T(n)=O\left(
\sum_{i=1}^{n}
\max(T_A(i),T_B(i))
+nC
\right),
\]

with \(C\) bounding the per-iteration condition check cost. This is a safe bound; the exact worst case is the maximum over sequences of branches actually feasible across all iterations.

If each body has cost at most \(O(1)\), the total is \(O(n)\). If body A costs \(O(i)\) and body B costs \(O(1)\), the per-iteration worst-case bound can be:

\[
\sum_{i=1}^{n}O(i)=O(n^2).
\]

### Two separate ifs inside a loop

~~~text
for i = 1 to n:
    if conditionA(i):
        processA(i)

    if conditionB(i):
        processB(i)
~~~

Each iteration can run both A and B. A general bound is the sum of costs of both conditions and both bodies over all iterations:

\[
T(n)=
\sum_{i=1}^{n}
\left(C_A(i)+I_A(i)T_A(i)+C_B(i)+I_B(i)T_B(i)\right).
\]

In the worst case, if both conditions are true in every iteration, both bodies execute \(n\) times.

### Example

Suppose A scans an \(n\)-element list and B performs a constant update. If both conditions are true in every outer iteration, the total cost can be:

\[
n\cdot O(n)+n\cdot O(1)=O(n^2).
\]

If A and B are in an if/else, each iteration runs only one body. The worst-case bound still depends on the more expensive body, yet actual operations per iteration can be reduced significantly.

## 11. Nested branches and feasible paths

A branch can contain another branch:

~~~text
if A:
    if B:
        BLOCK-X()
    else:
        BLOCK-Y()
else:
    BLOCK-Z()
~~~

The feasible paths are:

1. A true, B true: run X.
2. A true, B false: run Y.
3. A false: run Z.

No path runs X, Y, and Z together in the same execution. The worst-case bound is the largest cost among the three paths, plus the corresponding conditions.

However, not every combination of conditions is necessarily feasible. For example, if B is true only when A is false according to the data specification, the path with A true and B true does not exist. During analysis, examine only paths that can occur on valid inputs.

A control-flow graph can help visualize this:

~~~text
          [Điều kiện A?]
             /     \
           đúng     sai
            |        |
       [Điều kiện B?] |
         /       \    |
       đúng      sai  |
        |          |  |
      [X]         [Y] [Z]
         \          | /
          \_________/
~~~

Each path from start to finish corresponds to a sequence of executed code blocks. The worst-case bound is the largest cost among valid paths, under the defined path model.

## 12. Return, break, and continue alter control flow

A branch body can end a function or end a loop early:

~~~text
for x in A:
    if x == target:
        return x
    process(x)
return NOT_FOUND
~~~

If the element is found early, the loop stops immediately. If not found, the algorithm traverses the entire array.

- Best case: \(\Theta(1)\), if the first element matches.
- Worst case: \(\Theta(n)\), if the last element matches or no element matches.

Here return prevents the remainder of the loop from executing. Ignoring this and adding the cost of every iteration for all inputs may yield only a worst-case bound without understanding early-stopping cases.

Similarly:

- break terminates the nearest enclosing loop.
- continue skips the rest of the current iteration and moves to the next iteration.
- return exits the current function.

When these statements appear in a branch, determine the exit point and which code can still run.

## 13. Procedure for analyzing a branching structure

When reading code with multiple conditionals, follow these steps:

1. **Sketch the control structure:** identify sequential blocks, mutually exclusive branches, separate if statements, and loops.
2. **List paths:** note which statement bodies can execute together.
3. **Check feasibility:** eliminate condition combinations that cannot occur under the input domain.
4. **Calculate condition costs:** do not assume every check is \(O(1)\).
5. **Calculate branch body costs:** determine loop counts, function calls, data accesses, and allocations.
6. **Add sequential blocks:** every block along the same path must be counted.
7. **Take maximum for worst-case guarantees:** compare costs across feasible paths.
8. **Compute expectation if a distribution exists:** use path probabilities and corresponding costs.
9. **Account for early-exit statements:** determine whether return, break, or continue skips any part.
10. **Simplify asymptotically last:** drop constants and lower-order terms only after obtaining the right cost expression.

## 14. Common errors

- **Treating two separate if statements like if/else.** Both conditions can be true and both bodies can run.
- **Adding the costs of all bodies in an if/else.** In one execution, only one branch body is selected.
- **Ignoring condition costs.** Conditions may contain searches, traversals, or expensive function calls.
- **Forgetting the order of else-if.** Later branches must pay the cost of evaluating prior conditions as false.
- **Taking the maximum of bodies while forgetting condition prefixes.** The path to the last branch may have to check many conditions.
- **Assuming every combination of conditions is feasible.** Input constraints may rule out certain paths.
- **Forgetting a branch sits inside a loop.** A body's cost must be multiplied or summed over the actual iteration count.
- **Ignoring return, break, and continue.** These statements can end early or skip code segments.
- **Using a worst-case bound to describe average time.** Expectation requires stating a distribution or path probabilities.
- **Assuming sum and maximum always have different asymptotic orders.** For a fixed number of blocks and non-negative costs, the sum has the same order as the maximum, though actual operation counts differ.

## 15. Self-check

### Question 1

Two blocks A and B run sequentially, with running times \(\Theta(n)\) and \(\Theta(n^2)\) respectively. What is the total time?

**Answer:** \(\Theta(n+n^2)=\Theta(n^2)\), because both blocks execute and the quadratic block dominates.

### Question 2

An if/else construct has branch A costing \(O(n)\), branch B costing \(O(n^2)\), and condition costing \(O(1)\). What is the worst-case bound?

**Answer:** \(O(n^2)\), because each pass runs only one branch and branch B has the larger cost.

### Question 3

Two separate if statements can both be true. If each body costs \(\Theta(n)\), how much does the case where both are true cost?

**Answer:** \(\Theta(n)+\Theta(n)=\Theta(n)\) asymptotically, yet with greater work and constant factor than running only one body.

### Question 4

In an else-if chain, why can the cost of reaching the third branch include three condition checks?

**Answer:** Because to enter the third branch, the first two conditions must evaluate to false, and then the third condition is evaluated. The path cost includes all three checks plus the third branch body.

### Question 5

A loop has \(n\) iterations. Each iteration contains two separate if statements, each body costing up to \(O(n)\). What is the worst-case bound of the entire loop?

**Answer:** If both conditions can be true in every iteration, each iteration can cost \(O(n)+O(n)=O(n)\); over \(n\) iterations, the total is \(O(n^2)\), not counting condition costs if those are more expensive.

## Conclusion

When analyzing branches, it is essential to identify accurately which code blocks can execute together in a single run. Sequential blocks must have their costs added; bodies in if/else or else-if are mutually exclusive choices, so the worst-case bound takes the cost of the largest feasible path and adds the conditions checked along that path. Separate if statements can all be true, so every triggered body must be counted. When combining branches with loops, early-exit statements, and path probabilities, we must count the work along each execution path accurately before simplifying with asymptotic notation.
