# Cartesian Trees and Their Relationship to Range Extremum Queries

## 1. Finding the minimum element on a range

Given an array A with n elements. A *Range Minimum Query* (**RMQ**) asks for the minimum value or the index of the minimum value in the range:

\[
A[l..r],\qquad 0\le l\le r<n.
\]

For example, with:

```text
A = [4, 2, 2, 7, 1, 5]
```

we have:

- RMQ(0, 3) returns value 2.
- RMQ(2, 5) returns value 1.
- RMQ(3, 5) returns value 1.

If only one query is needed, scanning the range suffices. However, if there are millions of queries on the same static array, re-scanning each range can cost O(n) per query. We need preprocessing to answer quickly.

A **Cartesian tree** is a binary tree associated with a sequence that simultaneously maintains element order and extremum order. For a min-Cartesian tree, the tree's inorder traversal matches the array index order, while every node has a value no larger than its children. Thanks to these two properties, an RMQ on a range can be reduced to a **Lowest Common Ancestor** (LCA) query between the two endpoint nodes.

In the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson builds a Cartesian tree using a monotonic stack, states the RMQ–LCA relationship, handles duplicate values with a deterministic tie-breaking rule, and compares Cartesian-tree approaches with sparse tables and segment trees.

**After this lesson, you will be able to:**

1. State the two invariants of a Cartesian tree: inorder and heap.
2. Build a min-Cartesian tree in O(n) using a monotonic stack.
3. Explain why RMQ(l,r) corresponds to the LCA of nodes l and r.
4. Handle duplicate elements with a total priority order.
5. Use binary lifting to answer RMQ via LCA.
6. Switch from a min-Cartesian tree to a max-Cartesian tree.
7. Choose among direct scanning, sparse table, Cartesian tree, and segment tree by workload.

## 2. Two invariants defining a Cartesian tree

For array A[0..n-1], each node of the Cartesian tree represents exactly one array index.

A **min-Cartesian tree** satisfies two invariants:

### 2.1. Inorder invariant

Traversing the tree inorder (left, node, right) must yield the indices:

\[
0,1,2,\ldots,n-1.
\]

In other words, if a node has index i:

- Every node in its left subtree has index smaller than i.
- Every node in its right subtree has index larger than i.

Thus, the original positional order in the array is always preserved.

### 2.2. Min-heap invariant

The value at a parent is no larger than the value at its children:

\[
A[parent(i)]\le A[i].
\]

If all values are distinct, the tree's root is the position with the minimum value in the entire array. Similarly, the root of each subtree is the minimum position in the index range represented by that subtree.

### 2.3. Example

With array:

```text
Index:  0  1  2  3  4  5
Value:  4  2  2  7  1  5
```

A min-Cartesian tree under the leftmost tie-breaking rule looks like:

```text
                 4:1
                /   \
             1:2     5:5
            /   \
          0:4   2:2
                   \
                    3:7
```

Label i:v means node at index i with value v. Inorder traversal yields 0,1,2,3,4,5; each parent has a value no larger than its children.

This is a search tree by **index** and simultaneously a heap by **value**. It is not an ordinary array-based heap: parent–child links are constructed so both invariants hold together.

## 3. Relationship to treaps

A treap combines:

- BST invariant by key.
- Heap invariant by priority.

An array's Cartesian tree can be viewed as a special treap:

- BST key is index i.
- Heap priority is value A[i].
- Tree shape is determined by the index sequence and value sequence.

For a min-Cartesian tree, smaller priority must sit higher. In a regular treap, priorities may be random numbers; here priorities come directly from the array.

The practical difference is that a Cartesian tree represents a fixed sequence. If an array value changes, the tree's shape may have to change substantially. The tree does not inherently support point updates in logarithmic time like a segment tree.

## 4. Duplicate values and tie-breaking rules

If the array has duplicate values, the non-strict heap condition parent <= child can permit multiple valid tree shapes. To make the tree unique and RMQ results deterministic, we need a tie-breaking rule.

In this lesson, we choose the **leftmost occurrence** when multiple elements tie for the minimum.

Define total priority:

\[
priority(i)=(A[i],i).
\]

Compare tuples lexicographically:

- Compare values first.
- If values are equal, the smaller index has smaller priority.

Then the tree satisfies min-heap order on the priority tuple. In every range, the node with the smallest priority is the element with the minimum value and the smallest index among positions attaining that minimum.

### 4.1. Tie example

```text
A = [4, 2, 2, 7, 1, 5]

In range [0, 3]:
  minimum value is 2
  appears at indices 1 and 2
  leftmost rule selects index 1
```

If you want the rightmost position instead, use priority (A[i], -i) or flip the tie-breaking comparison accordingly. What matters is using the same rule while building the tree and when interpreting results.

## 5. Why does RMQ become LCA?

Key theorem:

> In a min-Cartesian tree built under a consistent total priority order, the LCA of the two nodes with indices l and r is the position with the smallest priority in range A[l..r].

Since priority is defined as (A[i], i), this means LCA returns the position of the leftmost minimum element in the range.

### 5.1. Intuition from inorder

In a binary tree ordered inorder by index, every subtree represents a contiguous index interval.

For two indices l <= r, the lowest common ancestor of nodes l and r is the lowest node whose subtree contains both. Because inorder order is preserved, the LCA node's index lies between l and r.

### 5.2. Intuition from min-heap

All nodes with indices from l to r lie inside the LCA's subtree. Because the LCA is parent or ancestor of every node in its subtree and the tree preserves the min-heap invariant, the LCA's priority is no larger than the priority of any node in the range.

Since the LCA also lies inside the range, it is the element with the smallest priority in the range.

Conversely, the node with the smallest priority in the range must be the node separating the two endpoints in the ordered tree; it is the lowest common ancestor of the two endpoints. Hence the two positions coincide.

### 5.3. Example

With:

```text
A = [4, 2, 2, 7, 1, 5]
```

We have:

| Query | Values | Minimum position by rule | LCA |
| --- | --- | ---: | ---: |
| [0,3] | [4,2,2,7] | 1 | 1 |
| [2,5] | [2,7,1,5] | 4 | 4 |
| [3,5] | [7,1,5] | 4 | 4 |
| [0,5] | [4,2,2,7,1,5] | 4 | 4 |
| [1,2] | [2,2] | 1 | 1 |

Thus, instead of scanning the range to find the minimum, we can build the Cartesian tree once and answer each query using LCA.

## 6. Building a Cartesian tree with a monotonic stack

We need to build the tree so that:

- Inorder traversal is ascending index order.
- Priority increases from parent to child (min-heap).

A **monotonic stack** maintains the nodes along the right spine of the tree. When reading a new index i from left to right, we pop from the top of the stack every node whose priority is greater than i's priority.

The popped nodes form a subtree that becomes the left subtree of node i. If the stack still has elements, i becomes the new right child of the stack's top.

### 6.1. Algorithm

For each index i:

1. Set last = null.
2. While stack is non-empty and i's priority is smaller than the stack top's priority, pop that node and assign it to last.
3. If stack is non-empty, attach i as the right child of the stack top.
4. If last exists, attach last as the left child of i.
5. Push i onto the stack.

After processing the entire array, the element at the bottom of the stack is the root of the tree.

### 6.2. Pseudocode

```text
BUILD-CARTESIAN(A):
    left   = array of n elements, initially null
    right  = array of n elements, initially null
    parent = array of n elements, initially null
    stack  = empty

    for i from 0 to n-1:
        last = null

        while stack is not empty
          and priority(i) < priority(stack.top):
            last = stack.pop()

        if stack is not empty:
            right[stack.top] = i
            parent[i] = stack.top

        if last != null:
            left[i] = last
            parent[last] = i

        stack.push(i)

    root = stack.bottom if n > 0 else null
    return left, right, parent, root
```

### 6.3. Why is each node pushed/popped only once?

Each index is pushed exactly once when we read it. Afterward, it can be popped at most once and never returns to the stack.

Therefore, despite a while loop nested inside a for loop, the total number of pushes and pops across the entire algorithm is O(n), not O(n²).

Result:

- Tree construction time: O(n).
- Memory for link arrays and stack: O(n).

## 7. Tracing tree construction

With array:

```text
Index:  0  1  2  3  4  5
Value:  4  2  2  7  1  5
```

Using priority (value,index):

| Index read | Priority | Main action | Stack after step |
| ---: | --- | --- | --- |
| 0 | (4,0) | Push 0 | [0] |
| 1 | (2,1) | Pop 0; 0 becomes left child of 1 | [1] |
| 2 | (2,2) | Do not pop since (2,2) > (2,1); 2 is right child of 1 | [1,2] |
| 3 | (7,3) | 3 is right child of 2 | [1,2,3] |
| 4 | (1,4) | Pop 3, 2, 1; tree rooted at 1 becomes left child of 4 | [4] |
| 5 | (5,5) | 5 is right child of 4 | [4,5] |

The final root is index 4, with value 1, which is also the global minimum of the array.

### 7.1. Checking inorder

From the resulting structure:

```text
          4
         / \
        1   5
       / \
      0   2
           \
            3
```

The labels in this diagram are indices; reading inorder gives 0,1,2,3,4,5.

## 8. Python implementation of min-Cartesian tree

The implementation stores three arrays: left, right, parent. Each node is an array index. The priority rule (value,index) ensures the leftmost minimum element is selected when duplicates exist.

Values must have a consistent total order so Python can compare priority tuples. If data contains NaN or values not directly comparable, normalize or pass a separate comparison key before building the tree.

```python
def build_min_cartesian(values):
    values = list(values)
    n = len(values)

    left = [-1] * n
    right = [-1] * n
    parent = [-1] * n
    stack = []

    for i in range(n):
        last = -1
        current_priority = (values[i], i)

        while stack:
            top = stack[-1]
            top_priority = (values[top], top)
            if current_priority >= top_priority:
                break
            last = stack.pop()

        if stack:
            p = stack[-1]
            right[p] = i
            parent[i] = p

        if last != -1:
            left[i] = last
            parent[last] = i

        stack.append(i)

    root = stack[0] if stack else -1
    return values, left, right, parent, root
```

### 8.1. Why is the comparison condition current_priority < top_priority?

We want smaller priorities closer to the root. When the new element has a smaller priority than the stack top, popped nodes must sit below the new node in the heap.

For two equal values, the new index is always larger than the old index. Since priority is the tuple (value,index), the old element has smaller priority and is not popped. Hence the leftmost element is kept as the tie-breaking minimum.

### 8.2. Checking the result

```python
values, left, right, parent, root = build_min_cartesian(
    [4, 2, 2, 7, 1, 5]
)

assert root == 4
assert left[4] == 1
assert right[4] == 5
assert left[1] == 0
assert right[1] == 2
assert right[2] == 3
```

## 9. Using LCA to answer RMQ

Once we have the Cartesian tree, the RMQ problem becomes:

1. Treat endpoints l and r as two nodes of the tree.
2. Find their lowest common ancestor.
3. Return the value at the LCA node or the index of that node itself.

We need an LCA structure. There are several choices, trading off preprocessing, memory, and query time.

### 9.1. Binary lifting

For each node v, store:

\[
up[k][v]=\text{ancestor of }v\text{ at distance }2^k\text{ edges}.
\]

up[0][v] is the direct parent. Subsequent levels:

\[
up[k][v]=up[k-1][up[k-1][v]].
\]

We also store depth[v].

To find LCA(u,v):

1. Lift the deeper node until both nodes are at the same depth.
2. If the two nodes are already equal, that is the LCA.
3. From largest jump level to smallest, if the 2^k-th ancestors of the two nodes differ, lift both.
4. The direct parent of the final two nodes is the LCA.

Costs:

- Preprocessing: O(n log n).
- Memory: O(n log n).
- Each LCA query: O(log n).

### 9.2. Implementing Cartesian RMQ with binary lifting

The following class combines Cartesian tree construction and the ancestor table. Tree traversal uses a stack to avoid deep recursion.

```python
class CartesianRMQ:
    def __init__(self, values):
        (
            self.values,
            self.left,
            self.right,
            self.parent,
            self.root,
        ) = build_min_cartesian(values)

        n = len(self.values)
        self.depth = [0] * n

        if n == 0:
            self.up = [[]]
            return

        # Compute depth via traversal from root.
        todo = [self.root]
        while todo:
            node = todo.pop()
            for child in (self.left[node], self.right[node]):
                if child != -1:
                    self.depth[child] = self.depth[node] + 1
                    todo.append(child)

        # Root is its own ancestor at all levels to avoid -1 indices.
        first = [
            p if p != -1 else v
            for v, p in enumerate(self.parent)
        ]
        self.up = [first]

        levels = max(1, n.bit_length())
        for _ in range(1, levels):
            previous = self.up[-1]
            self.up.append([
                previous[previous[v]]
                for v in range(n)
            ])

    def lca(self, u, v):
        n = len(self.values)
        if not (0 <= u < n and 0 <= v < n):
            raise IndexError("node index outside the tree")

        if self.depth[u] < self.depth[v]:
            u, v = v, u

        # Bring u up to the same depth as v.
        difference = self.depth[u] - self.depth[v]
        bit = 0
        while difference:
            if difference & 1:
                u = self.up[bit][u]
            difference >>= 1
            bit += 1

        if u == v:
            return u

        # Lift simultaneously, keeping the two nodes in distinct branches.
        for bit in range(len(self.up) - 1, -1, -1):
            if self.up[bit][u] != self.up[bit][v]:
                u = self.up[bit][u]
                v = self.up[bit][v]

        return self.parent[u]

    def query_index(self, left, right):
        n = len(self.values)
        if not (0 <= left < n and 0 <= right < n):
            raise IndexError("query endpoint outside the array")
        if left > right:
            left, right = right, left
        return self.lca(left, right)

    def query(self, left, right):
        index = self.query_index(left, right)
        return index, self.values[index]


rmq = CartesianRMQ([4, 2, 2, 7, 1, 5])
assert rmq.query(0, 3) == (1, 2)
assert rmq.query(2, 5) == (4, 1)
assert rmq.query(3, 5) == (4, 1)
assert rmq.query(0, 5) == (4, 1)
assert rmq.query(1, 2) == (1, 2)
```

The query API returns both index and value. If only the value is needed, take the second element of the tuple. Returning the index is also useful when the caller needs to access a payload or handle equal elements.

### 9.3. The array must stay static after preprocessing

The CartesianRMQ class copies the array at initialization. If the source data changes later, the tree and ancestor table still describe the old data. To query a new array, rebuild the structure.

## 10. Can O(1) query time be achieved?

Binary lifting answers LCA in O(log n). We can replace it with Euler-tour-based LCA:

1. Traverse the tree with DFS.
2. Record a node on entry and record the parent again upon returning from a subtree.
3. The Euler array has length 2n-1.
4. Record the first occurrence position of each node and its corresponding depth.
5. LCA(u,v) is the node with the minimum depth in the Euler segment between the first occurrences of u and v.

When querying, normalize the two first-occurrence positions to a <= b. The sparse table stores the position with the smallest depth in Euler segment [a,b]; the node at that position is the LCA result. Storing only the minimum depth value is not enough to return the node ID.

If building a sparse table over the Euler depth array:

- Euler length: O(n).
- Sparse table preprocessing: O(n log n).
- Minimum-depth query: O(1).
- Resulting LCA and RMQ: O(1).

Thus, a Cartesian tree can be combined with an Euler tour and sparse table to answer static RMQ in O(1) after O(n log n) preprocessing. Specialized LCA algorithms can even achieve linear preprocessing with constant-time queries, though they require more advanced techniques.

### 10.1. Why does Euler tour create another RMQ?

We reduce LCA to a minimum query over the **depths** of the Euler sequence. This sequence has length linear in the number of nodes, and any interval between two first occurrences has a special property: the shallowest node in the interval is the lowest common ancestor.

A sparse table solves the 1D minimum problem on the depth sequence. This is a problem reduction, not an assumption that every LCA query solves itself without an auxiliary structure.

## 11. Comparing static RMQ solutions

For a static array of n elements:

| Structure | Preprocessing | Each min query | Point update |
| --- | ---: | ---: | ---: |
| Direct scan | O(1) | O(r-l+1), up to O(n) | No rebuild needed |
| Sparse table | O(n log n) | O(1) | Unsuitable; usually requires rebuild |
| Cartesian + binary lifting | O(n log n) | O(log n) | Must rebuild |
| Cartesian + Euler + sparse table | O(n log n) | O(1) | Must rebuild |
| Segment tree | O(n) | O(log n) | O(log n) |

### 11.1. When is a sparse table simpler?

If only min/max on a static array is needed, a sparse table is usually the most direct choice:

- Build levels of segments of power-of-two lengths.
- Query a range using two overlapping blocks of length 2^k.
- Because min/max is idempotent, counting the overlap twice does not change the result.

A Cartesian tree is useful when you want to exploit the relationship between RMQ and LCA, need a tree representation of extremum structure, or the problem already involves a Cartesian/LCA tree.

### 11.2. When is a segment tree more suitable?

If the array has point updates interleaved with queries, a segment tree is usually better suited:

- Tree build: O(n).
- Point update: O(log n).
- Min query: O(log n).

The Cartesian tree of the entire array can change shape drastically after a single value update. Do not assume you can tweak a few metadata fields to keep the old structure.

## 12. Cartesian trees for maximum queries

To find the largest element on a range, we build a **max-Cartesian tree**:

- Inorder remains 0,1,...,n-1.
- Parent value is no smaller than child values.

If needing the leftmost maximum position on ties, use priority:

\[
priority_{max}(i)=(-A[i],i)
\]

for negatable numeric values.

Then LCA(l,r) is the position of the leftmost maximum element in the range. If values do not support negation, define a reversed comparator instead of using negative numbers.

A structure can store both min-Cartesian and max-Cartesian trees if the workload needs both query types, though each tree requires its own O(n) nodes and LCA index.

## 13. Cartesian trees and extremum subarrays

A Cartesian tree expresses hierarchical extremum relationships:

- Root is the global minimum of the array.
- Left subtree represents the segment to the left of the root.
- Right subtree represents the segment to the right.
- Recursively, each subtree is rooted at the minimum of its corresponding subsegment.

This produces a natural decomposition of the array by minimum positions.

### 13.1. Application to Largest Rectangle in Histogram

Given a histogram of heights h[i], the largest rectangular area can be found by decomposing at the shortest bar:

\[
best(l,r)=\max\left(
best(l,k-1),
best(k+1,r),
h[k]\cdot(r-l+1)
\right),
\]

where k is the position with the smallest height in [l,r].

A min-Cartesian tree directly reveals position k in each natural subsegment. A postorder traversal can compute the best area for every subtree.

In practice, the histogram problem also has an O(n) monotonic-stack solution. The Cartesian tree explains the decomposition structure and connection to RMQ, though it is not always the shortest implementation.

### 13.2. Recursive decomposition can be deep

If an array is monotonically increasing or decreasing, the Cartesian tree can resemble a linked list. Recursive tree traversal can reach depth O(n). When n is large, use an explicit stack or iterative algorithm to prevent call stack overflow.

## 14. Invariants to verify

A valid min-Cartesian tree must satisfy:

1. Every index from 0 to n-1 appears exactly once.
2. Every node has at most one left child and one right child.
3. left[i] has index smaller than i.
4. right[i] has index larger than i.
5. The root's parent is -1.
6. Every non-root node has exactly one parent.
7. Parent's priority is no larger than child's priority.
8. Tree inorder equals the initial index sequence.

If using parent, left, and right arrays, keep them consistent. A bug setting right[parent] while forgetting parent[child] can cause LCA to return wrong results.

### 14.1. Checking inorder

We can use a stack for O(n) inorder traversal, then compare the result with 0..n-1.

### 14.2. Checking heap order

For every parent–child edge, compare priority tuples:

\[
(A[parent],parent)\le(A[child],child).
\]

Checking both invariants catches bugs that merely checking that the root has the minimum value cannot detect.

## 15. Overall complexity

Let n be the number of array elements.

### 15.1. Tree construction

Each node is pushed once and popped at most once:

\[
T_{build}=O(n),\qquad S_{build}=O(n).
\]

### 15.2. Using binary lifting

| Component | Time | Memory |
| --- | ---: | ---: |
| Cartesian tree | O(n) | O(n) |
| Depth and base parent | O(n) | O(n) |
| Ancestor table | O(n log n) | O(n log n) |
| One LCA/RMQ query | O(log n) | O(1) auxiliary |

### 15.3. Using Euler tour + sparse table

| Component | Time | Memory |
| --- | ---: | ---: |
| Cartesian tree | O(n) | O(n) |
| Euler tour and first occurrence | O(n) | O(n) |
| Sparse table on depth | O(n log n) | O(n log n) |
| One RMQ query | O(1) | O(1) auxiliary |

Excluding the original array data, these structures still need to store indices and tree links. If the array changes, the Cartesian tree and corresponding LCA structure must be rebuilt.

## 16. Common mistakes

### Mistake 1 — Preserving heap property while forgetting inorder

An ordinary heap does not preserve the sequence's index order. RMQ–LCA holds only when both Cartesian invariants hold.

### Mistake 2 — Confusing min-heap with max-heap

A min-Cartesian tree puts the smallest element on top. For maximum queries, invert the priority rule and comparator.

### Mistake 3 — Not defining tie-breaking

When values tie, multiple trees can be valid. Pick leftmost or rightmost explicitly and stay consistent.

### Mistake 4 — Popping on equal priority when wanting leftmost

With the (value,index) rule, the new element has a larger index. It must not pop an older element with the same value; popping when comparing only values with >= alters the tie-breaking rule.

### Mistake 5 — Confusing root with the last stack element

After processing the whole array, the bottom of the stack is the Cartesian tree root. The top of the stack is the rightmost node of the right spine.

### Mistake 6 — Thinking the nested while loop makes the algorithm O(n²)

Each node is pushed once and popped at most once. Total stack operations are O(n).

### Mistake 7 — Running LCA on non-node indices

In a Cartesian tree, nodes represent array indices. Map indices to node IDs properly if your implementation uses separate IDs.

### Mistake 8 — Using a static structure for dynamic data

A preprocessed Cartesian tree and LCA describe the array at build time. Value updates can change the tree; use a segment tree or suitable dynamic structure if frequent updates are needed.

### Mistake 9 — Forgetting to check empty or out-of-bounds ranges

Closed RMQ requires 0 <= l <= r < n. An API may swap endpoints, but must document it clearly; code in this lesson swaps if l > r and rejects out-of-range indices.

### Mistake 10 — Recursing on a skewed tree

Monotonic arrays can create trees of depth O(n). Iterative traversal with an explicit stack is safer for large data.

## 17. Self-check exercises

**Exercise 1 — Two invariants.** State the two invariants a min-Cartesian tree must preserve.

**Exercise 2 — Root.** For an array with distinct values, which element does the root of a min-Cartesian tree represent?

**Exercise 3 — Inorder order.** Why must inorder traversal be 0,1,...,n-1?

**Exercise 4 — Tie-breaking.** With priority (A[i],i), when two values are equal, which position is chosen as the minimum?

**Exercise 5 — RMQ and LCA.** RMQ on range [l,r] corresponds to which pair of nodes in the Cartesian tree?

**Exercise 6 — Monotonic stack.** Why is the total number of pushes/pops during tree construction O(n)?

**Exercise 7 — Depth.** What shape of Cartesian tree can an ascending array create under min-heap order?

**Exercise 8 — Binary lifting.** What information does the table up[k][v] store?

**Exercise 9 — Updates.** Why is updating a value in the array not considered a simple O(log n) operation on a static Cartesian tree?

**Exercise 10 — Max query.** How must the heap invariant change to use a Cartesian tree for maximum queries?

**Exercise 11 — Structure choice.** Should a static array with many min queries use a sparse table or segment tree? Which structure should be considered for an array with frequent point updates?

**Exercise 12 — Histogram.** Which decomposition does a Cartesian tree reveal in the largest rectangle in histogram problem?

### Selected answer hints

- **Exercise 1:** Inorder preserves index order; min-heap keeps parent priority no larger than child priority.
- **Exercise 2:** The index with the minimum value across the entire array; on ties, according to the chosen tie-breaking rule.
- **Exercise 3:** Because the tree must faithfully represent the original order of elements in the sequence.
- **Exercise 4:** The leftmost position, because a smaller index yields a smaller priority tuple.
- **Exercise 5:** The two nodes with IDs l and r; their LCA is the minimum index.
- **Exercise 6:** Each node is pushed exactly once and popped at most once.
- **Exercise 7:** For an ascending array, the tree is a single right spine starting at index 0; for a descending array, each new node becomes the parent of the previous tree, forming a left spine. Both can have depth O(n).
- **Exercise 8:** The ancestor at distance exactly 2^k edges from v.
- **Exercise 9:** An update can change priority ordering and alter many tree links; a static structure needs rebuilding or a different dynamic design.
- **Exercise 10:** Use the max-heap property: parent value is no smaller than child value.
- **Exercise 11:** Static array with many min queries: sparse table is usually simpler; with point updates: segment tree.
- **Exercise 12:** Pick the shortest bar as the root, then split the problem into the left part, right part, and the rectangle spanning across the shortest bar.

## 18. Key takeaways

A Cartesian tree represents a sequence with two invariants: inorder preserves index order, while heap places extremum elements higher. A min-Cartesian tree can be built in O(n) using a monotonic stack because each node is pushed once and popped at most once. Under a deterministic tie-breaking rule, the LCA of nodes l and r is precisely the position of the minimum element in [l,r]; thus RMQ reduces to LCA. Binary lifting gives O(log n) queries, while an Euler tour combined with a sparse table achieves O(1) after O(n log n) preprocessing. A max-Cartesian tree handles maximum queries by inverting the heap invariant. The structure suits static arrays and illuminates the RMQ–LCA relationship; if frequent point updates are needed, a segment tree is usually the more practical choice.
