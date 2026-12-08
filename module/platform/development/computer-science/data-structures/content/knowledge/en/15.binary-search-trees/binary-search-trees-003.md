# Inserting a New Node and Duplicate-Key Policies

## 1. Why Does Insertion in a Binary Search Tree Need a Clear Policy?

A **Binary Search Tree (BST)** stores keys according to an ordering relation. Thanks to the invariant between a parent node's key and its subtrees, search does not need to scan every node: at each step, we decide whether to go left or right.

When inserting a new key, the goal is to **place the key at the right leaf position** so that the BST invariant is preserved. However, before creating a node, the algorithm must answer an important question: **what should happen if the key is already in the tree?**

Depending on data semantics, a duplicate key can:

- Be rejected or ignored, if the BST represents a **set**.
- Increment a counter at the existing node, if the BST represents a **multiset**.
- Update a value, if the BST represents a **map/dictionary**.
- Be stored in a list of values at the key node, if one key has multiple records.
- Be distinguished by a unique secondary key, if individual records sharing a primary key still need their own positions.

There is no single "one-size-fits-all" policy for every BST. The policy must align with **the ordering invariant, search, deletion, traversal, and tree-balancing operations**.

In the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on the insertion operation and how to handle duplicate keys. The material connects directly with basic trees, tree traversal, depth, height, the recursion stack, and time–space complexity for choosing an appropriate structure alongside arrays, linked lists, stacks, queues, hash tables, heaps, and graphs.

**After this lesson, you can:**

1. State the BST invariant using a strict ordering relation.
2. Trace the path to find an insertion position and explain why new nodes are added at leaves.
3. Implement recursive and iterative insertion and analyze cost in terms of tree height.
4. Compare duplicate-key policies and choose one for a set, multiset, or map.
5. Recognize why the "push equal keys to one side" rule must be examined carefully under balancing rotations.
6. Test the ordering invariant, key counts, and update behavior.

## 2. Invariant of a Binary Search Tree

For every node `u` with key `u.key`, a BST must guarantee:

- Every key in the left subtree of `u` is **smaller than** `u.key`.
- Every key in the right subtree of `u` is **greater than** `u.key`.
- This rule applies to the **entire subtree**, not only the two direct children.

Written in terms of value intervals:

\[
\forall x\in left(u),\quad x.key<u.key
\]
\[
\forall y\in right(u),\quad y.key>u.key.
\]

This is a BST that **does not store duplicate keys as separate nodes**. If duplicates are needed, we must clearly define the extension of the invariant.

### 2.1. Example of a Valid BST

```text
                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13
```

At node `8`, all keys in the left tree are smaller than 8 and all keys in the right tree are greater than 8. At node `3`, keys `1, 4, 6, 7` belong to the left subtree of `8` yet must still satisfy the local rule at node `3`: `1` is on the left, while `4, 6, 7` are on the right.

**Common mistake:** checking only `left.key < node.key < right.key` at each node while forgetting constraints from ancestors. A node can be smaller than its direct parent and still violate a bound imposed by an ancestor.

### 2.2. Keys Need a Consistent Ordering Relation

BST algorithms rely on the ability to compare keys. For general keys, an ordering relation is needed:

- It must determine which key is smaller than another.
- It must be transitive.
- Comparisons must be consistent across all insertions and lookups.
- If two keys are considered equivalent by the comparator, the algorithm must apply the chosen duplicate-key policy.

In the Python examples, we use `key < node.key` and `key > node.key`; if both are false, the two keys are treated as equivalent under the current ordering. This assumes the input has an appropriate **total order**. For example, floating-point `NaN` has special comparison behavior: `<`, `>`, and `==` with itself are all false, so `NaN` should not be placed into an arithmetic BST without defining a custom rule.

## 3. Insertion Idea: Follow the Invariant to an Empty Slot

Suppose the current tree has root `8`, and we want to insert key `5`:

1. Compare `5` with `8`: smaller, go left.
2. Arrive at node `3`: `5` is greater, go right.
3. Arrive at node `6`: `5` is smaller, go left to node `4`.
4. At node `4`, `5` is greater and the right child is empty; create node `5` there.

```text
Before:

                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13

Path to position: 8 → 3 → 6 → 4 → right (empty)

After inserting 5:

                 8
               /   \
              3     10
             / \      \
            1   6      14
               / \     /
              4   7   13
               \
                5
```

A new node is always placed at an empty child link. Because the search path chose left/right according to all ancestors, that empty slot lies within the valid interval for the new key.

### 3.1. Why Does Inserting at a Leaf Preserve the BST?

Suppose we descend from the root according to the comparisons:

- Each time we go left at a node with key `p`, the new key `k` satisfies `k < p`.
- Each time we go right at a node with key `q`, the new key `k` satisfies `k > q`.

Therefore, upon reaching an empty slot, `k` already satisfies every bound imposed by ancestors along the path. Attaching the new node to the final left or right link preserves the global invariant.

### 3.2. Do Not Insert by Attaching at an Arbitrary Position

Adding a new node as the left child of an arbitrary node without considering all ancestors can corrupt the BST. **Insertion must follow the proper comparison process from the root**, or use a position proven equivalent by the current structure.

## 4. Recursive Insertion

Recursion expresses the BST definition directly:

```text
INSERT(node, key):
    if node is empty:
        return a new node containing key

    if key < node.key:
        node.left = INSERT(node.left, key)
    else if key > node.key:
        node.right = INSERT(node.right, key)
    else:
        handle duplicate key according to the chosen policy

    return node
```

The **base case** is an empty link. At that point the position has been determined and the node can be created. Each non-empty call descends into exactly one subtree, so call depth is proportional to the search path.

### 4.1. Implementing a Set BST: Ignore Duplicates

With **set** semantics, each key appears only once. If the key already exists, `insert` leaves the tree unchanged:

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def insert_set(node, key):
    if node is None:
        return Node(key), True

    if key < node.key:
        node.left, inserted = insert_set(node.left, key)
        return node, inserted

    if key > node.key:
        node.right, inserted = insert_set(node.right, key)
        return node, inserted

    # Equivalent key already exists: keep tree unchanged.
    return node, False


root = None
for key in (8, 3, 10, 1, 6, 14, 4, 7, 13):
    root, inserted = insert_set(root, key)

root, inserted_again = insert_set(root, 6)
print(inserted_again)  # False
```

The function returns `(root, inserted)` so the caller knows whether a new key was added. If the key is a duplicate, `inserted=False`, no node is created, and the number of distinct elements does not increase.

### 4.2. Reassigning the Root After the Call

A recursive call can create a new root if the tree was empty. Therefore, it must be reassigned:

```python
root, inserted = insert_set(root, 12)
```

If you omit the `root = ...` assignment when the tree is initially empty, the new node is not retained as the root. For a non-empty tree, calls typically return the existing subtree root after updating links.

## 5. Iterative Insertion with a Loop

The same search path can be executed iteratively, without using the call stack:

```text
INSERT_ITERATIVE(root, key):
    if root is empty:
        root = new node(key)
        return root, true

    current = root

    loop:
        if key < current.key:
            if current.left is empty:
                current.left = new node(key)
                return root, true
            current = current.left

        else if key > current.key:
            if current.right is empty:
                current.right = new node(key)
                return root, true
            current = current.right

        else:
            handle duplicate key
            return root, false
```

### 5.1. Python Implementation

```python
def insert_set_iterative(root, key):
    if root is None:
        return Node(key), True

    current = root
    while True:
        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, True
            current = current.left

        elif key > current.key:
            if current.right is None:
                current.right = Node(key)
                return root, True
            current = current.right

        else:
            return root, False
```

The iterative version creates no recursion frames proportional to height. It uses a few variables such as `current`, and optionally `parent` if the parent node needs to be manipulated. Thus, auxiliary space for the search path is `O(1)`, excluding the newly allocated node.

### 5.2. When Do You Need to Track the Parent Node?

If nodes do not store a `parent` pointer, during insertion you can track:

- `parent`: the node immediately preceding `current`.
- `side`: whether to attach as the left or right child.

In the example above, we attach the new node directly as soon as an empty child link is seen, so a separate `parent` variable is unnecessary. However, when implementing tree rotations, updating parent pointers, or deleting nodes, a parent pointer or a path stack can be useful.

## 6. Duplicate-Key Policies: Choose by Data Semantics

Before choosing a storage approach, define **what "duplicate" means**. In a BST, two keys are considered duplicates if the comparator treats them as equivalent, or according to the equality rule specified by the structure.

| Semantics | When an existing key is encountered | Nodes per equivalent key |
| --- | --- | ---: |
| Set | Ignore or raise error | 1 |
| Multiset | Increment counter | 1 |
| Map | Update value | 1 |
| One key, multiple records | Append record to a bucket/list at the node | 1 |
| Each record is a distinct entry | Use a secondary key to form a total order | Potentially many |

The policy must be applied consistently across **insert, search, delete, traversal, size, rank/select, and balancing operations** if any.

## 7. Policy A: Reject or Ignore Duplicate Keys

This is the natural choice when a BST represents a **set**:

- **Ignore:** if the key already exists, leave the tree intact and return `False`.
- **Reject:** throw an exception or return an error code so the caller knows the operation is invalid.

Both approaches preserve the invariant "each equivalent key appears at most once." They differ in the API contract.

Example:

```python
root = None
for key in (8, 3, 10, 3):
    root, inserted = insert_set(root, key)
    print(key, inserted)

# 8 True
# 3 True
# 10 True
# 3 False
```

**Do not increment `size` when ignoring a duplicate key.** If `size` counts nodes, it must always equal the number of distinct keys stored.

### 7.1. When to Ignore vs. When to Error?

- When data arrives from sources that may resend the same event (retries), ignoring duplicates makes the operation **idempotent**.
- If a duplicate indicates a business uniqueness violation, raising an error helps surface the problem early.
- If the application needs to distinguish "already existed" from "was added," return a clear boolean or enum.

## 8. Policy B: Store Occurrence Counts (Multiset)

A **multiset** allows a value to appear multiple times without creating a separate node for each occurrence. Each node stores:

- `key`: the value.
- `count`: the number of occurrences of that key.
- `left`, `right`: subtrees containing smaller/larger keys.

The ordering invariant remains strict among **distinct keys**; `count` is always a positive integer.

### 8.1. Inserting into a Multiset

```text
INSERT_MULTISET(node, key):
    if node is empty:
        return Node(key, count=1), true

    if key < node.key:
        insert into left tree
    if key > node.key:
        insert into right tree
    if equivalent:
        node.count = node.count + 1
        return node, false

    return node and whether a new distinct key was created
```

When encountering a duplicate key, **do not go left or right to create another node**. Increment `count` directly at the existing node.

### 8.2. Python Implementation

```python
class MultiNode:
    def __init__(self, key):
        self.key = key
        self.count = 1
        self.left = None
        self.right = None


def insert_multiset(node, key):
    if node is None:
        return MultiNode(key), True

    if key < node.key:
        node.left, created = insert_multiset(node.left, key)
        return node, created

    if key > node.key:
        node.right, created = insert_multiset(node.right, key)
        return node, created

    node.count += 1
    return node, False


root = None
distinct_size = 0
total_size = 0

for key in (5, 2, 8, 5, 5, 7):
    root, created = insert_multiset(root, key)
    total_size += 1
    if created:
        distinct_size += 1

print(total_size)     # 6 occurrences
print(distinct_size)  # 4 distinct keys
```

### 8.3. Two Ways to Count Size

For a multiset, distinguish:

- `total_size`: total number of occurrences, equal to the sum of `count` over all nodes.
- `distinct_size`: number of distinct keys, equal to the number of nodes.

Example with values `5, 2, 8, 5, 5, 7`:

```text
        5 (count=3)
       / \
  2 (1)   8 (1)
          /
        7 (1)

total_size    = 3 + 1 + 1 + 1 = 6
distinct_size = 4 nodes
```

If an API has only a single `len` function, decide whether it returns **occurrences** or **distinct keys**. Do not leave a `size` name ambiguous in code.

### 8.4. Deletion in a Multiset Must Respect `count`

Even though this lesson focuses on insertion, the duplicate policy must anticipate deletion:

- If `count > 1`, deleting one occurrence only decrements `count` by 1; the node stays.
- If `count == 1`, delete the node using standard BST deletion and decrement the distinct key count.
- To delete **all** occurrences, provide a separate operation that subtracts `count` from `total_size` and deletes the node.

By storing `count` in a single node, repetitions do not increase tree height. Height depends on the number of distinct keys and their insertion order, not directly on the total occurrence count.

## 9. Policy C: Update Value in a Map

A BST can store `key → value` pairs. The key determines the path; the value is retrieved or updated when the key is found.

When inserting `(key, value)`:

- If the key does not exist: create a new node.
- If the key already exists: update `value` according to policy, usually **the new value replaces the old value**.
- Do not create two nodes with the same key and do not increase the distinct key count on update.

Example:

```text
put("user-7", "active")
put("user-3", "pending")
put("user-7", "suspended")

Result:
user-3 → pending
user-7 → suspended

Number of distinct keys = 2, not 3.
```

This is the familiar map/dictionary semantics. If you want to retain a history of old values, store a list of versions or events at the node, or use a different data structure for history.

## 10. Policy D: Group Same-Key Records into a Bucket

In some applications, the primary key is not unique, yet we want to query all records by that key. We can use one node per distinct key and store a list of records:

```text
                 "team-A"
                    |
             ┌──────┴──────┐
             ▼             ▼
          record 1      record 2
             |
          record 3

The BST node locates "team-A";
the bucket holds records sharing the key.
```

Examples:

- Key is a department ID; the bucket is the list of employees in that department.
- Key is a date; the bucket is the events occurring on that day.
- Key is a group name; the bucket is multiple records in that group.

Looking up the key still follows tree height `O(h)`. Retrieving **all records** additionally requires iterating the bucket, taking `O(k)` where `k` is the number of records in the bucket. Appending a record can be `O(1)` if added to the head/end of a list, or have another cost if ordering within the bucket must be maintained.

## 11. Policy E: Store Duplicate Nodes on One Side

Some introductory tutorials specify:

- If `key < node.key`, go left.
- If `key >= node.key`, go right.

Or the opposite rule: equal keys always go left. This maintains a consistent insertion rule in a **non-rotating BST** if the invariant is stated accordingly:

- Right-duplicates policy: all keys on the left are smaller than the node's key; all keys on the right are greater than or equal to the node's key.
- Left-duplicates policy: all keys on the left are smaller than or equal to the node's key; all keys on the right are greater than the node's key.

### 11.1. Example: Equal Keys Always Go Right

```text
Insert 5, 3, 5, 7 sequentially:

        5
       / \
      3   5
           \
            7
```

The second `5` is placed in the right subtree. Searching for `5` may stop at the first node; if you need to find **all** `5`s, you must continue examining regions that may hold equivalent keys.

### 11.2. Limitation When the Tree Uses Rotations

The rule "equal keys are always on the right" is **not automatically preserved across tree rotations**.

Example:

```text
Before left rotation:

    5
     \
      5

After left rotation:

      5
     /
    5
```

The equal key has moved to the **left** of the new node. Therefore, the strict invariant "duplicates may only lie on the right" is broken, even though the inorder sequence remains non-decreasing.

When using AVL, Red–Black Trees, or other self-balancing BSTs, more robust choices are:

1. **Aggregate `count`** for duplicate keys in a single node.
2. **Group into a bucket** of records with the same key.
3. Use a **composite key** with a unique secondary component so every node has a strict order.

If you still store equal keys as separate nodes and allow rotations, you must choose an invariant compatible with rotations (such as allowing equality on both sides while ensuring non-decreasing inorder), and design `search`, `delete`, `rank`, and `select` around that invariant. Never adopt a one-sided duplicate rule and assume it stays true after rebalancing.

## 12. Composite Keys to Keep Every Record Distinct

When each record needs its own node, you can construct a sort key:

\[
composite(record)=(record.primary\_key,\ record.unique\_id).
\]

Compare lexicographically as a pair:

1. Compare the primary key.
2. If primary keys are equivalent, compare the unique ID.

Example:

```text
(5, 101) < (5, 205) < (5, 310) < (8, 120)
```

The BST now stores **distinct composite keys**, so the strict invariant holds:

- Left is smaller than the current key pair.
- Right is greater than the current key pair.

To find all records with primary key `5`, you can query the range:

```text
(5, -∞) ... (5, +∞)
```

or use two bound searches (`lower_bound`/`upper_bound`) if the BST supports range queries. This suits balanced trees that need to keep every record separate, though it requires a unique ID and querying by primary key may need to traverse a range of `k` records.

**Do not use insertion order or memory addresses as tie-breakers if they are unstable across the data lifecycle.** A unique, immutable, clearly ordered ID is much easier to control.

## 13. Comparing Duplicate-Key Policies

| Policy | Nodes per equivalent key | `size` should count | Finding all occurrences | Best suited for |
| --- | ---: | --- | --- | --- |
| Reject/ignore | 1 | Distinct keys | Not applicable | Sets, unique keys |
| Count | 1 | Distinguish total count vs. node count | Read `count` | Multisets |
| Update value | 1 | Distinct keys | Only current value exists | Maps |
| Bucket/list | 1 | Keys or records, per API | Iterate bucket | One key, many records |
| Composite key | Many | Number of records | Range query by primary key | Keeping individual records with tree balancing |
| One-sided duplicate nodes | Many | Number of nodes | May need to visit multiple branches | Simple non-rotating BSTs, if rule is documented |

**Reasonable defaults:**

- Set: reject or ignore.
- Multiset: use `count`.
- Map: update value.
- Balanced tree storing multiple records with the same primary key: bucket or composite key.

Storing duplicate keys as multiple separate nodes without a clear rule often complicates lookup and deletion, and can skew the tree quickly.

## 14. Time and Space Cost of Insertion

Let:

- `n`: number of distinct keys (or number of nodes, depending on policy).
- `h`: tree height measured in edges.

A single insertion follows **one path from the root down to an empty slot or equivalent key**. Therefore:

\[
T_{insert}=O(h+1).
\]

Written simply as `O(h)` when the tree is non-empty and `h` is sufficiently large.

| Tree shape | Height | Insertion/lookup |
| --- | --- | --- |
| Balanced tree | `O(log n)` | `O(log n)` |
| Skewed chain | `O(n)` | `O(n)` |
| Empty tree | 0 edges, no root | Inserting new root `O(1)` |

### 14.1. Expected Time vs. Worst Case

If keys are inserted in a suitably random order without an adversary, a BST typically has expected height `O(log n)`. However, **a plain BST is not self-balancing**.

Inserting an ascending sequence:

```text
1, 2, 3, 4, 5

1
 \
  2
   \
    3
     \
      4
       \
        5
```

creates a chain tree with `h=n-1`; total time to insert the whole sequence is:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=O(n^2).
\]

With an AVL or Red–Black Tree, insertion incurs extra cost to update height/metadata and perform rotations, but the tree stays balanced so key operations guarantee `O(log n)` in the worst case.

### 14.2. Memory

- **New node:** `O(1)` memory per distinct key.
- **Recursive insertion:** `O(h+1)` auxiliary call stack.
- **Iterative insertion:** `O(1)` auxiliary variables if not storing the path; may need `O(h)` if using a path stack for balancing or updating ancestors.
- **Count:** each node adds one `count` field, i.e., `O(1)` metadata per distinct key.
- **Bucket:** additional memory proportional to the number of duplicate records in the bucket.

If a multiset has `N` occurrences across only `d` distinct keys, storing `count` uses `O(d)` nodes rather than `O(N)` nodes, aside from the memory of the keys themselves and metadata.

## 15. Search Must Follow the Same Duplicate Policy

For a unique-key BST, search is:

```text
SEARCH(node, key):
    if node is empty:
        return NOT_FOUND
    if key < node.key:
        return SEARCH(node.left, key)
    if key > node.key:
        return SEARCH(node.right, key)
    return node
```

With **count**, search stops at the equivalent node and returns `count`.

With **map**, search stops at the equivalent node and returns `value`.

With **bucket**, search returns the bucket or an iterator over the records.

With **multi-sided duplicate nodes**, searching for one key can stop at the first equivalent node; finding all occurrences requires continuing through branches that may contain equal keys under a non-strict invariant. This can cost more than a single `O(h)` path.

### 15.1. Example: Looking Up `count`

```python
def find_node(root, key):
    current = root
    while current is not None:
        if key < current.key:
            current = current.left
        elif key > current.key:
            current = current.right
        else:
            return current
    return None


node = find_node(root, 5)
if node is not None:
    print(node.count)
```

The lookup snippet above uses `MultiNode` from the multiset section. Do not use it directly on set BST nodes if the `Node` class has no `count` field.

## 16. Checking the BST Invariant After Insertion

A good check does not merely compare a node with its direct children. It passes **lower and upper bounds** down from ancestors:

```text
VALIDATE(node, lower, upper):
    if node is empty:
        return true
    if lower exists and node.key <= lower:
        return false
    if upper exists and node.key >= upper:
        return false
    return VALIDATE(node.left, lower, node.key)
       and VALIDATE(node.right, node.key, upper)
```

This is a validator for a **unique-key, strictly ordered BST**. For a count-based multiset, keys remain strict across nodes; `count` must be positive. For composite keys, compare key pairs. For a one-sided duplicate policy, boundary conditions must be adjusted accordingly.

### 16.1. Python Validator Implementation

```python
def is_valid_bst(root):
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
```

This example uses `None` to indicate unbounded, so **it does not support `None` as a key**. A general implementation can use a dedicated sentinel. It also assumes the key type supports consistent comparison.

### 16.2. Checking Inorder Sequence

For a unique-key BST, inorder must yield a strictly increasing sequence:

```python
def inorder_values(node, output):
    if node is None:
        return
    inorder_values(node.left, output)
    output.append(node.key)
    inorder_values(node.right, output)


values = []
inorder_values(root, values)
assert all(values[i - 1] < values[i] for i in range(1, len(values)))
```

For a multiset storing `count`, inorder over distinct keys is also strictly increasing; to emit all occurrences, repeat `key` `count` times. For trees allowing duplicate keys in multiple nodes, inorder is generally only **non-decreasing**, not necessarily strictly increasing.

## 17. Applications and Policy Selection Examples

### 17.1. Storing a List of Unique Product Codes

If product codes are unique keys, the BST has set or map semantics:

- Insert an absent code: add a node.
- Insert an existing code: reject or update attributes per the API contract.
- Never create a second node just because the same code was submitted again.

### 17.2. Counting Word Frequencies

A word appears multiple times in a text:

- Use `key = word`.
- Each node stores `count`.
- When an existing word is seen again, increment `count`.
- Inorder traversal can output words in lexicographical order, given an appropriate comparator.

If you only need frequency counts without ordered queries, a hash map is usually simpler and faster in expectation; a BST is useful when range queries or ordered traversal are needed.

### 17.3. Storing Multiple Events with the Same Timestamp

If timestamps can collide:

- Use timestamp as key with a bucket holding the events; or
- Use `(timestamp, event_id)` as key if each event needs its own position and time-range queries.

Do not put all duplicate timestamps to the right in a self-balancing tree and assume that rule remains preserved after rotations.

### 17.4. Choosing a BST vs. Another Structure

| Requirement | Structure to consider | Reason |
| --- | --- | --- |
| Unique membership, no order needed | Hash set | Expected `O(1)` lookup |
| Key–value, no order needed | Hash map | Convenient key-based updates |
| Ascending traversal, bounds, and ranges | Balanced BST | Maintains ordering |
| Retrieving highest-priority item | Heap | Efficient min/max extraction |
| Index-based access | Array or indexed structure | Standard BSTs do not have `O(1)` index access |
| FIFO/LIFO | Queue/stack | Clearer operation semantics |

A BST is generally suitable when **key ordering is part of the requirement**. If you only need membership checks, do not default to an unbalanced plain BST.

## 18. Common Mistakes

### Mistake 1 — Comparing Keys Only with the Direct Parent

A key can satisfy its parent yet violate a bound from an ancestor. Use lower/upper intervals to validate the entire tree.

### Mistake 2 — Forgetting to Reassign the Root

When the tree is empty, `insert` returns the new node as the root. Ignoring the return value leaves the tree empty.

### Mistake 3 — Treating an Existing-Key Update as Adding a New Node

In a map, updating a value must not increment the distinct key count. In a set, inserting an existing key must report a duplicate or ignore it. In a multiset, increment `count` without increasing node count.

### Mistake 4 — Leaving `size` Undefined

For a multiset, `size` could mean total occurrences or distinct keys. Name them explicitly as `total_size` and `distinct_size`.

### Mistake 5 — Mixing `count` with Multiple Duplicate Nodes

If you already store `count` at one node, do not create another node with an equivalent key in a subtree. The two representations have different invariants and search/delete algorithms.

### Mistake 6 — One-Sided Duplicate Rule Incompatible with Rotations

A left rotation can move an equal key from the right to the left. Use `count`, buckets, or composite keys when a self-balancing BST is needed.

### Mistake 7 — Assuming a BST Self-Balances

A plain BST can turn into a chain when sorted data is inserted. To guarantee worst-case `O(log n)`, you need AVL, Red–Black Trees, or an equivalent balancing mechanism.

### Mistake 8 — Inconsistent Key Comparisons

If the comparator changes or lacks a proper total order, the same key can take different branches across operations. Define clear equality/ordering rules.

### Mistake 9 — Using `==` Instead of the Comparator's Equivalence Relation

For custom key types, a comparator may treat two objects as equivalent even if their identities differ. The duplicate policy must be based on the relation the BST actually uses.

### Mistake 10 — Not Checking Special Keys

`NaN`, incomparable types, or keys that mutate can break the invariant. Reject or normalize them before insertion.

### Mistake 11 — Thinking Finding All Duplicate Records Takes Only One Lookup

A single key lookup may return one node, but if duplicate keys live across multiple nodes, you must traverse the equivalent region or use a bucket/composite key.

### Mistake 12 — Requiring Strictly Increasing Inorder on a Tree with Duplicate Keys

If the tree allows multiple nodes with the same key, inorder may only be non-decreasing. Tests must match the duplicate policy.

## 19. Self-Check Exercises

**Exercise 1 — Trace Insertion.** Starting from an empty BST, insert `8, 3, 10, 1, 6, 14, 4, 7, 13` sequentially. Draw the final tree. Then insert `5`; record the comparison path and the new node's position.

**Exercise 2 — Count Comparisons.** On the tree in Exercise 1 before inserting `5`, which nodes must be compared against? If `12` is inserted, which nodes does the search path visit?

**Exercise 3 — Set Policy.** Insert the sequence `4, 2, 4, 6, 2, 4` into a set BST. How many nodes are there at the end? Which insertions return `inserted=False`?

**Exercise 4 — Multiset Policy.** For the sequence in Exercise 3, draw the tree storing `count`. Compute `total_size` and `distinct_size`.

**Exercise 5 — Map Update.** Call `put("A", 10)`, `put("B", 20)`, `put("A", 30)`. How many distinct keys are there? What is the value of `"A"`? Why does the last call not create a new node?

**Exercise 6 — One-Sided Duplicate Nodes.** If equal keys always go right, what height in edges does inserting `5, 5, 5, 5` produce? Why can this policy skew the tree?

**Exercise 7 — Rotations.** Draw a left rotation for two nodes with keys `5` and `5`. Does the invariant "duplicates only lie on the right" still hold? Propose an alternative policy suitable for AVL.

**Exercise 8 — Composite Keys.** Construct composite keys for three records with `timestamp=100` and IDs `12, 7, 19`. Order the pairs and describe how to retrieve all events with timestamp 100.

**Exercise 9 — Complexity Analysis.** A BST has `n` nodes and height `h`. Analyze recursive insertion for time and auxiliary space; compare with iterative insertion.

**Exercise 10 — Sorted Sequence.** Insert `1, 2, 3, 4, 5, 6` into a plain BST. Draw the shape and compute the total number of key comparisons if each insertion starts from the root.

**Exercise 11 — Invariant Check.** A tree has root `10`, left child `5`, right child `15`, yet node `12` sits in the left subtree of `5`. Why might checking only direct parents miss the error? Which bound is violated?

**Exercise 12 — Choosing a Structure.** Three requirements: (a) a set of unique codes, no order needed; (b) counting value frequencies; (c) storing multiple events with the same timestamp and running time-range queries. Choose a BST policy or alternative structure for each case.

### Selected Answer Hints

- **Exercise 1:** before inserting 5, the path is `8 → 3 → 6 → 4 → right`; node 5 is attached as the right child of 4.
- **Exercise 3:** there are 3 distinct nodes `4, 2, 6`; the second `4`, second `2`, and third `4` are duplicates.
- **Exercise 4:** `4(count=3)` is root, `2(count=2)` on the left, `6(count=1)` on the right; `total_size=6`, `distinct_size=3`.
- **Exercise 5:** 2 distinct keys; `"A"` has value 30.
- **Exercise 6:** 3 edges; every new key continues right, forming a chain.
- **Exercise 7:** after left rotation, the old node 5 sits to the left of the new node 5; the right-only duplicate invariant is broken. Use `count` or composite keys.
- **Exercise 8:** ordered pairs `(100,7) < (100,12) < (100,19)`; use two bounds on the primary key range or traverse the region with timestamp 100.
- **Exercise 9:** both take `O(h+1)` time; recursion uses `O(h+1)` call stack, iteration uses `O(1)` auxiliary variables if not storing the path.
- **Exercise 10:** chain tree of height 5; total comparisons when inserting six keys in ascending order is `0+1+2+3+4+5=15`.
- **Exercise 11:** 12 is not smaller than 10; it violates the upper bound 10 of the entire left tree, even though it may be greater than its direct parent 5.
- **Exercise 12:** set uses ignore/reject duplicates; frequency uses multiset count or hash map; events use buckets or `(timestamp, id)` keys in a balanced BST.

## 20. Summary

BST insertion starts at the root, compares keys, and goes left or right until reaching an empty slot; the new node is attached at a leaf to preserve the **ordering invariant of all ancestors**. One insertion costs `O(h+1)` in height: balanced trees can achieve `O(log n)`, while plain BSTs can degenerate into chains and cost `O(n)`. Duplicate keys must be handled according to data semantics: **set** ignores/rejects, **multiset** increments count, **map** updates value, **bucket** groups multiple records, or **composite keys** distinguish each record. Pushing equal keys to one side can be broken by self-balancing rotations; choose a duplicate representation compatible with the invariant and all future operations.
