# Finding the Nearest Key Using Floor and Ceiling Bounds

In a system storing sorted scores, temperatures, or timestamps, we sometimes need the **existing value closest to a target**. If the target does not exist in the tree, we do not need to scan all data: in a **Binary Search Tree (BST)**, we only need to find two candidates bracketing the target — the largest key not exceeding the target and the smallest key not less than the target. These two candidates are called **floor/predecessor** and **ceil/successor** depending on the inclusive or exclusive convention specified.

Finding both bounds exploits the BST invariant: every key in the left subtree is smaller than the node's key, and every key in the right subtree is greater than the node's key (in the version without duplicate keys). We can descend from the root along a single path, updating the best candidate whenever turning left or right. Time complexity is **O(h)** where h is tree height — O(log n) when balanced, but O(n) when skewed.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose the right structure. This lesson clarifies **lower bound, upper bound, floor, ceil, predecessor, successor**, finding the nearest key, ordering and distance requirements, and edge cases.

## 1. Learning Objectives

After this lesson, you can:

1. State the BST invariant and explain why finding a bound only needs a single path from the root.
2. Distinguish **lower bound**, **upper bound**, **floor**, **ceil**, **predecessor**, and **successor** by comparison convention.
3. Implement floor/ceil lookups iteratively in O(h) time and O(1) auxiliary space.
4. Find both bracketing candidates simultaneously in a single pass.
5. Pick the nearest key by distance when the key domain has an appropriate metric, such as real numbers or timestamps.
6. Handle keys equal to target, targets smaller than all keys, targets larger than all keys, empty trees, and missing candidates.
7. Define policies when multiple records share a key or when two candidates are equidistant.
8. Distinguish bound search in a BST from linear search, binary search on a sorted array, and range queries.
9. Analyze O(h), distinguish balanced trees from skewed trees, and recognize when AVL/Red-Black trees or another ordered structure is needed.

## 2. Invariant of a Binary Search Tree

### 2.1. Ordering Rule

An ordered BST satisfies:

- Every key in the **left subtree** of node u is smaller than u's key.
- Every key in the **right subtree** of node u is greater than u's key.
- Both subtrees are also BSTs under the same rule.

In this lesson, sample code uses a BST **without duplicate keys**: each key appears at most once. If an application has multiple records with the same key, we examine dedicated policies in Section 12.

Example:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

In the tree above:

- The left subtree of 50 contains keys smaller than 50.
- The right subtree of 50 contains keys greater than 50.
- In the subtree rooted at 30, keys 20 and 40 continue to satisfy the invariant.
- In the subtree rooted at 70, keys 60 and 80 continue to satisfy the invariant.

### 2.2. Standard Lookup

When searching for key x:

1. If x equals the current node's key, found.
2. If x is smaller than the current key, any matching key (if present) can only lie in the left subtree.
3. If x is greater than the current key, any matching key can only lie in the right subtree.

~~~python
def search(root, target):
    current = root

    while current is not None:
        if target == current.key:
            return current

        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

Finding floor/ceil has the same structure, except that when the current node is not an exact match, we may save it as a **provisional candidate** and continue in the direction that might hold a better key.

### 2.3. Why Follow Only One Branch?

If `target` is smaller than the current key, every node in the right subtree is greater than the current key, and therefore strictly greater than `target`. None of them can be the **largest key ≤ target**, nor can they be a better **smallest key ≥ target** than candidates already seen in the desired direction. We only need to go left.

Similarly, if `target` is greater than the current key, every key in the left subtree is smaller than the current key, so it cannot improve a larger-side bound. We only need to go right.

This is why bound lookup in a BST follows a single path instead of visiting every node.

## 3. Standardizing Floor and Ceiling Terminology

Names vary across books, libraries, and languages. To avoid ambiguity, this lesson uses the following definitions for a sorted ascending set of keys:

| Name | Definition | Relative to target | Common aliases |
| --- | --- | --- | --- |
| **Floor** | Largest key not exceeding target | `key <= target` | inclusive predecessor |
| **Strict predecessor** | Largest key smaller than target | `key < target` | strict predecessor |
| **Ceil** | Smallest key not smaller than target | `key >= target` | inclusive successor |
| **Strict successor** | Smallest key greater than target | `key > target` | strict successor |
| **Lower bound** | First element not smaller than target | `key >= target` | equivalent to ceil |
| **Upper bound** | First element greater than target | `key > target` | strict successor |

In some texts, "lower bound" may be used in a different sense. Therefore, when designing an API, document the exact **`<`, `<=`, `>`, or `>=` condition** instead of only naming it `lower` or `upper`.

Example with keys:

~~~text
[10, 20, 30, 40, 50]
~~~

and `target = 30`:

- `Floor(30) = 30`.
- `Strict predecessor(30) = 20`.
- `Ceil(30) = 30`.
- `Strict successor(30) = 40`.
- `Lower bound(30) = 30`.
- `Upper bound(30) = 40`.

If `target = 35`:

- `Floor(35) = 30`.
- `Strict predecessor(35) = 30`.
- `Ceil(35) = 40`.
- `Strict successor(35) = 40`.

If `target = 10`, strict predecessor does not exist; if `target = 50`, strict successor does not exist.

## 4. Finding Floor: Largest Key ≤ Target

### 4.1. Idea

We need the largest key satisfying:

\[
key \le target.
\]

At a node with key k:

- If `k == target`, k is the floor; return immediately.
- If `k < target`, k is a **floor candidate**. However, there may be a larger key in the right subtree that is still ≤ target, so continue right.
- If `k > target`, k and its entire right subtree are too large; go left to look for smaller keys.

### 4.2. Iterative Python Code

~~~python
def floor_node(root, target):
    """Return node with largest key <= target; None if none exists."""
    current = root
    candidate = None

    while current is not None:
        if current.key == target:
            return current

        if current.key < target:
            candidate = current
            current = current.right
        else:
            current = current.left

    return candidate
~~~

Example:

~~~python
# Uses the Node(key, left, right) class defined in Section 7.
~~~

### 4.3. Trace

With the BST:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Find `floor(45)`:

1. 45 < 50 → go left, no candidate yet.
2. 45 > 30 → save 30 as candidate, go right.
3. 45 > 40 → update candidate to 40, go right.
4. No more nodes → return 40.

Result: **floor(45) = 40**. Node 40 is the largest key in the tree not exceeding 45.

### 4.4. Invariant While Finding Floor

Throughout the loop:

- `candidate` is the largest key seen so far satisfying `candidate.key <= target`.
- If `current.key < target`, all keys in the left subtree are smaller than `current`, so none can beat `current` as floor; `current` becomes the candidate and we search the right.
- If `current.key > target`, `current` and its right subtree are all greater than `target`, so they cannot be the answer; only the left subtree remains possible.

When the search path ends, every region that could contain a key larger than `candidate` while still ≤ target has been eliminated. Thus `candidate` is the floor if one exists.

## 5. Finding Ceil: Smallest Key ≥ Target

### 5.1. Idea

We need the smallest key satisfying:

\[
key \ge target.
\]

At a node with key k:

- If `k == target`, return immediately.
- If `k > target`, k is a ceil candidate; continue left to look for a smaller key that is still ≥ target.
- If `k < target`, k and its entire left subtree are too small; go right.

### 5.2. Iterative Python Code

~~~python
def ceil_node(root, target):
    """Return node with smallest key >= target; None if none exists."""
    current = root
    candidate = None

    while current is not None:
        if current.key == target:
            return current

        if current.key > target:
            candidate = current
            current = current.left
        else:
            current = current.right

    return candidate
~~~

On the sample tree, find `ceil(45)`:

1. 45 < 50 → save 50 as candidate, go left.
2. 45 > 30 → go right.
3. 45 > 40 → go right.
4. No more nodes → return 50.

Result: **ceil(45) = 50**.

### 5.3. Invariant While Finding Ceil

- `candidate` is the smallest key seen so far satisfying `candidate.key >= target`.
- If `current.key > target`, the right subtree only has keys greater than `current` and cannot improve ceil; save `current` and go left.
- If `current.key < target`, `current` and its left subtree are all smaller than `target`; go right.

When done, `candidate` is the smallest key not smaller than `target`, if one exists.

## 6. Finding Floor and Ceil in a Single Pass

If the ultimate goal is to find the **nearest key**, we usually need both candidates:

- floor = largest key ≤ target.
- ceil = smallest key ≥ target.

Both can be found simultaneously along one path:

~~~python
def floor_ceil_nodes(root, target):
    """Return (floor_node, ceil_node), either side may be None."""
    current = root
    floor_candidate = None
    ceil_candidate = None

    while current is not None:
        if current.key == target:
            return current, current

        if current.key < target:
            floor_candidate = current
            current = current.right
        else:
            ceil_candidate = current
            current = current.left

    return floor_candidate, ceil_candidate
~~~

### 6.1. Tracing Both Candidates

Search around `target = 45` in the sample tree:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

| Current node | Comparison | Floor candidate | Ceil candidate | Next direction |
| ---: | --- | ---: | ---: | --- |
| 50 | 45 < 50 | — | 50 | Left |
| 30 | 45 > 30 | 30 | 50 | Right |
| 40 | 45 > 40 | 40 | 50 | Right |
| None | End | 40 | 50 | — |

Result:

\[
floor(45)=40,\qquad ceil(45)=50.
\]

These are the two keys adjacent to the target in sorted order. There is no need to fetch all keys and sort them again.

### 6.2. When Target Equals an Existing Key

If `current.key == target` is encountered, both inclusive floor and inclusive ceil equal that key. The function returns the same node in both positions:

~~~python
floor_node, ceil_node = floor_ceil_nodes(root, 40)

assert floor_node.key == 40
assert ceil_node.key == 40
assert floor_node is ceil_node
~~~

If the API requires **strict predecessor** and **strict successor**, keys equal to `target` must be skipped; see Section 8.

## 7. Complete Implementation and Runnable Example

### 7.1. Node Definition and Building a Sample BST

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def insert(root, key):
    if root is None:
        return Node(key)

    current = root

    while True:
        if key == current.key:
            # Sample policy: do not insert duplicate keys.
            return root

        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root
            current = current.right


root = None
for key in [50, 30, 70, 20, 40, 60, 80]:
    root = insert(root, key)
~~~

### 7.2. Combining the Bound Functions

~~~python
def floor_value(root, target):
    node = floor_node(root, target)
    return None if node is None else node.key


def ceil_value(root, target):
    node = ceil_node(root, target)
    return None if node is None else node.key


def floor_ceil_values(root, target):
    floor, ceil = floor_ceil_nodes(root, target)
    return (
        None if floor is None else floor.key,
        None if ceil is None else ceil.key,
    )


assert floor_value(root, 45) == 40
assert ceil_value(root, 45) == 50
assert floor_ceil_values(root, 45) == (40, 50)

assert floor_ceil_values(root, 40) == (40, 40)
assert floor_ceil_values(root, 10) == (None, 20)
assert floor_ceil_values(root, 90) == (80, None)
assert floor_ceil_values(None, 45) == (None, None)
~~~

These functions return `None` when the corresponding bound does not exist. In a real application, if `None` can also be a valid key, return a result with an existence flag or use a dedicated sentinel instead of using `None` for "no node."

### 7.3. Complexity of the Implementation

Each iteration follows exactly one left or right branch. For tree height h:

- Time: **O(h)**.
- Auxiliary space: **O(1)** for the iterative version.
- Does not build a list of all keys and does not re-sort data.

A balanced tree has h = O(log n), so bound lookup takes O(log n). A skewed tree has h = O(n), so bound lookup can take O(n).

## 8. Strict Bounds: Predecessor and Successor

Floor/ceil include equality with `target`. Many APIs need **strict** bounds:

- **Predecessor(x):** largest key `< x`.
- **Successor(x):** smallest key `> x`.

### 8.1. Implementing Predecessor

~~~python
def predecessor_node(root, target):
    """Largest key < target."""
    current = root
    candidate = None

    while current is not None:
        if current.key < target:
            candidate = current
            current = current.right
        else:
            # current >= target, only left branch still has a chance.
            current = current.left

    return candidate
~~~

### 8.2. Implementing Successor

~~~python
def successor_node(root, target):
    """Smallest key > target."""
    current = root
    candidate = None

    while current is not None:
        if current.key > target:
            candidate = current
            current = current.left
        else:
            # current <= target, only right branch still has a chance.
            current = current.right

    return candidate
~~~

With `target = 40`:

~~~python
pred = predecessor_node(root, 40)
succ = successor_node(root, 40)

assert pred.key == 30
assert succ.key == 50
~~~

With `target = 45`, the two strict bounds match floor/ceil because no key equals 45:

~~~python
assert predecessor_node(root, 45).key == 40
assert successor_node(root, 45).key == 50
~~~

### 8.3. Lower Bound and Upper Bound in Libraries

In many libraries, the naming is:

- `lower_bound(x)` returns an iterator to the first element **not smaller than x**, i.e., `>= x`.
- `upper_bound(x)` returns an iterator to the first element **greater than x**, i.e., `> x`.

For a BST without duplicate keys, these correspond to **ceil** and **strict successor**. In structures with duplicate keys, the distinction becomes important because `lower_bound` can point to the first record equal to x, whereas `upper_bound` points past all records equal to x in sorted order.

## 9. Choosing the Nearest Key by Distance

### 9.1. Only Two Candidates Need to Be Compared

If keys lie in a domain with a well-defined distance — such as integers, floats, or timestamps — the key closest to `target` must be one of two candidates:

- Largest key ≤ target.
- Smallest key ≥ target.

Reason: every key smaller than `floor` is farther from `target` than `floor`; every key larger than `ceil` is farther from `target` than `ceil`. Therefore, we only need to compare:

\[
d_{\text{floor}}=target-floor,
\qquad
d_{\text{ceil}}=ceil-target.
\]

With `target=45`, `floor=40`, `ceil=50`:

\[
d_{\text{floor}}=5,\qquad d_{\text{ceil}}=5.
\]

Both keys are equidistant from `target`; a tie-breaking policy is required.

### 9.2. Function Returning the Nearest Numeric Key

~~~python
def nearest_key(root, target):
    """Return key closest to target; on ties, prefer the smaller key."""
    floor, ceil = floor_ceil_nodes(root, target)

    if floor is None and ceil is None:
        return None

    if floor is None:
        return ceil.key

    if ceil is None:
        return floor.key

    floor_distance = target - floor.key
    ceil_distance = ceil.key - target

    if floor_distance <= ceil_distance:
        return floor.key

    return ceil.key


assert nearest_key(root, 45) == 40  # Tie: pick the smaller key.
assert nearest_key(root, 46) == 50
assert nearest_key(root, 44) == 40
assert nearest_key(root, 10) == 20
assert nearest_key(root, 90) == 80
assert nearest_key(None, 45) is None
~~~

The function assumes keys are numbers that can be subtracted and compared by standard distance. If targets are timestamps, convert them to seconds or use an appropriate `timedelta`. If keys are merely strings or objects without a metric, **you cannot automatically deduce which key is "closest"** from ordering alone.

### 9.3. Policy When Both Candidates Are Equidistant

For `target=45`, both 40 and 50 have distance 5. Valid policies include:

- Prefer the smaller key (floor).
- Prefer the larger key (ceil).
- Return both candidates so the caller decides.
- Use a secondary criterion, such as newer record, priority level, or update time.

There is no "single right" tie-breaking rule unless specified by the problem. The sample code chooses **the smaller key on equal distances** because of `<=` in the distance comparison.

### 9.4. Avoid Applying Distance to the Wrong Domain

For strings:

~~~python
keys = ["apple", "banana", "pear"]
~~~

We can determine which element comes before/after in lexicographical order, yet `abs("banana" - "apple")` is meaningless. If "closest" is needed for strings, a dedicated metric such as Levenshtein distance must be defined; in that case, the two bounds from a BST **do not necessarily** include the candidate with minimum edit distance. Traversing more nodes or using a specialized index may be necessary.

Similarly, for keys with only a partial order or a comparator that does not define a total order, floor/ceil may not exist or may not be unique. A BST needs a consistent comparison relation.

## 10. Key Ranges and Listing Keys in an Interval

Once floor/ceil are understood, neighbor queries can be solved:

- Find the first key `>= low`.
- Continue in inorder until keys exceed `high`.

On a BST, a pruned traversal:

~~~python
def keys_in_range(root, low, high):
    """Return keys in the closed interval [low, high] in ascending order."""
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            if current.key >= low:
                stack.append(current)
                current = current.left
            else:
                # current < low, so the entire left subtree is also < low.
                current = current.right

        if not stack:
            break

        node = stack.pop()

        if node.key > high:
            # Node and its entire right subtree are > high.
            break

        result.append(node.key)
        current = node.right

    return result


assert keys_in_range(root, 25, 65) == [30, 40, 50, 60]
assert keys_in_range(root, 10, 20) == [20]
assert keys_in_range(root, 90, 100) == []
assert keys_in_range(root, 70, 60) == []
~~~

If the result has k keys, the ideal cost on a balanced BST is roughly **O(log n + k)**: travel to the starting region, then visit the nodes in the interval. On a skewed BST, the general bound in terms of height is O(h+k), which can be O(n).

This is an advantage of ordered structures over hash maps: hash maps support fast exact lookups in expectation, yet **do not directly support neighbor ordering or range queries**.

## 11. Bounds in Balanced vs. Unbalanced BSTs

### 11.1. Balanced Trees

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Height h is O(log n). Floor, ceil, predecessor, and successor lookups are all O(log n).

Structures such as **AVL trees** and **Red-Black trees** maintain logarithmic height via rotations and balance rules. Thus they provide O(log n) worst-case bounds for search/bound operations according to their structural guarantees.

### 11.2. Skewed Trees

If keys are inserted in ascending order into a non-self-balancing BST:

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

height is h = n. Finding ceil/floor can walk nearly every node, becoming O(n). That an algorithm "only follows one branch" does not guarantee O(log n) if the tree is unbalanced.

### 11.3. When Is a Self-Balancing Structure Needed?

If data is inserted in an unpredictable order or can arrive continuously sorted, an unbalanced plain BST can degrade in performance. Consider:

- **AVL:** tight height balance, well suited for read-heavy workloads.
- **Red-Black tree:** looser balance, commonly used in ordered maps/sets.
- **Treap:** combines a BST by key with a heap by random priority; expected logarithmic height when priorities are suitable.
- **Sorted array:** O(log n) bound lookup, but O(n) middle insert/delete due to shifting elements.
- **B-tree/B+ tree:** useful for disk-backed data or database management systems.

Not every BST class in examples is self-balancing. The `insert` code in Section 7 is only for building small illustrative trees; it is not an AVL or Red-Black tree.

## 12. Duplicate Keys and Multiple Records Sharing a Key

In the main example, `insert` skips keys that already exist. Real systems, however, may have multiple records sharing a score, timestamp, or category value.

There are three common policies:

1. **Unique key:** allow only one node per key; duplicate insertion updates the value or rejects.
2. **Bucket/list at a key:** each tree node stores a key and a list of records sharing that key.
3. **Composite key:** add a secondary field to disambiguate, e.g., `(score, record_id)`.

### 12.1. Bucket at Each Key

~~~python
class BucketNode:
    def __init__(self, key, value):
        self.key = key
        self.values = [value]
        self.left = None
        self.right = None
~~~

The BST still sorts by `key`, while records with equal keys stay in `values`. Floor/ceil returns the **key** and the caller can read the entire bucket. If a specific record must be found inside the bucket, the cost of searching that list must also be analyzed.

### 12.2. Composite Key

If ordering by score and then by ID is needed:

~~~python
records = [
    (80, "r-02"),
    (80, "r-05"),
    (90, "r-01"),
]
~~~

We can compare tuples lexicographically:

- Compare score first.
- If scores are equal, compare record ID.

Then all composite keys are unique if record IDs are unique, but "closest by score" is not synonymous with "closest by tuple" if ID participates in ordering. To retrieve all records whose score is closest to `target`, find floor/ceil **by the score field** and handle the bucket or secondary index accordingly.

### 12.3. Choose Semantics Before Writing the API

Determine:

- Does floor/ceil return **one key**, **one node**, or **all records** at that key?
- When multiple records share a key, is stable ordering required?
- Do strict bounds skip the entire bucket equal to `target`, or only one record?
- How are ties broken between equidistant distinct keys?

Without defining these, an API may be tree-order-correct yet wrong for business requirements.

## 13. Edge Cases That Must Be Tested

| Case | Floor (≤) | Ceil (≥) | Notes |
| --- | --- | --- | --- |
| Empty tree | None | None | Return sentinel/None |
| Target equals minimum key | That key | That key | No strict predecessor |
| Target equals maximum key | That key | That key | No strict successor |
| Target smaller than all keys | None | Minimum key | Only upper bound exists |
| Target larger than all keys | Maximum key | None | Only lower bound exists |
| Target between two keys | Previous key | Next key | Compare distances if nearest is needed |
| Exact match exists | Itself | Itself | Nearest returns target |
| Two equidistant bounds | Two candidates | Two candidates | Must specify tie-breaking |
| Duplicate keys | Policy-dependent | Policy-dependent | Bucket or composite key |

A small test suite:

~~~python
assert floor_ceil_values(None, 5) == (None, None)

assert floor_ceil_values(root, 10) == (None, 20)
assert floor_ceil_values(root, 20) == (20, 20)
assert floor_ceil_values(root, 45) == (40, 50)
assert floor_ceil_values(root, 80) == (80, 80)
assert floor_ceil_values(root, 90) == (80, None)

assert predecessor_node(root, 20) is None
assert successor_node(root, 80) is None
~~~

Additionally, verify that the data is genuinely a BST. A bound algorithm relies on the tree invariant; if a key sits in the wrong branch, the function can skip the right candidate and return the wrong result without necessarily raising an error.

## 14. Validating a BST and Comparison Relations

### 14.1. Do Not Check Only Against the Direct Parent

The following tree violates BST:

~~~text
       50
      /
     30
       \
        60
~~~

60 lies in the left subtree of 50, even though 60 is greater than its direct parent 30. Checking only `left.key < node.key` and `right.key > node.key` at each node **is not enough**. Every node must satisfy **upper/lower bounds from all ancestors**.

### 14.2. Validating with Bound Intervals

~~~python
def is_bst(root):
    stack = [(root, None, None)]

    while stack:
        node, lower, upper = stack.pop()

        if node is None:
            continue

        if lower is not None and not lower < node.key:
            return False
        if upper is not None and not node.key < upper:
            return False

        stack.append((node.right, node.key, upper))
        stack.append((node.left, lower, node.key))

    return True
~~~

The function assumes **distinct keys** comparable with `<` under a total order. If `None` can be a valid key, a dedicated sentinel is needed to distinguish "unbounded" from the key value `None`.

### 14.3. The Comparator Must Be Consistent

Bound lookups rely on a consistent ordering relation. If the comparator is not transitive, or two objects can change comparison order while in the tree, the BST invariant is no longer reliable.

For floating-point numbers containing `NaN`, standard comparisons do not form a total order because `NaN < x`, `NaN > x`, and `NaN == x` are all false under IEEE floating-point. Exclude `NaN`, normalize, or define a custom comparison rule before storing into a BST.

## 15. Bound Search with Comparators and Non-Numeric Keys

Finding **bounds** only requires an ordering relation, not subtraction. For instance, a BST can store course code strings:

~~~text
["DS-001", "DS-010", "DS-020", "DS-100"]
~~~

We can still find the lower bound in lexicographical order if that is the agreed comparator. However, finding the "nearest" requires a **distance function**:

\[
distance(key,target).
\]

A valid metric typically needs to be non-negative and meaningful for the data domain; not every ordering provides a metric. For example:

- Integers: `abs(key - target)`.
- Timestamps: difference in seconds or milliseconds.
- Software versions: version ordering can be used, but "distance" needs explicit definition; it is not necessarily component-wise subtraction.
- Strings: Levenshtein distance or a domain-specific metric; the nearest candidate might not be the lexicographical floor/ceil.

If you only need the **keys immediately before and after in order**, a BST suffices. If you need "nearest" under a metric unrelated to BST order, choose a search algorithm suited to that metric.

## 16. Comparing BSTs with Sorted Arrays and Hash Maps

| Structure | Exact key lookup | Floor/ceil lookup | Insert/delete | Notes |
| --- | --- | --- | --- | --- |
| Unbalanced BST | O(h) | O(h) | O(h) | h can be O(n) |
| AVL/Red-Black tree | O(log n) | O(log n) | O(log n) | Maintains balance |
| Sorted array | O(log n) | O(log n) via binary search | O(n) | Good for read-heavy, rare updates |
| Hash map | Expected O(1) | No direct bound ordering | Expected/amortized O(1) | Exact lookup, no natural neighbor support |
| Heap | O(1) peek min/max per type | Unsuitable for arbitrary-target bounds | O(log n) insert/pop | Does not keep total order for floor/ceil |

**Structure selection examples:**

- A cache looking up by exact ID: a hash map is usually appropriate.
- A price table needing the nearest price or all prices in a range: an ordered tree or sorted array fits better.
- A continuous stream needing the current minimum/maximum: a heap may fit.
- Static data with rare updates and frequent bound queries: a sorted array with binary search can be simple and cache-friendly.

Do not use a BST simply because it "can search fast"; consider **query patterns, updates, and ordering requirements**.

## 17. Common Conceptual Mistakes

**Mistake 1 — Confusing `lower_bound` with `floor`.** Under this lesson's convention, `lower_bound` is the smallest key ≥ target (`ceil`); `floor` is the largest key ≤ target.

**Mistake 2 — Forgetting to distinguish inclusive and strict.** Floor/ceil allow equality with target; strict predecessor/successor exclude equality.

**Mistake 3 — Finding bounds by traversing the entire tree.** Correct in output, yet costs O(n); the BST invariant enables a single-branch O(h) path.

**Mistake 4 — Thinking O(h) is always O(log n).** Only balanced trees guarantee h=O(log n); skewed BSTs have h=O(n).

**Mistake 5 — Updating the candidate in the wrong direction.** Finding floor: on `key < target`, save it then go right. Finding ceil: on `key > target`, save it then go left.

**Mistake 6 — Returning the first candidate found.** Candidates must continue to be refined by descending into the subtree that may hold a key closer to target.

**Mistake 7 — Failing to handle targets outside the key range.** Floor or ceil may be missing; the API must represent the absence of a candidate.

**Mistake 8 — Picking nearest without defining a metric.** Lexicographical order does not automatically create distance; an appropriate metric is required.

**Mistake 9 — Not specifying behavior when both bounds are equidistant.** Tie-breaking or returning both is needed.

**Mistake 10 — Handling duplicate keys without a policy.** Choose unique key, bucket, or composite key before implementing bounds.

**Mistake 11 — Using a BST with a broken invariant.** Checking individual parent–child edges is insufficient; bounds from all ancestors must be enforced.

**Mistake 12 — Comparator with NaN or lacking transitivity.** Bound algorithms cannot work properly if ordering is inconsistent.

**Mistake 13 — Using a hash map and expecting to find predecessor/successor.** Hash maps do not preserve order; use an ordered tree, sorted array, or ordered index.

**Mistake 14 — Using subtraction on arbitrary key types.** Only compute nearest by distance when the key type supports a defined metric.

## 18. Practice Exercises with Answers

Use the BST:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

### Exercise 1 — Finding Floor and Ceil

For `target=65`, find floor and ceil.

**Answer:** `floor=60`, `ceil=70`. These are the two keys adjacent to target in order.

### Exercise 2 — Strict Bounds

For `target=70`, find predecessor and successor.

**Answer:** `predecessor=60`, `successor=80`. Key 70 is excluded because both operations are strict.

### Exercise 3 — Tracing Floor

For `target=45`, list the traversal path when finding floor.

**Answer:** 50 → 30 → 40 → None. Candidates are successively None, 30, 40; result 40.

### Exercise 4 — Tracing Ceil

For `target=45`, list the traversal path when finding ceil.

**Answer:** 50 → 30 → 40 → None. The ceil candidate is saved at 50; nodes 30 and 40 are smaller than target so we go right; result 50.

### Exercise 5 — Target Smaller Than All Keys

For `target=5`, what are floor and ceil?

**Answer:** floor does not exist; `ceil=20`. The API returns `(None, 20)` per the sample convention.

### Exercise 6 — Target Larger Than All Keys

For `target=100`, what are floor and ceil?

**Answer:** `floor=80`; ceil does not exist. The API returns `(80, None)`.

### Exercise 7 — Choosing the Nearest Key

For `target=44`, `floor=40` and `ceil=50`. Which key is closer?

**Answer:** distances are 4 and 6 respectively, so `nearest=40`.

### Exercise 8 — Tie-Breaking

For `target=45`, `floor=40` and `ceil=50` are equidistant. What does `nearest_key` in this lesson return? Why?

**Answer:** returns 40 because the code uses `floor_distance <= ceil_distance`, preferring the smaller key on ties. This is a chosen policy, not a mandatory rule of BSTs.

### Exercise 9 — Skewed Tree

A BST with n nodes is built by inserting keys in ascending order. What is the worst-case bound for finding floor?

**Answer:** O(n), because height h=n (in nodes) and the algorithm walks a path of nearly n nodes.

### Exercise 10 — Distinguishing `lower_bound` and `floor`

For key set `[10,20,30]`, `target=20`, what do `lower_bound` and `floor` return? What if `target=25`?

**Answer:** `target=20`: both return 20. `target=25`: `lower_bound=30`, `floor=20`. Lower bound is the smallest key ≥ target; floor is the largest key ≤ target.

### Exercise 11 — Duplicate Keys

A store has multiple products with the same price 100. How should products be stored to support floor/ceil queries by price?

**Answer:** Either use one node for price key 100 and store the list of products in a bucket; or use a composite key with an ID while querying bounds by the price field. Choose based on whether you want one product or all products at that price.

### Exercise 12 — Comparator Without a Metric

A BST stores course names in lexicographical order. Can floor and ceil be used to find the name "closest in spelling"?

**Answer:** That cannot be deduced directly. Floor/ceil only provide the two candidates in lexicographical order; minimum edit distance may occur at a name lying elsewhere in the ordering. A metric and a search method suited to that metric are needed.

## 19. Workflow for Applying in Systems

When designing a bound-lookup or nearest-key API, follow these steps:

1. **Lock down the ordering relation:** which data type compares keys, is there a total order, and are there special values like NaN?
2. **Lock down bound semantics:** inclusive `<=, >=` or strict `<, >`; name APIs clearly.
3. **Lock down the duplicate-key policy:** unique, bucket, or composite key.
4. **Find both candidates:** start at the root and update floor/ceil when encountering suitable nodes.
5. **Only pick nearest when a metric exists:** compute distance and break ties per business rules.
6. **Test edge cases:** empty tree, minimum/maximum keys, exact target match, target out of range, and target between two keys.
7. **Evaluate height:** if data may be inserted in sorted order, choose an AVL/Red-Black tree or a structure with balance guarantees.
8. **Measure against workload:** query volume, insert/delete ratio, data size, key distribution, and range query needs.

If the system only needs exact key lookups, a hash map may be simpler. If it needs **bounds, predecessor/successor, ordered nearest, or range queries**, an ordered map/set such as an AVL or Red-Black tree is typically appropriate. For static data, a sorted array with binary search is also effective.

## 20. Summary

**Bound lookup in a BST** leverages the ordering invariant to identify candidates along a single path from the root:

- **Floor** is the largest key `<= target`; if the current node is smaller than target, save it and go right to search for a larger key.
- **Ceil/lower bound** is the smallest key `>= target`; if the current node is larger than target, save it and go left to search for a smaller key.
- **Predecessor** and **successor** are the strict `< target` and `> target` variants.
- **Nearest key** by distance can be chosen from floor and ceil, but only when the key domain has an appropriate metric; tie-breaking must be specified.
- Each bound lookup takes **O(h) time and O(1) auxiliary space** iteratively; balanced trees give O(log n), skewed trees can take O(n).
- Duplicate keys, inconsistent comparators, and invalid BSTs require clear policies before implementation.

The most important takeaway is that **ordering and distance are two distinct concepts**. A BST helps locate the two keys bracketing the target in order; the application decides how those two keys are compared by distance and how ties are resolved. Choosing the right invariant, bounds, and balanced structure makes neighbor queries both accurate and predictable in performance.
