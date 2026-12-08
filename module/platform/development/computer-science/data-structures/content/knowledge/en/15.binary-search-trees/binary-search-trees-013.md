# Validating a BST by Valid Key Intervals Instead of Direct Child Comparisons

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Binary Search Trees

## Learning Objectives

After this lesson, you can:

1. State the BST invariant across **entire subtrees**, not only the relationship between a node and its two direct children.
2. Explain why checking individual parent–child pairs can falsely accept an invalid tree.
3. Validate a BST by passing **valid lower and upper bounds** down from ancestors to each node.
4. Implement the validator **recursively** and with an **explicit stack**, properly handling empty trees and deep skewed trees.
5. Define duplicate-key policies, inclusive/exclusive boundaries, and how comparators affect validation.
6. Analyze O(n) time, O(h) space, and choose an appropriate validation strategy for real data.

## 1. The Problem: A Tree That Looks Right Yet Is Actually Wrong

Consider the tree:

~~~text
          10
         /  \
        5    15
         \
          12
~~~

If you only compare each node with its **two direct children**:

- 5 is smaller than 10: valid.
- 15 is greater than 10: valid.
- 12 is greater than 5: valid.

Every parent–child pair looks valid. Yet this tree is **not a BST**: node 12 sits in the left subtree of 10, so it must be smaller than 10. In fact, 12 is greater than 10.

A BST does not only require:

~~~text
left.key < node.key < right.key
~~~

for direct children. The true rule is:

> **Every key in the entire left subtree must be smaller than the node's key; every key in the entire right subtree must be greater than the node's key.**

Therefore, when checking a node, we must carry along the constraints imposed by **all ancestors**.

## 2. The BST Invariant Is a Global Constraint

For a BST with distinct keys and strictly increasing order:

~~~text
                 x
               /   \
              /     \
       all keys     all keys
       in left      in right
         < x          > x
~~~

An equivalent formulation is: for every node x:

- Every node in x's left subtree has key smaller than x.
- Every node in x's right subtree has key greater than x.
- Both left and right subtrees are themselves BSTs.

### 2.1. Constraints Propagated from Ancestors

Example:

~~~text
              20
             /  \
           10    30
             \
              15
                \
                 18
~~~

When going left from root 20, every node in that branch must be **smaller than 20**. Continuing right from 10, any node in 10's right branch must be greater than 10, yet still smaller than 20.

Hence, the valid interval for node 15 is:

~~~text
10 < key(15) < 20
~~~

Going right again from 15 narrows the interval for node 18:

~~~text
15 < key(18) < 20
~~~

The constraint from root 20 remains active even several levels down. Each step down the tree only **narrows** the valid key interval; it never erases earlier ancestor constraints.

### 2.2. What Is a Key Interval?

We express the bounds a node must satisfy using two limits:

- **lower bound:** lower limit; the key must be greater than this bound (in a distinct-key BST).
- **upper bound:** upper limit; the key must be smaller than this bound.

The valid interval is usually written:

~~~text
lower < node.key < upper
~~~

At the root, there is no lower or upper limit yet. If the root has key 20:

- Going left: interval becomes (-∞, 20).
- Going right: interval becomes (20, +∞).

If node 10 in the left subtree of 20 has right child 15:

- Node 10 receives interval (-∞, 20).
- Right child 15 receives interval (10, 20), not (10, +∞).

**This is exactly the information lost by direct-child checks.**

## 3. Counterexample for Parent–Child Checking

Let us compare two algorithms.

### 3.1. Wrong Check: Comparing Only Direct Children

~~~python
def is_bst_local(node):
    if node is None:
        return True

    if node.left is not None and node.left.key >= node.key:
        return False
    if node.right is not None and node.right.key <= node.key:
        return False

    return (
        is_bst_local(node.left)
        and is_bst_local(node.right)
    )
~~~

This function checks:

- Direct left child is smaller than parent.
- Direct right child is greater than parent.
- Repeats the same check on child nodes.

Yet it **does not preserve bounds from ancestors**. Node 12 in the invalid tree from Section 1 is only compared against parent 5, so the function accepts it.

### 3.2. Another Counterexample on the Right Branch

~~~text
           20
          /  \
        10    30
             /
            15
~~~

15 is smaller than its direct parent 30, yet it lies in the right subtree of 20 and must therefore be greater than 20. This tree is also not a BST.

### 3.3. Checking One Level Is Not Enough

You cannot simply check:

- Root is greater than left child and smaller than right child.
- Each child node is greater/smaller than its own children.

The BST condition applies to **a node's position along the entire path from the root**, not just the final edge.

## 4. Algorithm Passing Lower and Upper Bounds

We start at the root with an unbounded interval. At each step downward:

- Go left: keep the existing lower bound, set upper bound to the current node's key.
- Go right: set lower bound to the current node's key, keep the existing upper bound.

~~~text
validate(node, lower, upper):
    if node is empty:
        valid

    if lower exists and node.key <= lower:
        invalid

    if upper exists and node.key >= upper:
        invalid

    validate left subtree with (lower, node.key)
    validate right subtree with (node.key, upper)
~~~

### 4.1. Tracing Intervals on a Valid Tree

~~~text
                  20
                /    \
              10      30
             /  \    /  \
            5   15  25  40
~~~

| Node | Path | Valid interval |
| ---: | --- | --- |
| 20 | Root | No lower bound, no upper bound |
| 10 | 20 → left | (-∞, 20) |
| 30 | 20 → right | (20, +∞) |
| 5 | 20 → left → left | (-∞, 10) |
| 15 | 20 → left → right | (10, 20) |
| 25 | 20 → right → left | (20, 30) |
| 40 | 20 → right → right | (30, +∞) |

### 4.2. Tracing Intervals on an Invalid Tree

~~~text
          10
         /  \
        5    15
         \
          12
~~~

Going left from 10:

~~~text
node 5: lower = -∞, upper = 10
~~~

Going right from 5:

~~~text
node 12: lower = 5, upper = 10
~~~

12 is not smaller than 10, violating the upper bound. The algorithm rejects the tree right at node 12.

## 5. Recursive BST Validator Implementation

In Python, we need to represent "no bound." Do not use a concrete key value like `0` or `None` as the unbounded marker, since those values can be valid keys in another data type.

Use a dedicated sentinel:

~~~python
UNBOUNDED = object()


def is_bst_recursive(root):
    def validate(node, lower, upper):
        if node is None:
            return True

        if lower is not UNBOUNDED and not (lower < node.key):
            return False

        if upper is not UNBOUNDED and not (node.key < upper):
            return False

        return (
            validate(node.left, lower, node.key)
            and validate(node.right, node.key, upper)
        )

    return validate(root, UNBOUNDED, UNBOUNDED)
~~~

### 5.1. Why Use Strict Comparisons?

In this version, the problem assumes **distinct keys**. Hence:

- Key must be strictly greater than the lower bound.
- Key must be strictly smaller than the upper bound.
- Keys equal to either bound are also rejected.

Writing:

~~~python
not (lower < node.key)
~~~

instead of only checking:

~~~python
node.key < lower
~~~

rejects equality with the lower bound as well. The same applies to the upper bound.

### 5.2. Why Is a Sentinel Better Than `None`?

If you write:

~~~python
def validate(node, lower=None, upper=None):
    ...
~~~

the function cannot distinguish:

- Having no lower bound.
- Having an actual lower bound equal to `None`.

With integer keys this may not show up, yet for a general key domain, `None` could be a valid key if the comparator supports it. A sentinel is a unique object that can never be confused with any key.

### 5.3. Short-Circuiting Stops Early on Failure

The expression:

~~~python
return (
    validate(node.left, lower, node.key)
    and validate(node.right, node.key, upper)
)
~~~

If the left subtree already fails, Python skips checking the right subtree. For a valid tree, every node is visited. For an invalid tree, the algorithm can stop before traversing the whole tree.

## 6. Iterative Implementation Using a Stack

Recursion implicitly uses the call stack to store bounds. If a BST skews into a path hundreds of thousands of nodes long, Python's recursion depth can hit the runtime limit.

We can replace the call stack with an explicit stack. Each stack entry stores:

~~~text
(node, lower_bound, upper_bound)
~~~

### 6.1. Python Code

~~~python
def is_bst_iterative(root):
    pending = [(root, UNBOUNDED, UNBOUNDED)]

    while pending:
        node, lower, upper = pending.pop()

        if node is None:
            continue

        if lower is not UNBOUNDED and not (lower < node.key):
            return False

        if upper is not UNBOUNDED and not (node.key < upper):
            return False

        pending.append((node.right, node.key, upper))
        pending.append((node.left, lower, node.key))

    return True
~~~

### 6.2. Why Must the Stack Store Both Bounds?

If the stack stored only `node`, when popping a deep node the algorithm would no longer know what limits ancestors had imposed. That is the exact flaw of parent–child checking.

For example, when pushing the right child of node 5 in the left subtree of root 10:

~~~text
node = 12
lower = 5
upper = 10
~~~

The stack must carry `upper = 10` to detect that 12 exceeds the interval.

### 6.3. Why Push Right First and Then Left?

A stack is LIFO. Pushing right first causes the left subtree to be popped first. Traversal order does not affect correctness since every node must be checked; however, this push order makes trace examples match preorder order.

You may swap the push order to inspect the right subtree first. What matters is that **each node travels with its exact pair of bounds**.

## 7. Node Model and Counterexample Testing

To let the examples combine into a runnable program, use the node class:

~~~python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right
~~~

Create a valid tree:

~~~python
valid = Node(
    20,
    left=Node(10, Node(5), Node(15)),
    right=Node(30, Node(25), Node(40)),
)

assert is_bst_recursive(valid)
assert is_bst_iterative(valid)
~~~

Create an invalid tree where every direct parent–child pair looks right:

~~~python
invalid = Node(
    10,
    left=Node(5, right=Node(12)),
    right=Node(15),
)

assert is_bst_local(invalid) is True
assert is_bst_recursive(invalid) is False
assert is_bst_iterative(invalid) is False
~~~

In the invalid tree, node 12 satisfies 12 > 5 yet violates upper bound 10. This demonstrates that **local checks can produce false positives**.

A counterexample on the right branch:

~~~python
invalid_right = Node(
    20,
    left=Node(10),
    right=Node(30, left=Node(15)),
)

assert is_bst_recursive(invalid_right) is False
~~~

15 is smaller than parent 30 yet lies in the right subtree of 20, where every key must be greater than 20.

## 8. Another Check: Inorder Must Be Strictly Increasing

If a BST contains distinct keys, an equivalent property is: **inorder traversal must produce a strictly increasing sequence**.

We can verify this without building a list:

~~~python
def is_bst_by_inorder(root):
    pending = []
    current = root
    previous_key = UNBOUNDED

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()

        if (previous_key is not UNBOUNDED
                and not (previous_key < current.key)):
            return False

        previous_key = current.key
        current = current.right

    return True
~~~

### 8.1. Why Is This Approach Valid?

If every key emitted in inorder is **strictly greater** than the previous key, the sequence is strictly increasing. For a binary tree, that is equivalent to the BST invariant across entire subtrees.

The algorithm only keeps:

- A stack of pending ancestors.
- The previously emitted key.
- The current pointer.

Hence time is O(n) and auxiliary space is O(h), without storing the full output.

### 8.2. Comparing Both Approaches

| Check method | State maintained | Strengths | Considerations |
| --- | --- | --- | --- |
| **Lower/upper bounds** | Node plus two bounds | Directly identifies why a node violates; easy to extend boundary policies | Must propagate bounds accurately from all ancestors |
| **Strictly increasing inorder** | Stack and previous key | Compact iterative code; based on output order | Needs explicit duplicate policy; errors surface in traversal order |

Both take O(n) time and O(h) auxiliary space. Pick according to goal: lower/upper is intuitive for checking path invariants; inorder is natural for checking global output order.

**Do not** build an inorder list and then sort/compare it. That adds O(n) memory and obscures whether the algorithm checks the tree invariant directly.

## 9. Duplicate Keys: Define the Rule Before Validating

The functions in Sections 5 and 6 assume **distinct** keys:

~~~text
all left keys < node.key < all right keys
~~~

If two nodes are allowed to share the same key, the question "is this a valid BST?" is underspecified. A policy must be chosen.

### 9.1. Policy 1: Reject Duplicate Keys

Each key has at most one node. Inserting an existing key updates payload or raises an error. This is the simplest policy; the strict validators above implement this exact contract.

### 9.2. Policy 2: Aggregate Occurrence Counts in One Node

Each key has one node, and the node also stores `count`:

~~~text
Node:
    key
    count
    left
    right
~~~

Ordering among nodes remains strict. Strict validators stay valid because duplicates do not create additional nodes with the same key. This is often simplest when the application only needs frequency counts.

### 9.3. Policy 3: Route Equal Keys to One Side

Some BSTs allow:

- **Duplicates left:** left subtree has keys `<= node.key`; right subtree has keys strictly `>`.
- **Duplicates right:** left subtree has keys strictly `<`; right subtree has keys `>= node.key`.

Valid intervals now have **inclusive** or **exclusive** boundaries:

~~~text
Duplicates left:
    left:  lower < key <= node.key
    right: node.key < key < upper

Duplicates right:
    left:  lower < key < node.key
    right: node.key <= key < upper
~~~

To support all three modes, each bound must carry an inclusive flag:

~~~python
def is_bst_with_duplicates(root, duplicates="reject"):
    if duplicates not in {"reject", "left", "right"}:
        raise ValueError("duplicates must be reject, left, or right")

    def validate(node, lower, lower_inclusive,
                 upper, upper_inclusive):
        if node is None:
            return True

        if lower is not UNBOUNDED:
            if lower_inclusive:
                if node.key < lower:
                    return False
            elif not (lower < node.key):
                return False

        if upper is not UNBOUNDED:
            if upper_inclusive:
                if upper < node.key:
                    return False
            elif not (node.key < upper):
                return False

        left_upper_inclusive = duplicates == "left"
        right_lower_inclusive = duplicates == "right"

        return (
            validate(
                node.left,
                lower, lower_inclusive,
                node.key, left_upper_inclusive,
            )
            and validate(
                node.right,
                node.key, right_lower_inclusive,
                upper, upper_inclusive,
            )
        )

    return validate(
        root,
        UNBOUNDED, False,
        UNBOUNDED, False,
    )
~~~

### 9.4. Inclusive Boundary Examples

Under the `duplicates-right` policy:

~~~text
       10
         \
          10
            \
             12
~~~

Both 10s lie along the right branch per the chosen policy; this tree is accepted in `right` mode. If the second 10 were in the left branch of root 10, `right` mode must reject it.

Under `duplicates-left`, the opposite applies:

~~~text
          10
         /
        10
       /
      8
~~~

### 9.5. Caution Using One-Sided Policies with Self-Balancing Trees

The rule "equal keys are always on the right" can be broken by a rotation. For instance, two nodes with key 10 linked along a right branch; a left rotation moves one 10 down into the left branch of the other 10.

Therefore:

- If you need a self-balancing tree allowing multiple records per key, usually **aggregate count/record list in one node**.
- Or use a composite key like `(business_key, unique_id)` for distinct ordering.
- If you still choose `duplicates-left`/`right`, every rotation and update operation must preserve that specific invariant.

Do not choose a duplicate-key rule only in the validator; it must be consistent with `insert`, `delete`, `search`, and rotations.

## 10. Proof of Correctness of Bound Passing

We can prove this by structural induction on the tree.

**Base case:** An empty tree is a BST. The function returns `True` when `node` is `None`.

**Inductive step:** Assume the function is called on node x with valid interval `(lower, upper)`, and all ancestors of x were processed properly:

1. The function checks that x lies inside the interval imposed by all ancestors. If not, the tree violates the invariant and the function returns `False`.
2. If x is valid, every key in its left subtree must be smaller than x. Thus, the left recursive call keeps the old `lower` and replaces `upper` with x.
3. Every key in its right subtree must be greater than x. Thus, the right recursive call replaces `lower` with x and keeps the old `upper`.
4. If both subtrees are valid within their new intervals, x together with both subtrees forms a valid BST within the original interval.

Each call checks one node and passes tighter bounds downward. Hence:

- If a node violates any ancestor bound, it is caught right at that node.
- If every node passes, ordering against all ancestors is guaranteed.

This is why lower/upper bounds solve the bug that direct parent–child checks miss.

## 11. Comparators and Key Types

The examples use Python comparison operators and assume keys belong to a **consistent total order**:

- Every pair of keys being compared is comparable.
- Less-than is transitive.
- If two keys are treated as equal, neither `a < b` nor `b < a` can hold.
- Insert, search, and validator use the exact same comparison rule.

### 11.1. Incompatible Key Types

In Python, comparing an integer with a string using `<` raises `TypeError`. A validator should not silently swallow this error and claim the tree is valid. An API can:

- Require all keys to share the same type or comparison domain.
- Accept a clearly defined comparator.
- Let `TypeError` propagate so the caller knows the data is incomparable.

### 11.2. `NaN` Values

Floating-point `NaN` does not obey standard ordering:

~~~python
nan = float("nan")
assert not (nan < 1)
assert not (1 < nan)
assert not (nan == nan)
~~~

A tree containing `NaN` cannot be interpreted under standard numeric ordering rules. In particular, if `NaN` sits at the root, a bound-based validator may have no comparison available to detect it. Systems must **reject `NaN`** or define a comparator that places `NaN` in a clear total order.

### 11.3. Using a Custom Comparator

If keys are custom objects, you can define a comparator:

~~~python
def compare(a, b):
    if a < b:
        return -1
    if b < a:
        return 1
    return 0
~~~

Then replace:

~~~text
lower < node.key
node.key < upper
~~~

with:

~~~text
compare(lower, node.key) < 0
compare(node.key, upper) < 0
~~~

In practice, the comparator must consistently handle equality and all valid key types. Never use different comparators between tree construction and validation.

## 12. The Tree Must Be a Tree, Not an Arbitrary Graph

The algorithms above assume the input structure is a **genuine binary tree**:

- Acyclic.
- Each child has at most one parent.
- No single node object appears in two different positions in the structure.

If pointer data is corrupted, you might encounter:

~~~text
       A
      / \
     B   C
      \ /
       D
~~~

Node D is shared by both B and C. This is a DAG with a shared node, not a standard rooted tree. A validator that checks only key intervals may not catch this structural bug.

For untrusted data, use a set of object identities to detect previously seen nodes:

~~~python
def has_tree_shape(root):
    if root is None:
        return True

    seen = set()
    pending = [root]

    while pending:
        node = pending.pop()
        identity = id(node)

        if identity in seen:
            return False

        seen.add(identity)
        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return True
~~~

The `seen` set requires O(n) space. Tree-shape validation can be combined with BST validation:

~~~python
def is_valid_bst_structure(root):
    return has_tree_shape(root) and is_bst_iterative(root)
~~~

If the structure is built and protected by a trusted BST class, repeating the tree-shape check on every query is usually unnecessary. This step is valuable when **loading trees from files, deserializing, or receiving structures from untrusted sources**.

## 13. Complexity and Choosing a Validation Method

Let:

- **n:** number of nodes.
- **h:** tree height, measured in nodes on the longest path from root to leaf.

| Method | Worst-case time | Auxiliary space | Notes |
| --- | --- | --- | --- |
| **Recursive lower/upper** | O(n) | O(h) call stack | Each node checked once |
| **Iterative with bounds stack** | O(n) | O(h) stack | Independent of Python recursion limit |
| **Strictly increasing inorder** | O(n) | O(h) stack | Requires clear duplicate-key rule |
| **Direct parent–child check** | O(n) | O(h) if recursive | Insufficient to validate a BST |
| **Shape check with `seen`** | O(n) | O(n) | Detects cycles / shared nodes |

### 13.1. Balanced Trees

For balanced trees, h = O(log n). The validator's call stack or DFS stack typically holds O(log n) nodes.

### 13.2. Skewed Trees

For skewed trees, h = O(n). A recursive validator can exceed Python's recursion limit. Use the iterative version to avoid depending on the language call stack.

### 13.3. Early Termination

If the first node inspected violates a bound, the validator returns `False` immediately. If the tree is valid, or the invalid node sits near the end of traversal order, nearly all n nodes must be inspected.

### 13.4. When Should a BST Be Validated?

- **After deserialization:** tree data from files or the network might violate the invariant.
- **In unit tests:** confirm `insert`/`delete`/`rotation` do not corrupt ordering.
- **After structural transformations:** an algorithm transforming a tree must guarantee the result remains a BST.
- **At API boundaries:** data received from untrusted components.

On an application's hot path, avoid re-validating the entire tree in O(n) before every O(h) `search`, unless a safety contract demands it. Better to preserve invariants inside mutating operations and validate at appropriate boundaries.

## 14. Testing Critical Cases

### 14.1. Empty Tree

~~~python
assert is_bst_recursive(None) is True
assert is_bst_iterative(None) is True
assert is_bst_by_inorder(None) is True
~~~

An empty tree is a valid BST by recursive definition: no node violates the invariant.

### 14.2. Single Node

~~~python
single = Node(7)
assert is_bst_recursive(single)
assert is_bst_iterative(single)
assert is_bst_by_inorder(single)
~~~

### 14.3. Negative Keys and Zero Keys

~~~python
mixed = Node(0, Node(-10), Node(10))

assert is_bst_recursive(mixed)
assert is_bst_iterative(mixed)
~~~

Never use `0` as an "unbounded" sentinel; it is a valid key.

### 14.4. Violations Deep in Left/Right Subtrees

~~~python
bad_left = Node(10, Node(5, right=Node(12)), Node(15))
bad_right = Node(20, Node(10), Node(30, left=Node(15)))

assert not is_bst_recursive(bad_left)
assert not is_bst_recursive(bad_right)
assert not is_bst_iterative(bad_left)
assert not is_bst_iterative(bad_right)
~~~

### 14.5. Duplicate Values Under Each Policy

~~~python
duplicate_right = Node(10, right=Node(10, right=Node(12)))
duplicate_left = Node(10, left=Node(10, left=Node(8)))
wrong_side = Node(10, left=Node(10))

assert is_bst_with_duplicates(duplicate_right, "right")
assert is_bst_with_duplicates(duplicate_left, "left")
assert not is_bst_with_duplicates(duplicate_right, "reject")
assert not is_bst_with_duplicates(wrong_side, "right")
~~~

### 14.6. Comparing All Three Validators

For trees with distinct keys and a valid comparator:

~~~python
for tree in (None, valid, invalid, invalid_right, single, mixed):
    assert is_bst_recursive(tree) == is_bst_iterative(tree)
    assert is_bst_recursive(tree) == is_bst_by_inorder(tree)
~~~

This is differential testing: three expressions of the same invariant must agree on the same inputs.

## 15. Common Mistakes When Validating a BST

1. **Comparing only parent with direct children:** Misses constraints imposed by ancestors.
2. **Passing only one bound:** Left branches need to keep the old `lower`; right branches need to keep the old `upper`. Each node must receive both.
3. **Forgetting to keep ancestor bounds:** Descending into a subtree does not expire earlier limits.
4. **Updating the wrong bound when going left/right:** Going left updates `upper`; going right updates `lower`.
5. **Using inclusive conditions on a distinct-key BST:** Can accidentally accept keys equal to an ancestor.
6. **Using `None` or `0` as an unbounded marker:** Can collide with valid keys.
7. **Checking inorder with `<=` instead of `<` in distinct-key mode:** Can accept two equal keys.
8. **Allowing duplicates without specifying the allowed side:** Validator and `insert` may disagree.
9. **Combining `duplicates-left`/`right` with rotations without rethinking:** Rotations can move equal keys to the forbidden side.
10. **Assuming every key type is comparable:** Mixed types or `NaN` can break ordering.
11. **Failing to handle deep skewed trees:** Recursion can exceed Python's stack limit.
12. **Confusing a DAG with a tree:** Shared nodes or cycles need dedicated structural validation.
13. **Running an O(n) validator before every `search`:** Negates the O(h) benefit of a BST.
14. **Believing validation proves the tree was built properly:** It only inspects current state per contract; it does not prevent future invalid mutations.

## 16. BST Validation Workflow in Applications

1. **Choose the key contract:** Distinct or duplicates allowed? Which comparator? Are `NaN`/`None` allowed?
2. **Check input structure:** Standard tree, or pointer data that might contain cycles/shared nodes?
3. **Choose the validator:** Recursive bounds for concise code; iterative bounds for deep trees; inorder to verify output order.
4. **Propagate bounds properly:** Root is unbounded; left child gets `upper = parent key`; right child gets `lower = parent key`.
5. **Test edge cases:** Empty, single node, negative/zero keys, deep violations, duplicates, and incomparable keys.
6. **Check after structural operations:** Run the validator in tests after `insert`, `delete`, or `rotation`.
7. **Place validation appropriately:** Validate on ingestion or in tests/debug; avoid O(n) scans before every query in production unless required.

## 17. Practice Exercises

**Exercise 1.** Why is a tree with root 10, left child 5, and right child of 5 equal to 12 not a BST even though every parent–child pair is valid?

**Exercise 2.** For node 15 in a tree with root 20, left 10, and right child of 10 equal to 15, what is its valid interval?

**Exercise 3.** When moving from node x to its left child, how are the new lower bound and upper bound determined?

**Exercise 4.** When moving to the right child, which bound is updated?

**Exercise 5.** Rewrite the BST condition for distinct keys using two inequalities.

**Exercise 6.** Why shouldn't `None` be used as a sentinel if the key type can contain `None`?

**Exercise 7.** What is the worst-case time of both recursive and iterative validators? Which quantity governs auxiliary space?

**Exercise 8.** Why is strictly increasing inorder a valid way to check a BST?

**Exercise 9.** If `duplicates-right` is allowed, is the lower bound of the right subtree inclusive or exclusive?

**Exercise 10.** Why can a `duplicates-right` rule conflict with a left rotation in a self-balancing tree?

**Exercise 11.** Should a tree whose root node holds `NaN` be accepted under standard numeric ordering?

**Exercise 12.** Is a structure where node D is shared by two parents a valid binary tree?

**Exercise 13.** If a tree has one million nodes skewed into a single path, should you use the recursive or iterative validator in Python? Why?

**Exercise 14.** Why shouldn't an O(n) validator be run before every O(h) lookup in a BST already protected by update APIs?

<details>
<summary>Answer Hints</summary>

1. Because 12 lies in the left subtree of 10 yet 12 > 10; direct parent–child checks only see 12 > 5 and miss the ancestor bound.
2. **(10, 20)**: greater than 10 and smaller than 20.
3. Keep `lower bound` unchanged; set new `upper bound` to x's key.
4. Keep `upper bound` unchanged; set new `lower bound` to x's key.
5. Every left key < `key(node)` and every right key > `key(node)`; equivalently, every node must lie within `lower < key < upper` propagated from ancestors.
6. Because `None` could be a valid key; a dedicated sentinel distinguishes "unbounded" from "a bound equal to None."
7. **O(n)** time; auxiliary space is **O(h)** for the call stack or explicit stack.
8. Inorder of a distinct-key BST must emit all keys in strictly increasing order; any order violation proves the structure is not a BST.
9. **Inclusive**: keys in the right subtree are allowed to equal the node's key under `duplicates-right`.
10. Rotation can move an equal key from the right branch into the left branch of another equal key, breaking the rule allowing equality only on the right.
11. **No** under standard numeric ordering, because `NaN` lacks a consistent less-than relation; reject it or define a total order.
12. No. That is a DAG with a shared node; a standard tree requires every non-root node to have exactly one parent.
13. **Iterative**, because it does not depend on Python's recursion limit; still O(n) time and O(h) auxiliary stack space.
14. Because validating the entire tree costs O(n), making every query far slower; maintain the invariant on `insert`/`delete`/`rotation` and validate at appropriate boundaries.

</details>

## Summary

A BST is defined by the **valid key interval of every node**, formed from all ancestors along the path from the root. Checking individual parent–child pairs is insufficient: a node can satisfy its direct parent yet violate a grandparent or earlier ancestor bound.

A correct validator passes two bounds: going left keeps `lower` and sets `upper` to the parent's key; going right sets `lower` to the parent's key and keeps `upper`. For distinct keys, **lower < key < upper** must hold. Both recursive and stack-based approaches take **O(n) time and O(h) auxiliary space**; strictly increasing inorder is an equivalent check. Clearly define duplicate-key policy, comparator, and tree shape before validating.
