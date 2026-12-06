# Disjoint Set Union: union by rank, path compression, and sequence cost

The Disjoint Set Union (DSU) data structure, also called Union-Find, maintains a set of elements partitioned into non-overlapping groups. The structure supports two primary operations: finding the representative of the group containing an element and merging two groups. A naive implementation can produce very deep trees, making representative lookup take linear time. Two techniques—**union by rank or size** and **path compression**—work together to give a sequence of operations nearly constant amortized cost per operation.

Analyzing DSU is an important example of amortized analysis: a single isolated operation can still traverse many nodes, yet earlier operations flatten the structure and make the total cost of the entire sequence very small. Therefore, one must distinguish the worst-case time of a single operation, amortized time over a fixed operation sequence, and expected time under a random distribution.

This lesson belongs to the **Data Structure Costs** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on DSU invariants, union by rank/size, path compression, the complexity theorem for an entire sequence, and how to apply it when solving connectivity problems.

## 1. The disjoint set problem

Suppose there are \(n\) elements. Initially, each element belongs to its own set. Over time, we receive requests:

- Check whether two elements belong to the same set.
- Merge the set containing element \(x\) with the set containing element \(y\).

DSU represents each set as a rooted tree. Each node stores a parent pointer; the root of the tree is the set's representative and has its parent pointer pointing to itself.

Standard operations:

- **MAKE-SET(x):** create a set containing only \(x\).
- **FIND(x):** return the root of the tree containing \(x\).
- **UNION(x, y):** merge the two sets containing \(x\) and \(y\), if they are different.

For example, initially:

~~~text
{1}  {2}  {3}  {4}  {5}  {6}
~~~

After **UNION(1, 2)** and **UNION(3, 4)**, we can have:

~~~text
  1       3       5       6
  |       |
  2       4
~~~

If we continue with **UNION(2, 3)**, the first two groups are merged:

~~~text
      1
    /   \
   2     3
         |
         4

  5       6
~~~

The exact shape depends on the rule for choosing the root when merging. DSU only needs to ensure all elements in the same set reach the same root.

## 2. Parent array representation

For elements numbered from \(1\) to \(n\), we use an array \(parent[1..n]\). Initialization:

~~~text
MAKE-SET(x):
    parent[x] = x
~~~

Finding the representative follows parent pointers until reaching a root:

~~~text
FIND(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

To merge two sets, first find the roots of both elements. If the two roots are equal, they already belong to the same set. If different, attach one root to the other:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    parent[ry] = rx
~~~

This implementation is correct regarding partitioning: every node in \(ry\)'s tree now follows parents to \(rx\). Yet if we always attach the second root under the first without considering size or height, the tree can become very deep.

## 3. Why can arbitrary linking create tall trees?

Consider a sequence of unions attaching the new root onto the old root in a chain-forming direction:

~~~text
UNION(1, 2)
UNION(2, 3)
UNION(3, 4)
UNION(4, 5)
...
~~~

Depending on the linking rule, the tree can take the shape:

~~~text
1
|
2
|
3
|
4
|
5
|
...
~~~

With \(n\) elements, the height can be \(n-1\). A single **FIND** at the end of the chain must traverse \(\Theta(n)\) parent pointers.

If there are \(m\) find operations on deep elements, total time can reach \(O(mn)\). Thus, using only a parent array with arbitrary root linking does not exploit set structure.

## 4. Union by size

Each root additionally stores the size of the set:

\[
size[root]=\text{number of elements in the tree rooted at }root.
\]

Initialization:

~~~text
MAKE-SET(x):
    parent[x] = x
    size[x] = 1
~~~

When merging two distinct sets, attach the smaller tree onto the larger tree:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if size[rx] < size[ry]:
        swap(rx, ry)

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
~~~

Only the size at a root is still used to decide subsequent merges. The **size** value at a node is no longer the size of its current subtree once that node becomes a non-root; it can be ignored or left un-updated.

### 4.1. Why is height only \(O(\log n)\)?

Consider an element \(x\). The depth of \(x\) increases only when the root of the tree currently containing \(x\) is attached as a child of another root.

By the union-by-size rule, the tree receiving \(x\) must have size at least equal to the attached tree. Therefore, after the two trees are merged:

\[
size_{\mathrm{new}}\geq2\,size_{\mathrm{old}}.
\]

Each time the depth of \(x\) increases, the size of the set containing \(x\) at least doubles. Initially size is 1 and cannot exceed \(n\). If \(d\) is the number of times depth increases:

\[
2^d\leq n
\quad\Longrightarrow\quad
d\leq\log_2 n.
\]

Therefore, even before using path compression, tree height is bounded:

\[
\boxed{h=O(\log n).}
\]

**FIND** takes \(O(\log n)\) time in the worst case. One **UNION** performs two **FIND** calls and then links roots in \(O(1)\), so it also has an \(O(\log n)\) bound.

## 5. Union by rank

Instead of storing size, we can store a quantity called **rank** at each root. Rank is an upper bound used to control height, not necessarily equal to the tree's true height.

Initialization:

~~~text
MAKE-SET(x):
    parent[x] = x
    rank[x] = 0
~~~

When merging two trees with different roots:

- The root with smaller rank is attached to the root with larger rank.
- If both ranks are equal, choose one root as parent and increment that root's rank by 1.

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if rank[rx] < rank[ry]:
        swap(rx, ry)

    parent[ry] = rx

    if rank[rx] == rank[ry]:
        rank[rx] = rank[rx] + 1
~~~

Rank increases only when two trees of equal rank are merged. The rank of a non-root node is no longer used to decide merges; its rank is kept as is.

### 5.1. Rank invariant

For every parent-child edge \(x\to parent[x]\), the parent's rank is greater than the child's rank:

\[
rank[parent[x]]>rank[x].
\]

This holds immediately after merging:

- If the two roots have different ranks, the lower-rank root is attached under the higher-rank root.
- If ranks are equal, the rank of the root chosen as parent increases by 1.

A root of rank \(r\) requires the set containing it to have at least \(2^r\) elements. Proof by induction: rank 0 needs one element; rank increases only when merging two trees of the same rank \(r-1\), each having at least \(2^{r-1}\) elements, so the new tree has at least \(2^r\) elements.

Because a set has at most \(n\) elements:

\[
2^{rank[root]}\leq n
\quad\Longrightarrow\quad
rank[root]\leq\lfloor\log_2n\rfloor.
\]

Rank increases strictly along every path from a node up to its root, so tree height is \(O(\log n)\).

### 5.2. Rank is not current height

After applying path compression, many nodes are connected directly to the root. True height can drop sharply, yet rank does not decrease. Therefore, **rank[x]** must not be read as the current height of the subtree rooted at \(x\).

Rank is monotonic historical information maintained to prove bounds and pick roots when merging. Path compression changes parent links without needing to decrease rank.

## 6. Path compression

Union by size or rank limits height to \(O(\log n)\). Path compression gradually flattens trees during representative lookup.

Recursive version:

~~~text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
~~~

If the path from \(x\) to the root is:

~~~text
x -> a -> b -> root
~~~

after **FIND(x)**, the nodes on the path are connected directly to the root:

~~~text
x ----\
a -----+--> root
b ----/
~~~

The root node still has its parent pointing to itself. Assigning the root as parent for nodes along the path does not change which set they belong to; it only shortens paths for future lookups.

### 6.1. Iterative implementation with two passes

Path compression can be done without recursion:

~~~text
FIND(x):
    root = x
    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next = parent[x]
        parent[x] = root
        x = next

    return root
~~~

The first pass finds the root. The second pass walks the old path again and links each node directly to the root. Variable **next** holds the old parent before updating, ensuring the rest of the path is not lost.

### 6.2. Does path compression change correctness?

No. Before compression, a node belongs to the set with root \(r\) if following parent pointers eventually reaches \(r\). After compression, it still points to that same \(r\). The representative does not change, so **FIND** results do not change.

Moreover, replacing a path with direct edges to the root cannot create cycles: the root points to itself, and other nodes only point to the root.

## 7. Combining union by rank and path compression

The two techniques address two complementary aspects:

- Union by rank or size prevents new trees from becoming too deep during merges.
- Path compression shortens paths traversed during **FIND** operations.

When combined:

~~~text
MAKE-SET(x):
    parent[x] = x
    rank[x] = 0

FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]

UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if rank[rx] < rank[ry]:
        swap(rx, ry)

    parent[ry] = rx
    if rank[rx] == rank[ry]:
        rank[rx] = rank[rx] + 1
~~~

**rank** can be replaced with **size** by attaching the smaller tree to the larger tree. Both do not need to be stored simultaneously if only one merge criterion is used.

Before path compression, union by rank guarantees \(O(\log n)\) depth. Path compression makes subsequent **FIND** calls faster. Whole-sequence analysis shows efficiency much stronger than the \(O(\log n)\) bound of individual operations.

## 8. Distinguishing single-operation time from whole-sequence cost

A single isolated **FIND** can still encounter a path of length \(O(\log n)\), even when the structure uses union by rank and path compression. The tiny bound of DSU is stated for the **total cost of an operation sequence**, i.e., amortized analysis.

Let:

- \(n\) be the number of elements created via **MAKE-SET**.
- \(m\) be the number of **FIND** and **UNION** operations after initialization.

With union by rank (or size) combined with path compression, the standard theorem gives total time:

\[
\boxed{O((n+m)\,\alpha(n))}
\]

under one common way of writing the bound. One may encounter tighter forms using the two-parameter inverse Ackermann function \(\alpha(m,n)\); function definition conventions may vary, yet all express extremely slow growth.

Therefore, the amortized cost per operation is:

\[
O(\alpha(n)).
\]

The function \(\alpha(n)\) is the inverse Ackermann function. It grows so slowly that it is tiny for all data sizes encountered in practice. However, theoretically it is not constant: one should not write the exact asymptotic bound as \(O(1)\).

This theorem must not be interpreted as claiming every **FIND** is guaranteed to take \(O(\alpha(n))\) time. The amortized bound applies to the total cost of the entire sequence, not as an independent worst-case bound for each individual operation.

## 9. Intuition behind the inverse Ackermann function

The Ackermann function is an extremely fast-growing function, much faster than many familiar iterated power families. The inverse Ackermann function \(\alpha(n)\) asks in reverse: how far up a very fast-growing hierarchy must one go to exceed \(n\)?

Because the original function grows extremely fast, the inverse grows extremely slowly. In DSU analysis, the Ackermann hierarchy is used to partition ranks into regions. Path compression typically moves a node to a parent with a higher rank; traversals across low-rank regions can be charged to a finite number of region advances. The number of regions to consider is bounded by \(\alpha(n)\).

This is the intuition behind the amortized proof. A full proof requires a way to group ranks and count how many times a node can be traversed within each group; merely saying the tree flattens after each **FIND** is insufficient to prove the inverse Ackermann bound.

In algorithm usage, three levels can be remembered:

| DSU configuration | Typical operation or sequence bound |
|---|---|
| Arbitrary linking, no compression | Can be \(O(n)\) for one operation |
| Union by rank/size, no compression | \(O(\log n)\) per operation |
| Union by rank/size and path compression | \(O(\alpha(n))\) amortized per operation over the sequence |

## 10. Amortized analysis is not probabilistic analysis

Two concepts are often confused:

- **Amortized analysis:** proves the total cost of any valid operation sequence is bounded, even when the sequence is chosen adversarially. No random input assumptions are needed.
- **Average or expected analysis:** averages over a probability distribution on inputs or operations.

DSU with union by rank and path compression has an amortized guarantee. We do not need to assume elements are merged in random order.

An operation sequence can contain a relatively expensive **FIND**. Earlier operations and that lookup itself modify the structure, making many later lookups cheaper. Amortized analysis sums the cost of the whole sequence to capture that trade-off.

## 11. A simple bound before using the Ackermann theorem

With union by rank or size, tree height does not exceed \(O(\log n)\). Therefore, even without using path-compression analysis:

\[
T_{\mathrm{FIND}}=O(\log n)
\]

in the worst case for one operation. One **UNION** calls **FIND** twice, so it is also \(O(\log n)\).

For \(m\) operations:

\[
T_{\mathrm{sequence}}=O(m\log n)
\]

in addition to the \(O(n)\) cost to create the initial sets.

This is a valid bound yet does not exploit the amortized benefit of path compression. When both techniques are used, the theorem gives a better bound:

\[
O((n+m)\alpha(n)).
\]

Presenting both bounds helps understand why union by rank matters and why looking only at height before each operation does not fully reflect the effectiveness of path compression.

## 12. Operation sequence example

Consider six elements \(1,\ldots,6\). We execute:

~~~text
MAKE-SET(1), ..., MAKE-SET(6)
UNION(1, 2)
UNION(3, 4)
UNION(1, 3)
FIND(4)
UNION(5, 6)
UNION(1, 5)
FIND(2)
FIND(6)
~~~

After the unions, all elements can belong to the same set. The representative returned by **FIND(2)** and **FIND(6)** must be identical.

When **FIND(4)** traverses several intermediate nodes, path compression can connect **4** directly to the root. A subsequent **FIND(6)** can also shorten the path for **6**. If these elements are queried repeatedly, search path depth is usually very small.

Note that the specific representative depends on merge order and rank tie-breaking rules. One should not assume a fixed element is always the root; it only matters that all elements in the same set return the same representative.

## 13. DSU in Kruskal's algorithm

Kruskal's algorithm finds a minimum spanning tree of a weighted undirected graph:

1. Sort edges in non-decreasing weight order.
2. Initially each vertex is its own set.
3. Iterate through each edge \((u,v)\).
4. If **FIND(u)** differs from **FIND(v)**, add the edge to the spanning tree and call **UNION(u,v)**.
5. Stop when \(V-1\) edges have been selected or edges are exhausted.

Pseudocode:

~~~text
KRUSKAL(V, E):
    for each vertex v:
        MAKE-SET(v)

    sort E by nondecreasing weight
    result = empty set

    for each edge (u, v) in E:
        if FIND(u) != FIND(v):
            add (u, v) to result
            UNION(u, v)

    return result
~~~

With \(V\) vertices and \(E\) edges:

- DSU initialization costs \(O(V)\).
- There are at most \(O(E)\) representative lookups.
- There are at most \(V-1\) successful unions.
- DSU costs \(O((V+E)\alpha(V))\) under the general bound.
- Sorting edges costs \(O(E\log E)\).

Thus total time is usually written:

\[
O(E\log E+(V+E)\alpha(V)).
\]

In simple graphs, \(\alpha(V)\) is tiny and sorting usually dominates. Even so, DSU still needs proper implementation to avoid making cycle checks expensive.

## 14. DSU for counting connected components

In an undirected graph, initially each vertex is a separate component. For each edge \((u,v)\), the two vertices are connected so we perform **UNION(u,v)**.

After processing all edges:

- Two vertices \(u,v\) are connected if and only if **FIND(u) == FIND(v)**.
- The number of connected components equals the number of remaining roots.

A **components** counter can be maintained:

~~~text
components = n

UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return false

    link roots using rank or size
    components = components - 1
    return true
~~~

Decrement the counter only when the two roots differ. If **UNION** is called on two elements already in the same set, the component count does not change.

With \(E\) edges, building connected components uses \(O((V+E)\alpha(V))\) time and \(O(V)\) memory for DSU, aside from graph storage memory if needed.

## 15. DSU and equivalence problems

DSU also models equivalence relations when operations only merge equivalence classes:

- Each element initially belongs to its own class.
- An equivalence assertion between \(x\) and \(y\) merges the two classes if they differ.
- **FIND** checks whether two elements belong to the same class.

For example, in a system merging accounts by identifiers confirmed to belong to the same entity, DSU can maintain groups as linking relations arrive. However, DSU only represents the current partition; it does not store full reasons or relation history if the application needs to query that information.

## 16. Limitations of DSU

Standard DSU supports merging sets, yet does not support splitting a set into two arbitrary sets.

Efficiently supported operations:

- Create a singleton set.
- Find representative.
- Merge two sets.
- Check whether two elements are in the same set.
- Count sets if a counter is maintained.

Operations not directly supported by standard DSU:

- Delete an element from a set while keeping exact partition structure.
- Split a previously merged set into two sets.
- Delete an arbitrary edge from a dynamic graph and update connected components in all cases.
- Answer union history queries unless separate history is stored.

Path compression also alters parent pointers during **FIND** operations. This is completely valid for ordinary DSU, yet unsuitable if an application must maintain an immutable history tree or undo operations. When rollback is needed, DSU without path compression combined with union by size and a stack recording changes is typically used.

## 17. DSU with rollback: trade-off between compression and undo

In some offline query-processing problems, we need to undo unions after leaving a search branch. Path compression modifies multiple parent pointers in a single **FIND**, making recording and undoing every change more complicated.

A rollback variant usually:

- Uses union by size to bound height to \(O(\log n)\).
- Does not use path compression.
- Before each modification, pushes old values onto a stack.
- When rolling back, restores values in reverse order.

With union by size and no path compression, each **FIND** has an \(O(\log n)\) bound. Each union only changes a constant number of states, so changes can be recorded in \(O(1)\) log entries. In return, we do not achieve the inverse Ackermann bound of DSU with path compression.

This is an example showing that optimizing a data structure's time must consider all requirements: if undo is needed, tree-flattening techniques may no longer fit.

## 18. Memory of DSU

For \(n\) elements, standard DSU stores:

- Array **parent**: \(O(n)\).
- Array **rank** or **size**: \(O(n)\).
- A few auxiliary variables and counters: \(O(1)\).

Total memory:

\[
S(n)=O(n).
\]

Each element has exactly one node in the forest. There is no need to store member lists for each set to perform **FIND** or **UNION**.

If recursive **FIND** is used, the call stack has maximum depth \(O(\log n)\) when combined with union by rank or size. An iterative version avoids the recursive stack, while still using \(O(n)\) memory for the DSU arrays.

## 19. Time bounds by configuration

| Configuration | Worst-case FIND for one call | Typical sequence total |
|---|---:|---:|
| Arbitrary linking, no compression | \(O(n)\) | Can be \(O(mn)\) |
| Union by size/rank, no compression | \(O(\log n)\) | \(O(m\log n)\) |
| Union by size/rank and path compression | \(O(\log n)\) is a simple single-call bound | \(O((n+m)\alpha(n))\) amortized |

Here \(m\) is the number of **FIND** and **UNION** operations, excluding the \(n\) **MAKE-SET** calls. The \(O(\log n)\) single-call worst-case bound in the last configuration is a safe bound from rank; the amortized theorem gives a tighter sequence total.

## 20. How to read an operation sequence when analyzing

When a problem gives a DSU operation sequence:

1. Count the number of elements created.
2. Count direct **FIND** calls and those triggered inside **UNION**.
3. Count successful merges; **UNION** on two elements in the same set does not change trees.
4. Identify whether union by rank or size is used.
5. Identify whether **FIND** uses path compression.
6. Choose the appropriate bound: \(O(\log n)\) per operation under rank, or \(O((n+m)\alpha(n))\) for the total sequence when both techniques are present.
7. Add initialization, sorting, or data-processing costs outside DSU.
8. Report \(O(n)\) memory separately.

Do not attach the amortized bound \(O(\alpha(n))\) to a single isolated operation and call it the operation's worst-case bound. Also do not omit the **FIND** calls hidden inside **UNION**.

## 21. Empirical measurement

To observe the impact of both techniques, one can run the same operation sequence on three implementations:

1. Arbitrary root linking, no compression.
2. Union by rank or size, no compression.
3. Union by rank or size, with path compression.

Record:

- Total **parent** reads.
- Number of **parent** updates.
- Maximum height before and after **FIND** phases.
- Total sequence runtime.
- Number of **UNION** calls that leave structure unchanged because two elements are already in the same set.

Test union sequences ordered to form long trees, repeated queries on deep elements, and random sequences. The same element count with different operation orders can yield different compression counts and observed costs.

For meaningful measurements, separate initialization time from operation time, run multiple trials, and keep identical input data across versions. Measurements do not replace the amortized theorem: one specific dataset does not represent every valid operation sequence.

## 22. Procedure for choosing and implementing DSU

When solving a problem with DSU:

1. **Check suitability:** does the problem only need merging groups and checking same-group membership, or does it need splitting/deletion?
2. **Identify elements:** map each object to an index from 1 to \(n\).
3. **Initialize:** set \(parent[x]=x\); set \(rank[x]=0\) or \(size[x]=1\).
4. **Choose merge rule:** use rank or size to attach the smaller tree under the larger tree.
5. **Implement FIND:** use path compression if rollback or preserving tree history is not needed.
6. **Implement UNION:** always find roots first; if both roots are equal, do not merge again.
7. **Maintain auxiliary info:** component count, set size, or root data are updated only at the new root.
8. **Analyze the whole sequence:** count operations and use the amortized bound when both techniques are present.
9. **Check correctness:** ensure each element has exactly one root and merges do not break the partition.
10. **Check edge cases:** unioning an element with itself, unioning two elements already in the same set, uninitialized elements, and sequences with only MAKE-SET.

## 23. Common mistakes

- **Using path compression alone without an appropriate merge rule:** cannot directly invoke the standard theorem for the combined rank/size and path compression configuration.
- **Arbitrary root linking:** trees can grow linearly tall and **FIND** can cost \(O(n)\).
- **Using rank as true height:** rank does not decrease after compression, so it no longer equals current height.
- **Comparing ranks of arbitrary elements:** merge decisions must use the ranks of the two roots returned by **FIND**.
- **Updating size at non-root nodes:** only the size at the representative root matters for future merges.
- **Incrementing rank when two ranks differ:** rank increments only when two roots of equal rank are merged and one is attached under the other.
- **Forgetting to check whether both roots are already equal:** merging two elements in the same set must not link a root to itself or wrongly decrement the component counter.
- **Calling \(O(\alpha(n))\) a worst-case bound for each operation:** this is an amortized bound for the sequence, not an isolated per-operation bound.
- **Confusing amortized with expected:** amortized analysis needs no probability distribution.
- **Using standard DSU for set-splitting operations:** DSU does not directly support deleting edges or dividing a set into subsets.
- **Ignoring FIND inside UNION:** each union usually performs two representative lookups.

## 24. Self-check

**Question 1.** What information does DSU maintain?

**Answer:** DSU maintains a partition of elements into disjoint sets, usually representing each set as a tree with a representative root.

**Question 2.** Which tree does union by size attach to which tree?

**Answer:** It attaches the root of the smaller tree as a child of the root of the larger tree, then adds the sizes at the new root.

**Question 3.** Why does union by size bound height to \(O(\log n)\)?

**Answer:** Each time an element's depth increases, the size of the set containing it at least doubles. Size cannot exceed \(n\), so depth increases at most \(\log_2 n\) times.

**Question 4.** Is rank the true height of the tree after path compression?

**Answer:** No. Rank is a historical upper bound used during merges; path compression reduces true height without decreasing rank.

**Question 5.** What does path compression perform?

**Answer:** When finding the root, it links nodes along the search path directly to the root, keeping the representative unchanged while making future lookups shorter.

**Question 6.** To what quantity does the \(O(\alpha(n))\) bound apply?

**Answer:** It is the amortized bound per operation across a sequence when combining union by rank/size with path compression; total time has the form \(O((n+m)\alpha(n))\).

**Question 7.** How does amortized analysis differ from expected-value analysis?

**Answer:** Amortization bounds the total cost of any valid operation sequence without requiring probability; expectation averages over a probability distribution.

**Question 8.** Why is standard DSU unsuitable if an arbitrary edge must be deleted and connected components split again?

**Answer:** Unions discard the structural information needed to split sets. Standard DSU supports monotonic merging and lacks general set splitting.

## Conclusion

DSU represents each disjoint set as a tree with a representative root. Union by size or rank ensures trees never get too deep, with \(O(\log n)\) height; path compression flattens searched paths and makes subsequent operations cheaper. When combining both techniques, the total cost of \(n\) initializations and \(m\) **FIND/UNION** operations is bounded by \(O((n+m)\alpha(n))\), yielding nearly constant amortized cost per operation yet not strictly \(O(1)\). One must distinguish single-operation bounds from whole-sequence bounds, and amortized analysis from probabilistic expectation. DSU is especially useful for Kruskal's algorithm and connected components, yet does not support set splitting or arbitrary edge deletion; when rollback is needed, path compression is usually traded off to keep change history simple.
