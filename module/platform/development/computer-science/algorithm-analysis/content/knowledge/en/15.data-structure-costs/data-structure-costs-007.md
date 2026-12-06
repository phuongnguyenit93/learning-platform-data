# Balanced trees and maintenance cost of auxiliary metadata

*Chapter: Data Structure Costs*

Balanced binary search trees keep height at \(O(\log n)\), allowing search, insertion, and deletion to run in logarithmic time. To maintain balance and support rich queries, each node often stores additional information such as subtree height, balance factor, child count, sum of values, minimum/maximum value, or maximum endpoint of an interval.

These extra fields are called **auxiliary metadata** (or augmentation). They enable fast query responses, yet must be updated when the tree structure changes. An insertion can alter information at the leaf, ancestors along the search path, and some nodes affected by rotations. Since a balanced tree has logarithmic height, the number of nodes needing updates is usually also \(O(\log n)\), provided each metadata recomputation has constant cost.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Counting metadata updates is part of analyzing operation costs on data structures.

## 1. Why do trees need auxiliary metadata?

A binary search tree stores keys in order: keys in the left subtree are smaller than the node's key, and keys in the right subtree are larger than the node's key. If the tree has height \(h\), searching for a key visits at most \(h+1\) nodes.

When the tree becomes unbalanced, \(h\) can grow to \(n-1\), causing search to degrade to \(O(n)\). AVL trees and red-black trees maintain balance conditions to guarantee:

\[
h=O(\log n).
\]

Besides left/right links and the key, a node can store:

- Subtree height to check AVL balance.
- Red/black color or information related to red-black tree invariants.
- Number of nodes in the subtree to find the \(k\)-th element.
- Sum, min, max, or another aggregation over the subtree.
- Maximum endpoint of intervals in an interval tree.
- Hash value of a string or structure represented by the tree.

Metadata increases memory per node and adds work during updates. In exchange, it can turn a query that would traverse many nodes into an \(O(\log n)\) query.

## 2. Where is a node's metadata usually computed from?

A convenient design is defining the auxiliary metadata at node \(v\) from the node's own data and its two subtrees:

\[
M(v)=F\bigl(value(v),M(left(v)),M(right(v))\bigr).
\]

By convention, the metadata of an empty tree is an appropriate base value. Then, after modifying a child node, we can recompute the parent's metadata by calling the combining function \(F\).

For example, subtree size:

\[
size(v)=1+size(left(v))+size(right(v)).
\]

Sum of keys in the subtree:

\[
sum(v)=key(v)+sum(left(v))+sum(right(v)).
\]

Maximum value in the subtree:

\[
max(v)=\max\{key(v),max(left(v)),max(right(v))\}.
\]

Height:

\[
height(v)=1+\max\{height(left(v)),height(right(v))\}.
\]

If each computation \(F\) uses only a fixed number of operations, the cost of updating metadata at one node is \(O(1)\).

### 2.1. Combinable metadata

Tree-friendly metadata can usually be computed from the metadata of the two subtrees and the data at the parent node. This property allows modifying one branch and then updating upward to the root.

For example:

| Metadata | Formula at node | Typical recomputation cost |
|---|---|---:|
| Subtree node count | \(1+size(L)+size(R)\) | \(O(1)\) |
| Key sum | \(key+sum(L)+sum(R)\) | \(O(1)\) |
| Min/max | min or max of three values | \(O(1)\) |
| Height | \(1+\max(height(L),height(R))\) | \(O(1)\) |
| XOR sum | \(key\oplus xor(L)\oplus xor(R)\) | \(O(1)\) |
| Subtree hash | Combine hashes of two children and key | \(O(1)\) if combine operation has fixed cost |
| Sorted list of entire subtree | Merge two child lists | Can be \(O(size(v))\) |

Not every auxiliary field can be computed in \(O(1)\). If each update must merge a large array or scan an entire subtree, total cost can exceed \(O(\log n)\), even though the number of visited nodes is only logarithmic.

## 3. Why does only one path need to be updated?

When inserting key \(x\) into a binary search tree, the algorithm walks from the root down to a leaf via comparisons. The new node is attached at an empty position along that path.

Only nodes on the path from the root to the insertion point have their subtrees altered. Subtrees outside the path are unchanged, so their metadata remains correct.

After insertion, the algorithm updates upward from the new node to the root:

1. Recompute the parent's metadata from its two subtrees.
2. Check the balance condition at that node.
3. If needed, perform a rotation or rebalance.
4. Update metadata of nodes affected by the rotation.

If the tree height is \(h\), there are at most \(h+1\) nodes on the path. With a balanced tree, \(h=O(\log n)\), so the number of metadata recomputations on the path is \(O(\log n)\).

Deleting a node has a similar structure. The two-child case usually replaces the key or content with the in-order successor/predecessor, then deletes the replacement node along a path. Ancestors whose subtrees change must be updated.

## 4. Updating metadata after a rotation

A rotation changes a few parent-child links while preserving the in-order sequence of keys. A left rotation only changes the relationship between two main nodes and one middle subtree.

Before left rotation at \(x\):

~~~text
        x
       / \
      A   y
         / \
        B   C
~~~

After the rotation:

~~~text
          y
         / \
        x   C
       / \
      A   B
~~~

Only the metadata of \(x\) and \(y\) needs direct recomputation. The order must be:

1. Recompute \(x\), because \(x\)'s new subtrees are \(A\) and \(B\).
2. Recompute \(y\), because \(y\)'s new subtrees consist of the newly updated tree rooted at \(x\) and \(C\).

Pseudocode:

~~~text
rotate_left(x):
    y = x.right
    B = y.left

    x.right = B
    y.left = x

    pull(x)       # cập nhật nút thấp hơn trước
    pull(y)       # rồi cập nhật gốc mới
    return y
~~~

Here **pull(v)** recomputes all metadata of \(v\) from its key and the metadata of its two children. Right rotation is symmetric with the corresponding update order.

A single rotation requires a constant number of metadata computations if each auxiliary field has an \(O(1)\) combining function. A double rotation consists of two single rotations, so it also needs only \(O(1)\) metadata recomputations at the directly affected nodes.

## 5. Counting updates: path plus rotations

Let:

- \(h\): tree height before or during the operation.
- \(r\): number of single rotations performed.
- \(k\): number of metadata fields stored per node.
- \(c\): cost of recomputing one metadata field.

A general bound for metadata update work is:

\[
O(khc+ krc).
\]

If \(k\) is constant, \(c=O(1)\), and the number of rotations is \(r=O(h)\), then:

\[
T_{\mathrm{metadata}}=O(h)=O(\log n).
\]

This is a conservative count: a node may be recomputed more than once if it both lies on the path and participates in a rotation. The number of recomputations is still bounded by the number of nodes on the path plus a constant per rotation.

The number of **actual writes** can be smaller than the number of recomputations. For instance, a min or max value might not change after insertion. An implementation may stop propagating certain metadata fields when values do not change, yet the worst-case bound usually remains \(O(\log n)\).

## 6. AVL trees: updating height and balance factor

An AVL tree requires at every node that the height difference between the left and right subtrees does not exceed 1:

\[
|height(left(v))-height(right(v))|\le1.
\]

The auxiliary metadata typically stored is the height of each subtree or the balance factor:

\[
bf(v)=height(left(v))-height(right(v)).
\]

During insertion or deletion:

- The search path has length \(O(\log n)\).
- Heights and balance factors of ancestors may need updating.
- If an unbalanced node appears, perform one of the single or double rotation types.

### 6.1. Insertion in AVL

After inserting a node, height changes can propagate back up to ancestors. At the first unbalanced ancestor along the bottom-up path, a single or double rotation restores balance. In standard AVL insertion, only one rebalancing point is needed, i.e., at most two single rotations in one double rotation.

However, other metadata such as subtree size or key sum may still need updating along the entire path from the insertion point up to the root. Therefore, one must not conclude that the number of updates to all metadata is \(O(1)\) just because the number of rebalancing points after insertion is constant.

### 6.2. Deletion from AVL

After deletion, subtree height can decrease and unbalance multiple ancestors in turn. Rebalancing may continue at multiple levels, so the number of single rotations in the worst case is \(O(\log n)\).

Each rotation still fixes only a constant number of nodes. The total number of nodes updated by the path and rotations therefore remains \(O(\log n)\), if metadata at each node has constant recomputation cost.

## 7. Red-black trees: colors, recoloring, and metadata

A red-black tree maintains invariants on node colors and the number of black nodes on root-to-leaf paths. These invariants guarantee \(O(\log n)\) height.

The primary balance metadata is the red/black color along with link structure. After insertion or deletion, the algorithm fixes violations by:

- Recoloring some nodes.
- Performing left or right rotations.
- Continuing to check color relations at ancestors as needed.

In the standard red-black tree algorithm:

- Insertion can require \(O(\log n)\) recoloring steps, yet the number of rotations is bounded by a constant (usually at most two single rotations).
- Deletion can require \(O(\log n)\) color-fixing steps; the number of rotations is also bounded by a constant in the standard algorithm (usually at most three single rotations).

If a red-black tree is augmented with **size**, **sum**, or **max**, those fields still must be updated along the affected path. Thus total metadata work remains \(O(\log n)\), even when the number of rotations is constant.

## 8. Example: order-statistic trees

An order-statistic tree is a balanced search tree storing an additional subtree size:

\[
size(v)=1+size(left(v))+size(right(v)).
\]

Thanks to the **size** field, we can find the \(k\)-th smallest element in ascending order without traversing the entire tree.

At node \(v\), set:

\[
L=size(left(v)).
\]

- If \(k=L+1\), the key at \(v\) is the \(k\)-th element.
- If \(k\le L\), continue searching in the left subtree with the same \(k\).
- If \(k>L+1\), continue searching in the right subtree with the new index \(k-L-1\).

Each step descends one level of the tree. Since height is \(O(\log n)\), the \(k\)-th element selection query takes \(O(\log n)\) time.

### 8.1. Cost of maintaining size

When inserting a key, every ancestor on the path to the insertion point has its subtree size incremented by 1. There are \(O(\log n)\) ancestors, so there are \(O(\log n)\) **size** updates.

When deleting, the sizes of the involved subtrees decrement by 1. The number of nodes needing updates is also \(O(\log n)\).

During rotation, the sizes of the nodes directly involved in the rotation are recomputed using two additions and a constant. There is no need to recount all nodes in the subtrees.

## 9. Example: interval tree storing maximum endpoint

An interval tree can store intervals \([low,high]\) at the nodes of a balanced search tree. Each node keeps the metadata:

\[
maxHigh(v)=\max\{
high(v),maxHigh(left(v)),maxHigh(right(v))
\}.
\]

This metadata allows skipping a subtree when its maximum endpoint is smaller than the target point or interval. Thus, certain overlap queries can avoid traversing branches guaranteed to contain no solution.

When inserting or deleting an interval, **maxHigh** may change at ancestors along the path. Each recomputation only takes the max of three values, so cost is \(O(1)\) per node and \(O(\log n)\) along the path.

If rotations occur, only the nodes directly participating in the rotation need recomputation in bottom-up order. The tree retains the same set of intervals in the rotated subtree, yet the hierarchical structure of the subtrees changes.

## 10. Multiple metadata fields on the same node

A node can store simultaneously:

\[
M(v)=(size(v),sum(v),min(v),max(v),height(v)).
\]

If the number of fields is constant and each field can be computed from the key and the two children's metadata in \(O(1)\), the **pull(v)** function still costs \(O(1)\).

For example:

~~~text
pull(v):
    size(v)   = 1 + size(left) + size(right)
    sum(v)    = key(v) + sum(left) + sum(right)
    min(v)    = min(key(v), min(left), min(right))
    max(v)    = max(key(v), max(left), max(right))
    height(v) = 1 + max(height(left), height(right))
~~~

If there are \(k\) independent fields, each computed in \(O(1)\), one **pull** costs \(O(k)\). When \(k=O(1)\), updating along a path of length \(O(\log n)\) still takes \(O(\log n)\) time.

If \(k\) is an input parameter, \(k\) must be kept in the expression. For example, a node storing \(k\) counters and updating all of them after every change can make an operation cost \(O(k\log n)\).

## 11. When metadata cannot be updated in constant time

Not all metadata has a cheap combining formula. Suppose each node stores the entire sorted list of keys in its subtree. After a rotation or insertion, rebuilding the list may require traversing or merging a number of elements proportional to subtree size.

Then, even though there are only \(O(\log n)\) nodes on the path, total cost is no longer automatically \(O(\log n)\). If at a node with subtree size \(s\) the update cost is \(O(s)\), the sum along the path can reach \(O(n)\).

Some ways to reduce cost:

- Store a small summary instead of all data.
- Choose an associative combining operation with fixed cost.
- Use a separate auxiliary data structure if complex queries are needed.
- Use lazy propagation when range updates can be deferred.
- Analyze merging cost and amortized cost if updates have special structure.

The condition for \(O(\log n)\) is not only logarithmic tree height; recomputing metadata at each node must also be cheap enough.

## 12. Counting writes differs from counting reads

During an update operation, the algorithm may:

- Read children's metadata to compute the new value.
- Write new metadata at the parent node.
- Write color or balance factor.
- Modify left/right pointers and parent links.
- Recompute some nodes after rotations.

When analyzing the number of auxiliary metadata updates, count the fields written or recomputed. When analyzing time, include reads, comparisons, arithmetic, and pointer operations.

For example, a path has \(h+1\) nodes, each with \(k\) metadata fields. A simple bound on the number of metadata writes is:

\[
W_{\mathrm{path}}\le k(h+1).
\]

If there are \(r\) single rotations, each rotation recomputing two nodes, we add at most \(2kr\) writes:

\[
W_{\mathrm{total}}=O(k(h+r)).
\]

With \(k=O(1)\), \(h=O(\log n)\), \(r=O(\log n)\), the number of writes is \(O(\log n)\).

This is a bound on field update counts. Actual bytes written also depend on the size of each field and node memory layout.

## 13. Proving the metadata invariant

To be confident that metadata is always accurate, one must prove it is preserved after every operation.

For metadata of the form:

\[
M(v)=F(value(v),M(left(v)),M(right(v))),
\]

we can prove by structural induction:

**Base case:** For an empty tree, metadata is assigned the correct base value, such as \(size(\varnothing)=0\), \(sum(\varnothing)=0\), \(height(\varnothing)=-1\), or an equivalent convention.

**Inductive step:** Assume metadata of both subtrees is correct. The **pull(v)** function applies the exact formula \(F\), so metadata at \(v\) is correct.

After an insert/delete operation, bottom-up updating ensures each node is computed from already-correct subtrees. After a rotation, the update order of affected nodes must also go from the lower node to the new root. Thus the metadata invariant is restored.

This proof depends on every update path calling **pull** on the right nodes. Missing an ancestor or updating in the wrong order after a rotation can leave metadata wrong even when the search structure still preserves key order.

## 14. Detailed example: right rotation and size update

Consider the tree:

~~~text
          30
         /  \
       20    40
      /
    10
~~~

Size metadata:

- **size(10) = 1**.
- **size(20) = 2**.
- **size(40) = 1**.
- **size(30) = 4**.

After right rotation at 30:

~~~text
          20
         /  \
       10    30
               \
                40
~~~

We recompute node 30 first. In the post-rotation structure, the left child of 30 is the middle subtree \(B\), which is empty in this example; the right child is 40. Therefore:

\[
size(30)=1+0+1=2.
\]

Next, recompute the new root 20:

\[
size(20)=1+size(10)+size(30)=1+1+2=4.
\]

Only the two nodes directly participating in the rotation are recomputed. There is no need to recount all four nodes in the tree.

## 15. Comparing update costs in AVL and red-black trees

| Component | AVL | Red-black tree |
|---|---|---|
| Height | \(O(\log n)\) | \(O(\log n)\) |
| Metadata updates on path | \(O(\log n)\) | \(O(\log n)\) |
| Insert: single rotations | \(O(1)\), at most two | \(O(1)\), at most two in standard algorithm |
| Delete: single rotations | Can be \(O(\log n)\) | \(O(1)\), at most three in standard algorithm |
| Color or balance factor fixes | Update height/balance factor on path | May recolor \(O(\log n)\) nodes |
| \(O(1)\)-combinable metadata | Total updates \(O(\log n)\) | Total updates \(O(\log n)\) |

The number of rotations is not the entire update cost. Even when there is only one rotation, metadata such as subtree size may still have to be updated across many ancestors.

## 16. Optimizing updates when values do not change

Some metadata can stop propagating early if the value at a node does not change after updating a subtree.

For example, if metadata is the maximum value and we insert a key smaller than the current max into the left subtree, the parent's max value may not change. Once we know for certain that the parent's metadata did not change, auxiliary fields depending solely on max may not need further recomputation at ancestors.

However:

- Other metadata like **size** still changes.
- A rotation can change height or subtree relationships.
- Deleting the element holding the min/max value can change the value and propagate upward.
- A data-specific best case does not replace the worst-case bound.

If there are multiple metadata fields, each field may have a different propagation stopping point. An optimized implementation must track which field has stabilized, rather than halting all updates just because one field did not change.

## 17. Tree build cost and per-element updates

If building a tree by sequentially inserting \(n\) elements into a balanced tree, each insertion can take \(O(\log n)\) time to locate the position and update metadata. Total upper bound:

\[
T_{\mathrm{build}}(n)=O(n\log n).
\]

If data is already sorted and a balanced tree can be built directly from the array by recursively choosing the middle element as root, each node is created and has its metadata computed only once. Then:

\[
T_{\mathrm{build}}(n)=O(n).
\]

Both methods yield the same final node count yet have different numbers of metadata updates. The direct build requires knowing the order beforehand and accessing data by index; it does not apply automatically to a stream of elements arriving one by one.

## 18. Analyzing total cost of an operation sequence

Suppose \(m\) insert/delete operations are performed on a tree, and after the \(j\)-th operation the tree has \(n_j\) nodes. If each operation updates metadata in \(O(\log n_j)\), total metadata time is:

\[
T_{\mathrm{metadata}}
=O\left(\sum_{j=1}^{m}\log(n_j+1)\right).
\]

If tree size never exceeds \(N\), we have:

\[
T_{\mathrm{metadata}}=O(m\log(N+1)).
\]

This is a total worst-case bound in terms of maximum size. If tree size varies widely, the summation over individual \(n_j\) describes it more accurately.

For a sequence of operations, one can separate:

- Position locating cost.
- Link modification cost.
- Balancing cost: rotations, recoloring, or updating balance factors.
- Metadata update cost.
- Cost of freeing old nodes or allocating new nodes.

Do not double-count the same computation if it is already inside the metadata recomputation function or rotation operation. Yet also do not omit upward propagation work to ancestors.

## 19. When can metadata updates become a bottleneck?

Metadata can make costs large in these cases:

- An auxiliary field stores a large list or set and must be copied when the tree changes.
- Each recomputation must query an auxiliary data structure costing \(O(\log n)\).
- A node stores many statistics with the number of fields growing with input size.
- Rotations trigger recomputing an entire subtree instead of only affected nodes.
- Multiple threads update the same parent node, creating lock contention or needing synchronization.

If metadata combining cost at a node is \(c(n)\), the path bound becomes:

\[
O(h\cdot c(n)).
\]

With \(h=O(\log n)\), if \(c(n)=O(\log n)\), total can be \(O(\log^2 n)\). If \(c(n)=O(size(v))\), the bound can reach linear.

Therefore, when designing an augmented tree, evaluate the metadata formula before choosing a balanced structure. A fast query is not useful if maintaining the metadata makes updates too expensive.

## 20. Procedure for analyzing the number of metadata updates

When encountering a balanced tree with metadata, perform these steps:

1. **List auxiliary fields.** State each value stored at a node and its query purpose.
2. **Write the recomputation formula.** Determine how metadata depends on the key and two subtrees.
3. **Compute the cost of one recomputation.** Is it truly \(O(1)\) or must it traverse data?
4. **Identify height.** Use the balancing guarantee of AVL, red-black, or the structure under consideration.
5. **Count the update path.** Which ancestors do insert/delete modify?
6. **Count rotations.** How many nodes are directly modified in each rotation?
7. **Update in the right order.** Compute the lower node first, then the new root.
8. **Count written fields.** Distinguish node count, field count, and byte count.
9. **Separate balancing and metadata costs.** Rotations, recoloring, and metadata recomputation are different kinds of work.
10. **Analyze the operation sequence.** Sum costs by tree size at each point in time.
11. **Check invariants.** Prove metadata is correct before and after insert, delete, and rotation.
12. **Consider memory.** Each auxiliary field increases node size and affects cache.

## 21. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Counting only the number of rotations | Ignores metadata updates along the path | Count both ancestors and rotated nodes |
| Seeing a balanced tree and concluding all updates are \(O(\log n)\) | One metadata recomputation can cost more than \(O(1)\) | Analyze the recomputation cost |
| Thinking a rotation must recompute the whole subtree | Only a few nodes directly change parent-child links | Recompute affected nodes bottom-up |
| Updating the new root before the lower node | Child metadata may still be stale | Compute the lower node first |
| Assuming AVL insertion has only \(O(1)\) metadata updates | Ancestors on the path still need size/sum updates | Separate rotation count from path update count |
| Ignoring red-black tree recoloring cost | Recoloring can propagate across \(O(\log n)\) levels | Count color-fixing steps separately |
| Treating auxiliary field count as always constant | Metadata can scale with another parameter | Keep field count \(k\) in the expression |
| Stopping propagation because one field did not change | Other fields can still change | Track stopping points per metadata field |
| Using metadata without a cheap combining formula | May require scanning or copying large subtrees | Choose a summary with suitable combining cost |

## 22. Self-practice exercises

### Exercise 1

An AVL tree has \(n\) nodes and stores subtree size at each node. An insertion changes the sizes of ancestors along the path. Asymptotically, at most how many nodes need updating?

**Answer:** \(O(\log n)\), because AVL height is \(O(\log n)\) and only ancestors on the path are affected.

### Exercise 2

With formula \(size(v)=1+size(left)+size(right)\), what is the cost of recomputing size at one node?

**Answer:** \(O(1)\), because it only needs two child-size reads, an addition, and a write.

### Exercise 3

After a left rotation, why must node \(x\) be updated before node \(y\)?

**Answer:** Because \(y\) becomes the new root and \(y\)'s left child is node \(x\). \(y\)'s metadata depends on \(x\)'s new metadata, so \(x\) must be computed first.

### Exercise 4

A balanced tree has height \(O(\log n)\), and each node stores \(k\) metadata fields, each computed in \(O(1)\). What is the metadata update bound along one path?

**Answer:** \(O(k\log n)\). If \(k\) is constant, the bound simplifies to \(O(\log n)\).

### Exercise 5

Why does a constant number of rotations during red-black tree insertion not mean total update work is \(O(1)\)?

**Answer:** Because the algorithm may still traverse and recolor or update metadata on \(O(\log n)\) ancestors. Rotation count is only one component of total cost.

### Exercise 6

If recomputing metadata at a node must merge two sorted lists totaling \(s\) elements, what can the update time bound at that node be?

**Answer:** \(O(s)\). Then one cannot simply multiply the number of nodes on the path by \(O(1)\); costs must be summed by subtree size.

### Exercise 7

A sequence has \(m\) update operations on a tree whose size never exceeds \(N\). If each operation requires \(O(\log N)\) metadata recomputations, what is the total cost?

**Answer:** \(O(m\log(N+1))\).

## 23. Conclusion

Balanced trees maintain \(O(\log n)\) height, yet the cost of updating auxiliary metadata also depends on the number of metadata fields and the recomputation cost of each field. During insertion or deletion, ancestors on the path may need updating; during rotation, only a few directly affected nodes need bottom-up recomputation.

If each node stores a constant number of metadata fields and each field is computed from the key and two subtrees' metadata in \(O(1)\), total updates per operation remain \(O(\log n)\), even when balancing requires multiple steps along the path. Rotation count does not represent the entire update count. Analyze path, rotations, recoloring, written fields, and metadata combining cost separately; that is how to accurately evaluate the cost of an augmented balanced tree.
