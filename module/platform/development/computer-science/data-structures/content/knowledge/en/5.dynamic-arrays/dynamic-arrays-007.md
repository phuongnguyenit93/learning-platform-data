# Inserting, Deleting at Arbitrary Positions, and Shifting Data Regions

## 1. Problem: why is adding or removing in the middle of a dynamic array non-trivial?

A **dynamic array** stores elements in positional order and can expand its container when the element count grows. Familiar structures like Python's `list`, C++'s `std::vector`, and Java's `ArrayList` embody this idea, though memory layout details and capacity growth policies differ.

Given an array:

```text
Index:       0    1    2    3    4
Values:    [10,  20,  30,  40,  50]
```

If we need to **insert `25` at index `2`**, the correct result must be:

```text
[10, 20, 25, 30, 40, 50]
```

We cannot just write `a[2] = 25` because that would overwrite `30`. Likewise, if **deleting the value at index `1`**, the result must be `[10, 30, 40, 50]`, without leaving a "hole" among elements. To preserve contiguity and order, elements after the operation position must **shift right on insertion** or **shift left on deletion**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this operation deepens understanding of **invariants, time and memory costs**, while comparing dynamic arrays with linked lists, stacks, queues, hash tables, trees, heaps, and graphs when choosing a suitable structure.

After this lesson, you will be able to:

1. Distinguish `size` (number of valid elements) and `capacity` (number of allocated slots).
2. Perform insertion/deletion at any index while preserving the order of remaining elements.
3. Explain the **required traversal direction** when shifting elements within the same memory region.
4. Accurately analyze the number of shifted elements and the impact of capacity growth.
5. Recognize out-of-bounds, reference-loss, overwrite bugs, and scenarios where a different structure should be chosen.

## 2. Dynamic array model and invariants

Suppose a dynamic array is implemented using a container `buffer` with:

- `size = n`: number of elements **currently belonging to the array**.
- `capacity = c`: number of positions allocated in the container.
- Valid elements lie in the **half-open** interval `[0, n)`, i.e., positions `0, 1, ..., n - 1`.
- `n <= c`; slots in `[n, c)` are the spare region, not part of the logical sequence of values.

Example:

```text
             Valid elements            Spare region
             ┌───────────────────┐      ┌────────────┐
Index        0    1    2    3           4    5    6
buffer     [10,  20,  30,  40,          ·,   ·,   ·]
             └───────────────────┘      └────────────┘
                 size = 4                capacity = 7
```

**Core invariant:** every operation must leave the array in a state where `0 <= size <= capacity`, with logical elements lying contiguously from index `0` to `size - 1` and preserving the required order.

A dynamic array does not necessarily allocate strictly equal to `size`. Spare slots allow adding elements when room remains without creating a new container. However, **remaining spare `capacity` only avoids reallocation; it does not eliminate shifting elements when inserting in the middle**.

### Which indices are accepted?

| Operation | Valid indices when `size = n` | Reason |
| --- | --- | --- |
| Read or modify existing element | `0 <= i < n` | Element at `n` does not exist yet |
| Insert new element | `0 <= i <= n` | Allows inserting **before** element `i`, or appending at end when `i = n` |
| Delete element | `0 <= i < n` | Cannot delete a position outside the existing sequence |

In the algorithms below, negative indices are treated as **invalid** to simplify the specification. Some languages/libraries (such as Python) have their own conventions for negative indices; distinguish API conventions from the underlying algorithm.

## 3. Inserting at an arbitrary position: shift from right to left

Suppose there are `n = 4` elements and `capacity = 7`. Insert `25` at position `i = 2`:

```text
Before insertion:
Index:       0    1    2    3    4    5    6
           [10,  20,  30,  40,   ·,   ·,   ·]    size = 4

Step 1:    move 40 from position 3 to 4
           [10,  20,  30,  40,  40,   ·,   ·]

Step 2:    move 30 from position 2 to 3
           [10,  20,  30,  30,  40,   ·,   ·]

Step 3:    write 25 into position 2
           [10,  20,  25,  30,  40,   ·,   ·]    size = 5
```

Every element from position `i` to `n - 1` must shift right by **one slot**. Because the destination region overlaps the source region, we must start from the **end of the sequence** so as not to destroy unmoved data.

### 3.1. Algorithm when container already has room

```text
INSERT_AT(buffer, size, capacity, i, value):
    require 0 <= i <= size
    require size < capacity

    for j = size downto i + 1:
        buffer[j] = buffer[j - 1]

    buffer[i] = value
    size = size + 1
    return size
```

Meaning of the loop: for `j = n, n - 1, ..., i + 1`, copy the old value at slot `j - 1` into slot `j`. Slot `j - 1` has not yet been overwritten before being read, because we advance from right to left.

Python version simulating a **fixed container** and returning the new `size`:

```python
def insert_at(buffer, size, index, value):
    if not 0 <= index <= size:
        raise IndexError("Invalid insertion index")
    if size >= len(buffer):
        raise OverflowError("No spare slots remaining")

    # Must shift from right to left.
    for j in range(size, index, -1):
        buffer[j] = buffer[j - 1]

    buffer[index] = value
    return size + 1

buffer = [10, 20, 30, 40, None, None, None]
size = 4
size = insert_at(buffer, size, 2, 25)

print(buffer[:size])     # [10, 20, 25, 30, 40]
print(size)              # 5
```

`None` in the example is merely a marker for a spare slot; in a real dynamic array, slots outside `[0, size)` need not hold any special value. When using an integer buffer or low-level memory region, how uninitialized slots are accessed also depends on the language.

### 3.2. Three boundary cases

| Case | Before | After inserting `x` | Elements to shift |
| --- | --- | --- | --- |
| Insert at front, `i = 0` | `[A, B, C]` | `[x, A, B, C]` | `n = 3` |
| Insert in middle, `i = 1` | `[A, B, C]` | `[A, x, B, C]` | `n - i = 2` |
| Insert at end, `i = n` | `[A, B, C]` | `[A, B, C, x]` | `0` |

Empty array with `size = 0`: the only valid insertion position is `i = 0`. If at least one spare slot exists, the algorithm writes the element directly without running the shift loop.

### 3.3. Why is shifting from left to right wrong?

Suppose the loop is written as:

```python
# WRONG: overwrites data still needed later.
for j in range(index, size):
    buffer[j + 1] = buffer[j]
```

With `[A, B, C, D, ·]` and `index = 1`, the first step yields `[A, B, B, D, ·]`; the next step reads the **newly written B** at position 2 instead of the original C, duplicating B. The bug is not a lack of capacity, but **the processing order of overlapping source and destination regions**.

## 4. Deleting at an arbitrary position: shift from left to right

To delete the element at position `i`, we must preserve the order of trailing elements by moving them left by one slot.

Example deleting element at `i = 1` from an array with `n = 5`:

```text
Before deletion:
Index:       0    1    2    3    4    5
           [10,  20,  30,  40,  50,   ·]    size = 5

Write 30 into slot 1:
           [10,  30,  30,  40,  50,   ·]

Write 40 into slot 2:
           [10,  30,  40,  40,  50,   ·]

Write 50 into slot 3:
           [10,  30,  40,  50,  50,   ·]

Decrement size from 5 to 4:
           [10,  30,  40,  50]         size = 4
                                      (slot 4 no longer belongs to logical array)
```

This time we must shift **from left to right**. Reading slots from right to left would repeatedly overwrite values and lose the sequence we need to keep.

### 4.1. Algorithm to delete and return the deleted element

```text
REMOVE_AT(buffer, size, i):
    require 0 <= i < size

    removed = buffer[i]
    for j = i to size - 2:
        buffer[j] = buffer[j + 1]

    size = size - 1
    free/clear leftover reference at buffer[size] if needed
    return removed, size
```

Python example:

```python
def remove_at(buffer, size, index):
    if not 0 <= index < size:
        raise IndexError("Invalid deletion index")

    removed = buffer[index]
    for j in range(index, size - 1):
        buffer[j] = buffer[j + 1]

    size -= 1
    buffer[size] = None   # Clear leftover reference in list-based example
    return removed, size

buffer = [10, 20, 30, 40, 50, None]
size = 5
removed, size = remove_at(buffer, size, 1)

print(removed)            # 20
print(buffer[:size])      # [10, 30, 40, 50]
print(size)               # 4
```

Assigning `buffer[size] = None` does not affect the logical order of the array, yet is **important when simulating with a reference-holding list**: without clearing the leftover slot, the backing list still holds a reference to an object removed from the valid sequence. For primitive value types, writing a null value to that slot is not strictly required; object destruction, resource deallocation, or wiping sensitive information depends on the language and container specification.

### 4.2. Boundary cases

- **Delete at front, `i = 0`:** must shift `n - 1` elements. This is why popping the first element of a regular dynamic array costs `O(n)`.
- **Delete in middle:** shifts `n - i - 1` elements.
- **Delete at end, `i = n - 1`:** shifts no elements; only adjusts valid element count and handles the removed element.
- **Empty array:** any indexed deletion request is invalid; must raise an error or return an intentional failure status.

If **order preservation is not required**, another option exists: overwrite the element at `i` with the last element and decrement `size`. This operation is `O(1)` when the index is known, yet **changes the order** of the array:

```python
def remove_unordered(items, index):
    if not 0 <= index < len(items):
        raise IndexError("Invalid index")
    removed = items[index]
    items[index] = items[-1]
    items.pop()
    return removed

data = [10, 20, 30, 40, 50]
remove_unordered(data, 1)
print(data)               # [10, 50, 30, 40]
```

Here `items.pop()` removes the **last** element of the Python list, so trailing elements need not shift; deletion cost is typically `O(1)` once `index` is known. Check business requirements before using it, as the result no longer keeps the original order.

## 5. Exact analysis of shifting cost

With `n` elements and valid index `i`, assuming sufficient capacity already exists:

| Operation | Elements shifted | Time | Temporary memory for operation |
| --- | --- | --- | --- |
| Insert at `i` | `n - i` | `O(n - i + 1)` | `O(1)` |
| Delete at `i`, keep order | `n - i - 1` | `O(n - i)` | `O(1)` |
| Delete at `i`, unordered | `0` | `O(1)` | `O(1)` |
| Insert at end `i = n` | `0` | `O(1)` if capacity remains | `O(1)` |
| Delete last element `i = n - 1` | `0` | `O(1)` | `O(1)` |

In the table, `O(n - i + 1)` and `O(n - i)` include the constant work to update `size` and write/read elements; deleting the last element does not cost `O(0)`. Across all possible indices, both **order-preserving insertion and deletion at an arbitrary position** take `O(n)` worst-case time.

**Distinguish from indexed access:** a dynamic array can read `a[i]` in `O(1)`, yet inserting before `a[i]` still needs to shift many slots. A structure with fast access does not automatically have fast updates at every position.

### What is actually shifted?

In a Python `list`, shifting positions usually moves **references** to objects rather than deep-copying every element object. In a contiguous integer array, moving one element typically moves the bytes of the value. For objects owning resources, constructors/assignment operators/destructors in C++ or other memory management mechanisms can make per-element cost higher than a simple machine write.

Therefore, `O(k)` for shifting `k` elements is the model when moving one element is treated as constant cost or per the container spec. If each element must copy a variable-sized payload, that payload copy cost must be added.

## 6. When out of capacity: expand before shifting

Suppose `size = capacity = 4`, and the array is `[10, 20, 30, 40]`. Before inserting `25` at `i = 2`, **slot 4 does not exist to push `40` into**. A typical dynamic array will:

1. Determine a new capacity enough for `n + 1` elements.
2. Allocate or expand the container.
3. Copy/move necessary data to the sufficiently large region.
4. Shift the slice after the insertion position (or combine moving and inserting in a single pass).
5. Write the new element and update `size`.

```mermaid
flowchart TD
    A[Insert value at index] --> B{Is index valid?}
    B -->|No| X[Raise error]
    B -->|Yes| C{Is size less than capacity?}
    C -->|No| D[Expand container]
    C -->|Yes| E[Shift slice from index to end right]
    D --> E
    E --> F[Write value and increment size]
```

In many implementations, `capacity` grows by **a factor greater than 1** to avoid reallocating every time one element is added. For example, doubling capacity from 4 to 8 is merely an **illustrative model**; Python `list`, Java `ArrayList`, and C++ `std::vector` do not necessarily share the same growth factor.

### 6.1. Simple custom dynamic array example in Python

The code below uses a Python list as a buffer and a `_size` variable to show the **logical boundary**. This is an educational model; a Python list itself is already a dynamic array with its own allocation mechanism.

```python
class DynamicArray:
    def __init__(self):
        self._buf = []
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buf)

    def values(self):
        return self._buf[:self._size]

    def _grow(self):
        new_capacity = max(1, 2 * self.capacity)
        new_buf = [None] * new_capacity
        for i in range(self._size):
            new_buf[i] = self._buf[i]
        self._buf = new_buf

    def insert(self, index, value):
        if not 0 <= index <= self._size:
            raise IndexError("Invalid insertion index")
        if self._size == self.capacity:
            self._grow()

        for j in range(self._size, index, -1):
            self._buf[j] = self._buf[j - 1]

        self._buf[index] = value
        self._size += 1

    def remove_at(self, index):
        if not 0 <= index < self._size:
            raise IndexError("Invalid deletion index")

        removed = self._buf[index]
        for j in range(index, self._size - 1):
            self._buf[j] = self._buf[j + 1]

        self._size -= 1
        self._buf[self._size] = None
        return removed

arr = DynamicArray()
for x in (10, 20, 30, 40):
    arr.insert(len(arr), x)

print(arr.values(), arr.capacity)
# [10, 20, 30, 40] 4

arr.insert(2, 25)
print(arr.values(), arr.capacity)
# [10, 20, 25, 30, 40] 8

print(arr.remove_at(1))    # 20
print(arr.values())        # [10, 25, 30, 40]
```

**Invariants after each operation:** `0 <= _size <= capacity` and `_buf[:_size]` contains the exact elements in expected order. After deletion, the example keeps capacity unchanged to avoid frequent allocations if elements are added again.

### 6.2. Amortized `O(1)` for appending at end does not apply to every position

If capacity grows by a fixed factor greater than 1, a sequence of **end insertions** from an empty array has total elements copied due to resizing equal to `O(m)` after `m` appends. Thus **amortized** time per end insertion is `O(1)`, even though individual resizes must move `O(n)` elements.

Conversely, if always inserting at the **front**, every call must shift all `n` existing elements, even without resizing. Over `m` front insertions:

\[
0+1+2+\cdots+(m-1)=\frac{m(m-1)}{2}=\Theta(m^2)
\]

Growing capacity reduces **allocation count**, and cannot eliminate shifting costs imposed by **order preservation**.

### 6.3. Memory on resize and deletion

If a new region of `c_{\text{new}}` slots must be allocated while the old region `c_{\text{old}}` still exists, **peak memory of the two containers** can be roughly:

\[
M_{\text{peak, buffer}}\approx(c_{\text{old}}+c_{\text{new}})\times s
\]

where `s` is bytes per slot. This expression omits headers, padding, pointed-to objects, and other resources. Some allocators can expand in place without needing both blocks simultaneously.

Deleting an element **does not necessarily shrink capacity**. Keeping the allocated container often makes re-adding elements faster; returning RAM to the system may require a separate shrinking policy, which also has allocation/copy costs and can thrash if data oscillates near a threshold.

## 7. Real-world implementations: Python, C++, and overlapping memory operations

### 7.1. Python `list`: built-in operations

In Python, you do not need to write element-shifting loops manually for regular lists:

```python
items = ["A", "B", "C", "D"]
items.insert(2, "X")
print(items)               # ['A', 'B', 'X', 'C', 'D']

removed = items.pop(1)
print(removed)             # B
print(items)               # ['A', 'X', 'C', 'D']

del items[1:3]             # Delete a contiguous slice
print(items)               # ['A', 'D']
```

`list.insert(i, value)` inserts before index `i` and `list.pop(i)` deletes/returns the element at position `i`. Python's API supports **negative indices** and clamps out-of-bounds insertion indices per its own rules; the simulation code earlier deliberately checked `0 <= i <= size` strictly.

`insert`, `pop(i)`, and `del` at the front/middle of a list can still take `O(n)` due to shifting references. Python providing built-in methods does not change the underlying complexity.

### 7.2. C++ `std::vector`: iterator and address notes

`std::vector` stores elements contiguously in layout and supports `insert` and `erase`:

```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> a{10, 20, 30, 40};
    a.insert(a.begin() + 2, 25);
    // a = {10, 20, 25, 30, 40}

    a.erase(a.begin() + 1);
    // a = {10, 25, 30, 40}

    for (int x : a) std::cout << x << ' ';
    // 10 25 30 40
}
```

When `insert` forces the vector to reallocate, **all** iterators, pointers, and references to old elements may become invalid. If it does not reallocate, `insert` still invalidates iterators/references at or after the insertion point. With `erase`, iterators/references at or after the erasure point (including the old `end()` iterator) also become invalid per vector rules. Thus one should not hold element addresses and continue using them after inserting/erasing without checking validity conditions.

A container storing **objects directly** may have to perform move/copy assignment when shifting elements; this is not necessarily equivalent to raw byte copying.

### 7.3. C: using `memmove` for overlapping byte regions

For an array of plain `int` values already having sufficient space, a whole block can be shifted using `memmove`. This function is designed to handle **overlapping source and destination regions**; `memcpy` does not guarantee that.

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool insert_int(int *a, size_t *size, size_t capacity,
                size_t pos, int value) {
    if (pos > *size || *size >= capacity) return false;
    size_t count = *size - pos;
    if (count > 0) {
        memmove(a + pos + 1, a + pos, count * sizeof a[0]);
    }
    a[pos] = value;
    ++*size;
    return true;
}

bool erase_int(int *a, size_t *size, size_t pos) {
    if (pos >= *size) return false;
    size_t count = *size - pos - 1;
    if (count > 0) {
        memmove(a + pos, a + pos + 1, count * sizeof a[0]);
    }
    --*size;
    return true;
}
```

This snippet illustrates shifting an `int` array, **does not reallocate automatically**, and assumes a valid pointer to a container with the given `capacity`. Additional validation for `a`/`size` and size-overflow checks are needed in production library code. After `erase_int`, the slot at the old `*size` index may still retain old byte data, yet no longer belongs to the logical sequence.

**Do not mechanically use `memmove` on C++ objects with constructors, destructors, or custom move/copy semantics.** For such C++ types, use container operations or algorithms respecting object-relocation rules. Arbitrary byte-copying can violate object lifetimes and invariants.

## 8. Inserting or deleting multiple elements at once

When needing to insert an entire slice of `k` elements at position `i`, an efficient approach is typically:

1. Ensure capacity is enough for `n + k` elements.
2. Shift the entire tail slice `[i, n)` right by `k` slots in one pass, in the proper direction.
3. Write the `k` new elements into `[i, i+k)`.

If capacity suffices and copying each element takes `O(1)`, shifting the slice costs `O(n-i)` and writing the new slice costs `O(k)`, totaling `O(n-i+k)`. Inserting one by one with repeated `insert` calls can cause **the same tail slice to be shifted repeatedly**, at much higher cost.

Example using Python slice assignment:

```python
data = [10, 20, 60, 70]
data[2:2] = [30, 40, 50]
print(data)  # [10, 20, 30, 40, 50, 60, 70]

del data[1:4]  # Delete [20, 30, 40] in one operation
print(data)    # [10, 50, 60, 70]
```

When deleting a range `[i, j)`, we only need to shift the tail starting at `j` over to position `i` and decrement `size` by `j-i`. When clearing spare slots is required, clear all slots after the new `size`.

**Warning on self-referential source data:** if the elements to insert are drawn from the very array being modified, shifting and writing can alter the source while reading. Check library semantics carefully or take a temporary snapshot of the source slice when needed, especially in manual implementations.

## 9. Scenario examples: choosing the right operation and structure

### 9.1. Displayed list of records

A UI displays `10,000` results in order. The user adds an item at the first position: if stored in a dynamic array preserving order, the operation usually has to shift nearly `10,000` references. If the user **mostly reads by index and appends at the end**, a dynamic array remains advantageous for fast random access, contiguous traversal, and relatively low overhead.

If **frequently inserting near the same editing cursor position**, a structure like a *gap buffer* can reduce elements shifted during edits near the cursor. However, moving the cursor far from its current location may still have to shift data.

### 9.2. Job queue

If continuously **appending at the back and popping from the front**, using `list.pop(0)` in Python must shift remaining elements and costs `O(n)` per front pop. A `deque` or circular queue allows appropriate front/back operations in typical `O(1)`, because it does not shift the whole sequence after every pop.

```python
from collections import deque

jobs = deque(["A", "B", "C"])
jobs.append("D")
first = jobs.popleft()
print(first, list(jobs))   # A ['B', 'C', 'D']
```

This choice relates to **queues**, not because dynamic arrays are "bad" in general, but because the **access pattern** demands frequent front removals.

### 9.3. Structure needing to maintain key order

If an array is always kept **sorted**, the insertion position can be found via binary search in `O(log n)`. However, after finding it, elements must still be shifted to insert, so **total insertion cost remains `O(n)` in the worst case**.

If there are many key queries and continuous updates, a **balanced search tree** can support key operations in `O(log n)`, in exchange for pointers, metadata, and balance maintenance. If only checking key existence without needing order, a **hash table** may fit better for expected lookup time, with memory and collision-management costs.

### 9.4. Adding/removing vertices or edges in a graph

Graph adjacency lists commonly use dynamic arrays for neighbors. Adding an edge at the end of an adjacency list can be `O(1)` amortized; **deleting an edge in the middle while keeping order** will need to shift elements in that row, costing `O(\deg(u))` in the worst case. If neighbor order does not matter and the edge position is known, "swap-with-last" deletion can reduce shifting time; however, auxiliary indices must be updated if the application maps edge → position.

## 10. Common bugs

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Shifting right from left to right | Overwrites unmoved elements, creates repeated duplicates | Insertion: iterate from `size - 1` down to `index` |
| Shifting left from right to left | Loses values still needing to be shifted | Deletion: iterate from `index + 1` to end in increasing order |
| Inserting when `size == capacity` without expanding | Writes outside valid container | Allocate/expand before shifting |
| Failing to distinguish `size` and `capacity` | Reads spare slots as real data | Maintain invariant `0 <= size <= capacity` |
| Forgetting to decrement/increment `size` | Logical sequence lacks or has extra elements | Update `size` exactly once after successful operation |
| Keeping references in spare slots after deletion | Objects may stay alive unintentionally | Free/clear spare slots per language mechanism |
| Holding old pointers/iterators after insert/delete | Accesses wrong location or invalid reference | Obey container validity rules |
| Iterating over array while arbitrarily inserting/deleting in-loop | Skips or double-processes elements | Redesign loop, use indices and controlled updates |
| Confusing "found position quickly" with "inserted quickly" | Misestimates overall complexity | Count elements to shift, not just index lookup |
| Using unordered delete on order-sensitive data | Violates business requirements | Only use swap-with-last when order does not matter |

### Testing boundary cases

A reliable insert/delete implementation should be tested at least with: empty array; single element; insert front/middle/end; delete front/middle/end; full capacity; duplicate elements; `None` elements allowed as data; consecutive inserts/deletes; and indices `-1`, `size`, `size + 1` per the chosen API rules.

In low-level examples, also check that memory before/after the region is not accessed, no resources leak if resize fails, and `size` remains unchanged if an insertion is rejected.

## 11. Problem analysis process

When encountering a requirement to insert or delete elements in a sequence:

1. **Lock down ordering requirements.** If order does not matter, consider deleting via the last element.
2. **Identify positions and frequencies.** Insert/delete at end, front, or middle? How often per processing pass?
3. **Separate position-finding time from update time.** Indexed lookup, value search, or binary search has its own complexity; shifting is additional cost.
4. **Count elements to shift.** Insertion: `n - i`; order-preserving deletion: `n - i - 1`.
5. **Check capacity and peak memory.** Does the operation trigger resize, create copies, or release many references?
6. **Ensure invariants.** Valid index, right shift direction, accurate `size` update, and all remaining elements preserve expected order.
7. **Choose structure by access pattern.** Dynamic array for indexed access and end appends; deque for both ends; linked list when appropriate nodes/iterators are already held; tree/hash table when key-based operations are needed.

## 12. Self-check exercises

1. A dynamic array has `size = 6`, `capacity = 10`. If inserting `99` at `index = 2`, how many elements must shift? Describe the order in which slots are written.
2. For array `[5, 10, 15, 20, 25]`, trace deleting index `1`. After deletion, what is `size`? How many elements must shift?
3. Explain why a right-shift loop **starting from `index`** corrupts data in overlapping source and destination regions. Give a concrete example.
4. Is inserting at the **end** of an array at full capacity still `O(1)` for that individual call? Why can the **amortized** complexity for a sequence of end appends still be `O(1)`?
5. An application deletes the front element of a dynamic array `m` times consecutively on initial data of `m` elements. Estimate total shifts and explain when `deque` is more appropriate.
6. Write a function `insert_many(buffer, size, index, values)` to insert `k` elements with **a single shift of the tail slice**, assuming sufficient capacity. Analyze time in terms of `n`, `i`, and `k`.
7. A collection of elements need not keep order; the application knows the exact position to delete. Write a fast delete operation by swapping with the last element. Which invariants are preserved and which property is sacrificed?
8. A sorted array can find the insertion position in `O(log n)`. Why is this **not** an `O(log n)` insertion algorithm for a standard dynamic array?

### Brief answer hints for the first three questions

- **Question 1:** `n - i = 6 - 2 = 4` elements; shift successively from slot 5 → 6, 4 → 5, 3 → 4, 2 → 3, then write `99` into slot 2.
- **Question 2:** `size` drops from 5 to 4; `5 - 1 - 1 = 3` elements must shift, yielding `[5, 15, 20, 25]`.
- **Question 3:** When writing left to right, the next source slot may already have been replaced by the just-copied value, causing multiple slots to repeat one value and losing original values.

## 13. Summary

Inserting into a dynamic array at `index = i` must **shift `n - i` elements right from back to front**. Deleting at `i` while preserving order must **shift `n - i - 1` elements left from front to back**. Given enough capacity, both operations use `O(1)` temporary memory and have `O(n)` worst-case time. Spare capacity and expansion strategies enable **appending at the end** to achieve `O(1)` amortized, yet do not eliminate middle shifting costs. Choose a structure based on **invariants to preserve**, operation frequencies, and time/memory constraints of the problem.
