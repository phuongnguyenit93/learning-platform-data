# Amortized Cost of Splaying and Why a Single Operation Can Still Be Linear

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Study invariants, operations, and time/space complexity to select the right structure for each problem.  
> **Chapter:** Balanced Search Trees

## Learning Objectives

After this lesson, you can:

1. Explain why a **splay tree** self-adjusts after accesses without maintaining strict height balance.
2. Describe the three rotation cases **zig, zig-zig, and zig-zag** and why splaying moves the accessed node to the root.
3. Distinguish the **actual cost of one operation** from the **amortized cost of a sequence of operations**.
4. Apply the potential method with \(\Phi(T)=\sum_x \log_2 s(x)\), where \(s(x)\) is the subtree size of x.
5. State the meaning of the access lemma and derive the O(log n) amortized cost for a single splay in a sequence.
6. Explain with an example why an individual access can still take **Θ(n)**.
7. Implement basic rotations, splaying, and search; recognize when an O(log n) claim is amortized rather than per-operation worst-case.

## 1. Scenario: A Self-Adjusting Tree That Is Not Always Balanced

Suppose an application looks up keys in a BST. A handful of keys are accessed repeatedly, while most keys are rarely used. We want the structure to automatically move recently accessed keys near the root so subsequent accesses can be faster.

A **splay tree** achieves this by rotating a found node all the way up to the **root**. If a key is accessed frequently, it regularly returns near the root after each use.

Key points to get right:

- A splay tree still preserves the **BST ordering invariant**.
- It does not store height, balance factor, or color to force every branch to stay balanced.
- An individual operation can traverse a path of length Θ(n).
- Across a sequence of operations, the **amortized cost per operation** is bounded by O(log n) under the standard analysis.

~~~text
Skewed BST before access:

1
 \
  2
   \
    3
     \
      4
       \
        5

Access 5 and splay:

        5
       /
      2
     / \
    1   4
       /
      3
~~~

The diagram shows that the operation can take multiple rotations. Afterward, node 5 sits at the root; the resulting tree shape is not necessarily a perfectly balanced tree.

## 2. Which Invariant Does a Splay Tree Maintain?

A splay tree is a **self-adjusting BST**. Every rotation must preserve the inorder sequence of keys:

~~~text
all keys in left subtree < key(node) < all keys in right subtree
~~~

When accessing node x:

1. Search for x as in a plain BST.
2. If found, execute a sequence of rotations to move x to the root.
3. If not found, some implementations splay the last visited node to the root.

Moving a node to the root is called **splaying**.

### 2.1. A Splay Tree Does Not Promise O(log n) Height at All Times

After a sequence of ascending insertions, the tree can look like a list:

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

Its height is then Θ(n). A splay tree lacks the invariant "every root-to-leaf path has length O(log n)" found in strictly self-balancing trees like AVL or red-black.

What is guaranteed is that the **total cost of a sequence of operations** is bounded via amortized analysis. Never replace that statement with "every operation is worst-case O(log n)."

### 2.2. Why Can It Still Be Useful?

A splay tree can be suitable when:

- Certain keys are accessed repeatedly.
- You want a self-adjusting structure without storing balance factors or colors.
- You need BST operations such as search, insert, delete, min/max.
- Varying single-operation latency is acceptable, and you care about total sequence cost.

If an application requires **per-query worst-case latency bounds**, a splay tree may not meet that requirement; a strictly balanced tree is usually a better fit.

## 3. Three Rotation Cases in Splaying

Splay repeats steps that lift node x higher. Let:

- **x:** the node being splayed.
- **p:** the parent of x.
- **g:** the grandparent of x (the parent of p).

There are three cases.

### 3.1. Zig: x Is a Child of the Root

If p is the root, a single rotation brings x to the root:

~~~text
Right zig: x is left child of p

       p                 x
      /                 / \
     x        ->       A   p
    / \                   /
   A   B                 B
~~~

If x is the right child, perform the symmetric left rotation:

~~~text
     p                     x
      \                   / \
       x       ->        p   C
      / \                 \
     B   C                 B
~~~

One zig uses **one rotation**. Afterward, x becomes the root.

### 3.2. Zig-zig: x and p Are on the Same Side of Their Parents

There are two symmetric forms:

- x is the left child of p and p is the left child of g (**left-left**).
- x is the right child of p and p is the right child of g (**right-right**).

Left-left example:

~~~text
Before:         After first rotation:        After second rotation:

    g                    p                         x
   /                    / \                         \
  p          ->        x   g           ->             p
 /                                                    \
x                                                      g
~~~

We rotate p up first, then rotate x up. Both rotations go in the same direction. Right-right is symmetric.

**Zig-zig uses two rotations.**

### 3.3. Zig-zag: x and p Are on Opposite Sides

For instance, x is the right child of p while p is the left child of g (**left-right**):

~~~text
          g                 g                  x
         / \               / \                / \
        p   D     ->      x   D      ->       p   g
       / \               / \                 / \ / \
      A   x             p   C               A  B C  D
         / \           / \
        B   C         A   B
~~~

We rotate x up past p, then continue rotating x up past g. The two rotations go in opposite directions. Right-left is the symmetric case.

**Zig-zag also uses two rotations.**

### 3.4. Identification Table

| Relationship | Direction of x vs. p | Direction of p vs. g | Order |
| --- | --- | --- | --- |
| **Zig** | Left or right | p is root | Rotate x up once |
| **Zig-zig** | Left | Left | Rotate p up, then x up |
| **Zig-zig** | Right | Right | Rotate p up, then x up |
| **Zig-zag** | Right | Left | Rotate x up past p, then past g |
| **Zig-zag** | Left | Right | Rotate x up past p, then past g |

After each step, x moves closer to the root. Once x has no parent, splaying terminates.

## 4. Why Are Zig-Zig and Zig-Zag Not Simply Two Zigs?

The key point in splay analysis is not merely "x rotates up two levels." **Zig-zig** rotates p first and then x; **zig-zag** rotates x twice. That order dictates the post-step subtree shapes and how subtree sizes change.

~~~text
Zig-zig:
    rotate(p, g)
    rotate(x, p)

Zig-zag:
    rotate(x, p)
    rotate(x, g)
~~~

In both cases, x advances two levels and becomes the root of the region formerly rooted at g. Subtrees A, B, C, D are reattached so inorder order stays unchanged.

### 4.1. Right-Right Zig-Zig Example

Before:

~~~text
1
 \
  2
   \
    3
~~~

Splay 3:

1. Left-rotate at 1: 2 moves above 1.
2. Left-rotate at 2: 3 moves above 2.

After:

~~~text
  3
 /
2
/
1
~~~

### 4.2. Left-Right Zig-Zag Example

Before:

~~~text
    3
   /
  1
   \
    2
~~~

Splay 2:

1. Left-rotate at 1: 2 moves above 1.
2. Right-rotate at 3: 2 moves above 3.

After:

~~~text
  2
 / \
1   3
~~~

The inorder sequence remains 1, 2, 3 before and after rotations. This is the foundational condition for splaying to preserve a BST.

## 5. Actual Cost of a Single Splay

Let **h** be the number of edges from the root to node x before splaying.

In bottom-up splaying:

- Each zig uses one rotation.
- Each zig-zig or zig-zag uses two rotations and lifts x two levels.
- Total rotations are proportional to the depth of x.

Therefore, the actual cost of a single access/splay is:

~~~text
O(h)
~~~

In a skewed BST, h can be n−1. Consequently, a single operation can cost:

~~~text
Θ(n)
~~~

### 5.1. Example of a Linear-Time Operation

Suppose a tree has n nodes along a single right chain:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        ...
         \
          n
~~~

Access node n at the bottom of the right path. To splay n to the root, the algorithm must perform rotations proportional to n (specifically n−1 rotations in this chain shape).

The cost of that access is **Θ(n)**. There is no contradiction with the O(log n) amortized bound: the tree before the operation held large potential, and the expensive operation can release potential accumulated from earlier history.

### 5.2. One Cheap Operation Does Not Prove a Cheap Sequence

If a node sits at the root, accessing it needs virtually no rotations. Yet if accesses repeatedly hit deep nodes in different regions, single-operation costs fluctuate.

Amortized analysis does not assume every operation is cheap. It proves that the **total cost of the entire sequence** is bounded by a quantity linear in the number of operations times log n, plus initial potential.

## 6. Amortized Analysis Methods: Aggregate, Accounting, and Potential

To understand O(log n) amortized, distinguish the three analysis methods.

### 6.1. Aggregate Method

Consider a sequence of m operations and bound the total cost directly:

~~~text
Total cost of m operations <= f(m, n)
~~~

If the total is O(m log n), the amortized cost per operation is O(log n). This method avoids assigning individual costs per operation, though finding a direct total inequality can be difficult.

### 6.2. Accounting Method

Assign each operation an amortized charge:

- Cheap operations may pay more than their actual cost and store credit.
- Expensive operations spend credit accumulated from earlier operations.

We must guarantee credit stays non-negative so total collected charges suffice to pay total actual cost.

### 6.3. Potential Method

Assign each structure state T a **potential** value Φ(T), representing stored potential work usable to pay for future operations.

For operation i:

~~~text
amortized cost:
    ĉ_i = c_i + Φ(T_i) - Φ(T_(i-1))
~~~

Where:

- c_i is the actual cost of operation i.
- T_(i−1) is the state before the operation.
- T_i is the state after the operation.
- Φ is the potential of a state.

If an operation reduces potential, Φ_after − Φ_before is negative and lowers the amortized cost. If an operation increases potential, we bank "credit" for the future.

### 6.4. Summing Over m Operations

Sum the amortized costs:

~~~text
Σ ĉ_i = Σ c_i + Φ(T_m) - Φ(T_0)
~~~

Hence:

~~~text
Σ c_i = Σ ĉ_i + Φ(T_0) - Φ(T_m)
~~~

If Φ is always non-negative:

~~~text
Σ c_i <= Σ ĉ_i + Φ(T_0)
~~~

That is why we need a potential function that both reflects structure and has a useful lower bound.

## 7. Potential Function for Splay Trees

To analyze splaying, we measure each node's subtree size.

For node x:

~~~text
s(x) = number of nodes in the subtree rooted at x
r(x) = log2(s(x))
~~~

**r(x)** is called the **rank** of node x.

Potential of the entire tree T:

~~~text
Φ(T) = Σ r(x)
     = Σ log2(s(x))
       over all nodes x in T
~~~

### 7.1. Why Choose Log of Subtree Size?

- Every node contains at least itself, so **s(x) ≥ 1** and log2(s(x)) ≥ 0.
- No subtree is larger than the entire tree, so **s(x) ≤ n**.
- A node at the root of a large subtree has high rank; during rotations, subtree sizes and ranks of certain nodes change.
- Logarithms turn multiplicative size relationships into additive relationships, allowing inequalities during rotation analysis to telescope and cancel.

Therefore:

~~~text
0 <= Φ(T) <= n log2(n)
~~~

This is a coarse bound, yet sufficient to show initial potential is finite and non-negative.

### 7.2. An Operation Can Spend Potential

When a deep node is splayed to the root, many subtrees change size. One operation may perform many rotations, yet also **decrease potential** accumulated in the prior tree shape.

Conversely, another operation can produce a structure favorable for later accesses while increasing potential. The analysis does not require each operation to pay its own cost entirely; it allows **transferring credit between operations**.

## 8. Access Lemma: Amortized Bound for One Splay

The central theorem in splay tree analysis is the **access lemma**.

Let x be the splayed node, T be the tree before the operation, and:

- s(x) be the size of the subtree rooted at x before splaying.
- root be the root of T before splaying.
- r(v) = log2(s(v)).
- c be the number of rotations in the splay operation.

When splaying x to the root, the amortized cost is bounded by:

~~~text
c + Φ(T_after) - Φ(T_before)
    <= 3 * (r(root) - r(x)) + 1
~~~

This is the access lemma. It relates operation cost to the **rank difference**, not the instantaneous height of the whole tree.

Because the tree has n nodes:

~~~text
s(root) = n
r(root) = log2(n)
r(x) >= 0
~~~

It follows that:

~~~text
amortized cost of one splay
    <= 3 log2(n) + 1
    = O(log n)
~~~

In the formula above, c counts rotations in the splay phase. Comparisons to locate x from root are accounted for separately in section 10.3; comparison count is proportional to depth and can be folded into the amortized bound by adjusting constant factors.

### 8.1. What the Theorem Does Not Say

The access lemma **does not say**:

- Every splay uses only O(log n) rotations.
- Tree height is always O(log n).
- An individual query cannot take Θ(n).
- Splay trees share the same per-operation worst-case guarantees as AVL or red-black trees.

It states that the **actual cost plus potential change** of the operation is bounded by O(log n) via the rank bound.

## 9. Intuition Behind Proving the Access Lemma

The full proof tracks before/after ranks of x, its parent, and its grandparent in each rotation type. We can grasp the core idea in these steps.

### 9.1. Ranks Change on Rotation

A rotation preserves the key set of the rotated subtree region while changing which node roots that region. Hence:

- Node x's subtree size can grow significantly as x rises.
- Subtree sizes of p and g change.
- Lower subtrees A, B, C, D keep their own ordering and sizes intact.

Only ranks of nodes whose subtree sizes change contribute to potential change.

### 9.2. Two Rotations Are Analyzed Together

In zig-zig or zig-zag, x rises two levels across two rotations. Rather than bounding two single rotations independently, we examine the **combined rank change of the double step**.

Logarithmic inequalities on subtree sizes bound the amortized cost of the two-rotation step by a constant multiple of x's rank increase:

~~~text
amortized cost of a two-rotation step
    <= 3 * (rank_x_after - rank_x_before)
~~~

This is the core idea: a step costs two rotations, yet typically moves x into a region with a larger subtree, so x's rank increases.

### 9.3. Summing Causes x's Ranks to Telescope

Suppose x goes through multiple splay steps. The rank of x after one step is its rank before the next step. Summing the differences:

~~~text
(r1 - r0) + (r2 - r1) + ... + (rk - r(k-1))
    = rk - r0
~~~

Intermediate terms cancel out. Finally x becomes the root, so x's final rank is log2(n).

If there is a final zig step, it adds only a constant to the bound. Thus total amortized cost is bounded by:

~~~text
3 * (log2(n) - r(x)_initial) + 1
    <= 3 log2(n) + 1
~~~

### 9.4. Why Bring x All the Way to the Root?

If you only rotated x up one level per step without using zig-zig/zig-zag properly, x's rank might not grow fast enough to pay the total cost. Splaying uses those two-rotation step types to force structural changes favorable to the amortized inequality.

## 10. From One Splay to an Entire Sequence of Operations

Suppose we execute m accesses on a tree of n keys, and each access splays the found node (or the last visited node if not found).

By the access lemma, each operation has amortized cost at most:

~~~text
ĉ_i <= 3 log2(n) + 1
~~~

Summing over m operations:

~~~text
Σ ĉ_i <= m * (3 log2(n) + 1)
~~~

By the potential method:

~~~text
Σ c_i <= Σ ĉ_i + Φ(T_0) - Φ(T_m)
~~~

Because Φ(T_m) ≥ 0:

~~~text
Σ c_i <= m * (3 log2(n) + 1) + Φ(T_0)
~~~

And since Φ(T_0) ≤ n log2(n):

~~~text
Σ c_i = O(m log n + n log n)
~~~

If the initial tree has O(n log n) potential, the total cost of a sequence of m operations is bounded as above. When ignoring initialization cost or considering m sufficiently large relative to n, we commonly state **O(log n) amortized per operation**.

### 10.1. Why Is the Initial Potential Term Needed?

If the input tree is already heavily skewed, it may carry a large amount of potential. The very first operation might take linear time to splay a deep node. Sequence analysis must include the credit already present in the initial state:

~~~text
Total actual cost
    <= total amortized cost + initial potential
~~~

You cannot drop Φ(T₀) without assumptions on how the tree was built or on its initial state.

### 10.2. What If the Number of Nodes Changes?

With insertions and deletions, n is not fixed. One can use N as the maximum number of nodes during the period considered to take a log N bound, while properly accounting for potential changes from adding or removing nodes. The O(log N) amortized result still holds for standard splay operations under the corresponding implementation contract, though proofs must treat insert/delete and join/split explicitly.

In the access lemma above, we kept n fixed to clarify the analysis of a single access.

### 10.3. Counting Search Comparisons as Well

The access lemma is often stated in terms of splay/rotation steps. In a bottom-up implementation, if the target node sits at depth d:

- Search compared against roughly d+1 nodes.
- Splaying performs exactly d rotations, since each rotation lifts node x one level.

Hence total search-plus-rotation cost is at most a constant multiple of the rotation count, plus a constant. Scaling the potential for total cost to **2Φ** gives:

~~~text
C_i <= 2 c_i + 1

C_i + 2(Φ_after - Φ_before)
    <= 2(c_i + Φ_after - Φ_before) + 1
    <= 6 log2(n) + 3
~~~

This preserves the O(log n) amortized conclusion when counting both search comparisons and rotations. Constant factors depend on the accounting convention, yet the asymptotic order stays unchanged.

### 10.4. Total Bound for an Access Sequence

With m accesses on a tree with fixed n keys:

~~~text
Σ C_i <= m * (6 log2(n) + 3) + 2 Φ(T_0)
~~~

Since Φ(T₀) ≤ n log2(n):

~~~text
Σ C_i = O(m log n + n log n)
~~~

This is a bound on the **entire sequence**, not a worst-case bound on an individual C_i.

## 11. How Is a Θ(n) Operation Paid For by Potential?

Return to the skewed tree with n nodes on one right branch:

~~~text
1 -> 2 -> 3 -> ... -> n
~~~

The subtree sizes of the nodes are:

~~~text
s(1)=n
s(2)=n-1
s(3)=n-2
...
s(n)=1
~~~

Initial potential:

~~~text
Φ(T) = log2(n) + log2(n-1) + ... + log2(1)
     = log2(n!)
~~~

By Stirling's approximation, this is Θ(n log n). The initial tree carries a large amount of potential.

If we access the deepest node n, the rotation count is n−1, an actual cost of Θ(n). After splaying, the structure is reorganized; the potential change can be negative and offset a large part of this operation's cost. The access lemma guarantees:

~~~text
rotation_cost + Φ_after - Φ_before
    <= 3 log2(n) + 1
~~~

With c = n−1 rotations, the inequality yields:

~~~text
Φ_after - Φ_before
    <= 3 log2(n) + 1 - (n - 1)
~~~

For large n, the potential must drop by at least a linear amount in n. We do not need each individual operation to do few rotations. What matters is that **an expensive operation must reshape the structure in a way that releases enough potential to keep the total amortized cost bounded**.

### 11.1. Do Not Misinterpret "Paid by Potential" as Free Time

The computer still executes all n−1 rotations and comparisons. Amortization is **a cost-analysis method across a sequence**, not a mechanism that speeds up a linear-time operation.

If a request has a hard deadline and that access lands on a deeply skewed tree, that request can still run in Θ(n). The amortized benefit only guarantees that total work over the sequence is bounded.

## 12. Implementing Rotation and Splay in Python

The code below illustrates a BST with parent links that counts rotations during search/insertion. Each distinct key has one node; inserting an existing key splays the old node to the root.

~~~python
class SplayNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None


class SplayTree:
    def __init__(self):
        self.root = None
        self.rotations = 0

    def _rotate_left(self, parent):
        child = parent.right
        if child is None:
            raise ValueError("left rotation requires a right child")

        parent.right = child.left
        if child.left is not None:
            child.left.parent = parent

        child.parent = parent.parent
        if parent.parent is None:
            self.root = child
        elif parent is parent.parent.left:
            parent.parent.left = child
        else:
            parent.parent.right = child

        child.left = parent
        parent.parent = child
        self.rotations += 1

    def _rotate_right(self, parent):
        child = parent.left
        if child is None:
            raise ValueError("right rotation requires a left child")

        parent.left = child.right
        if child.right is not None:
            child.right.parent = parent

        child.parent = parent.parent
        if parent.parent is None:
            self.root = child
        elif parent is parent.parent.left:
            parent.parent.left = child
        else:
            parent.parent.right = child

        child.right = parent
        parent.parent = child
        self.rotations += 1

    def _splay(self, node):
        while node.parent is not None:
            parent = node.parent
            grandparent = parent.parent

            if grandparent is None:
                # Zig
                if node is parent.left:
                    self._rotate_right(parent)
                else:
                    self._rotate_left(parent)

            elif node is parent.left and parent is grandparent.left:
                # Left-left zig-zig
                self._rotate_right(grandparent)
                self._rotate_right(parent)

            elif node is parent.right and parent is grandparent.right:
                # Right-right zig-zig
                self._rotate_left(grandparent)
                self._rotate_left(parent)

            elif node is parent.right and parent is grandparent.left:
                # Left-right zig-zag
                self._rotate_left(parent)
                self._rotate_right(grandparent)

            else:
                # Right-left zig-zag
                self._rotate_right(parent)
                self._rotate_left(grandparent)

    def find(self, key):
        self.rotations = 0
        current = self.root
        last = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # Not found: splay the last checked node.
        if last is not None:
            self._splay(last)
        return None

    def insert(self, key):
        self.rotations = 0

        if self.root is None:
            self.root = SplayNode(key)
            return self.root

        current = self.root
        while True:
            if key == current.key:
                self._splay(current)
                return current

            if key < current.key:
                if current.left is not None:
                    current = current.left
                else:
                    node = SplayNode(key)
                    current.left = node
                    node.parent = current
                    self._splay(node)
                    return node
            else:
                if current.right is not None:
                    current = current.right
                else:
                    node = SplayNode(key)
                    current.right = node
                    node.parent = current
                    self._splay(node)
                    return node
~~~

### 12.1. Why Must parent Be Updated on Every Rotation?

A rotation alters three groups of links:

1. The link between the old parent and the promoted child.
2. The link between the old parent and the middle subtree (if any).
3. The link between the new upper node and the old lower node.

Forgetting to update a parent pointer can cause the next splay iteration to take the wrong path, loop infinitely, or corrupt the structure.

### 12.2. Testing Basic Operations

~~~python
tree = SplayTree()
for key in (10, 20, 30, 40, 50):
    tree.insert(key)
    assert tree.root.key == key

found = tree.find(30)
assert found is not None and found.key == 30
assert tree.root is found

missing = tree.find(35)
assert missing is None
# The last traversed node was splayed to root.
assert tree.root is not None
~~~

This code illustrates **find, insert, and splay**. It does not yet implement delete, split, join, or custom comparators.

### 12.3. Checking BST and Parent Invariants

After rotations, key ordering must remain unchanged. A recursive check for small trees:

~~~python
def assert_splay_tree(node, parent=None, lower=None, upper=None):
    if node is None:
        return

    assert node.parent is parent
    if lower is not None:
        assert lower < node.key
    if upper is not None:
        assert node.key < upper

    assert_splay_tree(node.left, node, lower, node.key)
    assert_splay_tree(node.right, node, node.key, upper)


assert_splay_tree(tree.root)
~~~

The check uses None to indicate "unbounded," so it assumes keys are not None. If None is a valid key, use a dedicated sentinel.

## 13. Measuring Potential for Educational Observation

We can compute Φ(T) directly to observe states before and after an operation. The following function traverses in postorder to compute subtree sizes:

~~~python
from math import log2


def splay_potential(root):
    if root is None:
        return 0.0

    sizes = {}
    potential = 0.0
    pending = [(root, False)]

    while pending:
        node, expanded = pending.pop()

        if not expanded:
            pending.append((node, True))
            if node.right is not None:
                pending.append((node.right, False))
            if node.left is not None:
                pending.append((node.left, False))
        else:
            left_size = sizes.get(node.left, 0)
            right_size = sizes.get(node.right, 0)
            size = 1 + left_size + right_size
            sizes[node] = size
            potential += log2(size)

    return potential
~~~

Observation example:

~~~python
before = splay_potential(tree.root)
tree.find(20)
after = splay_potential(tree.root)

print("rotations:", tree.rotations)
print("potential before:", before)
print("potential after:", after)
print("potential change:", after - before)
~~~

**Do not expect potential to decrease after every access.** Some operations increase Φ and others decrease Φ. What must be examined in the analysis is:

~~~text
rotation_cost + potential_change
~~~

not potential_change in isolation.

The potential function above takes O(n) time and O(n) memory to store each node's size; it is an educational observation tool, **never to be called on a production lookup path**.

## 14. Insert and Delete in a Splay Tree

The access lemma analysis focuses on **splaying an identified node**. Standard update operations also use splaying to bring the relevant region to the root.

### 14.1. Insert

A common insertion approach:

1. Find the slot as in a plain BST.
2. If the key already exists, splay that node to the root and handle per the duplicate policy.
3. If the key does not exist, create a leaf node at the located slot.
4. Splay the new node to the root.

~~~text
insert(k):
    if tree is empty:
        create root k
    else:
        find insertion slot like BST
        if key k is encountered:
            splay that node
            return
        attach new node at leaf position
        splay the new node
~~~

An individual insertion can still walk a path of length O(n) in a skewed tree. With standard splaying, the amortized cost across a sequence of operations stays bounded at O(log n).

### 14.2. Delete

To delete key k:

1. Search for k and splay the found node to the root.
2. If not found, per contract you can splay the last accessed node and report not found.
3. If found, split off the root's left subtree L and right subtree R; set the parents of both subtree roots to None.
4. If L is empty, R becomes the root.
5. If L is non-empty, make L the current tree and splay the **largest node of L** to the root; this node has no right child.
6. Attach R as the right child of the new root.

~~~text
             k
           /   \
          L     R

Splay maximum(L):

          max(L)
          /    \
       rest L   R
~~~

Because every key in L is less than k and every key in R is greater than k, after max(L) rises to the root, attaching R on the right preserves the BST invariant.

The cost of a single delete can still be linear. The O(log n) amortized bound is an upper bound for a sequence of standard splay tree operations, not a promise that every individual delete runs in worst-case logarithmic time.

### 14.3. Why Use max(L) to Join?

The largest node in L is the element immediately preceding k in inorder order. Once lifted to the root of L, it has no right child; hence R can be attached on its right without breaking order:

~~~text
all keys in L < max(L) < all keys in R
~~~

If an arbitrary node in L were used, it might still have a right branch larger than itself, so attaching R would overwrite or corrupt links.

## 15. Splay Trees vs. AVL and Red-Black Trees

| Criterion | Splay tree | AVL tree | Red-black tree |
| --- | --- | --- | --- |
| How structure is maintained | Self-adjusts accessed node via splay | Maintains height difference per AVL invariant | Maintains red/black color rules |
| Height at any given time | Can be Θ(n) | O(log n) | O(log n) |
| Single lookup | Worst-case O(n) | Worst-case O(log n) | Worst-case O(log n) |
| Amortized cost of standard ops | O(log n) | Also O(log n), with worst-case bound | O(log n) worst-case |
| Adapts to repeated access | Yes, recently used node moves to root | Does not move accessed node to root | Does not move accessed node to root |
| Balance metadata | No height/color needed | Needs balance factor or height | Needs color and repair rules |
| Per-operation latency | Can fluctuate widely | Logarithmically bounded | Logarithmically bounded |

### 15.1. When Is Splay Suitable?

- Accesses exhibit **locality**: a subset of keys is used repeatedly within close time intervals.
- The application cares more about total sequence cost than hard per-request bounds.
- A self-adjusting structure via rotations without storing balance metadata is desired.

### 15.2. When Should You Choose AVL or Red-Black?

- You need a worst-case O(log n) bound for every single operation.
- The system has strict latency SLAs and cannot tolerate a Θ(n) query.
- Predictable, bounded search depth is required.

No single option is best for every workload. Look at **access distribution, tail latency, memory, update frequency, and implementation cost**.

## 16. Common Misconceptions About Amortized Cost

1. **"Amortized O(log n) means every find is O(log n)."** False. An individual call can be Θ(n).
2. **"Amortized average means average over random data."** False. Amortized analysis bounds sequence cost by inequalities, requiring no probability distribution on accesses.
3. **"A splay tree always has O(log n) height."** False. Skewed states with height Θ(n) can exist.
4. **"A linear-time query disproves the access lemma."** False. It may be consuming accumulated potential; the theorem applies to the amortized cost of the sequence.
5. **"Potential is memory or real data stored inside the tree."** False. Φ is a mathematical quantity for analysis, not a field stored in each node.
6. **"Potential must decrease after every operation."** False. It can increase or decrease; net change is what matters.
7. **"Counting rotations alone suffices without specifying a cost model."** Insufficient. You must state whether comparisons, searches, or allocations are counted; terms share the same order though constants differ.
8. **"Zig-zig and zig-zag differ only in name."** False. Rotation orders differ and post-step subtree shapes differ.
9. **"Zig-zig rotates x first."** False. Zig-zig rotates p past g first, then x past p.
10. **"Zig-zag rotates p first."** False. Zig-zag rotates x past p, then x past g.
11. **"Splaying only applies when a key is found."** Not necessarily. Many implementations splay the last visited node on a failed search.
12. **"Parent pointers can skip updates during rotation."** False. Parent–child links must be updated synchronously.
13. **"A single delete is always O(log n)."** False in the worst case; the amortized bound applies over an operation sequence.
14. **"Amortized O(log n) is enough for every system."** No. Systems with per-request deadlines may require worst-case guarantees.

## 17. Procedure for Analyzing a Splay Workload

When considering a splay tree:

1. **Identify operations:** find, insert, delete, min/max, or ordered traversal.
2. **Choose a cost model:** count comparisons, rotations, allocations, and pointer steps at the desired level.
3. **Inspect individual operations:** how long can a search path be in the current state?
4. **Examine the whole sequence:** are there repeated accesses/locality? Does an expensive operation change potential?
5. **Apply the access lemma:** verify the O(log n) amortized bound for standard splay sequences.
6. **Measure tail latency:** do not measure only average throughput; inspect p95/p99 and skewed-tree cases.
7. **Compare alternatives:** AVL/red-black if logarithmic worst-case is needed; hash map if primarily exact lookups without ordering.
8. **Verify invariants after rotation:** inorder unchanged, parent pointers accurate, and root has parent None.

### 17.1. What an Empirical Log Table Should Record

| Metric | Meaning |
| --- | --- |
| Node count n | Data size |
| Depth before access | Immediate search cost |
| Rotation count | Restructuring work |
| Depth after access | New shape at completion |
| Change in Φ | How much potential increased/decreased |
| Total comparisons and rotations | Actual cost under chosen model |
| p50/p95/p99 | Latency distribution, especially tail |

Measuring a single access is insufficient to verify amortization. You must record **a sufficiently long sequence**, sum total costs, and compare against initial/final potential.

## 18. Self-Check

**Question 1.** How does a splay tree differ from AVL in height guarantees?

**Question 2.** When does zig occur and how many rotations does it take?

**Question 3.** Distinguish zig-zig from zig-zag by the relative positions of x, p, and g.

**Question 4.** In a left-left zig-zig, which node rotates upward first?

**Question 5.** Why can an access in a skewed tree cost Θ(n)?

**Question 6.** Is amortized O(log n) the same as worst-case O(log n) per individual operation?

**Question 7.** Define s(x) and rank r(x) in potential analysis.

**Question 8.** Write the potential formula Φ(T) of a splay tree.

**Question 9.** Why is Φ(T) non-negative?

**Question 10.** State the access lemma in terms of the ranks of root and node x.

**Question 11.** With n keys, why is r(root) = log2(n)?

**Question 12.** Why must initial potential be included when deriving total sequence cost?

**Question 13.** On a search miss, which node does a splay implementation typically move to the root?

**Question 14.** In delete, why splay the maximum of the left subtree to the root before attaching the right subtree?

**Question 15.** When should AVL or red-black be preferred over splay?

**Question 16.** Why is measuring average throughput insufficient for evaluating splay in a system with SLAs?

<details>
<summary>Answer Hints</summary>

1. Splay trees can reach height Θ(n); AVL maintains height O(log n).
2. When x's parent p is the root; uses one rotation to bring x to the root.
3. Zig-zig: x and p are on the same side of p/g; zig-zag: x and p are on opposite sides.
4. Rotate p up past g first, then rotate x up past p.
5. The target node can lie at the end of a path of n−1 edges; splaying needs rotations proportional to depth.
6. No. O(log n) is an amortized bound over a sequence; an individual operation can still be Θ(n).
7. s(x) is the number of nodes in the subtree rooted at x; r(x)=log2(s(x)).
8. **Φ(T)=Σ_x log2(s(x))**, summed over all nodes.
9. Every subtree has at least one node, so s(x)≥1 and log2(s(x))≥0.
10. Splay cost plus potential change is at most **3(r(root)−r(x))+1** under standard conventions.
11. The root's subtree is the entire tree, of size n.
12. The initial state may already store accumulated potential; early operations can spend that credit to pay large costs.
13. The last node visited during the search.
14. max(L) has no right child; after bringing it to the root of L, R can be attached on the right while keeping all left keys smaller than all right keys.
15. When worst-case O(log n) per operation or tight latency SLAs are required.
16. Some queries can take Θ(n), hurting p95/p99 even while average throughput looks good.

</details>

## Takeaways

A **splay tree** maintains the BST invariant and automatically moves the recently accessed node to the root using **zig, zig-zig, and zig-zag** steps. It does not maintain strict height balance, so an individual operation can still cost **Θ(n)** on a skewed tree.

The potential method uses **Φ(T)=Σ log2(s(x))** and the access lemma to prove that the amortized cost of a single splay is **O(log n)**. This bound applies to a **sequence of operations**, not the worst-case of a single request; initial potential and potential changes between operations cannot be overlooked. Choose splay when access adaptation and amortized cost fit the workload; choose AVL/red-black when a logarithmic worst-case bound is needed for every operation.
