# Depth, height, leaves, and internal nodes

A tree is a data structure and mathematical model used to represent hierarchical relationships. In a rooted tree, each node may have a parent node and multiple child nodes. To describe a node's position, we use **depth**; to describe the farthest distance from that node down to the part of the tree below it, we use **height**. Nodes with no child nodes are called **leaf nodes**, and nodes with at least one child node are **internal nodes**.

These concepts help determine the shape of a tree, analyze balance, and estimate the number of steps an algorithm needs to perform when going from the root to a node or traversing down branches.

## 1. Rooted trees and basic terminology

A rooted tree is a tree in which one node is chosen as the **root**. For each non-root node:

- **Parent node** is the node immediately preceding it on the path from the root.
- **Child node** is a node having the given node as its parent.
- **Ancestors** of a node are the nodes lying on the path from the root to that node, excluding itself.
- **Descendants** are the nodes lying below the given node.
- **Siblings** are nodes with the same parent node.

In a rooted tree, the root has no parent; every other node has a unique parent. The path from the root to a node is unique. We use the number of edges on this path to define depth.

For example, the following tree has root A:

~~~text
          A
        /   \
       B     C
      / \     \
     D   E     F
              / \
             G   H
~~~

Nodes B and C are children of A. D and E are children of B; F is a child of C; G and H are children of F.

## 2. Depth of a node

The **depth** of a node \(v\), denoted \(\operatorname{depth}(v)\), is the number of edges on the unique path from the root \(r\) to \(v\):

\[
\operatorname{depth}(v)=\operatorname{dist}(r,v).
\]

Under this convention:

- The root has depth 0.
- Each child node has depth greater than its parent node by 1.
- Nodes with the same depth lie on the same level.

If \(u\) is the parent of \(v\), we have:

\[
\operatorname{depth}(v)=\operatorname{depth}(u)+1.
\]

In the example above:

| Node | Path from root | Depth |
|---|---|---:|
| A | A | 0 |
| B | A → B | 1 |
| C | A → C | 1 |
| D | A → B → D | 2 |
| E | A → B → E | 2 |
| F | A → C → F | 2 |
| G | A → C → F → G | 3 |
| H | A → C → F → H | 3 |

Depth tells how far a node is from the root. It does not tell how many levels remain below that node.

## 3. Height of a node

The **height** of a node \(v\), denoted \(\operatorname{height}(v)\), is the number of edges on the longest path from \(v\) down to a leaf node belonging to the subtree rooted at \(v\).

\[
\operatorname{height}(v)
=\max_{\ell\text{ is a leaf in the subtree of }v}
\operatorname{dist}(v,\ell).
\]

For a leaf node, there are no edges to go down further, so the height is 0:

\[
\operatorname{height}(v)=0
\quad\text{if }v\text{ is a leaf node}.
\]

For a node with at least one child, its height is computed from the maximum height of its child nodes:

\[
\boxed{
\operatorname{height}(v)
=1+\max_{u\text{ is a child of }v}\operatorname{height}(u)
}.
\]

This formula has a direct meaning: going from \(v\) down to a child node takes one edge, and then continuing down the deepest branch of that child node.

### Computing height in the example

- D, E, G, and H are leaf nodes, so their heights are 0.
- F has two children G and H, both of height 0, so the height of F is \(1+\max(0,0)=1\).
- B has two children D and E, so the height of B is 1.
- C has child F with height 1, so the height of C is 2.
- A has two children B and C, so the height of A is \(1+\max(1,2)=3\).

| Node | Height | Longest path down to a leaf |
|---|---:|---|
| A | 3 | A → C → F → G (or H) |
| B | 1 | B → D (or E) |
| C | 2 | C → F → G (or H) |
| D | 0 | D |
| E | 0 | E |
| F | 1 | F → G (or H) |
| G | 0 | G |
| H | 0 | H |

## 4. Height of a tree

The **height of a rooted tree** is the height of the root node:

\[
\boxed{\operatorname{height}(T)=\operatorname{height}(r)}.
\]

An equivalent view is taking the maximum depth among all nodes:

\[
\boxed{
\operatorname{height}(T)
=\max_{v\in V}\operatorname{depth}(v)
}.
\]

For the example tree, the deepest nodes are G and H, with depth 3. Thus the height of the tree is 3.

Height is usually measured in number of edges. Some texts or systems may count the number of nodes on the path instead of the number of edges; in that case the height value will be larger by 1. One must state the convention clearly before computing. In this lesson, the depth of the root and the height of a leaf node are both 0.

## 5. Leaf nodes and internal nodes

In a rooted tree:

- A **leaf node** is a node with no child nodes.
- An **internal node** is a node with at least one child node.

These two types partition all nodes of a finite rooted tree into two disjoint groups. A node cannot be both a leaf and an internal node.

In the example:

- Leaf nodes: D, E, G, H.
- Internal nodes: A, B, C, F.

The root can also be a leaf node. This happens when the tree has only one node and no edges. Conversely, if the tree has multiple nodes, the root must have at least one child node and is therefore an internal node.

### Distinguishing from unrooted trees

In an unrooted undirected tree, the definition of a leaf is usually based on the degree of a node:

- A node of degree 1 is a leaf.
- A node of degree 2 or higher is an internal node.
- For a tree with only one node, the single node has degree 0 and is usually considered a leaf by a separate convention.

When choosing a root for an undirected tree, we orient the edges according to the parent–child relationship. Then the definition of a leaf based on child nodes applies. Therefore, a node may have degree 1 in an unrooted tree yet become an internal node of a rooted tree if it is the root and has one child node.

## 6. How level, depth, and height relate

The level of a node is usually numbered by its depth, with the root at level 0. All nodes at level \(d\) are at distance exactly \(d\) edges from the root.

Depth and height measure in two different directions:

| Quantity | Starting point | Measurement direction | Question answered |
|---|---|---|---|
| Depth of a node | Root | Top-down | How many edges is the node from the root? |
| Height of a node | Given node | Bottom-up | How many edges remain from this node down to the farthest leaf? |
| Height of the tree | Root | From root to deepest | How many edges long is the path from the root to the deepest leaf? |

For a non-empty finite tree, every node whose depth equals the tree height is a leaf. If a node at maximum depth still had children, the tree would have a node with greater depth, contradicting the definition of tree height.

One should not add the depth and height of a node and assume the result always equals the tree height. A node's height considers only its descendants; the deepest branch of the whole tree may lie in another branch.

## 7. Some basic properties and bounds

For a finite rooted tree with \(n\geq1\) nodes:

- There are exactly \(n-1\) edges.
- Every node except the root has a unique parent node.
- Every node is either a leaf node or an internal node.
- The height of the tree equals the maximum depth.

If the tree is a binary tree, each node has at most two children. With height \(h\) measured in edges and the root at depth 0, the maximum number of nodes is:

\[
1+2+2^2+\cdots+2^h
=2^{h+1}-1.
\]

Therefore, if a binary tree has \(n\) nodes, then:

\[
n\leq2^{h+1}-1.
\]

It follows that:

\[
h\geq\left\lceil\log_2(n+1)\right\rceil-1.
\]

This is the lower bound on the height of a binary tree with \(n\) nodes. A tree whose height is close to this lower bound can hold many nodes per level; a skewed tree has a much larger height.

For example, a binary tree with 7 nodes can have height 2 if all positions in the three levels 0, 1, and 2 are filled. If all nodes are simply connected into a single chain, the height will be 6.

## 8. Computing depth, height, and classifying nodes via tree traversal

We can compute these quantities in a single tree traversal:

1. Traverse downward from the root to assign depth to each node.
2. When backtracking from child nodes to the parent, compute the parent node's height from the maximum height of its children.
3. If a node has no children, record it as a leaf; if it has at least one child, record it as an internal node.

For a rooted tree represented by child lists, the following Python code performs recursive DFS:

~~~python
def analyze_tree(root, children):
    depth = {}
    height = {}
    leaves = []
    internal_nodes = []

    def dfs(node, current_depth):
        depth[node] = current_depth
        node_children = children.get(node, [])

        if not node_children:
            leaves.append(node)
            height[node] = 0
            return 0

        internal_nodes.append(node)
        child_heights = [
            dfs(child, current_depth + 1)
            for child in node_children
        ]
        height[node] = 1 + max(child_heights)
        return height[node]

    tree_height = dfs(root, 0)
    return depth, height, leaves, internal_nodes, tree_height


children = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": ["F"],
    "F": ["G", "H"],
}

depth, height, leaves, internal_nodes, tree_height = analyze_tree(
    "A", children
)

print("Depth:", depth)
print("Height:", height)
print("Leaves:", leaves)
print("Internal nodes:", internal_nodes)
print("Tree height:", tree_height)
~~~

The algorithm assumes the input is a valid rooted tree: every non-root node has a unique parent, there are no cycles, and all nodes to be examined belong to the tree starting from the root. Each node is visited once and each edge is examined once, so the running time is \(O(n)\). The tables storing depth, height, and node classification require \(O(n)\) memory; the recursion stack uses an additional \(O(h)\) memory where \(h\) is the tree height.

For very deep trees, recursion depth may exceed the limit of the language or runtime environment. In that case, iterative DFS with a stack or postorder traversal can be used to compute height.

## 9. Significance in computer science

Depth, height, leaves, and internal nodes appear in many structures:

- **Directory trees:** the root is the starting directory; depth indicates how many levels down a directory or file lies; empty directories or items with no children can be viewed as leaves depending on the model.
- **Abstract syntax trees (AST):** internal nodes represent operators or constructs with child components; leaf nodes usually represent variable names and constants. Height indicates the deepest nesting level of the expression.
- **Search trees:** a node's depth indicates the number of steps from the root to reach that node. Tree height affects the worst-case number of steps of search operations.
- **Decision trees:** internal nodes represent tests or next decisions; leaf nodes represent outcomes. Leaf depth indicates the number of decisions needed along a branch.
- **Call trees:** depth represents the nesting level of calls; the height of the call tree describes the longest nesting chain in the model under consideration.

For binary search trees, search operations usually take \(O(h)\) time because each step moves down at most one edge. A balanced tree has height \(O(\log n)\), whereas a skewed tree can have height \(O(n)\). Therefore, height is an important quantity when evaluating the performance of tree structures.

## 10. Common mistakes

- **Confusing depth with height:** depth is measured from the root to a node; height is measured from a node down to the farthest leaf.
- **Starting edge counts from 1:** under the convention in this lesson, the root has depth 0 and leaves have height 0.
- **Considering only nodes with two or more children as internal nodes:** in a rooted tree, having at least one child is enough to be an internal node.
- **Assuming the root is always an internal node:** a one-node tree has a root that is simultaneously a leaf node.
- **Using node degree instead of child count in a rooted tree:** parent–child depends on the chosen root; degree in an undirected tree does not always equal the number of children.
- **Assuming a node's height plus its depth always equals the tree height:** the deepest branch of the tree may lie outside that node's subtree.
- **Forgetting to state whether measurement is by edges or nodes:** the two conventions give results differing by one unit.

## 11. Self-check exercises

**Exercise 1.** In the example tree at the beginning of the lesson, what are the depths of F and H, respectively?

**Answer:** F has depth 2 along the path A → C → F; H has depth 3 along the path A → C → F → H.

**Exercise 2.** In the same tree, what are the heights of B and C, respectively?

**Answer:** B has height 1 because the longest path down to a leaf is B → D or B → E. C has height 2 because the longest path is C → F → G or C → F → H.

**Exercise 3.** A rooted tree consists of only one node. Is that node a leaf or an internal node? What are its depth and height?

**Answer:** That node is a leaf because it has no children; its depth is 0 and its height is 0.

**Exercise 4.** A binary tree has height 3. What is the maximum number of nodes in the tree if height is measured in edges?

**Answer:**

\[
2^{3+1}-1=15.
\]

**Exercise 5.** A tree has 12 nodes. How many edges does it have?

**Answer:** The tree has \(n-1=12-1=11\) edges.

**Exercise 6.** A binary search tree has height 8. In the worst case, a path from the root to a node can traverse at most how many edges?

**Answer:** At most 8 edges, which is the height of the tree.

When analyzing a tree, determine the root and measurement convention first. Then compute depth top-down, compute height bottom-up, and classify leaves versus internal nodes based on the number of children. These quantities provide the foundation for describing tree structure and evaluating the cost of algorithms operating on trees.
