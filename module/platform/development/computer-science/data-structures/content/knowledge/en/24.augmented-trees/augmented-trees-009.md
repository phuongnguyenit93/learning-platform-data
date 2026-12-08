# Gap Buffer for Local Text Editing

In a text editor, users often type or delete many characters around the current cursor position. If text is stored in a contiguous array, inserting a character in the middle typically requires shifting the entire tail, taking time proportional to text length. A **gap buffer** reduces this cost by keeping a region of empty slots right at the edit position. When the user keeps typing nearby, new characters are placed into the empty region without shifting the rest.

A gap buffer is an array-based string structure optimized for local edits. When the cursor moves far away, the empty region must be moved to the new position, costing time proportional to the distance moved. Thus, this structure fits the interaction pattern of “typing many characters in one place, then moving the cursor elsewhere.” This lesson also places the gap buffer alongside tree-based string structures like ropes or balanced trees with segment-size metadata to show when a structure capable of scattered access and edits is needed.

This lesson belongs to the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; while learning invariants, operations, and time/space complexity to select the right structure. The direct topic of this lesson is **the gap buffer for local text editing**; the gap buffer itself is an array structure, while augmented string trees serve as a reference when edits occur across many positions.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the problem with inserting or deleting in the middle of a contiguous character array.
2. Describe how a gap buffer represents text using a left part, a gap, and a right part.
3. State the invariants between the two gap boundaries and the logical string seen by the user.
4. Move the gap left or right without altering text order.
5. Perform insert, backspace, delete-forward, and range deletion at the cursor position.
6. Grow capacity when the empty gap is insufficient.
7. Analyze operation costs in terms of text size, gap size, and cursor travel distance.
8. Implement a simple gap buffer in Python and check invariants.
9. Recognize Unicode, character indexing, and line metadata issues.
10. Compare gap buffers with dynamic arrays, piece tables, ropes, and augmented string trees.

## 2. The problem: inserting characters in the middle of an array

Suppose text is stored in an array:

```text
T = ['C', 'A', 'T', ' ', 'D', 'O', 'G']
```

If we want to insert `"BIG "` before `"DOG"`, a contiguous array must shift trailing characters to make room:

```text
Before: C A T _ D O G
Insert: C A T _ B I G _ D O G
```

With an array of `n` characters, inserting at position `p` can require shifting `n-p` characters. Deletion may also require shifting the tail forward to fill the empty space. If the user types repeatedly at the same position, shifting the tail after every single character is wasteful.

A gap buffer keeps a slice of empty slots ready where the cursor sits. When inserting, we consume an empty slot; when deleting, we widen the gap. The tail only moves when the cursor changes position significantly.

## 3. Gap buffer representation

A gap buffer has a backing array and two indices:

- `gap_start`: first position of the gap.
- `gap_end`: position immediately after the gap.

The gap is the half-open interval `[gap_start, gap_end)`. Logical text consists of two parts:

\[
\boxed{T=buffer[0:gap\_start]\;+\;buffer[gap\_end:capacity].}
\]

Visualization:

```text
Index:   0  1  2  3  4  5  6  7  8  9 10 11
Buffer:  C  A  T  _  _  _  _  D  O  G  _  _
                  ^              ^
              gap_start       gap_end

Logical text: "CATDOG"
Gap:          [3, 7)
```

In the diagram, `_` denotes an empty slot; an implementation may use `None` or a dedicated sentinel to mark these slots.

The logical cursor sits at `gap_start`: the number of characters before the cursor is `gap_start`. Characters on the right start at `gap_end`.

## 4. Invariants of a gap buffer

A valid gap buffer maintains these conditions:

1. `0 ≤ gap_start ≤ gap_end ≤ capacity`.
2. Every slot in `buffer[0:gap_start]` belongs to the left text part.
3. Every slot in `buffer[gap_end:capacity]` belongs to the right text part.
4. Slots in `buffer[gap_start:gap_end]` are empty space and do not belong to the logical text.
5. Concatenating the left part with the right part must yield the exact text seen by the user.
6. The logical text length is:

\[
\boxed{length=gap\_start+(capacity-gap\_end)}
\]

or equivalently:

\[
length=capacity-(gap\_end-gap\_start).
\]

Width of the gap:

\[
\boxed{gap\_size=gap\_end-gap\_start.}
\]

The two gap indices determine both remaining free storage and cursor position. Changing one index without moving the corresponding character properly corrupts the logical text order.

## 5. How does a gap buffer help insert at the cursor?

Suppose:

```text
Buffer:       H  E  L  _  _  _  L  O
                         ^
                      cursor
```

The cursor is right after `"HEL"`. When inserting `"L"`:

1. Write the character into the first slot of the gap.
2. Increment `gap_start` by one.
3. The gap shrinks by one slot, and the cursor advances right by one position.

```text
Before: H E L _ _ _ L O
After:  H E L L _ _ L O
```

If the gap has at least one slot left, inserting a character at the cursor takes only `O(1)` work. The user can type continuously in that region without shifting the tail.

## 6. Moving the gap left

To bring the cursor from its current position to a smaller position, we move characters one by one from the end of the left part to the start of the right part. Each step:

1. Decrement `gap_start` by one.
2. Decrement `gap_end` by one.
3. Copy the character at the new left position to the new right position.
4. Mark the slot that just left the left part as empty.

Example:

```text
Before:
Buffer:  A B C _ _ _ D E
             ^     ^
          start   end

Move gap left by one character:
Buffer:  A B _ _ _ C D E
           ^     ^
         start   end

Logical text before and after is "ABCDE".
```

Pseudocode:

```text
while gap_start > target:
    gap_start -= 1
    gap_end -= 1
    buffer[gap_end] = buffer[gap_start]
    buffer[gap_start] = EMPTY
```

Each character crossing the gap requires one copy. Moving the gap left by distance `d` takes `O(d)`.

## 7. Moving the gap right

To bring the cursor to a larger position, we move characters one by one from the start of the right part to the end of the left part:

1. Copy the character at `gap_end` into `gap_start`.
2. Mark the old slot in the right part as empty.
3. Increment both `gap_start` and `gap_end` by one.

Example:

```text
Before:
Buffer:  A B _ _ _ C D E
           ^     ^
         start   end

Move gap right by two characters:
Buffer:  A B C D _ _ _ E
                 ^     ^
               start   end

Logical text remains "ABCDE".
```

Pseudocode:

```text
while gap_start < target:
    buffer[gap_start] = buffer[gap_end]
    buffer[gap_end] = EMPTY
    gap_start += 1
    gap_end += 1
```

Moving the gap right by distance `d` also takes `O(d)`.

If the gap has width `0`, there are no empty slots to copy across. We can update both boundaries simultaneously to the new position without modifying the array; before inserting, extra capacity must be allocated to create a gap.

## 8. Inserting a character or a string

To insert string `s` at logical position `p`:

1. Check `0 ≤ p ≤ length`.
2. Move the gap to `p`.
3. Ensure the gap has at least `len(s)` slots.
4. Write each character of `s` starting at `gap_start`.
5. Increment `gap_start` by the number of characters written.

Pseudocode:

```text
INSERT(p, s):
    MOVE-GAP(p)
    ENSURE-GAP(len(s))

    for ch in s:
        buffer[gap_start] = ch
        gap_start += 1
```

If the gap is already at the right position and large enough, inserting one character takes `O(1)`. Inserting a string of length `k` takes `O(k)` to write the characters. If the gap must be moved, add cost proportional to the distance.

## 9. Deleting characters: backspace and delete-forward

When the cursor is inside the text:

- **Backspace** deletes the character immediately before the cursor.
- **Delete-forward** deletes the character immediately after the cursor.

With a gap buffer:

**Backspace:** expand the gap left by one slot:

```text
if gap_start > 0:
    gap_start -= 1
    buffer[gap_start] = EMPTY
```

**Delete-forward:** expand the gap right by one slot:

```text
if gap_end < capacity:
    buffer[gap_end] = EMPTY
    gap_end += 1
```

Each deletion at the cursor takes `O(1)` if a corresponding character exists. The remaining text does not need to be shifted.

## 10. Deleting a range

To delete the logical range `[l,r)`:

1. Check `0 ≤ l ≤ r ≤ length`.
2. Move the gap to `l`.
3. The segment to delete now lies immediately after the gap.
4. Expand `gap_end` by `r-l` slots.
5. Deleted characters no longer belong to the logical text.

Pseudocode:

```text
DELETE-RANGE(l, r):
    MOVE-GAP(l)
    gap_end += r - l
```

In an implementation using a sentinel, cleared slots should be marked as `EMPTY` to simplify invariant checking and avoid holding unnecessary references. Cost consists of moving the gap `O(distance)` and widening the gap `O(1)` after locating the region (or `O(r-l)` if clearing slots).

## 11. Growing capacity when the gap runs low

A gap buffer needs more capacity when the user inserts more characters than the remaining empty slots. Then:

1. Allocate a larger array.
2. Copy the left part to the start of the new array, keeping relative positions.
3. Copy the right part to the end of the new array.
4. The middle becomes the new gap.
5. Update `gap_end`.

Example:

```text
Before, capacity = 8:
Buffer:  A B C _ D E F G
                 gap = 1 slot

After growing to capacity = 16:
Buffer:  A B C _ _ _ _ _ _ _ _ _ D E F G
                 gap = 8 slots
```

If the left part has `L` characters and the right part has `R` characters, we copy `L+R=length` characters in total. One capacity growth takes `O(n)`.

To avoid resizing after every insertion, a geometric growth strategy is commonly used, such as doubling capacity or picking capacity sufficient for the text plus a spare gap margin.

## 12. Complete Python implementation

The example below uses a Python list where each element is a code point (one character unit as Python iterates over strings). `None` marks an empty slot. The class supports moving the cursor, inserting strings, backspace, delete-forward, range deletion, and capacity growth.

```python
class GapBuffer:
    EMPTY = None

    def __init__(self, text="", initial_gap=16):
        if initial_gap < 0:
            raise ValueError("initial_gap must be non-negative")
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        self.buffer = list(text) + [self.EMPTY] * initial_gap
        self.gap_start = len(text)
        self.gap_end = len(self.buffer)

    def __len__(self):
        return self.gap_start + len(self.buffer) - self.gap_end

    @property
    def cursor(self):
        return self.gap_start

    @property
    def gap_size(self):
        return self.gap_end - self.gap_start

    def to_string(self):
        left = self.buffer[:self.gap_start]
        right = self.buffer[self.gap_end:]
        return "".join(left + right)

    def _check_position(self, position):
        if not 0 <= position <= len(self):
            raise IndexError("position outside the text")

    def _check_range(self, left, right):
        if not 0 <= left <= right <= len(self):
            raise IndexError("invalid half-open range")

    def _move_gap(self, position):
        self._check_position(position)

        # A zero-width gap can move logically without copying data.
        if self.gap_size == 0:
            self.gap_start = position
            self.gap_end = position
            return

        while self.gap_start > position:
            self.gap_start -= 1
            self.gap_end -= 1
            self.buffer[self.gap_end] = self.buffer[self.gap_start]
            self.buffer[self.gap_start] = self.EMPTY

        while self.gap_start < position:
            self.buffer[self.gap_start] = self.buffer[self.gap_end]
            self.buffer[self.gap_end] = self.EMPTY
            self.gap_start += 1
            self.gap_end += 1

    def move_cursor(self, position):
        self._move_gap(position)

    def _ensure_gap(self, required):
        if required <= self.gap_size:
            return

        old_capacity = len(self.buffer)
        current_length = len(self)
        new_capacity = max(8, old_capacity * 2, current_length + required)
        new_buffer = [self.EMPTY] * new_capacity

        left_length = self.gap_start
        right_length = old_capacity - self.gap_end
        new_right_start = new_capacity - right_length

        new_buffer[:left_length] = self.buffer[:left_length]
        new_buffer[new_right_start:] = self.buffer[self.gap_end:]

        self.buffer = new_buffer
        self.gap_end = new_right_start

    def insert(self, text):
        if not isinstance(text, str):
            raise TypeError("insert expects a string")
        if not text:
            return

        self._ensure_gap(len(text))
        for char in text:
            self.buffer[self.gap_start] = char
            self.gap_start += 1

    def insert_at(self, position, text):
        self._move_gap(position)
        self.insert(text)

    def backspace(self, count=1):
        if count < 0 or count > self.gap_start:
            raise IndexError("not enough characters before the cursor")
        if count == 0:
            return

        new_start = self.gap_start - count
        for index in range(new_start, self.gap_start):
            self.buffer[index] = self.EMPTY
        self.gap_start = new_start

    def delete_forward(self, count=1):
        available = len(self.buffer) - self.gap_end
        if count < 0 or count > available:
            raise IndexError("not enough characters after the cursor")
        if count == 0:
            return

        for index in range(self.gap_end, self.gap_end + count):
            self.buffer[index] = self.EMPTY
        self.gap_end += count

    def delete_range(self, left, right):
        self._check_range(left, right)
        if left == right:
            return

        self._move_gap(left)
        new_end = self.gap_end + (right - left)
        for index in range(self.gap_end, new_end):
            self.buffer[index] = self.EMPTY
        self.gap_end = new_end

    def check_invariants(self):
        if not 0 <= self.gap_start <= self.gap_end <= len(self.buffer):
            return False
        if any(value is self.EMPTY for value in self.buffer[:self.gap_start]):
            return False
        if any(value is not self.EMPTY
               for value in self.buffer[self.gap_start:self.gap_end]):
            return False
        if any(value is self.EMPTY for value in self.buffer[self.gap_end:]):
            return False
        return True
```

In the class above, `insert(text)` inserts right at the current cursor. `insert_at(position, text)` moves the gap first and then inserts. The `delete_range` method takes a half-open interval `[left,right)`.

## 13. Usage example

```python
editor = GapBuffer("Hello world", initial_gap=4)

editor.move_cursor(6)       # between "Hello " and "world"
editor.insert("small ")
print(editor.to_string())
# Hello small world

editor.backspace()          # delete space before cursor
print(editor.to_string())
# Hello smallworld

editor.delete_forward()    # delete character right after cursor
print(editor.to_string())

editor.insert_at(5, ",")
print(editor.to_string())

editor.delete_range(0, 2)
print(editor.to_string())

assert editor.check_invariants()
```

The exact output depends on the cursor position after each operation; what matters is that methods always operate on the logical string, while the left/right parts in the buffer can change physical positions.

## 14. Correctness argument when moving the gap

Consider the logical string:

\[
T=L+R
\]

where `L` is the left side of the gap and `R` is the right side of the gap.

**Moving left by one position:** the last character of `L` is taken out and placed as the first character of `R`. The new string is:

\[
(L\text{ without its last character})+
(\text{the moved character}+R).
\]

Concatenated together, it still equals the original `L+R`.

**Moving right by one position:** the first character of `R` is moved to the end of `L`. The logical string is likewise unchanged.

Because each move step preserves the concatenated string and only shifts the split point between `L` and `R`, repeating many steps still preserves the text. Appending characters to the end of `L` makes new characters appear right before `R`, at the cursor position. Deleting characters by widening the gap only removes characters at the boundary of `L` or `R` from the logical string.

## 15. Time complexity

Let:

- `n`: current logical character count.
- `g`: number of empty slots in the gap.
- `d`: distance between current gap position and target cursor position.
- `k`: number of characters inserted or deleted.

| Operation | Cost |
|---|---:|
| Read logical string to output content | `O(n)` |
| Move gap by one position | `O(1)` |
| Move gap by distance `d` | `O(d)` |
| Insert `k` characters when gap is wide enough | `O(k)` |
| Backspace or delete-forward `k` characters at gap | `O(k)` |
| Delete range `[l,r)` after gap reaches `l` | `O(r-l)` to mark/adjust, besides move cost |
| Grow capacity | `O(n)` |

If the user types continuously at the same position, the gap already sits under the cursor and each single-character insertion takes only `O(1)` while space remains. When the gap fills up, growing capacity takes `O(n)`, yet with geometric growth, allocation cost is amortized over many insertions and insertion at the gap can be viewed as `O(1)` amortized.

Moving the cursor from the start of the text to the end can take `O(n)` because the gap must step across every character. A gap buffer optimizes local editing; it does not guarantee `O(1)` for arbitrary positional operations.

## 16. Memory and locality

A gap buffer uses one contiguous memory block of capacity `capacity`. The used portion is `n` characters; the rest is `g` empty slots:

\[
capacity=n+g.
\]

Advantages:

- Fewer node objects and pointers than tree structures.
- Contiguous data leverages cache locality during sequential reads.
- Local inserts/deletes do not allocate a node per character.

Trade-offs:

- Must reserve spare memory for the gap.
- When growing capacity, must copy the entire text.
- A single gap may not fit alternating edits across far-apart regions.

In Python, each character in a list is a reference to a string object; thus actual memory is much larger than a byte array or code-unit array in an editor written in a systems language. Code in this lesson prioritizes algorithmic clarity over the most memory-compact layout.

## 17. Unicode: “one character” can be counted in multiple ways

Modern text is not just ASCII. We must determine the unit that the gap buffer shifts:

- **Byte:** UTF-8 storage unit; one character can take multiple bytes.
- **Code unit:** e.g., UTF-16 uses one or two code units per code point.
- **Unicode code point:** a Unicode scalar/code value.
- **Grapheme cluster:** the unit closest to a user-perceived character; may consist of multiple code points.

For example, an accented letter can be represented by a precomposed code point or by a base letter plus combining mark. A family emoji can consist of multiple code points joined by Zero Width Joiners. If the cursor moves by grapheme cluster while the gap buffer counts bytes, an index mapping layer is needed so the cursor is never placed in the middle of an encoded sequence.

The Python code in this lesson iterates over strings by code point. It does not group grapheme clusters automatically. A user-facing editor needs to integrate a grapheme segmentation library/algorithm so backspace and left/right cursor movement behave as expected for visible characters.

## 18. Line metadata and text indexing

A gap buffer stores character content, but does not automatically answer every structural question about the text quickly, such as:

- Byte or code-point position of the start of line `k`.
- How long the current line is.
- Which line contains character position `p`.
- Total characters or lines in a large segment.

An editor can maintain additional metadata:

- An array of newline positions.
- A line-start index to convert from line number to offset.
- Character/line counters for regions.

If using just a line-start array, inserting or deleting a newline can require updating many subsequent offsets. When a document is large and edits are scattered, text segments can be stored in a **rope** or an augmented string tree. Each tree node can store the total number of characters and lines in its subtree; this metadata is updated after split, merge, or rotation to support offset/line access.

This is the connection to augmented trees: a tree storing strings can add subtree information to answer positional queries. A gap buffer remains useful for locally edited regions, though it does not replace all text-structure indices.

## 19. Comparing gap buffers with other string structures

| Structure | Insert/delete near current position | Edits at distant positions | Memory and characteristics |
|---|---:|---:|---|
| Dynamic array | Can be `O(n)` due to tail shifting | `O(n)` in worst case | Contiguous, `O(1)` index access |
| Gap buffer | `O(1)` at gap if space suffices | `O(d)` to move gap | One contiguous array, needs empty region |
| Linked list | `O(1)` if node/position already known | `O(n)` to locate position | Many nodes and pointers, slow index access |
| Piece table | Adding content usually only appends to add buffer and updates descriptors | Depends on piece-management structure | Keeps original buffer, add buffer, and reference segment list |
| Rope | Usually `O(log n)` to split/concat or edit by position | `O(log n)` with balanced tree | Tree of chunks with length metadata |
| Augmented string tree | Usually `O(log n)` in tree height | `O(log n)` for offset queries/edits if supported | Subtree metadata such as characters, bytes, or line counts |

Exact figures depend on implementation details. A piece table using a simple descriptor list can take `O(p)` to find/edit the `p`-th descriptor; when using a balanced tree over pieces, positional operations can be faster. Ropes can also use various tree variants and chunk sizes.

## 20. When is a gap buffer suitable?

A gap buffer is suitable when:

- The user mainly types and deletes around one active cursor.
- The text is medium or large, yet the editing pattern is local.
- A relatively simple, understandable structure with fast sequential access is desired.
- You want to avoid shifting the tail after every typed character.

A gap buffer is less suitable when:

- Multiple cursors edit far-apart regions alternately.
- The document is very large with continuous scattered edits.
- Many independent text segments need to be split/concatenated.
- Line/offset queries over a balanced index tree are needed.

In those cases, a piece table, rope, or augmented string tree may fit better. An editor can also combine approaches: use a gap buffer for the active typing region and a segment/tree structure for the rest.

## 21. Variants and optimizations

Several extension directions:

1. **Larger gap in edited region:** when moving the cursor, allocate a gap wide enough for expected typing.
2. **Geometric capacity growth:** reduce allocations and copies.
3. **Block moves:** use memory block copy/move instead of character-by-character loops when the environment allows and overlapping regions do not corrupt writes.
4. **Per-line gaps or multiple gaps:** can reduce cost for scattered edits at the price of more complex management.
5. **Combining with piece table:** use a gap buffer for the active segment while keeping old content in immutable buffers.
6. **Auxiliary metadata:** maintain newline or encoding info for faster offset conversion.

Block optimizations require special care when source and destination regions overlap. You must use an operation equivalent to `memmove`, not a naive copy assuming disjoint regions.

## 22. Common mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Treating gap as text content | Output string contains garbage characters | Concatenate prefix and suffix, skipping the gap |
| Incrementing only `gap_start` when moving gap left | Character order reverses or data is lost | Shift `gap_start`, `gap_end`, and corresponding characters |
| Moving gap right without copying suffix character | Loses first character of right part | Copy `buffer[gap_end]` to `buffer[gap_start]` before incrementing bounds |
| Inserting when gap lacks space | Writes past capacity | Call ensure/grow before writing |
| Growing capacity while placing suffix wrongly | Logical text changes order | Keep prefix at start, align suffix to end |
| Deleting without widening gap on the right side | Deletes wrong character or leaves stale characters visible | Backspace widens left; delete-forward widens right |
| Confusing logical index with physical index | Reads wrong slot after gap | Map indices across the two regions |
| Assuming every insert is `O(1)` | Underestimates gap move/grow costs | Account for `O(d)` and allocation cost |
| Not handling zero-width gap | Moving or inserting can fail | Move logical bounds and create gap before insert |
| Treating code points as visible characters | Incorrectly deletes combining marks or emoji | Handle grapheme clusters at the editor layer |
| Not updating line index | Line offsets after newlines become wrong | Update metadata or use a tree index |
| Assuming gap buffers excel at scattered edits | Moving the gap back and forth wastes time | Consider rope/piece table/string tree |

## 23. Applied exercises

**Exercise 1 — Representation.** The text `"ABCDE"` has a gap after two characters. Describe `gap_start`, `gap_end`, and the left/right parts.

**Hint:** Left part is `"AB"`, right part is `"CDE"`; gap width depends on remaining capacity.

**Exercise 2 — Invariant.** Why does logical length equal `gap_start + capacity - gap_end`?

**Hint:** It is the number of used slots in the left part plus the number of used slots in the right part.

**Exercise 3 — Moving left.** When the gap is after `"ABC"` and moves left by one position, which character moves to the right side?

**Hint:** `"C"` becomes the first character of the right part.

**Exercise 4 — Moving right.** When the gap is before `"CDE"` and moves right by two positions, which characters move to the left?

**Hint:** `"C"` then `"D"`.

**Exercise 5 — Insert.** The gap is already at position `p` with sufficient room. How much does inserting `k` characters cost?

**Hint:** `O(k)` to write the string; one character is `O(1)`.

**Exercise 6 — Backspace.** Why can backspace simply decrement `gap_start`?

**Hint:** The last character of the left part is absorbed into the gap and no longer belongs to the logical string.

**Exercise 7 — Delete range.** To delete `[l,r)`, why must the gap move to `l` first?

**Hint:** When the gap is at `l`, the range to delete starts immediately at the beginning of the right part; we only need to expand `gap_end`.

**Exercise 8 — Grow.** Why is the right part typically copied to the end of the new buffer when growing capacity?

**Hint:** To create a larger gap in the middle while preserving prefix/suffix order.

**Exercise 9 — Complexity.** How much can moving the cursor from the start to the end of a text of length `n` cost?

**Hint:** `O(n)` because the gap steps across every character.

**Exercise 10 — Unicode.** Why does a code point not necessarily correspond to a user-visible character?

**Hint:** Combining marks and compound emoji can consist of multiple code points forming one grapheme cluster.

**Exercise 11 — Choosing a structure.** What should an application that frequently edits many distant positions in a large document consider?

**Hint:** A piece table, rope, or augmented string tree instead of a single gap.

**Exercise 12 — Testing.** Compare `to_string()` after a sequence of insert, move, backspace, and delete-forward operations against a Python string oracle.

**Hint:** After each operation, check both the logical text and `check_invariants()`.

## 24. Checklist when implementing a gap buffer

Before putting a gap buffer into use, check:

1. **Representation:** does the buffer have two content regions and one gap region?
2. **Indices:** do `gap_start` and `gap_end` always stay within capacity?
3. **Cursor:** does the logical cursor position equal `gap_start`?
4. **Logical text:** does outputting content skip the gap region?
5. **Move left:** is the last character of prefix moved cleanly to suffix?
6. **Move right:** is the first character of suffix moved cleanly to prefix?
7. **Insert:** does the gap have enough room before writing?
8. **Delete:** do backspace and delete-forward widen the right side?
9. **Delete range:** is the gap moved to the start of the range before deletion?
10. **Resize:** do prefix/suffix preserve order on reallocation?
11. **Empty gap:** is the zero-width gap case handled?
12. **Complexity:** are gap-move and capacity-growth costs accounted for?
13. **Unicode:** is the index unit byte, code unit, code point, or grapheme?
14. **Metadata:** are newline/offset indices updated?
15. **Workload:** are edits mainly clustered around one position?
16. **Alternative:** if edits are scattered, have you considered a rope or piece table?

## 25. Summary

**A gap buffer stores text in an array with an empty region placed right at the cursor position.** Logical text is the part before the gap concatenated with the part after the gap. Insertion uses empty slots at the start of the gap; backspace and delete-forward expand the gap left or right. When the cursor moves, characters are shifted across the gap to preserve text order.

With the gap already in position, local insertion or deletion costs `O(1)` for a single character; inserting/deleting `k` characters costs `O(k)`. Moving the gap by distance `d` costs `O(d)`, while growing capacity costs `O(n)` but can be amortized using a geometric growth strategy. Thus, gap buffers suit edits focused around a single cursor and offer good locality.

A single gap is not optimal for many scattered edits. When offset/line queries or edits over large documents are required, a piece table, rope, or augmented string tree with subtree metadata may fit better. Clearly define the Unicode character unit and how line indices are maintained for a gap buffer to work properly in a real editor.
