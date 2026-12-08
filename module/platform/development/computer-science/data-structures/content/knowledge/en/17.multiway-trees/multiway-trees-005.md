# Searching Keys Inside a Node and Selecting a Child Branch

In a **multiway search tree**, a node can store multiple sorted keys and have multiple children. When searching for a key, the algorithm first determines whether the key resides directly in the current node; if not, it selects **exactly one child branch** based on the value interval that branch is responsible for. This is an important difference from a BST: a multiway node may need to compare the key against multiple separator keys before descending.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will establish the ordering invariant inside a node, understand how the key domain is partitioned into intervals, use **lower bound** and **upper bound** to locate positions in the key list, and apply this to **B-trees** and **B+ trees**. The lesson also analyzes duplicate keys, range queries, CPU/I/O costs, and common mistakes when selecting the wrong branch.

## 1. From Binary Nodes to Multiway Nodes

In a BST, a node typically holds one key and at most two children:

~~~text
       30
      /  \
    <30  >30
~~~

In a multiway search tree, a node can contain multiple keys:

~~~text
              [20 | 40 | 70]
             /     |     |     \
            C0    C1    C2     C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 70
C3: key > 70
~~~

For a node with k distinct keys sorted in ascending order, there are typically **k + 1 child branches**. The keys in the node serve as **separator keys**, partitioning the value domain into disjoint intervals.

In a standard B-tree, keys can be stored in both **internal nodes** and **leaf nodes**. If the key is found in an internal node, the search succeeds immediately. In a B+ tree, internal nodes typically store only separators for routing; data records reside at the leaves, so even encountering a key equal to a separator still requires descending to a leaf according to the structure's convention.

## 2. Ordering Invariant of a Multiway Node

Suppose node x contains k keys:

\[
a_0 < a_1 < \dots < a_{k-1}.
\]

The node has k + 1 children:

\[
C_0,C_1,\dots,C_k.
\]

Under the **distinct keys, no duplicates** convention, the key domains are:

| Branch | Allowed key interval |
| --- | --- |
| C0 | key < a0 |
| C1 | a0 < key < a1 |
| C2 | a1 < key < a2 |
| ... | ... |
| Ck-1 | a(k-2) < key < a(k-1) |
| Ck | key > a(k-1) |

If the node is a leaf node, it has no children and its keys remain sorted.

**Tree-wide invariant:** every key in a subtree must fall within the interval defined by all separators along the path from the root to that node. Checking only keys within the same node is not enough; a key could be placed in the wrong interval relative to an ancestor separator.

## 3. Example of Branch Selection Using Key Intervals

Consider node:

~~~text
                 [20 | 40 | 70]
                /     |     |     \
              C0     C1    C2      C3
~~~

We can search for keys as follows:

| Search key | Comparison | Action |
| --- | --- | --- |
| 12 | 12 < 20 | Go to C0 |
| 20 | Equals first separator | Found in node if B-tree |
| 31 | 20 < 31 < 40 | Go to C1 |
| 40 | Equals second separator | Found in node if B-tree |
| 55 | 40 < 55 < 70 | Go to C2 |
| 70 | Equals last separator | Found in node if B-tree |
| 95 | 95 > 70 | Go to C3 |

An in-node search must distinguish three outcomes:

1. **Equal to a stored key:** return the key position if the structure stores data at this node.
2. **Between two keys:** choose the corresponding intermediate child.
3. **Smaller than all or larger than all:** choose the first or last child.

For a B-tree node, case 1 finishes the search. For a B+ tree internal node, the separator is not the data record; we continue down the child dictated by the separator convention.

## 4. Insertion Position in the Key List: Lower Bound

To choose a branch efficiently, we need **the first position whose key is greater than or equal to key**. This position is called the **lower bound**:

\[
lower\_bound(A,key)=\min\{i\mid A[i]\ge key\}.
\]

If no element satisfies the condition, the result is **len(A)**.

Example:

~~~text
A = [20, 40, 70]

key = 12 -> lower_bound = 0
key = 20 -> lower_bound = 0
key = 31 -> lower_bound = 1
key = 40 -> lower_bound = 1
key = 55 -> lower_bound = 2
key = 95 -> lower_bound = 3
~~~

For a B-tree storing distinct keys:

- If index i is less than k and A[i] == key, the key is inside the node.
- If not equal, descend into **children[i]**.

The reason is that A[i] is the first separator not less than key. When not equal, key lies in the interval immediately preceding separator A[i], which is branch i.

## 5. Implementing Lower Bound with Binary Search

Since keys in a node are sorted in ascending order, we can use **binary search**:

~~~python
def lower_bound(keys, target):
    """First index i such that keys[i] >= target."""
    lo = 0
    hi = len(keys)

    while lo < hi:
        mid = (lo + hi) // 2
        if keys[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    return lo


keys = [20, 40, 70]
assert lower_bound(keys, 12) == 0
assert lower_bound(keys, 20) == 0
assert lower_bound(keys, 31) == 1
assert lower_bound(keys, 40) == 1
assert lower_bound(keys, 55) == 2
assert lower_bound(keys, 95) == 3
~~~

**Loop invariant:**

- Every index smaller than lo has a key smaller than target.
- Every index from hi onward has a key greater than or equal to target.
- The true lower bound position always lies in [lo, hi).

Each step halves the length of the active range, so time complexity is **O(log(k + 1))** for k keys in the node; auxiliary space is O(1).

## 6. Linear Search or Binary Search Inside a Node?

A node with few keys can use linear scan:

~~~python
def lower_bound_linear(keys, target):
    i = 0
    while i < len(keys) and keys[i] < target:
        i += 1
    return i
~~~

Comparison:

| Search method | In-node time | Characteristics |
| --- | --- | --- |
| Linear scan | O(k) | Simple, sequential access, can be fast for very small nodes |
| Binary search | O(log k) | Fewer comparisons when nodes hold many keys |

In practice, B-trees typically place many keys on a **storage page**. A node can be large enough that binary search substantially cuts comparisons. However, linear scan can still be effective when key count is small or data sits contiguously in cache. Choosing between them should be guided by node size, comparator cost, and empirical measurement.

**Do not confuse comparison count with page read count:** if all keys in a node reside in a page already loaded into RAM, binary search reduces CPU comparisons but does not necessarily reduce disk I/O for that node.

## 7. Search Algorithm in a B-tree

In a B-tree, each node stores sorted keys and may hold corresponding records. If a node has k keys, an internal node has k + 1 children.

Algorithm:

1. Start at root.
2. Find the lower bound of key in node.keys.
3. If the index is valid and the key equals key, return the node and position.
4. If node is a leaf, report not found.
5. If node is internal, descend into children[i].
6. Repeat until found or a leaf is reached.

~~~text
search_btree(node, key):
    while node != NIL:
        i = lower_bound(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return (node, i)

        if node is leaf:
            return NOT_FOUND

        node = node.children[i]

    return NOT_FOUND
~~~

**Why choose children[i]?** Lower bound returns the first separator not less than key. If key does not equal that separator, key must lie in the interval preceding the separator, which is managed by children[i]. If i equals the key count, key is greater than all separators and descends into the last child.

## 8. Tracing a Concrete Search in a B-tree

Suppose the root has keys [20, 40, 70], and subtrees are shown as:

~~~text
                     [20 | 40 | 70]
                    /      |      |      \
             [5 | 12]  [25 | 31] [50 | 60] [80 | 95]
~~~

Search for **31**:

1. At root, lower bound of 31 is index 1, since 40 is the first key not less than 31.
2. 31 does not equal 40.
3. Descend into children[1], which is node [25 | 31].
4. In this node, lower bound of 31 is 1.
5. Key at index 1 equals 31, return found.

Search for **55**:

1. At root, lower bound of 55 is 2, separator is 70.
2. 55 does not equal 70, go to children[2].
3. Node [50 | 60] gives lower bound 1.
4. 55 does not equal 60 and this is a leaf, return NOT_FOUND.

Search for **72**:

1. At root, lower bound is 3, equal to the key count.
2. Go to children[3], node [80 | 95].
3. 72 is less than 80 and the node is a leaf, not found.

This example illustrates the search path rather than a full B-tree under all degree parameters; in a real B-tree, minimum/maximum key counts per node are also constrained by tree degree.

## 9. B-tree and Minimum Degree t

A common B-tree definition uses **minimum degree t**, with t ≥ 2:

- A node has at most **2t − 1 keys**.
- A non-root node has at least **t − 1 keys**.
- An internal node with k keys has exactly **k + 1 children**.
- A non-root internal node has at least **t children**.
- The root, if not a leaf, has at least **2 children**.
- All leaves lie at the same depth.

Example t = 2:

| Property | Bound |
| --- | --- |
| Min keys in non-root node | 1 |
| Max keys per node | 3 |
| Max children of internal node | 4 |
| Min children of non-root internal node | 2 |

Because a single node can hold many keys, B-tree height is substantially smaller than a BST with the same key count. Increasing t increases keys per page and reduces levels, though each node requires more search work.

## 10. Implementing Node Structure and B-tree Search in Python

We use a minimal representation for searching. Leaf nodes have an empty children list; internal nodes have k + 1 children for k keys.

~~~python
class BTreeNode:
    def __init__(self, keys=None, children=None):
        self.keys = [] if keys is None else list(keys)
        self.children = [] if children is None else list(children)

    @property
    def is_leaf(self):
        return len(self.children) == 0


def btree_search(root, key):
    node = root

    while node is not None:
        i = lower_bound(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return node, i

        if node.is_leaf:
            return None

        if len(node.children) != len(node.keys) + 1:
            raise ValueError("B-tree node has invalid child count")

        node = node.children[i]

    return None


tree = BTreeNode(
    [20, 40, 70],
    [
        BTreeNode([5, 12]),
        BTreeNode([25, 31]),
        BTreeNode([50, 60]),
        BTreeNode([80, 95]),
    ],
)

found = btree_search(tree, 31)
assert found is not None
assert found[0].keys[found[1]] == 31
assert btree_search(tree, 55) is None
assert btree_search(tree, 12)[0].keys == [5, 12]
~~~

The function returns **(node, index)** instead of just True/False so callers can retrieve the record or update an associated value. If an application only needs an existence check, it can return a boolean or use a uniform result type for both success and failure.

**The code above focuses on search:** it checks child counts when entering an internal node, but does not verify full B-tree invariants such as tree-wide ordering, leaf depth, and key-count limits. Node data must be built or validated according to the B-tree contract separately.

## 11. B+ Tree: Separators for Routing, Data at Leaves

A B+ tree stores data differently from a B-tree:

- **Internal nodes** mainly store separators and child pointers.
- **Data records** are stored in leaf nodes.
- Leaf nodes are commonly linked together in order to support range scans.

In this lesson we use the convention that a separator is the **smallest key of the right subtree**:

~~~text
              [20 | 40 | 70]
             /     |     |     \
            C0    C1    C2     C3

C0: key < 20
C1: 20 <= key < 40
C2: 40 <= key < 70
C3: key >= 70
~~~

Under this convention, if key equals a separator, we must go into the **right subtree** containing that separator. Therefore, a B+ tree uses **upper bound** to pick the child:

\[
upper\_bound(S,key)=\min\{i\mid S[i]>key\}.
\]

Core difference:

| Structure | When key equals a key in an internal node |
| --- | --- |
| **B-tree** | Can return immediately because that key is a data key |
| **B+ tree** | Separator only routes; continue down to the leaf following separator rules |

B+ tree variants may choose other separator conventions; what matters is that interval conditions and child selection stay consistent with that convention.

## 12. Upper Bound and Searching in a B+ Tree

Upper bound returns the first index whose separator is **strictly greater than** key:

~~~python
def upper_bound(keys, target):
    """First index i such that keys[i] > target."""
    lo = 0
    hi = len(keys)

    while lo < hi:
        mid = (lo + hi) // 2
        if target < keys[mid]:
            hi = mid
        else:
            lo = mid + 1

    return lo


separators = [20, 40, 70]
assert upper_bound(separators, 12) == 0
assert upper_bound(separators, 20) == 1
assert upper_bound(separators, 31) == 1
assert upper_bound(separators, 40) == 2
assert upper_bound(separators, 70) == 3
assert upper_bound(separators, 95) == 3
~~~

Searching in a B+ tree under the **min of right child** separator convention:

~~~python
def bplus_find_leaf(root, key):
    node = root

    while node is not None and not node.is_leaf:
        i = upper_bound(node.keys, key)
        if len(node.children) != len(node.keys) + 1:
            raise ValueError("B+ tree internal node has invalid child count")
        node = node.children[i]

    return node


def bplus_search(root, key):
    leaf = bplus_find_leaf(root, key)
    if leaf is None:
        return None

    i = lower_bound(leaf.keys, key)
    if i < len(leaf.keys) and leaf.keys[i] == key:
        return leaf, i
    return None
~~~

**Why use upper bound in internal nodes but lower bound in leaves?** In internal nodes, equality must branch right per the separator convention. In the leaf, we need the first position with a key equal to or greater than target to check whether the record actually exists.

## 13. Illustrating Equality in a B+ Tree

Suppose:

~~~text
                [20 | 40 | 70]
               /     |     |     \
          L0       L1      L2      L3
        [5,12]  [20,31] [40,60] [70,95]
~~~

Under the min-right convention:

- Search 20: upper bound of separators [20,40,70] is 1, go to L1; at leaf, lower bound finds 20.
- Search 40: upper bound is 2, go to L2; at leaf, finds 40.
- Search 70: upper bound is 3, go to L3; at leaf, finds 70.
- Search 35: upper bound is 1, go to L1; lower bound at leaf returns the end position, key 35 is absent.

**Do not return success just upon seeing 20 in an internal node.** A separator may be a routing copy from a leaf; the target record must still be confirmed at the leaf.

## 14. Duplicate Keys and Separator Rules

Duplicate keys must be explicitly addressed because they directly affect branch selection.

Common policies:

1. **Unique keys:** each key has one record; duplicate insert updates the record or signals an error.
2. **Occurrence counting:** store one key along with a count or list of records in a single entry.
3. **Multiple records per key:** use a composite key (key, record_id) to impose a total order, or keep duplicate records grouped together.

For a B+ tree using min-of-right-child separators and upper-bound routing, the interval condition is **left child < separator, right child >= separator**. If the same duplicate key appears on both sides of a separator, this interval invariant breaks.

Therefore, if a key has multiple records that can span multiple leaves:

- Use a **composite key** such as (key, unique_id) to establish a distinct order per record.
- Or ensure the entire group of records sharing a key stays inside one leaf entry/bucket.
- When searching by the original key, use lower/upper bound on the key prefix and scan all records matching that key per the design.

**Do not arbitrarily swap upper bound for lower bound** just to find a single copy. Doing so can send queries into the wrong branch relative to the tree's separator invariant.

## 15. Range Queries in a B+ Tree

Links between leaves are a major advantage of B+ trees for range queries.

Suppose we need all keys in [25, 65]:

1. Use internal-node separators to find the leaf that can contain the first key ≥ 25.
2. At that leaf, use lower bound to find the first position ≥ 25.
3. Read keys from that position onward.
4. When reaching the end of a leaf, follow the next pointer to the subsequent leaf.
5. Stop upon encountering a key > 65.

~~~text
Root / internal separators
          |
          v
      Leaf L1: [20, 31]
                   └──── next ────► Leaf L2: [40, 60]
                                         └──── next ────► Leaf L3: [70, 95]

Range [25, 65]:
    skip 20
    emit 31, 40, 60
    see 70 > 65 and stop
~~~

If the tree has height h, reaching the first leaf takes O(h) node traversals; then reading q matching keys takes O(q) in emitted records, plus page/leaf transition costs. Total time is commonly expressed as **O(h + q)** when leaves are linked and each page's data is read sequentially.

## 16. Search Cost and the Effect of Fan-out

Let:

- **n:** number of keys or records.
- **f:** fan-out, maximum children of a node.
- **k:** number of keys in a specific node, typically k ≤ f − 1.
- **h:** height counted as nodes on a root-to-leaf path.

In a balanced B-tree/B+ tree, all leaves share the same depth and fan-out is relatively large, so:

\[
h=O(\log_f n).
\]

If binary search is used inside nodes:

- Each level takes O(log f) CPU comparisons.
- Traverses O(log_f n) levels.
- Total comparisons roughly O(log f · log_f n) = O(log n).

If linear scan is used in each node:

- Each level can take O(f) comparisons.
- Total is O(f log_f n) in a simple comparison model.

In databases, an equally important target is **number of page reads**. An exact search typically reads or accesses roughly O(log_f n) nodes/pages if the root is cached and each node corresponds to a page. Increasing fan-out reduces levels and I/O, but makes nodes larger, adds more separators, and increases in-node search work.

## 17. Invariants to Check Before Trusting Search Results

A valid multiway node requires:

1. **Sorted keys:** keys[i] < keys[i+1] when using distinct keys.
2. **Exact child count:** internal node has len(children) = len(keys) + 1.
3. **Leaves have no children:** under the representation used in this lesson.
4. **Valid child key domains:** every key in children[i] lies in the interval defined by the separators.
5. **Consistent leaf depth:** in a balanced B-tree/B+ tree, all leaves sit at the same depth.
6. **Key-count bounds:** does not exceed max keys and (except root) does not drop below min keys for the chosen degree.
7. **No unintended cycles or shared nodes:** each node belongs to a unique tree position, aside from B+ tree leaf links.

An invalid example:

~~~text
Parent node: [20 | 40]
children[1] must only contain keys 20 < key < 40

Yet children[1] has [25, 45]
                         ^^
45 violates the interval because it is greater than separator 40.
~~~

A search algorithm can still execute and return NOT_FOUND for 45 even though key 45 exists in a misplaced subtree. This is a **structural** bug, not a lower-bound bug.

## 18. Testing Search Paths and Edge Cases

Important cases:

| Case | Expected outcome to verify |
| --- | --- |
| Key equals separator in B-tree | Return immediately at node |
| Key smaller than all separators | Pick first child |
| Key larger than all separators | Pick last child |
| Key between two separators | Pick exact intermediate child |
| Key absent at leaf | NOT_FOUND |
| Node with one key | Has two branches if internal |
| Node at maximum keys | lower/upper bound still works at start/end |
| B+ tree key equals separator | Go to right child per min-right |
| B+ tree key absent at leaf | NOT_FOUND even if equal to an upper-level separator |
| Duplicate keys | Obey exact unique/count/composite key policy |
| Empty tree | NOT_FOUND |
| Structural wrong child count | Raise structural error, do not index arbitrarily |

Lower bound and upper bound can be tested independently with values before, equal to, between, and after elements:

~~~python
values = [20, 40, 70]

for key, expected in [
    (10, 0), (20, 0), (21, 1),
    (40, 1), (41, 2), (70, 2), (90, 3),
]:
    assert lower_bound(values, key) == expected

for key, expected in [
    (10, 0), (20, 1), (21, 1),
    (40, 2), (41, 2), (70, 3), (90, 3),
]:
    assert upper_bound(values, key) == expected
~~~

## 19. Common Mistakes and Choosing a Structure

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Assuming a multi-key node has the same number of children | Wrong branch or missing branch | Internal node with k keys needs k + 1 children |
| Forgetting to keep keys sorted | lower bound / binary search gives wrong results | Keep keys ascending after every update |
| Using children[i+1] after computing lower bound | Enters the interval to the right of separator | In B-tree, if not equal to key, go to children[i] |
| Using lower bound for B+ min-right | Key equal to separator wrongly branches left | Use upper bound in internal nodes |
| Returning upon seeing separator in B+ tree | Confuses routing key with data record | Continue searching down to the leaf |
| Checking keys only inside a single node | Misses out-of-interval keys in descendants | Check upper/lower bounds along entire path |
| Failing to define duplicate keys | May miss copies in another leaf | Use unique keys, counts, or composite keys |
| Confusing in-node binary search with I/O count | Misjudges storage performance | Separate CPU comparisons from page accesses |
| Assuming any multiway tree is balanced | Misestimates height | Apply O(log_f n) only when balance invariants hold |
| Traversing B+ tree leaves by returning to root each time | Wastes many path lookups | Follow next links between leaves |

### Choosing B-tree or B+ Tree?

- Choose **B-tree** when the data model and implementation want records stored in both internal nodes and leaves; finding a separator can terminate early.
- Choose **B+ tree** when you need key ranges / range scans, want lean internal nodes for higher fan-out, and can scan data sequentially via leaf links.
- Choose a **self-balancing BST** when data fits primarily in RAM, nodes hold few keys, and ordered operations are needed.
- Choose a **hash map** when only exact lookups are required and neither ordering nor range queries are needed.

## 20. Search Workflow and Self-Check Questions

When implementing key lookup in a multiway tree:

1. **Identify the variant:** general multiway search tree, B-tree, or B+ tree.
2. **Clarify the role of keys in nodes:** data keys or routing separators?
3. **Clarify child intervals:** how do separators split left/right intervals, especially on equality?
4. **Keep keys ascending:** all insert/split/merge operations must preserve order.
5. **Choose the right bound:** B-tree uses lower bound to match or select a child; B+ min-right uses upper bound internally and lower bound at leaves.
6. **Verify arity:** internal node with k keys must have k + 1 children.
7. **Handle duplicates:** specify unique, count, group, or composite key.
8. **Measure costs:** levels/page accesses, in-node comparisons, and output data volume.
9. **Test boundaries:** before, equal to, between, and after every separator; first/last leaves; absent keys.

### Self-Check Questions

1. How many child branches does a node with k distinct keys need? Why?
2. Given keys = [20, 40, 70], which branch should key = 55 take?
3. What is the first position returned by lower bound? What does it return if no element matches?
4. Why does a B-tree use lower bound and select children[i] when the key does not equal the separator?
5. In a B+ tree using the smallest key of the right child as separator, why must equality branch right?
6. Distinguish the role of lower bound at a leaf from upper bound at an internal node in a B+ tree.
7. Why can't you return immediately when a key equals a B+ tree separator?
8. When allowing multiple records per key, why might composite keys or record groups be needed?
9. If a node has 3 keys but only 3 children, which invariant is violated?
10. How do linear search and binary search inside a node differ in CPU work?
11. Why does increasing fan-out usually reduce levels and page accesses?
12. Why can searching for a key still fail even if that key exists in a subtree placed in the wrong interval?
13. How does a B+ tree use links between leaves to improve range queries?
14. When should you choose a self-balancing BST or a hash map instead of a multiway tree?

**Key takeaways:** a node with k sorted keys typically has **k + 1 branches**, each responsible for a value interval. In a **B-tree**, lower bound both checks for a key inside the node and identifies children[i] if not equal. In a **B+ tree** with min-of-right-child separators, use upper bound to route equality to the right, then lower bound to verify the record at the leaf. Correct search relies on **tree-wide interval invariants**, duplicate-key rules, and valid child counts; performance depends on level count, in-node comparisons, and page-read costs.
