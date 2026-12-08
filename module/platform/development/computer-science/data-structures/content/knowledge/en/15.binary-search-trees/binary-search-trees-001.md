# BST Invariant Across the Entire Left and Right Subtrees

A binary tree can have root node 40, left child 20, and right child 60. However, only checking that the two direct children are smaller/larger than the root is **not enough** to conclude that it is a *binary search tree (BST)*. A node with key 50 could still be placed deep in the left subtree of 40, even though it is greater than 40. A BST requires that **every key in the entire left subtree be smaller than the node's key**, and **every key in the entire right subtree be greater than the node's key** under the same comparison rule.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity**. The focus here is understanding and preserving the BST invariant at **every level of the tree**, not only on direct edges; knowing why that invariant enables single-branch search, how to verify it using min/max bounds, and how to insert/delete without breaking the order.

## 1. A BST Is a Binary Tree with a Global Ordering Invariant

A BST is a binary tree in which each node has a key and satisfies an ordering rule. Under the **unique-key** convention, a standard comparator, and a node with key k:

- Every key in the **entire left subtree** is smaller than k.
- Every key in the **entire right subtree** is greater than k.
- The left subtree and right subtree, if non-empty, must also satisfy the BST invariant themselves.

Written in notation:

\[
\forall x\in leftSubtree(v): key(x)<key(v),
\]
\[
\forall y\in rightSubtree(v): key(y)>key(v).
\]

This is a constraint on **all descendants** in each subtree, not just the two direct children.

Example of a valid BST:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
~~~

For node 40, the entire set of keys on the left is {10, 20, 30}, all smaller than 40; on the right is {50, 60, 70}, all greater than 40. Similarly, for node 20, the left subtree {10} is smaller than 20 and the right subtree {30} is greater than 20.

### 1.1. Counterexample: Direct Children Are Valid, but the Tree Is Still Invalid

Consider the structure:

~~~text
              40
             /  \
           20    60
             \
              50
~~~

At root 40:

- Direct left child 20 is smaller than 40.
- Direct right child 60 is greater than 40.

If we only check these two relationships, we might mistakenly conclude that the tree is valid. However, 50 lies in the **entire left subtree of 40**, while 50 is greater than 40. The global invariant is violated.

Another example:

~~~text
              40
             /  \
           20    60
          /
        10
          \
           35
~~~

Node 35 is the right child of 10, so it is greater than 10; it is also smaller than 40, so it can still belong to the left subtree of 40. This example is **valid**. It shows that global checking does not mean every node in the left subtree must be smaller than its nearest direct parent in every direction; the condition must be evaluated against **all constraining ancestors**.

Conversely, placing 45 as a descendant of 10 in the left subtree of 40 is invalid, even though 45 may be greater than its direct parent 10. Each node is simultaneously subject to multiple bounds from its ancestors.

### 1.2. Constraints Propagated from Ancestors to Descendants

When descending from the root:

- Going left at node k sets the **upper bound** of the new branch to be less than k.
- Going right at node k sets the **lower bound** of the new branch to be greater than k.
- Bounds from earlier ancestors remain in effect as we go deeper.

For example, at root 40 we go left, so every node in that branch must be smaller than 40. Then at 20 we go right, so the new node must be greater than 20 **and at the same time** smaller than 40. Therefore, that position has the valid range:

\[
20 < key < 40.
\]

Node 30 is valid; node 50 is invalid.

## 2. Min/Max Bounds: How to Describe the Invariant Precisely

An easy-to-understand way to check the invariant is to pass down a **lower bound** and an **upper bound** to each subtree:

- The lower bound states what the key must be greater than (or greater than or equal to, depending on the duplicate policy).
- The upper bound states what the key must be smaller than (or smaller than or equal to).
- At each left/right turn, update one bound while keeping the other bound unchanged.

With unique keys and strict comparison:

~~~text
validate(node, lower, upper):
    if node is empty:
        return true

    if lower exists and node.key <= lower:
        return false

    if upper exists and node.key >= upper:
        return false

    return validate(node.left, lower, node.key)
       and validate(node.right, node.key, upper)
~~~

The root starts unbounded:

\[
validate(root,-\infty,+\infty).
\]

Example:

~~~text
Root 40:      (-∞, +∞)
Go left 20:   (-∞, 40)
Go right 30:  (20, 40)
Go right 35:  (30, 40)
~~~

Each step narrows the valid interval. Any node that violates a bound from any ancestor is detected.

### 2.1. Why Is Comparing Only with the Direct Parent Wrong?

An incorrect check often looks like this:

~~~python
def bad_validate(node):
    if node is None:
        return True

    if node.left is not None and node.left.key >= node.key:
        return False
    if node.right is not None and node.right.key <= node.key:
        return False

    return bad_validate(node.left) and bad_validate(node.right)
~~~

This function only checks individual parent–child edges. It will accept a node 50 deep inside the left subtree of 40 if 50's direct parent is 20. Meanwhile, a BST requires 50 to be smaller than **both 20 along that branch and 40 from the ancestor**; in fact, 50 violates the upper bound 40.

Takeaway: **local correctness does not guarantee global correctness**. The BST invariant is a recursive condition that carries bounds from ancestors.

### 2.2. Checking via Inorder Traversal

Another approach is to perform an inorder traversal (left → node → right) and check whether the sequence of keys is **strictly increasing**, if using a unique-key policy.

~~~python
def is_bst_inorder(root):
    previous = None
    has_previous = False

    def visit(node):
        nonlocal previous, has_previous

        if node is None:
            return True

        if not visit(node.left):
            return False

        if has_previous and not (previous < node.key):
            return False

        previous = node.key
        has_previous = True

        return visit(node.right)

    return visit(root)
~~~

A valid BST has a strictly increasing inorder sequence. Conversely, if the inorder sequence is strictly increasing, the structure satisfies the BST ordering with distinct keys and a consistent comparator.

This approach visits at most n nodes, taking **O(n)** time and **O(h)** call stack space. Passing min/max bounds is also **O(n)**, but can stop immediately upon encountering an invalid node. Both approaches are useful for a validator; passing bounds directly expresses the ancestor constraints.

## 3. Comparator and Duplicate-Key Rules

The BST invariant does not depend solely on the less-than operator. It depends on a **comparison rule applied consistently** across all operations.

### 3.1. Ordering Must Be Consistent

For integer keys, numeric order can be used. For strings, we need to know whether we are using lexicographical order, case-insensitive order, or a custom collation. For objects, the comparator must specify how fields are compared.

A comparator suitable for a BST needs a consistent ordering (typically a **strict weak ordering** in C++ or a total order matching the API). If the comparator changes results over time or is inconsistent, the search path may miss stored keys.

For example, if insertion compares strings case-sensitively while lookup compares case-insensitively, the two operations can follow different branches.

### 3.2. Duplicate Keys Have No Universal Default Policy

Common choices:

1. **Disallow duplicate keys:** if the key already exists, update the value or reject the insertion.
2. **Group multiple values at one node:** the key appears only once, and the value is a list of duplicate records.
3. **Use a composite key:** for example, (score, submissionId), so equal scores still have a distinct order.
4. **Route equal keys consistently to one side:** this must be clearly defined so that find/insert/delete all follow the same rule; tree balancing and duplicate handling require care.

In the Python implementation of this lesson, we choose the **one node per key** policy. Inserting an existing key updates its value; the validator requires strictly increasing order.

### 3.3. Inclusive and Exclusive Bounds

If duplicate keys are used and equality is allowed on one side, the validator must distinguish:

- Strict lower bound: key > lower.
- Inclusive lower bound: key >= lower.
- Strict upper bound: key < upper.
- Inclusive upper bound: key <= upper.

You cannot arbitrarily flip a single comparison sign. For example, if the convention is that equal keys always go in the right subtree, then the right subtree has an **inclusive** lower bound from the parent node, while the entire subtree must still obey bounds from ancestors. With many duplicate keys, it is often clearer and easier to test if they are stored in a bucket/list at a single key node or if a composite key with a tie-breaker is created.

## 4. Why Does a BST Support Search?

Suppose the tree is valid and we need to search for key q at a node with key k:

- If q = k: found.
- If q < k: by the invariant, every key in the right subtree is greater than k, so it cannot contain q; we only need to search the left subtree.
- If q > k: every key in the left subtree is smaller than k, so we only need to search the right subtree.

~~~text
search(node, q):
    while node != null:
        if q == node.key:
            return node
        if q < node.key:
            node = node.left
        else:
            node = node.right
    return NOT_FOUND
~~~

Each comparison eliminates an entire subtree. This is the **core reason** a BST can search quickly when the tree is shallow enough.

### 4.1. Example: Searching for Key 50

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70

Search 50:
50 > 40  → go right
50 < 60  → go left
50 = 50  → found
~~~

We only visit 3 nodes instead of traversing all 7 nodes.

### 4.2. Searching for a Non-Existent Key

Search for 55:

~~~text
55 > 40 → right to 60
55 < 60 → left to 50
55 > 50 → right, but the right branch is empty
→ NOT_FOUND
~~~

If the tree is valid, reaching an empty link tells us the key does not exist. There is no need to inspect the eliminated branches.

## 5. Inserting a New Key Without Breaking the Invariant

Inserting a new key starts just like searching. We follow the same comparison rule until we hit an empty link. The new node is attached at that exact position.

~~~text
insert(node, key, value):
    if node is empty:
        return Node(key, value)

    if key < node.key:
        node.left = insert(node.left, key, value)
    else if key > node.key:
        node.right = insert(node.right, key, value)
    else:
        node.value = value       # duplicate-key update policy

    return node
~~~

Because the insertion position is determined by the bounds imposed along the path, the new node lies within the valid range of all ancestors. Other subtrees remain unchanged, so the invariant is preserved.

### 5.1. Example: Inserting 25

Start with the BST:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
~~~

Path to find the position:

1. 25 < 40: go left.
2. 25 > 20: go right.
3. 25 < 30: go left, empty position.

After insertion:

~~~text
                  40
                /    \
              20      60
             /  \    /  \
           10   30  50   70
               /
              25
~~~

Node 25 satisfies 20 < 25 < 30 and also 25 < 40. The bounds from ancestors are preserved.

### 5.2. Why Can't a Node Be Attached at an Arbitrary Position?

If we attach 55 into the left subtree of 40 just because an empty link was found there, we may create a structure that is no longer a BST. Every empty position has a **valid key interval** determined by the entire path from the root. Proper insertion must follow the comparisons, or verify the equivalent valid interval.

## 6. Deleting a Node and Preserving Global Order

Deletion is harder than search and insertion because subtrees must be reconnected while preserving all ancestor bounds.

### 6.1. Leaf Node: No Children

If the node to delete is a leaf, we simply remove the link from its parent to it. No subtree needs to be moved, so the remaining invariants still hold.

~~~text
Before:             After deleting 10:

      20                    20
     /  \                    \
   10   30                   30
~~~

### 6.2. Node with One Child

If the node has exactly one child, connect the node's parent directly to that sole subtree. Every key in that subtree was already within the valid interval of the deleted node, so replacing the node with its subtree preserves the ancestor bounds.

~~~text
Before:                After deleting 20:

       40                     40
      /                      /
    20                     30
      \
       30
~~~

In the example, 30 is the right subtree of 20 and is also smaller than 40; replacing 20 with 30 remains valid.

### 6.3. Node with Two Children

If the node has two children, we cannot arbitrarily link one child up to replace it. A standard method is to find the **inorder successor**: the smallest node in the right subtree. Then:

1. Save the successor's key/value.
2. Replace the data of the node to delete with the successor's data (or move the successor node itself depending on how nodes are managed).
3. Delete the successor from its old position. The successor has no left child; it may have no children or one right child.
4. Reconnect the successor's right subtree, if any.

Why is this valid? The successor is the **smallest key in the entire right subtree**, so it is greater than every key in the deleted node's left subtree and smaller than the remaining keys in the right subtree. After replacement, the ordering boundaries remain correct.

Alternatively, the **inorder predecessor** (the largest key in the left subtree) can be used by a symmetric argument.

## 7. Python Implementation: Unique-Key BST

The example below implements the basic operations with integer keys. The duplicate-key policy is **update value**. The tree is not self-balancing, so complexity depends on height h.

~~~python
class Node:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    def find(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return (True, node.value)
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return (False, None)

    def put(self, key, value):
        if self.root is None:
            self.root = Node(key, value)
            self.size = 1
            return True

        node = self.root
        while True:
            if key == node.key:
                node.value = value
                return False
            if key < node.key:
                if node.left is None:
                    node.left = Node(key, value)
                    self.size += 1
                    return True
                node = node.left
            else:
                if node.right is None:
                    node.right = Node(key, value)
                    self.size += 1
                    return True
                node = node.right

    def min_node(self, node=None):
        node = self.root if node is None else node
        if node is None:
            return None
        while node.left is not None:
            node = node.left
        return node

    def _delete(self, node, key):
        if node is None:
            return (None, False, None)

        if key < node.key:
            node.left, deleted, old_value = self._delete(node.left, key)
            return (node, deleted, old_value)

        if key > node.key:
            node.right, deleted, old_value = self._delete(node.right, key)
            return (node, deleted, old_value)

        # Found the node to delete.
        old_value = node.value

        if node.left is None:
            return (node.right, True, old_value)

        if node.right is None:
            return (node.left, True, old_value)

        # Two children: take the inorder successor in the right subtree.
        successor = self.min_node(node.right)
        node.key = successor.key
        node.value = successor.value
        node.right, _, _ = self._delete(node.right, successor.key)
        return (node, True, old_value)

    def delete(self, key):
        self.root, deleted, old_value = self._delete(self.root, key)
        if deleted:
            self.size -= 1
        return (deleted, old_value)

    def inorder(self):
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append((node.key, node.value))
            node = node.right

        return result
~~~

### 7.1. Global Bound-Passing Validator

The validator below checks whether each node lies within the valid interval passed down by its ancestors. It assumes unique keys and strict numeric comparison.

~~~python
def validate_bst(root):
    def check(node, lower, upper):
        if node is None:
            return True

        if lower is not None and not (lower < node.key):
            return False
        if upper is not None and not (node.key < upper):
            return False

        return (
            check(node.left, lower, node.key)
            and check(node.right, node.key, upper)
        )

    return check(root, None, None)
~~~

Here `None` is used to indicate "unbounded" because the example restricts keys to integers; if `None` can be a valid key, a dedicated sentinel or explicit bound type should be used. With a custom comparator, the validator must also use the exact same comparator as find/insert/delete.

### 7.2. Testing Operations

~~~python
tree = BST()

for key in [40, 20, 60, 10, 30, 50, 70, 25]:
    assert tree.put(key, str(key)) is True
    assert validate_bst(tree.root)

assert tree.inorder() == [
    (10, "10"), (20, "20"), (25, "25"), (30, "30"),
    (40, "40"), (50, "50"), (60, "60"), (70, "70")
]

assert tree.find(25) == (True, "25")
assert tree.find(99) == (False, None)

# Duplicate key only updates value, does not increase size.
old_size = tree.size
assert tree.put(25, "updated") is False
assert tree.size == old_size
assert tree.find(25) == (True, "updated")

# Delete a leaf node.
assert tree.delete(10) == (True, "10")
assert validate_bst(tree.root)

# Delete a node with one child.
assert tree.delete(30) == (True, "30")
assert validate_bst(tree.root)

# Delete a node with two children.
assert tree.delete(40) == (True, "40")
assert validate_bst(tree.root)

# Deleting a non-existent key does not change size.
old_size = tree.size
assert tree.delete(999) == (False, None)
assert tree.size == old_size
assert validate_bst(tree.root)
~~~

The test snippet runs the validator after each modification to catch bugs that break **ancestor bounds**. Checking inorder also confirms that the key sequence is strictly increasing.

## 8. Proof That the Invariant Is Preserved

We can argue by induction over the sequence of operations.

### 8.1. Base Case

An empty tree is a valid BST because no node violates the invariant. When creating a single root node, the tree has one key and no left/right subtrees; the invariant holds trivially.

### 8.2. Search Does Not Modify the Tree

Find only reads links and keys without modifying nodes. Therefore, if the tree was valid before searching, it remains valid afterward.

### 8.3. Insertion Preserves Path Bounds

Assume before insertion every node satisfies its ancestor bounds. The algorithm starts at the root, and each comparison decides whether to go left or right. The final empty slot lies in the intersection of all bounds along the path. The new key is attached only when it satisfies all comparisons traversed; other nodes are unchanged. Thus, the BST remains valid.

If the key already exists, updating the value without changing keys or links leaves the ordering invariant unchanged.

### 8.4. Deletion Preserves Order

- Deleting a leaf leaves no subtree to reposition.
- Deleting a one-child node replaces the node with its sole subtree; every key in that subtree already lay within the old node's interval, so it still satisfies ancestor bounds.
- Deleting a two-child node using the successor: the successor is the minimum key of the right subtree, so it is greater than every key in the left subtree and smaller than every remaining key in the right subtree. Removing the successor from its old position is the no-left-child case, so reconnecting does not break the order.

Thus, the operations above preserve the BST invariant provided the comparator is stable and the duplicate-key policy is applied consistently.

## 9. Complexity Depends on Height, Not Just Node Count

Let n be the number of nodes and h be the height measured in edges. Find, put, and delete follow a single path from the root down through at most h levels, so:

\[
T(n)=O(h+1).
\]

For a balanced tree, h = O(log n), so the main operations take O(log n). For a tree skewed into a chain, h = n-1, so they take O(n).

| Operation | Plain BST | Balanced BST |
| --- | --- | --- |
| Find | O(h), worst-case O(n) | O(log n) |
| Insert | O(h), worst-case O(n) | O(log n) |
| Delete | O(h), worst-case O(n) | O(log n) |
| Min/max | O(h), worst-case O(n) | O(log n), or O(1) if boundary pointers are cached |
| Inorder traversal | O(n) | O(n) |
| Bound-based validation | O(n) | O(n) |
| Node memory | O(n) | O(n) |
| Validator recursion stack | O(h) | O(log n) |

A basic BST is **not self-balancing**. If data arrives in ascending order, it can skew right; in descending order, it can skew left. AVL and red-black trees add balancing rules to guarantee logarithmic height.

### 9.1. Why Does Height Affect Search?

A BST eliminates only one subtree per comparison. The number of branch eliminations equals the number of levels traversed. If the tree has height 3, a search path visits at most around 4 nodes. If the tree has height 999, the worst-case search path can visit 1000 nodes.

You should never say "a BST always searches in O(log n)" without stating the **balanced-tree assumption**.

## 10. Order Queries Enabled by the BST Invariant

Because the inorder traversal of a BST yields keys in ascending order, we can support order-based queries:

- Min: repeatedly go left.
- Max: repeatedly go right.
- Lower bound: smallest key greater than or equal to q.
- Predecessor: largest key smaller than q.
- Successor: smallest key greater than q.
- Range: start at the lower bound and advance via successor/inorder until exceeding the upper bound.

### 10.1. Path-Based Lower Bound

Maintain a candidate `best`:

~~~text
lower_bound(node, q):
    best = NOT_FOUND

    while node != null:
        if node.key >= q:
            best = node
            node = node.left
        else:
            node = node.right

    return best
~~~

When node.key >= q, the current node could be the answer, but there might still be a smaller key that is >= q in the left subtree. We save `node` as a candidate and go left. When node.key < q, the entire left subtree is smaller than node.key and cannot reach q; we go right.

Time complexity is O(h).

### 10.2. Range Query

For the interval [low, high], we can use lower bound to reach the first key >= low, then continue inorder traversal until key > high. If there are k results, the time is:

\[
O(h+k).
\]

With a balanced BST, that is O(log n + k). If the tree is skewed, h can be O(n).

### 10.3. Inorder Is Not the Only Way, but It Is Easy to Prove

Iterative inorder traversal with an explicit stack:

~~~python
def inorder_keys(root):
    result = []
    stack = []
    node = root

    while stack or node is not None:
        while node is not None:
            stack.append(node)
            node = node.left

        node = stack.pop()
        result.append(node.key)
        node = node.right

    return result
~~~

Each node is pushed onto and popped from the stack once, giving O(n) time and O(h) auxiliary space (maximum stack size matches tree height in this traversal).

## 11. Common Mistakes When Validating a BST

1. **Checking only left child < parent and right child > parent.** Wrong because it ignores bounds from ancestors.
2. **Checking local min/max without propagating bounds downward.** A deep descendant can still violate the root node.
3. **Using different comparators between insert and find.** The same key can be placed and searched along different branches.
4. **Failing to define a duplicate-key policy.** A strictly increasing validator will reject a tree whose insert allows duplicates.
5. **Assuming a BST is balanced merely because it has the ordering invariant.** A BST can be completely skewed.
6. **Using None both as a valid key and as a missing-bound marker.** A dedicated sentinel or explicit bound representation is required.
7. **Deleting a two-child node by replacing it with an arbitrary left child.** This can break bounds between the left and right subtrees.
8. **Forgetting to reconnect the successor's right child after deleting the successor.** This can drop an entire subtree.
9. **Testing only a few sample searches.** An invalid BST may still answer several queries correctly; a global validator must inspect every node.
10. **Using deep recursion on skewed trees.** This can exceed the call stack limit; consider an iterative version or a self-balancing tree.
11. **Mutating a node's key directly while it is inside the tree.** This can break the ordering without updating links.
12. **Confusing a binary tree with a BST.** Having at most two children does not automatically produce key ordering.

## 12. Testing with Counterexamples and Edge Cases

A test suite should include valid trees, trees invalid only at a deep descendant, an empty tree, a single node, duplicate keys, and skewed shapes.

~~~python
# Valid BST
valid = Node(40)
valid.left = Node(20)
valid.right = Node(60)
valid.left.left = Node(10)
valid.left.right = Node(30)
assert validate_bst(valid)

# Direct children are valid, but a descendant violates the root's upper bound.
invalid = Node(40)
invalid.left = Node(20)
invalid.right = Node(60)
invalid.left.right = Node(50)
assert not validate_bst(invalid)

# Left subtree contains a node within the valid interval of multiple ancestors.
valid_deep = Node(40)
valid_deep.left = Node(20)
valid_deep.left.right = Node(35)
valid_deep.left.right.right = Node(37)
assert validate_bst(valid_deep)

# Empty tree and single-node tree.
assert validate_bst(None)
assert validate_bst(Node(5))

# Duplicate keys rejected by strict policy.
duplicate = Node(10)
duplicate.left = Node(10)
assert not validate_bst(duplicate)
~~~

Additional cases worth testing:

| Case | Expectation |
| --- | --- |
| All keys inserted in ascending order | Plain BST skews right, but validator still returns true |
| All keys inserted in descending order | Plain BST skews left, but validator still returns true |
| Duplicate keys | Behavior matches the documented policy |
| Node violating root bound | Validator returns false |
| Node violating deep ancestor bound | Validator returns false |
| Updating value of an existing key | Structure and size remain unchanged |
| Deleting a non-existent key | Structure remains unchanged |
| Deleting nodes with 0, 1, 2 children | Inorder remains strictly increasing |
| Special keys or custom comparator | Every API and validator uses the same rule |

## 13. Practice Exercises and Hints

**Exercise 1.** Consider root 50, left subtree rooted at 30, right child of 30 is 45, and left child of 45 is 42. Is the tree valid?

*Hint:* Yes. All keys in the left subtree of 50 are smaller than 50; 45 > 30 and 42 lies in 30 < 42 < 45.

**Exercise 2.** Root is 50, left subtree rooted at 30, right child of 30 is 60. Why might a naive parent–child check fail to catch the error?

*Hint:* 60 > 30 holds on the parent–child edge, but 60 is in the left subtree of 50 and must be smaller than 50. The validator must pass down the upper bound 50.

**Exercise 3.** Write the valid bounds when descending from root 50, right to 80, then left to 65, then right to 70.

*Hint:* Root is unbounded; at 80 it is (50, +∞); at 65 it is (50,80); at 70 it is (65,80).

**Exercise 4.** Why is strictly increasing inorder an equivalent condition for a BST when keys are unique and the comparator is consistent?

*Hint:* Inorder of a BST always lists the entire left subtree before the node and then the right subtree. Conversely, if the inorder sequence is strictly increasing, every node in the left subtree segment precedes and is smaller than the node; every node in the right subtree segment follows and is greater than the node.

**Exercise 5.** Insert 25 into a BST with root 40, left 20, and right 60; 20 has left 10 and right 30. Where does the new node go? What are the ancestor bounds?

*Hint:* 25 < 40, 25 > 20, 25 < 30; attach as left child of 30, within (20,40) and also <30.

**Exercise 6.** Delete node 40 (which has two children) in the example tree. If using the inorder successor, which node replaces it? Why is the invariant preserved?

*Hint:* The successor is 50, the smallest in the right subtree. It is greater than every key on the left and smaller than the remaining keys in the right subtree.

**Exercise 7.** A BST has 1000 nodes and height 999. How many nodes might a worst-case search visit? What does this say about the O(log n) promise?

*Hint:* It can visit 1000 nodes. A non-self-balancing BST does not guarantee O(log n); AVL, red-black, or another balanced structure is needed.

**Exercise 8.** A comparator treats "An" and "an" as equal. If insert uses the case-insensitive comparator while find uses case-sensitive string comparison, what problem arises?

*Hint:* The same logical key can be placed or searched along different paths. All operations must use the exact same equality/order semantics.

**Exercise 9.** If we want to allow multiple submissions with the same score, should we store duplicate scores directly as multiple equal-key nodes or use a composite key (score, submissionId)? State one advantage of each approach.

*Hint:* One node with a list of values is compact when querying by score; a composite key gives a distinct total order and makes locating individual submissions easy, though the comparator is slightly more complex.

**Exercise 10.** Extend the validator to support the duplicate-key policy "equal keys always go right". Which bounds must be inclusive and which must be exclusive?

*Hint:* The left subtree still has a strict upper bound; the right subtree has an inclusive lower bound. Separate inclusive/exclusive flags must be propagated rather than just two min/max values.

## 14. Key Takeaways

- **A BST is a global ordering invariant:** every key in the entire left subtree is smaller than the node; every key in the entire right subtree is greater than the node under the same comparator and duplicate-key policy.
- Checking only the two direct children is **not enough**; every descendant must satisfy the bounds of all ancestors along the path from the root.
- **Passing min/max bounds** down to subtrees or checking strictly increasing inorder are two ways to verify a BST.
- Search eliminates one subtree at each step because of the ordering invariant; insertion follows the same rule to an empty slot.
- Deleting a node with two children typically uses the **inorder successor/predecessor** to preserve ordering boundaries.
- Find/insert/delete cost **O(h)**; **O(log n)** is guaranteed only when the tree is balanced. Plain BSTs can skew and lose their advantage.
- The comparator and duplicate-key policy must be applied consistently across all operations and the validator.
- Inorder traversal of a unique-key BST yields a strictly increasing sequence; this property does not hold for arbitrary binary trees.
- When implementing, test counterexamples where a descendant violates the root bound, not only errors at direct children.

A valid BST is not merely a tree whose children look like they are on the right side. **Every node must lie within the key interval determined by the entire path from the root to it.** Only when that interval is maintained and verified do search, insertion, deletion, and ordered traversal have a sound basis to operate correctly.
