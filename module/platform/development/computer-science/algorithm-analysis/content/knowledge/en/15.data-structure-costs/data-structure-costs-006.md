# Binary search trees by height and the effect of pre-sorted inputs

A binary search tree (BST) stores keys according to an ordering relation: keys in the left subtree are smaller than the key at the node, while keys in the right subtree are larger than the key at the node, under the convention disallowing duplicate keys in the basic model. Thanks to this property, searching only needs to follow a single path from the root down to a node or an empty position. The cost of the path depends directly on the height of the tree.

A non-self-balancing BST can be very efficient if the tree shape is relatively balanced, yet can degenerate into a linked list if data is inserted in ascending or descending order. Then searching, inserting, and deleting can grow from \(O(\log n)\) to \(O(n)\), while building the tree by sequential insertion can cost \(O(n^2)\). Therefore, analyzing a BST must consider both the number of nodes and the order in which data enters the structure.

This lesson belongs to the **Data Structure Costs** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on the relationship between BST height, insertion order, operation costs, and ways to control skewed trees.

## 1. Ordering property of a BST

In a BST containing distinct keys, for every node \(x\):

- Every key in the left subtree of \(x\) is smaller than the key at \(x\).
- Every key in the right subtree of \(x\) is larger than the key at \(x\).
- Both the left and right subtrees must also satisfy the BST property.

For example, inserting the keys \(8,3,10,1,6,14,4,7,13\) in that order produces the tree:

~~~text
          8
        /   \
       3     10
      / \      \
     1   6      14
        / \     /
       4   7   13
~~~

To search for key \(7\), we compare with \(8\) and go left; compare with \(3\) and go right; compare with \(6\) and go right; then encounter \(7\). Each comparison determines at most one direction, so the number of comparisons is proportional to the search path length.

A BST does not require the two subtrees to have close heights. The BST condition only specifies key ordering, not automatic shape balancing.

## 2. Tree height and analysis notation

Let \(n\) be the number of nodes in the tree. We define height \(h\) as the number of edges on the longest path from the root to a leaf. Under this convention:

- An empty tree has height \(-1\).
- A tree with only one node has height \(0\).
- A path-shaped tree of \(n\) nodes has height \(n-1\).

Some texts count nodes on the path instead of edges; then the values increase by 1. This difference does not change asymptotic classes.

For a BST:

- Search visits at most \(h+1\) nodes.
- New insertion follows a path from the root to an empty position, also taking \(O(h+1)\) time.
- Deleting a node requires finding that node and possibly finding a successor or predecessor, so time remains \(O(h+1)\).
- Traversing the entire tree visits \(n\) nodes, thus requiring \(\Theta(n)\) time regardless of whether the tree is balanced or skewed.

Therefore, for operations following a single path:

\[
T_{\mathrm{search}}(n),\
T_{\mathrm{insert}}(n),\
T_{\mathrm{delete}}(n)=O(h+1).
\]

To convert a height-based bound into a node-count bound, we must know the tree's shape or have a balancing guarantee.

## 3. Minimum and maximum possible heights

A binary tree of height \(h\) contains at most:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nodes. Therefore, if the tree has \(n\) nodes:

\[
n\leq2^{h+1}-1
\quad\Longrightarrow\quad
h\geq\log_2(n+1)-1.
\]

The height of any binary tree with \(n\) nodes is therefore at least \(\Omega(\log n)\). A nearly complete tree achieves height \(\Theta(\log n)\).

At the opposite extreme, a tree can have only one node at each level. Then:

\[
h=n-1=\Theta(n).
\]

Thus, for a BST without a balancing mechanism, height can lie in the range:

\[
\Omega(\log n)\leq h\leq O(n),
\]

and both endpoints can occur.

## 4. Insertion order determines tree shape

A standard BST is built by inserting keys one by one:

1. If the tree is empty, the new key becomes the root.
2. If the key is smaller than the current node, continue in the left subtree.
3. If the key is larger than the current node, continue in the right subtree.
4. When reaching an empty position, create a new node there.

Each key's position depends on the keys inserted before it. Therefore, the same set of keys can produce trees with very different heights depending on insertion order.

For example, the key set \(\{10,20,30,40,50,60,70\}\):

- Inserting in ascending order creates a right chain.
- Inserting in descending order creates a left chain.
- Inserting a key near the median first, then alternating the medians of the two halves, can create a balanced tree.

The key set is unchanged, yet search and update costs change dramatically due to different tree shapes.

## 5. Example 1: inserting keys in ascending order

Consider the sequence:

\[
10,20,30,40,50.
\]

Inserting \(10\) creates the root. Each subsequent key is larger than all existing keys, so it is always placed in the right subtree of the largest node:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

With \(n\) distinct keys inserted in ascending order, the tree has the form:

~~~text
k1
  \
   k2
     \
      k3
        \
         ...
           \
            kn
~~~

Height:

\[
h=n-1=\Theta(n).
\]

Finding the largest key requires traversing almost the entire tree. Finding a key at an arbitrary position can also require comparisons linear in its position.

### 5.1. Tree construction cost

The first insertion needs comparisons with no nodes. The second insertion traverses 1 node. The third traverses 2 nodes. The total number of comparisons has the form:

\[
0+1+2+\cdots+(n-1).
\]

Hence:

\[
\sum_{i=0}^{n-1}i
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Thus, building an unbalanced BST by inserting an ascending sequence takes \(\Theta(n^2)\) time in the key-comparison model.

### 5.2. Search cost

After construction, searching for key \(x\) can traverse up to \(n\) nodes:

\[
T_{\mathrm{search}}(n)=\Theta(n)
\]

in the worst case. At this point the BST behaves nearly like a linked list, while still paying node and pointer management costs.

## 6. Example 2: inserting keys in descending order

Consider the sequence:

\[
50,40,30,20,10.
\]

Each new key is smaller than every previously inserted key so it is always placed in the left subtree:

~~~text
        50
       /
      40
     /
    30
   /
  20
 /
10
~~~

The height is still \(n-1\), total tree construction cost is still \(\Theta(n^2)\), and worst-case search is still \(\Theta(n)\).

Whether the tree skews left or right does not matter for asymptotic class. What matters is that each node has only one child and search paths can be linearly long.

## 7. Example 3: same key set, different insertion order

Consider the key set:

\[
\{10,20,30,40,50,60,70\}.
\]

If inserted in the order:

\[
40,20,60,10,30,50,70,
\]

we obtain:

~~~text
          40
        /    \
      20      60
     /  \    /  \
   10   30  50   70
~~~

The tree has height \(2=\Theta(\log 7)\), whereas the ascending-insertion tree has height \(6\). Searching in this tree requires at most 3 comparisons, instead of at most 7 in the path-shaped tree.

With \(n\) keys, if we always pick the median as the root of each sorted segment and recursively build both halves, the height is \(\Theta(\log n)\).

## 8. Analyzing search cost by height

BST search starts at the root and at each node:

- Returns if the target key equals the current key.
- Goes left if the target key is smaller.
- Goes right if the target key is larger.
- Reports not found if encountering a null pointer.

Each step descends one level, so the maximum number of comparisons is proportional to height:

\[
T_{\mathrm{search}}(n)=O(h+1).
\]

If the search succeeds, the depth of the node containing the key determines the number of steps. If the search fails, the path to the empty position determines the number of steps.

For a balanced tree:

\[
h=\Theta(\log n)
\quad\Longrightarrow\quad
T_{\mathrm{search}}(n)=O(\log n).
\]

For a degenerate tree:

\[
h=\Theta(n)
\quad\Longrightarrow\quad
T_{\mathrm{search}}(n)=O(n).
\]

This is the worst-case bound for the tree structure. If frequently searched keys happen to lie near the root, average time over a specific query workload can be smaller; yet one cannot use that in place of a worst-case guarantee.

## 9. Analyzing insertion cost

Inserting a new key must locate the appropriate empty position. The process follows a search path:

\[
T_{\mathrm{insert}}(n)=O(h+1).
\]

Once the position is found, creating a new node usually takes \(O(1)\) time. The position-finding cost dominates total time.

If the tree has skewed into a path, inserting a key may require comparing against nearly all \(n\) existing nodes. If inserting an ascending sequence sequentially, the total time of the whole process is:

\[
\Theta(1)+\Theta(2)+\cdots+\Theta(n)
=\Theta(n^2).
\]

If the tree is kept balanced after each insertion, height is bounded by \(O(\log n)\), so \(n\) insertions take \(O(n\log n)\) total time, aside from rebalancing repair costs which are typically constant or \(O(1)\) rotations per update depending on the structure.

## 10. Analyzing deletion cost

Deleting a key in a BST has three cases:

1. **Leaf node:** detach the node from its parent.
2. **Node with one child:** link the parent directly to the single child.
3. **Node with two children:** replace the node's key or content with its in-order successor (smallest in the right subtree) or predecessor (largest in the left subtree), then delete the replacement node from its old position.

Finding the node to delete takes \(O(h+1)\). Finding the successor or predecessor also descends a path in the tree, at most \(O(h+1)\). Relinking children and updating pointers afterward usually takes \(O(1)\).

Therefore:

\[
T_{\mathrm{delete}}(n)=O(h+1).
\]

In a degenerate BST, deletion can still cost \(\Theta(n)\). Deleting nodes does not automatically balance a tree; a subsequent sequence of updates can still preserve or create a skewed shape.

## 11. Tree traversal does not depend on balance in the same way

Inorder, preorder, or postorder traversals visit every node exactly once:

\[
T_{\mathrm{traversal}}(n)=\Theta(n).
\]

With a BST, inorder traversal outputs keys in non-decreasing order (if duplicate-key handling rules are consistently defined). Whether the tree is balanced or skewed does not change the number of nodes to visit.

However, the stack space of recursive traversal depends on height:

\[
S_{\mathrm{stack}}(n)=O(h+1).
\]

Thus, full tree traversal remains linear in time, yet can use \(O(\log n)\) stack in a balanced tree or \(O(n)\) stack in a degenerate tree. Iterative traversal with an explicit stack can also need up to \(O(h)\) memory.

## 12. Average cost and random order

The ascending-insertion case shows that the worst-case bound of a BST is usually linear. Yet if distinct keys are inserted in a random permutation independent of key values, the tree shape is usually more balanced in expectation.

For a BST built from a random insertion order:

- Expected depth of a typical key node is \(O(\log n)\).
- Expected height of the tree is \(O(\log n)\).
- Expected search or insertion time is usually \(O(\log n)\) under an appropriate random model.
- The worst-case bound remains \(O(n)\), because a permutation producing a skewed tree can still occur.

Two statements must be distinguished:

- **Expected:** average over an assumed random distribution.
- **Worst-case guarantee:** holds for every valid insertion order.

A system may receive data in structured order, such as increasing timestamps, increasing IDs, or already-sorted results. One cannot assume input order is random unless the application guarantees it.

## 13. Example of random order and total cost

In a random BST with distinct keys, the probability that the key of rank \(i\) appears at the root depends on its position in the permutation. Once the root is chosen, smaller and larger keys are partitioned into the two subtrees.

Expected-value analysis can be formulated via a recurrence on the sizes of the two subtrees. Intuitively, each random split often creates two parts that are not overly lopsided in many cases, so expected depth grows logarithmically.

However, a single split can be very skewed, and a sequence of skewed splits with small probability can still create linear depth. Therefore, an expected result does not eliminate the worst case.

When reporting complexity, state clearly:

| Model | Search cost |
|---|---:|
| Arbitrary BST, worst case | \(O(n)\) |
| BST with known height \(h\) | \(O(h+1)\) |
| BST built from random insertion order, expected | \(O(\log n)\) |
| Self-balancing BST with height guarantee | \(O(\log n)\) in worst case |

## 14. Why does sorted data cause degeneration?

Suppose keys are inserted in ascending order:

\[
k_1<k_2<\cdots<k_n.
\]

When inserting \(k_i\), every existing key is smaller than \(k_i\). Starting from the root, the algorithm always goes right to the current largest node and attaches \(k_i\) as its right child.

Therefore, the new node always becomes the last element of a right path. After \(n\) insertions, the tree has \(n\) nodes and height \(n-1\).

For descending order, the argument is symmetric: each new key goes left at every step and the tree becomes a left path.

This is not a bug in BST comparison. The insertion algorithm is strictly obeying the ordering rule. The issue is that a basic BST has no self-balancing operation after insertion.

## 15. Strategies to limit skewed trees

There are several ways to reduce the risk of BST degeneration.

### 15.1. Building from sorted data by picking the median

If all keys are already available and sorted, we can choose the middle element as the root, then recursively build the two halves:

~~~text
build_balanced(A, left, right):
    if left > right:
        return null

    mid = floor((left + right) / 2)
    node = new Node(A[mid])
    node.left = build_balanced(A, left, mid - 1)
    node.right = build_balanced(A, mid + 1, right)
    return node
~~~

Each element is used to create exactly one node, so construction time is \(\Theta(n)\) if the input is already sorted. The tree has height \(\Theta(\log n)\), while the build call stack is \(O(\log n)\) because each recursion splits the segment roughly in half.

If the input is unsorted, sorting first is needed, usually costing \(O(n\log n)\) with an efficient comparison sort. Then total time is \(O(n\log n)\).

### 15.2. Inserting in median order

If only standard BST insertion is available, one can reorder insertions by median first, then sequentially insert medians of subsegments. This builds a relatively balanced tree under some assumptions on keys and duplicate rules.

However, inserting each element into a standard BST still must locate its position. With height kept near logarithmic under the chosen order, total cost is usually \(O(n\log n)\), larger than building directly from a sorted array in \(O(n)\).

### 15.3. Self-balancing binary search trees

AVL trees and Red-Black trees maintain balance conditions after insertion and deletion. They can perform local rotations to adjust tree shape.

- AVL trees strictly control the height difference between the two subtrees.
- Red-Black trees use color properties and structural relations to bound height to \(O(\log n)\).

Thanks to height guarantees, searching, inserting, and deleting all have \(O(\log n)\) bounds in the worst case.

### 15.4. Randomized structures

A Treap combines BST keys with random heap priorities. With suitably chosen independent priorities, expected height is \(O(\log n)\). Randomized structures are useful when wanting to avoid excessive sensitivity to input order, yet expected guarantees must be distinguished from worst-case guarantees.

## 16. Comparing regular BST and self-balancing BST

| Property | Non-self-balancing BST | Self-balancing BST |
|---|---|---|
| Key ordering condition | Yes | Yes |
| \(O(\log n)\) height guarantee | No | Yes |
| Worst-case search | \(O(n)\) | \(O(\log n)\) |
| Worst-case insert | \(O(n)\) | \(O(\log n)\) |
| Worst-case delete | \(O(n)\) | \(O(\log n)\) |
| Structural update | Simple node linking | May require rotations or relinking |
| Management cost | Usually smaller | Extra balance metadata and tree-repair operations |

A regular BST has the advantage of simplicity and can be fast on small data or favorable input orders. Self-balancing trees add management cost to keep height bounds, thereby preventing degeneration on unfavorable input orders.

## 17. Duplicate keys and effect on height

The basic model above assumes distinct keys. In real applications, duplicate keys can appear. A clear rule must be chosen:

- Reject duplicate keys.
- Store an occurrence count inside the same node.
- Store a list of values with the same key at one node.
- Always route equal keys to a fixed side.

If all duplicate keys are routed to the same side, a sequence of identical keys can form a path of length \(\Theta(n)\). Storing an occurrence count at the same node avoids increasing height just because many records share the same key.

Duplicate-key rules also affect correctness of searching, inorder traversal, insertion, and deletion. One must not apply balanced-tree arguments to data with duplicate keys without stating how they are represented.

## 18. Memory cost by height

Each BST node usually stores a key and two left/right pointers. Even if a parent pointer is added, memory per node remains \(O(1)\). Thus, storing the entire tree requires:

\[
S_{\mathrm{tree}}(n)=\Theta(n).
\]

Height mainly affects auxiliary memory of recursive operations:

- Recursive search: \(O(h)\) stack.
- Recursive insert: \(O(h)\) stack.
- Recursive delete: \(O(h)\) stack.
- Recursive traversal: \(O(h)\) stack.

With a balanced tree, stack space is \(O(\log n)\). With a degenerate tree, stack space can be \(O(n)\), risking stack overflow when \(n\) is large.

Iterative versions can eliminate the recursive call stack, yet if returning to parent nodes is needed, the algorithm may have to keep parent pointers or an explicit stack. One must account for the memory of the replacement mechanism, not merely look at removing recursion.

## 19. Range queries and effect of skewed trees

A BST can support querying keys in an interval \([L,R]\) via pruned traversal:

- Skip the left subtree if the current key is smaller than \(L\) and all left keys are even smaller.
- Skip the right subtree if the current key is larger than \(R\) and all right keys are even larger.
- Record the node if its key lies within the range.

If there are \(k\) output keys, a common bound for a balanced tree is \(O(\log n+k)\) under an appropriate pruned query method. For an unbalanced tree, cost can depend on height:

\[
O(h+k)
\]

in many query models, though the actual path and number of visited nodes also depend on where the query range sits. A skewed tree can cause finding the starting point or traversing a long branch to cost \(O(n)\).

If \(k\) keys must be output, the output alone requires \(\Omega(k)\) time. A data structure cannot eliminate the lower bound imposed by result size.

## 20. Comparison with a sorted array

If data is rarely updated and mainly needs searching, a sorted array allows binary search in \(O(\log n)\) time. Yet inserting or deleting in the middle of an array usually requires shifting \(O(n)\) elements.

A balanced BST provides \(O(\log n)\) search, insertion, and deletion in the worst case, in exchange for storing pointers and managing node structures.

An ordinary unbalanced BST does not guarantee this advantage: when the tree skews, searching can also be \(O(n)\), while still incurring the tree's pointer memory cost.

| Structure | Search | Insert | Delete |
|---|---:|---:|---:|
| Unsorted array | \(O(n)\) | \(O(1)\) at back if space remains | \(O(n)\) if order must be preserved |
| Sorted array | \(O(\log n)\) | \(O(n)\) | \(O(n)\) |
| Regular BST | \(O(h)\), worst-case \(O(n)\) | \(O(h)\), worst-case \(O(n)\) | \(O(h)\), worst-case \(O(n)\) |
| Self-balancing BST | \(O(\log n)\) | \(O(\log n)\) | \(O(\log n)\) |

Structure choice should be based on search/update ratio, worst-case bound requirements, memory cost, and data ordering characteristics.

## 21. Empirically measuring height and operation costs

To test the effect of input order, one can create multiple datasets containing the same key set:

1. Ascending order.
2. Descending order.
3. Random order.
4. Nearly ascending order or containing sorted runs.
5. Median-first order followed by subsegments.

For each case, measure:

- Final height of the tree.
- Total number of comparisons when building the tree.
- Time to insert all keys.
- Number of comparisons for successful and unsuccessful searches.
- Time to delete selected keys.
- Node memory and maximum stack depth.

Use the same key set to isolate the effect of order from the effect of key values. Run multiple random permutations to observe the distribution, not just a single run.

Empirical measurements are affected by the allocator, cache, pointer layout, and hardware. Measurements help check trends, while proofs of \(O(n)\), \(O(\log n)\), or \(\Theta(n^2)\) must rest on structure and input model.

## 22. Procedure for analyzing a BST

When evaluating a BST in a problem, proceed as follows:

1. **Identify key rules:** are keys distinct, and how are duplicate keys handled?
2. **Identify construction method:** sequential insertion, building from a sorted array, or using a self-balancing tree?
3. **Identify input model:** arbitrary order, ascending, descending, nearly sorted, or random?
4. **Compute or bound height:** use \(h\) as an intermediate parameter.
5. **Analyze each operation:** search, insert, and delete usually follow one path and thus cost \(O(h+1)\).
6. **Sum tree construction cost:** if inserting sequentially, sum the cost of each insertion; do not take the cost of just one operation.
7. **Account for memory:** separate \(O(n)\) node memory from \(O(h)\) stack space of recursive operations.
8. **Distinguish expected and worst-case:** random order can yield logarithmic expectation yet does not create a worst-case guarantee for a regular BST.
9. **Consider alternatives:** if an \(O(\log n)\) bound is needed for every input, use AVL, Red-Black, or an appropriate self-balancing structure.
10. **Measure on representative data:** compare height, comparisons, runtime, and memory.

## 23. Common mistakes

- **Assuming a BST always has height \(\log n\):** a basic BST is not self-balancing; height can be \(n-1\).
- **Considering only key count while ignoring insertion order:** the same set of keys can form a balanced or degenerate tree.
- **Using an expected bound as a worst-case guarantee:** random order can perform well on average yet still has linear cases.
- **Analyzing only one operation and forgetting total build cost:** inserting an ascending sequence produces sum \(0+1+\cdots+(n-1)=\Theta(n^2)\).
- **Confusing traversal time with search time:** full tree traversal always visits \(n\) nodes, whereas search depends on height.
- **Ignoring recursive stack:** a skewed tree can cause linear call depth and stack overflow.
- **Assuming duplicates are handled automatically:** representation rules and their effect on height must be stated.
- **Treating median insertion and direct building as having the same cost:** building from a sorted array can be \(O(n)\), whereas inserting keys one by one into a regular BST can be \(O(n\log n)\) even when insertion order is well chosen.
- **Ignoring balancing cost:** AVL or Red-Black trees need additional structural update operations to maintain height guarantees.

## 24. Self-check

**Question 1.** Why does search cost in a BST depend on height?

**Answer:** Each comparison selects only one subtree, so the algorithm follows a single path from the root downward. The number of nodes on the longest path is bounded by \(h+1\).

**Question 2.** Inserting \(n\) distinct keys in ascending order into a regular BST produces a tree of what height?

**Answer:** \(n-1\) edges under the edge-counting height convention, because each new key becomes the right child of the current largest node.

**Question 3.** What is the total time to build a BST by inserting an ascending sequence?

**Answer:** \(\Theta(n^2)\), because insertions require roughly 0, 1, 2, ..., \(n-1\) comparisons respectively.

**Question 4.** Can the same set of keys produce different trees?

**Answer:** Yes. Insertion order determines each key's position and therefore determines tree shape, height, and operation costs.

**Question 5.** If building a BST from a sorted array by recursively picking the median as root, what is the build time?

**Answer:** \(\Theta(n)\), because each element creates exactly one node and is processed once.

**Question 6.** In what guarantee does a self-balancing BST differ from a regular BST?

**Answer:** AVL and Red-Black trees maintain \(O(\log n)\) height in the worst case, giving search, insert, and delete a logarithmic bound.

**Question 7.** Does inorder traversal time depend on height or node count?

**Answer:** Time is \(\Theta(n)\), because every node must be visited. Stack memory of the recursive version depends on height \(O(h)\).

**Question 8.** Why cannot the \(O(\log n)\) expected result of random insertion order be used as a guarantee for every input?

**Answer:** Expectation only holds under the assumed random distribution. A specific insertion order such as ascending can still create a skewed tree of height \(\Theta(n)\).

## Conclusion

Operation costs on a BST depend directly on height \(h\): search, insert, and delete cost \(O(h+1)\), while full tree traversal requires \(\Theta(n)\) time. A regular BST does not guarantee logarithmic height. When inserting keys in ascending or descending order, the tree can degenerate into a path, making height \(\Theta(n)\), search linear, and total build cost \(\Theta(n^2)\). Favorable or random insertion orders can yield shorter trees, yet only self-balancing structures guarantee \(O(\log n)\) for all inputs. When analyzing, separate node count, height, total build cost, individual operation cost, and stack memory to accurately evaluate the impact of pre-sorted data.
