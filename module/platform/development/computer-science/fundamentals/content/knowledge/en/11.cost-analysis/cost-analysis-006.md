# Analyzing Statement Sequences, Conditional Branches, and Nested Loops

> **Chapter:** Cost Analysis  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to programs running on operating systems, networks, databases, and practical problems.

A program that scans 10,000 elements twice sequentially does not necessarily have the same cost as a program that scans 10,000 elements **inside every iteration** of another 10,000-element loop. Merely changing statement organization can raise execution counts from roughly **20,000** to **100,000,000**. Likewise, a loop nested inside another loop does not always have quadratic cost: if the inner loop limit changes geometrically, total cost can remain linear.

To analyze accurately, we must know **how large the input is**, **what each statement or operation costs**, **which branch executes**, and **how many times each loop body runs**. The main tools are the rules for **adding sequential statement costs**, **case-by-case branch analysis**, and **writing sums for nested loops**.

After this lesson, you will:

1. Construct a cost model and distinguish operation counts from runtime measured on real hardware.
2. Add costs of sequentially executed blocks and derive the growth order.
3. Analyze `if/elif/else`, conditional expressions, and best, worst, and average cases given assumptions.
4. Compute execution counts for single, independent nested, and dependent nested `for`/`while` loops.
5. Handle rectangular, triangular, sum-of-squares, harmonic, and geometric series sums.
6. Analyze `break`, `continue`, `return`, doubling/halving loops, and multi-parameter loops.
7. Interpret \(O\), \(\Omega\), and \(\Theta\) within their proper scope and spot common faulty complexity arguments.
8. Apply these techniques to data lookup, database processing, networking, and I/O-bound code.

## 1. First Step: Choose the Quantity to Measure

**Algorithm cost** can be the number of comparisons, additions, element accesses, bytes transferred, auxiliary space, or another resource metric. There is no single "complexity" number without first stating **what is being counted**.

In this lesson, we mainly analyze **time in terms of basic operations**, under these assumptions:

- Input has size \(n\), typically the number of elements in a sequence, with \(n\ge0\).
- Comparisons, arithmetic on fixed-width numbers, variable assignments, and valid indexed array accesses are treated as **\(O(1)\)**.
- Network, disk, or contention waiting times are excluded if the snippet performs only in-memory computation.
- Whenever a called function has non-constant cost, **include its cost in the total** rather than assuming function calls are automatically \(O(1)\).

Assumptions form a **model for reasoning**. In Python, integers have arbitrary precision, and operations on long strings, list copying, and network data access may not have constant cost. When applying results to real systems, adjust the model accordingly.

### 1.1. How to Analyze a Code Snippet

| Step | Question | Example |
|---|---|---|
| 1. Size | What is \(n\), and are there other parameters? | \(n=\mathrm{len}(items)\) |
| 2. Metric | Which operation is counted? | Executions of `count += 1` |
| 3. Domain | What conditions must valid inputs satisfy? | \(n\ge0\), list unmodified |
| 4. Control flow | Are blocks sequential, branched, or nested? | Two sequential loops, or `for` inside `for` |
| 5. Counts | How many times does each statement/block run? | \(\sum_{i=0}^{n-1}i\) |
| 6. Cost | Multiply counts by per-execution cost and sum | \(T(n)=c_0+c_1n+c_2n(n-1)/2\) |
| 7. Order | As \(n\) grows large, which term dominates? | \(\Theta(n^2)\) |
| 8. Scope | Which case and under which model? | Worst-case, counted in comparisons |

**Principle:** first find the **exact execution count or a proved bound**, and only then drop constants and lower-order terms if asymptotic analysis is the goal.

## 2. Reviewing O, Ω, and Θ Notation

For nonnegative cost functions \(T(n)\) and \(g(n)\) when \(n\) is sufficiently large:

- \(T(n)=O(g(n))\) means there exist \(c>0,n_0\) such that \(T(n)\le c\,g(n)\) for all \(n\ge n_0\): **asymptotic upper bound**.
- \(T(n)=\Omega(g(n))\) means there exist \(c>0,n_0\) such that \(T(n)\ge c\,g(n)\) for all \(n\ge n_0\): **asymptotic lower bound**.
- \(T(n)=\Theta(g(n))\) means both upper and lower bounds hold with the same \(g\): **tight growth order**.

Example:

\[
T(n)=5n^2+7n+12=\Theta(n^2).
\]

For \(n\ge1\), \(5n^2\le T(n)\le24n^2\), so both bounds hold with positive constants. Meanwhile, \(T(n)=O(n^3)\), though true, is **weaker**: O is not necessarily the tightest bound.

### 2.1. Do Not Equate O with "Worst Case"

**Worst case** is a choice of cost function: taking the maximum cost over inputs of the same size. **O** is an upper-bound notation on the **chosen function**. We can study:

- \(T_{\text{best}}(n)\): best case.
- \(T_{\text{worst}}(n)\): worst case.
- \(E[T(n)]\): expected cost under a stated input distribution or source of randomness.

All three can be bounded with \(O\) or given a \(\Theta\) order. For instance, linear search can have **best-case \(\Theta(1)\)** and **worst-case \(\Theta(n)\)**.

### 2.2. Common Growth Orders

| Form | Notation | Intuition when doubling n |
|---|---|---|
| Constant | \(\Theta(1)\) | Roughly unchanged in n |
| Logarithmic | \(\Theta(\log n)\) | Adds roughly one halving level |
| Linear | \(\Theta(n)\) | Roughly doubles (2×) |
| Linearithmic | \(\Theta(n\log n)\) | Slightly more than 2× for large n |
| Quadratic | \(\Theta(n^2)\) | Roughly quadruples (4×) |
| Cubic | \(\Theta(n^3)\) | Roughly 8× |
| Exponential | \(\Theta(2^n)\) | Increasing n by 1 doubles cost |

This hierarchy describes **asymptotic trends**. Two programs both \(\Theta(n)\) can still differ greatly in real runtime; a higher-order program can still be faster on small inputs due to different constants.

## 3. Statement Sequences: Costs Add, Do Not Multiply

If two blocks \(A\) and \(B\) execute **one after another**, and no branch skips either one, total cost is:

\[
\boxed{T_{A;B}(n)=T_A(n)+T_B(n).}
\]

Example:

~~~python
def two_passes(items: list[int]) -> tuple[int, int]:
    total = 0
    for x in items:             # Pass 1
        total += x

    positive = 0
    for x in items:             # Pass 2
        if x > 0:
            positive += 1

    return total, positive
~~~

Assume addition, comparison, and counter increment take constant cost. The first loop traverses \(n\) elements, the second also traverses \(n\) elements; `x > 0` is evaluated \(n\) times, while `positive += 1` runs between 0 and n times.

We have:

\[
T(n)=c_0+c_1n+c_2n+c_3k,\qquad 0\le k\le n,
\]

where \(k\) is the number of positive elements. In the worst case, \(T(n)=O(n)\); moreover, since both passes inspect n elements, time is **\(\Theta(n)\)** under the stated model.

**Do not multiply \(n\times n\)** merely because two `for` loops appear in the function: they run **sequentially**, not nested.

### 3.1. Addition Rule for Asymptotic Orders

If \(T_1(n)=\Theta(f(n))\) and \(T_2(n)=\Theta(g(n))\), with nonnegative costs, then:

\[
T_1(n)+T_2(n)=\Theta\bigl(\max(f(n),g(n))\bigr)
\]

for the growth functions considered within appropriate limits.

Examples:

| Block A | Block B | Sequential execution | Total order |
|---|---|---|---|
| \(\Theta(1)\) | \(\Theta(n)\) | \(1+n\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\Theta(n)\) | \(n+n\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\Theta(n^2)\) | \(n+n^2\) | \(\Theta(n^2)\) |
| \(\Theta(n\log n)\) | \(\Theta(n^2)\) | \(n\log n+n^2\) | \(\Theta(n^2)\) |

Because these costs are nonnegative, the larger term cannot be **algebraically canceled** by a negative term. For general formulas involving subtraction, prove actual bounds instead of blindly applying "take the highest-order term".

### 3.2. A Single Function Call Can Cost More Than O(1)

~~~python
def process(items: list[int]) -> int:
    copied = items.copy()       # Copies n references
    return sum(copied)          # Traverses n elements
~~~

In Python's list model, copying `items` takes work proportional to n and `sum` also scans n elements. The total is \(\Theta(n)+\Theta(n)=\Theta(n)\) if numeric addition is treated as constant.

Having only two short lines of code does not turn cost into O(1). **Counting statements in source code** and **counting actual work performed by those statements** are two different things.

## 4. Conditional Branches: Do Not Sum All Alternative Branches

For:

~~~python
if condition:
    block_a()
else:
    block_b()
~~~

each execution runs **only one of** blocks A and B. The cost on a specific input is:

\[
T(n,x)=T_{\text{condition}}(n,x)+
\begin{cases}
T_A(n,x),&\text{if condition is true},\\
T_B(n,x),&\text{if condition is false}.
\end{cases}
\]

This is a **path-based** formula, not the sum \(T_A+T_B\) for a single ordinary call.

If both branches are **achievable** on inputs of size n and condition-testing cost is known, an upper bound is:

\[
T_{\text{worst}}(n)
\le T_{\text{test,worst}}(n)+
\max\{T_{A,\text{worst}}(n),T_{B,\text{worst}}(n)\}.
\]

Equality with the maximum **does not always hold** if achieving both worst-case costs requires input conditions that **cannot hold simultaneously**; then data constraints must be checked. Still, the expression above remains a useful upper bound.

### 4.1. Example: Branching Between Two Processing Modes

~~~python
def analyze(items: list[int], use_pairs: bool) -> int:
    count = 0
    n = len(items)
    if use_pairs:
        for i in range(n):
            for j in range(n):
                count += 1
    else:
        for i in range(n):
            count += 1
    return count
~~~

If `use_pairs=False`, there are **n** increments. If `use_pairs=True`, there are **\(n^2\)** increments. Hence:

- `False` branch: \(\Theta(n)\) for large \(n\).
- `True` branch: \(\Theta(n^2)\).
- **Worst-case across both input types:** \(\Theta(n^2)\).
- **Best-case across both input types**, for sufficiently large n and counting the scan loop: \(\Theta(n)\).

One must not write **\(\Theta(n+n^2)\)** and explain it by saying both branches run. Here \(\Theta(n+n^2)\) happens to yield the right worst-case order, yet **the execution-path reasoning is wrong** and causes errors when exact or expected costs are needed.

### 4.2. `if/elif/else` Chains

~~~python
if mode == "fast":
    fast_path()
elif mode == "safe":
    safe_path()
else:
    fallback()
~~~

Each normal call runs **one** selected branch, yet may evaluate **one or more conditions** before finding it. If `mode` comparisons take constant cost and the number of branches is fixed, branch selection is \(O(1)\). If there are \(m\) sequential branches or conditions scanning large data, branch selection cannot be assumed always constant.

## 5. Conditional Expression Costs and Short-Circuiting

In Python, `and` and `or` use **short-circuit evaluation**:

- `A and B`: if A is falsy, B is **not evaluated**.
- `A or B`: if A is truthy, B is **not evaluated**.

Thus condition cost depends on both **the evaluation cost of each operand** and **operand order / input values**.

~~~python
def all_positive(items: list[int]) -> bool:
    for x in items:
        if x <= 0:
            return False
    return True


def should_process(items: list[int], enabled: bool) -> bool:
    return enabled and all_positive(items)
~~~

Assuming `enabled` is Boolean:

| Case | Cost of evaluating `should_process` |
|---|---|
| `enabled=False` | \(\Theta(1)\): `all_positive` is not called |
| `enabled=True`, first element \(\le0\) | \(\Theta(1)\) for non-empty n |
| `enabled=True`, all elements positive | \(\Theta(n)\): full scan |

For all n-element inputs, the upper bound is \(O(n)\). For large n with `enabled=True` and all positive elements, worst case is \(\Theta(n)\).

**Do not look only at the `if` body.** If the condition is `expensive_check(items)` costing \(\Theta(n)\), then even if the `if` body has a single statement, execution cost can still be \(\Theta(n)\).

### 5.1. Average Case Needs an Input Distribution

Suppose a branch costs \(\Theta(n)\) when a flag is true and \(\Theta(1)\) when false. If the probability of the flag being true is \(p\), independent of the defined cost measurement, the expectation has the form:

\[
E[T(n)]=p\,T_{\text{true}}(n)+(1-p)\,T_{\text{false}}(n).
\]

When \(p\) is a positive constant independent of n, expected cost can be \(\Theta(n)\). If \(p\) shrinks with n, the result can differ. **Without an input distribution, you cannot claim "average is O(1)"** merely from the intuition "usually the short branch runs".

Similarly, if each element satisfies a condition with probability p, the expected number of body executions is np by linearity of expectation, provided per-element probabilities are properly specified. Independence is not required to sum expectations of indicator variables, though calculating early-stopping times may require stronger assumptions.

## 6. Single Loops: Count Iterations Before Concluding

Example:

~~~python
def count_items(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    return count
~~~

For integer \(n\ge0\), `range(n)` consists of \(0,1,\dots,n-1\), totaling n values. The number of increments to `count` is exact n.

\[
T_{\text{body}}(n)=\sum_{i=0}^{n-1}1=n.
\]

Total time in the chosen model is \(\Theta(n)\) for large n. For n=0, the loop body does not run. If initialization and loop-check overhead are counted explicitly, the formula can be \(an+b\) with model-dependent coefficients.

### 6.1. Fixed Step Size

~~~python
for i in range(0, n, 3):
    do_constant_work()
~~~

For \(n>0\), the iteration count is \(\lceil n/3\rceil\); for n=0 it is 0. Since step **3 is fixed**, iteration count still grows linearly:

\[
T(n)=\Theta(n).
\]

Do not treat \(\Theta(n/3)\) as a **different complexity class** from \(\Theta(n)\): multiplying or dividing by a positive constant does not change the growth order.

### 6.2. State-Dependent `while` Loop

~~~python
i = 1
while i < n:
    do_constant_work()
    i *= 2
~~~

After k iterations, \(i=2^k\). For \(n\ge2\), the iteration count is \(\lceil\log_2 n\rceil\), hence \(\Theta(\log n)\). For n=0 or n=1, the count is 0; separate these cases because \(\log 0\) is undefined.

**Key question:** does the index advance by **adding a fixed amount** or **multiplying by a factor**? That distinguishes linear from logarithmic in basic cases.

## 7. Independent Nested Loops: Multiplication Rule

Consider two loops:

~~~python
def rectangular_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(n):
            count += 1
    return count
~~~

For each of the n iterations of the outer loop, the inner loop runs exact n times. Therefore:

\[
T(n)=\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}1
=\sum_{i=0}^{n-1}n=n^2.
\]

If each inner body performs constant work, complexity is \(\Theta(n^2)\).

### 7.1. Two Different Sizes

~~~python
def all_pairs(a, b):
    result = 0
    for x in a:
        for y in b:
            result += 1
    return result
~~~

If \(|a|=n\) and \(|b|=m\), the number of increments is:

\[
T(n,m)=nm.
\]

Do not replace this with \(n^2\) **without the condition \(m=n\)**. When both sizes are independent, the accurate description is \(\Theta(nm)\) in a constant-per-iteration model; outer loop initialization and control can add \(O(n+1)\) checks, which matters in m=0 cases when expressing **whole-program time** accurately.

### 7.2. Three Independent Loops

~~~python
for i in range(n):
    for j in range(n):
        for k in range(n):
            do_constant_work()
~~~

Innermost-body iterations are \(n\times n\times n=n^3\). Yet this holds only because **the loop ranges are independent and each has n values**. Never deduce that every triple nested loop is \(\Theta(n^3)\).

## 8. Dependent Loops: Triangular Sums

Consider:

~~~python
def triangular_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            count += 1
    return count
~~~

At each outer index i, the inner loop runs i iterations:

| i | 0 | 1 | 2 | 3 | 4 | Total when n=5 |
|---:|---:|---:|---:|---:|---:|---:|
| Iterations of j | 0 | 1 | 2 | 3 | 4 | **10** |

Inner-body iterations:

\[
\begin{aligned}
T(n)&=\sum_{i=0}^{n-1}i\\
&=0+1+\cdots+(n-1)\\
&=\frac{n(n-1)}2
=\Theta(n^2)\quad(n\to\infty).
\end{aligned}
\]

Since the bound `range(i)` varies with i, we **cannot multiply "n times n"** to find the exact iteration count. After summing, however, the order remains \(\Theta(n^2)\).

### 8.1. If the Inner Loop Runs from i to n−1

~~~python
for i in range(n):
    for j in range(i, n):
        do_constant_work()
~~~

At i=0 there are n iterations; at i=1 there are n−1; finally at i=n−1 there is 1 iteration:

\[
T(n)=n+(n-1)+\cdots+1
=\frac{n(n+1)}2=\Theta(n^2).
\]

Both programs are quadratic, yet **exact counts differ**:

| Inner loop range | Iterations when n=5 |
|---|---:|
| `range(i)` | \(0+1+2+3+4=10\) |
| `range(i, n)` | \(5+4+3+2+1=15\) |
| `range(n)` | \(5+5+5+5+5=25\) |

Analyzing exact iteration counts prevents off-by-one errors and explains practical differences between pair-traversal patterns.

### 8.2. Counting Unordered Pairs

~~~python
def count_unordered_pairs(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count


assert count_unordered_pairs(5) == 10
~~~

At index i, there remain \(n-i-1\) indices j greater than i. Hence:

\[
T(n)=\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}2.
\]

This is exact the number of distinct pairs \(i<j\) among n elements. The formula directly relates to comparing all pairs of elements, counting edges in a complete undirected graph, or inspecting all record pairs without reverse duplicates.

## 9. Inner Bounds Growing Quadratically or with Multi-Level Dependencies

An inner loop with bound **i²** alters the iteration count:

~~~python
def sum_of_squares_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i * i):
            count += 1
    return count
~~~

Iterations:

\[
\begin{aligned}
T(n)&=\sum_{i=0}^{n-1}i^2\\
&=\frac{(n-1)n(2n-1)}6
=\Theta(n^3).
\end{aligned}
\]

Despite having only **two loops**, cost reaches **cubic**. Nesting depth alone does not determine growth order; **the range of the inner loop** does.

### 9.1. Three Dependent Loops Forming a 3D Triangle

~~~python
def count_triples(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            for k in range(j):
                count += 1
    return count
~~~

For each i, total k iterations are \(\sum_{j=0}^{i-1}j=i(i-1)/2\). Summing over i:

\[
\begin{aligned}
T(n)
&=\sum_{i=0}^{n-1}\sum_{j=0}^{i-1}j\\
&=\binom{n}{3}
=\frac{n(n-1)(n-2)}6
=\Theta(n^3).
\end{aligned}
\]

Combinatorial interpretation: each execution of the innermost body corresponds to a **distinct triple of indices** \(0\le k<j<i<n\). There are \(\binom n3\) such triples. For n=3, only \((k,j,i)=(0,1,2)\) exists, so the body runs exact 1 time.

**Note on small n:** the combinatorial formula gives \(\binom n3=0\) when \(n<3\); \(\Theta(n^3)\) bounds describe large-n behavior, not claiming positive cost for every n.

## 10. Logarithmic Inner Loop: The Sum \(\sum\log i\)

Consider:

~~~python
def logarithmic_inner(n: int) -> int:
    count = 0
    for i in range(1, n + 1):
        j = 1
        while j <= i:
            count += 1
            j *= 2
    return count
~~~

For fixed i, j takes values \(1,2,4,\dots,2^{\lfloor\log_2 i\rfloor}\). Thus there are:

\[
\lfloor\log_2 i\rfloor+1
\]

inner iterations. The sum is:

\[
T(n)=\sum_{i=1}^{n}\bigl(\lfloor\log_2 i\rfloor+1\bigr).
\]

**Upper bound:** each term is at most \(\lfloor\log_2 n\rfloor+1\), so:

\[
T(n)\le n(\lfloor\log_2 n\rfloor+1)=O(n\log n)
\]

for \(n\ge2\).

**Lower bound:** consider the range from \(\lceil n/2\rceil\) to n. This includes a constant fraction of the n indices i, and each term in that range is of order \(\log n\). Hence \(T(n)=\Omega(n\log n)\).

Conclusion:

\[
\boxed{T(n)=\Theta(n\log n)\quad(n\to\infty).}
\]

Here cost is not \(n^2\), even with two loops. The inner loop doubles j and runs only **logarithmically in i** iterations.

### 10.1. Watch Out for n=0 and n=1

When n=0, the outer loop does not run; when n=1, the inner loop runs once. We write \(\Theta(n\log n)\) for **asymptotic behavior when n is large**, without plugging \(\log 0\) into the formula.

## 11. Two Nested Loops with Only a Linear Total

An important example:

~~~python
def geometric_blocks(n: int) -> int:
    count = 0
    size = 1
    while size < n:
        for j in range(size):
            count += 1
        size *= 2
    return count
~~~

Values of `size` are \(1,2,4,8,\dots\) **less than n**. The inner loop therefore runs 1, 2, 4, 8, ... times. If the last used size is \(2^{k-1}\), total increments are:

\[
T(n)=1+2+\cdots+2^{k-1}=2^k-1<2n.
\]

For \(n\ge2\), the last block traversed has size at least \(n/2\) under power-of-2 rounding, giving \(T(n)=\Omega(n)\). Combining:

\[
\boxed{T(n)=\Theta(n)\quad(n\to\infty).}
\]

Concrete examples:

| n | Traversed `size` values | Total iterations |
|---:|---|---:|
| 1 | None | 0 |
| 8 | 1, 2, 4 | 7 |
| 9 | 1, 2, 4, 8 | 15 |
| 16 | 1, 2, 4, 8 | 15 |
| 17 | 1, 2, 4, 8, 16 | 31 |

Inspecting the outer loop alone gives \(\Theta(\log n)\) iterations, and inspecting the largest inner iteration gives \(O(n)\); mechanically multiplying them into \(O(n\log n)\) produces a **valid yet non-tight upper bound**. The geometric sum gives a sharper answer: \(\Theta(n)\).

### 11.1. When the Inner Loop Always Runs n Times

Change the code above to:

~~~python
size = 1
while size < n:
    for j in range(n):
        do_constant_work()
    size *= 2
~~~

Now the inner loop **always** runs n times for every doubling step. The total is:

\[
T(n)=n\lceil\log_2 n\rceil=\Theta(n\log n)
\quad(n\ge2).
\]

Both snippets share the "`while` containing `for`" structure, yet have different dependencies:

- `range(size)`: \(\sum 2^k\) → **linear**.
- `range(n)`: \(\sum n\) over ~\(\log n\) passes → **\(n\log n\)**.

## 12. Conditional Branches Inside Loops

Inside a loop, a condition is checked **many times**. The cost of each iteration can vary.

~~~python
def count_by_sign(items: list[int]) -> int:
    count = 0
    for x in items:
        if x >= 0:
            count += 1
        else:
            count += 2
    return count
~~~

With n elements, suppose k elements are nonnegative:

\[
\text{count}=k+2(n-k)=2n-k.
\]

Since \(0\le k\le n\), the returned result lies in \([n,2n]\). Runtime is also \(\Theta(n)\) if each check and update takes constant cost.

### 12.1. Branches Containing Loops of Different Costs

~~~python
def mixed_nested(n: int) -> int:
    count = 0
    for i in range(n):
        if i % 2 == 0:
            for j in range(n):
                count += 1
        else:
            for j in range(i):
                count += 1
    return count
~~~

For even i, the inner loop runs n times. There are \(\lceil n/2\rceil\) even indices in \([0,n)\). For odd i, the inner loop runs i times; letting \(m=\lfloor n/2\rfloor\), odd indices are \(1,3,\dots,2m-1\), summing to \(m^2\).

Hence:

\[
T(n)=n\left\lceil\frac n2\right\rceil+
\left\lfloor\frac n2\right\rfloor^2
=\Theta(n^2).
\]

**Do not add both branches for every i.** To get the right count, **partition the index set i** into even and odd groups, then sum the cost of the branch that actually runs for each group.

### 12.2. When Branching Depends on Input Values

~~~python
for row in rows:
    if row.is_large:
        for item in row.items:
            process(item)
    else:
        process_summary(row)
~~~

If `row.items` has length \(m_i\) and `process(item)` costs constant time, total cost of rows taking the large branch has the form \(\sum_{i\in L} m_i\), plus the cost of the remaining rows. One cannot conclude an order purely in row count n without knowing **bounds on \(m_i\)** or total element count.

That is why multi-level data-processing problems often require **multiple size parameters**, such as total records M and group count n.

## 13. `break`, `continue`, and `return` Change Iteration Counts

Not every `for j in range(n)` loop runs all n iterations on every call. `break` exits early, `return` exits the function, while `continue` skips the rest of the current iteration's body yet **does not skip subsequent iterations**.

### 13.1. Early-Stopping Linear Search

~~~python
def find_first(items: list[int], target: int) -> int | None:
    for i, value in enumerate(items):
        if value == target:
            return i
    return None
~~~

Assuming `value == target` takes constant cost:

- If n>0 and the first element equals `target`: **1** comparison.
- If `target` first appears at index k: **k+1** comparisons.
- If absent: **n** comparisons.
- If n=0: **0** comparisons; returns `None`.

Thus, for large n in a domain allowing both early matches and misses:

\[
T_{\text{best}}(n)=\Theta(1),\qquad
T_{\text{worst}}(n)=\Theta(n).
\]

You cannot conclude the average case is n/2 checks without specifying a distribution for match positions or the probability of absence.

### 13.2. Nested Loops with `break`

~~~python
def has_equal_pair(a: list[int], b: list[int]) -> bool:
    for x in a:
        for y in b:
            if x == y:
                return True
    return False
~~~

With n elements in `a` and m elements in `b`, if there is no equal pair, the inner body performs **nm comparisons**. If the very first pair matches, the function stops after one comparison.

**Worst-case comparisons** are \(\Theta(nm)\) when n,m are positive and inputs without matching elements are allowed. **Best-case comparisons** are \(\Theta(1)\) if the first pair matches; if either list is empty, zero comparisons occur.

Do not assign \(\Theta(nm)\) to **every** run just because there are two loops. Specify the case or bound.

### 13.3. `continue` Does Not Eliminate Condition-Check Cost

~~~python
for x in items:
    if x < 0:
        continue
    do_constant_work()
~~~

For n elements, `x < 0` still runs n times. `do_constant_work()` can run between 0 and n times. Total loop time in a constant-cost check model remains **\(\Theta(n)\)**.

To compute cost accurately, count **how many iterations pass through the condition** and **how many reach each statement**.

## 14. Two Size Parameters and Nested Data Cost

In real systems, there is often no single n:

- Data consists of n groups, group i containing \(m_i\) elements.
- Two database tables have n and m rows.
- A graph has V vertices and E edges.
- A service handles R requests, each carrying a different data payload.

Example of traversing all elements of a list of groups:

~~~python
def total_elements(groups: list[list[int]]) -> int:
    total = 0
    for group in groups:
        for _ in group:
            total += 1
    return total
~~~

If there are g groups with lengths \(m_1,\dots,m_g\), exact inner-body iterations are:

\[
M=\sum_{i=1}^{g}m_i.
\]

Cost of the **inner body** is \(\Theta(M)\) for large M. Including traversing and inspecting the g groups, total cost is **\(\Theta(g+M)\)** under a constant-cost-per-group and per-element model. Do not assign \(\Theta(g^2)\) just because there are two nested loops.

### 14.1. Database Example

If every row of table A can be paired with every row of table B via one check:

\[
T(n,m)=\Theta(nm)
\]

for a **simple nested-loop join** in a constant-comparison model. However, a database optimizer may pick a **hash join**, **merge join**, or use indexes, with different assumptions and costs. Thus one must not conclude every SQL `JOIN` always has \(\Theta(nm)\) complexity.

### 14.2. Counting Edges in a Graph

With an **adjacency-list** graph representation, traversing vertices and all entries across adjacency lists takes total iterations proportional to the sum of vertex degrees:

- Directed graph: total adjacency-list length equals E if each edge is stored once at its source vertex.
- Undirected graph: total adjacency-list length equals \(2E\) if each edge is stored at both endpoints.

Adding the cost of iterating over V vertices typically yields **\(\Theta(V+E)\)**, not automatically \(\Theta(V^2)\). With a V×V **adjacency matrix** scanning every cell, cost becomes \(\Theta(V^2)\). **Data structures** can change inner loop bounds and thereby change cost.

## 15. Invariants, Termination Conditions, and Complexity

Cost analysis cannot be separated from the question of **whether the loop terminates**. To count iterations of a `while` loop, you must understand its state-transition rule.

### 15.1. Proving Iteration Count via a Variant (Decreasing Measure)

For:

~~~python
i = 0
while i < n:
    do_constant_work()
    i += 1
~~~

Choose the **decreasing quantity** \(V=n-i\). While the condition holds, \(V>0\); after each iteration, \(V\) decreases by exact 1. Since initially \(V=n\), exact n iterations occur and the loop terminates.

If `i += 1` is forgotten, the quantity does not decrease, and claiming "runs n iterations" is **unfounded**.

### 15.2. Data-Dependent Loops and Unpredictable Transitions

~~~python
while not done(state):
    state = update(state)
~~~

From these three lines alone, we **cannot** deduce the iteration count. We must know:

- By what rule does `state` change?
- Does some quantity approach a threshold guaranteeing termination?
- Is there an iteration cap, or could the loop run indefinitely or depend on external data?
- What are the costs of `done(state)` and `update(state)`?

In verified algorithms, an **invariant** describes what holds true of the state, while a **progress measure (variant)** bounds the iteration count. Together they analyze both **correctness** and **cost**.

## 16. Consistent Procedure for Solving Cost-Analysis Problems

When encountering a new code snippet, follow this procedure:

**Step 1 — Record input sizes and conditions.** E.g., \(n=\mathrm{len}(a)\), n nonnegative, `a` unmodified during execution.

**Step 2 — Decompose control blocks.** Identify statement sequences, alternative branches, independent loops, dependent loops, `break`/`return`, and function calls.

**Step 3 — Choose a core operation to count.** Usually a comparison or update inside the deepest loop. Explicitly note other costs that are not ignored.

**Step 4 — Express counts per outer state.** If an outer loop has index i and the inner body runs \(f(i)\) times:

\[
T(n)=\sum_{i\in I(n)} f(i)\cdot c(i),
\]

where \(c(i)\) is the cost per inner iteration if non-constant.

**Step 5 — Simplify sums.** Use standard formulas:

| Sum | Result | Growth order |
|---|---|---|
| \(\sum_{i=1}^{n}1\) | \(n\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(n(n+1)(2n+1)/6\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}1/i\) | \(H_n\) | \(\Theta(\log n)\) |
| \(\sum_{k=0}^{r-1}2^k\) | \(2^r-1\) | \(\Theta(2^r)\) for large r |
| \(\sum_{i=1}^{n}\log_2 i\) | \(\log_2(n!)\) | \(\Theta(n\log n)\) |

**Step 6 — Specify the analyzed case.** With branches or early exit, state best, worst, expected, or a specific execution path.

**Step 7 — Add sequential blocks; do not add mutually exclusive branches as if all run simultaneously.**

**Step 8 — Distinguish `O` from `Theta`.** For a tight conclusion, establish both upper and lower bounds.

**Step 9 — Check small n and boundaries.** Test n=0,1,2,5 by hand to catch index or formula mismatches; such checks **do not replace a general proof**.

**Step 10 — Record model limitations.** If the loop body accesses disk, calls APIs, or processes long strings, per-iteration cost may not be constant.

## 17. Two Synthesis Examples

### 17.1. Scan Sequence, Then Compare Pairs If Needed

~~~python
def aggregate_then_compare(items: list[int], need_pairs: bool):
    total = 0
    n = len(items)

    for value in items:                # A
        total += value

    pairs = 0
    if need_pairs:                      # B1
        for i in range(n):
            for j in range(i + 1, n):
                pairs += 1
    else:                               # B2
        pairs = 0

    return total, pairs
~~~

Analysis:

1. Block A has **n** iterations, \(\Theta(n)\).
2. Block B1 (if executed) has **\(n(n-1)/2\)** iterations, \(\Theta(n^2)\).
3. Block B2 is a single variable assignment, \(\Theta(1)\).
4. A runs **before** B, so add A's cost to whichever branch is chosen.

Therefore:

\[
T(n,\text{False})=\Theta(n),\qquad
T(n,\text{True})=\Theta(n^2)
\]

for sufficiently large n. Worst case over the flag is \(\Theta(n^2)\); best case over the flag is \(\Theta(n)\) because A always scans the full sequence.

**Do not drop Block A** when analyzing the `False` branch: even when no pairs are checked, the function still computes the sum before reaching `if`.

### 17.2. Building Data Levels with Doubling Sizes

~~~python
def initialize_levels(n: int) -> int:
    writes = 0
    size = 1
    while size < n:
        for j in range(size):
            writes += 1
        size *= 2
    return writes
~~~

For n=9, generated sizes are \(1,2,4,8\), totaling **15 writes**. For n=16, sizes \(1,2,4,8\) also give **15 writes**; not every n yields exact n writes.

When n is large, total writes are under \(2n\), while the largest iteration has size at least a constant fraction of n; hence \(\Theta(n)\). This pattern resembles several exponential-growth capacity analyses in data structures.

**Warning on real-world interpretation:** total writes in the model are linear, yet allocation or memory copying time on an OS carries additional costs, such as memory management and CPU caches.

## 18. Connections to Operating Systems, Networks, and Databases

### 18.1. Handling Multiple Network Requests

If a server receives R requests and each request i has \(m_i\) data elements to check, total checks are:

\[
\sum_{i=1}^{R}m_i=M.
\]

With an added constant setup cost per request, computational work has the form \(\Theta(R+M)\). However, **response time** also depends on network latency, data transfer, queueing, concurrent requests, and OS scheduling. One cannot infer end-to-end latency solely from the number of `for` loops.

### 18.2. Scanning Database Records

Processing code that scans n records, performing a constant check per record, has operation cost \(\Theta(n)\). Yet if **each iteration also runs a database query**, cost may include n network/disk round trips, creating the **N+1 queries** effect. Instead of counting only n checks, you must sum total query cost:

\[
T(n)=\sum_{i=1}^{n}
\bigl(T_{\text{local}}(i)+T_{\text{query}}(i)\bigr).
\]

Two snippets with the same \(\Theta(n)\) **call count** can have vastly different runtimes if one uses a batched query while the other fires many tiny queries.

### 18.3. Loops and CPU Caches

Two ways of traversing the same \(n^2\) elements in a matrix can share the same operation order yet differ dramatically in runtime depending on whether access order is **sequential** or **strided/jumping across memory**. Asymptotic analysis of iteration counts does not fully reflect cache, virtual memory, and bandwidth costs.

When measuring or optimizing performance, combine **formal analysis** to understand trends with **profiling/benchmarking** to locate real bottlenecks.

## 19. Common Mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Two sequential loops → \(n^2\) | They run one after another | Add \(n+n=2n\), do not multiply |
| Every two-level nested loop → \(n^2\) | Inner limit may be \(i^2\), \(\log i\), or \(2^k\) | Write the sum over actual iterations |
| Counting every `if` branch in one run | Exclusive branches pick only one | Compute per path; worst-case takes valid maximum |
| `if` costs O(1) just because it is one keyword | Condition expression may call an O(n) function | Include condition-evaluation cost |
| Has `break` → worst-case O(1) | Exit condition may never trigger | Check input forcing full loop traversal |
| Has `continue` → loop runs fewer iterations | Loop still iterates through indices, skipping only part of body | Separate condition cost from skipped part |
| Calling `sum`, `copy`, `sort` on one line is O(1) | Function cost depends on data length | Include call cost |
| `range(i)` always has n iterations | It has **i** iterations | Write \(\sum_i i\) |
| Multiplying log n by n for every doubling nested loop | Inner loop may have varying length | Use geometric sum where appropriate |
| Seeing O means tight order | O is only an upper bound | Find a lower bound to conclude Θ |
| Ignoring n=0 | Log formulas or element access may be undefined | Analyze empty case separately |
| One n for every problem | Data may have n groups, m rows, or E edges | Use n,m or actual total size |
| Knowing iteration count gives exact milliseconds | I/O, caches, machine load, and operation cost still apply | State model and measure in target environment |

## 20. Practice Exercises

First **count how many times the innermost body executes**, then state the growth order as n grows large. If there are branches or early exits, specify the case considered.

**Exercise 1 — Two sequential loops.**

~~~python
for i in range(n):
    work()
for j in range(n):
    work()
~~~

Assume `work()` takes constant time. Total iterations and time order?

**Exercise 2 — Rectangle.**

~~~python
for i in range(n):
    for j in range(n):
        work()
~~~

Compute iterations when n=5 and as a general formula.

**Exercise 3 — Lower triangle.**

~~~python
for i in range(n):
    for j in range(i):
        work()
~~~

Compute iterations and compare with Exercise 2.

**Exercise 4 — Upper triangle.**

~~~python
for i in range(n):
    for j in range(i, n):
        work()
~~~

Write the exact formula and value when n=5.

**Exercise 5 — Quadratic bound.**

~~~python
for i in range(n):
    for j in range(i * i):
        work()
~~~

Why is time cubic even with only two loops?

**Exercise 6 — Three dependent loops.**

~~~python
for i in range(n):
    for j in range(i):
        for k in range(j):
            work()
~~~

Compute iterations combinatorially and check with n=3.

**Exercise 7 — Doubling inner loop.**

~~~python
for i in range(1, n + 1):
    j = 1
    while j <= i:
        work()
        j *= 2
~~~

Write the exact sum using \(\lfloor\log_2 i\rfloor\) and give the asymptotic order.

**Exercise 8 — Two levels yet linear.**

~~~python
size = 1
while size < n:
    for j in range(size):
        work()
    size *= 2
~~~

For n=9, how many iterations? Why is the order linear?

**Exercise 9 — Branch inside outer loop.**

~~~python
for i in range(n):
    if i % 2 == 0:
        for j in range(n):
            work()
    else:
        for j in range(i):
            work()
~~~

Write the formula using \(\lceil n/2\rceil\) and \(\lfloor n/2\rfloor\).

**Exercise 10 — Linear search.** In an n-element list, target appears at the first element, at index k, or is absent. Count comparisons and state best/worst-case.

**Exercise 11 — Condition costing n.**

~~~python
if all_positive(items):
    result = 1
else:
    result = 0
~~~

`all_positive` stops at the first non-positive element or scans all elements if all are positive. What is the worst case of the entire block?

**Exercise 12 — Two independent sizes.**

~~~python
for x in a:
    for y in b:
        work()
~~~

If \(|a|=n\) and \(|b|=m\), how many iterations? Why can we not simply write \(n^2\)?

**Exercise 13 — List of groups.** There are g groups, group i containing \(m_i\) elements. Analyze the cost of traversing **all groups** and **all elements**, in terms of g and \(M=\sum_i m_i\).

**Exercise 14 — Non-constant call.**

~~~python
for i in range(n):
    copy = items.copy()
~~~

If `items` has length n, copying per iteration costs \(\Theta(n)\). What is the total cost?

**Exercise 15 — Alternative branches.**

~~~python
if flag:
    for i in range(n):
        work()
else:
    for i in range(n):
        for j in range(n):
            work()
~~~

Analyze cost for each flag value and the worst case.

**Exercise 16 — `continue` and condition.**

~~~python
for x in items:
    if x < 0:
        continue
    work()
~~~

If there are k nonnegative elements out of n total elements, how many times is the condition checked, how many times does `work` run, and what is the total complexity?

**Exercise 17 — Two-stage pipeline.** Scan all n elements to compute a sum, then (if a flag is set) compare all pairs \(i<j\). State cost by flag and worst case.

**Exercise 18 — Graph.** In an adjacency list of an undirected graph with V vertices and E edges, what is the total number of adjacency-list element visits if each edge is stored at both ends? What is the cost of traversing all vertices and edges?

### Answers and Brief Solutions

1. **2n** iterations, \(\Theta(n)\); sequential execution adds costs.
2. **\(n^2\)** iterations, **25** for n=5, \(\Theta(n^2)\).
3. \(\sum_{i=0}^{n-1}i=n(n-1)/2\); **10** for n=5, \(\Theta(n^2)\), fewer iterations than the rectangle.
4. \(\sum_{i=0}^{n-1}(n-i)=n(n+1)/2\); **15** for n=5, \(\Theta(n^2)\).
5. \(\sum_{i=0}^{n-1}i^2=(n-1)n(2n-1)/6=\Theta(n^3)\); inner iterations in one outer step can be as large as i².
6. \(\binom n3=n(n-1)(n-2)/6\); n=3 gives **1** iteration; \(\Theta(n^3)\) for large n.
7. Sum \(\sum_{i=1}^n(\lfloor\log_2 i\rfloor+1)\), order **\(\Theta(n\log n)\)**.
8. For n=9, sizes **1,2,4,8**, total **15**. The geometric sum is less than \(2n\), while the largest iteration is proportional to n, giving \(\Theta(n)\).
9. There are \(\lceil n/2\rceil\) even indices; each contributes n. Odd indices sum to \(\lfloor n/2\rfloor^2\). Result \(n\lceil n/2\rceil+\lfloor n/2\rfloor^2=\Theta(n^2)\).
10. Target at start: **1** comparison if n>0; at first index k: **k+1**; not found: **n**. Best-case \(\Theta(1)\), worst-case \(\Theta(n)\) for large n when those cases are permitted.
11. Worst-case **\(\Theta(n)\)** because `all_positive` must scan everything when all elements are positive; assignment is constant.
12. Iterations **nm**. If m is independent of n, m cannot be replaced by n; keep both parameters.
13. Traversing groups and elements costs **\(\Theta(g+M)\)** in a constant-per-group/element model. Counting only the inner loop body gives exact **M** iterations.
14. n copies, each \(\Theta(n)\): total **\(\Theta(n^2)\)**, not \(\Theta(n)\).
15. Flag true: **\(\Theta(n)\)**; flag false: **\(\Theta(n^2)\)**; worst case over flag is **\(\Theta(n^2)\)**.
16. Condition `x<0` runs **n** times; `work` runs **k** times. If comparison and `work` are constant, total time is **\(\Theta(n)\)**.
17. If flag false: only sum scan, **\(\Theta(n)\)**. If flag true: add \(n+n(n-1)/2=\Theta(n^2)\) for large n. Worst-case \(\Theta(n^2)\).
18. Total adjacency-list length is **2E**. Including traversing **V** vertices, cost is **\(\Theta(V+E)\)** under the given edge-storage model.

## 21. Self-Assessment Checklist

- [ ] I can identify **input size** and the operation being counted.
- [ ] I distinguish **sequential** statement chains from **nested** loops.
- [ ] I know how to add block costs and determine the dominant term for large n.
- [ ] I compute `if/elif/else` branch costs **per execution path**, without assuming all branches run.
- [ ] I include **condition evaluation cost** and short-circuit rules in my analysis.
- [ ] I state best-case, worst-case, or distribution assumptions when discussing average cost.
- [ ] I can compute iteration counts for `range(n)`, `range(i)`, `range(i,n)`, and `range(i*i)`.
- [ ] I can use \(\sum\) notation to analyze dependent loops.
- [ ] I understand triangular sums, sums of squares, logarithmic sums, and geometric sums.
- [ ] I know why nested loops can be **\(\Theta(n)\)**, **\(\Theta(n\log n)\)**, and **\(\Theta(n^3)\)**.
- [ ] I account for `break`, `return`, and `continue` properly by case.
- [ ] I do not collapse sizes n, m, V, E into one variable without a clear relationship.
- [ ] I distinguish upper bound \(O\) from tight order \(\Theta\), and handle n=0 when needed.
- [ ] I verify termination and the constant-work-per-iteration assumption.
- [ ] I understand model limitations when programs access networks, databases, memory, or OS resources.

**Core takeaway:** to analyze a program, do not just **count how many `for` loops appear in the code**. Determine **which blocks actually run**, **how many times they run in terms of indices or data**, and **combine costs** following control flow. Sequential statements lead to addition; conditional branches lead to distinct cases; nested loops lead to **sums or products depending on loop ranges**. Such reasoning forms the foundation for evaluating algorithms and understanding performance limits in deployed real-world systems.
