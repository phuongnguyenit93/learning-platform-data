# Choosing a Strategy Based on Problem Structure and Input Constraints

A problem can often be solved by multiple algorithms, yet **not every solution is correct or suitable for the data and runtime environment**. For example, to find two numbers summing to a given target, we can check every pair, use a hash map, or sort and use two pointers. To schedule as many non-overlapping meetings as possible, greedy by earliest finish time is optimal; yet changing the objective to maximizing **total value** breaks that greedy guarantee.

Algorithm design is not memorizing technique names. It is a process of **reading the specification → identifying problem structure → verifying assumptions → choosing a strategy → proving correctness → evaluating resources → testing**.

This lesson belongs to the **Algorithm Design** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, connecting computational thinking, logic, data representation, data structures, and complexity with real programs, operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, readers can:

1. Decompose a problem requirement into **inputs, outputs, feasibility conditions, optimization goals, and resource limits**.
2. Spot structural clues suggesting **brute force, greedy, dynamic programming, divide and conquer, binary search, two pointers, sliding window, hash maps**, or graph algorithms.
3. Explain why a greedy choice succeeds in one problem yet fails in another.
4. Identify DP states and transitions, along with time and memory costs.
5. Verify mandatory assumptions such as sortedness, non-negative elements, non-negative edge weights, or acyclicity.
6. Select algorithms based on scale and actual workload, including query and update counts.
7. Write correctness arguments using invariants, induction, exchange arguments, or counterexamples.
8. Design tests and benchmarks to evaluate a choice in real systems.

## 2. Specify the Exact Problem Before Picking a Technique

A request like “find a pair summing to S” leaves many details unspecified:

- **Two elements at distinct indices**, or can one element be used twice?
- Return **one pair**, **all pairs**, or the **count of pairs**?
- Can values be negative or duplicated?
- Is the array already sorted? Can its original order be modified?
- Should we return values or element indices?
- How many elements are in the input, and how many queries S arrive?
- What limits apply to RAM, latency, and data loading cost?

An algorithm that correctly finds **one pair of distinct indices** does not automatically satisfy **counting all pairs with possible duplicate values**.

### 2.1. Sample Specification

> **Input:** Array A of n integers, possibly negative or duplicated; integer target S.  
> **Output:** An index pair \((i,j)\) with \(0\le i<j<n\) and \(A[i]+A[j]=S\), or an explicit not-found result.  
> **Constraints:** Do not mutate A; only one pair needed; never reuse the same index twice.  
> **Limits:** n can be large; consider auxiliary memory.  
> **Correctness criterion:** Returned pair must be valid; if reporting none, no valid pair exists.

This specification suffices to compare common strategies. If the requirement changes to “return all pairs,” **output generation** alone can cost \(\Theta(n^2)\) when many valid pairs exist, regardless of how fast a single pair can be detected.

### 2.2. Structure and Constraints Are Two Different Sets of Facts

**Problem structure** determines whether a transformation is safe: monotonic order, overlapping subproblems, exchangeable local choices, unweighted graphs, or bounded value domains.

**Execution constraints** determine whether a solution can actually run: n, edge count E, capacity W, query count q, available RAM, latency budget, I/O cost, and update patterns.

For instance, binary search works on sorted arrays, yet sorting in O(n log n) just for a single lookup rarely beats an O(n) linear scan. If millions of lookups hit the same static array, upfront sorting pays off handsomely.

## 3. Evaluating Scale and Complexity

Never assume one letter n describes every cost. You may need:

| Variable | Typical Meaning |
| --- | --- |
| **n** | Array length or number of tasks |
| **V, E** | Graph vertices and edges |
| **W** | Integer capacity in knapsack |
| **K** | Distinct key count or key domain size |
| **q** | Query count |
| **d** | Nesting or tree depth |
| **m** | Intermediate output or target set size |

### 3.1. Growth Orders

| Complexity | Intuitive Meaning | Example |
| --- | --- | --- |
| O(1) | Cost bounded as input grows | Array lookup by valid index |
| O(log n) | Shrinks search space by a factor each step | Binary search |
| O(n) | Inspects every element roughly once | Finding maximum element |
| O(n log n) | Balanced splitting/merging or comparison sorting | Merge sort |
| O(n²) | Checks many pairs of elements | Brute-force two-sum |
| O(n³) | Checks triples or 3D table updates | Some matrix / all-pairs graph algorithms |
| O(2ⁿ) | Inspects all subsets | Brute-force include/skip over n items |
| O(n!) | Inspects all permutations | Trying every task ordering |

When n grows from 1,000 to 100,000, n² operations grow roughly **10,000×**, whereas O(n log n) grows far more gently. Still, Big-O captures asymptotic scaling only: it **does not directly tell milliseconds**, nor reflect memory access patterns, allocations, disk, or network overhead.

### 3.2. Time Alone Is Not Enough: Check Memory

A hash map storing n keys typically takes O(n) memory. A 2D DP table of size n × W takes O(nW) memory. Deep recursion consumes stack frames. A stream processor cannot hold an unbounded stream in RAM.

If a strategy is right yet exceeds memory, compress state, stream data, spill to disk, or change strategies. **Feasibility is part of design**, not an afterthought.

## 4. Strategy Selection Map

| Strategy | Clues / Indicators | Key Benefit | Question to Answer |
| --- | --- | --- | --- |
| **Brute force** | Small domain; reference oracle needed | Simple, easy to verify | Can it cover all candidates within budget? |
| **Greedy** | Safe local choice and matching optimal structure | Fast, minimal state | Is there a proof local choices reach global optimum? |
| **Divide and conquer** | Splits into subproblems that combine cleanly | Exploits recursive structure | Are parts balanced, and how costly is combining? |
| **Dynamic programming** | Overlapping subproblems; compact states | Avoids recomputation, finds optima | Are states and transitions complete? |
| **Binary search** | Sorted data or monotonic feasibility | Shrinks search space rapidly | Does monotonicity genuinely hold? |
| **Two pointers** | Ordered sequence allows ruling out candidates | Single pass after preprocessing | Why does shifting pointers never miss answers? |
| **Sliding window** | Contiguous segment with incremental state updates | Avoids recomputing segment totals | Do expand/shrink rules stay valid? |
| **Prefix sums** | Many range-sum queries on static data | O(1) per query after setup | Are there interleaved updates or indexing traps? |
| **Hash map** | Membership, frequencies, key-value lookup | O(1) average per operation | RAM budget, collisions, hash cost? |
| **Graphs** | Vertices–edges, paths, dependencies | Exploits connectivity and structure | Directed, weighted, cycles, negative weights? |

**There is no “universally best” strategy.** One problem often combines techniques, such as sorting + binary search + DP, or hash map + heap + time window.

## 5. Brute Force: Starting Point and Verification Tool

For two-sum, a simple solution checks every pair of indices:

~~~python
def two_sum_brute_force(a, target):
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            if a[i] + a[j] == target:
                return (i, j)
    return None

print(two_sum_brute_force([4, 1, 7, 2], 9))  # (2, 3)
~~~

Worst-case pairs examined:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

Time is O(n²), auxiliary memory O(1). This fits well when n is small, when easily provable code is prized, or as a **reference oracle** verifying faster algorithms on small random tests.

An algorithm with worse Big-O can still run faster on small data due to tiny constants. Never ignore **actual input scale**.

## 6. Greedy: Picking the Current Best Requires Proof

**Greedy** builds a solution incrementally by picking the locally best option under some criterion without revisiting earlier picks.

Greedy succeeds when an optimal solution exists containing the first greedy choice and the remaining subproblem keeps the matching structure. That property must be **proved**, never guessed because a local rule “sounds reasonable.”

### 6.1. Example: Maximum Non-Overlapping Intervals

Given tasks \([start,end)\): inclusive start, exclusive end. Two tasks are compatible if the later starts no earlier than the earlier ends.

| ID | Start | End |
| --- | ---: | ---: |
| A | 1 | 3 |
| B | 2 | 5 |
| C | 3 | 4 |
| D | 4 | 7 |
| E | 5 | 6 |
| F | 6 | 8 |

Goal: pick **as many tasks as possible**, all valued equally.

The sound strategy **picks the task finishing earliest**, then repeats among remaining tasks starting at or after the last finish time.

~~~python
def chon_lich_khong_trung(cong_viec):
    # Each item is (id, start, end).
    for ma, bat_dau, ket_thuc in cong_viec:
        if bat_dau >= ket_thuc:
            raise ValueError(f"Invalid interval: {ma}")

    da_sap = sorted(cong_viec, key=lambda x: (x[2], x[1], x[0]))
    ket_qua = []
    ket_thuc_gan_nhat = None

    for ma, bat_dau, ket_thuc in da_sap:
        if ket_thuc_gan_nhat is None or bat_dau >= ket_thuc_gan_nhat:
            ket_qua.append((ma, bat_dau, ket_thuc))
            ket_thuc_gan_nhat = ket_thuc

    return ket_qua


lich = [
    ("A", 1, 3), ("B", 2, 5), ("C", 3, 4),
    ("D", 4, 7), ("E", 5, 6), ("F", 6, 8),
]
print([x[0] for x in chon_lich_khong_trung(lich)])
# ['A', 'C', 'E', 'F']
~~~

### 6.2. Exchange Argument Proof

Let a finish earliest. In any non-empty optimal schedule, let b be its first task.

1. Since a finishes no later than b, replacing b with a creates no conflicts with tasks after b.
2. Hence an optimal schedule exists **starting with a**.
3. After picking a, the remainder is an identical subproblem over tasks starting at or after a's finish time.
4. Repeat inductively for the remainder.

That proves greedy maximizes **task count**, rather than being an ad-hoc trick.

Sorting takes O(n log n), scanning takes O(n). Auxiliary space covers the sorted copy and output, up to O(n).

### 6.3. Changing the Objective Can Break Greedy

If meetings have **different values**, the goal becomes maximizing total value of compatible meetings. One long meeting worth 100 can beat two short meetings worth 1 each.

Earliest-finish greedy carries **no optimality guarantee** for the weighted variant. Instead use **weighted interval scheduling** via DP with sorting and compatibility lookup.

## 7. Counterexample: Greedy Coin Change

Problem: given denominations \(\{1,3,4\}\) with unlimited supply, make total **6** using the **fewest coins**.

Greedy “always pick the largest coin not exceeding the remainder” gives:

~~~text
Left 6 -> take 4 -> left 2
Left 2 -> take 1 -> left 1
Left 1 -> take 1 -> left 0
Result: 4 + 1 + 1 = 6, using 3 coins.
~~~

Yet \(3+3=6\) uses only **2 coins**. Hence that greedy rule **fails on general coin systems**.

This does not mean greedy is always wrong. It shows you must verify **coin systems and assumptions**, proving optimality whenever exact answers are required.

### 7.1. Dynamic Programming for Coin Change

Let \(dp[x]\) be the fewest coins making sum x, or infinity if impossible.

\[
dp[0]=0,
\]

\[
dp[x]=1+\min_{\substack{c\in D\\c\le x}}dp[x-c].
\]

Every plan summing to x uses some last coin c. If the prefix for x−c were suboptimal, replacing it would yield a better solution for x, contradicting optimality.

~~~python
def min_coins(coins, amount):
    if type(amount) is not int or amount < 0:
        raise ValueError("amount must be a non-negative integer")
    if not coins or any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("coins must consist of positive integers")

    inf = amount + 1
    dp = [inf] * (amount + 1)
    dp[0] = 0

    for x in range(1, amount + 1):
        for c in coins:
            if c <= x and dp[x - c] != inf:
                dp[x] = min(dp[x], dp[x - c] + 1)

    return None if dp[amount] == inf else dp[amount]


print(min_coins([1, 3, 4], 6))  # 2
print(min_coins([4, 6], 7))     # None
~~~

**amount + 1** is a safe sentinel: with positive integer coins, any way to make amount uses at most amount coins because each coin adds at least one unit.

Complexity: **O(amount × coin_count)** time, **O(amount)** memory.

**Warning:** This complexity is **pseudo-polynomial**. If amount is \(10^{12}\), building over a trillion states overflows ordinary RAM even though amount's binary representation is tiny.

## 8. Dynamic Programming: Pick When Subproblems Overlap

**Dynamic programming (DP)** works well when you have:

1. **Optimal substructure:** optimal solutions build from optimal solutions to smaller states.
2. **Overlapping subproblems:** multiple branches reach the same state.
3. **Sufficient state information:** captures every factor affecting future choices.
4. **Valid computation order:** dependencies are ready before computing dependent states.

DP runs via **memoization** (cached recursion) or **tabulation** (ordered table filling).

### 8.1. Example: 0/1 Knapsack

Given n items; item i has weight \(w_i>0\) and value \(v_i\); integer capacity W; **each item at most once**. Maximize total value without exceeding weight W.

Let \(dp[i][c]\) be the maximum value using the first i items within capacity c:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c],&w_i>c,\\
\max(dp[i-1][c],\,dp[i-1][c-w_i]+v_i),&w_i\le c.
\end{cases}
\]

Each item has two choices: **skip** or **take**. Crucially, both branches read from i−1 items, preventing multiple uses of the current item.

### 8.2. Compressing to a 1D Array

~~~python
def knapsack_01(items, capacity):
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity must be a non-negative integer")

    dp = [0] * (capacity + 1)

    for weight, value in items:
        if type(weight) is not int or weight <= 0:
            raise ValueError("weight must be a positive integer")

        # Iterate downward so each item is used at most once.
        for cap in range(capacity, weight - 1, -1):
            dp[cap] = max(dp[cap], dp[cap - weight] + value)

    return dp[capacity]


print(knapsack_01([(2, 3), (3, 4), (4, 5)], 5))
# 7: choose items of weight 2 and 3.
~~~

Iterating capacity **upward** lets a state just updated with the current item feed larger capacities, causing **item reuse**. That violates the 0/1 rule.

Cost of this version is **O(nW)** time and **O(W)** memory. Space compression preserves correctness thanks to the chosen update order.

### 8.3. Under-Specified State Is an Algorithm Bug

Storing only “which item index” while dropping “remaining capacity” fails to distinguish states at the same i that have different remaining capacities. A state must hold **all information governing future choices**, not just a convenient loop counter.

If W is huge, O(nW) DP becomes infeasible. Consider value-indexed DP if values are small, meet-in-the-middle for moderate n, or a guaranteed approximation if acceptable. Choice depends on **concrete bounds**, with no single recipe fitting all knapsack variants.

## 9. Divide and Conquer: Split into Smaller Parts Then Combine

**Divide and conquer** typically involves three steps:

1. Split the problem into subproblems.
2. Solve the subproblems.
3. Combine results into the global solution.

For example, **merge sort** splits a sequence in two, sorts each half, and merges in O(n). Recurrence:

\[
T(n)=2T(n/2)+O(n)=O(n\log n).
\]

### 9.1. How Does It Differ from DP?

Divide and conquer excels when subproblems **barely overlap**. DP shines when the exact same subproblem gets recomputed across many branches.

Naive recursive Fibonacci recomputes many \(F(k)\) values; memoization cuts distinct evaluated states to O(n).

However, never assume “recursion means O(n log n).” Skewed splits or costly combining change complexity. Quicksort with bad pivot choices degrades to O(n²) worst case.

## 10. Binary Search: Needs Order or Monotonicity

**Binary search** discards part of the search space at each step using ordering information.

Given A = [1, 2, 2, 2, 5, 7] sorted non-decreasingly, find the first index with value **≥ target**:

~~~python
def lower_bound(a, target):
    left, right = 0, len(a)  # Half-open interval [left, right).

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


a = [1, 2, 2, 2, 5, 7]
print(lower_bound(a, 2))  # 1
print(lower_bound(a, 6))  # 5
print(lower_bound(a, 9))  # 6 (end insertion index)
~~~

### 10.1. Invariant

- Every position before left holds a value strictly less than target.
- Every position from right onward holds a value greater than or equal to target.
- The interval that can contain the **transition point** continually shrinks.

When left = right, we obtain the first index ≥ target. If that index equals n, **no valid element** exists there; check bounds before indexing A[n].

With O(1) random array access, time is O(log n) and memory is O(1).

### 10.2. Binary Search on the Answer

A broader pattern tests a predicate \(P(x)\): “does a valid solution exist meeting threshold x?”. If candidates are ordered and P flips monotonically once:

~~~text
False False False True True True
~~~

binary search finds the first True threshold.

If P oscillates False–True–False, this fails. Always **prove monotonicity** first.

Total cost is typically:

\[
O(C(n)\log R),
\]

where C(n) is the cost of checking one threshold and R is the discrete candidate range size. Never ignore C(n) when estimating runtime.

## 11. Two Pointers: Exploiting Sorted Data

On an ascending array, find a pair summing to S using a left pointer at the start and a right pointer at the end.

~~~python
def two_sum_sorted(a, target):
    left, right = 0, len(a) - 1

    while left < right:
        total = a[left] + a[right]

        if total == target:
            return (left, right)
        if total < target:
            left += 1
        else:
            right -= 1

    return None


print(two_sum_sorted([-4, 1, 2, 7, 10], 9))
# (2, 3), because 2 + 7 = 9.
~~~

### 11.1. Why Are No Answers Missed?

If \(a[left]+a[right]<S\), sortedness guarantees every element before right is no larger than a[right]. No remaining element can pair with a[left] to reach S. Thus **advancing left is safe**.

If sum > S, a symmetric argument justifies decrementing right.

Both pointers move inward at most n steps total; time is O(n) and auxiliary space O(1) **when already sorted**.

If sorting is needed first, total time is typically O(n log n). If **original indices** must be returned, preserve a mapping from values to original positions.

## 12. Sliding Window: Needs a Property to Advance Boundaries Safely

Suppose an array holds only **non-negative integers** and we want the shortest contiguous subarray with sum **at least S**, where \(S>0\).

~~~python
def min_len_subarray_nonnegative(a, target):
    if target <= 0 or any(x < 0 for x in a):
        raise ValueError("Require target > 0 and all elements >= 0")

    left = 0
    current = 0
    best = len(a) + 1

    for right, x in enumerate(a):
        current += x

        while current >= target:
            best = min(best, right - left + 1)
            current -= a[left]
            left += 1

    return None if best == len(a) + 1 else best


print(min_len_subarray_nonnegative([2, 3, 1, 2, 4, 3], 7))
# 2, corresponding to [4, 3].
~~~

**Non-negative** inputs are the pivotal assumption:

- Expanding the window never decreases the sum.
- Shrinking the window never increases the sum.

Each position is crossed at most once by right and left, giving O(n) time and O(1) auxiliary space.

**With negative numbers**, dropping the left element can increase the sum; that invariant fails. Similar problems with negatives often require **prefix sums plus a monotonic deque**, a distinct strategy. Never force a sliding window merely because a problem mentions “subarray.”

## 13. Prefix Sums: Answering Many Range Queries

For sequence \(A=[a_0,\dots,a_{n-1}]\), define:

\[
P[0]=0,\qquad P[i+1]=P[i]+a_i.
\]

Sum over half-open range \([l,r)\):

\[
\operatorname{sum}(l,r)=P[r]-P[l].
\]

~~~python
def prefix_sums(a):
    p = [0]
    for x in a:
        p.append(p[-1] + x)
    return p

a = [3, -1, 5, 2]
p = prefix_sums(a)
print(p)            # [0, 3, 2, 7, 9]
print(p[4] - p[1])  # 6
~~~

Preprocessing takes O(n) time and memory; each query takes O(1). Across q queries, total cost is **O(n + q)** vs. up to O(nq) when scanning ranges directly.

### 13.1. What About Updates?

When an element changes, all subsequent prefix sums may need updating. Under **interleaved updates and queries**, consider:

- **Fenwick tree (Binary Indexed Tree)**.
- **Segment tree**.

These structures support standard update/query combinations in O(log n) at higher memory and implementation complexity than prefix sums.

Read-only workloads and update-heavy workloads **must be treated differently**, even when both ask range sums.

## 14. Hash Map: Trading Memory to Cut Lookup Cost

On an unsorted array, two-sum can use a hash map tracking seen values and their indices.

~~~python
def two_sum_hash(a, target):
    seen = {}  # value -> index

    for i, value in enumerate(a):
        need = target - value
        if need in seen:
            return (seen[need], i)

        # Check before storing so the same index is never used twice.
        if value not in seen:
            seen[value] = i

    return None


print(two_sum_hash([4, 1, 7, 2], 9))  # (2, 3)
print(two_sum_hash([3, 3], 6))        # (0, 1)
print(two_sum_hash([3], 6))           # None
~~~

Assuming O(1) average hash lookup/insert, runtime is O(n) average with O(n) auxiliary space.

**Pros:** no sorting needed, preserves original indices, handles negatives and duplicates.

**Limits:** uses memory. Hash collisions or expensive key hashing can degrade performance away from average expectations. Actual behavior depends on language, key types, and hash-table implementation.

### 14.1. Choosing Among Two-Sum Strategies

| Strategy | Time | Auxiliary Space | Best Fit |
| --- | --- | --- | --- |
| Brute force | O(n²) | O(1) | Small n, reference oracle |
| Hash map | O(n) average | O(n) | Large n, unsorted, original indices needed |
| Two pointers | O(n) if sorted | O(1) if sorted | Already ordered, tight RAM |
| Sort then two pointers | Usually O(n log n) | Depends on sorting and index tracking | Preprocessing allowed or multiple queries |

No single winner exists. If handling many distinct S queries on the same data, preprocessing can help, provided costs are tallied consistently.

## 15. Graphs: Edge Structure Dictates the Algorithm

In graphs, **vertices** model objects and **edges** model relationships. Typical tasks:

- Find a route from server A to server B across a network.
- Check whether two users are connected.
- Order dependent build modules.
- Minimize total path cost.
- Track connected components across edge additions.

### 15.1. Shortest-Path Selection Table

| Graph Weights or Structure | Typical Algorithm | Condition |
| --- | --- | --- |
| Unweighted or equal positive weights | **BFS** | Minimizing hops equals minimizing cost |
| Non-negative weights | **Dijkstra** | No negative edges |
| Negative edge weights | **Bellman–Ford** | Handles and detects reachable negative cycles |
| Directed acyclic graph (DAG) | **Topological-order DP** | Acyclic; allows negative weights too |
| All-pairs paths, moderate V | **Floyd–Warshall** | O(V³) time, O(V²) memory |

**Never run Dijkstra blindly when negative weights exist.** Non-negativity justifies locking in the minimum tentative vertex distance permanently.

If a **negative cycle** is reachable from source and can reach destination, cycling indefinitely lowers cost without bound; no finite shortest walk exists.

### 15.2. BFS on an Unweighted Graph

~~~python
from collections import deque

def bfs_distances(graph, start):
    distance = {start: 0}
    queue = deque([start])

    while queue:
        u = queue.popleft()
        for v in graph.get(u, []):
            if v not in distance:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": [],
}
print(bfs_distances(graph, "A"))
# {'A': 0, 'B': 1, 'C': 1, 'D': 2, 'E': 2}
~~~

BFS explores in **hop-distance layers**. Each vertex gets its distance on first discovery because all layer-k vertices finish before layer k+1 opens.

With adjacency lists: **O(V + E)** time, **O(V)** extra memory across the traversed graph. With adjacency matrices, scanning neighbors costs differently.

### 15.3. Dependency Tasks: Topological Sort

If module A must finish before B, and B before C, we have edges A → B → C. On a **DAG**, topological sorting orders every prerequisite ahead of its dependents.

If a cycle exists, no topological order satisfies all edges. Resolve the dependency cycle or revise requirements instead of tweaking the sort.

### 15.4. Dynamic Connectivity Queries

If an undirected graph grows via **edge additions** and receives repeated same-component queries, **Disjoint Set Union (Union-Find)** excels. It differs from BFS/Dijkstra because it answers **connectivity**, not shortest paths.

## 16. When Exact Strategies Are Infeasible

Many combinatorial optimization problems have exponentially growing spaces. Depending on constraints, general exact algorithms may exceed time budgets.

Options to consider:

- **Exploit special structure:** trees, small key domains, small W, few groups.
- **Branch and bound:** prune branches unable to beat the incumbent optimum, though worst case remains slow.
- **Meet-in-the-middle:** split choices in half to cut exponential complexity for moderate n.
- **Guaranteed approximation:** accept bounded suboptimality with proved quality ratios.
- **Heuristics:** find good solutions fast, never claiming optimality without proof.
- **Adjust requirements:** cap n, ask for top-k, or return best solution within a time budget.

State explicitly **exact vs. approximate**, **quality metric**, **runtime budget**, and **guarantee scope**. A heuristic looking sharp on a few test sets proves nothing about general cases.

## 17. Streams, External Memory, and System Limits

### 17.1. Continuous Data Streams

When data arrives endlessly, “load everything and sort” fails. You may need:

- Bounded **time windows**.
- Incremental **streaming aggregates**.
- A **heap** tracking top-k items.
- A **hash map** for counts or keyed state.
- **Approximate sketches** when RAM cannot fit exact counts, with documented error bounds.

**Event time** (when an event occurred) differs from **processing time** (when the system receives it). Late events can alter closed windows; specify whether to emit corrections, wait longer, or drop late records.

### 17.2. Data Exceeding RAM

With billions of records exceeding RAM:

- Use **external merge sort** to sort chunks and merge runs.
- Process in a **streaming** pass where possible.
- Compact state, partition data, or batch operations.
- Count **disk I/O** and **network transfers**, not just CPU comparisons.

In distributed systems, also account for consistency, partial failures, retries, and ordering across nodes.

### 17.3. Untrusted Inputs

On public APIs, guard against oversized inputs, wrong types, boundary extremes, unexpected negatives, cyclic structures, hash collisions, heavy duplicates, and adversarial worst-case inputs.

An O(n) average algorithm can still crash production if O(n) memory blows RAM or adversarial inputs trigger worst-case runtime.

## 18. System Examples: Choosing by Workload Shape

### 18.1. Learner Leaderboard

Requirement: display the top 100 scores across millions of records.

If you only need top-100 in **one scan**, a **min-heap of size k = 100** retains the top candidates and evicts weaker ones in roughly **O(n log k)** time and **O(k)** memory.

Clarify **ties**: return strictly 100 breaking ties by ID, or include everyone tied at rank 100? Including all ties can make output exceed k and alter data policies.

### 18.2. Event Range Queries

Requirement: hundreds of thousands of visit-sum queries over time ranges on mostly static data.

Aggregate into suitable time buckets and use **prefix sums**; if updates arrive continuously, use Fenwick/segment trees or a time-series store.

When data lives in a database, consider **indexes, time rollups, snapshot consistency**, and network transfer. Never pull an entire table into app RAM just because you know an in-memory algorithm.

### 18.3. Module Deployment Scheduling

Dependent modules form a **directed graph**. When acyclic, topological sort finds a valid build sequence. To minimize **total deployment time under finite parallel workers**, topological order alone is insufficient; schedule and resource constraints must be added.

**The same graph structure spawns different problems depending on the requested output.**

## 19. Proving Correctness: Four Essential Tools

### 19.1. Loop Invariants

Used for binary search, two pointers, and scans. A proof has three parts:

1. Invariant holds initially.
2. Each step preserves the invariant and makes progress.
3. At termination, the invariant implies the correct result.

### 19.2. Exchange Arguments

Used for greedy algorithms to show any optimal solution can be modified to include the greedy choice without hurting objective quality—as in earliest-finish interval scheduling.

### 19.3. Induction on States

Used for DP: prove base states correct; assume smaller states are right, and show transitions cover all choices accurately to yield the current state's value.

### 19.4. Counterexamples

To refute “largest coin greedy always minimizes coins,” one example—making 6 with \(\{1,3,4\}\) vs. \(3+3\)—suffices.

Counterexamples also stress-test assumptions about negatives, unsorted inputs, duplicate states, and missing data.

## 20. Testing and Benchmarking

An algorithm passing a few examples is not proved for all inputs.

### 20.1. Test Case Checklist

| Category | Examples |
| --- | --- |
| Empty / minimal | Empty array, single element, one-vertex graph |
| Boundaries | W = 0, threshold 0, length-1 segment |
| No solution | No pair summing to S, no path exists |
| Multiple solutions | Multiple pairs summing to S, tied optimal schedules |
| Duplicates | Equal values, duplicate IDs, parallel edges |
| Signs and domains | Negative numbers, 0, negative edge weights |
| Broken assumptions | Unsorted array for binary search, negatives for basic sliding window |
| Worst cases | Huge element counts, deep trees, huge DP tables |
| System behavior | Timeouts, concurrent updates, retries, RAM limits |

### 20.2. Differential Testing

For small n:

1. Write an easily verified brute-force solver.
2. Generate many valid test inputs.
3. Run both brute force and the optimized algorithm.
4. Compare **objective value or validity**, rather than requiring identical tuples when multiple answers are valid.

For two-sum, verify matching **existence of a pair** and validity of any returned pair. For optimization, compare **optimal values**.

### 20.3. Context-Aware Benchmarking

When timing real executions, record:

- n and input distribution.
- Preprocessing costs: sorting, indexing, table setup.
- Query or iteration counts.
- Memory footprint and allocation overhead.
- CPU, cache, OS, and background load.
- Disk I/O, network latency, and waiting time.
- Latency percentiles, warm-up conditions, and aggregation method.

**Big-O tells how cost scales with size; benchmarks tell real cost in a specific environment.** Both complement each other.

## 21. Common Strategy-Selection Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing by problem label | “Optimization means greedy” with no proof | Analyze optimal structure |
| Ignoring preconditions | Binary search on unsorted array | Verify ordering or scan linearly |
| Ignoring negative numbers | Sliding-window range sum fails | Re-check monotonicity |
| Ignoring negative weights | Dijkstra returns wrong distances | Pick algorithm fitting graph weights |
| Looking only at n | O(nW) DP with massive W | Evaluate every scaling parameter |
| Ignoring preprocessing cost | Sorting an array for one single search | Compare total lifecycle cost |
| Miscounting code cost | Slicing arrays while claiming O(1) RAM | Account for real allocations |
| Assuming hashes are always O(1) | Ignores collisions and key hashing cost | Separate average expectations from guarantees |
| Optimizing before locking spec | Silently changes output semantics | Verify data contract first |
| Ignoring side effects | Read-then-write race on stale data | Use proper synchronization/transactions |
| Confusing approximation with optimal | Promises best answer from a heuristic | State exact quality guarantees |
| Running only happy-path tests | Misses duplicates, boundaries, errors, scale | Test systematically and differentially |

## 22. Decision Flowchart

~~~mermaid
flowchart TD
    A["Spec: inputs, outputs, and constraints"] --> B["Scale, query count, RAM, I/O"]
    B --> C{"Dominant structure?"}
    C -->|Sorted / monotonic| D["Binary search or two pointers"]
    C -->|Overlapping subproblems| E["Dynamic programming"]
    C -->|Safe local choice| F["Greedy + proof"]
    C -->|Vertices, edges, dependencies| G["Graph algorithms"]
    C -->|Unclear| H["Brute force / baseline reference"]
    D --> I["Invariants and correctness proof"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Time, memory, I/O, failure modes"]
    J --> K{"Meets constraints?"}
    K -->|Yes| L["Implement, test, and benchmark"]
    K -->|No| M["Exploit other structure or revisit requirements"]
    M --> C
~~~

This flowchart is a **questioning tool**, not a rigid sequence. One solution may combine sorting, DP, and binary search together.

## 23. Applied Exercises

### Exercise 1 — Two-Sum on a Large Array

Given n = 500,000 unsorted integers; find one pair of distinct indices summing to S; enough RAM exists for O(n) keys. Compare brute force, hash map, and sort + two pointers. Recommend one choice and state a scenario where you would switch.

### Exercise 2 — Greedy and Counterexample

Make sum 6 using denominations \(\{1,3,4\}\). How many coins does largest-first greedy use? What is optimal? What does this counterexample prove, and what does it not prove?

### Exercise 3 — Non-Overlapping Intervals

Given half-open intervals A=[1,3), B=[2,5), C=[3,4), D=[4,7), E=[5,6), F=[6,8). Pick the maximum number of tasks; state the strategy and one optimal selection. What changes if tasks have distinct values?

### Exercise 4 — 0/1 Knapsack DP

Three items `(weight, value)` are (2,3), (3,4), (4,5) with W=5. Find the maximum value. Why must 1D space-optimized DP iterate capacity downward? Which variables determine complexity?

### Exercise 5 — Binary Search

Given A=[1,2,2,2,5,7], find `lower_bound` of 2, 6, and 9. Why must you check whether the returned index equals n before indexing? What happens if A is unsorted?

### Exercise 6 — Sliding Window

Find the shortest contiguous subarray with sum ≥7 in [2,3,1,2,4,3]. Give the answer, key input assumption, and why you cannot apply this blindly with negative numbers.

### Exercise 7 — Many Range-Sum Queries

Given n=1,000,000 static elements and q=100,000 range-sum queries. Choose between per-query scans and prefix sums. If many updates interleave with queries, which structures fit?

### Exercise 8 — Graphs

Pick the right algorithm: (a) fewest edges in an unweighted graph; (b) shortest path with non-negative weights; (c) shortest path with negative edges and reachable negative-cycle detection; (d) build order for dependent modules; (e) repeated connectivity queries as edges are added to an undirected graph.

### Exercise 9 — Preprocessing Analysis

Method A runs O(n) linear search per query. Method B sorts in O(n log n) then runs O(log n) binary search per query. Across q queries, what are the total costs? When does B beat A?

### Exercise 10 — Event Streams

An API must return the **100 highest-latency events in the last 10 minutes**, arriving from multiple servers. List at least six clarifying questions before picking an algorithm. Why is a heap holding only the top-100 without tracking other candidates **insufficient** when a top-100 event expires from the window?

## 24. Solution Hints

**Exercise 1.** O(n²) brute force is too slow at this scale. A hash map gives O(n) average time and O(n) RAM while keeping original indices, making it the primary choice. If RAM is very tight, storing `(value, index)` pairs, sorting, and using two pointers avoids a hash table depending on sort/RAM constraints.

**Exercise 2.** Greedy: \(4+1+1\), three coins. Optimal: \(3+3\), two coins. The counterexample refutes “largest coin greedy is optimal for all coin systems,” without refuting greedy algorithms that have valid proofs.

**Exercise 3.** Up to **4** tasks: A, C, E, F. Sort by earliest finish time and pick compatible tasks. Distinct values require weighted interval scheduling, typically solved via DP.

**Exercise 4.** Optimum is **7** from items of weight 2 and 3. Iterate downward so the current item is not reused. Time is O(nW), memory O(W).

**Exercise 5.** `lower_bound(2)=1`, `lower_bound(6)=5`, `lower_bound(9)=6`. Index 6 equals n, not a valid array index. If unsorted, binary search's invariant fails.

**Exercise 6.** Shortest length is **2**, subarray `[4,3]`. Non-negativity guarantees expanding never decreases sum and shrinking never increases sum; negative values break that monotonicity.

**Exercise 7.** Prefix sums take O(n+q) time and O(n) RAM. With frequent updates, consider a Fenwick tree or segment tree; keep `[l,r)` vs. `[l,r]` conventions consistent.

**Exercise 8.** (a) BFS; (b) Dijkstra; (c) Bellman–Ford; (d) topological sort when acyclic, while detecting cycles; (e) DSU / Union-Find.

**Exercise 9.** A: O(nq). B: O(n log n + q log n), excluding system-specific data costs. When q is large and data is mostly static, B pays off; when q is tiny, sorting upfront can cost more.

**Exercise 10.** Clarify event time vs. processing time; window slide granularity; acceptable late-event lag; strict 100 vs. ties; tie-breaker and IDs; stream rate, RAM, SLA; event edits/cancellations; late data policy; exact vs. approximate results. A heap holding only top-100 drops runners-up ranked below 100; once a top item expires, you lose track of the next highest candidate, requiring extra structures/candidates or re-evaluation.

## 25. Self-Check Checklist

Before locking in an algorithm:

- [ ] Are **inputs, outputs, invariants, and no-solution cases** defined?
- [ ] How many records, queries, edges, states, or capacity units exist?
- [ ] Have we checked for **sortedness, monotonicity, non-negativity, DAG** or special structure?
- [ ] Which **property** lets the chosen strategy safely eliminate candidates?
- [ ] If using greedy, is local choice safety proved?
- [ ] If using DP, do states and transitions hold full information in valid order?
- [ ] If using binary search, is the domain ordered or predicate monotonic?
- [ ] If using sliding window, do boundary shifts preserve all valid solutions?
- [ ] If using a hash map, do RAM and collision/duplicate policies hold?
- [ ] If using graphs, are edge directions, weights, and cycles known?
- [ ] Are **preprocessing, intermediate data, I/O, and network** costs included?
- [ ] For top-k or streams, did we avoid unnecessary full sorting?
- [ ] Were out-of-domain, negative, huge, and malformed inputs tested?
- [ ] Do we have a reference baseline or invariants to verify correctness?
- [ ] Was it tested near time and RAM limits in a realistic environment?

## 26. Summary

Choosing an algorithm strategy means **reasoning from structure and constraints**, not grabbing a famous algorithm name off the shelf. Sorted sequences unlock binary search or two pointers; overlapping subproblems suggest DP; greedy choices demand optimality proofs; weighted and cyclic graphs demand distinct algorithms.

A solid solution must be **faithful to the specification**, backed by **correctness reasoning**, **cost-effective**, and viable in its **real runtime environment**. Knowledge of data structures, logic, operating systems, networks, databases, and complexity exposes hidden costs and overlooked assumptions.

The most important question is never “which algorithm is most famous?”, but **“what structure does this problem have, what limits bind the inputs, why is my choice correct, and will it run within those limits?”**
