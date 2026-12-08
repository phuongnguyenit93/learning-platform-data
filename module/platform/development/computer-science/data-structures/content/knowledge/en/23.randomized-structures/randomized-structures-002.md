# Skip Lists and Multi-Level Skip Links

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Randomized Structures

## Learning Objectives

After this lesson, you can:

1. Explain a skip list as an ordered list augmented with multiple levels of links.
2. Describe the roles of the base level, index levels, and sentinel nodes.
3. Understand how node heights are chosen using a geometric distribution.
4. Perform search, insert, and delete by traversing from higher levels down to lower levels.
5. Distinguish expected complexity from worst-case complexity.
6. Implement an ordered set using a skip list in Python.
7. State and verify invariants regarding ordering, levels, and pointers.
8. Choose a skip list or an alternative structure based on query patterns and update requirements.

## 1. The problem: maintaining an ordered set of keys

Suppose we need to store integer keys and support:

- Searching whether a key exists.
- Inserting a new key.
- Deleting a key.
- Iterating through keys in ascending order.
- Finding the smallest key not less than a given value.

A singly linked list preserves order, but searching must traverse sequentially from the head, taking O(n). Balanced search trees support operations in O(log n), but require rotation rules and balance maintenance.

A **skip list** is another option: it keeps an ordered linked list at the lowest level, then adds sparser link levels to skip over many nodes in each search step.

Idea:

- Level 0 contains all keys.
- A fraction of the nodes at level 0 are promoted to level 1.
- An even smaller fraction are promoted to level 2, then level 3...
- When searching, we move horizontally at the highest possible level; when we cannot advance further, we drop down one level.

Thanks to these jumps, the number of nodes examined typically grows logarithmically with the number of elements.

## 2. Level structure

Example of a skip list with keys 3, 6, 9, 12, 17, 21, 25:

~~~text
Level 3:  HEAD --------------------> 17 ----------------> NIL
Level 2:  HEAD --------> 9 -------> 17 ----------------> NIL
Level 1:  HEAD -> 6 ---> 9 -------> 17 ------> 25 -----> NIL
Level 0:  HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25 -> NIL
~~~

Higher levels are sublists of lower levels:

- Every node appearing at level 3 also appears at levels 2, 1, and 0.
- Every node at level 2 also appears at levels 1 and 0.
- Level 0 contains all elements in order.

Each node has an array of forward pointers. The entry at index i points to the next node at level i.

### 2.1. Base level

Level 0 is the complete ordered linked list:

~~~text
HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25 -> NIL
~~~

It is the underlying source of data. If all higher levels are removed, the skip list remains a valid linked list, albeit with O(n) search.

### 2.2. Index levels

Levels 1, 2, 3... contain a subset of nodes from the level below. These levels act as indexes, allowing jumps across segments of the base list.

When searching for key 21:

1. At a high level, move to node 17 because 17 is smaller than 21.
2. No suitable next node exists at that level, so drop down to a lower level.
3. Continue moving horizontally across nodes with keys smaller than 21.
4. At level 0, confirm the next node has key 21.

### 2.3. HEAD and NIL sentinels

A skip list typically uses a special leading node HEAD (header). HEAD does not represent a user key; it holds pointers to the start of every level.

The end of the list uses None or a NIL sentinel to signify no further node exists. The Python implementation below uses None.

The header has height equal to the maximum number of levels so the algorithm can always start from the highest possible level.

## 3. Nodes and height

Each node stores:

- key: the key used for sorting.
- value: associated value if implementing a map.
- forward: an array of pointers to the next node at each level the node participates in.

A node's height is the number of levels in which it appears. If a node has height h, then:

~~~text
len(node.forward) = h
~~~

Example:

~~~text
Node 9:  forward[0] -> next node at level 0
         forward[1] -> next node at level 1
         forward[2] -> next node at level 2
~~~

Node 9 has height 3, meaning it appears at levels 0, 1, and 2.

### 3.1. Height does not change after insertion

In a basic skip list, height is chosen when creating the node and remains fixed throughout the node's lifetime. When deleting a node, we unlink it from every level in which it participates.

Arbitrarily updating height without fixing all related links would corrupt the level structure.

### 3.2. Inclusion invariant across levels

If a node appears at level i, it must also appear at all lower levels:

~~~text
node at level i
    => node at levels 0, 1, ..., i-1
~~~

This is why a node only needs a contiguous forward array from 0 to height-1, with no gaps.

## 4. Choosing height randomly

When inserting a new key, the skip list chooses the node's height via random trials.

A common approach:

1. Start at height 1.
2. With probability p, promote the node up one more level.
3. Repeat until the trial fails or the max_level limit is reached.

With p = 1/2:

- Probability of height at least 1: 1.
- Probability of height at least 2: 1/2.
- Probability of height at least 3: 1/4.
- Probability of height at least 4: 1/8.

In general:

~~~text
P(H >= h) = p^(h-1), for h >= 1
~~~

Where H is the node height.

### 4.1. Geometric distribution

The probability that a node has height exactly h is:

~~~text
P(H = h) = (1-p) * p^(h-1)
~~~

when h has not hit the maximum limit. If max_level is reached, the remaining probability is accumulated at the maximum height.

With p = 1/2:

| Height | Ideal probability |
| --- | --- |
| 1 | 1/2 |
| 2 | 1/4 |
| 3 | 1/8 |
| 4 | 1/16 |

Tall nodes are rarer than short nodes. This creates progressively sparser levels.

### 4.2. Expected number of nodes at each level

With n inserted nodes:

~~~text
Expected number of nodes at level i = n * p^i
~~~

If p = 1/2:

~~~text
Level 0: n
Level 1: n/2
Level 2: n/4
Level 3: n/8
~~~

Because the number of nodes shrinks exponentially, the total number of node appearances across all levels has expectation:

~~~text
n + np + np^2 + ... = n / (1-p)
~~~

This is O(n) when p is a constant smaller than 1. With p = 1/2, the expected total node appearances across levels is about 2n.

### 4.3. Choosing p

The value of p affects the number of levels, pointer count, and horizontal steps:

- Small p: higher levels are sparser, fewer pointers, but may require more horizontal steps at lower levels.
- Large p: higher levels are denser, potentially reducing horizontal steps, but increasing pointer memory and average level count.

Implementations commonly use p = 1/2 or p = 1/4. There is no single optimal value for every workload; memory cost and query distribution must be weighed.

## 5. Searching: search and lower_bound

Search starts at HEAD at the highest level:

1. If the next node exists and its key is smaller than the target key, move right.
2. If we cannot advance further without exceeding the key, drop down to a lower level.
3. At level 0, the next node is the first candidate whose key is not smaller than the target key.
4. Compare the candidate with the key to determine whether an exact match exists.

Example searching for 17:

~~~text
High level:  HEAD --------> 17
                           |
Low level:   HEAD -> 3 -> 6 -> 9 -> 12 -> 17
~~~

If searching for 15, the algorithm stops at predecessor 12 and checks the next node 17. Because 17 differs from 15, the key does not exist.

### 5.1. Pseudocode

~~~text
current = head
for level from highest level down to 0:
    while current.forward[level] exists
          and current.forward[level].key < key:
        current = current.forward[level]

candidate = current.forward[0]
return candidate if candidate.key == key
~~~

### 5.2. Lower bound

An ordered skip list can return the first node whose key is greater than or equal to key. This is lower_bound:

~~~text
lower_bound(x) = min { key in list | key >= x }
~~~

If no key satisfies the condition, return None.

Lower bound is useful for:

- Finding the next element in order.
- Finding a key range starting from a threshold.
- Range scan queries.
- Determining the insertion position for a new key.

## 6. Inserting a key: insert

To insert key x:

1. Find the predecessor of x at each level.
2. Store those predecessors in the update array.
3. If the next node at level 0 has key x, apply the duplicate-key policy.
4. Choose a random height for the new node.
5. If the height exceeds current_level, use HEAD as the predecessor for the newly activated levels.
6. Link the new node into each level in which it participates.

Example inserting 15 into:

~~~text
HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21
~~~

If the new node has height 2:

~~~text
Level 1: HEAD -> 6 -> 9 -> 12 -> 15 -> 21
Level 0: HEAD -> 3 -> 6 -> 9 -> 12 -> 15 -> 17 -> 21
~~~

Predecessors are located once; then we update the forward pointers at the corresponding levels.

### 6.1. The update array

For each level i, update[i] is the node immediately preceding the insertion point at level i.

If the new node has height h, we link:

~~~text
new.forward[i] = update[i].forward[i]
update[i].forward[i] = new
~~~

for i from 0 to h-1.

### 6.2. Duplicate-key policy

There are two common APIs:

- **Ordered set:** each key appears only once; inserting a duplicate key returns False.
- **Ordered map:** each key has a value; inserting a duplicate key updates the value or returns an update status.

This lesson implements an ordered set to focus on the level structure. If a map is desired, add a value field and clearly define the update behavior.

## 7. Deleting a key: delete

To delete key x:

1. Find predecessors at every level and store them in update.
2. Check whether the next node at level 0 has exactly key x.
3. If it does not exist, return False.
4. For each level in which node x participates, bypass x by linking the predecessor to the node after x.
5. If the highest level has no nodes left other than HEAD, decrease current_level.

Example:

~~~text
Before:
Level 1: HEAD -> 6 -> 12 -> 17 -> NIL
Level 0: HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> NIL

Delete 12:
Level 1: HEAD -> 6 ------> 17 -> NIL
Level 0: HEAD -> 3 -> 6 -> 9 -> 17 -> NIL
~~~

Node 12 is removed from both level 1 and level 0 because it participates in both levels.

### 7.1. Why must every level of the node be updated?

If you only remove the link at level 0 and leave the level 1 pointer intact, a search might jump to the deleted node. Conversely, if you only delete from upper levels and forget level 0, the key still remains in the base list.

### 7.2. Shrinking the current height

After deletion, if HEAD has no next node at current_level, that level is empty. We decrement current_level until a non-empty level is found or we reach level 0.

There is no need to shrink HEAD's forward array; we only need to update current_level.

## 8. Implementing a skip list in Python

We build an **ordered set** with keys comparable via `<` and `==`. Each node stores a forward array of length equal to its height.

### 8.1. Node class

~~~python
class _Node:
    __slots__ = ("key", "forward")

    def __init__(self, key, height):
        self.key = key
        self.forward = [None] * height
~~~

The **__slots__** attribute reduces per-node attribute overhead in Python. It does not change the algorithm.

### 8.2. SkipList class

~~~python
import random


class SkipList:
    def __init__(self, p=0.5, max_level=32, seed=None):
        if not 0 < p < 1:
            raise ValueError("p must be between 0 and 1")
        if (
            not isinstance(max_level, int)
            or isinstance(max_level, bool)
            or max_level < 1
        ):
            raise ValueError("max_level must be at least 1")

        self.p = p
        self.max_level = max_level
        self._rng = random.Random(seed)

        self.head = _Node(None, max_level)
        self.level = 1
        self._size = 0

    def __len__(self):
        return self._size

    def _random_height(self):
        height = 1
        while (
            height < self.max_level
            and self._rng.random() < self.p
        ):
            height += 1
        return height

    def _find_predecessors(self, key):
        if key is None:
            raise ValueError("None is reserved for the end marker")

        update = [None] * self.level
        current = self.head

        for level in range(self.level - 1, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        candidate = current.forward[0]
        return update, candidate

    def search(self, key):
        _, candidate = self._find_predecessors(key)
        return (
            candidate is not None
            and candidate.key == key
        )

    def lower_bound(self, key):
        """Return the smallest key >= key; None if none exists."""
        _, candidate = self._find_predecessors(key)
        return None if candidate is None else candidate.key

    def insert(self, key):
        update, candidate = self._find_predecessors(key)

        if candidate is not None and candidate.key == key:
            return False

        height = self._random_height()

        if height > self.level:
            for level in range(self.level, height):
                update.append(self.head)
            self.level = height

        node = _Node(key, height)
        for level in range(height):
            node.forward[level] = update[level].forward[level]
            update[level].forward[level] = node

        self._size += 1
        return True

    def delete(self, key):
        update, candidate = self._find_predecessors(key)

        if candidate is None or candidate.key != key:
            return False

        for level in range(len(candidate.forward)):
            if update[level].forward[level] is candidate:
                update[level].forward[level] = candidate.forward[level]

        self._size -= 1

        while (
            self.level > 1
            and self.head.forward[self.level - 1] is None
        ):
            self.level -= 1

        return True

    def __contains__(self, key):
        return self.search(key)

    def __iter__(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key
            current = current.forward[0]

    def first(self):
        node = self.head.forward[0]
        return None if node is None else node.key

    def last(self):
        if self._size == 0:
            return None

        current = self.head
        for level in range(self.level - 1, -1, -1):
            while current.forward[level] is not None:
                current = current.forward[level]
        return current.key
~~~

### 8.3. Usage example

~~~python
items = SkipList(seed=7)

for key in (12, 3, 21, 9, 17, 6):
    items.insert(key)

assert list(items) == [3, 6, 9, 12, 17, 21]
assert items.search(12)
assert not items.search(15)
assert items.lower_bound(10) == 12
assert items.lower_bound(21) == 21
assert items.lower_bound(22) is None
assert items.first() == 3
assert items.last() == 21

assert items.delete(12)
assert not items.delete(12)
assert list(items) == [3, 6, 9, 17, 21]
~~~

The seed makes the height sequence reproducible in tests and debugging. In normal applications, there is no need to fix a seed unless reproducibility is required.

### 8.4. Key contract

The SkipList here requires:

- Keys support consistent order comparison.
- The `<` relation must define a strict order; `==` must be consistent with that ordering relation.
- Keys do not mutate in a way that alters comparison results while stored.
- Each key appears at most once.
- None is reserved for the end pointer and should not be used as a key in this implementation.

Python allows some data types that cannot be compared with each other. For example, comparing `int` with `str` using `<` raises a `TypeError`. Values like `NaN` also do not form a normal ordering because comparing with itself does not yield equality. If multiple key types are needed, normalize them to one type or pass a consistent key/comparator function.

## 9. Tracing a search

Suppose level 0 contains:

~~~text
3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25
~~~

Level 1 contains:

~~~text
6 -> 9 -> 17 -> 25
~~~

Level 2 contains:

~~~text
9 -> 17
~~~

Find lower_bound(20):

1. Start at HEAD at level 2, move to 9.
2. 17 is smaller than 20, move to 17.
3. No next node at level 2 or its key exceeds 20; drop to level 1.
4. Cannot advance past 25 because 25 is greater than 20; drop to level 0.
5. The next node is 21, which is the first key not less than 20.

The lower_bound result is 21. Search(20) returns False.

Crucial point: the algorithm does not go back to HEAD at each level. It keeps the current predecessor node and continues from that position when dropping down.

## 10. Complexity analysis

Let n be the number of keys and p be the probability of promoting a node to the next level.

With geometric height selection and independent choices:

| Operation | Expected complexity | Worst case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Lower bound | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| First | O(1) | O(1) |
| Last | O(log n) | O(n) |
| Full traversal | O(n) | O(n) |

### 10.1. Why is expected height O(log n)?

The probability a node has height at least h is p^(h-1). The expected number of nodes at level h-1 is:

~~~text
n * p^(h-1)
~~~

When h grows to around log_{1/p}(n), the expected number of nodes at that level drops to roughly a constant. Hence the number of meaningful levels is typically proportional to the logarithm of n.

With p = 1/2:

~~~text
log_{1/p}(n) = log2(n)
~~~

During a search, we take a finite expected number of horizontal steps at each level, then drop one level. Since the expected number of levels is O(log n), the expected total number of steps is O(log n).

Another way to view this is by tracing backward from a node at a lower level up toward higher levels: the number of nodes traversed horizontally before encountering a node promoted to the next level follows a geometric distribution, with constant expectation when p is fixed. There are O(log_{1/p} n) meaningful levels, so the expected total number of horizontal steps is O(log n) for constant p.

### 10.2. Why is the worst-case still O(n)?

Heights are chosen randomly rather than balanced by a deterministic invariant like AVL or red-black trees.

An unfavorable sequence of choices can cause all nodes to appear only at level 0:

~~~text
HEAD -> 1 -> 2 -> 3 -> 4 -> ... -> n
~~~

Then finding the last key requires O(n) steps. The probability of this scenario is low with a reasonable p, but it is not zero.

Therefore, O(log n) is an **expected** bound, not a worst-case guarantee.

### 10.3. Memory

Height H has expectation:

~~~text
E[H] = 1 + p + p^2 + ... = 1/(1-p)
~~~

With n nodes, the expected total number of forward pointers is:

~~~text
E[pointers] = n/(1-p)
~~~

Thus expected memory is O(n) for a fixed p smaller than 1. With p = 1/2, each node has about two forward pointers on average. When height is capped at max_level, the exact expectation is:

~~~text
E[H] = 1 + p + ... + p^(max_level-1)
     = (1 - p^max_level) / (1-p)
~~~

It does not exceed 1/(1-p).

With the max_level cap, the worst-case number of pointers is bounded by O(n * max_level).

### 10.4. Effect of max_level

max_level is a safety cap on height. If chosen too low relative to log_{1/p}(n), the top level can contain many nodes and the skipping benefit diminishes.

A rule of thumb is:

~~~text
max_level >= ceil(log_{1/p}(n)) + safety_margin
~~~

In the code, the default of 32 is suitable for large scales with p = 1/2, though systems with very large n or a different p need to re-select it. A slightly higher limit only increases the header size and does not force every node to have many pointers.

## 11. Invariants and structural validation

A valid skip list must preserve the following invariants:

1. Level 0 contains every key exactly once.
2. Keys increase strictly when moving left to right on each level.
3. Every node appearing at level i also appears at all lower levels.
4. Every forward pointer at level i points to a node with height at least i+1.
5. There are no cycles within a level.
6. HEAD has enough pointers for max_level levels.
7. level equals the highest level currently containing at least one node, or 1 when the list is empty.
8. _size equals the number of nodes at level 0.

### 11.1. Invariant check function

~~~python
def validate_skip_list(skip_list):
    assert 1 <= skip_list.level <= skip_list.max_level
    assert len(skip_list.head.forward) == skip_list.max_level

    nodes_by_level = []

    for level in range(skip_list.level):
        seen = set()
        nodes = set()
        current = skip_list.head.forward[level]
        previous_key = None
        has_previous = False

        while current is not None:
            assert current not in seen, "cycle in a level"
            seen.add(current)
            nodes.add(current)

            assert len(current.forward) > level
            if has_previous:
                assert previous_key < current.key

            previous_key = current.key
            has_previous = True
            current = current.forward[level]

        nodes_by_level.append(nodes)

    if skip_list.level == 1:
        if skip_list._size == 0:
            assert skip_list.head.forward[0] is None
    else:
        assert skip_list.head.forward[skip_list.level - 1] is not None

    for level in range(1, skip_list.level):
        assert nodes_by_level[level] <= nodes_by_level[level - 1]

    assert len(nodes_by_level[0]) == skip_list._size
    return True
~~~

The validator uses sets of node objects to verify that higher levels are subsets of lower levels. It runs in O(T), where T is the total number of node appearances across all levels, i.e., expected O(n) when p is fixed.

In production code, validators typically run only in tests/debugging because they must traverse the entire structure.

### 11.2. Why must order be checked at every level?

Higher levels are sublists of lower levels, yet they must still remain sorted. If a forward pointer at a high level is mislinked out of order, a search could skip over the target key even while level 0 remains intact.

Checking only level 0 is insufficient to detect errors in the index levels.

## 12. Testing operations and duplicate-key policy

### 12.1. Testing empty, first, and last elements

~~~python
items = SkipList(seed=1)

assert len(items) == 0
assert items.first() is None
assert items.last() is None
assert items.lower_bound(10) is None
assert not items.search(10)
assert not items.delete(10)
assert validate_skip_list(items)

items.insert(10)
assert items.first() == 10
assert items.last() == 10
assert list(items) == [10]
assert validate_skip_list(items)
~~~

### 12.2. Testing duplicate keys

~~~python
items = SkipList(seed=2)

assert items.insert(5)
assert not items.insert(5)
assert len(items) == 1
assert list(items) == [5]
assert validate_skip_list(items)
~~~

An ordered set does not create a second node for the same key. If multiple values per key must be stored, use an ordered map with a list of values at a single node or define a secondary key to distinguish records.

### 12.3. Testing deletion in different orders

~~~python
items = SkipList(seed=3)
for key in (8, 2, 10, 4, 6):
    items.insert(key)

for key in (2, 10, 8, 4, 6):
    assert items.delete(key)
    assert validate_skip_list(items)

assert len(items) == 0
assert list(items) == []
assert items.first() is None
assert items.last() is None
~~~

This test covers both deleting nodes of varying heights and lowering the current level when top levels become empty.

### 12.4. Comparing against set and sorted

In testing, use `set` as a reference model for membership and `sorted(set)` as the expected traversal result:

~~~python
reference = set()
items = SkipList(seed=11)

operations = [
    ("insert", 7),
    ("insert", 2),
    ("insert", 9),
    ("insert", 7),
    ("delete", 2),
    ("insert", 5),
    ("delete", 4),
]

for operation, key in operations:
    if operation == "insert":
        expected = key not in reference
        assert items.insert(key) == expected
        reference.add(key)
    else:
        expected = key in reference
        assert items.delete(key) == expected
        reference.discard(key)

    assert list(items) == sorted(reference)
    assert len(items) == len(reference)
    assert validate_skip_list(items)
~~~

### 12.5. Seed reproducibility

Two skip lists initialized with the same seed and the same insertion order choose the same sequence of heights within the same Python environment:

~~~python
a = SkipList(seed=99)
b = SkipList(seed=99)

for key in (4, 1, 8, 3, 7):
    a.insert(key)
    b.insert(key)

assert list(a) == list(b)
assert a.level == b.level
~~~

Business logic tests should not rely on specific random heights unless the test is verifying the random generator itself. The primary contract is the ordering and the logical results of operations.

## 13. Skip list compared to other ordered structures

| Structure | Search | Insert | Delete | Ordered traversal | Worst-case |
| --- | --- | --- | --- | --- | --- |
| Ordered linked list | O(n) | O(n) to find position | O(n) to find node | O(n) | O(n) for search/update |
| Skip list | O(log n) expected | O(log n) expected | O(log n) expected | O(n) | O(n) |
| AVL / Red-black tree | O(log n) | O(log n) | O(log n) | O(n) | O(log n) |
| Hash set/map | O(1) average | O(1) average | O(1) average | No natural order | O(n) in hash worst case |
| Sorted array | O(log n) | O(n) | O(n) | O(n) | O(n) for updates |

### 13.1. When is a skip list suitable?

- Need an ordered set/map with frequent search, insert, and delete operations.
- Need lower_bound, predecessor/successor, or range scans over keys.
- Want a structure simpler than balanced trees with rotations.
- Accept expected performance and O(n) worst-case.
- Can trade additional pointer memory for faster lookups than a linked list.

### 13.2. When is a balanced tree more suitable?

If an O(log n) worst-case guarantee is required, AVL or red-black trees provide better deterministic bounds. A skip list has good expected performance but does not offer an absolute guarantee across every random sequence.

### 13.3. When is a hash map more suitable?

If only exact-key lookup is needed without ordering, a hash map typically offers O(1) average operations and avoids traversing multiple level pointers.

### 13.4. Does a skip list natively support rank/select?

The basic skip list in this lesson stores only forward pointers. To find the k-th element or the rank of a key in O(log n) expected time, each level link usually needs to store an additional **span**: the number of level-0 nodes skipped by that link.

During insert/delete, spans must be updated alongside forward pointers. Exact rank cannot be inferred solely from node heights.

## 14. Common pitfalls

1. **Assuming every node appears at every level:** only level 0 contains all nodes.
2. **Forgetting that height is the number of levels:** a node of height 3 has forward[0], forward[1], forward[2].
3. **Moving horizontally when the next key is larger than the target key:** must stop and drop down to a lower level.
4. **Returning to HEAD at every level:** loses the position already found and adds unnecessary cost.
5. **Inserting without updating all levels:** can leave higher levels mislinked or lower levels missing the node.
6. **Deleting only at level 0:** upper levels may retain pointers to the deleted node.
7. **Not storing predecessors at each level:** forces re-searching positions multiple times.
8. **Not lowering current_level after deletion:** the structure stays valid, but searches unnecessarily start at empty levels.
9. **Choosing p = 0 or p = 1:** one creates only height-1 nodes, while the other pushes every node toward the maximum level; code must enforce 0 < p < 1.
10. **Choosing max_level too low:** the top level becomes overly dense as n grows large.
11. **Treating O(log n) as worst-case:** a skip list only has expected guarantees under random height selection.
12. **Failing to specify duplicate-key behavior:** may accidentally create multiple nodes for the same key in an ordered set.
13. **Using keys with inconsistent ordering:** levels cannot maintain order if the comparator changes while stored.
14. **Using a fixed seed in production without understanding its purpose:** the structure remains valid, but the height sequence becomes predictable; fixed seeds are mainly useful for reproducible tests.
15. **Assuming a basic skip list supports rank/select:** spans or additional metadata must be stored.

## 15. Practice exercises

**Question 1.** How does a skip list differ from a singly linked list?

**Question 2.** What is the role of level 0?

**Question 3.** If a node has height 4, which forward pointers does it have?

**Question 4.** Why must a node at level 3 also appear at levels 0, 1, and 2?

**Question 5.** Given promotion probability p, what is the probability a node has height at least h?

**Question 6.** With p = 1/2, what is the probability a node has height at least 4?

**Question 7.** Why is the expected number of nodes at level i equal to n * p^i?

**Question 8.** During search, why do we advance horizontally when the next key is smaller than the target key?

**Question 9.** What information does the update array store during insert/delete?

**Question 10.** Why must deleting a node update every level in which the node participates?

**Question 11.** Why does a skip list have expected O(log n) search but O(n) worst-case?

**Question 12.** What is the expected number of forward pointers for n nodes in terms of p?

**Question 13.** How does a max_level that is too low affect search?

**Question 14.** Does a basic skip list support O(log n) rank/select? What must be added?

**Question 15.** When is an AVL or red-black tree more suitable than a skip list?

**Question 16.** Why is using a fixed seed helpful in testing?

<details>
<summary>Suggested answers</summary>

1. A skip list adds multiple sparse link levels to jump over many nodes; a singly linked list has only one level.
2. Level 0 holds all keys in order and serves as the base list.
3. forward[0], forward[1], forward[2], forward[3].
4. Levels are nested sublists; paths at higher levels must remain compatible with all lower levels.
5. P(H >= h) = p^(h-1).
6. (1/2)^3 = 1/8.
7. Each node is promoted through i independent trials, each with probability p; the probability of reaching level i is p^i.
8. Because all keys smaller than the target key precede the lower_bound position; moving horizontally advances closer to the predecessor.
9. update[i] is the node immediately preceding the insertion/deletion point at level i.
10. If a level is missed, a pointer at that level may still point to the deleted node or the level will not reflect the same key set.
11. Random heights typically produce O(log n) levels, but an unfavorable sequence of choices can leave all nodes at level 0.
12. n/(1-p) under the unbounded geometric height model; capping at max_level makes the expectation less than or equal to this value.
13. The top level can become too dense, increasing horizontal steps and reducing the skipping benefit.
14. No. You must store spans/counts of skipped nodes on each link and update spans during insert/delete.
15. When a guaranteed O(log n) worst-case is required.
16. To reproduce the height sequence and structural outcome in tests/debugging.

</details>

## Key takeaways

A **skip list** maintains an ordered list at level 0 with sparser link levels above it. Each node's height is chosen according to a geometric distribution; the probability of appearing at level i is p^i. When searching, inserting, or deleting, the algorithm traverses from higher levels down to lower levels and records predecessors at each level to update forward pointers.

With independent random height selection and a sufficiently large max_level, search, lower_bound, insert, and delete take O(log n) expected time; the worst case remains O(n). Expected memory is O(n/(1-p)). Skip lists suit ordered sets/maps needing ordered queries and updates; if O(log n) worst-case is required, consider balanced trees. For efficient rank/select, links must be augmented with spans.
