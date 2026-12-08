# Search, Insert, and Delete in a Skip List

## 1. Why do we need a skip list?

An ordered linked list allows fast insertion and deletion of a node if you already have a pointer to the position to modify. However, to find a key, you typically have to walk from the head of the list through each node:

\[
T_{search}=O(n).
\]

A balanced search tree supports search, insert, and delete in O(log n), but maintaining balance requires structural rules such as tree rotations or node splitting/merging.

A **skip list** is a randomized data structure built on multi-level linked lists. The lowest level contains all elements in order; higher levels are sparser link lanes that allow skipping over many nodes during search.

By choosing node heights randomly, a skip list achieves O(log n) expected cost for search, insert, and delete, while the update algorithm remains fairly direct: find the nodes immediately preceding the modification position and adjust pointers.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to choose suitable structures. This lesson in the **Randomized Structures** chapter focuses on the three core operations of a skip list: search, insert, and delete.

After this lesson, you can:

1. Explain the multi-level structure and the role of random height.
2. State the ordering invariants across levels.
3. Trace a search from upper levels down to lower levels.
4. Insert a node using a predecessor array and update pointers.
5. Delete a node from every level in which it appears.
6. Analyze expected and worst-case complexity.
7. Implement an ordered skip list in Python.

## 2. Multi-level structure

Each node has an array of forward pointers. The array length determines how many levels the node participates in:

- A node of height 1 appears at level 0.
- A node of height 2 appears at level 0 and level 1.
- A node of height 3 appears at level 0, level 1, and level 2.

Level 0 is the full list. Level 1 keeps only some nodes from level 0. Level 2 is an even sparser subset of level 1.

Example:

~~~text
Level 2: HEAD --------> 9 ----------------> 19 ---> NIL

Level 1: HEAD ---> 3 --> 9 ------> 12 ----> 19 ---> NIL

Level 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19 -> NIL
~~~

Lists at higher levels allow traversing long intervals. When the next pointer goes past the target key, we drop down to a lower level to locate it precisely.

### 2.1. HEAD and NIL nodes

HEAD is a special leading node that does not represent a user key. Its forward array spans the full maximum number of levels. NIL represents the end of a list, typically `None` in Python.

Having a special leading node avoids special-casing insertion of the smallest key at the front of the list.

### 2.2. A node only appears in contiguous levels starting from 0

If a node's height is h, it has pointers at levels:

\[
0,1,\ldots,h-1.
\]

It cannot appear at level 2 while being absent from level 1. This rule ensures each higher level is a sublist of the level directly below it.

## 3. Skip list invariants

A valid skip list must preserve the following invariants:

1. **Ordering:** keys on each level increase according to the same comparison rule.
2. **Complete level 0:** every data node appears exactly once at level 0.
3. **Higher levels are subsets:** if a node appears at level i, it also appears at all lower levels.
4. **Same-level pointers:** `node.forward[i]` points to the next node present at level i or NIL.
5. **No forward pointer cycles:** following `forward` on a level always advances to larger keys and eventually reaches NIL.
6. **Valid height:** every node has at least one pointer and does not exceed `max_level`.
7. **Element count:** the `size` counter equals the number of data nodes at level 0.

The search, insert, and delete operations must preserve these invariants. Random height affects performance, while ordering and cross-level links determine correctness.

### 3.1. Keys require a total order

An ordered skip list needs to compare keys to decide whether to move right or drop down a level. In Python, this example uses the `<` and `==` operators.

Keys must be mutually comparable under a consistent ordering. Do not mix incomparable types, such as integers and strings in the same skip list, without a custom comparator.

Do not mutate a node's key after insertion. If a key changes, the node's position may no longer be in proper order; delete the old node and reinsert with the new key.

In the Python implementation below, `None` keys are not supported because `None` is also used as the sentinel value for HEAD and cannot be compared with `<` against ordinary key types.

## 4. Random height

When inserting a new node, the skip list flips coins to decide how many levels the node will appear on.

We pick a probability p, commonly p = 1/2. Starting at height 1:

1. The node is always present at level 0.
2. Flip randomly; if the outcome is less than p, increment height by 1.
3. Repeat until the trial fails or `max_level` is reached.

With p = 1/2:

- About half the nodes have height at least 2.
- About one quarter have height at least 3.
- About one eighth have height at least 4.

### 4.1. Probability distribution

Ignoring the `max_level` cap, height H follows a geometric distribution:

\[
P(H\ge k)=p^{k-1},\qquad k\ge 1.
\]

Therefore:

\[
P(H=k)=(1-p)p^{k-1}.
\]

With p = 1/2:

| Height H | Exact probability |
| --- | --- |
| 1 | 1/2 |
| 2 | 1/4 |
| 3 | 1/8 |
| 4 | 1/16 |
| At least 5 | 1/16 |

Expected height without a cap:

\[
E[H]=1+p+p^2+\cdots=\frac{1}{1-p}.
\]

With p = 1/2, each node has an average of 2 level pointers. The `max_level` limit keeps the actual height within the configured bound.

When capped at L levels, the exact expected height is:

\[
E[H_L]=1+p+\cdots+p^{L-1}=\frac{1-p^L}{1-p}.
\]

### 4.2. Why does randomness speed up search?

Higher levels create large jumps. Moving along the highest useful level skips over many nodes; when about to overshoot the target key, we drop down one level to continue with shorter jumps.

With independent height choices and p a constant in `(0,1)`, the maximum height is typically O(log n) in expectation. A search path has expected O(log n) steps.

Randomness does not guarantee a well-shaped height on every run. It provides guarantees on distribution and expected performance, while the worst case can still be O(n).

## 5. Search: move right, then drop down

To search for key k:

1. Start at HEAD on the highest active level.
2. If the next node has a key smaller than k, move right.
3. If the next node is NIL or has a key greater than or equal to k, drop down one level.
4. Repeat until level 0.
5. Check whether the next node at level 0 has key equal to k.

Example with the list from section 2, searching for key 17:

~~~text
Level 2: HEAD --------> 9 -----> 19
                         |
                         v down
Level 1:                9 ---> 12 ---> 19
                                |
                                v down
Level 0:                        12 -> 17 -> 19
                                      ^
                                    found
~~~

At level 2, we move to 9 because 9 is less than 17; 19 is greater than 17 so we drop to level 1. At level 1, we pass 12 and drop to level 0 to reach 17.

### 5.1. Why not drop down immediately?

If we dropped to level 0 right at the start, we would step through every node just like a standard linked list. Moving horizontally at high levels skips intervals where we know for certain every key in the interval is smaller than k.

### 5.2. Search outcome

After reaching level 0:

- If the next node has key equal to k, the key exists.
- If the next node is NIL or has a key greater than k, the key does not exist.

There is no need to find a node of a specific height. Checking the key's presence at level 0 is sufficient.

## 6. The predecessor array

Insert and delete need to know the node immediately preceding the target position at each level. We store these nodes in the `update` array:

\[
update[i]=\text{the last node at level i with key smaller than the target key}.
\]

Example, inserting 10 into the list:

~~~text
Level 2: HEAD --------> 9 ----------------> 19

Level 1: HEAD ---> 3 --> 9 ------> 12 ----> 19

Level 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19
~~~

The predecessors at the active levels:

~~~text
update[2] = 9
update[1] = 9
update[0] = 9
~~~

At all three levels, the last node with a key smaller than 10 is 9.

The `update` array allows insertion or deletion by modifying pointers right at the required positions without re-searching from the start for each level.

## 7. The search algorithm

Pseudocode:

~~~text
current = HEAD

for level from highest level down to 0:
    while current.forward[level] exists
          and current.forward[level].key < key:
        current = current.forward[level]

candidate = current.forward[0]

if candidate exists and candidate.key == key:
    return candidate
else:
    not found
~~~

Expected complexity is O(log n), worst case O(n). Most of the time is spent traversing horizontally past nodes before dropping to the next level.

## 8. Insert: find predecessors and splice the node into levels

Inserting key k consists of two phases:

1. Find `update[i]` for each level.
2. Choose a random height h and splice the node into levels 0 through h−1.

If the key already exists, this example updates the existing node's value and does not create a duplicate node.

### 8.1. Splicing pointers

Suppose the new node has height h. For each level i from 0 to h−1:

\[
new.forward[i]=update[i].forward[i]
\]

\[
update[i].forward[i]=new.
\]

Assignment order matters: first save the old next node into the new node, then point the predecessor to the new node. Overwriting the old pointer before saving it would lose the rest of the list.

### 8.2. Example inserting 10

Suppose node 10's random height is 2, so it appears at level 0 and level 1.

Before:

~~~text
Level 1: HEAD ---> 3 ---> 9 ------> 12 ---> 19
Level 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19
~~~

The predecessor at both levels is 9:

~~~text
update[1] = 9
update[0] = 9
~~~

After splicing:

~~~text
Level 1: HEAD ---> 3 ---> 9 ---> 10 ---> 12 ---> 19
Level 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 10 -> 12 -> 17 -> 19
~~~

Levels above height 2 remain unchanged. The element count increases by 1.

## 9. Delete: remove the node from all its levels

To delete key k:

1. Find predecessors `update[i]` at each level.
2. Check if the next node at level 0 has exactly key k.
3. If not, return failure.
4. If present, on each level where the node appears, link the predecessor to the node after the deleted node.
5. Decrease the active level if the highest levels become empty.
6. Decrement the size counter.

For node x at level i:

\[
update[i].forward[i]=x.forward[i].
\]

### 9.1. Example deleting 9

Suppose node 9 appears at levels 0, 1, and 2. Find predecessors of 9 and bypass it on each level:

~~~text
Before:
Level 2: HEAD --------> 9 ----------------> 19
Level 1: HEAD ---> 3 --> 9 ------> 12 ----> 19
Level 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19

After:
Level 2: HEAD ----------------------------> 19
Level 1: HEAD ---> 3 --------> 12 -------> 19
Level 0: HEAD -> 1 -> 3 -> 6 -> 12 -> 17 -> 19
~~~

Do not delete 9 only at level 0. If you forget to unlink it at upper levels, those levels will continue referencing a node that no longer belongs to the base list.

### 9.2. Lowering the active height

If the highest level has no nodes left besides HEAD, we decrement `self.level`. This can repeat if multiple top levels are empty.

There is no need to delete or shrink HEAD's forward array; simply reduce the active level count. When a node taller than the current height is inserted later, those levels are reactivated.

## 10. Duplicate-key policy

A skip list can be designed as an ordered set or an ordered map. A clear policy must be chosen when inserting an existing key.

In this lesson's implementation:

- Each key has at most one node.
- Inserting an existing key updates its value.
- `insert` returns `True` if a new node was created, `False` if an existing node was updated.
- `delete` removes that unique key.

If an application needs to store multiple records with the same key, you can:

- Store a list of values inside a single key node.
- Or use a composite key `(key, unique_id)` so each record has its own position.

Do not let operations use `<` in one place while applying conflicting duplicate policies elsewhere; define one consistent ordering rule.

## 11. Implementing SkipNode and SkipList in Python

Each node stores:

- key: the key used for ordering.
- value: data associated with the key.
- forward: an array of pointers to the next node at each level the node participates in.

HEAD has a forward array of length `max_level`. Data nodes allocate only as many pointers as their random height.

~~~python
import random


class SkipNode:
    def __init__(self, key, value, height):
        self.key = key
        self.value = value
        self.forward = [None] * height


class SkipList:
    def __init__(self, max_level=16, probability=0.5, seed=None):
        if type(max_level) is not int or max_level < 1:
            raise ValueError("max_level must be a positive integer")
        if not 0 < probability < 1:
            raise ValueError("probability must be between 0 and 1")

        self.max_level = max_level
        self.probability = probability
        self.level = 1
        self.head = SkipNode(None, None, max_level)
        self.size = 0
        self._rng = random.Random(seed)

    def _random_level(self):
        height = 1
        while (
            height < self.max_level
            and self._rng.random() < self.probability
        ):
            height += 1
        return height

    def _find_predecessors(self, key):
        update = [self.head] * self.max_level
        current = self.head

        for level in range(self.level - 1, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        return update, current.forward[0]

    def search(self, key):
        _update, candidate = self._find_predecessors(key)
        if candidate is not None and candidate.key == key:
            return True, candidate.value
        return False, None

    def insert(self, key, value):
        update, candidate = self._find_predecessors(key)

        # Duplicate policy: update value, do not create a new node.
        if candidate is not None and candidate.key == key:
            candidate.value = value
            return False

        height = self._random_level()
        if height > self.level:
            for level in range(self.level, height):
                update[level] = self.head
            self.level = height

        new_node = SkipNode(key, value, height)
        for level in range(height):
            new_node.forward[level] = update[level].forward[level]
            update[level].forward[level] = new_node

        self.size += 1
        return True

    def delete(self, key):
        update, candidate = self._find_predecessors(key)
        if candidate is None or candidate.key != key:
            return False

        for level in range(self.level):
            if update[level].forward[level] is candidate:
                update[level].forward[level] = candidate.forward[level]

        while (
            self.level > 1
            and self.head.forward[self.level - 1] is None
        ):
            self.level -= 1

        self.size -= 1
        return True

    def items(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key, current.value
            current = current.forward[0]

    def __len__(self):
        return self.size
~~~

### 11.1. Why does search return a pair?

The `search` function returns `(found, value)`. Thus, `value` can be `None` and still be distinguished:

- `(True, None)`: the key exists and its value is actually `None`.
- `(False, None)`: the key was not found.

### 11.2. Why does update have max_level elements?

We allocate the `update` array for the full maximum number of levels. Inactive levels are initialized to point to HEAD; when a new node has height exceeding `self.level`, HEAD becomes the predecessor on those newly opened levels.

### 11.3. Why do we only need to find predecessors once?

A single pass from the top level down to the bottom level records the predecessor at every level. Both `insert` and `delete` reuse the same `update` array, avoiding separate searches for each level.

## 12. Usage example and verifying results

~~~python
skip = SkipList(max_level=12, probability=0.5, seed=7)

assert skip.insert(10, "ten") is True
assert skip.insert(20, "twenty") is True
assert skip.insert(30, "thirty") is True
assert len(skip) == 3

assert skip.search(20) == (True, "twenty")
assert skip.search(25) == (False, None)

# Inserting a duplicate key updates value without increasing size.
assert skip.insert(20, "hai-muoi") is False
assert skip.search(20) == (True, "hai-muoi")
assert len(skip) == 3

assert skip.delete(10) is True
assert skip.search(10) == (False, None)
assert skip.delete(99) is False
assert len(skip) == 2

assert list(skip.items()) == [
    (20, "hai-muoi"),
    (30, "thirty"),
]
~~~

The seed makes the random number sequence repeatable within the same implementation environment, useful for debugging and testing. Do not rely on a specific height in tests; check logical results and structural invariants instead.

## 13. Tracing search, insert, and delete

Suppose level 0 has keys:

\[
2,\ 5,\ 8,\ 12,\ 16,\ 21,\ 27.
\]

A height generation run produces:

~~~text
Level 2: HEAD ----------------> 12 ----------> 27
Level 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Level 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 21 -> 27
~~~

### 13.1. Search(16)

- Level 2: move to 12; 27 is greater than 16 so drop down.
- Level 1: 21 is greater than 16 so drop down.
- Level 0: 16 is the next node after 12, found.

### 13.2. Insert(18)

Suppose random level selects height 2:

- Level 1: predecessor is 12.
- Level 0: predecessor is 16.
- Splice 18 after the predecessor at both levels.

~~~text
Level 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Level 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 18 -> 21 -> 27
~~~

### 13.3. Delete(12)

Node 12 appears on all three levels. Find the predecessors of 12 and link each predecessor to the node after 12:

~~~text
Before:
Level 2: HEAD ----------------> 12 ----------> 27
Level 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Level 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 18 -> 21 -> 27

After:
Level 2: HEAD -------------------------------> 27
Level 1: HEAD ----> 5 ----------------> 21 --> 27
Level 0: HEAD -> 2 -> 5 -> 8 -> 16 -> 18 -> 21 -> 27
~~~

The remaining nodes stay in ascending order and higher levels remain subsets of lower levels.

## 14. Why are the operations correct?

### 14.1. Search does not miss keys

While on a level, the algorithm only moves right if the next key is smaller than k. If the next key is greater than or equal to k, every node after it on that level also cannot be a predecessor smaller than k due to ascending order.

Dropping down to a lower level at the current position continues searching within the interval not represented on the higher level. Ultimately level 0 contains all nodes, so checking the candidate at level 0 accurately determines whether key k is present.

### 14.2. Insert preserves order

The `update` array stores the last predecessor with a key smaller than the new key at each level. Since the next candidate is not smaller than the new key, splicing the new node between predecessor and candidate preserves ascending order.

The node is added only at levels 0 through `height−1`. Thus, the new node appears at lower levels whenever it appears at higher levels, preserving the subset invariant across levels.

### 14.3. Delete preserves order and level structure

Before deletion, `update[i]` is the node's predecessor at level i if the node is present at that level. Setting `predecessor.forward[i]` to the deleted node's next node reconnects the two remaining parts of the list without reversing order.

Only levels whose pointer points directly to `candidate` are updated. Afterward, `self.level` is lowered when top levels are empty. Level 0 still retains all remaining nodes.

## 15. Expected complexity

Let n be the number of stored keys and p be the probability that a node is promoted by one more level.

With independent height choices, constant p, and `max_level` sufficiently large relative to the data scale:

| Operation | Expected cost | Worst case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Traverse all keys | O(n) | O(n) |
| Get size | O(1) | O(1) |

### 15.1. Intuition on the number of levels

The probability a node appears at level k is `p^(k−1)`. Therefore the expected number of nodes present at level k is approximately:

\[
np^{k-1}.
\]

When k increases to around log base `1/p` of n, the expected number of nodes at that level drops to around 1. Thus the number of useful levels is O(log n).

Along a search path, each level has an expected number of horizontal steps bounded by a constant depending on p. There are O(log n) levels, so total expected steps are O(log n).

### 15.2. Worst case

If all random coin flips fail immediately, every node appears only at level 0. The skip list then degenerates into an ordered linked list:

\[
T_{search}=T_{insert}=T_{delete}=O(n).
\]

Hence, O(log n) is an expectation over randomness, not a worst-case guarantee for every individual configuration.

## 16. Memory and choosing probability p

With unbounded height, the expected number of pointers per node is:

\[
E[H]=\frac{1}{1-p}.
\]

Thus the total number of pointers across n nodes has expectation O(n). HEAD has `max_level` additional pointers, so total memory remains O(n + max_level).

| p | Expected pointers per node | Intuitive effect |
| --- | --- | --- |
| 1/4 | 4/3 | Fewer pointers, levels sparse out quickly |
| 1/2 | 2 | Popular choice, simple balance |
| 3/4 | 4 | More pointers, higher levels denser |

A small p lowers the average pointer count, but increases the gaps between nodes at higher levels. A large p makes higher levels denser and increases memory. Actual performance also depends on cache costs, allocations, and workload.

### 16.1. Choosing max_level

`max_level` is a hard cap on height. If n far exceeds the scale this limit was designed to serve, many nodes can hit the ceiling and the top level is no longer sparse enough. Search step counts can then increase.

With p = 1/2, you can choose `max_level` slightly larger than the expected `log2(n_max)`. For example, if expecting up to about one million keys, 24 levels is a reasonable starting point since `2^20` is roughly one million; leave headroom and measure against real workloads.

Do not confuse `max_level` with the currently active number of levels. `self.level` can decrease after `delete` and increase again when taller nodes are inserted.

## 17. Random reproducibility and stability

A skip list uses a random number generator to choose heights. A seed can be passed so test runs generate a reproducible sequence of choices within the same implementation:

~~~python
first = SkipList(seed=123)
second = SkipList(seed=123)
~~~

The seed is not part of the key ordering and does not affect search results. It only affects the shape of the levels.

In real systems:

- You do not need to save the seed to read keys; level 0 already holds all the data.
- If an exact snapshot of the skip list shape is needed, serialize heights and links under a dedicated schema.
- Do not use ordinary `random` to generate security tokens or cryptographic secrets.
- Do not assume the structure has the exact same shape across different runtime versions solely because the same seed is used.

## 18. Skip list vs. balanced search trees

| Criterion | Skip list | Balanced search tree |
| --- | --- | --- |
| Search | O(log n) expected | O(log n) worst-case |
| Insert/Delete | O(log n) expected | O(log n) worst-case |
| Balancing mechanism | Random height | Balancing rules and rotations |
| Structure | Multi-level linked list | Parent/child nodes |
| Extra memory | Multiple forward pointers | Child/parent pointers and balance metadata |
| Implementation | Easy to express via predecessors and splicing | Must handle rotation/rebalancing cases |
| Worst-case property | O(n) | O(log n) with a properly balanced tree |

A skip list is suitable when you want an ordered structure with relatively straightforward update algorithms and can accept expected guarantees. If strict worst-case bounds are required, a balanced tree is the better choice.

## 19. Common pitfalls

| Error | Consequence | How to avoid |
| --- | --- | --- |
| Storing only one pointer for every node | Cannot build upper levels | Each node has `forward` matching its height |
| Upper level contains a node absent from lower levels | Breaks subset invariant | A node of height h must appear on all levels 0..h−1 |
| Searching only at upper levels | May miss keys between two upper-level nodes | Always finish by checking level 0 |
| Inserting without saving per-level predecessors | Do not know where to splice pointers | Use the `update` array |
| Linking predecessor before saving old next | Loses the rest of the list | Assign `new.forward` first, then `predecessor.forward` |
| Inserting only at level 0 | New node does not appear at its chosen levels | Splice on all levels below the node's height |
| Deleting node only at level 0 | Upper levels retain pointers to the deleted node | Unlink on every level where `candidate` appears |
| Not lowering `self.level` after delete | Unnecessarily traverses empty levels | Decrement `level` when HEAD has no forward pointer at top level |
| Not updating `size` | `len(skiplist)` is wrong | Increment/decrement `size` exactly once per successful insert/delete |
| Inconsistent duplicate handling | May unexpectedly have multiple nodes with the same key | Specify update, reject, or multimap policy |
| Mutating key after insert | List is no longer ascending | Delete then reinsert |
| Choosing `max_level` too low | Upper levels saturate when n grows | Estimate `n_max` and leave headroom |
| Treating O(log n) as worst-case | Misjudges performance guarantees | Explicitly state expected O(log n), worst-case O(n) |

## 20. Invariant checker

A validation function can traverse level 0 and confirm that higher levels are properly ordered sublists. The following snippet is for debugging on small datasets:

~~~python
def validate_skip_list(skip):
    if len(skip.head.forward) != skip.max_level:
        raise AssertionError("HEAD does not have max_level pointers")
    if not 1 <= skip.level <= skip.max_level:
        raise AssertionError("active level is invalid")

    level_zero = []
    level_zero_ids = set()
    current = skip.head.forward[0]
    previous_key = None
    has_previous = False

    while current is not None:
        if len(current.forward) < 1:
            raise AssertionError("node lacks level 0")
        if len(current.forward) > skip.max_level:
            raise AssertionError("node exceeds max_level")
        if id(current) in level_zero_ids:
            raise AssertionError("cycle detected at level 0")
        if has_previous and not previous_key < current.key:
            raise AssertionError("level 0 is not strictly increasing")
        level_zero_ids.add(id(current))
        level_zero.append(current)
        previous_key = current.key
        has_previous = True
        current = current.forward[0]

    if len(level_zero) != skip.size:
        raise AssertionError("size does not match level 0")

    level_node_ids = []
    for level in range(skip.level):
        current = skip.head.forward[level]
        previous_key = None
        has_previous = False
        seen = set()

        while current is not None:
            if level >= len(current.forward):
                raise AssertionError("node missing pointer at traversed level")
            if id(current) not in level_zero_ids:
                raise AssertionError("upper level contains node absent from level 0")
            if id(current) in seen:
                raise AssertionError("forward cycle detected")
            if has_previous and not previous_key < current.key:
                raise AssertionError("level is not strictly increasing")
            seen.add(id(current))
            previous_key = current.key
            has_previous = True
            current = current.forward[level]

        level_node_ids.append(seen)

    for level in range(1, skip.level):
        if not level_node_ids[level].issubset(level_node_ids[level - 1]):
            raise AssertionError("upper level is not a subset of lower level")

    if skip.level > 1 and skip.head.forward[skip.level - 1] is None:
        raise AssertionError("highest active level is empty")
    for level in range(skip.level, skip.max_level):
        if skip.head.forward[level] is not None:
            raise AssertionError("level beyond active level still has nodes")
    return True
~~~

The function above validates the active levels. In production code, do not run the validator after every operation because it takes O(n) or more; use it in tests and debugging.

## 21. Mini project: ordered product price index

**Context:** A store needs to store products by numeric ID and support fast lookup, adding new items, updating prices, and deleting products. Queries commonly search for a specific ID or iterate over products in ascending ID order.

### 21.1. Requirements

- Use a comparable `product_id` as key.
- Use `value` to store product name and price.
- `search` returns found status and value.
- `insert` adds a new key or updates value if the key exists.
- `delete` returns `True`/`False`.
- Iterate `items` in ascending key order.
- Track `size` accurately.

### 21.2. Invariants

- Each `product_id` has at most one node.
- Level 0 contains all `product_id`s in ascending order.
- Higher levels contain only subsets of lower levels.
- `search` does not mutate the key set.
- Inserting a new key increments `size` by exactly 1; updating an existing key leaves `size` unchanged.
- Successful `delete` decrements `size` by exactly 1; deleting a missing key does not change `size`.

### 21.3. Test data

~~~python
products = SkipList(seed=42)
products.insert(105, {"name": "Keyboard", "price": 750000})
products.insert(101, {"name": "Mouse", "price": 250000})
products.insert(120, {"name": "Monitor", "price": 3200000})

assert products.search(101)[0] is True
assert [key for key, _value in products.items()] == [101, 105, 120]

products.insert(105, {"name": "Keyboard", "price": 700000})
assert len(products) == 3
assert products.search(105)[1]["price"] == 700000

assert products.delete(101) is True
assert products.delete(999) is False
assert [key for key, _value in products.items()] == [105, 120]
assert validate_skip_list(products)
~~~

### 21.4. Completion criteria

The project meets requirements when every operation preserves level-0 ordering, creates no duplicate keys, keeps upper levels as subsets of lower levels, maintains accurate `size`, and analyzes operation costs in expectation.

## 22. Practice exercises and hints

### Exercise 1 — Base level

Which level contains all keys in a skip list?

**Hint:** Level 0.

### Exercise 2 — Node height

Which levels does a node of height 3 appear in?

**Hint:** Levels 0, 1, and 2.

### Exercise 3 — Ordering invariant

Why must every level maintain keys in ascending order?

**Hint:** Search relies on moving horizontally while the next key is smaller than the target key; if order is broken, the algorithm may skip over the target key.

### Exercise 4 — Probability

With p = 1/2, what is the probability that a node has height at least 4?

**Hint:** p^3 = 1/8.

### Exercise 5 — Expected height

With p = 1/4 and unbounded levels, what is the expected number of pointers per node?

**Hint:** 1/(1−p) = 4/3.

### Exercise 6 — Search

If on a level the next node has a key greater than k, what does the algorithm do?

**Hint:** Drop down to a lower level at the current node.

### Exercise 7 — Predecessor

Which node does `update[i]` store?

**Hint:** The last node at level i whose key is smaller than the key being searched/inserted/deleted.

### Exercise 8 — Insert

At which levels does a new node of height 2 need to be spliced?

**Hint:** Level 0 and level 1.

### Exercise 9 — Splicing order

Why must `new.forward[i]` be assigned before `update[i].forward[i]`?

**Hint:** To preserve the old next node and avoid losing the remainder of the list.

### Exercise 10 — Delete

From how many levels must a node of height 4 be removed?

**Hint:** Four levels: 0, 1, 2, 3.

### Exercise 11 — Empty levels

When the highest level has no data nodes remaining, what must be updated?

**Hint:** Decrement the active `level`; HEAD keeps its full maximum-length forward array.

### Exercise 12 — Duplicate

In this lesson's implementation, what does inserting an existing key do?

**Hint:** Updates `value`, returns `False`, and does not increment `size`.

### Exercise 13 — Expected complexity

What is the expected cost of search, insert, and delete when p is constant and `max_level` is appropriate?

**Hint:** O(log n).

### Exercise 14 — Worst case

If every node only has level 0, what is the cost of search?

**Hint:** O(n), because the structure becomes a linked list.

### Exercise 15 — Memory

With p = 1/2, how many level pointers does each node have on average when ignoring the `max_level` cap?

**Hint:** 1/(1−1/2) = 2.

### Exercise 16 — max_level

What can happen if `max_level` is too small relative to the number of keys?

**Hint:** Many nodes hit the height ceiling, the top level becomes dense, and search performance can degrade.

### Exercise 17 — Key mutation

Why should a key not be mutated directly after insertion?

**Hint:** The node may become out of order across multiple levels; delete and reinsert instead.

### Exercise 18 — Seed

What does the seed affect and what does it not affect?

**Hint:** Affects node heights/level shapes; does not change the key set or logical search results.

### Exercise 19 — Balanced trees

What is the most important time-guarantee difference between a skip list and a balanced tree?

**Hint:** A skip list is O(log n) expected with O(n) worst-case; a properly balanced tree has O(log n) worst-case.

### Exercise 20 — Post-update invariants

After insert or delete, which properties should be checked?

**Hint:** Level 0 is ascending, upper levels are subsets, each node has enough forward pointers, `size` is accurate, and the highest active level is non-empty.

## 23. Checklist and summary

Before finalizing a skip list, check:

1. **Ordering:** do all levels increase under the same comparator?
2. **Level 0:** does it contain all keys exactly once?
3. **Height:** does a node of height h have forward pointers from 0 to h−1?
4. **HEAD:** does it have `max_level` pointers?
5. **Random level:** does it always return height at least 1 and at most `max_level`?
6. **Search:** does it move horizontally then drop down, finally checking level 0?
7. **Predecessor:** does `update` record the exact predecessor at each level?
8. **Insert:** does it splice at every level the new node participates in?
9. **Delete:** does it unlink at every level where the node appears?
10. **Level:** does it lower the active level when the top level becomes empty?
11. **Duplicate:** is the update/reject/multi-value policy clear?
12. **Size:** does it increment/decrement only when the key count actually changes?
13. **Key:** is mutating a key after insertion avoided?
14. **Complexity:** are expected O(log n) and worst-case O(n) distinguished?
15. **Capacity:** is `max_level` suitable for the expected scale n?
16. **Test:** are first, last, duplicate, non-existent keys, and multi-level node deletions tested?

### Points to remember

- A skip list is a multi-level linked list; level 0 holds all keys.
- Node heights are chosen randomly, making upper levels progressively sparser.
- Search moves horizontally on the current level and drops down when the next step is no longer smaller than the key.
- Insert and delete find predecessors at each level using the `update` array.
- Insert splices the node at levels 0 through `height−1`; delete unlinks the node from every level it participates in.
- With fixed p and sufficiently large `max_level`, search/insert/delete have O(log n) expected cost.
- Worst-case remains O(n); expected memory is O(n).
- Duplicate-key policy, key ordering, and `max_level` must be clearly defined.

**Conclusion:** A skip list extends an ordered linked list with sparse link levels where each node's height is chosen randomly. Search leverages upper levels to skip many elements; insert and delete use a predecessor array to update pointers at the exact positions. The structure achieves O(log n) expected time for the three main operations while keeping the implementation relatively straightforward, though its worst case remains O(n). Preserve ordering invariants across levels, handle nodes across every level they participate in, and specify duplicate-key policies clearly so your skip list operates correctly.
