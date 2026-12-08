# Best Case, Worst Case, Average Case, and Expected Cost

An algorithm can be very fast on one input yet slow on another. Even on **the exact same input**, an algorithm using randomness can take a different number of steps across runs. Therefore, saying "the algorithm has complexity `O(n)`" is only truly useful when we know **which resource is measured, under what conditions, and with what kind of guarantee**.

This lesson belongs to the **Specifications and Costs** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; teaches how to define **invariants**, analyze **time and memory**, and pick the right data structure for a problem. Here we focus on four cost perspectives—**best case**, **worst case**, **average case**, and **expected cost**—and distinguish them from **amortized cost**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Clearly specify input size, basic operations, and the resource under analysis.
2. State best-case, worst-case, average-case, and expected costs accurately in words and notation.
3. Explain why **average-case analysis requires an assumed input distribution**.
4. Distinguish randomness from the **input** vs. randomness inside the **algorithm**.
5. Avoid confusing **average/expected** cost with **amortized** cost when analyzing hash tables, heaps, or dynamic arrays.
6. Select the right type of guarantee for a system's response-time and memory requirements.

## 2. Before examining "cases," specify how to measure

Typically, `n` denotes input size: array length, keys in a hash table, nodes in a tree, etc. For graphs, a single parameter can be insufficient, so we usually use **`V` for vertex count** and **`E` for edge count**.

We must also pick a **cost model**. We can count comparisons, element accesses, insertions/deletions, hash computations, or basic machine steps. For example, linear search in an array is usually analyzed by key comparisons; graph BFS is usually analyzed by vertices and edges processed.

Saying an operation has constant cost relies on a specific assumption. If keys are very long strings, hashing and comparing two keys can take time proportional to **key length**, not automatically `O(1)`. If data resides on disk or across a network, access costs also differ from an in-RAM model.

For time, `T(x)` denotes the units of work required to process a concrete input `x`. When an algorithm uses internal randomness, we may write `T(x, r)`, where `r` represents the random choices made during that run.

| Aspect to clarify | Example |
|---|---|
| What does size `n` represent? | Number of elements in the array being searched |
| What conditions define valid inputs? | Is the array sorted or unsorted; are duplicate keys allowed? |
| What is the unit of cost? | Number of comparisons between keys and the target value |
| What source of randomness is considered? | Query distribution; or random pivot selection |
| What guarantee is being made? | Maximum steps; average steps; maximum auxiliary memory |

**Big-O does not mean worst case.** The notation `O(f(n))` gives an **asymptotic upper bound** on a cost function: for sufficiently large `n`, the function does not exceed a constant multiple of `f(n)`. `Θ(f(n))` gives a **tight** bound (both upper and lower of the same order); `Ω(f(n))` gives an asymptotic lower bound. We can say "**best case** is `Θ(1)`" or "**expected cost** is `O(n)`"; asymptotic notation and case selection are **two independent axes of description**.

## 3. Four perspectives on cost

### 3.1. Best case

This is the **minimum** cost among all valid inputs of the same size. For a deterministic algorithm, let `Iₙ` be the set of valid inputs of size `n`:

\[
B(n)=\min_{x\in I_n} T(x).
\]

For example, linear search finding the target at the very first slot takes **one comparison**: best case `Θ(1)`. That is a possibility, **not a promise** that every query will be fast. A "lucky" input may also be rare in practice.

### 3.2. Worst case

This is the **maximum** cost across valid inputs of the same size:

\[
W(n)=\max_{x\in I_n} T(x).
\]

In linear search, if the target sits at the end or is absent, we may have to compare all `n` elements: worst case `Θ(n)`. This guarantee is valuable when placing an **upper limit** on workload.

However, worst case does not indicate how frequently bad inputs occur. Two algorithms sharing a `O(n²)` worst case can behave very differently on typical data.

### 3.3. Average case

This is the **mean cost under a probability distribution over inputs**. Given a distribution `Dₙ` on inputs of size `n`:

\[
A_{D_n}(n)=\mathbb{E}_{x\sim D_n}[T(x)]
=\sum_{x\in I_n}\Pr_{D_n}(x)\,T(x).
\]

We must specify `Dₙ`: what percentage of queries succeed, are keys uniformly distributed, is data ordered, which values appear frequently? Without stating a distribution, claiming "average is `O(1)`" lacks foundation.

**Average case is not necessarily `(best + worst) / 2`.** We must compute a **probability-weighted mean** over all scenarios, not just the two extremes. Assuming "all inputs are equally likely" is sometimes convenient analytically, yet does not automatically match real-world data.

### 3.4. Expected cost

**Expectation** is a general probabilistic concept: the weighted average of a random variable. In algorithm analysis, the phrase **expected time/expected cost** is commonly used when an algorithm employs **internal randomness**. For a fixed input `x` and the algorithm's random choices `R`:

\[
\mathbb{E}_{R}[T(x,R)].
\]

A strong guarantee common to randomized algorithms is **worst-case expected cost across all inputs**:

\[
W_{\mathrm{exp}}(n)=\max_{x\in I_n}\mathbb{E}_R[T(x,R)].
\]

That means **for every input** of size `n`, averaging solely over the algorithm's random choices keeps cost within the stated bound. This is **not the same** as averaging over a favorable input distribution.

When **both the input and the algorithm** involve randomness, one can consider:

\[
\mathbb{E}_{x\sim D_n,\,R}[T(x,R)].
\]

Terminology note: mathematically, *average-case* is also an **expectation**—expectation over the input distribution. Thus, do not separate the two terms by a rigid rule like "average is probabilistic, expected is randomized." What matters is **stating clearly which source of randomness the expectation is taken over**.

### Quick comparison table

| Analysis type | Quantity examined | What must be known? | Question answered |
|---|---|---|---|
| Best case | Minimum across inputs | Valid input set and cost model | How favorable can a scenario be? |
| Worst case | Maximum across inputs | Valid input set and cost model | How much work can it take at most? |
| Average case | Expectation over **input distribution** | Probabilities of input types | Under the assumed input load, what is the average cost? |
| Expected cost of randomized algorithm | Expectation over **random choices** | Randomization rule, input considered | If run repeatedly on the same input, what is the mean step count? |

For a **deterministic** algorithm over the same input set, `B(n) ≤ A_D(n) ≤ W(n)` always holds for every distribution `Dₙ`. That does not mean the three must differ in order: all three may be `Θ(n)`, or best case may be `Θ(1)` while average and worst are `Θ(n)`.

## 4. Complete worked example: linear search in an array

Consider finding the first index of `target` in an `n`-element array. The algorithm compares elements sequentially and stops immediately upon finding a match.

```python
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


print(linear_search([7, 12, 4, 20, 9], 4))   # 2
print(linear_search([7, 12, 4, 20, 9], 99))  # -1
```

Assume each key comparison costs `1` unit. Then:

| Scenario | Comparisons |
|---|---:|
| Target is at the first slot | `1` |
| Target is at the `k`-th position (1-based) | `k` |
| Target is at the last slot | `n` |
| Target is not found | `n` |

Thus **best case is `Θ(1)`** and **worst case is `Θ(n)`**. To compute the average case, we must add a probabilistic model.

### Queries always succeed, positions uniformly distributed

Suppose the target definitely exists once, and each position from `1` to `n` has probability `1/n`. The expected number of comparisons is:

\[
\mathbb{E}[C]\;=\;\frac{1+2+\cdots+n}{n}
=\frac{n(n+1)}{2n}=\frac{n+1}{2}.
\]

For `n = 6`, successful searches take `1, 2, 3, 4, 5, 6` comparisons respectively, averaging `3.5`. As `n` grows, the average case under this assumption is **`Θ(n)`**, even though the constant factor is smaller than in the worst case.

### Including unsuccessful queries

Let `p` be the probability a query succeeds; **if it succeeds**, its position is uniformly distributed. Failure probability is `1-p`, requiring `n` comparisons on failure. Thus:

\[
\mathbb{E}[C]
=p\,\frac{n+1}{2}+(1-p)n.
\]

For example, with `n = 100` and `p = 0.8`, average cost is `0.8 × 50.5 + 0.2 × 100 = 60.4` comparisons. Changing the success rate changes the **expected value**, even when the algorithm and array size stay fixed.

If 90% of queries match at the first position and 10% scan to the end, expectation is `0.9 × 1 + 0.1 × n`, still **`Θ(n)`** for large `n`, yet very different from `(n+1)/2` at concrete sizes. Hence an "average" figure only makes sense alongside a **realistic workload model**.

## 5. When the algorithm itself uses randomness: randomized quicksort

Linear search above is **deterministic**: on the same input, it performs the exact same number of comparisons. By contrast, **randomized-pivot quicksort** can partition the array differently across runs, even on an unchanging input.

Idea: choose a random element as `pivot`, partition elements into smaller, equal, and greater than `pivot`, and recursively sort the smaller and greater groups.

```python
from random import choice

def randomized_quicksort(values):
    if len(values) <= 1:
        return values[:]

    pivot = choice(values)
    smaller = [x for x in values if x < pivot]
    equal = [x for x in values if x == pivot]
    greater = [x for x in values if x > pivot]

    return (randomized_quicksort(smaller)
            + equal
            + randomized_quicksort(greater))


print(randomized_quicksort([8, 1, 6, 3, 4]))  # [1, 3, 4, 6, 8]
```

This snippet prioritizes clarity: it allocates new lists at each step, so **auxiliary space differs** from an in-place quicksort. Assume element comparison costs `O(1)` and each pivot is drawn **uniformly at random** from the current group.

- If pivots consistently split into reasonably balanced halves, there are roughly `O(log n)` recursion levels, taking `O(n log n)` total time.
- If pivots repeatedly pick the minimum or maximum among distinct keys, one branch shrinks by one element per step, causing the `Θ(n²)` worst case.
- With uniformly random pivots, **expected** time is `Θ(n log n)` for every fixed input of `n` distinct keys under the standard comparison model. There is no need to assume the caller provides a randomly shuffled array.

This illustrates the distinction: **the worst case of a sequence of random choices** can still be `Θ(n²)`, while **the expectation over those choices** is `Θ(n log n)`. When saying "randomized quicksort runs in expected `O(n log n)`," clarify that the expectation is over pivot selection.

A deterministic variant—such as quicksort always picking the first element as pivot—can also be studied under the assumption that **the input is a uniform random permutation**. Its average-case complexity is then `Θ(n log n)`, yet **the source of probability is the input data**, not the algorithm. Both results look similar in form while offering different guarantees for a fixed input.

## 6. Applying these ideas to key data structures

### 6.1. Hash tables: fast in expectation, vulnerable to collisions

A **hash table** computes a storage or lookup slot via a hash function. When keys distribute sensibly, the table maintains a suitable **load factor**, and collisions are handled well, key lookup, insertion, and deletion typically have **`O(1)` expected/average cost**.

However, if many keys land in the same bucket and the structure must inspect colliding keys sequentially, an individual operation can take **`O(n)`** in the worst case. Never turn "lookup is usually `O(1)`" into "lookup is always `O(1)`."

An accurate phrasing is:

> Under the assumed hashing model and load-factor management, key lookup takes `O(1)` expected time; collision resolution can cause worst-case cost up to `O(n)`.

If a system stores `n` product IDs and handles `q` existence queries by ID, using a hash table can take **`O(n)` expected** time to build and **`O(q)` expected** time to serve queries—total **`O(n+q)` expected**, trading **`O(n)` extra memory**. Linearly scanning an array can cost up to `O(nq)` under repeated worst-case queries. Still, the practical choice depends on how frequently data mutates, ordering needs, and hashing assumptions.

### 6.2. Sorted arrays and binary search

Binary search has:

- **Best case `Θ(1)`**: the very first probed element is the target.
- **Worst case `Θ(log n)`**: each comparison eliminates roughly half the remaining range until found or empty.
- **Average case `Θ(log n)`** assuming successful queries are uniformly distributed over positions in an array of `n` distinct keys.

For these bounds to hold, the array must already **be sorted** and support `O(1)` indexed access. If data is unsorted for a single search, include the initial sorting cost (typically `O(n log n)` for comparison sorting). Turning the array into a linked list removes `O(1)` access to the "middle element," so you cannot copy array binary-search time bounds directly.

### 6.3. Heap: best case and worst case of a single insertion

In a **binary min-heap**, inserting an element typically places it at the end and sifts it up until the **parent key no larger than child keys** invariant is restored.

- **Best case `Θ(1)`**: the inserted key is no smaller than its parent; no swaps occur.
- **Worst case `Θ(log n)`**: the new element may climb from leaf toward root across the heap's height.
- **Average/expected cost**: cannot be deduced from those two numbers alone; requires a model for inserted values, heap state, and/or algorithmic randomness.

The remark "heap insert is `O(log n)`" is typically a **worst-case upper bound**. It does not rule out many real insertions taking constant steps, nor does it imply the average case is necessarily `O(1)`.

### 6.4. Search trees and the value of invariants

In an unbalanced binary search tree, inserting keys in ascending order can build a chain resembling a linked list, making worst-case search take `Θ(n)` steps. With a suitable **self-balancing search tree**, height invariants keep search, insert, and delete at **worst-case `O(log n)`**. This exemplifies **paying extra cost to maintain an invariant** in exchange for stronger guarantees across all inputs.

### Summary table under common assumptions

| Structure / operation | Best | Worst | Average or expected | Crucial condition |
|---|---|---|---|---|
| Linear search in array | `Θ(1)` | `Θ(n)` | `Θ(n)` if match positions are uniform | Each comparison is `O(1)` |
| Binary search in array | `Θ(1)` | `Θ(log n)` | `Θ(log n)` with uniform match positions | Array sorted, `O(1)` indexed access |
| Hash table lookup | `Θ(1)` | Can be `Θ(n)` | `O(1)` expected under sound hashing and load factor | Key hashing/comparison cost counted separately if non-constant |
| Insert into binary min-heap | `Θ(1)` | `Θ(log n)` | Depends on key distribution and heap state | Heap invariant always restored |
| Search in balanced search tree | `Θ(1)` | `O(log n)` | Depends on query distribution | Ordering and balance invariants maintained |
| Append to dynamic array | `Θ(1)` | `Θ(n)` on storage expansion | **`O(1)` amortized** over operation sequence | Typically geometric capacity growth |

Do not fill `O(1)` into the average column merely because the best case is `O(1)`. Also, entries written with `O(...)` in the table are **upper bounds**, not automatically tight bounds.

## 7. Distinguishing expected cost from amortized cost

This is a frequent confusion when learning dynamic arrays and structures that periodically reorganize.

**Expected analysis** uses **probability**. It answers, for instance: "If a hash function is chosen randomly under a defined model, how many steps does a lookup take on average?"

**Amortized analysis** divides the total cost of a **sequence of operations** by the operation count. In standard amortized proofs, we **do not assume data or operations are randomly chosen**.

### Example: appending to a dynamic array

Suppose a dynamic array has **capacity** `capacity` and **current count** `size`. While slots remain, `append` writes one element in `Θ(1)`. When `size == capacity`, the array allocates a **doubled** buffer, copies all `size` existing elements, and appends the new one, making that single `append` take **`Θ(size)`**.

Starting from capacity `1` and appending `n` elements total, the number of elements copied across expansions is:

\[
1+2+4+8+\cdots < 2n.
\]

Adding `n` writes for the new elements, **total time for `n` appends is `O(n)`**. Hence **amortized** cost per `append` is `O(1)`, even though individual `append` calls take `Θ(n)`.

This argument relies on the **capacity growth rule**, not luck. Over a long sequence, expensive copies occur infrequently enough that total cost stays linearly bounded. That is why you should not say "dynamic array append is expected `O(1)`" when you actually mean **amortized `O(1)`**.

| Criterion | Expected | Amortized |
|---|---|---|
| Averaged over what? | Outcomes and probabilities of random variables | Costs across an operation sequence |
| Requires probability? | Yes | Not necessarily |
| Example | Hash table lookup cost under random hashing assumption | `n` appends to a capacity-doubling dynamic array |
| What must **not** be inferred | Every single operation is fast | Every single operation is fast |

When a problem combines randomized operations and structural reorganization, **both techniques may apply together**. Clearly state which part is analyzed in expectation and which part is amortized.

## 8. Expected cost is not a worst-case latency guarantee

Knowing an operation has expected `O(1)` cost is **not enough** to guarantee constant-time completion on every call. Consider a hypothetical model:

- With probability `1 - 1/n`, the operation takes `1` step.
- With probability `1/n`, the operation takes `n` steps.

Then:

\[
\mathbb{E}[T]=(1-1/n)\cdot1+(1/n)\cdot n
=2-1/n=\Theta(1),
\]

yet **the worst case remains `Θ(n)`**. If a system enforces strict maximum response times—such as real-time interrupt handling—constant expected cost does not prove deadline compliance.

Beyond expectation, we sometimes care about **tail behavior**: the probability an operation exceeds a threshold. Empirical p95/p99 latencies are helpful too, though they reflect only **the measured workload and environment**, not a worst-case proof. For applications needing predictable response times, a structure with worst-case `O(log n)` may be preferable over one with expected `O(1)` and an unruly tail.

## 9. Don't forget memory and end-to-end workflow costs

Case distinctions also apply to **auxiliary space**, not only time. When evaluating an algorithm, distinguish:

- **Input memory:** needed to hold the `n` elements or `V` vertices and `E` edges themselves.
- **Auxiliary memory:** extra space used by the algorithm (call stack, queue, visited set, temporary lookup tables…).
- **Peak memory at a point in time:** the maximum memory held concurrently during execution, distinct from cumulative bytes allocated across time.

For instance, BFS using an **adjacency list** takes `O(V+E)` full-graph traversal time and `O(V)` auxiliary space for queue and visited marks; using an **adjacency matrix**, the graph representation itself already requires `O(V²)` memory. Choosing the data structure affects both **traversal time** and **storage cost**.

When evaluating multi-query problems, also include **build cost** and **update cost**. For example, with `n` keys and `q` searches:

| Approach | Preparation | Per query | Total cost under assumptions |
|---|---|---|---|
| Scan unsorted array directly | `O(1)` | `O(n)` worst case | `O(nq)` worst case |
| Sort once, then binary search | `O(n log n)` | `O(log n)` | `O(n log n + q log n)` |
| Build hash set then lookup keys | `O(n)` expected | `O(1)` expected | `O(n+q)` expected, plus `O(n)` memory |

These conclusions assume data **is not updated between queries**, comparisons/hashes have suitable cost, and the hash set manages load effectively. Under continuous updates, add the cost of inserting, deleting, and maintaining order.

## 10. Process for analyzing and choosing cost guarantees

When encountering a new algorithm or data structure operation, follow this workflow:

1. **State preconditions and invariants:** must the input be sorted, must a heap maintain parent–child ordering, must a hash table stay below a load limit?
2. **Define sizes and measurement units:** `n`, `V`, `E`, key length; counts of comparisons, accesses, allocations, or auxiliary memory.
3. **Find best and worst cases:** construct inputs achieving the extremes and explain why bounds cannot be exceeded.
4. **If analyzing average case, state the distribution:** with what probability does each input/query type appear? Can usage telemetry verify the model?
5. **If the algorithm is randomized, state the expectation:** fix the input and average over random choices, or average over data as well?
6. **If analyzing many operations, consider amortization:** are there expensive but rare operations forced by structural invariants, such as array resizing?
7. **Account for full lifecycle cost and memory:** build, query, update, delete, and peak memory; compare against real limits.

A clear statement looks like: "**On a sorted array with `O(1)` indexed access, binary search has `O(log n)` worst-case time and `Θ(1)` best-case time; if successful queries are uniformly distributed by position, average cost is `Θ(log n)`**." This states **which algorithm, on which structure, under what assumptions, and with what guarantee**.

### Misconceptions to avoid

1. **"`O(n²)` always means worst case."** No; state which cost function is being bounded.
2. **"Average case equals `(best + worst)/2`."** No; weight by probabilities across all outcomes.
3. **"Expected `O(1)` means every run takes constant steps."** No; expectation permits rare, expensive runs.
4. **"Amortized `O(1)` means slow operations have tiny probability."** No; amortized bounds can be proven with zero probability.
5. **"The structure with the smallest expected time is always best."** Memory, build cost, ordered queries, updates, and maximum latency limits still matter.
6. **"Averaging on arbitrary sample data is always trustworthy."** Check whether sample data represents actual production workloads.

## 11. Practice exercises

**Exercise 1.** Linear search in a 10-element array. If queries definitely succeed and match positions are uniform, what is the expected number of comparisons? If 30% of queries fail while successful ones remain uniform, what is the new expectation?

**Answer hint:** When all queries succeed: `(10+1)/2 = 5.5`. With success probability `0.7`: `0.7 × 5.5 + 0.3 × 10 = 6.85` comparisons.

**Exercise 2.** A function randomly picks one of two strategies for **the same input**: strategy A takes 10 steps with probability `0.75`; strategy B takes 50 steps with probability `0.25`. Compute expected cost and worst-case cost across these two outcomes.

**Answer hint:** Expected `0.75 × 10 + 0.25 × 50 = 20` steps; worst case over the two choices is `50` steps. This expectation is over **internal randomness**, not an input distribution.

**Exercise 3.** A dynamic array has individual appends that copy all elements when full. Is there any contradiction between "worst-case append `Θ(n)`" and "amortized append `O(1)`"?

**Answer hint:** No. A single expansion takes linear time, yet total cost across `n` appends under capacity doubling is `O(n)`, yielding `O(1)` amortized per append.

**Exercise 4.** You must choose between structure A with **`O(1)` expected, `O(n)` worst-case** lookup and structure B with **`O(log n)` worst-case** lookup. If maximum response latency matters more than average speed, which factors should you weigh?

**Answer hint:** Weigh worst-case time bounds, tail latency probabilities, collision defenses, memory, update frequency, and other costs. Never choose solely from an expected `O(1)` label.

**Exercise 5.** A system has `n` products and `q` queries asking "does SKU X exist?". Why can't we immediately conclude a hash table always outperforms binary search?

**Answer hint:** We need to know whether data is already sorted, how large `q` is, whether ordered listing is required, whether SKUs hash efficiently, and what extra memory and update costs look like. Hash tables offer fast expected lookup, while sorted arrays support ordered queries and `O(log n)` worst-case binary search.

## 12. Conclusion

"Fast" is a useful observation only when paired with **inputs, probabilities, operations, and the type of cost bound**. Best case describes favorable scenarios; worst case caps unfavorable scenarios; average case requires an input distribution; expected cost must specify the random source over which expectation is taken. **Amortized cost** spreads cost across a sequence of operations and can avoid probability altogether.

When studying or choosing arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, always ask: **which invariants are maintained, which operations dominate the workload, how is data distributed, what latency bounds must hold, and is memory sufficient?** Those answers turn `O(...)` labels into sound engineering decisions.
