# Comparing AVL vs. Red–Black on Lookup, Update, and Augmented Metadata

AVL and red–black trees are both **self-balancing binary search trees**. Both maintain BST ordering and guarantee O(log n) height, so search, insertion, and deletion all have O(log n) worst-case complexity. The differences lie in **how tightly balance is enforced, what metadata must be maintained, and how invariants are restored after updates**.

AVL keeps the tree tighter: at every node, the heights of the two subtrees differ by at most 1. A red–black tree uses red/black colors and the black-height invariant to allow a more flexible shape. Consequently, AVL typically has smaller height and suits lookup-dominated workloads; a red–black tree is often chosen when a good balance between lookups and updates is needed. These are design tendencies, not a promise that one is always faster across every workload.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity**. This lesson compares AVL and red–black trees across lookup, update, metadata, rotations, and the ability to support augmented metadata such as subtree size for rank/select.

## 1. Common Ground: Both Are BSTs with Height Guarantees

First, both AVL and red–black trees must satisfy the **BST ordering invariant**:

- Every key in the entire left subtree of node k is less than k.
- Every key in the entire right subtree of node k is greater than k.
- Each subtree must also be a BST under the same comparator and duplicate-key policy.

As a result, inorder traversal outputs keys in ascending order. Searching for a key eliminates one subtree after each comparison.

Unlike a plain BST, these two structures add a balance invariant to prevent the tree from degenerating into a long chain.

~~~text
Plain BST can skew:              Balanced tree has low height:

10                                  20
  \                                /  \
   20                             10   30
     \                                  \
      30                                 40
        \
         40
~~~

The diagram on the right only illustrates lower height; a concrete balanced tree must also satisfy the exact AVL or red–black invariant.

With n nodes:

- A plain BST can reach height n-1, so search/insert/delete can take O(n).
- AVL and red–black trees guarantee O(log n) height, so operations along a root-to-node path take O(log n).

## 2. AVL: Height Balance at Every Node

AVL is a BST with a very tight local balance condition. Let:

\[
height(v)=1+\max(height(v.left),height(v.right)),
\]

under the convention that an empty tree has height = -1 and a leaf has height = 0.

The balance factor of node v is:

\[
BF(v)=height(v.left)-height(v.right).
\]

The AVL invariant requires:

\[
|BF(v)|\le 1
\]

at **every node**.

Balanced example:

~~~text
              40
             /  \
           20    60
          / \    / \
        10  30  50  70
~~~

At every node, the height difference between its two subtrees is at most 1.

Violation example:

~~~text
        40
       /
      20
     /
    10
   /
  5
~~~

At 40, the left subtree is taller than the right subtree by more than 1; the AVL invariant is broken. The algorithm performs one or more rotations to restore it.

### 2.1. AVL Metadata to Store

Each AVL node typically stores:

- key and value.
- left, right; optionally parent.
- **height** or **balance factor**.

You can store height and compute BF when needed, or store BF directly and update it per the algorithm's rules. Storing both height and BF may be redundant without a clear reason; every added field must be kept accurate.

After modifying a subtree, the parent's height can change. Hence AVL normally updates metadata while walking back up from the insert/delete site to the root.

## 3. Red–Black Tree: Balance via Colors and Black-Height

A red–black tree is also a BST, but replaces the per-node height-difference condition with color rules.

One common definition comprises:

1. Every node is **red** or **black**.
2. The root is black.
3. NIL/null sentinel leaves are treated as black.
4. A red node has no red children (no two consecutive red nodes on a path).
5. For every node, all paths from that node to descendant NIL leaves contain the **same number of black nodes** (*black-height*).

~~~text
                 40(B)
                /     \
             20(R)    60(R)
             /  \      /  \
          10(B) 30(B) 50(B) 70(B)
~~~

(B) is black, (R) is red. The diagram illustrates a valid red–black tree under these rules if null children below the leaves are counted as black NILs.

**Black-height** is the number of black nodes on a path from a node to a NIL leaf, under a consistent counting convention. Many implementations do not store black-height directly; it is implied by colors and structure.

### 3.1. Why Do Color Rules Bound Height?

On a path from the root to a NIL:

- There are no two consecutive red nodes, so red nodes cannot outnumber black nodes.
- Every path from the root to NIL has the same black-height.
- Therefore, the longest path cannot be more than twice as long as the shortest path in black-node count.

Combining this argument with node counts in the tree bounds red–black height by:

\[
h\le 2\log_2(n+1).
\]

Thus a red–black tree does not need strict per-node height balance like AVL yet keeps logarithmic height.

### 3.2. Red–Black Metadata to Store

Each node typically stores:

- key and value.
- left, right, and usually parent.
- red/black **color**, which can logically be represented in one bit.
- Optionally `subtree_size`, sum, min/max, or other domain metadata.

Some implementations use a shared NIL sentinel instead of null pointers; others use null and treat null as black. Representations differ, yet must uphold the same invariant semantics.

## 4. Comparing Height and Comparisons on Lookup

AVL balances more tightly than a red–black tree. With n nodes and height measured in edges, the commonly cited height bounds are:

- AVL: approximately \(h\le 1.4405\log_2(n+2)-0.3277\).
- Red–black: bound \(h\le 2\log_2(n+1)\).

These constants are theoretical bounds, not exact comparison counts for every lookup. They show that AVL can be shorter in the worst case.

| Criterion | AVL | Red–black tree |
| --- | --- | --- |
| Balance rule | \(|BF(v)|\le 1\) at every node | Colors and black-height |
| Worst-case height | Tighter bound, roughly 1.44 log₂ n | Bound roughly 2 log₂ n |
| Comparisons on search | O(log n), often fewer near the bound | O(log n), may traverse deeper |
| Inorder | Ascending keys | Ascending keys |
| Balance guarantee | Tight at every node | More flexible, does not require height diff ≤ 1 |

### 4.1. When the Workload Is Lookup-Dominated

If a system:

- Executes very frequent find/get calls.
- Performs rare insert/delete calls.
- Needs small worst-case lookup steps.
- Accepts AVL update costs and metadata.

then AVL is worth considering. Lower height generally reduces the number of nodes visited during search.

Even so, actual speed also depends on cache locality, node layout, comparators, memory allocation, and implementation details. Height bounds alone are not enough to declare AVL always faster than red–black in benchmarks.

### 4.2. When the Workload Has Frequent Updates

If inserts/deletes happen frequently, a red–black tree is often a well-balanced choice because its rule is less strict and update algorithms can rely on recoloring plus a small number of rotations. Yet AVL also has O(log n) updates; do not call red–black O(1) or assume it is universally faster.

## 5. Comparing Insertion: AVL Rotates and Red–Black Recolors

Both begin by inserting the new node like a plain BST: follow the comparator to an empty slot. Then they repair the balance invariant.

### 5.1. AVL Insertion

After insertion, node heights along the path from the new slot to the root may change. Upon hitting the first node with |BF| = 2, the algorithm identifies one of four cases:

| Case | Skew shape | Fix |
| --- | --- | --- |
| LL | Left then left | Right rotation |
| RR | Right then right | Left rotation |
| LR | Left then right | Left rotation at left child, then right rotation |
| RL | Right then left | Right rotation at right child, then left rotation |

For **AVL insertion**, one rebalancing at the first unbalanced node suffices to restore the region's height back to its pre-insertion level. Hence standard AVL insertion needs at most **two single rotations** (one single rotation or one double rotation), aside from walking and updating the ancestor path.

### 5.2. Red–Black Insertion

After inserting a red node at a leaf slot, the algorithm may encounter:

- Black parent: no red–red violation, done.
- Red parent, red uncle: color parent/uncle black, grandparent red, and continue checking the grandparent.
- Red parent, black or NIL uncle: use left/right rotations and recolor according to triangle/straight-line shape.

In commonly used standard red–black insertion, insert requires **at most two rotations**, though recoloring may climb multiple levels—up to O(log n) fixup steps.

### 5.3. Insertion Comparison Table

| Aspect | AVL | Red–black |
| --- | --- | --- |
| Find slot | O(log n) | O(log n) |
| Primary metadata | Height or BF | Color |
| Recovery | Update height/BF, rotate LL/RR/LR/RL | Recolor and rotate |
| Standard rotation count on insert | At most 2 single rotations at first unbalanced node | At most 2 rotations in standard algorithm |
| Repair propagation | Update height along path; after rotation can stop once height recovers | Recoloring can propagate up O(log n) levels |

Rotation counts are properties of standard algorithms, not rules independent of every implementation variant.

## 6. Comparing Deletion: Where Update Differences Become Clearer

Deletion in both trees starts as in a BST: handle leaf, one child, or two children (typically using successor/predecessor). After relinking, the balance invariant may be broken.

### 6.1. AVL Deletion

After deletion, subtree height can drop. This can unbalance multiple consecutive ancestors. The algorithm must:

1. Update height or BF at the parent node.
2. If |BF| > 1, identify the heavier direction and the child's BF.
3. Choose a single or double rotation.
4. Continue walking upward because the repaired region's height may still be reduced.

Unlike insertion, **AVL deletion may require rebalancing at multiple levels**. The number of rotations can be O(log n) in the worst case, even though each local rotation is O(1).

### 6.2. Red–Black Deletion

Deleting a black node can unbalance black-node counts along paths to NIL. The red–black algorithm handles a state often called **double black** (describing a black-height deficit), inspecting the colors of the sibling and the sibling's children to recolor or rotate.

In the standard CLRS-style red–black deletion algorithm, deletion needs at most **three rotations**; color repair can propagate up O(log n) levels. Implementations may organize code and sentinels differently, yet must still guarantee red–black invariants.

### 6.3. Deletion Comparison Table

| Aspect | AVL | Red–black tree |
| --- | --- | --- |
| Find node and relink BST | O(log n) | O(log n) |
| Fix metadata | Update height/BF upward | Handle colors and black-height |
| Repair scope | May traverse multiple ancestors | Recoloring may propagate across multiple ancestors |
| Rotation count | Up to O(log n) in worst case | At most 3 in CLRS-style standard algorithm |
| Total complexity | O(log n) | O(log n) |

**Both delete in O(log n)** worst-case time. Rotation count is not the entire cost: finding the node, relinking, updating metadata, and recoloring also take time.

## 7. Structural Metadata: Height, Balance Factor, and Color

Structural metadata is the information each node needs to detect or maintain balance.

| Metadata | AVL | Red–black tree |
| --- | --- | --- |
| Height | Usually stored directly or derived | Not required |
| Balance factor | Usually stored directly or computed from height | Not used to define balance |
| Color | Not needed | Logically required |
| Black-height | Not used | Implied by colors/paths to NIL, usually not stored |
| Parent pointer | Optional per implementation | Optional per implementation, often helpful |
| Subtree size | Optional augmented metadata | Optional augmented metadata |

### 7.1. Metadata Update Cost

In AVL, whenever a subtree changes, the parent's height can change. During rotation, update the old demoted node first, then the new root, because the new root's height depends on the shifted subtree.

Left-rotation example:

~~~text
        x                     y
       / \                   / \
      A   y       -->       x   C
         / \               / \
        B   C             A   B
~~~

Update:
1. Recompute height(x) after B has moved to x's right subtree.
2. Recompute height(y) after x has become y's left subtree.

In a red–black tree, a rotation usually pairs with case-based recoloring. Exact node heights are not needed to maintain color invariants, yet black-height must be preserved.

### 7.2. Metadata Is Not Free

Every extra field has a cost:

- Adds bytes or words to every node.
- Increases reads/writes during insert/delete/rotation.
- Increases validator complexity.
- Adds risk of stale metadata if forgotten in one code branch.

Metadata is warranted to guarantee balance or serve queries; do not add fields merely because you can.

## 8. Augmentation: subtree_size, sum, min/max

Both AVL and red–black trees can store extra domain metadata at each node. This is called an **augmented balanced search tree**.

One example is subtree_size:

\[
size(v)=1+size(v.left)+size(v.right),
\]

with size(null)=0.

This metadata enables:
- **rank(k):** number of keys smaller than k.
- **select(i):** retrieve the i-th ranked key.
- **count(low, high):** count keys in a range via the difference of two appropriate ranks.

Both AVL and red–black trees can maintain subtree_size. This capability is **not exclusive to one tree type**; what matters is knowing how to update metadata after insertion, deletion, and rotation.

### 8.1. Updating subtree_size After Left Rotation

Before:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

After left rotation:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

After relinking:
- size(x) = 1 + size(A) + size(B).
- size(y) = 1 + size(x) + size(C).

Update size(x) first then size(y), for the same subtree dependency reason as height.

### 8.2. General Formula for Combinable Metadata

Many augmented metadata fields take the form:

\[
M(v)=F(value(v),M(v.left),M(v.right)).
\]

Examples:
- subtree_size: sum left/right sizes plus 1.
- subtree_sum: sum node value and both subtree sums.
- subtree_min/max: take min/max of node and both subtrees.
- interval_max: store maximum endpoint in subtree to prune interval-intersection queries.

If F can be computed from node data and both children's metadata in O(1), it can be updated locally after link changes. Updates must proceed from child to parent.

### 8.3. Comparing Augmentation Support

| Auxiliary metadata | AVL | Red–black tree | Use case |
| --- | --- | --- | --- |
| subtree_size | Yes | Yes | rank/select, range count |
| subtree_sum | Yes | Yes | Sum by key within subtree |
| subtree_min/max | Yes | Yes | Subtree extremum queries |
| interval_max | Yes | Yes | Pruning interval intersection queries |
| Parent pointer | Optional | Optional | Walking up to ancestors, relinking |

Augmentation itself does not break the O(log n) bound of basic operations provided updating each metadata field takes O(1) per node on the repair path and the number of nodes/rotations processed remains bounded by O(log n). However, complex metadata or scanning entire subtrees can raise the cost.

## 9. Comparing Memory and Node Layout

Asymptotically, both AVL and red–black trees use O(n) memory for n nodes. Differences lie mainly in **constants and metadata**.

- AVL needs height or BF. Height is usually an integer; BF only logically needs a small value range.
- Red–black logically needs one color bit; implementations may pack that bit into another field or use an enum/byte.
- Both may need a parent pointer, allocator overhead, key/value, and left/right links.
- If augmentation adds subtree_size or sum, that cost usually outweighs the difference between a height and a color field.

Do not claim red–black always uses less memory than AVL just because color fits in one bit. Padding, alignment, allocator behavior, and language object layouts can change the actual footprint.

## 10. Comparison by Workload

| Workload | Worth considering | Reason |
| --- | --- | --- |
| Lookup-heavy, rare updates | AVL | Tighter height, fewer worst-case lookup steps |
| Frequent inserts/deletes, general ordered map | Red–black tree | Flexible balance, update fixup typically uses few rotations |
| Need rank/select | AVL or red–black with subtree_size | Both support augmentation |
| Need key-range queries | AVL or red–black | Both offer inorder and O(log n) height |
| Small data, rare updates | Sorted array/list may fit | Easy to implement, good cache locality; O(n) mid updates |
| Only need exact lookup | Hash map may fit better | Expected O(1) lookup, no ordering needed |
| Only need top-priority element | Heap | O(1) peek, O(log n) push/pop |

### 10.1. Read-Heavy Does Not Automatically Mean AVL

AVL has a tighter height bound, yet real benchmarks are also shaped by:
- Cache misses when chasing heap-allocated nodes.
- Expensive comparators or large keys.
- Branch mispredictions.
- How the implementation stores parent, height, or color.
- Cache hit rates and query distributions.

If lookups make up 99% of the workload, AVL is a sensible candidate to benchmark. Yet if a red–black implementation has better node layout, it can still compete or run faster in practice.

### 10.2. Update-Heavy Does Not Automatically Mean Red–Black

Red–black often needs fewer rotations in standard operations, yet recoloring, finding successors, allocation, and updating metadata still cost time. AVL can still fit if tight height is needed or the workload has other traits. Benchmark on a representative workload instead of choosing by slogan.

## 11. Python Validators for AVL and Red–Black

The two validators below illustrate checking structural invariants. They assume:
- Unique keys compared with the less-than operator.
- Nodes have key, left, right.
- AVL nodes may have a height field, yet the validator recomputes it to catch stale metadata.
- Red–black nodes have a color field equal to "R" or "B"; empty child None is treated as black NIL.
- No parent pointers in the example.

~~~python
def validate_avl(root):
    def visit(node, lower, upper):
        if node is None:
            return (True, -1)

        if lower is not None and not (lower < node.key):
            return (False, -1)
        if upper is not None and not (node.key < upper):
            return (False, -1)

        left_ok, left_h = visit(node.left, lower, node.key)
        if not left_ok:
            return (False, -1)

        right_ok, right_h = visit(node.right, node.key, upper)
        if not right_ok:
            return (False, -1)

        height = 1 + max(left_h, right_h)
        if abs(left_h - right_h) > 1:
            return (False, height)

        # If node carries height metadata, it must match recomputed height.
        if hasattr(node, "height") and node.height != height:
            return (False, height)

        return (True, height)

    ok, _ = visit(root, None, None)
    return ok
~~~

Red–black validator:

~~~python
def validate_red_black(root):
    if root is None:
        return True

    if root.color != "B":
        return False

    def visit(node, lower, upper):
        if node is None:
            # NIL counts as black.
            return (True, 1)

        if lower is not None and not (lower < node.key):
            return (False, 0)
        if upper is not None and not (node.key < upper):
            return (False, 0)

        if node.color not in ("R", "B"):
            return (False, 0)

        if node.color == "R":
            if node.left is not None and node.left.color == "R":
                return (False, 0)
            if node.right is not None and node.right.color == "R":
                return (False, 0)

        left_ok, left_black_height = visit(
            node.left, lower, node.key
        )
        if not left_ok:
            return (False, 0)

        right_ok, right_black_height = visit(
            node.right, node.key, upper
        )
        if not right_ok:
            return (False, 0)

        if left_black_height != right_black_height:
            return (False, 0)

        black_height = left_black_height + (1 if node.color == "B" else 0)
        return (True, black_height)

    ok, _ = visit(root, None, None)
    return ok
~~~

These validators take O(n) time because they visit every node. Recursion stack is O(h), which is O(log n) for valid balanced trees. For invalid trees that may be very deep, a recursive validator can overflow the call stack; systems handling untrusted inputs can use an iterative version.

**A validator does not replace the balancing algorithm.** It detects structural violations after operations, whereas insert/delete must apply proper rotations/recoloring to uphold the invariants.

### 11.1. Why Must a Validator Check Both BST Order and Balance?

A tree can:
- Have valid BST order yet violate AVL balance.
- Have valid BST order yet violate red–black colors/black-height.
- Have valid colors and black-height locally while placing keys outside ancestor bounds.

Therefore:
- An AVL validator must check global ordering and |BF| <= 1 at every node.
- A red–black validator must check global ordering, valid colors, black root, no red–red pairs, and equal black-height.

## 12. Augmented Metadata and Consistency After Rotation

When adding subtree_size, subtree_sum, or interval_max, every link-changing operation must update metadata.

A left rotation at x with new root y:
1. Move B from y.left to x.right.
2. Make x become y.left.
3. Update metadata of x.
4. Update metadata of y.
5. Update link to old parent or tree-wide root.

Skipping steps 3/4 may leave BST order valid while rank/select or range pruning returns wrong answers.

### 12.1. Update Order During Rotation

~~~text
rotate_left(x):
    y = x.right
    beta = y.left

    y.left = x
    x.right = beta

    update_metadata(x)  # old lower node
    update_metadata(y)  # new upper root

    return y
~~~

Right rotation works symmetrically. If there are multiple metadata fields, the update function must evaluate them in dependency order: a node's metadata that depends on its children must be updated after the children are accurate.

### 12.2. How Metadata Varies by Tree Type

- AVL: height/BF change after every shape update.
- Red–black: colors can change during fixup; black-height is the property to preserve.
- Subtree_size: changes when node counts inside subtrees change; rotation does not change total nodes in the region, yet redistributes left/right subtree sizes of individual nodes.
- Subtree_sum/min/max: regional values may be unchanged on rotation if the node set stays identical, yet per-node metadata must still be recomputed for the new subtrees.

## 13. Common Confusions

1. **Thinking AVL and red–black have different asymptotic orders.** Both are O(log n) worst-case for find/insert/delete.
2. **Thinking AVL is always faster.** AVL has tighter height, yet real speed depends on implementation and workload.
3. **Thinking red–black does no balancing.** It uses color/black-height invariants to bound height.
4. **Confusing black-height with AVL height.** One counts black nodes along paths to NIL; the other measures subtree height.
5. **Thinking every AVL insertion needs O(log n) rotations.** The metadata update path is O(log n), yet standard insertion needs at most two single rotations at the first unbalanced point.
6. **Thinking AVL deletion only ever needs one rotation.** Height can shrink across multiple ancestors, requiring multi-level rebalancing.
7. **Thinking red–black only recolors and never rotates.** Certain insert/delete cases require rotations to restore invariants.
8. **Treating rotation count as total update cost.** Searching, relinking, updating metadata, and recoloring all take time.
9. **Assuming subtree_size is built into AVL or red–black by default.** It is an augmentation you must maintain explicitly.
10. **Forgetting to update metadata after rotation.** BST order may remain valid while rank/select or structural validators fail.
11. **Checking key ordering only against direct parents.** Both AVL and red–black must preserve global BST order.
12. **Thinking red/black colors replace the comparator.** Red–black is still a BST, so all operations rely on the same key ordering.
13. **Asserting red–black always uses less memory.** Layout, padding, and parent pointers can change actual memory usage.
14. **Using a balanced tree for exact lookups without considering a hash map.** If ordering is unnecessary, a hash map can be simpler and faster in expectation.

## 14. Choosing AVL or Red–Black Tree

A practical selection process:

1. **Identify required queries:** do you need min/max, predecessor, successor, range, rank/select, or only exact lookup?
2. **Measure read/write ratio:** frequency of find vs. insert/delete.
3. **Identify worst-case requirements:** does search latency need a tighter, shorter tree?
4. **Choose metadata:** do you need height/BF, color, subtree_size, or other augmentations?
5. **Evaluate existing implementations:** how well-tested is the library, and what is its support for iterators, comparators, duplicate semantics, and concurrency?
6. **Benchmark representative workloads:** test with realistic key distributions, update rates, and data sizes.

| Priority | Consider |
| --- | --- |
| Read-heavy, want tight height | AVL |
| Frequent updates, general ordered map | Red–black tree |
| Rank/select on dynamic key set | AVL or red–black with subtree_size |
| Exact lookup only, no ordering needed | Hash map |
| Only repeated min/max extraction | Heap |
| Rarely changing data, heavy range scans | Sorted array or ordered index |

If your language or platform already supplies a battle-tested ordered map, prefer the standard implementation before writing your own balanced tree. Implementing AVL/red–black from scratch involves subtle edge cases, especially in deletion and metadata updates.

## 15. Testing and Benchmarking

Correctness tests should cover:

- Ascending, descending, and random key insertions.
- Deleting leaf, one-child, two-child, and root nodes.
- Inserting duplicate keys per the chosen policy.
- Verifying strictly increasing inorder after every operation.
- AVL: checking height metadata and |BF| <= 1 at every node.
- Red–black: checking black root, no red–red pairs, and equal black-height.
- If using subtree_size: checking size(v) = 1 + size(left) + size(right) at every node.
- If using parent pointers: verifying bidirectional parent/child links.
- If offering iterators/ranges: comparing against sorted output from a reference model.

Benchmarks should separately measure:
- Successful and unsuccessful finds.
- Inserting new keys and updating existing keys.
- Deleting leaf, one-child, and two-child nodes.
- Range queries with few/many results.
- Memory per node and total memory.
- Mean latency and tail percentiles (p95/p99), not just average throughput.

Never benchmark only random key sequences. Test ascending/descending inputs, read-heavy workloads, write-heavy workloads, duplicate keys, and expensive comparators. Both AVL and red–black require representative data for a sound choice.

## 16. Practice Exercises and Hints

**Exercise 1.** State the AVL invariant and two core invariants of a red–black tree. Why are both still BSTs?

*Hint:* AVL requires subtree heights at every node to differ by at most 1. Red–black uses color and black-height rules. Both preserve left/node/right key ordering.

**Exercise 2.** Why does AVL typically have lower worst-case height than a red–black tree?

*Hint:* AVL enforces |BF| <= 1 at every node; red–black allows more skewed subtrees while bounding height via color/black-height rules.

**Exercise 3.** An insertion puts an AVL tree into an LR imbalance. Which rotations must be executed?

*Hint:* Left-rotate at the left child, then right-rotate at the unbalanced node.

**Exercise 4.** In standard red–black insertion, when both parent and uncle are red, how is it typically handled? Is an immediate rotation always required?

*Hint:* Color parent/uncle black and grandparent red, then continue checking at the grandparent. No rotation is immediately required in this case.

**Exercise 5.** Why can AVL deletion require rebalancing multiple ancestors while standard AVL insertion only rotates at the first unbalanced point?

*Hint:* Deletion can continue shrinking subtree height after each repair, propagating upward toward the root; insertion typically restores the region's height back to its pre-insertion level on the first fix.

**Exercise 6.** At most how many rotations can standard CLRS-style red–black deletion require? Why should rotation count not be equated with total cost?

*Hint:* At most three rotations; searching for the node, relinking, and recoloring can still span O(log n).

**Exercise 7.** Both AVL and red–black need O(log n) rank/select. Which metadata must be added?

*Hint:* subtree_size at every node, updated after insert/delete/rotation.

**Exercise 8.** After a left rotation, why must the old node x's subtree_size be updated before the new root y's?

*Hint:* size(y) depends on size(x) after x has received middle subtree B.

**Exercise 9.** A red–black tree has valid BST order yet contains two consecutive red nodes. Is the structure valid?

*Hint:* No. It violates the no-red–red-edge rule, even though key order is valid.

**Exercise 10.** A workload has 95% find, 3% insert, 2% delete. Can we conclude with certainty that AVL is faster than red–black? What else must be measured?

*Hint:* AVL is a strong candidate because the tree is tighter, yet we cannot conclude outright. Implementation, comparator, key distribution, cache behavior, and actual latency must be benchmarked.

## 17. Key Takeaways

- **Both AVL and red–black trees are self-balancing BSTs**, preserving inorder order and guaranteeing O(log n) worst-case find/insert/delete.
- **AVL balances more tightly:** |BF| <= 1 at every node; smaller worst-case height, generally suited for lookup-heavy workloads.
- **Red–black balances more flexibly:** uses colors, no two consecutive red nodes, and uniform black-height; height remains O(log n), often a strong general choice for update workloads.
- AVL stores height or balance factor; red–black stores color. Parent pointers depend on implementation.
- Standard AVL insertion needs at most two single rotations; AVL deletion can rebalance across multiple levels. Standard CLRS-style red–black uses at most two rotations on insertion and at most three on deletion, while recoloring can take O(log n).
- A local rotation is O(1), yet overall update operations remain O(log n).
- **subtree_size, subtree_sum, interval_max** are augmentations supported by both tree types; they must be updated after insert, delete, and rotation.
- Neither tree is universally faster: the choice depends on read/write ratio, latency requirements, metadata, implementation, and benchmarks.
- If key ordering is not needed, a hash map may fit better; if only priority extrema are needed, a heap may fit better.

The right comparison is not asking "is AVL or red–black absolutely better?", but rather **"does the workload lean toward lookups or updates, what metadata is needed, and what is the cost of maintaining those invariants?"** AVL trades more rigid updates for tight height; red–black allows more flexible shapes to balance operations. Both can be extended with auxiliary metadata as long as it is maintained properly after every structural change.
