# D-ary Heaps and the Trade-Off Between Height and Comparisons

A **d-ary heap** is a heap in which each node has at most `d` children. It generalizes a binary heap by allowing a node to have more children while still preserving **complete tree** shape and typically compact array storage. Increasing `d` makes the tree shallower; in return, each downward step must inspect more children to pick the one to swap with.

This is an important trade-off when designing a priority queue. If an application inserts or decreases keys frequently, a higher-branching heap can reduce the number of levels traversed. If an application frequently extracts the highest-priority element, having more children per level increases comparisons when selecting the best child.

This lesson uses a **min-heap** as its running example: each parent's key is less than or equal to every child's key. For a max-heap, invert the comparisons. We will derive index formulas, compute height in terms of `d`, analyze comparison counts for sift-up and sift-down, and implement a d-ary min-heap in Python.

After this lesson, you can:

1. Describe the heap invariant and complete d-ary tree shape.
2. Compute parent/child indices in 0-based and 1-based arrays.
3. Explain how height decreases logarithmically with base `d`.
4. Analyze why insert typically takes O(log_d n) comparisons while extract-min takes O(d log_d n).
5. Explain why bottom-up build-heap runs in O(n).
6. Choose `d` to fit a workload's ratio of inserts, decrease-keys, and extract-mins.

## 1. What Is a D-ary Heap?

A heap is a tree with two defining traits:

- **Shape:** complete tree: every level except possibly the last is full; the last level is filled from left to right.
- **Heap order:** each node satisfies the priority relation with its direct children.

For a min-heap:

\[
key(parent(v)) \le key(v).
\]

For a max-heap, the inequality reverses:

\[
key(parent(v)) \ge key(v).
\]

In a d-ary heap, each node has at most **d children**. A binary heap is the `d=2` case; a ternary heap has `d=3`; a 4-ary heap has `d=4`.

Example 3-ary min-heap:

~~~text
                 2
           /     |     \
          5      4      8
        / | \  / | \  / | \
       9  7  6 11 10 12 15 13 18
~~~

Every parent is less than or equal to each of its children. A heap **does not require** every element on one level to be smaller than every element on deeper levels in global order; only parent–child relations are enforced. Hence the heap array is not fully sorted ascending.

### D-ary Heaps and Priority Queues

A priority queue needs to retrieve the smallest or largest key. A min-heap provides:

- `peek`: inspect the smallest element at the root without removing it.
- `push`: insert an element.
- `pop_min`: extract and remove the smallest element.
- `decrease_key`: lower the priority/key of an element whose position is known.

A d-ary heap keeps these operations efficient by adjusting only a single path up or down from the modified node.

## 2. Array Representation and Index Formulas

Because the tree is complete, we store nodes in level order in a contiguous array. No node object allocations or explicit parent/child pointers are needed.

### 0-Based Array

For a node at index `i`:

\[
parent(i)=\left\lfloor\frac{i-1}{d}\right\rfloor,\quad i>0
\]

The children have indices:

\[
child_j(i)=di+j+1,\quad 0\le j<d.
\]

That is, the child index range is:

\[
[di+1,\;di+d].
\]

Only indices less than `n` (the array length) exist.

Example `d=3`:

| Node at Index | Parent | Child Index Group |
| ---: | ---: | --- |
| 0 | None | 1, 2, 3 |
| 1 | 0 | 4, 5, 6 |
| 2 | 0 | 7, 8, 9 |
| 3 | 0 | 10, 11, 12 |
| 4 | 1 | 13, 14, 15 |

With `d=3`, node at index 2 has children 7, 8, 9; node at index 8 has parent `floor((8−1)/3)=2`.

### 1-Based Array

If index 0 is reserved as unused, the formulas are:

\[
parent(i)=\left\lfloor\frac{i-2}{d}\right\rfloor+1,\quad i>1
\]

\[
child_j(i)=d(i-1)+j+2,\quad 0\le j<d.
\]

The child index range lies in:

\[
[d(i-1)+2,\;d(i-1)+d+1].
\]

For `d=2`, the 1-based formulas simplify to parent `i//2`, left child `2i`, and right child `2i+1` as in the familiar binary heap.

### Why Does the Array Have No Gaps?

A d-ary heap is always complete. Nodes are therefore numbered contiguously in level order: there can never be an empty gap followed by a later node. This contrasts with positional encodings of arbitrary trees, which may need placeholders when trees are sparse.

## 3. Height Decreases with Base d

Level 0 holds at most 1 node; level 1 holds at most `d` nodes; level 2 holds at most `d²` nodes; in general, level `k` holds at most `d^k` nodes.

The maximum total nodes from level 0 through `h` is:

\[
1+d+d^2+\cdots+d^h
=\frac{d^{h+1}-1}{d-1}.
\]

Therefore, the height of a complete d-ary heap with `n` nodes is:

\[
h=\left\lfloor\log_d((d-1)(n-1)+1)\right\rfloor
=O(\log_d n).
\]

For `n=1`, `h=0`. As `d` grows, the number of levels needed for the same `n` nodes drops.

Example for `n` roughly 1,000:

| Branching Factor d | Approximate Levels | Approximate Height |
| ---: | ---: | ---: |
| 2 | 10 | 9 |
| 3 | 7 | 6 |
| 4 | 6 | 5 |
| 8 | 5 | 4 |

These figures illustrate scale; exact level count depends on how full the last level is.

### Does Lower Height Mean Fewer Comparisons?

Not for every operation. Going **up**, each level compares only against a single parent. Fewer levels typically mean fewer comparisons. Going **down**, we must find the best child among up to `d` children at every level. Level count drops while candidates per level rise.

This is the core insight of the lesson: analyze both **height** and **comparisons per level**.

## 4. Sift-Up: Moving Up Through One Parent

When inserting a new element:

1. Append the element at the end of the array, preserving completeness.
2. Compare it with its parent.
3. If heap order is violated, swap with its parent.
4. Continue until heap order is restored or the root is reached.

In a min-heap, swap whenever the new element is smaller than its parent. Each level takes **one comparison** between the ascending element and its parent.

~~~text
3-ary min-heap before inserting 1:

                 2
              /  |  \
             5   4   8

Append 1 at the end:

                 2
              /  |  \
             5   4   8
            /
           1

Sift-up: compare 1 with 5, swap:

                 2
              /  |  \
             1   4   8
            /
           5

Compare 1 with 2, swap:

                 1
              /  |  \
             2   4   8
            /
           5
~~~

The new element moves up at most `h` levels. Therefore:

\[
T_{insert}=O(h)=O(\log_d n).
\]

The comparison count in sift-up is also `O(log_d n)`, at most one key comparison per level (ignoring boundary checks).

`decrease_key` in a min-heap moves in the same direction: lowering a key can violate parent order, so sift-up takes `O(log_d n)` levels and `O(log_d n)` comparisons. In a max-heap, `increase_key` is symmetric.

## 5. Sift-Down: Choosing Among Up to d Children

When extracting the minimum element:

1. Save the root element to return.
2. Move the last array element to the root and remove the last slot.
3. Inspect up to `d` children of the current node, finding the smallest child.
4. If the smallest child is smaller than the current node, swap them.
5. Continue at the new position until heap order holds.

Unlike sift-up, each level in sift-down compares multiple children:

- There are at most `d` children.
- Finding the minimum among `d` candidates takes at most `d−1` comparisons.
- One more comparison checks the smallest child against the current node.

Thus one level uses at most roughly **d comparisons**. Sift-down traverses at most `h` levels:

\[
T_{extract\_min}=O(dh)=O(d\log_d n).
\]

### Illustrating Best-Child Selection

Suppose the current node has key 20 and three children with keys 9, 5, 12. In a min-heap, we must pick child 5 to swap with 20. Picking the first child without comparing the entire group would break the heap if another child is smaller.

~~~text
                 20
             /   |   \
            9    5    12

Pick min(9, 5, 12) = 5 then swap:

                  5
             /   |   \
            9   20    12
~~~

When a node has fewer than `d` children (usually on the last level), inspect only the children that actually exist.

## 6. Complexity Table in Terms of d

Let `n` be the element count, `d` the maximum branching factor, and `h=O(log_d n)`. The table below describes an array-backed d-ary min-heap:

| Operation | Implementation | Time |
| --- | --- | --- |
| Peek min (`peek`) | Read root | O(1) |
| Insert (`push`) | Append + sift-up | O(log_d n) |
| Extract min (`pop_min`) | Replace root with last + sift-down | O(d log_d n) |
| Decrease key (`decrease_key`) | Sift-up | O(log_d n) |
| Search arbitrary value | Array scan | O(n) |
| Build heap from array (`heapify`) | Sift-down internal nodes in reverse order | O(n) |
| Space | Store n elements in array | O(n) |

When `d` is constant, many complexity tables simplify both insert and extract-min to O(log n). However, when **comparing comparison counts as a function of d**, keep the factor `d` in sift-down: `O(d log_d n)`.

### Comparisons per Operation

| Operation | Max Levels | Comparisons per Level | Total Comparisons |
| --- | ---: | ---: | ---: |
| Sift-up | O(log_d n) | 1 | O(log_d n) |
| Sift-down | O(log_d n) | up to d | O(d log_d n) |

These bounds count key comparisons in the worst case; swap and memory-access costs should be measured separately in real implementations.

## 7. Why Is Bottom-Up Build-Heap O(n)?

An obvious yet less efficient method inserts `n` elements one by one: `O(n log_d n)` by simple upper bound. **Bottom-up heapify** exploits the fact that most nodes sit near the leaves:

1. Leaves are already heaps because they have no children.
2. Walk internal nodes backward from the end of the array to the root.
3. Sift-down each node; when processing a node, its subtrees are already heaps.

A node at height `k` above the leaves can move down at most `k` levels. The number of nodes able to drop at least `k` levels shrinks exponentially with `k`; each level takes at most `d` comparisons. Summing across all nodes yields `O(n)` for fixed `d`, not `O(n log_d n)`.

Another intuition: very many nodes can sift down at most one or two steps; only a tiny handful near the root can travel across many levels. Total work can be bounded by:

\[
O\left(dn\sum_{k\ge1}\frac{1}{d^k}\right)=O(n),\quad d\ge2.
\]

For fixed `d`, the geometric series converges; total length of all sift-down paths in build-heap is linear in node count.

## 8. The d Trade-Off: Fewer Levels vs. More Comparisons

Increasing `d` has two opposing effects:

| When Increasing d | Effect |
| --- | --- |
| Each node can have more children | Shallower tree, `h` decreases |
| Sift-up crosses fewer levels | Insert and decrease-key typically need fewer comparisons |
| Sift-down inspects more children per level | Extract-min needs more comparisons to find the best child |
| Sibling children sit contiguously in array | Can leverage memory locality while scanning children |
| A node has higher fan-out | May increase comparison, branching, and data-loading cost per level |

We can inspect the comparison bounds:

\[
C_{up}=O(\log_d n)
\]

\[
C_{down}=O(d\log_d n).
\]

Because `\log_d n=\frac{\ln n}{\ln d}`, increasing `d` lowers level count by `1/ln d`, while the `d` factor in sift-down grows. Hence there is no single best `d` for every workload.

### A Simple Comparison Model

Ignoring cache, branch mispredictions, and swap costs, we can approximate:

- Insert: proportional to `\ln n/\ln d`.
- Extract-min: proportional to `d\ln n/\ln d`.

In this model, larger `d` clearly helps insert; extract-min favors moderate `d` because scanned child count grows. This is purely a comparison-counting model; it does not replace benchmarking on real data and hardware.

## 9. Choosing d by Workload

Count operation ratios in your application before selecting `d`.

| Workload | Selection Tendency | Reason |
| --- | --- | --- |
| Heavy insert, rare pop-min | Try `d` larger than 2 | Sift-up crosses fewer levels |
| Heavy decrease-key, occasional pop-min | Try `d=4` or larger `d` | Decrease-key compares against one parent per level |
| Continuous pop-min | Try `d=2` or moderate `d` | Sift-down must scan child group at each level |
| Balanced insert and pop-min | Benchmark values like 2, 3, 4, 8 | Balances height and scanned children |
| Small heap | `d` matters less | Fixed overhead and cache dominate level differences |

### Example: Priority Queue in Dijkstra's Algorithm

Dijkstra's algorithm with a heap performs two notable operations:

- `extract-min`: pick the vertex with the smallest tentative distance.
- `decrease-key`: update distance when a shorter path is found.

In Dijkstra, the number of key decreases depends on relaxed edges and can reach O(m), while extractions are at most O(n), where n is vertex count and m is edge count. A d-ary heap with `d > 2` can cut tree height for upward adjustments; however, each `extract-min` scans more children. The best `d` depends on graph density, decrease-key implementation, and memory access costs.

When using a priority queue without direct decrease-key that pushes a new entry per update and skips stale entries on pop, operation ratios shift. Benchmark using the actual implementation in that case.

## 10. Python Implementation: D-ary Min-Heap

The class below supports:

- Choosing `d` at initialization (default 2).
- Bottom-up heap construction from an iterable.
- `push`, `peek`, `pop_min`.
- `decrease_key` by current array index.
- Checking the min-heap invariant.
- Counting key comparisons to observe costs.

~~~python
class DaryMinHeap:
    def __init__(self, d=2, values=()):
        if not isinstance(d, int) or d < 2:
            raise ValueError("d must be >= 2")
        self.d = d
        self.data = list(values)
        self.comparisons = 0

        # Bottom-up heapify: start from the last internal node.
        last_parent = (len(self.data) - 2) // self.d
        for index in range(last_parent, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.data)

    def _less(self, a, b):
        self.comparisons += 1
        return a < b

    def peek(self):
        if not self.data:
            raise IndexError("peek from empty heap")
        return self.data[0]

    def push(self, value):
        self.data.append(value)
        self._sift_up(len(self.data) - 1)

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // self.d
            if not self._less(self.data[index], self.data[parent]):
                break
            self.data[index], self.data[parent] = (
                self.data[parent],
                self.data[index],
            )
            index = parent

    def _sift_down(self, index):
        size = len(self.data)

        while True:
            first_child = self.d * index + 1
            if first_child >= size:
                return

            end_child = min(first_child + self.d, size)
            best_child = first_child

            # Find the smallest child among existing children.
            for child in range(first_child + 1, end_child):
                if self._less(self.data[child], self.data[best_child]):
                    best_child = child

            # Swap only if best child is smaller than current node.
            if not self._less(self.data[best_child], self.data[index]):
                return

            self.data[index], self.data[best_child] = (
                self.data[best_child],
                self.data[index],
            )
            index = best_child

    def pop_min(self):
        if not self.data:
            raise IndexError("pop_min from empty heap")

        minimum = self.data[0]
        last = self.data.pop()

        if self.data:
            self.data[0] = last
            self._sift_down(0)

        return minimum

    def decrease_key(self, index, new_value):
        if not 0 <= index < len(self.data):
            raise IndexError("index out of heap bounds")
        if self._less(self.data[index], new_value):
            raise ValueError("new_value must be <= current value")

        self.data[index] = new_value
        self._sift_up(index)

    def validate(self):
        for index in range(1, len(self.data)):
            parent = (index - 1) // self.d
            if self.data[index] < self.data[parent]:
                return False
        return True


heap = DaryMinHeap(d=3, values=[9, 4, 7, 1, 6, 2, 8])
assert heap.validate()
print(heap.peek())
# 1

ordered = []
while heap:
    ordered.append(heap.pop_min())

print(ordered)
# [1, 2, 4, 6, 7, 8, 9]
~~~

### Reading the Main Methods

- `_sift_up` computes parent as `(index - 1) // d`; each iteration compares one pair of keys.
- `_sift_down` computes the first child `d * index + 1`, capping the child group end with the array size.
- `_sift_down` finds the smallest child before comparing with the current node.
- `pop_min` replaces the root with the last element, then only sifts down.
- `validate` checks that no node is smaller than its parent.

The `comparisons` counter increments whenever the algorithm calls `_less`; it counts key comparisons in heapify, sift-up, sift-down, and `decrease_key` argument validation. `validate` uses direct comparison so it does not add to the counter.

### Note on decrease-key and Indices

`decrease_key(index, value)` takes the element's **current position** in the array. After sift-up swaps elements, the element's position changes. If an application needs stable handles to elements (such as Dijkstra), also maintain an `item_id -> array_index` map and update it on every swap.

The example code uses numbers supporting `<`; it can be generalized via a comparator. For a max-heap, invert the comparator or wrap keys so the highest-priority element compares smallest under the comparator.

## 11. Tracing Indices in a 3-ary Heap

Suppose the level-order array is:

~~~text
Index:  0  1  2  3  4  5  6  7  8  9
Value:  2  5  4  8  9  7  6 11 10 12
~~~

With `d=3`:

- Node at index 0 (value 2) has children at indices 1, 2, 3 (values 5, 4, 8).
- Node at index 1 (value 5) has children at indices 4, 5, 6 (values 9, 7, 6).
- Node at index 2 (value 4) has children at indices 7, 8, 9 (values 11, 10, 12).

Parent of index 8:

\[
\left\lfloor\frac{8-1}{3}\right\rfloor=2.
\]

Indeed, element at index 8 (10) has its parent at index 2 (4). All parent–child relations satisfy min-heap order.

### Inserting an Element

With a 10-element array, a new element is appended at index 10. Its parent is:

\[
\left\lfloor\frac{10-1}{3}\right\rfloor=3.
\]

It is added as the next child of node index 3. Sift-up then follows the parent sequence:

\[
10 \rightarrow 3 \rightarrow 0
\]

(these are **indices** along the upward path, not key values).

### Extracting the Minimum Element

After replacing the root with the last element, sift-down must inspect the current child group. With `d=3`, each level can take up to three key comparisons to:

1. Find the smallest child among up to three children.
2. Compare that child with the current node.

If the smallest child in the group is not smaller than the current node, stop immediately.

## 12. Practical Optimizations and Limits of Big-O Models

### Memory Locality

Array-backed heaps store all children of a node at contiguous indices. As `d` rises, scanning a child group can leverage cache lines and prefetching better depending on element size and platform. On the other hand, if the child group gets too large, we read and compare more keys than necessary.

### Comparisons Are Not the Only Cost

Performance also depends on:

- Comparator cost (e.g., comparing strings or large tuples).
- Number of swaps and array writes.
- Cache misses and memory latency.
- Branch prediction inside the child-selection loop.
- Handle/index management when `decrease_key` is needed.
- Actual heap size and data distribution.

Therefore, benchmark representative `d` values such as 2, 3, 4, 8 on real workloads. Counting comparisons explains trends, yet benchmarking reveals which configuration runs fastest in the deployment environment.

### D-ary Heaps Do Not Replace Every Priority Structure

- If fast lookup of an arbitrary key is needed, a heap is unsuitable because general search is O(n).
- If strong simultaneous min and max extraction is needed, consider a min-max heap or two coordinated heaps.
- If range queries or arbitrary predecessor/successor queries are needed, an ordered search tree may fit better.
- If frequent key decreases are needed, there must be a way to locate the element (handles or an index map).

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using binary heap formulas for `d>2` | Wrong parent/child computation | Use `parent=(i-1)//d`, child range `d*i+1..d*i+d` |
| Forgetting array upper bound | Out-of-bounds read when node has fewer than `d` children | Cap child range with `min(first_child+d, n)` |
| Picking first child instead of best child | Can violate heap-order | Compare all existing children to pick min/max |
| Thinking heap array is sorted | Binary search is invalid | Only parent–child relations obey heap-order |
| Assuming larger `d` is always faster | Ignores cost of scanning `d` children during sift-down | Choose `d` by operation mix and benchmark |
| Thinking build-heap is O(n log n) | Overlooks that most nodes are near leaves | Sum node heights in bottom-up heapify |
| Using stale index after sift-up | `decrease_key` modifies wrong element | Use current index or maintain handle map |
| Not handling empty heap | Invalid index 0 access | Check emptiness before `peek`/`pop` |
| Confusing min-heap and max-heap | Extracts wrong priority element | Lock down comparator and invariant upfront |
| Charging `d` comparisons for every last-level node | Overestimates or causes out-of-bounds reads | Inspect only existing children |

## 14. Self-Check Exercises

### Exercise 1 — Parent/Child Formulas

With `d=4` and a node at index 13 in a 0-based array, what is its parent index? What are its child indices?

**Answer:** Parent is `(13−1)//4=3`. Children can sit at indices `4×13+1..4×13+4`, i.e., **53, 54, 55, 56**.

### Exercise 2 — 1-Based Indices

With `d=3`, where are the parent and children of the node at index 5 (1-based)?

**Answer:** Parent is `floor((5−2)/3)+1=2`. Children are `3(5−1)+2` through `3(5−1)+4`, i.e., **14, 15, 16**.

### Exercise 3 — Actual Child Count

A 3-ary heap has `n=8` elements. Which children does node index 2 have?

**Answer:** Theoretical child indices are 7, 8, 9; only index **7** is less than `n=8`, so the node has only one child.

### Exercise 4 — Height

For the same `n`, how does increasing `d` from 2 to 4 affect height?

**Answer:** Height decreases because each level's capacity grows by powers of `d`. Both remain O(log n) if `d` is constant, yet a larger log base means fewer levels.

### Exercise 5 — Comparisons in Sift-Up

A new element is inserted at depth 4. At most how many key comparisons are needed during sift-up?

**Answer:** At most **4** parent comparisons, one per edge along the upward path (excluding bounds checks).

### Exercise 6 — Comparisons in Sift-Down

A node has all `d=5` children. At most how many comparisons are needed to pick the smallest child and compare it with the current node?

**Answer:** 4 comparisons to find the minimum among 5 children, plus 1 comparison of that minimum with the current node, totaling **5**.

### Exercise 7 — Extract-Min Complexity

Why does extract-min of a d-ary heap have bound `O(d log_d n)`?

**Answer:** The replacement node travels down at most `O(log_d n)` levels; each level must find the best child among up to `d` children, costing `O(d)` comparisons.

### Exercise 8 — Insert-Heavy Workload

A system inserts many elements yet pops min only occasionally. Why might trying a heap with `d > 2` help?

**Answer:** Insert primarily sifts up, comparing against only one parent per level. Larger `d` makes the tree shallower, cutting levels and comparisons on the upward path.

### Exercise 9 — Pop-Heavy Workload

A system continuously extracts the minimum element. Why shouldn't `d` be raised arbitrarily high without benchmarking?

**Answer:** Each sift-down level must scan more children to find the minimum. Height drops while per-level comparisons rise; too large a `d` can slow down extract-min.

### Exercise 10 — Build-Heap

Why is bottom-up heapify `O(n)` instead of `O(n log_d n)`?

**Answer:** Most nodes lie near leaves and can sift down very few levels. Only a few nodes near the root travel deep; total cost across all nodes is linear.

### Exercise 11 — Arbitrary Search

A heap has 1,000 elements. To find an arbitrary key whose position is unknown, can you use binary search on the heap array?

**Answer:** No. A heap guarantees only parent–child relations, not an ascending array. General search takes `O(n)` in the worst case.

### Exercise 12 — Handles in decrease-key

Why can an application holding an element's index hit bugs when calling `decrease_key` after a sift-up?

**Answer:** Sift-up swaps the element with its parent, so the old index no longer refers to that element. Update an `item_id -> index` map on every swap or use stable handles.

---

**Key Takeaways:** A d-ary heap is a complete tree with at most `d` children per node. In a 0-based array, parent is **(i−1)//d**, and children are **d·i+1 through d·i+d**. Height is `O(log_d n)`. Sift-up compares with only one parent per level so insert/decrease-key take `O(log_d n)` comparisons; sift-down selects among up to `d` children so extract-min takes `O(d log_d n)`. Bottom-up heapify remains `O(n)`. Choose `d` according to real operation ratios: larger `d` generally helps upward paths, whereas moderate `d` limits downward comparisons. Benchmark and verify heap invariants before locking in a configuration.
