# Representing Trees with Balanced Parentheses

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn to choose data structures based on invariants, required operations, and time and space costs. In the **Compact Representations** chapter, balanced parentheses provide a way to store the shape of an ordered tree using a short string: each node is recorded exactly twice, when entering the node and when leaving the node.

This representation is useful when the tree is relatively static, needs compact storage or transmission, and sibling order is defined. It also underpins many *succinct tree structures*.

## 1. Idea and Convention

Consider a **rooted, ordered tree**. Each node can have zero or more children; the order of children is part of the structure. We traverse the tree depth-first (DFS) in preorder:

1. Upon entering a node, emit an opening parenthesis `(`.
2. Traverse each child in turn from left to right.
3. After finishing all children, emit a closing parenthesis `)`.

Thus, a leaf node is encoded as `()`. A node with two leaf children is encoded as `(()())`: the first opening parenthesis starts the parent node, the two inner pairs represent the two children respectively, and the final closing parenthesis ends the parent node.

We can define the encoding of tree T recursively as follows. If the direct children of the root are T₁, T₂, ..., Tₖ in order, then:

\[
BP(T) = \texttt{(}\; BP(T_1)\; BP(T_2)\; \cdots\; BP(T_k)\; \texttt{)}
\]

BP stands for *balanced parentheses*. For a tree with n nodes, the sequence has exactly n opening parentheses and n closing parentheses, totaling 2n characters.

This convention encodes the **shape and order** of the tree. It does not by itself store node labels, values, or application payload. If such information is needed, we store it in a parallel array in preorder.

## 2. Balanced Parentheses Invariant

A parenthesis sequence is balanced when it satisfies both conditions simultaneously:

- In every prefix of the sequence, the number of opening parentheses is at least the number of closing parentheses.
- Over the entire sequence, the number of opening parentheses equals the number of closing parentheses.

For example, `((()())(()))` is balanced. Conversely, `())(` is invalid because the prefix `())` contains more closing than opening parentheses; `(()` is invalid because one opening parenthesis remains unclosed.

We can verify this invariant with an **excess** counter. Scan the sequence from left to right, adding 1 on `(` and subtracting 1 on `)`. The counter must never become negative at any position and must equal 0 at the end.

For a single tree with exactly one root, the sequence must also form **a single outermost balanced block**. For instance, `()()` is balanced but consists of two top-level blocks, so under this convention it represents a forest of two single-node trees rather than one tree with one root. The decoder below will reject the multi-root case.

### Why Does This Convention Always Produce a Balanced Sequence?

Each time we enter a node, we append an opening parenthesis. Only after traversing that node's entire subtree do we append the matching closing parenthesis. During traversal, an opened node cannot close before all its children finish. Therefore, opening parentheses are always sufficient to match the closing parentheses encountered so far. Upon finishing the root, every node has closed, so the two counts are equal.

Conversely, a balanced parenthesis sequence consisting of a single outermost block can be parsed uniquely by the rule: each `(` starts a new node, direct child blocks lie inside that node's pair, and `)` ends the node. Hence, the sequence uniquely determines the shape of an ordered tree.

## 3. Step-by-Step Example

Consider the following tree:

~~~text
          A
        /   \
       B     C
      / \     \
     D   E     F
~~~

Preorder traversal following the enter-node / leave-node rule:

| Event | Emitted Character | Sequence After Event |
|---|---:|---|
| Enter A | `(` | `(` |
| Enter B | `(` | `((` |
| Enter D | `(` | `(((` |
| Leave D | `)` | `((()` |
| Enter E | `(` | `((()(` |
| Leave E | `)` | `((()()` |
| Leave B | `)` | `((()())` |
| Enter C | `(` | `((()())(` |
| Enter F | `(` | `((()())((` |
| Leave F | `)` | `((()())(()` |
| Leave C | `)` | `((()())(())` |
| Leave A | `)` | `((()())(()))` |

The result is **`((()())(()))`**, containing 6 opening and 6 closing parentheses, corresponding to 6 nodes.

Each node is identified by the position of its opening parenthesis. The table below uses 1-based indexing:

| Node | Open Position | Matching Close Position | Parent Node |
|---|---:|---:|---|
| A | 1 | 12 | — |
| B | 2 | 7 | A |
| D | 3 | 4 | B |
| E | 5 | 6 | B |
| C | 8 | 11 | A |
| F | 9 | 10 | C |

Notice that the characters of a subtree always occupy a contiguous range between the opening and closing parentheses of the subtree's root. For example, B's subtree occupies positions 2 through 7; C's subtree occupies positions 8 through 11. This contiguity makes storing the tree in an array or string convenient.

## 4. Decoding with a Stack

We can reconstruct the tree using a single scan of the sequence and a stack:

- On `(`: create a new node. If the stack is non-empty, the top node is the parent of the new node, so append the new node to its children list. If the stack is empty, the new node is the root.
- Push the new node onto the stack.
- On `)`: there must be an open node on top of the stack; pop it because its subtree is complete.
- End of sequence: the stack must be empty and there must be exactly one root.

For example, when reading `((()())(()))`, we successively create A, B, D; close D; create E under B; close E and B; create C under A; create F under C; and close F, C, and A.

The Python code below illustrates both encoding and decoding. The `label` attribute is purely for application use; the parenthesis sequence does not contain those labels.

~~~python
class Node:
    def __init__(self, label=None):
        self.label = label
        self.children = []


def encode(root):
    if root is None:
        return ""

    result = []
    # True flag means a closing parenthesis needs to be emitted for the node.
    stack = [(root, False)]

    while stack:
        node, closing = stack.pop()

        if closing:
            result.append(")")
            continue

        result.append("(")
        stack.append((node, True))

        # Push in reverse order so children are processed left to right.
        for child in reversed(node.children):
            stack.append((child, False))

    return "".join(result)


def decode(sequence):
    if sequence == "":
        return None

    stack = []
    root = None

    for position, char in enumerate(sequence):
        if char == "(":
            node = Node()

            if stack:
                stack[-1].children.append(node)
            elif root is None:
                root = node
            else:
                raise ValueError(
                    f"Multiple roots at position {position}"
                )

            stack.append(node)

        elif char == ")":
            if not stack:
                raise ValueError(
                    f"Unmatched closing parenthesis at position {position}"
                )
            stack.pop()

        else:
            raise ValueError(
                f"Invalid character at position {position}"
            )

    if stack:
        raise ValueError("Unclosed nodes remain")

    return root
~~~

You can verify the example by building tree A–F and calling `encode(root)`. The result must be `((()())(()))`. After calling `decode` on that string, the resulting tree has the same node count, parent–child relationships, and child ordering. Labels A–F must be reattached from the preorder label array if the application needs to restore the original data.

This code treats the empty string as representing an empty tree. If the problem domain requires trees to always have a root, the application can reject empty strings in the input validation layer.

## 5. Reading Structural Information from the Sequence

A node's opening parenthesis position marks the start of the segment representing its subtree. Its matching closing parenthesis marks the end of the segment. Several important consequences follow:

**A subtree is a contiguous range.** If node v opens at position p and closes at q, the entire subtree of v lies in the range from p to q. We can slice this range to extract a subtree without chasing pointers.

**Preorder is the order of opening parentheses.** Scanning left to right, each opening parenthesis corresponds to the first visit to a node. Thus, a label array stored in preorder can be matched to nodes by the order in which opening parentheses appear.

**Postorder is the order of closing parentheses.** A node closes only after all its children have closed. This aligns with computations that process children before parents, such as computing subtree sizes or evaluating expressions.

**Depth is derived from excess.** Assign +1 to `(` and -1 to `)`. Let E(i) be the sum from the start up to position i; by convention E(0) = 0. If node v has its opening parenthesis at p, then the depth of v (with root at depth 0) equals E(p - 1), i.e., the number of unclosed opening parentheses before entering v.

**The first child can be recognized immediately.** If the character immediately after v's opening parenthesis is `(`, that is its first child. If that character is `)`, v is a leaf.

**The next sibling lies right after the current subtree range.** Find v's matching closing parenthesis q. If the character immediately after q is `(`, that new block is v's next sibling. If the next character is `)`, v's parent is closing and v has no next sibling.

These rules allow reading the tree without storing separate pointers for each parent–child relationship. However, finding a matching closing parenthesis or parent node in a raw string may require scanning many characters.

## 6. Time and Space Complexity

Let n be the number of nodes and h be the tree height.

| Task | Time on Raw Sequence | Auxiliary Space |
|---|---|---|
| Encode tree via DFS | O(n) | O(h) for stack |
| Decode sequence into tree | O(n) | O(h) for stack, besides memory for n nodes |
| Verify balanced parentheses | O(n) | O(1) |
| Find matching close by scanning | O(n) worst case | O(1) |
| Find parent node by scanning | O(n) worst case | O(1) |
| Extract subtree given both endpoints | O(1) to identify range; O(k) if copying k chars | O(k) if copying |

The encoding has exactly 2n characters. If stored as a standard ASCII string, each parenthesis typically occupies one byte, so the string takes about 2n bytes. If the two parenthesis types are encoded as two bit values, such as `1` for open and `0` for close, the structural part requires only **2n bits** (approximately n/4 bytes), excluding the label array and auxiliary structures.

This is why balanced parentheses are considered a compact representation. The number of ordered tree shapes with n nodes is the n-th Catalan number:

\[
C_n = \frac{1}{n+1}\binom{2n}{n}
\]

The minimum information needed to distinguish those shapes is approximately:

\[
\log_2 C_n = 2n - \frac{3}{2}\log_2 n + O(1)
\]

Hence, the 2n bits of a parenthesis sequence lie close to the information-theoretic lower bound for representing the shape of an ordered tree. Label arrays, node values, and query-acceleration indices still require additional memory.

### Accelerating Operations with Indices

With only the raw parenthesis sequence, finding a matching pair or enclosing node may require scanning a long range. Succinct tree structures typically add indices based on `rank`, `select`, and excess:

- `rank` counts bits or parentheses of a given type in a prefix.
- `select` finds the position of the k-th occurrence of a parenthesis type.
- Excess queries and range minimum/maximum queries help find matching parentheses or enclosing nodes faster.

With properly designed auxiliary structures, many basic navigation operations such as finding a matching parenthesis, parent, or child can achieve O(1) time in the word-RAM model, with auxiliary index space sublinear in the data size. This is a property of specialized index designs; a plain character string does not automatically provide these time guarantees.

In real implementations, measure both query time and index memory. A 2n-bit representation that scans the whole sequence for every query can be slower than an adjacency list or parent array in query-heavy applications.

## 7. When Should It Be Used?

Balanced parentheses fit well when:

- The shape of a rooted, ordered tree needs to be stored or transmitted with low memory overhead.
- The tree changes infrequently after construction.
- Subtrees need to be extracted as contiguous slices or traversed in a fixed order.
- A parallel array can hold node labels and data.
- The system needs a simple serialization format verifiable via parenthesis invariants.

Example applications include ordered abstract syntax trees (ASTs), document or DOM trees, category hierarchies, expression trees, and static tree data structures needing compact storage. For syntax trees, child order is semantically significant, and this representation preserves that order.

## 8. Limitations and Common Pitfalls

**Does not store labels or payloads.** Two trees with the same shape but different node values produce the same parenthesis string. Store node data in a separate array and agree on a pairing order, typically preorder.

**Child order is part of the data.** Swapping two subtrees alters the string. If the problem treats children as unordered, define a canonical ordering before encoding or accept that the representation stores a specific order.

**Does not directly represent general graphs.** Parentheses describe a tree: every node (except the root) has exactly one parent and there are no cycles. Graphs with cycles or nodes shared by multiple parents require a different structure. Flattening into a tree by duplicating shared nodes loses the fact that copies refer to the same object.

**Binary trees may need extra conventions.** In a general ordered tree, a node with one child simply has one child. In a binary tree, however, a single child can be a left child or a right child. Basic balanced parentheses do not distinguish those two cases without null-slot markers or a dedicated encoding convention.

**In-the-middle updates can be costly.** Inserting or deleting a subtree alters a slice of the sequence; in a contiguous array, trailing characters must shift. Acceleration indices may also need updating. Thus, pointer-based structures or adjacency lists are usually more convenient when the tree changes frequently.

**Balanced does not automatically mean a single tree.** `()()` satisfies total count and prefix conditions but has two top-level blocks. If the application requires a single tree, check that there is only one root. Likewise, reject characters other than the two parentheses unless the format specifies them.

## 9. Comparison with Other Tree Representations

| Criterion | Balanced Parentheses | Adjacency List | Parent Array |
|---|---|---|---|
| Structural memory | 2n bits before indices | O(n) references or edge indices | O(n) parent indices |
| Preserves child order | Yes | Yes if child lists are ordered | Not sufficient alone if only storing parent |
| Find parent | Needs navigation op or index | Often needs extra storage/lookup | O(1) |
| List direct children | May need scan or index | Convenient | Requires scanning whole array without child index |
| Subtree as contiguous slice | Yes | Not necessarily | Not necessarily |
| Frequent updates | Harder with static sequence | Usually convenient | Can be convenient depending on operation |
| Best suited for | Compact storage, static trees, indexed queries | Trees needing traversal and updates | Problems frequently asking for a node's parent |

No single representation is best for every problem. If the primary goal is saving memory on a static tree shape while keeping fast navigation, balanced parentheses with indices are worth considering. If the goal is frequent node insertion/deletion or direct manipulation of child lists, adjacency lists are usually simpler. If the main query is "who is this node's parent?", a parent array may be easiest to implement.

## 10. Process for Testing an Implementation

When implementing, verify in the following order:

1. **Input validation:** accept only `(` and `)`; excess counter stays non-negative and ends at 0.
2. **Node count check:** opening parenthesis count must equal expected node count; each node has one matching pair.
3. **Root check:** if the format requires a single tree, the sequence must not have multiple outermost blocks.
4. **Round-trip test:** encode the tree, decode the sequence, then encode again; the resulting string must match the original string.
5. **Order check:** test trees with multiple siblings and multiple levels to ensure child order is not reversed when using a stack.
6. **Edge cases:** empty tree (if supported), single-root tree, path-shaped tree, nodes with many direct children, and invalid strings like `)(`, `(()`, or `()()` when only one root is allowed.

Round-trip testing confirms consistency between encoder and decoder. It does not replace separately validating the input tree's invariants, such as each node having one parent and no cycles.

## Conclusion

Balanced parentheses turn each node of an ordered tree into a pair of parentheses enclosing all of its subtrees. Via DFS traversal, the sequence has length 2n and preserves tree shape and order. A stack enables O(n) encoding, decoding, and validation; `rank`, `select`, and excess indices can accelerate navigation queries. In exchange, labels must be stored separately, the basic representation does not cover general graphs, and dynamic updates can be expensive. The right choice depends on whether the problem prioritizes memory, query speed, or tree mutation frequency.
