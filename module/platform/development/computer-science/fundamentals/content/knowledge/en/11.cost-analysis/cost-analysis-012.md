# Why Measured Runtime Does Not Replace Complexity Analysis

A programming team tests two ways to search data. For 1,000 elements, method A takes 2 milliseconds while method B takes 5 milliseconds. They conclude "A is more efficient than B, no further analysis needed". A week later, when data scales up to one million elements, A becomes painfully slow while B still meets requirements. What happened?

**Measured runtime** and **algorithmic complexity** answer **two different questions**. Measured time tells you how long a program took **under specific test conditions**. Complexity analysis describes **how resource usage grows with input size**, based on algorithm structure and a clearly stated cost model. You cannot replace general reasoning with a few measurements, nor can Big-O alone predict exact milliseconds on a real system.

This lesson belongs to the **Cost Analysis** section of computer science fundamentals. It connects problem modeling, logical proofs, algorithms, data structures, and complexity to how programs execute on CPU, memory, operating systems, networks, and databases.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **empirical runtime**, **cost functions**, and **asymptotic growth orders**.
2. Explain why a few measurements do not prove Big-O, Θ, or worst-case bounds.
3. Identify the proper **input size**, **basic operation**, **cost model**, and **case type** under consideration.
4. Analyze loops, nested loops, and searches to derive growth bounds.
5. Design controlled measurements, detecting effects from sample data, caches, JIT, garbage collectors, the OS, and I/O.
6. Distinguish algorithm processing time from application end-to-end latency.
7. Combine complexity proofs, timing measurements, memory measurements, and business requirements to select practical solutions.

## 1. Two Kinds of Questions: "How Long?" vs. "How Does It Grow?"

Consider a function summing a list `numbers`. We can ask:

**Empirical question:** "With 100,000 elements, on machine X, at time Y, running Python version Z, how many milliseconds does it take?"

**Analytical question:** "With n elements, how many additions does the algorithm perform and how much auxiliary space does it use as n grows?"

| Criterion | Runtime measurement (*benchmark*) | Complexity analysis |
| --- | --- | --- |
| Subject | One implementation running in one environment | An algorithm under a computation model |
| Input | Selected datasets, sizes, and distributions | A class of inputs parameterized by size |
| Output | Measured runtime, latency distribution, resource usage | Cost function or bounds like O(n), Θ(n log n) |
| Hardware dependence | Very high | Abstracted away by the model |
| Claim over all inputs | Cannot be inferred from finite measurements alone | Can be proved from assumptions |
| Practical value | Checks whether operational targets are met | Predicts scalability and growth limits |

The two approaches **complement** rather than exclude each other. Good engineering usually begins with **problem definition and analysis**, then **measures** to check constants, hardware behavior, latency, and operational limits.

### 1.1. Single-Pass Example

~~~python
def sum_values(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
~~~

For an n-element list, the loop runs n times and performs n additions into `total`. Assuming fixed-size integer addition has constant cost:

\[
T(n)=a n+b,\qquad a,b>0.
\]

Hence **time in operation count is Θ(n)**. Yet from this you cannot deduce that running n = 100,000 elements takes **exact 1 ms, 10 ms, or 100 ms**.

In Python, integers can have arbitrary bit counts; if elements contain huge numbers, addition itself is no longer constant cost in bit length. That is why every complexity claim must be tied to a **cost model**.

## 2. Why Is a Single Measurement Not Enough?

A single run is influenced by many factors outside the algorithm:

- The CPU may run at different clock speeds due to power saving or thermals.
- The OS may preempt the process to run other tasks.
- Data may sit in CPU cache, RAM, or require reading from disk.
- The runtime may load libraries, JIT-compile, allocate memory, or trigger garbage collection.
- Interpreters, compilers, and optimization levels differ across versions.
- Sample data may accidentally hit the **fastest branch**, unrepresentative of the worst case.
- Tiny inputs let function-call overhead or timer resolution dwarf the evaluated code.

Suppose timing a function three times yields 2.1 ms, 4.8 ms, and 2.0 ms. Taking only the first leads to one conclusion, taking the second another; yet none of the three describes **the growth mechanism in n**.

**Valid conclusion from a measurement:** "In the observed run, with this input and configuration, runtime was x."

**Unproved conclusion:** "This algorithm has complexity O(n)" or "is always faster than the other on all data".

### 2.1. Measured Time Does Not Generalize Automatically

Saying an algorithm has **O(n²) worst-case time** asserts a **mathematical bound** across an entire family of sufficiently large inputs in the chosen model. To prove it, inspect algorithm structure or give an equivalent argument, rather than merely testing a few datasets.

Benchmarks are **finite** observations. An untested input can still trigger an expensive branch, cause adverse hash collisions, or force repeated backtracking.

## 3. Asymptotic Analysis: What Is Actually Claimed?

Let \(T(n)\) be the operation count (or a cost metric) of an algorithm on input size n for the considered case type.

### 3.1. Big-O Is an Upper Bound

\[
T(n)=O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that, for all \(n\ge n_0\):

\[
0\le T(n)\le c\,g(n).
\]

That means from a sufficiently large size onward, T grows no faster than a constant multiple of g.

### 3.2. Big-Omega Is a Lower Bound

\[
T(n)=\Omega(g(n))
\]

if there exist \(c>0,n_0\) such that \(T(n)\ge c\,g(n)\) for all \(n\ge n_0\).

### 3.3. Big-Theta Is a Tight Bound

\[
T(n)=\Theta(g(n))
\]

when **both** an O(g) upper bound and an Ω(g) lower bound hold. For \(T(n)=3n+7\):

- \(\Theta(n)\) accurately expresses the growth order.
- \(O(n)\) is a valid upper bound.
- \(O(n^2)\) is also a valid upper bound, though **looser**.
- You cannot take a millisecond figure to deduce these bounds.

**Big-O does not default to "worst case".** You can pick the worst-case, average-case, or best-case time function and state whether that function belongs to O, Θ, or Ω. State both the **case type** and the **bound type**.

### 3.4. Why Are Constants Dropped?

In asymptotic analysis, \(100n+5\) and \(n+5\) both belong to Θ(n), even though the first may do vastly more work at the same n.

Dropping constants compares **growth rates** at large n, not claiming constants are meaningless in real runs. In a product where n is bounded at a few hundred, constants can decide which option to pick.

## 4. A Better-Order Algorithm Can Still Be Slower on Small Inputs

Suppose two options have illustrative costs:

\[
T_A(n)=100n,\qquad T_B(n)=n^2.
\]

Option A has order Θ(n), option B has order Θ(n²). Yet:

| n | A: 100n | B: n² | Option with fewer ops |
| ---: | ---: | ---: | --- |
| 10 | 1,000 | 100 | B |
| 50 | 5,000 | 2,500 | B |
| 100 | 10,000 | 10,000 | Equal |
| 200 | 20,000 | 40,000 | A |
| 1,000 | 100,000 | 1,000,000 | A |
| 10,000 | 1,000,000 | 100,000,000 | A |

The **crossover point** in this model is \(n=100\): when n is small, the quadratic algorithm with a lower constant can do less work; when n is large, the linear algorithm wins decisively.

The numbers above are **hypothetical cost functions**, not real program benchmarks. They show why two statements can be **simultaneously true**:

1. B is faster than A on the small inputs currently tested.
2. A has a better growth order and will take fewer operations than B for sufficiently large n.

### 4.1. Diagram Comparing Growth Reasoning

~~~mermaid
flowchart LR
    A["Choose algorithm"] --> B["Analyze growth order"]
    A --> C["Measure real cost by n"]
    B --> D["Know trend as n grows"]
    C --> E["Know constants, thresholds, hardware effects"]
    D --> F["Decide by input requirements and resources"]
    E --> F
~~~

**Do not choose algorithms by Big-O alone**, yet **never ignore Big-O** just because a few initial benchmarks look good.

## 5. Input Size Must Be Defined Properly

The symbol n does not explain itself. Examples:

| Problem | Appropriate input size |
| --- | --- |
| Searching a list | \(n\): number of elements |
| Comparing two independent lists | \(n,m\): number of elements in each list |
| Graph traversal | \(V\): vertices; \(E\): edges |
| Finding a pattern in text | \(n\): text length; \(m\): pattern length |
| Large integer arithmetic | \(b\): bits of the integer |
| Database query | \(n\): rows; also indexes and blocks to read |

If a program has two sequential `for` loops scanning n and m elements respectively, operations take the form \(\Theta(n+m)\). If the m-loop sits **inside** the n-loop, total can be \(\Theta(nm)\) with constant work per iteration.

### 5.1. An Integer N Is Not an Input of Length N

Suppose a program accepts an integer N written in binary:

~~~python
def count_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    count = 0
    for _ in range(n):
        count += 1
    return count
~~~

Loop iterations are Θ(N) in the **value N**. Yet representing positive N needs only \(b=\lfloor\log_2N\rfloor+1\) bits. When \(N\) can approach \(2^b\), steps are **exponential in b**.

You cannot claim "polynomial time in input size" just because an expression says O(N), when actual encoding size is only roughly \(\log_2 N\).

### 5.2. Operation Models Must Be Consistent

Comparing two strings of length m characters can take O(m) character steps in the worst case, not always O(1). If an algorithm compares n pairs of strings up to length m, cost can reach O(nm) in a character-scanning model.

Timing only short strings will fail to reveal dependence on m. To evaluate scalability, vary **every data dimension that can raise cost**, not merely total record count.

## 6. Counting Operations to Deduce Growth Orders

For known code, follow three steps:

1. **Choose the core operation** and define its cost in the model.
2. **Count executions** in terms of input size.
3. **Formulate and simplify asymptotically**; only then measure empirically to evaluate the implementation.

### 6.1. Single Loop: Linear

~~~python
def count_positive(values: list[int]) -> int:
    count = 0
    for x in values:
        if x > 0:
            count += 1
    return count
~~~

With n elements, `x > 0` runs **n times**. Increments of `count` vary with data from 0 to n, yet total work still has upper bound O(n) and lower bound Ω(n) because every element must be checked to count exact.

In a model where each check is constant, **both worst-case and best-case check counts are Θ(n)**. Empirical runtimes can vary across datasets due to increments, CPU branch prediction, and caches, even though the order stays fixed.

### 6.2. Two Nested Loops: Quadratic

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

The inner loop runs \(n-1,n-2,\ldots,1,0\) times. Total pairwise comparisons equal:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

This reasoning applies to **every n-element list** under constant comparisons, without needing to time 10,000 lists to deduce the order.

### 6.3. Two Sequential Loops: Add, Do Not Multiply

~~~python
def total_two_lists(a: list[int], b: list[int]) -> int:
    result = 0
    for x in a:
        result += x
    for y in b:
        result += y
    return result
~~~

If `a` has n elements and `b` has m elements, updates equal n + m, hence \(\Theta(n+m)\), not \(\Theta(nm)\).

**General rule:** count operations according to real structure. Never deduce complexity merely from counting lines of code or `for` keywords.

## 7. Best Case, Worst Case, and Average Case Are Different

Consider linear search:

~~~python
def contains_linear(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            return True
    return False
~~~

| Data configuration | Comparisons | Cost order |
| --- | ---: | --- |
| Target at first element | 1 | Θ(1) best case, when n ≥ 1 |
| Target at last element | n | Θ(n) |
| Target absent | n | Θ(n) worst case |
| Target guaranteed present, uniform position | Average \((n+1)/2\) | Θ(n) under that distribution |

If timed with `target` **always at the start of the list**, runtime can stay nearly constant as n grows. From that you cannot conclude **worst-case O(1)**; a sought element at the end still forces checking all n values.

### 7.1. Average Case Requires a Distribution

To state "average time", specify:

- Are inputs chosen randomly?
- Does `target` always exist?
- When present, is its position uniform?
- What are duplicate rates, sort order, and key lengths?

Two datasets of the same size n can yield markedly different runtimes. **Average over a test dataset** is not necessarily the average over production data distributions.

### 7.2. Amortization Is Also Not Empirical Averaging

**Amortized analysis** examines the cost of a **sequence of operations**, requiring no assumption that operations are chosen randomly.

For example, a dynamic array doubling capacity when full. One append can take O(n) due to array copying, yet over n appends, total copied elements are bounded by a geometric series summing to O(n), so **amortized cost per append is O(1)**.

If benchmarking only appends when the array happens to be **just full**, results look unusually slow. If timing only non-expanding appends, results look overly optimistic. **Amortization theory** explains both phenomena without assuming one isolated measurement represents all appends.

## 8. Why Does Doubling Input Size Not Prove Big-O?

A popular test is running with n and then 2n and checking the ratio:

\[
R(n)=\frac{T(2n)}{T(n)}.
\]

For idealized cost functions and sufficiently large n:

| Assumed cost function | Ratio \(T(2n)/T(n)\) |
| --- | --- |
| \(T(n)=c\), c > 0 | 1 |
| \(T(n)=n\) | 2 |
| \(T(n)=n\log_2 n\) | \(2(\log_2 n+1)/\log_2 n\), approaching 2 |
| \(T(n)=n^2\) | 4 |
| \(T(n)=n^3\) | 8 |
| \(T(n)=2^n\) | \(2^n\), growing sharply with n |

Ratios can hint at a **trend**, yet are not a proof. At small n, constants, runtime startup, and allocations can dominate. At large n, programs may overflow cache or hit virtual memory, causing sudden ratio jumps.

### 8.1. Different Orders Can Have Nearly Identical Ratios

For \(T(n)=n\log_2 n\), as n grows, the ratio approaches 2. Hence a \(\Theta(n\log n)\) algorithm can appear nearly linear across a measured range of n.

Conversely, \(T(n)=n^2+10^9\) can exhibit ratios near 1 at small sizes because the constant is huge, even though asymptotically it is Θ(n²).

### 8.2. Finite Samples Do Not Determine Behavior on Infinite n

Suppose costs are measured accurately at n = 100, 200, 400, 800. Infinitely many distinct functions agree at **those four points** yet diverge dramatically for large n. Measurements cannot guarantee an asymptotic bound for **all n ≥ n0**.

To prove complexity, bring in **algorithm structure**, operation assumptions, and mathematical reasoning. Empirical measurements add supporting evidence over tested values.

## 9. Why Can Two Implementations with the Same Big-O Have Different Runtimes?

Two algorithms both Θ(n) do not necessarily run at the same speed.

For instance, summing n numbers, one program might:

- Traverse a contiguous numeric array in RAM.
- Traverse a linked list with many pointer dereferences.
- Read each value over a network API.
- Parse text strings into numbers before adding.

In an abstract model, each element is "processed once". On real systems:

1. **Memory locality**: sequential access usually benefits from CPU cache.
2. **Allocation and collection**: creating new objects incurs allocator and garbage-collector cost.
3. **Data representation**: integers, strings, objects, and packed structures have different costs.
4. **Compiler optimizations**: vectorization, dead-code elimination, inlining, or JIT affect speed.
5. **Call overhead**: one million function calls can cost more than a tight loop.
6. **Operating system**: context switches, memory paging, and background tasks can slow runs.

### 9.1. Illustrative Example, Not Real Measurements

Suppose two loops are both Θ(n):

\[
T_A(n)=5n,\qquad T_B(n)=50n.
\]

Whether B is faster or slower in a real deployment **cannot be determined** solely from Θ(n). Those two constants are **hypothetical operation counts in one model**, whereas real time per operation may differ.

Big-O aims to describe **growth**, while benchmarks evaluate **constants and platform overhead** in the target environment.

## 10. Data Structures and Input Behavior Can Change the Order

Not only hardware, **data structure choices** also alter operation counts.

### 10.1. Finding an ID: List Scan or Hash Set?

~~~python
def contains_by_scan(ids: list[str], target: str) -> bool:
    for item in ids:
        if item == target:
            return True
    return False


def contains_with_index(id_set: set[str], target: str) -> bool:
    return target in id_set
~~~

Given n bounded-length IDs:

- List scan has **O(n)** worst-case comparisons.
- Lookup in `set` typically has **O(1) expected/average** time in a suitable hash model, yet **does not guarantee O(1) worst case in all situations**.
- Building `set(ids)` beforehand needs **O(n) expected** time and **O(n)** auxiliary space in distinct IDs.

If a benchmark times **only** `target in id_set` against the **entire** time of building a list and scanning, it compares two mismatched scopes.

If **one** query on small data is needed, list scanning can make sense. If **tens of thousands** of queries hit rarely changing data, index-building cost can pay off.

### 10.2. Hash Collisions and Adverse Data

Average hash-table time depends on hashing, key distribution, load factor, and collision resolution. If keys trigger heavy collisions, operations can cost far more than average predictions.

A benchmark using clean random keys does not prove hash-table performance on all keys, especially when inputs come from external users.

### 10.3. Adaptive Sorting

Some sorting algorithms exploit existing structure in data, such as already-ordered runs. Measuring on **nearly sorted** data can differ wildly from reversed or heavily duplicated data.

Do not assign one order to "all sorting algorithms" or infer worst case from favorably structured data.

## 11. Time Is Not the Only Resource

A fast algorithm may pay a price in **RAM**, **I/O**, transferred data volume, or preparation cost.

| Approach | Expected modeled time | Auxiliary or output space | Trade-off |
| --- | --- | --- | --- |
| Count elements matching condition | O(n) | O(1) | Does not store result list |
| Filter and return all k elements | O(n) | O(k) counting output list | Must hold k results |
| Check duplicates via double loop | O(n²) worst case | O(1) | Slow when n is large |
| Check duplicates via `set` | O(n) expected | O(n) | Uses RAM for fast lookup |
| BFS graph traversal via adj list | O(V + E) | O(V) beyond graph | Queue and visited |
| Common array merge sort | O(n log n) | O(n) in aux-array implementations | Trades space for efficient merge |

### 11.1. Auxiliary Space Is Not Total RAM

**Auxiliary space** usually excludes already-provided input and may be reported separately from output space.

Example:

~~~python
def count_passed(scores):
    count = 0
    for score in scores:
        if score >= 80:
            count += 1
    return count
~~~

The function uses just one counter, hence **O(1) auxiliary space** under fixed-size number operations. Yet if `scores` is an n-number list sitting in RAM, total program memory still depends on n.

Saying "O(1) space" without specifying **which space** misleads readers, especially when evaluating RAM-constrained apps.

### 11.2. Recursion Also Has Stack Cost

~~~python
def recursive_sum(values, index=0):
    if index == len(values):
        return 0
    return values[index] + recursive_sum(values, index + 1)
~~~

With n elements, this version builds O(n) call depth, requiring **O(n) stack space** assuming constant-sized frames. Meanwhile, a `for` loop with an accumulator can use O(1) auxiliary space.

Testing tiny n may hide RAM differences. At large n, Python recursion can even **hit the recursion limit** before finishing. You cannot use timings at n = 10 to conclude the implementation holds up at n = 1,000,000.

## 12. Same Input Size n Yet Different Data Distributions

Size n is necessary yet not always enough to specify cost behavior. A function can also depend on:

- Duplicate count.
- Target element position.
- Degree of sortedness.
- Average/maximum string length.
- Graph edge count.
- Filtered record ratio.
- Cache hit rate or I/O accesses needed.

### 12.1. Duplicate-Checking Example

~~~python
def has_duplicate_quadratic(values: list[int]) -> bool:
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                return True
    return False
~~~

If the first two elements match, the function exits after one pair comparison. If all elements are distinct, it checks exact \(n(n-1)/2\) pairs.

A benchmark using only lists like `[1,1,2,3,...]` can make a quadratic algorithm **look like O(1)**. Yet worst case remains **Θ(n²)**.

### 12.2. Production Input Distributions

In a learning platform, most submissions may be short, yet very long ones still occur; in a network, most packets are tiny yet some requests carry huge payloads. Analyze the **accepted data domain**, not just common samples.

If you can **prove** n stays below a small threshold via business rules, a higher-order algorithm may suffice. Without a guaranteed cap, relying on small benchmarks is risky.

## 13. How to Time Code Meaningfully

Measuring properly does not turn benchmarks into complexity proofs; it makes results **more reliable and reproducible**.

### 13.1. Define Measurement Scope First

Decide:

- Timing the **algorithm alone**, or the whole pipeline read → compute → write?
- Including **index building**, **sorting**, **file loading**, or **connection setup**?
- Measuring **throughput** (requests/sec), single-request **latency**, or **batch processing time**?
- Measuring **CPU time**, **wall-clock elapsed time**, or both?
- Is data allocated and created inside the timed region?

If two options perform different stages, compare **the exact same input–output contract** and **same cost scope**.

### 13.2. Controlled Measurement Procedure

A minimal empirical procedure:

1. Fix program version and test machine configuration.
2. Create representative test data; save seeds if using pseudorandom generation.
3. Verify both functions return **equivalent results** before comparing speeds.
4. Warm up if the environment has JIT, caches, or significant first-call allocation.
5. Measure multiple trials across **multiple input sizes**.
6. Record **median**, dispersion, trial count, and machine conditions; avoid reporting only the single fastest run.
7. Repeat across **different data shapes**: favorable, adverse, random, or production-like distributions.
8. Measure peak memory / I/O as well if those are critical constraints.

### 13.3. Python Example with `timeit`

The snippet below illustrates organizing a benchmark; actual numbers are known only when learners **actually run it** on their machines.

~~~python
from statistics import median
from timeit import repeat


def contains_linear(values, target):
    for value in values:
        if value == target:
            return True
    return False


def measure_one_call(fn, calls_per_sample=100, repetitions=7):
    samples = repeat(
        fn,
        number=calls_per_sample,
        repeat=repetitions,
    )
    # timeit.repeat returns time for all calls_per_sample calls.
    return median(samples) / calls_per_sample


for n in [1_000, 2_000, 4_000, 8_000]:
    values = list(range(n))
    target = -1  # absent: must scan all n elements

    assert contains_linear(values, target) is False
    seconds = measure_one_call(
        lambda: contains_linear(values, target)
    )
    print(f"n={n:5d} median={seconds * 1000:.4f} ms")
~~~

Measurements here **exclude creating `values`**, since `values` is built outside the timed function. That is valid **if the goal is measuring search alone**, yet improper if real system needs include loading and building the list.

In Python, `timeit` handles its measurement environment specially, including **disabling the garbage collector by default during timing**. This cuts one source of noise yet can diverge from apps doing heavy real allocations and GC. Measurers must document their setup.

**Do not treat reading as benchmarking:** the code is an example to practice and adapt in permitted environments.

### 13.4. Why Use the Median?

Empirical runtimes often have occasional spikes due to background tasks or I/O. The **median** is less skewed by outliers than the arithmetic mean.

However, for services with p99 latency targets, **slow runs matter**, not noise to discard. Pick statistical metrics to match goals: median for central tendency, p95/p99 for tail analysis, throughput for load handling, and standard deviation / confidence intervals for stability.

## 14. Common Sources of Bias in Benchmarks

| Source of bias | What can happen? | Mitigation / logging |
| --- | --- | --- |
| CPU clock scaling | Earlier or later runs run faster/slower | Repeat trials, log config and load |
| OS tasks | Process gets preempted | Measure many times, inspect spread |
| Warm/cold cache | First read slower than later reads | Clarify measuring cache hit or miss |
| Garbage collection | Certain runs spike abruptly | Inspect GC policy and latency spread |
| JIT, runtime startup | First run differs starkly from later ones | Warm up appropriately for environment |
| Skewed inputs | All test cases hit fast branch | Use diverse input groups |
| Data setup inside timed block | Input creation hides algorithm time | Separate or include both by goal |
| Compiler dead-code elimination | Timed block optimizes away | Ensure outputs are used and logic stays intact |
| Timer too coarse | Runtime below useful timer resolution | Loop many calls and average batch time |
| Testing on mismatched hardware | Comparing under unequal conditions | Document CPU, RAM, runtime, OS, and config |
| Insufficient memory | Paging or swap causes sudden spikes | Track peak memory and page faults |
| I/O or network apps | Wait time dominates | Measure CPU/I/O separately or end-to-end per goal |

**Note:** reducing noise does not mean making an "unnaturally sterile" testbed if production runs alongside competing workloads. Ideally use **controlled benchmarks** to compare algorithms and **realistic system tests** to validate user experience.

## 15. End-to-End Latency May Not Reflect the Algorithm Alone

An API returning database data can involve these stages:

~~~mermaid
flowchart LR
    A["Client request"] --> B["Network transfer"]
    B --> C["Queue / gateway"]
    C --> D["Auth and app logic"]
    D --> E["Database query"]
    E --> F["Result processing"]
    F --> G["Encode and return response"]
~~~

Total latency can be conceptually expressed:

\[
L_{\text{total}}
=L_{\text{network}}
+L_{\text{queue}}
+L_{\text{app}}
+L_{\text{database}}
+L_{\text{serialization}}.
\]

This is an **illustrative decomposition** when stages are sequential; real systems can parallelize or overlap work, so not every architecture sums this simply.

Suppose algorithmic processing takes 5 ms out of 200 ms total, while 195 ms is I/O, network, and waiting. Optimizing the algorithm down to 1 ms might only trim total latency to ~196 ms **if other components remain unchanged**.

### 15.1. Amdahl's Law

If a portion with time share \(p\) is sped up \(s\) times while the rest stays fixed, overall speedup is:

\[
\operatorname{speedup}
=\frac{1}{(1-p)+p/s}.
\]

For example, the algorithm takes 10% of time (\(p=0.1\)) and speeds up 10× (\(s=10\)):

\[
\operatorname{speedup}
=\frac{1}{0.9+0.01}
=\frac{1}{0.91}
\approx1.099.
\]

The whole system speeds up only by about **9.9% in speedup factor**, not 10×. This is why you must pinpoint the **actual bottleneck** before investing effort optimizing one function.

### 15.2. Databases and Index Structures

A SQL query with `WHERE user_id = ?` may use an index or scan the table, depending on data structures and execution plans.

~~~sql
SELECT user_id, display_name
FROM users
WHERE user_id = 12345;
~~~

Benchmarking this query at n = 100 rows **does not** guarantee performance at n = 100 million rows. Inspect indexes, data distribution, cache buffers, I/O, and query plans.

Complexity analysis of lookup structures explains scalability, while **EXPLAIN**, block reads, measured times, and execution info show what the DBMS is actually doing in that specific system. Do not assume "O(1) query" just because the SQL statement is short.

### 15.3. Networks and Round Trips

If a program makes 1,000 sequential API calls, waiting on the network each time, latency may come primarily from **1,000 round trips**, even if internal computation per call is O(1).

When designing distributed systems, count **requests**, **payload sizes**, **concurrency**, **error rates, and retries**, not just CPU loops.

## 16. Real-World Case: Checking Duplicate Student IDs

Suppose a system receives a list of n student IDs and must check if any ID appears more than once.

### 16.1. Option A: Pairwise Comparison

~~~python
def has_duplicate_pairs(ids: list[str]) -> bool:
    n = len(ids)
    for i in range(n):
        for j in range(i + 1, n):
            if ids[i] == ids[j]:
                return True
    return False
~~~

Characteristics:

- When **no duplicates exist**, \(n(n-1)/2\) comparisons are needed.
- Worst-case time **Θ(n²)** in the constant key-comparison model.
- Auxiliary space O(1).
- If the first two IDs match, can return `True` almost immediately.

### 16.2. Option B: Hash Set

~~~python
def has_duplicate_hash(ids: list[str]) -> bool:
    seen = set()
    for student_id in ids:
        if student_id in seen:
            return True
        seen.add(student_id)
    return False
~~~

Characteristics:

- Each ID is checked once; hash set lookup/insert has average/expected O(1) cost under suitable hash assumptions.
- Average/expected time **O(n)** under that model.
- Auxiliary space O(n) when all IDs are distinct.
- Still stops early upon spotting a duplicate.

### 16.3. Misleading Benchmark Suites

| Test dataset | A: all pairs | B: hash set | Inference caveat |
| --- | --- | --- | --- |
| First two elements match | Stops after 1st comparison | Stops at 2nd element | Does not reflect worst case of A |
| No duplicates | Must compare all pairs | Must build almost full set | Reveals growth divergence |
| Very long IDs | Each comparison may inspect many chars | Hashing IDs also costs by length | Must add ID-length parameter |
| Very small n | A may win due to less allocation | B pays set-creation overhead | Check realistic n domain |
| Huge n, tight RAM | A slow yet uses minimal auxiliary space | B may exceed RAM | Must consider both memory and resources |

**What measurement cannot replace:** to conclude A has worst case Θ(n²), we reason from pair counts; to conclude B has linear expected time, we need hash-operation assumptions. Benchmarks measure actual constants and crossover points, never generating those two proofs on their own.

### 16.4. Which Choice Is Right?

There is no single answer:

- When n is always below a tiny threshold and memory is scarce, A may fit.
- When n is large and RAM suffices, B is often worth considering.
- If data is sorted or can be sorted efficiently, comparing **adjacent elements after sorting** is another option, with costs depending on the sorting algorithm and whether input must stay unchanged.
- If data resides in a database, a **UNIQUE** constraint or appropriate aggregate query can solve it near the source instead of pulling all IDs over the network.

**Choosing an algorithm is constrained optimization**, not a contest over which single run had the lowest millisecond number.

## 17. Combining Analysis and Measurement into One Process

A structured evaluation workflow can follow these steps:

~~~mermaid
flowchart TD
    A["Define problem and exact output"] --> B["Identify input params, domain of n"]
    B --> C["Analyze complexity and memory"]
    C --> D["Pick promising candidates"]
    D --> E["Verify correctness on shared data"]
    E --> F["Benchmark across sizes and data shapes"]
    F --> G["Measure RAM, I/O, and end-to-end latency"]
    G --> H{"Meets real constraints?"}
    H -- "Yes" --> I["Select and monitor in production"]
    H -- "No" --> J["Find bottleneck, change algorithm or architecture"]
    J --> C
~~~

### Step 1 — Specify Results

Both algorithms must solve **the exact same problem**: same rules for empty, duplicate, missing data, same definition of "correct", and same input domain. If one function skips bad records while the other raises errors, runtimes cannot be directly compared as equivalent solutions.

### Step 2 — Identify Input Scale

Know minimum, typical, and maximum n per requirements; with multiple parameters, identify their distributions and constraints. Current n is insufficient if the product expects 100× growth.

### Step 3 — Theoretical Analysis

Establish **cost bounds** for time and space; document worst/average cases, constant-assumed operations, data structures, and preparation costs.

### Step 4 — Functional Verification

Test representative inputs, boundary inputs, and counterexamples. Never optimize a function returning wrong outputs. Testing does not prove complexity, yet ensures speed measurements apply to a meaningful implementation.

### Step 5 — Empirical Measurement

Run across multiple n, multiple data types, repeated trials, logging test conditions. Watch both **variance** and behavior-shift thresholds.

### Step 6 — Real-System Measurement

Inspect end-to-end latency, I/O, RAM, CPU, caches, and concurrent load effects. An algorithmic optimization is worthwhile only if it improves the service's **objective**.

### Step 7 — Reasoned Decision

Conclusions should take the form:

> "Option B is chosen because it has O(n) expected cost for large ID counts and satisfies RAM limits in tests on representative data. Option A remains valid for small lists yet has Θ(n²) worst-case time. Benchmark results apply only to the tested configuration, scale, and data."

This illustrates **argument structure**, not a report claiming two options were already benchmarked on a specific system.

## 18. Reading and Writing Performance Claims Accurately

Compare these statements:

| Statement | Assessment |
| --- | --- |
| "On 10,000 sample elements, option A took 4 ms" | Valid if actually measured and conditions recorded |
| "Option A takes O(n) time because three points form a near-straight line" | **Insufficient evidence** |
| "The snippet scans exact n elements, doing O(1) work each time, hence Θ(n)" | Valid under stated assumptions |
| "O(n) is always faster than O(n log n)" | False: constants, n range, and implementation matter |
| "Algorithm has O(1) auxiliary space so total RAM is O(1)" | False if input/output grows with n |
| "200 ms latency proves the computation algorithm is slow" | False without separating network, I/O, queues |
| "Timeout proves the algorithm does not terminate" | False: it may merely exceed the time budget |
| "Linear search has worst-case Θ(n)" | True with constant access/comparison and n-element input |
| "Hash table lookup is O(1) in all cases" | Inaccurate without specifying model and guarantee type |
| "A good benchmark proves correctness for all inputs" | False: proofs or independent guarantees are needed |

### 18.1. Do Not Confuse Runtime with Algorithmic Correctness

Software can **run fast yet return wrong answers**; software can **run slowly on unusual data** yet have a correct algorithm. Quality assessment must separate:

1. **Functional correctness**.
2. **Time and space complexity**.
3. **Measured performance on the target environment**.
4. **Operability and service limits**.

No single evaluation axis replaces the other three.

## 19. Applied Exercises

### Exercise 1 — Analyzing Instead of Guessing from Time

A program takes 1 ms at n = 100, 2 ms at n = 200, and 4 ms at n = 400. Is there enough evidence to conclude Θ(n) for all n? Write a **valid** conclusion based solely on those measurements and state what additional information is needed to analyze growth order.

*Hint:* Need code or algorithm structure, operation model, case type, and input domain.

### Exercise 2 — Constants and Crossover Point

Given \(T_A(n)=100n\), \(T_B(n)=n^2\). Find n where the two functions are equal; pick the option with fewer operations at n = 20 and n = 1,000. Why does A have a better growth order yet not win at every n?

*Answer:* Equal at n = 100 (and n = 0 if domain extends). For n = 20, B takes fewer ops; for n = 1,000, A takes fewer.

### Exercise 3 — Best-Case and Worst-Case

For `contains_linear`, state comparison counts when `target` is the first element, last element, or absent. If timed only with `target` at the start, can we conclude worst-case O(1)?

### Exercise 4 — Sequential vs. Nested Loops

Analyze these two functions assuming each operation is O(1):

~~~python
def a(n):
    for i in range(n):
        pass
    for j in range(n):
        pass


def b(n):
    for i in range(n):
        for j in range(n):
            pass
~~~

For nonnegative n, how many loop-body iterations do a and b execute? What are their Θ orders?

*Answer:* `a` executes 2n iterations, Θ(n); `b` executes n² iterations, Θ(n²).

### Exercise 5 — Multiple Parameters

A program receives n students and m permissions. If for each student it checks against all m permissions, what is the cost? What if it traverses the two sets **separately** once each?

*Answer:* Nested O(nm); sequential O(n+m), assuming constant basic operation cost.

### Exercise 6 — Auxiliary Space and Output Space

A function filters n orders, keeping k valid orders in a result list. Distinguish input space, auxiliary space, and output space. Why can we not say "the function needs only O(1) total RAM" if it returns k records?

### Exercise 7 — Fair Benchmarking

You want to compare `has_duplicate_pairs` and `has_duplicate_hash`. Design at least three datasets: early duplicate, no duplicates, many long IDs. What must be measured? Why verify both functions return identical results before timing?

### Exercise 8 — Hash Table Assumptions

Explain why "lookup in a set is O(1) average" differs from "a set lookup is always O(1)". If IDs are strings of length m characters, what cost besides ID count n must be included?

### Exercise 9 — Recursion

Compare stack cost of `recursive_sum` against an iterative summation version. If both give the same result and perform Θ(n) additions, why can memory usage and stability differ when n is huge?

### Exercise 10 — API and Amdahl's Law

A service takes 100 ms to respond, of which algorithmic processing takes 20 ms. If algorithmic processing is sped up 4× while other components stay fixed, what is the new latency?

*Answer:* 80 + 20/4 = 85 ms; overall speedup factor is \(100/85\approx1.176\), not 4×.

### Exercise 11 — Doubling Ratios

Measurements give \(T(2n)/T(n)\) near 2 across several sizes. Give **two different growth functions** that can produce ratios near 2 at large n. Why can we not rely on that alone to reliably distinguish O(n) from O(n log n)?

### Exercise 12 — Reviewing a Technical Report

A report states: "Algorithm X was timed 100 times and won every test, so X has optimal complexity and will always beat Algorithm Y." Point out at least **five flaws** in this conclusion regarding input scope, scale, worst case, memory, hardware, and reporting variance.

## 20. Checklist When Evaluating a Speed Claim

1. **Are we talking about measured runtime or asymptotic complexity?**
2. **Is input size defined by n, m, V, E, or bit count?**
3. **Is the basic operation model clear?** Are long string comparisons, big integers, and I/O properly accounted for?
4. **Is the cost function best-case, worst-case, or average-case?** Under which input distribution?
5. **Are O, Ω, Θ used accurately as upper, lower, and tight bounds?**
6. **Is there reasoning from loops, recursion, or data structures backing the growth order?**
7. **Do benchmarks cover multiple n and multiple data shapes?** Were adverse inputs tested?
8. **Were runs repeated, with dispersion, machine environment, and software versions logged?**
9. **Do both options produce the same output and cover the same cost scope?** Was setup/index cost included?
10. **Were auxiliary space, output space, stack, and peak RAM examined?**
11. **Was end-to-end latency broken down or measured properly across CPU, queues, network, and DB?**
12. **Does the conclusion extrapolate beyond measured data?** Is an empirical trend being turned into an all-n guarantee?
13. **Do real production scales and distributions match the tests?**
14. **Is the algorithm correct, safe, and stable under operational conditions?**

## Key Takeaways

- **Measured runtime** is an observation in one specific environment; **complexity** describes resource growth with input within a cost model.
- **A few measurements cannot prove Big-O or Θ** for all sizes; general guarantees require analyzing operations, control flow, recursion, and assumptions.
- **A better growth order does not guarantee being faster on small inputs**. Constants, setup costs, data representation, and n range all matter.
- **Inputs of the same n can yield different times** due to target position, sortedness, duplicates, or data length. Clearly separate best, worst, average, and amortized cases.
- **O is an upper bound, Ω a lower bound, Θ a tight bound**; notation neither equals measured time nor applies exclusively to worst case.
- **Memory, I/O, and networking** are real costs. An algorithm with fewer CPU ops will not necessarily make an API respond faster if the bottleneck sits in the database or data transfer.
- **Best practice combines:** proving/explaining complexity, testing correctness, controlled benchmarking, measuring resources, and deciding per system requirements.

**Self-check question:** When an algorithm is slower than a competitor on an n = 100 dataset yet has a better growth order, what else do you need to know about the **range of n**, **data lengths**, **preparation costs**, **runtime environment**, **memory**, and **system latency** before concluding which algorithm is worth using long-term?
