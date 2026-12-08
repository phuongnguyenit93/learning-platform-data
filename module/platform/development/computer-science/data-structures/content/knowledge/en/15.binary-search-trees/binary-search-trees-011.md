# Height-Based Cost and Degeneration Risk on Ordered Data

A Binary Search Tree (BST) can look up keys faster than scanning a list when the tree stays shallow. However, a basic BST is **not self-balancing**. If keys are inserted sequentially in ascending order, each new key can become the right child of the previous one, turning the tree into a long chain. Then lookup, commonly expected to be O(log n), degrades to **O(n)**, and building the tree via n insertions can cost **O(n²)**.

What determines the cost of a BST is not only the node count n, but the **height h**. Search, insertion, and deletion on a basic BST follow a single path from the root downward, so each operation costs **O(h)**. A balanced tree has h = O(log n); a degenerate tree has h = O(n). To achieve predictable performance when data is ordered or user-controlled, you must choose an appropriate balancing strategy or ordered structure.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, while studying invariants, operations, and time/space complexity to select the right structure. This lesson focuses on the relationship between height and cost, degeneration caused by insertion order, ways to mitigate the risk, and the limits of each choice.

## 1. Learning Objectives

After this lesson, you can:

1. State the BST invariant and explain why search/insert/delete follow a single path from the root downward.
2. Express general BST operation costs in terms of **height h** instead of assuming every operation is O(log n).
3. Analyze why inserting ascending or descending keys into a plain BST produces a skewed tree of height h = n−1 edges.
4. Compute total comparisons when building a BST via sequential insertions of ordered keys and derive Θ(n²).
5. Distinguish worst-case, average-case, and expected complexity under a random insertion order assumption.
6. Implement an iterative BST and measure height and comparison counts without relying on deep recursion.
7. Build a balanced tree from a sorted array in O(n) time when data is static and keys are distinct.
8. Explain how AVL and Red-Black trees use rotations to maintain O(log n) height.
9. Compare plain BSTs with sorted arrays, hash maps, heaps, and self-balancing trees by workload.
10. Choose the right structure when input is ordered, continuously updated, or potentially adversarial.

## 2. BST Invariant and Tree Height

### 2.1. Ordering Invariant

For a BST with distinct keys, at every node with key k:

- Every key in the left subtree is **smaller than k**.
- Every key in the right subtree is **greater than k**.
- Both subtrees also satisfy the BST invariant.

Example:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

The invariant allows eliminating an entire subtree after a single comparison. When searching for key x:

- If x = k, found.
- If x < k, only the left subtree can contain x.
- If x > k, only the right subtree can contain x.

Similarly, when inserting an absent key, we walk down a single path to the appropriate empty child link. When deleting, we locate the target under the same rule, then handle at most two subtrees at that position.

### 2.2. Definition of Height

In this lesson:

- The **depth** of the root is 0; each edge downward increases depth by 1.
- The **height h** of a non-empty tree is the number of edges on the longest path from the root to a leaf.
- An empty tree has h = −1 under this convention.
- A single-node tree has h = 0.

For n nodes:

\[
0 \le h \le n-1
\]

for a non-empty tree. The lower bound 0 is achieved by a single-node tree; the upper bound n−1 is reached when all nodes lie on a single path.

~~~text
Balanced tree (n=7, h=2):      Skewed tree (n=4, h=3):

          4                    1
        /   \                   \
       2     6                   2
      / \   / \                   \
     1   3 5   7                   3
                                    \
                                     4
~~~

Two trees with the exact same node type and ordering invariant can have vastly different heights. A BST guarantees **key order**, not **balanced shape**.

### 2.3. Why Is Height the Governing Variable?

A search starts at the root and takes either left or right at each comparison. The maximum number of nodes visited along a path is h+1. Hence:

\[
T_{\text{search}}(n)=O(h).
\]

Finding an insertion slot also follows one path and stops at an empty link:

\[
T_{\text{insert}}(n)=O(h).
\]

Deletion locates the node and may also locate a successor or predecessor in a subtree, yet total path length remains bounded by a constant multiple of height:

\[
T_{\text{delete}}(n)=O(h).
\]

Therefore, the accurate and general expression is **O(h)**. Only when h = O(log n) is known may you conclude O(log n).

## 3. Balanced Trees and Degenerate Trees

### 3.1. Balanced Shape

A nearly balanced binary tree spreads nodes across multiple branches. Node count can grow exponentially with depth: level d holds up to 2^d nodes. Thus, for a balanced tree of n nodes:

\[
h=O(\log n).
\]

For instance, a perfect binary tree has 2^(h+1)−1 nodes. Solving in reverse:

\[
h=\log_2(n+1)-1.
\]

Not every tree with logarithmic height is perfect; what matters is that height remains bounded by a constant multiple of log n.

### 3.2. Degenerate Trees

A degenerate BST looks almost like a linked list: every node has only one child.

~~~text
Degenerate BST:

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

With n nodes, h = n−1. Looking up a key at the end of the tree traverses nearly n nodes; search, insert, or delete can become O(n).

The tree is still a valid BST because every right key is greater than its parent. **Ordering validity does not imply height efficiency.**

### 3.3. Degeneration Can Skew Left or Right

Inserting descending keys produces a left-child chain:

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

Inserting ascending keys produces a right-child chain. Both suffer the same issue: linear path length. The direction of skew does not matter for complexity order; the number of nodes along the path is what decides.

## 4. How Does Ordered Data Degenerate a Plain BST?

### 4.1. Ascending Insertion

Suppose we start with an empty tree and insert sequentially:

~~~python
values = [10, 20, 30, 40, 50]
~~~

Each new value is larger than every value already inserted. Therefore, starting from the root, we always turn right until reaching the current last node:

~~~text
After 10:     10

After 20:     10
                \
                 20

After 30:     10
                \
                 20
                   \
                    30

After 40:     10
                \
                 20
                   \
                    30
                      \
                       40
~~~

After n insertions, the tree has n nodes along one path, height h=n−1.

### 4.2. Descending Insertion

With:

~~~python
values = [50, 40, 30, 20, 10]
~~~

every new key is smaller than the current path, so we always go left. The result is likewise a chain of n nodes.

### 4.3. Nearly Sorted Sequences Can Also Cause Imbalance

Data does not have to be strictly sorted to pose a risk. If most keys arrive in ascending order, a few out-of-order elements only form small side branches without restoring logarithmic height.

Example:

~~~python
values = [10, 20, 30, 40, 50, 15, 25]
~~~

Keys 15 and 25 add side branches, yet the tree remains much taller than a balanced tree with the same node count. Performance analysis should rely on **actual height or structural guarantees**, not merely the presence of a few interleaved items.

## 5. Total Cost of Building a BST via Insertions

### 5.1. One Insertion Can Require Many Comparisons

When inserting the i-th key into a tree that already has i−1 nodes, the cost is the number of nodes on the path to the insertion slot. For an ascending sequence, path lengths are:

~~~text
Insert 10: 0 comparisons
Insert 20: 1 comparison
Insert 30: 2 comparisons
Insert 40: 3 comparisons
Insert 50: 4 comparisons
~~~

Total:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Thus, building a plain BST by inserting n sorted keys takes **Θ(n²)** time in this case.

### 5.2. Not Only Search Slows Down

Once a tree is skewed:

- Finding a key at the end of the path can take O(n).
- Inserting a new key at the end can take O(n).
- Deleting a key at the end can take O(n).
- Finding min/max can take O(n) if walking to the deepest left/right node.
- Inorder traversal still takes O(n), yet recursion depth of a recursive version can reach O(n).

The structure still returns correct answers; the issue is that cost is no longer close to logarithmic.

### 5.3. Comparison Table by Shape

| Operation | Balanced BST, h=O(log n) | Degenerate BST, h=O(n) |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Find min/max | O(log n) | O(n) |
| Predecessor/successor | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) |
| Recursive stack | O(log n) | O(n) |

Inorder traversal must visit all n nodes, so it is O(n) for both shapes. Balancing does not make a full traversal O(log n); it primarily improves operations that follow a search path.

## 6. Implementing a Basic BST to Observe Comparison Counts

The snippet below uses a non-self-balancing BST and **ignores duplicate keys**. The goal is observing path cost, not replacing a production ordered-map library.

### 6.1. Node and Comparison-Counting `insert`

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def insert_counted(root, key):
    """Insert distinct key; return (root, key comparison count)."""
    if root is None:
        return Node(key), 0

    current = root
    comparisons = 0

    while True:
        comparisons += 1

        if key == current.key:
            # Policy: do not insert duplicate keys.
            return root, comparisons

        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, comparisons
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root, comparisons
            current = current.right
~~~

### 6.2. Building the Tree and Summing Total Comparisons

~~~python
def build_bst(values):
    root = None
    total_comparisons = 0

    for value in values:
        root, comparisons = insert_counted(root, value)
        total_comparisons += comparisons

    return root, total_comparisons


ascending = [10, 20, 30, 40, 50]
root, count = build_bst(ascending)

assert count == 10
~~~

For 5 ascending keys, comparisons are 0, 1, 2, 3, 4, summing to 10. The general formula is `n(n−1)/2` when inserting n distinct ascending keys into an empty tree in that exact order.

### 6.3. Comparison-Counting Lookup

~~~python
def search_counted(root, target):
    current = root
    comparisons = 0

    while current is not None:
        comparisons += 1

        if target == current.key:
            return current, comparisons

        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None, comparisons


found, search_comparisons = search_counted(root, 50)

assert found is not None
assert search_comparisons == 5
~~~

Finding 50 in the chain 10→20→30→40→50 checks all five nodes. In a balanced tree with the same five keys, the path to any node can be noticeably shorter.

## 7. Measuring Height Without Recursion

A common way to measure height is recursive:

~~~python
def height_recursive(root):
    if root is None:
        return -1
    return 1 + max(
        height_recursive(root.left),
        height_recursive(root.right),
    )
~~~

The formula is accurate under the edge-counting height convention, yet on a large degenerate tree, recursion can exceed Python's call stack limit. We can measure using an explicit stack:

~~~python
def height_iterative(root):
    if root is None:
        return -1

    stack = [(root, 0)]
    maximum_depth = 0

    while stack:
        node, depth = stack.pop()
        maximum_depth = max(maximum_depth, depth)

        if node.left is not None:
            stack.append((node.left, depth + 1))
        if node.right is not None:
            stack.append((node.right, depth + 1))

    return maximum_depth


assert height_iterative(root) == 4
assert height_iterative(None) == -1
~~~

This function traverses all n nodes, taking O(n) time. The explicit stack holds pending nodes; auxiliary space depends on tree shape and can reach O(n) in the worst case. The aim here is avoiding **function call depth**, not turning every height measurement into O(1) space.

Another approach is level-order BFS, counting levels and subtracting 1 for the edge convention; the queue takes O(W) memory, where W is the maximum width.

## 8. Does Random Insertion Order Help?

### 8.1. Random Search Trees

If keys are distinct and insertion order is a **random permutation** of the key set, a BST typically has expected height O(log n). Intuitively, every key has a chance to become the root of subranges, making the tree unlikely to lean continuously to one side like a fixed ascending order.

Under an idealized random model, average successful search cost and expected height are logarithmic. However, this is an **expectation over insertion-order distributions**, not a worst-case guarantee for any specific tree.

### 8.2. Randomizing Insertion Order Is Not a Guarantee

There are limitations:

- Input data may be user-controlled, or random ordering may not be truly independent.
- A random permutation can still produce a skewed tree with small probability.
- After many insertions and deletions, tree shape may no longer match the simple random-permutation model.
- Shuffling can take O(n) time and memory, and does not work when data must be processed online.

Therefore, randomizing order can improve **expected** behavior, yet if worst-case O(log n) bounds are required, use a self-balancing structure.

### 8.3. When Is Random Insertion Acceptable?

A plain BST can be acceptable when:

- Data is small and rarely changes.
- Insertion order is independently shuffled and not controlled by an adversary.
- The application accepts expected performance instead of worst-case guarantees.
- Implementing a self-balancing tree is unnecessary relative to operational cost.

If stable latency, large workloads, or untrusted inputs are involved, do not rely on luck in insertion order.

## 9. Building a Balanced Tree from a Sorted Array

If data is **static**, already sorted, and keys are distinct, we can pick the middle element as the root and recursively build both halves. This produces a tree of height O(log n) in O(n) time.

### 9.1. Halving Idea

Given:

~~~text
[10, 20, 30, 40, 50, 60, 70]
~~~

pick 40 as root:

~~~text
          40
        /    \
      20      60
     /  \    /  \
   10   30  50   70
~~~

Each subtree holds roughly half the elements. Height is O(log n).

### 9.2. Python Code

~~~python
def build_balanced_from_sorted(values):
    """Build a balanced BST from a strictly increasing list without mutating input."""
    if any(values[i] >= values[i + 1]
           for i in range(len(values) - 1)):
        raise ValueError("Input must be strictly increasing")

    def build(left, right):
        if left >= right:
            return None

        middle = (left + right) // 2
        node = Node(values[middle])
        node.left = build(left, middle)
        node.right = build(middle + 1, right)
        return node

    return build(0, len(values))


sorted_values = [10, 20, 30, 40, 50, 60, 70]
balanced = build_balanced_from_sorted(sorted_values)

assert height_iterative(balanced) == 2
~~~

### 9.3. Why Is Total Time O(n) Instead of O(n log n)?

Each node is created once and each call handles one slice. Work outside the two recursive calls is O(1): compute midpoint, allocate node, and attach two children.

The recurrence is:

\[
T(n)=2T(n/2)+O(1)=O(n).
\]

The resulting tree has n nodes, so creating n nodes already requires Ω(n); hence time complexity is **Θ(n)**.

### 9.4. Limitations

- Suitable only when data is already available and does not update frequently.
- Input must be sorted under the right comparator and duplicate-key policy must be handled.
- After arbitrary subsequent insertions/deletions, the tree can lose balance because it is not self-balancing.
- The builder uses recursion, though depth is only O(log n) when halving properly, making it far safer than skewed trees.

## 10. Self-Balancing Trees: AVL and Red-Black Trees

To sustain O(log n) operations even when inserting in ascending order, use a self-balancing BST. Two popular families are **AVL trees** and **Red-Black trees**.

### 10.1. AVL Trees

AVL keeps the height difference between each node's two subtrees within a tight bound, typically expressed as a **balance factor**:

\[
BF(node)=height(left)-height(right).
\]

Under the standard convention, every node must have BF in `{-1,0,1}`. When an insertion or deletion breaks balance, the tree performs one or two **rotations** to restore the condition.

Classic cases:

- **LL:** left-heavy in left subtree → right rotation.
- **RR:** right-heavy in right subtree → left rotation.
- **LR:** right-heavy inside left subtree → left rotation on child, then right rotation on node.
- **RL:** left-heavy inside right subtree → right rotation on child, then left rotation on node.

~~~text
Left rotation at x:

       x                         y
      / \                       / \
     A   y       ---->         x   C
        / \                   / \
       B   C                 A   B
~~~

Rotations rearrange links yet **preserve inorder order**, because all keys satisfy A < x < B < y < C under the invariant both before and after the rotation.

AVL tends to keep trees more tightly balanced, which can benefit read-heavy workloads; update cost includes maintaining balance factors and rotating when needed.

### 10.2. Red-Black Trees

Red-Black trees color each node red or black and maintain rules on colors, root-to-leaf paths, and parent–child relationships. These rules guarantee tree height is O(log n), though not as tightly balanced as AVL.

After insert/delete, the structure recolors nodes and performs rotations to restore invariants. Many ordered map/set libraries use red-black tree variants because they support lookup, insert, delete, predecessor/successor, and ordered traversal with logarithmic bounds.

### 10.3. Why Do Rotations Not Break the BST Property?

Consider the subtree:

~~~text
       x
      / \
     A   y
        / \
       B   C
~~~

The BST condition gives:

\[
A < x < B < y < C
\]

(meaning every key in the corresponding region satisfies the ordering).

After a left rotation:

~~~text
         y
        / \
       x   C
      / \
     A   B
~~~

The inorder sequence remains:

~~~text
A, x, B, y, C
~~~

Thus, rotations can adjust height without changing the relative ordering of any keys.

### 10.4. Complexity Guarantees

For properly implemented AVL or Red-Black trees:

| Operation | Time bound |
| --- | --- |
| Search | O(log n) worst-case |
| Insert | O(log n) worst-case |
| Delete | O(log n) worst-case |
| Floor/ceil | O(log n) worst-case |
| Predecessor/successor | O(log n) worst-case |
| Inorder traversal | O(n) |

The key difference is that the logarithmic bound does not depend on whether input arrives ascending or descending. The structure **actively maintains its balancing invariant**.

## 11. Alternative Structures for Ordered Data

A self-balancing BST is not always necessary. Choose based on read frequency, update rate, and query patterns.

| Structure | Exact key lookup | Bound/neighbor lookup | Insert/delete | When appropriate |
| --- | --- | --- | --- | --- |
| Plain BST | O(h) | O(h) | O(h) | Teaching principles, small data, or favorable order |
| AVL / Red-Black | O(log n) | O(log n) | O(log n) | Need ordered set/map and worst-case bounds |
| Sorted array | O(log n) | O(log n) | O(n) | Static data, read-heavy |
| Hash map | Expected O(1) | No direct ordered bounds | Expected/amortized O(1) | Exact lookup by key |
| Heap | Unsuitable for arbitrary lookup | Only global min/max | O(log n) push/pop | Prioritizing current extremum |
| B-tree / B+ tree | O(log n) by tree levels | Ordered/range queries | O(log n) by tree levels | Large data, disk storage, or databases |

### 11.1. Sorted Arrays

If data is static, binary search finds keys/bounds in O(log n). However, inserting in the middle requires shifting O(n) elements. For mostly read-only workloads, arrays can be fast due to memory locality and low overhead.

### 11.2. Hash Maps

Hash maps excel at **exact-key** queries, yet do not maintain key order. If predecessor, successor, or range queries are needed, you must build an extra ordered index or use an ordered map.

### 11.3. Heaps

Heaps guarantee only that the min/max element sits at the root (depending on heap type); they do not ensure the entire left subtree is smaller than the right subtree like a BST. Searching for an arbitrary key or floor/ceil cannot rely on the heap property to follow a single branch.

### 11.4. B-Trees and B+ Trees

B-trees/B+ trees store multiple keys per node, reducing the number of tree-level accesses and suiting external storage. Databases commonly use the B-tree family for ordered indices and range scans. These are the right choice when data exceeds RAM or I/O cost dominates, rather than optimizing only in-memory comparisons.

## 12. How Height Affects Memory and Recursion

### 12.1. Recursion Uses Call Stack Proportional to Height

A recursive search function:

~~~python
def search_recursive(root, target):
    if root is None or root.key == target:
        return root

    if target < root.key:
        return search_recursive(root.left, target)

    return search_recursive(root.right, target)
~~~

Maximum nested calls are O(h). For balanced trees, O(log n); for skewed trees, O(n). Python enforces a recursion limit, so large inputs can trigger `RecursionError` even when the algorithm is logically sound.

### 12.2. Iterative Version Uses O(1) Auxiliary Space

~~~python
def search_iterative(root, target):
    current = root

    while current is not None:
        if target == current.key:
            return current
        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

This version creates no call stack proportional to h; it uses O(1) auxiliary space and O(h) time. It does not reduce the number of nodes visited, yet avoids recursion limits.

### 12.3. Recursion in Inorder Traversal

Recursive inorder on a skewed tree has call depth O(n). To emit all keys safely, use an explicit stack:

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result
~~~

Time is O(n), and stack space is typically O(h) along the path; on skewed trees, O(n). Iteration avoids language call-stack limits while still needing space to remember pending nodes.

## 13. Impact of Insertion Order on Average Search Cost

For an ascending-skewed tree with n keys:

- Root key takes 1 check.
- Second key along path takes 2 checks.
- ...
- Last key takes n checks.

If one of the n stored keys is chosen uniformly at random, the average number of comparisons in this chain example is:

\[
\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

In a balanced tree, average node depth is typically O(log n), so average comparison count is logarithmic.

Distinguish three concepts:

- **Average over queried keys** for one fixed tree.
- **Expectation over insertion orders** producing different trees.
- **Worst-case** across all valid insertion orders.

These three metrics answer three different questions. You cannot take an expected result for random BSTs and promise that every tree built from real data will stay balanced.

## 14. Duplicate Keys and Insertion Order

If duplicate keys are allowed, tree shape also depends on the **duplicate-handling policy**:

- Ignore duplicates: node count grows only on new keys.
- Overwrite value at equal-key node: still one node per key.
- Always route equal keys right: many duplicates can form a long chain, especially when all inputs are equal.
- Store a bucket of values at one node: tree sorts by distinct keys, bucket manages records sharing a key.
- Use a composite key such as `(key, unique_id)`: turns records into keys with a distinct ordering.

For example, if all n keys are equal and the rule is "equal goes right," the tree degenerates into an n-node chain even though the data is neither strictly increasing nor decreasing. Therefore, insertion-order analysis must consider the **duplicate-key rule** too.

In applications, clearly decide whether keys are unique, whether duplicates update or reject, and if multiple records share a key, whether floor/ceil APIs return one record or the whole group.

## 15. Testing and Measuring Degeneration

### 15.1. Comparing Ascending, Descending, and Alternating Sequences

~~~python
def make_values(n, mode):
    if mode == "ascending":
        return list(range(n))
    if mode == "descending":
        return list(range(n - 1, -1, -1))
    if mode == "alternating":
        values = []
        low, high = 0, n - 1
        while low <= high:
            values.append(low)
            low += 1
            if low <= high:
                values.append(high)
                high -= 1
        return values
    raise ValueError("Invalid mode")


for mode in ("ascending", "descending", "alternating"):
    values = make_values(15, mode)
    tree, comparisons = build_bst(values)
    print(mode, height_iterative(tree), comparisons)
~~~

This is a qualitative observation tool, not a rigorous benchmark. Ascending/descending sequences certainly form chains in a plain distinct-key BST. Alternating sequences can yield different shapes, yet actual height must still be measured.

### 15.2. Benchmarking Properly

When measuring performance:

- Use the same key set across different strategies.
- Separate **tree build time** from **query time**.
- Measure multiple insertion orders: ascending, descending, shuffled, and distributions matching real workloads.
- Run enough iterations and report median/percentiles rather than a single run.
- Measure height, comparison counts, latency, and memory.
- Avoid comparing hand-written Python code against native C libraries if the goal is measuring pure algorithmic behavior.
- Verify correctness before comparing speed.

Do not conclude "BST is faster than hash map" from one uncontrolled benchmark ignoring input distribution and query patterns.

## 16. Risks When Input Can Be Controlled

If a server accepts keys from users, users can send ascending data to skew a plain BST when inserted in arrival order. Consequences:

- Queries gradually slow down as records accumulate.
- Each new insertion walks a longer path.
- Recursion can hit stack limits.
- A single request can consume far more CPU than expected.
- p95/p99 latency spikes even when record count is modest.

Mitigations:

1. Use an AVL/Red-Black tree or an ordered map library with balance guarantees.
2. If data is static, sort once and build balanced.
3. Bound input counts/sizes and monitor actual tree height.
4. Use iterative algorithms for operations that may encounter deep trees.
5. Do not rely on random insertion when an adversary can influence order or when worst-case guarantees are needed.
6. Verify invariants after updates in development and test environments.

Balancing the tree does not replace input validation or resource limits; it guarantees **height and path cost**.

## 17. Common Conceptual Mistakes

**Mistake 1 — "BST always searches in O(log n)."** Plain BSTs only guarantee O(h); skewed trees have h=O(n).

**Mistake 2 — "Sorted input makes a BST faster."** With sequential insertion into an unbalanced BST, ascending/descending data builds a chain.

**Mistake 3 — "Inserting n keys is always O(n)."** Each insertion is O(h); total cost depends on tree shape at each step. Ascending sequences total Θ(n²).

**Mistake 4 — "A skewed tree is no longer a BST."** It still satisfies the ordering invariant; it simply has poor height.

**Mistake 5 — "A few random keys will balance the tree."** There is no guarantee; full insertion order and height must be examined.

**Mistake 6 — "Random shuffle guarantees O(log n) worst-case."** It only helps expectation under suitable distributional assumptions; skewed trees remain possible.

**Mistake 7 — "Recursion and iteration have the same memory limits."** Recursion uses O(h) call stack; iterative search can use O(1), or an explicit stack for traversal.

**Mistake 8 — "Balanced trees change traversal order."** Rotations preserve inorder; the goal is changing shape and height while keeping key order intact.

**Mistake 9 — "A heap can replace a BST for all order queries."** A heap only guarantees the extremum at the root, not arbitrary-target floor/ceil.

**Mistake 10 — "A hash map can find predecessors."** Hash maps do not keep key order; an ordered structure or secondary index is required.

**Mistake 11 — "Sorted arrays are always better than trees."** Binary search excels for static data, yet middle array insertions/deletions typically cost O(n).

**Mistake 12 — "Ignoring duplicate keys doesn't affect analysis."** Duplicate-key policies can dramatically alter node count and tree shape.

**Mistake 13 — "Recursive height measurement is safe for any tree."** Large skewed trees can exceed recursion limits; use iteration or bound data.

**Mistake 14 — "Once using AVL, every operation is O(log n) regardless of code."** The bound holds only if the implementation preserves the full AVL invariant; a single buggy update can break both balance and correctness.

## 18. Practice Exercises with Answers

### Exercise 1 — Height of a Skewed Tree

Insert `[5, 10, 15, 20, 25]` sequentially into an empty BST, ignoring duplicates. What is the height in edges?

**Answer:** The tree is a right-child chain of 5 nodes, so h=4.

### Exercise 2 — Total Comparisons

Insert n distinct ascending keys into a plain BST. How many comparisons does each insertion take, and what is the total?

**Answer:** `0,1,2,...,n-1` if the first node needs no comparison; total is `n(n-1)/2 = Θ(n²)`.

### Exercise 3 — Searching the End of a Chain

In a BST built by inserting ascending `[10,20,30,40,50]`, how many key comparisons are needed to find 50?

**Answer:** 5 comparisons, at nodes 10, 20, 30, 40, 50.

### Exercise 4 — General Cost

A BST has height h. What are the general time bounds for search, insert, and delete?

**Answer:** O(h) for each operation. Conclude O(log n) only when h=O(log n) is guaranteed.

### Exercise 5 — Random Insertion

A key sequence is randomly shuffled before insertion. Can height always be guaranteed to be O(log n)?

**Answer:** No. Under the random permutation model, expected height is O(log n), yet worst-case remains O(n).

### Exercise 6 — Balanced Build from Array

For strictly increasing array `[10,20,30,40,50,60,70]`, which root is chosen by picking the midpoint? What is the resulting height?

**Answer:** Pick 40 as root; both halves form balanced subtrees. Height in edges is 2.

### Exercise 7 — Why Is Balanced Build O(n)?

Each call creates one node and splits the segment into two halves. How many nodes are created in total?

**Answer:** Exactly n nodes, each created once; O(1) work per node gives total Θ(n), not O(n log n).

### Exercise 8 — Recursion on a Skewed Tree

What is the maximum call depth of recursive search on an n-node skewed tree?

**Answer:** O(n), which can raise `RecursionError` in Python for large enough n. Iterative search avoids deep call stacks.

### Exercise 9 — What Does a Rotation Preserve?

After a left rotation at node x, link structure changes. Why is the tree still a BST?

**Answer:** Because the ordering relationship A < x < B < y < C is preserved; inorder sequence before and after rotation does not change.

### Exercise 10 — Choosing a Structure for Static Data

There are 10 million sorted keys, almost never updated, needing exact lookups and bound lookups. Can a sorted array be a good choice?

**Answer:** Yes. Binary search gives O(log n) lookup/bounds, and contiguous data has good locality. Account for O(n) cost if middle insertions/deletions ever become necessary.

### Exercise 11 — Choosing a Structure for Exact Lookup

A cache only maps unique IDs to values, without needing predecessor or range queries. Can a hash map fit better than a BST?

**Answer:** Yes. Hash maps typically offer expected O(1) exact lookups, whereas a BST pays overhead to maintain ordering the application does not use.

### Exercise 12 — Duplicate Keys

If all keys equal 7 and the rule is "equal inserts to the right," what shape can the tree take?

**Answer:** It can form a chain of n right-child nodes. Choose an explicit duplicate policy such as ignore, update, bucket, or composite key.

### Exercise 13 — Adversarial Input

An API accepts a list of client-supplied IDs and inserts them into a plain BST. The client sends ascending IDs. What is the performance risk and what is an appropriate mitigation?

**Answer:** The tree skews, operations become O(n), building n items takes O(n²), spiking CPU and latency. Use a self-balancing tree, sorted-build for static batches, resource limits, and avoid relying on random arrival order.

### Exercise 14 — Measuring the Right Workload

When benchmarking a plain BST against AVL, why must you run ascending, descending, shuffled, and realistic datasets?

**Answer:** Plain BST shape depends heavily on insertion order; a single workload can hide worst-case behavior or create an unrepresentative advantage. Separate build time from query time and verify correctness as well.

## 19. Structure Selection Workflow

Before choosing a plain BST, ask:

1. **In what order does data arrive?** Could it be ascending, descending, nearly sorted, or user-controlled?
2. **Is key ordering needed?** If only exact lookups matter, a hash map may fit better.
3. **Are worst-case guarantees needed or only expectation?** If stable O(log n) is required, use AVL/Red-Black or a structure with balance guarantees.
4. **Is data static or continuously updated?** Sorted static data can build a balanced tree once or use an array with binary search.
5. **How are duplicate keys handled?** Unique, overwrite, bucket, or composite key.
6. **How deep can the tree grow?** Use iteration or an explicit stack if recursion limits are a risk.
7. **What are the primary queries?** Exact lookup, predecessor/successor, range scan, or global min/max.
8. **Are actual height and cost measured?** Monitor h, comparison counts, latency, and input distribution.

Summary:

- **Plain BST:** simple, great for learning invariants; cost depends on h.
- **Self-balancing BST:** suitable when ordering and worst-case O(log n) bounds are needed.
- **Sorted array:** suitable for static data, read-heavy, rare updates.
- **Hash map:** suitable for exact key lookup without ordering needs.
- **Heap:** suitable for priority extrema extraction, not arbitrary bound lookup.
- **B-tree family:** suitable for large indices and out-of-RAM storage.

## 20. Summary

The cost of a BST is governed directly by **height h**:

- Search, insert, and delete all cost **O(h)** because they follow one path from the root downward.
- Balanced trees have h=O(log n), making these operations O(log n).
- Inserting ascending or descending keys into a non-self-balancing BST can create an n-node chain with h=n−1; worst-case search is O(n).
- Building a tree with n ascending insertions totals Θ(n²), as consecutive insertions traverse 0, 1, ..., n−1 nodes.
- Random insertion order typically yields expected height O(log n) under appropriate assumptions, yet gives no worst-case guarantee.
- Static sorted data can be built into a balanced tree by choosing midpoints in Θ(n).
- AVL and Red-Black trees maintain O(log n) height via balancing invariants, trading off higher implementation complexity and update overhead.

The crucial rule is never to equate **"order-valid BST"** with **"high-performance BST."** When data may arrive in unfavorable order, pick a self-balancing structure or an approach with suitable guarantees; if you still use a basic BST, measure and control its height rather than assuming every operation is logarithmic.
