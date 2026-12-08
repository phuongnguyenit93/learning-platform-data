# Brute Force and Using a Simple Solution as a Baseline

> **Chapter:** Algorithm Design  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — computer science fundamentals from computational thinking, information representation, logic, algorithms, and data structures to complexity analysis; connecting to programs executing on operating systems, networks, databases, and real-world problems.

When encountering a new problem, many people immediately look for the fastest algorithm. However, if you do not yet understand what a correct answer looks like, premature optimization easily produces a program that **runs fast but returns wrong results**. A reliable design strategy is to first write a **simple, easy-to-verify solution**; for suitable problems, that solution is **brute force**: enumerating all possible candidates, checking each candidate, and selecting an answer that satisfies the requirements.

Brute force can be slow, yet it clarifies the search space, correctness conditions, and edge cases. A verified simple implementation can serve as a **baseline / reference implementation** for testing a more optimized algorithm. However, **brute force is not synonymous with every baseline**, and **simple does not automatically mean correct**. What you need to learn is how to build a trustworthy baseline, prove its limits, and use it within the right scope.

## 1. Learning Objectives

After this lesson, you can:

1. Specify a problem into **inputs**, **outputs**, **constraints**, **correctness criteria**, and **optimization criteria** before choosing an algorithm.
2. Distinguish **brute force**, **search with pruning**, **heuristic**, **baseline**, and **test oracle**.
3. Construct brute-force algorithms using loops, recursion, or bitmask representation; explain the completeness and correctness of the enumeration.
4. Analyze search space sizes such as \(n^2\), \(2^n\), \(n!\), and \(\binom{n}{k}\), along with the cost of checking each candidate.
5. Write a simple solution as a reference for a faster algorithm; compare **output semantics**, not just printed strings or runtime.
6. Create differential testing, boundary testing, property-based testing, and counterexamples for unsafe optimizations.
7. Design fair, reproducible performance measurements and recognize when a baseline can no longer run on large data.

## 2. Start from the Specification, Not from the Loop

### 2.1. Three Common Problem Types

An algorithm only makes sense when the output is clearly defined. Three common types:

| Problem Type | Requirement | Example | What Needs to Be Proved |
| --- | --- | --- | --- |
| **Decision** | Return **yes/no** | Is there a subset whose sum equals T? | Yes if and only if a valid solution exists |
| **Search** | Return a valid **witness** | Return a pair of indices whose sum equals T | The witness satisfies constraints; if reporting none, none truly exists |
| **Optimization** | Return the best solution | Choose the fewest devices to cover all regions | The solution is feasible and no better feasible solution exists |

You must distinguish **feasibility** from **optimality**. For example, in a shortest path problem, a path connecting the start and end vertices may be valid without being the shortest. A brute-force algorithm finds an optimal solution only when it **covers all relevant candidates** and **compares them using the exact objective function**.

### 2.2. Specification Template Before Designing

Example of the **Two Sum** problem:

> Given a list of integers `a` of length n and an integer `target`. Find two **distinct indices** \(i,j\) with \(0\le i<j<n\) such that \(a_i+a_j=\text{target}\). If there are multiple pairs, return the lexicographically smallest pair: prioritize smaller i, then smaller j. If no such pair exists, return `None`.

With that specification:

- Inputs are **integers**; do not arbitrarily generalize to floats because floating-point comparisons have their own edge cases.
- The two indices **must be distinct**, though **the two values may be equal** if they lie at two different positions.
- The result has type `tuple[int, int] | None` in Python 3.10+.
- When there is no answer, `None` has a clear meaning, rather than an empty tuple or `(-1, -1)`.
- Specifying the **lexicographically smallest pair** avoids ambiguity when comparing two algorithms that both find valid pairs but return different ones.

If the actual requirement is only “return **any** valid pair,” comparing two outputs should check **validity** and **existence of a solution**, rather than forcing the two pairs to be identical. **A good baseline must match the output contract**, without imposing extra rules the problem does not have.

### 2.3. General Design Workflow

~~~mermaid
flowchart TD
    A["Specify inputs, outputs, and correctness conditions"] --> B["Define the candidate space"]
    B --> C["Choose a complete enumeration method"]
    C --> D["Write a candidate checker"]
    D --> E["Select the answer according to criteria"]
    E --> F["Prove and test the baseline"]
    F --> G["Build a faster algorithm"]
    G --> H["Cross-check results on small data"]
    H --> I["Measure performance and test large inputs"]
~~~

In this workflow, the baseline is a **starting point for reasoning and verification**, not the final goal or an absolute standard in every environment.

## 3. What Is Brute Force and When Does It Answer Accurately?

**Exhaustive search / brute force** is a strategy that inspects a set of candidates such that every solution under consideration lies within that set. For a finite problem, a common pattern is:

~~~text
best = no solution yet
for each candidate c in candidate_space:
    if c satisfies all constraints:
        if no best yet or c is better than best:
            best = c
return best
~~~

When the output only requires a single witness, you can **stop at the first valid candidate** if the output specification permits. When optimizing, you cannot arbitrarily stop at the first feasible solution; you must check or validly rule out all potentially better candidates.

### 3.1. Three Conditions for Trustworthy Brute Force

1. **Completeness:** every candidate that could be a solution is generated, or every solution has a representative without omission.
2. **Correctness of predicate:** the checker accurately distinguishes valid from invalid candidates, including edge cases.
3. **Correct selection rule:** if optimization or tie-breaking order is required, the algorithm updates the result properly according to that criterion.

These three conditions are independent. A correct generator with a buggy checker yields a wrong answer; a correct checker with a generator that misses candidates does as well. An algorithm that finds a valid solution without **comparing against all better options** has not established optimality.

### 3.2. Correctness of the Brute-Force Pattern

Suppose the finite candidate set is \(C\); the function \(\operatorname{valid}(c)\) accurately checks the constraints; the function \(\operatorname{cost}(c)\) returns the cost to be **minimized**.

After processing the first k candidates, you can use the invariant:

> `best` is a valid candidate with the smallest cost among the k candidates examined so far, or “no solution yet” if no candidate has been valid yet.

The invariant holds initially when nothing has been examined. In the next step, the new candidate is either invalid, or valid and compared with `best`, so the invariant is preserved. After traversing **all of C**, `best` is optimal over C. If C contains **all valid candidates of the problem**, then `best` is optimal for the entire problem.

If two solutions have the same cost, a **tie-break** rule must be specified separately when deterministic output is needed.

### 3.3. Brute Force Is Not Always “Random Guessing”

Classical brute force usually **systematically inspects** the candidate space; it can generate candidates in ascending order, by bitmask, by permutation, or via a recursion tree. **Random search**, which samples randomly, can be useful for heuristics, but trying only a few candidates cannot conclude that everything has been checked. Only when the enumeration rule guarantees full coverage is it called complete exhaustive search.

### 3.4. Baseline Is Broader Than Brute Force

A **baseline** is a clear approach used as a reference point for comparing **correctness or performance**. A baseline can be:

- An exact brute-force algorithm for small inputs.
- A simple yet exact polynomial-time algorithm, such as linear search instead of using an index.
- A simple heuristic if the goal is to measure **the quality of heuristics**, though in that case it is **not an exact oracle**.
- A currently deployed version (production baseline) to compare latency or resource usage across releases.

Therefore, you must specify **which baseline**, **which guarantees**, and **which datasets** are valid for comparison.

## 4. Example 1 — Two Sum with Two-Loop Brute Force

### 4.1. The Most Straightforward Algorithm

Following the specification in Section 2, iterate over pairs \((i,j)\) with \(i<j\) in increasing order of i, then increasing order of j. The first valid pair found is the lexicographically smallest pair.

~~~python
def two_sum_brute(a: list[int], target: int) -> tuple[int, int] | None:
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] + a[j] == target:
                return (i, j)
    return None


assert two_sum_brute([2, 7, 11, 15], 9) == (0, 1)
assert two_sum_brute([3, 3], 6) == (0, 1)
assert two_sum_brute([1, 4, 2, 5], 6) == (0, 3)
assert two_sum_brute([1], 2) is None
assert two_sum_brute([], 0) is None
~~~

The strength of this approach is not speed, but **ease of reasoning**: we neither skip any potentially valid pair nor reuse the same index. The number of pairs examined when no answer exists or when the answer comes last is:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

Since each check only performs indexing, addition, and comparison on integers whose size is treated as bounded by a constant in the cost model, worst-case time is **\(\Theta(n^2)\)** and auxiliary memory is **\(O(1)\)**. For arbitrary-bit-length integers, operation cost in terms of bit length must also be accounted for; the \(\Theta(n^2)\) bound follows the standard integer-operation model.

If an answer appears very early, the algorithm may take fewer steps, but **being fast on a few easy inputs does not eliminate the worst-case bound**.

### 4.2. A Faster Solution That Still Preserves the Pair Selection Rule

To improve runtime, we use a **hash table (dictionary)**. The problem is stricter than the “return any pair” version because we must keep the **lexicographically smallest pair**. A suitable approach is to scan indices **from right to left**, storing for each value the smallest index seen so far **on the right**:

~~~python
def two_sum_hash(a: list[int], target: int) -> tuple[int, int] | None:
    first_right: dict[int, int] = {}
    answer: tuple[int, int] | None = None

    for i in range(len(a) - 1, -1, -1):
        j = first_right.get(target - a[i])
        if j is not None:
            answer = (i, j)

        # After step i, position i is the smallest index seen
        # for value a[i] in the suffix from i onward.
        first_right[a[i]] = i

    return answer


assert two_sum_hash([2, 7, 11, 15], 9) == (0, 1)
assert two_sum_hash([3, 3], 6) == (0, 1)
assert two_sum_hash([1, 4, 2, 5], 6) == (0, 3)
assert two_sum_hash([1], 2) is None
~~~

**Why is this correct?** Before processing i, `first_right` holds the smallest index of each value appearing at **positions j > i**. If there exists `j` such that \(a_i+a_j=\text{target}\), the lookup returns the **smallest j** among valid positions for i. As i decreases, each valid pair found updates `answer`; at the end, `answer` corresponds to the **smallest i** that has a valid partner, and for that i, the **smallest j**. Thus, the result matches the baseline in both **validity** and **tie-breaking priority**.

Under a hash table model with \(O(1)\) average lookup/insertion, average or expected time is commonly modeled as **\(O(n)\)** and memory as **\(O(n)\)**. This is not an unconditional worst-case guarantee for every hash table implementation or adversarial input sequence: hash collisions, hashing cost, allocations, and the machine model can affect worst-case behavior.

### 4.3. An Optimization Easy to Write That Can Change the Answer

A common hash-table solution scans from left to right, checks for the complement, and returns the first pair found. It is correct if the requirement only asks for **one valid pair**, but it can **differ from the baseline** if the problem requires the lexicographically smallest pair \((i,j)\). With `[1,4,2,5]` and target 6, that traversal order can find `(1,2)` before `(0,3)`.

**Lesson:** before comparing two algorithms, define whether “equally correct” means **the exact same concrete value** or simply **satisfying the specification relation**.

## 5. Example 2 — Subset Brute Force via Bitmask

### 5.1. The Subset Sum Problem

Given a list of integers `nums` of length n, which may contain **negative numbers, positive numbers, and 0**, find a set of **distinct indices** such that the sum of the values at those indices equals `target`. The empty set is allowed: the sum of the empty set is 0. If no valid set exists, return `None`.

With n elements, each element has two choices: **include** or **exclude**. All combinations form \(2^n\) index subsets. We can use **n bits** to represent a subset:

~~~text
nums    = [ 3, -2,  7,  1]
index   =   0   1   2   3
mask    =   1   1   0   0   (displayed in index order)
selected=  {0, 1}
sum     =   3 + (-2) = 1
~~~

Each bit \(i\) is 1 if the element at index i is chosen, and 0 if skipped. We evaluate every `mask` in the range from 0 to \(2^n-1\).

### 5.2. Simple Brute-Force Solution

~~~python
def subset_sum_bruteforce(
    nums: list[int], target: int
) -> list[int] | None:
    n = len(nums)

    for mask in range(1 << n):
        indices = [
            i for i in range(n)
            if (mask >> i) & 1
        ]
        if sum(nums[i] for i in indices) == target:
            return indices

    return None


assert subset_sum_bruteforce([6, -5, 3], 1) == [0, 1]
assert subset_sum_bruteforce([2, 4], 1) is None
assert subset_sum_bruteforce([], 0) == []
assert subset_sum_bruteforce([], 2) is None
assert subset_sum_bruteforce([5, 5], 10) == [0, 1]
~~~

**Note:** when `target == 0`, the empty solution `[]` is valid. Do not check “whether a solution exists” with `if result:`, because `[]` is falsy in Python. Use `result is not None` to distinguish **having an empty solution** from **having no solution**.

### 5.3. Correctness Proof and Complexity

Each index subset of \(\{0,\ldots,n-1\}\) corresponds to exactly one n-bit bitmask; iterating over all \(\text{mask}\in[0,2^n-1]\) **misses no subset**. For a given mask, the code collects exactly the indices with bit 1 and computes their exact sum. Therefore:

- If the function returns a list of indices, their sum equals `target`, so the subset is valid.
- If the function returns `None`, every mask has been checked and none satisfied the condition, so **no valid subset exists**.

Assuming integer operations take constant cost, there are \(2^n\) masks and at most n elements checked per mask:

\[
T(n)=O(n\,2^n),\qquad S(n)=O(n)
\]

for the implementation above, excluding the input data. The cost of constructing and iterating bitmasks also depends on machine-integer bit width under a bit-complexity model; for introductory analysis, this bound counts basic operations.

**Enumeration order** makes the algorithm deterministic: it returns the valid subset with the **smallest mask value**, not necessarily the subset with the fewest elements. If you want the **fewest elements**, you must change the selection criterion and algorithm; do not assume “first in increasing mask order” also minimizes element count.

### 5.4. Do Not Prune Incorrectly When Negative Numbers Exist

A seemingly reasonable idea: “if the current sum already exceeds target, there is no need to consider more elements.” When **all numbers are non-negative** and we only **add elements** so the sum cannot decrease, this rule can be safely used in an appropriate search order. With negative numbers, however, it is **wrong**.

Counterexample:

~~~text
nums = [6, -5]
target = 1

After choosing 6: temporary sum is 6 > target 1
If we prune immediately: we miss the subset {6, -5} whose sum is 1
~~~

Pruning is only valid when there is a **proof that no solution in the discarded branch can satisfy the requirement**. With negative numbers, discarding branches requires tighter bounds that account for unselected elements and the reachable sum range.

### 5.5. Directions to Improve from the Baseline

For Subset Sum, you can consider:

- **Include/exclude recursion:** the same \(2^n\) possibilities, expressed as a decision tree.
- **Backtracking with pruning:** discard branches when proved unable to reach the target; requires preconditions.
- **Dynamic programming:** store reachable sums; for **non-negative integers** and a non-negative target, one DP form takes \(O(n\cdot (\text{target}+1))\) time and target-dependent memory.
- **Meet-in-the-middle:** split the sequence into two halves, enumerate sums for each half, and combine; can reduce the exponential base from \(2^n\) to around \(2^{n/2}\) at the cost of substantial memory.

The DP bound \(O(n\cdot\text{target})\) is **pseudo-polynomial**: if target is encoded in binary, its bit length is only around \(\log_2(\text{target})\); being linear in the **value of target** is not the same as being polynomial in the **input encoding length**.

## 6. Example 3 — Testing Permutations for an Optimization Problem

### 6.1. Small Traveling Salesperson Problem (TSP)

There are n cities; starting at city 0, visit **each remaining city exactly once**, and return to 0; find a tour with the lowest total cost. Consider a simple variant on a **complete, undirected graph** with non-negative integer edge costs, a symmetric cost matrix, and zeros on the diagonal; assume \(n\ge2\).

If city 0 is fixed as the start and end point, there remain **(n−1)! permutations** of the other cities. Every permutation forms a valid tour in the complete graph model.

~~~python
from itertools import permutations


def tsp_bruteforce(
    costs: list[list[int]],
) -> tuple[int, tuple[int, ...]]:
    """Requires: n >= 2; n×n symmetric matrix, 0 diagonal,
    non-negative integer costs, an edge between every pair of cities.
    """
    n = len(costs)
    if n < 2:
        raise ValueError("This example requires at least 2 cities")

    best_cost: int | None = None
    best_tour: tuple[int, ...] | None = None

    for order in permutations(range(1, n)):
        tour = (0, *order, 0)
        total = sum(
            costs[tour[k]][tour[k + 1]]
            for k in range(n)
        )
        if best_cost is None or total < best_cost:
            best_cost = total
            best_tour = tour

    assert best_cost is not None and best_tour is not None
    return best_cost, best_tour


matrix = [
    [0, 10, 15, 20],
    [10, 0, 35, 25],
    [15, 35, 0, 30],
    [20, 25, 30, 0],
]

cost, route = tsp_bruteforce(matrix)
assert cost == 80
assert route[0] == route[-1] == 0
assert set(route[:-1]) == {0, 1, 2, 3}
~~~

**Why is this optimal?** Every valid tour can be represented by fixing start vertex 0 and ordering the remaining cities; all orderings are traversed. The selector retains the smallest cost seen. Since every valid tour under the model has been examined, the result is optimal.

Computing one tour’s total cost takes \(O(n)\). With \((n-1)!\) tours, an upper bound is **\(O(n(n-1)!)\)** basic operations and auxiliary memory is around **\(O(n)\)** excluding the matrix. Increasing n by just a few units multiplies the candidate count dramatically. This is a good verification baseline for **small n**, not a suitable implementation for a routing service with thousands of stops.

For a symmetric matrix, a forward tour and its reverse have the same cost; you can reduce duplicate work using a symmetry rule if you prove the reduction drops no optimal solution. If switching to asymmetric TSP or graphs with forbidden edges, both candidates and the checker must be adjusted; not all arguments carry over unchanged.

### 6.2. Why Is an Oracle Useful Even When Optimizing with Another Algorithm?

Better TSP approaches may use **dynamic programming over subsets**, **branch-and-bound**, **edge-exchange heuristics**, or approximation algorithms under restricted variants. For small n, the brute-force solution serves as a benchmark to:

- Verify another algorithm **never reports a cost smaller than the known optimum** on the exact same problem.
- Detect when a new algorithm returns a route that **misses vertices**, **repeats vertices**, or **fails to return to the start**.
- Measure the **optimality gap** for a heuristic, e.g. \((\text{heuristic cost} - \text{OPT})/\text{OPT}\) when OPT > 0.
- Generate reference data for regression tests when changing data structures or cost calculations.

However, if the baseline and the new algorithm use **different cost models**—for example, straight-line distance versus real-world travel time with traffic—they **cannot be compared as the same optimization problem**.

## 7. Search Space Shapes and Brute-Force Cost

### 7.1. Count Candidates Before Coding

The search space determines initial feasibility:

| Candidate Structure | Common Count | Example |
| --- | --- | --- |
| One element out of n elements | \(n\) | Find an element satisfying a predicate |
| One pair with **distinct indices, unordered** | \(\binom n2 = n(n-1)/2\) | Two Sum, choosing two positions |
| Each element chosen or skipped | \(2^n\) | Subset Sum, feature selection |
| Choosing exactly k elements, unordered | \(\binom nk\) | Choosing k sensors out of n locations |
| Ordering n distinct elements | \(n!\) | Enumerating task execution orders |
| String of length n over an alphabet of b symbols | \(b^n\) | Generating all codes of length n |
| Choosing one of b branches at each depth d | \(b^d\) | Search tree without pruning |

Total runtime is not simply the candidate count: if there are \(N\) candidates and each takes \(C(n)\) to generate and check, total cost can be **\(O(N\cdot C(n))\)**. With lazy iteration (generators), memory can be much smaller than **storing all N candidates**.

### 7.2. Feeling the Growth Rate

| n | \(n(n-1)/2\) | \(2^n\) | \(n!\) |
| ---: | ---: | ---: | ---: |
| 5 | 10 | 32 | 120 |
| 10 | 45 | 1,024 | 3,628,800 |
| 20 | 190 | 1,048,576 | 2,432,902,008,176,640,000 |
| 30 | 435 | 1,073,741,824 | ≈ 2.65 × 10^32 |

The numbers above are **candidate counts**, not actual seconds or memory size. Each candidate also incurs checking cost; Python has object creation and function call overhead different from C++; disk reads, network calls, or database queries carry far higher latency.

### 7.3. Why a Short Measurement Does Not Prove Big-O

If code takes 2 ms for n = 10 and 4 ms for n = 20, that is not enough to conclude it is linear: sizes are too small, and startup time, caches, OS scheduling, and input data can dominate the measurement. **Asymptotic complexity** is a mathematical argument about step counts as n grows under a computational model; a **benchmark** measures execution behavior on a specific machine and dataset.

Both types of evidence complement each other: **proofs** predict growth bounds; **measurements** tell whether the actual program meets latency/memory requirements in its target environment.

## 8. From Brute Force to Backtracking, Branch-and-Bound, and Dynamic Programming

### 8.1. Decision Tree Instead of a Candidate List

A brute-force solution can generate candidates by traversing a **choice tree**. For Subset Sum, at depth i we decide to **take** or **skip** element i:

~~~mermaid
flowchart TD
    A["Start: no elements considered"] --> B["Take element 0"]
    A --> C["Skip element 0"]
    B --> D["Take element 1"]
    B --> E["Skip element 1"]
    C --> F["Take element 1"]
    C --> G["Skip element 1"]
    D --> H["... continue to leaves"]
    E --> H
    F --> H
    G --> H
~~~

If we traverse the entire tree without discarding branches, we still examine all choices, equivalent to enumerating \(2^n\) subsets. However, the tree representation allows stopping a branch early if we have a **proof about all remaining solutions in that branch**.

### 8.2. Pruning Without Losing Solutions

For example, with **all elements non-negative** and `target >= 0`, if the selected sum already exceeds target, adding more elements cannot reduce the sum. We can prune the branch:

~~~python
def subset_sum_nonnegative(
    nums: list[int], target: int
) -> list[int] | None:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Only accepts non-negative integers and target >= 0")

    selected: list[int] = []

    def dfs(i: int, total: int) -> list[int] | None:
        if total == target:
            return selected.copy()
        if i == len(nums) or total > target:
            return None

        # Branch choosing nums[i].
        selected.append(i)
        result = dfs(i + 1, total + nums[i])
        selected.pop()
        if result is not None:
            return result

        # Branch skipping nums[i].
        return dfs(i + 1, total)

    return dfs(0, 0)


assert subset_sum_nonnegative([4, 6, 9], 10) == [0, 1]
assert subset_sum_nonnegative([4, 6, 9], 7) is None
assert subset_sum_nonnegative([], 0) == []
~~~

The condition `total > target` is **valid pruning thanks to the non-negative domain**. If you remove the precondition check and run the same code with negative numbers, valid solutions can be missed. For some inputs, pruning cuts away many branches; yet the worst case can still grow exponentially.

The function returns a valid witness and does not guarantee matching the exact index list of the bitmask baseline. When cross-checking the two functions, compare **whether a solution exists** and **verify the witness sum**, rather than necessarily comparing index lists directly.

### 8.3. Branch-and-Bound for Optimization Problems

In **branch-and-bound**, we maintain the cost of the best feasible solution found so far (*incumbent*) and compute a **lower bound** on the smallest cost a branch could possibly achieve. For a **minimization** problem, if:

\[
\operatorname{lowerBound}(\text{branch})
\ge \operatorname{cost}(\text{best}),
\]

then the branch **cannot produce a solution with strictly smaller cost** than best, so it can be pruned if you only need the **optimal value and any optimal solution**. If the problem also specifies a **tie-breaking order**, pruning a branch that could achieve **equal cost with higher priority** must be analyzed separately.

For TSP with **non-negative edge weights**: the cost of the edges already traversed is a simple lower bound on the final cost, because untraversed edges cannot decrease the cost. A stronger lower bound can include the minimum required cost of untraversed segments, provided it is proved never to exceed the best feasible completion cost from that branch.

**Do not use an arbitrary heuristic estimate as a mathematical bound.** If the “lower bound” can actually be **larger** than the best completion cost, the algorithm will prune away the optimal solution.

### 8.4. Dynamic Programming: Never Recompute the Same State

Tree-based brute force may repeatedly solve **equivalent subproblems**. For instance, in Subset Sum, the state \((i,\text{remaining})\) represents “from element i onward, what remaining sum must be reached?”. If multiple paths arrive at the same state, we can **memoize** the result instead of recomputing it.

Dynamic programming requires identifying **sufficient state information**: two paths can only share a result if they face the exact same continuation subproblem under the specification. Omitting a variable that affects future choices can cause the memo table to return wrong results, even if the program runs very fast.

### 8.5. Do Not Confuse the Strategies

| Strategy | Main Difference | Preserves Optimality / Completeness? |
| --- | --- | --- |
| Full brute force | Examines all relevant candidates | Yes, if generator and checker are correct |
| Backtracking | Builds candidates branch by branch, undoing choices | Can preserve them if no valid branch is pruned |
| Branch-and-bound | Prunes branches using provable bounds | Preserves optimality if the bound is valid |
| Dynamic programming | Merges identical subproblem states | Yes, if states and recurrence are correct |
| Greedy | Makes local decisions by a rule | Optimal only for problems with an appropriate proof |
| Heuristic | Finds a good candidate within a budget | No default optimality guarantee |
| Random search | Samples candidates randomly | Not complete unless the entire space is covered |

The common thread of optimization is **eliminating unnecessary trials**. Every elimination needs a justification: a bound, a data structure, state memoization, or a mathematical property; without justification, “optimizing” can silently trade away correctness.

## 9. Baseline, Reference Implementation, and Test Oracle

### 9.1. Three Roles That Do Not Fully Overlap

A **performance baseline** is a method serving as a benchmark for runtime, memory, or solution quality. A **reference implementation** is an implementation considered compliant with the specification, usually prioritizing clarity. A **test oracle** is the mechanism that determines the **expected output / correctness condition** for a test case.

A verified brute-force algorithm can serve as both baseline and oracle on small inputs. Yet the three concepts are not always identical:

| Role | Purpose | Example |
| --- | --- | --- |
| Performance baseline | Measure whether a new version is faster | Linear search vs. hash lookup |
| Quality baseline | Measure improvement on a quality metric | Initial greedy vs. new heuristic |
| Correctness reference | Keep an easy-to-follow solution matching the spec | Two-loop Two Sum |
| Independent oracle | Verify a test case's answer | Hand calculation, proof, small brute-force solution |
| Witness checker | Confirm **output validity** | Verify index set and sum equal target |

A witness checker can only tell whether **a returned answer has the right type and is valid**; it does not prove that **no better answer exists** or that **no answer exists** when the algorithm returns `None`. That is why an exact brute-force solution is valuable on small inputs.

### 9.2. The Baseline Must Also Be Tested

Short code does not mean bug-free code. Typical bug sources:

- Forgetting the empty set, first/last elements, or single-element inputs.
- Confusing `i != j` with `a[i] != a[j]`.
- Failing to check all edges or hard constraints when evaluating a candidate.
- Wrongly initializing `best = 0` when costs can be negative or no solution has been found yet.
- Merging two solutions with different ordering under an invalid rule.
- Using `if result:` and mistaking `[]` for “no solution.”
- Miscalculating the objective function, especially the return leg of a tour.
- Generating candidates from data unintentionally mutated during iteration.

A strong reference requires an **independent specification**, **correctness reasoning**, and **boundary tests**. If the baseline and the new algorithm share the same buggy cost helper, matching outputs can still be **equally wrong**.

### 9.3. Semantic Correctness vs. Byte-for-Byte Equality

If a problem only requires **any** shortest path, two valid answers may visit different vertices while having the same optimal total cost. Comparing two vertex lists with `==` will report a mismatch even though both are right.

For problems with multiple valid solutions, check:

1. Does the solution have the **valid domain and structure**?
2. Are all **feasibility constraints** satisfied?
3. Does the cost equal the **oracle's OPT**, if optimality is required?
4. If a tie-breaking priority rule exists among equally good solutions, is it respected?

For Two Sum in Section 4, because the contract specifies the lexicographically smallest pair, you can compare two tuples directly. But when changing the contract to “any valid pair,” direct equality is no longer the appropriate criterion.

## 10. Differential Testing: Using a Baseline to Verify a Fast Algorithm

### 10.1. What Is Differential Testing?

**Differential testing** runs multiple implementations of the **same specification** on identical inputs and looks for discrepancies in results or behavior. The assumption is that one simple implementation has been thoroughly vetted and serves as the **reference**; any difference signals something to investigate.

For Two Sum specified with a unique lexicographically smallest output:

~~~python
from itertools import product

for n in range(6):  # Lengths from 0 to 5.
    for values in product(range(-2, 3), repeat=n):
        data = list(values)
        for target in range(-4, 5):
            expected = two_sum_brute(data, target)
            actual = two_sum_hash(data, target)
            assert actual == expected, (data, target, expected, actual)
~~~

The snippet tests **all** lists of length 0–5 over the value domain \(-2,-1,0,1,2\), along with targets in \([-4,4]\). The number of lists is:

\[
\sum_{n=0}^{5}5^n = 3906,
\]

and the total test cases including target is \(3906\times 9=35\,154\). This is **exhaustive testing of a small finite domain**, not an empirical proof for all integer lists of arbitrary length.

### 10.2. Add Independent Condition Checks

If you only cross-check two functions that share the same bug, tests will still pass. Add a **witness checker** independent of how either algorithm is implemented:

~~~python
def valid_two_sum_answer(
    a: list[int], target: int, answer: tuple[int, int] | None
) -> bool:
    if answer is None:
        return True  # Syntax check only; does not prove no pair exists.

    if not isinstance(answer, tuple) or len(answer) != 2:
        return False
    i, j = answer
    return (
        isinstance(i, int)
        and not isinstance(i, bool)
        and isinstance(j, int)
        and not isinstance(j, bool)
        and 0 <= i < j < len(a)
        and a[i] + a[j] == target
    )


sample = [1, 4, 2, 5]
answer = two_sum_hash(sample, 6)
assert valid_two_sum_answer(sample, 6, answer)
assert answer == two_sum_brute(sample, 6)
~~~

`valid_two_sum_answer` **deliberately does not** conclude `None` is correct: when no witness is returned, only exhaustive search or a non-existence proof confirms it. Nor does it check the **smallest pair** rule; that is compared against the reference. Do not claim capabilities beyond what an oracle actually checks in its name or description.

### 10.3. What to Do When Outputs Differ

A discrepancy can be caused by:

1. **A bug in one of the branches** of either algorithm.
2. **An underspecified contract**: one function returns the first solution found, another returns the fewest elements.
3. **Invalid input** or unnormalized types/values.
4. **Different handling of exceptions**, `None`, overflow, Unicode, or floating-point numbers.
5. **Same semantics but different representation**: element ordering, JSON string, or vertex naming may differ.

Save the **minimal failing input** along with the code version, then verify by independent reasoning. Do not “patch one function to print the same string” before determining which behavior is actually right.

## 11. Property-Based and Metamorphic Testing When Oracles Are Expensive

### 11.1. Output Properties Can Be Cheaper to Check Than Finding an Output

For a Subset Sum witness `indices`, you can verify:

~~~python
def valid_subset_witness(
    nums: list[int], target: int, indices: list[int]
) -> bool:
    if any(type(i) is not int for i in indices):
        return False
    if len(set(indices)) != len(indices):
        return False
    if not all(0 <= i < len(nums) for i in indices):
        return False
    return sum(nums[i] for i in indices) == target


nums = [6, -5, 3]
result = subset_sum_bruteforce(nums, 1)
assert result is not None
assert valid_subset_witness(nums, 1, result)
~~~

Checking a **given solution** is usually cheaper than **finding a solution**. However:

- If the function returns `None`, a witness checker does not prove “no solution exists.”
- For optimization problems, checking “valid solution” does not prove “optimal solution.”
- Some problems make even verification or objective evaluation hard; do not assume every problem has a cheap oracle.

Therefore, layer your checks: **format check → constraint check → quality check → optimality check** where grounded.

### 11.2. Metamorphic Testing: Transforming Inputs While Knowing Output Relations

When no oracle gives the concrete answer, you may still know **relations across runs**. This is **metamorphic testing**.

For Two Sum over integers with the smallest-index-pair rule:

- Adding the same constant c to **every element** and adding **2c** to target leaves the valid index pairs unchanged.
- Negating every element and target leaves the valid index pairs unchanged.
- Permuting elements preserves **solution existence**, though the **returned index pair may change** because positions shifted.

~~~python
a = [-3, 1, 7, 5, 9]
target = 6
original = two_sum_brute(a, target)

for c in (-5, 0, 10):
    translated = [x + c for x in a]
    assert two_sum_brute(translated, target + 2 * c) == original
    assert two_sum_hash(translated, target + 2 * c) == original

negated = [-x for x in a]
assert two_sum_brute(negated, -target) == original
~~~

These relations have a **mathematical basis**: \((a_i+c)+(a_j+c)=a_i+a_j+2c\), so a pair matches the old target if and only if it matches the shifted target. Hence the entire set of valid pairs remains identical, including the smallest pair.

Do not invent a metamorphic relation just because it sounds plausible. For example, **adding a new element** might create a valid pair with an earlier index i than the old pair; under lexicographical ordering, the output can change.

### 11.3. Randomized Test Data and Its Limits

After exhaustively testing small domains, you can generate many inputs with a fixed seed to broaden coverage, for example:

~~~python
import random

rng = random.Random(2026)
for _ in range(1000):
    n = rng.randrange(0, 25)
    data = [rng.randint(-100, 100) for _ in range(n)]
    target = rng.randint(-200, 200)

    assert two_sum_hash(data, target) == two_sum_brute(data, target)
~~~

**A seed enables reproducibility**, not a proof for all n and all values. Also intentionally test:

- n = 0, 1, 2.
- Data with many duplicate values.
- No solution, exactly one solution, and multiple solutions.
- Negative numbers, 0, positive numbers, and extreme values in the allowed domain.
- Sorted inputs, reverse-sorted inputs, constant arrays, or inputs adversarial to optimization assumptions.

If a bug is found, **shrink the counterexample**: drop unnecessary elements, reduce magnitudes, reduce n, or isolate the bug trigger. A tiny counterexample like `[3,3]` usually explains a duplicate-index bug far better than a 10,000-element list.

### 11.4. Why Oracle Independence Matters

Two algorithms can share the **same flawed candidate filter**. If both skip the empty set or both misinterpret “must pick at least two indices,” their outputs may agree completely while violating the specification.

To reduce the risk of “failing together,” combine:

1. Proofs using invariants or combinatorial analysis.
2. Hand-calculated test cases with known answers.
3. Witness checkers written directly from the problem definition.
4. A baseline with an implementation structure different from the optimized algorithm.
5. Metamorphic testing with independent mathematical relations.
6. Integration tests at data-type, I/O, and state boundaries.

No single form of testing replaces the others.

## 12. Fair Benchmarking: How to Compare Speed Properly

### 12.1. Distinguish Correctness Tests from Performance Tests

A **correctness test** asks whether the algorithm returns the right result under specified conditions. A **performance test** asks how much time, memory, I/O, or CPU it takes on a specific machine and dataset. Running fast does not make a wrong algorithm right.

For valid benchmarks:

- Keep the **problem semantics** and inputs identical, comparing only solutions with grounded correctness.
- Separate **data generation time**, **solving time**, and **output formatting time** if measuring the algorithm.
- Use multiple values of n and varied input shapes; for brute force with early exit, include **easy**, **worst-case**, and **representative** cases.
- Repeat multiple times and inspect the **median**, distribution, and variance; never cherry-pick the single best number.
- Record environment versions, configuration, dataset sizes, seeds, and execution commands.
- Measure **peak memory** when using hash tables, DP tables, or storing many candidates; do not compare runtime alone.

An example using `time.perf_counter` and `statistics.median` in Python:

~~~python
from statistics import median
from time import perf_counter


def median_seconds(operation, repeats: int = 7) -> float:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    times: list[float] = []

    # Warm-up in the same test context.
    operation()
    for _ in range(repeats):
        start = perf_counter()
        operation()
        times.append(perf_counter() - start)
    return median(times)


for n in (20, 100, 500, 2000):
    values = list(range(n))
    target = -1  # No pair: brute force must check everything.

    assert two_sum_brute(values, target) is None
    assert two_sum_hash(values, target) is None

    brute_time = median_seconds(
        lambda: two_sum_brute(values, target)
    )
    hash_time = median_seconds(
        lambda: two_sum_hash(values, target)
    )
    print(n, brute_time, hash_time)
~~~

This is an **illustrative benchmark script**, with no pre-assumed output timings. Measurements in Python are also affected by interpreter overhead, GC, caches, scheduling, and system load; multiple runs in a stabilized environment are needed when evaluating production performance.

### 12.2. Do Not Force the Baseline to Solve Oversized Inputs

If a brute-force algorithm has \(2^{50}\) candidates, running it just to “get complete benchmark numbers” can exceed CPU, memory, or time limits. Instead:

1. Limit the baseline to sizes where it completes and report its **applicable range**.
2. Verify correctness against the baseline on a **small domain**, then evaluate the new algorithm on large inputs using additional **invariants/properties**.
3. Measure growth rate and compare against complexity analysis, but **never fabricate results** for unrun inputs.
4. Record **timeout / resource limit** as a distinct status, never converting it into “no solution exists.”

Setting test and benchmark budgets is an operational responsibility. A slow oracle should not cause a CI pipeline to run indefinitely.

### 12.3. Units of Comparison and I/O Transactions

In CPU-bound problems, you may compare comparisons, additions, or step counts. In databases, cost is often dominated by **query count, I/O, and locks**. In networking, **per-request latency** can outweigh local computation steps.

Do not compare “100 ms” with “10 ms” if one algorithm already has data cached while the other reads from disk, or if one performs validation while the other skips it. Align the **workload and included steps**.

### 12.4. Metrics to Report

| Category | Useful Metrics | Context to Disclose |
| --- | --- | --- |
| Correctness | Pass/fail counts, counterexamples, bug types | Data range and oracle used |
| Time | Median, percentiles, worst case | Hardware, versions, inputs |
| Memory | Auxiliary memory, peak memory | Measurement tool; whether input is included |
| Solution quality | Cost, gap to OPT | Objective function and valid domain |
| Scalability | Time vs. n and input shape | Model of n, test-case distribution |
| Stability | Variance across runs | Repeat count, seed, cache, system load |

Avoid citing a metric like “x times faster” without stating **on which dataset it was measured**. For algorithms with early exit, a good benchmark suite includes **no-solution**, **early-solution**, and **multiple-solution** cases.

## 13. Connections to Real-World Systems

### 13.1. Databases: Linear Scan vs. Index Lookup

Suppose you need to look up a user record by unique ID. A simple baseline **reads each record sequentially** and compares IDs; an optimized implementation may rely on a **B-tree or hash index** provided by the DBMS.

If both queries share the same filter predicate, data snapshot, comparison semantics, and `NULL` handling, they must return the **same record set**. Yet performance differs drastically because an index reduces pages read, whereas sequential scan can be appropriate when most rows are needed anyway.

When differential-testing queries, control:

- Identical dataset/snapshot; under concurrent transactions, two queries may observe different states.
- Identical `WHERE` clauses, `NULL` semantics, collation, and data types.
- Do not omit `ORDER BY` and expect fixed row order: SQL typically **does not guarantee result order** without explicit sorting.
- Distinguish **SQL result correctness** from **execution plan quality**.

This is an example of a baseline that **does not brute-force every possible configuration**: a linear scan can be a simple, exact solution whose cost scales linearly with record count.

### 13.2. Scheduling and Resource Allocation

When task counts are small, you can brute-force **permutations of execution order**, evaluate average waiting time or makespan, and pick the best order. With hundreds of tasks, n! is infeasible; you need priority rules, scheduling heuristics, pruned combinatorial optimization, or another model.

A small brute-force baseline remains useful to verify:

- Whether a heuristic respects **task dependency ordering**.
- Whether the algorithm uses a **valid resource count**.
- Whether an optimization actually reduces cost compared to a known optimum or merely speeds up by **ignoring constraints**.

Schedule validity is not identical to optimality. OS scheduling also involves preemption, interactive responsiveness, fairness, and real-time deadlines—not all goals reduce to a single cost function.

### 13.3. Networking: Simple vs. Optimized Delivery

Suppose you need to send data to multiple recipients. A baseline might send to each recipient sequentially and wait for acknowledgment; a new version might send **in parallel** or **batch requests**. Receiving the same payload is not enough to prove equivalent behavior: you must examine **ordering**, **timeouts**, **duplicates**, **idempotency**, and **delivery guarantees**.

In networking, a **higher-throughput** algorithm may issue many concurrent requests, increasing load or exposing race conditions. Latency baselines often need to simulate packet loss, jitter, retries, and overload, not just measure an in-memory loop.

### 13.4. Data Processing: Simple Reference to Catch Bugs

A data pipeline can start from a clear implementation: read records, normalize according to documented rules, filter, and sum in a loop. An optimized version may use **vectorization**, parallel processing, or distributed execution.

Cross-check **data types, missing-value rules, operation order, rounding, and duplicate handling**. Two floating-point sums computed in different orders may not match bit-for-bit due to the **non-associativity of floating-point addition**; in such cases, define whether a tolerance is acceptable or exact arithmetic is required.

**General lesson:** when moving from a small in-RAM algorithm to an application involving CPU, disk, network, and databases, a baseline is still needed, but the specification must cover behaviors beyond a single function's return value.

## 14. Practical Workflow: Build a Baseline and Optimize Without Losing Correctness

### Step 1 — Lock Down the Specification

Write down inputs, outputs, no-solution cases, comparison criteria, and resource limits. Specify:

- Whether the domain allows **negative numbers**, 0, duplicates, or missing values.
- Whether the solution must be **unique**, **any valid solution**, or **optimal**, and whether there is a **tie-break**.
- How large the input can get; whether n measures **element count**, **bit length**, **vertex/edge count**, or another metric.
- Whether approximation error is acceptable; if so, how quality is measured.

You cannot prove an algorithm correct if the problem statement shifts silently between versions.

### Step 2 — Define Candidates and a Single-Candidate Checker

Before searching, write a function or description for **checking feasibility**. For schedules, check non-overlapping resources; for subsets, check the sum; for tours, check full vertex coverage and cycle closure; for index pairs, check `i < j` and the sum.

If you cannot clearly write how to check a candidate, that usually signals the **specification is not concrete enough**.

### Step 3 — Build the Simplest Provable Baseline

Choose a **complete** candidate generator: nested loops for pairs, bitmasks for subsets, permutations for orderings, DFS for paths or state trees. Do not add clever pruning yet. Separate clearly:

~~~text
generate_candidates()
is_feasible(candidate)
evaluate(candidate)
select_best(candidate, best)
~~~

This is a diagram of responsibilities, not necessarily four literal function names in every program. For single-witness search, you can return early; for optimization, keep a consistent comparison rule.

### Step 4 — Prove Correctness

Check:

1. **No omission:** does every potential solution appear or have a valid representative?
2. **No false acceptance:** can a candidate violating constraints be returned?
3. **No missed better solution:** does the update rule examine every opportunity for improvement?
4. **Termination:** is the candidate space finite and does the loop actually reach the end?
5. **Edge cases:** empty input, size 1, no solution, multiple solutions, duplicate values?

If discarding symmetric candidates, prove that each equivalence class retains at least one representative and that the objective remains invariant under the symmetry transformation.

### Step 5 — Build Trustworthy Small Test Cases

Create hand-verifiable examples; exhaustively test small finite domains when affordable. For optimization problems, include cases where **obvious greedy choices fail** so the baseline does not accidentally test only trivial cases.

Store inputs and expectations as reproducible tests. Avoid generating expected answers using the **exact same algorithm** under test.

### Step 6 — Optimize with Justification

Locate bottlenecks through analysis or measurement:

- Repeatedly comparing many pairs? → Consider a hash table or sorting.
- Repeatedly solving the same subproblem states? → Memoization / dynamic programming.
- Exploring branches that cannot improve? → Pruning / branch-and-bound with a proof.
- Creating many intermediate objects? → Use generators or reuse buffers.
- Many disk/network round trips? → Consider batching and indexing, with semantic checks.

At this step, every change must have a **correctness rationale** and a **cost hypothesis**.

### Step 7 — Cross-Check and Measure

Run both implementations on the same small domain, compare output semantics and verify witnesses; once passing, benchmark on representative datasets. Measure auxiliary memory, error handling, stability, and no-solution cases.

When the baseline is too slow for large inputs, keep it as a **small-scale oracle**, combined with independent property checks for large inputs rather than running brute force indefinitely.

### Step 8 — Document Limits and Applicability

A solid algorithm description states: input requirements, no-solution behavior, where correctness was proved, complexity bounds, auxiliary memory, measurements performed, and situations where the optimized version may still be unsuitable. This brings algorithm design into responsible software engineering.

## 15. Common Pitfalls When Using Brute Force as a Baseline

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Assuming “brute force is always right” | Can miss candidates or check wrongly | Prove **completeness + validity + selection rule** |
| Forgetting `i < j` in Two Sum | Reuses one element twice or makes invalid pairs | Loop j from i + 1 |
| Conflating duplicate values with the same index | Misses pair `[3, 3]` for target 6 | Distinguish **index** from **value** |
| Using `if answer:` to check subset existence | Empty solution `[]` is treated as non-existent | Use `is not None` |
| Returning first feasible solution in optimization | First solution may not minimize cost | Maintain best and check all improvements |
| Evaluating the wrong objective function | Optimizes the **wrong problem** | Write an independent cost checker |
| Pruning on `sum > target` with negative numbers | Loses solutions compensated by negatives | Record preconditions and prove pruning |
| Pruning with an “estimate” that is not a valid bound | Can discard the optimal solution | Use a proved lower/upper bound |
| Comparing full solution arrays when ties are allowed | False failure between two valid answers | Check feasibility and objective per spec |
| Sharing the same buggy helper in baseline and new code | Both fail identically and still match | Hand-calculated tests and independent checks |
| Measuring once on small n and claiming Big-O | Noise and constants mask growth rate | Theoretical analysis, multiple n and shapes |
| Running unbounded brute force in CI pipelines | Can exhaust time/CPU/RAM | Bound sizes, set deadlines, report timeouts |
| Comparing on input mutated by one function | Inputs are no longer independent | Use immutable data or controlled copies |
| Passing floats and expecting exact equality | Rounding and NaN break assumptions | Define numeric domain and comparison criteria |
| Using live cache/DB at two times as an oracle | State drift causes non-algorithmic diffs | Fix snapshot and test conditions |

## 16. Guided Practice Exercises

### Exercise 1. Test Two Sum Across All Edge Cases

**Prompt:** Consider the brute-force and hash-table functions from Section 4. Write tests for empty list; single element; duplicate values; no solution; multiple solutions; negative numbers and 0.

**Hint:**

~~~python
cases = [
    ([], 0, None),
    ([5], 10, None),
    ([5, 5], 10, (0, 1)),
    ([1, 2], 10, None),
    ([1, 4, 2, 5], 6, (0, 3)),
    ([-3, 1, -2, 4], 1, (0, 3)),
    ([0, 0, 0], 0, (0, 1)),
]

for a, target, expected in cases:
    assert two_sum_brute(a, target) == expected
    assert two_sum_hash(a, target) == expected
~~~

**Question:** If the lexicographically smallest pair requirement is dropped, how must testing change? **Guiding answer:** check that the returned pair is valid and that solution existence matches, without requiring identical tuples when multiple pairs exist.

### Exercise 2. Add Pruning to Subset Sum

**Prompt:** Modify the Subset Sum brute-force approach to accept only non-negative integers and apply backtracking that prunes branches once the sum exceeds target.

**Hint:** Use `subset_sum_nonnegative` in Section 8 as a reference. Test `target == 0`, empty input, and 0 values. Construct a counterexample when the non-negativity precondition is dropped (e.g., `[6,-5]`, target 1). Explain why pruning is valid **thanks to the domain assumption**.

### Exercise 3. Optimize Pair Finding After Sorting

**Prompt:** Design a Two Sum solution by **sorting `(value, index)` pairs** and using two pointers. State its complexity bounds.

**Hint:** Sorting takes \(O(n\log n)\), and the two-pointer scan takes \(O(n)\). Do not forget **original indices** and **tie-break** rules. A basic two-pointer scan may return a valid pair that is not lexicographically smallest; if the problem requires that specific pair, extra selection logic is needed.

### Exercise 4. Count Tours Instead of Hand-Trying

**Prompt:** For TSP with fixed start city 0, how many city orderings exist for n = 5, 8, and 11?

**Answer:** The number of permutations to consider is \((5-1)! = 24\), \((8-1)! = 5,040\), and \((11-1)! = 3,628,800\), respectively. Each tour also incurs edge summation cost. Explain why n grows linearly while tour count explodes rapidly.

### Exercise 5. Verify an Algorithm Returning a Different Answer from the Oracle

**Prompt:** A problem only asks for **any** subset whose sum equals target. The baseline returns `[0,2]`, and the new algorithm returns `[1,3]`; both have the correct sum. Is the new algorithm wrong?

**Hint:** Do not conclude from the two lists being different. Check that both have valid/distinct indices summing to target, and verify whether the specification requires optimality or a tie-breaking order. If any witness suffices, both can be correct.

### Exercise 6. Design a Bound for an Optimization Branch

**Prompt:** In TSP with all non-negative edge costs, a branch currently under exploration has accumulated cost 120; the best complete solution known has cost 100. Can you prune this branch?

**Hint:** Yes, if you only need cost optimality and remaining edges cannot decrease the total. The branch's completion cost is at least 120, so it cannot improve upon best = 100. If negative edges exist, this argument is no longer automatically valid.

### Exercise 7. Design a Reproducible Benchmark

**Prompt:** Propose a benchmark table for Two Sum at n = 50, 200, 1000, 5000 across three input shapes:

1. A solution exists immediately at pair `(0,1)`.
2. No solution exists.
3. Multiple solutions distributed through the list.

**Hint:** Record seed, Python version, machine specs, repeat count, median runtime, memory, and correctness status. Avoid using a single run to claim “faster in all cases.”

### Exercise 8. Recognize a Baseline That Is Not an Exact Oracle

**Prompt:** A shortest-job-first heuristic yields schedules with low total waiting time on test datasets. Should that heuristic be used as an **optimality oracle** for all datasets?

**Hint:** No. A greedy rule may be optimal under specific assumptions, but with priorities, deadlines, multiple machines, or task dependencies, it must be re-analyzed. Without a proof, use it only as a **quality/performance baseline**, not as an “optimal truth” oracle for every input.

## 17. Self-Assessment: Questions and Answers

**1. Are brute force and baseline the same concept?**  
No. Brute force is a candidate-enumeration method; a baseline is a reference for comparison. A baseline may be brute force, another simple exact algorithm, or a heuristic depending on the comparison goal.

**2. What conditions make a brute-force algorithm yield an optimal solution?**  
Missing no potentially optimal candidate, checking feasibility accurately, computing the objective function properly, and selecting the best candidate according to the defined rule.

**3. With n elements, how many index subsets exist?**  
\(2^n\). Elements with equal **values** are still treated as distinct **positions** when the problem selects by index.

**4. Why is `if result:` wrong when checking whether Subset Sum has a solution?**  
Because the empty list `[]` can be a valid solution for target 0 yet evaluates as falsy; it must be distinguished from `None`.

**5. Why might a Two Sum hash-table algorithm return a different pair from a nested-loop solution?**  
Because search orders differ; if the priority rule requires the lexicographically smallest pair, you must preserve that rule explicitly.

**6. When is it safe to prune if the current sum exceeds target?**  
When there is a proof that remaining choices **cannot reduce the sum enough to return to target**, such as when all unexamined values are non-negative in an additive model.

**7. Does a valid solution prove optimality?**  
No. Optimality requires comparison against all feasible possibilities or an equivalent bound/proof.

**8. Does differential testing replace a correctness proof?**  
No. It checks only the tested inputs; two implementations can still fail identically or miss untested cases.

**9. When a baseline times out, can we conclude “no solution exists”?**  
No. A timeout means **running out of computational budget**, which differs from the mathematical result “no solution exists.”

**10. Why must the specification be aligned before comparing runtimes?**  
Because if one algorithm skips validity checks or solves a different problem, running faster does not demonstrate any meaningful improvement.

## 18. Conclusion: Simple Solutions Are Tools for Thinking and Verification

**Brute force** provides a systematic way to find solutions by checking all candidates against the specification. It is especially useful on **small inputs**, when clarifying problem structure, finding counterexamples, checking optimality, or building a simple reference implementation.

A **baseline** turns algorithm optimization into a verifiable workflow: start with a reliable solution, identify costs, introduce improvements, cross-check outputs, and re-measure performance. Yet a baseline is **not automatically correct**: it still requires reasoning about completeness, feasibility, the objective function, and edge cases. Nor is a baseline an absolute oracle if both implementations share a flawed assumption.

As input size grows, apply hash tables, divide and conquer, properly pruned backtracking, dynamic programming, branch-and-bound, or heuristics/approximations as requirements dictate. **Never silently trade away correctness for speed.** For any new algorithm, maintain differential testing on small domains, property checks on large domains, and a clear distinction between **complexity proofs** and **measurements on real machines**.

These principles connect algorithm design to the broader foundations of computer science: logic articulates correctness conditions; information representation shapes input data; data structures alter access costs; complexity predicts growth rates; and operating systems, networks, and databases determine real-world costs and operational risks.
