# Ropes for Long Strings and Split–Concatenate Operations

A **rope** is a data structure that represents a long string using many small text segments organized in a balanced tree. Instead of storing the entire text in a contiguous character array and shifting many characters on middle insertions/deletions, a rope stores segments (*chunks*) at tree nodes and additionally stores subtree string length at each node. Thanks to this length metadata, the structure can locate positions, split a string at an index, and concatenate two parts in order in O(log c) expected time, where c is the number of chunks.

This lesson belongs to the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will explore how a rope represents a string, why the `subtree_length` field is needed, how to locate a character by subtree length, split/concat/insert/delete/slice operations, and then implement a rope using a chunked implicit treap. The final sections compare ropes with regular strings and arrays, and analyze the effects of chunk size, balance, memory, and limitations when working with Unicode text.

## 1. The problem with editing long strings

Suppose an editor holds text millions of characters long. Users frequently:

- Insert a new segment in the middle of the document.
- Delete a text region.
- Split the document into two parts at the cursor position.
- Concatenate two documents or two text regions.
- Read a character or extract a substring.

With immutable strings like Python `str`, concatenation typically creates a new string and copies the required contents. With a mutable character array, inserting or deleting in the middle still requires shifting trailing elements.

For example, inserting `XYZ` at index 2:

~~~text
Before: A B C D E F
Insert:     X Y Z
After:  A B X Y Z C D E F
                  <--- trailing characters must shift if using a contiguous array
~~~

A rope reduces shifting by keeping separate text segments and modifying links between tree nodes.

## 2. Ropes store strings in chunks

Instead of a single string, a rope splits text into chunks:

~~~text
Text: "Cấu trúc dữ liệu rất hữu ích"

Rope:
             root
            /    \
         "Cấu trúc "   node
                      /    \
                  "dữ liệu "  "rất hữu ích"
~~~

The diagram only illustrates the segmentation idea. In a balanced rope, chunks are placed in a tree structured so that locating a position does not require traversing chunks one by one from the start.

There are two common ways to organize it:

- **Leaf-oriented rope:** leaves hold text chunks; internal nodes hold metadata such as total subtree length.
- **Chunked implicit tree:** each node holds one chunk along with two subtrees; length metadata includes the chunk at the node.

This lesson implements the second approach using an **implicit treap**. It is still a rope: text order is determined by inorder traversal of left subtree, chunk at the node, and right subtree; no separate character keys need to be stored.

## 3. Augmented metadata: subtree length

Each node stores:

| Field | Meaning |
| --- | --- |
| `chunk` | Text segment at the node |
| `left`, `right` | Two subtrees in string order |
| `priority` | Random rank to keep the treap balanced in expectation |
| `subtree_length` | Total characters in the subtree, including the node's chunk |

Key invariant:

\[
subtree\_length(v)=
subtree\_length(v.left)+|v.chunk|+subtree\_length(v.right).
\]

By convention, an empty tree has length 0.

Example:

~~~text
                 node "de"
                 length = 7
                /        \
          node "abc"    node "fg"
          length = 3    length = 2

Total = 3 + 2 + 2 = 7
~~~

Thanks to `subtree_length`, we can tell whether a character position lies in the left subtree, the current chunk, or the right subtree without recounting all characters.

## 4. Why is this an augmented tree?

An ordinary search tree or treap maintains structural relationships such as key order and heap order. A rope needs additional aggregate information from child nodes:

- `subtree_length` is computed from the lengths of both subtrees and the current chunk.
- After every rotation, split, or merge, we recompute metadata of nodes on the modified path.
- Every positioning operation relying on metadata must use accurately updated values.

If you forget to update `subtree_length` after changing links, the tree may still have a valid shape, yet locating positions and splitting strings will return wrong results.

Core metadata update function:

~~~python
def update(node):
    if node is not None:
        node.subtree_length = (
            length(node.left)
            + len(node.chunk)
            + length(node.right)
        )
~~~

This is a classic example of **augmentation**: adding information to nodes to support faster queries.

## 5. Locating a character using subtree length

Suppose we need to read the character at position `index` (0-based). At the current node, let:

- `L = subtree_length(left)`.
- `C = len(chunk)`.

There are three cases:

1. If `index < L`, the character lies in the left subtree; go left.
2. If `L <= index < L + C`, the character lies in the current chunk at offset `index - L`.
3. If `index >= L + C`, the character lies in the right subtree; subtract `L + C` from index and go right.

~~~text
                 chunk "de"
                 left length = 3
                 /          \
              "abc"         "fg"

Global positions:
0 1 2 | 3 4 | 5 6
a b c | d e | f g
      L=3   C=2
~~~

Each step descends one tree level. If the tree is balanced, `char_at(index)` takes O(log c) expected time, where c is the number of chunks.

## 6. Splitting a string at a position: split

`split(k)` divides the rope into two ropes:

- Left rope contains characters in `[0,k)`.
- Right rope contains characters in `[k,n)`.

While descending the tree, we use `subtree_length` to locate the split point:

- Split inside left subtree: recursively split left, then attach the remainder to the current node.
- Split inside right subtree: recursively split right after subtracting the left length and current chunk length.
- Split right on a chunk boundary: detach links at the node.
- Split inside a chunk: divide the chunk string into two smaller segments and attach each to the corresponding tree.

~~~text
Before:
       ["abc"] + ["defg"] + ["hi"]

split(5):

Left:  "abcde"
Right: "fghi"

Chunk "defg" is split into "de" and "fg".
~~~

With a balanced tree and stored chunks, split follows a single path down from the root, then reattaches split pieces. Structural cost is O(log c) expected time.

## 7. Concatenating two ropes: concat

`concat(left, right)` creates a new string with all of left's contents preceding all of right's contents:

\[
text(concat(A,B))=text(A)+text(B).
\]

With an implicit treap, we can merge two trees in string order:

- Every character in tree A precedes every character in tree B.
- Compare priorities of the two roots.
- The root with higher priority becomes the resulting root.
- Recursively merge into the appropriate branch and update `subtree_length`.

~~~text
Before:

   Rope A              Rope B
  "Hello "            "world"

After concat(A, B):

          merged root
             /   \
          Rope A  Rope B

Content: "Hello world"
~~~

Merging two independent treaps takes O(log c) expected time, where c is the total number of chunks. Concatenation does not need to copy all characters; it changes tree links.

## 8. Inserting and deleting a range

Inserting `text` at position `k` can be described in three steps:

1. `left, right = split(root, k)`.
2. Build a tree for the chunks of the new text.
3. `root = merge(merge(left, inserted), right)`.

Deleting range `[l,r)`:

1. Split `left` and `rest` at l.
2. Split `removed` and `right` from `rest` at length r-l.
3. Merge `left` with `right`.
4. If the deleted content must be returned, traverse `removed` to construct the result string.

~~~text
Before: "Cây rope hỗ trợ chỉnh sửa"

Delete [4, 9):
        "rope "

After:  "Cây hỗ trợ chỉnh sửa"
~~~

The structural modification has O(log c) expected cost. If the API needs to return the deleted segment of d characters, building the result string adds O(d).

## 9. Extracting a substring without modifying the rope

`slice(l,r)` returns the content of `[l,r)` without modifying the original tree. We use subtree lengths to skip branches that do not intersect the target range:

- If the range lies completely before the current chunk, go only left.
- If the range lies completely after the current chunk, go only right with adjusted offsets.
- If the range intersects the chunk, take only the intersecting slice of the chunk.
- If the range spans both sides, traverse the corresponding branches.

To return a Python string, we finally concatenate the collected pieces. If the result is d characters long and crosses q chunks, output cost is at least O(d); locating boundary chunks adds O(log c) expected time.

`slice` is not necessarily O(log c) because it must materialize the output content. O(log c + d) is the proper description for returning a substring of length d.

## 10. Choosing chunk size

A rope does not create one node per character. Each node holds a chunk of multiple characters, typically with a target size B.

Approximate number of chunks:

\[
c=\left\lceil\frac{n}{B}\right\rceil.
\]

If B is too small:

- Node count increases.
- Metadata, pointers, and tree balancing overhead increase.
- Queries traverse more nodes.

If B is too large:

- Inserting/deleting inside a chunk must copy or slice longer substrings.
- Chunks can create large copies on local edits.
- Memory at the tail of a chunk can be wasted.

Chunk size is an engineering choice depending on workload, encoding, and runtime. Values of a few hundred or a few thousand characters can serve as a starting point for benchmarking, not a fixed rule.

## 11. One way to balance a rope: implicit treap

There are several ways to build a balanced tree for a rope:

- AVL tree: guarantees O(log c) worst-case height.
- Red-Black Tree: guarantees O(log c) worst-case height.
- Weight-balanced tree: balances based on subtree size.
- B-tree/B+ tree: each node has high branching factor, often useful for large data and external storage.
- Implicit treap: uses random priorities for O(log c) expected height.

This lesson chooses an **implicit treap** because split and concat are natural and clearly illustrate how length metadata supports positioning. “Implicit” means element order is inferred from position in inorder traversal, without needing separate integer keys for each chunk.

Each node has a random priority for heap order; the `subtree_length` field serves positioning. The two fields play different roles.

## 12. Invariants of an implicit treap rope

For a rope to work properly, it must maintain:

1. **Sequence order:** inorder traversal in `left`, `chunk`, `right` order must reconstruct the exact text.
2. **Heap order:** parent priority is no smaller than child priorities (max-heap).
3. **Length augmentation:** `subtree_length` equals the sum of left length, chunk length, and right length.
4. **Chunk validity:** every chunk is non-empty; an empty rope is represented by root `None`.
5. **Ownership:** a node belongs to only one active tree; with destructive concat/split, do not let two roots share ownership of a subtree.

After every operation that modifies links, length must be updated bottom-up. The merge and split functions in the implementation do this at nodes along the modified path.

## 13. Implementing nodes and merge/split functions

The code below is the core of the rope. Each node holds a chunk; `subtree_length` is augmented metadata. Random rank is generated once and stays fixed over the node's lifetime.

~~~python
import random
from itertools import count


_ROPE_SERIAL = count()


class _RopeNode:
    def __init__(self, chunk, priority):
        self.chunk = chunk
        self.priority = priority
        self.left = None
        self.right = None
        self.subtree_length = len(chunk)


def _length(node):
    return 0 if node is None else node.subtree_length


def _update(node):
    if node is not None:
        node.subtree_length = (
            _length(node.left)
            + len(node.chunk)
            + _length(node.right)
        )


def _merge(left, right):
    """Merge two treaps in order: all of left precedes right."""
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = _merge(left.right, right)
        _update(left)
        return left

    right.left = _merge(left, right.left)
    _update(right)
    return right


def _split(root, count_left, make_node):
    """Return (first count_left characters, remainder)."""
    if root is None:
        return None, None

    left_length = _length(root.left)
    chunk_end = left_length + len(root.chunk)

    if count_left < left_length:
        first, remainder = _split(
            root.left, count_left, make_node
        )
        root.left = remainder
        _update(root)
        return first, root

    if count_left > chunk_end:
        first, remainder = _split(
            root.right, count_left - chunk_end, make_node
        )
        root.right = first
        _update(root)
        return root, remainder

    if count_left == left_length:
        first = root.left
        root.left = None
        _update(root)
        return first, root

    if count_left == chunk_end:
        remainder = root.right
        root.right = None
        _update(root)
        return root, remainder

    # Split point falls inside the current chunk.
    offset = count_left - left_length
    left_chunk = make_node(root.chunk[:offset])
    right_chunk = make_node(root.chunk[offset:])

    first = _merge(root.left, left_chunk)
    remainder = _merge(right_chunk, root.right)
    return first, remainder
~~~

`_split` can divide one chunk into two new chunks if the split point falls inside a chunk. Each resulting tree still preserves string order; `_merge` updates lengths along the path.

## 14. Building a rope from text via Cartesian tree

We split the input string into consecutive chunks. Each chunk becomes a node with a random priority. We can build a Cartesian treap in O(c) using a monotonic stack on priority, then update `subtree_length` in postorder.

~~~python
def _build_cartesian(nodes):
    if not nodes:
        return None

    stack = []
    for node in nodes:
        last = None
        while stack and stack[-1].priority < node.priority:
            last = stack.pop()

        node.left = last
        if stack:
            stack[-1].right = node
        stack.append(node)

    root = stack[0]

    # Update metadata in postorder without recursion.
    work = [(root, False)]
    while work:
        node, expanded = work.pop()
        if expanded:
            _update(node)
            continue
        work.append((node, True))
        if node.right is not None:
            work.append((node.right, False))
        if node.left is not None:
            work.append((node.left, False))

    return root
~~~

The Cartesian tree preserves inorder sequence matching the initial chunk order and heap order by priority. This is a fast way to construct an implicit treap from a sequence of nodes that already have priorities.

## 15. Complete Rope class

The class below uses 0-based character indices and half-open intervals `[start,end)`. `split` and `concat` are **ownership-transfer** operations: `split` empties the original rope and returns two new ropes; `concat` moves the right rope's tree into the left rope and empties the right rope. This convention prevents two objects from concurrently mutating the same subtree.

~~~python
class Rope:
    def __init__(self, text="", chunk_size=256, seed=None):
        if not isinstance(text, str):
            raise TypeError("Rope accepts text of type str")
        if chunk_size < 1:
            raise ValueError("chunk_size must be >= 1")

        self.chunk_size = chunk_size
        self._rng = random.Random(seed)
        self.root = self._build_text(text)

    @classmethod
    def _from_root(cls, root, chunk_size, rng):
        rope = cls.__new__(cls)
        rope.chunk_size = chunk_size
        rope._rng = rng
        rope.root = root
        return rope

    def _new_priority(self):
        return (self._rng.getrandbits(128), next(_ROPE_SERIAL))

    def _make_node(self, chunk):
        if not chunk:
            raise ValueError("Chunk must not be empty")
        return _RopeNode(chunk, self._new_priority())

    def _build_text(self, text):
        if not text:
            return None
        chunks = [
            text[i:i + self.chunk_size]
            for i in range(0, len(text), self.chunk_size)
        ]
        nodes = [self._make_node(chunk) for chunk in chunks]
        return _build_cartesian(nodes)

    def __len__(self):
        return _length(self.root)

    def _check_boundary(self, index):
        if not 0 <= index <= len(self):
            raise IndexError("Position must lie in [0, len(rope)]")

    def _check_range(self, start, end):
        if not 0 <= start <= end <= len(self):
            raise IndexError("Need 0 <= start <= end <= len(rope)")

    def char_at(self, index):
        if not 0 <= index < len(self):
            raise IndexError("Character index outside rope")

        node = self.root
        while node is not None:
            left_length = _length(node.left)
            chunk_end = left_length + len(node.chunk)

            if index < left_length:
                node = node.left
            elif index < chunk_end:
                return node.chunk[index - left_length]
            else:
                index -= chunk_end
                node = node.right

        raise AssertionError("inconsistent subtree_length")

    def _to_string_root(self, root):
        parts = []
        stack = []
        node = root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            parts.append(node.chunk)
            node = node.right

        return "".join(parts)

    def __str__(self):
        return self._to_string_root(self.root)

    def slice(self, start, end):
        self._check_range(start, end)
        parts = []

        def collect(node, lo, hi):
            if node is None or lo >= hi:
                return

            left_length = _length(node.left)
            chunk_end = left_length + len(node.chunk)

            if lo < left_length:
                collect(
                    node.left,
                    lo,
                    min(hi, left_length),
                )

            overlap_start = max(lo, left_length)
            overlap_end = min(hi, chunk_end)
            if overlap_start < overlap_end:
                parts.append(
                    node.chunk[
                        overlap_start - left_length:
                        overlap_end - left_length
                    ]
                )

            if hi > chunk_end:
                collect(
                    node.right,
                    max(0, lo - chunk_end),
                    hi - chunk_end,
                )

        collect(self.root, start, end)
        return "".join(parts)

    def split(self, index):
        self._check_boundary(index)
        left_root, right_root = _split(
            self.root, index, self._make_node
        )
        self.root = None
        return (
            Rope._from_root(left_root, self.chunk_size, self._rng),
            Rope._from_root(right_root, self.chunk_size, self._rng),
        )

    def concat(self, other):
        if not isinstance(other, Rope):
            raise TypeError("concat requires another Rope")
        if other is self:
            raise ValueError("Cannot concat a rope with itself")

        self.root = _merge(self.root, other.root)
        other.root = None
        return self

    def insert(self, index, text):
        self._check_boundary(index)
        if not isinstance(text, str):
            raise TypeError("Inserted content must be str")
        if not text:
            return

        left_root, right_root = _split(
            self.root, index, self._make_node
        )
        inserted_root = self._build_text(text)
        self.root = _merge(
            _merge(left_root, inserted_root),
            right_root,
        )

    def append(self, text):
        self.insert(len(self), text)

    def delete(self, start, end, return_removed=False):
        self._check_range(start, end)
        left_root, tail_root = _split(
            self.root, start, self._make_node
        )
        removed_root, right_root = _split(
            tail_root, end - start, self._make_node
        )
        self.root = _merge(left_root, right_root)
        if return_removed:
            return self._to_string_root(removed_root)
        return None
~~~

By default, `delete` just drops the segment from the tree and returns `None`, so the structural part takes O(log c) expected time. Pass `return_removed=True` if you need to build and return the deleted string; then you must add O(d) to traverse and copy d characters.

Usage example:

~~~python
rope = Rope("Hello world", chunk_size=4, seed=7)

assert len(rope) == 11
assert rope.char_at(6) == "w"
assert rope.slice(6, 11) == "world"

rope.insert(5, ",")
assert str(rope) == "Hello, world"

removed = rope.delete(5, 7, return_removed=True)
assert removed == ", "
assert str(rope) == "Helloworld"

left, right = rope.split(5)
assert str(left) == "Hello"
assert str(right) == "world"

left.concat(right)
assert str(left) == "Helloworld"
assert len(right) == 0  # concat transferred the tree from right to left.
~~~

The class illustrates core operations and tree ownership. In a production library, an immutable (*persistent rope*) API might be chosen to preserve old versions; then split/concat need controlled structural sharing or path copying along modified nodes.

## 16. Complexity in terms of chunk count

Let:

- n be the total number of characters.
- B be the target chunk size.
- c be the number of chunks, approximately ceil(n/B).
- d be the length of the result string when slice or deleted content is returned.

With an implicit treap having independent random priorities:

| Operation | Expected cost |
| --- | --- |
| Get length `len(rope)` | O(1) |
| Read character `char_at(i)` | O(log c) |
| Structural split `split(i)` | O(log c) |
| Concatenate two ropes `concat` | O(log c) |
| Insert string of length m | O(m + log(c + q)) with q new chunks |
| Delete `[l,r)` discarding deleted content | O(log c) |
| Delete and return deleted string of length d | O(log c + d) |
| Extract `slice(l,r)` of length d | O(log c + d) |
| Convert whole rope to `str` | O(n) |
| Build from text of length n | O(n) |

Split/merge operations traverse treap height, O(log c) expected. Materializing or outputting text content still takes time proportional to the number of copied characters. Thus, `slice` returning a new string should not be described as purely O(log c).

To preserve randomness assumptions when concatenating two independently built ropes, use independent seeds or let the generator choose its own seed. Two ropes created with the same seed and same operation sequence may have correlated random bit streams; that does not fit the independent-priority assumption in expected-time analysis.

With random priorities, worst-case tree height is O(c), so path-traversing operations also have worst-case O(c). An AVL or Red-Black rope can guarantee O(log c) worst-case height.

Memory consists of n characters held in chunks and O(c) nodes/metadata, i.e., O(n + c); since every chunk is non-empty, c <= n when n > 0, so the total remains O(n). Actual structures incur extra object and pointer overhead, so the memory constant factor is usually higher than a contiguous string.

## 17. Rope vs. strings and dynamic arrays

| Criterion | Immutable string | Dynamic character array | Rope |
| --- | --- | --- | --- |
| Read character by index | O(1) | O(1) | O(log c) expected |
| Extract new substring of length d | O(d) | O(d) to copy | O(log c + d) |
| Concatenate two strings | Typically O(n + m) creating result | Can be O(n + m) | O(log c) expected with ownership transfer |
| Middle insertion | Typically creates new string O(n + m) | O(n) due to shifting | O(m + log c) expected |
| Middle deletion | Typically creates new string O(n) | O(n) due to shifting | O(log c), plus O(d) if returning deleted text |
| Memory | Contiguous content | Content and capacity | Chunks + nodes + metadata |
| Memory contiguity | High | High | Lower |

A rope does not win at every operation. Reading a character in a string is typically O(1), whereas a rope must traverse the tree in O(log c). Ropes shine when there are many edits in the middle of long strings, document splits/concats, and a need to avoid copying the entire text after every edit.

## 18. Unicode, encoding, and character positions

In Python, `len(str)` and string indices count **Unicode code points**, not UTF-8 bytes and not necessarily visible characters perceived by users. One visible character can consist of multiple code points, such as a base letter plus combining diacritics.

Since the rope in this lesson stores Python `str`, `char_at(i)`, `split(i)`, and `slice(l,r)` use code point indices. If an editor needs to operate by:

- **Byte:** store chunks as `bytes` and compute subtree length in bytes.
- **Grapheme cluster:** preprocess/segment text into user-perceived character clusters and store cluster counts in metadata.
- **UTF-16 code unit:** separate conventions are needed when interfacing with APIs using UTF-16 indices.

Never mix length units. If metadata counts code points while a UI cursor sends byte offsets, split will cut at the wrong position.

## 19. Limitations and common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Forgetting to update `subtree_length` after merge/split | Reading, splitting, or inserting at wrong position | Call update bottom-up after changing children |
| Storing only height without subtree length | Cannot locate character offset in O(log c) | Augment each node with total length |
| Creating one node per character | Huge node/pointer overhead | Group characters into chunks |
| Chunk too large | In-chunk edits must copy many characters | Measure workload and pick reasonable B |
| Chunk too small | Many nodes and balancing overhead | Increase B to reduce chunk count |
| Using an unbalanced tree | Operations can degrade to O(c) | Use AVL, Red-Black, weight-balanced, or treap |
| Confusing chunk count c with character count n | Wrong complexity analysis | Separate c ≈ ceil(n/B) and character copy cost |
| Assuming slice is always O(log c) | Ignores constructing the output string | Add O(d) for d output characters |
| Sharing nodes between two independently mutable ropes | One edit corrupts the other rope | Enforce ownership or use a persistent tree |
| Mixing byte offsets with code point offsets | Corrupts Unicode slicing | Pick one consistent length unit |
| Treating random priority as a worst-case guarantee | Can encounter a tree of height O(c) | Distinguish expected vs. worst case |

### Boundary testing

You should test:

- Empty rope; splitting at 0 and at len.
- Single-character chunk; splitting right at start/end of chunk and inside a chunk.
- Insert/delete at start, middle, and end.
- Deleting an empty range `[i,i)`.
- Concatenating with an empty rope.
- Full-rope slice, empty slice, and single-character slice.
- Many consecutive concats, splits, inserts, and deletes.
- Unicode with combining marks and multi-code-point emoji.

## 20. Workflow for choosing and using a rope

When deciding to use a rope:

1. **Assess size:** is the string long enough to justify tree and chunk overhead?
2. **Assess workload:** are there many middle inserts/deletes/splits/concats or mostly sequential reads?
3. **Choose position unit:** byte, code point, code unit, or grapheme cluster.
4. **Choose chunk size:** measure chunk count, in-chunk copy cost, and node overhead.
5. **Choose balanced tree:** treap for expected O(log c), AVL/Red-Black for worst-case O(log c), B-tree for high-fanout nodes.
6. **Maintain augmentation:** after every structural change, update `subtree_length`.
7. **Define ownership:** destructive or persistent split/concat; avoid accidentally sharing mutable subtrees.
8. **Analyze output:** slice or delete returning a new string must account for O(d) materialization cost.
9. **Benchmark real workload:** compare against simple strings/lists before choosing a rope for the application.

### Self-check questions

1. What limitation of strings/arrays does a rope solve when inserting or deleting in the middle?
2. Why does a rope split text into chunks instead of creating one node per character?
3. Which components make up a node's `subtree_length`?
4. How is subtree length used to find the character at an index?
5. Which segments must `split(k)` return under the half-open convention?
6. Why might split need to divide one chunk into two new chunks?
7. How must `concat(A,B)` preserve content order?
8. Why is an implicit treap suitable for implementing a rope with split/merge?
9. What are the two distinct roles of random priority and subtree_length?
10. Why do split/concat take O(log c) expected time yet O(c) worst case in a treap?
11. When slice returns d characters, why must O(d) be added to the cost?
12. What costs do overly large and overly small chunks cause?
13. When is an AVL or Red-Black rope more suitable than a treap?
14. Why must ownership be specified when concatenating or splitting?
15. Do Python `str` indices count code points or grapheme clusters?

**Key takeaway:** a rope stores a string as **chunks in a balanced tree**. `subtree_length` metadata enables locating characters and split points by subtree length. With an implicit treap, split and concat take **O(log c) expected time**, where c is the number of chunks; inserting a string must also count creating the new content, and slicing d characters takes O(d) to output the result. Ropes suit long texts with many concat–split–insert–delete operations; contiguous strings or arrays remain better when mainly doing random character reads or handling small texts.
