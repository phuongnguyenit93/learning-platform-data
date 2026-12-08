# Trade-offs Between Time, Space, and Accuracy

> **Chapter:** Cost Analysis  
> **Course Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate on operating systems, networks, databases, and practical problems.

A system can answer faster by **keeping extra data in RAM**. Another system can save memory by **recomputing results whenever needed**. For some problems, responding in a few milliseconds requires **accepting approximate results**; yet for problems like money transfers, access-control checks, or inventory updates, a wrong answer cannot be treated as a form of "speed optimization".

That is why cost analysis must not stop at "does the algorithm have \(O(n)\) or \(O(n\log n)\) complexity?". Designers must answer simultaneously: **how long does it take**, **how many resources are used to store/access state**, and **does the answer meet the problem's correctness guarantees**. Balancing this three-way trade-off is a core competency when choosing algorithms, data structures, and system architectures.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **computation time**, **auxiliary space**, **data volume**, **I/O cost**, and **result accuracy/correctness**.
2. Read and compare \(T(n)\), \(S(n)\), preprocessing, query, and update costs; know when to examine **worst case**, **average case**, **expected cost**, or **latency percentiles**.
3. Explain why hash tables, indexes, caches, and memoization typically trade extra memory to reduce repeated computation.
4. Prove how to **compress dynamic programming space** from a 2D table down to a 1D array while preserving exact results.
5. Distinguish **exact algorithms**, **guaranteed approximation algorithms**, **heuristics**, and **randomized algorithms**.
6. Size a Bloom filter and understand **false positives**, **false negatives**, and error probabilities accurately.
7. Analyze sampling error, floating-point arithmetic error, and the impact of lossy compression on quality.
8. Frame selection as a **constrained multi-objective decision**, designing measurements and tests so correctness is never silently traded away.

## 2. Three Axes to Define Before Comparing

### 2.1. Time: "Fast" for Which Operation?

In algorithm theory, \(T(n)\) usually describes computation steps by input size \(n\). On real machines, observed runtime also depends on CPU, memory allocation, caches, disk reads, networking, databases, concurrent tasks, and resource limits.

A feature may comprise multiple phases:

\[
T_{\mathrm{total}}
=T_{\mathrm{prepare}}
+Q\,T_{\mathrm{query}}
+U\,T_{\mathrm{update}}
+T_{\mathrm{maintenance}},
\]

where \(Q\) is the query count and \(U\) is the update count. This is a **simple additive model**, valid only when costs combine additively as defined; when concurrency, queueing, or time-dependent caches exist, the model must be extended.

For example: building a hash table from one million records takes initial setup time, yet if it subsequently serves hundreds of thousands of queries, total cost can be far lower than scanning a list every time. If there is **only one** query, preprocessing may not pay off.

Several metrics to separate:

| Metric | Meaning | When to pay attention |
| --- | --- | --- |
| Time per call | How long one operation takes to finish | CLI, data-processing functions |
| Throughput | How many requests per second | High-load services |
| P95/P99 latency | 95th/99th percentile of request time | User experience and SLOs |
| Preprocessing time | Building tables, sorting, creating indexes | Batch jobs and rarely changing data |
| Update time | How much adding/deleting/editing data costs | Write-heavy systems |
| Worst case | Cost limit across all inputs in the model | Responsiveness, defending against adversarial inputs |
| Expected time | Mean under a stated random model | Hashing, randomized algorithms |

**Big-O is not a millisecond unit.** An \(O(n)\) statement gives a modeled growth bound; it does not tell you hidden constants, memory usage, or real system latency.

### 2.2. Memory: What Is Stored and for How Long?

**Auxiliary space** is extra memory used beyond input data under analytical conventions. **Total memory occupied** also includes inputs, outputs, object structures, and other buffers.

Ask:

- Must **all data** be retained, or only a **sufficient state**?
- Is RAM, CPU cache, GPU memory, disk, or external storage used?
- Are we paying for **copies**, pointers, object headers, hash tables, metadata, and garbage collection?
- Is memory allocated once, growing with n, or merely a peak usage at one point in time?
- Must data be kept to support **future queries** or **crash recovery**?

For instance, using a Python `set` for fast lookup has memory **on the order of \(O(n)\)**, which does not mean it uses exact \(n\) bytes. Each element and the containing table incur implementation-dependent overhead. Conversely, a `bytearray` uses fewer bytes per element yet may not support the same set of operations.

When an algorithm reduces RAM yet must read from disk repeatedly, that is not necessarily "saving resources" overall: **latency, energy, and storage costs** can rise.

### 2.3. "Accuracy" Has at Least Four Meanings

In computer science, do not treat **accuracy/precision** as a single uniform quantity across all systems.

| Meaning to distinguish | Question | Example |
| --- | --- | --- |
| **Correctness** | Does the output satisfy the specification? | Transferring 100,000 VND must record exact 100,000 VND |
| **Numerical error** | How far does the computed value deviate from the true quantity? | `0.1 + 0.2` in float does not match `0.3` exact |
| **Approximation solution quality** | How far is a valid solution from the optimal solution? | How much higher is the found path cost than the optimum |
| **Probabilistic/statistical error** | In which cases and with what probability can the output err? | Bloom filters have false positives; estimating rates via sampling |

An algorithm can be **correct under an approximate specification** without returning the optimal solution. For example, if a spec permits cost at most 1.1× optimal, a result satisfying that bound is **contractually correct**, even if not strictly optimal. Conversely, returning an amount off by one unit when the spec requires exact integers is **wrong**, not an "acceptable approximation".

Key point: **every accuracy trade-off must be specified and approved upfront**. Speeding up by silently skipping input validation or dropping required records is not a valid optimization.

### 2.4. Comparison Is Not Single-Axis

A solution can be represented by a tuple of quantities:

\[
\bigl(T(n),\ S(n),\ E(n),\ C_{\mathrm{I/O}}(n)\bigr),
\]

where \(E(n)\) is a **specifically defined** error metric, not necessarily a simple number. For probabilistic errors, include the probability model; for optimization gaps, include the objective function; for strictly exact problems, impose \(E=0\).

Do not compare two methods if **their problems, outputs, or error conditions differ**: a query returning all matching records cannot be compared for correctness against one returning only the top 100 rows unless the contract allows that limit.

## 3. Trade-offs Are Constrained Multi-Objective Problems

### 3.1. There Is No "Fastest" in Every Context

Consider three hypothetical methods measured on **the same workload** in the same environment:

| Method | Median time / request | Extra RAM | Output guarantee |
| --- | ---: | ---: | --- |
| A: data scan | 50 ms | 2 MiB | Exact |
| B: index and cache | 3 ms | 120 MiB | Exact |
| C: statistical sketch | 1 ms | 12 MiB | Approximate, bounded error |

**These numbers are illustrative scenarios only**, not benchmarks of any specific software. If RAM is capped at 16 MiB and exact results are required, neither B nor C fits, making A possibly the only viable choice. If exact results under 10 ms are needed and 256 MiB RAM is available, B may be worth it. If only an estimated rate within permitted error is needed, C merits consideration — after verifying quality guarantees.

The best choice therefore depends on **business constraints** and **load levels**, not merely reading a row in a Big-O table.

### 3.2. Feasible Region and Constrained Optimization

One way to formulate the selection problem:

\[
\begin{aligned}
\text{Minimize} \quad & T_{\mathrm{P95}}\\
\text{subject to}\quad
& S_{\mathrm{peak}}\le M,\\
& \Pr\bigl(|\widehat{x}-x|>\varepsilon\bigr)\le\delta,\\
& \text{mandatory correctness/security constraints always hold}.
\end{aligned}
\]

Here \(M\) is the memory budget; \(\varepsilon,\delta\) apply **only when estimation is permitted** and the sampling model is justified. If the problem demands strict exactness, replace the probability constraint with a **mandatory exactness constraint**, never choosing \(\delta>0\) on your own.

In operations, you can add CPU, I/O, compute cost, preprocessing time, and scalability limits. Sometimes you optimize **throughput** instead of P95; other times you minimize **RAM** subject to meeting a time deadline.

### 3.3. Pareto Set: Which Option Is Dominated?

Option A **dominates** option B if A is **no worse than** B across every considered criterion and **strictly better** on at least one criterion; criteria must be compared in the same direction and under the same conditions.

For example, if two implementations are both exact and run in the same environment, the one using **less RAM and also running faster** dominates the other. Conversely, a faster approach using more RAM usually **does not dominate** a slower, RAM-saving one. Both may lie on the **Pareto frontier**, requiring priorities or budgets to choose between them.

**Trade-offs are not a rigid law stating that improving one axis always worsens another.** A better new algorithm can use **both less time and less memory** than an old one. Pareto thinking helps eliminate options inferior on every dimension before making balance choices.

### 3.4. Preliminary Decision Flowchart

~~~mermaid
flowchart TD
    A["Problem specification and constraints"] --> B{"Must output be strictly exact?"}
    B -->|"Yes"| C["Consider only exact-guaranteed solutions"]
    B -->|"No"| D["Define error/quality metric and risk level"]
    C --> E["Estimate time, RAM, I/O, and updates"]
    D --> E
    E --> F{"Is solution within budget?"}
    F -->|"No"| G["Change algorithm/structure, adjust scope or budget"]
    F -->|"Yes"| H["Verify correctness and benchmark"]
    G --> E
    H --> I["Choose feasible option fitting goal"]
~~~

Do not turn this diagram into a rigid mechanical routine. For example, an application may allow estimates on a **dashboard**, while requiring exact results in **billing reports**. The same data source may need **two processing paths** with different guarantees.

## 4. Trading Memory for Speed: List Scan or Hash Table?

### 4.1. Lookup Specification

Given a finite list of identifiers `ids` and a set of queries, each asking **does ID x appear in the list?** Return exact `True` or `False`; no false positives or false negatives are allowed. Assume `ids` and queries share the same comparison/normalization rules.

**Option 1 — list scan**:

~~~python
def contains_scan(ids: list[str], candidate: str) -> bool:
    for item in ids:
        if item == candidate:
            return True
    return False


assert contains_scan(["a", "b", "b"], "b")
assert not contains_scan(["a", "b", "b"], "x")
~~~

Each query takes **\(O(n)\)** in the worst case; since the list is already kept as input, scanning uses **\(O(1)\)** extra auxiliary space. If an element is found early, actual time can be shorter, yet that does not eliminate the worst-case bound.

**Option 2 — build a hash table then look up**:

~~~python
def build_exact_index(ids: list[str]) -> set[str]:
    return set(ids)


ids = ["a", "b", "b"]
index = build_exact_index(ids)
assert ("b" in index) is True
assert ("x" in index) is False
~~~

Building `set` takes **average/expected \(O(n)\)** time and **\(O(u)\)** space where u is the number of **distinct** IDs; real memory also includes overhead. Each membership query on the hash table is typically **average/expected \(O(1)\)** in an appropriate hash model. Do not treat \(O(1)\) as a guarantee independent of collisions, implementation, hash quality, or adversarial inputs.

### 4.2. With Q Queries, the Price Differs

In a simple model treating comparison and hashing as constant-cost operations:

\[
\begin{aligned}
T_{\mathrm{scan}}(n,Q)&=O(Qn),\\
T_{\mathrm{index}}(n,Q)&=O(n+Q)\quad\text{(average/expected)},\\
S_{\mathrm{index}}(n)&=O(u).
\end{aligned}
\]

These are asymptotic bounds, not a conclusion that building a `set` is **always faster** than scanning. For very small n, small Q, or queries frequently hitting early positions, table allocation/initialization cost can outweigh the work saved.

To find the **break-even point**, use a model with measured constants:

\[
\begin{aligned}
T_{\mathrm{scan}}&\approx Q\,c_s n,\\
T_{\mathrm{index}}&\approx c_b n + Q\,c_h,
\end{aligned}
\]

where \(c_s\) is average cost per scanned element, \(c_b\) is index build cost per element, and \(c_h\) is cost per table lookup. When \(c_s n>c_h\), the condition for the hash table to save estimated time is:

\[
Q>\frac{c_b n}{c_s n-c_h}.
\]

Constants also depend on **hit rate**, **key length**, caches, CPU, and measurement method; benchmark to choose rather than guessing `Q>1` always suffices.

### 4.3. In Exchange, Data Lifecycle Must Be Managed

If the ID list changes after building `set`, the index can go **stale**:

~~~python
ids = ["a", "b"]
index = set(ids)
ids.append("c")

assert ("c" in ids) is True
assert ("c" in index) is False  # Index has not been updated.
~~~

This is a **data consistency bug**, not a "valid approximation error". You must define how to update the index, rebuild it, or query against a fixed snapshot. In databases, the engine may maintain indexes automatically, yet writes must pay the cost of updating those structures.

### 4.4. What If the List Is Already Sorted?

For static sorted data, **binary search** gives \(O(\log n)\) cost on a random-access sequence, potentially avoiding \(O(n)\) extra RAM for a hash table. However:

- If you must **copy and sort**, preprocessing typically costs \(O(n\log n)\) time and possibly \(O(n)\) extra memory depending on implementation.
- If input is already sorted by the right key, you do not pay that cost again.
- Binary search requires suitable order comparisons; hash tables require consistent hashing and equality.
- Frequently updated data changes the cost of maintaining order or rebalancing structures.

**All returning exact results**, the three strategies — scanning, binary search, and hashing — sit at different points in the time–space–update space.

## 5. Caching and Memoization: Avoid Recomputing at the Cost of Keeping State

### 5.1. Recompute or Store Results?

**Memoization** stores the result of a computation keyed by input so later calls can retrieve it faster. **Caching** is usually a broader concept: storing query results, disk objects, network responses, or other computed artifacts.

Suppose a pure function `f(x)` takes 10 ms to compute and receives 1,000 calls with heavily repeated values of `x`. Storing results by key `x` can cut recomputation, at a price:

- Space to hold keys, results, and metadata.
- Time for cache lookup, cache writes, and eviction management.
- Risk of **stale cache** when underlying data changes.
- Possibility of multiple processes computing an uncached key simultaneously (*cache stampede*).
- **Cold start** time, when the cache is initially empty.

Never assume "returning from cache" is equivalent to "recomputing" if the function depends on **wall clock, randomness, login session, current inventory, or recently changed configuration**.

### 5.2. Fibonacci: An Example of Overlapping Subproblems

Define \(F_0=0\), \(F_1=1\), \(F_n=F_{n-1}+F_{n-2}\) for \(n\ge2\). Direct recursion:

~~~python
def fib_naive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

It computes `fib_naive(n-2)` repeatedly across different recursive branches. Call count grows exponentially, specifically \(\Theta(\varphi^n)\) in a constant-addition model, with \(\varphi=(1+\sqrt5)/2\). Stack depth is \(O(n)\), yet total cost becomes huge even for moderate n.

Adding memoization:

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)


assert fib_memo(10) == 55
assert fib_memo(30) == 832040
~~~

Each `fib_memo(k)` value is computed once and stored. In a constant integer-addition model, new computation is \(O(n)\); the cache holds \(O(n)\) results and recursion depth is \(O(n)\). For very large n, Python's recursion limit can still raise `RecursionError`; large Fibonacci numbers also need many bits, so real cost is not merely addition count.

**Note:** `lru_cache(maxsize=None)` has no finite LRU entry cap; in long-running services with diverse keys, the cache can grow without bound. Do not use an unbounded cache without knowing the key domain and RAM budget.

### 5.3. Caching Is Unnecessary If a More Compact State Exists

For Fibonacci itself, a loop only needs to keep two adjacent values:

~~~python
def fib_iter(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


for n in range(20):
    assert fib_iter(n) == fib_memo(n)
~~~

In the constant-addition model, `fib_iter` uses \(O(n)\) time and **\(O(1)\) slots for intermediate values**, excluding the bit size of large Fibonacci numbers. This shows **you can be both faster and use less memory** than a memoized solution — by changing state representation, not because of a law saying "more RAM is always faster".

If you must serve **very many Fibonacci queries** for previously computed n, caching can help; if only a single \(F_n\) is needed, the compact loop is usually preferable.

### 5.4. Cache Budgets and Eviction Policies

For a fixed-capacity cache, an eviction policy must usually be chosen:

| Policy | Idea | Trade-offs to examine |
| --- | --- | --- |
| LRU | Prefer keeping recently accessed items | Costs metadata and order-update operations |
| LFU | Prefer keeping frequently accessed items | Costs counters and handling shifting trends |
| TTL | Items expire after a time duration | Can go stale before TTL or reload unnecessarily |
| No cache | Always fetch from source | Fresher to source yet costs I/O / computation |

A high **cache hit rate** does not automatically mean the fastest system: an oversized cache can create memory pressure, garbage collection, or contention with other buffers. Measure **request time**, **peak RAM**, **origin access rate**, and **data freshness**.

### 5.5. Caching Can Make Results "Wrong Over Time"

With static data and pure functions, caching preserves results. With mutable data, a once-correct record **is no longer currently correct**. Options include:

- **Invalidate** when the source changes.
- **Versioned keys** or caching by data version.
- **TTL** with acceptable staleness lag.
- **Read-through/write-through** or corresponding consistency mechanisms.
- **Do not cache** sensitive operations without ways to uphold the contract.

This is a **response-time – RAM – consistency/freshness** trade-off, not quite the same as numerical error. Choosing a TTL is a policy about stale data; you must define whether it is valid for the business logic.

## 6. Compressing Dynamic Programming Space While Preserving Exactness

### 6.1. 0/1 Knapsack Problem

There are n items, each item i having **positive integer weight** \(w_i\) and **nonnegative integer value** \(v_i\). The knapsack has nonnegative integer capacity \(W\). Each item may be chosen **at most once**. Find the **maximum total value** such that total weight does not exceed W.

The specification asks only for the **optimal value**, not yet requiring reconstruction of the chosen item list. That determines how far we can optimize space.

### 6.2. Two-Dimensional Table: Clear to Prove

Define:

\[
DP[i][c]
=\text{optimal value using only the first }i\text{ items, with capacity at most }c.
\]

States \(\;0\le i\le n\), \(\;0\le c\le W\). Recurrence:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & w_i>c,\\
\max\bigl(DP[i-1][c],\ v_i+DP[i-1][c-w_i]\bigr),
  & w_i\le c.
\end{cases}
\]

The formula indexes items from 1 to n. Row 0 is all zeros because no items are used; item i is either chosen or skipped, and **both choices depend on row i−1** so item i is never used twice.

~~~python
def knapsack_2d(items: list[tuple[int, int]], capacity: int) -> int:
    if capacity < 0 or any(w <= 0 or v < 0 for w, v in items):
        raise ValueError("Require capacity >= 0, weight > 0, value >= 0")

    n = len(items)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i, (w, v) in enumerate(items, start=1):
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]
            if w <= c:
                dp[i][c] = max(
                    dp[i][c],
                    v + dp[i - 1][c - w],
                )
    return dp[n][capacity]


items = [(2, 3), (3, 4), (4, 5), (5, 8)]
assert knapsack_2d(items, 5) == 8
~~~

There are \((n+1)(W+1)\) states, each updated in constant operations: **\(O(n(W+1))\)** time and **\(O(n(W+1))\)** storage cells. If n or W is very large, the 2D table may exceed the RAM budget.

### 6.3. One-Dimensional Array: Keep Only Still-Needed Information

Since row i depends only on row i−1, we can keep a single `dp[c]` array and update **c downward from W to w**:

~~~python
def knapsack_1d(items: list[tuple[int, int]], capacity: int) -> int:
    if capacity < 0 or any(w <= 0 or v < 0 for w, v in items):
        raise ValueError("Require capacity >= 0, weight > 0, value >= 0")

    dp = [0] * (capacity + 1)
    for w, v in items:
        for c in range(capacity, w - 1, -1):
            dp[c] = max(dp[c], v + dp[c - w])
    return dp[capacity]


assert knapsack_1d(items, 5) == knapsack_2d(items, 5) == 8
assert knapsack_1d([], 10) == 0
assert knapsack_1d([(3, 7)], 2) == 0
~~~

Time remains **\(O(n(W+1))\)** in the worst case, yet auxiliary space is only **\(O(W+1)\)** cells. This trade-off exploits **dependency structure**, not settling for an approximate result.

### 6.4. Why Must We Iterate Backwards?

After processing i items, the invariant of `dp[c]` is **the optimal value with the first i items and capacity c**. When processing item i+1, computing `dp[c]` needs `dp[c-w]` from the **previous item round**, never a value just updated by the current item itself.

When \(w>0\) and c iterates **descending**, index \(c-w<c\) has not yet been updated in the current item pass, so it still represents the state **without using this item**. Iterating ascending would mean `dp[c-w]` could already include the current item, allowing **multiple uses** and turning the semantics into **unbounded knapsack**.

Counterexample with one item \(w=2\), \(v=3\), W=4:

~~~text
0/1 knapsack: only one item → optimum = 3.
If updating c from 2 to 4:
  dp[2] = 3
  dp[4] = dp[2] + 3 = 6  ← used the same item twice, wrong.
If updating c from 4 down to 2:
  dp[4] reads dp[2] from previous round = 0 → dp[4] = 3.
~~~

**Space optimization is safe only when the update order preserves the invariant.** Additionally, if required to return the **list of chosen items**, a single value array does not retain enough information to backtrack; you may need to store extra decisions, perform controlled recomputation, or pick a different recovery algorithm.

### 6.5. Warning About the Magnitude of W

The \(O(nW)\) bound for 0/1 knapsack is **pseudo-polynomial**. When W is written in binary, the number of bits representing it is only roughly \(\log_2(W+1)\). For example, a huge W can make allocating `W+1` cells infeasible even if item count n is small.

Thus do not confuse "has an \(O(nW)\) algorithm" with "always polynomial in input byte length". When W is huge and n is small, \(2^n\) brute force, meet-in-the-middle, or another method may be better depending on constraints.

## 7. Not All Data Needs to Be Kept Intact: Streaming and Memory

### 7.1. Computing an Exact Sum from a Stream

If a source sends integers one by one and only the **sum** is needed, the program can add immediately upon reading:

~~~python
def stream_sum(values) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert stream_sum(iter([2, -5, 8])) == 5
~~~

With ideal integers, the calculation is exact; it needs only **one sum variable** and one current element, using **\(O(1)\) state-storage cells** in the unit-word model. No need to store all n elements. If the sum becomes very large, its bit length still grows and addition cost is not strictly constant.

This illustrates an important principle: **long input data does not imply the algorithm must use \(O(n)\) RAM**, and **streaming does not imply approximation**. Several quantities have compact states sufficient for exact computation.

### 7.2. Tasks Requiring More Information

Counting the **exact number of distinct elements** in a stream over an arbitrarily growing key domain generally requires remembering enough information to distinguish different input histories; in the general problem, it cannot always be done exact using fixed constant memory independent of domain size and seen values.

For instance, maintaining a `set` of seen keys requires \(O(u)\) stored elements when there are u distinct keys:

~~~python
def exact_distinct_count(values) -> int:
    seen = set()
    for x in values:
        seen.add(x)
    return len(seen)
~~~

If the stream has billions of distinct IDs, `seen` can exceed RAM. **Sketch** structures like HyperLogLog estimate distinct counts using far less memory, yet **do not give exact results per stream**. Their error must be understood under specific probability models and configurations.

### 7.3. Reading Everything Differs from Storing Everything

A streaming algorithm may still have to **read every element**, so input-reading time is typically **\(\Omega(n)\)** when every element must be observed and no indexes or guaranteed summaries exist. Saving RAM does not automatically reduce I/O traffic; if the entire log must still be scanned once, total bytes read do not drop just by switching from a list to a generator.

To reduce time as well, you must exploit **indexes**, **preprocessing**, **random-access sampling**, or **changing the quality/completeness specification**. Each choice has its own applicability conditions.

## 8. When Approximation Is Allowed: Define Quality First

### 8.1. Absolute and Relative Error

Suppose the true value is \(x\) and the estimated result is \(\widehat{x}\). Two metrics:

\[
E_{\mathrm{abs}}=|\widehat{x}-x|,
\]

\[
E_{\mathrm{rel}}=\frac{|\widehat{x}-x|}{|x|}\quad(x\ne0).
\]

**Absolute error** shares the same unit as x; **relative error** divides by the magnitude of the true value and is undefined at x = 0. When the true value is very close to 0, relative error can blow up even if absolute error is tiny. Choose the metric to fit the problem:

- Sensor temperature: absolute error in degrees Celsius may fit.
- Revenue forecast: relative error may fit, yet zero-revenue months must be handled.
- Error rates: **percentage point** error differs from relative percentage of the rate.
- Timing comparisons: distinguish deviation from measurement vs. calculation results.

A program outputting \(\widehat{x}=100.5\) when x = 100 has absolute error 0.5 and relative error 0.005 = 0.5%. Yet if x = 0.001 and deviates by 0.5, relative error is huge. **You cannot pick one metric and apply it to every quantity without examining the domain.**

### 8.2. Guaranteed Approximation Algorithms vs. Heuristics

For a **minimization** problem with optimal cost \(\operatorname{OPT}>0\), an approximation algorithm has **ratio \(\alpha\ge1\)** if it guarantees:

\[
\operatorname{OPT}
\le\operatorname{cost}(\text{solution})
\le\alpha\operatorname{OPT}
\]

over inputs in the guaranteed domain. For example, \(\alpha=2\) means returned cost **never exceeds twice optimal**, not that the algorithm is always off by exact 100%. For **maximization** problems, ratio conventions and inequalities are framed oppositely; do not mechanically apply minimization formulas to maximization.

A **heuristic** is a search rule that is often fast and useful yet **lacks a built-in approximation guarantee across all inputs**. A heuristic may perform very well in benchmarks, yet "good on average" does not substitute for a worst-case bound proof.

| Method | Guarantee level | What to evaluate |
| --- | --- | --- |
| Exact | Satisfies full exact specification | Time and memory |
| Bounded approximation | Satisfies constraints and proved near-optimality | Bound \(\alpha\), preconditions, time |
| Heuristic | May give good solutions yet usually lacks universal bounds | Empirical quality, adversarial cases |
| Randomized algorithm | Behavior or output depends on randomness | Error type, probability, expected time |
| Statistical estimator | Estimates parameters from data/samples | Bias, variance, confidence intervals, sampling assumptions |

### 8.3. Randomized Does Not Mean Approximate

A **Las Vegas algorithm** uses randomness yet **if it terminates, its output is always exact**, with runtime being random; e.g., some random-pivot sorting variants. A **Monte Carlo algorithm** has bounded runtime by construction yet **may err** with an analyzed probability. Exact naming depends on definitions/contexts, yet the key distinction is **different guarantee types**.

Do not hear "uses randomness" and assume inaccuracy. Nor assume a randomized algorithm is safe just because per-step error probability is tiny; you need the **output error probability of the entire pipeline** and acceptable risk threshold.

### 8.4. Probabilistic Error and Single-Run Output

A guarantee of the form:

\[
\Pr\bigl(|\widehat{x}-x|>\varepsilon\bigr)\le\delta
\]

means that, **under the stated sampling/randomness model**, the probability of exceeding error \(\varepsilon\) is at most \(\delta\). It does **not** mean a specific single run's result is proved within \(\varepsilon\); even less does it mean every run has error equal to \(\delta\).

When using approximate algorithms, clearly document **input domain**, **randomness source**, **error metric**, **guarantee level**, **configuration**, and how to handle inputs breaking assumptions.

## 9. Bloom Filters: Small Memory in Exchange for False Positives

### 9.1. Set Membership Problem

Suppose a service stores many millions of keys in a slow data store. Before reading disk, it wants to quickly tell whether a key **definitely does not exist** to skip an expensive query.

A standard **Bloom filter** supports two operations:

1. **Insert:** set the bits corresponding to the inserted key to 1.
2. **Might contain:** if any required bit is 0, conclude **definitely not inserted**; if all are 1, answer **might have been inserted**.

In an **insert-only** structure with no deletions, no data corruption, and consistent hashing, a Bloom filter **produces no false negatives** for an inserted key. However, it can produce **false positives**: an uninserted key may still have all its bits set to 1 because other keys set them.

| Bloom result | Key actually inserted | Key actually not inserted |
| --- | --- | --- |
| **Might contain = False** | Does not occur under standard assumptions | True: can skip origin query |
| **Might contain = True** | True: key was inserted | **False positive:** must verify at origin |

A Bloom filter **does not store values associated with keys** and cannot tell if a key still exists in the data source if the source mutates after building the filter. Deleting a key by clearing bits to 0 can erase evidence of other keys, causing false negatives; supporting deletion requires suitable structures such as a **counting Bloom filter** and proper update rules.

### 9.2. Memory, Hash Count, and False-Positive Rate

Suppose we want to store roughly n keys in m bits, each key using k hash positions. Under ideal hash distribution assumptions and standard approximations:

\[
p_{\mathrm{FP}}\approx
\left(1-e^{-kn/m}\right)^k.
\]

Holding m and n fixed, the near-optimal number of hash functions is:

\[
k_{\mathrm{opt}}\approx\frac{m}{n}\ln2.
\]

Given a target false-positive rate p, approximate bit capacity is:

\[
m\approx-\frac{n\ln p}{(\ln2)^2}.
\]

These formulas are **not absolute probability guarantees for every implementation or key set**. They model behavior under ideal hashing and item-count assumptions. If actual keys exceed planned n, the false-positive rate can rise.

### 9.3. Sizing Budget for a Concrete Case

With **100,000 keys** and target false-positive rate **1%** in the ideal model:

\[
\frac{m}{n}\approx
-\frac{\ln0.01}{(\ln2)^2}
\approx9.585\ \text{bits/key}.
\]

Thus roughly **958,506 bits** are needed, about **119,814 bytes ≈ 117 KiB**, excluding metadata and implementation overhead. The number of hash positions should be chosen near:

\[
k\approx9.585\ln2\approx6.64,
\]

so k = 7 is near optimal.

Compared to storing a hundred thousand full strings in a hash table, the filter can save substantial RAM. In exchange, it **does not provide a "definitely present" answer**; `True` cases still require checking the origin.

### 9.4. Simple Python Bloom Filter Illustration

The code below illustrates a bit array and k derived hashes. It is **not a production library** nor a proof of perfectly independent hashing; the probability formulas above must be tested against actual hash generation and real data.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items: int, false_positive_rate: float):
        if expected_items <= 0:
            raise ValueError("expected_items must be positive")
        if not 0.0 < false_positive_rate < 1.0:
            raise ValueError("false_positive_rate must be in (0, 1)")

        m_float = (
            -expected_items * math.log(false_positive_rate)
            / (math.log(2.0) ** 2)
        )
        self.m = max(1, math.ceil(m_float))
        self.k = max(1, round(self.m / expected_items * math.log(2.0)))
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, key: str):
        raw = key.encode("utf-8")
        for i in range(self.k):
            digest = hashlib.blake2b(
                i.to_bytes(4, "big") + raw, digest_size=8
            ).digest()
            yield int.from_bytes(digest, "big") % self.m

    def add(self, key: str) -> None:
        for pos in self._positions(key):
            self.bits[pos // 8] |= 1 << (pos % 8)

    def might_contain(self, key: str) -> bool:
        return all(
            (self.bits[pos // 8] & (1 << (pos % 8))) != 0
            for pos in self._positions(key)
        )


bloom = BloomFilter(expected_items=100_000, false_positive_rate=0.01)
for key in ("alice", "bob", "carol"):
    bloom.add(key)

assert bloom.might_contain("alice")
assert bloom.might_contain("bob")
assert bloom.might_contain("carol")
print(len(bloom.bits), bloom.k)
~~~

Do not write `assert not bloom.might_contain("not_inserted")` as an **algorithmic guarantee**, because an uninserted key may still return `True`. Likewise, `True` **cannot substitute for access-control checks**, authentication, transactions, or any decision requiring zero false positives.

### 9.5. A Bloom Filter's Value Lies in Negative Filtering

In storage systems, a Bloom filter pays off when most queries target keys **absent from the set**, because negative answers skip disk reads or remote calls. If nearly all queries hit existing keys, the filter saves little I/O while still costing CPU and memory. Even with a low false-positive rate, if downstream verification is very cheap, the benefit may not justify filter overhead.

To evaluate, measure **negative query ratio**, **actual false-positive rate**, **origin verification cost**, **hash time**, and **filter RAM**. Bloom filters exemplify memory–time–probability trade-offs, yet are not the default choice for every lookup problem.

## 10. Statistical Sampling: Reducing Processing Work with Quantified Error

### 10.1. Proportion Estimation Problem

Suppose a dataset has N records, each with a binary attribute \(x_i\in\{0,1\}\): 1 if a transaction belongs to the target type, 0 otherwise. The true proportion in the whole set is:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i.
\]

Computing the exact proportion by scanning all records takes \(O(N)\) additions and **\(O(1)\)** accumulator memory, yet requires **reading all data**. If we can draw **independent uniform random samples with replacement** from the set, we can use k samples to estimate:

\[
\widehat{\mu}=\frac{1}{k}\sum_{j=1}^{k}X_j,
\]

where \(X_j\) is the value of the j-th sampled record. When sampled properly under the model, \(\widehat{\mu}\) is an **unbiased** estimator of \(\mu\).

### 10.2. Hoeffding Probability Bound

For k independent, identically distributed variables in \([0,1]\), Hoeffding's inequality gives:

\[
\Pr\left(|\widehat{\mu}-\mu|\ge\varepsilon\right)
\le2e^{-2k\varepsilon^2}.
\]

To keep the probability of deviating by at least \(\varepsilon\) at most \(\delta\), choose:

\[
k\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
\]

For example, wanting absolute error **at most about 5 percentage points** with exceedance probability **at most 5%** in this model, pick \(\varepsilon=0.05\), \(\delta=0.05\):

\[
k\ge\frac{\ln40}{2(0.05)^2}
\approx737.78,
\]

so choose **k ≥ 738**. This is a **conservative bound** based on sampling assumptions; it does not directly depend on N under i.i.d. sampling with replacement, yet helps only when you can actually draw samples from the proper distribution.

### 10.3. Python Code Estimating from Random-Access Data

~~~python
import math
import random


def sample_binary_rate(
    labels: list[int], epsilon: float, delta: float,
    seed: int = 2026
) -> tuple[float, int]:
    if not labels or any(x not in (0, 1) for x in labels):
        raise ValueError("Require non-empty list of 0 and 1")
    if not (0.0 < epsilon < 1.0 and 0.0 < delta < 1.0):
        raise ValueError("epsilon and delta must be in (0, 1)")

    k = math.ceil(math.log(2.0 / delta) / (2.0 * epsilon ** 2))
    rng = random.Random(seed)
    selected_sum = 0

    for _ in range(k):
        index = rng.randrange(len(labels))  # Sample with replacement.
        selected_sum += labels[index]

    return selected_sum / k, k


example = [1, 0, 0, 1, 1, 0, 1, 0, 0, 0]
estimate, sample_count = sample_binary_rate(
    example, epsilon=0.05, delta=0.05
)
assert sample_count == 738
assert 0.0 <= estimate <= 1.0
~~~

In this function, `labels` is **already in memory supporting random access**. If an entire disk file must be read just to build `labels`, the \(O(N)\) data-reading cost **does not vanish**. The \(O(k)\) selection and processing benefit matters only when direct sampling is possible or per-record deep processing outweighs sample-access cost.

**A fixed seed enables reproducibility**, not making an estimate exact. Claiming "95%" in this model refers to error risk under sampling probability, **not a 95% probability that a single already-observed result is definitely accurate**.

### 10.4. Streaming and Reservoir Sampling

If a stream can only be read **once from start to finish**, reservoir sampling keeps a uniform sample of k elements without storing the entire stream. For k = 1, the algorithm is simple:

~~~python
import random


def reservoir_one(values, seed: int = 2026):
    rng = random.Random(seed)
    selected = None
    seen = 0

    for item in values:
        seen += 1
        if rng.randrange(seen) == 0:
            selected = item

    if seen == 0:
        raise ValueError("Stream must be non-empty")
    return selected
~~~

After reading n elements, **each input position has probability \(1/n\) of being selected**, assuming the RNG produces uniform choices as required. Inductive proof: the n-th new element is chosen with probability 1/n; each earlier element already had probability 1/(n−1) and is kept with probability (n−1)/n, yielding 1/n.

k-sample reservoir sampling uses \(O(k)\) **sample slots** yet still must **read all n elements**, taking \(O(n)\) scan time. It **reduces memory**, not necessarily I/O time. If k samples **without replacement** are needed, do not directly apply Hoeffding's formula for i.i.d. with-replacement samples while ignoring its assumptions; use probability bounds appropriate for sampling without replacement.

### 10.5. Cases Where Estimates Cannot Replace Exact Answers

A dashboard wanting to **estimate traffic share by country** can use sampling given labels and error tolerances. Yet computing **payment amounts**, **remaining ticket counts**, **account permissions**, or **transaction correctness** generally demands verified exact results.

Do not use slogans like "only 5% error" if that 5% could mean **5% of transactions recorded wrongly**. Statistical error on an aggregate metric and errors on individual business decisions have vastly different consequences.

## 11. Numerical Precision: Faster Is Not Necessarily Accurate Enough

### 11.1. Mathematical Real Numbers Differ from Machine Floating-Point

In mathematics, real numbers can have infinitely many digits. In many languages, standard `float` following **IEEE 754 binary64** has finite bits. Many decimal values like 0.1 have no finite binary representation and must be rounded.

~~~python
import math

print(0.1 + 0.2 == 0.3)    # False in standard Python float.
print(math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9))
~~~

This does not mean mathematical addition is wrong, rather that **machine representations and operations do not coincide completely with ideal reals**. Depending on calculation order, error can accumulate and affect decisions.

For instance, summation order can change float results:

~~~python
a = [1e16, 1.0, -1e16]
left_to_right = sum(a)
more_stable = math.fsum(a)

print(left_to_right)  # Typically 0.0 in Python float.
print(more_stable)    # 1.0.
~~~

`math.fsum` uses more accurate summation for floats, yet cannot recover information already rounded before passing into the function. Moreover, **higher-precision results** may need more CPU or operations than `sum`; measure differences rather than guessing from function names.

### 11.2. Rounding Error and Numerical Stability

Suppose we need to compute \(f(x)\). There are at least three sources of error:

1. **Input error:** sensors, manual entry, or prior steps were already imprecise.
2. **Representation/rounding error:** numbers stored in finite bits.
3. **Algorithmic error:** transformations amplify error or drop arithmetic detail.

A **numerically stable** algorithm limits error amplification across operations within problem conditions. Algorithm stability and **problem conditioning** are separate concepts: in ill-conditioned problems, a tiny input change causes a large output change, so even well-implemented algorithms must report confidence limits.

For example, subtracting two nearly equal numbers can lose many significant digits (*catastrophic cancellation*). When comparing numerical algorithms, "fast time" must be paired with metrics like **absolute/relative error, residuals**, and test suites containing hard inputs.

### 11.3. Precision Differs from Printed Digits

Printing `round(x, 2)` or displaying two decimal places **does not make intermediate arithmetic more accurate**. Formatting output is separate from choosing **number types**, **rounding rules**, and **computation methods**.

For currency, one can use integers of the smallest unit (e.g., VND or cents depending on currency) or decimal types with explicit rounding rules:

~~~python
from decimal import Decimal, ROUND_HALF_UP

price = Decimal("19.90")
tax_rate = Decimal("0.10")
tax = (price * tax_rate).quantize(
    Decimal("0.01"), rounding=ROUND_HALF_UP
)
total = price + tax

assert total == Decimal("21.89")
~~~

`Decimal("19.90")` parses the decimal string directly to avoid first passing an already-rounded float. This is only an **example of representation and rounding**, not a tax rule for every system; currencies, regulations, and business rules dictate specific rounding policies.

In problems requiring **unit-exact accuracy**, never switch to less accurate floats merely for speed if doing so violates the contract.

### 11.4. Reducing Bits to Save RAM and Bandwidth

A machine learning or signal-processing system may switch from storing `float32` to `float16`, `bfloat16`, or **quantized integers** to shrink size, raise throughput on supported hardware, and save memory bandwidth. However:

- **Numeric range**, **resolution**, and **representational capacity** change.
- An operation may be faster on one piece of hardware yet slower on another.
- Intermediate values and accumulators may need higher-precision types to avoid cumulative error.
- Output quality must be evaluated using appropriate metrics: error, model accuracy, recall, or domain criteria.

If a predictive model drops 0.2 percentage points in quality after quantization, ask **0.2 percentage points on which metric**, on which dataset, and whether it is worth the RAM and latency saved. You cannot compare model file sizes alone and declare a winner.

## 12. Data Compression: Size, CPU, and Quality

### 12.1. Lossless Compression

With **lossless compression** such as gzip or PNG in standard usage, decompressed data matches pre-compression data bit-for-bit at the format's level. Compression can reduce **storage** and **transferred bytes**, yet costs **CPU for compression/decompression** and may need buffer memory.

~~~python
import gzip

raw = ("Computer science — data, algorithms, systems. " * 500).encode(
    "utf-8"
)
packed = gzip.compress(raw, mtime=0)
restored = gzip.decompress(packed)
assert restored == raw

print("Raw bytes:", len(raw))
print("Compressed bytes:", len(packed))
~~~

Data with many repeated patterns compresses easily; already-compressed data or near-random ciphertext resists further compression. **No lossless compression algorithm can guarantee every input becomes shorter**, because there are not enough bit strings shorter than n bits to uniquely represent all \(2^n\) strings of length n.

If the link is slow, compression CPU cost can be smaller than transmission time saved. If CPU is overloaded or compression trims few bytes, enabling compression can raise latency.

### 12.2. Lossy Compression

For images, audio, and video, **lossy compression** discards some information to shrink size. The goal is not preserving every byte, rather meeting specified **perceptual or functional quality**.

| Data type | Example methods | Reduced cost | Quality risks |
| --- | --- | --- | --- |
| Photographs | JPEG, AVIF/HEIC in lossy configs | Storage and transmission size | Blurring, detail loss, artifacts |
| Audio | AAC, Opus in lossy modes | Bitrate | Loss of audio detail or distortion on hard passages |
| Video | H.264/AVC, AV1, HEVC in lossy configs | Bitrate and storage | Visual quality depends on bitrate and content |
| Sensor data | Quantization or downsampling | Bytes, bandwidth, processing | Missing signal peaks or timing skew |

An image a human viewer rates "still clear" may no longer suit **OCR, object detection, or scientific measurement**. **Required quality is a property of the application**, not a universal property of every image file.

### 12.3. A Pipeline Can Have Multiple Layers of Trade-offs

Suppose a camera app wants to send photos:

~~~mermaid
flowchart LR
    A["Original image"] --> B["Choose resolution"]
    B --> C["Choose codec and compression level"]
    C --> D["Transmit over network"]
    D --> E["Decompress and process"]
    E --> F["Evaluate target quality"]
~~~

Lowering resolution saves **RAM, CPU, and bandwidth**, yet discards information before compression. Picking a newer codec may cut bitrate yet increase decoding time or require device compatibility. Every step must be measured on the **complete pipeline**: do not optimize one stage in isolation and assume the whole improves.

**Resource safety note:** a tiny compressed file can expand into huge data upon decompression. For untrusted inputs, cap **decompressed size**, time, and memory to prevent *decompression bombs*.

## 13. System Cost Models: Memory, I/O, Caches, and Real Time

### 13.1. Key Existence Problem: Expected Benefit of a Bloom Filter

Let:

- \(q\) be the fraction of queries whose key **actually exists**.
- \(p\) be the Bloom filter false-positive rate for absent keys.
- \(t_f\) be the Bloom check time.
- \(t_d\) be the verification cost at the data origin.

If **every query previously had to hit the origin**, approximate time per query is \(t_d\). Using Bloom, only existing-key queries and false-positive absent queries read the origin. The fraction needing verification is:

\[
q+(1-q)p.
\]

Thus expected cost is modeled as:

\[
T_{\mathrm{with\ Bloom}}
\approx t_f+[q+(1-q)p]\,t_d.
\]

Expected benefit holds when:

\[
t_f < (1-q)(1-p)\,t_d.
\]

This is a **conditional assumption**: origin verification cost is treated as roughly uniform and the Bloom test has no side effects. When the absent-query fraction \(1-q\) is high and origin reads are expensive, the payoff rises. When data is tiny and cached, \(t_d\) is low, and the filter may not be worthwhile.

**Notably:** in this model, Bloom does not alter the final answer because positives **are still verified**. False positives only affect **extra work**, without necessarily lowering final output accuracy. Here we must distinguish **intermediate filter error** from **final system error**.

### 13.2. Database Indexes: Faster Reads, Costlier Writes

A B-tree, hash index, or similar structure helps selective queries avoid full table scans. However:

- Indexes need **storage space** and can occupy cache/RAM during use.
- **INSERT/UPDATE/DELETE** statements may have to update indexes as well, increasing I/O and write latency.
- As data and query mixes evolve, a once-useful index can lose value.
- SQL optimizers use **estimated statistics** to pick plans; estimating cardinality does not mean **returned SQL results are allowed to be approximate**.

Therefore, do not evaluate an index solely by its fastest `SELECT`. Measure the **full read/write mix**, data size, rebuild cost, and query stability under load.

### 13.3. Multi-Tier Memory and Caches

Modern computers have multiple tiers: **CPU registers and caches**, RAM, SSD/HDD, and remote storage. They differ dramatically in latency, bandwidth, capacity, and cost.

An \(O(n)\)-space algorithm with sequential access can outpace another \(O(n)\)-space structure with scattered pointer chases due to **cache locality**. Identical Big-O bounds **do not capture everything** about hardware performance.

When data exceeds RAM, an algorithm designed around **block reads/writes (external-memory model)** can beat an algorithm optimal in CPU operations that performs continual random disk reads.

### 13.4. Adding Memory Sometimes Hurts Time

Adding large caches, maps, or DP tables can:

- Lower cache hit rates across hardware cache tiers.
- Increase allocations and garbage-collection overhead.
- Trigger **paging/swap**, causing massive latency spikes.
- Increase lock/synchronization contention when multiple threads share access.
- Risk out-of-memory errors and OS process termination.

Thus "more RAM → faster" is a **conditional trend**, not a law. A small array processed sequentially can beat a large hash table despite performing more theoretical comparisons.

### 13.5. Mean Latency, P95, and Peak Load

Two systems with identical average latency can differ in **tail latency**. A cache makes most queries very fast yet occasionally reloads large data, spiking P99. In interactive apps, measure:

- P50, P95, P99, and max time within an appropriate measurement window.
- Throughput as concurrent users grow.
- Queues, retries, timeouts, and error rates.
- Peak RAM, GC, disk I/O, and network.

An approximate algorithm sometimes has better latency yet misses correctness; an exact algorithm may need load distribution or caching architecture to meet SLOs. **Architecture design must satisfy correctness and performance jointly**, not optimize one number alone.

## 14. Evaluating via Benchmarks and Quality Tests

### 14.1. Proof, Benchmarking, and Error Measurement Are Three Separate Tasks

Reliable results keep three things separate:

1. **Proof/specification:** which properties does the algorithm uphold and under what assumptions?
2. **Benchmark:** what time and resources are observed in a defined environment?
3. **Quality evaluation:** for approximate algorithms, how close are results to ground truth across which inputs?

Never use the speed of a program **producing wrong answers** as evidence that it beats an exact version. Nor take a benchmark passing ten samples and claim a probabilistic guarantee across all inputs.

### 14.2. Designing Representative Datasets

A minimal performance report should state:

| Factor | What to state | Example |
| --- | --- | --- |
| Size n | Unit and range of n | Element count, bytes, distinct keys |
| Op counts Q/U | Query and update frequency | 10,000 lookups, 100 updates |
| Input distribution | Random, structured, adversarial | 90% negative queries, duplicate keys |
| Preprocessing | Is index-build time included? | Building `set`, warming cache, library init |
| Environment | Runtime, CPU, RAM, OS | Python version, available RAM |
| Load conditions | Single-threaded or multi-threaded, I/O? | Idle vs. loaded machine |
| Trials | Warm-up, repetitions, percentiles? | Median across multiple runs |
| Quality | Exactness or error criteria | Compare against oracle, precision/recall |
| Error states | Timeout, OOM, invalid data | Never turn errors into zero values |

For membership problems, measure **present keys**, **absent keys**, **duplicate keys**, and **varying key lengths**. For Bloom filters, distinguish **requested** false-positive rate from the rate **measured on a representative negative query set**.

### 14.3. Python Timing Benchmark Example

Measure scanning separately from using an already-built index:

~~~python
from statistics import median
from time import perf_counter


def median_runtime(operation, repetitions: int = 9) -> float:
    if repetitions <= 0:
        raise ValueError("repetitions must be positive")

    operation()  # Warm-up; excluded from reported time.
    times = []
    for _ in range(repetitions):
        start = perf_counter()
        operation()
        times.append(perf_counter() - start)
    return median(times)


for n in (100, 1_000, 10_000):
    ids = [f"id-{i}" for i in range(n)]
    query = "id-not-present"

    build_time = median_runtime(lambda: set(ids))
    index = set(ids)

    scan_time = median_runtime(lambda: contains_scan(ids, query))
    index_time = median_runtime(lambda: query in index)

    assert contains_scan(ids, query) == (query in index)
    print(n, build_time, scan_time, index_time)
~~~

This code **proposes an experiment**, not fixed results. It times several operations, yet for ultra-fast operations like `query in index`, timer error and call overhead can exceed actual execution time. For finer measurements, loop many operations inside one run, use dedicated benchmarking tools, and run independent trials.

To compare **total cost for Q queries**, add index build time weighted by how often the index is actually rebuilt; comparing only `scan_time` vs. `index_time` biases in favor of the preprocessed strategy.

### 14.4. Measuring Memory: Do Not Equate Object Size with Peak RAM

In Python, `sys.getsizeof(x)` generally gives the **shallow size** of an object, excluding referenced subobjects. `tracemalloc` tracks **instrumented allocations within the Python runtime**, yet should not be equated with **process RSS** or total native, GPU, and external library memory.

For memory, define:

- Process **peak RSS** or incremental memory allocated during one operation?
- Is input already in RAM or must loading cost be included?
- Are shared caches, disk buffers, and intermediate structures included?
- Is memory freed after processing?

If an algorithm saves 100 MiB analytically yet creates another copy at the API boundary, actual total RAM may not drop accordingly. **Measure at the system boundary being optimized** to assess real impact.

### 14.5. Measuring Accuracy Properly

For an approximate algorithm, prepare:

1. **Reliable reference answers** on the test suite; possibly an exact algorithm on small inputs or verified datasets.
2. **Appropriate metrics**: absolute error, relative error, RMSE, recall@k, approximation ratio, false-positive rate...
3. **Test case distribution**: normal, rare, adversarial inputs, and edge cases.
4. **Uncertainty intervals** when results or algorithms involve randomness; do not report a single number from one seed.
5. **Inviolable constraints**: validity, consistency, never skipping authorization, never corrupting transactions.

If a Bloom filter yields a **false positive** on an uninserted key, that is **intended design behavior**. If it yields a **false negative** on an inserted key in a normal insert-only model, that signals a broken invariant or implementation bug. Two different test types cannot be collapsed into "99% accuracy" while ignoring error direction.

### 14.6. Growth-Rate Analysis and Benchmark Limits

Suppose runtimes at n and 2n measure t and 2t. That **suggests** near-linear behavior over that range, yet does not prove \(T(n)\in O(n)\). Caches, GC, key lengths, and input distributions can mask long-run growth rates.

Combine **mathematical step analysis** with **runtime vs. n plots**, **variance across trials**, and **memory limits**. Avoid overly short runs, background resource contention, or tests containing only easy cases.

## 15. Error Budgets and Pipeline Risks

### 15.1. Errors Can Propagate Across Steps

Suppose a pipeline has stages: **read data → process → store → aggregate → display**. Rounding, sampling, and lossy compression can introduce different kinds of error. You cannot simply declare "system-wide error ≤ 1%" without stating **which quantity the error applies to** and **how stages interact**.

For adding approximate quantities:

\[
\widehat{x}=\widehat{x}_1+\widehat{x}_2,\qquad
x=x_1+x_2,
\]

if \(|\widehat{x}_1-x_1|\le\varepsilon_1\) and \(|\widehat{x}_2-x_2|\le\varepsilon_2\), the triangle inequality gives:

\[
|\widehat{x}-x|\le\varepsilon_1+\varepsilon_2.
\]

Here absolute errors add **because the operation is addition**. For multiplication, division, nonlinear transforms, or input-sensitive models, you cannot add errors with the same formula without numerical analysis.

### 15.2. Combining Multiple Failure Probabilities

Suppose step A has failure event \(E_A\) with probability at most \(\delta_A\), and step B has failure event \(E_B\) at most \(\delta_B\). Even if the two events are **not independent**, the **union bound** still gives:

\[
\Pr(E_A\cup E_B)
\le\Pr(E_A)+\Pr(E_B)
\le\delta_A+\delta_B.
\]

Thus with a 1% total failure budget, you can allocate smaller budgets to each step and prove the combined bound appropriately. Still, distinguish **probabilistic error** from **safety-constraint violations**: in operations with unacceptable consequences, never assign a positive violation rate if requirements forbid any errors.

### 15.3. Data Freshness Is Another Dimension of Quality

A cache returning data exact **five minutes ago** may be valid for hourly trend forecasts yet wrong for showing **seats remaining at checkout**. The error lies not in arithmetic or statistical models, rather in **data timestamp**.

System contracts should define **freshness**, e.g., "summary no older than 60 seconds" if business rules allow, plus fallback when fresh data is unavailable. In distributed systems, speed and consistency face additional constraints from network latency and link failures.

### 15.4. Distinguish Processing Errors from Source Errors

If input data is missing or corrupted, an algorithm computing **exact results on the received bytes** still yields wrong real-world answers. Quality therefore also depends on:

- Data collection and cleaning rules.
- Representation formats and encodings.
- Handling missing values, outliers, and duplicate records.
- Keeping source and caches consistently updated.
- Post-processing reconciliation/auditing where needed.

Do not call a system "exact" merely because its arithmetic has zero error, if **source data violates preconditions**.

## 16. Four Real-World Trade-off Scenarios

### 16.1. Product Search on a Commerce Service

**Requirement:** user types keywords, system returns relevant products with low latency.

Options:

- **Scan the full catalog** computing relevance: easy baseline to build and verify, yet time in product count can be high.
- **Inverted index** and index structures: trade disk/RAM, preprocessing, and update cost for faster lookup; still yields exact results under a defined query semantics.
- **Approximate nearest-neighbor search (ANN)** over vector embeddings: lowers time or memory for finding nearby candidates, yet may **miss true neighbors**. Measure **recall@k** against exact vector search rather than saying "95% accuracy" loosely without defining k and distance.

If a machine-learning ranker follows ANN candidate retrieval, final output also depends on **embedding quality, candidate recall, and ranking model**. An ANN algorithm with high recall does not guarantee good search results if product relevance diverges from vector distance.

### 16.2. System Monitoring Dashboard

**Requirement:** display error rates, user counts, and latencies in near real time.

- Counting **total requests** via integer counters can be exact within one process, yet across multiple processes needs a **consistent aggregation** mechanism.
- Estimating **distinct users** can use sketches to save RAM; results should report error bounds.
- Estimating **latency percentiles** can use histograms or quantile sketches; quality depends on bucketing/algorithm config.
- Event sampling reduces write/read load yet must avoid **sample bias**, such as sampling only successful requests.

An observability dashboard can permit estimates; a **billing report** charging per transaction usually cannot inherit the same approximation. Separate **approximate analytics pipelines** from **exact transactional data sources**.

### 16.3. Low-RAM Device and Weak Network

**Requirement:** an app on a small device must respond fast enough, store data, and stay within battery/RAM limits.

Options:

- Streaming chunk by chunk instead of loading entire files into RAM.
- Choosing compact data representations, reducing object overhead and copies.
- Caching hot items if memory permits; setting bounds and evicting as needed.
- Compressing transmitted data if network time saved exceeds compression CPU/energy cost.
- Model quantization if output quality still meets thresholds tested on the target device.

Measure **full-pipeline latency, peak RAM, transferred bytes, and thermal/energy usage** if required, rather than pure CPU time alone. A codec cutting size by 30% that spikes decoding time excessively may be **unsuitable** on weak hardware.

### 16.4. Payment Systems: Things That Must Not Be Traded Away

For balances, transaction permissions, and payment histories, hard constraints typically include:

- Monetary amounts must be represented and rounded strictly by policy.
- Transactions must never be **double-recorded** on retries.
- Transactions must never be accepted before authorization is checked.
- Balance updates must satisfy **atomicity and consistency** constraints.

You can speed things up with **indexes**, **batching**, **transaction management**, **data structures**, and **load distribution** while preserving correctness. Never replace balance checks with a false-positive structure like a Bloom filter, or use approximate floats contrary to policy. If the system has a reporting dashboard, that part may be permitted to approximate **separately** from the actual ledger.

## 17. Practical Exercises and Guided Answers

### Exercise 1 — Finding the Break-Even Point of an Index

**Prompt:** Measured in the same environment, illustrative numbers are:

- Building an index takes 15 ms.
- One list scan for an ID takes 2 ms.
- One lookup on the built index takes 0.01 ms.
- The index requires 40 MiB extra RAM.

For Q queries on **unchanging data**, what is the minimum integer query count for total indexed time to be **less than** scanning?

**Guided solution:**

\[
T_{\mathrm{scan}}=2Q,\qquad
T_{\mathrm{index}}=15+0.01Q.
\]

Require \(15+0.01Q<2Q\), i.e., \(Q>15/1.99\approx7.54\). Since Q is an integer, **Q ≥ 8**. However, if the environment only has 20 MiB free RAM, indexing is **outside the feasible region** even though it is faster overall. If data changes between queries, update and consistency costs must be added.

### Exercise 2 — Compressing a DP Table from 2D to 1D

**Prompt:** 0/1 knapsack has a single item of weight 2, value 3, capacity W = 4. Compute the optimal value and explain why iterating c upward in a 1D array can be wrong.

**Answer:** optimum is **3**, since each item can be picked at most once. Updating `dp[2]=3` then `dp[4]=dp[2]+3=6` in the same pass uses the item twice. Iterate c **downward**, so `dp[c-w]` still holds the state before adding the current item.

**Extension:** if the problem allows unlimited copies of each item type, ascending order fits a different recurrence. Prove invariants for the exact **problem variant** rather than porting code mechanically.

### Exercise 3 — Sizing a Bloom Filter

**Prompt:** Expected n = 100,000 keys; false-positive rate p = 1%. Under the ideal model, how many bits per key, how many KiB, and roughly how many hash functions are needed?

**Guided solution:** use \(m/n\approx-\ln p/(\ln2)^2\approx9.585\) bits/key; total roughly **958,506 bits**, equivalent to **117 KiB** before overhead. \(k\approx(m/n)\ln2\approx6.64\), pick **k = 7** near optimal.

**Question:** if actual keys double while m,k stay fixed, is the false-positive rate still guaranteed around 1%? **No**; the probability of bits already being set rises, requiring re-analysis and possibly rebuilding the filter.

### Exercise 4 — Distinguishing "Definite Negative" from "Positive Needing Verification"

**Prompt:** A service puts a Bloom filter in front of a database. Design a procedure answering membership queries **exactly**, despite Bloom false positives.

**Hint:**

~~~text
if bloom.might_contain(key) == False:
    return False   # Definitely absent, if filter is properly synced.
else:
    return query_database_exactly(key)
~~~

Crucial condition: the filter must reflect **every relevant key**, never missing insertions/deletions or timestamp changes. If the Bloom filter is a stale snapshot missing new keys, the negative branch is no longer certain. This trades speed against **data freshness** guarantees.

### Exercise 5 — Expected Cost of Bloom

**Prompt:** 20% of queries actually contain the key (q = 0.2); Bloom false-positive rate p = 0.01; Bloom check takes \(t_f=0.1\) ms; exact origin lookup takes \(t_d=5\) ms. Under section 13's model, what is the approximate expected time?

**Solution:**

\[
T_{\mathrm{Bloom}}
\approx0.1+[0.2+0.8(0.01)]\,5
=0.1+0.208(5)
=1.14\ \text{ms}.
\]

Without Bloom: ~**5 ms**. In this model, the filter pays off because most queries are negative and origin reads are costly. This is only an **assumed calculation**, not a substitute for real latency benchmarks and filter update costs.

### Exercise 6 — Sample Count Needed for Probabilistic Bounds

**Prompt:** Estimate a binary rate using i.i.d. sampling with replacement. Wanting \(\varepsilon=0.02\) and \(\delta=0.01\), how many samples are needed at minimum using the Hoeffding bound?

**Guided solution:**

\[
k\ge\frac{\ln(2/0.01)}{2(0.02)^2}
=\frac{\ln200}{0.0008}
\approx6622.90.
\]

Since k is integer, choose **k ≥ 6623**. Explain why tightening the error threshold from 0.05 to 0.02 raises sample count sharply as \(1/\varepsilon^2\), even with \(\delta\) unchanged.

### Exercise 7 — Choosing a Suitable Error Metric

**Prompt:** One algorithm estimates record count as 1,001 when true value is 1,000; another outputs 2 when true value is 1. Compute absolute and relative errors.

**Answer:** first case has absolute error 1, relative 0.1%. Second case also has absolute error 1 yet relative 100%. Looking solely at absolute error can miss error severity, especially near 0. When true targets can be 0, define a separate evaluation rule.

### Exercise 8 — Identifying Dominated Options

**Prompt:** Three implementations share the same specification and are measured on the same workload:

| Option | Latency | Extra RAM | Output |
| --- | ---: | ---: | --- |
| A | 10 ms | 30 MiB | Exact |
| B | 7 ms | 20 MiB | Exact |
| C | 3 ms | 50 MiB | Approximate, may err |

Which option is dominated? If exact results and RAM ≤ 25 MiB are required, what should be chosen?

**Hint:** B **dominates A** because it is faster and uses less RAM with the same exactness. C is fastest yet fails the exactness requirement. Under the stated constraints, **B** is the feasible choice among the three. If quality rules allow approximation and higher RAM is available, evaluate C by **error metrics** before deciding.

### Exercise 9 — TTL Cache and Business Correctness

**Prompt:** A system caches available seat counts for 60 seconds; cache shows 2 seats left, yet two buyers just bought them all. Should that cached value be used to **confirm another ticket sale**?

**Hint:** no. Stale data may be acceptable for **displaying an estimated status**, yet purchasing must check and update true counts in an appropriate transaction. If displaying "may have seats left", explicitly indicate status is unguaranteed until confirmation.

### Exercise 10 — Designing a Reproducible Experiment

**Prompt:** Wanting to choose between linear scan, hash table, and Bloom filter in front of a database, draft a benchmark plan.

**Hint:** record n, distinct keys, present/absent query ratio, update rate, RAM size, static vs. dynamic data, index/filter build time, P50/P95/P99, origin query cost, and false-positive count. Only use Bloom as a **pre-filter** verifying positives if the contract demands exact answers. Scale n, vary negative query ratios, and test adversarial inputs rather than measuring only the dataset most favorable to one option.

## 18. Pitfalls to Avoid and Selection Checklist

### 18.1. Common Misconceptions

| Misconception | More accurate statement |
| --- | --- |
| "An \(O(1)\) algorithm is definitely faster than \(O(n)\) for all n." | Constants, preprocessing, caches, and environment can make \(O(n)\) faster for small n. |
| "Using more RAM always speeds programs up." | Excessive RAM can increase cache misses, GC, paging, and resource contention. |
| "Streaming means approximating." | Sums and many quantities can be computed **exactly** with tiny memory. |
| "Collapsing one dimension of a DP table makes results approximate." | **Strict exactness** can be kept if dependencies and update order are preserved. |
| "Bloom filter saying yes means definitely present." | Positive means **possibly present**; only negative is definitely absent in insert-only synced models. |
| "1% Bloom false positive means 1% of inserted keys are reported missing." | False positive means **absent keys reported present**, distinct from false negative. |
| "95% confidence means a single run is certified within error." | Probabilistic guarantee applies to the sampling model across random runs, not absolute verification of one run. |
| "Proved near-optimal solutions and heuristics are the same." | Heuristics do not automatically have worst-case approximation bounds. |
| "A 1% error is acceptable in every domain." | Acceptable error and consequences depend on the quantity, transaction, and policy. |
| "Floats are always accurate enough for money because they have many digits." | Representation and rounding policies must satisfy the contract. |
| "Compressed data is smaller so the system is definitely faster." | Must add compression/decompression time, CPU, RAM, and quality impact. |
| "Stale cache results are normal algorithmic error." | Distinguish **data freshness** from statistical/numerical error and consistency requirements. |
| "One benchmark suffices to confirm Big-O." | Big-O is a growth-bound argument; measurements carry noise and machine/data scope limits. |
| "Just optimize time, worry about the rest later." | RAM, correctness, errors, I/O, cost, and scalability can all be hard constraints. |

### 18.2. Decision-Making Checklist

Before introducing a new method into a program, answer in order:

1. **Specification:** what are valid inputs and required output guarantees? Must outputs be exact or may they be estimated?
2. **Metrics:** total time, P95/P99, throughput, peak RAM, bytes transferred, or energy? By what formula is error defined?
3. **Input and load:** what is n, how many queries/updates occur, does data change, and what freshness is needed?
4. **Lifecycle cost:** included preprocessing, index building, cache maintenance, errors, and recovery?
5. **Feasible candidates:** which options meet **every hard constraint**, not just nice benchmark numbers?
6. **Correctness evidence:** are there proofs, checks against exact solutions, or independent validation of key assumptions?
7. **Error assessment:** for probabilistic methods, are the model, \(\varepsilon,\delta\) thresholds, test suites, and fallback paths specified?
8. **Measurements:** measured across multiple n, data shapes, worst cases, cold/warm caches, and under load?
9. **Operations:** are there RAM/CPU budgets, timeouts, timeout/OOM handling, quality monitoring, and rollback mechanisms?

When options do not dominate one another, choose based on **prioritized constraints**, with no universal formula saying "10 MiB RAM must always trade for 5 ms" or "1% lower accuracy is always worth it". A trade-off valid for statistical analytics may be forbidden in authorization or payments.

### 18.3. Lesson Conclusion

**Time, space, and accuracy** are three crucial yet interdependent dimensions. Indexing or caching typically spends extra storage to save repeated work; altering DP state sometimes cuts memory **without losing exactness**; Bloom filters and sampling trim resources when **the exact specified error type is acceptable**; compression and finite arithmetic require quality and stability analysis.

Every good choice starts from **correctness**, then establishes **resource limits**, finds **non-dominated** options, and measures on **realistic data, query volumes, and operating environments**. If approximation is needed, state the **error metric, assumptions, and probabilistic guarantees**; if strict exactness is required, optimize via algorithms, data structures, memory layout, and architecture rather than silently corrupting results.

That mindset connects cost analysis with **logic and program correctness**, **information representation**, **algorithms and data structures**, and explains practical decisions in **operating systems, networks, databases, and data-processing services**. The goal is not finding a single "best" algorithm for every scenario, rather finding a **solution that satisfies requirements and fits within the specific budget**.
