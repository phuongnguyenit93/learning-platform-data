# Input Size and Operation-Counting Models

Two algorithms that both process "an integer" do not necessarily have the same cost: the number `7` and a number with one million digits are entirely different objects in terms of the amount of data required to represent them. Conversely, when searching a list of 10,000 elements, the number of elements is usually a more useful measure than the largest value appearing in the list. To say that an algorithm is "fast", "slow", or "has complexity \(O(n)\)", we must first answer:

> **What is \(n\) the size of, and how is each operation costed?**

If these two questions are answered wrongly, an analysis may look algebraically rigorous yet fail to reflect how much work the program actually needs to perform.

This is the lesson **"Input Size and Operation-Counting Models"** in the **Cost Analysis** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Its content lays the foundation for analyzing algorithms, data structures, and complexity, while connecting how information is represented to execution costs in operating systems, networks, databases, and practical problems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the appropriate **input size** for arrays, strings, integers, matrices, graphs, and multi-parameter data.
2. Distinguish the **input value** from the **representation length** of the input.
3. Choose a **basic operation** and an explicit cost model, rather than loosely saying "count each line once".
4. Compute the number of operation executions in sequential loops, nested loops, loops with bounds depending on outer variables, multiplying/halving loops, and recursion.
5. Distinguish the cost function on **a specific input** from the best-case, worst-case, and average-case costs at the same size.
6. Understand the meaning and limitations of \(O\), \(\Theta\), and \(\Omega\) notations.
7. Recognize hidden costs: array copying, string comparison, multi-bit integers, disk access, database queries, and network data transmission.
8. Present a cost analysis with consistent **assumptions, counts, and conclusions**.

## 2. Input Size Is Not Always a Single Number \(n\)

When measuring algorithm cost, we must choose one or more quantities describing the scale of work. In many sequence-processing algorithms, \(n\) is the **number of elements**. However, that is not a universal definition.

| Input data | Commonly used measure | Additional details to specify |
|---|---|---|
| List, array | \(n\): number of elements | Do elements have fixed size and processing cost? |
| String | \(n\): number of characters, code points, or bytes | Encoding, access operation, and rule for "character" |
| Integer | \(b\): number of representation bits | Do not confuse integer magnitude with bit length |
| Two lists | \(n,m\): two lengths | Do not assume \(n=m\) automatically |
| Matrix | \(r,c\): number of rows, number of columns | Dense or sparse matrix; access cost |
| Graph | \(V\): number of vertices, \(E\): number of edges | Directed/undirected graph, storage representation |
| Data table | \(N\): number of rows, \(w\): record width | Indexes, selectivity, I/O, result size |
| Data file | \(B\): number of bytes | Number of reads, block size, compression format |
| Network | \(B\): number of bytes, \(M\): number of messages | Latency, bandwidth, and transmission policy |
| Multi-dimensional problem | \(n_1,n_2,\ldots,n_k\) | Is any relationship between dimensions guaranteed? |

A size variable is only useful when we explicitly state **what it measures** and **the assumptions about data units**.

### 2.1. Specific Input and Input Size

Denote by \(x\) a specific input, and by \(s(x)\) the size of that input under the chosen measure. Then:

\[
s:\mathcal{I}\longrightarrow\mathbb{N},
\]

where \(\mathcal{I}\) is the domain of valid inputs.

For example, with a list:

\[
x=[4,8,1,8],\qquad s(x)=4.
\]

The two lists `[4,8,1,8]` and `[8,8,8,8]` both have size 4, yet a search algorithm may perform a different number of comparisons depending on the target being searched for and where it appears.

Therefore, **having the same size does not imply having the same runtime cost**. This is why we must distinguish the cost function \(C(x)\) on a specific input from cost functions summarized by size.

### 2.2. Integer Value Is Not Number of Bits

If \(N\) is a positive integer, the minimum number of bits to represent \(N\) in unsigned binary is:

\[
b(N)=\lfloor\log_2 N\rfloor+1.
\]

For \(N=0\), by convention the minimal unsigned representation requires one bit `0`.

Examples:

| Value \(N\) | Binary form | Number of bits |
|---:|---|---:|
| 7 | `111` | 3 |
| 8 | `1000` | 4 |
| 255 | `11111111` | 8 |
| 256 | `100000000` | 9 |

An algorithm that runs a loop \(N\) times may perform \(\Theta(N)\) steps, but **in terms of input bit length** \(b\), this can be \(\Theta(2^b)\) when \(N\) is close to \(2^b\).

This is a fundamental distinction in analyzing arithmetic problems: **"linear in the value \(N\)" can be exponential in the representation length of \(N\) itself**.

### 2.3. Two or More Independent Sizes

Suppose we iterate over all pairs \((a_i,b_j)\) from two lists of lengths \(n\) and \(m\). The number of pairs is:

\[
n\times m,
\]

not necessarily \(n^2\).

We can write \(\Theta(n^2)\) only when **it is known** that the two lists have equal size or grow together with an appropriate relationship. If \(n=10^6\) and \(m=2\), \(\Theta(nm)=\Theta(n)\) when \(m\) is treated as a constant; if both grow, both parameters must be retained.

Using a single variable \(N=n+m\) can be convenient in some problems, but we cannot arbitrarily replace \(\Theta(nm)\) with \(\Theta(N^2)\) in both directions: \(nm\) can be much smaller than \((n+m)^2\) when one list is much shorter.

## 3. Operation-Counting Models: From Source Code to Formulas

Execution time measured in seconds is influenced by CPU, compiler, caches, operating system, garbage collector, system load, disk, and network. Algorithm analysis typically begins with an **abstract model** that assigns costs to chosen operations.

### 3.1. A General Counting Formula

Suppose an algorithm has operation types \(1,\ldots,k\). For an input \(x\):

- \(N_i(x)\) is the **number of times** operation type \(i\) is executed.
- \(c_i(x)\) is the **cost** of one execution of type \(i\) in the chosen model, or an appropriate cost value if all executions of the same type have the same cost.

Then the total cost can be modeled as:

\[
C(x)=\sum_{i=1}^{k} c_i(x)N_i(x).
\]

If each invocation has a varying cost, we must write the sum of costs of **individual invocations**, or index \(c_{i,j}(x)\). The formula above is a tool for thinking, not a default assumption that every operation has constant cost.

In a simple **unit-cost** model, certain basic operations are assigned the value \(1\), such as a machine-integer comparison, an assignment, or an index increment. Then the total number of basic operations serves as a cost estimate.

### 3.2. Choose the "Basic Operation" Before Counting

Consider the search algorithm:

~~~python
def find_first(a: list[int], target: int) -> int:
    for i in range(len(a)):
        if a[i] == target:
            return i
    return -1
~~~

We can choose **one comparison `a[i] == target`** as the operation to count. The reason: the number of comparisons reflects the main portion of the work, is easy to analyze, and provides a common basis when comparing search algorithms.

This is **not** a count of individual machine instructions. One comparison includes array indexing, reading the value, comparing, and possibly implicit language operations. Analysis based on a model assumes the cost of those operations is bounded by an appropriate constant.

### 3.3. Two Important Models: Unit-Cost RAM and Bit-Cost

The **unit-cost RAM model** typically assumes:

- Accessing a memory cell at a valid address takes constant cost.
- Basic operations on a **machine word of an assumed suitable size** take constant cost.
- Long operations such as copying an \(n\)-element sequence do **not** automatically become \(O(1)\).

This model is useful for algorithms on arrays, lists, hash tables, and many data structures.

The **bit-cost model** (*bit complexity*) cares about the number of bits that must be read, stored, and transformed:

- Reading or writing \(b\) bits requires at least an amount of work related to \(b\) in sequential models.
- Adding two \(b\)-bit integers using bit-by-bit addition costs \(O(b)\).
- Multiplying, dividing, or taking remainders on very large integers usually has a cost depending on \(b\), not a constant-cost operation.

A proof of \(\Theta(\log N)\) **divisions** is not automatically \(\Theta(\log N)\) **bit operations** if each division operates on multi-bit integers.

### 3.4. Things That Should Not Be Unconditionally Treated as \(O(1)\)

- Comparing two long strings may require reading many characters.
- Copying a list of \(n\) elements usually takes \(\Theta(n)\) time and corresponding auxiliary memory.
- Sorting a list is not a constant step just because the source code says `sort()`.
- Querying a database table is not \(O(1)\) just because it is called via a single method.
- Sending a large packet over a network requires considering byte count, bandwidth, and latency.
- Allocating memory or opening files has system-dependent costs; it is hard to model accurately with a simple RAM model.

Every analysis must answer: **which costs does this model ignore, and does ignoring them change the conclusion we need?**

## 4. Example 1: Counting Comparisons in Linear Search

Consider `find_first` on a list of \(n\) elements.

If the target first appears at index \(j\) (starting from 0), the algorithm performs exact:

\[
C(a,target)=j+1
\]

comparisons `==`.

If the target is not present, it performs:

\[
C(a,target)=n
\]

comparisons.

If \(n=0\), the algorithm returns immediately and performs **0 element comparisons**. It still needs a few control/function operations, but they are not part of the quantity we chose to count.

| Input \(a\), target | \(n\) | Number of `==` comparisons |
|---|---:|---:|
| `[]`, `7` | 0 | 0 |
| `[7,2,9,7]`, `7` | 4 | 1 |
| `[7,2,9,7]`, `2` | 4 | 2 |
| `[7,2,9,7]`, `9` | 4 | 3 |
| `[7,2,9,7]`, `4` | 4 | 4 |

**Conclusion:** the number of comparisons for a specific input depends on the position or presence of the target.

### 4.1. Step Count and Growth Time

In a model where each read/comparison operation has constant cost:

- Found at the first element: best-case time \(\Theta(1)\) for \(n\ge1\).
- Not found, or target only at the end: worst-case time \(\Theta(n)\).
- Auxiliary memory of the index-based implementation: \(O(1)\), excluding the input list.

Writing "linear search has complexity \(O(n)\)" usually refers to the **worst-case upper bound**; it does not claim that every run on a list of length \(n\) performs \(n\) comparisons.

### 4.2. How Much Detail Is Enough When Counting?

Suppose a `while`-loop version uses these operations:

~~~python
def find_first_while(a: list[int], target: int) -> int:
    i = 0
    while i < len(a):
        if a[i] == target:
            return i
        i += 1
    return -1
~~~

In the not-found case, if `len(a)` and `a[i]` are constant-cost operations in the model:

- Loop condition comparisons `i < n`: \(n+1\) times.
- Element comparisons `a[i] == target`: \(n\) times.
- Index increments `i += 1`: \(n\) times.
- Initialization `i = 0`: 1 time.
- Returning `-1`: 1 time.

If each listed operation is assigned cost 1, the total count is \(3n+3\) **under this exact catalog**. If `len(a)` or indexing is treated as separate operations, the coefficients and constants change. However, the worst-case conclusion \(\Theta(n)\) remains unchanged in models where each iteration has cost bounded above and below by positive constants.

This is why we need **transparency in the operation catalog**, rather than trying to find a single "unique operation count" across all languages and computers.

## 5. Counting Loops: Look at Execution Counts, Not Lines of Code

A single statement placed inside a loop may be executed millions of times. Conversely, a long block of code may execute only one branch. Cost depends on **how many times operations actually occur**, not the number of source lines.

### 5.1. A Single Linear Loop

~~~python
def sum_numbers(a: list[int]) -> int:
    total = 0
    for x in a:
        total += x
    return total
~~~

If \(n=|a|\), the addition `total += x` is executed exactly \(n\) times. In the machine-integer model with constant addition cost, total time is \(\Theta(n)\); auxiliary memory is \(O(1)\).

If integers have very large bit lengths, **a single addition** may not be constant. Then we must account for the bit lengths of the operands and intermediate sums. Thus the \(\Theta(n)\) above is tied to the **stated cost model**.

### 5.2. Two Sequential Loops: Add, Do Not Multiply

~~~python
for i in range(n):
    do_first(i)

for j in range(n):
    do_second(j)
~~~

Each of `do_first` and `do_second` runs \(n\) times; the total is \(2n\). If both take constant time and \(n\) varies:

\[
T(n)=an+bn+c=\Theta(n).
\]

Two **sequential** loops do not produce \(\Theta(n^2)\) cost. We must sum the iteration counts of sequential blocks.

With two lengths \(n,m\), we have:

\[
T(n,m)=\Theta(n+m)
\]

when both blocks actually traverse their full data and have positive constant cost per iteration.

### 5.3. Two Nested Loops: Multiply Iteration Counts

~~~python
for i in range(n):
    for j in range(m):
        process_pair(i, j)
~~~

For each value of `i`, the inner loop runs \(m\) times; there are \(n\) values of `i`. Total number of calls:

\[
C(n,m)=\sum_{i=0}^{n-1}m=nm.
\]

If `process_pair` costs \(\Theta(1)\), the pair-processing part alone costs \(\Theta(nm)\). The entire code also has outer-loop control cost \(O(n+1)\), so when bounds can be 0, a covering expression is \(O(nm+n+1)\). For \(n,m\ge1\), the total is \(\Theta(nm)\).

**Do not automatically write \(\Theta(n^2)\)** when the two lists have independent lengths.

### 5.4. Inner Bound Depending on Outer Loop: Triangular Sum

~~~python
for i in range(n):
    for j in range(i + 1):
        process_pair(i, j)
~~~

The inner loop does not run \(n\) times on every outer iteration; for `i=0` it runs 1 time, for `i=1` it runs 2 times, etc. The total number of calls is:

\[
C(n)=1+2+\cdots+n
=\sum_{i=0}^{n-1}(i+1)
=\frac{n(n+1)}{2}.
\]

Therefore, with constant cost per processing call:

\[
C(n)=\Theta(n^2).
\]

A variant iterating only over pairs with \(j>i\):

~~~python
for i in range(n):
    for j in range(i + 1, n):
        process_pair(i, j)
~~~

The number of pairs processed is:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}2.
\]

The two formulas differ in constants and diagonal elements, yet share the same order \(\Theta(n^2)\) when \(n\) is large. If a problem requires knowing the **exact number of pairs**, keep the exact formula rather than only writing \(O(n^2)\).

### 5.5. Exponentially Growing Loop: Logarithmic

~~~python
def doubling_steps(n: int) -> int:
    if n < 1:
        raise ValueError("n must be >= 1")
    k = 1
    steps = 0
    while k < n:
        k *= 2
        steps += 1
    return steps
~~~

After \(t\) iterations, \(k=2^t\). The loop terminates when:

\[
2^t\ge n.
\]

The smallest number of iterations satisfying the condition is:

\[
C(n)=\lceil\log_2 n\rceil,\qquad n\ge1.
\]

For \(n=1\), the iteration count is 0; for \(n=9\), the iteration count is 4 (`k` values after each iteration: 2, 4, 8, 16). Time with unit multiplication and comparison is \(O(1+\log n)\) for \(n\ge1\); the part growing with iteration count is \(\Theta(\log n)\) if \(n\ge2\).

A loop can also **halve** the problem size instead of doubling a variable:

~~~python
def halving_steps(n: int) -> int:
    if n < 1:
        raise ValueError("n must be >= 1")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

The iteration count is \(\lfloor\log_2 n\rfloor\). Both algorithms have a logarithmic iteration count, yet **they are not identical for every value of \(n\)**; ceiling and floor matter when an exact count is needed.

### 5.6. Nested Loops Are Not Always \(n^2\)

~~~python
for i in range(n):
    k = 1
    while k < n:
        inspect(i, k)
        k *= 2
~~~

There are \(n\) outer iterations, each with \(\lceil\log_2 n\rceil\) inner steps. The number of `inspect` calls equals:

\[
n\lceil\log_2 n\rceil.
\]

For \(n\ge2\) and constant cost per call, the total is:

\[
\Theta(n\log n).
\]

Conversely, nested loops can have a **linear** total when each element is processed only a bounded number of times. For instance, iterating over a structure of disjoint groups: the outer loop iterates over each group, and the inner loop iterates over elements of that group. If the total number of elements across all groups is \(n\), the total processing iterations remain \(n\), not mechanically "number of loops times \(n\)".

## 6. Same Input Size, Different Costs: Best, Worst, and Average Cases

For a specific input \(x\), let \(C(x)\) be the cost in the chosen model, and \(s(x)=n\) be the input size.

Then:

\[
C_{\max}(n)=\max_{s(x)=n}C(x)
\]

is the **worst-case cost** at size \(n\), if the maximum exists. Similarly:

\[
C_{\min}(n)=\min_{s(x)=n}C(x).
\]

These are two ways to aggregate many inputs of the same size into a single-variable function.

### 6.1. Linear Search

For a list of length \(n\ge1\):

- **Best case:** target at the beginning, requiring 1 comparison.
- **Worst case:** target at the end or absent, requiring \(n\) comparisons.
- **Average case:** a **probability distribution over inputs** must be chosen; there is no general "average" without stating assumptions.

If the target is known to **definitely appear** and its first position is uniformly distributed across the \(n\) indices, the expected number of comparisons is:

\[
E[C\mid\text{target present}]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}.
\]

This is an illustrative mathematical assumption, not a universal law of real data. If the first position is hit frequently due to caching or ordering, the distribution may skew toward small indices.

If there is a probability \(q\) that the target does not appear, and when it appears its first position is uniform over the \(n\) indices:

\[
E[C]=q\,n+(1-q)\frac{n+1}{2}.
\]

For different fixed values of \(q\), the coefficient of \(n\) changes; the worst case still requires \(n\) comparisons. Do not use an average under this distribution to guarantee latency for **every request**.

### 6.2. Clarify the Source of Randomness

There are at least two types of expectation analysis:

1. **Randomized algorithm:** the input is held fixed, and the step count varies because the algorithm makes random choices (e.g., random pivot in quicksort).
2. **Random input:** the algorithm is deterministic, while the input is drawn from an assumed distribution.

These two sources are not inherently the same. When using \(E[C]\), state clearly **which random variable** the expectation is taken over.

### 6.3. Amortized Cost Is Not Probabilistic Average Cost

A dynamic array can expand its capacity by a fixed factor when full. A single `append` at the moment of expansion must copy \(n\) elements, yet across a sequence of many operations, the total copying cost can be bounded by \(O(n)\), yielding **\(O(1)\) amortized insertion cost**.

This is **amortized analysis**: dividing the total cost of a sequence of operations by the number of operations under an accounting strategy, without necessarily relying on probability. It does not guarantee that **every** `append` takes constant time; nor is it automatically a statement about expectation.

When discussing "average", specify whether it is **average over an input distribution**, **expectation over algorithm randomness**, or **amortized over a sequence of operations**.

## 7. From Step Counts to Asymptotic Notation

Functions such as \(3n+3\), \(n(n+1)/2\), or \(2^n\) help count within the chosen model. When we only care about how cost grows at large sizes, we use asymptotic notation.

### 7.1. \(O\), \(\Omega\), \(\Theta\)

For nonnegative functions \(f(n),g(n)\) with \(g(n)>0\) from a sufficiently large threshold onward:

- \(f(n)=O(g(n))\) if there exist \(c>0,n_0\) such that \(f(n)\le c\,g(n)\) for all \(n\ge n_0\). This is an **asymptotic upper bound**.
- \(f(n)=\Omega(g(n))\) if there exist \(c>0,n_0\) such that \(f(n)\ge c\,g(n)\) for all \(n\ge n_0\). This is an **asymptotic lower bound**.
- \(f(n)=\Theta(g(n))\) if both \(f(n)=O(g(n))\) and \(f(n)=\Omega(g(n))\). This is an **asymptotically tight bound**.

Examples:

\[
3n+3=\Theta(n),\qquad
\frac{n(n+1)}2=\Theta(n^2).
\]

For \(n\ge1\):

\[
n\le n(n+1)/2\le n^2
\]

(when \(n=1\), both sides equal 1); sufficient to see that the triangular sum grows at order \(n^2\) asymptotically, although this inequality only gives a linear lower bound. To prove the quadratic lower bound, use:

\[
\frac{n(n+1)}{2}\ge\frac12n^2,\qquad n\ge1.
\]

### 7.2. \(O\) Is Not Necessarily an Exact Count

If the operation count is \(5n+20\):

- We can say \(O(n)\) — a suitable upper bound.
- We can say \(\Theta(n)\) — a suitable tight bound.
- We can also say \(O(n^2)\) — **true as an upper bound**, though less informative.
- We cannot conclude "runs in exact \(n\) operations" just because \(O(n)\) is written.

In addition, distinguish:

- **Lower bound of a chosen cost function:** \(C_{\max}(n)=\Omega(n)\) is a statement about the worst-case cost of a specific algorithm.
- **Lower bound of a problem:** proving that **every algorithm in the considered model** requires at least a certain amount of work, e.g., having to inspect enough data in some situation.

They are not the same claim. Do not infer from an algorithm having cost \(\Omega(n)\) that **no faster algorithm exists**.

### 7.3. Common Orders of Growth

| Order | Model example | Intuitive meaning |
|---|---|---|
| \(O(1)\) | Array access at a valid index in RAM | Does not grow with the number of elements considered |
| \(O(\log n)\) | Binary search on a sorted sequence | Each step eliminates roughly half the candidates |
| \(O(n)\) | Scanning a sequence | Work proportional to the number of elements |
| \(O(n\log n)\) | Certain comparison sorting algorithms | Multiple levels of processing totaling \(O(n)\) per level |
| \(O(n^2)\) | Comparing all pairs of elements | Number of pairs grows quadratically |
| \(O(2^n)\) | Enumerating all subsets of \(n\) elements | There are \(2^n\) subsets |
| \(O(n!)\) | Enumerating all permutations of \(n\) elements | There are \(n!\) permutations |

The table describes **certain algorithms/models**, not a claim that every problem in those categories has that exact cost order. For example, comparison-based sorting has specific lower bounds in a particular model, whereas sorting integer keys in a bounded range can use different methods.

### 7.4. Asymptotic Notation Does Not Replace Actual Measurement

An \(O(n)\) algorithm with a large constant factor may still be slower than an \(O(n\log n)\) algorithm on small or medium inputs. Caches, parallelism, implementation details, number of allocations, and I/O operations can create large practical differences.

Asymptotic analysis helps forecast **growth behavior** as scale increases, not directly provide milliseconds on a specific device.

## 8. Recursion: Writing Recurrence Equations to Count Work

For recursive algorithms, the number of operations is often described by a **recurrence equation** (*recurrence*). Each call handles part of the work and then recurses on smaller inputs.

### 8.1. Binary Search

With a sorted sequence and constant-cost comparisons, binary search retains roughly half the elements after each step:

\[
T(n)\le T(\lceil n/2\rceil)+c,
\qquad n\ge2,
\]

and \(T(1)\le d\), where \(c,d>0\) are model constants.

After \(k\) halvings, the remaining size is roughly \(n/2^k\). When:

\[
\frac{n}{2^k}\le1,
\]

we have \(k\ge\log_2 n\). Hence the number of levels to examine is \(O(\log n)\); on cases where the algorithm truly must traverse all levels, the cost is \(\Theta(\log n)\). To include the empty sequence as well, one often writes the bound \(O(1+\log(n+1))\), or separates \(n=0\).

**Important:** The "halving" rule is not enough if each level also **copies the entire half-array**. If an operation creates a new list on each step, work outside recursion can depend on the remaining list size. The total copying cost across levels can be:

\[
n+n/2+n/4+\cdots<2n,
\]

so total time can become \(O(n)\) instead of \(O(\log n)\). To achieve logarithmic time in an array model, use **boundary indices** instead of repeatedly creating half-array copies.

### 8.2. Merge Sort

Suppose there are \(n=2^k\) elements, and the algorithm splits the sequence into two equal halves. Each half is sorted recursively, then the two sorted sequences are **merged** in \(\Theta(n)\) work.

Typical recurrence:

\[
T(n)=2T(n/2)+cn,\qquad n>1,
\]
\[
T(1)=d.
\]

At each **level** of the recursion tree, the total size of subarrays is \(n\), so total merge cost at that level is \(cn\). There are \(\log_2n\) merge levels. The base cost of \(n\) leaves is \(dn\). Therefore:

\[
T(n)=cn\log_2n+dn=\Theta(n\log n).
\]

When \(n\) is not a power of 2, branches may differ by one element; balanced splitting still leads to \(\Theta(n\log n)\) in a similar model.

In a merge sort implementation with an auxiliary array for merging, **auxiliary memory** can be \(O(n)\) for the temporary array along with \(O(\log n)\) for the recursion stack. One must not infer \(O(\log n)\) memory solely from recursion depth if the merge operation allocates substantial data regions.

### 8.3. Some Recurrence Forms and Assumptions

| Recurrence form | Typical cost order | Assumptions |
|---|---|---|
| \(T(n)=T(n-1)+c\) | \(\Theta(n)\) | Constant work per level |
| \(T(n)=T(\lfloor n/2\rfloor)+c\) | \(\Theta(\log n)\) | \(n\ge2\), constant per level |
| \(T(n)=2T(n/2)+cn\) | \(\Theta(n\log n)\) | Balanced split; \(n\) a power of 2 for brevity |
| \(T(n)=2T(n/2)+c\) | \(\Theta(n)\) | \(O(n)\) recursion nodes, constant work per node |
| \(T(n)=T(n-1)+cn\) | \(\Theta(n^2)\) | Work per level proportional to that level's size |

The forms above assume **defined base cases**, smaller subcall sizes, and feasible steps. A recurrence written without accurately describing work **outside subcalls** will lead to wrong conclusions.

### 8.4. Step Counting Does Not Automatically Prove Termination

To use a recurrence like `T(n)=T(n-1)+c`, there must be an input domain and a base case, e.g., `T(0)=d`, and a guarantee that \(n\) approaches 0.

A recursive call yielding `T(n)=T(n)+c` does not decrease in size; it cannot be interpreted as a finite time-counting equation in the usual way. **Proving progress and termination** is a prerequisite for accurately analyzing an algorithm's cost on the considered domain.

## 9. Graph Size: Why Must \(V\) and \(E\) Go Together?

A graph can be described by its number of vertices \(V\) and number of edges \(E\). Two graphs with the same \(V\) can have vastly different edge counts:

- **Sparse:** \(E\) is small, e.g., a tree with \(E=V-1\) when \(V\ge1\).
- **Dense:** for a simple undirected graph with no self-loops, \(E\) can reach \(V(V-1)/2\).

Thus, using only \(n=V\) sometimes obscures the cost of processing edges.

### 9.1. BFS Traversal with Adjacency Lists

Pseudocode:

~~~text
BFS(G, start):
    mark start
    enqueue start
    while queue is not empty:
        u = dequeue front of queue
        for each vertex v adjacent to u:
            if v is not visited:
                mark v
                enqueue v
~~~

With adjacency lists and a queue supporting suitable amortized or worst-case \(O(1)\) enqueue/dequeue:

- Each vertex is enqueued **at most once** thanks to marking.
- Each adjacency list of a visited vertex is scanned once.
- The total number of entries in adjacency lists equals \(E\) for directed graphs; and \(2E\) for undirected graphs if each edge appears at both endpoints.

If a `visited` structure is initialized for all \(V\) vertices, the cost is bounded by:

\[
T(V,E)=O(V+E).
\]

When traversing all connected components (or when the reachable component covers the entire graph), the algorithm must inspect all vertices and corresponding adjacency entries, so the cost is typically \(\Theta(V+E)\) in this model.

If BFS is run from only a single vertex on a disconnected graph, it may visit only a small portion of the graph; one should not say **every single-source BFS** performs exact \(\Theta(V+E)\) operations.

### 9.2. Adjacency Matrix Changes the Counting Model

If the graph is stored as a **\(V\times V\) adjacency matrix**, finding the neighbors of a vertex may require scanning \(V\) cells of the corresponding row. Inspecting at most \(V\) vertices gives a matrix-scanning cost bound of:

\[
O(V^2).
\]

This does not contradict \(O(V+E)\) above: **different data representations produce different operation costs**.

| Graph representation | Typical storage space | Traversing vertices/edges |
|---|---|---|
| Adjacency list | \(O(V+E)\) | Full traversal typically \(\Theta(V+E)\) |
| Adjacency matrix | \(\Theta(V^2)\) | Scanning adjacency rows of all vertices typically \(\Theta(V^2)\) |

For sparse graphs, adjacency lists typically save space and scans. For dense graphs or when fast edge-existence checks between two vertices are required, adjacency matrices have specific advantages; the choice should be based on **dominant operations and memory limits**.

### 9.3. \(V+E\) Is a Better Measure for Edge-Traversing Algorithms

If a problem processes each vertex and each edge at most a few times, the operation count is usually written:

\[
\Theta(V+E)
\]

under the adjacency-list representation model. This formula avoids artificially collapsing \(V\) and \(E\) into one variable when the goal is to understand the separate effects of vertex count and edge density.

## 10. Strings, Large Integers, and Representation Size

### 10.1. Strings Have at Least Three Ways to Measure Length

A string can be measured by:

1. **Number of bytes** of its encoded representation.
2. **Number of Unicode code points**.
3. **Number of user-perceived character clusters** (*grapheme clusters*).

These measures are not necessarily equal for Unicode text. Hence, when analyzing string-search algorithms or input length limits, the measure must be stated clearly.

In Python, `len(text)` gives the string length in code points of the `str` object under Python's Unicode model; `len(text.encode("utf-8"))` gives the byte count after UTF-8 encoding. The user-visible length may differ from both.

~~~python
text = "Aé"
print(len(text))                     # 2 code points as written
print(len(text.encode("utf-8")))      # 3 UTF-8 bytes
~~~

In practice, also note that visually equivalent Unicode strings can have different code point representations. If an algorithm compares text using Unicode normalization or locale rules, the cost and meaning of a comparison can change.

### 10.2. String Comparison Is Not Constant Time Regardless of Length

Suppose two strings of up to \(L\) characters are compared for equality. When two strings are identical or differ only at the last character, a sequential comparison algorithm may have to read \(\Theta(L)\) characters.

When using linear search on a list of \(n\) strings:

- At most \(n\) key comparisons may be needed.
- If each comparison takes up to \(O(L)\) in the maximum length, the total upper bound can be \(O(nL)\).

Do not merely write \(O(n)\) if string length is also an important variable. For complex objects, the cost of `==`, hashing, or ordering comparisons depends on data type and implementation.

### 10.3. A Loop by **Value** Can Be Exponential in Bit Count

~~~python
def count_until_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    total = 0
    for _ in range(n):
        total += 1
    return total
~~~

In terms of the **integer value** \(n\), the loop executes exact \(n\) increments of `total`: \(\Theta(n)\) unit-cost steps.

However, if the input is a positive integer with \(b\) bits, we have:

\[
2^{b-1}\le n<2^b.
\]

Therefore, the algorithm's iteration count lies in:

\[
2^{b-1}\le C(n)<2^b.
\]

It grows **exponentially with respect to \(b\)**. With arbitrary-precision integers, incrementing `total` also incurs bit cost depending on the intermediate value's length, though the iteration count alone suffices for an exponential lower bound.

This is why an algorithm that "loops up to the input value" can become very slow even when the user only sends a binary string of a few dozen or a few hundred bits.

### 10.4. Reading, Writing, and Output Size Also Have Costs

If an algorithm must output all \(2^n\) bit strings of length \(n\), the **output volume** alone consists of:

\[
n2^n
\]

data bits, excluding delimiters. In a bit-by-bit writing model, the algorithm needs at least \(\Omega(n2^n)\) write operations. No optimization can print all those strings using only \(O(n)\) bit-write operations.

When a problem requires a large list, matrix, solution set, or output file, consider **output size** alongside input size. An algorithm can spend substantial time merely generating and outputting data, even when its internal computation is very simple.

## 11. Hidden Costs in Language and Library Operations

In high-level programming languages, a single line of code may invoke a complex algorithm or allocate a large amount of memory. Cost analysis must examine **operation semantics and data structures**, not just line counts.

### 11.1. Examples of Common Python Operations

| Expression or operation | Commonly considered cost | Conditions and notes |
|---|---|---|
| `a[i]` on `list` | \(O(1)\) | Valid index; array access model |
| `len(a)` on `list` | \(O(1)\) | List maintains length information |
| `x in a` where `a` is `list` | \(O(n)\) worst case | May have to compare up to \(n\) elements |
| `x in s` where `s` is `set` | Expected \(O(1)\) in a suitable hash model | Can degrade due to collisions, hash/comparison costs |
| `a[:k]` on `list` | \(\Theta(k)\) | Creates a new list and copies \(k\) references |
| `a.copy()` of length \(n\) | \(\Theta(n)\) | Shallow copy of references, not cloning all child objects |
| `a.append(x)` | \(O(1)\) amortized | Occasionally must expand memory and copy data |
| `sum(a)` | \(\Theta(n)\) addition operations | Cost of one addition also depends on element type |
| `sorted(a)` | In comparison model, typically \(O(n\log n)\) worst case for Timsort | Copying/space and comparison costs must be considered |
| `dict[key]` | Expected \(O(1)\) lookup in common hash model | Hashing, comparison, and collision costs depend on keys |

These statements rely on standard assumptions for built-in types and appropriate cost models; they do not turn into constant guarantees for every object or every environment.

### 11.2. List Slicing Inside Recursion Changes Cost

Two binary search ideas may look similar:

~~~python
# Using indices: does not create array copies across iterations.
left, right = 0, len(a)
while left < right:
    mid = (left + right) // 2
    if a[mid] < target:
        left = mid + 1
    else:
        right = mid
~~~

~~~python
# Using list slicing: incurs copy operations.
while len(a) > 1:
    mid = len(a) // 2
    if a[mid] < target:
        a = a[mid + 1:]
    else:
        a = a[:mid + 1]
~~~

The second example only illustrates **a copying choice**, not a complete search algorithm with the same postcondition and not a direct drop-in replacement for the first snippet. Yet the hidden cost is notable: slicing a list of length \(k\) typically requires \(\Theta(k)\) work to create the new list.

If list sizes shrink roughly by half each time, the total number of copied elements can be:

\[
n+n/2+n/4+\cdots=O(n).
\]

Thus a design using \(O(\log n)\) iterations does **not necessarily** have \(O(\log n)\) total time.

### 11.3. Building Strings by Repeated Concatenation

Suppose we build a string from \(n\) pieces of roughly equal length. If we repeatedly create a **new string** by concatenating the existing string with the next piece, we may have to copy prefixes totaling length:

\[
1+2+\cdots+n=\Theta(n^2)
\]

in the number of pieces, when each piece has constant length. Runtime optimizations can alter actual cost, so one should not claim every `+=` in every Python implementation is necessarily quadratic.

A clearer way to express "collect then join once" is:

~~~python
pieces: list[str] = []
for i in range(n):
    pieces.append(str(i))
result = "".join(pieces)
~~~

Given already-built pieces with total length \(L\), `join` needs to process \(\Theta(L)\) data to build the resulting string. The cost of creating `str(i)` also depends on the **number of digits** of \(i\); therefore the cost of the entire code is not just \(n\) if we count every generated character.

### 11.4. Do Not Confuse an API Call with a Unit of Work

The snippet:

~~~python
rows = database.execute("SELECT * FROM events")
~~~

is a single call at the source-code level. Underneath, however, it may involve SQL parsing, query planning, reading millions of rows, network transmission, data decoding, and result allocation. Its cost cannot be inferred as \(O(1)\) merely because the method is called once.

When writing a cost report, list the **subroutines** and analyze or cite their cost contracts; do not use a function name as a substitute for reasoning.

## 12. Memory, I/O, and Network: Not Every Cost Is CPU Time

### 12.1. Distinguish Data Size from Auxiliary Space

**Input space** is the memory needed to hold the input data; **auxiliary space** is the additional memory used by the algorithm beyond the input, which by analytical convention may exclude output.

Examples:

- Index-based linear search: \(O(1)\) auxiliary space.
- Copying an \(n\)-element list: \(\Theta(n)\) space for the copy.
- Iterative binary search: \(O(1)\) auxiliary space.
- Recursive binary search: \(O(\log n)\) stack space in a model where each call uses a constant number of memory cells.
- Merge sort using an auxiliary merge array: may require \(O(n)\) auxiliary space.
- BFS traversal on a finite graph: visited/queue structures require \(O(V)\) auxiliary space in common implementations.

If an algorithm **returns a list of \(n\) elements**, output memory may be \(\Theta(n)\) even if the auxiliary memory used during processing is constant by convention. Be explicit about whether output is included in total space.

### 12.2. Block I/O Model

When data exceeds RAM, disk reads/writes can dominate execution time. An abstract model views data as transferred in **blocks** consisting of \(B\) records or a fixed byte amount.

If a file has \(N\) records stored contiguously, a full scan may require roughly:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

block reads, when a block holds \(B\) records and ignoring control overhead, caches, and special layouts. Although \(N\) records are still examined on the CPU, the number of **block accesses** is a different metric.

An algorithm with fewer comparisons that requires many random reads can be slower than a sequential scan in a storage environment. Therefore, databases and external-memory algorithms often analyze **I/O count** separately from CPU operation count.

### 12.3. Database Indexes

For a key-filtering query:

~~~sql
SELECT id, value
FROM records
WHERE key = :key;
~~~

Two possible execution plans include:

- **Table scan:** inspects many or all \(N\) rows; row-level work can be \(\Theta(N)\) in a full scan.
- **Tree-index lookup:** under certain balanced index structures, key-finding steps can grow logarithmically with entry count, plus the cost of reading result records.

However, actual cost depends on the number of returned rows \(k\), additional filters, index type, statistics, selectivity, record storage layout, caches, and I/O count. One cannot infer "an indexed query always takes \(O(\log N)\) total time" while ignoring having to **return \(k\) rows**.

In a simple model, we can write cost in terms of two parameters:

\[
T(N,k)\approx T_{\text{locate}}(N)+T_{\text{output}}(k).
\]

If a query returns 100,000 rows, reading and transmitting that amount of data alone is a significant cost.

### 12.4. Network: Fixed Latency and Per-Byte Cost

An idealized model for the time to transmit a message of size \(S\) bytes can be:

\[
T(S)\approx L+\frac{S}{R},
\]

where \(L\) is initial latency and \(R\) is effective transmission rate (bytes/second). This formula is only an **approximation**: it omits contention, handshakes, packetization, retransmissions, congestion, endpoint processing, and many other conditions.

If an algorithm must send \(M\) small messages sequentially, the **number of exchanges** can matter more than total bytes. Conversely, for very large messages, bandwidth and byte count become the main factors.

Thus distributed algorithms often analyze simultaneously:

- **Number of messages**.
- **Total data transferred**.
- **Number of exchange rounds / round trips**.
- **Parallelism and synchronization points**.

Two approaches with the same number of CPU calculations can still have vastly different latencies due to network costs.

### 12.5. CPU Cache and Memory: One Access Does Not Always Take the Same Time

In the simple RAM model, accessing an array element is constant. On real hardware, sequential access to a contiguous memory region usually utilizes caches better than scattered access across many regions.

Consequently, two algorithms of the same \(O(n)\) order can differ significantly in **practical constant factors**. When optimizing programs, asymptotic analysis should be combined with knowledge of data layout, cache locality, allocations, and benchmarks in the target environment.

## 13. From Theoretical Counting to Empirical Measurement

Static analysis and performance measurement answer different questions:

- **Operation analysis:** predicts how work grows as input grows in a chosen model.
- **Benchmarking:** measures time, memory, or resources on a specific implementation and environment.
- **Profiling:** identifies which parts of a program consume resources.
- **Correctness testing:** verifies that output meets the specification; it must not be replaced by speed measurement.

### 13.1. Example: Designing a Meaningful Measurement

Suppose we want to compare linear search and binary search. For a fair measurement, we must decide:

1. **Same goal:** find the first position, or merely check existence?
2. **Same valid data:** binary search requires a sorted sequence.
3. **Include preprocessing or not:** if sorting or indexing must happen per query, include that cost.
4. **How many lookups:** once or millions of times on the same data? Index-building cost can be amortized over many queries.
5. **Target position:** front, middle, end, or absent; distribution of cases.
6. **Data type:** machine integers, long strings, or objects with complex comparisons.
7. **Environment:** Python/interpreter, memory, caches, compiler, other system workloads.

If binary search is measured only on a pre-sorted sequence while linear search is measured on different data, the comparison may not reflect the same task.

### 13.2. Sample Timing Code, Not a General Proof

~~~python
from time import perf_counter
from bisect import bisect_left


def linear_find(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1


def binary_find(a: list[int], x: int) -> int:
    # Precondition: a is sorted in non-decreasing order.
    i = bisect_left(a, x)
    return i if i < len(a) and a[i] == x else -1


a = list(range(100_000))
target = -1

for function in (linear_find, binary_find):
    started = perf_counter()
    result = function(a, target)
    elapsed = perf_counter() - started
    print(function.__name__, result, elapsed)
~~~

This is only an **illustrative measurement**. A single measurement suffers from noise and poorly reflects the timing distribution; for a more reliable benchmark, repeat runs, separate data setup from the timed region according to the goal, verify identical results, use multiple sizes, and report hardware/software context.

### 13.3. Log–Log Plots and Inferring Growth Orders

If we observe runtime \(T(n)\) at sizes increasing by a factor of 2, we can inspect the ratio:

\[
\frac{T(2n)}{T(n)}.
\]

Over a sufficiently large size range not dominated by other factors:

- For \(T(n)\approx cn\), the ratio is near 2.
- For \(T(n)\approx cn^2\), the ratio is near 4.
- For \(T(n)\approx cn\log n\), the ratio is near \(2\log(2n)/\log n\), approaching 2 as \(n\) grows.
- For \(T(n)\approx c\log n\), the ratio approaches 1.

This is only an **empirical hint**, not a proof of asymptotic order. Cache boundaries, memory, jitter, compiler optimizations, allocation costs, and varying data can make the ratio fluctuate sharply.

## 14. Synthesis Example: Detecting Duplicate Elements

Problem:

> Given a finite list \(a\) of \(n\) keys. Return `True` if at least two distinct positions hold the same key; otherwise return `False`. Do not mutate the original list.

This problem demonstrates how **specification**, **data structures**, and **counting models** influence cost conclusions.

### 14.1. First Approach: Pairwise Comparison

~~~python
def has_duplicate_pairs(a: list[int]) -> bool:
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] == a[j]:
                return True
    return False
~~~

When **no keys are duplicated**, every index pair \(i<j\) is checked. The number of equality comparisons is:

\[
C_{\text{pairs}}(n)=\frac{n(n-1)}2.
\]

Hence worst-case comparisons are \(\Theta(n^2)\) as \(n\) grows. Auxiliary memory is \(O(1)\) in a model where keys and indices have fixed machine size.

**Best case:** if `n≥2` and the first two elements match, only 1 comparison is needed before returning `True`. The number of iterations on a specific input depends on **the positions of duplicate keys**.

### 14.2. Second Approach: Using a Set

~~~python
def has_duplicate_set(a: list[int]) -> bool:
    seen: set[int] = set()
    for value in a:
        if value in seen:
            return True
        seen.add(value)
    return False
~~~

With hashable keys and an appropriate hashing policy:

- The loop inspects at most \(n\) elements.
- Each membership check/insertion in `set` typically has **expected or average cost \(O(1)\)** in a suitable hash model.
- Therefore, average/expected cost under those assumptions can be \(O(n)\).
- Auxiliary memory when there are no duplicates is \(O(n)\) for storing up to \(n\) keys.

**Do not write "always \(O(n)\) in all cases" without stating the hashing model.** Collisions, expensive hash functions, or large keys can affect cost. In the worst case of some hash table implementations, operations can be substantially slower.

### 14.3. Both Share the Same Specification but Have Different Trade-offs

| Property | Pairwise comparison | Using a set |
|---|---|---|
| Required result | Duplicate exists or not | Duplicate exists or not |
| Worst-case time in constant key-comparison model | \(\Theta(n^2)\) | Depends on hash/collision guarantees |
| Commonly expected time | Can be near-quadratic if many distinct keys | \(O(n)\) under suitable hash model |
| Auxiliary space | \(O(1)\) | \(O(n)\) |
| Data requirement | Keys support equality comparison | Keys are hashable; consistent hash and equality |
| Side effects | Does not modify input | Does not modify input |

If keys are **strings of length \(L\)**, comparison or hashing may need to read up to \(O(L)\) characters. Then **key size** must also be considered, rather than counting only outer-loop iterations and declaring every key operation constant.

This problem shows that proper analysis always has three parts:

1. **Input and specification:** what type of keys, what length, can data be modified?
2. **Operations counted:** number of comparisons, hash operations, bytes read, memory?
3. **Case and model:** best/worst/expected, unit or bit cost, data-structure properties?

### 14.4. Which Approach to Choose?

- If \(n\) is small and memory is constrained, pairwise comparison may suffice and be easy to verify.
- If \(n\) is large and keys have suitable hashing, a set is often a better practical choice.
- If only order comparisons are permitted, one can **sort a copy and check adjacent elements**; that is another option with typical \(O(n\log n)\) time in the comparison model and space depending on the sorting algorithm.
- If the data resides in a database, we must also account for index costs, record reads, and moving data between the database and the application.

No decision rests solely on \(O(n)\) or \(O(n^2)\) notation: actual size, key type, memory, and environmental costs must all be weighed together.

## 15. Procedure for Writing a Rigorous Cost Analysis

You can apply the following steps to most fundamental algorithms:

1. **Specify the exact task.** What are the valid inputs, outputs, empty cases, and side effects?
2. **Define size symbols.** For example, \(n\) elements, \(b\) bits, \(V\) vertices and \(E\) edges; state units clearly.
3. **State the cost model.** Unit-cost RAM, key comparisons, bit cost, I/O operations, or message count?
4. **Select the basic operations.** Comparisons, additions, array accesses, key checks, modulo, block transfers...
5. **Count executions.** Sequential loops add; nested loops examine products or dependent sums; recursion writes recurrences.
6. **Account for hidden operations.** Copying, slicing, index building, memory allocation, library calls, generating output.
7. **Specify the case type.** Worst, best, expected under a distribution, or amortized cost.
8. **Write the formula before simplifying.** E.g., \(n(n+1)/2\) before concluding \(\Theta(n^2)\).
9. **Account for other resources if needed.** Auxiliary memory, I/O blocks, bytes transferred, latency, synchronization rounds.
10. **Check consistency of units and assumptions.** Do not let \(n\) mean both element count and bit count; do not call a library step \(O(1)\) unexamined.
11. **Verify with small cases.** Count by hand for \(n=0,1,2,3\), especially for sums and loop bounds.
12. **Cross-check with actual measurements per goal.** Benchmarks reveal constants or hidden costs, though they do not replace proofs.

### 15.1. Reusable Report Template

~~~text
PROBLEM:
    Brief statement, valid inputs, and outputs.

SIZE:
    n = number of elements; m = number of elements in second group; ...

MODEL:
    Machine-integer key comparisons and array accesses are O(1).
    Network time excluded / or I/O counted in blocks.

COUNTED QUANTITY:
    Number of comparisons of a[i] with target.

COUNT:
    Not found: n comparisons.
    First found at j: j+1 comparisons.

CASE:
    Worst case over inputs of size n.

CONCLUSION:
    Time Θ(n), auxiliary space O(1).

LIMITATIONS:
    If keys are strings of length L, comparisons may take O(L).
    If data goes over network or database, an extended model is needed.
~~~

### 15.2. Important Review Questions

Before accepting a statement "this algorithm is \(O(n)\)", ask:

- Is \(n\) measured in elements, bytes, bits, or numeric value?
- Is "one operation" truly bounded by a constant in the model?
- Is there an additional dependence on key length, edge count, matrix width, or output size?
- Do all inputs of the same size execute the same number of iterations?
- Can early stopping, empty cases, or special conditions alter the count?
- Does the conclusion refer to worst case, expected case, or amortized cost?
- Are there hidden costs in library operations or preprocessing?
- Are reading data, network transmission, or writing output dominating the cost?

A good analysis can be brief, but it **never omits the assumptions on which the conclusion rests**.

## 16. Common Mistakes and How to Fix Them

| Mistake | Example | How to handle |
|---|---|---|
| Not defining \(n\) | "Program is \(O(n)\)" | State whether \(n\) is elements, bits, or bytes |
| Using numeric value instead of representation length | For integer \(N\), treating \(N\) as bit size | Use \(b=\lfloor\log_2 N\rfloor+1\) for \(N>0\) |
| Counting lines of code | One `sorted(a)` statement counted as 1 step | Examine the algorithm and cost inside the call |
| Multiplying sequential loops | \(n+n\) written as \(n^2\) | Add iteration counts of sequential blocks |
| Assuming nested loops are always \(n^2\) | Outer loop \(n\), inner loop \(m\) | Use \(nm\); check relationship between bounds |
| Ignoring dependent bounds | Inner loop runs from 0 to \(i\) | Use sum \(\sum_i\), do not blindly multiply \(n\times n\) |
| Assuming every operation has constant cost | Comparing two long strings | Include length \(L\) or bit cost |
| Calling \(O(n)\) "exactly \(n\) steps" | Actual step count is \(3n+3\) | Distinguish exact counts from growth orders |
| Confusing expected cost with worst-case guarantee | Hash lookup expected \(O(1)\) | State the model and collision risks |
| Confusing amortized cost with per-operation cost | `append` sometimes must copy | State total cost over a sequence of operations |
| Ignoring output volume | Printing \(2^n\) strings of length \(n\) | Account for at least \(n2^n\) bits to write |
| Ignoring preprocessing | Measuring only lookup on a pre-sorted array | Include sorting if the problem requires it |
| Ignoring environmental costs | Counting a DB query like an assignment | Analyze I/O, network, indexes, result size |
| Inferring complexity from one benchmark | One input size runs fast | Analyze growth and measure multiple sizes |
| Applying core algorithm's O to whole code | Validating the whole sequence before binary search | Include validation cost if within scope |

## 17. Practice Exercises with Guided Solutions

The exercises below are designed to practice **defining size**, **choosing operations to count**, **summing iterations**, and **interpreting conclusions under the right model**. Try solving them before viewing the guide.

### Exercise 1 — Searching with the Same \(n\), Different Step Counts

Given the list `a=[4,1,8,1,9,0]`, using the algorithm that finds the first occurrence from left to right.

**Task:** If counting element-to-target comparisons, find the cost when `target=1`, when `target=7`, and when `target=4`.

**Guided solution:** \(n=6\).

- `target=1` first appears at index 1 ⇒ **2** comparisons.
- `target=7` does not appear ⇒ **6** comparisons.
- `target=4` at index 0 ⇒ **1** comparison.

Same size \(n=6\) but different step counts; exact step count cannot be inferred from \(n\) alone across all inputs.

### Exercise 2 — Two Lists of Different Sizes

~~~python
for i in range(n):
    for j in range(m):
        use(i, j)
~~~

**Task:** Count the number of calls to `use`, then determine the cost when \(n=200,m=5\). Can we unconditionally say \(\Theta(n^2)\)?

**Guided solution:**

\[
C(n,m)=nm.
\]

At \(n=200,m=5\), there are **1,000** calls. In a model where each call is constant, pair-processing cost is \(\Theta(nm)\) when both \(n,m\) vary and are positive. If \(m=5\) is fixed, cost in \(n\) alone is \(\Theta(n)\). Do not replace \(m\) with \(n\) without a constraint.

### Exercise 3 — Triangular Sum

~~~python
for i in range(n):
    for j in range(i + 1):
        work()
~~~

**Task:** Compute the number of calls to `work` when \(n=5\), and the general formula.

**Guided solution:**

\[
C(n)=\sum_{i=0}^{n-1}(i+1)=\frac{n(n+1)}2.
\]

For \(n=5\), the count is \(1+2+3+4+5=15\). Growth order is \(\Theta(n^2)\) when each `work` call has constant cost.

### Exercise 4 — Inner Bound Running Only Above the Diagonal

~~~python
for i in range(n):
    for j in range(i + 1, n):
        compare(i, j)
~~~

**Task:** What is the formula for the number of pairs examined? For \(n=4\), how many pairs?

**Guided solution:** The loop visits each index pair \(i<j\) exactly once:

\[
C(n)=\frac{n(n-1)}2.
\]

For \(n=4\), there are \(6\) pairs. Pairs \((i,i)\) are excluded and reversed pairs \((j,i)\) are not recounted.

### Exercise 5 — Doubling

~~~python
k = 1
steps = 0
while k < n:
    k *= 2
    steps += 1
~~~

**Task:** For \(n=1,16,17\), what are the iteration counts? Write the formula for \(n\ge1\).

**Guided solution:** The counts are **0**, **4**, **5**, respectively. Condition after \(t\) iterations is \(2^t\ge n\), so:

\[
C(n)=\lceil\log_2 n\rceil.
\]

The condition `k < n` matters: changing it to `k <= n` changes the counts at powers of 2.

### Exercise 6 — Halving Down to 0

~~~python
while n > 0:
    n //= 2
    count += 1
~~~

Assume \(n\ge1\).

**Task:** For \(n=13\), how many iterations? Distinguish this from `while n > 1`.

**Guided solution:** The sequence for `n=13` is \(13\to6\to3\to1\to0\), taking **4** iterations. In general `while n > 0` performs \(\lfloor\log_2n\rfloor+1\) iterations. With `n>1`, it stops at 1 and takes \(\lfloor\log_2n\rfloor\) iterations.

### Exercise 7 — Is It \(O(n^2)\) Just Because There Are Two `for` Loops?

~~~python
for x in a:
    process(x)
for y in b:
    process(y)
~~~

**Task:** Given `len(a)=n`, `len(b)=m`, count the calls and the time order when one call has constant cost.

**Guided solution:** There are exact \(n+m\) calls because the two loops run **sequentially**. Time is \(\Theta(n+m)\) for processing, not \(\Theta(nm)\). If both lengths equal \(n\), the count is \(2n\), which is \(\Theta(n)\).

### Exercise 8 — Bit Size of an Integer

A positive integer \(N\) has exact \(b=20\) bits in unsigned binary.

**Task:** What interval does \(N\) lie in? What is the order of a loop running exact \(N\) iterations in terms of \(b\)?

**Guided solution:**

\[
2^{19}\le N<2^{20},
\]

i.e., \(524,288\le N\le1,048,575\). A loop running \(N\) iterations is \(\Theta(2^b)\) in \(b\) over inputs with exact \(b\) bits. It is linear in the **value \(N\)**, yet exponential in the **representation length \(b\)**.

### Exercise 9 — Analyzing Hidden Cost of List Slicing

~~~python
for k in range(1, n + 1):
    prefix = a[:k]
    consume(sum(prefix))
~~~

Suppose `a` has length \(n\) and element additions have constant cost.

**Task:** What is the total cost of copying and summing?

**Guided solution:** At iteration \(k\), slicing costs \(\Theta(k)\), and `sum(prefix)` also costs \(\Theta(k)\). Total:

\[
\sum_{k=1}^n\Theta(k)=\Theta(n^2).
\]

Even though the outer loop runs only \(n\) times, inside it are two operations proportional to \(k\). **Peak** auxiliary memory for `prefix` is \(O(n)\), not the sum of all copies simultaneously if the variable is reassigned and old copies are freed.

### Exercise 10 — Graphs and Representations

A graph has \(V=1,000\) vertices and \(E=2,000\) edges.

**Task:** If an algorithm traverses all vertices and edges using adjacency lists, what is the appropriate cost expression? What if replaced by an adjacency matrix scanning all rows?

**Guided solution:** With adjacency lists, work is typically proportional to \(V+E\), i.e., \(\Theta(V+E)\) assuming full traversal. With an adjacency matrix, scanning every row accesses \(\Theta(V^2)\) cells, about one million cells when \(V=1,000\). These numbers are **abstract operation units**, not direct millisecond predictions; edge types and check costs must be considered.

### Exercise 11 — Divide-and-Conquer Recurrence

Given \(n=2^k\) and:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

**Task:** Compute \(T(8)\) in terms of \(c,d\) and deduce the asymptotic order.

**Guided solution:** There are three merge levels with total work \(8c\) per level, and eight base leaves:

\[
T(8)=8d+24c.
\]

In general \(T(n)=dn+cn\log_2n=\Theta(n\log n)\) when \(c,d\) are positive constants. Do not forget the **merge** cost after the two subcalls.

### Exercise 12 — Block I/O Model

A file has \(N=10,000\) records stored contiguously, with each block holding \(B=100\) records.

**Task:** If the whole file must be scanned and each block is read once, how many block reads occur? Can we say the CPU cost of processing each record is also 100?

**Guided solution:**

\[
\left\lceil\frac{10000}{100}\right\rceil=100
\]

block reads. However, examining **each record** still entails 10,000 record-processing steps in that model. **I/O** and **CPU** are two different quantities and cannot substitute for each other.

### Exercise 13 — Average Case of Linear Search

A list has length \(n=5\). The probability that the target is absent is \(q=1/4\). When present, its first occurrence is uniformly distributed over the 5 indices.

**Task:** Compute the expected number of comparisons.

**Guided solution:** If the target is absent, 5 comparisons are needed. If present, expectation is \((5+1)/2=3\). Hence:

\[
E[C]=\frac14\times5+\frac34\times3=3.5.
\]

The value 3.5 is an **expectation**, not the comparison count of a specific run, since comparison counts are always integers.

### Exercise 14 — Cost by Key Size

A list contains \(n\) strings, each at most \(L\) characters long. Find an element equal to a target string.

**Task:** If comparing two strings costs at most \(O(L)\), what is the time upper bound for linear search?

**Guided solution:** There are at most \(n\) comparisons; each may read up to \(L\) characters. Thus the upper bound is \(O(nL)\). If \(L\) is fixed and small, it can simplify to \(O(n)\), though this **assumption must be stated explicitly**.

### Exercise 15 — Complexity and Output Work

A program enumerates all bit strings of length \(n\) and writes each string to a file.

**Task:** How many strings are there? Can it run in \(O(n)\) bit-write steps?

**Guided solution:** There are \(2^n\) strings; each contains \(n\) bits. Writing the content alone requires \(\Omega(n2^n)\) bit-write operations in a sequential bit-writing model. It cannot achieve \(O(n)\) bit-write operations if it still must produce that full output.

### Exercise 16 — Comparing Algorithms Across Two Objectives

Given two ways to detect duplicate keys:

- A: compare all pairs, using \(O(1)\) auxiliary space but potentially \(\Theta(n^2)\) comparisons.
- B: use a hash table, typically \(O(n)\) expected time in a suitable hashable-key model and \(O(n)\) auxiliary space.

**Task:** Can we say B is better than A on **every** machine, every size, and every key type?

**Guided solution:** No. Memory limits, hashing and comparison costs, collision risk, constant factors, and key specifications must be considered. For large \(n\) and suitable hashing, B often has an advantage. For very small \(n\) or limited memory, A may be more suitable. Comparisons must rest on the **exact same goal** and assumptions.

## 18. Core Takeaways

When looking at a piece of code and wanting to state its cost, keep four principles in mind:

1. **Define size first.** Number of elements, bits, edges, rows, bytes, or multiple size variables — do not assume every problem shares the same \(n\).
2. **Define the operation first.** You may count comparisons, arithmetic operations, memory accesses, I/O blocks, or transferred bytes, depending on the question.
3. **Count according to actual structure.** Sequential loops add; nested loops require checking bounds; recursion requires recurrences; libraries have internal costs; outputs may take time to produce.
4. **State the type of guarantee.** Same size does not mean same step count; worst, best, expected, and amortized cases are different questions.

A good statement typically takes the form:

> "For a sequence of \(n\) machine integers, in a model where array access and integer comparison take constant cost, linear search for the first position requires at most \(n\) comparisons and has worst-case time \(\Theta(n)\) and auxiliary space \(O(1)\)."

This sentence is far stronger than "the algorithm is fast and has complexity \(O(n)\)" because it explicitly states the **subject**, **metric**, **model**, and **case**. Only from such analysis do we have a sound basis to compare algorithms, forecast scalability, weigh data structures, and understand why programs behave differently across CPU, memory, disk, databases, and networks.
