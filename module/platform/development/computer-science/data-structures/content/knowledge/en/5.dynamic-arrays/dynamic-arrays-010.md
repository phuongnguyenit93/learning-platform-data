# Invalidation of Pointers, References, or Iterators After Reallocation

A dynamic array provides fast indexed element access like a regular array while able to grow capacity as element count increases. That convenience comes with an important memory change: **when the current storage region runs out of space, the dynamic array may move all elements to another memory region**. Any pointers, references, or *iterators* pointing into the old region do not automatically update their addresses.

For instance, a program takes a reference to the first element of a C++ `std::vector`, then appends many elements. If an addition triggers **reallocation**, continuing to use the old reference violates the library contract and can lead to **undefined behavior**. A program may sometimes appear to run on a test machine, yet that does not prove the usage is safe.

This is a topic in the **Dynamic Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. Within the course, we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; using invariants and time/memory analysis to choose data structures. This lesson focuses on **container invariants, address validity, consequences of capacity changes, and writing safe code using dynamic arrays**.

After this lesson, you will be able to:

- Distinguish `size`, `capacity`, the element storage region, and the moment of reallocation.
- Explain why pointers, references, and iterators into a dynamic array can become invalid after elements are moved.
- More accurately predict the effects of `push_back`, `insert`, `erase`, `reserve`, `resize`, and `shrink_to_fit` on `std::vector`.
- Write code that avoids reusing stale *handles*, including old `data()` and `end()`.
- Distinguish **address validity**, **correct logical element**, and **correct iteration order**.
- Analyze the `O(n)` cost of reallocation and why appending at the end of a dynamic array can still achieve `O(1)` **amortized**.

## 1. A dynamic array manages two quantities: size and capacity

A dynamic array typically manages:

- `size`: number of elements actually belonging to the sequence, accessible via indices `0..size-1`.
- `capacity`: maximum number of elements the current memory region can hold **without allocating a new region**.
- `data` or base pointer: address of the active storage region.

The basic invariant is:

```text
0 <= size <= capacity
Valid element indices: 0 <= i < size
```

Important point: `capacity` **is not the number of existing elements**. Regions reserved yet not holding elements cannot be read as valid objects via `std::vector`'s `operator[]`.

Illustrative example (slot `_` is reserved space without an element yet):

```text
Before adding:
  base = region A
  [ 10 ][ 20 ][ 30 ][  _ ][  _ ]
    0     1     2
  size = 3, capacity = 5

push_back(40):
  [ 10 ][ 20 ][ 30 ][ 40 ][  _ ]
  size = 4, capacity = 5
  => still uses region A, no reallocation needed yet

When size == capacity, adding one element:
  region B (new larger capacity)
  [ 10 ][ 20 ][ 30 ][ 40 ][ 50 ][ _ ][ _ ][ _ ]
  => moves/copies elements to B
  => region A is no longer the vector's storage region
```

The new capacity depends on the library's growth policy; some implementations grow multiplicatively, yet the C++ standard **does not mandate the exact capacity sequence** of `std::vector`. Do not write correctness-critical code assuming every library doubles.

### 1.1. Why must the memory region change?

With **contiguous** array storage, element `A[i]` is located using the start address and element size. If no valid free space exists immediately after the current region, the dynamic array cannot simply "attach another node" while preserving a contiguous representation. It must obtain a region large enough to hold the whole sequence.

A capacity-expansion operation typically goes through these conceptual steps:

1. Request allocation of a new region able to hold at least the required number of elements.
2. Move or copy existing elements into the new region according to the element type's rules.
3. Finish adding the new element and update container metadata.
4. Destroy old elements as appropriate and free the previous storage region.

Specific libraries have details regarding operation order, move/copy constructors, and exception guarantees. Yet the **invalidation contract** does not change simply because a type `T` has a very fast move: when reallocation actually occurs, element addresses in the old region are no longer guaranteed by the vector.

### 1.2. Address model

If elements `T` have fixed size, addresses are conceptually represented by:

```text
&A[i] = base_address + i * sizeof(T)
```

Suppose after reallocation `base_address` changes from `0x1000` to `0x5000`. Then the element at the same index `i` is accessed via an address based on `0x5000`. Old pointers based on `0x1000` are not automatically rewritten by the vector to the new address.

The addresses here are illustrative; in real programs never depend on specific allocation addresses, and never dereference a dangling pointer "to see if it still runs".

## 2. Three kinds of handles that can become invalidated

APIs provide multiple ways to hold references to elements; they have different rules.

| Handle | C++ example | Meaning | After reallocation of `std::vector<T>` |
| --- | --- | --- | --- |
| **Pointer** | `T* p = &v[i];` | Holds element address | Must not continue accessing via old `p` |
| **Reference** | `T& r = v[i];` | Alias for element object | Old `r` is no longer a valid reference for accessing the vector element |
| **Iterator** | `auto it = v.begin() + i;` | Holds readable/traversable position | Old `it` is invalidated; must not dereference/increment/compare as a valid iterator |
| **Base pointer** | `T* raw = v.data();` | Points to first element or storage per contract | Old `raw` value can no longer be used to access the array |
| **End iterator** | `auto last = v.end();` | Position *one past* the last element, not an element | Invalidated on reallocation; can be invalidated even on non-reallocating end append |
| **Index** | `std::size_t i = 2;` | Ordinal position, not an address | Pure reallocation does not change index meaning if element order stays unchanged; must check `i < size` before use |

A pointer to an **element** differs from a pointer to the **container object** itself. The address of variable `v` can remain unchanged while `v`'s internal storage changes completely. Holding `std::vector<T>* pv = &v` does not keep `T*` pointers into elements valid after reallocation.

### 2.1. Invalidation does not merely mean "wrong value"

In languages like C++, accessing an invalidated pointer/reference/iterator can cause **undefined behavior**. Consequences can be wrong results, memory faults, or a program appearing to run normally, unpredictable from specific test runs.

For languages with automatic memory management like Java or Python, raw addresses are generally not exposed by container APIs this way. Replacing the backing reference array may **not invalidate a variable referencing an element object**; however, container iterators still have their own rules and structural modification can raise errors or change traversal results. Do not apply `std::vector` rules to every structure called a "dynamic array".

### 2.2. Valid position differs from same element

Suppose array `[A, B, C, D]`, and we keep index `i = 2` representing element `C`.

```text
Before:          [ A, B, C, D ]    i = 2 -> C
After append:    [ A, B, C, D, E ] i = 2 -> C
After insert 0:  [ X, A, B, C, D ] i = 2 -> B
After delete B:  [ A, C, D ]       i = 2 -> D
```

An index still being in bounds does not mean it remains a **stable identifier of the logical element**. Indices are often useful across *pure reallocation*, yet if inserting/deleting before the saved position, the index must be updated or the element located via a stable identifier.

## 3. Invalidation rules of `std::vector`

`std::vector<T>` (for ordinary types `T`, excluding the proxy-representation specifics of `std::vector<bool>`) is a good example because elements are stored contiguously and operations are clearly specified in standard library documentation.

| Operation | Can trigger reallocation? | Which iterators/references/pointers are affected? |
| --- | --- | --- |
| `push_back(x)` or `emplace_back(...)` | Yes if adding exceeds `capacity` | If reallocation: all. If not: old `end()` invalidated; old elements stay valid |
| `insert(pos, x)` / `emplace(pos, ...)` | Yes | If reallocation: all. If not: elements at or after `pos` and old `end()` are affected |
| `erase(pos)` or `erase(first,last)` | No allocation needed to erase | Iterators/references at or after erasure point (including old `end()`) become invalid |
| `reserve(new_cap)` | Reallocates if `new_cap > capacity` | On reallocation: all. If `new_cap <= capacity`, nothing is invalidated |
| `resize(new_size)` growing | Yes if `new_size > capacity` | If reallocation: all. If not: iterators/references to old elements remain valid; old `end()` invalidated |
| `resize(new_size)` shrinking | No reallocation | Removed elements and old `end()` invalidated; remaining earlier elements stay valid |
| `clear()` | No reallocation | Iterators/references/pointers to destroyed elements and old `end()` invalidated |
| `shrink_to_fit()` | May shrink capacity, non-binding request | If reallocation actually happens, all invalidated; if no reallocation, not invalidated for that reason |
| `v[i] = x` with valid index | Does not change capacity | Does not invalidate positions by replacing value, though observed value changed |

**Important distinction:** an operation can invalidate iterators **without reallocation**, such as inserting/erasing in the middle of a `vector`, or old `end()` after a non-expanding `push_back`. Therefore the rule "if `capacity` hasn't changed, all iterators are safe" is wrong.

### 3.1. Why does old `end()` also become invalid on end append?

`end()` represents the position right past the current last element. If size grows from `n` to `n+1` without reallocation, the position that used to be old `end()` now becomes the position of the newly appended element. It is no longer the past-the-end iterator of the current sequence per contract. Reacquire `v.end()` after updates.

Dangerous example:

```cpp
std::vector<int> v{1, 2};
v.reserve(10);
auto old_end = v.end();
v.push_back(3);              // No reallocation since capacity suffices
// Do not continue using old_end as a valid end().
auto current_end = v.end();  // Read the new end position
```

### 3.2. `reserve` and `resize` are not the same

- `reserve(k)` guarantees `capacity >= k` on success, yet **does not create elements** and does not increase `size`.
- `resize(k)` changes element count to `k`; when growing size, new elements are created per type `T` and the overload used.

Example:

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> v{10, 20};
    v.reserve(8);
    assert(v.size() == 2);
    assert(v.capacity() >= 8);
    // v[2] is still out-of-bounds access beyond valid elements!

    v.resize(5, 0);
    assert(v.size() == 5);
    assert(v[2] == 0);
}
```

Calling `reserve` **after** already taking pointers/references can itself invalidate those very handles. To avoid reallocation during an insertion batch, reserve capacity **before** taking internal handles.

## 4. C++ example: bug from using an old reference after capacity growth

### 4.1. Scenario that can cause undefined behavior

The snippet below fills existing capacity, then appends one element to force `std::vector` to expand:

```cpp
#include <vector>

int main() {
    std::vector<int> values{10};
    while (values.size() < values.capacity()) {
        values.push_back(0);
    }

    int& first = values[0];
    int* first_ptr = &values[0];
    auto first_it = values.begin();

    values.push_back(20); // old size == old capacity: must reallocate

    // WRONG: first, first_ptr, and first_it have become invalid.
    // Do not execute the following expressions:
    // first = 99;
    // *first_ptr = 99;
    // *first_it = 99;
}
```

`std::vector` cannot grow `size` past `capacity` while keeping the old storage region under a contiguous representation. After a successful expansion, handles into elements in the old region are all invalidated.

A program might run "correctly" by accident because the old memory has not yet been reused, yet reading or writing through old handles still has no guarantee. Tools like AddressSanitizer can catch some use-after-free bugs, yet tool checks do not replace library validity rules.

### 4.2. Fix 1: store index, look up element again after operation

```cpp
#include <cassert>
#include <cstddef>
#include <vector>

int main() {
    std::vector<int> values{10, 20, 30};
    std::size_t selected_index = 1;

    // reserve may reallocate; no pointers/references/iterators held yet.
    values.reserve(values.capacity() + 5);
    values.push_back(40);

    assert(selected_index < values.size());
    int& selected = values[selected_index]; // Fresh, valid reference
    assert(selected == 20);
    selected = 25;
    assert(values[1] == 25);
}
```

Under **end append** and reallocation, old indices of existing elements still represent the same logical positions. If later inserting/erasing in the middle, update indices or look up by ID; indices do not guarantee invariant identity across all updates.

### 4.3. Fix 2: reserve first, take references afterward

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> values{10, 20};
    values.reserve(100);  // Prepare enough space before holding references.

    int& first = values[0];
    auto it = values.begin();

    values.push_back(30); // Enough capacity, no reallocation.
    assert(&first == &values[0]);
    assert(*it == 10);    // Iterator to old element remains valid.

    // end() is reacquired when needed:
    auto finish = values.end();
    assert(finish - values.begin() == 3);
}
```

`reserve(100)` guarantees enough capacity for appends **until size exceeds capacity**, not a promise that every kind of update preserves iterators. Inserting before the pointed position or erasing elements can still invalidate handles even when free space remains.

### 4.4. Fix 3: keep objects in independent memory regions

If a business requirement is "object addresses must stay stable despite adding/removing slots in the containing array", one option is storing owning pointers:

```cpp
#include <cassert>
#include <memory>
#include <vector>

struct Record {
    int id;
};

int main() {
    std::vector<std::unique_ptr<Record>> records;
    records.push_back(std::make_unique<Record>(Record{7}));

    Record* p = records[0].get(); // Points to separately allocated Record.
    records.reserve(1000);        // May move unique_ptrs inside vector.
    records.push_back(std::make_unique<Record>(Record{8}));

    assert(p->id == 7); // Record object remains alive at old address.
}
```

Reallocation here can move **the `unique_ptr`s** inside `vector`, yet does not move **the heap-owned `Record` object**. However, when the element owning `Record` is erased or `reset`, that object is destroyed; `Record* p` then becomes a dangling pointer too. This solution also incurs separate allocations, pointer indirection, and loses part of the cache locality of an array storing objects directly.

Do not switch to `unique_ptr` just to avoid thinking about lifetimes: it fits when separate ownership and stable object addresses are genuinely needed.

## 5. Time and memory costs of reallocation

Suppose `n` is element count before the array expands capacity. If it must allocate a new region and move/copy `n` elements, the work on existing elements alone incurs **`Θ(n)` element move/copy operations** in a model where each `T` operation has constant cost.

Exact costs also depend on:

- Whether each `T` can move cheaply or must copy large data.
- Allocator overhead; temporary peak memory may hold both old and new regions.
- Capacity growth potentially needing object destruction and reconstruction, depending on `T` and library implementation.
- Unused spare region also occupying memory; capacity exceeding size trades memory for fewer reallocations.

Thus, we distinguish **the time of a single `push_back`** from **the amortized time of many `push_back` calls**.

### 5.1. Why can `push_back` achieve `O(1)` amortized?

Consider the illustrative strategy: whenever full, the array **doubles capacity**. When sequentially appending `n` elements into an empty array, reallocations must move roughly:

```text
Expansion #:       1   2   3   4  ...
Elements copied:   1   2   4   8  ... < n
Total copied:      1 + 2 + 4 + ... < 2n
```

Besides moving `O(n)` total old elements, `n` new additions need `O(n)` total operations. Therefore, with a growth policy by a factor sufficiently greater than 1, **total cost of `n` end appends is `O(n)`**, so the **amortized average per call is `O(1)`**.

This is *amortized analysis*: a single append into a full array can still take `Θ(n)`. The `O(1)` amortized conclusion rests on an appropriate capacity growth policy; growing capacity by one unit whenever full can lead to `Θ(n²)` total cost over `n` appends.

### 5.2. Reallocation and memory invariants

| State / operation | Typical model time | Memory / impact |
| --- | --- | --- |
| Read valid `v[i]` | `O(1)` | Container unchanged |
| Append at end with capacity left | `O(1)` element ops | No region transfer, old `end()` changes |
| Append at end when full | `O(n)` for element move/copy | May temporarily use two regions during growth |
| `n` end appends with geometric growth | `O(n)` total, `O(1)` amortized per call | Capacity may exceed size by a constant factor |
| `reserve(k)` when `k > capacity` | `O(n)` element move/copy ops | May allocate new large region; all element handles invalidated |
| Insert/erase in middle of array | `O(n)` worst case due to shifting | Can invalidate at/after update position even without reallocation |

The condition "operations on `T` take constant time" is worth noting. If `T` is a struct with deep copy taking time proportional to data size, the realistic time model must add copy/move cost. Counting only element count is insufficient.

## 6. When is a different design from `vector<T>` needed?

No single container is optimal for all operations and all address-stability requirements.

| Practical need | Solution direction | Trade-off |
| --- | --- | --- |
| Fast indexed lookup; only keeping position across end appends | `std::vector<T>` + store index, re-read after update | Index must be rechecked and does not track elements if inserting/erasing before it |
| Maximum elements in an operation batch predictable | `reserve` before taking pointers/iterators | Uses extra reserved memory; does not guarantee safety for all insert/erase types |
| Need stable object addresses as containing array grows | `std::vector<std::unique_ptr<T>>` or object ownership decoupled from array | Multiple allocations, indirect access, must manage element lifetimes |
| Frequent node insert/erase while needing iterators to other nodes stable | Node-based linked list such as `std::list<T>` | Loses `O(1)` random access; pointer and per-node allocation overhead |
| Frequent access at both ends | Consider `std::deque<T>` | Different invalidation rules from `vector`, depending on operation and position; do not assume all iterators stable |
| Key lookup, identity persistent across relocations | Store ID and map ID to position/object, or structure with stable handles | Must maintain mapping on insert/erase/relocate, extra memory |

Another design is issuing a **handle combining index and generation number**. For example, the system issues `Handle{index, generation}` for a slot in an object pool. When a slot is deleted and reused, `generation` is incremented; lookups check both fields to avoid confusing a new object with an old one. That solves the **identity and lifetime** problem, broader than reallocation alone. This design needs policies for slot reuse, counter overflow, and synchronization if multithreaded.

## 7. Differences among C++, Java, and Python

### 7.1. C++: handles point directly to elements

`std::vector<T>` stores `T` elements contiguously; `T&`, `T*`, and element iterators obey the invalidation rules presented. In a language with undefined behavior, these rules are a critical safety requirement.

Note that `std::vector<bool>` may use bit-packed representation and a **proxy reference** type instead of ordinary `bool&`. Thus examples taking `T*` or `T&` directly apply to ordinary `std::vector<T>`, not mechanically generalized to this specialization.

### 7.2. Java: `ArrayList<E>` holds object references

`ArrayList<E>` is typically backed by an array of object references. When the internal container expands, **the referenced `E` objects do not have to move**, so a reference variable to an element obtained earlier can continue pointing to the live object:

```java
import java.util.ArrayList;

class Example {
    static class Item {
        int id;
        Item(int id) { this.id = id; }
    }

    public static void main(String[] args) {
        ArrayList<Item> items = new ArrayList<>();
        items.add(new Item(7));
        Item chosen = items.get(0);

        for (int i = 0; i < 1000; i++) {
            items.add(new Item(i + 10));
        }

        System.out.println(chosen.id); // 7: variable chosen still holds the Item object
    }
}
```

However, **`ArrayList`'s iterator** can detect structural modification via a *fail-fast* mechanism and throw `ConcurrentModificationException`; this mechanism is best-effort error detection, not thread synchronization. Do not equate "object reference remains valid" with "list iterator remains valid".

### 7.3. Python: `list` is a dynamic array of references

Python's `list` stores references to objects. When the list expands, a variable referencing an element object can still retain that same object:

```python
items = [{"id": 7}]
selected = items[0]

items.extend({"id": i} for i in range(1000))
assert selected["id"] == 7
assert selected is items[0]
```

Yet if modifying structure while **iterating directly over the list**, traversal order and visited elements can differ from expectations. For example, deleting an element before the current iteration position can cause the next element to be skipped. This is an iteration-semantics issue, not the same kind of dangling pointer as `T*` in `std::vector<T>`.

These comparisons show the need to ask clearly: "does the pointer/reference point to a **physical element** or a variable referencing a **contained object**?", "what update policy does the iterator have?", and "how does the container actually store data?".

## 8. Common mistakes when working with dynamic arrays

| Mistake | Why is it dangerous? | How to fix |
| --- | --- | --- |
| Save `T*` to element, then `push_back` when full | Reallocation leaves pointer dangling | Save index or ID; reacquire address after update |
| Save `T&` to element, then call `reserve` beyond capacity | `reserve` may relocate storage | Call `reserve` before taking reference; or reacquire after |
| Use old `end()` after `push_back` even with spare capacity | End position changed | Reacquire `v.end()` |
| Assume no reallocation means `insert/erase` leaves iterators safe | Elements may shift positions | Use new iterator returned by API, or look up by index/ID |
| Access `v[5]` when `size=2, capacity=10` | Spare slot is not a valid element | Use `resize` if needing to create elements before access |
| Trust `shrink_to_fit` always shrinks capacity | It is a non-binding request | Do not rely on result or address stability without knowing if reallocation occurred |
| Rely on `capacity *= 2` as a mandatory rule | Growth rate is not fixed in C++ standard | Rely only on public API guarantees |
| Keep `std::span` or `data()` pointer and grow vector | `span` does not own memory; old region may be freed | Recreate view from vector after potentially allocating ops |
| Confuse `std::vector<std::unique_ptr<T>>` with permanent stable addresses | `T` survives moving `unique_ptr`, yet is destroyed if owner is erased | Define object lifetimes and check ownership |
| Feel safe because "debug build worked" | Accessing invalidated handles in C++ can be undefined behavior | Rely on container contract; use memory sanitizers when appropriate |

### 8.1. Self-check workflow before every update operation

1. **What handle is being held?** Index, ID, iterator, element pointer, or reference to separately allocated object?
2. **What kind of update is it?** End append, middle insert, erase, value overwrite, `reserve`, `resize`, or container reorganization?
3. **Can reallocation happen?** Compare projected size with `capacity` and read the operation's contract.
4. **If no reallocation, are iterators still safe?** Check rules specifically for insertion/erasure points and `end()`.
5. **Need address or identity?** If only accessing by position, reacquire via index; if by object, use ID or stable ownership.
6. **Is the cost appropriate?** Evaluate allocation, element shifting, spare space retention, indirections, and memory locality.

## 9. Applied exercises

**Exercise 1 — Distinguishing size and capacity.** A `std::vector<int>` has `size=4`, `capacity=12`. Can `v[7]` be read? Must appending one element at the end reallocate? Is the old `end()` iterator still valid after appending?

**Exercise 2 — Forced expansion.** A vector has `size=capacity=16`. The program stores `int* p = &v[3]` and `auto it = v.begin()+3`, then calls `v.push_back(99)` successfully. Are the two old handles usable? Does index `3` still represent the same logical element?

**Exercise 3 — Invalidated without reallocation.** A vector holds `[2,4,6,8]`, `capacity=20`. The program keeps an iterator to element `6` and then inserts `3` at position 1. Can the old iterator be used to access `6`? If storing `i=2`, what does `v[i]` hold after insertion?

**Exercise 4 — `reserve`.** Given `std::vector<int> v{1,2,3}`. Write the right order of operations to append up to 5 more elements while keeping a pointer to `v[0]` valid **across those end appends**. Can the same pointer be used after `erase(v.begin())`?

**Exercise 5 — Amortized cost.** With a capacity-doubling-when-full strategy, why is the total number of old elements needing relocation when adding `n` elements from empty `O(n)`? Why does this not guarantee each `push_back` has constant latency?

**Exercise 6 — Stable addresses.** A UI application keeps `Record*` pointers to displayed objects while the list can append elements multiple times. Compare storing index/ID against `std::vector<std::unique_ptr<Record>>`. How must object lifetimes be guaranteed?

**Exercise 7 — Language comparison.** Why does a Java variable referencing an object added to an `ArrayList` not necessarily become invalid when the list grows, whereas a `T&` to a `std::vector<T>` element in C++ becomes invalid on reallocation?

<details>
<summary>Answer hints</summary>

1. No, because valid indices must be less than `size=4`. Appending one element needs no reallocation because `4 < 12`. Old `end()` still becomes invalid after appending at the end.
2. Must reallocate because new size exceeds old capacity; both `p` and `it` become invalid. If only appending at the end without altering old element order, index `3` still identifies the old element at that position.
3. The iterator to `6` is at or after the insertion point, so it becomes invalid even though capacity suffices. After insertion the array is `[2,3,4,6,8]`; index `2` now holds `4`.
4. Call `v.reserve(v.size()+5)` **before taking the pointer**, then take `p=&v[0]` and only append up to 5 elements at the end (with no capacity-shrinking or other invalidating operations). `erase(v.begin())` invalidates handles at and after the erasure point, so old `p` must not be used.
5. Expansions move roughly `1+2+4+...<2n` elements, so total cost is `O(n)` and amortized average is `O(1)`. Still, a single large expansion must move `Θ(n)` elements.
6. An index is a position, not preserving identity across inserts/erases; IDs and an ID lookup structure can be used. `vector<unique_ptr<Record>>` preserves `Record` addresses as vector only moves `unique_ptr`s, yet pointers dangle if `Record` is destroyed; ensure objects stay alive while callers hold pointers.
7. `ArrayList` stores references to objects whose lifetimes are independent of the reference-array region; expanding the reference array does not force moving the objects themselves. `std::vector<T>` stores `T` directly in a contiguous region, so reallocation creates another `T` storage region and invalidates old `T&`.

</details>

## 10. Summary

**Reallocation can change all element addresses of a dynamic array.** For `std::vector<T>`, a `push_back` exceeding capacity or a `reserve` requesting a larger region can invalidate **all pointers, references, and iterators to elements**. Even without reallocation, `insert`, `erase`, and changes to `end()` still have invalidation rules that must be respected.

Before holding a handle across an update, identify whether it represents an **address, position, or identity**, then follow the container's exact contract. If only position across end appends is needed, saving an index and re-reading the element is simple. If stable object addresses are required, consider decoupled ownership or a suitable container while managing lifetimes. Every choice affects **invariants, time cost, memory, and program correctness**.
