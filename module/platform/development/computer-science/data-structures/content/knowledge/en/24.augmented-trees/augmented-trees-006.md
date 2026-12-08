# Search Trees with Subtree Sums, Extrema, or Aggregate Data

A binary search tree normally stores keys at each node and uses BST ordering to search, insert, or delete. We can make the tree answer many more questions by storing **aggregate information for the entire subtree** at each node. For example, each node can store the element count, sum of values, minimum/maximum value, or the length of the key span covered by the subtree.

This extension is called an **augmented search tree**. The core idea is that a node's metadata is computed from the metadata of its two subtrees and the data at the node itself. Whenever structure changes, we recompute metadata at affected nodes. With balanced trees like AVL or Red-Black Trees, maintaining metadata usually takes only O(1) per node along the update path, so operations still preserve O(log n).

This lesson belongs to the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the emphasis is on **invariants, operations, and time/space complexity**. This lesson presents augmentation principles, how to maintain sum/min/max/size, the impact of AVL rotations, rank/kth and key-range aggregate queries, along with a Python implementation with a validator.

## 1. What is an augmented search tree?

An augmented search tree preserves the search invariant of its base tree and adds metadata at each node.

For a node x:

- **key**: key used to locate the node in BST order.
- **value**: data attached to the key.
- **left**, **right**: left and right subtrees.
- **metadata**: information computed from node x and its two subtrees.

For example, if each node stores the sum of values in its subtree:

~~~text
                 key=8, value=80
                 sum=380
                 /          \
        key=3, value=30    key=12, value=120
             sum=90             sum=290
            /    \              /     \
       key=1    key=5       key=10   key=14
       sum=10   sum=50      sum=100  sum=140
~~~

The sum at node 8 equals the value at that node plus the sums of its two subtrees. Thus, when a query needs the entire subtree, we read the metadata in O(1) instead of traversing every node.

### 1.1. Metadata differs from search keys

The key determines a node's position in the BST. Metadata describes the set of elements residing in the subtree.

For example:
- key can be a product ID.
- value can be product revenue.
- size is the number of products in the subtree.
- total is total revenue.
- min_value/max_value is the minimum/maximum revenue in the subtree.

Never use total to decide whether to go left or right during a key search. Metadata supports additional queries, while BST ordering still relies on key.

## 2. General formula for maintaining metadata

Let A(x) be the metadata of the subtree rooted at x. We want a formula:

\[
A(x)=F(A(x.left), contribution(x), A(x.right)).
\]

In many cases, F is built from an associative combine operation. For example, with sum:

\[
sum(x)=sum(x.left)+value(x)+sum(x.right).
\]

With size:

\[
size(x)=size(x.left)+1+size(x.right).
\]

With min/max:

\[
min(x)=min(min(x.left),value(x),min(x.right)).
\]

\[
max(x)=max(max(x.left),value(x),max(x.right)).
\]

We use identity values for an empty tree:
- size(empty) = 0.
- sum(empty) = 0.
- min(empty) = +∞.
- max(empty) = -∞.

In practical code, empty min/max can be represented as None rather than infinity to support a wider variety of value types.

### 2.1. Why is an associative combine operation useful?

An associative combine operation means:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Sum, min, max, gcd, xor, and string concatenation are all associative (for the corresponding data types and operations). When a tree changes shape due to rotations or restructuring, inorder sequence remains unchanged; we can recompute the summary from left to right regardless of how elements are grouped.

If the aggregate is a tuple, combine is applied field by field:
- count: add.
- sum: add.
- min_value: take min.
- max_value: take max.

Each field needs clear identity and combine rules.

### 2.2. Augmentation principles

Useful metadata typically satisfies three conditions:

1. It can be computed from the metadata of the two subtrees and the data at the node.
2. It can be updated in O(1) once the metadata of both children is known.
3. It answers the desired query or helps skip part of the tree.

If computing metadata requires traversing the entire subtree after every change, augmentation can push update operations up to O(n), losing the benefit of a balanced tree.

## 3. Common types of metadata

| Metadata | Meaning at node | Formula |
| --- | --- | --- |
| size | Number of nodes in subtree | size(L) + 1 + size(R) |
| sum | Sum of values | sum(L) + value + sum(R) |
| min_value | Minimum value | min(min(L), value, min(R)) |
| max_value | Maximum value | max(max(L), value, max(R)) |
| min_key | Minimum key in subtree | min_key(L), if L exists; else key |
| max_key | Maximum key in subtree | max_key(R), if R exists; else key |
| height | Subtree height | 1 + max(height(L), height(R)) |
| max_endpoint | Largest right endpoint | max(endpoint, max_endpoint(L), max_endpoint(R)) |

A tree can store multiple metadata fields simultaneously. The pull cost stays O(1) if the number of fields is fixed and each combine is O(1).

### 3.1. Why store min_key and max_key?

A BST already has key ordering, so a subtree's min_key is its leftmost node and max_key is its rightmost node. Those two values can be found by walking down the left/right branches, but if range queries are frequent, pre-storing them allows quickly checking the key span covered by a subtree.

For a half-open key query [low, high):
- If max_key < low or min_key >= high, the subtree lies completely outside the query.
- If low <= min_key and max_key < high, the entire subtree lies inside the query; use the node's summary immediately.
- If it only partially overlaps, continue checking both subtrees and the current node.

Because AVL has O(log n) height, only subtrees crossing the two query boundaries need to be expanded; subtrees wholly inside the interval take their summary directly.

## 4. The pull function: updating metadata from two subtrees

We usually encapsulate metadata recomputation in a pull or update function.

Pseudocode:

~~~text
pull(x):
    if x is empty:
        return

    x.size = size(x.left) + 1 + size(x.right)
    x.sum = sum(x.left) + x.value + sum(x.right)
    x.min_value = min(min_value(x.left), x.value, min_value(x.right))
    x.max_value = max(max_value(x.left), x.value, max_value(x.right))
    x.min_key = min_key(x.left) if present, else x.key
    x.max_key = max_key(x.right) if present, else x.key
    x.height = 1 + max(height(x.left), height(x.right))
~~~

Pull only needs to read the metadata of the two children and the value/key of the current node. Hence the cost is O(1).

### 4.1. When must pull be called?

Call pull after:
- Inserting a new node and unwinding recursion.
- Deleting a node and reattaching subtrees.
- Changing the value at a key.
- Performing a left/right rotation.
- Merging or splitting trees in structures supporting those operations.

There is no need to recompute metadata for every node. Only nodes along the update path and nodes participating in rotations are affected.

### 4.2. Pull order after rotation

For a right rotation at y:

~~~text
        y                 x
       / \               / \
      x   C     ->      A   y
     / \                   / \
    A   B                 B   C
~~~

After rotation:
- y's subtrees have changed, so pull(y) first.
- Then x becomes the new root with y as its child, so pull(x).

If pull(x) is called before pull(y), x's size or sum will read stale metadata from y and become wrong.

## 5. The base tree needs balancing

Augmentation does not balance a tree on its own. If an unbalanced BST is used, metadata may remain accurate, yet search/insert/delete still have O(n) worst-case complexity.

Common choices:
- **AVL Tree:** maintains a height difference of at most 1 between two subtrees; has O(log n) worst-case.
- **Red-Black Tree:** maintains color rules for O(log n) height.
- **Treap:** uses random priorities; operations take O(log n) expected time, O(n) worst-case.
- **B-tree/B+ tree:** suited for external storage and database systems; can be augmented as needed.

This lesson uses AVL for illustration because its height has an O(log n) worst-case guarantee. The pull and metadata principles also apply to Red-Black Trees or treaps if updates are called properly after restructuring.

## 6. AVL rotations must preserve both types of invariants

AVL has two groups of invariants:
1. BST ordering by key.
2. Balance factor of each node in {-1,0,1}.

When adding metadata, we must also preserve:
3. Metadata at each node matches its current subtree.

Rotations preserve inorder sequence, so BST ordering is preserved. However, node shapes and subtrees change; metadata must be recomputed in bottom-up order.

### 6.1. Left rotation

~~~text
    x                    y
   / \                  / \
  A   y       ->       x   C
     / \              / \
    B   C            A   B
~~~

Steps:
1. y = x.right.
2. Take B = y.left.
3. Attach y.left = x.
4. Attach x.right = B.
5. Pull(x).
6. Pull(y).
7. Return y as the new root of the subtree.

### 6.2. Right rotation

~~~text
        y                x
       / \              / \
      x   C    ->      A   y
     / \                  / \
    A   B                B   C
~~~

Perform symmetrically, still pulling the node pushed downward first and the new root second.

### 6.3. Balancing cases

AVL has four imbalance forms after insert/delete:
- LL: right rotation.
- RR: left rotation.
- LR: left rotation at left child, then right rotation.
- RL: right rotation at right child, then left rotation.

Because each single rotation pulls the two involved nodes, double rotations just need to invoke the single rotations in the proper order. Metadata will be updated at each step.

## 7. Python implementation: augmented AVL

The example below stores:
- size: node count.
- total: sum of values.
- min_value and max_value: value extrema.
- min_key and max_key: subtree key bounds.
- height: height for AVL balancing.

Each key is unique; inserting an existing key updates its value. Keys and values in the example are numbers so comparison and addition make sense.

~~~python
class Node:
    __slots__ = (
        "key", "value", "left", "right", "height",
        "size", "total", "min_value", "max_value",
        "min_key", "max_key",
    )

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.size = 1
        self.total = value
        self.min_value = value
        self.max_value = value
        self.min_key = key
        self.max_key = key


class AugmentedAVL:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return 0 if node is None else node.height

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @staticmethod
    def _balance(node):
        if node is None:
            return 0
        return (
            AugmentedAVL._height(node.left)
            - AugmentedAVL._height(node.right)
        )

    @classmethod
    def _pull(cls, node):
        if node is None:
            return

        left = node.left
        right = node.right

        node.height = 1 + max(
            cls._height(left),
            cls._height(right),
        )
        node.size = 1 + cls._size(left) + cls._size(right)
        node.total = (
            node.value + cls._total(left) + cls._total(right)
        )

        node.min_value = node.value
        node.max_value = node.value

        if left is not None:
            node.min_value = min(node.min_value, left.min_value)
            node.max_value = max(node.max_value, left.max_value)

        if right is not None:
            node.min_value = min(node.min_value, right.min_value)
            node.max_value = max(node.max_value, right.max_value)

        node.min_key = (
            left.min_key if left is not None else node.key
        )
        node.max_key = (
            right.max_key if right is not None else node.key
        )

    @classmethod
    def _rotate_right(cls, y):
        x = y.left
        middle = x.right

        x.right = y
        y.left = middle

        # Node pushed down is updated first.
        cls._pull(y)
        cls._pull(x)
        return x

    @classmethod
    def _rotate_left(cls, x):
        y = x.right
        middle = y.left

        y.left = x
        x.right = middle

        cls._pull(x)
        cls._pull(y)
        return y

    @classmethod
    def _rebalance(cls, node):
        if node is None:
            return None

        cls._pull(node)
        balance = cls._balance(node)

        # Left-heavy.
        if balance > 1:
            if cls._balance(node.left) < 0:
                node.left = cls._rotate_left(node.left)
            return cls._rotate_right(node)

        # Right-heavy.
        if balance < -1:
            if cls._balance(node.right) > 0:
                node.right = cls._rotate_right(node.right)
            return cls._rotate_left(node)

        return node

    def _insert(self, node, key, value):
        if node is None:
            return Node(key, value)

        if key < node.key:
            node.left = self._insert(node.left, key, value)
        elif key > node.key:
            node.right = self._insert(node.right, key, value)
        else:
            # Policy: duplicate key updates value.
            node.value = value

        return self._rebalance(node)

    def insert(self, key, value):
        self.root = self._insert(self.root, key, value)

    @staticmethod
    def _minimum_node(node):
        while node.left is not None:
            node = node.left
        return node

    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, removed = self._delete(node.left, key)
        elif key > node.key:
            node.right, removed = self._delete(node.right, key)
        else:
            removed = True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            # Replace with inorder successor, then delete successor on the right.
            successor = self._minimum_node(node.right)
            node.key = successor.key
            node.value = successor.value
            node.right, _ = self._delete(
                node.right, successor.key
            )

        if not removed:
            return node, False

        return self._rebalance(node), True

    def delete(self, key):
        self.root, removed = self._delete(self.root, key)
        return removed

    def get(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return node.value
            if key < node.key:
                node = node.left
            else:
                node = node.right

        raise KeyError(key)

    def rank(self, key):
        # Number of keys smaller than key.
        result = 0
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += 1 + self._size(node.left)
                node = node.right

        return result

    def kth(self, index):
        # Element at rank index, 0-indexed.
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index must be an integer")

        if not 0 <= index < self._size(self.root):
            raise IndexError("rank outside tree")

        node = self.root
        k = index

        while node is not None:
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.key, node.value
            else:
                k -= left_size + 1
                node = node.right

        raise AssertionError("inconsistent size metadata")

    @staticmethod
    def _empty_summary():
        return (0, 0, None, None)

    @staticmethod
    def _combine_summary(a, b):
        if a[0] == 0:
            return b
        if b[0] == 0:
            return a

        return (
            a[0] + b[0],
            a[1] + b[1],
            min(a[2], b[2]),
            max(a[3], b[3]),
        )

    @classmethod
    def _node_summary(cls, node):
        return (
            node.size,
            node.total,
            node.min_value,
            node.max_value,
        )

    @classmethod
    def _range_summary(cls, node, low, high):
        if node is None:
            return cls._empty_summary()

        # Subtree lies completely outside [low, high).
        if node.max_key < low or node.min_key >= high:
            return cls._empty_summary()

        # Subtree lies completely inside [low, high).
        if low <= node.min_key and node.max_key < high:
            return cls._node_summary(node)

        result = cls._range_summary(node.left, low, high)

        if low <= node.key < high:
            current = (
                1, node.value, node.value, node.value
            )
            result = cls._combine_summary(result, current)

        right_result = cls._range_summary(node.right, low, high)
        return cls._combine_summary(result, right_result)

    def range_summary(self, low, high):
        # Half-open interval: low <= key < high.
        if high <= low:
            return self._empty_summary()
        return self._range_summary(self.root, low, high)

    def range_sum(self, low, high):
        return self.range_summary(low, high)[1]

    def items(self):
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

    def validate(self):
        seen = set()

        def visit(node, lower, upper):
            if node is None:
                return {
                    "height": 0,
                    "size": 0,
                    "total": 0,
                    "min_value": None,
                    "max_value": None,
                    "min_key": None,
                    "max_key": None,
                }

            identity = id(node)
            if identity in seen:
                return None
            seen.add(identity)

            if lower is not None and not lower < node.key:
                return None
            if upper is not None and not node.key < upper:
                return None

            left = visit(node.left, lower, node.key)
            if left is None:
                return None

            right = visit(node.right, node.key, upper)
            if right is None:
                return None

            expected_height = 1 + max(
                left["height"], right["height"]
            )
            expected_size = 1 + left["size"] + right["size"]
            expected_total = (
                node.value + left["total"] + right["total"]
            )

            values = [node.value]
            if left["size"]:
                values.extend([
                    left["min_value"], left["max_value"]
                ])
            if right["size"]:
                values.extend([
                    right["min_value"], right["max_value"]
                ])

            expected_min_value = min(values)
            expected_max_value = max(values)
            expected_min_key = (
                left["min_key"] if left["size"] else node.key
            )
            expected_max_key = (
                right["max_key"] if right["size"] else node.key
            )

            if abs(left["height"] - right["height"]) > 1:
                return None
            if node.height != expected_height:
                return None
            if node.size != expected_size:
                return None
            if node.total != expected_total:
                return None
            if node.min_value != expected_min_value:
                return None
            if node.max_value != expected_max_value:
                return None
            if node.min_key != expected_min_key:
                return None
            if node.max_key != expected_max_key:
                return None

            return {
                "height": expected_height,
                "size": expected_size,
                "total": expected_total,
                "min_value": expected_min_value,
                "max_value": expected_max_value,
                "min_key": expected_min_key,
                "max_key": expected_max_key,
            }

        return visit(self.root, None, None) is not None
~~~

### 7.1. Meaning of the fields in the implementation

**size**, **total**, **min_value**, **max_value**, **min_key**, **max_key** all describe the subtree of the current node. They are not private data of the node alone.

When insert or delete modifies a subtree, **_rebalance** calls **_pull** before checking the balance factor. If rotation is needed, the rotation function calls **_pull** again in order from the node pushed downward to the new root.

### 7.2. Duplicate-key policy

The example uses unique keys:
- Inserting a new key: creates a node.
- Inserting an existing key: updates value without incrementing size.
- Deleting a missing key: returns False.

If a problem needs multiple records with the same key, a list/count can be stored at the node or a composite key (key, unique_id) can be used. Then metadata must count the actual number of records if size means record count rather than node count.

## 8. Rank and kth queries using size

The size metadata allows finding ranks without an inorder traversal of the whole tree.

**rank(k)** is the number of keys smaller than k:
- If k <= node.key, the answer lies in the left subtree.
- If k > node.key, all nodes on the left and the current node are smaller than k; add size(left)+1 and go right.

**kth(i)** returns the element with rank i, 0-indexed:
- If i < size(left), go left.
- If i = size(left), the current node is the result.
- If i > size(left), subtract size(left)+1 and go right.

With AVL, both operations are O(log n) worst-case.

### 8.1. Example

A tree has keys 1, 3, 5, 8, 10, 12:

| Query | Result |
| --- | --- |
| rank(8) | 3 |
| rank(9) | 4 |
| kth(0) | 1 |
| kth(3) | 8 |
| kth(5) | 12 |

Without storing size, finding kth might require an O(n) inorder traversal. With size, each step eliminates an entire subtree.

## 9. Sum and extremum queries over a key range

Suppose each key has a numeric value. We want to obtain the summary of all keys in the half-open interval [low, high):

- count: number of keys in the interval.
- sum: sum of values.
- min_value: minimum value.
- max_value: maximum value.

If every node in the interval were visited, the cost would be O(k), where k is the number of returned nodes. However, subtree metadata lets us fetch the summary of an entire subtree in O(1) when the subtree's key span lies wholly inside the query.

### 9.1. Three cases when examining a subtree

For node x:
1. If max_key(x) < low or min_key(x) >= high, the subtree does not intersect the interval; return the empty summary.
2. If low <= min_key(x) and max_key(x) < high, the subtree lies wholly inside the interval; return x's metadata.
3. Otherwise, examine the left subtree, node x, and the right subtree.

Because AVL has O(log n) height, only subtrees crossing the low and high boundaries need expanding; subtrees completely inside the interval are summarized immediately. Thus, the summary query has O(log n) worst-case complexity in this structure.

### 9.2. Example computing sum and extrema

Suppose the data is:

~~~text
key:   1   3   5   8   10  12  14
value: 10  30  50  80  100 120 140
~~~

Query [3,13) includes keys 3, 5, 8, 10, 12:

- count = 5.
- sum = 30+50+80+100+120 = 380.
- min_value = 30.
- max_value = 120.

If a subtree containing keys 8, 10, 12 lies wholly inside the segment, we use that subtree's summary without traversing the three individual nodes.

## 10. Other aggregate types and application examples

### 10.1. Sum, count, and average

Store the pair (sum, count). The average is computed at query time:

\[
average=\frac{sum}{count}.
\]

Do not store average separately and take the mean of the two subtrees' averages, because the two subtrees can have different numbers of elements.

### 10.2. Maximum endpoint in an interval tree

An interval tree can store segments [start,end] ordered by start. At each node, store:

\[
maxEnd(x)=\max(end(x),maxEnd(left),maxEnd(right)).
\]

When searching for a segment that might intersect [a,b], a subtree's maxEnd tells us whether any segment extends far enough to intersect. This is an example of augmentation turning metadata into a branch-pruning condition.

### 10.3. Prefix sums and counts by order

If storing size and sum, we can compute:
- Number of elements smaller than key.
- Sum of values of keys smaller than key.
- Sum of values over a range as prefixSum(high) - prefixSum(low), if bounds are defined consistently.

### 10.4. Hash or signature of a subtree

We can store a hash combined from the left hash, key/value, and right hash to quickly compare subtree contents or assist change detection. However, hashes have collision probabilities; they do not replace exact comparison if absolute correctness is required.

## 11. When does metadata break?

Common bugs arise when an operation updates links but forgets to recompute summaries:

- After rotation, the new root keeps an old size.
- After deleting a two-child node, the successor's value is copied, yet total does not change.
- After updating a value, min/max still hold old values.
- After modifying a subtree, min_key/max_key are no longer accurate.
- After inserting a duplicate key, size is incremented even though node count did not change.

A tree can still search properly by BST order while returning wrong range_sum or kth. Therefore, the validator must check both structure and metadata, not just inorder order.

## 12. Complexity

With an AVL tree having n nodes and a fixed number of metadata fields:

| Operation | Worst-case complexity |
| --- | --- |
| Search | O(log n) |
| Insert/update value | O(log n) |
| Delete | O(log n) |
| Pull at one node | O(1) |
| One rotation | O(1) |
| Rank | O(log n) |
| Kth | O(log n) |
| Range summary using min_key/max_key | O(log n) |
| Inorder traversal | O(n) |
| Memory | O(n) |

If combining metadata takes C, the update cost can be O(C log n). If metadata is a k-dimensional vector with fixed k, C=O(k), so it remains O(log n) with respect to n.

If using a treap instead of AVL, operations are typically O(log n) expected time but O(n) worst-case. Augmentation does not alter the balance guarantees of the underlying structure.

## 13. Testing against a reference model

Use a Python dictionary as the reference model:
- Insert updates dictionary[key] = value.
- Delete removes key if present.
- rank counts keys smaller than key.
- kth retrieves key in sorted order.
- range_summary filters keys in [low, high) and computes count/sum/min/max.

After each operation, compare the tree's output with the model and call validate().

~~~python
tree = AugmentedAVL()

entries = [
    (8, 80),
    (3, 30),
    (12, 120),
    (1, 10),
    (5, 50),
    (10, 100),
    (14, 140),
]

reference = {}
for key, value in entries:
    tree.insert(key, value)
    reference[key] = value
    assert tree.validate()

assert tree.items() == sorted(reference.items())
assert tree.rank(10) == 4
assert tree.kth(3) == (8, 80)

assert tree.range_summary(3, 13) == (5, 380, 30, 120)
assert tree.range_sum(3, 13) == 380
assert tree.range_summary(8, 8) == (0, 0, None, None)

# Update value at an existing key.
tree.insert(5, 55)
reference[5] = 55
assert tree.validate()
assert tree.range_sum(3, 13) == 385

# Delete a node with two children, then verify metadata again.
assert tree.delete(8)
del reference[8]
assert tree.validate()
assert tree.items() == sorted(reference.items())

# Deleting a missing key does not alter the tree.
before = tree.items()
assert tree.delete(999) is False
assert tree.items() == before
assert tree.validate()
~~~

### 13.1. Boundary cases to cover

- Empty tree.
- Single node.
- Inserting in ascending and descending order to trigger AVL rotations.
- All four cases: LL, RR, LR, RL.
- Deleting leaf, one-child node, two-child node.
- Value update changing min or max.
- Key smaller than all keys or larger than all keys.
- Empty query interval.
- Interval containing no keys.
- Interval containing the entire tree.
- Negative, zero, and positive values.
- Inserting a duplicate key and updating value.

## 14. Common mistakes

1. **Confusing a node's metadata with the node's own data.** total/min/max usually describe the entire subtree.
2. **Forgetting to pull after changing left/right children.** Ancestor summaries become stale.
3. **Pulling in the wrong order after rotation.** Must update the node pushed down before the new root.
4. **Assuming augmentation balances the tree by itself.** Metadata does not fix height; AVL, Red-Black, or treap is needed.
5. **Updating value but forgetting min/max/total.** Search stays valid while aggregates are wrong.
6. **Computing range summary by traversing every element in the range.** Whole subtrees can be skipped via metadata.
7. **Not storing enough metadata to prune.** For key-based queries, min_key/max_key identify subtrees outside/inside the segment.
8. **Using average as the sole summary.** Must store sum and count.
9. **Using an inappropriate identity value.** Empty-tree min/max need +∞/-∞ or a None representation.
10. **Confusing rank and kth.** rank counts smaller keys; kth fetches the element by rank.
11. **Incrementing size when inserting a duplicate key.** If only updating value, node count does not change.
12. **Deleting a two-child node without updating metadata after successor replacement.** Must pull along the entire unwinding path.
13. **Assuming range queries are always O(log n) for any metadata.** There must be a way to identify covered subtrees and O(1) summary combination.
14. **Storing shape-dependent metadata without updating after rotation.** Height and balance must also be pulled.
15. **Not checking for duplicates/cycles in the validator.** A node attached in two places breaks traversal and summaries.

## 15. When should you use an augmented search tree?

An augmented tree is suitable when you need to maintain dynamic ordering while answering aggregate queries:

- Ordered map with rank/kth.
- Counting elements in a key range.
- Computing revenue sum, min/max values in a range.
- Schedule management or interval trees with max endpoint.
- Tracking dynamic statistics of records.
- Maintaining counts and sums in key order.

If data is built once and queried statically, prefix sums or a sparse table may be simpler. If only index-based range sums on an array are needed, a Fenwick Tree or Segment Tree is usually better suited. Augmented search trees shine when keys are dynamically added/removed and key order is part of the query.

## 16. Practice exercises and hints

**Exercise 1.** A node has value=7, left subtree sum=12, and right subtree sum=20. What is the node's total?

*Hint:* 12+7+20 = 39.

**Exercise 2.** Why must size at a node be updated after rotation?

*Hint:* Nodes swap subtrees; the new size must equal 1 + size(left) + size(right).

**Exercise 3.** In a right rotation, which node should be pulled first?

*Hint:* Pull the node pushed down first, then pull the new root.

**Exercise 4.** A tree stores sum and count. Why cannot average be combined by taking the mean of the two child averages?

*Hint:* The two subtrees can have different numbers of elements; combine sum/count and then divide to be exact.

**Exercise 5.** To find the element with rank 10, which metadata is needed?

*Hint:* size of the left subtree to decide whether to go left, return the current node, or go right.

**Exercise 6.** For query [low,high), which condition tells us a subtree lies completely outside the segment?

*Hint:* max_key < low or min_key >= high.

**Exercise 7.** Which condition allows returning the aggregate of an entire subtree immediately?

*Hint:* low <= min_key and max_key < high.

**Exercise 8.** A node stores min_value but not max_value. What issue can arise with range multiplication by a negative factor?

*Hint:* A negative factor reverses order; the new min depends on the old max.

**Exercise 9.** An AVL tree has valid metadata but is unbalanced. Is worst-case search complexity still O(log n)?

*Hint:* No. Augmentation does not guarantee balance; the tree can have O(n) height.

**Exercise 10.** When inserting an existing key and only updating its value, which metadata must change?

*Hint:* total/min_value/max_value can change along the path from that node up to the root; size and structure stay unchanged.

## 17. Key takeaways

- An augmented search tree maintains BST ordering and stores a summary of the entire subtree at each node.
- Metadata typically has the form F(left summary, node data, right summary).
- Aggregates such as size, sum, min, and max can be computed in O(1) from the two children.
- The pull function must run after insert, delete, value changes, and any rotation that modifies links.
- After rotation, pull the node pushed downward first, then pull the new root.
- Augmentation does not balance the tree on its own; AVL/Red-Black gives O(log n) worst-case, treap gives O(log n) expected time.
- size supports rank/kth; sum/min/max support statistical queries.
- min_key/max_key enable skipping subtrees outside or wholly inside a key interval.
- Aggregates must carry sufficient information: average needs sum/count; negative affine transforms with min/max need both extrema.
- A validator must verify BST, AVL balance, height, size, total, min/max value, and min/max key.
- With AVL and O(1)-combinable metadata, search/insert/delete/rank/kth/range summary are all O(log n) worst-case.

Treat metadata as part of the tree invariant. Whenever a link changes, recompute the summary from the two subtrees before continuing up to ancestors. When pull is placed properly after insert, delete, and rotation, the tree not only maintains search order but also quickly answers aggregate queries over large key ranges.
