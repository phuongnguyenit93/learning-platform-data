# Key Lookup and the Comparison-Driven Decision Path

A **Binary Search Tree (BST)** stores keys according to an ordering rule: for each node, every key in its left subtree is smaller than the node's key, and every key in its right subtree is greater. When searching for a key, we compare it against the current node's key and **follow only one branch**. Each comparison eliminates the entire subtree on the side that cannot contain the key.

The path from the root to the found node — or to the empty slot where the key could be inserted — is the **decision path** (*search path*). This path explains why a BST can look up keys quickly when the tree is shallow, and why a tree skewed into a chain can become as slow as a linked list.

This lesson belongs to the **Binary Search Trees** chapter of the data structures module. We focus on the ordering invariant, how comparisons choose branches, successful and failed lookups, insertion positions, and cost in terms of tree height.

## Learning Objectives

After this lesson, you can:

- State the BST ordering invariant accurately and explain that it applies to entire subtrees.
- Trace a search path using **left/right** decisions after each comparison.
- Implement iterative lookup, record the decision path, and identify the insertion position when a key is not found.
- Distinguish node count from tree height, and derive O(h), O(log n), or O(n) time complexity.
- Explain the impact of insertion order, sorted input, and duplicate-key handling policies.
- Compare BSTs with binary search on sorted arrays and hash table lookups.
- Recognize the limitations of plain BSTs and when self-balancing trees are needed.

## 1. The Ordering Invariant of a Binary Search Tree

A BST with distinct keys satisfies at every node u:

- Every key in the **entire left subtree** of u is smaller than the key at u.
- Every key in the **entire right subtree** of u is greater than the key at u.
- Both left and right subtrees must also be BSTs under the same rule.

In compact notation:

\[
\forall x\in left(u): key(x)<key(u)
\]
\[
\forall y\in right(u): key(y)>key(u).
\]

This condition applies to **all descendants**, not only the two direct children.

Valid example:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

- For node 50, all keys on the left are 20, 30, 40; all are smaller than 50.
- All keys on the right are 60, 65, 70, 80; all are greater than 50.
- For node 70, keys 60 and 65 in its left subtree are both smaller than 70; 80 in its right subtree is greater than 70.
- For node 60, key 65 is in its right subtree and is greater than 60.

It is **not sufficient** to check only the relationship between a node and its two direct children while ignoring ancestor constraints. For example, placing node 45 in the right subtree of 50 is invalid, even though 45 may be larger than a direct parent like 40 (if 40 were there).

### A Binary Tree Is Not Necessarily a BST

A tree in which each node has at most two children is merely a **binary tree**. It is a BST only when all of the ordering relationships above are preserved.

~~~text
Binary tree, but not a BST:

        50
       /
      30
        \
         60   <- 60 is in the left subtree of 50: violation.
~~~

This tree has a valid binary structure, but it violates the BST invariant because 60 is greater than 50 yet resides in the left subtree of 50.

## 2. Which Branch Does a Comparison Choose?

Suppose we are at a node with key x and want to find k:

1. If k is equivalent to x under the ordering rule, we found it.
2. If k < x, every key in the right subtree is greater than x, so it cannot contain k. We go **left**.
3. If k > x, every key in the left subtree is smaller than x, so it cannot contain k. We go **right**.

~~~mermaid
flowchart TD
    S["Start at root"] --> E{"k equivalent to node.key?"}
    E -->|"Yes"| F["Found"]
    E -->|"No"| L{"k < node.key?"}
    L -->|"Yes"| LL["Go left"]
    L -->|"No"| RR["Go right"]
    LL --> N{"Left child exists?"}
    RR --> M{"Right child exists?"}
    N -->|"Yes"| S
    M -->|"Yes"| S
    N -->|"No"| X["Not found: empty left slot"]
    M -->|"No"| Y["Not found: empty right slot"]
~~~

Each comparison decides **a single branch**. This is the core advantage of a BST: there is no need to traverse both subtrees as when searching for a value in an arbitrary binary tree.

### A Path Is a Sequence of Decisions

We can record:

- **L** when going left.
- **R** when going right.

For instance, the path **RLR** means starting from the root, going right, then left, then right. This sequence describes the relative position of a node in the tree, as long as the structure does not change.

A path can end in two ways:

- **Success:** encountering a node whose key is equivalent to the target key.
- **Failure:** the chosen branch points to None. That empty slot is where the key can be inserted while preserving the BST invariant.

## 3. Tracing a Concrete Search

Using the example BST:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

Search for key **65**:

| Step | Node key | Comparison | Decision | Next node |
|---:|---:|---|---|---:|
| 1 | 50 | 65 > 50 | R | 70 |
| 2 | 70 | 65 < 70 | L | 60 |
| 3 | 60 | 65 > 60 | R | 65 |
| 4 | 65 | 65 equivalent to 65 | Stop | Found |

The path is:

\[
50 \xrightarrow{R}70\xrightarrow{L}60\xrightarrow{R}65.
\]

Search for key **62**:

| Step | Node key | Comparison | Decision | Next node |
|---:|---:|---|---|---|
| 1 | 50 | 62 > 50 | R | 70 |
| 2 | 70 | 62 < 70 | L | 60 |
| 3 | 60 | 62 > 60 | R | 65 |
| 4 | 65 | 62 < 65 | L | None |

The decision path is **RLRL** and the result is **not found**. Node 65 is the last parent; its left child is empty. If we insert 62, we place it at that exact position.

**There is no need to backtrack and check skipped branches.** The ordering invariant already proves that those branches cannot contain the target key.

## 4. Iterative Lookup in Python

We use nodes with an integer key and two references, `left` and `right`. The example chooses the policy **each key appears at most once**; inserting an existing key will not create a new node.

~~~python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(eq=False)
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None


def search(root: Node | None, key: int) -> Node | None:
    current = root

    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right

    return None


root = Node(
    50,
    left=Node(30, Node(20), Node(40)),
    right=Node(70, Node(60, None, Node(65)), Node(80)),
)

assert search(root, 65) is not None
assert search(root, 65).key == 65
assert search(root, 62) is None
assert search(root, 20).key == 20
assert search(root, 99) is None
~~~

The loop maintains only a single reference, `current`. At each step, it checks the current node and replaces `current` with a single child. When `current` is None, the path has reached an empty slot and no more keys need to be examined.

### Recording the Path

In practice, recording the path helps explain results, render UI visualizations, or find the parent of an insertion slot:

~~~python
def search_with_path(
    root: Node | None,
    key: int,
) -> tuple[Node | None, str]:
    current = root
    path: list[str] = []

    while current is not None:
        if key == current.key:
            return current, "".join(path)

        if key < current.key:
            path.append("L")
            current = current.left
        else:
            path.append("R")
            current = current.right

    return None, "".join(path)


found, path = search_with_path(root, 65)
assert found is not None and found.key == 65
assert path == "RLR"

missing, missing_path = search_with_path(root, 62)
assert missing is None
assert missing_path == "RLRL"
~~~

The function returns:

- The found node and path on success.
- None and the traversed path on failure.

In the example, `search_with_path(root, 62)` returns `(None, "RLRL")`. A failed path does not only tell us the key does not exist; it also tells us the **final empty branch** that an insertion would use.

## 5. Why Does a Failed Search Reveal the Insertion Position?

A BST maintains keys according to the ordering invariant. If searching for key k terminates at `parent.left is None`, it means:

- k < parent.key.
- Every node in the current left subtree was either already ruled out along the search path or does not exist.
- Placing k in the empty left link preserves ordering with respect to `parent` and all ancestors.

Similarly, if it terminates at `parent.right is None`, then k > parent.key and we insert into the right link.

~~~text
Search 62:

        50
          \
           70
          /
         60
           \
            65
           /
          None  <- insertion position for 62
~~~

### Iterative `insert` Implementation

~~~python
def insert(root: Node | None, key: int) -> tuple[Node, bool]:
    """Return (new root, inserted).

    Duplicate keys do not create a second node.
    """
    if root is None:
        return Node(key), True

    current = root

    while True:
        if key == current.key:
            return root, False

        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, True
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root, True
            current = current.right


root, inserted = insert(root, 62)
assert inserted
assert search(root, 62) is not None

root, inserted_again = insert(root, 62)
assert not inserted_again
~~~

The key point is that **`insert` follows the exact same search path**. It does not need to locate the position by traversing the entire tree, nor does it need to shift elements as when inserting into the middle of a sorted array. When the key already exists, the example returns `False` to reflect the no-duplicates policy.

### If Associated Values Need to Be Stored

A BST-based map can store `(key, value)` in each node. When the key is found, we update `value`; when not found, we create a new node. The key remains the field that determines ordering; the associated value must not be used to choose branches.

## 6. Global Invariant and the Limits of Local Comparisons

A common mistake is checking only the relationship between a node and its two direct children. For example:

~~~text
        50
       /
      30
        \
         60
~~~

At node 30, 60 is the right child, so 60 > 30. However, 30 is in the left subtree of 50, so **every descendant of 30 must be smaller than 50**. Node 60 violates the global invariant.

A general way to verify this is to pass down **bound intervals** from ancestors:

- The left subtree of 50 receives upper bound 50.
- The right subtree of 50 receives lower bound 50.
- When going left from node x, the new upper bound is x.
- When going right from node x, the new lower bound is x.

With distinct keys and a strict invariant, each node must lie in the appropriate open interval `(low, high)`.

~~~python
def is_valid_bst(
    node: Node | None,
    low: int | None = None,
    high: int | None = None,
) -> bool:
    if node is None:
        return True

    if low is not None and node.key <= low:
        return False
    if high is not None and node.key >= high:
        return False

    return (
        is_valid_bst(node.left, low, node.key)
        and is_valid_bst(node.right, node.key, high)
    )


assert is_valid_bst(root)

invalid = Node(50, left=Node(30, right=Node(60)))
assert not is_valid_bst(invalid)
~~~

The check above uses recursion, taking O(n) time and O(h) stack space. It is an example of a **global** check, unlike `search` which only follows a single O(h) path.

For general keys that may include valid boundary values, use `None` to represent unbounded rather than picking an artificial minimum/maximum number. In real systems, you must also define how to handle `NaN` or data types that do not form a total order.

## 7. Key Comparison: What Makes a Path Meaningful

A BST requires a consistent comparison rule. For integers, `<` and `>` are straightforward. For objects, we need a **strict and consistent ordering**:

- If a < b, it cannot simultaneously hold that b < a.
- If a < b and b < c, it must hold that a < c.
- Two keys are considered order-equivalent when neither is smaller than the other.

The sample code checks `==` first and then `<`. For user-defined types, ensure `==` is consistent with the ordering. A more general approach is a comparator function returning negative, 0, or positive:

~~~python
def compare(a: int, b: int) -> int:
    if a < b:
        return -1
    if b < a:
        return 1
    return 0
~~~

If the comparator says two keys are equivalent, the BST may treat them as **the same logical key**. If the ordering is inconsistent, the search path can take the wrong branch and miss an existing node.

### Duplicate Keys: A Policy Must Be Chosen

This lesson uses a **unique-key BST**: each key appears at most once. Inserting a duplicate key does not create a new node.

Other systems may choose:

1. **Count occurrences** using a `count` field in the node.
2. **Store a list of values** for the same key.
3. Route duplicates to one side, e.g., always to the right — but that rule must be maintained consistently across `insert`, `search`, `delete`, and `validate`.
4. Use a composite key `(key, unique_id)` to create a distinct ordering.

No duplicate-key policy is automatically right for every application. If you use an "equal goes right" rule while your BST validator requires every key in the right subtree to be strictly greater, the two contracts will contradict each other.

## 8. Complexity Depends on Tree Height

Let n be the number of nodes in the tree and h be the height measured as the **number of edges** on the longest path from the root to a leaf.

A lookup visits at most h+1 nodes (including both the root and the final node), therefore:

\[
T_{\text{search}}(n)=O(h+1).
\]

Under the edge-counting height convention, a single-node tree has h=0, yet `search` still visits one node. Writing O(h+1) thus avoids confusion in the single-node case.

### Balanced Trees

If the tree is balanced so that height is O(log n), the search path takes:

\[
T_{\text{search}}=O(\log n).
\]

Example of a nearly balanced tree:

~~~text
          50
        /    \
      30      70
     / \     / \
   20  40   60  80
~~~

Each decision eliminates a large subtree, so the number of steps grows with the number of levels.

### Skewed Trees

If sorted data is inserted into a non-self-balancing BST in the order 10, 20, 30, 40, 50:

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

The tree has h=n-1. Finding 50 visits n nodes; searching for a key larger than all keys also traverses the entire chain down to the last empty link. The cost is **O(n)**.

| Tree state | Height | Path-based search / insert |
|---|---:|---:|
| Balanced | O(log n) | O(log n) |
| Skewed chain | O(n) | O(n) |
| General | h | O(h+1) |

**Plain BSTs do not guarantee balance on their own.** If an application requires a worst-case O(log n) bound, a self-balancing structure like an AVL or Red–Black Tree, or another structure with appropriate guarantees, is needed.

## 9. Insertion Order Shapes the Tree

For an unbalanced BST, the same set of keys can produce different shapes depending on insertion order.

Key set {20, 10, 30, 5, 15, 25, 35}:

- Inserting 20, 10, 30, 5, 15, 25, 35 produces a balanced tree.
- Inserting 5, 10, 15, 20, 25, 30, 35 produces a right-skewed chain.
- Inserting in descending order produces a left-skewed chain.

~~~text
Nearly balanced order:         Ascending order:

        20                         5
       /  \                         \
     10    30                       10
    / \   / \                        \
   5  15 25 35                       15
                                       \
                                        20
                                          \
                                           ...
~~~

If the insertion order is a random permutation of distinct keys, the **expected** height and search path length are typically O(log n) in the random BST model. However, that is not a worst-case guarantee; real data may arrive in a structured order or be chosen adversarially.

Shuffling insertion order can reduce risk in some applications, but it is no substitute for a self-balancing tree when worst-case guarantees are needed.

## 10. Successful vs. Failed Searches

A successful lookup stops when the key is found. A failed lookup stops when the chosen branch has no node.

For example, searching for 62 ends at the empty left link of 65. That position can be used for insertion without re-searching from the root.

| Case | Stopping point | Information obtained |
|---|---|---|
| Success | Node with equivalent key | The node and the path to it. |
| Failure on empty tree | Root is None | The key becomes the root if inserted. |
| Failure at empty left child | `parent.left is None` | Key is smaller than parent; insertion slot is on the left. |
| Failure at empty right child | `parent.right is None` | Key is greater than parent; insertion slot is on the right. |

In a unique-key BST, if the key already exists, `insert` may update the value or report no insertion depending on the API. If the key does not exist, **the failed path uniquely determines the new leaf position**.

### A Single Search Can Return Both Parent and Side

~~~python
def find_insert_position(
    root: Node | None,
    key: int,
) -> tuple[Node | None, str | None, Node | None]:
    """Return (parent, side, found).

    side is 'L' or 'R' when key is absent and root is not None.
    If tree is empty: (None, None, None).
    If key exists: (parent of found node, None, found).
    """
    parent = None
    current = root
    side = None

    while current is not None:
        if key == current.key:
            return parent, None, current

        parent = current
        if key < current.key:
            side = "L"
            current = current.left
        else:
            side = "R"
            current = current.right

    return parent, side, None


position_root = Node(
    50,
    left=Node(30, Node(20), Node(40)),
    right=Node(70, Node(60, None, Node(65)), Node(80)),
)

parent, side, found = find_insert_position(position_root, 62)
assert found is None
assert parent is not None and parent.key == 65
assert side == "L"

parent, side, found = find_insert_position(position_root, 65)
assert found is not None and found.key == 65
assert side is None
~~~

This function does not create the node itself. It returns the **logical position** for an insert API to use. If the structure changes between lookup and insertion in a multithreaded environment, that position may become stale; synchronization is needed, or finding and attaching the node must be combined under the same critical section.

## 11. Recursive Search vs. Iterative Search

A concise recursive version:

~~~python
def search_recursive(root: Node | None, key: int) -> Node | None:
    if root is None or root.key == key:
        return root

    if key < root.key:
        return search_recursive(root.left, key)

    return search_recursive(root.right, key)


assert search_recursive(root, 65).key == 65
assert search_recursive(root, 99) is None
~~~

Both recursive and iterative search traverse the exact same path, so time complexity is O(h+1).

| Implementation | Time | Auxiliary space | Trade-offs |
|---|---:|---:|---|
| Iterative | O(h+1) | O(1) | No call stack used; easy to record parent/path. |
| Recursive | O(h+1) | O(h+1) | Short code; very deep skewed trees may exceed recursion limit. |

If you need to search trees that could be hundreds of thousands of nodes deep, the iterative version is usually safer in Python. With AVL or Red–Black Trees, height is bounded by O(log n), so recursion depth is substantially smaller, though the runtime environment and API still need to be considered.

## 12. BST vs. Binary Search on an Array and Hash Tables

All three structures support lookup, but their paths and guarantees differ:

| Structure | Decision mechanism | Typical lookup | Worst case | Order support |
|---|---|---:|---:|---|
| **Plain BST** | Compare with current node, pick left/right | O(h), O(log n) if balanced | O(n) when skewed | Yes, inorder yields ascending keys |
| **Sorted array** | Compare with middle element, halve interval | O(log n) | O(log n) for search | Yes, O(1) index access |
| **Hash table** | Hash then resolve collisions | Expected O(1) under assumptions | Can be O(n) depending on collisions | No key order guaranteed |

A sorted array searches fast, but middle insertions/deletions typically take O(n) due to shifting elements. A BST allows path-based insertion/deletion without shifting an array, though a plain BST can skew. A hash table suits key lookups when order is unnecessary, but does not naturally support range queries or ascending key traversal like a BST.

If a workload requires **key lookup, predecessor/successor, range queries, min/max, and ordered traversal**, a balanced search tree is often worth considering. If only key-value mapping without ordering is needed, a hash table is usually the direct choice.

## 13. Limits When Keys Mutate and Under Concurrency

### Do Not Mutate a Key After Placing It in the Tree

A node's position depends on its key and all ancestor constraints. Modifying `node.key` in place can leave the node in the wrong subtree and break the BST invariant.

For example, node 40 is in the left subtree of 50. If you change its key to 60 without removing and reinserting it, 60 remains in the left subtree of 50 — invalid.

Safe procedure:

1. Delete the node from the BST via the API.
2. Change the key or create a new node.
3. Reinsert using the new key.

### Comparisons Must Be Stable

If a comparator changes its output while keys are stored, the same key may take a different branch on a subsequent lookup. A BST cannot guarantee accurate lookup if the **ordering relation is unstable**.

### Concurrency

A searching thread may read left/right pointers while another thread is modifying links. Without proper locks or synchronization mechanisms, a reading thread may observe the structure in an intermediate state. Use locks, concurrent tree APIs, or snapshot mechanisms as required by the system contract; merely because `search` does not mutate data does not mean it is automatically safe when another thread is mutating.

## 14. Common Mistakes

1. **Checking only direct children:** misses ancestor constraints and accepts invalid trees.
2. **Traversing both branches during search:** a BST only needs to pick one branch per comparison; visiting both is just a full tree traversal, losing the benefit.
3. **Swapping left and right:** for `key < node.key`, you must go left.
4. **Stopping at a leaf without checking the branch to follow:** if the key is smaller than the leaf, the insertion slot may be `left`; if greater, `right`.
5. **Not defining duplicate-key semantics:** `insert` and `validate` may apply conflicting rules.
6. **Using equality incompatible with the comparator:** keys treated as equal may cause `search` to follow a different branch.
7. **Assuming a BST is always O(log n):** plain BSTs do not self-balance.
8. **Ignoring insertion order:** ascending/descending inputs can create skewed trees.
9. **Confusing height with node count:** height counts edges in this lesson; a path of n nodes has h=n-1.
10. **Writing O(h) and forgetting the single-node tree:** O(h+1) is clearer when leaf height is 0.
11. **Using unsafe sentinel values for bounds:** use `None` or an Option type when checking intervals.
12. **Mutating keys in place:** the old position may violate the invariant.
13. **Failing to track parent or direction when needed for insert:** can force an unnecessary re-traversal.
14. **Using recursion on extremely deep trees:** can hit `RecursionError`; use iteration.
15. **Thinking a failed search is useless:** it identifies the empty slot for insertion.
16. **Not synchronizing link updates:** `search` may observe a partially modified structure.

## 15. Self-Check Exercises

Use the following BST for questions 1–6:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

**Question 1.** Search for key 65. Record each visited node, comparison, and L/R path.

**Question 2.** Search for key 62. Where does the path end? If 62 is inserted, does it become the left or right child of which node?

**Question 3.** Search for keys 20 and 99. Which path is shorter? Why can't we conclude that smaller keys are always found faster?

**Question 4.** How many nodes does the tree have and what is its height in edges? At most how many nodes can the longest search path visit?

**Question 5.** Why could node 60 validly reside in the right subtree of 30 in a different BST, yet cannot reside in the left subtree of 50 in this tree?

**Question 6.** If node 40's key is changed in place to 55, which invariant is broken? State the correct way to update it.

**Question 7.** Write the formula or describe the algorithm that determines the search branch when the key is smaller than, greater than, or equivalent to the current node's key.

**Question 8.** A BST is built by inserting 10, 20, 30, 40, 50 sequentially. What is the tree's shape and how many comparisons does searching for 50 take?

**Question 9.** Distinguish a binary tree from a BST. Is a tree with at most two children per node automatically a BST?

**Question 10.** Why can a failed search in a BST pinpoint the exact insertion position without re-traversing the tree?

**Question 11.** A custom key type has a < b and b < c, yet the comparator returns c < a. Is the search path still reliable? Which ordering property is violated?

**Question 12.** Compare the auxiliary space of iterative search vs. recursive search on a tree of height h.

**Question 13.** When is a hash table more suitable than a BST, and when is a balanced BST more suitable than a hash table?

### Answer Hints

1. Visit 50 (65>50, R), 70 (65<70, L), 60 (65>60, R), 65 (equal, stop). Path **RLR**.
2. Visit 50→70→60→65; at 65, 62<65 so go left and hit None. Insert as **left child of 65**, failed path **RLRL**.
3. 20 takes **LL**; 99 takes **RR** and ends at the empty right child of 80. In this tree 20 is faster than 99 in number of steps, though path length depends on the specific shape and position, not solely on whether the key is larger or smaller.
4. **8 nodes**, height **3 edges** (path 50→70→60→65). The longest path visits at most **h+1=4 nodes** in the current tree.
5. Node 60 in the right subtree of 30 is valid only if it still satisfies all ancestor bounds. Since 30 is in the left subtree of 50, 60>50 cannot appear anywhere in that subtree.
6. 55 lies in the left subtree of 50 while being greater than 50, breaking the global invariant. Delete node 40 via the API, then reinsert key 55 at its new position.
7. If equivalent, found; if key is smaller, go left; if larger, go right; if the chosen link is None, fail or treat as the insertion position.
8. It forms a right-skewed chain: 10→20→30→40→50. Finding 50 takes **5 comparisons**.
9. A binary tree only limits nodes to at most two children. A BST additionally requires all keys in the left subtree to be smaller and all keys in the right subtree to be larger under a global invariant; not every binary tree is a BST.
10. Each comparison eliminates one side; the search path leads straight to the empty link where the key must be placed to maintain order.
11. Unreliable. **Transitivity** of the ordering is violated; this can lead to contradictory branch decisions and missed keys.
12. Iterative search uses **O(1)** auxiliary space; recursive search uses **O(h+1)** for the call stack.
13. A hash table suits unordered key lookups with expected O(1) under hash/load assumptions. A balanced BST suits scenarios needing ordering, predecessor/successor, range queries, and worst-case O(log n) bounds.

## Summary

In a BST, **each comparison decides one branch**: smaller keys go left, larger keys go right, and equivalent keys are matched according to the chosen key policy. The path from the root to the node or to an empty link is the **search path**; on failure, the final empty slot is also the exact position where the key can be inserted without searching again.

The invariant must hold across **entire subtrees**, not only direct children: every key on the left is smaller than the current node, and every key on the right is larger. For a tree of height h in edges, lookup and insertion follow **O(h+1)** nodes; balanced trees yield O(log n), whereas plain BSTs can skew and take O(n).

Choose a BST when you need to preserve ordering and support ordered queries; if worst-case O(log n) guarantees are required, use a self-balancing tree. In every implementation, keep the comparator and duplicate-key policy consistent, and never mutate a key in place while it resides in the tree.
