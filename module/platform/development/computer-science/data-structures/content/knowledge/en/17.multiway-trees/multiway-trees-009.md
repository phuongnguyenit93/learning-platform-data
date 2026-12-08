# Separator Keys, Key Copy-Up, and Leaf Links

## 1. Why Do Multiway Trees Need Separator Keys?

A **binary search tree** has at most two child branches per node. When data resides on disk or in large memory pages, traversing too many tree levels increases the number of page reads. **Multiway trees**, especially **B-trees** and **B+ trees**, reduce height by giving each node many keys and many children.

In these trees, keys in internal nodes typically act to **partition value domains** in order to decide which branch to descend into. In a B+ tree, data or pointers to records usually live in the **leaves**, while internal nodes hold **separator keys** for routing. Leaves can also be connected into an ordered list, making range queries efficient.

Three ideas to distinguish:

1. **Separator keys:** values in internal nodes used to divide key domains among subtrees.
2. **Copy-up:** when splitting a B+ tree leaf, a key is pushed to the parent as a separator while **remaining in the leaf**.
3. **Leaf links:** next/prev pointers connecting leaves in key order for sequential scanning across multiple leaf pages.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity for selecting appropriate structures. This lesson in the **Multiway Trees** chapter focuses on how internal nodes route, how separators are maintained across splits, and how leaf links support range queries.

After this lesson, you will be able to:

- Explain the role of separators in B-trees/B+ trees.
- Distinguish the **min-right** and **max-left** separator conventions.
- Distinguish copy-up in a B+ tree from promoting a median in a B-tree.
- Describe how leaf splits update separators and next/prev links.
- Explain why range search starts at one leaf and walks across subsequent leaves.
- Identify invariants to preserve across insertion, deletion, borrowing, and page merging.
- Analyze point-lookup, range-scan, and memory costs.

## 2. Multiway Structure: A Node with Many Keys and Many Children

In a multiway search node, keys are stored in ascending order:

\[
k_1<k_2<\cdots<k_r.
\]

These keys divide the space into up to r+1 domains, corresponding to subtrees:

~~~text
                  [ k1 | k2 | k3 ]
                 /     |    |     \
               C0     C1   C2      C3
~~~

Under the min-right separator convention in Section 3, the key domains are:

| Subtree | Key domain |
| --- | --- |
| C0 | \(key<k_1\) |
| C1 | \(k_1\le key<k_2\) |
| C2 | \(k_2\le key<k_3\) |
| C3 | \(key\ge k_3\) |

When looking up a key x, we compare x against separators to pick **exactly one child**. Then we repeat at the child node until reaching a leaf.

### 2.1. Fanout and Number of Separators

If a node has at most **m children**, it needs at most **m−1 separators** to divide the domains:

\[
\boxed{\#children=\#separators+1}
\]

This is the fundamental invariant of an internal node having complete child domains. A node may be non-full, yet if it has r separators it must have r+1 children.

**Fanout** is the maximum number of children of an internal node. Large fanout makes the tree shallower, though each node must store and search more separators. In storage systems, page size, key size, and pointer size directly dictate actual fanout.

### 2.2. Example of a Routing Node

Suppose an internal node has separators [20, 35, 60]:

~~~text
                 [20 | 35 | 60]
                /    |    |    \
              C0    C1   C2     C3
~~~

With min-right:

- Key 12 goes to C0.
- Key 20 goes to C1.
- Key 34 goes to C1.
- Key 35 goes to C2.
- Key 59 goes to C2.
- Key 60 goes to C3.

**Equal-to-separator rule:** when x equals a separator, follow the **right subtree** of that separator. This corresponds to the half-open domain \([k_i,k_{i+1})\).

## 3. Two Common Separator Conventions

Not all B-tree/B+ tree implementations use the same convention. Read the structure's contract before writing search, split, or delete logic.

### 3.1. Min-right: Separator Is the Smallest Key of the Right Subtree

This is the convention used throughout the examples and code in this lesson.

Given children C0, C1, ..., Cr and separators s1, ..., sr:

\[
s_i=\min(C_i),\qquad i=1,\ldots,r.
\]

The domains:

\[
C_0:\ x<s_1
\]

\[
C_i:\ s_i\le x<s_{i+1}
\]

\[
C_r:\ x\ge s_r.
\]

Because keys equal to a separator belong to the right domain, finding the child index usually uses **upper_bound** or **bisect_right**.

### 3.2. Max-left: Separator Is the Largest Key of the Left Subtree

Another implementation stores:

\[
s_i=\max(C_{i-1}).
\]

Then domains take the form:

- C0: \(x\le s_1\).
- Ci: \(s_i<x\le s_{i+1}\).
- Cr: \(x>s_r\).

Keys equal to a separator route to the **left subtree**. When implementing search, use the corresponding lower/upper bound rule.

### 3.3. Do Not Mix the Two Conventions

| Task | Min-right | Max-left |
| --- | --- | --- |
| Separator value | Min of right child | Max of left child |
| Key equal to separator | Go right | Go left |
| Updating separator when right-child min changes | May need update | Not directly per this definition |
| Updating separator when left-child max changes | Not directly per this definition | May need update |

If search uses min-right while split writes max-left, keys right on the boundary can route to the wrong subtree. The bug often goes unnoticed if you only test keys strictly between separators.

## 4. A Separator Is Not Necessarily a Data Record

In a B+ tree, distinguish **routing values** from **actual records**.

- **Leaves:** hold data keys and values or pointers to records.
- **Internal nodes:** hold separators and pointers to child nodes.

A separator can be a **copy of a key in a leaf** or a **boundary value** derived from a subtree, depending on implementation. It does not need to carry the record payload.

~~~text
Internal node:
            [20 | 35]
            /   |   \
          P0   P1   P2

Leaves:
P0: [5, 10, 15]
P1: [20, 25, 30]
P2: [35, 40, 45]
~~~

Under min-right, separator 20 is the smallest key of P1; separator 35 is the smallest key of P2. Keys 20 and 35 still exist at the leaves, because leaves hold the data.

**Point to remember:** a key value can appear in an internal node as a separator and in a leaf as a data key. The two appearances play different roles, not two independent data records.

## 5. Copy-Up in a B+ Tree: Copying a Separator to the Parent

When a leaf exceeds capacity, a B+ tree splits the leaf into two leaves. Under the min-right convention, the **first key of the new right leaf** is copied up to the parent node as a separator.

### 5.1. Example Before Split

Suppose a leaf contains:

~~~text
Leaf L:
[5, 10, 15, 20, 25, 30]
~~~

With an illustrative capacity of **5 keys**, adding a sixth key forces the leaf to split. After partitioning:

~~~text
Left leaf L:   [5, 10, 15]
Right leaf R:  [20, 25, 30]
~~~

The smallest key in the right leaf is 20. We **copy 20 up to the parent**:

~~~text
                 [20]
                /    \
     L: [5,10,15]    R: [20,25,30]
~~~

Key 20 has two roles:

- In the parent node: separator to choose between L and R.
- In leaf R: actual data key, paired with its record or payload.

This is **copy-up**, not moving out of the leaf.

### 5.2. Why Must the Key Stay in the Leaf?

If 20 were removed from leaf R after promoting it to the parent, the B+ tree could lose data record 20, since internal nodes serve only for routing. In the standard B+ tree structure, **all data keys reside at the leaves**; therefore separators copied up to the parent must remain in the leaf as data keys.

### 5.3. Adding a Separator and Child Pointer

Suppose the parent previously had children P0, P1 and separator [40]. Leaf P0 splits into L and R:

~~~text
Before:
              [40]
             /    \
           P0      P1

After P0 splits:
              [20 | 40]
             /    |    \
            L     R     P1
~~~

The parent must receive:

- A new separator 20.
- A pointer to right leaf R.

Child count increases by 1, separator count increases by 1, so **children = separators + 1** remains true.

## 6. Copy-Up Differs from Promoting the Median in a B-tree

The phrase "pushing a key up to the parent" easily causes confusion because B-trees and B+ trees store records differently.

### 6.1. B+ Tree: Data Keys Remain at the Leaves

In the leaf split example:

~~~text
Left leaf:  [5, 10, 15]
Right leaf: [20, 25, 30]

Parent receives separator: 20
Right leaf still keeps data key: 20
~~~

The separator is a **copy** for routing. Record 20 stays at the leaf.

### 6.2. B-tree: Median Is Moved Up

In a B-tree, keys and records can live in both internal nodes and leaves. When a full node splits, the median key is usually **promoted to the parent and removed from both child nodes**:

~~~text
Full node:
[10 | 20 | 30 | 40 | 50]

Promote median:
              [30]
             /    \
       [10 | 20]  [40 | 50]
~~~

In this B-tree example, key 30 is moved into the parent node; it no longer exists in either the left or right child node. Its corresponding record can reside right inside the parent node.

### 6.3. Comparison

| Feature | B-tree | B+ tree |
| --- | --- | --- |
| Data records | Can reside in internal nodes and leaves | Usually concentrated at leaves |
| Separator in internal node | Can be a promoted data key | Usually a copy/fence key for routing |
| Leaf split | Variant-dependent; no universal B+ copy-up rule | Usually copies separator to parent and keeps key at leaf |
| Ordered sequential scan | May require tree traversal | Leaf links support scanning consecutive leaves |

**Do not apply the B+ tree copy-up rule to every B-tree.** When studying or implementing, clarify the exact tree type and separator rules.

## 7. Splitting an Internal Node in a B+ Tree

When an internal node exceeds capacity, the internal node itself must split. Under min-right, the middle separator is **pushed up to the parent** to separate the two child groups.

### 7.1. Example of Internal Node Split

Suppose an internal node has four separators and five children:

~~~text
              [20 | 40 | 60 | 80]
             /    |    |    |    \
            P0   P1   P2   P3    P4
~~~

Split around separator 60:

~~~text
Left node:   [20 | 40]  with children P0, P1, P2
Right node:  [80]       with children P3, P4

Separator 60 is promoted to the parent.
~~~

Unlike a leaf split, separator 60 **is removed from the split internal nodes** to serve as the boundary between the two new nodes. If 60 is a data key in the B+ tree, record 60 still resides in a leaf below; internal nodes only keep routing copies.

### 7.2. Why Not Copy the Separator the Same Way as a Leaf Split?

Internal nodes already store separators to divide **child domains**. When splitting an internal node, the middle separator becomes the boundary at the parent level; keeping it in either child node as well would create a duplicated domain or break the relationship between child count and separator count.

Therefore:

- **Leaf split:** copy the min-right key up to parent; data key stays at leaf.
- **Internal node split:** promote middle separator up to parent, remove that separator from the two new internal nodes; children divide along the boundary.

Exact median index and key counts per side depend on the implementation's **maximum fanout, minimum fill, and split convention**.

## 8. Root Split and Height Increase

If the node being split is the **root**, there is no existing parent to receive the separator. We allocate a new root:

~~~text
Before:
           Leaf root
       [5, 10, 15, 20, 25, 30]

After:
                 [20]       <- new root
                /    \
      [5, 10, 15]    [20, 25, 30]
~~~

Tree height increases by one level. In a B+ tree, all leaves remain at the same depth; the two new leaves become children of the new root.

If an internal node at the root splits, the new root likewise holds the promoted separator and the two new internal nodes as children. The new root may have just two children even if maximum fanout is much higher.

### 8.1. Why Is the Root a Special Case?

- Non-root nodes always have a parent to receive a new separator and pointer.
- The root has no parent; a new root must be allocated.
- The new root requires updating tree metadata, such as page ID, root pointer, or storage metadata.
- If stored on disk, publishing the new root must remain consistent with transactions/recovery.

## 9. Links Between Leaves (Leaf Links)

B+ trees usually connect leaves in key order. Each leaf may store:

- **next:** the next leaf covering larger keys.
- **prev:** the previous leaf covering smaller keys (if doubly linked).

~~~text
Root:
              [20 | 35]
             /    |    \
            P0    P1    P2

Leaf chain:
P0 [5, 10, 15] <-> P1 [20, 25, 30] <-> P2 [35, 40, 45]
~~~

Leaf links do not replace child pointers in the tree. They are an **additional linking layer** for stepping laterally across leaves without returning to the root and searching from the top.

### 9.1. Singly Linked or Doubly Linked?

- A **singly** linked list needs only next, saving one pointer per page.
- A **doubly** linked list has both next and prev, supporting backward scans and bidirectional traversal.

If doubly linked, maintain the invariant:

\[
L.next=R\Longleftrightarrow R.prev=L.
\]

With a singly linked list, there is no prev to verify in reverse; moving backward requires a different path or re-searching from root.

### 9.2. Leaf Ordering Invariant

For the leaf sequence L0, L1, ..., Lq:

- Every key in Li is smaller than every key in Li+1, per the chosen unique-key or composite-key rule.
- Li.next = L(i+1).
- If doubly linked, L(i+1).prev = Li.
- First leaf has prev=None; last leaf has next=None.
- Every leaf in the tree appears **exactly once** in the leaf chain.

Leaf links must reflect the exact same ordering as an ascending tree traversal. If the tree splits or merges without updating leaf links, point lookups may still succeed while range scans skip or duplicate data.

## 10. Range Queries: Search Once, Scan Multiple Leaves

Suppose we need all keys in the closed interval \([18,38]\). Procedure in a B+ tree:

1. Use the root and separators to find the **leaf that can contain key 18**.
2. In that leaf, find the first position with key ≥ 18.
3. Read remaining keys sequentially within that leaf.
4. Upon reaching the end of the leaf, follow **next** to the subsequent leaf.
5. Stop when hitting a key > 38 or reaching the end of the leaf chain.

~~~text
Root:
              [20 | 35]
             /    |    \
            P0    P1    P2

Leaf chain:
P0 [5, 10, 15] -> P1 [20, 25, 30] -> P2 [35, 40, 45]
      start searching 18
      (skip 5,10,15)
                   emit 20,25,30
                                        emit 35, stop before 40
~~~

The result is **20, 25, 30, 35**. We do not need to return to the root for every key; one initial lookup followed by leaf-chain scanning suffices.

### 10.1. Range Scan with Boundary Conditions

For a closed interval \([low,high]\), the query includes both endpoints:

\[
low\le key\le high.
\]

For a half-open interval \([low,high)\):

\[
low\le key<high.
\]

The stopping condition must match the query contract. Using **key >= high** to stop for a closed interval would wrongly omit keys equal to high (and conversely for half-open).

### 10.2. Complexity

Let:

- f: average fanout of internal nodes.
- N: number of keys in the tree.
- P: number of leaf pages read to return results.
- K: number of records actually returned.

B+ tree height grows logarithmically in base f:

\[
O(\log_f N).
\]

A range scan costs roughly:

\[
\boxed{O(\log_f N+P+K)}
\]

in a model accounting for per-record processing; if each leaf page holds B keys and data is scanned in blocks, page reads are roughly \(O(\log_f N+P)\), while emitting K records costs O(K).

**Note:** This analysis is in terms of fanout/pages and returned record counts; actual wall-clock time also depends on caching, page size, I/O, and fragmentation.

## 11. How Do Point Lookups and Range Queries Differ?

| Query | Path | Role of leaf links |
| --- | --- | --- |
| Lookup single key k | Root → one child per level → one leaf → search inside leaf | Usually not needed |
| Find all keys ≥ k | Root locates first leaf → find position in leaf → follow next | Needed |
| Range [a,b] | Locate leaf for a → scan until b | Needed |
| Full ascending index scan | Find leftmost leaf → follow next to end | Primary path |
| Backward scan | Locate ending leaf → follow prev | Needs doubly linked list or other mechanism |

Without leaf links, one can still traverse the tree inorder or use a stack to backtrack to parents and locate the next leaf. However, climbing through internal nodes complicates range scans and usually requires extra routing operations.

### 11.1. Why Not Re-Search from Root for Every Leaf?

Suppose a range touches 100 leaf pages. If moving to each subsequent page returned to the root and re-routed downward, we would pay \(O(\log_f N)\) 100 times. With leaf links, we pay the initial lookup cost once and walk across subsequent pages via links.

### 11.2. When Leaves Hold Many Keys

Inside a leaf, keys are usually stored in order. We can use binary search to locate the starting position, then scan linearly from there to the end of the leaf. Moving to the next leaf resumes from the start of that leaf.

With leaf capacity B keys, finding the starting position inside the leaf takes O(log B) comparisons with binary search; scanning K keys takes O(K) processing.

## 12. Updating Separators When the Smallest Key Changes

Under min-right, the separator of an edge to a right subtree must equal the **smallest key of that subtree**:

\[
s_i=\min(C_i).
\]

If we delete the smallest key from a leaf and the leaf still holds other keys, the parent separator may need to be replaced with the new smallest key.

Example:

~~~text
Before:
               [20]
              /    \
      L: [5,10,15]  R: [20,25,30]

Delete 20 from R:
               [25]
              /    \
      L: [5,10,15]  R: [25,30]
~~~

The separator changes from 20 to 25; record 20 is deleted from the leaf. Forgetting to update the separator can send a lookup for 20 into the right subtree even though it is no longer there, or misroute a lookup for 25 depending on boundary rules.

### 12.1. What If the Smallest Key of the First Subtree Changes?

The first child C0 has no separator preceding it in its parent node. If min(C0) changes, the immediate parent might not need a local separator update. However, if C0's parent is itself the first child of its grandparent, the change can propagate upward. We walk up to the **nearest ancestor where the subtree sits at a non-zero child index**; the corresponding separator at that ancestor must reflect the new minimum.

### 12.2. Not Every Key Update Changes a Separator

Deleting a key that is not the minimum of a right subtree leaves the min-right separator unchanged. Only when a **stored boundary value** changes must the associated separator be updated.

## 13. How Must Leaf Splits Update Leaf Links?

Suppose before splitting, L's next leaf is N:

~~~text
Before:
P <-> L <-> N
~~~

L splits into L (left half) and R (right half). The correct chain after splitting:

~~~text
After:
P <-> L <-> R <-> N
~~~

With a doubly linked list:

- L.next = R.
- R.prev = L.
- R.next = N.
- If N exists, N.prev = R.
- If L.prev exists, the backward link from P to L stays intact.
- L retains its old prev; R inherits L's old next.

### 13.1. Operation Sequence

1. Save reference to the old next leaf N = L.next.
2. Allocate new leaf R and distribute keys.
3. Set L.next = R, R.prev = L.
4. Set R.next = N.
5. If N is non-empty, set N.prev = R.
6. Add separator and pointer R to parent; if parent overflows, split recursively.

When stored on disk, link changes and parent/index changes must execute inside a transaction or recoverable update protocol. Writing only half of them can leave the leaf chain pointing to a page not yet reachable from the parent, or vice versa.

### 13.2. Splitting the First or Last Leaf

- **Split first leaf:** no old prev; new leaf sits after left leaf and before old next.
- **Split last leaf:** old next is None; new leaf becomes the last leaf.
- **Split middle leaf:** must wire both directions to previous and next leaves.

Do not test splitting only in the middle; null-pointer bugs frequently occur at the two ends of the chain.

## 14. Merging Leaves and Repairing Links

When deletion drops a leaf below minimum fill, a B+ tree can **borrow keys from a sibling leaf** or **merge two leaves** if total keys fit within capacity.

Suppose merging R into L, with N as the leaf after R:

~~~text
Before:
P <-> L <-> R <-> N

After:
P <-> L(having absorbed R's keys) <-> N
~~~

With a doubly linked list:

- L absorbs R's keys in order.
- L.next = R.next.
- If N exists, N.prev = L.
- R is removed from the leaf chain and the tree.
- Separator and pointer to R are deleted from the parent.

If deleting the separator leaves an internal node short on keys, perform borrow/merge at internal levels, potentially propagating up to root.

### 14.1. Borrowing Keys Does Not Change Leaf Count

When borrowing from a sibling leaf, both leaves continue to exist; we move a key from the spare leaf to the underflowing leaf and update the separator if the boundary value changes. Leaf links generally remain intact since leaf page ordering does not change.

### 14.2. Merging Can Reduce Height

If merging propagates to the root and the root has only one child left, the root can be replaced by that sole child. Tree height shrinks by one level. Root pointers and related metadata must be updated accordingly.

## 15. Python: Modeling Internal Nodes and the Leaf Chain

The example below illustrates a small B+ tree with:

- Internal nodes storing separators under the **min-right** convention.
- Leaves storing keys and values.
- Each leaf having **next** and **prev**.
- Data keys as **unique** integers to simplify boundary conditions.

The code uses union types with the | operator in type annotations, requiring **Python 3.10 or newer**.

~~~python
from bisect import bisect_right, bisect_left
from dataclasses import dataclass, field


@dataclass(eq=False)
class Leaf:
    keys: list[int]
    values: list[str]
    next: "Leaf | None" = None
    prev: "Leaf | None" = None
    parent: "Internal | None" = field(default=None, repr=False)


@dataclass(eq=False)
class Internal:
    # separators[i] = min(children[i + 1])
    separators: list[int]
    children: list["Internal | Leaf"]
    parent: "Internal | None" = field(default=None, repr=False)


Node = Internal | Leaf


def find_leaf(root: Node, key: int) -> Leaf:
    node = root
    while isinstance(node, Internal):
        # Equal to separator branches to right child.
        child_index = bisect_right(node.separators, key)
        node = node.children[child_index]
    return node


def range_scan(root: Node, low: int, high: int):
    """Return (key, value) pairs in the closed interval [low, high]."""
    if low > high:
        return []

    leaf = find_leaf(root, low)
    result = []
    while leaf is not None:
        start = bisect_left(leaf.keys, low)
        for index in range(start, len(leaf.keys)):
            key = leaf.keys[index]
            if key > high:
                return result
            result.append((key, leaf.values[index]))
        leaf = leaf.next
    return result


# Three ordered leaves.
l0 = Leaf([5, 10, 15], ["a", "b", "c"])
l1 = Leaf([20, 25, 30], ["d", "e", "f"])
l2 = Leaf([35, 40, 45], ["g", "h", "i"])

l0.next = l1
l1.prev, l1.next = l0, l2
l2.prev = l1

root = Internal([20, 35], [l0, l1, l2])
for child in root.children:
    child.parent = root

assert find_leaf(root, 19) is l0
assert find_leaf(root, 20) is l1
assert find_leaf(root, 35) is l2
assert range_scan(root, 18, 38) == [
    (20, "d"), (25, "e"), (30, "f"), (35, "g")
]
~~~

**Limitations of the example:** This is a static model with one level of internal nodes, not a full B+ tree library. It does not implement insert, split, delete, borrow, merge, persistence, transactions, or concurrency. The goal is to clarify **min-right separators, leaf selection, and next scanning**.

### 15.1. Validating the Leaf Chain

Given a reference to the leftmost leaf, we can validate the leaf chain:

~~~python
def validate_leaf_chain(first: Leaf):
    seen = set()
    previous = None
    last_key = None
    count = 0
    leaf = first

    while leaf is not None:
        identity = id(leaf)
        if identity in seen:
            raise ValueError("leaf chain has a cycle")
        seen.add(identity)

        if leaf.prev is not previous:
            raise ValueError("prev/next links mismatch")
        if len(leaf.keys) != len(leaf.values):
            raise ValueError("key and value counts differ")
        if leaf.keys != sorted(leaf.keys):
            raise ValueError("keys in leaf are not sorted")

        for key in leaf.keys:
            if last_key is not None and key <= last_key:
                raise ValueError("keys across leaves are not strictly increasing")
            last_key = key
            count += 1

        previous = leaf
        leaf = leaf.next

    return count


assert validate_leaf_chain(l0) == 9
~~~

This validator assumes unique keys. If an application allows multiple records sharing a logical key, use composite keys or relax strictly increasing order to non-decreasing order with record-identifier rules.

### 15.2. Validating Min-Right Separators

A basic validator for internal nodes:

~~~python
def validate_index(root: Node, first_leaf: Leaf):
    """Check min-right, key domains, leaf depth, and leaf chain."""
    tree_seen = set()

    def visit(node, depth):
        identity = id(node)
        if identity in tree_seen:
            raise ValueError("tree has a cycle or shared node")
        tree_seen.add(identity)

        if isinstance(node, Leaf):
            if not node.keys:
                raise ValueError("empty leaf in non-empty index")
            if node.keys != sorted(node.keys):
                raise ValueError("keys in leaf are not ascending")
            if len(node.keys) != len(node.values):
                raise ValueError("key and value counts differ")
            return node.keys[0], node.keys[-1], [node], {depth}

        if len(node.children) < 2:
            raise ValueError("internal node must have at least two children")
        if len(node.children) != len(node.separators) + 1:
            raise ValueError("child count must equal separator count + 1")
        if node.separators != sorted(node.separators):
            raise ValueError("separators are not ascending")

        parts = []
        for child in node.children:
            if child.parent is not node:
                raise ValueError("parent pointer mismatch")
            parts.append(visit(child, depth + 1))

        for index, separator in enumerate(node.separators):
            left_max = parts[index][1]
            right_min = parts[index + 1][0]
            if left_max >= right_min:
                raise ValueError("key domains of two subtrees overlap")
            if separator != right_min:
                raise ValueError("separator does not equal min of right child")

        leaves = [
            leaf
            for part in parts
            for leaf in part[2]
        ]
        depths = set().union(*(part[3] for part in parts))
        if len(depths) != 1:
            raise ValueError("leaves do not share the same depth")
        return parts[0][0], parts[-1][1], leaves, depths

    if isinstance(root, Leaf):
        if root.parent is not None:
            raise ValueError("leaf root must not have a parent")
        tree_leaves = [root]
        visit(root, 0)
    else:
        if root.parent is not None:
            raise ValueError("internal root must not have a parent")
        tree_leaves = visit(root, 0)[2]

    chain = []
    seen = set()
    leaf = first_leaf
    previous = None
    while leaf is not None:
        if id(leaf) in seen:
            raise ValueError("leaf chain has a cycle")
        seen.add(id(leaf))
        if leaf.prev is not previous:
            raise ValueError("prev/next links mismatch")
        chain.append(leaf)
        previous, leaf = leaf, leaf.next

    if chain != tree_leaves:
        raise ValueError("leaf chain differs from leaf order in tree")
    return True


assert validate_index(root, l0)
~~~

The validator assumes unique keys and non-empty subtrees. It checks subtree key domains, min-right separators, parent pointers, leaf depth, leaf-link cycles, and leaf-chain order against the tree. A production implementation must also check occupancy, capacity limits, root/first_leaf/last_leaf pointers, concurrency consistency, and on-disk page state.

## 16. Handling Duplicate Keys

Examples so far assumed **unique keys**. In real indexes, one key can correspond to many records. For instance, an index on full names has many people sharing a name, or an index on dates has many events on the same day.

When duplicate keys are permitted, min-right separators and equality rules must be defined carefully. If value 20 appears in both leaves:

~~~text
L: [10, 20]
R: [20, 20, 30]

Separator min-right = 20
~~~

If searching for 20 always branches right, the 20 records sitting in L may be missed when querying **all records equal to 20**.

### 16.1. Three Common Approaches

1. **Composite key:** use a pair (user_key, record_id) with a total order. E.g., (20,101), (20,102), (20,103). The separator is the min of the right pair; every record has a unique order.
2. **Duplicate bucket:** store a list of record IDs for the same logical key in one entry, keeping keys inside the tree unique.
3. **Search-leftmost:** when searching for a duplicate key, route to the position that can hold the first occurrence, then scan subsequent leaves until keys exceed the target value.

### 16.2. The Contract Must Be Explicit

Before implementing, answer:

- Can one logical key have multiple records?
- Does the structure store each record individually or group them in a bucket?
- Do separators compare logical keys or composite keys?
- Must lookup by logical key return one record, all records, or an iterator?
- Does range scan guarantee a stable order among records sharing the same key?

**Do not enforce strictly increasing order in a validator if valid data permits duplicate keys** without defining ordering/identification rules.

## 17. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Mixing min-right and max-left | Boundary keys route to wrong subtree | Pick one convention and document equality handling |
| Copying separator to parent then deleting key from B+ leaf | Loses data record | Copy-up retains key at leaf |
| Splitting internal node but keeping middle separator in both children | Corrupts key domains and child counts | Promote middle separator, partition children cleanly |
| Adding separator without adding pointer | children != separators + 1 | Update both arrays in sync |
| Splitting leaf without rewiring leaf links | Range scans skip pages | Connect L, R, and old next leaf |
| Merging leaves without fixing prev of subsequent leaf | Backward scans break | Update both next and prev |
| Changing subtree min without updating separator | Search routes wrongly | Update min-right separator along ancestor path |
| Forgetting to handle root split | No new routing root exists | Allocate new root and update root pointer |
| Assuming keys are always unique | Equality lookups miss duplicate records | Composite key or duplicate bucket |
| Using leaf links instead of subtrees | Point lookups degenerate into linear scans | Use root to locate leaf, leaf links to scan |

## 18. Complexity and Space Costs

Let N be total keys, f average fanout, B average keys per leaf, and h tree height.

For a balanced multiway tree:

\[
h=O(\log_f N).
\]

| Operation | Typical cost | Notes |
| --- | --- | --- |
| Key lookup in tree | O(log_f N + log B) | Route through internal nodes, search in leaf |
| Key insertion | O(log_f N) path pages, plus split cost | Splits may propagate to root |
| Find start of range | O(log_f N + log B) | Located only once |
| Scan K records | O(K) processing | Touches roughly O(K/B) leaf pages |
| Range scan | O(log_f N + P + K) | P leaf pages read |
| Store leaf links | O(number of leaves) | One or two pointers per leaf |
| Store separators | O(number of internal separators) | Internal nodes need extra memory for keys and children |

In terms of disk I/O, the goal of high fanout is reducing **internal node pages read**. Leaf links eliminate returning to the root when scanning key ranges. However, high fanout means more separators per node; implementations can use binary search or linear scan inside a page depending on size and cache.

## 19. Testing Split/Merge Scenarios

A B+ tree test suite should not test point lookups alone. Test both tree structure and the leaf chain:

1. Split first leaf: prev of left leaf must be None.
2. Split last leaf: next of right leaf must be None.
3. Split middle leaf: previous, left, right, and next leaves have matching next/prev.
4. Split internal node: separator promoted accurately; children = separators + 1.
5. Root split: root pointer points to new root and all leaves share the same depth.
6. Delete min of right subtree: min-right separator updates properly.
7. Delete non-min key: separator is not wrongly altered.
8. Borrow from left/right sibling: key order and separators remain valid.
9. Merge leaves: leaf chain drops deleted leaf and links to next leaf.
10. Merge propagating to root: single-child root shrinks per implementation rules.
11. Range scan across 3+ leaves: no missing or duplicated keys.
12. Duplicate keys: results conform to declared duplicate policy.

### 19.1. Cross-Checking Both Traversals

A strong test is collecting keys via inorder traversal from the tree structure and comparing them with keys collected by walking leaf links:

\[
\text{keysByTreeTraversal}=\text{keysByLeafChain}.
\]

If the two lists differ, a bug usually sits in one of these places:

- Separators or child pointers after split/merge.
- Next/prev leaf links.
- A leaf dropped from the tree or from the chain.
- Keys wrongly copied or lost from a leaf.

## 20. Applications and Design Choices

### 20.1. Database Indexes

B+ trees fit on-disk indexes because high fanout shrinks height and leaf links support range scans. Internal nodes primarily navigate, while leaves hold keys and record pointers or data depending on design.

### 20.2. File Systems

Large directories may need multiway indexes to look up filenames and iterate names in order. Leaf links make it easy to fetch a range of subsequent names after finding the starting position.

### 20.3. Time-Series Data

Event indexes ordered by timestamp frequently query records within time intervals. The tree locates the starting timestamp, then the leaf chain scans pages containing events until the ending timestamp.

### 20.4. When Are Leaf Links Not Enough?

Leaf links only enable sequential traversal across leaves in order. They do not replace:

- Point lookup via separators.
- Locking or synchronization under concurrent updates.
- Snapshot/MVCC for reading a consistent state.
- Transactions and recovery when writing multiple pages.
- Duplicate-key handling and range boundaries.

## 21. Mini Project: Simulating a B+ Tree Index with Range Scan

**Context:** A store maintains an integer SKU index and wants to look up a SKU fast while listing all SKUs in an interval.

### 21.1. Model

~~~text
BPlusIndex:
    root: Internal | Leaf
    first_leaf: Leaf
    last_leaf: Leaf
    key_policy: unique integer
    separator_policy: min-right

Leaf:
    keys, values, prev, next, parent

Internal:
    separators, children, parent
~~~

### 21.2. Functional Requirements

1. **find(key):** route via separators and search inside leaf.
2. **range(low, high):** locate starting leaf and scan next.
3. **insert(key, value):** insert into leaf, split when exceeding capacity, copy separator to parent.
4. **delete(key):** delete key, update separator; borrow/merge on underflow.
5. **validate():** check tree ordering, min-right separators, child counts, leaf depth, and leaf chain.
6. **scan_all():** walk from first_leaf via next to end.

### 21.3. Invariants

- Keys inside each leaf ascend per the duplicate policy.
- Separator i equals min of subtree i+1 under min-right.
- Child count equals separator count + 1 at internal nodes.
- Leaves sit at the same depth.
- Leaf chain matches tree inorder traversal.
- If doubly linked, next/prev are bidirectional reciprocals.
- Each data key appears the exact number of times specified by the duplicate policy.

### 21.4. Scenarios

- Insert ascending keys to force splits on the rightmost leaf.
- Insert descending keys to split the leftmost leaf.
- Insert interleaved keys to split middle leaves.
- Trigger internal-node splits and root splits.
- Range scan spanning 3 or more leaves.
- Delete a min separator to test min-right updates.
- Delete until triggering borrow and merge.
- Validate the leaf chain after every update.

### 21.5. Completion Criteria

After all operations, find/range results must match an in-memory sorted reference list. The validator must catch wrong separators, missing children, leaf-link cycles, mismatched prev/next, out-of-order leaves, or uneven leaf depths.

## 22. Self-Practice Exercises and Hints

### Exercise 1 — Role of Separators

An internal node has separators [20, 35] and three children. Under min-right, which subtree does key 35 enter?

**Hint:** C2, i.e., the subtree to the right of separator 35.

### Exercise 2 — Min-Right vs. Max-Left

Under min-right, separator 50 is the min of which subtree? If using max-left, which way does a key equal to 50 route?

**Hint:** Min-right: min of right child; max-left: max of left child and keys equal to separator branch left.

### Exercise 3 — Leaf Copy-Up

A leaf [4, 8, 12, 16, 20, 24] splits into [4,8,12] and [16,20,24]. Which separator is copied up under min-right? Where does that key remain?

**Hint:** 16; it appears in the parent as a separator and remains in the right leaf as a data key.

### Exercise 4 — B-tree Promote Median

A B-tree node has [10,20,30,40,50] and median is 30. After splitting, does 30 remain in either child node?

**Hint:** No; 30 is promoted to the parent. B-trees can store records in internal nodes.

### Exercise 5 — Child and Separator Counts

An internal node has 5 separators. How many children must it have?

**Hint:** 6 children, by children = separators + 1.

### Exercise 6 — Range Scan

Leaves are [2,4,6], [8,10,12], [14,16,18]. Describe how to return the interval [5,15].

**Hint:** Locate the first leaf able to hold 5, skip 2,4,6; follow next and emit 8,10,12,14; stop before 16.

### Exercise 7 — Updating Separators

Min-right separator is 20, right leaf is [20,25,30]. Delete 20 without underflowing the leaf. What is the new separator?

**Hint:** 25, the new smallest key of the right leaf.

### Exercise 8 — Splitting Leaf Links

Chain P <-> L <-> N. L splits into L and R. List the four links that must be updated.

**Hint:** L.next=R; R.prev=L; R.next=N; if N exists then N.prev=R.

### Exercise 9 — Merging Leaf Links

Chain P <-> L <-> R <-> N; merge R into L. What are the links after merging?

**Hint:** L.next=N; if N exists then N.prev=L; drop R from chain.

### Exercise 10 — Root Split

Why must a new root be allocated when the root splits?

**Hint:** The root has no parent to receive the separator and pointer to the two new nodes.

### Exercise 11 — Do Leaf Links Replace Tree Pointers?

If leaves already have next pointers, can all internal-node child pointers be dropped?

**Hint:** No. Leaf links only support sequential scans; point lookups still require routing from root.

### Exercise 12 — Duplicate Keys

Two leaves can both hold logical key 20. If searching for 20 always branches right, what is the risk?

**Hint:** Records with 20 in the left leaf can be missed; use composite keys, buckets, or search-leftmost.

### Exercise 13 — I/O Analysis

A B+ tree has fanout 100 and about one million keys. Estimate the number of routing levels in log base 100, ignoring rounding constants.

**Hint:** \(log_{100}(10^6)=3\), roughly three levels under the ideal model.

### Exercise 14 — Broken Leaf Chain

Point lookups still pass yet range scans skip a middle leaf. Which invariants should be checked?

**Hint:** next/prev, each leaf appearing once, key order across leaves, and comparing leaf chain with inorder traversal.

### Exercise 15 — Min of First Subtree

Why can changing min(C0) leave the immediate parent separator unchanged yet still require propagating up to an ancestor?

**Hint:** C0 has no preceding separator in its parent; however, if the parent sits as the first child of its grandparent, the new min can affect a separator higher up.

### Exercise 16 — Internal Split

An internal node has separators [20,40,60,80] and children P0..P4. If 60 is promoted, what are the separators and child groups in the two new nodes?

**Hint:** Left [20,40] with P0,P1,P2; right [80] with P3,P4; 60 goes to parent.

### Exercise 17 — Single vs. Double Leaf Links

An application only scans ascending, never backward. Can a singly linked leaf list be used? What is the trade-off?

**Hint:** Yes; only next is needed, saving one link per leaf, though direct backward traversal is unsupported.

### Exercise 18 — Searching Inside a Leaf

A leaf holds B sorted keys. How many asymptotic comparisons does binary search take to find the first position ≥ low?

**Hint:** O(log B), followed by scanning matching keys.

### Exercise 19 — B-tree vs. B+ Tree

An application frequently returns contiguous key ranges and needs ordered scans. Why is a B+ tree usually convenient?

**Hint:** Records live at leaves and leaf links form a sequential scan path.

### Exercise 20 — Building a Validator

Write a validator checking child count = separator count + 1, valid min-right, acyclic leaf links, matching prev/next, and equal leaf depth.

**Hint:** Traverse the tree to collect leaves in order, then walk the leaf chain from first_leaf and compare the two lists by identity.

## 23. Checklist and Summary

Before implementing or debugging a B+ tree, check:

1. **Tree type:** B-tree or B+ tree? Where do records reside?
2. **Separator convention:** min-right or max-left?
3. **Equality condition:** do keys equal to a separator go left or right?
4. **Child count:** does it equal separator count + 1?
5. **Leaf split:** is the separator copied up while still remaining in the leaf?
6. **Internal split:** is the middle separator promoted and removed from the two new nodes?
7. **Root split:** does the root pointer point to the new root?
8. **Leaf links:** do next/prev match at the start, middle, and end?
9. **Range scan:** does it locate once and scan across subsequent leaves?
10. **Separator update:** when a subtree min/max changes, is the boundary updated?
11. **Borrow/merge:** does it update both tree structure and leaf chain?
12. **Duplicates:** what rule handles duplicate keys?
13. **Validation:** does the leaf chain match inorder traversal order?
14. **Complexity:** are lookup, page-read, and record-emission costs separated?
15. **Storage:** do multi-page updates have appropriate transactions/recovery?

### Key Points to Remember

- **Separators** divide key domains to route down to the right subtree.
- With **min-right**, a separator is the min of the right child; keys equal to separator go right.
- When **splitting a B+ tree leaf**, the first key of the right leaf is copied up to parent yet stays in the leaf as a data key.
- When **splitting an internal node**, the middle separator is promoted to parent and removed from the two new internal nodes.
- **B-trees** typically move-up the median; do not confuse with B+ tree leaf copy-up.
- **Leaf links** connect leaves in order, enabling range scans after one initial leaf lookup.
- Split/merge must update separators, child pointers, and next/prev synchronously.
- Duplicate keys require an explicit contract; min-right is simplest with unique keys or composite keys.

**Conclusion:** Separator keys dictate routing paths in multiway trees; copy-up preserves records at leaves while adding routing copies in parents; leaf links allow continuous scanning across leaf pages. Together, these three mechanisms give B+ trees their practical advantage in storage indexes: point lookups traverse few levels, and range queries locate the starting position once and scan in order. Keeping the structure valid requires consistent separator conventions, child-count relations, split/merge updates, and leaf-link chains.
