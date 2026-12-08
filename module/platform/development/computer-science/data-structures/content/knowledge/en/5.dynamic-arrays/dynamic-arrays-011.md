# Clearing Unused Slots to Avoid Unintended Object Retention

In a **dynamic array**, the number of elements in use is usually smaller than the number of allocated slots. Thanks to the spare region, appending at the end can be fast without reallocating on every addition. However, if a program only decrements **size** when removing an element without **clearing the reference in the slot that just became unused**, the logically deleted object can still be retained in memory by the array.

This is an easily missed bug: reading valid positions still returns correct results, ordering invariants still hold, yet the application consumes steadily more memory. To understand and prevent this bug, one must distinguish **logical elements**, **physical storage slots**, **object references**, and **memory reclamation eligibility**.

This lesson belongs to the **Dynamic Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The content progresses from **size/capacity** invariants, fixing **pop/remove/clear**, to memory ownership models, amortized costs, and how to test actual behavior. These principles also apply when using arrays as backing storage for **stacks, queues, heaps**, or when handling references in **hash tables, linked lists, trees, and graphs**.

## 1. Size and capacity: one array, two ranges

A dynamic array typically consists of:

- **buffer / slots**: the allocated storage region.
- **size / length**: number of elements **logically existing**.
- **capacity**: number of buffer slots holdable before needing to expand.

Suppose **capacity = 6**, **size = 3**:

~~~text
index        0         1         2         3         4         5
          ┌─────────┬─────────┬─────────┬─────────┬─────────┬─────────┐
buffer    │  A      │  B      │  C      │  empty  │  empty  │  empty  │
          └─────────┴─────────┴─────────┴─────────┴─────────┴─────────┘
          ◄──── 3 logical elements ─►◄──── 3 spare slots ──────────────►

size = 3, capacity = 6
~~~

The **basic invariant** is **0 ≤ size ≤ capacity**. For a regular dynamic array storing elements contiguously from the start of the buffer, valid indices for the user are **[0, size)**. Slots **[size, capacity)** lie outside the logical element range. The program must not return them as existing elements, even though those slots still hold physical contents.

For an array holding **object references**, an invariant should be added:

> **Unused slots must not retain references to objects removed from the structure.**

One way to enforce this is setting all slots **[size, capacity)** to **null/None** or an internal empty state. When the structure allows storing **None** as valid data, **size**—not checking whether a slot equals None—determines which elements are in use.

## 2. Object retention bug: decrementing size yet forgetting to clear reference

Suppose an array holds three large objects A, B, C; then **pop** is called to remove C. An implementation missing the cleanup step can behave like this:

~~~text
Before pop:
size = 3
buffer: [ A ][ B ][ C ][   ][   ]
                      ▲
                 last element

After buggy pop:
size = 2
buffer: [ A ][ B ][ C ][   ][   ]
                  └────── this slot is no longer part of logical array
                         yet still holds reference to C

After correct pop:
size = 2
buffer: [ A ][ B ][null][   ][   ]
~~~

Buggy pseudocode:

~~~python
def pop_buggy(self):
    if self._size == 0:
        raise IndexError("pop from empty array")
    value = self._buffer[self._size - 1]
    self._size -= 1
    return value  # Forgot to clear self._buffer[self._size].
~~~

The array **no longer exposes C** through indices 0 and 1, yet the buffer still has a reference path to C. If the caller discards the return value and no other variable points to C, **C can still stay alive solely because of this leftover slot**.

The key point is distinguishing:

1. **Logical removal**: removing C from the set of elements published by the structure.
2. **Clearing the reference**: removing the link from buffer to C so the structure no longer holds C.
3. **Memory reclamation**: the memory manager freeing the object once no reason to keep it remains.

The first two steps belong to the structure's design responsibility. The third depends on the language, ownership mechanism, garbage collector, and other references.

## 3. Why does a slot beyond size keep an object alive?

In languages with automatic memory management, garbage collectors or reference counters follow **reference paths**, rather than inferring that "the application only allows reading slots before size".

~~~text
                 DynamicArray object
                         │
                         ▼
                 backing buffer/list
                    │    │    │
                    ▼    ▼    ▼
                    A    B    C
                              ▲
                     slot 2 no longer used

size = 2, yet buffer[2] still points to C.
~~~

As long as the dynamic array remains alive, the buffer also remains alive; C **is still reachable via the internal reference** and thus ineligible for reclamation just because size decreased. This bug is commonly called **unintended object retention**, sometimes regarded as a form of **logical memory leak**.

It differs from manual memory allocation where one forgets to free completely: here a "valid" reference still exists at the memory-management level, yet the reference **is no longer needed by application semantics**.

### Do not promise that setting null frees RAM immediately

Setting **buffer[index] = null** only **removes one reference**. The object may still be held by:

- A variable or return value on the caller's side.
- Another container, cache, callback, timer, or live object.
- Other active elements also pointing to that same object.
- A view, iterator, or auxiliary structure still holding the buffer/object.

Even when an object becomes eligible for reclamation, **reclamation timing is not guaranteed** in many runtimes. Allocators may also retain freed memory for reuse rather than returning it immediately to the OS. Thus, **proper reference clearing** is an important condition to avoid retention, yet **not a promise that process memory drops instantaneously**.

## 4. Invariants on element live range

For a dynamic array storing references, a clear specification can be:

| Range | Meaning | Proposed invariant |
| --- | --- | --- |
| **0 ≤ i < size** | Slots holding active elements | Readable/writable via array API; values depend on data domain, including None if allowed. |
| **size ≤ i < capacity** | Spare slots with no logical element | Hold no reference to old data; in examples set to None. |
| **size = 0** | Logically empty array | No references retained by the array to previously deleted elements. |
| **size = capacity** | Full buffer | Next append may have to expand before writing. |

This is an **invariant of a specific dynamic array design**, not a requirement that every library or raw memory block contain zero bytes. For an array holding only value-type integers, clearing old contents does not help a garbage collector reclaim a "pointed-to object" when no reference exists. In C/C++, raw memory slots past an object's lifetime may still hold old bits without meaning a valid object remains there.

The real goal is **not maintaining ownership or strong references to objects no longer belonging to the structure**.

## 5. Correct pop implementation: retrieve value first, clear slot after

For a dynamic array with **size = n**, the last element sits at index **n - 1**. A correct **pop** implementation is:

~~~python
def pop(self):
    if self._size == 0:
        raise IndexError("pop from empty array")

    last_index = self._size - 1
    value = self._buffer[last_index]  # Keep to return to caller.
    self._buffer[last_index] = None    # Drop buffer's reference.
    self._size -= 1
    return value
~~~

Steps required by the contract:

1. Check **underflow** before accessing.
2. Retrieve the value from the valid last position.
3. Write **None** into the unused slot.
4. Decrement **size** and return the value.

Assuming O(1) array slot read/write, **end pop** is **O(1) time**, **O(1) auxiliary memory** when not shrinking capacity. Clearing the slot adds only **one O(1) assignment**.

**Why is the returned value still valid?** Because the local variable **value** holds a reference while returning the result, and if the caller receives the result, the caller can continue owning/referencing that object. The goal of clearing the slot is that **the array does not keep an unintended extra reference**, not to forcibly destroy an object the caller still needs.

## 6. Deleting in the middle: shift elements then clear old last slot

When deleting the element at **index**, an order-preserving dynamic array usually needs to shift trailing elements left. During that process, the **last slot of the old range** can still hold a reference to the moved element.

~~~text
Initially:  size = 4
            [A][B][C][D][  ][  ]

Delete B, shift left:
            [A][C][D][D][  ][  ]
                     └──────┘
                       D has two references in buffer

Decrement size to 3 without clearing:
            [A][C][D][D][  ][  ]
                      valid    leftover
                      element  reference

Completed:
            [A][C][D][null][  ][  ]
            size = 3
~~~

Sample code:

~~~python
def remove_at(self, index):
    if not (0 <= index < self._size):
        raise IndexError("index outside active elements")

    removed = self._buffer[index]
    for i in range(index, self._size - 1):
        self._buffer[i] = self._buffer[i + 1]

    self._size -= 1
    self._buffer[self._size] = None  # Old last slot has become spare.
    return removed
~~~

When decrementing size yet forgetting to clear, the **element deleted from the middle** is not necessarily the object held by the leftover slot: in this example, the leftover slot holds **D**, not **B**. Element D is still live in a valid slot so keeping an extra reference may not have immediate effects, yet it still **breaks the clean-spare-slot invariant**. Subsequent delete/clear calls can cause D to be retained when no logical element needs it anymore.

The complexity of **remove_at** is **O(n - index)** time when shifting many elements and **O(1)** auxiliary memory, excluding the returned value. Clearing the last slot does not change the complexity order.

If **order preservation is not required**, a variant replaces the element to delete with the last element and then clears the last slot:

~~~python
def remove_unordered(self, index):
    if not (0 <= index < self._size):
        raise IndexError("invalid index")

    removed = self._buffer[index]
    last = self._size - 1
    if index != last:
        self._buffer[index] = self._buffer[last]
    self._buffer[last] = None
    self._size -= 1
    return removed
~~~

This **unordered deletion** is O(1) in the indexed-access model, yet can alter another element's position. Use only if the specification permits; a suitable example is an order-independent set of elements.

## 7. Clear and multi-element deletion: clear the right live range

For a structure with **n** elements, writing **size = 0** suffices to make the API report an empty array, yet is **insufficient** to drop references in the **n previously used slots**.

~~~python
# Retention bug:
def clear_buggy(self):
    self._size = 0

# Right way when buffer holds references:
def clear(self):
    for i in range(self._size):
        self._buffer[i] = None
    self._size = 0
~~~

This kind of **clear** takes **O(n)** time to clean n slots, preserves **capacity**, and typically uses **O(1) auxiliary memory**. If choosing to replace the entire buffer with a new empty buffer, ownership of the old buffer can be released, though allocation cost, capacity policy, and whether views/references to the old buffer remain must be evaluated separately.

For removing the last **m** elements:

~~~python
def truncate(self, new_size):
    if not (0 <= new_size <= self._size):
        raise ValueError("invalid new_size")

    for i in range(new_size, self._size):
        self._buffer[i] = None
    self._size = new_size
~~~

This case cleans **[new_size, old_size)**, taking **O(old_size - new_size)** time. There is no need to clear the entire **capacity** on every pop or truncate if the invariant that all spare slots are already empty has been maintained.

Similarly, **deleting a middle range** of *k* elements usually requires shifting the tail left and then clearing the **last k slots**; one cannot simply change size.

## 8. Complete Python example: dynamic array managing its own buffer

Python **list** is already a high-level dynamic array type and handles references automatically on **pop**, **del**, and **clear**. The example below **does not replace Python list in applications**, but illustrates a custom implementation with an **overallocated buffer** that must maintain invariants itself.

~~~python
class DynamicArray:
    def __init__(self, initial_capacity=4):
        if initial_capacity < 1:
            raise ValueError("initial_capacity must be >= 1")
        self._buffer = [None] * initial_capacity
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def to_list(self):
        return self._buffer[:self._size]

    def append(self, value):
        if self._size == self.capacity:
            larger = [None] * (self.capacity * 2)
            for i in range(self._size):
                larger[i] = self._buffer[i]
            self._buffer = larger

        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty array")
        last = self._size - 1
        result = self._buffer[last]
        self._buffer[last] = None
        self._size -= 1
        return result

    def remove_at(self, index):
        if not (0 <= index < self._size):
            raise IndexError("index out of range")
        removed = self._buffer[index]
        for i in range(index, self._size - 1):
            self._buffer[i] = self._buffer[i + 1]
        self._size -= 1
        self._buffer[self._size] = None
        return removed

    def clear(self):
        for i in range(self._size):
            self._buffer[i] = None
        self._size = 0

    def assert_invariants(self):
        assert 0 <= self._size <= self.capacity
        assert all(
            item is None for item in self._buffer[self._size:]
        )


arr = DynamicArray(initial_capacity=2)
arr.append({"name": "A"})
arr.append(None)       # None is a valid logical element.
arr.append({"name": "C"})  # Grows capacity from 2 to 4.
assert len(arr) == 3 and arr.capacity == 4

last = arr.pop()
assert last == {"name": "C"}
arr.assert_invariants()
assert arr.to_list() == [{"name": "A"}, None]

first = arr.remove_at(0)
assert first == {"name": "A"}
assert arr.to_list() == [None]
arr.assert_invariants()

arr.clear()
assert len(arr) == 0 and arr.capacity == 4
arr.assert_invariants()
assert arr.to_list() == []
~~~

**assert_invariants** verifies that **slots beyond size hold no references** according to the sample class's policy. **None** is still allowed within **[0, size)**; checking only whether the buffer contains None would mistake a valid element for an empty slot.

**Lifetime observation note:** in the example, variables **last** and **first** still hold the returned objects after removal. The fact that **arr** no longer retains them does not stop the caller from continuing to use them. That is proper behavior, not array retention.

## 9. Java: clearing references in Object[]

For a generic dynamic array storing elements in **Object[]**, the same principle applies. A simple implementation snippet:

~~~java
import java.util.Arrays;
import java.util.NoSuchElementException;

public final class SimpleArray<T> {
    private Object[] elements = new Object[4];
    private int size = 0;

    public void add(T value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }
        elements[size++] = value;
    }

    @SuppressWarnings("unchecked")
    public T removeLast() {
        if (size == 0) {
            throw new NoSuchElementException("Array is empty");
        }
        int last = --size;
        T old = (T) elements[last];
        elements[last] = null; // Break internal reference.
        return old;
    }

    @SuppressWarnings("unchecked")
    public T removeAt(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(index);
        }
        T old = (T) elements[index];
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null; // Clear final duplicate after shifting.
        return old;
    }

    public void clear() {
        Arrays.fill(elements, 0, size, null);
        size = 0;
    }
}
~~~

The operations above do not require **T** values to be non-null. A null element in **[0, size)** is valid if the API permits; out-of-range slots are cleared so old objects are not retained.

In Java, **strong references** from **Object[]** can keep objects alive for the garbage collector. Assigning **null** removes that reference. This is why a dynamic array implementation must clear slots on removal and bulk-clear on **clear**. Standard libraries like **ArrayList** handle these details inside the API; users should call **remove/clear** per contract instead of manually mutating an internal buffer's size.

## 10. C++: ending element lifetimes differs from zeroing bytes

In C++, a **std::vector<T>** owns the **T** elements constructed within **size**. When calling **pop_back** or **clear**, the lifetimes of removed elements end; for types with destructors, the corresponding destructors are invoked. **Capacity** may still be retained for reuse without implying the deleted T objects still exist.

~~~cpp
#include <memory>
#include <vector>

struct Payload {
    int value;
};

int main() {
    std::vector<std::shared_ptr<Payload>> items;
    items.push_back(std::make_shared<Payload>(Payload{7}));
    items.push_back(std::make_shared<Payload>(Payload{8}));

    items.pop_back(); // Destroys the last shared_ptr in vector.
    items.clear();    // Destroys remaining shared_ptr in vector.

    // Vector may still have capacity, yet no logical elements remain.
}
~~~

If no other **shared_ptr** owns Payload, the reference count drops to 0 and the Payload object is destroyed. If another **shared_ptr** exists, the object stays alive per proper ownership semantics.

With **std::vector<T*>** storing raw pointers, **pop_back** only removes the **pointer value in the vector**, and does not automatically **delete** objects allocated with **new**. If wanting the vector to own dynamically allocated objects, consider **std::unique_ptr<T>** or an appropriate ownership model.

One must not arbitrarily use **memset** to "clear" an arbitrary C++ object. Object destruction must follow lifetimes and destructors; writing zero bytes into storage for non-trivial types can corrupt objects or lead to invalid behavior.

**Cross-language lesson:** in Java/Python, the goal is usually **dropping strong references**; in C++, the goal is **ending element ownership/lifetimes according to the type and API**. Do not apply a single byte-zeroing trick to every case.

## 11. Does clearing slots reduce capacity?

No. **Clearing references** and **shrinking storage** are two independent decisions:

~~~text
Initially:
size = 4, capacity = 8
[A][B][C][D][ ][ ][ ][ ]

Delete C, D and clear:
size = 2, capacity = 8
[A][B][ ][ ][ ][ ][ ][ ]
       └──── buffer still holds 8 slots

Shrink capacity:
size = 2, capacity = 4
[A][B][ ][ ]
~~~

Calling **clear** properly drops references to deleted objects, yet **a buffer holding many slots may still remain allocated**. This is an **O(capacity)** cost for the reference/value storage region, even though logical element count dropped to 0.

Conversely, reallocating a smaller buffer and copying only valid elements eliminates the new buffer retaining old excess slots, while reducing reserved space. Yet copying **size** elements takes **O(size)** time and may require temporary memory while swapping buffers.

### Why not shrink after every pop?

Suppose a dynamic array **doubles capacity when full**, then **halves it as soon as size ≤ capacity/2**. When size oscillates around a threshold:

~~~text
capacity = 8, size = 5
pop    -> size = 4 -> shrink capacity to 4, must copy 4 items
append -> size = 5 -> grow capacity to 8, must copy 4 items
pop    -> shrink to 4 again
append -> grow to 8 again
...
~~~

Two simple repeated operations can trigger continuous **O(n) copying**. Therefore many implementations choose a **shrink threshold lower than the growth threshold**, e.g., only considering halving when **size ≤ capacity/4**, and possibly keeping a **minimum capacity**. The gap between thresholds (*hysteresis*) prevents repeated grow/shrink oscillation; under appropriate multiplicative grow/shrink assumptions, append/pop can still achieve **O(1) amortized**.

Some libraries keep capacity on **clear**, or provide dedicated commands like **shrink_to_fit / trimToSize**. Specific behavior depends on the language and library. For instance, C++ **std::vector::shrink_to_fit** is a **non-binding shrink request**: one must not treat capacity reduction as guaranteed.

**Rule:** always clear unused references; **shrinking capacity** is a separate performance/memory policy decision to analyze on its own.

## 12. Impact of slot clearing on time and memory costs

Let **n** be size before the operation, **c** be capacity.

| Operation | Work needed on references | Typical time | Extra memory |
| --- | --- | --- | --- |
| **append** when room remains | Write to slot **size**; increment size | O(1) | O(1) |
| **append** when full | Allocate larger buffer, copy n valid elements, then write new | O(n) single call; O(1) amortized under reasonable growth policy | O(n) temporary for new buffer |
| **end pop** without shrinking buffer | Read last element, set that slot to empty state, decrement size | O(1) | O(1) |
| **remove_at(index)** preserving order | Shift tail, clear old last slot | O(n - index) | O(1) |
| **remove_unordered(index)** | Move last element to deleted position, clear last slot | O(1) | O(1) |
| **clear** keeping buffer | Clear n valid slots and set size = 0 | O(n) | O(1) |
| **truncate(new_size)** | Clear last n − new_size slots | O(n − new_size) | O(1) |
| **shrink/reallocate buffer** | Allocate smaller buffer and copy live elements | O(n) if n items remain | O(n) temporary when allocating new buffer |

Setting a **reference** to null costs O(1) in the standard RAM model; however, memory managers may incur internal overhead when updating references. In real benchmarks, distinguish **operation latency**, **allocation counts**, **live retained memory**, and **pre-allocated buffer size**.

Note: if a structure uses an array holding very large objects **by value**, per-element copy cost may not be constant in object size. The O(n) estimates in the table assume copying one element takes O(1) in the chosen model.

## 13. Stacks, circular queues, and heaps must also clear references

Many structures have **different APIs** yet **use dynamic arrays internally**. The rule of clearing unused slots still applies.

### Array-backed stack

A **Stack** follows *last-in, first-out* (LIFO). Popping from the top corresponds to popping from the end of the array:

~~~text
Before pop:  top -> [A][B][C][ ][ ]
After pop:          [A][B][ ][ ][ ]   (new top is B)
~~~

If the stack manages its own buffer, **C's slot must be cleared**. The single-element stack case is an especially important test: after pop, **size = 0** and **the old slot retains no reference**.

### Circular-array queue

In a FIFO queue using a circular array, the dequeued element sits at **head**, not necessarily at the physical end of the buffer:

~~~python
def dequeue(self):
    if self._size == 0:
        raise IndexError("empty queue")

    value = self._buffer[self._head]
    self._buffer[self._head] = None  # Clear the exact physical slot removed.
    self._head = (self._head + 1) % len(self._buffer)
    self._size -= 1
    return value
~~~

In a circular queue, active slots can wrap around into **two physical segments** past the end of the buffer; one cannot always clear **buffer[size:]** like a dynamic array stored contiguously from index 0. One must rely on **head, size, capacity, and modulo arithmetic** to locate live slots accurately. One must also distinguish an **empty queue** from a **full queue** per the implementation's invariants.

### Array-stored binary heap

A **Heap** typically stores *n* elements in **[0, n)**. When extracting the root element, the algorithm moves the last element to the root, decrements size, and **sifts down** to restore the heap invariant. After taking the last value, **the old last slot must be cleared** if it holds a reference. Total cost of extracting the extremum remains typically **O(log n)** for a binary heap; the O(1) slot clear does not alter that conclusion.

## 14. Distinguishing linked nodes, hash tables, and views

The principle "do not keep references when no longer needed" extends to other structures, yet **how to clear** differs:

| Structure | Case needing attention | Right way to think |
| --- | --- | --- |
| **Linked list** | Node deleted yet **head/tail/next/prev** or a secondary index still points to old node | Update all links per invariants; the node is reclaimed only when no needed references/ownership remain. |
| **Tree** | Node deleted yet references from parent, children, or lookup cache remain | Reconnect tree properly per algorithm, drop unneeded references; do not break search/balance invariants. |
| **Graph** | Vertex deleted yet edges/adjacency lists or auxiliary maps still point to it | Process vertex relationships per deletion policy; update related indices. |
| **Chained hash table** | Bucket/list still holds deleted entry | Unlink entry from chain or update containing structure. |
| **Open-addressing hash table** | Deleted slot lies inside a probe sequence | Do not arbitrarily turn it into **EMPTY**; may need **DELETED (tombstone)** or probe-chain restoration. |
| **View/slice** | Small view still references a large original buffer | Consider a small independent copy if keeping the large buffer alive is unnecessary. |

**Especially for open-addressing hash tables:** clearing a slot the dynamic-array way can **break the lookup algorithm**. A deleted slot usually needs a **DELETED** state so it does not sever probe paths for other keys. **Clearing the reference to the deleted value** and **retaining tombstone metadata** are two things that can be done simultaneously. Do not equate a "logically empty slot" with a "slot never used in the hashing algorithm".

## 15. Testing for reference retention bugs

A structure can **return correct results** through its public API while still retaining objects unintentionally. Testing should therefore have two layers:

1. **Semantic tests:** order and element counts after append/pop/remove/clear must be right.
2. **Reference-management invariant tests:** every slot outside the live range must no longer hold old objects per implementation rules.

### Operation sequences likely to expose bugs

~~~text
Case A:
    append(A) -> pop() -> discard return value
    Expected: size=0; first slot no longer holds A.

Case B:
    append(A), append(B), append(C) -> remove_at(1)
    Expected: logical elements [A, C]; old last slot cleared.

Case C:
    append(A), append(B), append(C) -> clear()
    Expected: size=0; all previously used slots cleared.

Case D:
    repeated push/pop across many rounds, size oscillating near 0
    Expected: buffer does not accumulate references to old objects.

Case E:
    circular queue: enqueue/dequeue so head wraps past buffer end multiple times
    Expected: freshly dequeued slot no longer holds old data.
~~~

### Observing lifetimes with weak references

In Python, **weakref** can observe an object **without holding an extra strong reference**. The example below illustrates the difference in a custom array:

~~~python
import weakref

class Payload:
    pass

class BuggyArray:
    def __init__(self):
        self.buffer = [None, None]
        self.size = 0

    def append(self, obj):
        self.buffer[self.size] = obj
        self.size += 1

    def pop_buggy(self):
        self.size -= 1
        return self.buffer[self.size]  # Does not clear slot!


arr = BuggyArray()
obj = Payload()
observer = weakref.ref(obj)
arr.append(obj)
del obj

arr.pop_buggy()   # Return value not kept in any variable.
assert arr.size == 0
assert observer() is not None  # buffer[0] still references object.

arr.buffer[0] = None
# Now arr has dropped its strong reference to Payload;
# when the object is reclaimed depends on runtime and other references.
~~~

Do not check "did process RAM drop immediately" to conclude whether cleanup code is correct. Memory measurements are affected by **GC, allocator, caches, reserved memory, and other objects**. In internal correctness tests, verify **slot state and reference paths**; in performance measurements, record **live element count**, **capacity**, allocation counts, and memory trends over multiple usage cycles.

## 16. Common misconceptions

| Misleading claim | Correct understanding |
| --- | --- |
| "Decrementing size deletes the object." | Decrementing size only changes logical elements; unused internal references must be cleared. |
| "Slots outside size are ignored by the garbage collector." | Garbage collectors typically see live references inside the container, without inferring custom class size conventions. |
| "Setting null definitely frees the object immediately." | It only drops one reference; other owners may remain and GC does not necessarily run immediately. |
| "Clear must always shrink capacity to 0." | Clear can clear objects while keeping the buffer for fast re-appends. Shrinking capacity is a separate policy. |
| "Having a copy in the last slot after shifting left is harmless because D is still in the array." | It may not affect D's lifetime immediately, yet breaks the clean-spare-slot invariant and causes retention in later deletions. |
| "Using None as empty slot means None cannot be stored." | None can still be stored in **[0, size)**; **size** determines validity, not slot contents. |
| "Just clear every slot to null in every structure." | Open-addressing hash tables must preserve tombstone state; C++ must respect object lifetimes; each structure has its own invariants. |
| "If elements are integers, clearing slots is still mandatory for GC." | Value-type data holds no references to other objects; clearing requirements depend on data type, semantics, and policy. |
| "Shrinking capacity after every deletion always saves more." | Repeated shrink/grow can trigger many copies and raise latency; evaluate real workloads. |

## 17. Practical workflow when implementing a dynamic array

When writing operations that change array size, check in order:

1. **Define the data domain:** does the array hold values or references? Is **None/null** allowed as a valid element? Does it own objects or only hold references?
2. **State invariants:** **0 ≤ size ≤ capacity**; range **[0, size)** holds logical elements, out-of-range slots hold no old data references.
3. **Identify newly unused regions:** pop is the **old last slot**, remove_at is the **last slot after shifting**, truncate is **[new_size, old_size)**, clear is **[0, old_size)**.
4. **Clear properly after updates:** capture return value if needed, shift data in valid order, clear leftover slots, and set size consistently.
5. **Keep capacity policy separate:** shrink only with performance/memory justification; avoid thresholds causing continuous shrink/grow oscillation.
6. **Check lifetimes and other references:** do return values, caches, views, or auxiliary structures still hold objects?
7. **Test boundary sequences:** empty → single element → empty; delete front/middle/end; clear all; repeated append/pop; storing valid null values.

### Self-check questions

1. An array has **size = 2, capacity = 8**. Why can slot **buffer[5]** still keep an object alive even though users may not access index 5?
2. After deleting a middle element and shifting elements left, which slot must be cleared? Why is it not necessarily the slot originally holding the deleted element?
3. If **pop** returns the removed object, does clearing the slot make the object unusable on the caller's side?
4. Why can **clear** cost O(n) even though a single assignment **size = 0** suffices to report an empty array?
5. Why can a correct **clear** still fail to make process memory drop immediately?
6. For a **circular queue**, why can't one always clear the range **[size, capacity)** to discard the freshly dequeued element?
7. What can happen when a dynamic array halves capacity right at threshold **size = capacity/2**, then alternates append/pop?
8. Why must deleting a slot in an open-addressing hash table be handled differently from deleting the last slot of a dynamic array?
9. When an array stores **shared_ptr** in C++, does removing an element automatically destroy the pointed-to object in all cases?

**Remember:** **size** tells which elements exist; **capacity** tells how much space is reserved; **buffer** determines which references the array still holds. When removing an element from a dynamic array, one must both update **logical state** and drop **unneeded internal ownership/references**. Proper slot clearing maintains invariants and avoids unintended object retention: end pop stays O(1), remove_at stays O(n) worst-case, and clear needs O(n) to drop n references. Capacity shrinking and physical memory reclamation are subsequent issues to analyze independently.
