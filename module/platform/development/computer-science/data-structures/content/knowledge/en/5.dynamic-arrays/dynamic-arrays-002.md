# Representing a Dynamic Array with Buffer, Size, and Capacity

A **dynamic array** stores elements by index in a contiguous memory region, just like a regular array, but can **grow its capacity** when more elements need to be added. To do so, the structure typically manages three components: a **buffer**, a **size**, and a **capacity**. Understanding these three components properly is the key to explaining why indexed access is fast, appending at the end is usually fast yet occasionally expensive, and inserting in the middle still requires shifting elements.

This lesson belongs to the **Dynamic Arrays** chapter in the data structures module. The principles regarding invariants, operations, and time/memory costs of dynamic arrays also help you understand the implementation of stacks, circular queues, heaps, or element tables in other data structures. A dynamic array does not replace hash tables, trees, or graphs: it is **one representation** with its own strengths, to be chosen according to the problem.

After this lesson, you will be able to:

1. Accurately distinguish the **number of existing elements** from the **number of allocated slots**.
2. Draw the buffer state before and after `append`, `remove`, `reserve`, or expansion.
3. State the invariant `0 ≤ size ≤ capacity` and the rules for keeping the state valid.
4. Explain the `O(1)` amortized cost of appending at the end under an exponential capacity-growth policy.
5. Implement a simple dynamic array model, handle allocation failures, and know when references into the buffer become invalid.

## 1. The three components of a dynamic array

A typical representation looks like:

```text
DynamicArray<T>
├── buffer:   memory region holding element slots of type T
├── size:     number of logical elements currently existing
└── capacity: number of element slots allocated in buffer
```

Suppose a dynamic array stores the integers `[12, 25, 8]`, with `size = 3` and `capacity = 5`:

```text
                    Allocated slots in buffer
                 ┌──────┬──────┬──────┬──────┬──────┐
Index:           │  0   │  1   │  2   │  3   │  4   │
                 ├──────┼──────┼──────┼──────┼──────┤
buffer:          │  12  │  25  │  8   │  --  │  --  │
                 └──────┴──────┴──────┴──────┴──────┘
                   ▲                  ▲             ▲
                   └── size = 3 ──────┘             │
                   └────── capacity = 5 ────────────┘

Slots [0, 3) : valid elements of the dynamic array
Slots [3, 5) : spare capacity region
```

The `--` marks indicate **spare positions**, not that they contain `0` or a valid value. With a raw-allocated buffer in C, uninitialized slots may hold indeterminate data; with arrays storing objects, spare positions may not yet have constructed objects.

| Component | Meaning | Above example |
| --- | --- | --- |
| **`buffer`** | Storage region for element slots, typically contiguous addresses | Five contiguous slots |
| **`size`** | Number of elements the application is allowed to access, indexed `0` to `size - 1` | `3` |
| **`capacity`** | Maximum number of slots usable **without reallocating the buffer** | `5` |
| **`capacity - size`** | Number of remaining free slots for adding elements | `2` |

If each slot has size `w` bytes and the buffer directly stores fixed-size value types, the **capacity dedicated to slots** is `capacity × w` bytes, while the portion corresponding to logical elements is `size × w` bytes. Actual total memory may also include metadata, padding, allocator info, and objects residing outside the buffer.

### How does a dynamic array differ from a fixed-length array?

A fixed array allocated with exactly `n` slots usually does not grow its size automatically when adding elements. A dynamic array additionally stores `size` and `capacity` to decide **when it can append in place** and **when it must create a larger container**. Even though the logical size can change, the buffer at any given moment is still a contiguous block with finite capacity.

**Do not equate `size` with `capacity`:**

- `size = 3`, `capacity = 5`: three elements exist, two spare slots remain.
- `size = 5`, `capacity = 5`: buffer is full; adding the next element requires increasing capacity.
- `size = 0`, `capacity = 5`: logically empty array, though it may retain a pre-allocated buffer for reuse.
- `size = 0`, `capacity = 0`: common empty initial state; the buffer may not be allocated yet.

## 2. Invariants of buffer, size, and capacity

An **invariant** is a condition that must hold true before and after every successful public operation. For a dynamic array, the main conditions include:

\[
\boxed{0 \le \text{size} \le \text{capacity}}
\]

1. **Valid range:** only indices `0 ≤ i < size` represent logical elements that can be read, modified, or deleted.
2. **Sufficient buffer room:** if `capacity > 0`, the element storage region must hold at least `capacity` slots per the implementation; if `capacity = 0`, `size` must equal `0`.
3. **Existing elements are initialized:** the prefix `buffer[0..size-1]` holds valid elements; the remainder does not yet belong to the logical array.
4. **Element order is preserved:** appending at the end does not alter the order of existing elements; insertion/deletion must shift elements into their proper positions.
5. **Metadata stays synchronized with buffer:** do not increase `capacity` when allocation fails; do not increase `size` before ensuring the new slot is usable.

For instance, the state `size = 7`, `capacity = 5` is **invalid**: it claims seven logical elements exist in a buffer holding only five slots. A state with `size = 3`, `capacity = 5` where `buffer` does not point to usable memory is also invalid.

Another subtler bug: after deleting a middle element, code decrements `size` without **shifting trailing elements**. The count invariant still holds, yet the logical data and expected order are wrong. Thus, invariants govern both **metadata** and **element contents and ordering**.

## 3. Appending when capacity still remains

Suppose we currently have `size = 3`, `capacity = 5`, and the new element is `40`. Since `size < capacity`, slot `buffer[3]` is free:

```text
Before append(40):
size=3, capacity=5
┌────┬────┬────┬────┬────┐
│ 12 │ 25 │  8 │ -- │ -- │
└────┴────┴────┴────┴────┘

Write buffer[size] = 40, then increment size:
size=4, capacity=5
┌────┬────┬────┬────┬────┐
│ 12 │ 25 │  8 │ 40 │ -- │
└────┴────┴────┴────┴────┘
```

Algorithm model:

```text
append(x):
    if size == capacity:
        grow_buffer()
    buffer[size] = x
    size = size + 1
```

In the **non-expanding** case, the number of operations does not depend on the number of existing elements: check capacity, write one slot, and increment the counter. Therefore, the time is typically **`O(1)`** in the number of elements, assuming copying/moving one element takes constant time. For complex object elements, object construction or copy cost must also be counted.

**Precondition:** the element has a valid type and the buffer is in a consistent state. **Postcondition:** `size` increases by one, the new element is at the old `size` index, old elements keep their order, and `capacity` remains unchanged if not full.

## 4. What happens when the buffer is full?

When `size == capacity`, there is no free slot to write the new element. A common implementation approach is to **allocate a larger buffer, transfer existing elements to the new buffer, and then update metadata**.

For example, a full buffer with four elements is doubled to eight slots:

```text
Initial: size=4, capacity=4
old buffer: [ 12 ][ 25 ][  8 ][ 40 ]

1. Allocate new region capacity=8
new buffer: [ -- ][ -- ][ -- ][ -- ][ -- ][ -- ][ -- ][ -- ]

2. Copy/move 4 elements
new buffer: [ 12 ][ 25 ][  8 ][ 40 ][ -- ][ -- ][ -- ][ -- ]

3. Add 55 at slot 4; size increases to 5
new buffer: [ 12 ][ 25 ][  8 ][ 40 ][ 55 ][ -- ][ -- ][ -- ]

End: size=5, capacity=8
```

During expansion, the following steps may occur:

1. Compute the new capacity according to the **growth policy** (e.g., doubling or multiplying by about `1.5`).
2. Check whether `new_capacity × sizeof(T)` overflows integer bounds, and handle out-of-memory conditions.
3. Allocate a new buffer of sufficient capacity.
4. Copy or move the `size` existing elements in their original order.
5. Once the preparation steps succeed, replace the old buffer with the new buffer, update `capacity`, then insert the new element and increment `size`.

This is a conceptual model. In C, `realloc` may expand the current block in place or move to another region and copy the data; programs must not rely on the pointer remaining unchanged. In languages with objects requiring construction/destruction, the move, exception handling, and old-region deallocation steps must ensure no leaks and no lost objects.

### Growth sequence example

Suppose the array starts with `size=0`, `capacity=0`; the first append allocates `4` slots; subsequent expansions double the capacity.

| Operation | `size` after operation | `capacity` after operation | Must move old elements? |
| --- | ---: | ---: | --- |
| Initialize | `0` | `0` | No |
| `append(10)` | `1` | `4` | No old elements |
| `append(20)` | `2` | `4` | No |
| `append(30)` | `3` | `4` | No |
| `append(40)` | `4` | `4` | No |
| `append(50)` | `5` | `8` | Yes: four elements |
| `append(60)` | `6` | `8` | No |
| `pop_back()` | `5` | `8` | Usually does not shrink immediately |
| `reserve(12)` | `5` | `16` | May have to move five elements |

In the `reserve(12)` row, the **doubling policy** steps `8 → 16`, so it may allocate 16 slots even though at least 12 were requested. This is an **example of one policy**, not a rule of every library.

## 5. Why is `append` amortized `O(1)`?

A single append at the end right when the buffer is full may have to move all `n` old elements, so the **worst-case time of a single `append` is `O(n)`**. However, when capacity grows by a fixed ratio greater than `1` (e.g., doubling), expansions become increasingly sparse.

Suppose initial capacity is `1` and doubles thereafter:

```text
Capacity levels: 1 → 2 → 4 → 8 → 16 → ...

Elements moved on each growth:
                       1 + 2 + 4 + 8 + ...
```

After performing `n` appends, the total number of elements that had to be moved during **capacity expansions** is less than `2n` under this doubling rule. Adding the `n` writes of new elements, the total work is **`O(n)`** for the entire sequence of `n` appends.

\[
T(n)=\underbrace{n}_{\text{writing new elements}}
    +\underbrace{(1+2+4+\dots)}_{\text{copying on expansion}}
    =O(n)
\]

Dividing the total cost by `n` appends gives **`O(1)` amortized** per `append`. Amortization is a guarantee over **a sequence of operations**, not a probabilistic prediction about the time of a random individual call.

| Append operation | Cost in `n` (fixed-size elements) | Explanation |
| --- | --- | --- |
| `append` when free slots remain | `O(1)` | Writes to `buffer[size]`. |
| `append` triggering capacity growth | `O(n)` | May have to copy/move `n` elements. |
| Each `append` in a sequence of appends, proportional growth | `O(1)` **amortized** | Element-transfer cost is spread across many appends. |

### Why is growing by only one slot inefficient?

If each time the array fills we allocate only **one more slot**, the second append must move one element, the third moves two elements, ... With `n` elements, the number of moved elements can reach:

\[
1+2+\cdots +(n-1)=\frac{n(n-1)}{2}=\Theta(n^2)
\]

Thus, `n` appends can take `Θ(n²)` work, averaging `Θ(n)` amortized per call, under a model that must copy when growing capacity. That is why dynamic arrays typically grow capacity **proportionally**, though specific policies vary across implementations.

## 6. Trading spare capacity for performance

Doubling expansion reduces the number of allocations and copies, but can reserve many unused slots. With an array that just grew from 8 to 16 slots to hold the 9th element, we have `size=9`, `capacity=16`; **7 slots** are spare.

Common trade-offs:

| Policy | Common benefit | Cost / risk |
| --- | --- | --- |
| Doubling | Few allocations and element transfers; easy to prove `O(1)` amortized | Sometimes retains more spare slots than needed. |
| Smaller ratio growth (e.g., `1.5×`) | May reduce spare capacity at a given point | Usually expands more often and moves more total elements. |
| Adding a constant number of slots | Intuitive, little spare space per growth | Can make total cost of adding `n` elements `Θ(n²)`. |
| Allocating exact new size each time | Keeps no spare slots after expansion | Many allocations and copies if continuously appending. |

With a fixed growth factor `g > 1`, a standard geometric strategy still yields `O(n)` total cost for adding `n` elements when per-element transfer cost is constant. Hidden constant factors in time and spare capacity depend on `g`, the allocator, and the element type.

### Using `reserve` when scale is known beforehand

If it is known that around `100,000` elements will be added, the program can **pre-reserve capacity** large enough to avoid multiple expansions. The meaning of `reserve(k)` is *ensure capacity at least `k`*, **not** immediately giving the array `k` logical elements.

```text
Initial: size=0, capacity=0
reserve(100)  → size=0, capacity>=100
append(7)     → size=1, capacity>=100
```

In many APIs, `resize(k)` instead means **changing the logical element count to `k`**: growing by initializing new elements or shrinking by destroying/discarding trailing elements. Therefore, **`reserve` and `resize` are two different operations**; check the specific language/library contract.

## 7. Deleting, inserting, and shrinking capacity

### Removing the last element

With array `[10, 20, 30, 40, 50]`, `size=5`, `capacity=8`, `pop_back()` can return `50` and decrement `size` to `4`. No shifting of remaining elements is needed, so the operation typically takes `O(1)` when **not shrinking the buffer**.

```text
Before: size=5, capacity=8
[ 10 ][ 20 ][ 30 ][ 40 ][ 50 ][ -- ][ -- ][ -- ]

After pop_back(): size=4, capacity=8
[ 10 ][ 20 ][ 30 ][ 40 ][ -- ][ -- ][ -- ][ -- ]
```

In an array holding objects, removing an element must follow proper destruction/reference-clearing rules. If only `size` is decremented while keeping a strong reference to the object in the last slot, a garbage-collected implementation may accidentally keep that object alive longer than necessary.

### Inserting/deleting at an arbitrary position

Inserting `99` at index `2` of `[10, 20, 30, 40]` must make room by shifting the tail right:

```text
Before:              [10][20][30][40][--]
Shift right-to-left: [10][20][30][30][40]
Write new element:   [10][20][99][30][40]
```

Shifting must proceed **from right to left** so as not to overwrite unmoved data. With `size = n` and inserting at index `i`, `n-i` elements must be shifted; the worst-case cost is `O(n)` even when `capacity > size`. If the buffer is full, there is also expansion cost.

Deleting at index `i` typically must shift `n-i-1` elements from right to left (into lower indices), then decrement `size` by one. Deleting at the end needs no shifting; deleting at the front in a standard dynamic array may need to shift nearly `n` elements.

### Should the buffer be shrunk after every deletion?

One should not shrink to exactly `size` by default after **every** deletion: if a user repeatedly appends and deletes near a boundary, the program may reallocate and transfer data repeatedly (*thrashing*).

A possible policy is:

- Keep `capacity` unchanged after normal deletions.
- Only consider shrinking when `size` falls to a small fraction of `capacity`, e.g., `size ≤ capacity/4`, then halve the capacity.
- Ensure the new capacity remains `≥ size` and handle allocation/move failures safely.

The `1/4` threshold and `1/2` ratio are **illustrative examples** to avoid oscillating expansions and contractions too frequently. There is no requirement that every library shrink automatically. Choosing a policy depends on spare memory, allocation cost, and access patterns.

## 8. Minimal C implementation: `buffer`, `size`, `capacity`

The example below represents a dynamic array of `int` using memory managed by `malloc`/`realloc`. Policy: the first expansion allocates 4 slots, then doubles until enough space is available. `reserve` and `push_back` return `false` if allocation fails; the old state is preserved if `realloc` fails.

```c
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int *buffer;
    size_t size;
    size_t capacity;
} IntVector;

static void vector_init(IntVector *v) {
    v->buffer = NULL;
    v->size = 0;
    v->capacity = 0;
}

/* Increase capacity to at least minimum; does not change size. */
static bool vector_reserve(IntVector *v, size_t minimum) {
    if (minimum <= v->capacity) {
        return true;
    }

    const size_t max_elements = SIZE_MAX / sizeof *v->buffer;
    if (minimum > max_elements) {
        return false; /* Prevent byte-multiplication overflow. */
    }

    size_t next = v->capacity ? v->capacity : 4;
    if (next > max_elements) {
        next = max_elements;
    }

    while (next < minimum) {
        /* Keep next * 2 from exceeding limit. */
        if (next > max_elements / 2) {
            next = max_elements;
        } else {
            next *= 2;
        }
    }

    int *new_buffer = realloc(v->buffer,
                              next * sizeof *v->buffer);
    if (new_buffer == NULL) {
        return false;
    }

    v->buffer = new_buffer;
    v->capacity = next;
    return true;
}

static bool vector_push_back(IntVector *v, int value) {
    const size_t max_elements = SIZE_MAX / sizeof *v->buffer;
    if (v->size == max_elements) {
        return false;
    }

    if (v->size == v->capacity &&
        !vector_reserve(v, v->size + 1)) {
        return false;
    }

    v->buffer[v->size] = value;
    v->size += 1;
    return true;
}

/* false when empty; out must point to a valid int. */
static bool vector_pop_back(IntVector *v, int *out) {
    if (v->size == 0) {
        return false;
    }

    v->size -= 1;
    *out = v->buffer[v->size];
    return true;
}

static void vector_destroy(IntVector *v) {
    free(v->buffer);
    v->buffer = NULL;
    v->size = 0;
    v->capacity = 0;
}

int main(void) {
    IntVector v;
    vector_init(&v);

    for (int x = 10; x <= 50; x += 10) {
        if (!vector_push_back(&v, x)) {
            fputs("Khong du bo nho de them phan tu\n", stderr);
            vector_destroy(&v);
            return EXIT_FAILURE;
        }
        printf("Them %d: size=%zu, capacity=%zu\n",
               x, v.size, v.capacity);
    }

    int removed;
    if (vector_pop_back(&v, &removed)) {
        printf("Lay %d: size=%zu, capacity=%zu\n",
               removed, v.size, v.capacity);
    }

    vector_destroy(&v);
    return EXIT_SUCCESS;
}
```

Expected output under the implemented policy:

```text
Them 10: size=1, capacity=4
Them 20: size=2, capacity=4
Them 30: size=3, capacity=4
Them 40: size=4, capacity=4
Them 50: size=5, capacity=8
Lay 50: size=4, capacity=8
```

### Important points in the code

- Initialize with `buffer = NULL`, `size = capacity = 0`; `realloc(NULL, n)` can be used as an initial allocation for `n > 0`.
- Check `minimum > SIZE_MAX / sizeof *buffer` **before multiplying** to avoid requesting an overflowed allocation size.
- Call `realloc` via a temporary `new_buffer`: on failure, the old `buffer` stays valid and its reference is not lost.
- Only replace `buffer` and `capacity` when expansion succeeds; only increment `size` after a valid write slot exists.
- Removing at the end in the example decrements `size` without reducing `capacity`, so the last slot is no longer a logical element even though old bytes may remain.
- `vector_destroy` frees the memory region and resets the struct to an empty state to avoid dangling pointers.

This snippet is a **single-threaded educational model** for `int`. It does not implement bounds-checked access, middle insertion/deletion, shrinking capacity, thread synchronization, or complex object construction/destruction. When building a real library, the corresponding operations and error policies must be specified.

## 9. Element addresses and buffer lifetime

In C, if `buffer` is `int *` and `0 ≤ i < size`, the expression `buffer + i` points to the element at index `i`. At the byte level, for an element of size `w = sizeof(int)`, the corresponding address is `i × w` bytes from the start address.

**`O(1)` indexed access** works because there is no need to traverse preceding elements. Dynamic arrays inherit data locality advantages when sequentially scanning a contiguous element region; the CPU can leverage prefetched cache lines. However, the specific address of the buffer is **not guaranteed to stay stable across expansions**.

```text
Before capacity growth:
buffer ──→ [10][20][30][40]
           ▲
           p = &buffer[1]

After allocating a new region elsewhere:
buffer ───────────→ [10][20][30][40][--][--][--][--]

Old address p can no longer be used to access element 20.
To get element 1, &buffer[1] must be recomputed from the current buffer.
```

In C, when `realloc` succeeds, pointers into the old region must not continue to be used, **even if the printed address appears unchanged**; previously held pointers/references to elements must be handled according to the structure's contract. Conversely, if `realloc` fails, the old region remains intact and the function in the example keeps `buffer` and `capacity` unchanged.

In high-level libraries, adding elements can also invalidate iterators, pointers, or references per specific rules. For example, C++ `std::vector` can invalidate all iterators/references upon reallocation; read the API rules rather than inferring from Big-O.

## 10. Comparing operation costs

Let `n = size`, assuming each element has constant copy/move cost and a proportional capacity-growth policy is used. The table below reflects a **typical dynamic array**, excluding the time of domain-specific tasks such as processing very long strings or performing I/O.

| Operation | Typical time / bound to remember | Explanation |
| --- | --- | --- |
| Read/write valid element `a[i]` | `O(1)` | Direct address calculation from index. |
| Get `size`, `capacity` | `O(1)` | Reads stored metadata. |
| Append at end when not full | `O(1)` | One write and incrementing `size`. |
| Append at end when expansion needed | `O(n)` worst case | Moves up to `n` old elements. |
| Append at end over a sequence of operations | `O(1)` amortized | Geometric capacity growth. |
| Remove at end, no shrinking | `O(1)` | Decrement `size`, handle last element. |
| Insert at position `i` | `O(n-i)` element shifts, plus possible expansion cost | Preserves tail ordering. |
| Remove at position `i` | `O(n-i-1)` element shifts | Fills the gap. |
| Search by value in unsorted array | `O(n)` worst case | May need to inspect all `n` elements. |
| Traverse all elements | `Θ(n)` | Each element is processed once. |
| `reserve(k)` when capacity growth needed | `O(n)` to move old elements | Allocation can fail; does not increase `size`. |

### How much memory is used?

With elements of size `w` bytes, the **buffer portion** has capacity `capacity × w` bytes; the three metadata variables typically take `O(1)` machine words. Total container memory in slots is `O(capacity)`; under proportional growth after an append-only sequence, `capacity = O(n)` for `n > 0`, so total buffer memory is `O(n)`.

**Distinguish** total structure memory from **auxiliary memory during expansion**: if a new region must be allocated before discarding the old one, temporary peak memory usage can hold both buffers, i.e., an extra `O(n)` element-bytes during the copy phase. An in-place `realloc` expansion might not need such a large separate copy region, yet allocator behavior cannot be guaranteed.

## 11. Comparison with other structures and common libraries

| Option | When usually suitable | Trade-offs compared to dynamic array |
| --- | --- | --- |
| **Fixed array** | Size is known and unchanging | Needs no growth mechanism; inflexible if element count grows. |
| **Dynamic array** | Needs indexed access, sequential scan, append/pop at end | May reallocate and keep spare capacity; middle insert/delete costs shifting. |
| **Linked list** | Frequent insert/delete when already holding node reference and links | No `O(1)` indexed access; extra pointers and less locality when nodes are scattered. |
| **Circular-array queue** | FIFO append at back / pop at front | Uses head/tail indices and wrap-around; avoids bulk shifting on front pop. |
| **Heap stored in dynamic array** | Needs extracting highest/lowest priority element | Borrows flexible buffer but must also maintain heap invariant after updates. |

Several popular libraries embody this idea:

- **C++ `std::vector<T>`:** has `size()` and `capacity()`; `reserve()` requests minimum capacity growth without changing element count. With elements stored directly, existing elements lie contiguously.
- **Java `ArrayList<E>`:** has a logical size and typically uses a reference array internally. Internal capacity and growth rules are implementation details, not to be assumed as a fixed API contract.
- **Python `list`:** in the common CPython implementation, lists are overallocated for efficient appending; the slot array holds **object references**, which does not mean all Python objects lie contiguously.

Do not write code depending on formulas like "every `append` doubles capacity exactly": growth rates and capacity observability depend on the library and version. The terms *size* and *capacity* explain the mechanism, while concrete behavior must rely on the contract of the API in use.

## 12. Checklist for choosing and verifying a dynamic array

Before choosing or implementing one, answer in order:

1. **What is the dominant operation?** Are indexed reads and appending at the end more frequent than front/middle insertions/deletions?
2. **What does the buffer store?** Fixed-size values, object references, or objects requiring constructors/destructors when moved?
3. **What is the index range?** Are `0 ≤ i < size` bounds checked and empty arrays handled before `pop`/`get`?
4. **Which capacity policy fits?** What growth ratio, whether `reserve` is needed, and when to consider shrinking?
5. **How are error cases handled?** Out of memory, `size_t` overflow, exceptions during object moves, or partial failures.
6. **Do references need to stay stable?** If external code keeps element addresses, reallocation can break that assumption.
7. **Has it been measured on realistic workloads?** Check expansion counts, spare memory, access/insert/delete times, and cache effects.

### Self-check exercises

**Exercise 1 — Reading state.** An array has `size = 6`, `capacity = 10`. How many valid elements and how many spare slots are there? May `buffer[7]` be read as an array element?

*Answer:* Six valid elements at indices `0..5`; four spare slots. `buffer[7]` lies in the allocated region but is **not a valid logical element**.

**Exercise 2 — Tracing capacity growth.** Start at `size=0`, `capacity=0`. The first append allocates 2 slots; each time it fills afterward, it doubles. After appending `A, B, C, D, E` in turn, what are `size` and `capacity`?

*Answer:* After two appends: `size=2`, `capacity=2`. Appending `C` expands to 4; appending `E` expands to 8. Ends with `size=5`, `capacity=8`.

**Exercise 3 — Amortization.** Why can one append take `O(n)` yet `n` appends still take `O(n)` total when capacity doubles? What changes if it only grows by 1 slot each time?

*Hint:* Elements transferred across expansions form a geometric series `1+2+4+...`; growing by one slot forms `1+2+...+(n-1)`.

**Exercise 4 — Reserve or resize?** After `reserve(50)` on an empty array, can element index `49` be accessed? Why?

*Answer:* No. `reserve` only increases capacity; `size` is still `0`, so no logical elements exist to access.

**Exercise 5 — Fixing an expansion bug.** In C, what risk does `buffer = realloc(buffer, new_bytes); if (!buffer) return false;` pose when allocation fails?

*Answer:* The old pointer is overwritten with `NULL`, losing the ability to access/free the old memory block. Store the result in a temporary pointer, check for success, and only then reassign `buffer`.

**Exercise 6 — Middle insertion.** Array `[3, 5, 7, 9]` has `size=4`, `capacity=6`. Inserting `6` at index `2` requires shifting how many elements, and why must shifting go from right to left?

*Answer:* Two elements (`7` and `9`) must be shifted. Shifting right-to-left prevents overwriting `7` before moving it.

---

**Remember:** A dynamic array is **a contiguous buffer** managed by `size` (number of current elements) and `capacity` (number of allocated slots). Always keep `0 ≤ size ≤ capacity`; only access indices less than `size`. Spare capacity makes `append` usually `O(1)`; proportional capacity growth makes `append` achieve `O(1)` **amortized**, in exchange for spare memory and the risk of address changes on reallocation. Understanding these invariants and trade-offs helps select the right structure for real operations.
