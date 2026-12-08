# Concatenating, Splitting, and Splicing Node Ranges Between Lists

Suppose a system manages pending tasks. When moving a group of tasks from queue A to queue B, do we have to copy every task and then delete the old copies? If the lists are stored as **linked nodes**, in many cases we only need to update a few links to transfer an entire segment of nodes to another location. The objects inside the nodes do not need to be copied or recreated.

This lesson belongs to the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, cultivating thinking about invariants, operations, and time/memory costs to select the right structure for a problem. Here we focus on three groups of operations on linked lists: **concatenating lists**, **splitting a list**, and **transferring a node range** (*splicing*).

After this lesson, you can:

- Distinguish concatenation by **relinking existing nodes** from concatenation by **copying values**.
- Design concatenation and splitting operations for a singly linked list with `head`, `tail`, and `size`.
- Describe how to move a contiguous range of nodes between two lists, or to another position within the same list.
- Maintain invariants on links, head/tail, element count, node lifetimes, and ownership.
- Analyze when an operation requires only `O(1)` pointer assignments, and when locating boundaries or counting nodes makes total time `O(k)` or `O(n)`.
- Use `std::list::splice` semantics properly in C++ and recognize hazardous cases like overlapping ranges or references to deleted nodes.

## 1. Why Are Linked Lists Suited for Connecting and Moving Nodes?

In a **singly linked list**, each node holds a value and a `next` link to the following node:

```text
head
 ↓
[A | next] -> [B | next] -> [C | null]
                             ↑
                            tail
```

Nodes do not need to reside contiguously in memory. Therefore, to append a chain of nodes after `C`, we can modify `C.next` instead of shifting all elements as when inserting into the middle of an array.

In a **doubly linked list**, each node has both `prev` and `next`:

```text
head                              tail
 ↓                                 ↓
[A] <-> [B] <-> [C] <-> [D]
```

Thanks to bidirectional links, once holding references to boundary nodes, we can detach or attach a range using a constant number of pointer assignments. Keep in mind, however: **finding the `i`-th position in a standard linked list still takes `O(i)` traversal steps**.

Two ways to perform a seemingly similar operation:

| Approach | Nature | Consequence |
| --- | --- | --- |
| **Copying elements** | Creates new nodes in destination, copies values from source | Extra allocation and copying; source nodes remain until deleted |
| **Node transfer / splice** | Unlinks old connections and relinks those exact nodes into destination | No per-element node allocation; **node identity** is preserved within contract scope |

For example, if `B` is a node holding a task with internal state, moving node `B` itself avoids creating a copy of the task. However, this also demands strict management of node **ownership**, **position**, and **lifetime**.

## 2. State Specification and Pre-Operation Invariants

For consistent analysis, first consider an **acyclic** singly linked list with three fields:

- `head`: first node, or `None` when empty.
- `tail`: last node, or `None` when empty.
- `size`: current node count.

Invariants that must hold at every public observation point after an operation completes:

1. `size >= 0`, and `size == 0` if and only if `head is None` and `tail is None`.
2. If non-empty, following `next` from `head` visits **exactly `size` distinct nodes**, then reaches `None`.
3. If non-empty, `tail` is the last node reachable from `head` and `tail.next is None`.
4. For two lists with independent node ownership, **a node must not simultaneously belong to both**. Moving nodes must simultaneously remove them from the source and add them to the destination.
5. If the operation promises to preserve relative order of the moved range, links inside the range must not be reversed or reordered.

For a doubly linked list, add:

- For adjacent nodes `x` and `y`: if `x.next is y`, then `y.prev is x`.
- Links at both ends must agree with the `head/tail` convention or with **sentinel nodes**.

Example of a doubly linked list using sentinels at both ends:

```text
[HEAD] <-> [A] <-> [B] <-> [C] <-> [TAIL]
```

The two sentinels are not data elements; an empty list has `HEAD.next = TAIL` and `TAIL.prev = HEAD`. This eliminates many `None`-check branches in pointer-linking formulas.

**Important boundary:** all node-linking diagrams below assume each list has a valid owner and no unexpected shared links. If two lists already point into a shared node segment, ordinary concatenation can create cycles or lead to freeing a node twice under manual memory management.

## 3. Concatenating Two Lists: Appending All of Source to Destination

Let the destination list be `A` and the source list be `B`. Define:

`concat(A, B)`: moves all nodes currently belonging to `B` to the **end of `A`**, preserving the order of each list; afterward, `B` is empty.

Example:

```text
Before:
A: head -> [1] -> [2] -> [3] -> null   tail = 3, size = 3
B: head -> [4] -> [5] -> null          tail = 5, size = 2

After concat(A, B):
A: head -> [1] -> [2] -> [3] -> [4] -> [5] -> null
                                            tail = 5, size = 5
B: head = null, tail = null, size = 0
```

### 3.1. Linking Formula

When both lists are non-empty:

```text
A.tail.next = B.head
A.tail      = B.tail
A.size      = A.size + B.size

B.head = null
B.tail = null
B.size = 0
```

Edge cases must be handled separately:

| Input state | Expected result |
| --- | --- |
| `B` empty | `A` unchanged, `B` remains empty |
| `A` empty, `B` non-empty | Move `B`'s `head` and `tail` to `A` |
| Both empty | Both remain empty |
| `A` and `B` are **the exact same object** | Under a "move nodes without copying" contract, reject or explicitly specify as invalid |

When `tail` and `size` are already maintained, the number of pointer/metadata assignments to concatenate is **`O(1)`**, independent of node count. If a singly linked list **does not store `tail`**, it must walk from `head` to the end of `A`, taking `O(|A|)`. If `size` is missing yet accurate size maintenance is required, counting nodes can cost `O(|B|)`.

Node-transfer concatenation differs from an expression creating a **new list** containing copies of `A` and `B`. Copying can take `Θ(|A|+|B|)` time and new node memory; node-transfer concatenation can keep auxiliary memory at `O(1)`.

## 4. Splitting a List at a Boundary

Define `split_at(L, k)`: keep the **first `k` nodes** in `L`, and return a new list containing all remaining nodes, for `0 <= k <= size`.

```text
Initially:
L: [A] -> [B] -> [C] -> [D] -> [E] -> null   size = 5

split_at(L, 3):
L:      [A] -> [B] -> [C] -> null             size = 3
suffix: [D] -> [E] -> null                    size = 2
```

To split at `k` in a singly linked list, we need node `before` at position `k-1` (when `0 < k < size`). Then:

```text
suffix.head = before.next
suffix.tail = L.tail
suffix.size = L.size - k

before.next = null
L.tail      = before
L.size      = k
```

`L.head` does not change. Both lists end with `null` and no longer share nodes.

### 4.1. Two Boundary Cases

- **`k = 0`:** move all `head/tail/size` to the returned list; set `L` empty.
- **`k = size`:** returned list is empty; `L` stays unchanged.

Never access `before.next` when `k = 0`, and never assume a next node exists when `k = size`.

### 4.2. Actual Cost of Splitting

If only **index `k`** is known, traversing from `head` to find the boundary node takes `O(k)` time and `O(1)` auxiliary memory. Once the `before` pointer is available **and the element counts on each side are known**, detaching and assigning `head/tail/size` takes `O(1)` operations.

The condition "element counts are known" must not be overlooked: if an API splits by pointer while both lists always maintain accurate `size`, it may have to walk and count nodes on one side. Thus **`O(1)` for relinking pointers** does not automatically equal **`O(1)` for the entire API call**.

## 5. Moving a Contiguous Range Between Two Singly Linked Lists

Consider two lists with no shared nodes:

```text
Source S: [A] -> [B] -> [C] -> [D] -> [E] -> null
Dest   T: [X] -> [Y] -> [Z] -> null
```

We want to move the range **`[B, C]`** from `S` to right after node `X` in `T`. Result:

```text
Source S: [A] -> [D] -> [E] -> null
Dest   T: [X] -> [B] -> [C] -> [Y] -> [Z] -> null
```

This does not copy `B` or `C`. Suppose we already have:

- `before_first = A`: node immediately before the range to detach, in source.
- `first = B`, `last = C`: the two ends of the range to move.
- `after_last = D`: node immediately after the range.
- `dest_before = X`, `dest_after = Y`: insertion position in destination.

### 5.1. Detach the Range Then Reattach It

**Step 1 — Capture all boundaries before modifying links.**

```text
first       = before_first.next
after_last  = last.next
dest_after  = dest_before.next
```

**Step 2 — Detach the range from source.**

```text
before_first.next = after_last
```

**Step 3 — Splice the range into destination.**

```text
dest_before.next = first
last.next        = dest_after
```

Finally update `head`, `tail`, and `size` if range boundaries touch list ends. In the example, both lists have nodes before and after the splice, so `head/tail` can remain unchanged while sizes change:

```text
S.size -= 2
T.size += 2
```

**Why save `after_last` and `dest_after` first?** Once a link is reassigned, the original structure may no longer have a path to find boundary positions the old way. Saving the needed markers prevents misplacing the remainder of a list.

### 5.2. Inserting at Front, Back, or Moving Everything

The example above used nodes preceding the range and insertion site. If the moved range starts at `head`, the list can use a **dummy head** as `before_first`. If inserting at the front of destination, use destination's dummy head as `dest_before`. Without sentinels, `head` must be reassigned directly.

If the range includes the source's `tail`, the new `tail` is the node right before the range; if all source nodes move, both source `head` and `tail` must become `None`. If inserting at the back of destination, destination's `tail` must become `last`.

The contract should handle an **empty range** explicitly: moving `0` nodes is a no-op. Without establishing that rule first, code might dereference a nonexistent `first` pointer.

### 5.3. Moving a Range Within the Same List

A similar idea moves a range inside **one** list:

```text
Initially: A -> B -> C -> D -> E -> F
Move [B, C] after E:
Result:    A -> D -> E -> B -> C -> F
```

The danger is that **the destination position must not lie inside the range being moved**. If `dest_before = B` or `C`, direct assignments can create cycles, drop nodes, or break structural invariants. A safe API should reject overlapping cases, or define special no-op cases explicitly.

When operating within a single list, total `size` **does not change**; across two distinct lists, add/subtract the exact number of moved nodes. If the API verifies that the destination is outside the range by scanning the range, that check itself can take `O(k)`.

## 6. Doubly Linked Lists: Four-Boundary Splice Formula

With a sentinel-based doubly linked list, detaching and attaching a range is simpler to write because both preceding and following nodes are known via `prev/next`.

Operation specification:

`move_before(position, first, last_exclusive)`

moves every node in the half-open range `[first, last_exclusive)` to **immediately before `position`**, preserving order. Assumptions:

- `first` to `last_exclusive` must be a valid range in source.
- `position` is a valid position in destination (may be the `TAIL` sentinel).
- If moving within the same list, `position` does not lie inside the moved range; the case `position == last_exclusive` can be defined as a no-op.
- The two lists do not share nodes outside this transfer, and memory managers allow ownership transfer.

Let `before = first.prev` and `last = last_exclusive.prev`, where `last` is the last node **being moved**.

**Detach:**

```text
before.next         = last_exclusive
last_exclusive.prev = before
```

**Attach right before `position`:**

```text
left = position.prev

left.next       = first
first.prev      = left
last.next       = position
position.prev   = last
```

Link diagram:

```text
Source before: [P] <-> [B] <-> [C] <-> [Q]
                       first    last_exclusive = Q
Source after:  [P] <-> [Q]

Dest before:   [X] <-> [Y]
Dest after:    [X] <-> [B] <-> [C] <-> [Y]
```

When markers are known and no traversal is needed to count or validate, the pointer assignments required take **`O(1)`**, regardless of whether the range holds two or two million nodes. **Locating the markers** and **updating sizes**, however, can increase total cost depending on the design.

### 6.1. Do Not Misread Half-Open Boundaries

The range `[first, last_exclusive)` **includes `first` but excludes `last_exclusive`**. When `first == last_exclusive`, the range is empty; never read `last_exclusive.prev` as if it were inside the range and splice using the non-empty formula.

If an API uses a **closed** range `[first,last]`, finding `after_last` and checking emptiness differ. Agree on a single convention before implementing, especially when porting between C++ libraries and custom pointer code.

## 7. Python Example: Concatenating, Splitting, and Moving a Prefix Using Existing Nodes

Python's built-in `list` is a dynamic array, so to demonstrate true **node transfer**, let us build a custom singly linked list. The code below neither copies nor allocates nodes during `concat`, `split_at`, or `move_prefix_to_end`; only `append` creates new nodes.

```python
class Node:
    def __init__(self, value: int) -> None:
        self.value = value
        self.next: Node | None = None


class Chain:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> None:
        node = Node(value)
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1

    def concat(self, other: "Chain") -> None:
        """Move all nodes from other to the end of self."""
        if self is other:
            raise ValueError("Cannot concatenate a list with itself")
        if other.head is None:
            return

        if self.tail is None:
            self.head = other.head
        else:
            self.tail.next = other.head
        self.tail = other.tail
        self.size += other.size

        other.head = None
        other.tail = None
        other.size = 0

    def split_at(self, k: int) -> "Chain":
        """Keep first k nodes; return a list containing the remaining nodes."""
        if not 0 <= k <= self.size:
            raise IndexError("Split position out of list bounds")

        suffix = Chain()
        if k == self.size:
            return suffix
        if k == 0:
            suffix.head = self.head
            suffix.tail = self.tail
            suffix.size = self.size
            self.head = self.tail = None
            self.size = 0
            return suffix

        before = self.head
        assert before is not None
        for _ in range(k - 1):
            assert before.next is not None
            before = before.next

        suffix.head = before.next
        suffix.tail = self.tail
        suffix.size = self.size - k
        before.next = None
        self.tail = before
        self.size = k
        return suffix

    def move_prefix_to_end(self, dest: "Chain", k: int) -> None:
        """Move the first k nodes of self to the end of dest."""
        if self is dest:
            raise ValueError("This example only accepts two distinct lists")
        if not 0 <= k <= self.size:
            raise IndexError("Invalid number of nodes to move")
        if k == 0:
            return

        first = self.head
        assert first is not None
        last = first
        for _ in range(k - 1):
            assert last.next is not None
            last = last.next

        self.head = last.next
        if self.head is None:
            self.tail = None
        self.size -= k
        last.next = None

        if dest.tail is None:
            dest.head = first
        else:
            dest.tail.next = first
        dest.tail = last
        dest.size += k

    def values(self) -> list[int]:
        result: list[int] = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


a, b = Chain(), Chain()
for value in [1, 2, 3, 4, 5]:
    a.append(value)
for value in [10, 20]:
    b.append(value)

suffix = a.split_at(3)
assert a.values() == [1, 2, 3]
assert suffix.values() == [4, 5]

suffix.move_prefix_to_end(b, 1)
assert suffix.values() == [5]
assert b.values() == [10, 20, 4]

a.concat(suffix)
assert a.values() == [1, 2, 3, 5]
assert suffix.values() == []
assert (a.size, b.size, suffix.size) == (4, 3, 0)
```

In this example:

- `split_at(3)` locates the boundary by walking the first `3` nodes, taking `O(3)` here and `O(k)` for parameter `k`; no nodes are recreated.
- `move_prefix_to_end(dest,k)` walks `k` nodes to find the last node of the segment, taking `O(k)`; once boundaries are found, only a constant number of pointer assignments are needed.
- `concat` is `O(1)` when `tail` and `size` are present.
- `values()` is solely for inspection/testing; it builds a **new Python list**, thus costing `O(n)` time and memory. That cost does not belong to the node-transfer operations.

This example **does not support two different lists already sharing nodes beforehand**. That is a precondition of the custom structure: each node has exactly one owner, and operations creating lists must respect that precondition.

### 7.1. Verifying Node Identity Is Preserved

After `split_at` or `concat`, node values remain intact; more importantly, **the exact node objects themselves** are unchanged. You can verify this by holding a reference before transferring:

```python
left, right = Chain(), Chain()
for value in [7, 8, 9]:
    left.append(value)
original_first = left.head

left.move_prefix_to_end(right, 2)

assert right.head is original_first
assert right.values() == [7, 8]
assert left.values() == [9]
```

In systems using resource-holding nodes, preserving identity is useful yet also demands attention to lifetimes. If a node is deleted or returned to a reuse pool, an external reference or pointer cannot continue treating it as belonging to the old list.

## 8. C++ Standard Library: Transferring Ranges with `std::list::splice`

`std::list<T>` is a doubly linked list providing `splice` to transfer **existing nodes** between two lists. Common overloads:

- `dest.splice(pos, source)`: moves **all** of `source` before `pos`.
- `dest.splice(pos, source, it)`: moves **one node** `it`.
- `dest.splice(pos, source, first, last)`: moves the **half-open range** `[first,last)`.

Example moving nodes `2` and `3` from source to the end of destination:

```cpp
#include <cassert>
#include <iterator>
#include <list>

int main() {
    std::list<int> source{1, 2, 3, 4};
    std::list<int> dest{10, 20};

    auto first = std::next(source.begin()); // Node containing 2
    auto last = std::next(first, 2);        // Node containing 4 (not moved)
    auto moved = first;                     // Keep iterator to node 2

    dest.splice(dest.end(), source, first, last);

    assert((source == std::list<int>{1, 4}));
    assert((dest == std::list<int>{10, 20, 2, 3}));
    assert(*moved == 2); // Iterator still points to the moved node
}
```

Iterators/references pointing to elements **transferred via `splice`** in `std::list` remain valid and henceforth refer to elements in the destination list. This is a benefit of moving **nodes** in a container with address-stability guarantees; do not assume the same for `std::vector` upon reallocation.

### 8.1. Conditions to Read in the `splice` Contract

1. For the **range** overload, iterators `first` and `last` must designate a valid range in source; `pos` must be a valid position in destination.
2. When moving a range **within the same list**, `pos` must not lie inside `[first,last)`; to preserve order, you may choose a position that leaves the sequence unchanged per library contract.
3. When transferring the **entire** list via `splice(pos, source)`, do not pass the same list as both source and destination for this overload.
4. In C++, the **allocators** of the two `std::list` objects must satisfy the standard's equality requirement for splice; never assume free node transfer across incompatible ownership arenas.

**Important complexity point:** by the `std::list` specification, splicing an entire list and splicing a single element both have **constant** complexity. When splicing a **range**, if source and destination are **the same list**, complexity is **constant**; if they are two different lists, complexity is **linear in the number of elements in the range**. This reflects the need to update size metadata on both lists, even though rewiring the node links themselves is `O(1)`.

`std::forward_list<T>` is C++'s singly linked list, providing `splice_after` to move nodes/ranges relative to the **preceding** position, rather than `splice` relative to the **following** position as in `std::list`. Misreading the "before/after" convention easily causes an off-by-one-node bug.

## 9. Cost Analysis and Representation Selection

Let `n` be source node count, `m` be destination node count, and `k` be moved node count. The table below describes a singly linked list with `head/tail/size`, allocating no new nodes during transfer:

| Operation | Boundary nodes and counts already known? | Cost when only list head/index known | Auxiliary memory |
| --- | --- | --- | --- |
| Concatenate all of `B` to end of `A` | `O(1)` with `tail` and `size` | `O(m)` if walking to end of destination without `tail` | `O(1)` |
| Split at index `k` | `O(1)` if predecessor and both-side sizes known | `O(k)` to find boundary in singly linked list | `O(1)` besides result list object |
| Move first `k` nodes of source to end of dest | `O(1)` when range end node and `k` are known | `O(k)` to find range end node | `O(1)` |
| Move middle range from source to middle of dest | `O(1)` to link with known markers | Can be `O(n+m)` if traversing to find both positions, plus `O(k)` if range must be counted | `O(1)` |
| Copy `k` elements to new nodes | Node-relinking optimization does not apply | `Θ(k)` copy/node-allocation operations in standard model | `Θ(k)` memory for new nodes |

Assume a pointer assignment/access is `O(1)` and ignore intrinsic costs of `T` when values are not copied. In programs checking per-node ownership, logging per element, or updating per-node metadata, a range transfer may require `Ω(k)` even though the main boundary links change a constant number of times.

### 9.1. Comparison with Dynamic Arrays

With two dynamic arrays, moving a slice of elements from the middle usually requires copying/moving elements, compacting remaining elements, or allocating a new region. Even with `O(1)` boundary indices, update costs grow with the number of shifted elements.

Linked lists fit better when operations are primarily **inserting, deleting, or transferring ranges at known boundary nodes**. Dynamic arrays have advantages in **`O(1)` random access**, contiguous storage, and better cache locality. Linked lists can incur extra pointer memory, many separate node allocations, and `O(n)` to reach an arbitrary position.

A good choice depends on the whole workload: are range transfers frequent, or indexed lookups? Are iterators to nodes already held? Must element addresses stay stable? Are there concurrent access requirements?

### 9.2. Preserving Order and Invariants Is Part of Correctness Cost

When moving range `[B,C,D]`, **preserving order** means the result must contain `B -> C -> D`, not `D -> C -> B`. If an algorithm accidentally reverses `next` links inside the range, list correctness is broken even if runtime is `O(1)`.

After every operation, verify at least:

- Following `next` from `head` visits exactly `size` nodes and terminates.
- `tail.next` is `None` if the list is non-empty.
- No unintended cycles and no shared nodes between source and destination.
- Element sequences in each list match the specified order.
- When transferring between two lists, **total node count is conserved**: `size(source) + size(dest)` after equals before.

## 10. Common Bugs in Concatenation, Splitting, and Splicing

| Bug | Consequence | How to prevent |
| --- | --- | --- |
| Linking `tail.next` only and forgetting to update `tail` | Subsequent append attaches node at wrong place | Update `head/tail/size` together |
| Not clearing source's `head` and `tail` after concatenation | Both lists own the same nodes, risking cycles or double free | Transfer ownership and set source empty |
| Splitting while forgetting `before.next = None` | Both lists remain connected | Sever the link at the boundary |
| Failing to handle splitting at `k=0` or `k=size` | Accessing nonexistent node or stale `tail` | Handle boundary branches before acting |
| Counting `O(1)` from pointer assignments alone | Overlooks `O(k)` to locate markers, count nodes, check overlap | Separate costs of finding boundaries, updating metadata, and linking |
| Moving a range to a position inside the range itself | Can create cycles, drop nodes, or violate API preconditions | Reject overlaps or use specified variant |
| Moving a list onto itself with standard `concat` | Can link `tail` to `head` forming a cycle | Reject self-concat or design dedicated reordering |
| Inserting range while forgetting to link `last.next` to successor | Loses destination's trailing segment | Save `dest_after` and connect both boundaries |
| Deleting source node after transferring it to destination | Destination holds dangling pointer | Distinguish **ownership transfer** from **copying** |
| Keeping iterator to an `erase`d node and reusing it | Iterator/reference to deleted node is invalidated | Use APIs returning next iterator or update handles |
| Assuming `splice` is always `O(1)` across all overloads | Mis-analyzes range transfer between two size-tracking `std::list`s | Check the complexity table of the exact overload |
| Updating lists from multiple threads without synchronization | Observes half-updated links, risking structural corruption | Use locks or suitable synchronization for multi-link updates |

**Note on atomic updates:** changing multiple pointers can be correct in sequential programs without automatically being atomic in multi-threaded environments. Another thread reading the list mid-assignment can observe an incomplete state. If concurrent reads/writes occur, define synchronization mechanisms and valid observation points clearly.

## 11. Applied Exercises

**Exercise 1 — Full concatenation.** Given `A: 1 -> 3 -> 5` and `B: 2 -> 4`, each with `head`, `tail`, `size`. Draw the state after `concat(A,B)` under the node-transfer contract, listing metadata values and complexity.

**Exercise 2 — Split at index.** List `L=[A,B,C,D,E]` is split via `split_at(L,2)`. What do the two lists contain afterward? Which nodes have `next = None` after splitting? Analyze cost if only `head` and index `2` are known.

**Exercise 3 — Middle range.** Source `S=[1,2,3,4,5,6]`, destination `T=[10,20,30]`. Move range `[3,4,5]` to immediately after `10`, preserving order. Write the two resulting sequences and state which boundary nodes must be saved.

**Exercise 4 — Hazardous case.** List `A -> B -> C -> D -> E`; requested to move range `[B,C,D]` after `C`. Why cannot the direct splicing formula be applied? Propose a valid handling contract.

**Exercise 5 — Complexity.** Compare: (a) concatenating two singly linked lists with `tail`; (b) concatenating with only `head`; (c) moving a `k`-node range when all markers and `k` are already known; (d) moving when markers must be found by stepping node by node.

**Exercise 6 — `std::list::splice`.** Given `source={1,2,3,4}`, `dest={10,20}`, move range `[2,3]` to the end of destination using C++ `std::list::splice`. Does an iterator to node `2` obtained before the operation remain valid? How does the standard specify the cost of moving a range between two lists?

**Exercise 7 — Difference from dynamic arrays.** A system continually moves blocks of 500 nodes between two queues, always holding pointers to range boundaries. Why can a linked structure be more beneficial than a dynamic array? What extra cost must be considered if the queues also frequently serve indexed accesses to the `i`-th element?

**Exercise 8 — Test design.** List at least six edge cases to test for `concat`, `split_at`, and `move_prefix_to_end`, and at least three invariants that must hold after each operation.

<details>
<summary>Answer Hints</summary>

1. `A=[1,3,5,2,4]` with `head=1`, `tail=4`, `size=5`. `B` empty: `head=None`, `tail=None`, `size=0`. With `tail` and `size` already available, link/metadata updates cost `O(1)`.
2. `L=[A,B]`, new list `[C,D,E]`. Node `B` is the new `tail` of `L` so `B.next=None`; `E.next=None` was already the end of the list. Walking to the boundary from `head` costs `O(k)` with `k=2`.
3. `S=[1,2,6]`; `T=[10,3,4,5,20,30]`. Need node before range `2`, start `3`, end `5`, node after range `6`, and destination node `10`, next node `20`.
4. `C` lies inside range `[B,C,D]`; linking based on `C` while detaching the range can form a cycle or drop links. The contract should reject a destination inside the range; an alternative variant can define no-op destinations and handle them before assigning pointers.
5. (a) `O(1)`; (b) `O(|A|)` to find destination `tail` without a marker; (c) `O(1)` for relinking and metadata if node count is known; (d) may be `O(n+m)` to locate positions, or `O(k)` when only finding the end of a prefix segment.
6. `source={1,4}`, `dest={10,20,2,3}`. The iterator pointing to node `2` remains valid and now belongs to `dest`. For a range moved between two distinct `std::list` objects, the standard specifies linear complexity in the number of nodes in the range, even though only a few links are rewired.
7. Once boundaries are known, a block of nodes can be relinked in a constant number of pointer operations; dynamic arrays may have to shift many elements. Conversely, linked lists usually take `O(i)` to reach the `i`-th element and incur node allocation, pointer, and cache costs.
8. Examples: concat onto empty dest, concat empty source, concat two empty lists, reject self-concat, split `k=0`, split `k=size`, split mid-list, move `k=0`, move entire source, move onto empty dest, reject `k>size`. Invariants: accurate `size`; `head/tail` match empty state; `tail.next=None`; acyclic; no shared nodes across lists after transfer; range order preserved.

</details>

## 12. Takeaways

**Concatenating, splitting, and splicing on linked lists are operations that edit links between nodes.** If boundary nodes, `tail`/`size`, or necessary lengths are already known, an entire range can be transferred with `O(1)` link assignments without copying elements. However, if you must **locate positions, count nodes, check overlaps, or update per-node ownership info**, the whole operation can take `O(k)` or `O(n)`.

When implementing, always clarify **which range is transferred, which boundary is excluded, whether the source still owns nodes, and how `head/tail/size` change**. In particular, avoid concatenating a list to itself and avoid moving a range to a position inside itself. A correct operation must preserve link invariants and node identity while matching the cost needs of the real workload.
