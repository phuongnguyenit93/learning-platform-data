# Appending When Space Remains vs. When Reallocation Is Required

A **dynamic array** looks like a regular array when accessing elements: given index `i`, you retrieve `a[i]` in O(1). The difference lies in the ability to **append elements to the end** even as the element count grows over time. To do that, a dynamic array maintains a storage region that can hold **more elements than currently in use**. When free slots remain, appending at the end is straightforward; when the storage region is full, the structure must expand capacity and may have to move all elements to another memory region.

This lesson belongs to the **Dynamic Arrays** chapter in the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds fundamentals through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, emphasizing invariants, operations, and time and memory complexity to choose suitable structures. The topic here is the two cases of the **append / push_back** operation, explaining why we often write "**O(1) amortized**" even though individual appends can take **O(n)**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **size** (number of existing elements) from **capacity** (number of reserved slots) and state the invariant `0 ≤ size ≤ capacity`.
2. Describe the append-at-end operation in both cases: `size < capacity` and `size == capacity`.
3. Explain when reallocation is needed, that old elements may be copied/moved, and which pointers/references/iterators risk invalidation.
4. Analyze **O(1)** when space remains, **O(n)** worst case on expansion, and **O(1) amortized** for a sequence of operations with an exponential capacity-growth strategy.
5. Compare growing capacity by a fixed amount versus growing proportionally, including trade-offs among allocation count, moved data volume, and reserved memory.
6. Use `append`, `reserve`, `size`, and `capacity` with accurate semantics in Python, C, and C++ examples, and relate them to stacks, queues, and heaps.

## 2. Two core numbers: size and capacity

### 2.1. Existing elements and reserved slots

Suppose a dynamic array has three elements A, B, C, while the storage region has room for five elements:

~~~text
size = 3
capacity = 5

Slot index:   0     1     2     3     4
           +-----+-----+-----+-----+-----+
Memory:    |  A  |  B  |  C  |     |     |
           +-----+-----+-----+-----+-----+
           <----- size ---->
           <----------- capacity ------------>
~~~

- **size** (also called `length` or `count` depending on the API) is the number of elements *currently belonging to the array*: here equal to 3.
- **capacity** is the number of element slots the storage region **has currently reserved**: here equal to 5.
- The last two slots are not yet logical elements of the array. Reading `a[4]` just because `capacity == 5` is wrong if `size == 3`.
- When appending D at the end, the structure writes D into slot index 3 and increments `size` to 4; `capacity` remains 5.

A dynamic array must preserve:

\[
0 \le \text{size} \le \text{capacity}.
\]

For any logical index `i`, `a[i]` may only be read/written if `0 ≤ i < size`. **Reserved capacity is not the valid element count.**

### 2.2. Capacity is not "remaining free RAM"

When `size == capacity`, we say **the buffer of this array itself is full**. That does not prove the machine is out of RAM. The next operation *can* request a larger storage region if the allocator permits.

Conversely, even when `size < capacity`, the program's overall memory may still be nearly exhausted. "Room left in the buffer" speaks only to **the ability to write one more element into the array's existing reserved region**.

### 2.3. Visualizing via C++ vector

In C++, `std::vector` provides `size()` and `capacity()` separately:

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> numbers;
    numbers.reserve(5);  // Request ability to hold at least 5 elements.
    assert(numbers.size() == 0);
    assert(numbers.capacity() >= 5);

    numbers.push_back(10);
    numbers.push_back(20);
    numbers.push_back(30);

    assert(numbers.size() == 3);
    assert(numbers.capacity() >= 5);
    assert(numbers[2] == 30);
}
~~~

`reserve(5)` **does not create five elements with values**; it only requests storage enough for at least five elements. Nor should one assume `capacity() == 5`, since the library may reserve more. `resize(5)` has a different meaning: it **changes the logical element count** to five, adding or removing elements according to the data type's rules.

In Python, the `list` type is a dynamic array at the common implementation level, yet the standard API has no direct `list.capacity()` or `list.reserve()` equivalent. Therefore, examples using Python `list` only demonstrate appending at the end, whereas `capacity` examples usually use C++ or a simulated model.

## 3. Appending when space remains: O(1)

### 3.1. The operation only needs one trailing slot

Given the state:

~~~text
Before append("D"):
size = 3, capacity = 5

[A] [B] [C] [ ] [ ]
             ^   ^
             |   slot at index = size will be written next
         current last element

After append("D"):
size = 4, capacity = 5

[A] [B] [C] [D] [ ]
~~~

Pseudocode:

~~~text
append(x):
    if size < capacity:
        data[size] = x
        size = size + 1
        return success
~~~

There are only two main tasks: write the element into the slot at index `size`, then increment `size` by one. Existing elements A, B, C do not need to be moved.

For elements whose write/move cost is treated as constant, the number of steps **does not depend on element count n**, hence the time is **O(1)**. There is no reason to call append O(n) every time simply because a dynamic array *might* reallocate on later calls.

### 3.2. Invariants before and after appending

Suppose before appending:

- `0 ≤ size < capacity`;
- elements `data[0], ..., data[size-1]` are valid elements in the exact order added;
- slot `data[size]` lies in the reserved region, ready to receive the new element per the data type's mechanism.

After the operation:

- `size' = size + 1`;
- `capacity' = capacity`;
- `data[size]` holds the new element;
- old elements keep their relative positions and the logical index range remains contiguous.

The condition `size < capacity` is what must be checked **before writing** to the new position. If this check is omitted in a manually managed memory implementation, the operation can write out of bounds of the storage region.

### 3.3. Random access and appending at the end are different operations

In a dynamic array:

- `a[i]` (given a valid index) is **O(1)**;
- `append(x)` when `size < capacity` is **O(1)**;
- inserting at the front or middle is usually **O(n)** due to shifting elements;
- searching for a value in an unsorted array without an auxiliary index is usually **O(n)** in the worst case.

Having a structure that supports fast append **does not** make every other operation as fast as append. In particular, `append` is not synonymous with `insert(0, x)`.

## 4. When the array is full: capacity must be expanded

### 4.1. Situation causing reallocation

Suppose `size == capacity == 4`:

~~~text
Before append("E"):
size = 4, capacity = 4

Old buffer:
+-----+-----+-----+-----+
|  A  |  B  |  C  |  D  |
+-----+-----+-----+-----+
    No reserved slots left.
~~~

A common implementation is **exponential capacity growth**, such as doubling: `newCapacity = 2 × oldCapacity`. Then, in the new-region allocation model:

1. Compute a new capacity larger than the old capacity; check that multiplication does not overflow size bounds.
2. Request a storage region large enough for `newCapacity` elements.
3. Copy or move the `size` old elements to the new region, preserving logical order.
4. Append the new element at position `size`.
5. Switch the array to use the new region; update `size` and `capacity`; reclaim the old region once safe.

~~~text
Old buffer (capacity = 4):
[A] [B] [C] [D]
  |   |   |   |
  v   v   v   v
New buffer (capacity = 8):
[A] [B] [C] [D] [E] [ ] [ ] [ ]
                    ^
                New element

After append("E"): size = 5, capacity = 8
~~~

**Implementation note:** Reallocation APIs like `realloc` in C *can* expand the memory region in place if the allocator allows, so copying n elements is not necessarily required on **every** real expansion. Still, if moving to a new region is necessary, transferring the elements is required, and the **worst case** of a single append can be **O(n)**.

### 4.2. Why can an append take O(n)?

At the moment it is full, the array holds n elements. If it must move to a new region, the operation needs to process the n old elements and add one new element:

\[
T_{\text{append, full}}(n) = O(n) + O(1) = O(n).
\]

If elements are of a type with complex copy/move operations, cost must also account for the cost of handling **one element**. For example, copying n objects containing large resources can be more expensive than copying n integers. The O(n) statement here assumes copying/moving one element takes O(1) in the model under consideration.

On the other hand, requesting a larger memory block also has a cost and can **fail**. A correct implementation needs to keep the old array valid if expansion fails; it must not increment `size` when the new element has not actually been stored successfully.

### 4.3. Reallocation differs from adding one element into existing space

The two paths have different states:

| Condition before append | Needs new storage region? | Reprocesses old elements? | Updates |
| --- | --- | --- | --- |
| `size < capacity` | No | No | Write `data[size]`, increment `size` |
| `size == capacity` | Usually expands reserved region | May need to move/copy n elements | Expand safely, write new element, update `size` and `capacity` |

This is why one cannot look only at the complexity of *one* individual operation to determine the total cost of thousands of append operations.

## 5. Simulating a dynamic array to observe capacity growths

The Python example below **simulates** a capacity-doubling strategy. It intentionally creates a new list and copies manually to count element transfers so the mechanism is visible; it **does not accurately describe the internal growth policy of Python `list`**.

~~~python
class DemoDynamicArray:
    def __init__(self):
        self._storage = []
        self.size = 0
        self.capacity = 0
        self.copies = 0
        self.growth_events = []

    def append(self, value):
        if self.size == self.capacity:
            old_capacity = self.capacity
            new_capacity = 1 if old_capacity == 0 else 2 * old_capacity

            new_storage = [None] * new_capacity
            for i in range(self.size):
                new_storage[i] = self._storage[i]
                self.copies += 1

            self._storage = new_storage
            self.capacity = new_capacity
            self.growth_events.append(
                (old_capacity, new_capacity, self.size)
            )

        self._storage[self.size] = value
        self.size += 1

    def get(self, i):
        if not (0 <= i < self.size):
            raise IndexError("Index outside valid elements")
        return self._storage[i]

    def to_list(self):
        return self._storage[:self.size]


array = DemoDynamicArray()

for number in range(9):
    array.append(number)

assert array.size == 9
assert array.capacity == 16
assert array.copies == 15
assert array.get(8) == 8
assert array.to_list() == list(range(9))
assert array.growth_events == [
    (0, 1, 0),
    (1, 2, 1),
    (2, 4, 2),
    (4, 8, 4),
    (8, 16, 8),
]
~~~

The tuples `(old_capacity, new_capacity, copies_this_time)` show how many elements had to be transferred upon each reallocation:

| Expansion # | Old → new capacity | Existing elements to copy | Triggering element |
| --- | --- | --- | --- |
| 1 | 0 → 1 | 0 | 1st element |
| 2 | 1 → 2 | 1 | 2nd element |
| 3 | 2 → 4 | 2 | 3rd element |
| 4 | 4 → 8 | 4 | 5th element |
| 5 | 8 → 16 | 8 | 9th element |

After nine append calls, the total number of old elements copied is `0 + 1 + 2 + 4 + 8 = 15`. Additionally, there are nine writes of new elements. The cost has **spikes** at the 2nd, 3rd, 5th, and 9th calls; calls with remaining room are very cheap.

The fact that a Python `list` can contain `None` as a valid value also shows why one must rely on **size**, not on whether a slot looks "empty". The sequence `[None] * capacity` in the model is merely a way to create simulated storage; it does not turn slots from index `size` to `capacity - 1` into logical elements.

## 6. Why is append still O(1) amortized?

### 6.1. Distinguishing three kinds of complexity statements

- **O(1) when space remains:** every append that does not need to expand has constant cost.
- **O(n) worst case:** an append on a full array may have to process n old elements.
- **O(1) amortized:** in a **long sequence** of appends with a fixed-ratio capacity growth strategy greater than 1, the total cost of n appends is O(n), meaning the average cost *per sequence of operations* is O(1).

**Amortized does not mean any arbitrary append is always fast**. Nor does it necessarily mean probabilistic "expected time". Amortized analysis provides a bound for every sequence of operations satisfying the assumptions, without assigning a random probability distribution to the data.

### 6.2. Summing total cost when capacity doubles

Suppose we start from an empty array with `capacity = 0`; the first time it allocates space for one element, and subsequently doubles capacity when full:

~~~text
Capacity after each expansion: 1, 2, 4, 8, 16, 32, ...
Elements to move:              0, 1, 2, 4,  8, 16, ...
~~~

After n appends:

- Writing the new elements themselves takes **n** writes, totaling **O(n)**.
- The number of old elements moved during expansions equals a geometric sum `1 + 2 + 4 + ...`, stopping at the last expansion before or when the element count reaches n.
- Total old-element moves are **less than 2n** (a convenient upper bound; in practice it may be smaller).

Therefore, in the model counting per-element writes/moves:

\[
\text{Total work of }n\text{ appends} < n + 2n = 3n.
\]

Hence total time is **O(n)**, and the amortized cost per call is:

\[
\frac{O(n)}{n} = O(1).
\]

Saying "each append performs only three writes" is **wrong**. Sometimes there is only one write, sometimes thousands of elements must be moved; it is the **total** over n appends that is bounded by a constant times n. The cost of allocating the new region must also be accounted for in the model; with allocated region sizes growing geometrically, the capacity-proportional allocation costs still sum to O(n).

### 6.3. Example of nine appends

In the model from Section 5:

- New elements written: **9**.
- Total old elements copied across expansions: **15**.
- Total element write/move operations: **24**.

The average is `24/9 ≈ 2.67` operations per append, even though the 9th call alone had to move 8 old elements and write one new element. For larger n, the number of reallocations grows slowly as log n, while non-expanding appends continue to make up the vast majority of the sequence.

### 6.4. Invariants that must hold in the argument

The proof above relies on specific assumptions:

1. Initial capacity is finite and grows by a **fixed factor greater than 1** when full (e.g., doubling).
2. Each append adds only **one** element at the end.
3. No other arbitrary operations force continuous reallocations, such as intentionally shrinking the buffer after each append.
4. The cost to copy/move one element is treated as constant; if large objects have copies costing k time, the factor k must be included.
5. Allocation limits and capacity calculation overflow are not exceeded.

These assumptions explain the difference between **the complexity of the growth policy** and **the performance of a specific library**.

## 7. How much should capacity grow?

### 7.1. Fixed-increment vs. proportional growth

There are two typical strategies:

**Strategy A — grow by only d slots each time it is full**, e.g., add 10 slots.

~~~text
Capacity: 10, 20, 30, 40, 50, ...
~~~

If d is fixed and after many additions all old elements must be copied, the elements moved across expansions grow like `d + 2d + 3d + ...`. To add n elements, the total transfer cost can reach **Θ(n²/d)**, corresponding to **Θ(n²)** when d is a constant. Then the amortized cost per append is no longer O(1) but rises to **Θ(n)**.

**Strategy B — grow by a factor g > 1 each time it is full**, e.g., 1.5x or 2x.

~~~text
If g = 2:   1, 2, 4, 8, 16, ...
If g ≈ 1.5: a proportionally growing sequence, with capacity rounding.
~~~

The expanded sizes grow exponentially, and the total elements to transfer is O(n). Thus append has **O(1) amortized**, under the stated assumptions.

### 7.2. Time and memory trade-offs

| Growth method | Advantage | Cost / trade-off |
| --- | --- | --- |
| Add fixed slots d | Spare capacity after each expansion is relatively small | Many expansions; total copying can be Θ(n²) |
| Grow by factor 1.5 | Usually reduces empty slots compared to doubling | More allocations/moves than with a larger factor |
| Double | Few allocations, simple amortized argument | Right after expansion, spare space can nearly equal current element count |
| Pre-reserve expected capacity | Limits reallocations within a known range | May hold many unused slots if estimate is too high |

No single growth factor is universally optimal. Libraries may use their own policies depending on version, platform, allocator, element size, and system limits. One must not claim Python `list` or C++ `std::vector` **always** grows by exactly two; doubling above is a common teaching model for Big-O analysis.

### 7.3. Is spare capacity wasteful?

Spare slots allow a series of subsequent appends **without reallocating**. This is a trade-off: setting aside extra memory to reduce data movement costs and new-region requests.

If elements are only appended and capacity grows by a fixed ratio, capacity is usually **O(n)** relative to the n existing elements. Under the doubling rule starting from 1, after appends with no deletions, `capacity < 2 × size` when `size > 0`. However, if an array undergoes many **deletions** without shrinking the buffer, capacity can become much larger than size. In addition, calling `reserve` with a very large capacity can create a large spare gap as requested by the program.

A reallocation to a new region may temporarily require **both the old buffer and the new buffer** before reclaiming the old buffer. Thus, **peak memory usage** during expansion can be higher than the final buffer size. Details depend on the allocator and element type, yet cannot be ignored in RAM-constrained applications.

## 8. Pre-reserving: reserve differs from resize and append

When it is known fairly accurately that k elements will be added, one can **pre-reserve** to reduce reallocations.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> data;

    data.reserve(1000);
    assert(data.size() == 0);
    assert(data.capacity() >= 1000);

    for (int i = 0; i < 1000; ++i) {
        data.push_back(i);
    }

    assert(data.size() == 1000);
    assert(data[999] == 999);
}
~~~

After `reserve(1000)` succeeds, appending 1000 integer elements to an empty `std::vector` needs no reallocation due to exhausting capacity. Still, `reserve` itself **may have to allocate and move existing elements**. Calling `reserve` repeatedly with capacities increasing too slowly before each append can defeat the amortized benefit of proportional self-growth.

Distinction:

| C++ vector operation | Changes `size`? | Changes `capacity`? | Purpose |
| --- | --- | --- | --- |
| `push_back(x)` | Yes, adds one element | Only grows when needed | Append element at the end |
| `reserve(k)` | No | May grow, at least k if k > current | Reserve space for future appends |
| `resize(k)` | Yes, becomes k | May need to grow if k exceeds capacity | Change number of existing elements |
| `clear()` | Yes, to 0 | Typically capacity does not decrease | Remove all logical elements |
| `shrink_to_fit()` | No | May decrease; non-binding request to library | Request reducing reserved region |

**Note:** `resize(k)` with k larger than size actually adds elements with initialization rules; you cannot call `reserve(k)` and then read `data[k-1]` when k logical elements do not yet exist.

## 9. Illustrative C implementation with allocation checks

The C snippet below uses `realloc` to grow the storage region when needed. The allocator may expand in place or relocate memory, yet the program **always uses the pointer returned by `realloc`**. To avoid losing old data on allocation failure, the new pointer is stored in a temporary variable before updating the array.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    int *data;
    size_t size;
    size_t capacity;
} IntVector;

bool int_vector_append(IntVector *v, int value) {
    if (v == NULL) {
        return false;
    }

    if (v->size == v->capacity) {
        size_t new_capacity;

        if (v->capacity == 0) {
            new_capacity = 1;
        } else {
            if (v->capacity > SIZE_MAX / 2) {
                return false;  /* Prevent overflow on doubling. */
            }
            new_capacity = 2 * v->capacity;
        }

        if (new_capacity > SIZE_MAX / sizeof *v->data) {
            return false;      /* Prevent overflow in byte count. */
        }

        int *new_data = realloc(
            v->data, new_capacity * sizeof *v->data
        );
        if (new_data == NULL) {
            return false;      /* Old region stays valid. */
        }

        v->data = new_data;
        v->capacity = new_capacity;
    }

    v->data[v->size] = value;
    ++v->size;
    return true;
}

int main(void) {
    IntVector v = {0};  /* data=NULL, size=0, capacity=0 */

    for (int i = 0; i < 9; ++i) {
        if (!int_vector_append(&v, i)) {
            free(v.data);
            return EXIT_FAILURE;
        }
    }

    bool ok = v.size == 9
           && v.capacity >= v.size
           && v.data[0] == 0
           && v.data[8] == 8;

    free(v.data);       /* Free only once. */
    return ok ? EXIT_SUCCESS : EXIT_FAILURE;
}
~~~

Points to understand:

1. `IntVector v = {0}` initializes the empty array state; `realloc(NULL, n)` for positive n acts like a fresh allocation.
2. When not full, the function goes straight to `v->data[v->size] = value` without calling `realloc`.
3. When full, it grows capacity from 0 to 1, then doubles; both capacity multiplication and byte conversion have overflow checks.
4. If `realloc` fails and returns `NULL`, old data remains intact; the function reports failure and leaves `size` and `capacity` unchanged.
5. If `realloc` succeeds, the old pointer must no longer be used as the data pointer; the program keeps the **return value** from `realloc`.
6. `free(v.data)` releases the buffer when no longer needed; C has no automatic reclamation for `malloc/realloc` allocations.

This is an example for `int`, where copying/moving raw memory contents suits how `realloc` operates. In C++ and with types having constructors, destructors, or resource-ownership invariants, `realloc` must not be used instead of `std::vector<T>`'s growth mechanism: the library must construct, move/copy, and destroy objects according to the type's rules.

## 10. Reallocation and validity of references/pointers

### 10.1. Why can old references dangle?

If the old buffer is replaced by a new buffer at another address, a pointer pointing to an old element will point to a region that is no longer that element's valid location. This is **pointer/reference invalidation**.

~~~text
Before reallocation:
pointer p
   |
   v
[10] [20] [30]   (old buffer)

After moving to new region:
[10] [20] [30] [40] [ ] [ ]   (new buffer)
old buffer is reclaimed -> p may no longer be dereferenced
~~~

With `std::vector`, when `push_back` causes a reallocation, **all pointers, references, and iterators to old elements become invalid**. When `push_back` does not cause reallocation, references/pointers to existing elements stay valid, yet the pre-operation `end()` iterator becomes invalid.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> v;
    v.reserve(4);
    v.push_back(10);
    v.push_back(20);

    const int* before = &v[0];
    v.push_back(30);  // Capacity suffices so no reallocation.
    assert(*before == 10);

    const auto old_capacity = v.capacity();
    v.resize(old_capacity);   // Fill existing capacity.
    v.push_back(99);          // Forces larger capacity.

    assert(v.capacity() > old_capacity);
    // Do not use *before once reallocation has occurred.
}
~~~

The example never dereferences `before` after the array has expanded. Nor should one rely on an address *looking the same* to conclude a pointer is definitely still valid: follow the API's validity rules.

In Python, `a.append(x)` may cause the **internal references array** of the list to change, yet that is an implementation detail. Python names referencing the **list object** are not thereby rebound to another list; the list object's identity stays the same. Avoid applying C/C++ raw-pointer rules to Python object references.

### 10.2. Indices and pointers have different stability properties

An index `i` is a logical position, which can be reused to retrieve `v[i]` after the buffer reallocates **if i is still valid** and element order has not changed. Yet a raw pointer to `&v[i]` may no longer be valid.

Conversely, if **inserting/deleting at the front or middle**, index i may still be within bounds yet represent a different element. Reallocation and order shifting are two distinct causes to consider when holding an access path to data.

### 10.3. Do not guess capacity after each append

C++ `std::vector` guarantees behavior and complexity per the library contract, but does not mandate that every implementation use a single publicly exposed fixed capacity growth factor. Python `list` also has its own allocation policy that can vary by version/implementation.

Therefore, when needing to know exact allocation counts, RAM usage, or per-append latency, **measure in the real environment**. Amortized O(1) analysis is a design basis, not a runtime execution log.

## 11. Appending differs from other modification operations

### 11.1. Front and middle insertions

When wanting to insert X into the middle of `[A, B, C, D]`, the program usually has to shift many elements right, even when spare capacity remains:

~~~text
Before:
[A] [B] [C] [D] [ ] [ ]

Insert X at index 1:
[A] [X] [B] [C] [D] [ ]
        ^   ^   ^
      Trailing elements must shift.
~~~

Therefore, **inserting at position i** has **O(n)** worst-case cost. If capacity remains, no reallocation occurs, yet elements must still be shifted. Front/middle deletion is also usually O(n) due to shifting remaining elements left.

### 11.2. Popping at the end and shrinking capacity

Removing the last element usually only requires decrementing `size`, so it is **O(1)** if not shrinking the buffer and element destruction takes constant time. Many libraries **do not automatically shrink capacity on every deletion**, because frequent reallocations would cause unnecessary overhead.

If an implementation doubles when full yet **halves immediately when size drops to half capacity**, an alternating append/delete pair near the threshold can cause the buffer to repeatedly expand and shrink and copy large numbers of elements.

A self-implemented strategy is to use **separated thresholds** (hysteresis): grow when full, only shrink when `size ≤ capacity/4`, then roughly halve capacity. This avoids oscillation at a single threshold, given proper design and analysis.

### 11.3. When using queues, heaps, or stacks

Match operations to the right structure:

| Need | Usually suitable structure | Relation to dynamic array |
| --- | --- | --- |
| **LIFO stack**: push and pop at top | Dynamic array or dedicated stack | `push` at end O(1) amortized, `pop` at end O(1) if buffer not shrunk |
| **FIFO queue**: enqueue at back, dequeue at front | Deque, ring buffer, dedicated queue | Using `pop(0)` on a dynamic array is usually O(n), even though `append` is fast |
| **Binary heap**: insert priority element | Dynamic array storing heap structure | Appending at end is O(1) amortized, yet heap adjustment `sift-up` takes O(log n) |
| **Linked list**: link known node | Nodes and links | Inserting after a known node can be O(1) without shifting the whole sequence, yet indexed access is usually O(n) |
| **Hash table**: lookup by key | Slot/bucket table and growth policy | Can have O(n) reallocation/rehashing bursts, so amortized cost analysis is also commonly needed |
| **Graph**: adjacency list | Each vertex can hold a dynamic array of neighbors | Appending a neighbor at the end benefits from amortized append, though traversing/finding edges has its own cost |

A dynamic array efficiently supports the **linear representation** part. It does not by itself enforce a queue's FIFO invariant, a heap's parent–child priority, or relationships among graph vertices.

## 12. Operation cost table to remember

Let n = `size` at the time of the operation, c = `capacity`. The table assumes constant per-element handling cost, a common implementation with contiguous storage, and proportional capacity growth when full.

| Operation | Condition | Time | Memory cost / points to note |
| --- | --- | --- | --- |
| Read `a[i]` | `0 ≤ i < n` | **O(1)** | No traversal from start needed |
| Overwrite `a[i]` | Valid index | **O(1)** | May need to destroy/assign element per type rules |
| Append at end | `n < c` | **O(1)** | No reallocation, size increases by 1 |
| Append at end | `n == c` | **O(n)** worst case | May move n elements; allocation may fail |
| n consecutive appends at end | Capacity grows by ratio > 1 | **O(n)** total, **O(1) amortized/call** | Buffer memory **O(n)** if append-only without excessive reserve |
| Pop/delete at end | Without shrinking buffer | **O(1)** | Size decreases, capacity usually preserved |
| Insert/delete at front or middle | n elements | **O(n)** worst case | Shifts trailing elements |
| `reserve(k)` growing capacity | k > c | Can be **O(n)** moving old elements | Does not increase size; capacity at least k |
| Traverse all | n elements | **O(n)** | Good locality in many implementations |
| Search value in unsorted array | No auxiliary index | **O(n)** worst case | O(1) random access does not make value lookup O(1) |

**Distinction to remember:** `O(1) amortized` for append is a conclusion about **many operations under a growth policy**, and must not be replaced by `O(1) worst-case`. When hard per-write latency is required, a single O(n) expansion can still be a major issue despite good overall throughput.

## 13. Application scenario: collecting streaming records

A service receives about one million sensor samples, each a `(timestamp, value)` pair, mostly just **appended at the end**; afterward the application may traverse them to compute statistics.

A dynamic array fits because:

- Sample arrival order is preserved on append.
- Once n samples exist, reading the sample at index i is O(1).
- Many consecutive appends take O(n) total time when capacity grows appropriately.
- Sequential scanning of storage slots is usually cache-friendly, depending on element representation.

However, choices must account for practical constraints:

**When approximate count is known beforehand:** reserve enough space once via the appropriate API to reduce reallocations during ingestion. If the estimate is very high, the reserved region may occupy substantial RAM.

**When the application has strict latency requirements:** even though append is amortized O(1), a reallocation can cause a large latency spike or high peak memory. Consider pre-reserving, segmented storage, or a bounded circular buffer design, depending on data requirements and memory limits.

**When data is frequently removed from the front:** if each expired sample must be removed immediately by shifting the entire array, each deletion could cost O(n). A ring buffer/deque or head-index management mechanism may be more suitable.

**When records are large objects:** if the array directly stores objects expensive to move, consider representations that reduce move cost and preserve ownership/lifetime invariants.

Deciding to use a dynamic array must consider the **dominant operation types**, not merely that the element count changes.

## 14. Common misconceptions

**Misconception 1 — "A dynamic array always has infinite room automatically."** A dynamic array requests more storage when needed, but remains subject to address limits, RAM, the allocator, and library policies. Operations can fail.

**Misconception 2 — "Capacity equals element count."** Size is the number of valid elements; capacity is the number of reserved slots. Valid indices must be based on size.

**Misconception 3 — "Every append strictly takes O(1)."** When full, n elements may have to be moved; a single append can be O(n). Only with an appropriate expansion strategy is **amortized** O(1) guaranteed.

**Misconception 4 — "When full, the machine is definitely out of memory."** Full here means the current buffer has no room left, not that the entire system is out of RAM.

**Misconception 5 — "Expanding an array always moves data."** `realloc` can expand in place; yet there is no guarantee it always can. Account for region relocation and pointer invalidation.

**Misconception 6 — "Every dynamic array doubles capacity by one exact formula."** Growth factor and rounding depend on the implementation. Doubling is an analytical model, not a universal specification of every library.

**Misconception 7 — "Adding one slot each time is also O(1) amortized."** If each full state only adds a constant number of slots and copies the whole array, total cost of n appends can be O(n²), losing the O(1) amortized guarantee.

**Misconception 8 — "`reserve(100)` pre-creates 100 accessible elements."** `reserve` changes reserved capacity, not size. To have logical elements, you must append or resize properly.

**Misconception 9 — "Keeping a pointer to `vector[0]` is always safe."** A reallocation can invalidate old pointers/references/iterators. Check validity rules after structural modifications.

**Misconception 10 — "Append is fast, so `pop(0)` is also fast."** Removing from the front of a dynamic array usually requires shifting elements and costs O(n); for FIFO consider queue/deque/ring buffer.

## 15. Applied exercises and suggested solutions

### Exercise 1. Distinguishing size and capacity

Given a dynamic array with `size = 3`, `capacity = 8`, containing `[A, B, C]` in order. After two calls `append(D)` and `append(E)`, determine size, capacity, and the number of old elements moved due to reallocation.

**Answer:** `size = 5`, `capacity = 8`; room remained for both calls so no reallocation was needed and no old elements were moved. Slots at indices 5, 6, 7 remain reserved capacity, not logical elements.

### Exercise 2. Tracking expansions

Initially `size = 0`, `capacity = 0`. The first append allocates capacity 1; each subsequent full state doubles. After **10 appends**, what is capacity? Which append numbers trigger expansion?

**Answer:** expansions occur at the **1st, 2nd, 3rd, 5th, 9th** appends; capacities are **1, 2, 4, 8, 16** respectively. After the 10th call: `size = 10`, `capacity = 16`.

### Exercise 3. Counting copy operations

Under the doubling policy of Exercise 2, calculate the total number of **old** elements copied if allocating a new region each time it is full, after ten appends.

**Answer:** `0 + 1 + 2 + 4 + 8 = 15` old elements. Together with ten writes of new elements, there are **25** element writes/transfers in this counting model. It is not 2.5 writes on every single append; that is the average over the **sequence**.

### Exercise 4. Comparing two growth policies

One implementation increases capacity by 1 whenever full. Another doubles capacity. As the element count grows to n, which policy has lower total element-transfer cost in order of growth?

**Hint:** adding 1 leads to old elements moved being `0 + 1 + ... + (n−1) = Θ(n²)`. Doubling creates a geometric sum `1 + 2 + 4 + ... = O(n)`. Thus doubling gives O(1) amortized under the stated conditions.

### Exercise 5. Choosing the right C++ tool for the goal

Given:

~~~cpp
std::vector<int> v;
v.reserve(100);
~~~

Can `v[50]` be read afterward? If you want to create exactly 100 `int` elements initialized to 0, what should you do?

**Answer:** `v[50]` cannot be read yet because size is still 0. You can use `v.resize(100, 0)`, or add 100 elements via `push_back`; the first directly creates the elements, whereas `reserve` only reserves capacity.

### Exercise 6. Holding a reference across append

A program keeps `int* p = &v[0]` pointing to the first element of `std::vector<int> v`. Then it calls `v.push_back(x)`. Can `*p` be used immediately?

**Answer:** check whether `push_back` caused a reallocation. If **yes**, pointers/references/iterators to old elements become invalid; `*p` must not be used. If **no** reallocation occurred, pointers to existing elements stay valid. If needing to ensure multiple appends do not reallocate, call `reserve` once with sufficient capacity before taking pointers, and obey the capacity limit.

### Exercise 7. Appending or queue?

A system receives events at the end of a list, then continuously processes and removes the first event. If using Python `list.append` to receive and `list.pop(0)` to take, which operation can become a bottleneck for large n?

**Answer:** `append` is usually O(1) amortized, whereas `pop(0)` is usually O(n) due to shifting remaining elements. If FIFO operations dominate, `collections.deque` typically provides O(1) `append` and `popleft` more suitably.

### Exercise 8. Considering latency bounds

An application needs to keep processing time for **each** event within a hard bound. Is "dynamic array append is O(1) amortized" enough to conclude every append will meet the bound?

**Answer:** no. A call that triggers reallocation can still be O(n), so one must evaluate the maximum n, transfer cost, peak memory, allocation time, and solutions like pre-reserving or another representation if per-event latency bounds are required.

## 16. Summary

A dynamic array maintains **size** and **capacity** separately:

- When `size < capacity`, append writes to `data[size]` and increments size: **O(1)**.
- When `size == capacity`, the structure must expand its storage region; it may have to copy/move n old elements: **O(n) in the worst case**.
- If capacity grows by a **fixed ratio greater than 1** when full, n appends from an empty array take **O(n)** total time, i.e., **O(1) amortized** per call.
- Reserved capacity reduces expansions at the cost of memory; reallocation can invalidate pointers/references to old elements.
- `reserve` prepares capacity, `resize` changes logical element count, and inserting/deleting in the middle of the array may require shifting data.

Choose a dynamic array when a problem mainly **appends at the end, traverses sequentially, and accesses by index**. To design properly, always evaluate the invariant `0 ≤ size ≤ capacity`, primary operation types, capacity growth policy, reallocation risks, and time/memory costs across the entire sequence of operations.
