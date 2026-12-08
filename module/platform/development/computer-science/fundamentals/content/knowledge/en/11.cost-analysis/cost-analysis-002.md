# Time Complexity and Space Complexity

Two programs that both produce the correct answer are not necessarily equally suitable. One search program may return results almost immediately while keeping millions of extra records in RAM; another may use only a few counter variables yet have to re-read the entire dataset for every query. As data volume grows, those differences become decisive factors in speed, operating cost, and system responsiveness.

**Algorithm cost analysis** helps answer two questions: how much **computational work** and how much **storage space** does an algorithm require as input size changes? This is foundational knowledge for choosing algorithms, data structures, and implementation strategies in computer science — from searching, sorting, and string processing to graphs, operating systems, networks, and databases.

This lesson focuses on **time complexity** and **space complexity**, how to express them using asymptotic notation, best/worst/average cases, and practical trade-offs. Analysis does not replace performance measurement, but it helps predict what happens as the problem scales up.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the appropriate **input size**, including problems with multiple parameters such as \(n\), \(m\), \(V\), and \(E\).
2. Estimate operation counts across loops, branches, function calls, and recursion.
3. Read **Big-O**, **Θ**, and **Ω** notations accurately; avoid confusing an upper bound with actual runtime.
4. Distinguish **input space**, **output space**, **auxiliary space**, and **the call stack**.
5. Compare searching, counting, sorting, hash-table lookup, and graph traversal in both time and space.
6. Recognize trade-offs: storing indexes for fast lookup, using caches to avoid recomputation, or streaming to reduce RAM.
7. Analyze best-case, worst-case, average-case, and amortized costs; know when empirical measurement is needed.

## 1. What Is the Cost of an Algorithm?

An **algorithm** is a finite, well-defined procedure that transforms inputs into outputs according to a specification. To compare two algorithms, we must consider not only the **result** but also the **resources required**.

| Resource type | Question | Common theoretical quantity |
| --- | --- | --- |
| **Computation time** | How many steps must be performed? | Function \(T(n)\), operation count by input size |
| **Storage space** | How much data must exist simultaneously? | Function \(S(n)\), memory amount by input |
| **I/O** | How many records must be read from / written to disk or exchanged? | Number of I/Os, bytes, or data blocks |
| **Network** | How many messages and exchange rounds are needed? | Request count, bytes transferred, round trips |

Basic algorithm analysis mainly focuses on **time** and **memory**. When a system involves networks or databases, those two quantities alone may not suffice to explain actual latency.

### 1.1. Runtime and Time Complexity Are Not the Same

- **Measured runtime:** for example, 12 ms on a specific machine, with a specific dataset, software version, and system load.
- **Time complexity:** describes how operation count grows with input size, such as \(T(n)=3n+7\) or \(T(n)=\Theta(n)\).

Two programs that are both \(\Theta(n)\) can still differ significantly in milliseconds due to data types, CPU caches, compilers, I/O, and hidden constants. Conversely, a program that is faster on small inputs is not guaranteed to have a better trend on large data.

### 1.2. Cost Model

We typically use an **abstract RAM model**: each primitive operation on fixed machine-sized data (comparison, assignment, adding small numbers, accessing an array element) is counted as O(1).

This is an **analytical assumption**, not a universal truth for every operation. Adding two large integers of thousands of bits, comparing two very long strings, or reading a record over a network does **not** have constant cost with respect to the relevant data size. When that cost matters, we must include number length, string length, byte count, or access count.

## 2. Choosing the Right Input Size

Before computing Big-O, ask: **along which dimensions does the input grow?**

| Problem | Reasonable size parameter |
| --- | --- |
| Finding a number in a list | \(n\): number of elements |
| Comparing two lists | \(n\), \(m\): number of elements in each list |
| Graph traversal | \(V\): number of vertices; \(E\): number of edges |
| Processing a data table | \(n\): number of rows; possibly also \(c\): number of columns examined |
| Finding a pattern in text | \(n\): text length; \(m\): pattern length |
| Operations on very large integers | \(b\): number of bits representing the number |

**You should not always merge all parameters into a single n.** If an algorithm traverses two independent lists, each list exact once, time is typically \(\Theta(n+m)\), **not** \(\Theta(nm)\).

### 2.1. Two-Input Example

~~~python
def total_of_two_lists(a: list[int], b: list[int]) -> int:
    total = 0
    for x in a:
        total += x
    for y in b:
        total += y
    return total
~~~

Under the model of addition on fixed-size integers:

\[
T(n,m)=a n+b m+c=\Theta(n+m),
\]

where \(n=\operatorname{len}(a)\), \(m=\operatorname{len}(b)\). The two loops are **sequential**, so costs add. Changing it to \(O(n^2)\) just because there are two `for` loops is wrong.

### 2.2. Input Representation Size

Suppose a problem takes an integer N written in binary. The bit count of positive N is approximately \(\lfloor\log_2 N\rfloor+1\). An algorithm running N steps is linear in the **value N**, but can be **exponential in the number of input bits**.

For example, when an algorithm runs `for i in range(N)`, one must not casually claim "polynomial in input size" if N is written in binary without further constraints. Distinguishing **numeric value** from **representation length** is especially important in optimization problems, cryptography, and complexity theory.

## 3. Counting Operations Instead of Using a Stopwatch

To estimate complexity, you can use this procedure:

1. Identify n or the input parameters.
2. Choose significant operations, such as comparisons, element accesses, or result updates.
3. Determine how many times those operations execute across branches and loops.
4. Formulate the expression \(T(n)\).
5. Simplify by order of growth and state the case being analyzed.

### 3.1. A Single Linear Loop

~~~python
def sum_numbers(numbers: list[int]) -> int:
    total = 0
    for value in numbers:
        total += value
    return total
~~~

With n elements, the addition into `total` occurs **n times**. Including initialization and returning the result, the operation count has the form:

\[
T(n)=an+b
\]

for positive constants \(a,b\) in the chosen model. Hence \(T(n)=\Theta(n)\).

The function keeps only `total`, `value`, and constant-sized loop state; **excluding the input list**, auxiliary space is \(\Theta(1)\).

### 3.2. Two Nested Loops

~~~python
def count_equal_pairs(values: list[int]) -> int:
    count = 0
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                count += 1
    return count
~~~

The inner loop runs \(n-1\) times for \(i=0\), \(n-2\) times for \(i=1\), ..., and 0 times for \(i=n-1\). The total number of comparisons is:

\[
(n-1)+(n-2)+\dots+1+0=\frac{n(n-1)}{2}.
\]

Therefore time is \(\Theta(n^2)\), **not** exact n² comparisons. Counting pairs with two indices does not change the quadratic conclusion, even though we avoid inspecting each pair twice.

The variables `count`, `n`, `i`, and `j` occupy \(\Theta(1)\) auxiliary space in the RAM model. High time cost **does not imply** high memory usage.

### 3.3. A Halving Loop

~~~python
def divisions_until_one(n: int) -> int:
    if n < 1:
        raise ValueError("n must be >= 1")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

After k steps, n has been divided roughly \(2^k\) times. Termination occurs when \(2^k\) is large enough relative to the initial value; the step count is \(\lfloor\log_2 n\rfloor\) for positive integer n. Hence:

\[
T(n)=\Theta(\log n).
\]

**Note:** in this example n is used as the **initial numeric value**. If considering bit length \(b=\Theta(\log n)\), the iteration count is \(\Theta(b)\), not \(\Theta(\log b)\).

## 4. Common Orders of Growth

| Order | Common name | Familiar example |
| --- | --- | --- |
| \(\Theta(1)\) | Constant | Accessing an array element by valid index |
| \(\Theta(\log n)\) | Logarithmic | Binary search on a sorted array |
| \(\Theta(n)\) | Linear | Traversing a list |
| \(\Theta(n\log n)\) | Linearithmic | Several good comparison sorting algorithms |
| \(\Theta(n^2)\) | Quadratic | Comparing all pairs in a list |
| \(\Theta(n^3)\) | Cubic | Three independent loops over n elements |
| \(\Theta(2^n)\) | Exponential | Iterating over all subsets of n elements |
| \(\Theta(n!)\) | Factorial | Iterating over all permutations of n elements |

These are **common orders**, not fixed labels for every algorithm of the same name. For instance, quicksort has good expected time with an appropriate strategy yet still has a quadratic worst case in some implementations.

**Illustrative operation counts** (ignoring constants and operation differences):

| n | \(\log_2 n\) | n | \(n\log_2 n\) | \(n^2\) | \(2^n\) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 3 | 8 | 24 | 64 | 256 |
| 16 | 4 | 16 | 64 | 256 | 65,536 |
| 32 | 5 | 32 | 160 | 1,024 | 4,294,967,296 |

As n grows, the gap between growth orders can become enormous. However, values in the table are **not predictions of actual runtime**; they only illustrate growth shapes when operations are treated as having equal cost.

### 4.1. How Do Complex Expressions Simplify?

For positive constants \(a,b,c>0\):

- \(T(n)=7n+15\) has order \(\Theta(n)\).
- \(T(n)=3n^2+100n+8\) has order \(\Theta(n^2)\).
- \(T(n)=5n\log n+2n\) has order \(\Theta(n\log n)\) for sufficiently large n.
- \(T(n,m)=4n+3m+9\) has order \(\Theta(n+m)\).

When dropping constants and lower-order terms, we are describing behavior **as size grows large**, not erasing all of their impact in practice.

## 5. Big-O, Ω, and Θ: Three Different Kinds of Statements

Asymptotic notations describe how a cost function is **bounded** when inputs are sufficiently large.

### 5.1. Big-O: Upper Bound

We write \(T(n)=O(g(n))\) if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le T(n)\le c\,g(n)\qquad\text{for all }n\ge n_0.
\]

Interpretation: for sufficiently large n, T grows no faster than a constant times g.

### 5.2. Big-Omega: Lower Bound

We write \(T(n)=\Omega(g(n))\) if there exist \(c>0,n_0\) such that:

\[
T(n)\ge c\,g(n)\qquad\text{for all }n\ge n_0.
\]

### 5.3. Big-Theta: Tight Bound

We write \(T(n)=\Theta(g(n))\) when **both** \(T(n)=O(g(n))\) and \(T(n)=\Omega(g(n))\). That is, g accurately describes the growth order from both sides, up to constant factors.

For example, \(T(n)=3n+7\) is:

- \(O(n)\).
- \(\Omega(n)\).
- \(\Theta(n)\).
- Also \(O(n^2)\), though **O(n²) is a loose upper bound**, not reflecting the best known order.

**Do not equate** "Big-O is always worst case" or "Omega is always best case". O/Ω/Θ specify the **type of bound on a function**. You can analyze the **worst-case time function**, **average-case time function**, or **best-case time function**, and apply any of the three notations to each.

## 6. Best Case, Worst Case, and Average Case

Consider **linear search** for a value in an n-element list:

~~~python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None
~~~

| Scenario | Elements to inspect | Time |
| --- | --- | --- |
| Target at first element | 1 | \(\Theta(1)\) best case, for \(n\ge1\) |
| Target at end or absent | n | \(\Theta(n)\) worst case |
| Target uniformly distributed across positions, **guaranteed to exist** | Average \((n+1)/2\) | \(\Theta(n)\) average under this assumption |

The average case is meaningful only when an **input distribution** is specified. If data frequently places the sought value at the front, the average result can differ from a uniform-position assumption. Never say "the average is n/2" without stating the conditions.

### 6.1. Is Worst-Case Analysis Useful?

Yes, because it gives a guarantee on the number of steps in the hardest case within the input scope. For real-time system requirements, worst-case predictions are sometimes more important than averages.

Still, a worst-case bound does not describe the distribution of everyday runs. A system may need to examine **p95/p99 latency**, throughput, peak memory, and behavior under rising load, alongside algorithm analysis.

### 6.2. Amortized Analysis

Some operations can occasionally be very expensive yet **on average over a whole sequence of operations** remain cheap in the worst case for **that sequence**.

For example, a **dynamic array** that doubles its capacity when full:

- Most `append` calls: place an element into an empty slot.
- When full: allocate a new region and copy old elements before adding.

A single capacity increase can take \(O(n)\) time, yet the total number of elements copied over n insertions is \(O(n)\) because capacities grow exponentially. Thus the **amortized cost per insertion is O(1)**.

**Amortized cost is not a probabilistic average**: the conclusion requires no random data, instead distributing the cost of expensive operations over a sequence of operations.

## 7. Space Complexity: Specify What Is Being Counted

The term **space complexity** is easily misunderstood if the scope is not stated clearly:

- **Input storage:** where provided data is stored, such as an n-element list.
- **Auxiliary space:** memory **created/added by the algorithm** during processing, excluding already-present input space and usually separated from output space.
- **Output space:** where the result is stored if the result is a list, graph, or string.
- **Total memory in use:** also includes input representation, output, internal structures, the stack, and runtime overhead.

For instance, `sum_numbers` in section 3 has \(\Theta(1)\) auxiliary space. Yet if the input is a list of n numbers **already residing in RAM**, total memory including that data is \(\Theta(n)\) under a constant-size-per-number model.

**State the memory type explicitly:** "O(1) auxiliary space" and "O(1) total RAM" are two different claims.

### 7.1. Comparing Three Results from One List

~~~python
def count_positive(values: list[int]) -> int:
    count = 0
    for x in values:
        if x > 0:
            count += 1
    return count


def select_positive(values: list[int]) -> list[int]:
    result = []
    for x in values:
        if x > 0:
            result.append(x)
    return result


def has_positive(values: list[int]) -> bool:
    for x in values:
        if x > 0:
            return True
    return False
~~~

Given n elements and k positive elements:

| Function | Worst-case time | Auxiliary space excluding output | Output space | Early exit? |
| --- | --- | --- | --- | :---: |
| `count_positive` | O(n) | O(1) | O(1) | No, if counting exact |
| `select_positive` | O(n) | O(1) excluding result list | O(k) | No |
| `has_positive` | O(n) | O(1) | O(1) | Yes |

In a specific language/implementation, a dynamic list may allocate extra reserve capacity; this does not change the asymptotic O(k) bound on output space.

### 7.2. Do Large Outputs Force Memory Usage?

If an API **must return a list containing k elements in RAM**, it needs at least space proportional to k output references/values (assuming constant size per element).

However, if the problem allows **streaming results incrementally** to a file or over a stream, the algorithm may not need to hold all k elements in RAM simultaneously. Then the cost shifts to **I/O**, transmission buffers, and the receiving side.

## 8. The Recursion Stack Is Also Memory

A recursive function must store state for unfinished calls. **Recursion depth** directly affects stack memory.

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Maximum call depth is \(\Theta(n)\), so **auxiliary stack space** is \(\Theta(n)\) in a model where each frame has constant size. The function also performs \(\Theta(n)\) multiplications if each multiplication is treated as O(1).

**However:** the integer \(n!\) has a bit count growing with n, and multiplying large integers is not truly O(1). The \(\Theta(n)\) analysis above is a simplified model for understanding **call count and multiplication count**, not the exact bit-complexity bound for computing large factorials.

### 8.1. Iterative Version

~~~python
def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
~~~

The iterative version also requires \(\Theta(n)\) multiplications, yet uses only a constant number of control variables, hence **O(1) auxiliary space** in the fixed-size integer model.

For large numbers, **the `result` variable itself grows in bits with the output**, so O(1) must not be interpreted as constant total physical bytes. The purpose of the comparison here is **recursive control overhead** versus a loop.

### 8.2. Do Not Assume Tail-Call Optimization

Some languages or compilers perform **tail-call optimization**, but you cannot assume every environment does so by default. Standard Python **does not guarantee tail-recursion stack elimination**; deep recursion can hit the call-depth limit. When analyzing memory, rely on **actual semantics and implementation**, not merely function syntax.

## 9. Recursion and Cost Recurrence Formulas

For recursive algorithms, we often construct a **recurrence equation** (*recurrence*) for time.

### 9.1. Divide and Conquer: Binary Search

If each step reduces the search range by half and does O(1) work outside the next call:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1).
\]

The number of halvings is \(\Theta(\log n)\); thus \(T(n)=\Theta(\log n)\).

If written **iteratively**, auxiliary space can be O(1). If written **recursively**, stack memory is typically O(log n).

### 9.2. Splitting into Two Halves and Merging

A merge-sort-style algorithm splits n elements into two halves, solves each half, and uses \(\Theta(n)\) work to merge:

\[
T(n)=2T(n/2)+\Theta(n).
\]

With n as a power of 2 for simplicity, the recursion tree has \(\log_2 n\) significant splitting levels; each level totals O(n) work, so:

\[
T(n)=\Theta(n\log n).
\]

An array-based merge sort typically uses **O(n) auxiliary space** for merging, plus O(log n) recursion stack. If a different in-place merging technique is chosen, the cost can change; one cannot attach a single memory conclusion to every merge sort variant.

### 9.3. Avoid Analyzing Recursion Just by Counting Calls

For naive recursive Fibonacci:

~~~python
def fib_naive(n: int) -> int:
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

Two child calls make the number of nodes in the recursion tree grow exponentially. Time is \(\Theta(\varphi^n)\) in the constant-addition model, with \(\varphi=(1+\sqrt5)/2\), i.e., **exponential**. Yet the depth of any single branch is only O(n), so **stack space is O(n)**, not O(2ⁿ).

This is an important example: **total calls executed across the whole run** differs from **calls coexisting on the stack**.

## 10. Trading Space for Time: Storing Computed Results

The naive Fibonacci algorithm recomputes many values such as `fib(5)` and `fib(4)` across different branches. By **memoizing** computed results, we can avoid repeating work.

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)
~~~

With a single call `fib_memo(n)` starting from an empty cache and a constant addition/lookup model:

- There are **n+1 distinct subproblems** from 0 to n.
- Each value is computed at most once; time is **O(n)** in the number of subproblems.
- The cache holds O(n) values; the call stack is also O(n) deep; auxiliary memory is **O(n)**.

**Implementation note:** for very large n, Python may exceed the recursion limit and Fibonacci numbers have many bits, increasing arithmetic and storage costs. The O(n) order here is not an exact prediction of bytes needed for all large integers.

### 10.1. Dynamic Programming Using Two Variables

If only the n-th Fibonacci value is needed and the full table does not need to be stored:

~~~python
def fib_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
~~~

In a constant-cost arithmetic model, the iterative version takes O(n) steps and **O(1) auxiliary variables**. As in section 8, the bit size of `a` and `b` still grows with n. The example illustrates a strategy for reducing **the number of states retained**, not claiming physical RAM is always constant.

### 10.2. Strategy Comparison Table

| Method to compute Fibonacci | Time in additions and lookups | State-based auxiliary space |
| --- | --- | --- |
| Naive recursion | Exponential | O(n) stack |
| Memoized recursion | O(n) in subproblems | O(n) cache + stack |
| Two-variable iteration | O(n) | O(1) variables |

These assessments state the model explicitly and do not yet count large-integer addition costs. A solution optimal under one measure may not be optimal under another.

## 11. Repeated Lookups: Using Indexes or Hash Tables

Suppose there are **n student IDs** and we must answer **m queries** asking "does ID X exist?". There are two basic strategies.

### 11.1. Sequential Scan Every Time

~~~python
def contains_linear(ids: list[str], target: str) -> bool:
    for item in ids:
        if item == target:
            return True
    return False
~~~

Each query takes **O(n)** comparisons in the worst case. A total of m queries costs **O(mn)**; auxiliary memory per query is O(1) beyond the input.

### 11.2. Building a Hash Set Before Querying

~~~python
def answer_membership_queries(
    ids: list[str], queries: list[str]
) -> list[bool]:
    id_set = set(ids)
    return [query in id_set for query in queries]
~~~

Assuming hashing and key comparisons have average constant cost:

- Building `set` from n items: **O(n) expected time**.
- Each `query in id_set` check: **O(1) average/expected**.
- m queries: total **O(n+m)** in the expected model.
- `id_set` requires **O(u)** auxiliary space, where u is the number of distinct IDs (\(u\le n\)); the output list takes O(m).

**Limitations:** the O(1) result is not an absolute worst-case guarantee for every hash implementation and every input. Hash collisions, key length, or adversarial inputs can raise costs; runtimes use different mitigation mechanisms. In particular, comparing/hashing **long strings** also depends on string length.

### 11.3. Should You Build an Index?

If there is only **one query** on a small list, scanning directly can be simpler and use less RAM than building a `set`. If there are **thousands of repeated queries**, an O(n) investment to create a lookup structure is often worthwhile.

**Trade-off:** adding memory and a preparation step to lower query cost. If the source list changes, you must also account for **index-update cost** and ensure the index reflects new data.

## 12. Binary Search: O(log n) with Preconditions

If the data is **sorted** by the search key and supports efficient indexed access, binary search can be used.

~~~python
def binary_search(values: list[int], target: int) -> int | None:
    """values must be sorted in non-decreasing order."""
    left, right = 0, len(values) - 1

    while left <= right:
        middle = left + (right - left) // 2
        if values[middle] == target:
            return middle
        if values[middle] < target:
            left = middle + 1
        else:
            right = middle - 1

    return None
~~~

Each iteration eliminates roughly half of the range under consideration, so:

- **Worst-case time:** O(log n) key comparisons.
- **Auxiliary space:** O(1) since only `left`, `right`, and `middle` are used.
- **Precondition:** list is sorted appropriately for the comparison.

If the list is **unsorted**, sorting cost must be included, typically O(n log n) with a suitable comparison algorithm. For a single query, an O(n) linear scan may beat the combined cost of "sorting + searching". When querying repeatedly on rarely changing data, the preparation cost can pay off.

### 12.1. Common Mistake When Estimating Space

If each search step creates **new slices** of the list (e.g., slicing in Python), auxiliary space is no longer O(1) as with two indices. Code that "looks like binary search" can allocate many temporary copies; you must analyze the **implementation**, not just the algorithm name.

### 12.2. Guarantees on Duplicate Elements

The function above returns **one** position with the value `target`, without guaranteeing it is the first or last occurrence if duplicates exist. To find a **lower bound** or **upper bound**, you must adjust the interval-update rules.

## 13. Graph Traversal: O(V + E) Time, O(V) Space

**BFS** and **DFS** illustrate why input size cannot always be expressed by a single n.

Suppose the graph is stored as an **adjacency list**, with V vertices and E edges:

- Each vertex enters the discovered/visited state at most once, if designed properly.
- Total adjacency entries examined are O(E) for directed graphs and O(2E) for undirected graphs stored bidirectionally, which is still O(E).
- Total time **O(V + E)**.
- The visited set and parent table can use **O(V)** auxiliary memory.
- The BFS queue holds at most O(V) vertices if marked upon enqueue; recursive DFS typically uses O(V) stack in the worst case.

The **input graph data** already occupies O(V + E) entries; do not conflate graph representation space with the algorithm's auxiliary memory when making comparisons.

### 13.1. Representation Changes Cost

If using a **V × V adjacency matrix**, BFS or DFS finding neighbors by scanning a full row can take O(V) per vertex, leading to **O(V²)** time across the whole graph.

| Graph storage | Representation space | Typical BFS cost |
| --- | --- | --- |
| Adjacency list | O(V + E) | O(V + E) |
| Adjacency matrix | O(V²) | O(V²) |

Sparse graphs with E near V benefit substantially from adjacency lists. Dense graphs with E near V² give both representations the same memory order, though access details differ.

### 13.2. Time/Space Cost Also Depends on Output Requirements

Checking **whether a path exists from s to t** can stop early upon reaching t. Finding **a path** also needs an O(V) parent table. Finding **all simple paths** can produce a huge number of outputs; cost cannot be assessed just by looking at basic BFS/DFS.

## 14. Streaming Data, Aggregation, and Output Cost

Suppose a learning application receives n interaction events from an API. It needs to count how many scored 80 or above:

~~~python
def count_passing(score_stream) -> int:
    count = 0
    for score in score_stream:
        if score >= 80:
            count += 1
    return count
~~~

If `score_stream` yields n scores over a finite processing window:

- Time is O(n) score-processing operations, **excluding** API or I/O waiting time.
- Auxiliary space of the function is O(1).
- It is unnecessary to load all scores into a list in RAM.

This is **streaming** processing. If the stream is unbounded, the problem must be framed over a **time window**, the **first n elements**, or an explicit checkpoint; otherwise the function cannot return a final summary.

### 14.1. Filtering and Retaining All Elements

If required to return a list of the k qualifying interactions, output memory needs O(k) in a model storing them simultaneously. If only a **count** is wanted, storing the whole list is unnecessary.

**Output cost is a real limit:** if k records must actually be written out, writing the output itself takes at least \(\Omega(k)\) write operations in a model with constant-sized records.

### 14.2. Avoiding Unnecessary Copies

Operations like `values[:]`, `list(values)`, `sorted(values)`, or creating multiple intermediate lists can allocate O(n) memory. Those calls are not "free" merely because they sit on one line of code.

Conversely, iterators or generators can reduce the number of simultaneously live elements, though one must account for generator state overhead, referenced data, buffers, and re-access permissions if multiple passes are needed.

## 15. Databases, Networks, and Caches Change the Cost Problem

Complexity analysis in RAM is very useful yet **insufficient** to predict the full latency of a service.

### 15.1. A Database Query

Suppose a `users` table has n rows and the system looks up a user by `user_id`:

~~~sql
SELECT user_id, display_name
FROM users
WHERE user_id = 12345;
~~~

Without an appropriate index, the database engine may need to scan many or all rows to determine the result. With a suitable **index**, it can search more efficiently (e.g., B-tree or hash index depending on engine and query).

However, one must not apply a rule like "having an index is O(1)" to every database. Cost depends on **index type**, row count, disk pages, key distribution, cached data, execution plan, and predicate selectivity. Indexes also consume memory/storage and incur update costs on writes.

### 15.2. Network Cost

An application algorithm may perform only an O(1) lookup yet have to **call an API over the network**:

- Connection setup or reuse takes time.
- There is **round-trip time** latency.
- Data must be transmitted and decoded.
- Retries may be needed on packet loss or service errors.

For example, 100 sequential API requests can be vastly slower than one batched request, even if each request does O(1) internal processing. When analyzing distributed systems, count **number of calls and transferred data**, not just addition counts.

### 15.3. Cache

A cache stores computed results or frequently accessed data to reduce repeated work:

| Benefit | Cost and risk |
| --- | --- |
| Faster repeated queries on cache hit | Consumes RAM or storage |
| Reduces requests to databases and external services | Requires expiration and eviction policies |
| Reduces average latency | May return stale data if inconsistent |
| Reduces repeated computation | Requires synchronization on concurrent updates |

A \(\Theta(n)\) algorithm whose data resides in CPU cache can run faster than an algorithm with fewer mathematical operations that performs many random memory accesses. That is why **cost models** and **empirical measurements** should complement each other.

## 16. Cost Growth vs. Real Resource Limits

In real applications, we usually must satisfy two types of requirements:

1. **Algorithmic scalability:** time and memory grow acceptably with data.
2. **Operational limits:** running within defined time, RAM, and infrastructure budgets.

An O(n log n) algorithm may use too much memory on a low-RAM machine; an O(n²) algorithm may be fast enough if n is always small by specification.

### 16.1. Choosing an Approach: Example

A system needs to check for duplicate IDs in a list of n elements:

- **Double loop:** checks all pairs, O(n²) time, O(1) auxiliary space.
- **Using a `set`:** one pass, O(n) average time, O(n) auxiliary space for distinct IDs, assuming O(1) average hash lookup.
- **Sort then scan:** can sort in O(n log n), then compare adjacent pairs in O(n). Auxiliary space depends on the sorting method and whether the **input must remain unmodified**.

Code example:

~~~python
def has_duplicate_with_set(ids: list[str]) -> bool:
    seen = set()
    for item in ids:
        if item in seen:
            return True
        seen.add(item)
    return False


def has_duplicate_without_extra_index(ids: list[str]) -> bool:
    n = len(ids)
    for i in range(n):
        for j in range(i + 1, n):
            if ids[i] == ids[j]:
                return True
    return False
~~~

Both can **stop early** if a duplicate is found. In the worst case, however, the set approach trades larger memory for lower expected time. With very long string IDs, hashing and comparison costs must also be accounted for by key length.

### 16.2. Measurement Does Not Replace Analysis

For empirical measurement to be meaningful, you should:

- Choose multiple input sizes, not just one dataset.
- Keep machine conditions, runtime, and data types as consistent as possible.
- Separate **algorithm processing time** from **data loading, network, and output writing time**.
- Repeat measurements and report variance, not just one lucky run.
- Measure **peak memory** if the goal is RAM limits; measuring end-of-program memory can miss large temporary allocations.
- Verify both **correctness** and input range; a fast algorithm returning wrong results is not an improvement.

As n increases, compare data against O(n), O(n log n), or O(n²) models to check the trend, remembering that real performance can exhibit thresholds when spilling from cache to RAM or from RAM to disk.

## 17. Testing and Cross-Checking Cost Claims

You can check **functional correctness** of the illustrative snippets before measuring speed:

~~~python
assert sum_numbers([12, 7, 19, 7, 10]) == 55
assert sum_numbers([]) == 0

assert count_equal_pairs([4, 7, 4, 9]) == 1
assert count_equal_pairs([4, 4, 4]) == 3
assert count_equal_pairs([]) == 0

assert find_first([4, 7, 4], 4) == 0
assert find_first([4, 7, 4], 9) is None

assert count_positive([-2, 0, 3, 5]) == 2
assert select_positive([-2, 0, 3, 5]) == [3, 5]
assert has_positive([-2, 0, 3, 5]) is True
assert has_positive([]) is False

assert binary_search([1, 3, 7, 9], 7) == 2
assert binary_search([1, 3, 7, 9], 8) is None

assert factorial_iterative(5) == 120
assert fib_iterative(10) == 55
assert has_duplicate_with_set(["A", "B", "A"]) is True
assert has_duplicate_without_extra_index(["A", "B"]) is False
~~~

**These tests are examples for the learner to run**, not reports of test results already executed on a specific system.

**Functional correctness and complexity are two different things:** `assert` statements help catch output bugs but **do not prove** O(n) or O(n²). To establish growth order, reason from step counts, recurrences, or data-structure bounds.

### 17.1. Quick Analysis Table

| Code snippet | Main operation iterations | Time | Auxiliary space |
| --- | --- | --- | --- |
| One `for` loop over n numbers, summing | n | \(\Theta(n)\) | \(\Theta(1)\) |
| Two independent sequential loops over n and m | n + m | \(\Theta(n+m)\) | \(\Theta(1)\) |
| Checking all index pairs i < j | n(n−1)/2 | \(\Theta(n^2)\) | \(\Theta(1)\) |
| Halving n each step until ≤ 1 | \(\lfloor\log_2n\rfloor\) for n≥1 | \(\Theta(\log n)\) in value n | \(\Theta(1)\) |
| Linear recursion of depth n | O(n) calls | O(n) in simple step model | O(n) stack |
| Filtering k elements from n elements | n checks | \(\Theta(n)\) | O(k) if counting output list |

In the table, each row assumes **basic operations have constant cost**; when data consists of large strings or multi-bit integers, a more detailed analysis is needed.

## 18. Common Cost-Analysis Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing two `for` loops and assuming O(n²) | Misanalyzing two sequential loops | Count actual total iterations |
| Treating milliseconds of one run as Big-O | Cannot predict behavior as input grows | Build operation function by size |
| Saying Big-O is always worst-case time | Confusing bound notation with case type | Separate best/worst/average functions first |
| Assigning O(1) to API reads or long string comparisons | Ignoring data size and I/O | State the cost model clearly |
| Treating `list(values)` as free | Missing O(n) copy and space | Account for intermediate data |
| Calling recursion O(1) space because each function has few variables | Ignoring deep call stacks | Count simultaneously active frames |
| Confusing auxiliary space with total RAM | Comparing under inconsistent standards | State input/output/auxiliary clearly |
| Assuming O(log n) beats O(n) on every run | Ignoring preparation costs and constants | Consider input conditions and query counts |
| Claiming O(1) worst-case for hash tables | Ignoring collisions and key hashing cost | State "average/expected" where appropriate |
| Confusing total recursive calls with stack depth | Misjudging space | Distinguish call-tree node count from open frames |
| Using CPU processing time to infer system latency | Ignoring network, disk, DB locks, and queues | Identify the target metric to optimize |
| Choosing an algorithm ignoring correctness and data updates | Fast yet wrong or using stale indexes | Check specification and consistency |

## 19. Applied Exercises

### Exercise 1 — Loop Analysis

Given:

~~~python
def mystery_a(n):
    count = 0
    for i in range(n):
        count += 1
    for j in range(n):
        count += 1
    return count
~~~

Question: for non-negative n, how many additions to `count` occur? What are the time and auxiliary space orders?

*Reference answer:* exact 2n times; time \(\Theta(n)\), auxiliary space \(\Theta(1)\) in the current model.

### Exercise 2 — Triangular Loop

For `count_equal_pairs`, suppose n = 5. List the inner loop iteration counts for i = 0, 1, 2, 3, 4; compute the sum and verify against \(n(n-1)/2\).

*Reference answer:* 4 + 3 + 2 + 1 + 0 = 10 pairwise comparisons.

### Exercise 3 — Memory Accounting

A function receives a list of 1,000,000 numbers, computes their sum using one variable, and returns a number. If the list already exists in RAM, why is "O(1) auxiliary space" accurate while "the whole program uses O(1) RAM" is wrong?

### Exercise 4 — Filtering vs. Counting

Write two functions: one counting students scoring at least 80, one returning a **list** of those students. Given n students and k meeting the threshold, analyze time, auxiliary space, and output space.

### Exercise 5 — Linear vs. Binary Search

An unsorted list has 100,000 IDs and there is only **one** lookup query. Should you sort the entire list first? What if there are 100,000 queries and the data rarely changes? Compare preparation cost, query time, and memory.

### Exercise 6 — Two Parameters n, m

A function iterates over n users; for each user, it iterates over all m permissions to check relations. Analyze the time order in both n and m. If replaced by two independent passes, one over users and one over permissions, what is the new order?

*Reference answer:* nested loops O(nm), two sequential passes O(n+m), assuming O(1) per-pair/element operation.

### Exercise 7 — Amortization

Explain why a single dynamic array expansion can copy O(n) elements while a sequence of n appends still has O(n) total cost when capacity doubles upon filling.

### Exercise 8 — Recursion

Compare `fib_naive(20)` and `fib_memo(20)` regarding repeated subproblems. Why does memoization typically use O(n) extra memory while reducing computation counts? If only the final result is needed, why does the two-variable version save state?

### Exercise 9 — Graphs

A graph has V = 10,000 vertices and E = 20,000 edges. Compare representation memory using adjacency lists vs. an adjacency matrix at the growth-order level. What time order does BFS take on each representation?

### Exercise 10 — Database Queries

A table has millions of records. Explain why in-application lookup with a `set` and lookup via a DB index can have different trade-offs in memory, freshly updated data, network round trips, and consistency.

### Exercise 11 — Bit Cost

An algorithm runs N times where N is read from a binary integer of length b bits. Express the cost in terms of N and in terms of b. Why is "O(N) time" not automatically "polynomial in input bit count"?

### Exercise 12 — Evaluating Empirical Data

Suppose a program takes 2 ms for n = 1,000, 4 ms for n = 2,000, and 8 ms for n = 4,000. Can we conclude with certainty that the algorithm is \(\Theta(n)\)? List the additional factors and tests required.

*Hint:* The data is consistent with a linear trend across three measured points, but does not prove the algorithm's asymptotic order for all inputs.

## 20. Checklist for Algorithm Cost Analysis

1. **What is the input size?** One n or multiple parameters n, m, V, E?
2. **Which resource is being measured?** CPU operations, RAM bytes, I/O, network requests, or latency?
3. **Is the cost model clearly stated?** Are operations on large integers or long strings truly constant?
4. **Are loops sequential or nested?** What are the exact iteration counts?
5. **Are there early exits, conditional branches, or special data?** Analyzing best/worst/average?
6. **How many subproblems does recursion spawn and how many frames deep?**
7. **Are input, output, and auxiliary space clearly separated?** Any intermediate copies?
8. **Are O, Ω, Θ used properly?** Is an upper bound unnecessarily loose compared to what is known?
9. **Are there preparation or index/cache update costs?** Does the benefit require many queries to pay off?
10. **Does the data structure change cost?** Array, linked list, hash table, or graph?
11. **Do empirical measurements separate CPU, I/O, network, and external latency?**
12. **Does the algorithm satisfy the specification and real system limits?** Performance cannot substitute for correctness.

## Key Takeaways

- **Time complexity** describes work volume by input size; **space complexity** describes required storage. State the model and units clearly.
- **O** is an upper bound, **Ω** is a lower bound, **Θ** is a tight bound. These notations do not automatically mean best, worst, or average case.
- **Sequential** loops typically add costs; **nested** loops often multiply iterations though actual bounds must be checked; halving ranges typically yields logarithmic order.
- **Auxiliary space** is not **total RAM**. Do not forget inputs, outputs, temporary lists, and the **recursion stack**.
- You can trade **space for time** via caches, memoization, sets, or indexes; you can also reduce RAM via loops, streaming, or omitting intermediate outputs.
- Complexity helps compare **growth trends**, while real application speed depends on constants, memory access, I/O, networks, databases, and runtime environments.
- Good algorithm evaluation requires **correctness proofs/explanations**, **cost analysis**, and **testing/measurement on representative data**.

**Self-check question:** If a function has O(n) time and O(1) auxiliary space, can you conclude it is always faster, always uses less RAM, and is always better than an O(log n) function that uses O(n) extra space? State the assumptions, input ranges, and system goals that must be clarified before choosing.
