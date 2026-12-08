# Time Complexity and Auxiliary Space

When choosing an array, linked list, stack, queue, hash table, tree, heap, or graph, the critical question is not just "does it work?" but also: **how will cost grow as data scales, and how much extra memory does the algorithm require?** Two foundational measures are **time complexity** and **auxiliary space complexity**.

This lesson belongs to the **Specifications and Costs** chapter of the data structures module. After studying it, you will be able to:

- Choose the right variables for input size; interpret O, Ω, and Θ without confusing them with wall-clock seconds.
- Distinguish worst-case, best-case, average/expected, and amortized costs.
- Distinguish memory holding inputs, outputs, the data structure itself, and **auxiliary space allocated during processing**.
- Derive the cost of loops, recursion, array operations, hash tables, trees/heaps, and graph traversals.
- Evaluate time–memory trade-offs to select a structure suited to a specific requirement.

## 1. Cost as a function of input size

Let `n` be the number of input elements. We write:

- **`T(n)`**: amount of work performed, typically measured in basic operations under a chosen computation model.
- **`S_aux(n)`**: amount of *additional memory allocated during computation*, under the convention detailed in Section 4.

For example, finding the maximum value in a list of `n` numbers in one pass:

```python
def find_max(values: list[int]) -> int:
    if not values:
        raise ValueError("Empty list")

    current = values[0]
    for value in values[1:]:
        if value > current:
            current = value
    return current
```

The loop examines each remaining element once, so time is **O(n)**. However, the slice `values[1:]` in Python **creates a copy of O(n) elements**, making the auxiliary space of *this specific snippet* **O(n)** rather than O(1). To truly scan with O(1) auxiliary space, avoid slicing:

```python
def find_max_constant_space(values: list[int]) -> int:
    if not values:
        raise ValueError("Empty list")

    current = values[0]
    for i in range(1, len(values)):
        if values[i] > current:
            current = values[i]
    return current
```

Here `T(n) = Θ(n)` and `S_aux(n) = Θ(1)`, assuming fixed-size integer reads and comparisons are O(1). Both functions share the same **time order** while differing in **auxiliary space order**. That is why we must analyze the **actual code**, not merely the high-level algorithm idea.

### Input size is not always just n

| Problem | Appropriate variables | Why must it be specified? |
|---|---|---|
| Searching an array | `n` = element count | Cost grows with array length. |
| Comparing two lists | `n`, `m` = element counts of each list | An algorithm may take O(n + m) or O(nm). |
| Traversing a graph | `V` = vertex count, `E` = edge count | Adjacency-list traversal typically takes O(V + E); adjacency matrix can take O(V²). |
| Processing strings | `L` = characters or bytes | With Unicode, "character count" and "storage bytes" may differ. |
| Computing on very large integers | `b` = representation bits | Big-integer addition/multiplication is not necessarily O(1) in `b`. |

Usually, when illustrating data structures, we apply a **unit-cost model**: comparisons, assignments, index accesses, or bounded-size integer operations count as O(1). For large objects, long string keys, or complex hashes, add the cost of processing those objects themselves.

## 2. Asymptotic notations: O, Ω, and Θ

Asymptotic analysis describes the growth rate of a cost function as `n` grows large, dropping constant multipliers and lower-order terms.

| Notation | Pronunciation | Mathematical meaning |
|---|---|---|
| **O(g(n))** | **Upper** bound | `f(n)` grows no faster than a constant multiple of `g(n)` past a threshold. |
| **Ω(g(n))** | **Lower** bound | `f(n)` grows at least as fast as a constant multiple of `g(n)` past a threshold. |
| **Θ(g(n))** | **Tight** bound | Both O(g(n)) and Ω(g(n)) hold simultaneously. |

For non-negative `f(n)` and `g(n)` past some threshold:

- `f(n) = O(g(n))` if there exist `c > 0`, `n₀` such that `f(n) ≤ c·g(n)` for all `n ≥ n₀`.
- `f(n) = Ω(g(n))` if there exist `c > 0`, `n₀` such that `f(n) ≥ c·g(n)` for all `n ≥ n₀`.
- `f(n) = Θ(g(n))` if both conditions hold.

For example, `f(n) = 3n² + 7n + 10` belongs to **Θ(n²)** because `n²` dominates for large `n`. It also belongs to O(n³), though O(n³) is a looser upper bound; when the exact growth order is known, Θ(n²) communicates more accurately.

**Big-O is solely an upper bound**; by itself it does not mean "worst case." We can express best-case time as O(1), worst-case time as O(n), or expected time as O(n) depending on which quantity is analyzed.

### Common growth orders

| Order | Typical pattern | Example |
|---|---|---|
| **O(1)** | Step count independent of `n` | Reading `array[i]` with valid index; peeking heap root. |
| **O(log n)** | Each step shrinks the problem by a constant factor | Binary search on a sorted array. |
| **O(n)** | Scanning elements sequentially | Finding the maximum value in an array. |
| **O(n log n)** | Divide and conquer combined with per-level linear work | Merge sort. |
| **O(n²)** | Inspecting all pairs via two nested loops | Comparing every element against every other element. |
| **O(2ⁿ)** | Exponential growth in cases | Enumerating all subsets of an `n`-element set. |

These are **growth orders**, not millisecond counts. For small inputs, an O(n²) approach can outrun an O(n log n) approach due to constant factors and setup overhead. As `n` grows very large, differences in growth order usually dominate.

## 3. Deriving time complexity from source code

### 3.1. Single loop

```python
def total(values: list[int]) -> int:
    result = 0
    for x in values:
        result += x
    return result
```

With `n` elements, the loop executes `n` times: time Θ(n); `result` and `x` need a fixed number of variables, so auxiliary space is Θ(1) under the unit-cost model. Python supports arbitrary-precision integers; when summing huge numbers, arithmetic and result storage also depend on bit length.

### 3.2. Sequential loops: add costs

```python
for x in a:               # n times
    process_a(x)

for y in b:               # m times
    process_b(y)
```

If `process_a` and `process_b` are both O(1), total time is **O(n + m)**. When `m = n`, this simplifies to O(n). Do not multiply loop counts because they are **not nested**.

### 3.3. Nested loops: count actual iterations

```python
for x in a:               # n times
    for y in b:           # m times for each x
        compare(x, y)
```

If `compare` is O(1), time is **Θ(nm)**. When `m = n`, this is Θ(n²). If the inner loop runs a fixed 10 times, total time is Θ(n), not Θ(n²).

Sometimes the inner loop depends on the outer loop index:

```python
for i in range(n):
    for j in range(i):
        visit(i, j)
```

The number of `visit` calls is `0 + 1 + 2 + ... + (n - 1) = n(n - 1)/2`, giving **Θ(n²)** time. Sum the actual counts instead of merely spotting "two for loops."

### 3.4. Halving the size: logarithmic

```python
def binary_search(a: list[int], target: int) -> int:
    """Return found index or -1; a must be sorted ascending."""
    left, right = 0, len(a) - 1
    while left <= right:
        mid = left + (right - left) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
```

After each non-matching iteration, the search interval shrinks by at least roughly half. After `k` steps, at most about `n/2ᵏ` elements remain; hence the maximum number of steps is **Θ(log n)** for `n ≥ 2`. Maintaining only `left`, `right`, and `mid` gives **Θ(1)** auxiliary space. Precondition: the array must already be **sorted**; if sorting is required beforehand, include that step's cost.

### 3.5. Recursion: count both calls and stack frames

Recursive binary search keeps a single array and passes only indices:

```python
def binary_search_recursive(a: list[int], target: int) -> int:
    def search(left: int, right: int) -> int:
        if left > right:
            return -1
        mid = (left + right) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            return search(mid + 1, right)
        return search(left, mid - 1)

    return search(0, len(a) - 1)
```

Both binary search versions take **O(log n) worst-case time**. However, the recursive version keeps up to **O(log n) active call frames** simultaneously, so auxiliary space including the *call stack* is O(log n). The `while`-loop version needs only O(1) auxiliary space.

Analyzing recursive cost often starts with a recurrence relation. Examples:

- One call on half the data: `T(n) = T(n/2) + O(1)` ⇒ `T(n) = O(log n)`.
- Two calls on two halves plus an O(n) merge step: `T(n) = 2T(n/2) + O(n)` ⇒ `T(n) = O(n log n)`.
- Recursion along a chain of `n` elements with O(1) work per call: `T(n) = T(n-1) + O(1)` ⇒ `T(n) = O(n)`, with O(n) stack depth.

Not every recursive function uses the same amount of memory; examine the **maximum depth** of unfinished calls as well as any arrays or lists allocated per call.

## 4. How auxiliary space differs from total space

Texts sometimes use "space complexity" with slightly different conventions. To avoid confusion, this lesson separates:

1. **Input memory:** space holding the data passed to the algorithm. For example, an initial `n`-element array usually takes O(n).
2. **Auxiliary space:** extra memory allocated to perform the computation beyond the input, including temporary variables, intermediate structures, recursion stack, etc.
3. **Output memory:** space holding newly created results. Some textbooks **count** output inside auxiliary space; others **separate output** from working space. Always state the convention when comparing.
4. **Total memory:** includes input memory plus newly allocated regions; separate output explicitly when precision matters.

**Convention used in the tables below:** `S_aux` denotes **additional memory beyond the input, including newly created output**, unless a table cell explicitly says "excluding output." For a data structure currently storing `n` elements, memory used to **maintain the structure itself** is noted separately from temporary space for a single operation.

### Comparing copying vs. in-place mutation

```python
def reversed_copy(values: list[int]) -> list[int]:
    return values[::-1]

def reverse_in_place(values: list[int]) -> None:
    left, right = 0, len(values) - 1
    while left < right:
        values[left], values[right] = values[right], values[left]
        left += 1
        right -= 1
```

| Reversal approach | Time | Auxiliary space | Effect on input |
|---|---|---|---|
| `reversed_copy` using slicing | Θ(n) | Θ(n) to create the result list | Does not modify original array |
| `reverse_in_place` using two pointers | Θ(n) | Θ(1) | Modifies order inside original array |

Here `reversed_copy` uses negligible **temporary working memory** aside from the output list; under a convention excluding output, one might write O(1) *working space* and O(n) *output space*. Crucially, **total newly allocated memory still grows as n**. In `reverse_in_place`, the input already occupies O(n); calling it "O(1) auxiliary space" does **not** mean the whole program uses only O(1) bytes.

### The call stack is memory

- Iterative linked-list traversal keeping one current pointer: typically O(1) auxiliary space.
- Recursive traversal to the end of an `n`-node list: O(n) call frames.
- Recursive binary tree traversal: O(h) stack space, where `h` is tree height; balanced trees have `h = O(log n)`, skewed trees have `h = O(n)`.
- Graph BFS using adjacency lists: visited set and queue together can require **O(V)** auxiliary space.

When evaluating recursive algorithms in Python, remember the runtime's recursion depth limit. A mathematically sound function can still raise `RecursionError` if depth is too large.

## 5. Best, worst, average, expected, and amortized cases

Complexity varies with input data and operation sequences. Always specify **the conditions under analysis**.

### Best case and worst case

Linear search for a target in an array:

```python
def linear_search(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1
```

- **Best case Θ(1):** the first element equals `x`.
- **Worst case Θ(n):** `x` is at the end or absent.
- **Average case Θ(n)** under a model where match positions are uniformly distributed, or miss probability does not vanish as n grows. If query distribution strongly favors the front, average time can differ.

You cannot claim "average O(n)" without stating assumptions about input distribution. Worst case, conversely, gives a guaranteed bound across all valid inputs of the same size.

### Expected cost and hash table operations

Hash table lookup typically runs in **O(1) expected/average** time if the hash function distributes keys well and load factor is controlled. Yet many colliding keys can degrade performance to **O(n) worst case**, depending on collision resolution.

The terms "expected" and "average" are often conflated: **expected** analysis must specify where randomness comes from (e.g., randomly chosen hash function); **average-case** analysis requires an assumed distribution over datasets or query sequences.

### Amortized analysis with dynamic arrays

Suppose a dynamic array follows a **capacity-doubling** policy when full:

1. Most appends write into an existing empty slot: O(1).
2. Occasional appends allocate a larger array and copy `k` existing elements: O(k).
3. Across `n` appends starting from empty, total elements copied as capacity roughly doubles are `1 + 2 + 4 + ... < 2n`.
4. Since total cost for `n` appends is O(n), the **amortized cost per append is O(1)**.

Amortized differs from expected cost: this argument bounds **the sum over an operation sequence**, without assuming random inputs. Individual operations can still take O(n).

## 6. Same requirement, two approaches: time–space trade-off

Problem: check whether a list contains duplicate values.

The first approach compares pairs using almost no extra memory:

```python
def has_duplicate_pairs(values: list[int]) -> bool:
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                return True
    return False
```

In the worst case, it compares `n(n-1)/2` pairs: **Θ(n²) time, Θ(1) auxiliary space**.

The second approach uses a `set` to remember seen values:

```python
def has_duplicate_set(values: list[int]) -> bool:
    seen: set[int] = set()
    for value in values:
        if value in seen:
            return True
        seen.add(value)
    return False
```

If each `set` operation has O(1) expected cost, total time is **O(n) expected**; auxiliary space is **O(k)**, where `k ≤ n` is the number of distinct values stored before returning. In the worst case, pathological hash collisions can push time up to O(n²). This approach also requires elements to be hashable with equality consistent with hashing.

| Criterion | Pairwise comparison | Using a hash set |
|---|---|---|
| Worst-case time complexity | Θ(n²) | Can reach O(n²) under extreme collisions |
| Typical expected time | O(n²) (if no duplicates or late duplicate) | O(n) with good hashing |
| Auxiliary space | Θ(1) | O(k), worst case O(n) |
| Data requirements | Needs equality comparison | Needs hashability and hash-compatible equality |

**When to choose which?** With large inputs and sufficient RAM, `set` is usually sensible. When memory is tightly constrained, inputs are small, or elements are unhashable, pairwise comparison can fit. The choice depends on constraints of the **actual problem**, not just Big-O.

## 7. Operation costs in common data structures

The table below assumes the unit-cost model with bounded-size keys/values; `n` is the number of stored elements. "Storage cost" is memory used to **maintain the structure's data**, distinct from auxiliary space for a single operation.

| Structure / implementation | Typical operation | Time | Memory notes |
|---|---|---|---|
| **Dynamic array** | Read by index | O(1) | Storing n elements needs O(n) memory, possibly with spare slots. |
| Dynamic array | Insert/delete at front, shifting elements | O(n) | Shifts occur in place; reallocation may happen on capacity change. |
| Dynamic array used as **Stack** | Append at end (`push`) | O(1) amortized; O(n) when reallocating/copying | Occasionally needs a larger buffer. |
| **Singly linked list** | Insert/delete at head given `head` | O(1) | Storing n nodes needs O(n) memory, each node with extra link. |
| Singly linked list | Find i-th element or search by value | O(n) | No O(1) random access like an array. |
| **Queue** using resizable circular array | Enqueue back, dequeue front | O(1) amortized | Tracks front/back indices; may reallocate. |
| **Queue** using linked list with `head` and `tail` | Enqueue back, dequeue front | O(1) | Nodes carry links; storing n elements is O(n). |
| **Map/Set** using hash table | Search, insert, delete by key | O(1) expected; worst case can be O(n) | Table and key/entry memory is typically O(n). |
| **Map** using balanced search tree | Search, insert, delete key | O(log n) worst case | O(n) memory, plus link/balance metadata. |
| **Priority Queue** using binary heap | Peek min/max | O(1) | Heap of n elements uses O(n) memory. |
| Binary heap | Insert element, extract min/max | O(log n) | Iterative sift-up/sift-down uses O(1) auxiliary space. |

Separate ADT requirements from implementation details: **Queue** specifies FIFO semantics, yet `list.pop(0)` on a Python list shifts elements and costs O(n); `collections.deque.popleft()` is designed for efficient front removal (O(1) under normal operation guarantees). An ADT alone does not fix all complexities until a representation is chosen.

### Graph: same BFS, two representations

Suppose we run BFS on a graph with `V` vertices and `E` edges.

- **Adjacency list:** each vertex enters the queue at most once and each adjacency entry is examined a constant number of times → **O(V + E)** time to traverse the whole graph (starting BFS from every unvisited component if disconnected). *Graph representation* memory is O(V + E); BFS needs an extra O(V) for visited marks and the queue.
- **Adjacency matrix:** to find all neighbors of a vertex, standard implementations scan a row of length `V` → **O(V²)** time for full traversal. Matrix storage is O(V²); BFS still needs O(V) auxiliary space.

If BFS starts from one vertex only, complexity in **reachable** vertices and edges can be smaller; in an adjacency matrix, scanning a row still typically takes O(V) per visited vertex. This illustrates how **data representation directly shapes algorithmic cost**, even when logical traversal behavior stays unchanged.

## 8. A 6-step process for analyzing a new problem

1. **Clarify inputs and sizes:** is `n` element count, or do we need `V, E`, `n, m`? Do keys vary in size?
2. **Identify dominant operations:** search, insert/delete, traversal, sorting, priority extraction, or adjacency checks?
3. **Choose cost model and case:** what is the unit operation? Are worst-case bounds required, or are expected/amortized bounds acceptable?
4. **Count work:** how many iterations do loops run; are they nested or sequential; how do recursive calls shrink size?
5. **Count newly allocated memory:** temporary variables, copies, hash sets/maps, queues, new outputs, and recursion stack; separate pre-existing input memory.
6. **Compare alternatives against requirements:** check RAM limits, worst-case latency, typical scale, data mutation side effects, and implementation simplicity.

We can write the analysis as a concise specification:

> **Input:** sorted array of `n` integers. **Operation:** find key index. **Solution:** iterative binary search. **Time:** O(log n) worst case, Ω(1) best case. **Auxiliary space:** O(1). **Conditions:** ascending order must be guaranteed; duplicate elements may cause returning any matching index.

### Common misconceptions

- **"Two loops means O(n²)."** Incomplete: two sequential loops over n elements are O(n); an inner loop of fixed 10 iterations is also O(n).
- **"O(1) space means the input uses no memory."** False: O(1) *auxiliary* space can accompany an O(n) input array.
- **"A function creates only a few variables so it must use O(1) space."** False if it recurses deeply, slices arrays, or constructs new objects internally.
- **"O(1) hash lookup is always guaranteed."** False: state hashing assumptions, load factor, and analysis case clearly.
- **"O(n log n) is always faster than O(n²) on every input."** False for small n or differing constant factors; Big-O primarily describes asymptotic growth.
- **"The function can return early, so worst-case complexity is O(1)."** False: analyze the hardest valid input, not the luckiest input.
- **"Output memory is always ignored."** There is no single universal convention; state explicitly whether output is included in auxiliary space.

## 9. Self-check and answers

**Question 1.** A function scans n elements and stores all elements matching a condition into a new list. What are the maximum time and auxiliary space if checking the condition is O(1)?

**Question 2.** Two sequential loops run `n` times and `n²` times respectively. If each iteration is O(1), what is the overall order?

**Question 3.** Why do `binary_search_recursive` and `binary_search` share the same time order yet differ in auxiliary space order?

**Question 4.** A dynamic array has an append call that takes O(n) because it must expand. Why do we still say append is O(1) amortized?

**Question 5.** For a sparse graph with `V` vertices, `E` edges, and `E` much smaller than `V²`, should we consider an adjacency list or adjacency matrix if BFS is the dominant operation? State full traversal time and representation memory.

**Question 6.** An algorithm must output a reversed list of length `n` without modifying the input. Can total **newly allocated** memory realistically be O(1) if the result is a newly materialized list?

### Reference answers

1. **O(n) time**, **O(n) auxiliary space** under this lesson's convention because the result list may hold up to n elements; if output is counted separately, working space can be O(1) and output O(n).
2. **Θ(n²)** because `n + n² = Θ(n²)`.
3. The recursive version keeps up to O(log n) call frames; the iterative version uses O(1) temporary variables, even though both search in O(log n) worst-case steps.
4. Reallocation copies do not happen on every append; when capacity grows by a fixed factor strictly greater than 1, total elements copied across n appends are O(n).
5. **Adjacency list** usually fits sparse graphs: O(V + E) representation, O(V + E) full-graph BFS, plus O(V) auxiliary space. An adjacency matrix uses O(V²) storage and O(V²) row-scanning traversal.
6. **No**; if forced to materialize a new n-element result list, output allocation is Ω(n). It can only be called "O(1) auxiliary space" under a **convention excluding output memory**, and the O(n) output cost must still be stated alongside it.

## Key Takeaways

- **Time** measures how work grows with input size; **auxiliary space** measures extra memory allocated during computation.
- **O** is an upper bound, **Ω** is a lower bound, and **Θ** is a tight bound; always specify worst-case, best-case, expected, or amortized analysis.
- **Analyze actual code and data representations**: a slice, copy, queue, hash table, or recursion stack can completely alter memory cost.
- **Choose structures by operation requirements, invariants, and resource constraints**; Big-O is a comparison tool, not a replacement for benchmarking on real data and environments.
