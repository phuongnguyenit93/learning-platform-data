# Distinguishing Data-Representation Trees from Search Trees and Heaps

A directory tree, an expression tree, a binary search tree, and a heap can all be drawn as connected nodes. However, **sharing a tree shape does not mean they support the same operations or enforce the same invariants**. A directory tree mainly represents parent–child relationships; a binary search tree (*BST*) orders keys by left/right position for lookup; a heap organizes elements by **parent–child priority** for fast minimum or maximum extraction.

This lesson belongs to the **Basic Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing **invariants, operations, and time/space complexity**. The goal of this lesson is to distinguish three different classes: **hierarchical structures for data representation**, **ordered structures for key lookup**, and **priority structures for extremum access**, and thereby select the right structure for each problem.

## 1. "Tree" Is an Organization Form, Not a Promise of Operations

In the rooted tree model, we have:

- **Node** holding data or references to data.
- **Root** with no parent.
- **Child** connected directly below a node.
- **Leaf** with no children.
- **Subtree** consisting of a node and all of its descendants.

Example tree representing directories:

~~~text
/
├── home
│   ├── learner
│   │   ├── notes.txt
│   │   └── projects
│   └── guest
└── system
    ├── bin
    └── config
~~~

To represent this relationship, the data structure needs to know **which node is the parent of which node**, and which branch each node resides in. We may need to:

- Get the direct parent or list direct children.
- Traverse the entire tree in preorder, postorder, or level order.
- Compute depth, height, and subtree size.
- Add, move, or delete a subtree per domain rules.

Nothing here requires values in a left branch to be smaller than values in a right branch. **Child position is a structural relationship**, carrying no automatic key-comparison semantics.

### 1.1. General Trees, Ordered Trees, and Binary Trees

Data-representation trees can take different shapes:

- **General tree**: a node can have an arbitrary number of children.
- **Ordered tree**: the order of children matters; swapping two children can change the data being represented.
- **Binary tree**: each node has at most two child slots, commonly called left and right.

A binary tree is **not automatically a BST**. For example:

~~~text
        10
       /  \
      90   2
~~~

This is a structurally valid binary tree, yet **not a BST** under the convention that left keys are smaller than the node and right keys are larger.

### 1.2. Tree Shape and Data Semantics Are Two Separate Decisions

We must distinguish:

1. **Topology / shape:** which node connects to which, how many children, balanced or skewed.
2. **Semantics / invariant:** what rules govern node data, what child order means, and which operations are guaranteed fast.

A binary tree can be an expression tree, a BST, or a heap. All three have at most two children, yet their **invariants and data interpretations are completely different**.

## 2. Data-Representation Trees: Preserving Hierarchy

A standard data-representation tree focuses on the **meaning of parent–child relationships**. It need not maintain global key order or priority order.

### 2.1. Directory Trees and Organization Trees

In a directory tree, **home** is the parent of **learner**, and **learner** is the parent of **notes.txt** and **projects**. If an application requires every item to have one parent folder in direct containment, every non-root node has one parent.

Common operations:

| Operation | Meaning | Typical cost |
| --- | --- | --- |
| **children(node)** | List direct children | **O(d)**, where **d** is child count |
| **parent(node)** | Get direct parent | **O(1)** if parent pointer is stored |
| **traverse(root)** | Visit entire tree | **O(n)** |
| **subtree_size(node)** | Count nodes in subtree | **O(s)** if traversing **s** nodes |
| **find_by_name(name)** | Search by name in a general tree | **O(n)** without a secondary index |

A directory tree can hold two files with the same name in two different folders. File names **need not be globally unique across the tree**; uniqueness may apply only within each folder. That is a domain rule of the model, not a BST rule.

### 2.2. Expression Trees

An arithmetic expression can be represented by a binary tree:

~~~text
          (+)
         /   \
       (*)    5
      /   \
     2     3
~~~

Operator nodes are parents; operands are children. **Left/right order matters**: **2 - 3** differs from **3 - 2**. Traversing the tree produces notations:

- Preorder: **+ * 2 3 5** (prefix).
- Inorder: **2 * 3 + 5** (parentheses needed in general to preserve precedence).
- Postorder: **2 3 * 5 +** (postfix).

Child positions are dictated by expression syntax, **not by comparing numeric values**.

### 2.3. Main Invariants of Data-Representation Trees

Depending on the problem, invariants may include:

- A designated root; every valid node is reachable from the root.
- Every non-root node has one parent if the model is a single-parent hierarchy.
- No parent–child cycles.
- Children lists and parent pointers stay consistent if both are stored.
- For ordered trees, left/right positions or children list order are preserved.

**There is no "left key < parent key < right key" invariant**, unless we are specifically talking about a BST. Hence, searching for an arbitrary value in a general tree typically requires inspecting many nodes.

## 3. Binary Search Trees: Position Encodes Key Order

A BST is a **binary tree with an ordering invariant**. With distinct keys and the convention smaller-left, larger-right:

\[
\forall x\in left(v): key(x)<key(v),
\]
\[
\forall y\in right(v): key(y)>key(v).
\]

Both conditions apply to the **entire left/right subtrees**, not just the two direct children.

Example:

~~~text
                 40
               /    \
             20      60
            /  \    /  \
          10   30  50   70
~~~

Searching for key **50**:

1. Compare with **40**: **50 > 40**, go right.
2. Compare with **60**: **50 < 60**, go left.
3. Encounter **50**, found.

Each step eliminates a branch that cannot contain the target key thanks to the **ordering invariant**.

### 3.1. Inorder of a BST Yields Ascending Keys

Traversing **left → node → right** (*inorder*) on a BST outputs keys in ascending order:

~~~text
10, 20, 30, 40, 50, 60, 70
~~~

This property does not hold for all binary trees. If the tree is merely a data-representation tree, inorder can have domain-specific meaning or no sorting meaning at all.

### 3.2. Duplicate Keys Require an Explicit Policy

A BST must define how equal keys are handled:

- Reject duplicate keys, keeping one node per key.
- Store a list/count of duplicate values at the key's node.
- Use a tie-breaking comparator forming a composite key, e.g., **(score, id)**.
- Route equal keys consistently to one side across search, insert, and delete.

There is no single universal convention for all BSTs. The examples below use **unique keys** to keep invariants clear.

## 4. Heaps: Nearly Complete Shape and Local Priority Order

A **binary heap** is also a binary tree, yet does not sort all keys by left/right relationships. A heap has two invariants:

1. **Shape invariant:** the tree is a **complete binary tree**: every level before the last is full; nodes on the last level are filled from left to right.
2. **Heap-order invariant:** in a **min-heap**, parent key ≤ each child's key; in a **max-heap**, parent key ≥ each child's key.

Example min-heap:

~~~text
             4
           /   \
          8     6
         / \   /
        15  10 9
~~~

We have:

- **4 <= 8** and **4 <= 6**.
- **8 <= 15**, **8 <= 10**.
- **6 <= 9**.

Hence the **root is the minimum element**. Yet the two branches are not globally sorted: **8** is larger than **6** even though it sits on the left; **15** can be larger than nodes in the other branch.

### 4.1. A Heap Is Not a BST

Consider the min-heap:

~~~text
          2
        /   \
       7     4
      / \
     9   8
~~~

The heap is valid because each parent is no larger than its children. Yet it is **not a BST**: **2**'s right child is **4**, while the left subtree holds **7, 9, 8**, all larger than **2**; the BST condition fails on the left subtree.

When searching for **8** in the heap, we cannot apply the BST rule "smaller goes left, larger goes right". An arbitrary search may have to inspect **O(n) nodes**.

### 4.2. A Heap Guarantees Only the Highest-Priority Element at the Root

- Min-heap: **peek_min** reads root in **O(1)**.
- Max-heap: **peek_max** reads root in **O(1)**.
- **Push** and **pop** root: **O(log n)** because complete tree height is **O(log n)**.
- Finding an arbitrary key: **O(n)** in general.

If all keys are needed in ascending order, you can repeatedly pop the minimum from a min-heap; total time is **O(n log n)** and the heap is consumed if operated on directly. A heap **does not provide a free sorted traversal**.

## 5. Comparing the Three Kinds of Invariants

This is the core takeaway of the lesson:

| Tree type | Shape / structural invariant | Value invariant | Prioritized operations |
| --- | --- | --- | --- |
| **Data-representation tree** | Parent–child relationships, general or binary | Domain semantics; no key ordering required | Hierarchical traversal, listing children, subtree operations |
| **BST** | Binary tree; shape need not be complete | All left subtree keys smaller than node; right subtree keys larger (per comparator) | Search, insert, delete, and ordered queries |
| **Min-heap / Max-heap** | Complete binary tree | Parent has higher or equal priority than children | Fast min/max access, priority management |

**You cannot substitute one type for another just because all three have nodes and edges.** Switching organization without preserving invariants causes expected operations to return wrong answers.

### 5.1. Shape and Ordering Can Be Independent

- A data-representation tree can be balanced or skewed while accurately representing a hierarchy.
- A BST can be very skewed while still preserving the ordering invariant.
- A heap must be complete level-by-level, yet need not preserve BST order.

Therefore:

- **Complete** is a shape condition, not synonymous with balanced by every criterion.
- A **balanced BST** adds a height condition to guarantee logarithmic search.
- **Heap-order** compares only parent with children, not every pair of nodes.
- **BST-order** compares all keys across left/right subtrees.

## 6. Memory Representations: Pointers and Arrays

### 6.1. General Tree with Children Lists

~~~python
class GeneralNode:
    def __init__(self, value):
        self.value = value
        self.children = []

root = GeneralNode("/")
home = GeneralNode("home")
system = GeneralNode("system")
root.children = [home, system]
~~~

Each node holds a list of children. Memory cost for **n** nodes and **n-1** total links is **O(n)** (excluding payload sizes and list capacities).

### 6.2. BST with Two-Link Nodes

~~~python
class BSTNode:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
~~~

Fields **left** and **right** represent two child positions; a node may lack one or both children. To maintain BST invariants, insert and search code must use the same comparator.

### 6.3. Heap in an Array

Thanks to the complete binary tree property, binary heaps are commonly stored efficiently in an **array without child/parent pointers**. With 0-based indexing:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor\quad(i>0),
\]
\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Array:

~~~text
Index:  0  1  2   3   4  5
Value: [4, 8, 6, 15, 10, 9]

                  4 (0)
                /       \
             8 (1)      6 (2)
             /  \       /
          15 (3) 10 (4) 9 (5)
~~~

The array represents levels left to right, with no interior gaps due to the complete-tree invariant. That allows computing parent/child positions in **O(1)** arithmetic.

**General trees or non-complete BSTs** cannot automatically use heap array formulas without a dedicated storage convention; they may require empty placeholders or pointers.

## 7. Same Data, Three Different Organizations

Suppose we have the numbers **[40, 20, 60, 10, 30, 50, 70]**.

### 7.1. Data-Representation Tree

If these represent steps of a workflow, we can organize them as:

~~~text
        "Init"
        /    \
    "Read"  "Write"
     /          \
  "Check"     "Save"
~~~

Node values are step labels. There is no requirement that the left branch is alphabetically or numerically smaller than the right branch.

### 7.2. BST

Using the numbers as keys, we can build a BST:

~~~text
                 40
               /    \
             20      60
            /  \    /  \
          10   30  50   70
~~~

Inorder outputs **10, 20, 30, 40, 50, 60, 70**.

### 7.3. Min-Heap

With the exact same numbers, a valid min-heap can be:

~~~text
                 10
               /    \
             20      50
            /  \    /  \
          40   30  60   70
~~~

Only parent ≤ children is required. **There is no guarantee** that the left branch holds smaller values than the right branch or that inorder yields an ascending sequence.

All three figures are binary trees in these examples, yet:

- The data-representation tree preserves relational meaning.
- The BST preserves key ordering.
- The heap preserves local priority order and complete shape.

## 8. Complexity: Specify the Tree Type and Height

Let **n** be node count and **h** be height in edges. For general trees, many traversal operations cost **O(n)**. For unbalanced BSTs, search depends on **h**. For complete heaps, height is always **O(log n)**.

| Operation | General representation tree | Standard BST | Balanced BST | Binary heap |
| --- | --- | --- | --- | --- |
| Full traversal | **O(n)** | **O(n)** | **O(n)** | **O(n)** |
| Find arbitrary key | **O(n)** without index | **O(h)**, worst **O(n)** | **O(log n)** | **O(n)** |
| Insert a node | **O(1)** given parent & end append | **O(h)** to find slot | **O(log n)** | **O(log n)** |
| Delete a node | Depends on subtree/relink policy | **O(h)** | **O(log n)** | Pop root **O(log n)**; arbitrary delete requires locating |
| Get minimum key | Potentially **O(n)** | **O(h)** down left branch | **O(log n)** or **O(1)** with valid boundary pointer | **O(1)** for min-heap |
| Get maximum key | Potentially **O(n)** | **O(h)** down right branch | **O(log n)** or **O(1)** with valid boundary pointer | **O(1)** for max-heap |
| Range query | Typically **O(n)** | **O(h+k)** with pruned traversal | **O(log n+k)** | Typically **O(n)** to filter |

**Note:** Standard BSTs are **O(h)**; if skewed, **h=n-1**, giving **O(n)**. Only **balanced BSTs** guarantee **h=O(log n)**. Arbitrary-key lookup in a heap is typically **O(n)** despite logarithmic height, because heap-order does not allow pruning whole branches by query value.

### 8.1. Space Cost

- Linked-node trees with children lists or BSTs use **O(n)** space for nodes and links.
- Array heaps use **O(n)** data slots; capacity may exceed size due to dynamic arrays.
- BFS may need a queue up to **O(w)**, where **w** is maximum width of a level.
- Recursive DFS needs call stack up to **O(h)**; explicit-stack iterative DFS depends on how pending nodes are pushed and can reach **O(n)**.

Do not compare only payload memory: left/right pointers, children lists, balance metadata, or spare array capacity all carry cost.

## 9. BST: Operations and Ordering Invariant

### 9.1. Key Lookup

~~~text
search(node, key):
    while node != null:
        if key == node.key:
            return node
        if key < node.key:
            node = node.left
        else:
            node = node.right
    return NOT_FOUND
~~~

Each step descends one level, so time is **O(h)**. If the BST is balanced, **O(log n)**; if built from ascending sequence **10, 20, 30, 40** without self-balancing, it can become:

~~~text
10
  \
   20
     \
      30
        \
         40
~~~

Searching for **40** then traverses nearly every node, **O(n)**.

### 9.2. Insertion

Inserting a new key follows comparisons from the root to the first null slot, attaching the new node there. The operation preserves the invariant if the comparator is consistent and duplicates follow the chosen policy.

### 9.3. Deletion

Deleting a BST node has three cases:

1. **No children:** unlink the node from its parent.
2. **One child:** link the parent directly to the single child.
3. **Two children:** replace the key/value with its **inorder successor** (minimum in right subtree) or **inorder predecessor** (maximum in left subtree), then delete the replacement node from its old spot.

For balanced BSTs, search and edit steps must maintain balance conditions; AVL/red-black trees have their own rotation/recoloring rules.

### 9.4. Why Is a BST Not Automatically Balanced?

The ordering invariant does not constrain height. Inserting **1, 2, 3, 4, 5** sequentially into a non-self-balancing BST creates a straight line. **Balance is an additional invariant**, not implied by the BST property.

## 10. Heap: Operations and Priority Invariant

### 10.1. Push (Sift-Up)

Place the new element at the **last open position** to preserve complete shape, then compare with its parent. If heap-order is violated, swap upward until satisfied:

~~~text
push(x):
    place x at end of array
    while x violates order with parent:
        swap(x, parent)
        continue at parent position
~~~

Complete tree height is **O(log n)**, so push takes **O(log n)**.

### 10.2. Pop Root (Sift-Down)

Extract the root element, move the last element to the root, then swap downward with the higher-priority child until heap-order is restored:

~~~text
pop_root():
    save root to return
    move last element to root
    remove last slot
    while root violates order with children:
        swap with higher-priority child
    return saved old root value
~~~

Time is **O(log n)** as it traverses at most tree height.

### 10.3. Build Heap

Any array can be turned into a heap by **sifting down from the last internal node back to the root**. This bottom-up algorithm runs in **O(n)**, not **O(n log n)** as repeated individual insertions do. Reason: most nodes lie near the leaves, so they have very few levels to sift down.

### 10.4. Heaps Do Not Support Fast Arbitrary Key Lookup

In a min-heap, searching for **x** can prune a node **v** when **v.key > x** only if searching by a matching comparable key and all descendants are no smaller than **v**; even then, if **v.key < x**, both branches can still contain **x**. The general case must inspect **O(n)** nodes.

Example min-heap:

~~~text
        1
       / \
      4   2
     / \
    7   5
~~~

Searching for **5**: you cannot immediately pick left or right just by comparing **5** against root **1**, because both branches can contain values greater than **1**.

## 11. Python Examples: Hierarchical Tree, BST, and Heap

The examples below illustrate **three distinct APIs**. They do not attempt to share a single class across all three because each structure has its own contract.

### 11.1. General Tree: Traversing Parent–Child Relationships

~~~python
class TreeNode:
    def __init__(self, value):
        self.value = value
        self.children = []


def preorder(root):
    if root is None:
        return []
    result = [root.value]
    for child in root.children:
        result.extend(preorder(child))
    return result


root = TreeNode("A")
b = TreeNode("B")
c = TreeNode("C")
d = TreeNode("D")
e = TreeNode("E")

root.children = [b, c]
b.children = [d, e]

assert preorder(root) == ["A", "B", "D", "E", "C"]
~~~

`preorder` visits every node once, taking **O(n)** time; recursive call stack is up to **O(h)**. A general tree cannot find **"D"** in **O(log n)** without a secondary index.

### 11.2. BST: Searching by Key

~~~python
class BSTNode:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


def bst_find(root, key):
    node = root
    while node is not None:
        if key == node.key:
            return node
        if key < node.key:
            node = node.left
        else:
            node = node.right
    return None


root = BSTNode(40)
root.left = BSTNode(20)
root.right = BSTNode(60)
root.left.left = BSTNode(10)
root.left.right = BSTNode(30)
root.right.left = BSTNode(50)
root.right.right = BSTNode(70)

assert bst_find(root, 50).key == 50
assert bst_find(root, 99) is None
~~~

This is an evenly shaped BST in the example, yet search complexity remains **O(h)**—not guaranteed **O(log n)** for every BST. The function returns **None** when missing; if a node's value can also be **None**, callers must check **node existence** rather than reading **node.value** alone.

### 11.3. Heap: Extracting the Highest-Priority Element

Python's **heapq** implements a **min-heap** on lists:

~~~python
import heapq

tasks = [(30, "job-C"), (10, "job-A"), (20, "job-B")]
heapq.heapify(tasks)  # O(n)

assert tasks[0] == (10, "job-A")  # min at root

heapq.heappush(tasks, (5, "urgent"))
priority, task = heapq.heappop(tasks)

assert (priority, task) == (5, "urgent")
~~~

With two-field tuples, Python compares starting from the first field; on priority ties, the second field may be used as tie-breaker. If the second field is not comparable, include a **monotonically increasing counter** as a secondary key. When priorities mutate, **heapq** does not automatically reposition entries; lazy deletion/versioning or an indexed handle heap is typically used if direct updates are required.

### 11.4. Comparing Goals of the Three Examples

| API | Optimized question | Must not be assumed |
| --- | --- | --- |
| **TreeNode.children** | Which nodes are children of this node? | Logarithmic arbitrary value search |
| **bst_find** | Is this key present in the BST? | Tree is always balanced |
| **heapq** | What is the current smallest-priority item? | Full sorted traversal |

## 12. Applications and Structure Selection

| Problem | Suitable structure | Reason |
| --- | --- | --- |
| Folders, DOM, single-parent org chart | **Data-representation tree** | Hierarchical relationships are the core data |
| Parsing, expressions | **Syntax tree / AST** | Node positions express syntactic structure |
| Dictionary needing key lookup and key ranges | **Balanced BST / ordered map** | Ordering invariant supports lower_bound/range |
| Repeatedly picking earliest-deadline job | **Min-heap** | Root always holds smallest priority |
| Repeatedly picking highest score | **Max-heap** | Root always holds highest score |
| High-frequency exact ID lookup | **Hash map** | **O(1)** expected lookup |
| Both ID lookup and score-ordered listing | **Hash map + ordered index** | Two structures serve two query patterns |
| Visiting vertices by distance from root | **Tree + BFS/queue** | Level-by-level processing |

### 12.1. Example: Choosing Structures for a Learning Exercise System

A learning platform needs to:

1. View submissions by **submissionId**.
2. Fetch the highest-priority submission to grade.
3. List the module–chapter–lesson–topic hierarchy.

We can use:

- **Hash map** **submissionId → submission** for exact lookup.
- **Heap** for the grading priority queue.
- **Hierarchical tree** for module/chapter/lesson/topic structure.

Do not use a heap to represent modules/chapters because heap-order does not preserve content parent–child relationships. Nor should you use a hierarchical tree for fast exact ID lookup if it lacks ordering invariants or a secondary index.

If a submission's priority changes, heap and hash map must stay synced. If a chapter moves a lesson to another branch, the content tree must preserve acyclicity and unique parents. **A single application can need multiple structures**, each maintaining its own set of invariants.

## 13. Common Mistakes When Calling Every Structure a "Tree"

1. **Thinking binary tree means BST.** A binary tree only bounds children to at most two; it adds no key invariant.
2. **Thinking heap is a BST.** A heap compares only parent with children; there is no global left/right ordering.
3. **Thinking complete tree is a balanced BST.** Complete is a shape; BST-order and balance are separate invariants.
4. **Thinking a data-representation tree searches logarithmically.** Without an ordering index, finding an arbitrary value is typically **O(n)**.
5. **Running inorder on a general tree expecting sorted keys.** Only BSTs with proper rules guarantee that.
6. **Treating the heap root as representative of all next-priority items.** The root is only the extremum; getting the next element requires popping and restoring the heap.
7. **Assuming tree height is always logarithmic.** General trees or skewed BSTs can reach height **O(n)**.
8. **Using a heap for range queries.** Heaps do not enforce strong enough ordering to prune branches by range.
9. **Mutating data without preserving invariants.** Modifying a key in a BST or priority in a heap without restructuring breaks queries.
10. **Using one structure for multiple needs without synchronization cost.** Hash + heap or hash + ordered index must stay consistent.
11. **Failing to distinguish a null value from a missing node.** Search APIs should distinguish found/missing status when null values are valid.
12. **Ignoring duplicate-key policies.** BSTs and heaps need tie-breakers or clear semantics when keys/priorities collide.

## 14. Testing Invariants by Type

You cannot use one generic test checking only "a root exists and all nodes are reachable". Validate the exact invariants of each structure.

### 14.1. Data-Representation Tree

- Root has no parent.
- Every non-root node has one parent in a single-parent hierarchy.
- All nodes reachable from the root.
- No cycles.
- If storing **parent** and **children**, links must be symmetric.
- For ordered trees, child positions match domain rules.

### 14.2. BST

- Every key in the left subtree must be smaller than the node's key.
- Every key in the right subtree must be larger than the node's key per duplicate policy.
- No node misplaced or creating a cycle.
- Inorder must yield strictly ascending keys if keys are distinct.
- If balanced BST, also verify balance/metadata invariants of the specific tree type.

**Checking only direct left child < node and direct right child > node is not enough.** For example, node **25** inside **40**'s left subtree yet larger than direct parent **20** violates BST order even though local comparisons look fine. Validators should pass **min/max bounds** down each subtree or verify inorder.

### 14.3. Heap

- Array represents a complete tree: no gaps among active logical slots.
- Min-heap: for every **i>0**, **a[parent(i)] <= a[i]**.
- Max-heap: for every **i>0**, **a[parent(i)] >= a[i]**.
- Logical element count matches length/size.
- If the heap tracks auxiliary handles/indices, positions must update on every swap.

A heap validator should not check that the array is sorted ascending; that is **not** a heap invariant.

## 15. Small Example Tests

The examples below illustrate checks applicable to the corresponding code:

~~~python
# Data-representation tree: preorder by child relationships
root = TreeNode("root")
root.children = [TreeNode("left"), TreeNode("right")]
assert preorder(root) == ["root", "left", "right"]

# BST: key found and key missing
bst = BSTNode(10)
bst.left = BSTNode(5)
bst.right = BSTNode(15)
assert bst_find(bst, 5).key == 5
assert bst_find(bst, 99) is None

# Min-heap: root is the minimum element
h = [9, 12, 10, 20, 15]
heapq.heapify(h)
assert h[0] == 9
assert heapq.heappop(h) == 9
assert h[0] == 10
~~~

For thorough testing:

- For **representation trees**, test adding/deleting/moving subtrees and check unique parents, acyclicity, and traversals.
- For **BSTs**, test ascending, descending, random insertions, duplicate keys, and deleting nodes with 0/1/2 children; verify inorder.
- For **heaps**, test duplicate priorities, interleaved push/pop, heapifying unsorted arrays; check parent–child order after each operation.

## 16. Practice Exercises and Hints

**Exercise 1.** A binary tree has root **10**, left child **90**, right child **2**. Is it a BST? Can it be a valid data-representation tree?

*Hint:* Not a BST under left-smaller/right-larger rules. Yet it can be a valid data-representation tree if the two positions have domain meaning.

**Exercise 2.** A min-heap has root **3** and two children **8** and **5**. Can you conclude the left subtree holds smaller values than the right subtree?

*Hint:* No. A heap only requires **3 <= 8** and **3 <= 5**; it imposes no relation between **8** and **5** or descendants in the two branches.

**Exercise 3.** Why can searching for an arbitrary key in a heap take **O(n)** even though heap height is **O(log n)**?

*Hint:* Heap-order does not let you pick uniquely between left or right branches for a target key. Multiple branches can still hold that key.

**Exercise 4.** Insert **1, 2, 3, 4, 5** sequentially into a non-self-balancing BST. What shape can result and how many steps does searching for **5** take?

*Hint:* It can form a right-skewed chain; finding **5** traverses **O(n)** nodes, specifically about 5 comparisons in this example.

**Exercise 5.** A heap stores task deadlines and IDs. Two tasks share the same deadline. Why include a tie-breaker such as **(deadline, sequence)**?

*Hint:* Provides deterministic comparison order; if payloads are incomparable, the heap still distinguishes equal-priority items cleanly.

**Exercise 6.** A directory tree allows searching files by name. Without a secondary index, how costly can searching be? If adding a **name → node** hash map, what must you watch out for when two folders contain files with the same name?

*Hint:* Tree traversal **O(n)**; index keys should be folder-scoped, e.g., **(parentId, name)**, or each folder can keep its own child map.

**Exercise 7.** An app must continually retrieve the highest score and look up profiles by ID. Should it use one structure or combine structures?

*Hint:* Hash map for IDs and max-heap for top score; keep both synced when scores are updated or deleted.

**Exercise 8.** A BST has inorder **[2, 4, 6, 8]**. Can you conclude the BST is balanced?

*Hint:* No. Inorder verifies only key order; a skewed chain tree can yield the exact same inorder sequence.

**Exercise 9.** A min-heap array is **[1, 3, 2, 8, 5, 4]**. Compute the parent index of the element at index **5** (0-based) and check heap-order at that spot.

*Hint:* **parent(5)=floor((5-1)/2)=2**; **a[2]=2 <= a[5]=4**, valid.

**Exercise 10.** Why must expression tree **2 - 3** keep left child **2** and right child **3**, whereas a min-heap can swap child positions as long as heap-order holds?

*Hint:* Expression trees encode ordered syntax; heaps encode only parent–child priority, attaching no operator semantics to left vs. right.

## 17. Key Takeaways

- **Data-representation trees** preserve hierarchical relationships or content structure; they do not implicitly enforce key ordering or priority.
- **BSTs** add an ordering invariant: all keys in the left subtree are smaller than the node, and all keys in the right subtree are larger (per comparator and duplicate-key policy).
- **Heaps** add two different invariants: complete binary tree shape and parent–child priority; the root holds min/max, yet branches are not globally sorted.
- **Binary trees**, **BSTs**, **balanced BSTs**, and **min/max-heaps** are distinct concepts. Identical shapes do not imply identical behavior.
- Searching in general trees is usually **O(n)**; BSTs are **O(h)** and guarantee **O(log n)** only when balanced; arbitrary-key search in heaps is typically **O(n)**.
- Heaps support **O(1)** extremum **peek** and **O(log n)** **push/pop**; BSTs/ordered trees suit predecessor, successor, and range queries better.
- Array heap storage works efficiently thanks to complete-tree shape; general trees/BSTs typically use linked nodes or dedicated representations.
- When choosing a structure, start from the **queries to optimize and invariants to preserve**, rather than merely from a tree-like diagram.

Whenever you encounter a node-and-edge structure, ask three questions: **what relationship do the edges express, what invariant must node values satisfy, and which operations must be fast?** If the answer is "parent–child", pick a data-representation tree; if "ordered key lookup", consider a balanced BST; if "extract highest/lowest priority", consider a heap. That is how to choose structures based on real contracts rather than lumping every tree together.
