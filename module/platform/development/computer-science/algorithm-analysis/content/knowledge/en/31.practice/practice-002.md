# Writing exact cost functions before simplifying with asymptotic notation

*Chapter: Capstone Practice*

When analyzing running time, we often want to conclude whether an algorithm has complexity \(O(n)\), \(O(n\log n)\), or \(O(n^2)\). Yet to reach that conclusion on solid grounds, we first need to construct the **cost function** from the operations the program performs. This function describes the operation count in terms of input size, preserving the necessary components to verify the counting, and only then is simplified using asymptotic notation.

The proper workflow has two phases:

1. **Modeling and counting:** identify the input size, cost unit, execution count of each operation, and assumptions.
2. **Asymptotic simplification:** sum the components, use finite sums or recurrence relations to obtain an expression for \(T(n)\), and only then drop constants and lower-order terms.

For example, with a loop running \(n\) times, one should not see a single loop and immediately write \(O(n)\). Count the initialization, condition checks, loop body executions, variable updates, and exit. If the loop body has cost depending on \(i\), sum the cost of each iteration rather than multiplying \(n\) by a constant.

This lesson belongs to module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies algorithm correctness, time, and space via asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; at the same time, it combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales. Writing an explicit cost function is the bridge connecting pseudocode, computational models, and asymptotic conclusions.

## 1. What is a cost function?

The cost function \(T(n)\) describes the amount of resources an algorithm uses when the input size is \(n\). In this lesson, we primarily examine elementary operation counts as a proxy for running time.

A cost function may include:

- Number of variable assignments.
- Number of comparisons.
- Number of counter increments or decrements.
- Number of arithmetic operations.
- Number of element or data-field accesses.
- Function call and return costs.
- Cost of recursive calls.

It is not always necessary to count every machine operation at the finest level of detail. What matters is choosing a consistent model, stating clearly which operations are treated as unit cost or given separate costs, and applying the same model throughout the entire analysis.

For example, if assignment, comparison, and addition are all considered constant cost, we can group them into constants \(c_1,c_2,\ldots\). If operations on large integers have varying bit lengths, we need costs depending on operand size rather than treating every addition as constant.

## 2. Identifying input size before counting

The variable \(n\) must represent input size, not necessarily the numeric value of a variable.

For example:

- For arrays, \(n\) is usually the number of elements.
- For strings, \(n\) is usually the number of characters or bytes.
- For graphs, at least the number of vertices \(V\) and edges \(E\) are needed.
- For matrices, two dimensions \(m,n\) may be needed.
- For very large integers, the natural size is the bit count \(b=\lfloor\log_2|x|\rfloor+1\), not the value \(|x|\).
- For trees, the size can be node count, height, or both if the algorithm depends on structure.

If the input has multiple parameters, the cost function should keep them:

\[
T(n,m),\qquad T(V,E),\qquad T(m,n).
\]

Only when there is a known relationship between parameters or when examining a specific input family should they be replaced by a single variable. For instance, a simple graph has \(E=O(V^2)\), whereas a sparse graph may have \(E=O(V)\). Writing \(T(V,E)\) first preserves this information.

## 3. Choosing a cost model

Before counting, decide what counts as an operation.

**Elementary operation model:** each assignment, comparison, addition, array access, or other operation is assigned a constant cost. We can set:

\[
\operatorname{cost}(\text{assignment})=c_a,
\quad
\operatorname{cost}(\text{comparison})=c_c,
\]

\[
\operatorname{cost}(\text{addition})=c_+,
\quad
\operatorname{cost}(\text{array access})=c_m.
\]

**RAM model:** fixed-width word operations are treated as \(O(1)\). This model fits when data and operands stay within machine word limits.

**Bit model:** cost depends on the bit length of operands. For instance, adding two \(b\)-bit integers takes \(O(b)\) bit operations under the standard algorithm.

**I/O model:** when data exceeds main memory, count the number of data blocks transferred between storage tiers.

An analysis is meaningful only when its conclusion matches the chosen model. Do not count large-integer addition as constant in the bit model if the number length grows with \(n\).

## 4. Writing a cost function from pseudocode

For each piece of code, a table can be used:

| Component | Execution count | Cost per execution | Total cost |
|---|---:|---:|---:|
| Initialization | \(N_0(n)\) | \(c_0\) | \(c_0N_0(n)\) |
| Condition check | \(N_1(n)\) | \(c_1\) | \(c_1N_1(n)\) |
| Loop body | \(N_2(n)\) | \(c_2\) | \(c_2N_2(n)\) |
| Update | \(N_3(n)\) | \(c_3\) | \(c_3N_3(n)\) |
| Termination/return | \(N_4(n)\) | \(c_4\) | \(c_4N_4(n)\) |

Then:

\[
T(n)=\sum_{j=0}^{4}c_jN_j(n).
\]

The \(c_j\) are positive constants under the model. The \(N_j(n)\) are execution counts derived from program structure.

It is unnecessary to assign a separate constant to every statement if multiple operations can be grouped. The table helps avoid omissions and clarifies why each term appears.

## 5. Example 1: a linear loop

Consider the pseudocode:

~~~text
sum = 0
for i = 1 to n:
    sum = sum + A[i]
return sum
~~~

Assume:

- Initializing sum costs \(c_0\).
- Initializing \(i=1\) costs \(c_1\).
- Each condition check costs \(c_2\).
- The loop body involves access, addition, and assignment, totaling cost \(c_3\).
- Each increment of \(i\) costs \(c_4\).
- Returning costs \(c_5\).

Under the convention that the loop checks the condition one extra time upon exiting:

| Operation | Count |
|---|---:|
| Initial sum assignment | 1 |
| Initialize \(i=1\) | 1 |
| Condition check | \(n+1\) |
| Loop body | \(n\) |
| Increment \(i\) | \(n\) |
| Return | 1 |

Cost function:

\[
T(n)=c_0+c_1+c_2(n+1)+c_3n+c_4n+c_5.
\]

Algebraic simplification:

\[
T(n)=(c_2+c_3+c_4)n
+(c_0+c_1+c_2+c_5).
\]

Since the costs are positive constants:

\[
T(n)=\Theta(n).
\]

The key point is that we conclude \(\Theta(n)\) only after verifying that the loop body has constant cost.

## 6. Loops with index-dependent body cost

Consider:

~~~text
for i = 1 to n:
    process(i)
~~~

Suppose processing at iteration \(i\) takes \(i\) units of work, such as sequentially processing the first \(i\) elements. The total loop-body cost is not \(cn\), but rather:

\[
T_{\mathrm{body}}(n)
=c\sum_{i=1}^{n}i.
\]

Using the formula:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
\]

we get:

\[
T_{\mathrm{body}}(n)
=c\frac{n(n+1)}2
=\Theta(n^2).
\]

If we saw a single loop and concluded linear time, we would miss the growing cost of the loop body.

## 7. Example 2: two independent nested loops

Consider:

~~~text
for i = 1 to n:
    for j = 1 to m:
        work()
~~~

The body is called \(m\) times for each value of \(i\), and there are \(n\) values of \(i\). Total calls:

\[
N_{\mathrm{work}}(n,m)
=\sum_{i=1}^{n}\sum_{j=1}^{m}1
=nm.
\]

If the body cost is \(c_w\):

\[
T_{\mathrm{body}}(n,m)=c_wnm.
\]

Loop check and update costs are of order at most \(nm+n+m\), so:

\[
T(n,m)=\Theta(nm)
\]

when both parameters can grow.

If \(m=n\), we have \(\Theta(n^2)\). If \(m\) is a constant independent of \(n\), cost in \(n\) is \(\Theta(n)\). Thus keeping both parameters until their relationship is understood is essential.

## 8. Example 3: triangular loop

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

For each \(i\), the inner loop runs \(i\) times. Total body calls:

\[
N_{\mathrm{work}}(n)
=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

If each call has cost \(c_w\):

\[
T_{\mathrm{body}}(n)
=c_w\frac{n(n+1)}2.
\]

Loop control operations also total the same order \(n^2\). Therefore:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Do not count the inner loop as running \(n\) times in every outer iteration; the upper bound of \(j\) varies with \(i\).

## 9. Example 4: exponentially dependent loop

Consider:

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

After \(k\) updates:

\[
i=2^k.
\]

The loop stops when \(2^k>n\). The number of body executions is:

\[
k=\lfloor\log_2 n\rfloor+1.
\]

If each iteration has constant cost \(c\), the cost function takes the form:

\[
T(n)=c_0+c_1(\lfloor\log_2n\rfloor+1)+c_2(\lfloor\log_2n\rfloor+1)+c_3,
\]

with constants representing initialization, checking, body, updating, and termination. Hence:

\[
\boxed{T(n)=\Theta(\log n).}
\]

This is an example where the iteration count is deduced by solving an inequality on a variable's value, rather than counting from 1 to \(n\).

## 10. Example 5: nested loops whose total is only linear

Consider:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        work()
    i = 2 * i
~~~

The values of \(i\) are:

\[
1,2,4,8,\ldots,2^k\le n.
\]

Total body calls:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1.
\]

Since \(2^k\le n<2^{k+1}\):

\[
2^{k+1}-1<2n+1.
\]

The sum is also at least of order \(n\), so:

\[
\boxed{T(n)=\Theta(n).}
\]

Two nested loops do not automatically yield \(O(n^2)\). One must compute the total number of times the body actually executes.

## 11. Example 6: linear outer loop, logarithmic inner loop

Consider:

~~~text
for i = 1 to n:
    j = 1
    while j <= n:
        work()
        j = 2 * j
~~~

The inner loop runs \(\lfloor\log_2n\rfloor+1\) times for each \(i\). There are \(n\) outer iterations:

\[
N_{\mathrm{work}}(n)
=n(\lfloor\log_2n\rfloor+1).
\]

Therefore:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Here the inner loop is reinitialized for each outer iteration, so the logarithmic cost is multiplied by \(n\).

## 12. Decreasing loops

Consider:

~~~text
i = n
while i > 0:
    work()
    i = floor(i / 2)
~~~

Values of \(i\) are approximately:

\[
n,\frac n2,\frac n4,\ldots,1.
\]

After \(k\) halvings, the value does not exceed \(n/2^k\). The loop stops after \(\Theta(\log n)\) steps:

\[
T(n)=\Theta(\log n).
\]

If updated by subtracting 1 instead of halving, the iteration count is \(n\), leading to \(\Theta(n)\). The update operation must be analyzed accurately.

## 13. Conditional statements and input cases

Consider:

~~~text
if condition(A):
    branch_one()
else:
    branch_two()
~~~

Let:

- \(C(n)\): cost of evaluating the condition.
- \(T_1(n)\): cost of branch one.
- \(T_2(n)\): cost of branch two.

For a specific input:

\[
T(n)=C(n)+
\begin{cases}
T_1(n),&\text{if condition is true},\\
T_2(n),&\text{if condition is false}.
\end{cases}
\]

Worst-case:

\[
T_{\mathrm{worst}}(n)
=C(n)+\max\{T_1(n),T_2(n)\}.
\]

Best-case:

\[
T_{\mathrm{best}}(n)
=C(n)+\min\{T_1(n),T_2(n)\}
\]

in the case where both branches can occur for the size \(n\) under consideration.

Average-case requires probabilities or an input distribution:

\[
\mathbb E[T(n)]
=C(n)+p(n)T_1(n)
+(1-p(n))T_2(n),
\]

if \(p(n)\) is the probability branch one is taken and costs are defined under the corresponding model.

Do not take the arithmetic mean of two branches without probabilistic assumptions.

## 14. Loops with early break or return

Consider linear search:

~~~text
for i = 1 to n:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

If the sought element is at the first position, only one element check is needed. If no element matches, the algorithm checks all \(n\) elements.

Thus:

\[
T_{\mathrm{best}}(n)=\Theta(1),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n).
\]

If average-case is desired, one must know the position probability distribution or the probability of non-existence. For example, if target definitely exists and every position is equally likely, the expected number of checks is:

\[
\mathbb E[K]=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

## 15. Loops with varying body cost

Consider:

~~~text
for i = 1 to n:
    process_prefix(A, i)
~~~

Suppose processing at iteration \(i\) takes \(ai+b\) operations. Then:

\[
T(n)=c_0+\sum_{i=1}^{n}(ai+b)+c_1n+c_2,
\]

where \(c_0,c_1,c_2\) collect control and termination costs.

Expanding:

\[
T(n)=c_0
+a\sum_{i=1}^{n}i
+bn+c_1n+c_2.
\]

Substituting the sum:

\[
T(n)=\frac a2n(n+1)+(b+c_1)n+(c_0+c_2).
\]

If \(a>0\):

\[
T(n)=\Theta(n^2).
\]

Writing the sum first helps pinpoint the exact source of the quadratic term.

## 16. Common finite sums

Several formulas frequently used when writing cost functions:

| Series | Sum | Asymptotic order |
|---|---|---|
| \(1+1+\cdots+1\) (\(n\) terms) | \(n\) | \(\Theta(n)\) |
| \(1+2+\cdots+n\) | \(\frac{n(n+1)}2\) | \(\Theta(n^2)\) |
| \(1^2+2^2+\cdots+n^2\) | \(\frac{n(n+1)(2n+1)}6\) | \(\Theta(n^3)\) |
| \(1+2+4+\cdots+2^k\) | \(2^{k+1}-1\) | \(\Theta(2^k)\) |
| \(1+\frac12+\cdots+\frac1n\) | \(H_n\) | \(\Theta(\log n)\) |
| \(\sum_{i=1}^{n}i\log i\) | No closed form needed for order | \(\Theta(n^2\log n)\) |

When a sum is hard to evaluate exactly, comparison, integrals, or upper/lower bounds can determine its order. Still, keep the sum in explicit form before applying simplification techniques.

## 17. Nested loops with dependent bounds

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            work()
~~~

Number of body calls:

\[
N(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\sum_{k=1}^{j}1.
\]

Compute the innermost sum:

\[
\sum_{k=1}^{j}1=j.
\]

Hence:

\[
N(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\sum_{i=1}^{n}\frac{i(i+1)}2.
\]

Expanding:

\[
N(n)=\frac12\left(\sum_{i=1}^{n}i^2+\sum_{i=1}^{n}i\right).
\]

Since the sum of squares has order \(\Theta(n^3)\):

\[
\boxed{N(n)=\Theta(n^3).}
\]

This is a systematic analysis for three loops with dependent bounds, instead of counting the outer loop and multiplying mechanically.

## 18. Recursion: write the recurrence before solving

For recursive algorithms, the cost function is typically described via a recurrence relation.

Example counting down from \(n\) to 1:

~~~text
countdown(n):
    if n <= 0:
        return
    work()
    countdown(n - 1)
~~~

For \(n>0\):

\[
T(n)=T(n-1)+c,
\qquad T(0)=c_0.
\]

Expanding:

\[
T(n)=T(0)+cn.
\]

Therefore:

\[
T(n)=\Theta(n).
\]

The crucial step is building the recurrence from the number of child calls and the work outside calls. Do not solve a recurrence before accurately determining the recursive structure.

## 19. Divide-and-conquer and recurrences

Consider an algorithm dividing a problem into two equal parts, solving both, and combining in linear time:

~~~text
divide_solve(n):
    if n <= 1:
        return
    divide_solve(n / 2)
    divide_solve(n / 2)
    combine(n)
~~~

Cost function:

\[
T(n)=2T(n/2)+cn,
\qquad T(1)=d.
\]

A recursion tree can be used:

- Level 0 has cost \(cn\).
- Level 1 has two nodes, each costing \(cn/2\), still totaling \(cn\).
- Each level has total cost \(cn\).
- There are \(\log_2 n\) levels before reaching the leaves.

Total:

\[
T(n)=cn\log_2n+O(n)
=\Theta(n\log n).
\]

This example shows that a cost function needs to be built completely from the number of subproblems and the combine cost.

## 20. Recursion cost is more than the function body

When analyzing a recursive function, include:

- Number of child calls.
- Size of each subproblem.
- Cost of splitting the input.
- Cost of combining results.
- Cost of checking the stopping condition.
- Cost of creating stack frames and saving state if included in the model.

For example, if a function contains two child call statements yet only one branch executes conditionally, worst-case and best-case recurrences can differ.

If two child calls run in parallel, work sums the costs of both; depth follows the longest branch plus dependent combine work. Do not use the same recurrence for work and depth under a parallel model.

## 21. Data structure access costs

A single line of code might not have constant cost across all data structures.

For example:

- Accessing an array element by index is usually \(O(1)\) in the RAM model.
- Searching for an element in a linked list is \(O(n)\).
- Searching in a balanced search tree is \(O(\log n)\).
- Inserting into a hash table is usually \(O(1)\) expected, though worst-case can be \(O(n)\) depending on implementation and hashing assumptions.

Consider:

~~~text
for i = 1 to n:
    search_in_linked_list(L, key[i])
~~~

If each search must traverse up to \(n\) nodes, worst-case total:

\[
T(n)=n\cdot O(n)=O(n^2).
\]

Mistaking the search operation for \(O(1)\) breaks the cost function right at the loop-body counting step.

## 22. Analyzing space alongside time

The time cost function \(T(n)\) does not fully describe resource usage. A separate space function \(S(n)\) or \(M(n)\) is needed.

Space may consist of:

- Memory storing input.
- Memory storing output.
- Auxiliary variables and data structures.
- Recursion stack.
- Buffers or queues.
- Data copies created in intermediate steps.

For instance, merge sort takes \(\Theta(n\log n)\) time in the comparison model and typically requires \(\Theta(n)\) auxiliary space for the merge array, along with \(O(\log n)\) recursion stack.

Reporting only \(T(n)\) cannot determine whether an algorithm fits within memory limits.

## 23. Best-case, worst-case, and average-case in cost functions

For a given size \(n\), there can be many different inputs. Let \(T(I)\) be the cost on instance \(I\).

Worst-case:

\[
T_{\mathrm{worst}}(n)
=\max_{|I|=n}T(I).
\]

Best-case:

\[
T_{\mathrm{best}}(n)
=\min_{|I|=n}T(I).
\]

Average-case over distribution \(D_n\):

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{I\sim D_n}[T(I)].
\]

Average-case is not determined from pseudocode alone; an input distribution must be stated. An algorithm with \(\Theta(n^2)\) worst-case can still have \(\Theta(n\log n)\) average-case under a suitable distribution, but that must be proved or analyzed under that model.

## 24. Simplifying the cost function with asymptotic notation

Only after constructing the cost function do we simplify it.

Example:

\[
T(n)=7n^2+4n\log n+12n+9.
\]

When \(n\) is sufficiently large, the term \(n^2\) grows faster than \(n\log n\), \(n\), and constants. Hence:

\[
T(n)=\Theta(n^2).
\]

If:

\[
T(n)=3n\log n+100n+500,
\]

then:

\[
T(n)=\Theta(n\log n).
\]

Dropping constants and lower-order terms only serves to describe growth rate for large \(n\). Those components can still matter for small inputs or when comparing practical performance.

## 25. Simplification rules to remember

For nonnegative functions and sufficiently large \(n\):

- \(an+b=\Theta(n)\) if \(a>0\).
- \(an^2+bn+c=\Theta(n^2)\) if \(a>0\).
- \(n^2+n\log n=\Theta(n^2)\).
- \(n\log n+n=\Theta(n\log n)\).
- \(\log_a n=\Theta(\log_b n)\) for fixed \(a,b>1\).
- \(n^k=o(n^{k+1})\) for fixed \(k\).
- \(a^n\) grows faster than every polynomial \(n^k\) for fixed \(a>1\).

When simplifying, verify that the leading coefficient is genuinely positive and does not cancel out. For operation-count cost functions, terms are usually nonnegative so the highest-order term dominates.

## 26. Why not simplify too early?

If you look at the code:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

and immediately simplify to \(O(n^2)\), the conclusion may be right, but you have not yet established:

- Total number of body executions.
- Inner loop check cost.
- Whether any operation depends on the index.
- Whether the bound is worst-case or for all inputs.
- Whether multiple parameters exist.

Writing:

\[
T(n)=c_0+\sum_{i=1}^{n}(c_1+c_2i+c_3)
\]

makes clear that each outer iteration costs \(c_2i\) and the total is quadratic. An explicit function is also easy to update if the loop body changes.

## 27. Common mistakes when writing cost functions

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only the outer loop | Misses inner loop iteration counts | Write nested sums |
| Assuming loop body always has constant cost | Misses index- or structure-dependent operations | Analyze body cost separately |
| Omitting the final check | Wrong exact function, sometimes off in fine analysis | Count \(n+1\) checks for standard loops |
| Confusing dependent bounds with fixed bounds | Miscomputes execution counts | Write each loop's bound in terms of outer variables |
| Multiplying call count by unjustified average cost | Wrong average-case | State distribution or use worst-case |
| Simplifying before summing terms | Hard to check or drops components | Build complete function before simplifying |
| Treating data structure search as \(O(1)\) | Can underestimate running time | Use exact operation cost |
| Using \(n\) as size for all input types | Drops important parameters | Keep \(n,m,V,E,b\) as needed |
| Using RAM model for arbitrary-precision integers | Misses bit growth | Use bit complexity |
| Equating time and space | Misses resource constraints | Write \(T(n)\) and \(S(n)\) separately |
| Treating every nested loop as quadratic | Wrong for geometric sums or dependent bounds | Compute actual sum |
| Confusing worst-case with average-case | Conclusion out of scope | State analysis type and assumptions |

## 28. Practice workflow from pseudocode to asymptotic notation

For each algorithm, proceed in order:

1. **Describe the input.** Identify \(n\), \(m\), \(V\), \(E\), bit length, or needed parameters.
2. **Choose the model.** RAM, bit, I/O, or another cost model.
3. **Choose elementary operations.** Assignments, comparisons, additions, accesses, function calls, or weighted operations.
4. **Mark structures.** Sequence, loops, branches, recursion, nested loops.
5. **Count occurrences.** Write counts for initialization, checking, body, update, and termination.
6. **Analyze the body.** Determine if body cost is constant or index/input-dependent.
7. **Write sums or recurrences.** Do not skip varying bounds.
8. **Identify the case.** Best, worst, or average; state distribution if using expectation.
9. **Sum costs.** Symbolic constants can be retained for easy verification.
10. **Simplify.** Use finite sums, recursion trees, or suitable theorems.
11. **Compute space separately.** Write \(S(n)\) if needed.
12. **Check with small examples.** Try \(n=1,2,3\) to confirm counts.
13. **Cross-check empirically.** Measure time to test the model; do not substitute benchmarks for proof.

## 29. Synthesis example: counting pairs summing to K

Given an array \(A\) of \(n\) elements. Count the number of index pairs \(i<j\) such that:

\[
A[i]+A[j]=K.
\]

### Approach 1: two loops

~~~text
count_pairs(A, K):
    count = 0
    for i = 1 to n:
        for j = i + 1 to n:
            if A[i] + A[j] == K:
                count = count + 1
    return count
~~~

Number of pair checks:

\[
\sum_{i=1}^{n}(n-i)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Each pair takes a constant number of operations under the RAM model:

\[
T_1(n)=c_0+c_1n+c_2\frac{n(n-1)}2+c_3.
\]

Therefore:

\[
T_1(n)=\Theta(n^2).
\]

Auxiliary space is \(O(1)\), excluding the input array.

### Approach 2: hash table

Scan the array once; for each \(x=A[i]\), check whether \(K-x\) has appeared and then add \(x\) to the hash table.

~~~text
count_pairs_hash(A, K):
    seen = empty hash table
    count = 0
    for x in A:
        if K - x is in seen:
            count = count + frequency(seen, K - x)
        add_one(seen, x)
    return count
~~~

If hash table lookup and update have \(O(1)\) expected cost, we have:

\[
T_2(n)=\Theta(n)
\]

in the corresponding expected-time model and \(O(n)\) auxiliary space. The worst-case of a hash table can differ depending on hashing assumptions and implementation.

Both approaches solve the same problem with a time/space trade-off. Writing the cost function before simplifying clarifies the pair count and the hash table's expectation assumptions.

## 30. Self-check exercises

### Exercise 1

A loop from 1 to \(n\) has a body performing 5 elementary operations. Ignoring control overhead, how much does the body contribute to the cost function?

**Answer:**

\[
5n.
\]

### Exercise 2

For two loops:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

How many times is the body called?

**Answer:**

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

### Exercise 3

A while loop starts at \(i=1\) and doubles \(i\) each time until exceeding \(n\). What is the asymptotic order of iterations?

**Answer:** \(\Theta(\log n)\).

### Exercise 4

Why can two nested loops take only \(\Theta(n)\)?

**Answer:** If the total number of body executions is a geometric series \(1+2+\cdots+2^k\) with \(2^k\le n\), the sum is less than \(2n+1\), hence \(\Theta(n)\).

### Exercise 5

A loop calls linear search on a linked list of length \(n\) exactly \(n\) times. What is the worst-case?

**Answer:** Each search is \(O(n)\), repeated \(n\) times gives \(O(n^2)\) total; if each call must perform a full linear traversal, the bound is \(\Theta(n^2)\).

### Exercise 6

For the recurrence \(T(n)=2T(n/2)+cn\), what is the order of the solution?

**Answer:** \(\Theta(n\log n)\), because each level of the recursion tree has total work \(\Theta(n)\) and there are \(\Theta(\log n)\) levels.

### Exercise 7

Why keep \(T(n,m)\) rather than immediately writing \(T(n)\) for a loop with \(n\) outer iterations and \(m\) inner iterations?

**Answer:** Because \(m\) might be fixed, equal to \(n\), or grow by another law. Keeping two parameters accurately expresses the dependency before applying any relation between them.

## 31. Conclusion

For verifiable complexity analysis, start from the cost function rather than starting from an \(O(\cdot)\) label. Determine input size and computation model; choose elementary operations; count initializations, checks, loop bodies, updates, and exits; write sums or recurrences for iterative and recursive structures; distinguish best-case, worst-case, and average-case. When a loop body has cost depending on indices or data structures, sum the actual cost of every execution.

Only after obtaining an expression for \(T(n)\) should you simplify by keeping the fastest-growing term and dropping constants under asymptotic notation. Keep multiple parameters when input has multiple dimensions, use the bit model when operand lengths vary, and build a separate space function. An explicit cost function explains the source of the conclusion, supports verification on small examples, and enables comparison with experiments without mistaking measurements for proof.
