# Amortization for splay trees and lazy structures at a conceptual level

Splay trees and lazy-update structures both exploit the idea of deferring or spreading work across a sequence of operations. A splay tree adjusts its shape after each access: the newly accessed node is brought to the root by rotations. An individual access may traverse a very deep tree, but the rotations alter the structure so that later accesses can be cheaper. The potential method proves that the amortized cost of a splay is \(O(\log n)\), even though the individual actual cost can be \(O(n)\).

A lazy-update structure retains part of the work as pending tags, flags, or transformations. Instead of immediately updating every affected element, the structure records the change at a node or a region and propagates the change downward only when needed. This approach can reduce repeated work, but the word "lazy" alone does not guarantee a specific amortized bound. One must identify which work the state is holding, when the work is executed, and whether a unit of work can be executed repeatedly.

This lesson belongs to the **Amortized Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on the potential function of splay trees, the zig, zig-zig, and zig-zag rotations, the access theorem at a conceptual level, and how to reason about deferred work in lazy-update structures.

## 1. Why is amortized analysis needed?

Worst-case analysis of a single operation can be overly pessimistic when the data structure changes with operations. One access may be expensive, but it can also make the state more favorable for subsequent accesses.

Amortized analysis examines the total cost of a sequence:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Let \(c_i\) be the actual cost of the \(i\)-th operation. We find a state quantity, usually a potential \(\Phi(D)\), to define:

\[
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Summing over the entire sequence:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

If the potential has a lower bound \(L\), we obtain:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-L.
\]

Therefore, an actually expensive operation can still have a small amortized cost if it reduces enough previously accumulated potential. The splay tree is an important example of this analysis.

## 2. Binary search trees and the skewed-tree problem

A binary search tree (BST) stores keys according to the rule:

- Every key in the left subtree is smaller than the key at the node.
- Every key in the right subtree is larger than the key at the node.

For a tree of height \(h\), a basic search, insertion, or deletion operation usually takes \(O(h)\) time.

If the tree is balanced:

\[
h=O(\log n).
\]

However, if keys are inserted in ascending order without balancing, the tree can become a path:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

Then:

\[
h=\Theta(n),
\]

and a search can cost \(\Theta(n)\).

AVL trees and red-black trees maintain balance conditions using update rules. Splay trees take a different approach: instead of keeping the tree balanced after every operation, they bring the newly accessed node to the root using rotations. The guarantee of a splay tree is stated in terms of the amortized cost of a sequence of operations.

## 3. What is a splay tree?

A splay tree is a self-adjusting BST. After accessing a node \(x\), the algorithm performs a sequence of rotations to move \(x\) to the root. This process is called **splaying**.

Search, insertion, and deletion are usually built around the splay operation:

- Search: find the key or the last node on the search path, then splay that node to the root.
- Insert: insert according to the BST rule and then splay the new node to the root.
- Delete: splay the node to be deleted to the root, remove the root, and join the two subtrees according to an appropriate rule.

After an operation, the tree still satisfies the BST property. The structure can be very skewed at some point, but accesses change the shape of the tree.

Key distinctions:

- A single splay can take \(O(n)\) rotations in the worst case.
- A splay tree does not guarantee that every individual operation takes \(O(\log n)\) time.
- Under standard analysis, operations have an amortized cost of \(O(\log n)\) per operation.

## 4. Three types of splay steps

Suppose \(x\) is the node to bring to the root, \(p\) is the parent of \(x\), and \(g\) is the grandparent of \(x\). The rotations are divided into three cases.

### 4.1. Zig

The zig case occurs when \(p\) is the root. Only one rotation around \(p\) is needed:

- If \(x\) is the left child, rotate right at \(p\).
- If \(x\) is the right child, rotate left at \(p\).

~~~text
    p                 x
   / \               / \
  x   C     ->      A   p
 / \                   / \
A   B                 B   C
~~~

After the rotation, \(x\) becomes the root.

### 4.2. Zig-zig

The zig-zig case occurs when \(x\) and \(p\) are on the same side relative to \(g\):

- Both are left children, or
- Both are right children.

For example, when both are left children: rotate at \(g\), then rotate at \(p\). Node \(x\) moves up two levels.

~~~text
        g                 x
       / \               / \
      p   D     ->      A   p
     / \                   / \
    x   C                 B   g
   / \                       / \
  A   B                     C   D
~~~

The symmetric case uses two left rotations.

### 4.3. Zig-zag

The zig-zag case occurs when \(x\) and \(p\) are on opposite sides:

- \(x\) is the right child of \(p\), and \(p\) is the left child of \(g\), or
- \(x\) is the left child of \(p\), and \(p\) is the right child of \(g\).

Perform one rotation at \(p\), then one rotation at \(g\). Node \(x\) moves up two levels.

~~~text
      g                 x
     / \               / \
    p   D     ->      p   g
   / \               / \ / \
  A   x             A  B C  D
     / \
    B   C
~~~

The diagrams only illustrate the local structure; the subtrees \(A,B,C,D\) preserve the BST order.

## 5. Why are zig-zig and zig-zag important?

If one repeatedly rotates only once at the parent of \(x\), the node moves up, but the subtree structure is not reorganized in the most favorable way for potential analysis.

Splay handles two levels at a time:

- Zig-zig rotates top-down in two steps, helping bring a long branch toward the root and restructuring both the parent and the grandparent.
- Zig-zag rotates node \(x\) across two opposite-direction parent-child links, lifting \(x\) by two levels.

Moving a node to the root does not just shorten that node's path. The rotations also change the subtree sizes of the involved nodes. A potential function based on subtree sizes captures this change.

## 6. Potential function of a splay tree

Suppose the tree currently has \(n\) nodes. For each node \(v\), denote:

\[
size(v)=\text{number of nodes in the subtree rooted at }v,
\]

including \(v\) itself.

Define the rank of a node:

\[
r(v)=\log_2 size(v).
\]

The potential of the entire tree is:

\[
\boxed{
\Phi(T)=\sum_{v\in T}r(v)
=\sum_{v\in T}\log_2 size(v).
}
\]

Since \(size(v)\geq1\), we have:

\[
r(v)\geq0
\quad\Longrightarrow\quad
\Phi(T)\geq0.
\]

Hence the potential has a lower bound of 0.

This function reflects how nodes are concentrated in subtrees. When a node becomes the root of a larger subtree, its rank increases. Rotations can increase or decrease the ranks of some nodes; the total potential change compensates for the rotation cost.

## 7. Upper bound on the initial potential

For a tree with \(n\) nodes:

\[
1\leq size(v)\leq n.
\]

Therefore:

\[
0\leq r(v)\leq\log_2 n.
\]

Summing over \(n\) nodes:

\[
0\leq\Phi(T)\leq n\log_2 n.
\]

This is a general bound, without requiring the initial tree to be balanced.

If the sequence of operations starts from an empty tree, the initial potential is 0. If the tree already has \(n\) nodes, the initial potential may be positive and must be retained in the telescoping sum:

\[
\sum c_i
=\sum\widehat{c_i}+\Phi(T_0)-\Phi(T_m).
\]

Since \(\Phi(T_m)\geq0\):

\[
\sum c_i
\leq\sum\widehat{c_i}+\Phi(T_0).
\]

With the coarse bound \(\Phi(T_0)\leq n\log n\), an extra \(O(n\log n)\) term can be added to the sequence bound if the initial state is already given.

## 8. Amortized cost of a splay

Let:

- \(t\) be the number of rotations performed when splaying node \(x\).
- \(r(v)\) and \(r'(v)\) be the rank before and after the splay, respectively.
- \(r(root)\) be the rank of the root before the splay.

In the model counting one unit per rotation, the actual cost of a splay is the number of rotations, plus at most a constant for the final step.

The **access lemma** of splay trees states that the amortized cost of splaying \(x\) to the root is bounded by:

\[
\boxed{
\widehat{c}_{splay}(x)
\leq 3\bigl(r(root)-r(x)\bigr)+1.
}
\]

The ranks on the right-hand side are computed on the tree before the splay. Since \(size(root)=n\), we have \(r(root)=\log_2 n\), while \(r(x)\geq0\). It follows that:

\[
\widehat{c}_{splay}(x)=O(\log n).
\]

This lemma is the central result of splay tree analysis. It does not say that the actual number of rotations is always \(O(\log n)\); it says that the actual cost plus the potential change is bounded by a logarithmic quantity.

## 9. Intuition for proving the access lemma

The full proof uses logarithmic inequalities for each rotation case. The structure of the argument can be understood as follows:

1. Each splay step has constant actual cost or two rotations.
2. Rotations change the subtree sizes of the involved nodes.
3. Rank is the logarithm of subtree size, so rank changes become logarithms of size ratios.
4. In zig-zig and zig-zag steps, two levels are handled together; the total rank change of the involved nodes is large enough to offset most of the rotation cost.
5. When summing over steps, intermediate ranks telescope along the sequence of transformations; what remains is bounded by the difference between the root's rank and the splayed node's rank.

A commonly used inequality is:

\[
\log a+\log b
=\log(ab)
\]

and the property:

\[
\log a+\log b
\leq 2\log\left(\frac{a+b}{2}\right)
\]

for \(a,b>0\), by concavity of the logarithm. These inequalities allow comparing the sum of ranks before and after rotations.

The key point is not that every rotation decreases the potential. Some ranks may increase. The lemma bounds the total amortized cost of the entire rotation sequence, without requiring each individual rotation to decrease the potential.

## 10. Consequences for a sequence of accesses

Suppose there are \(m\) accesses on a splay tree containing at most \(n\) nodes. Each access is performed by finding the node and splaying the found node, or splaying the last node on the search path if the key is absent.

By the access lemma, each access has amortized cost \(O(\log n)\). Therefore:

\[
\sum_{i=1}^{m}\widehat{c_i}=O(m\log n).
\]

With a non-negative final potential:

\[
\sum_{i=1}^{m}c_i
\leq O(m\log n)+\Phi(T_0).
\]

If the initial tree has \(n\) arbitrary nodes, using the bound \(\Phi(T_0)=O(n\log n)\):

\[
\boxed{
T_{\mathrm{sequence}}=O((m+n)\log n).
}
\]

If the initial tree has potential \(O(m\log n)\) or was built in a phase already counted in the sequence, one can state a bound matching that starting state. Assumptions about the initial tree must always be stated clearly.

## 11. Worst case of a single access

A splay tree can still have height \(n-1\). If accessing the node at the end of a long path, the algorithm must traverse \(\Theta(n)\) nodes before splaying.

Therefore:

\[
T_{\mathrm{worst\ one\ access}}(n)=O(n).
\]

Afterward, the rotations can make the structure more favorable for subsequent operations. The amortized guarantee only appears when considering a sequence of operations:

\[
T_{\mathrm{amortized\ per\ access}}(n)=O(\log n).
\]

One must not replace the individual worst-case bound with the amortized bound in a system that requires latency limits for individual queries. If every query must have a hard time bound, an AVL tree, red-black tree, or a height-guaranteed structure may be more suitable.

## 12. Example of a repetitive access sequence

Suppose the tree contains keys \(1,\ldots,7\) and is initially skewed. An access to a deep key may take many steps, but after splaying, that key becomes the root.

If the program continues accessing the same key:

- The first time may take many steps.
- Later times find it immediately at the root, at a small cost.

If the program frequently accesses a group of keys, those nodes tend to be brought near the root after uses. This is the intuition behind the adaptivity of splay trees.

However, one should not conclude that any arbitrary sequence always has constant access time. The standard general guarantee remains \(O(\log n)\) amortized per access. Stronger theorems about access frequency or locality require separate assumptions and proofs.

## 13. Splay trees and insert/delete operations

Search is the easiest operation to visualize, but insertion and deletion can also be analyzed by reducing to splay plus some structural operations.

### 13.1. Insertion

One way to insert:

1. Find the position according to the BST rule.
2. If the key already exists, splay that node.
3. If the key does not exist, create a node at the appropriate leaf position.
4. Splay the new node to the root.

The path-finding and splaying costs are analyzed with the access lemma; creating a node takes \(O(1)\) in the RAM model.

### 13.2. Deletion

One way to delete a node with key \(x\):

1. Find \(x\) and splay it to the root.
2. Split the left and right subtrees of the root.
3. If one subtree is empty, the remaining subtree becomes the new tree.
4. If both are non-empty, bring the largest node of the left subtree to the root of the left subtree and attach the right subtree as its right child.

The split and join operations must preserve the BST property. Standard implementations can achieve \(O(\log n)\) amortized for updates, but the search, splay, and tree-joining steps must all be counted.

One should not count only the number of rotations while ignoring locating the position, allocating nodes, or joining subtrees.

## 14. Why do splay trees not store balance height?

Splay trees do not need to maintain a local balance condition like AVL or red-black trees. They do not store heights or colors to repair the tree according to a fixed balance invariant.

Instead:

- The BST property ensures correct searching.
- Splay operations adjust the access path.
- The potential function on subtree sizes is used to analyze the total cost.

This makes splay trees simple in auxiliary metadata, but causes the time of individual operations to fluctuate more widely. Amortized analysis is an inseparable part of evaluating this structure.

## 15. What is lazy update?

Lazy update is the technique of recording a change in deferred form, rather than immediately applying it to every affected element.

A structure may store:

- A flag indicating that a node or region has unpropagated changes.
- An additive value to be applied to child elements.
- An assignment or transformation to be combined with earlier updates.
- A lazy deletion marker, indicating that an element is no longer valid but has not yet been physically cleaned up.

When a later operation needs to see the data in finer detail, the structure pushes or executes the pending changes. The initial update operation can be cheaper because it only records information at a few representative positions.

This technique is often called lazy propagation in segment trees, lazy deletion in queues or heaps, and deferred maintenance in some other structures.

## 16. Lazy update in a segment tree

A segment tree stores aggregate information over subsegments. For an array \(A[0..n-1]\), each node represents a segment \([l,r]\) and stores a sum value:

\[
sum(v)=\sum_{i=l}^{r}A[i].
\]

Suppose we need to support:

- Adding \(d\) to every element in a query range \([L,R]\).
- Returning the sum of elements in range \([L,R]\).

If updating each element directly, one update can cost \(O(n)\). Lazy propagation allows recording the change at a node representing a fully covered segment.

## 17. State and invariants of a lazy segment tree

Each node stores:

- \(sum(v)\): the current sum of the segment represented by the node, including updates already recorded at the node.
- \(lazy(v)\): the pending additive amount to be propagated down to the children.

For a node representing a segment of length \(len\), when adding \(d\) to the whole segment:

\[
sum(v)\leftarrow sum(v)+d\cdot len,
\]

\[
lazy(v)\leftarrow lazy(v)+d.
\]

Important invariant:

> The sum value at a node always reflects all updates applied to the node's entire segment. The lazy tag records the update already accounted for at the node but not yet propagated down to its child nodes.

Therefore, when a query completely covers a node's segment, it can return \(sum(v)\) without descending. When an update completely covers it, it can update \(sum(v)\) and the lazy tag and stop at that node.

## 18. Push and pull functions

### 18.1. Push

When it is necessary to descend to the children of node \(v\), we must propagate the pending lazy tag:

~~~text
PUSH(v):
    if lazy(v) != 0:
        d = lazy(v)
        sum(left(v))  += d * length(left(v))
        sum(right(v)) += d * length(right(v))

        lazy(left(v))  += d
        lazy(right(v)) += d
        lazy(v) = 0
~~~

After push, the two children have received the earlier update; the parent node no longer has a tag to propagate.

### 18.2. Pull

After processing the children, recompute the sum value of the parent node:

~~~text
PULL(v):
    sum(v) = sum(left(v)) + sum(right(v))
~~~

Push ensures child data is consistent before descending. Pull ensures the parent node reflects the new result after the children are updated.

If the update operation is assignment, multiplication, or another transformation, the rule for composing lazy tags must be designed according to the exact function order. Not every update allows tags to be added commutatively.

## 19. Pseudocode for range update with lazy propagation

~~~text
UPDATE(v, l, r, L, R, d):
    if [l, r] is disjoint from [L, R]:
        return

    if [l, r] is fully covered by [L, R]:
        sum(v) += d * (r - l + 1)
        lazy(v) += d
        return

    PUSH(v)
    mid = floor((l + r) / 2)
    UPDATE(left(v), l, mid, L, R, d)
    UPDATE(right(v), mid + 1, r, L, R, d)
    PULL(v)
~~~

Sum query has a similar structure:

~~~text
QUERY(v, l, r, L, R):
    if [l, r] is disjoint from [L, R]:
        return 0

    if [l, r] is fully covered by [L, R]:
        return sum(v)

    PUSH(v)
    mid = floor((l + r) / 2)
    a = QUERY(left(v), l, mid, L, R)
    b = QUERY(right(v), mid + 1, r, L, R)
    return a + b
~~~

In a balanced binary segment tree, a contiguous range can be decomposed into \(O(\log n)\) canonical node segments. Paths to the boundaries also have height \(O(\log n)\). Therefore, range updates and queries typically take \(O(\log n)\) time in the RAM model.

This is a worst-case bound per operation from the tree structure, without necessarily invoking amortized analysis to prove it. Lazy propagation avoids per-element updates; it does not automatically turn every operation into amortized constant time.

## 20. Lazy update and potential

Potential reasoning can be used to analyze a structure with deferred work, provided the accumulated quantity is defined precisely.

One conceptual choice is:

\[
\Phi(D)=\text{estimate of pending work in state }D.
\]

When an operation records a change without performing all the work, the potential may increase. When a later operation propagates or executes those changes, the potential decreases.

If the actual cost of the \(i\)-th operation is \(c_i\), the amortized cost is still:

\[
\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

To use this formula to prove a bound, one must prove:

1. The potential function depends on the current state, not on the future.
2. The function has a lower bound across all valid states.
3. The amount of work added to the potential is counted accurately.
4. When work is executed, the potential decreases accordingly.
5. A unit of work is not counted as already paid multiple times while it still exists.

Without identifying these conditions, saying "work is deferred so it is amortized" is only intuition, not a proof.

## 21. Example of accounting for deferred work: lazy deletion

Suppose a structure stores items in a set or heap and supports marking an item as deleted. Instead of immediately finding and removing that item from every location, we mark it as no longer valid.

When an operation retrieves the first element requiring a valid result, the structure repeatedly discards marked items at the front.

If each item:

- Is created at most once.
- Is marked deleted at most once.
- Is physically removed at most once.

then the total number of physical removals over the entire sequence does not exceed the number of items ever created. A cleanup query may have to skip many items and take linear time, but the total cleanup work is bounded linearly by the number of created items.

One can define the potential:

\[
\Phi(D)=\text{number of items marked deleted but not yet physically removed}.
\]

A mark-deleted operation increases the potential by 1 and has actual cost \(O(1)\). Removing one item decreases the potential by 1 and costs \(O(1)\). Because each item is removed only once, the total number of removals is bounded by the number of marks plus the number of items already marked initially.

If the system allows unmarking, creating duplicates, or re-marking the same item multiple times, the condition "each item is removed only once" is no longer automatically true. In that case, the state model must be adjusted and the proof redone.

This example illustrates how to account for deferred cleanup. It does not mean every lazy deletion structure has the same bound; the item lifecycle rules are part of the proof.

## 22. Lazy update is not synonymous with amortized cost

Three ideas must be distinguished:

- **Lazy update:** deferring some changes to avoid immediately processing every element.
- **Amortized analysis:** proving the total cost of a sequence of operations by distributing cost across operations.
- **Potential:** a technique for constructing amortized bounds through changes of a state function.

A lazy structure can have a worst-case \(O(\log n)\) bound per operation, like a standard segment tree. In that case, analyzing tree depth and the number of visited nodes is sufficient.

Another structure might allow a cleanup operation costing \(O(n)\), yet each item is cleaned up only once. In that case, amortized analysis helps prove a linear total cost.

One should not label a structure "amortized" just because it has lazy tags. One must specify the operation sequence, the state quantity, the lower bound, and how many times each unit of work can be executed.

## 23. Lazy updates with multiple types of transformations

In a segment tree, lazy tags can represent several types of updates:

- Adding a constant to a segment.
- Assigning every element in a segment to a value.
- Multiplying every element by a factor.
- Combining multiple transformations in order.

For example, if a node currently has an addition of \(a\), and then receives an addition of \(b\), the new tag is \(a+b\). But if the tag is an assignment of value \(x\), and then receives an addition of \(b\), the combined transformation is assigning \(x+b\). If the order is reversed—adding first and then assigning \(x\)—the final result is assigning \(x\).

Therefore, a lazy tag should be understood as a composable function or transformation:

\[
tag_{\mathrm{new}}=tag_{\mathrm{incoming}}\circ tag_{\mathrm{old}}
\]

following the structure's exact application order. The composition order must be consistent; swapping the order of two non-commutative transformations can produce wrong results.

Time analysis must count the cost of composing tags. If each composition is \(O(1)\), the \(O(\log n)\) bound of the segment tree holds. If tags are large objects or composition costs \(C\), the cost at visited nodes must be multiplied by \(C\).

## 24. Comparing splay trees and lazy segment trees

| Property | Splay tree | Lazy segment tree |
|---|---|---|
| Goal | Access-adaptive self-adjusting BST | Range updates/queries |
| How state changes | Rotations bringing node to root | Storing deferred tags at nodes |
| Cost of one operation | Can be \(O(n)\) | Usually \(O(\log n)\) with a balanced tree |
| Analysis tool | Sum of subtree rank potential | Counting visited nodes; sometimes adding potential for deferred work |
| Role of potential | Core to proving the standard amortized bound | Depends on structure; not always needed |
| Main guarantee | \(O(\log n)\) amortized for accesses | \(O(\log n)\) time per standard range query/update |

Both structures change state to save work, but the mechanisms and proofs differ. One should not transfer a splay tree's potential function directly to a segment tree or vice versa.

## 25. Choosing an appropriate cost model

For splay trees, one may count:

- Number of comparisons when searching for a node.
- Number of rotations.
- Number of parent/child pointer updates.
- Cost of a failed search reaching the last node.

For lazy structures, one may count:

- Number of visited nodes.
- Number of tags created, composed, or pushed down.
- Number of elements actually updated.
- Number of items physically cleaned up.
- Number of block reads/writes if data resides outside RAM.

An \(O(\log n)\) conclusion is meaningful only if the cost model includes all important operations. For example, if a lazy tag has size \(O(n)\) and copying the tag costs \(O(n)\), one cannot treat each tag push as \(O(1)\).

## 26. Large data cases and memory cost

A splay tree stores one node per key, along with parent, left, and right links. The structure's memory is \(O(n)\). Rotations modify links in place and do not need to allocate new subtrees.

A standard segment tree usually uses \(O(n)\) nodes or an array of size \(O(n)\), along with sum and lazy fields. Storing an extra tag at each node may increase the memory constant, but does not change the asymptotic order if the tag has size \(O(1)\).

If a lazy tag contains a long list of transformations or data dependent on segment size, memory and composition costs must be accounted for separately. One must not assume every lazy tag is a constant-sized integer.

When the structure exceeds RAM, rotations and tree accesses can generate random I/O. A splay tree does not automatically have a good I/O bound just because its RAM amortized bound is \(O(\log n)\). Similarly, lazy propagation reduces element updates, but node accesses can still cause cache misses or I/O.

## 27. Empirical measurement

To evaluate a splay tree, record:

- Tree height before and after access bursts.
- Actual number of rotations of each access.
- Total number of rotations over the sequence.
- Potential value \(\Phi(T)\) before and after operations.
- Amortized cost of each operation.
- Frequency distribution of accessed keys.

Test sequences:

- Repeatedly accessing one key.
- Accessing a small group of keys.
- Sequential ascending or descending accesses.
- Random accesses.
- Accessing deep nodes in an initially skewed tree.

For lazy structures, record the number of visited nodes, number of tag pushes, number of composed tags, number of physically cleaned items, and update/query times. Compare the eager-update version with the deferred version on the same data.

Measurements can reveal the benefits of locality or the overhead when many tags must be pushed. However, empirical measurement does not replace a proof: a test sequence does not guarantee that every valid sequence has the same total cost.

## 28. Procedure for analyzing a splay tree

When proving a bound for a splay tree:

1. Identify the number of nodes \(n\) and the specific operation: search, insert, or delete.
2. Define \(size(v)\) as the subtree size at \(v\).
3. Set \(r(v)=\log_2 size(v)\).
4. Choose potential \(\Phi(T)=\sum_v r(v)\).
5. Prove \(0\leq\Phi(T)\leq n\log_2 n\).
6. Correctly describe the zig, zig-zig, and zig-zag cases.
7. Use the access lemma to bound the amortized cost of a splay.
8. Sum the amortized cost over \(m\) accesses.
9. Retain the \(\Phi(T_0)\) term when the initial tree is non-empty or does not have potential 0.
10. Distinguish the amortized bound from the worst-case bound of a single access.
11. If analyzing insert/delete, include search, splay, and tree split/join costs.
12. Report memory and data-access costs separately.

## 29. Procedure for analyzing a lazy-update structure

For a lazy structure:

1. Identify which changes are deferred and where they are stored.
2. Write the invariant describing updated data and pending data.
3. Determine when tags must be pushed, composed, or cleaned up.
4. Count the number of nodes or elements processed in one operation.
5. Check whether each unit of deferred work can be executed multiple times.
6. If amortized analysis is needed, define the potential in terms of remaining pending work.
7. Prove that the potential has a lower bound.
8. Compute the potential change when creating, composing, and processing tags.
9. Sum the amortized costs and retain the initial potential.
10. If the structure already has a worst-case bound from tree height, prefer proving that bound directly instead of adding an unnecessary potential.
11. Account separately for tag composition, copying, memory, and I/O costs.
12. Measure sequences with many overlapping updates and queries that force tag pushes.

## 30. Common mistakes

- **Saying a splay tree is always balanced:** the tree can be skewed; the standard guarantee is amortized over a sequence.
- **Calling the worst-case time of one splay \(O(\log n)\):** a single access can cost \(O(n)\).
- **Using a potential that is just tree height:** the standard proof uses the sum of logarithms of subtree sizes, not just height.
- **Ignoring the initial potential:** if the initial tree already has nodes, \(\Phi(T_0)\) may be positive.
- **Confusing a single rotation with an access operation:** a splay can consist of many rotations.
- **Not distinguishing zig-zig and zig-zag:** the rotation order and involved nodes differ.
- **Assuming every lazy update has constant amortized cost:** the number of tags, nodes, and executions of work must be determined.
- **Thinking deferring means eliminating work:** work is only shifted to a later time, unless updates can be merged to drop redundant work.
- **Under-counting push cost:** propagating tags to children and updating sums are still actual work.
- **Composing lazy tags in the wrong order:** assignments, additions, and multiplications may not commute.
- **Using a potential without a lower bound:** a telescoping sum does not yield an upper bound if the final potential can decrease without limit.
- **Confusing RAM bounds with I/O bounds:** random tree accesses can cause cache misses or block reads.
- **Treating measurement results as a proof:** experiments cover only the tested sequences.

## 31. Self-check

**Question 1.** How does a splay tree change its structure after accessing a node?

**Answer:** It performs zig, zig-zig, or zig-zag rotations to bring the newly accessed node to the root.

**Question 2.** Why can a single access in a splay tree cost \(O(n)\)?

**Answer:** The tree can be skewed with linear height; the search path to the target node can traverse \(\Theta(n)\) nodes.

**Question 3.** What is the standard potential function commonly used for splay trees?

**Answer:** \(\Phi(T)=\sum_v\log_2 size(v)\), where \(size(v)\) is the number of nodes in the subtree rooted at \(v\).

**Question 4.** What does the access lemma of splay trees guarantee at a high level?

**Answer:** The amortized cost of splaying a node is bounded by a constant times the rank difference between the root and the node, plus a constant; hence it is \(O(\log n)\).

**Question 5.** Can the initial potential be ignored in splay tree analysis?

**Answer:** Only when the initial state has potential 0 or that term has already been accounted for elsewhere. For an existing tree, \(\Phi(T_0)\) must be kept.

**Question 6.** What does lazy propagation do in a segment tree?

**Answer:** It records an update at a node representing the entire segment and propagates the tag to children only when a later operation needs to descend deeper.

**Question 7.** Does lazy update automatically imply amortized analysis?

**Answer:** No. Lazy update is an implementation technique; amortized analysis requires a bound on the total cost of a sequence and an argument about deferred work.

**Question 8.** When can the potential be defined as the number of items marked deleted but not yet physically removed?

**Answer:** When each item is marked and cleaned up under controllable rules, such as each item being physically removed only once; then the number of pending items is a state quantity with lower bound 0.

## Conclusion

A splay tree brings the newly accessed node to the root via zig, zig-zig, and zig-zag rotations. The standard potential function is the sum of logarithms of subtree sizes; the access lemma yields an \(O(\log n)\) amortized bound per splay, even though an individual operation can still cost \(O(n)\). Lazy-update structures record changes to propagate or execute later, avoiding immediate processing of every element. However, lazy updates do not automatically produce an amortized bound: one must specify the invariants, pending work, push/composition cost, and how many times each unit of work can be executed. When analyzing, one must retain the initial potential, prove a lower bound, distinguish amortized bounds from worst-case bounds, and account separately for memory and I/O costs.
