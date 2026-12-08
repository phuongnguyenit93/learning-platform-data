# Comparing Dynamic Arrays with Fixed Arrays and Linked Lists

> **Chapter:** Dynamic Arrays  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

When needing to store a sequence of elements, three choices commonly weighed are a **fixed-size array**, a **dynamic array**, and a **linked list**. All three can represent the order `[A, B, C]`, yet they differ in memory layout, size limits, insertion/deletion costs, indexed access capability, and stability of element references.

In the data structures course, understanding these differences forms the basis for choosing representations for **stacks, queues, hash tables, trees, heaps, and graphs**. This lesson compares the three sequence representations under clear assumptions, explains why operations with the same `O(n)` bound can run very differently in practice, and guides decisions based on a problem's operation patterns.

## 1. Defining the three subjects of comparison

### 1.1. Fixed array: length or capacity is fixed

A **fixed-length array** has a slot count determined at creation that never changes slot count throughout its lifetime. For example, `std::array<int, 4>` in C++ always has exactly four elements; it does not support appending a fifth element.

A common variant is a **fixed-capacity sequence**: pre-allocate `C` slots yet only use the first `n` slots, with invariant `0 ≤ n ≤ C`. This sequence can add/remove *logical elements* up to limit `C`, though it cannot allocate additional slots on its own. Distinguish the two uses of "fixed":

| Usage pattern | Logical element domain | What is fixed? |
|---|---|---|
| Fixed-length array like `std::array<T, C>` | Exactly `C` elements belong to the array | Length equals `C`, no `append` for new elements |
| Self-managed sequence in a fixed `C`-slot buffer | `n` elements, `0 ≤ n ≤ C` | Maximum capacity `C`; `n` can grow/shrink |

In subsequent cost tables, the **fixed array** column refers to *a fixed-capacity sequence with a counter `n`*, so that add/remove operations can be compared against the other two options. Using a standalone `std::array<T, C>` directly has no length-changing operations in its API.

### 1.2. Dynamic array: contiguous storage that can expand

A dynamic array holds logical elements in order within **a contiguous slot buffer**, with:

- `size = n`: number of existing elements;
- `capacity = C`: number of slots currently reserved, satisfying `0 ≤ n ≤ C`;
- valid logical indices from `0` to `n-1`.

When space remains, appending at the end simply writes into slot `n`. When full, the structure can allocate a larger buffer and copy/move existing elements. Thus length is not constrained by a limit `C` fixed upfront, though in practice it remains subject to memory and API limits.

Typical examples: `std::vector<T>` in C++, `ArrayList` in Java, or **CPython** `list` at the data-structure level (a resizable array of references).

### 1.3. Linked list: sequence of nodes connected by links

A linked list stores information in **nodes**. Each node holds a value and a link to the next node; a doubly linked list also has a link to the previous node.

```text
Singly linked list:
head ──▶ [A | next] ──▶ [B | next] ──▶ [C | null]

Doubly linked list:
head ──▶ [A | prev,next] ⇄ [B | prev,next] ⇄ [C | prev,next] ◀── tail
```

Nodes do not need to sit next to one another in memory. Retrieving a node by **position `i`** usually requires traversing links, yet if already holding a reference to the position to modify, updating a few links can suffice to insert or delete in `O(1)`.

We will explicitly note when the table uses a **doubly linked list with `head`, `tail`, and node count `n`**. Singly linked lists have several important differences, especially when deleting the last node.

## 2. Three ways to represent the same sequence

Suppose the logical sequence is `[A, B, C]` in all cases:

```text
(1) Fixed buffer C = 5, n = 3
index       0     1     2     3     4
           [A]   [B]   [C]   [·]   [·]
            └─elements─┘     └─spare─┘
Cannot automatically grow beyond 5 slots

(2) Dynamic array n = 3, capacity = 5
index       0     1     2     3     4
           [A]   [B]   [C]   [·]   [·]
Can allocate a new larger buffer when full

(3) Doubly linked list n = 3
           [A] ⇄ [B] ⇄ [C]
           head          tail
Each node has data and links; no single shared buffer required
```

**Similarities:** the user sees the ordered sequence `A, B, C`. Public operations must preserve the meaning of first element, last element, and element order, despite differing internal representations.

**Differences:** arrays compute position from index, whereas linked lists must follow links between nodes. Dynamic arrays can resize their buffer; sequences on a fixed buffer cannot. Linked lists typically allocate or reuse one node per addition rather than growing a single buffer for the entire sequence.

## 3. Operation and complexity comparison table

Let `n` be the current logical element count. The table assumes:

- The sequence has an **order that must be preserved** across insertions/deletions.
- The fixed array has a `C`-slot buffer and variable `n`; every addition must satisfy `n < C`.
- The dynamic array grows capacity **exponentially** when expansion is needed.
- The linked list is **doubly linked**, with `head` and `tail`. Allocating one node is treated as constant cost in the analytical model.
- Large value copies or custom comparator costs are excluded if they are not constant.

| Operation | Fixed array (space left) | Dynamic array | Doubly linked list | Explanation |
|---|---|---|---|---|
| Get element at index `i` | `O(1)` | `O(1)` | `O(n)` worst case | Array locates directly; list traverses links |
| Replace element at found position | `O(1)` | `O(1)` | `O(1)` if node already held | No shifting of other elements |
| Traverse all `n` elements | `O(n)` | `O(n)` | `O(n)` | Same element count yet different locality |
| Search value in unsorted sequence | `O(n)` | `O(n)` | `O(n)` | May have to inspect every element |
| Insert at front | `O(n)` | `O(n)` | `O(1)` | Array shifts sequence; list updates head links |
| Append at end | `O(1)` | `O(1)` **amortized** | `O(1)` | Dynamic array occasionally expands |
| Insert **at index `k`** | `O(n)` worst case | `O(n)` worst case | `O(n)` worst case | List must find node by index first |
| Insert **at known node** | `O(n)` worst case | `O(n)` worst case | `O(1)` | List only updates a few links |
| Delete front, keep order | `O(n)` | `O(n)` | `O(1)` | Array shifts left; list advances `head` |
| Delete last | `O(1)` | `O(1)` if not shrinking | `O(1)` | Doubly linked list has `tail.prev` |
| Delete **known node** | `O(n)` worst case | `O(n)` worst case | `O(1)` | For doubly linked list with `prev` and `next` |
| Capacity when full | Cannot add without changing representation | Expands if enough memory | Allocates new node if enough memory | Different levels of flexibility |

The table does not claim **every** linked list deletes the last element in `O(1)`. For a **singly linked list** with only `head` and `tail`, deleting the last element typically requires finding the node right before `tail`, taking `O(n)`. A doubly linked list can reach `tail.prev` in `O(1)`.

Likewise, inserting "at index `k`" in a linked list is not automatically `O(1)`: if the node to insert before/after is not yet held, traversing to that node can dominate total time.

### 3.1. When only indexed access matters

Fixed and dynamic arrays use the slot-addressing formula:

```text
address(A[i]) = base + i × sizeof(slot)
```

Assuming fixed-size slots and constant-time basic memory access, `A[i]` costs `O(1)`.

Linked lists generally lack an address formula for the "`i`-th node". Getting the `i`-th node requires following `next` from the start (or `prev` from the end if doubly linked); in the worst case this takes `O(n)`.

For tasks reading `A[k]` millions of times with varying `k`, **arrays** are usually far better in both Big-O and memory locality.

### 3.2. When frequently modifying the middle of the sequence

Suppose `X` must be inserted into the middle:

```text
Array:
[A | B | C | D | ·]
         ↑ insert X at index 2
[A | B | X | C | D]   // C, D are shifted

Linked list:
[A] ⇄ [B] ⇄ [C] ⇄ [D]
             ↑ insert before known node C
[A] ⇄ [B] ⇄ [X] ⇄ [C] ⇄ [D]
```

With a doubly linked list, if already holding a **valid iterator or reference** to node `C`, inserting before it only updates a finite number of links, `O(1)`. If the API asks to "insert at index 2", the node at that index must be found; the whole operation can still be `O(n)`.

In an array, finding the index is `O(1)` yet **shifting subsequent elements** can take `O(n)`. A dynamic array may also need reallocation if full.

## 4. Fixed array vs. dynamic array: the biggest difference is capacity policy

Both representations can store slots contiguously, so indexed access and sequential scan properties are quite similar. The difference lies in length growth capability and buffer management costs.

### 4.1. Fixed array: predictable cost, clear bound

A sequence using a fixed `C`-slot buffer can allocate capacity right at initialization. When `n < C`, appending at the end can be `O(1)` with no **buffer reallocation**. When `n = C`, adding must report full, reject, or switch to another structure per contract.

Advantages:

- No need to expand and copy the entire buffer during normal use.
- Predictable memory cap when maximum element count is known beforehand.
- Contiguous data, favorable for sequential scanning and indexed access.

Disadvantages:

- Choosing `C` too low fails to hold enough data.
- Choosing `C` too high may retain large unused capacity.
- Cannot automatically handle cases where element count exceeds the limit.

**"Fixed" does not mean "stack-allocated".** A `std::array` object can be a local variable, a member of a heap-allocated object, or an object with static storage duration; what matters is **fixed length**, not the specific allocation location.

### 4.2. Dynamic array: flexible size growth with uneven costs

A dynamic array can reserve extra space under a policy such as doubling capacity:

```text
Initially:
size = 3, capacity = 4
[A | B | C | ·]

append(D):
size = 4, capacity = 4
[A | B | C | D]

append(E): buffer is full
reallocate, e.g., capacity = 8
size = 5, capacity = 8
[A | B | C | D | E | · | · | ·]
```

If capacity grows exponentially whenever full, total elements copied across `n` appends from empty is `O(n)`. Thus **amortized** time of `append` is `O(1)`, yet **a single individual call** right at expansion can take `O(n)`.

The trade-off is spare memory of `capacity - size` slots and potential storage reallocation. If knowing beforehand that roughly `k` elements must be stored, an API like `std::vector::reserve(k)` can reduce reallocations; `reserve` does not increase the logical element count itself.

### 4.3. Dynamic arrays cannot replace every role of fixed arrays

If a system has strict limits on maximum single-operation time, an `append` forced to expand the buffer can cause unwanted latency. When maximum element count is known and finite, a fixed buffer is usually easier to bound in memory and allocations.

Conversely, if data can grow unpredictably and usage fluctuates heavily, a dynamic array is more convenient than guessing a `C` that is too large or too small. Yet "dynamic" still does not mean infinite: allocation can fail, and containers have their own size limits.

## 5. Comparing memory and real-world speed

### 5.1. Memory cost

Let `w` be bytes per value or reference slot, `C` be capacity, and `n` be logical element count.

| Representation | Element storage memory (simple model) | Notable overhead |
|---|---|---|
| Fixed buffer | `C × w` bytes | May hold unused slots when `n < C` |
| Dynamic array | `capacity × w` bytes | Spare capacity; `size/capacity` metadata; reallocation may briefly need both old and new regions |
| Singly linked | Approx. `n × (w + 1 link)` | Per-node overhead, alignment, and allocator |
| Doubly linked | Approx. `n × (w + 2 links)` | Two links per node plus allocator overhead |

This is a **comparison model**, not an exact byte measurement across all languages. Link size depends on architecture, and each node can have padding/metadata. If array slots store **references**, referenced objects also have their own memory; a contiguous array of references does not guarantee target objects themselves lie contiguously.

Asymptotically, all three representations can use `O(n)` memory when capacity is proportional to `n`. However, hidden constant factors can differ widely: linked lists pay extra for pointers and per-node allocations; dynamic arrays pay for spare regions.

### 5.2. Memory locality and CPU cache

When traversing an array, slots sit contiguously so a single **cache line** load can bring in several adjacent slots. The CPU hardware prefetcher is also generally much happier with sequential scan patterns.

When traversing a linked list, the `next` link must be read to learn the next node's address. If nodes are scattered, the program can suffer more cache misses. Thus despite both having `O(n)` traversal, arrays are often noticeably faster when processing large numbers of small elements.

This statement depends on workload, allocator, and hardware; there is no theorem that every array-based application beats every linked-list one. A pooled node allocator can improve locality, and an array holding references to scattered objects also incurs object-dereference costs.

### 5.3. Allocation and deallocation costs

- **Fixed array:** usually never reallocates storage after creation, yet may pay for holding unused capacity.
- **Dynamic array:** reallocates in bursts when needed; causes latency at expansion time and may temporarily need both old and new regions.
- **Linked list:** typically allocates one node per insertion and frees one node per deletion; can increase allocator pressure and cause fragmentation.

When analyzing `O(1)` for inserting a node, we usually **assume** node allocation takes constant time. That is a modeling assumption; real systems can have uneven allocation latency or run out of memory.

## 6. Stability of pointers, references, and iterators

An often-overlooked factor when choosing a structure is: after an insert/delete, **are existing references held to elements still usable?**

| C++ structure | What can invalidate references/iterators? | Design implication |
|---|---|---|
| `std::array` | Never reallocates when modifying values; if the object or element is destroyed/moved, references expire | Slot positions stable across object lifetime absent out-of-contract changes |
| `std::vector` | Buffer reallocation invalidates iterators, pointers, and references to elements; insert/erase also have invalidation rules at affected positions even without reallocation | Do not keep element addresses across structural modifications without checking specific rules |
| `std::list` | Inserting nodes generally preserves iterators/references to old nodes; erasing a node invalidates iterators/references to that erased node | Suitable when needing stable handles to surviving nodes across many other inserts/erases |

Example with `std::vector`:

```cpp
#include <vector>

std::vector<int> numbers{10, 20};
int* old_address = &numbers[0];
numbers.reserve(100);      // May reallocate buffer
// Do not use old_address after call if reserve actually reallocated.
```

Conversely, inserting a new node into `std::list` does not force moving values of existing nodes. Still, **iterators to an erased node** become invalid. Exact rules depend on language/container; do not infer from pointer diagrams that every iterator is always stable.

## 7. C++ example: three representations, one goal

The following example illustrates **fixed length**, **dynamic array**, and **doubly linked list**. Code requires C++11 or later.

```cpp
#include <array>
#include <cassert>
#include <iterator>
#include <list>
#include <vector>

int main() {
    // 1. Fixed-length array: strictly 4 elements.
    std::array<int, 4> fixed{10, 20, 30, 40};
    assert(fixed.size() == 4);
    assert(fixed[2] == 30);
    fixed[2] = 99;                  // O(1) indexed update
    // fixed.push_back(50);        // no such API exists

    // 2. Dynamic array: element count and capacity separated.
    std::vector<int> dynamic{10, 20, 30};
    dynamic.reserve(8);
    assert(dynamic.size() == 3);
    assert(dynamic.capacity() >= 8);

    // Middle insertion still shifts elements despite reserve.
    dynamic.insert(dynamic.begin() + 1, 15);
    assert((dynamic == std::vector<int>{10, 15, 20, 30}));

    // 3. Doubly linked list: insert before known iterator.
    std::list<int> linked{10, 20, 30};
    auto at_twenty = std::next(linked.begin());  // one step from start
    linked.insert(at_twenty, 15);  // O(1) when iterator is already held
    assert(linked.size() == 4);
    assert(*at_twenty == 20);       // iterator to node 20 remains valid

    // std::list has no linked[2]; must traverse to node.
    return 0;
}
```

For a sequence with **fixed capacity yet changing logical element count**, an extra `used` variable can be maintained. `std::array::size()` here remains **slot count**, not `used`:

```cpp
#include <array>
#include <cassert>
#include <cstddef>

int main() {
    std::array<int, 5> slots{10, 20, 30}; // all slots initialized
    std::size_t used = 3;                   // only first 3 slots are logical data

    if (used < slots.size()) {
        slots[used++] = 40;
    }
    assert(used == 4);
    assert(slots.size() == 5);              // fixed capacity
    assert(slots[3] == 40);
}
```

**Core difference:** in the first example, the fixed array always has four elements; in the second example, *a self-managed sequence layer* decides only `used` logical elements exist even though `std::array` still holds five physical slots.

## 8. Choosing a structure by real-world workload

Instead of picking a structure based solely on "fast append", ask: what work does the application actually do frequently, how large is the data, and do we already hold the address/node to update?

### 8.1. Selection guide table

| Need | Usually reasonable choice | Explanation |
|---|---|---|
| Fixed, known element count; indexed access | **Fixed array** | No capacity changes needed, `O(1)` access |
| Varying element count; mainly end appends and traversal | **Dynamic array** | Amortized `O(1)` `append`, `O(1)` indexed access, good locality |
| Frequent element updates by position | **Fixed or dynamic array** | No link traversal needed to locate node |
| Frequent middle insert/delete while **already holding node iterator** | **Doubly linked list** | `O(1)` link updates, preserves iterators to other nodes |
| Known memory limit and runtime buffer expansion unacceptable | **Fixed buffer** | Clear bound, controllable allocation |
| Want to avoid storing a large `C` slots when count is usually small | **Dynamic array or linked list** | Grows on demand; choose further by operations and overhead |
| Must scan millions of small values sequentially | **Fixed/dynamic array** | Contiguous data is generally much better for cache |

A useful exception: if needing to **delete an element at an arbitrary position without preserving order**, an array can replace the deleted element with the **last element**, then decrement `size` in `O(1)`. Yet that alters order; only use when the contract allows.

### 8.2. Case A: hard-bounded sensor buffer

A device receives at most 128 samples before processing a batch, and requires no allocations during sample recording. Choosing a **sequence over a fixed 128-slot buffer**, with `used ≤ 128`, is usually more natural than a dynamic array.

Behavior upon reaching 128 samples must be clearly defined: reject new samples, overwrite oldest in circular fashion, or process the batch before receiving more. If circular, slot count stays fixed while the mapping from logical to physical index changes.

### 8.3. Case B: collecting records of unknown count

A program records events; at session end it scans data multiple times and occasionally reads the `k`-th record. Data is mainly **appended at the end**, with no frequent middle insertions/deletions.

A **dynamic array** fits: `O(1)` `k`-th access, sequential scan with good locality, and `O(1)` amortized end append. If a record-count estimate is known, reserve appropriate capacity. A linked list would pay extra reference overhead and node-by-node traversal while barely benefiting from middle insertion.

### 8.4. Case C: LRU cache list

An LRU cache needs to move the most recently accessed entry to the front of usage order and evict the tail entry when over limit. If already maintaining a **key-to-node mapping**, one can combine a **hash table + doubly linked list**:

- The hash table finds a node by key in `O(1)` expected time under suitable assumptions.
- The doubly linked list unlinks the node and relinks it at the front in `O(1)` once the node is held.
- Deleting the tail node via `tail` is also `O(1)`.

Without a hash table or iterator-holding mechanism, one would have to **search for the node from the head**, costing `O(n)`. Thus the linked list's advantage here is tied directly to **an auxiliary lookup structure**.

### 8.5. Case D: heaps and graph adjacency lists

A **Binary heap** has a nearly complete tree shape and is usually implemented with a **dynamic array**. With 0-based index `i`, child indices `2i+1` and `2i+2` are derived without storing pointers in each node. Efficient indexed access is a clear advantage.

**Adjacency-list graphs** do not have to use linked lists. Each vertex can store neighbors in a dynamic array for fast scanning and locality. If the graph rarely changes yet is traversed often, arrays or CSR may fit better than separately allocated node lists. If edges are added/removed continuously, edge lookup, ordering, and update costs must also be weighed.

## 9. Invariants and preconditions to check

Representation differences do not waive the obligation to **maintain a valid state** after operations. However, each storage approach needs a different set of invariants.

| Representation | Example invariants | Common preconditions |
|---|---|---|
| Sequence with fixed `C` buffer | `0 ≤ n ≤ C`; first `n` slots are valid logical elements | Adding an element requires `n < C` |
| Dynamic array | `0 ≤ size ≤ capacity`; buffer has `capacity` slots; logical range is `[0,size)` | Reading `A[i]` requires `0 ≤ i < size` |
| Doubly linked list | Consistent `head/tail`; exactly `n` reachable nodes; matching `next/prev`; no unintended cycles | Deleting a node requires node belongs to list and valid iterator |

For example, the success contract of **append at end** for all three representations can be written:

```text
Before:  A  = [a0, a1, ..., a(n-1)]
After:   A' = [a0, a1, ..., a(n-1), x]

Additional conditions:
- Fixed buffer: n < C
- Dynamic array: if full, expansion must succeed
- Linked list: node creation/linking must succeed
```

Every implementation must satisfy the postcondition "preserve order of old elements, append `x` at the end", regardless of whether it changes indices, reallocates a buffer, or updates pointers.

### 9.1. Common mistakes in insert/delete operations

- **Array:** shifting in the wrong direction overwrites elements before moving them; forgetting to increment/decrement `size`; reading elements in reserved slots not yet part of the sequence.
- **Dynamic array:** mistaking `capacity` for element count; keeping buffer pointers past a reallocation; assuming `append` always has `O(1)` worst-case time.
- **Linked list:** updating `next` before saving the next node loses part of the list; desynchronizing `prev/next`; forgetting to update `head/tail` when transitioning between empty and one element; using iterators to erased nodes.

Desynchronized `prev/next` bugs can create cycles or broken chains. A list reporting `size = 4` yet traversing only three nodes is an invalid representation state.

## 10. Claims worth revisiting

| Claim | Accurate understanding |
|---|---|
| "Fixed arrays are always on the stack; dynamic arrays are always on the heap." | Allocation location depends on language, enclosing object, and runtime; structure names primarily describe capacity management. |
| "Dynamic arrays insert in the middle quickly because lots of space is reserved." | Reservation avoids **reallocation**, not **shifting** subsequent elements. |
| "Linked lists insert anywhere in `O(1)`." | Only when holding the right node/iterator; locating position by index or value usually costs `O(n)`. |
| "Linked lists always save more memory because they allocate exact node counts." | Each node also carries pointers, alignment, and overhead; dynamic arrays have spare slots yet often smaller constant factors. |
| "Arrays and linked lists both traverse in `O(n)` so their speeds are equal." | Big-O ignores locality, cache misses, and allocation costs. |
| "A singly linked list with `tail` deletes last in `O(1)`." | Usually must still find the node before `tail`; requires backward links or another mechanism for direct end deletion. |
| "If using an array, middle deletion can never be `O(1)`." | Possible via swapping with the last element if **order need not be kept**; for ordered sequences, middle deletion is usually `O(n)`. |
| "`std::vector::reserve(k)` creates `k` elements." | It only guarantees capacity at least `k`; `size` stays unchanged. |
| "Linked lists are always faster when inserting frequently." | If traversing to find positions, or scattered nodes cause cache misses, the advantage can disappear. |

## 11. Practice questions and answer hints

**Exercise 1 — Exact definitions.** How many elements does a `std::array<int, 10>` have? If managing a `used = 4` variable over the same 10 slots, what is the "logical element count of the custom sequence"?

*Hint:* `std::array` itself always has 10 elements; the custom sequence treats only the first 4 slots as logical data. Never use `std::array::size()` in place of `used`.

**Exercise 2 — Reading complexity tables.** For a doubly linked list of `100000` nodes, inserting before an **already held iterator** can be `O(1)`. If only told to "insert at index `50000`", why is the total operation no longer `O(1)`?

*Hint:* Must traverse links to find the node at that index: `O(n)` worst case, before the `O(1)` link update.

**Exercise 3 — Choosing a structure.** A program always stores strictly 12 monthly measurements, reading the `i`-th measurement daily; there is never a 13th month. Which representation should be preferred, and why?

*Hint:* A fixed-length array fits due to known fixed element count, `O(1)` access, and no need for reallocation.

**Exercise 4 — Analyzing a dynamic array.** A dynamic array starts with `size = capacity = 4`. After one `append`, the library chooses to grow capacity to 8. What are the logical element count and free slot count? Why can this `append` take `O(n)`?

*Hint:* `size = 5`, `capacity = 8`, 3 free slots remaining. It may have to allocate a new buffer and copy/move 4 old elements.

**Exercise 5 — Cache.** Both structures can traverse `n` elements in `O(n)`. Why is a contiguous integer array usually more favorable when `n` is very large?

*Hint:* The CPU can leverage cache lines and prefetching on sequential access; scattered linked lists can suffer many cache misses and pointer chasing.

**Exercise 6 — Reference stability.** A cache stores direct pointers to elements inside `std::vector`, then calls `reserve` causing the vector to reallocate. Are old pointers still safe to dereference? Which structure is usually better suited if needing to keep iterators to individual nodes across many insertions?

*Hint:* Old pointers are invalidated after reallocation; a doubly linked list such as `std::list` keeps iterators to other nodes valid across insertions, provided that specific node is not erased.

**Exercise 7 — Bounded FIFO.** A queue may hold at most 256 elements and frequently appends at back / pops from front. Must one use a linked list because deleting from the front of an array takes `O(n)`?

*Hint:* No. A queue on a **fixed-capacity circular array** can advance head/tail indices rather than shifting elements; `enqueue/dequeue` achieve `O(1)` in the standard model.

**Exercise 8 — LRU cache.** Why is a doubly linked list **alone** insufficient to guarantee finding and moving an entry by key in `O(1)` expected time?

*Hint:* Given only a key, the node must be located; a linked list searches linearly in `O(n)`. A hash table mapping keys to nodes enables fast lookup under suitable hashing assumptions.

**Exercise 9 — Unordered deletion.** Sequence `[A, B, C, D]` is stored in a dynamic array. `B` must be removed, yet remaining order does not matter. Describe an `O(1)` deletion when index `1` is already known.

*Hint:* Overwrite slot `1` with `D`, then decrement size: result `[A, D, C]`. Do not apply if the contract requires keeping original order.

---

**Key takeaway:** **Fixed arrays** suit clear element limits and allocation control needs; **dynamic arrays** combine `O(1)` indexed access with length growth, trading off spare capacity and `O(n)` expansions; **linked lists** allow `O(1)` link updates when already holding the right node, yet indexed access is usually `O(n)` and each node incurs extra memory cost. Choose based on dominant operations, ordering requirements, capacity limits, reference stability, and real memory performance.
