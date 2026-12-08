# Distinguishing Used Elements from Allocated Capacity

> **Chapter:** Dynamic Arrays  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A dynamic array may currently hold **3 elements** while having memory reserved for **8 elements**. These two numbers reflect two different aspects: the data that the user can actually access and the amount of space the structure has prepared for future insertions. Confusing them easily leads to out-of-bounds access, incorrect calculation results, or unnecessary memory allocations.

This lesson focuses on the difference between **`size` (the number of elements in use)** and **`capacity` (the allocated capacity)**, how they change after each operation, the invariants that must be maintained, and the impact on time and memory. This is also the foundation for using dynamic arrays in stacks, queues, heaps, hash tables, and graph adjacency lists when studying data structures.

## 1. A dynamic array has two bounds

Consider a dynamic array storing the logical sequence of values `[10, 20, 30]`. The representation typically has a buffer and two numbers:

- **`size`**: the number of elements currently belonging to the logical sequence, equal to `3`.
- **`capacity`**: the number of slots the buffer can hold before needing to allocate more, equal to `8`.
- **Remaining reserved free slots**: `capacity - size = 8 - 3 = 5`.

```text
Slot index:      0     1     2     3     4     5     6     7
Buffer:       [ 10 | 20 | 30 |  · |  · |  · |  · |  · ]
               └─ logical elements ┘ └─ reserved capacity ──┘

size = 3
capacity = 8
Indices readable/writable by array contract: 0, 1, 2
```

The symbol `·` in the diagram indicates a **slot not yet part of the logical sequence**, not necessarily a real stored value or an initialized object. Even if the physical buffer already has enough space, the user **must not** treat `A[3]` as an existing element.

In a `0`-based indexing model, the logical index domain is:

```text
I = {0, 1, ..., size - 1}
```

If `size = 0`, this domain is empty. If `capacity = 8` yet `size = 0`, the array is **still empty**; the eight slots only represent future capacity to hold elements.

### 1.1. Core invariant

For a typical dynamic array, the two numbers must satisfy:

```text
0 ≤ size ≤ capacity
capacity ≥ 0
```

In addition, the buffer must have enough space for `capacity` slots; positions `0..size-1` must represent valid logical elements according to the data type and API contract.

If `size > capacity`, the declared number of elements exceeds the available slots: the representation state is **invalid**. Conversely, `size < capacity` is a normal state of a dynamic array, not missing data.

### 1.2. Length is not the number of occupied bytes

`size` and `capacity` are typically measured in **number of elements or slots**, not directly in bytes. Assuming each slot has size `w` bytes, the slot storage region alone may require approximately:

```text
allocated_slot_bytes = capacity × w
logical_slot_bytes   = size × w
reserved_slot_bytes  = (capacity - size) × w
```

This is a simplified model. Actual memory also includes metadata, alignment, and allocator overhead; for arrays storing **references**, the size of the referenced objects is a separate matter. A figure of `capacity = 100` does not mean the process allocated exactly `100 bytes`.

## 2. Tracing operation by operation

Let us trace a dynamic array starting with `size = 0`, `capacity = 4`; the buffer has been prepared with four slots:

| Step | Logical element sequence | `size` | `capacity` | Free slots |
|---|---|---:|---:|---:|
| Initialize | `[]` | 0 | 4 | 4 |
| Append `A` | `[A]` | 1 | 4 | 3 |
| Append `B` | `[A, B]` | 2 | 4 | 2 |
| Append `C` | `[A, B, C]` | 3 | 4 | 1 |
| Append `D` | `[A, B, C, D]` | 4 | 4 | 0 |
| Append `E` and expand to 8 | `[A, B, C, D, E]` | 5 | 8 | 3 |
| Remove last element | `[A, B, C, D]` | 4 | 8 | 4 |

The `capacity` values here come from **an illustrative capacity-growth policy**: when full, double it. Not every library is required to double; what must be preserved is `capacity ≥ size` after a successful operation.

From the table above, there are three easy-to-remember rules:

1. **Appending an element increases `size` by 1** if the operation succeeds; `capacity` may stay unchanged if room remains or increase when expansion is needed.
2. **Removing an element decreases `size` by 1**, though `capacity` is not required to decrease accordingly. Keeping the buffer helps subsequent appends avoid allocation.
3. **Reserving additional memory can increase `capacity` while `size` stays the same**. This does not automatically create additional logical elements.

## 3. Three commonly confused operations: `append`, `reserve`, `resize`

To separate their meanings, let us examine common operation names following a model close to `std::vector` in C++. Other libraries may use different names or not support all operations.

### 3.1. `append(x)` / `push_back(x)`: add one element

Suppose before calling we have `size = n` and logical sequence `[a0, a1, ..., a(n-1)]`. If appending `x` succeeds, the result must be:

```text
size' = n + 1
A'    = [a0, a1, ..., a(n-1), x]
capacity' ≥ size'
```

When `n < capacity`, the array typically only writes to slot `n` without needing to reallocate. When `n = capacity`, space must be ensured for the new element: reallocate a larger buffer or use the system's appropriate expansion mechanism. The contract regarding **sequence contents** does not depend on the physical address of the buffer.

### 3.2. `reserve(k)`: request enough space, do not add elements

The meaning of `reserve(k)` for `std::vector`: guarantee that capacity after a successful operation is **at least** `k`, while keeping `size` and the order/values of existing elements unchanged.

```text
Before reserve(8):
size = 3, capacity = 3
[ A | B | C ]

After reserve(8):
size = 3, capacity ≥ 8
[ A | B | C | · | · | · | · | · | ... ]
```

`reserve(8)` **does not mean** `size = 8`, nor does it guarantee capacity is **exactly** `8`: the library may allocate more. If `k ≤ capacity`, `std::vector::reserve(k)` does not shrink capacity.

Pre-reserving is useful when the approximate number of elements to be added is known, as it can reduce buffer reallocations. However, over-reserving retains a lot of unused memory.

### 3.3. `resize(k)`: change the number of logical elements

`resize(k)` changes **`size` to `k`** according to the container contract:

- If `k < size`, the trailing logical elements are discarded.
- If `k > size`, the structure creates `k - size` additional elements according to the data type/container's initialization rules; capacity must be sufficient for `k` elements.
- If `k = size`, the set of logical elements does not change.

With `std::vector<int>`, calling `resize(5)` on the sequence `[10, 20]` creates three additional `int` values initialized to `0`:

```text
Before: size = 2, values [10, 20]
After:  size = 5, values [10, 20, 0, 0, 0]
```

Precisely this difference between **reserving space** and **creating elements** is why `reserve` and `resize` cannot be used interchangeably.

### 3.4. `pop_back`, `clear`, and reclaiming capacity

With `std::vector`:

- `pop_back()` removes one element from the end when the array is non-empty; `size` decreases by 1, while `capacity` stays the same.
- `clear()` removes all logical elements, setting `size` to 0; `capacity` still stays the same.
- `shrink_to_fit()` is a **request** to reduce reserved capacity, which may not be honored. It must not be relied upon to guarantee a specific capacity value.

In other dynamic array structures, the policy for shrinking automatically after deletion may differ. If analyzing cost, the assumed allocation/reclamation policy must be stated explicitly.

### 3.5. Contract comparison table

| Operation | `size` after success | `capacity` after success | Logical contents |
|---|---|---|---|
| `append(x)` | Increases by 1 | Unchanged if room remains; must grow if full | Appends `x` at the end. |
| `reserve(k)` | Unchanged | At least `max(k, capacity_old)` per `std::vector` | No elements added/removed. |
| `resize(k)` | Equal to `k` | Enough for `k`; usually does not shrink when reducing | Adds new elements or drops trailing elements. |
| `set(i, x)` | Unchanged | Unchanged | Only modifies the element at `i`. |
| `pop_back()` | Decreases by 1 | Unchanged per `std::vector` | Removes the last element. |
| `clear()` | Becomes 0 | Unchanged per `std::vector` | Becomes an empty sequence. |

The contracts above assume the operation completes normally. Exceptions from failed allocations, invalid input values, or other errors must be handled according to the specific API's guarantees.

## 4. C++ example: reading `size()` and `capacity()` correctly

`std::vector` allows directly observing the difference between the two values:

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> numbers;
    assert(numbers.size() == 0);

    numbers.reserve(8);
    assert(numbers.size() == 0);       // no elements added yet
    assert(numbers.capacity() >= 8);   // at least 8 slots reserved

    numbers.push_back(10);
    numbers.push_back(20);
    assert(numbers.size() == 2);
    assert(numbers[0] == 10);
    assert(numbers[1] == 20);

    // Wrong: numbers[2] is invalid because size() is still 2.
    // Even though capacity() >= 8, do not access reserved slots via operator[].

    numbers.resize(4);
    assert(numbers.size() == 4);
    assert(numbers[2] == 0);
    assert(numbers[3] == 0);

    auto kept_capacity = numbers.capacity();
    numbers.clear();
    assert(numbers.size() == 0);
    assert(numbers.capacity() == kept_capacity);
}
```

In C++, using `numbers[2]` when `size()==2` is an out-of-bounds access and leads to **undefined behavior**. Reserved memory does not turn a slot there into a constructed element of the `vector`. If you want an API that checks bounds and throws `std::out_of_range`, you can use `numbers.at(i)` instead of `operator[]`.

With `std::vector`, `capacity()` describes the capacity of the storage region reserved for elements, whereas `size()` counts the objects currently belonging to the vector. This detail is especially important for object types with constructors/destructors: `reserve` does not construct `k - size` additional objects, whereas `resize` when increasing size creates new elements according to the container's rules.

## 5. Python example: simulating a dynamic array

Python `list` manages its buffer automatically, but **does not expose a public `capacity()` API** like `std::vector`. The `len(a)` function returns the number of logical elements, while how much extra space is allocated is an implementation detail. To clearly see the two numbers and the state transitions, let us build a small model with a `_size` field and an internal slot array:

```python
class DynamicIntArray:
    def __init__(self, initial_capacity: int = 0) -> None:
        if initial_capacity < 0:
            raise ValueError("capacity must be non-negative")
        self._slots: list[int | None] = [None] * initial_capacity
        self._size = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    def reserve(self, minimum_capacity: int) -> None:
        if minimum_capacity < 0:
            raise ValueError("capacity must be non-negative")
        if minimum_capacity > self.capacity:
            self._slots.extend(
                [None] * (minimum_capacity - self.capacity)
            )

    def append(self, value: int) -> None:
        if self._size == self.capacity:
            self.reserve(max(1, self.capacity * 2))
        self._slots[self._size] = value
        self._size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self._size:
            raise IndexError("index outside logical size")
        result = self._slots[index]
        assert result is not None  # invariant: logical slots hold int
        return result

    def pop(self) -> int:
        if self._size == 0:
            raise IndexError("array is empty")
        self._size -= 1
        result = self._slots[self._size]
        self._slots[self._size] = None
        assert result is not None
        return result


a = DynamicIntArray(2)
assert (a.size, a.capacity) == (0, 2)

a.append(10)
a.append(20)
assert (a.size, a.capacity) == (2, 2)

a.reserve(8)
assert (a.size, a.capacity) == (2, 8)

a.append(30)
assert (a.size, a.capacity) == (3, 8)
assert [a.get(i) for i in range(a.size)] == [10, 20, 30]

assert a.pop() == 30
assert (a.size, a.capacity) == (2, 8)
```

In this example, `_slots` is a **Python list including `None` values representing empty slots**, so `len(_slots)` acts as the capacity of the **custom model**. This does not mean a regular Python `list` exposes capacity in that way. Moreover, `_slots` holds **Python references**, not a raw integer buffer.

Illustrative execution trace:

```text
Create a with capacity 2:
size = 0, capacity = 2  → [ ·  | ·  ]

append(10), append(20):
size = 2, capacity = 2  → [ 10 | 20 ]

reserve(8):
size = 2, capacity = 8  → [ 10 | 20 | · | · | · | · | · | · ]

append(30):
size = 3, capacity = 8  → [ 10 | 20 | 30 | · | · | · | · | · ]

pop():
size = 2, capacity = 8  → [ 10 | 20 | · | · | · | · | · | · ]
```

**Why set `_slots[self._size] = None` after `pop`?** In the Python model, a slot holds a reference to an object. Clearing the reference in the region no longer belonging to the logical sequence prevents the object from being retained just because it remains in the reserved buffer. At the same time, the new `_size` determines which indices can be accessed; the `None` value is merely how an empty slot is represented in the example.

## 6. When does `capacity` actually increase?

A dynamic array can grow according to various policies. At the moment an element is appended when `size == capacity`, **at least one new slot** is needed before completing. A typical policy is:

```text
if size == capacity:
    new_capacity = max(1, 2 * capacity)
    allocate a new buffer of new_capacity slots
    copy/move existing size elements into new buffer
    replace old buffer

store new element at index size
size += 1
```

With this illustrative rule, a sequence of appends starting from an empty array can make capacity step through the levels:

```text
0 → 1 → 2 → 4 → 8 → 16 → 32 → ...
```

During operations where `size < capacity`, `append` does not need to change capacity. **Only when already full** can a buffer reallocation occur. Thus capacity increases in bursts, whereas size increases by one after each successful append.

### 6.1. Why not expand by exactly one slot each time?

Suppose we start from an empty array and always increase capacity from `k` to `k+1` when full. To add `n` elements, the expansions may have to copy `0, 1, 2, ..., n-1` elements respectively:

```text
Total elements copied ≈ 0 + 1 + ... + (n - 1)
                      = n(n - 1)/2
                      = Θ(n²)
```

If growing exponentially, such as doubling, the total number of elements copied across expansions before reaching `n` elements is bounded by a geometric sum:

```text
1 + 2 + 4 + 8 + ... < 2n
```

So the total work for `n` appends (excluding special value handling) is `O(n)`, leading to an **amortized cost of `O(1)` per append**. Still, a single append right when full can take **`O(n)`** because old elements must be copied/moved.

This is why spare capacity is not purely waste: it is typically traded off to reduce the number of expansions.

### 6.2. Time and memory must be accounted for separately

| Action | Time in terms of element count `n` | Memory impact |
|---|---|---|
| Read stored `size` or `capacity` | `O(1)` | `O(1)` |
| Read/write element at index `i < size` | `O(1)` | `O(1)` auxiliary |
| Append at end when space remains | `O(1)` | No buffer reallocation needed |
| Append at end when full | `O(n)` at reallocation | Must create a sufficiently large new region; temporary peak memory may be higher |
| `reserve(k)` when `k > capacity` | `O(n)` if `n` old elements must be moved | Increases storage capacity |
| Remove from end without shrinking buffer | `O(1)` | `capacity` remains unchanged |
| Traverse all `size` elements | `O(n)` | `O(1)` if not creating another sequence |

Buffer memory is proportional to **`capacity`**, often described as `O(capacity)` slots. When an algorithm uses an exponential growth policy without excessive pre-reservation, capacity is usually of the same order as size whenever elements are present, so memory can be described as `O(n)` in the number of elements. However, if `reserve(1_000_000)` is called on an array with only 3 elements, the reserved memory **no longer reflects only `n=3`**; the `capacity` parameter must be stated explicitly in the analysis.

## 7. Edge cases and common design bugs

### 7.1. An empty array can still have an allocated buffer

```text
Case A: size = 0, capacity = 0
Case B: size = 0, capacity = 16
```

Both represent **an empty sequence**. Case B differs in that up to 16 elements can be appended without needing to expand the buffer. Therefore, the "array is empty" condition must be based on **`size == 0`**, not `capacity == 0`.

### 7.2. Physical free space does not mean logical elements exist

If `size=3`, `capacity=10`, indices `3..9` belong to the **reserved region**, not the valid domain for element read/write operations. To write a new element at the end, it must go through an operation that increments size and preserves invariants, such as `append` or `resize`.

This is a common source of bugs:

```cpp
std::vector<int> v;
v.reserve(10);
// v[0] = 42;    // WRONG: size() is still 0, out-of-bounds access
v.push_back(42); // RIGHT: size() becomes 1
```

### 7.3. After buffer reallocation, physical locations may change

When `std::vector` reallocates capacity, pointers, references, or iterators to elements in the old buffer **may become invalid** according to container rules. If `reserve(k)` triggers a reallocation, all iterators and references to elements are invalidated. Therefore:

- Logical values and order may remain the same after `reserve`.
- However, the **physical addresses** of the elements may change.
- Old pointers or iterators should not continue to be used when the API's invalidation rules indicate they have expired.

An easy-to-remember example: the element count `size` does not change after `reserve`, yet that **does not prove** pointers to elements remain valid.

### 7.4. Removing elements does not necessarily return memory to the system immediately

If many elements are removed and `size` drops sharply while `capacity` stays large, the program may keep the buffer for reuse. This is a useful choice when element count repeatedly rises and falls; conversely, it may be unsuitable when data permanently shrinks and memory is constrained.

Shrinking may require reallocation and moving elements, so the buffer should not be shrunk after **every** removal: in some implementations, repeatedly growing and shrinking near a threshold can cause repeated reallocations (*thrashing*). Structures supporting automatic shrinking typically need a dedicated threshold policy.

### 7.5. Distinguishing element limits from allocation success

`capacity` describes the space **currently** allocated. It does not guarantee system memory will always suffice for the next expansion, nor does it necessarily equal the maximum size the container can support. For example, `std::vector::max_size()` is a limit related to the number of elements that can be represented/allocated at the API level, distinct from current capacity. Allocation failures can still occur when requesting large capacities.

## 8. Applications in other data structures

| Structure / problem | What does `size` mean? | How does `capacity` help? |
|---|---|---|
| **Stack using a dynamic array** | Number of elements on the stack; top at `size-1` when non-empty | Allows many `push` calls without reallocating. |
| **Circular-array queue** | Number of queued elements | Number of slots in the ring; enqueue when `size < capacity`, computing slots via modulo. |
| **Array-based binary heap** | Number of nodes actually in the heap | Room for new nodes; parent/child formulas apply only to indices smaller than `size`. |
| **Open-addressing hash table** | Number of active entries (deleted slots may also need tracking) | Number of available slots/buckets, affecting load factor and rehash policy. |
| **Graph adjacency list** | Current number of neighbors of a vertex | Number of pre-allocated slots in the neighbor array. |
| **Log data / sample stream** | Number of collected records | Reduces reallocations as many new records arrive. |

**Note on hash tables:** `size` and `capacity` may have specific definitions in each library, especially when buckets, deleted slots, or load factors participate in expansion decisions. The table above only refers to the general idea of "logical items versus allocated storage resources", and does not claim every hash table API uses those exact names.

For node-based trees and linked lists, the logical node count may also be stored as `size`, though there is usually no **single contiguous buffer** with a shared capacity like a dynamic array. This is a representation difference to weigh when selecting a structure for a problem.

## 9. Reasoning workflow when reading or implementing a dynamic array

Before each change, determine:

1. **Valid element domain:** `0 ≤ index < size`. An allocated slot outside this domain must not be treated as an element.
2. **Buffer invariant:** `0 ≤ size ≤ capacity`; elements in the logical domain are validly initialized.
3. **Operation contract:** will the operation change `size`, `capacity`, or both? Which old elements must be preserved?
4. **Allocation point:** if `size == capacity` before `append`, how is room ensured for adding?
5. **Cost:** does the operation just write one slot or require reallocating/copying many elements? Does it raise temporary peak memory?
6. **Error and reference rules:** if allocation fails, how must the array handle it per the API? Are old pointers/iterators still valid?

For example, when a system knows it will collect about `50_000` records, it can proactively call `reserve(50_000)` before adding to reduce allocations during collection. Yet `reserve` does not change the number of records, so a loop reading data must still run up to `size`, not `capacity`.

## 10. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "`size = 3, capacity = 8` means there are 8 elements, 5 of which are empty." | There are only **3 logical elements**; the remaining 5 slots are reserved capacity. |
| "An empty array must have `capacity` equal to 0." | An array is empty when `size = 0`; capacity can be greater than 0. |
| "Calling `reserve(100)` creates 100 elements." | It reserves room for at least 100 elements in `std::vector`; `size` does not change. |
| "Calling `resize(100)` only pre-allocates memory." | It changes the logical element count to 100 and may construct additional new elements. |
| "If a slot is allocated, it can be read by index." | Only indices `0..size-1` are valid according to the contract. |
| "`pop_back` always returns memory to the system." | In `std::vector`, capacity is preserved after `pop_back`. |
| "`capacity` is the number of allocated bytes." | Typically it is the **number of element slots**; byte count also depends on slot size and overhead. |
| "`append` always takes `O(1)`." | `O(1)` **amortized** under exponential growth; individual reallocations can be `O(n)`. |
| "If `size` does not change, element addresses do not change." | `reserve` can reallocate and invalidate old references/iterators. |
| "Python `list` has `capacity()` like `std::vector`." | Python `list` only provides `len` for the element count; capacity is not a public API. |

## 11. Practice questions

**Exercise 1 — Reading state.** A dynamic array has `size = 5`, `capacity = 12`. How many logical elements are there, and how many reserved slots? What are the valid indices if 0-based?

*Hint:* There are 5 elements and 7 free slots; valid indices are `0..4`, not `0..11`.

**Exercise 2 — Tracing transitions.** Start with `size=2`, `capacity=4`, sequence `[A,B]`. Call `append(C)`, `append(D)`, `append(E)` under a doubling-when-full policy. State `size`/`capacity` after each call.

*Hint:* `(3,4)` → `(4,4)` → `(5,8)`; only the last call requires expansion.

**Exercise 3 — `reserve` or `resize`?** In C++, given `std::vector<int> v = {1,2}`. Compare `v.reserve(5)` with `v.resize(5)` regarding `size`, `capacity`, and the element at index `4`.

*Hint:* `reserve` keeps `size=2`, so `v[4]` is invalid; `resize` sets `size=5`, creates new `int`s with value `0`, and ensures sufficient capacity.

**Exercise 4 — Invariant.** A custom function increments `size` from `capacity` to `capacity+1` before ensuring a large enough buffer exists. At that moment, what condition does it violate? How should the order of operations be fixed?

*Hint:* It violates `size ≤ capacity`; ensure `capacity ≥ size+1` and successfully prepare the new slot before finalizing the `size` update.

**Exercise 5 — Cost calculation.** Why can increasing capacity by exactly one slot when full cause `Θ(n²)` total copying work after `n` appends, whereas doubling takes `O(n)` total?

*Hint:* Sum the copied element counts as an arithmetic series `0+1+...+(n-1)` versus a geometric series `1+2+4+...`.

**Exercise 6 — Memory.** An array has `size=10`, `capacity=1000`, where each reference slot is assumed to take 8 bytes. Estimate the memory **for the reference slots alone**; why must we not conclude this is the entire memory used by the application?

*Hint:* `1000×8=8000` bytes for the slot region as assumed; there are also metadata, allocator overhead, referenced objects, and other memory.

**Exercise 7 — Choosing a structure.** You implement a binary heap using a dynamic array with `size=6` and `capacity=16`. The child-node formulas for index `i=3` yield `7` and `8`. May they be treated as heap nodes?

*Hint:* No. Heap node indices must be less than `size=6`; capacity only indicates the buffer has room, and does not create logical nodes.

---

**Key takeaway:** `size` tells **how many elements actually belong to the array**, while `capacity` tells **how many elements the buffer has prepared room for before the next expansion**. Always maintain `0 ≤ size ≤ capacity`, bounds-check indices using `size`, distinguish `reserve` from `resize`, and account for allocation costs in terms of `capacity` when analyzing performance and memory.
