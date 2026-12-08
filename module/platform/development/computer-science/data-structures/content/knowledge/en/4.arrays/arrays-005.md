# Insertion, Deletion, and Element Shifting Costs

Arrays allow accessing an element at any position by index in **O(1)** (under the standard memory access model). However, if you want to **insert** an element in the middle or **delete** an element while preserving the order of the remaining elements, you typically have to shift an entire segment of data. This is why inserting or deleting at the front of an array can cost **O(n)**, even though reading the first element takes only O(1).

In the **Arrays** chapter of the data structures course, understanding shifting costs helps you choose suitable representations for stacks, queues, heaps, and list-management problems. This lesson focuses on **array invariants, insertion/deletion algorithms, counting shifted elements, time and space costs**, and then examines optimizations when ordering requirements change.

After this lesson, you will be able to:

- Illustrate accurately how elements shift during insertion/deletion at the front, middle, and end of an array.
- Prove the formula for the number of elements shifted when operating at index `k`.
- Distinguish **in-array shifting** from **dynamic array reallocation** and deep copying objects.
- Analyze worst-case, best-case, and amortized costs for `append`, `insert`, and `pop`.
- Recognize when deletion can be done by swapping with the last element, in-place filtering, or using another data structure.

## 1. Array Model: Element Count, Capacity, and Order

Consider a logical array with `n` elements, indexed from `0` to `n - 1`:

```text
Index:      0    1    2    3    4
Value:     [A]  [B]  [C]  [D]  [E]
            ^                  ^
          front               back
```

For a **fixed-size array**, available slots are bounded by the allocated capacity. For a **dynamic array**, distinguish:

- **Length/size (`n`):** number of currently valid elements.
- **Capacity (`c`):** number of storage positions currently available before resizing is required, with `0 ≤ n ≤ c`.
- **Representation invariant:** active elements occupy contiguous logical positions `[0, n)`; order-preserving operations must maintain the before–after relationship of non-deleted elements.

For example, a dynamic array with `n = 5` and `c = 8` can be pictured as:

```text
Index:     0    1    2    3    4    5    6    7
Data:     [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]
          <------ 5 elements -----> <3 spare slots>
```

In low-level memory-managed languages, arrays store contiguous data slots; the address of a fixed-size element is typically computed as `base + i × element_size`. In Python, `list` in common implementations such as CPython is a **dynamic array of object references**. "Shifting an element" usually means **moving a reference**, not deep copying the entire contents of the object.

**Distinguish replacement from insertion:** `a[k] = x` overwrites the element at position `k`, without increasing `n` or shifting the tail. **Insertion** must increase `n` and create a new slot so that the old elements afterward remain intact in order.

## 2. Inserting at Index k: Why Shift Right?

Suppose there are currently `n` elements and we need to insert `X` **before the element currently at index `k`**, where `0 ≤ k ≤ n`. To preserve order, elements from index `k` through `n - 1` must move one slot to the right:

```text
Initially, n = 5, insert X at k = 2:

Index:       0    1    2    3    4    5
Before:     [A]  [B]  [C]  [D]  [E]  [ ]
                           |    |    |
Shift right-to-left: E: 4→5, D: 3→4, C: 2→3

After:      [A]  [B]  [X]  [C]  [D]  [E]
```

The number of elements that must shift is:

**`n - k` elements**, assuming storage already has sufficient capacity.

Explanation: the original indices that must shift are `k, k + 1, ..., n - 1`, totaling exactly `n - k` positions. Each element moves one slot, then `X` is written into `a[k]` and size is incremented.

### Must Shift from Right to Left

When operating within the same memory region, copy order is **critical**. Writing `a[k + 1] = a[k]` first would overwrite the data at `a[k + 1]` before moving it out. Therefore, in-place insertion must start from the last element:

```text
Precondition: 0 ≤ k ≤ n and capacity ≥ n + 1

for j = n - 1 downto k:
    a[j + 1] = a[j]

a[k] = X
n = n + 1
```

**Loop invariant:** before each move of `a[j]` to `a[j + 1]`, all original elements **after position `j`** have already been shifted right by one slot in their proper order. Hence, `a[j]` has not been overwritten.

### Insertion Cost by Position

| Insertion Position | `k` | Elements Shifted | Time If Capacity Remains |
|---|---:|---:|---|
| Front of array | `0` | `n` | Θ(n) |
| Middle of array | `⌊n/2⌋` | `n - ⌊n/2⌋` | Θ(n) |
| Before last element | `n - 1` (with `n > 0`) | `1` | Θ(1) for the shift |
| End of array | `n` | `0` | Θ(1) |

The table assumes moving one slot costs O(1). If the array is **full**, storage expansion must also be handled before inserting; that cost is analyzed separately in Section 5.

## 3. Deleting at Index k: Why Shift Left?

Suppose an array has `n > 0` elements and we need to delete the element at index `k`, where `0 ≤ k < n`. To maintain order, elements after `k` must shift left by one slot.

```text
Initially, n = 6, delete element at k = 2:

Index:      0    1    2    3    4    5
Before:    [A]  [B]  [X]  [C]  [D]  [E]

Shift left-to-right: C: 3→2, D: 4→3, E: 5→4

After:     [A]  [B]  [C]  [D]  [E]  [ ]
```

The number of elements to shift is:

**`n - k - 1` elements.**

That is precisely the number of indices after the deleted element: `k + 1, ..., n - 1`. Here we must shift **from left to right** so we do not overwrite the source element of the next step.

```text
Precondition: 0 ≤ k < n

removed = a[k]

for j = k to n - 2:
    a[j] = a[j + 1]

n = n - 1
clear or release reference at slot a[n] if needed
return removed
```

**Loop invariant:** before processing `j`, every original element from `k + 1` through `j` has been moved left one slot in proper order; elements after `j` remain intact to be read.

| Deletion Position | `k` | Elements Shifted | Time |
|---|---:|---:|---|
| Front of array | `0` | `n - 1` | Θ(n) |
| Middle of array | `⌊n/2⌋` | `n - ⌊n/2⌋ - 1` | Θ(n) |
| End of array | `n - 1` | `0` | Θ(1) if no major reallocation needed |
| By value, position unknown | Must find `k` first | Depends on position found | O(n) for linear search and shift |

A slot no longer in `[0, n)` after decrementing size may still hold the **old value/reference** in manual implementations. In reference-managed languages, clear the leftover link when appropriate so objects are not retained unintentionally. Logical deletion does not mean memory is immediately returned to the operating system.

## 4. Python Implementation: Observing Step-by-Step Shifting

In Python applications, you normally use `list.insert`, `list.pop`, or `del`. Below we **simulate the shifting explicitly** to see the algorithms and formulas from the previous two sections.

### Inserting: Shifting the Tail Right

```python
def insert_at(a: list[int], k: int, value: int) -> None:
    n = len(a)
    if not 0 <= k <= n:
        raise IndexError("insert index out of range")

    # Create one more slot at the end; this may also trigger
    # expanding the Python list's internal capacity.
    a.append(value)

    # n is the OLD length; the new last index is n.
    for j in range(n, k, -1):
        a[j] = a[j - 1]

    a[k] = value


data = [10, 20, 30, 40]
insert_at(data, 1, 99)
assert data == [10, 99, 20, 30, 40]

insert_at(data, len(data), 50)
assert data == [10, 99, 20, 30, 40, 50]
```

With `n` elements before insertion, the `for` loop executes exactly **`n - k` times**. `append` may reallocate and copy references when increasing capacity, yet it does not change the ordering rule of the shift loop.

### Deleting: Shifting the Tail Left

```python
def delete_at(a: list[int], k: int) -> int:
    n = len(a)
    if not 0 <= k < n:
        raise IndexError("delete index out of range")

    removed = a[k]

    for j in range(k, n - 1):
        a[j] = a[j + 1]

    # Drop the last element, which is now duplicated after shifting left.
    a.pop()
    return removed


data = [10, 20, 30, 40, 50]
removed = delete_at(data, 2)

assert removed == 30
assert data == [10, 20, 40, 50]
```

The `for` loop here executes exactly **`n - k - 1` times**. The function returns the deleted value while shrinking the list length by one element.

**API note:** these two illustrative functions **enforce valid indices within the defined range**. Python's `list.insert(k, x)` adjusts negative and out-of-range indices; `list.pop(k)` accepts valid negative indices. When comparing pseudocode with library methods, distinguish the **API contract** from the **underlying algorithm**.

### Using Standard Built-in Operations

```python
a = [10, 20, 30]
a.insert(1, 99)          # [10, 99, 20, 30]
removed = a.pop(2)       # delete value 20
assert removed == 20
assert a == [10, 99, 30]

a.append(40)             # append at end, amortized O(1)
last = a.pop()           # pop from end, amortized O(1)
assert last == 40
assert a == [10, 99, 30]

a.remove(99)             # search for 99 then delete first occurrence
assert a == [10, 30]
```

`remove(x)` must **search by value** before deleting; for a list, searching is O(n) in the worst case, followed by shifting the tail. If the index is already known, `pop(k)` or `del a[k]` avoids the value search but still must shift subsequent elements.

## 5. Shifting Cost and Dynamic Array Expansion Are Separate Costs

Dynamic arrays typically maintain capacity greater than or equal to actual size. If spare slots remain, inserting in the middle only needs to make room by shifting the tail. If **full**, increasing capacity may require allocating a new storage region and moving **all n elements/references** into it.

Example of a dynamic array initially having `n = c = 4`:

```text
Before:          [A][B][C][D]              n=4, capacity=4
Expand:          [A][B][C][D][ ][ ][ ][ ]  capacity=8 (example)
Insert X at 1:   [A][X][B][C][D][ ][ ][ ]  n=5
```

A single insertion may involve:

1. **Expanding capacity if needed:** copying/moving up to O(n) slots.
2. **Shifting the tail to make room:** exactly `n - k` slots if preserving order.
3. **Writing the new value and updating size:** O(1).

Therefore, for insertion at the front or middle, **the worst case is O(n)** even without reallocation. For inserting at the end, there are no trailing elements to shift, so the cost comes mainly from the expansion strategy.

### Why Is Appending at the End Called Amortized O(1)?

Suppose a dynamic array's policy is to **double capacity when full**:

- Appends with spare slots simply write to the end position: O(1).
- An append when full may move O(n) slots to expand: O(n) for **that individual operation**.
- Across `m` appends starting from an empty array, total elements moved during doublings are bounded by `1 + 2 + 4 + ... < 2m`.
- Thus, the total cost of `m` appends is O(m), corresponding to **amortized O(1) per append**.

"Amortized" spreads rare expansion steps across a whole sequence of operations; it does **not** mean every `append` runs in constant time. This argument applies to capacity growth by a constant factor greater than 1. A particular library may use another growth policy, so check its guarantees when strict latency bounds matter.

### Summary Table of Operations

| Operation on Dynamic Array of `n` Elements | Slots Shifted to Preserve Order | Typical Time | Auxiliary Space |
|---|---:|---|---|
| Read/overwrite at valid index `k` | 0 | O(1) | O(1) |
| Append at end (`append`) | 0 | **Amortized** O(1), O(n) on reallocation | Usually O(1) beyond growing storage; resize may need O(n) temporary space |
| Insert at `k` | `n - k` | O(n) worst case | O(1) when capacity remains; reallocation may need extra O(n) |
| Delete at `k`, preserving order | `n - k - 1` | O(n) worst case | O(1) for in-place shift; shrinking policy depends on library |
| Delete at end (`pop()`) | 0 | Usually amortized O(1) | O(1) if no reallocation |
| Search element by value | N/A | O(n) worst case | O(1) |

**Memory note:** in a dynamic array structure, the backing storage itself occupies O(n) under a reasonable capacity policy. When we say an insertion/deletion takes "O(1) auxiliary space", we refer to temporary variables/slots **beyond existing array storage** in the non-reallocating case. Do not conclude the whole array takes only O(1) memory.

At reallocation time, some allocators can expand in place, while others temporarily hold both old and new buffers. Thus, actual **peak memory usage** can vary. For Python lists, moving references does not mean deep copying stored objects.

## 6. Preserving Order Determines the Number of Shifts

If the problem contract permits **reordering**, you can delete the element at position `k` by moving the last element into the gap and then decrementing size:

```python
def remove_unordered(a: list[int], k: int) -> int:
    if not 0 <= k < len(a):
        raise IndexError("delete index out of range")

    removed = a[k]
    a[k] = a[-1]   # Fill the gap with the last element.
    a.pop()        # Drop the redundant last slot.
    return removed


items = [10, 20, 30, 40, 50]
removed = remove_unordered(items, 1)

assert removed == 20
assert items == [10, 50, 30, 40]  # Original order is no longer preserved.
```

Once `k` is known, this takes just one assignment and one `pop` at the end: **amortized O(1) time** in a typical dynamic array and **O(1) auxiliary space**. Cost does not depend on the distance from `k` to the end. The tradeoff is that the last element moves to index `k`, so relative element order **is no longer preserved**.

| Scenario | Safe to Delete Unordered? | Reason |
|---|---|---|
| Set of entities in a simulation, only existence matters | **Yes** | No element order is required during traversal. |
| Request queue under FIFO | **No** | Violates first-come, first-served rule. |
| List of timestamps sorted chronologically | **No** | Chronological order must be maintained. |
| Object store with a separate index lookup table | **Conditionally** | Must update the index table for the moved element. |
| Array sorted for binary search | **Usually no** | Moving the last element to the middle can break sorted order. |

If other components store element **indices**, relocating the last element can also invalidate those indices. The O(1) deletion trick is valid only when the **data contract** permits it and all dependent auxiliary structures are updated accordingly.

## 7. Bulk Deletion: Avoiding Repeated O(n) Costs

Suppose you need to delete all even numbers from an array of `n` elements. A naive approach searches for even numbers and calls `pop(i)` repeatedly. If many elements are removed near the front, the tails are shifted again and again, pushing total cost up to **Θ(n²)**.

### In-Place Filtering with Two Indices

If the remaining elements' order must be preserved, use a **read** index and a **write** index:

```python
def remove_evens_in_place(a: list[int]) -> None:
    write = 0

    for read in range(len(a)):
        value = a[read]
        if value % 2 != 0:
            a[write] = value
            write += 1

    # Discard the entire invalid tail at once.
    del a[write:]


data = [2, 5, 4, 7, 8, 9]
remove_evens_in_place(data)
assert data == [5, 7, 9]
```

**Loop invariant:** after processing positions `[0, read)`, the segment `a[0:write]` contains exactly the elements to keep in their original order; every value in this segment is already placed in its final position. Because `write ≤ read`, writing never destroys unread elements.

- Scans all `n` elements once; each kept element is written at most once.
- Truncates a tail of length at most `n` once.
- Total time **Θ(n)** and auxiliary space **Θ(1)** beyond existing array storage under a fixed-cost element-move model. A library's capacity-shrinking mechanism may have its own allocation cost.

If mutating the input is unnecessary, you can filter into a new list:

```python
data = [2, 5, 4, 7, 8, 9]
odds = [value for value in data if value % 2 != 0]

assert odds == [5, 7, 9]
assert data == [2, 5, 4, 7, 8, 9]
```

This is also **O(n) time**, though memory for the result list can be **O(n)**; the upside is leaving the original array intact. The choice depends on whether the function's contract allows mutating the input.

### Avoid Deleting While Iterating with a `for` Loop

```python
values = [2, 4, 6, 7]
for value in values:
    if value % 2 == 0:
        values.remove(value)  # Bug-prone: likely skips elements after the list shrinks.
```

When an element is deleted, subsequent elements shift left while the iterator advances forward. As a result, some values needing deletion can be skipped. Beyond the logic bug, `remove` must also search for the value and shift the tail, making repeated calls cost up to O(n²). Use the two-index algorithm or build a new list according to problem requirements.

## 8. Application Scenarios: Arrays vs. Other Structures

### Queue: Repeatedly Popping from the Front

If you use `list.pop(0)` to serve FIFO, each dequeue shifts `n - 1` elements. Draining `n` tasks this way requires a total of:

```text
(n - 1) + (n - 2) + ... + 1 + 0
= n(n - 1) / 2
= Θ(n²) shift steps.
```

For a FIFO queue, `collections.deque` supports `append` at the back and `popleft` at the front in **O(1)** under standard guarantees. Another solution is a **circular buffer**: track head and tail indices, avoiding shifting all elements on every pop; enqueue/dequeue can be O(1) (amortized if auto-resizing is needed).

```python
from collections import deque

queue = deque(["task-A", "task-B", "task-C"])
queue.append("task-D")
assert queue.popleft() == "task-A"
assert list(queue) == ["task-B", "task-C", "task-D"]
```

### Stack: Operating at the End of an Array

For a LIFO stack, using the end of the array as the top is natural: `append` and `pop()` at the end need no tail shifting. Hence, a Python list fits stack workloads in many problems.

### Linked List: O(1) Only When the Node Position Is Known

In a singly linked list, if you already hold a reference to the node **preceding** the insertion/deletion point, relinking usually takes O(1) operations; contiguous elements do not need to shift. However, **finding the node at index k** from the head still takes O(k), and each node incurs extra pointer/allocation overhead. Therefore, "O(1) middle insertion in a linked list" is true only **once the link position to update is already located**.

### Arrays Remain Valuable When Insertions/Deletions Are Rare

Arrays offer O(1) random access and memory locality: data or data references sit contiguously, typically benefiting CPU caches. If a system mostly **traverses and reads by index** while middle insertions/deletions are rare, a dynamic array can still beat a linked list even though some updates cost O(n).

### Sorted Arrays: Fast Lookup, Yet Insertion Still Shifts

On a sorted array, finding the insertion position via binary search can take **O(log n)**, yet inserting there while maintaining order still requires shifting **O(n)** elements in the worst case. Thus, total insertion cost remains **O(n)**. This shows why you must count **all steps** of an operation, not just locating the position.

## 9. Edge Cases and Bugs to Check

| Case | Correct Insertion | Correct Deletion |
|---|---|---|
| Empty array (`n = 0`) | Index `k = 0` is valid; zero slots shifted. | No valid index; must raise an error or return per API contract. |
| Operation at front | Shift `n` elements right. | Shift `n - 1` elements left if `n > 0`. |
| Operation at end | Insert at `k = n`, no tail shift. | Delete at `k = n - 1`, no tail shift. |
| Negative or out-of-bounds index | Define API rule; manual implementations here raise error. | Same; never access outside array bounds. |
| Full fixed-size array | Reject insertion or allocate a new region by design. | Update size after deletion; allocated capacity may remain unchanged. |
| Duplicate elements | Indexed insertion is unaffected. | Indexed deletion targets exact element; value deletion must specify which occurrence. |
| Mutable objects as elements | Insertion moves references, possibly still sharing the object. | Shifting/clearing slots does not deep-copy or destroy objects while other references exist. |

In C/C++ code operating directly on memory, when **moving a segment with overlapping source and destination regions**, use a loop in the proper direction or an API with explicit overlap semantics. For instance, `memmove` handles overlapping memory regions for appropriate data, whereas `memcpy` gives no guarantee when regions overlap. Also ensure sufficient capacity and avoid out-of-bounds access. For C++ objects that cannot be relocated via arbitrary byte copying, use move/insert operations appropriate for the object type and container library.

## 10. Self-Check Exercises

**Question 1.** An array has `n = 12` elements. Insert an element at index `k = 3` while capacity remains. How many elements must shift? Deleting at index `k = 3` of a 12-element array shifts how many elements?

**Question 2.** Initial array is `[4, 8, 12, 16, 20]`. Insert `10` at index `2`, then delete the element at index `4`. Write the array after each step and count tail shifts for each operation.

**Question 3.** Why can starting the shift loop **from left to right** during in-place insertion lose data? Conversely, why does deletion normally shift from left to right?

**Question 4.** A system performs `n` calls to `pop(0)` to drain a list of `n` elements. Prove the total number of shift steps is Θ(n²). Which structure should replace it if this is a FIFO queue?

**Question 5.** When can you use the technique of filling a deleted slot with the last element? Name one problem requirement that makes this technique **invalid**.

**Question 6.** A sorted array has `n` elements. Finding the new element's position via binary search takes O(log n). Can we conclude the entire insertion operation is O(log n)? Why or why not?

**Question 7.** State the time and auxiliary space costs of the two-index algorithm keeping odd numbers in Section 7. Why is it usually better than calling `remove` repeatedly?

### Answer Hints

1. Insertion shifts `n - k = 12 - 3 = 9` elements; deletion shifts `n - k - 1 = 12 - 3 - 1 = 8` elements.
2. After insertion: `[4, 8, 10, 12, 16, 20]`, shifting `5 - 2 = 3` elements. After deleting index 4 (value 16): `[4, 8, 10, 12, 20]`, shifting `6 - 4 - 1 = 1` element.
3. During insertion, shifting left-to-right overwrites the next source element; we must shift right-to-left. During deletion, shifting left-to-right reads elements to the right that have not yet been overwritten.
4. Total elements shifted is `(n - 1) + ... + 0 = n(n - 1)/2 = Θ(n²)`. Use `deque` or a circular-array queue.
5. Only when order does not need to be preserved; invalid for FIFO queues, chronological lists, or arrays that must stay sorted.
6. No. Finding the position is O(log n) yet shifting the tail is O(n), so insertion has O(n) worst case.
7. Visits each element once, truncates tail once: **Θ(n) time**, **Θ(1) auxiliary space** using only variables/indices beyond the existing list. Calling `remove` repeatedly can scan and shift the tail many times, pushing total cost to O(n²).

## Takeaways

- For an array of `n` elements and index `k`, **order-preserving insertion** shifts `n - k` elements right; **order-preserving deletion** shifts `n - k - 1` elements left.
- **Insertion shifts right-to-left; deletion shifts left-to-right** so source data is not lost.
- **Appending/popping at the end** avoids tail shifts; appending to a dynamic array is typically **amortized O(1)**, though individual calls can be **O(n)** due to capacity expansion.
- If **order does not need to be preserved**, deleting by swapping with the last element can achieve **amortized O(1)**, at the cost of changing element positions.
- For **multiple deletions**, use single-pass in-place filtering to avoid cumulative shifting costs reaching Θ(n²).
- Choose arrays or other structures based on **invariants, ordering to preserve, frequent operations, and end-to-end time/space costs**.
