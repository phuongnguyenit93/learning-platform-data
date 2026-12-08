# Tree Serialization, Deserialization, and Encoding Null Child Nodes

A program reading a tree from a database, sending a tree over a network, or saving state to reload after restart must convert an in-memory linked structure into a storable and transmittable stream of data. That conversion is called **serialization**. The reverse process, reconstructing the exact tree from the stored representation, is called **deserialization**.

Recording only node values in traversal order is usually **not enough** to recover the tree's shape. If empty child positions are omitted, you can lose whether a node is a left child or a right child, or lose the boundaries between subtrees. A common way to preserve shape is to **encode empty child positions explicitly** using a dedicated token.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundational knowledge across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/memory complexity for choosing the right structure. Here we focus on **binary trees**, designing uniquely recoverable formats, and validating serialized data.

After this lesson, you will be able to:

- Distinguish serialization from a traversal meant only to print or inspect data.
- Explain why **null child nodes** must be encoded to preserve tree shape.
- Build a **null-marked preorder** format and deserialize it with a single read pointer.
- Serialize and deserialize in **level-order (BFS)** using a queue.
- Prove that an `n`-node binary tree has exactly `n+1` null child slots and its full preorder encoding has `2n+1` tokens.
- Handle duplicate node values, delimiters, malformed input, and trailing tokens.
- Analyze time/memory costs, recursion limits, and differences between trees and graphs with cycles or shared nodes.

## 1. Serialization Stores Both Values and Structure

A binary tree comprises:

- A value at each node.
- A link to the left subtree.
- A link to the right subtree.
- Any node may lack one or both subtrees.

Example:

```text
          A
         / \
        B   C
         \ /
          D E
```

This tree has 5 nodes. Node `B` **has no left child but has right child `D`**; node `C` **has left child `E` but no right child**. Storing only preorder values yields:

```text
A, B, D, C, E
```

That sequence cannot distinguish the tree above from a differently shaped tree that happens to share the preorder `A,B,D,C,E`. Positions of missing links were discarded.

### 1.1. Two Required Transformations

Let `T` be a tree and `S` be a token sequence:

- **Serialize:** `encode(T) = S`.
- **Deserialize:** `decode(S) = T'`.

A valid codec must satisfy the round-trip property:

`decode(encode(T))` must equal `T` in both **structure and values**.

That means corresponding roots have equal values, left children match left children, right children match right children, and null slots match null slots. Memory addresses of newly created nodes do not need to match old ones.

For any valid canonical sequence `S`, we also want:

`encode(decode(S)) = S`.

### 1.2. Serialization Differs from Traversal

Traversal defines only **node visit order**: preorder, inorder, postorder, or level-order. Serialization must also specify:

1. How values are represented.
2. How null nodes are represented.
3. How tokens are delimited or framed.
4. How the end of a tree is determined.
5. How input validity and completeness are verified.

Hence a bare preorder value sequence is not automatically a recoverable serialization format.

## 2. Why Encode Empty Child Nodes?

Consider two trees:

```text
Tree A:             Tree B:

    1                   1
   /                     \
  2                       2
```

Both have value-only preorder `[1,2]`. Yet one places node `2` on the **left**, and the other on the **right**. Without markers showing empty child positions, the decoder cannot know which tree was originally encoded.

Add the symbol `#` to represent an empty subtree:

```text
Tree A:  1, 2, #, #, #
Tree B:  1, #, 2, #, #
```

The two sequences differ, allowing exact recovery of shape.

### 2.1. Defining the Null-Marked Preorder Codec

We use **preorder**:

1. Emit the current node.
2. Emit the left subtree.
3. Emit the right subtree.

Rules:

```text
serialize(null) = #

serialize(node) =
    node.value,
    serialize(node.left),
    serialize(node.right)
```

The symbol `#` is a distinct structural token, not a node value. Recursive grammar:

`Tree := # | Value Tree Tree`.

Read the grammar as:

- An empty tree is represented by a single token `#`.
- A non-empty tree is represented by the root's value token, followed by **one complete left subtree**, followed by **one complete right subtree**.

### 2.2. Full Preorder Example

For the tree:

```text
          A
         / \
        B   C
         \ /
          D E
```

We serialize:

```text
Root A
  -> A
  -> left subtree B
       -> B
       -> empty left subtree: #
       -> right subtree D
            -> D, #, #
  -> right subtree C
       -> C
       -> left subtree E
            -> E, #, #
       -> empty right subtree: #

Result:
A, B, #, D, #, #, C, E, #, #, #
```

The `#` tokens carry no business payload; they carry **structural information**. Dropping even one such token can cause the decoder to attach a node to the wrong side or misread subtree boundaries.

## 3. How Many Null Nodes Are in a Binary Tree?

A useful check for format validation: a binary tree with `n` real nodes has exactly **`n+1` null child positions**, counting the empty root of an empty tree.

### 3.1. Proof by Counting Links

Every binary node has exactly two **child slots**: left and right. Across `n` nodes, there are `2n` total child slots.

A non-empty tree has `n-1` edges connecting parents to children. Each edge occupies exactly one child slot. The remaining slots are empty links:

`null slot count = 2n - (n-1) = n+1`.

For an empty tree `n=0`, the root itself is represented by one `#` token; the formula also gives `n+1=1`.

### 3.2. Full Preorder Token Count

Each real node produces one value token; each null slot produces one null token. Therefore:

`token count = n + (n+1) = 2n+1`.

Examples:

| Real nodes `n` | Value tokens | Null tokens | Total tokens |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 1 | 1 |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 3 | 5 |
| 3 | 3 | 4 | 7 |
| 5 | 5 | 6 | 11 |
| 7 | 7 | 8 | 15 |

This is a **count check**, not sufficient by itself to prove an arbitrary sequence is valid preorder. A sequence with `2n+1` tokens in the wrong order still fails the grammar.

### 3.3. Generalization to Trees with up to `b` Children

If each node explicitly encodes `b` fixed child slots (writing null for empty slots), then with `n` real nodes:

`null slots = b*n - (n-1) = (b-1)n+1`.

Total tokens are `n+(b-1)n+1 = b*n+1`. The `2n+1` result above is the `b=2` case. For general trees with variable child counts, formats typically encode delimiters or explicit child counts per node.

## 4. Deserializing Preorder with a Read Pointer

The decoder maintains an index `i` pointing to the next unread token.

Recursive rule:

```text
BUILD():
    token = tokens[i]
    i = i + 1

    if token is #:
        return null

    node = new Node(token)
    node.left  = BUILD()
    node.right = BUILD()
    return node
```

Because each node's token precedes both of its subtrees, the decoder reconstructs the tree **without knowing node count or height beforehand**.

### 4.1. Tracing the Read Pointer

Sequence:

```text
A, B, #, D, #, #, C, E, #, #, #
```

Initial steps:

| Token read | Action | State / result |
| --- | --- | --- |
| `A` | Create root A | Proceed to read A's left subtree |
| `B` | Create node B, attach as A's left | Proceed to read B's left subtree |
| `#` | B's left subtree is empty | Return to read B's right subtree |
| `D` | Create node D, attach as B's right | Read D's two children |
| `#` | D's left child is empty | Read D's right child |
| `#` | D's right child is empty | Subtree B complete |
| `C` | Return and create A's right child | Read C's subtree |

Next the decoder creates `E` as `C`'s left child, reads two nulls for `E`, and one null for `C`'s right child. When the last token is consumed, the entire tree is complete.

### 4.2. Python Implementation

In this example, node values are integers and `None` is reserved as the null token. Thus a node may not hold `None`; if real data allows `None`, use **typed** tokens rather than colliding with a data value.

```python
from dataclasses import dataclass


@dataclass
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def serialize_preorder(root: Node | None) -> list[int | None]:
    tokens: list[int | None] = []

    def visit(node: Node | None) -> None:
        if node is None:
            tokens.append(None)
            return
        tokens.append(node.value)
        visit(node.left)
        visit(node.right)

    visit(root)
    return tokens


def deserialize_preorder(tokens: list[int | None]) -> Node | None:
    index = 0

    def build() -> Node | None:
        nonlocal index
        if index >= len(tokens):
            raise ValueError("Preorder sequence is truncated")

        token = tokens[index]
        index += 1
        if token is None:
            return None
        if type(token) is not int:
            raise ValueError("Value token must be an integer")

        node = Node(token)
        node.left = build()
        node.right = build()
        return node

    root = build()
    if index != len(tokens):
        raise ValueError("Preorder sequence has trailing tokens")
    return root


tree = Node(
    1,
    Node(2, None, Node(4)),
    Node(3, Node(5), None),
)

encoded = serialize_preorder(tree)
assert encoded == [1, 2, None, 4, None, None,
                   3, 5, None, None, None]

restored = deserialize_preorder(encoded)
assert serialize_preorder(restored) == encoded
assert deserialize_preorder([None]) is None
```

### 4.3. Why Check for Trailing Tokens?

Example:

```python
deserialize_preorder([1, None, None, 99])
```

The first three tokens already describe a complete single-node tree `1`. Token `99` does not belong to that tree. If the decoder silently ignores trailing tokens, malformed input is accepted as valid; hence **every token must be consumed exactly once**.

Conversely, `[1,None]` lacks the token for the root's right child. The decoder must raise an error instead of guessing missing positions unless the format explicitly defines defaults.

## 5. Proving Null-Marked Preorder Recovers Uniquely

The grammar:

`Tree := # | Value Tree Tree`

is uniquely parsable from left to right without parentheses.

### 5.1. Base Case

If the first token is `#`, the current tree is empty. It cannot be a rooted tree because a non-empty tree must start with a value token.

### 5.2. Non-Empty Node Case

If the first token is a value `v`, it must be the root's value. By the preorder definition:

1. The immediately following tokens describe **exactly one left subtree**.
2. Immediately after the left subtree completes, the subsequent tokens describe **exactly one right subtree**.

By induction, each subtree parses uniquely. Therefore the full sequence uniquely determines the tree rooted at `v`.

### 5.3. Decoder Invariant

Throughout `BUILD`:

- `index` always points to the first unconsumed token.
- Each call to `BUILD` consumes exactly one complete tree according to the grammar.
- On a null token, the call immediately returns an empty tree.
- On a value token, the call returns only after both subtrees have been constructed.

When the outermost call finishes, `index == len(tokens)` means the sequence described exactly one complete tree. If `index < len(tokens)`, trailing tokens exist; if the end of input is reached early, the sequence is truncated.

**Core insight:** null markers are not decorative. They provide exact subtree boundary information and preserve left/right orientation.

## 6. Level-Order (BFS) Serialization and Deserialization

Preorder is natural for recursive decoders. An alternative format emits the tree in **level-order**, top to bottom and left to right, recording empty child positions as well.

On the sample tree:

```text
          1
         / \
        2   3
         \ /
          4 5
```

Full BFS sequence:

```text
1, 2, 3, #, 4, 5, #, #, #, #, #
```

### 6.1. BFS Serializer

Use a queue holding both real nodes and null entries:

1. Enqueue `root`.
2. Dequeue the front element.
3. If null, emit a null token and **do not enqueue children**.
4. If a real node, emit its value and enqueue both `left` and `right`, even if null.
5. Stop when the queue is empty.

```python
from collections import deque


def serialize_level_order(root: Node | None) -> list[int | None]:
    tokens: list[int | None] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        if node is None:
            tokens.append(None)
            continue

        tokens.append(node.value)
        queue.append(node.left)
        queue.append(node.right)

    return tokens


assert serialize_level_order(tree) == [
    1, 2, 3, None, 4, 5, None, None, None, None, None
]
assert serialize_level_order(None) == [None]
```

Never enqueue children for a null element. Doing so would cause every null to spawn two more nulls and the queue would never terminate.

### 6.2. BFS Deserializer

When the first token is a root value, use a queue of real parent nodes awaiting children:

1. Create the root and enqueue it.
2. Dequeue a parent node.
3. Read the next two tokens for `left` and `right`.
4. A null token leaves that link empty; a value token allocates a node, attaches it to the parent, and enqueues the new node.
5. Stop when no parent nodes remain waiting; all tokens must now be consumed.

```python
def deserialize_level_order(tokens: list[int | None]) -> Node | None:
    if not tokens:
        raise ValueError("Level-order sequence is empty")

    if tokens[0] is None:
        if len(tokens) != 1:
            raise ValueError("Empty tree cannot have trailing tokens")
        return None

    if type(tokens[0]) is not int:
        raise ValueError("Root token must be an integer")

    root = Node(tokens[0])
    queue = deque([root])
    index = 1

    while queue:
        parent = queue.popleft()
        if index + 1 >= len(tokens):
            raise ValueError("Missing tokens for two child slots")

        left_token = tokens[index]
        right_token = tokens[index + 1]
        index += 2

        if left_token is not None:
            if type(left_token) is not int:
                raise ValueError("Invalid left child token")
            parent.left = Node(left_token)
            queue.append(parent.left)

        if right_token is not None:
            if type(right_token) is not int:
                raise ValueError("Invalid right child token")
            parent.right = Node(right_token)
            queue.append(parent.right)

    if index != len(tokens):
        raise ValueError("Level-order sequence has trailing tokens")
    return root


level_tokens = serialize_level_order(tree)
level_restored = deserialize_level_order(level_tokens)
assert serialize_level_order(level_restored) == level_tokens
assert deserialize_level_order([None]) is None
```

### 6.3. Do Not Mix the Two Formats

For the same tree, preorder and BFS emit different sequences. A preorder decoder expects **root–left–right**; a BFS decoder expects **level-by-level**. Using the wrong decoder will either fail or build a wrong tree.

In persistent storage, include format metadata, such as:

```text
codec = "binary-tree/preorder-null/v1"
tokens = [...]
```

or:

```text
codec = "binary-tree/level-order-null/v1"
tokens = [...]
```

Metadata tells the reader which decoder to invoke and allows future format evolution without guessing from payload contents.

## 7. Duplicate Values, Delimiters, and Typed Tokens

### 7.1. Duplicate Values Cause No Ambiguity with Null Markers

Consider:

```text
Tree A:         Tree B:
    7               7
   /                 \
  7                   7
```

With value-only preorder, both are `[7,7]`. With null markers:

```text
Tree A: 7, 7, #, #, #
Tree B: 7, #, 7, #, #
```

Thus the codec does not require node values to **be unique**. Token structure fixes the positions, while values are simply node payloads.

### 7.2. Never Use a Null Marker That Can Collide with Data

If node values are strings, `#` might also be a valid data value. If tokens are comma-separated, a value like `"New,York"` breaks naive splitting.

Three common solutions:

1. **Escaping:** define how special characters in values are escaped.
2. **Length-prefixing:** write byte/character length before the payload, then read exactly that length.
3. **Tagged tokens:** give every token a type field distinguishing nodes from nulls.

Tagged-token example:

```json
[
  {"type": "node", "value": null},
  {"type": "null"},
  {"type": "null"}
]
```

The first token is a **node whose payload is JSON null**; the next two tokens are **empty child slots**. There is no ambiguity because `type` determines token meaning.

### 7.3. Nested JSON Representation for a Binary Tree

You can also represent the tree recursively:

```json
{
  "type": "node",
  "value": "A",
  "left": {
    "type": "node",
    "value": "B",
    "left": {"type": "null"},
    "right": {"type": "node", "value": "D",
              "left": {"type": "null"},
              "right": {"type": "null"}}
  },
  "right": {
    "type": "node",
    "value": "C",
    "left": {"type": "node", "value": "E",
             "left": {"type": "null"},
             "right": {"type": "null"}},
    "right": {"type": "null"}
  }
}
```

This form is human-readable, though repeated field names add size overhead. Flat preorder tokens are more compact on the wire; nested JSON is convenient for field-level structural access. Choose according to protocol and needs, as long as the decoder clearly separates nodes from nulls.

### 7.4. Encode Strings by Byte Length or Character Length?

When length-prefixing Unicode strings, agree on whether length counts:

- Number of UTF-8 encoded bytes.
- Number of Unicode code points.
- Or code units used by a specific language.

When reading from a byte stream, **byte length** makes exact framing straightforward. Never write a character count and then read that many bytes if UTF-8 contains multi-byte characters.

## 8. Delimited Preorder Format: Rules and Example

A simple text format might look like:

```text
1,2,#,4,#,#,3,5,#,#,#
```

To make this format safe, the contract must specify:

- Commas act solely as token delimiters.
- `#` is the null marker and **cannot be an integer value**.
- Every value token must parse as a valid integer.
- Tokens cannot be empty, unless whitespace trimming rules are specified explicitly.
- Input must represent exactly one tree, with no missing or trailing tokens.

If values are arbitrary strings, do not use this format without escaping or length-prefixing.

### 8.1. Simple Integer Text Encoder and Parser

```python
def encode_text(tokens: list[int | None]) -> str:
    return ",".join("#" if x is None else str(x) for x in tokens)


def decode_text(data: str) -> list[int | None]:
    if data == "":
        raise ValueError("Token string cannot be empty")

    result: list[int | None] = []
    for raw in data.split(","):
        token = raw.strip()
        if token == "#":
            result.append(None)
        elif token:
            try:
                result.append(int(token))
            except ValueError as exc:
                raise ValueError("Invalid integer token") from exc
        else:
            raise ValueError("Empty token")
    return result


text_data = encode_text(serialize_preorder(tree))
assert text_data == "1,2,#,4,#,#,3,5,#,#,#"
assert serialize_preorder(
    deserialize_preorder(decode_text(text_data))
) == serialize_preorder(tree)
```

This parser fits **integer values** and simple delimiter rules. If strings containing commas or `#` are needed, change the format rather than patching the parser with ad-hoc string replacements.

## 9. Malformed Input and How the Decoder Should React

A reliable decoder distinguishes **valid empty tree**, **incomplete tree**, **wrong token type**, and **trailing tokens**.

### 9.1. Basic Error Cases

| Input tokens (preorder) | Issue | Expected reaction |
| --- | --- | --- |
| `[]` | No tokens describing a tree | Reject empty/invalid input per contract |
| `[None]` | One empty tree | Return `None` |
| `[1,None]` | Missing token for right child of 1 | Reject truncated sequence |
| `[None,1]` | Empty tree followed by extra token | Reject trailing token |
| `[1,None,None,2]` | Root tree finished before token 2 | Reject trailing token |
| `[1,"x",None]` | Value token is not an integer | Reject wrong token type |

For BFS, also validate:

- A null root token must appear alone.
- Every queued parent node must receive two child tokens.
- When no parent nodes remain yet tokens remain unread, reject trailing data.

### 9.2. Size and Depth Limits

A serialized stream from disk or network may be huge. Decoders should consider:

- Maximum token/node count limits.
- Maximum value length and total message size.
- Maximum tree depth, or using an iterative decoder instead of recursion.
- Type checking, integer overflow, and required fields.
- Failing explicitly rather than returning a partially constructed tree as valid.

These are parser reliability guards. They do not alter codec semantics; they prevent malformed or oversized inputs from exhausting resources.

### 9.3. Limits of Recursive Decoders

A recursive preorder decoder uses one call per real node and per null slot. Maximum call depth scales with tree height `h`. For a degenerate tree `h=n-1`, the call stack reaches `O(n)` and can exceed recursion limits in some environments.

If inputs may form very deep trees, use an **iterative** parser with an explicit stack or a BFS format with a queue. Choose auxiliary structures based on expected data shape, not only node count.

## 10. Iterative Version: Non-Recursive Preorder Deserialization

One iterative preorder decoder manages **pending child slots**. After creating the root, a stack holds each parent node and which child slot comes next:

- State 0: awaiting left child.
- State 1: awaiting right child.
- Once the right child is assigned, the parent is finished and popped.
- If the new child is a real node, push it onto the stack to build its subtree first.

```python
def deserialize_preorder_iterative(
    tokens: list[int | None],
) -> Node | None:
    if not tokens:
        raise ValueError("Preorder sequence is empty")

    if tokens[0] is None:
        if len(tokens) != 1:
            raise ValueError("Trailing tokens after empty tree")
        return None
    if type(tokens[0]) is not int:
        raise ValueError("Invalid root token")

    root = Node(tokens[0])
    # Each frame is (parent node, 0: awaiting left / 1: awaiting right).
    stack: list[tuple[Node, int]] = [(root, 0)]

    for token in tokens[1:]:
        if not stack:
            raise ValueError("Preorder sequence has trailing tokens")

        parent, side = stack[-1]
        if token is not None and type(token) is not int:
            raise ValueError("Value token must be an integer")
        child = None if token is None else Node(token)

        if side == 0:
            parent.left = child
            stack[-1] = (parent, 1)
        else:
            parent.right = child
            stack.pop()

        if child is not None:
            stack.append((child, 0))

    if stack:
        raise ValueError("Preorder sequence is missing child tokens")
    return root


iterative_tree = deserialize_preorder_iterative(encoded)
assert serialize_preorder(iterative_tree) == encoded
```

Each frame stores a parent node and its pending child slot. The algorithm uses `O(h)` frames along the active build path (`O(n)` worst case) and processes every token once.

## 11. C++: Representing Null Tokens with `std::optional`

In C++, `std::optional<int>` cleanly distinguishes an integer payload from an empty slot:

- `std::nullopt`: empty child node.
- `std::optional<int>{value}`: real node carrying an integer.

There is no need to reserve a sentinel integer like `-1` for null, since `-1` remains a valid data value.

```cpp
#include <cassert>
#include <cstddef>
#include <memory>
#include <optional>
#include <stdexcept>
#include <vector>

struct Node {
    int value;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int v) : value(v) {}
};

using Token = std::optional<int>;

void serialize_preorder(const Node* node, std::vector<Token>& out) {
    if (node == nullptr) {
        out.push_back(std::nullopt);
        return;
    }

    out.push_back(node->value);
    serialize_preorder(node->left.get(), out);
    serialize_preorder(node->right.get(), out);
}

std::unique_ptr<Node> build_preorder(
    const std::vector<Token>& tokens,
    std::size_t& index
) {
    if (index >= tokens.size()) {
        throw std::invalid_argument("Preorder is truncated");
    }

    const Token token = tokens[index++];
    if (!token.has_value()) {
        return nullptr;
    }

    auto node = std::make_unique<Node>(*token);
    node->left = build_preorder(tokens, index);
    node->right = build_preorder(tokens, index);
    return node;
}

std::unique_ptr<Node> deserialize_preorder(
    const std::vector<Token>& tokens
) {
    std::size_t index = 0;
    auto root = build_preorder(tokens, index);
    if (index != tokens.size()) {
        throw std::invalid_argument("Preorder has trailing tokens");
    }
    return root;
}

int main() {
    auto root = std::make_unique<Node>(1);
    root->left = std::make_unique<Node>(2);
    root->left->right = std::make_unique<Node>(4);
    root->right = std::make_unique<Node>(3);
    root->right->left = std::make_unique<Node>(5);

    std::vector<Token> tokens;
    serialize_preorder(root.get(), tokens);
    assert(tokens.size() == 11); // 2*n + 1 with n = 5.

    auto restored = deserialize_preorder(tokens);
    std::vector<Token> round_trip;
    serialize_preorder(restored.get(), round_trip);
    assert(round_trip == tokens);

    auto empty = deserialize_preorder({std::nullopt});
    assert(empty == nullptr);
}
```

### 11.1. Node Ownership After Deserialization

The example uses `std::unique_ptr`: each node has a single owner, and destroying the root frees subtrees recursively. That fits the **non-shared tree** model.

If raw pointers are used, define ownership clearly to prevent double frees or leaks. If multiple branches point to the same node, it is no longer an exclusive-ownership tree; use a shared model such as `std::shared_ptr` or an ID-based graph format.

### 11.2. Recursion Depth in C++

Both `serialize_preorder` and `build_preorder` recurse proportional to tree height. Degenerate trees push call stack depth linearly in `n`. For very deep trees, switch to iterative algorithms and also consider teardown: a deep `unique_ptr` chain destructs recursively too.

## 12. Comparing Preorder-Null and BFS-Null

| Criterion | Preorder + null | Level-order/BFS + null |
| --- | --- | --- |
| Emission order | Root, left, right | Level by level, left to right |
| Natural builder | Recursive by subtree | Queue of parent nodes |
| Deserialization | One read index and two child calls | Queue, reading two child tokens per parent |
| Token count (full nulls) | `2n+1` | `2n+1` |
| Encoding auxiliary memory | `O(h)` recursive, or explicit stack | `O(w)` queue, where `w` is level width |
| Decoding auxiliary memory | `O(h)` recursion stack | `O(w)` queue |
| Common mistake | Must finish left subtree before right | Must read two child tokens for every parent |

Neither codec is universally best:

- Preorder is concise, easy to prove unique, and fits recursive tree serialization.
- BFS visually reflects level-by-level layout and pairs naturally with heap / complete-tree representations.
- Both must emit nulls to represent general tree shapes in a single stream.

### 12.1. Can Trailing Nulls Be Stripped?

Some level-order formats omit trailing null tokens to save space:

```text
Full:             1, 2, 3, #, 4, 5, #, #, #, #, #
Trailing omitted: 1, 2, 3, #, 4, 5
```

This **can** still be decoded if the format explicitly specifies:

- Missing tokens after the end of the sequence are interpreted as null.
- Level-order and two-children-per-node reading rules are fixed.
- Truncated input cannot be interpreted differently.

However, when sharing a format for storage or network transport, **never arbitrarily drop trailing nulls** if the decoder expects the full encoding. A truncated stream could look identical to a trimmed encoding. Define a separate codec version with explicit metadata or length/integrity checks.

## 13. Trees vs. Graphs: Limits of Null-Marker Codecs

The preorder-null codec above assumes the input is a **true binary tree**:

- No cycles.
- Every non-root node has exactly one parent.
- No child node is shared between two branches.

### 13.1. If There Is a Cycle

Example:

```text
A.left = B
B.right = A
```

This is a cyclic graph, not a tree. Recursive serialization loops infinitely or overflows the stack unless checked.

### 13.2. If Two Branches Share the Same Node

Example:

```text
      A
     / \
    B   C
     \ /
      D
```

If `B.right` and `C.left` point to the **same object `D`**, the structure shares a node. A tree serializer writes `D` twice, and the decoder creates **two independent `D` nodes**. Values and branch shapes look alike, yet **object identity/sharing is lost**.

To preserve graph structure or shared references, the format needs **node IDs and references**:

```json
{
  "nodes": [
    {"id": "A", "value": "A", "left": "B", "right": "C"},
    {"id": "B", "value": "B", "left": null, "right": "D"},
    {"id": "C", "value": "C", "left": "D", "right": null},
    {"id": "D", "value": "D", "left": null, "right": null}
  ],
  "root": "A"
}
```

The decoder then builds an `id → object` map, creates nodes, and wires references, while also checking for duplicate IDs, dangling references, and disallowed cycles. That is **graph serialization**, a broader problem than tree serialization.

## 14. Round-Trip Testing and Codec Properties

A key test property:

`decode(encode(T))` must equal `T` in structure and values.

For any valid canonical sequence `S`:

`encode(decode(S)) = S`.

### 14.1. Boundary Trees to Test

| Structure | Full preorder | Token count |
| --- | --- | ---: |
| Empty tree | `[#]` | 1 |
| Single node | `[A,#,#]` | 3 |
| Left child only | `[A,B,#,#,#]` | 5 |
| Right child only | `[A,#,B,#,#]` | 5 |
| Two leaf children | `[A,B,#,#,C,#,#]` | 7 |
| Multi-node chain | Values alternating with nulls on missing side | `2n+1` |
| Duplicate values | Value tokens may repeat | `2n+1` |

The **left child only** and **right child only** cases are especially important: they have the same node count and token count yet different token sequences. If a serializer forgets a null slot, a decoder can turn one tree into the other.

### 14.2. Structural Testing via the Canonical Serializer

Rather than comparing value-only preorders, use the null-marked codec itself to test round-trips:

```python
def assert_round_trip(root: Node | None) -> None:
    tokens = serialize_preorder(root)
    restored = deserialize_preorder(tokens)
    assert serialize_preorder(restored) == tokens


assert_round_trip(None)
assert_round_trip(Node(1))
assert_round_trip(Node(1, Node(2), None))
assert_round_trip(Node(1, None, Node(2)))
assert_round_trip(Node(7, Node(7), Node(7)))
assert_round_trip(tree)
```

Because the serializer records explicit nulls for both sides, comparing tokens verifies **shape** as well as values.

### 14.3. Count Invariants

For every `n`-node binary tree:

- `n` value tokens.
- `n+1` null tokens.
- `2n+1` tokens in total.
- After deserializing, real node count remains `n`.
- Leaf count of the reconstructed tree equals leaf count of the original tree.

If token counts diverge, the codec is missing nulls, emitting extra nulls, or mixing conventions.

## 15. Time and Memory Complexity

With `n` real nodes:

### 15.1. Time

Null-marked preorder writes each real node once and each null slot once. Total tokens are `2n+1`, so serialization time is **Theta(n)**; empty trees finish in `O(1)`.

The decoder reads each token once and allocates each real node once, so deserialization time is **Theta(n)**.

BFS has the same time bound: each real node leaves the queue once and produces two child tokens; each null token is processed once.

### 15.2. Memory for Token Stream and Reconstructed Tree

- Full token stream has `2n+1` elements ⇒ `O(n)` memory.
- Reconstructed tree has `n` nodes ⇒ `O(n)` memory.
- Recursive preorder uses `O(h+1)` call stack.
- BFS uses an `O(w)` queue, where `w` is maximum level width.
- Holding both the token stream and the rebuilt tree simultaneously takes `O(n)` total beyond auxiliary structures.

For balanced/perfect trees, `h=O(log n)` while bottom-level width can be `Theta(n)`. For linear chains, `h=Theta(n)` while `w=1`. Thus preorder and BFS exhibit different auxiliary space profiles depending on tree shape.

### 15.3. Byte Size Is Not Necessarily `O(n)` Bytes

If payloads vary in length, total byte size also depends on encoded value sizes. An `n`-node tree storing huge strings per node produces a much larger payload than `2n+1` simple tokens.

When estimating memory or bandwidth, separate:

- Token count.
- Bytes for markers/delimiters/tags.
- Bytes for payloads.
- Version metadata and lengths.

## 16. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Saving only preorder values | Loses left/right orientation and shape | Emit null for every empty child slot |
| Using a null marker that collides with data | Cannot separate payload from structure | Use tagged tokens, escaping, or length-prefixing |
| Passing BFS tokens to a preorder decoder | Misreads subtree order | Attach codec name/version metadata |
| Forgetting empty right child after reading left | Parser shifts out of sync and builds wrong tree | Always encode both child slots for each node |
| Not checking end-of-stream after root finishes | Silently accepts trailing junk | Require read pointer to equal token length |
| Not checking for missing tokens | Out-of-bounds read or partial tree | Bounds-check before every read |
| Treating empty string as empty tree in marker codec | Confuses missing data with empty tree | Represent empty tree with one explicit null token |
| Generating children for null tokens in BFS | Queue spawns infinite nulls | Null emits a marker only, no children |
| Dropping trailing nulls without updating contract | Truncated streams look valid | Define a separate trimmed codec or keep full stream |
| Assuming node values must be unique | Rejects valid duplicate payloads | Use null markers to encode structure |
| Using recursion on unbounded-depth trees | Stack overflow or recursion limit error | Use an iterative parser or depth limit |
| Serializing a cyclic graph with a tree codec | Infinite recursion | Use IDs/references and a visited map |
| Confusing shared nodes with identical value copies | Object aliasing lost on recovery | Choose a graph codec when preserving aliases |
| Comparing two trees solely by value preorder | Differently shaped trees can look equal | Compare null-marked encodings or compare structures directly |
| Storing hash codes or memory addresses instead of stable IDs | Fails across runs/processes | Serialize data and stable identifiers per contract |

## 17. Practice Exercises

**Exercise 1 — Why nulls?** Draw two differently shaped trees with the same value-only preorder `[1,2]`. Write the null-marked preorder for each.

**Exercise 2 — Serialization.** For the tree:

```text
       8
      / \
     3   10
      \    \
       6    14
```

write the null-marked preorder sequence. Count value tokens, null tokens, and total tokens.

**Exercise 3 — Deserialization.** Reconstruct the tree from `[5,2,None,None,9,7,None,None,None]`. Sketch the resulting tree and state node count, leaf count, and edge height.

**Exercise 4 — Counting nulls.** Prove an `n`-node binary tree has exactly `n+1` empty child positions. Why does full preorder have `2n+1` tokens?

**Exercise 5 — Invalid tokens.** Classify the following preorder-null sequences as valid, truncated, or having trailing tokens: (a) `[None]`; (b) `[1,None,None]`; (c) `[1,None]`; (d) `[None,2]`; (e) `[1,None,None,2]`.

**Exercise 6 — Duplicate values.** Two nodes in a tree both have value `7`. Does a null-marked codec recover both distinct positions? Explain why unique keys are unnecessary.

**Exercise 7 — BFS.** Write the full null-marked level-order sequence for Exercise 2's tree. Explain how the decoder knows how many child tokens each parent reads.

**Exercise 8 — Parser testing.** List at least six test cases covering empty, single-node, left-only, right-only, duplicates, truncated, and trailing-token inputs.

**Exercise 9 — Cost.** For a tree with `n` nodes, height `h`, and max width `w`, compare auxiliary space of recursive preorder and BFS. When choose an iterative parser?

**Exercise 10 — Tree or graph?** If two parent nodes point to the same child object, what does a preorder-null codec reconstruct? What extra info is required to preserve sharing of a single object?

**Exercise 11 — String format.** Why does value `"New,York"` cause trouble with unescaped comma delimiters? Name two fixes.

**Exercise 12 — Round-trip properties.** State the two properties to test for `serialize` and `deserialize`. Why is comparing null-less preorders insufficient?

<details>
<summary>Answer Hints</summary>

1. Tree A (root 1, left 2): `[1,2,#,#,#]`. Tree B (root 1, right 2): `[1,#,2,#,#]`.
2. Preorder: `[8,3,#,6,#,#,10,#,14,#,#]`. 5 value tokens, 6 null tokens, 11 total tokens.
3. Root 5; left child 2 is a leaf; right child 9 has left child 7. 4 nodes, 2 leaves (2 and 7), edge height 2.
4. `2n` total child slots; a non-empty tree has `n-1` real edges, leaving `2n-(n-1)=n+1` nulls. Adding `n` value tokens gives `2n+1`.
5. (a) Valid empty tree. (b) Valid single node. (c) Truncated (missing right child). (d) Trailing token after empty tree. (e) Trailing token after completed root tree.
6. Yes. Each `7` is written at its own token position while null markers preserve left/right placement; value equality does not determine structure.
7. For Exercise 2's tree: `[8,3,10,#,6,#,14,#,#,#,#]`. Each real node dequeued consumes two tokens—one for left, one for right.
8. Examples: `[None]`; `[1,None,None]`; `[1,2,None,None,None]`; `[1,None,2,None,None]`; `[7,7,None,None,None]`; truncated `[1,None]`; trailing `[None,1]`.
9. Recursive preorder uses `O(h+1)` stack; BFS uses `O(w)` queue. Deep trees can overflow recursion stacks, favoring an iterative parser or BFS if queue width is acceptable.
10. The tree codec writes the child twice and the decoder creates two separate copies; aliasing is lost. You need node IDs, reference tokens, and an `ID→object` map.
11. The comma inside the value is misparsed as a token delimiter. Escape commas or use length-prefixing / tagged JSON.
12. For trees: `decode(encode(T))` equals `T` in structure and values. For valid canonical streams: `encode(decode(S)) = S`. Value-only preorder omits nulls so differing left/right shapes can yield the same string.

</details>

## 18. Takeaways

**Tree serialization must preserve both values and shape.** For binary trees, null-marked preorder uses the grammar `Tree := # | Value Tree Tree`. Every real node emits one value token and every empty child slot emits one null token; hence an `n`-node tree produces `n+1` null tokens and `2n+1` tokens in total. The decoder uses one read pointer to rebuild left then right, and upon completion must consume **exactly the entire stream**.

BFS can likewise record both child slots of every node and reconstruct via a queue, though **never feed preorder streams to a BFS decoder**. When designing real formats, specify value encoding, markers/tags, delimiters, versioning, and validation against malformed data. Tree codecs assume no cycles or shared nodes; if graph identity and references must be preserved, use an ID/reference format.
