# Deleting a Leaf Node and a Node with One Child

A **Binary Search Tree (BST)** stores keys according to an ordering relation among the left subtree, the current node, and the right subtree. Because of that invariant, we can search for a key by descending along a single branch instead of scanning the entire tree. When deleting a key, the challenge is **removing the exact node while preserving the search order of all remaining nodes**.

This lesson focuses on the two foundational cases: **deleting a leaf node** (no children) and **deleting a node with only one child**. These are the simplest cases in BST deletion; they are also the basis for understanding the two-child case. We will examine how to reconnect links, handle the special case where the deleted node is the root, implement both recursively and iteratively, and analyze complexity in terms of tree height.

After this lesson, you can:

1. State the BST ordering invariant and the condition that must hold after deletion.
2. Delete a leaf node by removing the link from its parent to the node.
3. Delete a node with one child by **connecting its parent directly to its sole child**.
4. Handle the case where the node to delete is the root, including when the tree has only one node.
5. Write a delete operation that returns the new subtree root or updates parent links consistently.
6. Analyze O(h) time complexity, where h is tree height, and distinguish balanced trees from skewed trees.

## 1. Reviewing the Invariant of a Binary Search Tree

A BST is a binary tree with keys at each node satisfying an **ordering rule**. Under the convention that duplicate keys are not allowed:

\[
\boxed{\forall x\in left(v):\ key(x)<key(v)}
\]

\[
\boxed{\forall y\in right(v):\ key(y)>key(v)}
\]

In other words:

- Every key in the **left subtree** of node v is smaller than the key at v.
- Every key in the **right subtree** of node v is greater than the key at v.
- The rule applies to **all descendants**, not only the two direct children.

Example:

~~~text
              50
            /    \
          30      70
         /  \    /  \
       20   40  60   80
~~~

At root 50, all keys in the left tree are smaller than 50 and all keys in the right tree are greater than 50. At node 30, 20 is smaller than 30, while 40 is greater than 30. These conditions must hold simultaneously at every node.

### Search Based on the Invariant

To look up key k at a node with key v:

- If `k == v`: found.
- If `k < v`: only need to continue in the left subtree.
- If `k > v`: only need to continue in the right subtree.

Thus, a single path from the root down to a leaf or an empty slot suffices. Path length never exceeds the height h of the tree.

### Why Must Deletion Preserve the Invariant?

If we merely drop a node from memory without updating links, the tree can contain dangling pointers or child nodes disconnected from the root. If we accidentally attach a left subtree into a right slot, or vice versa, the BST ordering can break. **Proper deletion** must simultaneously:

1. Ensure the deleted key no longer appears in the tree.
2. Keep every remaining key exactly once per the BST key policy.
3. Preserve the left/right relationship of all retained subtrees.
4. Update the root or the link from the parent so all remaining nodes stay reachable.

## 2. Locating the Target Node and Its Parent

Before deleting, we locate the node with key k. Descending from the root, we need the **current node** and, if the implementation does not store parent links, its **parent node** as well.

Example finding key 20:

~~~text
              50
             /
           30
          /
        20

Search path: 50 → 30 → 20
parent = 30
target = 20
~~~

A BST node typically stores:

~~~text
Node:
    key
    left
    right
    (optional) parent
~~~

Not all implementations store `parent`. There are two common approaches:

- **Recursive returning the new subtree root:** the delete function returns a reference to the root after modification; the parent assigns the result to `left` or `right`.
- **Iterative tracking `parent`:** find the node to delete along with its parent, then update the appropriate link from `parent`; if `target` is the root, update the `root` variable.

Both approaches can be equally correct. What matters is not forgetting the case where `target` is the **root of the entire tree**, since then there is no parent to relink.

## 3. Classifying the Node Before Deletion

Once `target` is found, simply inspect its two child links:

| Condition | Node type | Action |
| --- | --- | --- |
| `left == null` and `right == null` | **Leaf node** | Replace the node with null in its parent's link; if it is the root, the tree becomes empty |
| Exactly one of `left`, `right` is non-null | **One-child node** | Connect parent to the sole child; if it is the root, the sole child becomes the root |
| Both `left` and `right` are non-null | Two-child node | Requires replacement via successor/predecessor; outside the focus of this lesson |

In Python, an absent link is typically represented by `None`; in C/C++, it can be a `NULL` or `nullptr` pointer. **Never confuse a node with key value 0 with a non-existent node**: a node's presence is determined by its link, not its key value.

Decision diagram:

~~~text
             Found target
                  |
                  v
            target.left?
              /       \
            null     non-null
             |           |
             v           v
      target.right?   target.right?
         /    \          /    \
       null  non-null  null  non-null
        |      |        |      |
        v      v        v      v
      Leaf  One child One child Two children
~~~

## 4. Deleting a Leaf Node: Remove the Link from Parent

A **leaf node** has neither a left child nor a right child. When deleting a leaf, there is no subtree to keep. We simply set the link from its parent to that node to null.

Example deleting 20:

~~~text
Before:                        After:

          50                         50
         /  \                       /  \
       30    70                   30    70
      / \                         \
    20  40                        40

20 is a leaf: left = null, right = null.
Parent of 20 is 30; 30.left is set to null.
~~~

Steps:

1. Find `target` and `parent`.
2. Confirm `target` has no children.
3. If `target` is the root, set `root` to null.
4. If `target` is `parent`'s left child, set `parent.left = null`.
5. If `target` is `parent`'s right child, set `parent.right = null`.
6. Reclaim `target`'s memory if the language requires manual memory management.

**No other nodes need to move.** Remaining keys still reside in the proper left/right subtrees of their ancestors. Only one link is removed.

### Case: Deleting the Root When It Is a Leaf

~~~text
Before:       After:

   50         empty tree
~~~

If the tree has only one node and we delete it, `root` must be updated to null. You cannot look up the parent of `root` because `root` **has no parent**.

### Case: Leaf Is a Left Child vs. Right Child

~~~text
Delete 20:              Delete 40:

       30                     30
      /  \                   /  \
    20   40                20   40

30.left = null           30.right = null
~~~

You must identify the correct side of `target`. Blindly setting `parent.left = null` when `target` is actually the right child can accidentally drop the left subtree or leave `target` still linked.

## 5. Deleting a One-Child Node: Connect Parent to Sole Child

A node has one child when **exactly one** of its left/right links exists. After removing `target`, that sole subtree can replace `target` directly because all of its keys still lie on the correct side relative to ancestors.

### Case: Only Left Child

~~~text
Before:                        After deleting 30:

          50                           50
         /  \                         /  \
       30    70                      20    70
      /
    20

30.left = 20
30.right = null

Link 50.left directly to 20.
~~~

Because 30 was in the left subtree of 50, every key below 30 is smaller than 50. Moving the subtree rooted at 20 up into 30's position keeps all those keys to the left of 50.

### Case: Only Right Child

~~~text
Before:                        After deleting 30:

          50                           50
         /  \                         /  \
       30    70                      40    70
         \
          40

30.left = null
30.right = 40

Link 50.left directly to 40.
~~~

Similarly, 30 was to the left of 50; its subtree rooted at 40 also contains only keys smaller than 50. Therefore, connecting 40 into 30's position is valid.

### Why Can the Entire Subtree Be Linked Up?

Suppose `target` has key x and only one subtree C:

- If C is the **left subtree**, all keys in C are smaller than x.
- If C is the **right subtree**, all keys in C are greater than x.

If `target` is the left child of parent p, prior to deletion every key in all of `target` fell within the allowed interval of p's left tree. Since subtree C is part of `target`, it still satisfies that interval. The same holds when `target` is the right child of p. **We do not need to change any internal links inside C.**

### Case: Root Node Has Only One Child

~~~text
Only left child:          Only right child:

      50                         50
     /                             \
   30                               70
  /                                  \
20                                    80

Delete root 50:          Delete root 50:

      30                         70
     /                             \
   20                               80

root = 30                root = 70
~~~

For the root, there is no parent to update. We simply **assign `root` to the sole child** of `target`. Missing this is one of the most common bugs when writing iterative deletion.

## 6. Unified Algorithm for Leaf and One-Child Nodes

We can combine both cases into one very short rule. Let:

- `target` be the node to delete.
- `replacement` be its sole child if present, or null if `target` is a leaf.

When `target` has **at most one child**:

\[
replacement=
\begin{cases}
target.left, & \text{if left child exists},\\
target.right, & \text{otherwise}.
\end{cases}
\]

Then replace **the link pointing to `target`** with `replacement`. If that link is the `root` variable, the new root is `replacement`. If the link belongs to a parent, update the parent's `left` or `right` field accordingly.

~~~text
delete_leaf_or_one_child(root, key):
    target_link = link starting from root
    follow BST rules until target_link points to the node with key

    if not found:
        return root

    target = *target_link
    if target has both left and right:
        handle two-child case with a separate algorithm

    if target.left != null:
        replacement = target.left
    else:
        replacement = target.right  // may be null if target is a leaf

    *target_link = replacement
    reclaim target if needed
    return new root
~~~

**Subtle point:** `target_link` does not have to be a parent pointer; it is **the link holding `target`'s address**. It can be the `root` variable itself or the parent's `left`/`right` field. Expressing it this way handles root deletion and interior-node deletion with the exact same link replacement.

### Link Replacement Table

| `target` position | Child count | Replacement link |
| --- | ---: | --- |
| Root | 0 | `root = null` |
| Root | 1 | `root = child` |
| Left child of P | 0 | `P.left = null` |
| Right child of P | 0 | `P.right = null` |
| Left child of P | 1 | `P.left = child` |
| Right child of P | 1 | `P.right = child` |

For a one-child node, **it does not matter whether the sole child is left or right**: we connect that exact subtree up. We never flip a left child into a right child or vice versa.

## 7. Recursive Python Implementation: Returning the New Subtree Root

A common recursive approach has the delete function return the **new root of the subtree**. The parent receives the return value and updates its link. Because the root of the entire tree can also change, the caller must reassign it:

~~~python
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None


def delete_leaf_or_one_child(
    root: Optional[Node], key: int
) -> Tuple[Optional[Node], bool]:
    """Delete key if the node has 0 or 1 child.

    Returns (new subtree root, whether deletion occurred).
    Nodes with two children are left for the next deletion step in the lesson.
    """
    if root is None:
        return None, False

    if key < root.key:
        root.left, deleted = delete_leaf_or_one_child(root.left, key)
        return root, deleted

    if key > root.key:
        root.right, deleted = delete_leaf_or_one_child(root.right, key)
        return root, deleted

    # Found the node to delete.
    if root.left is not None and root.right is not None:
        raise ValueError("Node has two children: separate replacement algorithm required")

    # Leaf: replacement is None.
    # One child: replacement is the existing subtree itself.
    replacement = root.left if root.left is not None else root.right

    # Detach deleted node from the tree; useful if external code still holds a reference.
    root.left = None
    root.right = None
    return replacement, True


def insert(root, key):
    if root is None:
        return Node(key)
    if key < root.key:
        root.left = insert(root.left, key)
    elif key > root.key:
        root.right = insert(root.right, key)
    else:
        raise ValueError("This example does not allow duplicate keys")
    return root


def inorder(root):
    result = []

    def visit(node):
        if node is None:
            return
        visit(node.left)
        result.append(node.key)
        visit(node.right)

    visit(root)
    return result


root = None
for value in [50, 30, 70, 20, 40, 60, 80]:
    root = insert(root, value)

print(inorder(root))
# [20, 30, 40, 50, 60, 70, 80]

root, deleted = delete_leaf_or_one_child(root, 20)  # Delete leaf.
print(deleted, inorder(root))
# True [30, 40, 50, 60, 70, 80]

# Create a node with only one child: 30 has right child 40.
root, deleted = delete_leaf_or_one_child(root, 30)
print(deleted, inorder(root))
# True [40, 50, 60, 70, 80]

# Delete leaf 40 so root 50 only has right child 70.
root, deleted = delete_leaf_or_one_child(root, 40)
print(deleted, inorder(root))
# True [50, 60, 70, 80]

# Delete root 50: new root is 70.
root, deleted = delete_leaf_or_one_child(root, 50)
print(deleted, inorder(root))
# True [60, 70, 80]
~~~

### Why Must `root` Be Reassigned?

Calling `delete_leaf_or_one_child(root, key)` can return:

- `None` if the tree's sole node was deleted.
- A child node if the old root had exactly one child.
- The old root itself if a deeper node was deleted or the key was not found.

If you call the function and discard the return value, the caller's `root` variable still references the **old root**, which may be the deleted node. Hence, always write:

~~~python
root, deleted = delete_leaf_or_one_child(root, key)
~~~

**Scope note:** this function intentionally rejects nodes with two children instead of silently dropping a subtree. When completing the full BST delete API, that branch will be handled using successor or predecessor.

## 8. Iterative Python Implementation: Tracking Parent and Replacing Link

Another approach finds `target` in a loop while keeping its parent. Then it determines the sole child and updates the appropriate link.

~~~python
def delete_leaf_or_one_child_iterative(root, key):
    parent = None
    target = root

    # Find target and parent.
    while target is not None and target.key != key:
        parent = target
        if key < target.key:
            target = target.left
        else:
            target = target.right

    if target is None:
        return root, False

    if target.left is not None and target.right is not None:
        raise ValueError("Node has two children: separate replacement algorithm required")

    child = target.left if target.left is not None else target.right

    if parent is None:
        # target is root.
        root = child
    elif parent.left is target:
        parent.left = child
    else:
        # In a valid BST, target must be parent.right.
        parent.right = child

    # Detach target from the tree before returning.
    target.left = None
    target.right = None
    return root, True
~~~

In the implementation above, `parent.left is target` uses **object identity**, not key comparison. Because `target` was reached via one of `parent`'s two links, if it is not the left child it must be the right child. In strict validation code, you can add an assertion confirming `parent.right is target` and raise an error if parent–child links are corrupted.

### Comparing Recursive vs. Iterative

| Criterion | Recursive returning new root | Iterative tracking parent |
| --- | --- | --- |
| Updating left/right child | Parent assigns return value of recursive call | Checks explicitly whether `target` is left or right child |
| Deleting root | Caller receives new root | `parent is None` branch updates `root` |
| Auxiliary space | O(h) call stack | O(1) references |
| Readability | Close to the recursive BST definition | Explicit step-by-step link updates |
| Very deep skewed tree | Risks exceeding recursion limit | Does not use recursion stack |

Both versions assume the BST **contains no duplicate keys** and only handle nodes with at most one child. They return a `deleted` flag so the caller can distinguish "not found" from "deleted."

## 9. C Implementation: Using a Pointer to the Link to Replace

In C, we can avoid tracking `parent` separately by holding a **pointer to the location currently pointing to the node** (`Node **link`). Initially this is the address of `root`; when descending left/right, it becomes the address of the parent's `left`/`right` field.

~~~c
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int key;
    struct Node *left;
    struct Node *right;
} Node;

typedef enum {
    BST_NOT_FOUND,
    BST_DELETED,
    BST_REQUIRES_TWO_CHILDREN
} DeleteStatus;

static DeleteStatus delete_leaf_or_one_child(Node **root, int key) {
    if (root == NULL) {
        return BST_NOT_FOUND;
    }

    /* link always points to the root variable or a parent's left/right field. */
    Node **link = root;
    while (*link != NULL && (*link)->key != key) {
        if (key < (*link)->key) {
            link = &(*link)->left;
        } else {
            link = &(*link)->right;
        }
    }

    if (*link == NULL) {
        return BST_NOT_FOUND;
    }

    Node *target = *link;
    if (target->left != NULL && target->right != NULL) {
        return BST_REQUIRES_TWO_CHILDREN;
    }

    /* Leaf: child == NULL; one child: child is the remaining subtree. */
    Node *child = (target->left != NULL)
                    ? target->left
                    : target->right;

    *link = child;   /* Connect parent (or root) to replacement. */
    free(target);    /* Only free target, never free child. */
    return BST_DELETED;
}

static Node *new_node(int key) {
    Node *node = malloc(sizeof *node);
    if (node == NULL) {
        return NULL;
    }
    node->key = key;
    node->left = NULL;
    node->right = NULL;
    return node;
}

static bool insert(Node **root, int key) {
    Node **link = root;
    while (*link != NULL) {
        if (key < (*link)->key) {
            link = &(*link)->left;
        } else if (key > (*link)->key) {
            link = &(*link)->right;
        } else {
            return false; /* Duplicate keys not allowed. */
        }
    }

    *link = new_node(key);
    return *link != NULL;
}

static void inorder(const Node *root) {
    if (root == NULL) {
        return;
    }
    inorder(root->left);
    printf("%d ", root->key);
    inorder(root->right);
}

static void destroy(Node *root) {
    if (root == NULL) {
        return;
    }
    destroy(root->left);
    destroy(root->right);
    free(root);
}

int main(void) {
    Node *root = NULL;
    const int values[] = {50, 30, 70, 20, 40, 60, 80};
    const size_t count = sizeof values / sizeof values[0];

    for (size_t i = 0; i < count; ++i) {
        if (!insert(&root, values[i])) {
            destroy(root);
            return EXIT_FAILURE;
        }
    }

    puts("Before:");
    inorder(root);
    puts("");

    DeleteStatus status = delete_leaf_or_one_child(&root, 20);
    printf("Delete leaf 20: %d\n", (int)status);
    inorder(root);
    puts("");

    /* After deleting 20, node 30 has only right child 40. */
    status = delete_leaf_or_one_child(&root, 30);
    printf("Delete one-child node 30: %d\n", (int)status);
    inorder(root);
    puts("");

    /* Delete leaf 40 so root 50 has only right child 70. */
    status = delete_leaf_or_one_child(&root, 40);
    printf("Delete leaf 40: %d\n", (int)status);
    inorder(root);
    puts("");

    /* Delete root 50; link here is &root, child is node 70. */
    status = delete_leaf_or_one_child(&root, 50);
    printf("Delete root 50: %d\n", (int)status);
    inorder(root);
    puts("");

    destroy(root);
    return EXIT_SUCCESS;
}
~~~

### Why Does `Node**` Handle Root Automatically?

At the start, `link = root` means `link` points to the variable holding the root. If `target` is the root, `*link = child` directly updates `root`. If `target` is the left child of P, after following the left branch, `link` points to `P.left`; similarly for the right child. Thus, **the exact same link-assignment statement** handles both the root and interior nodes.

**Memory management:** `free(target)` frees only the deleted node. Do not free `child` because `child` and its entire subtree are retained in the BST. After `free`, never read `target` or dereference old pointers to it.

This example uses `int` keys, disallows duplicates, omits parent pointers, and assumes no concurrent modifications across threads. Production code must additionally define node ownership, synchronization, and behavior when memory is managed by an arena/pool instead of `malloc`/`free`.

## 10. If Nodes Have a `parent` Link: Update Both Directions

Some BSTs store an extra `parent` field to traverse upward from a node without searching from the root again. When deleting a one-child node, in addition to updating the link from the parent to `child`, you must update **`child`'s `parent`**.

Example where target T is the left child of P and has sole child C:

~~~text
Before:
P.left = T
T.left = C
C.parent = T

After:
P.left = C
C.parent = P
~~~

If `target` is the root, `child` becomes `root` and **`child`'s `parent` must be null**:

~~~text
Before: root = T, T.right = C, C.parent = T
After:  root = C, C.parent = null
~~~

If `target` is a leaf, simply clear the link from its parent; there is no `child` whose `parent` needs updating. If `target` is the sole node, `root` becomes null.

### Pseudocode with Parent Pointers

~~~text
replace_node(target, child):
    parent = target.parent

    if parent == null:
        root = child
    else if parent.left == target:
        parent.left = child
    else:
        parent.right = child

    if child != null:
        child.parent = parent

    target.left = null
    target.right = null
    target.parent = null
~~~

Finding `target` and confirming it has at most one child work the same as in previous sections. After selecting `child`, call `replace_node`. If the structure carries extra metadata such as subtree node count, height, or balance factor, those values must be updated along the ancestor path; **updating only parent/child pointers is not enough** for BST variants with metadata.

## 11. Proof of Correctness of Link Replacement

We prove that replacing `target` with `replacement` preserves the BST invariant, assuming the tree was a valid BST with distinct keys prior to deletion.

### Case 1: `target` Is a Leaf

`target` has no subtrees. Removing the link from its parent to `target` removes only `target`'s key. No other key is moved or repositioned. All ordering relationships among remaining nodes stay intact. If `target` was the sole root, the result is an empty tree, which is also a valid BST.

### Case 2: `target` Has Only a Left Child C

Let `target`'s key be x. Since C is the left subtree, every key in C is smaller than x. If `target` has parent p and `target` is p's left child, prior to deletion every key in all of `target` lay within the value interval allowed in p's left tree. C is a subset of `target`, so it still lies within that interval. Similarly if `target` is p's right child, every key in C remains within p's right interval. Internal relations inside C do not change when C is spliced into `target`'s position.

### Case 3: `target` Has Only a Right Child C

Symmetrically, every key in C is greater than x. When C is lifted into `target`'s position, it remains within the same bounds imposed by ancestors. BST relationships inside C are preserved.

### Conclusion

In all three cases, `target`'s key is removed, all remaining nodes retain valid relative positions under the invariant, and `root`/parent links are updated so the rest of the tree remains reachable. Therefore, **replacing `target` with its sole subtree or null** is correct for any node with at most one child.

### Why Does This Not Apply Directly to a Two-Child Node?

If `target` has both a left subtree L and a right subtree R, we cannot connect both subtrees simultaneously into **a single** parent link. Choosing L as `replacement` and discarding R loses data; choosing R and discarding L does the same. The two-child case requires an in-order replacement node — typically the **successor** (minimum of the right subtree) or **predecessor** (maximum of the left subtree) — and then handling the replacement node's links. That is a separate case of the full BST deletion algorithm.

## 12. Duplicate Keys and Comparison Policies

The algorithms in this lesson follow the convention **each key appears at most once**:

\[
key(left)<key(node)<key(right).
\]

In real applications, multiple records may share a key. A policy must be chosen before implementation:

| Policy | Organization | Impact on deletion |
| --- | --- | --- |
| **Reject duplicates** | Insert only if key is absent | Delete a single unique key; sample code uses this |
| **Aggregate values** | One key node holds a list/counter of records sharing the key | Deleting one record may only shrink the collection; remove node only when collection is empty |
| **Equal keys go to one side** | E.g., equal keys always go right | Must stay consistent across search, insert, delete, and restructuring |
| **Composite key** | Compare `(key, unique_id)` pairs | Each record has a unique ordering key |

If duplicates are allowed via an "equal goes right" rule, after deleting and lifting a subtree you must verify that the specific convention still holds. Copies of the same key can reside in different regions depending on the invariant definition. A safer approach is specifying a **total order on comparison keys**, or storing duplicate values inside a single node.

**Do not use inconsistent equality checks.** For example, if the comparison treats two keys as equivalent when `compare(a,b)==0`, all search/insert/delete operations must use the exact same rule. Using `==` in one place and a different comparator elsewhere can cause operations to miss stored keys.

## 13. Time and Space Complexity

Let:

- `n` be the number of nodes in the BST.
- `h` be the tree height, measured in edges from root to deepest leaf.
- `d(v)` be the number of direct children of node v.

To delete a key, we must first **find the node**. Once found, classifying leaf/one-child and replacing links take only O(1) operations. Thus, total time is dominated by the search cost:

\[
\boxed{T_{\text{delete}}=O(h).}
\]

| Tree shape | Height h | Find and delete |
| --- | --- | --- |
| Balanced or nearly balanced tree | O(log n) | O(log n) |
| Complete tree | O(log n) | O(log n) |
| Skewed into a single path | O(n) | O(n) |

### Recursive and Iterative Versions Use Different Auxiliary Space

- The **recursive** version keeps one call frame per level along the search path: **O(h)** auxiliary stack space.
- The **iterative** version keeps `parent`, `target`, and a few pointers: **O(1)** auxiliary space.
- Splicing the subtree itself allocates no new nodes.
- In C, `free(target)` returns the deleted node's memory to the allocator; in Python, reclamation depends on remaining references and the garbage collector.

### Distinguishing Search Time from Reclamation Time

If a node is freed while external code still holds a reference to it, memory management may delay reclamation (Python) or cause a use-after-free bug if C code keeps using the pointer. Deleting an entire subtree is a different operation costing O(k) to traverse and free k nodes; this lesson **keeps the sole subtree intact** and deletes only `target`.

### What About Subtree Metadata?

An augmented BST may store `subtree_size`, height, color count, or other aggregates. When `target` is removed and `child` takes its place, metadata at ancestors may need updating along the path from `parent` to `root`. Cost typically remains O(h) if each node updates in O(1), though it must be accounted for per metadata type.

## 14. Common Mistakes and Verification

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Freeing `target` without clearing parent link | Parent still points to freed memory or old node | Update link before reclaiming `target` |
| Deleting a leaf without checking left vs. right | Drops the wrong branch of parent | Identify exact link pointing to `target` |
| Deleting a one-child node by setting link to null | Loses the entire remaining subtree | Connect parent directly to sole `child` |
| Updating parent but forgetting `root` | `root` still points to deleted node | Handle `target` as root explicitly or use a link pointer like `Node**` |
| Splicing `child` without updating `child.parent` | Bidirectional links become inconsistent | If parent pointers exist, update both directions |
| Calling recursive delete and ignoring returned root | Old root is not replaced by child/null | Reassign `root` from delete's return value |
| Freeing both `target` and `child` | Loses subtree that should be retained | Reclaim only `target`; `child` stays linked in the tree |
| Applying the one-child algorithm to a two-child node | Drops one of the two subtrees | Reject or delegate to successor/predecessor algorithm |
| Modifying links when key is not found | Tree changes even though `target` was absent | Only update after confirming `target` is found |
| Not defining duplicate-key policy | Search/delete may affect wrong record | Specify unique, collection, composite key, or comparator |
| Accessing node reference after `free` | Undefined behavior / use-after-free | Never use `target` after reclaiming memory |
| Forgetting to update subtree metadata | Cached sizes/heights become stale | Recompute along ancestor path |

### Checklist After Every Deletion

1. The deleted key is no longer found.
2. Every remaining key is still found once per the chosen key policy.
3. Inorder traversal yields a strictly increasing sequence if duplicates are disallowed.
4. Every child's `parent` (if stored) points to the correct parent.
5. New `root` is right when deleting root; an empty tree has `root = null`.
6. When deleting a one-child node, the entire sole subtree remains reachable.
7. Node count decreases by one on success, unchanged if not found.
8. No links remain pointing to the freed `target`.

### Using Inorder to Check the Invariant

For a BST with distinct keys, inorder traversal must return a **strictly increasing** sequence. For example, before deletion:

~~~text
20, 30, 40, 50, 60, 70, 80
~~~

After deleting leaf 20:

~~~text
30, 40, 50, 60, 70, 80
~~~

After deleting one-child node 30:

~~~text
40, 50, 60, 70, 80
~~~

Checking inorder is very helpful yet **not sufficient** to catch every linking bug: a tree can have a traversal yielding an increasing sequence while still having unreachable nodes from `root` or corrupted parent pointers. Also verify node count, reachability, acyclicity, and parent–child consistency.

## 15. Self-Check Exercises

### Exercise 1 — Deleting a Left Leaf

Given BST:

~~~text
        40
       /  \
     20    60
    / \    /
  10  30  50
~~~

Delete key 10. Which node changes its link? What is the inorder sequence afterward?

**Answer:** 10 is the left child of 20 and is a leaf. Set `20.left = null`. Inorder: **20, 30, 40, 50, 60**.

### Exercise 2 — Deleting a Right Leaf

On the same tree in Exercise 1, delete key 30. Which link needs updating?

**Answer:** 30 is the right child of 20 and is a leaf. Set `20.right = null`. Links to 10 or other branches do not change.

### Exercise 3 — Deleting a Node with Only a Left Child

Given tree:

~~~text
       50
      /
    30
   /
  20
~~~

Delete 30. Does `root` change? What does the remaining tree look like?

**Answer:** `root` stays 50. Connect `50.left` directly to 20. The tree has 50 with left subtree rooted at 20.

### Exercise 4 — Deleting a Node with Only a Right Child

Given tree:

~~~text
       50
      /
    30
      \
       40
~~~

Delete 30. Why can 40 become the left child of 50?

**Answer:** 30 lies in the left subtree of 50, so every key in 30's subtree is smaller than 50. 40 was the right child of 30 and greater than 30; after lifting it to 30's slot, it still satisfies being smaller than 50. Set `50.left = 40`.

### Exercise 5 — Deleting Root When It Is a Leaf

A BST has only one node, 25. After deleting 25, what must `root` be?

**Answer:** `null` (Python `None`, C `NULL`). The tree becomes empty.

### Exercise 6 — Deleting Root with One Child

A BST has root 40 with only right child 60; 60 has left child 50. Delete 40. Which node is the new root and which subtree is kept?

**Answer:** The new root is **60**; 60's left subtree remains 50. There is no need to move 50 or alter internal links of 60's subtree.

### Exercise 7 — Determining Child Count Before Deletion

A node T has `left = null` and `right = R`. What kind of node is this? What is `replacement`?

**Answer:** T has **one child**, specifically right child R. `replacement` is **R**; connect the parent (or root) link to R.

### Exercise 8 — Key Not Found

A BST does not contain key 99. After calling delete(99), how should links and node count change?

**Answer:** No links change; node count stays the same. The API can return `False`, `NOT_FOUND`, or an equivalent status.

### Exercise 9 — Why Not Free `child`?

In C, `target` has one child C. After assigning `*link = C`, why call `free(target)` only and not `free(C)`?

**Answer:** C and its subtree remain data that must stay in the BST. `*link = C` has spliced it into place; `free(C)` would mistakenly free the retained subtree and leave a dangling link.

### Exercise 10 — Parent Pointer

P is the parent of T; T has only right child C. After deleting T, which links must be updated?

**Answer:** P's link to T is replaced with C (on whichever left/right side T occupied); simultaneously set `C.parent = P`. Then detach T's links if needed.

### Exercise 11 — Complexity

A BST has n nodes built by inserting ascending keys, forming a skewed path. What is the worst-case time to delete the last node? Why?

**Answer:** **O(n)** because height h can be n−1 and we must traverse from root down nearly the entire path to locate the last node. Relinking afterward is only O(1).

### Exercise 12 — Two-Child Node

A node T has both `left` and `right`. Why can't we always use `replacement = left` if present, else `right`?

**Answer:** Both subtrees hold data that must be preserved. Picking `left` drops `right`; picking `right` drops `left`. A replacement step using successor/predecessor is needed to merge both sides while maintaining BST order.

### Exercise 13 — Duplicate-Key Policy

A BST stores multiple records with the same customer ID. One node holds a list of records sharing the key. When deleting one record while the list still has elements, should the BST node be deleted?

**Answer:** No. Only remove the record from the collection inside the node. Only when the collection becomes empty should the key node be removed from the BST.

---

**Takeaway:** For a BST node with **0 children**, delete by replacing the parent (or root) link with **null**. For a node with **1 child**, replace that link with the **sole subtree itself**. If the deleted node is `root`, update `root`; if storing parent pointers, update both the child link and `child`'s `parent`. Search costs **O(h)** and relinking costs **O(1)**; balanced trees typically give O(log n), while skewed trees can cost O(n). Always keep the BST ordering invariant, duplicate-key policy, and memory ownership consistent.
