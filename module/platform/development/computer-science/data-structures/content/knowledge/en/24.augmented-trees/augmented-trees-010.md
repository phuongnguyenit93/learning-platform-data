# Unrolled Linked Lists: Combining Contiguous Storage with Linking

An ordinary linked list allocates one node per element. This allows fast insertion or deletion once a pointer to the target position is known, but every element must carry extra pointer(s) and nodes are often scattered across memory. A dynamic array stores elements contiguously for good cache utilization, yet inserting or deleting in the middle requires shifting many elements.

An **unrolled linked list** combines both storage approaches: each linked node holds a small array of multiple contiguous elements; nodes are connected via previous/next pointers. Thus, the structure reduces the number of nodes and pointers compared to a linked list while keeping edits localized within a small array segment.

When a block becomes full, the structure splits it (split); when a block has too few elements, it can merge with an adjacent block (merge) or redistribute elements (redistribute). Block size B governs the trade-off between traversing blocks and shifting elements inside a single block.

This lesson belongs to the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose the right structure. This lesson explains unrolled linked lists, how they combine contiguous storage with linking, capacity invariants, split/merge/redistribute operations, a Python implementation, and how to speed up block lookup using an augmented index.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the memory and locality limitations of a one-node-per-element linked list.
2. Describe an unrolled linked list made of blocks containing small arrays and links between blocks.
3. State invariants on maximum capacity and minimum occupancy of blocks.
4. Implement traversal, indexed access, insertion, deletion, and append.
5. Explain when to split, merge, or redistribute.
6. Analyze costs in terms of block size B and element count n.
7. Compare unrolled linked lists with dynamic arrays, linked lists, and B-trees.
8. Explain the effect of block size on cache locality and pointer overhead.
9. Recognize the limits of finding a block by list traversal.
10. Describe how adding an index tree or subtree-size speeds up block lookup.

## 2. Idea: a small array inside each linked node

### 2.1. From linked list to unrolled linked list

A basic linked list stores one element per node:

~~~text
head
  |
  v
+------+    +------+    +------+
|  12  |--->|   7  |--->|  19  |---> None
+------+    +------+    +------+
~~~

Each node holds one value and at least one pointer. In a doubly linked list, each node usually has both prev and next.

An unrolled linked list packs multiple elements into one block:

~~~text
head
  |
  v
+--------------------+       +--------------------+       +--------------------+
| [12 | 7 | 19 | 4]   | <---> | [8 | 3 | 15 |   ]   | <---> | [6 | 2 | 11 | 9]   |
+--------------------+       +--------------------+       +--------------------+
       block 1                       block 2                       block 3
~~~

Each block holds a small array, while links connect only the blocks. If each block holds up to B elements, the node count drops from roughly n down to roughly n/B.

### 2.2. Why is it called combining contiguous storage with linking?

There are two levels of storage:

- **Inside a block:** elements sit in a contiguous array, accessible by local index.
- **Between blocks:** blocks are linked via pointers, so the entire list does not require a single contiguous memory allocation.

The structure exploits locality when traversing nearby elements, while still allowing blocks to be added or removed without reallocating a large array holding the entire list.

### 2.3. A concrete example

Suppose B = 4 and the list has 10 elements:

~~~text
[5, 8, 2, 9] <-> [1, 7, 4] <-> [6, 3, 10]
~~~

We have three blocks instead of ten separate nodes. To traverse the whole list, we go through the first block, read four elements, move to the next block and read three elements, and continue.

To find the element at index 6, we locate the block containing that position, then access the local index in that block's array.

## 3. Capacity and invariants

### 3.1. Block size

Let:

- n be the total number of elements.
- B be the maximum capacity of one block.
- m be the number of blocks.

Each block has at most B elements. In a balanced structure, blocks other than a sole block typically hold at least roughly B/2 elements.

We adopt the convention:

\[
min\_load=\left\lceil\frac{B}{2}\right\rceil.
\]

Thus, with multiple blocks:

\[
\left\lceil\frac{B}{2}\right\rceil
\le |block.items|\le B.
\]

The sole block in a list may contain fewer than min_load elements, as long as it has at least one element. An empty list has no blocks.

### 3.2. Structural invariants

An unrolled linked list must satisfy these conditions:

1. head.prev is always None.
2. tail.next is always None.
3. If A.next is B, then B.prev must be A.
4. If B.prev is A, then A.next must be B.
5. Every block is non-empty and does not exceed B elements.
6. If there are two or more blocks, every block has at least min_load elements after any operation completes.
7. Traversing blocks from head to tail must yield the exact element order of the list.
8. The total number of elements across all blocks must equal the list's size.
9. head and tail are both None when the list is empty; otherwise both exist.

These invariants help catch broken links, lost elements, or overloaded blocks after split/merge.

### 3.3. Why require a minimum load?

If many blocks were allowed to hold only one or two elements even when B is large, the number of blocks could approach n. Then we would lose the benefit of reducing link overhead.

The minimum occupancy threshold keeps the block count at O(n/B), ignoring boundary blocks and constants. When deletion makes a block too empty, we must rebalance it with an adjacent block.

## 4. Operations on blocks

### 4.1. Full traversal

Traversal starts at head, reading each block's array sequentially and following next.

~~~text
head -> [a b c d] -> [e f g] -> [h i j k] -> None
          read 4       read 3      read 4
~~~

Each element is read once, and each block is visited once. Time is O(n), same as traversing an array or linked list, yet elements within a block sit closer together.

### 4.2. Indexed access

To get the element at index i:

1. Check 0 ≤ i < n.
2. Walk across blocks, subtracting each block's element count from i.
3. When i is less than the current block's element count, the local position is found.
4. Return block.items[i].

Always starting from head takes O(m) block steps. We can start from whichever end is closer to the index, reducing the number of blocks traversed in practice.

### 4.3. Inserting within a block

If the block has free space, insert the element into the array at the local offset. Subsequent elements in the block must shift right.

Shifting cost is at most O(B), because a block has at most B elements.

If the block is already full, after insertion it has B+1 elements. We split the array into two parts, usually nearly equal:

~~~text
Before:
[ a | b | c | d ]

Insert x:
[ a | b | x | c | d ]     (B+1 elements)

After split:
[ a | b ] <-> [ x | c | d ]
~~~

Both new blocks have sizes not exceeding B and at least min_load under the halving rule.

### 4.4. Deleting within a block

Deleting an element from the local array requires shifting trailing elements left, at most O(B).

If the block still has at least min_load elements, no link changes are needed.

If the block drops below min_load, inspect an adjacent block:

- **Merge:** if the combined element count of the two blocks does not exceed B, merge them into one block and unlink the removed block.
- **Redistribute:** if the total exceeds B, temporarily combine the elements and split them again into two nearly balanced blocks.

~~~text
Before rebalancing:
[ a ] <-> [ b | c | d | e ]

Total = 5, capacity B = 4
Cannot merge into one block.

Redistribute:
[ a | b ] <-> [ c | d | e ]
~~~

If the total is only three elements with B = 4:

~~~text
[ a ] <-> [ b | c ]

Merge:
[ a | b | c ]
~~~

### 4.5. Why is rebalancing with a single neighbor sufficient?

Suppose all other blocks satisfy min_load. When a block underflows:

- If merged with a neighbor, the resulting block has at least min_load because the neighbor already met the threshold.
- If unable to merge because the sum exceeds B, splitting the total roughly in half creates two blocks meeting min_load and not exceeding B.

Hence a single merge or redistribute suffices to restore the local invariant.

## 5. Illustrative Python implementation

The implementation below uses a doubly linked list of blocks. Each block holds a Python list with maximum logical capacity B. The structure supports append, get, set, insert, and delete by index.

~~~python
class _Block:
    __slots__ = ("items", "prev", "next")

    def __init__(self, items=None):
        self.items = list(items) if items is not None else []
        self.prev = None
        self.next = None


class UnrolledLinkedList:
    def __init__(self, block_size=32):
        if not isinstance(block_size, int) or block_size < 2:
            raise ValueError("block_size must be an integer >= 2")

        self.block_size = block_size
        self.min_load = (block_size + 1) // 2
        self.head = None
        self.tail = None
        self.size = 0

    def __len__(self):
        return self.size

    def __iter__(self):
        block = self.head
        while block is not None:
            yield from block.items
            block = block.next

    def to_list(self):
        return list(self)

    def _insert_after(self, block, new_block):
        new_block.prev = block
        new_block.next = block.next

        if block.next is not None:
            block.next.prev = new_block
        else:
            self.tail = new_block

        block.next = new_block

    def _unlink(self, block):
        if block.prev is not None:
            block.prev.next = block.next
        else:
            self.head = block.next

        if block.next is not None:
            block.next.prev = block.prev
        else:
            self.tail = block.prev

        block.prev = None
        block.next = None

    def _split(self, block):
        middle = len(block.items) // 2
        right_items = block.items[middle:]
        block.items = block.items[:middle]

        right_block = _Block(right_items)
        self._insert_after(block, right_block)

    def _locate(self, index):
        """Find block and offset for valid index 0 <= index < size."""
        if index < self.size // 2:
            block = self.head
            offset = index

            while offset >= len(block.items):
                offset -= len(block.items)
                block = block.next

            return block, offset

        block = self.tail
        reverse_offset = self.size - 1 - index

        while reverse_offset >= len(block.items):
            reverse_offset -= len(block.items)
            block = block.prev

        offset = len(block.items) - 1 - reverse_offset
        return block, offset

    def append(self, value):
        if self.tail is None:
            self.head = self.tail = _Block([value])
        else:
            self.tail.items.append(value)

            if len(self.tail.items) > self.block_size:
                self._split(self.tail)

        self.size += 1

    def get(self, index):
        if not 0 <= index < self.size:
            raise IndexError("index outside list")

        block, offset = self._locate(index)
        return block.items[offset]

    def set(self, index, value):
        if not 0 <= index < self.size:
            raise IndexError("index outside list")

        block, offset = self._locate(index)
        block.items[offset] = value

    def insert(self, index, value):
        if not 0 <= index <= self.size:
            raise IndexError("index outside list")

        if index == self.size:
            self.append(value)
            return

        block, offset = self._locate(index)
        block.items.insert(offset, value)
        self.size += 1

        if len(block.items) > self.block_size:
            self._split(block)

    def _rebalance(self, block):
        if block.next is not None:
            neighbor = block.next
            combined = block.items + neighbor.items

            if len(combined) <= self.block_size:
                block.items = combined
                self._unlink(neighbor)
            else:
                middle = len(combined) // 2
                block.items = combined[:middle]
                neighbor.items = combined[middle:]
            return

        neighbor = block.prev
        combined = neighbor.items + block.items

        if len(combined) <= self.block_size:
            neighbor.items = combined
            self._unlink(block)
        else:
            middle = len(combined) // 2
            neighbor.items = combined[:middle]
            block.items = combined[middle:]

    def delete(self, index):
        if not 0 <= index < self.size:
            raise IndexError("index outside list")

        block, offset = self._locate(index)
        value = block.items.pop(offset)
        self.size -= 1

        if self.size == 0:
            self.head = None
            self.tail = None
            return value

        has_neighbor = block.prev is not None or block.next is not None
        if has_neighbor and len(block.items) < self.min_load:
            self._rebalance(block)

        return value

    def check_invariants(self):
        if self.size == 0:
            assert self.head is None
            assert self.tail is None
            return True

        assert self.head is not None
        assert self.tail is not None
        assert self.head.prev is None
        assert self.tail.next is None

        blocks = []
        total = 0
        previous = None
        block = self.head

        while block is not None:
            assert block.prev is previous
            assert 1 <= len(block.items) <= self.block_size

            blocks.append(block)
            total += len(block.items)
            previous = block
            block = block.next

        assert previous is self.tail
        assert total == self.size

        if len(blocks) > 1:
            for block in blocks:
                assert len(block.items) >= self.min_load

        return True
~~~

### 5.1. Usage example

~~~python
items = UnrolledLinkedList(block_size=4)

for value in [10, 20, 30, 40, 50, 60, 70, 80, 90]:
    items.append(value)

assert items.to_list() == [10, 20, 30, 40, 50, 60, 70, 80, 90]
assert items.check_invariants()

items.insert(4, 45)
assert items.get(4) == 45

items.set(0, 5)
assert items.get(0) == 5

removed = items.delete(4)
assert removed == 45
assert items.check_invariants()
~~~

### 5.2. Testing merge and redistribute

The following two cases illustrate how occupancy is restored after deletion:

~~~python
merge_case = UnrolledLinkedList(block_size=4)
for value in range(5):
    merge_case.append(value)

# Initial two blocks: [0, 1] and [2, 3, 4].
merge_case.delete(0)
assert merge_case.head.items == [1, 2, 3, 4]
assert merge_case.head is merge_case.tail
assert merge_case.check_invariants()

redistribute_case = UnrolledLinkedList(block_size=4)
for value in range(8):
    redistribute_case.append(value)

# Initial blocks: [0, 1], [2, 3], [4, 5, 6, 7].
redistribute_case.delete(2)
assert redistribute_case.head.next.items == [3, 4]
assert redistribute_case.tail.items == [5, 6, 7]
assert redistribute_case.check_invariants()
~~~

In the first example, the sum after combining equals B, so the two blocks become one. In the second example, the sum after combining is B+1, so it must be split back into two blocks.

### 5.3. Inspecting blocks

We can print blocks to observe how split and merge behave:

~~~python
def show_blocks(sequence):
    block = sequence.head
    result = []

    while block is not None:
        result.append(block.items[:])
        block = block.next

    return result


sequence = UnrolledLinkedList(block_size=4)
for value in range(9):
    sequence.append(value)

print(show_blocks(sequence))
~~~

A valid partition might be:

~~~text
[[0, 1], [2, 3], [4, 5], [6, 7, 8]]
~~~

Block boundaries may differ depending on operation order, yet element order and capacity invariants must always hold.

## 6. Complexity analysis

Let n be the number of elements, B be block capacity, and m be the number of blocks. When blocks are at least roughly half full:

\[
m=O\left(\frac{n}{B}+1\right).
\]

### 6.1. Complexity table

| Operation | Complexity for block list |
| --- | --- |
| Full traversal | O(n) |
| Locate block by index | O(m), i.e., O(n/B + 1) |
| Get/set element by index | O(n/B + 1) |
| Insert at index | O(n/B + B) |
| Delete at index | O(n/B + B) |
| Append at end (append-only sequence) | O(1) amortized for fixed B; single split can take O(B) |
| Find value by scan | O(n) |

Finding a block can start from head or tail, yet in the worst case it still steps through O(m) blocks. Insert/delete also needs to shift at most O(B) elements within a block and may split, merge, or redistribute.

### 6.2. Why can append be O(1) amortized?

Append accesses tail directly. Most calls just append one element to the last block's Python list. The amortized bound below applies to an append-only sequence; if interleaved deletions cause the last block to repeatedly merge and re-split, the same argument cannot be applied directly to the mixed operation sequence.

When a block exceeds B, it splits into two blocks. Splitting takes O(B), yet after splitting, the last block contains roughly B/2 elements; a number of appends proportional to B is needed before it fills up again. Thus split cost is amortized over many appends, giving O(1) amortized on an append-only sequence when B is kept fixed.

If B is treated as an input variable and you want exact cost in terms of B, an individual split still costs O(B).

### 6.3. How to choose B?

There are two cost components for indexed access/insert/delete:

\[
O\left(\frac{n}{B}+B\right).
\]

- Small B: many blocks, costly link traversal.
- Large B: fewer blocks, yet local insert/delete shifts more elements.

If both components are modeled with equal weight, choosing B near \(\sqrt n\) balances them and yields an O(√n) bound. In real implementations, B is usually chosen based on object size, cache line, allocation cost, and workload; it does not necessarily have to vary with √n.

### 6.4. Memory

An unrolled linked list stores n elements and roughly O(n/B + 1) block nodes:

\[
O\left(n+\frac{n}{B}+1\right)=O(n)
\]

for B ≥ 2.

Compared to a one-node-per-element linked list, the number of pointer-carrying nodes drops by about a factor of B. However, the Python list inside each block still has overhead and spare capacity; actual numbers depend on runtime and element type.

## 7. Locality and practical performance

### 7.1. Locality within a block

When traversing a block, elements are stored in a contiguous array slice. The CPU can load neighboring data into cache, reducing pointer-chasing cost compared to a linked list where every node sits elsewhere in memory.

~~~text
Linked list:
node -> node -> node -> node -> node
          each step can jump to another memory region

Unrolled list:
block [a b c d] -> block [e f g h]
       sequential read    sequential read
~~~

### 7.2. Not a globally contiguous list

An unrolled linked list does not have a single contiguous array holding all elements. Links between blocks can still jump to different memory regions. The structure only increases locality within each block and reduces the number of pointer jumps.

### 7.3. When is it beneficial?

- Frequent sequential traversal.
- Frequent local inserts/deletes.
- Large lists where a pure linked list has high pointer overhead.
- Cannot or do not want to shift all elements like a dynamic array.
- Operations often occur around one position or neighborhood.

### 7.4. When is it not beneficial?

- O(1) random access like an array is needed.
- O(1) insert/delete when already holding an iterator to the exact element; a pure linked list may fit better.
- Lists small enough that block management overhead outweighs benefits.
- Data needs a single contiguous region to pass to a native API.
- Very frequent indexed lookups without a block-level index.

## 8. Accelerating block lookup with an augmented structure

### 8.1. Limitation of a pure block list

In the implementation above, finding an element by index i requires counting elements across blocks from the head or tail. The O(m) cost still grows with the number of blocks.

If an application calls get/insert/delete by index very frequently, walking links can become a bottleneck.

### 8.2. Storing subtree element counts

Blocks can be placed in a balanced search tree. Each node of the tree represents a block and stores:

- Current block size.
- Total elements in the left subtree.
- Total elements in the right subtree.
- Tree links and balancing metadata.

To locate index i:

1. Compare i with the total elements in the left subtree.
2. If i is smaller than that total, go left.
3. If i falls after the left subtree yet inside the current block, access the local element.
4. If i falls after the current block, subtract the left element count and current block size, then go right.

This is **subtree size augmentation** used to locate blocks by rank.

### 8.3. Complexity with an index tree

If a balanced index tree has m blocks:

- Locate block: O(log m).
- Access element inside block: O(1).
- Local insert/delete: O(B), plus O(log m) tree update cost.
- Block split/merge: add or remove one node in the tree, still O(log m) if the tree supports balanced updates.

Then indexed insert/delete can achieve:

\[
O(\log(n/B)+B).
\]

This structure is more complex because every split/merge must update both the linked list and the index tree. Block order in the list and block order in the tree must stay synchronized.

### 8.4. Related structures

The idea of storing blocks along with element-count metadata also appears in:

- B-trees and B+ trees.
- Ropes used for text.
- Finger trees or sequence trees.
- Balanced trees with subtree size.
- Certain page-based storage structures.

A pure unrolled linked list is a simple foundation; when fast rank-based lookup is needed, the block level can be augmented with a tree.

## 9. Comparison with other sequential structures

| Criterion | Dynamic array | Linked list | Unrolled linked list | B-tree/sequence tree |
| --- | --- | --- | --- | --- |
| Storage | One dynamic array | One node per element | One small array per block | Nodes hold multiple keys/children |
| Indexed access | O(1) | O(n) | O(n/B) without index | O(log n) depending on structure |
| Middle insert/delete | O(n) shifting | O(1) given node | O(n/B+B) | Usually O(log n) |
| Sequential traversal | O(n), good locality | O(n), pointer chasing | O(n), per-block locality | O(n) |
| Link overhead | Low | High | Moderate/lower than pure list | Depends on node |
| Allocation | Can resize large array | Per node | Per block | Per node/page |

The bounds in the table assume a linked list already holds a pointer to the target node and B is block size. A pure unrolled linked list has no rank index, so indexed access still must locate the block.

### 9.1. Compared to a dynamic array

A dynamic array has O(1) indexed access and very good locality. Yet inserting at the start or middle must shift O(n) elements. An unrolled list limits shifting to a single block and only changes a few links on split/merge.

### 9.2. Compared to a linked list

A linked list can insert/delete in O(1) once the node is known. Yet finding a node by index takes O(n), and each element needs its own node. An unrolled list reduces node count and improves locality, in exchange for shifting elements within a block and potentially rebalancing.

### 9.3. Compared to a B-tree

A B-tree also groups multiple keys/children into one node to reduce height and leverage pages/cache. However, a B-tree maintains a multi-way tree structure, usually with stricter balancing rules. A pure unrolled linked list only links blocks sequentially; fast indexed lookup requires adding an index tree or metadata.

## 10. Use cases

### 10.1. Text buffers and ropes

A text structure can store character segments inside blocks. Local insertion or deletion only shifts characters within one block and adjusts adjacent block links. For very large texts with edits at many positions, a rope or sequence tree can extend this idea with length-based indexing.

### 10.2. Double-ended queues or lists

If a workload mainly adds/removes at the front or back, blocks reduce node count and improve locality. However, a dedicated deque is usually simpler if middle insertion is not needed.

### 10.3. Page-based storage

A data page can hold many contiguous records; pages are linked or indexed by a tree. This model is close to how block storage and B-trees organize data.

### 10.4. Large element lists with local updates

When elements are small and many operations happen near each other, blocks reduce per-node management overhead. If lookup by value is needed, linear scan or an additional index is still required.

## 11. Common mistakes

**Mistake 1 — Letting a block exceed capacity B.** Every insertion must check for overflow and split when needed.

**Mistake 2 — Not maintaining minimum occupancy.** Repeated deletions can create many tiny blocks, increasing link count and hurting locality.

**Mistake 3 — Splitting too unevenly.** Dividing B+1 elements into two nearly equal halves leaves room in both blocks for subsequent updates.

**Mistake 4 — Merging when total elements exceed B.** Must redistribute when elements cannot fit in one block.

**Mistake 5 — Forgetting to update prev/next on both sides.** One wrong link can keep forward traversal working while breaking backward traversal, or drop a block from the list.

**Mistake 6 — Forgetting to update head or tail.** Removing the first/last block must update the corresponding pointer.

**Mistake 7 — Not updating total size.** size must equal the total number of elements across all blocks.

**Mistake 8 — Confusing global index with local offset.** When stepping past a block, subtract that block's exact element count.

**Mistake 9 — Checking only the recently edited block.** Verify both links and occupancy of the entire list in tests/debugging.

**Mistake 10 — Choosing B too small.** Block count and pointer traversal steps increase.

**Mistake 11 — Choosing B too large.** In-block insertions/deletions must shift many elements.

**Mistake 12 — Expecting O(1) indexed access.** A pure unrolled linked list still has to locate the block; an index tree is needed for O(log m).

**Mistake 13 — Treating a block list as a globally contiguous array.** Only elements within the same block are contiguous; blocks are linked.

**Mistake 14 — Mutating the list during iteration without an iterator contract.** Split/merge can change the next node; the API must specify whether iterators stay valid after mutation.

## 12. Applied exercises with answers

Suppose B = 4, min_load = 2, and the initial list consists of:

~~~text
[1, 2, 3] <-> [4, 5, 6, 7]
~~~

### Exercise 1 — Block count

How many blocks does the list have?

**Answer:** 2 blocks.

### Exercise 2 — Capacity

How many elements at most can one block hold?

**Answer:** 4 elements.

### Exercise 3 — Inserting into a full vs. non-full block

Insert 8 at the end of the second block. What happens?

**Answer:** The block has 5 elements, exceeding B, so it splits into two nearly equal blocks.

### Exercise 4 — Inserting at a boundary

Insert x at global index 3. Does the new element appear before or after the old element at index 3?

**Answer:** Before the old element at index 3; local offset is 0 of the second block.

### Exercise 5 — Deletion and underflow

A block holds [4,5]; delete 4. How many elements remain in the block?

**Answer:** One element, below min_load = 2, so it must rebalance if an adjacent block exists.

### Exercise 6 — Merge

An underflowing block has one element and its neighbor has [1,2]. The combined sum does not exceed B. What should be done?

**Answer:** Merge into one block and unlink the removed block.

### Exercise 7 — Redistribute

Two blocks have 5 elements in total and B = 4. Can they merge?

**Answer:** No. They must redistribute into two blocks, e.g., 2 and 3 elements.

### Exercise 8 — Block count

With n = 1,000 and B = 20, approximately how many blocks are there when balanced?

**Answer:** Around 50 blocks, ignoring boundary differences.

### Exercise 9 — Indexed lookup

Without an index tree, what is the complexity of locating a block by index?

**Answer:** O(m), where m is the number of blocks; approximately O(n/B).

### Exercise 10 — Middle insertion

Why does indexed insertion cost O(n/B+B)?

**Answer:** Locating the block takes O(n/B); shifting within the block and local rebalancing take O(B).

### Exercise 11 — Locality

Where does the locality benefit of an unrolled linked list come from?

**Answer:** Elements in the same block sit contiguously in a small array, reducing pointer jumps during traversal.

### Exercise 12 — Compared to linked list

Why does an unrolled list usually need fewer nodes than a basic linked list?

**Answer:** Each node holds multiple elements instead of a single element.

### Exercise 13 — Speeding up indexing

To locate a block by index in O(log m), what extra information can be added?

**Answer:** A balanced tree storing subtree size or total element counts in subtrees.

### Exercise 14 — Choosing a structure

An application needs very frequent O(1) random index access and few middle insertions. Which structure fits better?

**Answer:** A dynamic array usually fits better because indexed access is directly O(1).

## 13. Workflow for choosing block size and structure

Before implementing, determine:

1. **Data size:** what is the expected n?
2. **Indexed access frequency:** do get/set dominate the workload?
3. **Update frequency:** are insertions/deletions at the front, back, or middle?
4. **Degree of locality:** do operations often happen near the previous position?
5. **Element size:** are elements small numbers, large objects, or strings?
6. **Block size B:** balance block count against in-block shifting cost.
7. **Occupancy:** use min_load around B/2 to prevent overly sparse blocks.
8. **Block index:** is a tree storing subtree size needed for fast rank-based lookup?
9. **Iterators:** specify behavior on split/merge during traversal.
10. **Benchmark:** measure real workloads across several B values instead of relying solely on Big-O.

Rules of thumb:

- Choose a **dynamic array** if O(1) indexed access and sequential traversal are primary.
- Choose a **linked list** if you already hold nodes/iterators and need O(1) splice or removal without frequent indexed access.
- Choose an **unrolled linked list** to reduce node overhead, increase locality, and accept link-based block lookup.
- Choose an **unrolled list + index tree** if faster rank-based operations are needed while keeping block-based storage.
- Choose a **B-tree/rope/sequence tree** for multi-level structures, large data, and positional updates with a balanced index.

## 14. Summary

An **unrolled linked list** stores multiple contiguous elements in each block and connects blocks with pointers. The structure combines the locality of small arrays with the ability of linked lists to add/remove blocks.

With block size B, the block count stays around O(n/B) by splitting on overflow and merging/redistributing on underflow. Full traversal takes O(n); locating a block by index in a pure list takes O(n/B); indexed insertion/deletion takes O(n/B+B) due to locating the block and shifting local elements. Append can be O(1) amortized when accessing tail directly with fixed B.

If fast rank-based access is needed, add an index tree storing subtree size to locate blocks in O(log(n/B)). This increases complexity because the block list and index tree must always stay synchronized.

Remember three key points: **small arrays inside blocks, links between blocks, and split/merge to maintain balanced capacity**. Choose B according to workload and measure real performance; unrolled lists are helpful when balancing locality with local updates.
