# Ownership, Lifetime, and Resource Release

When building a data structure, we do not just decide **where elements reside** and **how to access them**. We must also answer: **Who is responsible for managing them? When are they valid? When no longer needed, who releases the memory and associated resources?** These questions determine a program's safety, performance, and maintainability.

This lesson belongs to the **Memory and Representation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; while studying invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on the relationship between **ownership**, **lifetime**, and **resource release** when representing and operating on those structures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **objects**, **references/pointers**, **resources**, **ownership**, and **lifetimes**.
2. Explain when a reference is valid, and when *dangling references*, *use-after-free*, *double free*, or resource leaks occur.
3. Compare lifetime management in C, C++ (RAII), Rust (ownership/borrowing), and Python (automatic memory management).
4. Identify who owns the memory of dynamic arrays, linked list nodes, trees, graphs, and data stored in stacks/queues.
5. Analyze the costs of copying, moving, destroying elements, and freeing data structures.
6. Design resource-handling interfaces that remain safe even when operations fail partway through.

## 2. Four Concepts to Keep Separate

### 2.1. Objects and Storage

An **object** is a data entity in a program. An object may reside in a local variable's memory, in dynamically allocated memory, or as an element of another data structure. **Storage** is the space holding the bytes required to represent the object. Object lifetime does not always coincide completely with storage lifetime: in C++, memory can be allocated before an object is constructed and retained after the object is destroyed.

In common parlance, **stack memory** typically holds function call frames and many local variables; **heap memory** typically denotes regions for dynamic allocation. Exact organization depends on the language, compiler, and runtime environment. In particular, **the heap in memory management** is not the **binary heap** used as a priority data structure; they merely share a name.

### 2.2. Resources

A **resource** is not limited to memory. An object can manage an open file, network connection, database connection, synchronization lock, GPU buffer, or memory buffer. Even when a garbage collector automatically frees object memory, external resources may still need to be **closed or returned at the right time**.

### 2.3. Ownership

**Ownership** is the convention specifying which component bears ultimate responsibility for the lifetime of an object or resource. Common models:

| Model | Meaning | Typical Release Mechanism |
|---|---|---|
| Unique ownership (*unique ownership*) | A single owner is responsible for management | When the owner's lifetime ends or release is explicitly requested |
| Shared ownership (*shared ownership*) | Multiple owners jointly extend the object's lifetime | When no valid owners remain, per shared management rules |
| Borrow / non-owning reference (*borrow/non-owning reference*) | Permitted to access the object within defined bounds | Does not itself free the referenced object |
| Runtime-managed (*managed memory*) | Runtime tracks objects that remain reachable | Reclaimed automatically by runtime; external resources still need explicit management |

“Having a pointer” **does not equate to** “owning.” Multiple variables can point to one object while only one variable is responsible for freeing it; or multiple variables can participate in ownership under a specific protocol.

### 2.4. Lifetime and Scope

**Lifetime** is the duration during which an object validly exists according to language and management rules. **Scope** is the code region where a name can be referenced. The two concepts are related but distinct:

- A local name can leave scope while the object lives on because ownership was transferred or another object holds an owning reference.
- A pointer variable can still be in scope while the object it points to has been freed; using the pointer then is invalid.
- An object can live for the entire program, or only within a single block, depending on storage and ownership mechanisms.

## 3. Resource Lifecycle: Allocation, Use, and Termination

Consider the ideal lifecycle of a dynamically allocated memory region or another resource:

```mermaid
flowchart LR
    A["Unallocated"] -->|Allocate / open / create| B["Currently owned"]
    B -->|Valid access| B
    B -->|Transfer ownership| C["New owner"]
    C -->|Valid access| C
    B -->|Free / close / destroy| D["Lifetime ended"]
    C -->|Free / close / destroy| D
```

Across valid paths, a program must uphold three critical invariants:

1. **No out-of-lifetime access:** read or write through a reference only if the object is still valid and the operation is permitted.
2. **Responsible release:** the resource is returned according to its protocol, typically **exactly once** for uniquely owned resources.
3. **Never lose the ability to release:** every still-owned resource must have a clear cleanup path, even when errors occur.

Typical bugs:

| Bug | What Happens? | Potential Consequence |
|---|---|---|
| *Memory/resource leak* | Losing the release path while the resource stays held | Memory, handles, or connections grow over time |
| *Use-after-free* | Accessing an object after it has been freed | Undefined behavior in C/C++; severe memory-safety vulnerability |
| *Double free* | Freeing the same memory region multiple times improperly | Undefined behavior; can corrupt the allocator |
| *Dangling pointer/reference* | A reference persists after the target object's lifetime ends | Easily leads to invalid access |
| *Premature release* | Closing/freeing a resource while valid users remain | Subsequent operations fail or become unsafe |
| *Retention leak* | Object is no longer needed logically yet remains referenced | Runtime cannot reclaim it, even without lost pointers |

**Resource leaks** and **dangling references** are two opposite failure modes: one *fails to free when it should*, while the other *accesses after freeing*. A safe design must prevent both.

## 4. Manual Management in C: Whoever Allocates Must Know Who Frees

In C, programs can request dynamic memory via `malloc`/`calloc` and return it via `free`. These functions **do not protect you** against using pointers after freeing, calling `free` on the wrong object, or forgetting to free.

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 4;
    int *values = malloc(count * sizeof *values);
    if (values == NULL) {
        return 1;  // Allocation failed.
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)(i * 10);
    }

    printf("%d\n", values[2]);  // 20: still valid.

    free(values);
    values = NULL;               // Avoids reuse through this variable.
    return 0;
}
```

Here, variable `values` holds the address of the allocated region. The program is responsible for **not losing the owning address** before `free` and **not accessing the memory** after `free`. Setting `values = NULL` helps prevent confusion with **this specific variable**, yet **does not invalidate** copies of the pointer passed elsewhere.

Buggy example:

```c
int *alias = values;  // alias and values point to the same memory.
free(values);
/* DO NOT: *alias = 42;   // alias is dangling. */
/* DO NOT: free(alias);   // double free. */
```

The snippet above only illustrates pointer bugs; it is not a standalone program meant to run after the prior example. In C, **ownership protocols are typically defined by API authors and followed by callers**. For example, when accepting a pointer, one must answer: “Does this function only read temporarily, retain the pointer, or assume responsibility for calling `free`?” An interface that fails to state this clearly invites bugs.

Additionally, the size to allocate can overflow `size_t` when computing `count * sizeof *values`; with untrusted input, check for overflow before multiplying. When multiple resources are allocated sequentially, every error exit path must also release the resources already allocated successfully.

## 5. C++: Tying Resources to Object Lifetimes with RAII

**RAII (Resource Acquisition Is Initialization)** binds resource ownership to an object. When the owning object's lifetime ends, its **destructor** releases the resource. In idiomatic C++, prefer `std::vector`, `std::unique_ptr`, `std::shared_ptr`, or suitable resource-managing types over scattered `new`/`delete` calls.

Example: a binary tree where each node **uniquely owns** its child nodes:

```cpp
#include <iostream>
#include <memory>
#include <utility>

struct Node {
    int value;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int v) : value(v) {}
};

int main() {
    auto root = std::make_unique<Node>(10);
    root->left = std::make_unique<Node>(5);
    root->right = std::make_unique<Node>(15);

    std::cout << root->left->value << '\n';  // 5
    // End of scope: root is destroyed, child ownership is freed recursively.
}
```

Because `root` holds two `unique_ptr`s, child nodes are automatically destroyed when the parent is destroyed. For an extremely tall tree, recursive destructor chaining can use significant **call stack**; iterative destruction is sometimes warranted to bound stack depth.

**Moving ownership (move):** `std::unique_ptr` forbids copying so two unique owners cannot exist simultaneously. Ownership is transferred with `std::move`:

```cpp
auto first = std::make_unique<Node>(7);
auto second = std::move(first);
// After this move, first is empty; second owns Node(7).
```

`std::move` itself is a cast enabling a move operation; the data type's actual **move constructor/move assignment** performs the resource transfer. With `unique_ptr`, transferring ownership does not copy the `Node` object itself.

**Shared ownership:** `std::shared_ptr` maintains an owner count; the object is typically destroyed when the strong owner count reaches 0. However, if objects using `shared_ptr` **hold each other in a cycle**, counts may never drop to 0, causing a leak. `std::weak_ptr` can represent non-owning observation edges and break ownership cycles. Do not default to shared ownership merely because multiple pointers point to data.

RAII is also helpful for files, mutexes, or sockets: a resource-managing object can release the resource upon leaving scope, even if an exception causes control flow to exit early, **provided destructors run during normal stack unwinding**. RAII does not replace special requirements of abnormal program termination or resources needing explicit protocol-level `commit`s.

## 6. Rust: Ownership, Borrowing, and Reference Validity

Rust shifts many ownership rules to **compile-time checks**. Every value has a single owner under Rust's ownership model; when the owner leaves scope, the value is typically dropped (`drop`). Values can be **borrowed** via references instead of transferring ownership to another function.

```rust
fn sum(values: &[i32]) -> i32 {
    values.iter().sum()
}

fn main() {
    let mut values = vec![4, 8, 12];
    let total = sum(&values);  // Read-only borrow; does not transfer Vec ownership.

    values.push(16);          // The read-only borrow has ended.
    println!("{} {}", total, values.len()); // 24 4
}
```

This snippet illustrates three points:

1. `values` owns the `Vec<i32>`'s storage; when its lifetime ends, its `Drop` mechanism frees the storage.
2. `sum(&values)` accepts a **shared borrow reference** and does not decide when `values` is destroyed.
3. Rust checks that mutating `Vec` does not occur while a reference to an element at risk of reallocation invalidation remains active.

Invalid example in Rust:

```rust,ignore
let mut items = vec![10, 20];
let first = &items[0];
items.push(30);     // Compile error: may relocate the Vec's storage.
println!("{}", first);
```

At the `push` call, reference `first` is still used afterward. If `Vec` had to grow and move elements to a new memory region, the old reference could point to invalid memory. Borrowing rules prevent this hazard in safe Rust.

Another example of **move**:

```rust
let names = vec!["An", "Binh"];
let transferred = names; // Transfers Vec ownership.
// println!("{}", names.len()); // Invalid: names was moved.
println!("{}", transferred.len());
```

Some small values can be **copied** because their types implement `Copy`, whereas a `Vec<T>` is not implicitly deep-copied on assignment. To make an independent copy when needed, use `.clone()` if the element type supports it; cloning then incurs cost proportional to the elements and data copied.

**Limitation to remember:** Safe Rust prevents many out-of-lifetime reference bugs, yet does not automatically eliminate every leak or logic error. Shared ownership `Rc`/`Arc` combined with strong references forming cycles can still retain unneeded resources; `Weak` can be used when necessary. `unsafe` blocks also place the responsibility of maintaining safety invariants on the programmer.

## 7. Python: Automatic Memory Management Still Requires Closing Resources

In Python, variable names generally **reference objects** managed by the runtime. Assigning a new name to the same object **does not create an independent copy** of a list:

```python
original = [1, 2, 3]
alias = original
alias.append(4)

print(original)  # [1, 2, 3, 4]
```

Two names reference the same list. To create an independent list at one level, call `original.copy()` or `list(original)`; for nested structures, **shallow copy** still shares child objects, while **deep copy** may be needed to isolate the copyable object graph.

Python features **garbage collection**. In CPython, **reference counting** combined with a cyclic collector reclaims many unused objects. Other Python implementations may use different mechanisms; therefore, do not rely on the exact timing of object collection as a language guarantee. In particular, `del name` only removes the **binding between the name and the object**; the object can stay alive if other references remain.

For **external resources**, use `with` or `try/finally` to close explicitly:

```python
def count_lines(path):
    with open(path, "r", encoding="utf-8") as stream:
        return sum(1 for _ in stream)

# The file will be closed upon exiting the with block, even if an exception occurs.
```

`with` invokes the context manager protocol; in the example above, the file's context manager is responsible for closing the file. Similarly, locks, connections, or transaction sessions may need dedicated context managers. **Being garbage-collected** does not equate to **finishing a transaction, flushing buffers, releasing locks, or closing connections on time**.

In long-running programs, a `dict`, `list`, or cache holding references indefinitely to data no longer useful can cause a **retention leak**. The garbage collector cannot automatically know that data still referenced has “lost business value.”

## 8. Ownership in Each Data Structure

### 8.1. Dynamic Arrays: Who Owns Elements and When Do Addresses Change?

Dynamic arrays like C++'s `std::vector` or Rust's `Vec<T>` typically manage a storage region with **element count** and **capacity**. Appending while space remains requires no expansion. When capacity must increase, the array may **allocate a new region**, **move or copy** elements, and free the old region.

```mermaid
flowchart TD
    A["Dynamic array: size = capacity"] --> B["Allocate region with larger capacity"]
    B --> C["Move / copy elements"]
    C --> D["Free old storage region"]
    D --> E["Append new element"]
```

**Lifetime consequences:** pointers, references, or iterators pointing to **elements directly inside the old storage** can be invalidated after reallocation. With `std::vector`, a *reallocation* invalidates iterators, pointers, and references to vector elements. If a vector stores **owning pointers** to separately allocated objects, the addresses of those **separately allocated objects** may remain stable, yet pointers/references to the **pointer elements inside the vector** can still become invalid. Distinguish these two layers.

**Costs:** appending to a dynamic array can have **worst case `O(n)`** due to moving/copying `n` elements, while being **amortized `O(1)`** with a suitable growth strategy and assuming moving/copying each element has constant cost. If elements hold heavy resources or perform deep copies, actual cost must include that work. Destroying an array of `n` objects with non-trivial destructors may require **`O(n)`** destructor calls.

### 8.2. Linked Lists: Whom Do Nodes Belong To?

A linked list comprises **nodes** storing values and links to other nodes. A program must enforce a clear ownership rule, such as:

- The **list object itself** owns all nodes, while `next` links serve solely for navigation.
- In a singly linked chain, **each node uniquely owns the next node**; the list head owns the first node. This model fits `unique_ptr`, though recursive destruction cost on very long lists must be considered.

When deleting a node, the algorithm must **relink** surrounding links and destroy the node **only when no one needs it**. In a doubly linked list, `prev` and `next` both reflect adjacency; never accidentally make each node **strongly own** neighbors in both directions if that forms an uncollectible ownership cycle.

Insertion/deletion after **already holding a valid pointer** to the right position can cost `O(1)` link updates. However, **finding the position** may still take `O(n)`; node allocation and value destruction also carry their own costs. Any pointer still held to a deleted node must no longer be used once the node's lifetime has ended.

### 8.3. Trees: Ownership from Parent → Child

For trees without shared nodes, the natural model is **parent nodes owning child nodes**; a child may hold a **non-owning** reference back to its parent to traverse upward. When deleting the entire tree, node resources must be returned. If operations on the parent occur after destroying a child, ensure all references to the child are invalidated or unused.

The difference between an **exclusively owned tree** and a **structurally shared tree** also matters. In an immutable tree sharing branches across versions, one cannot assume a parent is the sole owner of all children. The design may need reference counting or centralized region management.

### 8.4. Graphs: Relational Edges Are Not Necessarily Ownership Edges

Graphs can contain **cycles**, multiple vertices pointing to one vertex, and bidirectional edges. Therefore, interpreting “every vertex owns its adjacent vertices” is usually inappropriate: if adjacency links were strong ownership, graphs could form **ownership cycles**.

A simple organization lets the **`Graph` object own the set of vertices**, while **edges store only vertex IDs**:

```python
class Graph:
    def __init__(self):
        self.adjacency = {}  # Graph owns structural data and adjacency lists.

    def add_vertex(self, vertex):
        self.adjacency.setdefault(vertex, [])

    def add_edge(self, source, target):
        if source not in self.adjacency or target not in self.adjacency:
            raise KeyError("Vertex does not exist")
        self.adjacency[source].append(target)


graph = Graph()
graph.add_vertex("A")
graph.add_vertex("B")
graph.add_edge("A", "B")
print(graph.adjacency)  # {'A': ['B'], 'B': []}
```

This is an illustrative directed graph. When deleting a vertex, `Graph` must have rules for edges still referencing the deleted vertex ID (e.g., removing incident edges, or disallowing deletion while edges remain). This rule is a **logical invariant** of the structure and is not solved merely by an object's memory being reclaimed.

If direct pointers to vertices must be shared, the ownership model must handle **cycles**, **deleted nodes**, and **remaining references**. In C++, combining `unique_ptr` in `Graph` with non-owning pointers/references for edges requires clearly specified lifetimes. `weak_ptr` can be used where appropriate, or **validated IDs/handles** to avoid dangling references.

### 8.5. Stacks, Queues, Priority Heaps, and Hash Tables

| Structure | Ownership Questions | Common Risks |
|---|---|---|
| Stack | Does `push` copy, move, or only store a reference to the element? | Popping or destroying stack while another component still holds element references |
| Queue | Who owns pending elements? Does dequeue transfer ownership to the consumer? | Producer/consumer disagreeing on responsibility for closing job resources |
| Priority heap | Does the heap own elements or only act as an index to external objects? | References to elements relocating during `push`/`pop`, or retaining unneeded resources |
| Hash table | Does the map own key/value copies or references to external objects? | Keys mutating while used for hashing, or keys/values deleted yet still accessed |

The name **priority heap** in the table refers to the structure used to select the highest-priority element; it does **not** denote the program's heap allocation region. When an element is “popped” from a queue or heap, an API may **move the value out** or merely **return a reference**, so check the operation contract before use.

## 9. Ownership and Concurrent Access

In multithreaded programs, an object may still be alive yet access remains **unsafe** if two threads mutate data without proper synchronization. **Ownership**, **reference validity**, and **concurrency safety** are three related concerns that must be verified separately.

Example: a queue holds tasks and two workers dequeue tasks. If the queue does not guard head/tail updates, data races or lost tasks can occur even if no memory was freed. Common design choices include:

- **Transferring task ownership** on dequeue: each task is received by one worker responsible for releasing its resources.
- **Using locks or suitable concurrent structures** to ensure queue operations remain consistent.
- **Shutdown policy:** when the queue closes, will remaining work be processed, cancelled, or handed to another queue?

In Rust, types like `Arc<T>` can safely share reference-counted ownership across threads, yet **do not automatically make a mutable `T` thread-safe**; appropriate synchronization or immutability is usually required. In C++, `shared_ptr` manages shared ownership without automatically making operations on the target object thread-safe.

## 10. Release Also Has Time and Memory Costs

Data structure analysis should not count only **creation** and **queries**. When a structure holds many objects, **destruction** or **reclamation** can be substantial work.

| Action | Typical Cost | Notes |
|---|---|---|
| Freeing one allocated memory block | Usually treated as `O(1)` in simple models | Actual allocator and OS costs may vary |
| Removing an already-located list node | `O(1)` link updates | Excludes finding the node and non-trivial value destructors |
| Traversing `n` nodes to destroy a list/tree | `O(n)` visits/destructions | If recursive, auxiliary stack scales with height or chain depth |
| Clearing all elements in a vector | `O(n)` if each object must be destroyed | Releasing the buffer itself may be a separate step |
| Closing `n` independent files/connections | At least processing each resource | Individual close time also depends on OS/protocol |

In arrays or caches holding many resource-owning objects, a `clear()` call can trigger destroying **many objects back-to-back**, causing a latency spike. For latency-sensitive systems, **bounded batch release** can be designed, while preserving validity invariants for currently accessed objects.

Beyond time, distinguish three memory quantities:

1. **Currently live memory:** memory required by living objects.
2. **Retained capacity/memory:** dynamic arrays, pools, or allocators may keep pre-allocated regions for reuse even as current element counts drop.
3. **Peak memory:** the maximum total memory held simultaneously, e.g., when allocating a new array before freeing the old array.

`clear()` does not necessarily return all capacity to the OS immediately. Similarly, an object being destroyed at the language level does not mean the allocator instantly returns physical pages to the OS. When measuring performance, distinguish **resource lifetime termination**, **allocator region reuse**, and **OS-observable memory**.

## 11. API Design: Clarify Who Owns, Who Borrows, Who Closes

Consider a function loading data and returning a data structure to another part of the program. Before implementing, establish consistent answers to these questions:

**(1) Does the function return a copy, an owned value, or a reference?** Returning a pointer to an expired local variable leaves the target invalid. Returning an owned value (such as `std::vector` by value in C++ or `Vec<T>` in Rust) lets moves or language optimizations avoid unnecessary deep copies.

**(2) Does inserting an element copy or transfer?** A task queue may **take ownership transfer** of a task's handles or buffers. Upon dequeue, release responsibility can **transfer to the worker**. If the API only receives a reference, it needs assurance the reference stays valid until the task completes.

**(3) Who closes resources on error?** When a function opens a file and allocates a buffer, then parsing fails, it must close the file and free the buffer. RAII, context managers, and `try/finally` bind cleanup to program exit paths.

```python
def load_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        if not line:
            raise ValueError("File has no data")
        return line.rstrip("\n")

# Whether reading succeeds or raises ValueError, stream is closed.
```

**(4) Does removing from a structure imply destroying the object?** Deleting an entry from a Python `dict` only drops one reference held by the `dict`; the object can live on if referenced elsewhere. Conversely, removing a `unique_ptr` from an owning collection in C++ can destroy the target when the sole owner disappears. Two APIs both named “remove” can have different lifetime effects.

**(5) Can handed-out references expire?** If a hash table or vector resizes, element addresses may no longer be stable. If a node is deleted, its ID or handle should have a way to detect **invalidation**, such as existence checks or indices paired with a *generation* in designs needing stale-handle detection.

**(6) Who owns memory when multiple objects point to each other?** If every edge has strong ownership, cycles can retain resources indefinitely under reference counting. If no edge owns, a centralized owner and safeguards against accessing deleted objects are needed.

### Design Example: Cache Storing Large Objects

Suppose a cache holds image-processing results. The cache **owns the stored data**, while users may receive copies, handles, or references depending on design:

- Returning a **copy** clarifies ownership yet costs time and memory proportional to data size.
- Returning a **temporary reference** avoids copying yet requires ensuring the cache does not evict or move the object while the user accesses it.
- Returning a **shared-ownership object** lets users keep data after cache eviction, yet may keep large memory alive longer than planned.

An **LRU** policy only chooses *which item to evict from the cache*; the **ownership** policy decides *whether data is actually freed immediately upon eviction*. Both mechanisms solve different problems and must be designed together.

## 12. Applied Scenarios and Hints

**Scenario A — Dynamic Arrays and References.** You hold a reference to the first element of a vector, then append many elements. What can happen?

**Hint:** If the vector reallocates its storage, references to elements in the old region can become invalid. Do not use that reference after potential reallocation; one can store an **index** and re-access through the valid vector, provided the element still exists.

**Scenario B — Deleting a List Node.** Two components hold pointers to the same node, yet the list deletes that node. What rules are needed?

**Hint:** Separate the node owner from pointer borrowers; forbid borrowers from accessing after node destruction. Establish handle invalidation procedures, or shared ownership if the element must outlive removal from the list.

**Scenario C — Cycles in a Graph.** Vertex A holds a `shared_ptr` to B and B holds a `shared_ptr` to A. When all external references are dropped, why can both objects persist?

**Hint:** Each object is still kept alive by the other via strong ownership, so counts do not reach 0. Consider `weak_ptr`, a central owner set, or IDs instead of strong ownership along every edge.

**Scenario D — Files in a Loop.** A program reads tens of thousands of files and relies solely on the garbage collector to close file objects. What can go wrong?

**Hint:** Too many file handles may remain open, exhausting OS resources; garbage collection timing is not guaranteed. Use `with` or explicit closing after each read.

**Scenario E — Task Queue.** A producer pushes a buffer into a queue; a consumer pops and processes it. Who frees the buffer if the consumer hits an error midway?

**Hint:** Design ownership transfer with the task, so the consumer holds a managing object that releases automatically upon leaving scope. If the queue is destroyed with unprocessed items, clearly define how pending tasks are torn down.

## 13. Checklist When Implementing Data Structures

Before finalizing a dynamic array, linked list, tree, heap, queue, or graph, verify:

1. **Owners:** Does every memory region or resource have a clear owner? Could two components both think they must free it?
2. **Lifetimes:** Which operations can invalidate pointers, references, or iterators? Is that reflected in the API contract?
3. **Error paths:** If a second allocation or operation fails, are resources from the first operation released?
4. **Cyclic relationships:** Do trees/graphs have back-pointers or strong ownership cycles? If so, what reclaims them?
5. **Copying and moving:** Does passing values clone large buffers or move handles? Are costs and ownership consequences clear?
6. **Closing resources:** Are files, sockets, mutexes, connections, or devices released when needed rather than waiting on GC?
7. **Complexity:** Have you accounted for destroying `n` elements, resizing regions, batch freeing, and peak memory?
8. **Verification:** Have you tested empty state, single element, head/tail deletion, full clearing, allocation failure, repeated operations, and mid-operation interruption?

## 14. Summary

**Ownership** answers *who is responsible*; **lifetime** answers *how long an object remains valid*; **resource release** answers *how resources are returned upon termination*. These three aspects are tightly coupled with **memory representation**, **data structure invariants**, and **operation costs**.

C offers manual memory control yet demands strict ownership contracts; C++ provides RAII and owning pointer types; Rust checks many ownership/borrowing rules at compile time; Python manages memory automatically yet still requires timely closing of external resources. No single mechanism solves everything: choose management approaches suited to the language, structure type, update frequency, sharing level, and safety requirements.

When designing arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graphs, make a habit of establishing **owners**, **non-owning references**, **transfer points**, **invalidation points**, and **cleanup costs** from the start. That is the foundation for creating data structures that are algorithmically correct as well as safe and sustainable in operation.
