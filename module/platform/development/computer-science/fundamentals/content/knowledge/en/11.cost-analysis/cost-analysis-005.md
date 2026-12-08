# Constant, Logarithmic, Linear, Polynomial, and Exponential Growth

A program that processes 100 records very quickly is not guaranteed to handle 10 million records. If increasing records by a factor of 10 causes operations to grow by about 10 times, the program behaves fundamentally differently from an algorithm where operations grow by 100 times. For an algorithm that inspects all subsets, adding just one more element can **double** the number of cases to check.

**Growth analysis of cost functions** allows us to predict the scalability of a solution. We study **constant, logarithmic, linear, polynomial, exponential** classes, and very common intermediate levels such as **n log n**.

This lesson belongs to the **Cost Analysis** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity. Examples connect to how programs actually run on operating systems, query databases, and communicate over networks.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify **input size** and distinguish it from a **parameter's numeric value** or measured runtime.
2. Explain **Big-O, Big-Ω, and Big-Θ** notations accurately.
3. Recognize **O(1), O(log n), O(n), O(n log n), O(n²), O(n³), O(n^k), O(c^n)** growth under appropriate assumptions.
4. Count the cost of sequential loops, nested loops, exponentially growing loops, and recursive calls.
5. Distinguish **best, average, and worst cases**, **amortized** cost, and **expected** cost.
6. Estimate both **time** and **auxiliary memory**, including copying costs or the call stack.
7. Understand why an algorithm linear in a numeric value W can be **pseudo-polynomial** in the bit count representing W.
8. Evaluate algorithms in terms of queries, RAM resources, I/O, CPU caches, and network latency.
9. Reason through solution choices as data scale changes, testing and measuring empirically to cross-check theory.

## 2. What Does Cost T(n) Represent?

### 2.1. Input Size

Suppose an algorithm takes a sequence of n elements. We write:

\[
T(n)=\text{number of work units required on input of size }n.
\]

Depending on the model, one unit may be a comparison of two bounded-size numbers, an addition, or an array element access. T(n) is **not necessarily seconds**, nor does it mean every operation on a real machine takes the exact same time.

Not every problem has only one n:

| Problem | Natural size variable |
| --- | --- |
| Array traversal | n elements |
| Matrix traversal | r rows, c columns |
| Graph | V vertices, E edges |
| Processing n queries on an m-row table | n and m |
| 0/1 Knapsack | n items, integer capacity W |
| Tree structure | N nodes and depth d |
| Large integer arithmetic | b representation bits |

Changing the definition of n can change the complexity expression. Therefore, **you must state what n represents**.

### 2.2. Two Types of Cost to Distinguish

- **Time complexity:** Number of work units as input grows.
- **Space complexity:** Storage capacity needed as input grows.

For instance, one solution may use **O(n)** time and **O(n)** auxiliary space by building a lookup set. Another uses **O(n²)** time but **O(1)** auxiliary space by testing pairs with two indices.

Do not call the first approach "faster under all conditions" if the system lacks sufficient RAM.

### 2.3. Models and Real Computers

In the basic RAM model, accessing a valid array position and adding two machine-word numbers are typically treated as O(1). In practice, however:

- Accessing scattered data can cause **cache misses**.
- Adding integers millions of bits long requires many operations.
- Reading files and making HTTP calls have latencies unlike CPU instructions.
- The operating system may pause processes or reschedule threads.
- Databases may use an index or be forced into a full table scan.

Growth notation captures **trends as scale grows**; empirical measurement evaluates **constants and deployment conditions**.

## 3. Asymptotic Notation: O, Ω, and Θ

### 3.1. Big-O — Upper Bound

We say \(T(n)\in O(g(n))\) if there exist \(c>0,n_0\) such that:

\[
0\le T(n)\le c\,g(n)\quad\text{for all }n\ge n_0.
\]

This means that for sufficiently large n, T(n) **grows no faster than a constant multiple** of g(n).

Example:

\[
T(n)=3n^2+8n+5.
\]

For n≥1, \(n\le n^2\) and \(1\le n^2\), so:

\[
3n^2+8n+5\le16n^2.
\]

Hence T(n) belongs to O(n²).

**O does not automatically mean "exact" or "tight".** T(n)=n also belongs to O(n²), though O(n²) is not the tightest order for T(n)=n.

### 3.2. Big-Ω — Lower Bound

We say \(T(n)\in\Omega(g(n))\) if there exist \(c>0,n_0\) such that:

\[
T(n)\ge c\,g(n)\quad(n\ge n_0).
\]

For T(n) above, \(T(n)\ge3n^2\), so T(n) belongs to Ω(n²).

Lower bounds tell us **at least how fast** the cost of the considered function T grows under the specified conditions.

### 3.3. Big-Θ — Tight Bound

We say \(T(n)\in\Theta(g(n))\) when there exist \(c_1,c_2>0\) and \(n_0\) such that:

\[
c_1g(n)\le T(n)\le c_2g(n)\quad(n\ge n_0).
\]

In other words, T(n) belongs to both O(g(n)) and Ω(g(n)).

Example:

\[
3n^2\le3n^2+8n+5\le16n^2\quad(n\ge1).
\]

Therefore:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

In programming discussions, people sometimes say "O(n²)" loosely for growth order. When making a **tight** mathematical statement, use Θ if both sides have been proved.

### 3.4. O Is Not Synonymous with Worst-Case

O denotes an upper bound on **a cost function**; that function may describe best case, average case, worst case, or another kind of cost.

For instance, a search algorithm has:

- Best case: Θ(1).
- Worst case: Θ(n).
- Average case: Θ(n) **under a suitable distribution model**.

Saying "linear search is O(n)" usually implies a **worst-case time bound**, yet this must be stated explicitly when the distinction matters.

## 4. Growth Hierarchy

For fixed constants k>0, c>1:

\[
1\ll\log n\ll n\ll n\log n\ll n^2\ll n^3\ll c^n.
\]

This relation is a schematic for representative functions, not saying **every polynomial** sits strictly between n³ and cⁿ. More generally:

\[
(\log n)^a=o(n^\varepsilon)
\quad\text{and}\quad
n^k=o(c^n)
\]

for all positive constants a, ε, k and c>1. The \(o\) notation means the ratio of the two functions approaches 0 as n approaches infinity.

### 4.1. Quantitative Table

The values below are **idealized operation counts**, not actual runtimes. Logarithms are base 2.

| n | Constant 1 | \(\log_2 n\) | n | \(n\log_2n\) | \(n^2\) | \(n^3\) | \(2^n\) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 1 | ≈3.32 | 10 | ≈33.2 | 100 | 1,000 | 1,024 |
| 20 | 1 | ≈4.32 | 20 | ≈86.4 | 400 | 8,000 | 1,048,576 |
| 40 | 1 | ≈5.32 | 40 | ≈212.9 | 1,600 | 64,000 | 1,099,511,627,776 |

Increasing n from 20 to 40:

- n increases 2×.
- n² increases 4×.
- n³ increases 8×.
- \(2^n\) increases \(2^{20}=1,048,576\)×.

The explosive growth of exponentials is why a brute-force program feasible at n=20 can become virtually impossible to run at n=40.

### 4.2. Memory-Aid Diagram

~~~mermaid
flowchart TD
    C["Constant: O(1)"] --> L["Logarithmic: O(log n)"]
    L --> N["Linear: O(n)"]
    N --> NL["Linearithmic: O(n log n)"]
    NL --> P["Polynomial: O(n²), O(n³), O(n^k)"]
    P --> E["Exponential: O(c^n), c > 1"]
~~~

The diagram is a way to **compare trends** of typical examples, not a mandatory ordering of algorithms or a claim that every O(n^k) has the same growth rate.

## 5. Constant Growth — O(1)

A code block that is O(1) in n has a bounded step count as n grows, within the chosen cost model.

~~~python
def phan_tu_thu_ba(a):
    if len(a) < 3:
        return None
    return a[2]
~~~

For a list with random access, fetching a[2] does not require scanning all n elements: time is O(1) in **list length**.

### 5.1. What Is Considered Constant?

- Reading a value at a valid array index.
- Comparing two numbers of bounded representation size.
- Variable assignments and executing a fixed number of arithmetic operations.
- Certain stack operations on suitable implementations; **appending to a dynamic array** can be **amortized** O(1), not O(1) every time.

### 5.2. O(1) Does Not Mean "One Step"

A calculation consisting of 100 fixed operations is still O(1). O(1) does not guarantee less time than every O(log n) or O(n) on small inputs; hidden constants can be very large.

Also, if "one operation" actually calls a network service or processes huge integers, assuming it is O(1) may be invalid. **State the cost unit explicitly.**

## 6. Logarithmic Growth — O(log n)

Logarithms appear when each step **shrinks the search space by a fixed factor**, such as halving, or when a variable **grows by a constant factor**.

### 6.1. Halving Down to 1

~~~python
def so_buoc_chia_doi(n):
    if type(n) is not int or n < 1:
        raise ValueError("n must be a positive integer")

    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps


print(so_buoc_chia_doi(1))     # 0
print(so_buoc_chia_doi(8))     # 3
print(so_buoc_chia_doi(1000))  # 9
~~~

For n≥1, the loop runs \(\lfloor\log_2 n\rfloor\) times. In a word-RAM model with O(1) machine division, time is O(log n), auxiliary space O(1).

### 6.2. Doubling Until Reaching a Threshold

~~~python
def so_lan_nhan_doi(n):
    if type(n) is not int or n < 1:
        raise ValueError("n must be a positive integer")

    x = 1
    steps = 0
    while x < n:
        x *= 2
        steps += 1
    return steps


print(so_lan_nhan_doi(16))  # 4
print(so_lan_nhan_doi(17))  # 5
~~~

After k steps, x=2ᵏ, so \(\lceil\log_2 n\rceil\) steps are needed to reach or exceed n.

### 6.3. Binary Search

In a **sorted** array, comparing against the middle element eliminates roughly half the candidates after each step.

~~~python
def binary_search(a, target):
    left, right = 0, len(a) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return None


print(binary_search([2, 4, 8, 16, 32], 16))  # 3
~~~

With ordered data and O(1) access to a[mid], the algorithm uses O(log n) time and O(1) auxiliary space.

If the array **must be sorted first**, total cost includes sorting preprocessing; do not report only O(log n) for the whole task.

### 6.4. Logarithm Base

Change of base:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

For fixed a,b>1, \(1/\log_b a\) is constant. Therefore:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

When computing exact step counts, the base still matters. For **asymptotic growth classes**, fixed bases greater than 1 are equivalent.

## 7. Linear Growth — O(n)

Linear algorithms typically perform steps proportional to the number of input elements.

### 7.1. Single Pass

~~~python
def find_max(a):
    if not a:
        raise ValueError("Empty array")

    best = a[0]
    for i in range(1, len(a)):
        if a[i] > best:
            best = a[i]
    return best
~~~

For n≥1, the program performs n−1 comparisons. Under bounded-size number comparisons, time is Θ(n) and auxiliary space is O(1).

### 7.2. Two Sequential Loops

~~~python
def thong_ke(a):
    total = 0
    for x in a:
        total += x

    positives = 0
    for x in a:
        if x > 0:
            positives += 1

    return total, positives
~~~

There are two loops, each scanning n elements. Total iterations are around \(2n\):

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

**Two loops do not automatically make O(n²).** Check whether they are sequential or nested and count actual iterations.

### 7.3. Output Cost

If a task must **write out all n elements** of bounded size, the output work has a lower bound of Ω(n). Yet not every algorithm must read all n elements; an indexed lookup may need only O(1).

## 8. Linearithmic — O(n log n)

O(n log n) complexity commonly appears in sorting and several divide-and-conquer algorithms.

### 8.1. Merge Sort

Merge sort:

1. Splits the sequence into two halves.
2. Sorts each half.
3. Merges the two sorted sequences in one pass.

Recurrence:

\[
T(n)=2T(n/2)+\Theta(n).
\]

There are roughly \(\log_2n\) split levels, each doing Θ(n) total work, so:

\[
T(n)=\Theta(n\log n).
\]

On arrays, standard merge sort implementations also require O(n) auxiliary space.

### 8.2. Lower Bound for Comparison Sorting

For n distinct elements, there are n! permutations. If an algorithm relies solely on comparison results to distinguish orderings, a decision tree of depth h accommodates at most \(2^h\) outcomes, so:

\[
2^h\ge n!
\quad\Rightarrow\quad
h\ge\log_2(n!)=\Theta(n\log n).
\]

This is the **worst-case** lower bound of general comparison-based sorting.

This lower bound does not prevent counting sort on integer keys in a small range from achieving O(n+K): that algorithm **exploits additional key representation structure** beyond general comparisons.

### 8.3. Halving Is Not Enough to Conclude O(n log n)

If splitting in half requires O(n²) work at each level, the total is no longer O(n log n). You need to know:

- Number of subproblems per level.
- Their sizes.
- The cost of the combine step.

The phrase "divide and conquer" alone does not imply a single growth formula.

## 9. Polynomial Growth — O(n^k)

An algorithm bounded by \(O(n^k)\) for a **fixed** k belongs to polynomial time in n. Typical levels: n², n³, n⁴.

This does not mean every polynomial algorithm is practical: n¹⁰ can be far too large. Conversely, an exponential algorithm with n=12 can run very fast.

### 9.1. Two Independent Nested Loops

~~~python
def dem_cap_co_thu_tu(a):
    count = 0
    for i in range(len(a)):
        for j in range(len(a)):
            count += 1
    return count
~~~

For each i, loop j runs n times: exact n² increments of `count`, time Θ(n²).

### 9.2. Inner Loop Dependent on Outer Loop

~~~python
def dem_cap_khac_chi_so(a):
    count = 0
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            count += 1
    return count
~~~

Total iterations:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}{2}.
\]

Hence it is also Θ(n²), even though the inner loop does not run n times on every outer iteration.

### 9.3. Three Loops

~~~python
def dem_bo_ba(n):
    count = 0
    for i in range(n):
        for j in range(n):
            for k in range(n):
                count += 1
    return count
~~~

Exact n³ increments of `count`: Θ(n³). For n=1,000, that is one billion iterations, which can be very costly depending on the environment.

### 9.4. Nested Does Not Mean n²

~~~python
def hai_con_tro(a):
    n = len(a)
    left = 0
    right = 0

    while left < n:
        while right < n and right < left + 3:
            right += 1
        left += 1
~~~

Both `left` and `right` **only increase**, each at most n times across the entire function. Thus total iterations are O(n), even with a `while` inside a `while`.

You must **count total operations**, not multiply to n² based on syntactic nesting.

### 9.5. Multiple Dimensions

For an r × c matrix, visiting each cell once usually takes Θ(rc), **not automatically Θ(n²)** unless r and c are specified to equal or be proportional to n.

For graphs, BFS using adjacency lists takes O(V+E) time, not arbitrarily just O(V) or O(E).

## 10. Exponential Growth — O(c^n)

Exponentials arise when **cases multiply with each added element**. For fixed c>1, \(c^n\) grows faster than every \(n^k\) with fixed k for sufficiently large n.

### 10.1. Enumerating All Subsets

With n elements, each element has two choices (**include or exclude**), so the total number of subsets is:

\[
2^n.
\]

For the set {A,B,C}, there are 8 subsets:

~~~text
{}
{A}
{B}
{C}
{A,B}
{A,C}
{B,C}
{A,B,C}
~~~

If every subset must be tested against a condition, the number of candidates is \(2^n\).

### 10.2. Binary Recursion Tree

~~~python
def dem_tap_con_bang_de_quy(n):
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    def dfs(i):
        if i == n:
            return 1
        return dfs(i + 1) + dfs(i + 1)

    return dfs(0)


print(dem_tap_con_bang_de_quy(3))   # 8
print(dem_tap_con_bang_de_quy(10))  # 1024
~~~

The call tree branches twice at each of n levels: Θ(2ⁿ) time, O(n) stack depth.

This code **deliberately simulates branch enumeration**. If the goal is merely returning the subset count, computing \(2^n\) directly is far better. Distinguish the **cost of the written algorithm** from the **actual problem requirement**.

If required to **output every subset as a list of elements**, total output size is Θ(n2ⁿ), because each element appears in exact \(2^{n-1}\) subsets.

### 10.3. Naive Recursive Fibonacci

~~~python
def fibonacci_naive(n):
    if n <= 1:
        return n
    return fibonacci_naive(n - 1) + fibonacci_naive(n - 2)
~~~

This function recomputes many states, so time grows exponentially. It has an upper bound O(2ⁿ); tight analysis in an O(1)-addition model yields Θ(\(\varphi^n\)) time, with \(\varphi=(1+\sqrt5)/2\). Stack space is O(n).

### 10.4. Memoization Can Reduce Exponential Time

~~~python
from functools import lru_cache

@lru_cache(maxsize=None)
def fibonacci_memo(n):
    if n <= 1:
        return n
    return fibonacci_memo(n - 1) + fibonacci_memo(n - 2)
~~~

Each state from 0 to n is computed once: O(n) time and O(n) cache/call-stack space **assuming number addition is O(1)**. For large Fibonacci numbers with many bits, total bit-level cost is higher; Python also has a recursion depth limit.

If large n is needed, an iterative version or specialized algorithm may be more appropriate.

### 10.5. Factorial Is Another Level of Growth

Enumerating all permutations of n elements has **n!** possibilities.

| n | \(2^n\) | \(n!\) |
| ---: | ---: | ---: |
| 5 | 32 | 120 |
| 10 | 1,024 | 3,628,800 |
| 15 | 32,768 | 1,307,674,368,000 |

Factorial grows faster than \(c^n\) for any fixed c>1 when n is large. Do not lump "enumerating all subsets" and "enumerating all permutations" into the same 2ⁿ estimate.

## 11. Reading Loops to Infer Growth

### 11.1. Sequential Means Add

~~~python
for i in range(n):
    thao_tac_a(i)

for j in range(n):
    thao_tac_b(j)
~~~

If each operation is O(1), total Θ(n)+Θ(n)=Θ(n).

### 11.2. Independent Nested Means Multiply

~~~python
for i in range(n):
    for j in range(n):
        thao_tac(i, j)
~~~

If `thao_tac` is O(1), total Θ(n²).

### 11.3. Doubling Inside Each Outer Iteration

~~~python
for i in range(n):
    j = 1
    while j < n:
        thao_tac(i, j)
        j *= 2
~~~

Outer loop runs n times; each pass has about log₂n steps; total Θ(n log n).

### 11.4. Geometric Progression Yet Linear Total

~~~python
i = 1
while i < n:
    for j in range(i):
        thao_tac(i, j)
    i *= 2
~~~

Operation count is:

\[
1+2+4+\cdots+2^k<2n.
\]

Hence time is Θ(n) for sufficiently large n, **not** Θ(n log n). The outer loop has log n iterations, yet the inner work is not n on every iteration.

### 11.5. Counting via Summation

General principle:

\[
T(n)=\sum_{\text{all iterations }i}\text{cost in iteration }i.
\]

Write out actual iteration counts before concluding. If a pointer is not reset inside each outer iteration, its total moves may be only O(n).

## 12. Recursion and Recurrence Equations

Recursion can be linear, logarithmic, n log n, or exponential. Complexity depends on **the number of subcalls, the size of each subcall, and work outside subcalls**.

| Recurrence equation | Intuition | Typical growth |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | One branch, halves size | Θ(log n) |
| \(T(n)=T(n-1)+\Theta(1)\) | One branch, decreases by 1 | Θ(n) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Two halves, linear merge | Θ(n log n) |
| \(T(n)=2T(n-1)+\Theta(1)\) | Two branches, each decreases by 1 | Θ(2ⁿ) |

These conclusions assume bounded base-case costs and appropriate counting; they do not apply automatically if each call copies a large array or performs I/O.

### 12.1. Recursion Tree Method

For \(T(n)=2T(n/2)+\Theta(n)\):

- Level 0: total work Θ(n).
- Level 1: two problems of size n/2, total Θ(n).
- Level 2: four problems of size n/4, total Θ(n).
- Roughly log₂n levels.

Summing gives Θ(n log n).

For \(T(n)=2T(n-1)+\Theta(1)\), node counts across levels are 1,2,4,...,2ⁿ, yielding total Θ(2ⁿ).

**Two recursive calls do not automatically yield the same growth rate.**

## 13. Best Case, Average Case, and Worst Case

Consider sequential search:

~~~python
def linear_search(a, target):
    for i, x in enumerate(a):
        if x == target:
            return i
    return None
~~~

- **Best case:** target at first position → Θ(1).
- **Worst case:** absent or at end → Θ(n).
- **Average case:** if the target definitely exists and each of n positions is equally likely, expected comparisons are \((n+1)/2\), hence Θ(n).

**Average analysis requires distribution assumptions.** If 90% of queries hit the first element, operational performance differs from a uniform-distribution model.

### 13.1. Expectation of Randomized Algorithms

A randomized algorithm can have good expected runtime without guaranteeing every run is fast. For example, quicksort with a random pivot has O(n log n) expectation under standard models, yet can still encounter an adversarial partition sequence.

Do not confuse:

- **Worst-case**: most adverse input/execution within the considered scope.
- **Average-case**: expectation over a chosen input distribution.
- **Expected complexity**: can take expectation over the algorithm's internal randomness.
- **Amortized complexity**: total cost over a sequence of operations, not necessarily based on probability.

## 14. Amortized Analysis: `append` Is Usually O(1) Yet Sometimes O(n)

A dynamic array may have to allocate a new memory region and copy all n elements when capacity runs out. A **single `append`** at that moment can cost Θ(n).

If capacity **doubles** whenever full, total copies across n insertions can be bounded by:

\[
1+2+4+\cdots+2^k<2n.
\]

Total cost of n `append` calls is O(n), so the **amortized cost per `append`** is O(1).

This example shows an operation can be:

- Worst-case for one step: O(n).
- Amortized over a sequence of operations: O(1).

Amortized cost is **not synonymous** with average cost over an input distribution. It rests on total cost across the whole sequence of operations.

## 15. Time and Space Can Be Traded Off

A common example: finding two distinct indices such that A[i]+A[j]=S.

| Approach | Time | Auxiliary space | Limitations |
| --- | --- | --- | --- |
| Try all pairs | O(n²) | O(1) | Can be slow for large n |
| Hash map storing seen values | O(n) average | O(n) | Uses RAM, depends on key type |
| Two pointers on sorted array | O(n) | O(1) | Requires ordered data |
| Sort then two pointers | Usually O(n log n) | Depends on sort | Must account for preprocessing and original indices |

Choosing an algorithm requires checking **n, RAM, whether data is sorted, whether input may be mutated, and which indices must be returned**.

### 15.1. Recursion Memory

A recursive algorithm taking O(n) time can still use O(n) **call frames** if n calls wait on each other simultaneously. An iterative version can reduce space to O(1) in problems whose state fits in a few variables.

### 15.2. Auxiliary Space and Copies

~~~python
def max_sau_khi_copy(a):
    b = a[:]
    return max(b)
~~~

Even though `max` can find the maximum with one accumulator variable, `a[:]` creates a copy of n elements. The entire function takes Θ(n) time and Θ(n) auxiliary space for a list of n bounded-size values.

Using `max(a)` directly avoids the copy. This is why we must evaluate **actual code**, not just the core algorithm name.

## 16. Numeric Value and Bit Count: Pseudo-Polynomial Complexity

Suppose the input is **an integer W** represented in binary. The bits required for W≥1 are:

\[
b=\lfloor\log_2W\rfloor+1.
\]

If an algorithm runs O(W) steps, cost can be **exponential in b**, because \(2^{b-1}\le W<2^b\).

### 16.1. Dynamic Programming by Capacity

The 0/1 knapsack problem with n items and integer capacity W has a common DP solution:

\[
T(n,W)=O(nW),\qquad S(n,W)=O(W)
\]

for the 1D space-compressed version.

This is **polynomial in the numeric value W**, yet not necessarily polynomial in the **number of bits representing W**. Such an algorithm is called **pseudo-polynomial**.

If W = \(10^{12}\), an O(W)-cell array is practically infeasible on ordinary RAM even though W itself takes only about 40 bits to represent.

### 16.2. Operations on Large Integers

Adding two **b-bit** integers can require Θ(b) bit operations. The word-RAM model typically treats addition of machine-word numbers as O(1), yet that assumption fails when handling arbitrary-precision numbers whose lengths grow with input.

Large-number algorithm analysis must specify the **bit model** instead of treating every addition as a free unit step.

## 17. Multiple Queries: Count Preprocessing in the Total

Suppose there are n student IDs; we must check existence for **q queries**.

### 17.1. Array Scan

Each query has worst-case O(n):

\[
T_A(n,q)=O(nq).
\]

### 17.2. Sort Then Binary Search

Preprocessing O(n log n), each query O(log n):

\[
T_B(n,q)=O(n\log n+q\log n).
\]

If there is only one query, preprocessing is usually not worth it compared to an O(n) scan. If there are very many queries on unchanging data, a sorted structure can pay off.

### 17.3. Building a Hash Set

Building a set from n keys is typically O(n) average, each query O(1) average:

\[
T_C(n,q)=O(n+q)\quad\text{average}.
\]

In return, O(n) auxiliary space is needed, along with collision handling and key-type considerations.

**Do not compare only O(log n) of one binary query against O(n) of scanning while omitting the prior sort.** Total cost depends on n, q, and how data is updated.

### 17.4. Data Updates

If data changes frequently, you must include the cost of maintaining indexes, updating structures, synchronizing replicas, and preserving query consistency. A solution fast for static data may be suboptimal for continuously changing data.

## 18. Complexity in Graphs, Databases, and Networks

### 18.1. Graphs: O(V+E)

BFS or DFS with **adjacency lists** visits vertices and edges a bounded number of times:

\[
T(V,E)=O(V+E).
\]

In sparse graphs, E can be on the order of V. In dense graphs, E can reach order V². Thus the same formula O(V+E) can behave nearly linearly or nearly quadratically in V depending on the data.

If the graph is represented by an **adjacency matrix**, scanning matrix cells can take O(V²) even with few edges. **Data structures alter algorithm cost.**

### 18.2. Databases: Do Not Assume Queries Are O(1)

A key lookup query may use a B-tree or hash index, or fall back to a full table scan without an appropriate index. Query plans are also affected by joins, sorts, data statistics, caches, returned row count, and I/O.

If a query returns n rows, transmitting all n bounded-size rows alone requires work corresponding to Ω(n). An index that locates the data region quickly **does not eliminate output transmission cost**.

### 18.3. Networks: O(n) Can Still Be Very Slow

Suppose each of n records triggers **one sequential HTTP request**, and each request takes an average of 50 ms under measurement conditions. For n=1,000, sequential waiting time alone can reach around **50 seconds**, excluding computation.

The number of requests is O(n), yet the 50 ms factor is huge compared to RAM operations.

Improvements may include:

- **Batching**: grouping data into fewer requests.
- **Bounded concurrency**: sending a limited number of requests in parallel when API and system allow.
- **Caching**: avoiding repeated queries when data and consistency policies allow.
- **Adjusting API contracts**: pagination, returning needed fields only, supporting bulk queries.

Rate limits, retries, timeouts, response sizes, and server resources must also be factored in.

### 18.4. Operating Systems, Caches, and Disk

Two algorithms both O(n log n) can still differ greatly in runtime due to:

- Sequential vs. scattered memory access.
- Number of allocations and deallocations.
- CPU caches and paging.
- Number of disk reads/writes.
- Contention across threads and processes.

When data exceeds RAM, **external sorting** or streaming algorithms may be needed. Big-O on the RAM model remains useful yet does not capture full I/O.

## 19. Optimize by Growth Rate or by Constant Factors?

There are two distinct directions:

**Changing growth order:** For example, switching two-sum from O(n²) pairwise checks to an O(n) average hash map, trading O(n) memory.

**Reducing constants while keeping Big-O:** For example, staying O(n) while adding buffering, batched reads, fewer allocations, and better cache locality.

For large n, improving growth order usually yields massive gains. For small n or ultra-low latency requirements, optimizing constants can also be decisive.

### 19.1. Choosing Strategy by Goal

| Situation | Improvement direction | Conditions / trade-offs |
| --- | --- | --- |
| Recursion recomputing subproblems | Memoization, DP | Increases RAM for cache |
| Many queries on rarely changing data | Preprocessing, indexing | Build and maintenance cost |
| Only top-k needed | Size-k heap | Must handle ties, updates |
| Many membership checks | Hash set | RAM and collision scenarios |
| Data larger than RAM | Streaming or external-memory algorithms | I/O cost |
| Many sequential API calls | Batching, bounded concurrency | Rate limits, timeouts, system load |
| Exponential algorithm | Exploit structure, branch pruning, DP if applicable | Requires correctness proof or approximation guarantee |
| O(n) loop slow due to allocations | Optimize intermediate data | Big-O may stay unchanged |

**You cannot** apply DP merely because an exponential appears: you must prove overlapping subproblems and transitions carrying sufficient state. Likewise, a heuristic producing good solutions cannot be called an optimal algorithm without appropriate guarantees.

## 20. Code Analysis Workflow

~~~mermaid
flowchart TD
    A["Identify input and size variables"] --> B["Choose cost model"]
    B --> C["Count operations, loop sums, or recurrences"]
    C --> D["Simplify T(n), S(n)"]
    D --> E["Classify O, Ω, Θ and case"]
    E --> F["Check hidden costs: copying, I/O, recursion"]
    F --> G["Check against scale, RAM, and limits"]
    G --> H["Test and benchmark"]
~~~

**Step 1:** Define n (or V, E, q, W). Do not mix numeric value with representation bit count.

**Step 2:** Choose primitive operations and assume sizes for each operation.

**Step 3:** Count iterations. Sequential loops add; nested loops may multiply or sum; recursion requires recurrences.

**Step 4:** Prove upper and lower bounds when possible; use Θ if a tight bound is established.

**Step 5:** Check temporary space, copies, hash tables, call stack, and output generation costs.

**Step 6:** Check the environment: is data sorted, how is it distributed, must it be read over network or disk?

**Step 7:** Measure across multiple sizes and scenarios using consistent methodology and controlled environments.

## 21. Common Misconceptions

| Misconception | Why is it wrong? | Fix |
| --- | --- | --- |
| "O(n²) means exact n² operations" | O is only an asymptotic upper bound | Use Θ when a tight bound exists |
| "O always means worst-case" | O does not specify the input case | State best/average/worst/expected explicitly |
| "O(1) means instantaneous" | Hidden constant can be huge | Measure real runtime, specify basic operations |
| "Two loops always mean n²" | Two sequential loops simply add costs | Count specific iterations |
| "Recursion is always exponential" | One branch reducing by n/2 is log n | Set up the recurrence |
| "Halving is always log n" | Merge sort processes both halves | Check branch count and work per level |
| "Every addition is O(1)" | b-bit integers need many bit operations | State the bit model |
| "O(nW) is polynomial in input length" | W can be huge despite few bits | Recognize pseudo-polynomial |
| "Uses no auxiliary space" | Code may slice/copy or cache | Count all extra allocations |
| "Hash is always O(1)" | Depends on average/amortized and keys | State conditions clearly |
| "O(n) means API must be fast" | n network calls have high latency | Consider I/O, batching, and parallelism |
| "Measuring one n is enough" | Growth trend is not visible | Measure multiple n and distributions |
| "Output does not affect time" | Outputting 2ⁿ subsets already needs many bytes | Account for output size |

## 22. Applied Exercises

### Exercise 1 — Identifying Growth Classes

For large n, classify Θ of these functions:

\[
f_1(n)=7,\quad f_2(n)=5\log_2n+3,\quad
f_3(n)=4n+9,
\]

\[
f_4(n)=2n^2+100n,\quad f_5(n)=3\cdot2^n.
\]

### Exercise 2 — Doubling Loop

~~~python
i = 1
while i < n:
    i *= 2
~~~

For n≥1, how many iterations run? To which classes do time and auxiliary space in n belong?

### Exercise 3 — Triangular Sum

~~~python
count = 0
for i in range(n):
    for j in range(i):
        count += 1
~~~

Compute exact increments of `count` in terms of n and deduce the Θ class.

### Exercise 4 — Two Loops with Linear Total

~~~python
i = 1
while i < n:
    for j in range(i):
        do_constant_work()
    i *= 2
~~~

Explain why time is not Θ(n log n).

### Exercise 5 — Recursion

Analyze the recurrences assuming Θ(1) base cases and exact Θ non-recursive work:

1. \(T(n)=T(n/2)+\Theta(1)\).
2. \(T(n)=2T(n/2)+\Theta(n)\).
3. \(T(n)=T(n-1)+\Theta(1)\).
4. \(T(n)=2T(n-1)+\Theta(1)\).

### Exercise 6 — Repeated Searches

Given n=1,000,000 keys and q=100,000 existence queries. Compare scanning, sorting then binary searching, and building a hash set then querying. State trade-offs in RAM and updates.

### Exercise 7 — Subsets

A set has n elements, each either included or excluded. How many subsets are there? If the **full element list of each subset** must be output, what is the total output size?

### Exercise 8 — Python Memory

~~~python
def max_value(a):
    b = a[:]
    return max(b)
~~~

Given n elements of bounded size, analyze time and auxiliary space of the **whole function**.

### Exercise 9 — O and Θ

If \(T(n)=n\), is "T(n) belongs to O(n²)" true or false? Is it the tightest description?

### Exercise 10 — Bit Count

An algorithm takes O(W) time in integer W. If W has b bits, why can cost be exponential in b?

### Exercise 11 — Dynamic Array

A dynamic array doubles capacity when full. A single append can be O(n); why is amortized cost per append still O(1)?

### Exercise 12 — Network Service

A service makes n sequential API calls, each averaging 50 ms. Why is "O(n) so fast" insufficient? Propose two design changes and risks to consider.

### Exercise 13 — Graphs

What is the cost of BFS/DFS on adjacency lists with V vertices and E edges? If a simple undirected graph has E of order V², what is time in V?

### Exercise 14 — Polynomial vs. Exponential

Two solutions perform \(100n^2\) and \(2^n\) modeled operations respectively. Can we conclude the second is always slower? Check n=10 and n=30.

## 23. Solution Hints

**Exercise 1.** \(f_1\in\Theta(1)\); \(f_2\in\Theta(\log n)\); \(f_3\in\Theta(n)\); \(f_4\in\Theta(n^2)\); \(f_5\in\Theta(2^n)\).

**Exercise 2.** \(\lceil\log_2n\rceil\) iterations for n≥1; n=1 runs 0 iterations. O(log n) time, O(1) space in the bounded machine-integer model.

**Exercise 3.** \(\sum_{i=0}^{n-1}i=n(n-1)/2\), hence Θ(n²).

**Exercise 4.** i takes values 1,2,4,... below n. Total operations \(1+2+4+\cdots<2n\), hence Θ(n) for sufficiently large n.

**Exercise 5.** (1) Θ(log n); (2) Θ(n log n); (3) Θ(n); (4) Θ(2ⁿ), under the stated assumptions.

**Exercise 6.** Scan: O(nq), auxiliary RAM O(1). Sort: O(n log n + q log n), RAM depends on algorithm and data. Hash set: O(n+q) average, RAM O(n). With changing data, maintenance and consistency costs must be included.

**Exercise 7.** There are \(2^n\) subsets. Each element appears in \(2^{n-1}\) subsets, totaling \(n2^{n-1}\) element writes; output volume Θ(n2ⁿ) if written as full lists.

**Exercise 8.** Copying takes Θ(n) time and Θ(n) auxiliary space; `max` scans in Θ(n). Whole function: Θ(n) time, Θ(n) auxiliary space.

**Exercise 9.** True: n≤n² for n≥1. Yet Θ(n) is a tighter description of growth order.

**Exercise 10.** For b-bit W: \(2^{b-1}\le W<2^b\). Time proportional to W grows exponentially in b, though linear in the numeric value W.

**Exercise 11.** When capacity doubles, total copied elements across n appends are bounded by a geometric series summing to O(n). Dividing by n steps gives O(1) amortized.

**Exercise 12.** Big-O says nothing about 50 ms per call, network round trips, timeouts, response size, or API limits. With 1,000 sequential calls, average latency alone corresponds to ~50 seconds in a simple model. Batch APIs or bounded concurrency can help, though rate limits, retries, and consistency must be addressed.

**Exercise 13.** O(V+E) time, O(V) auxiliary space in the standard BFS/DFS model. With E=Θ(V²), time can be Θ(V²) when all edges must be traversed.

**Exercise 14.** No. For n=10, \(100n^2=10,000\) while \(2^{10}=1,024\). For n=30, \(100n^2=90,000\) while \(2^{30}=1,073,741,824\). Exponentials outgrow polynomials for large n, yet constants and crossover points still govern specific cases.

## 24. Self-Check List

Before finalizing a complexity conclusion:

- [ ] Defined n, V, E, W, q, or other size variables?
- [ ] Distinguished **element count, parameter value, and representation bit count**?
- [ ] Specified whether analyzing **time** or **memory**?
- [ ] Stated **best-case, average-case, worst-case, expected, or amortized**?
- [ ] Chosen a cost model and basic operations?
- [ ] **Added** sequential loops and **counted actual iterations** for nested loops?
- [ ] For recursion, identified subcall count, sizes, and work per node?
- [ ] Checked for missed array copies, allocations, helper functions, or I/O?
- [ ] Distinguished upper bound O from tight bound Θ?
- [ ] Evaluated preprocessing and query count?
- [ ] Included output size to be written?
- [ ] Considered RAM, stack, cache, disk, network, and wait times?
- [ ] Tested small, large, boundary, and worst-case inputs?
- [ ] Measured empirically with a reproducible method?

## 25. Summary

**Constant growth** describes work that does not increase with the considered input size. **Logarithmic growth** arises when processing space shrinks by a ratio or a progress variable multiplies by a fixed factor. **Linear growth** typically accompanies data traversal. **Polynomial growth** rises as a fixed power of size; **n log n** is widespread in sorting. **Exponential growth** arises when possibilities or branches multiply per element, as in subset enumeration or uncached recursion.

**O, Ω, and Θ** notations express upper, lower, and tight bounds on cost functions. They are tools for predicting scalability, **not replacements for measuring** runtime, RAM, I/O, network latency, and real system limits.

When analyzing algorithms, the most important question is not merely **"What is the Big-O?"**, but **"Under which size is cost measured, why does that growth rate arise, and does this assessment still hold when deployed on real data?"**
