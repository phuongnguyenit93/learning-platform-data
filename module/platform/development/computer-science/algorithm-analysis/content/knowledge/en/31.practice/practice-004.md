# Deriving recurrences from code rather than guessing by algorithm name

To analyze a recursive program, we must read how the program actually calls itself. Algorithm names like binary search, divide and conquer, or tree traversal only suggest a structure; they do not by themselves dictate the recurrence. A function named “binarySearch” can still call two branches due to an implementation bug. A function named “sort” may call one branch, multiple branches, or loop over many elements before each call.

Recurrences must be derived from source code by identifying input size, stopping conditions, number of child calls, size of each call, and work performed at the current call. Only then should we solve the recurrence to find its growth rate. This lesson presents a workflow applicable to pseudocode, real code, and unbalanced recursive variants.

## 1. What does a recurrence describe?

A time recurrence expresses the total cost of a call in terms of the costs of smaller calls. With input size \(n\), a common form is:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+g(n),
\]

where:

- \(T(n)\) is the time of the current call.
- \(k\) is the number of recursive calls executed.
- \(n_i\) is the input size of the \(i\)-th child call.
- \(g(n)\) is total work at the current call, excluding time inside child calls.

If there are \(a\) child calls of equal size \(n/b\), we obtain the familiar balanced-split form:

\[
T(n)=aT(n/b)+g(n).
\]

Not every program has this form. A program may call \(T(n/3)\) and \(T(2n/3)\), recurse on \(n-1\), or recompute the same state multiple times.

A recurrence is not another name for complexity. It is an equation describing how the cost at the current size depends on smaller costs. We must write the right equation before applying recursion trees, substitution, the Master theorem, or other tools.

## 2. Workflow for reading code and deriving a recurrence

For each recursive function, proceed in the following order:

1. **Choose the size parameter.** Identify the quantity \(n\) measuring a call's input size: element count, string length, vertex count, bit count, or another suitable quantity.
2. **Find the stopping conditions.** State clearly when the function stops recursing and the cost of the base case.
3. **Count executed child calls.** Read all branches and loops containing recursive calls; distinguish calls that always run from calls running only under a condition.
4. **Compute each child call's size.** Base this on the actual arguments passed, not on the function name or comments.
5. **Count work outside child calls.** Analyze loops, data splitting, comparisons, copying, allocations, and combining results.
6. **Write the recurrence.** Add the cost at the current node to the costs of the executed child calls.
7. **Select the analysis type.** Determine whether worst-case, best-case, average-case, or expected under randomness is needed.
8. **Verify the model.** Check the recurrence against a few small sizes, then solve the equation.

A checklist table helps avoid omissions:

| Question | What to record |
|---|---|
| Size parameter | What quantity does \(n\) measure? |
| Base case | Stopping condition and cost |
| Call count | How many calls actually execute? |
| Child sizes | \(n_1,n_2,\ldots,n_k\) |
| Work at node | \(g(n)\) |
| Analysis type | Worst, best, average, or expected |
| Result | Recurrence and asymptotic solution |

## 3. Choosing the right size parameter

This is the first step and is often overlooked. A function may accept many arguments, yet not every argument represents the problem size.

### 3.1. Arrays

For an array segment from index \(l\) to \(r\), size is usually:

\[
n=r-l+1.
\]

If the function recurses on \([l,m]\), the child size is \(m-l+1\). If it calls on \([m+1,r]\), the child size is \(r-m\).

Do not assume both segments have exactly \(n/2\) elements. Examine the formula choosing \(m\), rounding behavior, and whether empty segments can be called.

### 3.2. Strings

For a substring from \(l\) to \(r\), size is typically the length \(r-l+1\). If each call drops one leading character, size decreases by one. If splitting the string in half, size is roughly \(n/2\).

### 3.3. Integers

For integer algorithms, the appropriate size is usually the bit count:

\[
n=\lfloor\log_2 x\rfloor+1.
\]

For instance, halving the value \(x\) does not equate to reducing bit size by one in all cases; convert to the bit parameter to model step counts accurately.

### 3.4. Graphs and data structures

For graphs, two parameters \(V\) and \(E\)—number of vertices and edges—may be required. Using only one parameter \(n\) can lose information when cost depends heavily on edge count.

For trees, size can be the subtree node count or tree height. These two parameters are not interchangeable across all structures. Trees of the same height can have vastly different node counts.

## 4. Identifying stopping conditions from code

A stopping condition is a branch returning a result without further recursion. Example:

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

When \(n=0\), the function returns a constant. Therefore:

\[
T(0)=\Theta(1).
\]

If the base case processes at most \(c\) elements, for constant \(c\), the base cost remains \(\Theta(1)\) in the elementary-operation model.

Some programs have multiple stopping conditions:

~~~text
PROCESS(n):
    if n <= 1:
        return
    if n <= 32:
        DIRECT_METHOD(n)
        return
    ...
~~~

Here, the \(n\le32\) part uses a direct algorithm. Because 32 is constant, the cost of this branch can be viewed as constant in \(n\), assuming each per-element operation has constant cost.

If the threshold varies with \(n\), memory, or another parameter, do not automatically treat it as constant.

## 5. Counting executed recursive calls

Counting call statements in code is not enough. One must determine whether each statement runs in every invocation.

### 5.1. One unconditional call

~~~text
F(n):
    if n <= 1:
        return
    F(n - 1)
~~~

Each non-base call makes exactly one child call. The recurrence has the form:

\[
T(n)=T(n-1)+\Theta(1).
\]

### 5.2. Two sequential calls

~~~text
G(n):
    if n <= 1:
        return
    G(n - 1)
    G(n - 1)
~~~

Both calls execute. Thus:

\[
T(n)=2T(n-1)+\Theta(1).
\]

Two sequential calls still sum the time of both. “Sequential” does not mean counting only the first call.

### 5.3. Two mutually exclusive branches

~~~text
H(n, x):
    if n <= 1:
        return
    if x:
        H(n - 1, x)
    else:
        H(n - 2, x)
~~~

Only one branch runs per call. Do not write \(2T(n-1)\). The recurrence depends on the chosen branch:

\[
T(n)=
\begin{cases}
T(n-1)+\Theta(1),&\text{if }x\text{ is true},\\
T(n-2)+\Theta(1),&\text{if }x\text{ is false}.
\end{cases}
\]

If \(x\) depends on data, worst-case and best-case can differ.

### 5.4. Call inside a loop

~~~text
J(n):
    if n <= 1:
        return
    for i = 1 to n:
        J(n - 1)
~~~

The loop makes \(n\) calls, each of size \(n-1\):

\[
T(n)=nT(n-1)+\Theta(n).
\]

This is not \(T(n-1)+\Theta(n)\). Each loop iteration triggers a new recursion subtree.

## 6. Separating node work from recursive cost

Once child calls are identified, count the remaining work at the current call. Call this work \(g(n)\).

Example:

~~~text
COUNT(A, n):
    if n <= 1:
        return 1
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total + COUNT(A, n / 2)
~~~

The function makes one child call of size roughly \(n/2\). The loop reads \(n\) elements and performs \(\Theta(n)\) work. Hence:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(n).
\]

Do not add time inside the child call to \(g(n)\), because it is already accounted for by \(T(n/2)\).

### 6.1. Operations with varying costs

In the simple RAM model, assignment, addition, comparison, and accessing one array slot are usually viewed as \(\Theta(1)\). However:

- Copying an \(n\)-element array costs \(\Theta(n)\).
- Sorting a range is not a constant-time operation.
- Concatenating two strings can take time proportional to total length if allocation and copying are needed.
- Arithmetic on very large integers has cost depending on bit count.
- Reading data from disk has I/O cost differing from memory access.

If the cost model is not simple RAM, specify the operation costs used when forming \(g(n)\).

## 7. Example 1: linear recursion

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

Reading the code:

- Size: number of elements \(n\).
- Base case: \(n=0\), cost \(\Theta(1)\).
- Child call count: one.
- Child size: \(n-1\).
- Work outside call: one access and one addition, \(\Theta(1)\).

Recurrence:

\[
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
\]

Expanding:

\[
T(n)=T(0)+\Theta(1)+\cdots+\Theta(1)
=\Theta(n).
\]

The function name SUM is not why we conclude linear time. The conclusion comes from having one call of size reduced by one and constant work per level.

## 8. Example 2: binary search

~~~text
BINARY-SEARCH(A, left, right, key):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == key:
        return mid
    if key < A[mid]:
        return BINARY-SEARCH(A, left, mid - 1, key)
    return BINARY-SEARCH(A, mid + 1, right, key)
~~~

Let \(n=right-left+1\). Each step:

- At most one recursive call executes.
- The new search range has size at most \(\lceil n/2\rceil\), because index division and excluding the middle element can make the two sides differ by one element.
- Computing mid and comparing take \(\Theta(1)\).

Worst-case:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(0)=\Theta(1).
\]

Each level halves the size, so there are \(\Theta(\log n)\) levels:

\[
T(n)=\Theta(\log n).
\]

In the best case, the key sits at the very first mid, so time is \(\Theta(1)\). Thus one must distinguish the worst-case recurrence from the best-case execution path.

Point to note: the code has two recursive return statements, yet they lie in mutually exclusive branches. One invocation does not execute both child calls.

## 9. Example 3: mergesort

~~~text
MERGE-SORT(A, left, right):
    if left >= right:
        return

    mid = floor((left + right) / 2)
    MERGE-SORT(A, left, mid)
    MERGE-SORT(A, mid + 1, right)
    MERGE(A, left, mid, right)
~~~

Let \(n=right-left+1\). The code makes two calls:

- Left segment has size \(\lceil n/2\rceil\).
- Right segment has size \(\lfloor n/2\rfloor\).
- After both calls, MERGE processes \(n\) elements total in \(\Theta(n)\) time.

Recurrence:

\[
T(n)=T(\lceil n/2\rceil)
+T(\lfloor n/2\rfloor)+\Theta(n).
\]

In the simplified model where \(n\) is a power of 2:

\[
T(n)=2T(n/2)+\Theta(n).
\]

There are \(\Theta(\log n)\) levels, each with \(\Theta(n)\) total work, so:

\[
T(n)=\Theta(n\log n).
\]

Crucially, we infer two calls from the two lines of code and merge cost from the loop in MERGE. If a variant merges only part of the data or skips an empty branch, the model must be re-derived from that exact code.

## 10. Example 4: quicksort and variable child sizes

~~~text
QUICK-SORT(A, low, high):
    if low >= high:
        return

    p = PARTITION(A, low, high)
    QUICK-SORT(A, low, p - 1)
    QUICK-SORT(A, p + 1, high)
~~~

Let \(n=high-low+1\). PARTITION usually costs \(\Theta(n)\). The two calls have sizes:

\[
n_1=p-low,\qquad n_2=high-p,
\]

and:

\[
n_1+n_2=n-1.
\]

Recurrence in terms of actual sizes:

\[
T(n)=T(n_1)+T(n_2)+\Theta(n).
\]

One cannot conclude both branches have size \(n/2\) unless the code guarantees the pivot splits evenly.

In the balanced case:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n).
\]

In the maximally skewed case:

\[
T(n)=T(n-1)+T(0)+\Theta(n)
=\Theta(n^2).
\]

This is why quicksort has quadratic worst-case even though it often achieves \(O(n\log n)\) expected performance with an appropriate pivot-selection mechanism and distributional assumptions.

## 11. Example 5: naive recursive Fibonacci

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

Each non-base call spawns two child calls of sizes \(n-1\) and \(n-2\). Work outside calls is constant:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

This is a different recurrence from:

\[
2T(n/2)+\Theta(1).
\]

The basic Master theorem cannot be applied to this Fibonacci recurrence. Its solution grows exponentially:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

If memoization is added, each state \(FIB(k)\) is computed only once. Then there are \(n+1\) states, each doing constant work outside lookups:

\[
T(n)=\Theta(n).
\]

Merely changing how results are cached alters the call tree structure and recurrence.

## 12. Calls inside loops

A loop surrounding a recursive call increases the number of subtrees.

### 12.1. Called once per loop iteration

~~~text
REPEAT-RECURSIVE(n):
    if n <= 1:
        return
    for i = 1 to 3:
        REPEAT-RECURSIVE(n / 2)
~~~

The loop runs exactly three times. Each calls a problem of size \(n/2\):

\[
T(n)=3T(n/2)+\Theta(1).
\]

Three calls yield a factor of 3, not \(\Theta(n)\) cost.

### 12.2. Call count depending on n

~~~text
REPEAT-N(n):
    if n <= 1:
        return
    for i = 1 to n:
        REPEAT-N(n / 2)
~~~

Each node spawns \(n\) child calls, each of size \(n/2\):

\[
T(n)=nT(n/2)+\Theta(n).
\]

The coefficient in front of \(T(n/2)\) depends on \(n\). Do not treat this as a Master recurrence with constant \(a\).

### 12.3. Loop running only after recursion

~~~text
AFTER-RECURSION(n):
    if n <= 1:
        return
    AFTER-RECURSION(n / 2)
    for i = 1 to n:
        work()
~~~

There is one child call of size \(n/2\) and one linear loop:

\[
T(n)=T(n/2)+\Theta(n)=\Theta(n).
\]

Whether the loop sits before or after the call does not change total time in the sequential model, yet it must be counted exactly once per node.

## 13. Recursive calls on unequal sizes

A function may split a problem in unequal ratios:

~~~text
SPLIT(n):
    if n <= 2:
        return
    SPLIT(floor(n / 3))
    SPLIT(n - floor(n / 3))
    work_linear(n)
~~~

The two child sizes are approximately \(n/3\) and \(2n/3\), so:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

This is an unbalanced recursion tree. Do not replace it with \(2T(n/2)+\Theta(n)\) just because there are two calls. Equal branch count does not mean equal branch size.

When branches are unequal, one can use a recursion tree tracking individual branch sizes, substitution, or a more general theorem such as Akra–Bazzi if its hypotheses hold.

## 14. Worst-case, best-case, and average-case recurrences

A conditional statement can create different execution paths. Formulate the recurrence matching the question asked.

### 14.1. Worst-case

For quicksort, the pivot can partition into very uneven parts. Worst-case chooses the branch sizes maximizing total work:

\[
T_{\mathrm{worst}}(n)
=\max_{0\le k<n}
\left(
T_{\mathrm{worst}}(k)
+T_{\mathrm{worst}}(n-1-k)
+\Theta(n)
\right).
\]

### 14.2. Best-case

Best-case chooses the most balanced partition possible:

\[
T_{\mathrm{best}}(n)
=\min_{0\le k<n}
\left(
T_{\mathrm{best}}(k)
+T_{\mathrm{best}}(n-1-k)
+\Theta(n)
\right).
\]

### 14.3. Expected time

If the pivot is chosen randomly, the cost is a random variable. We take expectation over the pivot choice:

\[
\mathbb E[T(n)]
=\mathbb E[T(K)]
+\mathbb E[T(n-1-K)]
+\Theta(n),
\]

where \(K\) is the number of elements falling on one side of the pivot. If the pivot's rank is uniform from 0 to \(n-1\), we can write:

\[
\mathbb E[T(n)]
=\frac1n\sum_{k=0}^{n-1}
\left(
\mathbb E[T(k)]
+\mathbb E[T(n-1-k)]
\right)+\Theta(n).
\]

Do not swap an expected recurrence for a worst-case recurrence or vice versa. State clearly whether probability is taken over the data, the algorithm's random choices, or both.

## 15. Distinguishing time and space

A recursive function can have different time and space recurrences.

### 15.1. Total time of sequential calls

~~~text
TWO-CALLS(n):
    if n <= 1:
        return
    TWO-CALLS(n / 2)
    TWO-CALLS(n / 2)
~~~

The two calls run sequentially, so total time adds up:

\[
T(n)=2T(n/2)+\Theta(1).
\]

### 15.2. Stack depth

In the same example, the second call begins only after the first call finishes. The first branch's call stack is freed before the second branch runs to completion. The stack depth is:

\[
S(n)=S(n/2)+\Theta(1)=\Theta(\log n).
\]

Therefore, total time is \(\Theta(n)\), yet auxiliary stack space is only \(\Theta(\log n)\), not \(\Theta(n)\).

### 15.3. Two branches running in parallel

If two calls execute concurrently on two processors, distinguish:

- **Work:** total work of both branches.
- **Span:** length of the longest dependency path in the parallel model.
- **Space:** peak memory held by concurrent branches.

One cannot take a sequential recurrence and call it parallel time. The execution model must be specified first.

## 16. Tail recursion and implementation

Tail recursion occurs when the recursive call is the very last operation of the function:

~~~text
SUM-TAIL(A, i, n, acc):
    if i == n:
        return acc
    return SUM-TAIL(A, i + 1, n, acc + A[i])
~~~

The time recurrence remains:

\[
T(n)=T(n-1)+\Theta(1)=\Theta(n).
\]

If the language or compiler optimizes tail recursion into a loop, stack space can drop from \(\Theta(n)\) to \(\Theta(1)\). Without that optimization, call depth remains \(\Theta(n)\).

Tail-call optimization changes memory cost and implementation behavior, but does not by itself reduce the linear number of computation steps.

## 17. Recursion with pre- or post-processing of data

Not all work at a node is a simple loop. There may be allocation, copying, or combining results.

~~~text
COPY-THEN-RECURSE(A, n):
    if n <= 1:
        return
    B = copy_first_half(A)
    C = copy_second_half(A)
    COPY-THEN-RECURSE(B, length(B))
    COPY-THEN-RECURSE(C, length(C))
    combine(B, C)
~~~

If total copy and combine cost is \(\Theta(n)\), the time recurrence is:

\[
T(n)=2T(n/2)+\Theta(n).
\]

However, auxiliary space needs separate examination. If B and C coexist until both calls finish, temporary data can occupy \(\Theta(n)\) at a single level. If memory buffers are reused, peak usage can differ.

When writing a space recurrence, read the timing of allocations and deallocations, not merely the number of allocation statements.

## 18. Common errors when deriving recurrences

- **Guessing from the algorithm name.** Read each call's arguments and actual branches.
- **Counting statements instead of executed calls.** Two mutually exclusive branches execute only one.
- **Missing calls inside loops.** A call inside a loop can execute multiple times.
- **Assuming all branches are equal.** Child sizes must be derived from indices or arguments.
- **Omitting work outside calls.** Partitioning, copying, merging, and loops all contribute to \(g(n)\).
- **Double-counting child call work.** Once \(T(n_i)\) is included, do not add its internal cost into \(g(n)\) again.
- **Using an insufficient single size parameter.** Graphs may need both \(V\) and \(E\); arithmetic algorithms may need bit count.
- **Confusing time with stack space.** Total call count does not equal recursion depth.
- **Confusing sequential with parallel.** Two sequential calls add work; parallel execution needs a span model.
- **Failing to state analysis type.** Worst-case, best-case, and expected can yield different recurrences.
- **Applying Master mechanically.** Basic Master requires branch count and child sizes matching standard form.
- **Ignoring base cases.** Stopping conditions determine tree height and leaf cost.

## 19. Guided practice: reading an unfamiliar recursive function

Consider the code:

~~~text
MYSTERY(A, l, r):
    n = r - l + 1
    if n <= 2:
        return DIRECT(A, l, r)

    for i = l to r:
        inspect(A[i])

    m = l + floor(n / 3)
    MYSTERY(A, l, m)
    MYSTERY(A, m + 1, r)
~~~

Do not use the name MYSTERY to guess the algorithm. Read each component:

1. Size \(n=r-l+1\).
2. Base case \(n\le2\), constant cost if DIRECT processes at most two elements.
3. Loop inspects \(n\) elements, cost \(\Theta(n)\).
4. Left call has size \(\lfloor n/3\rfloor+1\), depending on index splitting.
5. Right call has size roughly \(2n/3\).
6. Both calls run.

Asymptotic recurrence:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n),
\]

with rounding differences not affecting growth order under the standard model.

This is an uneven-split problem. We do not replace it with \(2T(n/2)+\Theta(n)\) merely because there are two calls. With child ratios \(1/3\) and \(2/3\), total child size remains \(n\), and total work at each level has order \(\Theta(n)\). The tree has height \(\Theta(\log n)\), so total time is:

\[
T(n)=\Theta(n\log n).
\]

This example shows that carefully reading recursive call arguments alone avoids a wrong recurrence.

## 20. Practice: tabulating before writing the equation

Consider:

~~~text
PROCESS(A, n):
    if n <= 1:
        return
    // Giả sử scan đọc và xử lý n phần tử.
    scan(A, n)
    if condition(A):
        PROCESS(A, floor(n / 2))
    else:
        PROCESS(A, n - 1)
        PROCESS(A, n - 1)
~~~

Analysis table:

| Component | Branch condition true | Branch condition false |
|---|---|---|
| Stopping condition | \(n\le1\) | \(n\le1\) |
| Number of child calls | 1 | 2 |
| Child sizes | \(\lfloor n/2\rfloor\) | \(n-1,n-1\) |
| Scan work | \(\Theta(n)\) | \(\Theta(n)\) |
| Recurrence | \(T(n/2)+\Theta(n)\) | \(2T(n-1)+\Theta(n)\) |

If the condition depends on data, the two branches can lead to vastly different costs. Worst-case must examine the branch yielding the largest possible total cost; average-case requires a probabilistic model of condition and data.

Do not add the two branches into \(T(n/2)+2T(n-1)\), because they are mutually exclusive.

## 21. From recurrence to solution: choosing the right tool

After deriving the recurrence, inspect its structure:

| Recurrence form | Typically suitable tool |
|---|---|
| \(T(n)=T(n-1)+g(n)\) | Summation expansion |
| \(T(n)=aT(n/b)+g(n)\) | Recursion tree or Master theorem |
| \(T(n)=T(n/3)+T(2n/3)+g(n)\) | Recursion tree or Akra–Bazzi |
| \(T(n)=T(n-1)+T(n-2)+O(1)\) | Characteristic equation or recursion tree |
| \(T(n)=nT(n/2)+g(n)\) | Expansion or level-by-level analysis; do not use constant-branch Master |
| \(T(n)=T(n/2)+T(n/4)+g(n)\) | Recursion tree or unequal-branch tool |

There is no need to solve the recurrence the instant you see it. First verify that the recurrence matches the code and the right analysis type.

## 22. Verifying recurrences with small sizes

One way to catch errors is simulating the call structure for a few small sizes:

- \(n=0\) or \(n=1\): does the function terminate?
- \(n=2\): how many child calls are there?
- \(n=3\) or \(n=4\): do child sizes match the equation?
- \(n\) not divisible by \(b\): does rounding produce an empty or skewed branch?

For example, if code calls two ranges \([l,m]\) and \([m+1,r]\), try \(n=5\). The sizes of the two ranges may be 2 and 3, not exactly 2.5. The asymptotic conclusion may hold, yet an exact recurrence needs to reflect rounding.

A small table does not replace proof, but it is very useful for catching miscounted branches or missed base cases.

## 23. Analyzing cost when size shrinks unevenly

A child call is not necessarily smaller than its parent by a fixed ratio. Example:

~~~text
REDUCE(n):
    if n <= 1:
        return
    REDUCE(n - floor(sqrt(n)))
~~~

The recurrence is:

\[
T(n)=T(n-\lfloor\sqrt n\rfloor)+\Theta(1).
\]

One cannot assume the depth is \(\Theta(\log n)\), because each step shrinks only by roughly \(\sqrt n\), not by a fixed factor. We must analyze the step count until hitting the stopping condition.

One estimation method compares the process to a differential equation:

\[
\frac{dn}{dk}\approx-\sqrt n.
\]

Integrating gives:

\[
2\sqrt n\approx-k+C,
\]

so the step count has order \(\Theta(\sqrt n)\). With constant work per step:

\[
T(n)=\Theta(\sqrt n).
\]

This example shows that uneven size reduction demands dedicated analysis.

## 24. Reading recursive code with memoization

Memoization stores results of computed states to avoid re-solving the same subproblem.

~~~text
FIB-MEMO(n, memo):
    if n <= 1:
        return n
    if memo[n] is known:
        return memo[n]
    memo[n] = FIB-MEMO(n - 1, memo)
             + FIB-MEMO(n - 2, memo)
    return memo[n]
~~~

If each state \(0,1,\ldots,n\) is computed only once, there are \(n+1\) states. Each state performs a constant number of operations and at most two child-state lookups:

\[
T(n)=\Theta(n).
\]

Stack depth remains \(\Theta(n)\) in this recursive implementation, because the \(n-1\) branch creates a long call chain. The memo array takes \(\Theta(n)\) entries.

Do not derive a recurrence by counting every appearance of call statements while ignoring the cache. A call to an already known state incurs lookup cost, without spawning a full computation subtree.

## 25. Checklist before accepting a recurrence

Before solving, verify:

- [ ] Size parameter is clearly defined.
- [ ] Base conditions match the code.
- [ ] Base-case cost is recorded.
- [ ] Executed calls have been counted accurately.
- [ ] Co-executed calls are distinguished from mutually exclusive branches.
- [ ] Each subproblem's size is derived from passed arguments.
- [ ] Calls inside loops have been multiplied by loop counts.
- [ ] Work outside child calls is counted once.
- [ ] Worst-case, best-case, or expected is stated.
- [ ] Time recurrence is separated from space recurrence.
- [ ] Rounding, empty branches, and small sizes have been checked.
- [ ] Chosen solving tool fits the recurrence form.

## 26. Self-check exercises

**Question 1.** A function makes exactly one recursive call of size \(n-1\) and does \(\Theta(1)\) work per call. What is the recurrence and what order is its solution?

**Answer:** \(T(n)=T(n-1)+\Theta(1)\), with constant base case; solution \(\Theta(n)\).

**Question 2.** In recursive binary search, the code has two call statements in two return branches. Why is the coefficient not 2?

**Answer:** The two branches are mutually exclusive; a single invocation executes at most one child call.

**Question 3.** A loop runs \(n\) times and each iteration calls the function on size \(n/2\). What is the recursive part of the recurrence?

**Answer:** \(nT(n/2)\), because there are \(n\) child calls.

**Question 4.** In mergesort, why is there a \(\Theta(n)\) term outside the two child calls?

**Answer:** Because the merge step must read and write a total proportional to \(n\) elements.

**Question 5.** Quicksort always makes two child calls. Why can we not always write \(2T(n/2)\)?

**Answer:** The sizes of the two partitions depend on pivot position; they can be highly skewed and only sum to roughly \(n-1\).

**Question 6.** How do naive recursive Fibonacci and memoized Fibonacci differ?

**Answer:** The naive version recomputes many states; memoization computes each state once, reducing time from exponential to \(\Theta(n)\).

**Question 7.** Do two sequential recursive calls add their times together?

**Answer:** Yes. Total time equals the sum of both calls' times plus work at the node.

**Question 8.** Does total time \(\Theta(n)\) mean the recursion stack is also \(\Theta(n)\)?

**Answer:** Not necessarily. For instance, two halving branches take \(\Theta(n)\) total time yet have \(\Theta(\log n)\) sequential stack depth.

**Question 9.** When is an expected recurrence model needed?

**Answer:** When execution paths or child call sizes depend on random choices, such as a random pivot, and the question asks for expectation over that distribution.

**Question 10.** Why check code with small sizes before solving a recurrence?

**Answer:** To catch wrong call counts, unexecuted branches, omitted base cases, and rounding discrepancies.

---

Recurrences must come from the execution structure of the code. Identify the size parameter, stopping conditions, number of calls that actually run, sizes of each subproblem, and work at the current call. Pay particular attention to calls inside loops, mutually exclusive branches, unbalanced child sizes, memoization, and the difference between time and stack space. Only when the equation accurately reflects both the code and the right analysis type should we choose a suitable solving tool and interpret the result under the stated model.
