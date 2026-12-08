# Values, Addresses, Pointers, References, and Indirection

Two data structures can contain the exact same set of values yet differ dramatically in how those values are placed in memory and how a program reaches them. An **array** typically stores elements contiguously for indexed access; a **linked list** connects nodes with pointers or references; a **tree** links parent nodes to child nodes; a **graph** stores relationships between vertices. Understanding **values, addresses, pointers, references, and indirection** explains why operations on these structures have different costs and why a seemingly simple operation can cause memory bugs.

This lesson belongs to the **Memory and Representation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, while examining invariants, operations, time complexity, and memory complexity to select suitable structures. Examples use C to observe addresses and pointers, C++ to distinguish references, and Python to understand names pointing to the same object. Languages have different memory models; rules from one language must not be automatically transferred to another.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **the value of an object**, **the address of an object**, **a pointer value**, and **the object pointed to by a pointer**.
2. Read basic expressions `&x`, `p`, `*p`, and `&p` in C/C++; explain single-level and multi-level indirection.
3. Compare **C/C++ pointers**, **C++ references**, and **Python object references** without confusing them as the same mechanism.
4. Identify aliasing, in-place mutation, reference rebinding, object lifetimes, dangling pointers, and memory-safety invariants.
5. Relate representation to the operations and costs of arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs.
6. Explain the difference between Big-O complexity and practical memory performance such as data locality and the number of indirect accesses.

## 2. From Values to Addresses: A Minimal Model

### 2.1. What Is a Value?

A **value** is the content that an expression or an object represents at a point in time. In C:

~~~c
int x = 42;
int y = x;

y = 99;
/* x is still 42; y is 99. */
~~~

Here `x` and `y` are two distinct `int` objects, even though `y` initially receives a copy of `x`'s value. Assigning `y = 99` does not modify `x`.

One must distinguish a **value** from the **object storing the value**. An object has an identity in the program, a lifetime, and—for ordinary addressable C objects—a storage location. Two objects can hold equal values yet still be two different objects.

### 2.2. What Is an Address?

A **memory address** identifies where an object can be accessed in a program's memory model. On modern operating systems, an address seen by a process is typically a **virtual address** mapped by the OS and hardware; it should not be interpreted as a fixed physical memory cell number.

In C, the `&` operator takes the address of an eligible object:

~~~c
#include <stdio.h>

int main(void) {
    int x = 42;
    printf("Gia tri x: %d\n", x);
    printf("Dia chi x: %p\n", (void *)&x);
    return 0;
}
~~~

The printed address varies by system, run, and compilation settings. The expression `&x` has type `int *` — a pointer value capable of pointing to an `int`. The `%p` format specifier requires a `void *` argument, so the example casts to `(void *)`.

The illustration below uses **hypothetical addresses only**:

~~~text
Virtual address    Object content
0x1000             x: 42                 (type int)
0x2000             p: 0x1000             (type int *)

p holds the address value of x.
The variable p itself also occupies storage at address 0x2000.

p  ───────────────>  x
[0x1000]              [42]
~~~

The diagram only illustrates relationships; it does **not** claim that `int` or a pointer has a fixed size, nor that two objects must be placed at these specific addresses.

### 2.3. Value, Location, and Identity Are Not Equivalent

Three different questions:

- **Value:** What is `x` equal to right now?
- **Location:** Where is `x` stored in the memory model?
- **Identity:** Is `x` the very same object that another reference or pointer is referring to?

In data structures, an **identifier key** like `student_id` is not a memory address. An ID can be saved to disk, sent over a network, and reused across runs; whereas an address generally only has meaning within a specific address space and lifetime. An object can be copied or moved to another memory region while keeping the same domain ID.

## 3. Pointers in C: A Value Pointing to an Object

### 3.1. Declaration, Address-Of, and Dereferencing

A **pointer** is a value of a pointer type used to represent an appropriate address/target. A pointer variable **is also an object**, so it can itself have its own address.

~~~c
#include <assert.h>

int main(void) {
    int x = 42;
    int *p = &x;       /* p stores the address of x */

    assert(*p == 42);  /* *p reads the object that p points to */
    *p = 50;           /* writes indirectly into x */
    assert(x == 50);

    int **pp = &p;     /* pp points to pointer variable p */
    assert(**pp == 50);

    return 0;
}
~~~

Four expressions to understand accurately:

| Expression | Role | When `int x = 42; int *p = &x;` |
| --- | --- | --- |
| `x` | Reads the value of object `x` | `42` |
| `&x` | Takes the address of object `x` | A value of type `int *` |
| `p` | Reads **the value of pointer variable `p`** | Same address as `&x` |
| `*p` | Accesses **the object at the target** | Reads/writes object `x` |
| `&p` | Takes the address **of variable `p` itself** | A value of type `int **`, distinct from `&x` |

The `*` symbol serves two roles depending on position: in a declaration `int *p`, it declares `p` as a pointer to `int`; in an expression `*p`, it **dereferences** to access the target. The `&` operator in `&x` takes the address; C++ also has `&` syntax for declaring references (examined later).

### 3.2. Why Is It Called “Indirection”?

Reading `x` directly refers to the object by name. Reading `*p` means:

1. Fetch the pointer value `p`.
2. Use that value to locate the target object.
3. Read or write the target object.

This is **one level of indirection**. `int **pp` can hold the address of a pointer variable; `**pp` is **two levels of indirection**.

~~~text
pp                 p                  x
[address of p] --> [address of x] --> [50]

*pp is object p (value: address of x).
**pp is object x (value: 50).
~~~

With more levels of indirection, it becomes increasingly important to clarify **who owns the object, whether the target is still alive, and whether the target can change**. Multiple levels do not automatically turn Big-O into O(n), but they can make memory-level access patterns harder to predict.

### 3.3. Copying a Pointer Differs from Copying an Object

~~~c
#include <assert.h>

int main(void) {
    int a = 10;
    int b = a;      /* Copies the int value */
    int *p = &a;
    int *q = p;     /* Copies the pointer value, does not copy a */

    b = 20;
    assert(a == 10);

    *q = 30;
    assert(a == 30);
    assert(*p == 30);

    int c = 40;
    q = &c;         /* Changes target of q; p still points to a */
    *q = 50;
    assert(c == 50 && a == 30);

    return 0;
}
~~~

Initially `p` and `q` are **two different pointer variables** that **point to the same object**. Having two paths to access the same object is called **aliasing** (an alias). Executing `q = &c` changes the pointer value of `q`; it does not alter `p` itself or relocate object `a`.

### 3.4. Null Pointers and Valid Dereferencing Conditions

A pointer can hold a **null value**, indicating it points to no object or function; C commonly uses `NULL`, and modern C++ uses `nullptr`.

~~~c
#include <stddef.h>

int read_or_default(const int *p, int fallback) {
    if (p == NULL) {
        return fallback;
    }
    return *p;
}
~~~

**Never dereference a null pointer.** Before using `*p`, ensure `p` actually points to a live object with the appropriate type and access permissions. Checking `p != NULL` is **necessary but not sufficient**: a non-null pointer can still be dangling, uninitialized, or out of valid bounds.

An uninitialized pointer does not “automatically point to null”:

~~~c
/* Buggy example: DO NOT execute. */
void invalid_example(void) {
    int *p;     /* Uninitialized, indeterminate value */
    *p = 5;     /* Undefined behavior */
}
~~~

## 4. References: Same Name, Different Semantics Across Languages

### 4.1. A C++ Reference Is an Alias for an Object

In C++, the declaration `T&` creates an **lvalue reference**. It must be initialized with a suitable object, and thereafter the reference name serves as another name for that object.

~~~cpp
#include <cassert>

int main() {
    int x = 10;
    int& ref = x;       // ref is an alias for x.
    int* ptr = &x;      // ptr stores the address of x.

    ref = 20;           // Writes to x.
    assert(x == 20);

    int y = 30;
    ref = y;            // ASSIGNS VALUE 30 to x; does not rebind ref.
    ptr = &y;           // Changes target of pointer ptr.

    assert(x == 30);
    assert(*ptr == 30);
    assert(&ref == &x);

    return 0;
}
~~~

Key differences:

| Aspect | C++ Pointer `T*` | C++ Lvalue Reference `T&` |
| --- | --- | --- |
| Usage | Usually needs `*p` or `p->field` to access target | Uses `ref` name as an alias for the object |
| Initialization | Can be set to `nullptr` | Must bind to a valid target at initialization |
| Rebinding | Can be assigned another address, unless the pointer itself is const | Cannot be “rebound” after initialization |
| Valid null value | Yes | No valid null reference in well-formed C++ programs |
| Machine implementation | Usually stores an address somewhere | May use an address mechanism underneath, but the language **does not require** it to be a separate pointer variable |

**Pitfall to avoid:** writing `ref = y` and thinking the reference switches to `y`. That is an assignment to the referenced object `x`.

C++ also has **rvalue references** `T&&` for semantics like moving resources (move semantics); that is a different topic from the lvalue reference `T&` used here to explain aliasing.

### 4.2. Object References in Python: Names Bound to Objects

Python allows multiple names to reference the same object. Assigning another name to an existing object **does not automatically copy the object**.

~~~python
a = [10, 20]
b = a              # Both reference the same list.

b.append(30)
assert a == [10, 20, 30]
assert a is b      # Checks if it is the exact same object.

b = [40, 50]       # b is rebound to a different list.
assert a == [10, 20, 30]
assert b == [40, 50]
assert a is not b
~~~

This is Python's **name-to-object binding semantics**. Python has no C-style pointer syntax for users to arbitrarily take addresses and dereference them. The `id(obj)` function returns an object identifier valid during its lifetime; one **must not assume** `id` is always a memory address across all Python implementations.

With **immutable** objects like `int` or `str`, operations that look like “modifying” usually create or bind the name to a different object value:

~~~python
x = 10
y = x

y += 1
assert x == 10
assert y == 11
~~~

The lesson here is not “Python passes everything by C++ reference.” In Python, a function receives object references bound to local parameter names: mutating a **mutable object** makes the change visible to all names referencing it; rebinding the parameter name does not rebind the caller's name.

~~~python
def mutate(items):
    items.append("B")    # Mutates the passed-in object.

def rebind(items):
    items = ["X"]        # Only rebinds the local name.
    return items

data = ["A"]
mutate(data)
assert data == ["A", "B"]

other = rebind(data)
assert data == ["A", "B"]
assert other == ["X"]
~~~

In Java, primitive variables like `int` hold primitive values, while object variables hold reference values. **Arguments are still passed by value**: when an argument is an object reference, the reference value is copied into the parameter. This is why a method can mutate fields of the received object, yet reassigning the parameter to a new object does not alter the variable in the caller.

### 4.3. Value Equality Differs from Same Identity

- **Value equality**: the contents or defined comparison relation are equal.
- **Same object (identity)**: two names/references denote the exact same entity.

In Python, `==` generally checks value equality as defined by the type, whereas `is` checks object identity. Two lists with identical elements can satisfy `==` without `is`:

~~~python
left = [1, 2]
right = [1, 2]

assert left == right
assert left is not right
~~~

In C/C++, comparing two values or two pointers has its own rules; for instance, `p == q` compares pointer values, not automatically the contents of `*p` and `*q`.

## 5. How Does Indirection Appear in Data Structures?

**Indirection** is reaching data through an intermediate layer: an address, pointer, reference, index, ID, or lookup table. These mechanisms **are not semantically identical**. An array index is an integer, an ID might be a string, and a pointer is an address-typed value; all of them can act as a “path” to data.

### 5.1. Direct Access via Array Indexing

Elements of a C array with a fixed element type are laid out contiguously. With `int a[4]`, the access `a[i]` has semantics equivalent to `*(a + i)` when `i` is within valid bounds:

~~~c
#include <assert.h>

int main(void) {
    int a[4] = {5, 10, 15, 20};

    assert(a[2] == 15);
    assert(*(a + 2) == 15);
    assert(&a[2] == a + 2);

    return 0;
}
~~~

The processor can compute the address from **address of the first element + index × element size**. Thus accessing the `i`-th element is **O(1)** under the standard operation analysis model.

One must not access `a[4]` in the array above: valid indices are 0 through 3. C permits forming a pointer **one element past the end of the array** in certain valid calculations/comparisons, but it **must not** be dereferenced as a real element.

An important C detail: an array name in **many expressions** decays into a pointer to its first element, yet the array itself **is not a reassignable pointer variable**. For example, `sizeof a` yields the size of the entire array (in bytes) where `a` is still an array, not the size of a pointer.

### 5.2. Linked Lists: Following the Next Pointer

Each node in a linked list holds data and a link to another node:

~~~text
head
 |
 v
[10 | next] ───> [20 | next] ───> [30 | NULL]
~~~

A C example illustrating a list **without dynamic allocation** to separate the concept of linking from `malloc`:

~~~c
#include <assert.h>
#include <stddef.h>

struct Node {
    int value;
    struct Node *next;
};

int main(void) {
    struct Node third = {30, NULL};
    struct Node second = {20, &third};
    struct Node first = {10, &second};
    struct Node *head = &first;

    int sum = 0;
    for (struct Node *current = head;
         current != NULL;
         current = current->next) {
        sum += current->value;
    }

    assert(sum == 60);
    return 0;
}
~~~

`current->value` is shorthand for `(*current).value`. Each step `current = current->next` follows one link. To reach the node at position `i`, we typically must follow `i` links from `head`: **O(i)**, and **O(n)** in the worst case. Meanwhile, if we **already have a pointer to the node to insert after**, updating the required links can be just O(1).

Acyclic singly linked list invariants typically include: `head` is either null or points to a valid node; every `next` points to a valid live node or null; no cycles exist if the structure requires terminating at null. If these conditions are violated, traversal may go astray, loop infinitely, or touch invalid memory.

### 5.3. Indirection Does Not Require Pointers

A linked list can also be stored using an **array of nodes and indices**:

~~~text
index  value  next_index
  0     10        2
  1     30       -1
  2     20        1

head_index = 0
Traversal path: 0 -> 2 -> 1 -> -1
~~~

Here `next_index` is not a machine pointer; it is an **index** interpreted relative to a specific node table. This approach can be useful when serializing data, transmitting over a network, or avoiding addresses that lose meaning after reloading. Nevertheless, each access still follows a logical link to reach the next node.

Similarly, a **hash table** uses a hash function and slot/bucket position to lead to a record; a **graph** can store vertex IDs in adjacency lists instead of holding pointers to vertex objects. The concept of “indirection” is broader than C's `*` syntax.

## 6. Object Lifetimes and Storage Regions

### 6.1. Automatic and Dynamic Allocation

A regular local C variable has **automatic storage duration**: the object exists within the execution scope associated with its block. Machines commonly implement these objects on the **call stack**, though the language standard does not force every local variable into a hardware region called a stack.

`malloc` allocates a **dynamic** block of storage and returns a pointer to that memory region, or `NULL` on failure:

~~~c
#include <assert.h>
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 1;
    }

    *p = 123;
    assert(*p == 123);

    free(p);    /* Ends the lifetime of the dynamic storage. */
    p = NULL;   /* Avoids accidentally reusing it through p itself. */

    return 0;
}
~~~

`malloc(sizeof *p)` uses the size of the type `p` points to; this idiom reduces the risk of a size mismatch if `p`'s type changes. Memory from `malloc` is **uninitialized with respect to desired values**, so the example assigns `*p = 123` before reading.

**Stack and heap here are storage management concepts**, not to be confused with the two data structures also named **stack (LIFO)** and **binary heap (priority queue)**:

| Term | Meaning in Data Structures | Meaning in Storage Management |
| --- | --- | --- |
| **Stack** | LIFO structure: push/pop | “Call stack” typically holds call frames, local variables, and function state |
| **Heap** | Structure satisfying parent–child priority invariant | “Heap memory” typically denotes dynamically allocated memory via an allocator |

A binary heap can be stored compactly in an array; that array can be a dynamically allocated object. Sharing the same name does **not** mean the binary heap structure is created directly by the heap memory allocator algorithm.

### 6.2. Dangling Pointers, Use-After-Free, and Leaks

A **dangling pointer** is a pointer that once targeted an object whose lifetime has ended. The target's expiration does not automatically turn all pointers referencing it into null.

~~~c
/* Buggy example: DO NOT execute. */
#include <stdlib.h>

void wrong(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;

    int *alias = p;
    free(p);

    /* *alias = 7; */  /* Use after free: undefined behavior. */
    /* free(alias); */ /* Double free on same region: invalid. */
}
~~~

Setting `p = NULL` after `free(p)` only prevents misuse **through `p`**; it **cannot fix** `alias` copied earlier. Another situation is returning the address of a local variable whose lifetime has ended:

~~~c
/* Buggy example: DO NOT execute. */
int *bad_address(void) {
    int local = 5;
    return &local;   /* Pointer to local becomes dangling when function returns. */
}
~~~

With dynamically allocated objects, forgetting to call `free` when no way remains to use or reclaim the region can cause a **memory leak**. In languages with a **garbage collector**, programs usually do not call `free` per object, yet retaining unnecessary references can still keep data occupying memory.

In modern C++, automatic lifetime management mechanisms such as `std::vector`, `std::string`, `std::unique_ptr`, and RAII (tying resource release to the managing object's lifetime) are preferred:

~~~cpp
#include <cassert>
#include <memory>

struct Node {
    int value;
};

int main() {
    auto node = std::make_unique<Node>();
    node->value = 42;
    assert(node->value == 42);
    // When node's lifetime ends, memory owned by unique_ptr is reclaimed.
}
~~~

The example above illustrates a single sole owner. If multiple objects need shared ownership, one must choose an appropriate mechanism and watch for ownership cycles, rather than just copying raw pointers.

### 6.3. Object Relocation and Pointer Invalidation

Not every once-valid pointer remains valid if the containing data structure changes. For instance, `std::vector` can **reallocate** when growing its capacity, invalidating pointers, references, and iterators to old elements:

~~~cpp
#include <vector>

int main() {
    std::vector<int> values = {1, 2, 3};
    int* first = &values[0];

    values.push_back(4);
    // After push_back, do not assume first is still valid:
    // vector may have reallocated its storage.
    // Do not use *first unless validity conditions are guaranteed.
}
~~~

This is an example of **container invariants** affecting the **lifetime of indirect accesses**. Other structures have different pointer/iterator invalidation rules; one must read the contract of that specific structure. For example, a positional index after inserting at the front of a list may still be in range yet refer to a different element than before.

## 7. Shallow Copy, Deep Copy, and Mutation Through Aliases

When an object contains **references to other objects**, copying the outer structure does not necessarily copy every inner object.

~~~python
import copy

original = [[1, 2], [3, 4]]
shallow = original.copy()       # New outer list, inner lists are shared.
deep = copy.deepcopy(original)  # Recursively copies eligible objects.

shallow[0].append(99)

assert original[0] == [1, 2, 99]
assert deep[0] == [1, 2]
assert shallow is not original
assert shallow[0] is original[0]
~~~

- **Shallow copy**: creates a new outer container, but may retain references to the same component objects.
- **Deep copy**: attempts to create copies of referenced objects according to the deep copy operation's rules; typically costs more time and memory, and must handle shared references and cycles.
- **Intentional sharing**: sometimes multiple structures need to point to a single record to avoid copying; safe mutation rules are then required.

For example, a map `id -> record` and an array `display_order` containing IDs can reference a shared record. Copying the entire record everywhere is unnecessary, but removing an ID must update both the map and the ordering structure.

In C, copying a `struct` containing a pointer field **copies that pointer value**; it does not automatically allocate a copy of the memory the pointer points to. This is especially important when designing “who has the right to call `free`?” for data nodes.

## 8. How Data Representation Affects Time and Memory

### 8.1. Algorithmic Step Count Is Not the Whole Cost

Consider reading 1 million elements:

- With a contiguous array, the loop can read nearby memory locations sequentially. The CPU can typically leverage **cache lines** and prefetching.
- With a linked list, the next node can be located far away; the program often must read `next` before knowing which address to read next. That is **pointer chasing** — following a chain of dependent pointers.
- With trees or graphs, following edges can cause many non-contiguous memory accesses depending on how nodes and data are organized.

Both array traversal and linked list traversal of `n` elements can be **O(n)**, yet actual execution times differ considerably due to data locality, memory stalls, allocation overhead, and metadata size.

**There is no absolute rule** that every indirect access is slower than direct access; JITs, compiler optimizations, data sizes, caches, and specific layouts can change the outcome. Big-O describes growth with input size under a cost model's assumptions, not the number of nanoseconds per access.

### 8.2. Every Link Has a Cost

Suppose a singly linked list node holds an integer and a pointer:

~~~c
struct Node {
    int value;
    struct Node *next;
};
~~~

`sizeof(struct Node)` gives the total bytes of the struct on a **specific compilation environment**, which may include padding bytes to satisfy alignment. One should not always assume `sizeof(Node) = sizeof(int) + sizeof(pointer)` because padding can make the actual size larger. If each node is allocated individually, allocator overhead must also be factored in.

An **array of integers** avoids storing a `next` pointer for each element. An **array of pointers to objects**, by contrast, stores pointer values contiguously while the **target objects** may be scattered; one must distinguish “pointers lying contiguously” from “target data lying contiguously.”

### 8.3. Comparison Across Data Structures

| Structure | Common Representation / Indirection | Key Consequence |
| --- | --- | --- |
| **Array** | Contiguous homogeneous elements; accessed via index/offset | `a[i]` access is O(1); front/middle insertion typically shifts elements O(n) |
| **Linked List** | Each node holds a pointer/reference to the next node | Traversing to the `i`-th node is O(i); inserting given a node can be O(1); adds link overhead |
| **Stack** | Dynamic array or linked nodes | Appropriate push/pop at top is O(1) or amortized O(1); LIFO is the order invariant |
| **Queue** | Circular array or deque, sometimes linked list | Enqueue/dequeue typically O(1) with suitable representation; FIFO is the invariant |
| **Hash Table** | Array of slots/buckets; may hold pointers to nodes or inline records | Expected O(1) key lookup, though collisions, resizing, and layout affect latency and memory |
| **Search Tree** | Nodes holding left/right links or child indices | Operations O(h), where `h` is tree height; if balanced, `h = O(log n)` |
| **Binary Heap** | Typically an array, children at `2i+1` and `2i+2` | Does not require parent–child pointers; peek O(1), insert/extract extreme O(log n) |
| **Graph** | Adjacency list of IDs/indices/references, or adjacency matrix | Adjacency list O(V+E) memory; adjacency matrix O(V²); traversal depends on vertices and edges |

Notation: `n` is element count, `h` is tree height, `V` is vertex count, `E` is edge count. The costs above apply to typical implementations under the stated conditions, not invariant properties of every library.

### 8.4. When Pointers Are Unneeded Despite Representing Relationships

A **binary heap** is a good example: parent–child nodes have a logical relationship, yet an array representation allows computing child indices:

~~~text
Index:            0    1    2    3    4    5
Min-heap values:  2    5    8    9    7   10

Parent i       -> left child 2i + 1, right child 2i + 2
Child at i>0   -> parent (i - 1) // 2
~~~

There is no need to store a `left` pointer and a `right` pointer for every node. The heap invariant is **the parent's priority value ≤ each child's priority value**, while the array representation is an implementation choice that reduces metadata and improves locality.

**Search trees** are different: if arbitrary node insertions/deletions with flexible branching shapes are needed, node links or node indices fit better than a heap array with rigid positional formulas. Choose the representation based on operations, not merely on the data being “tree-shaped.”

## 9. Function Calls: Pass-by-Value, Target Mutation, and Rebinding

### 9.1. C Always Passes Arguments by Value

In C, even when a parameter is a pointer, the function receives a **copy of the pointer value**:

~~~c
#include <assert.h>

void increment_copy(int n) {
    n = n + 1;        /* Only modifies the local parameter. */
}

void increment_target(int *p) {
    if (p != NULL) {
        *p = *p + 1;  /* Modifies the object p points to. */
    }
}

void rebind_local(int *p, int *other) {
    p = other;        /* Only modifies the local pointer copy. */
    (void)p;
}

int main(void) {
    int x = 10, y = 100;
    int *ptr = &x;

    increment_copy(x);
    assert(x == 10);

    increment_target(ptr);
    assert(x == 11);

    rebind_local(ptr, &y);
    assert(ptr == &x);   /* ptr in caller is unchanged. */

    return 0;
}
~~~

For a C function to change **the caller's pointer variable itself**, one can pass the address of the pointer, i.e., `T **`, or design the function to return the new pointer. That is why understanding `p`, `*p`, and `&p` clearly is essential before writing functions that manipulate linked lists.

### 9.2. C++ Has Reference Parameters

~~~cpp
#include <cassert>

void increment(int& value) {
    ++value;
}

int main() {
    int x = 10;
    increment(x);
    assert(x == 11);
}
~~~

In C++, `int& value` is a reference to the object at the call site. For read-only parameters, `const T&` typically avoids copying a large object while preventing modification through that reference; the appropriate choice also depends on `T`'s type, lifetime, and copy cost.

One must not infer that `const T&` guarantees the **entire** object cannot be modified elsewhere: another non-const alias can still modify an object that was not originally const. This is an issue of **sharing and mutability permissions**, not just parameter syntax.

## 10. Invariants to Protect When Using Indirection

A linked structure functions correctly when rules concerning target objects are consistently upheld:

1. **Validity:** every pointer to be dereferenced points to a live object within permitted access bounds.
2. **Type and access rights:** reads/writes match the object's type and the language's `const`/mutability constraints.
3. **Ownership:** it is clear who is responsible for freeing dynamic memory and who merely borrows a reference.
4. **Alias synchronization:** if multiple structures refer to the same object, updating or deleting does not leave invalid links or indices behind.
5. **Structural shape:** acyclic lists must terminate at null; trees must preserve parent–child relationships and search/balance invariants; heaps maintain priority conditions; graphs store edge directions accurately.
6. **Validity on resize:** insertions, deletions, or reallocations can invalidate old pointers, references, iterators, and indices or alter their meaning.
7. **No out-of-bounds access:** an array of `n` elements only allows accessing valid indices, even if pointer arithmetic produces an out-of-range value.
8. **Keys and IDs are not addresses:** if data needs to be persisted or sent across processes, represent links with well-defined IDs/offsets; do not save raw process addresses expecting them to remain usable in a later run.

Invariants are not mere formulas on paper; they are conditions that must hold **before and after every operation** that inserts, deletes, joins, updates, or moves data.

## 11. Common Mental Bugs and How to Fix Them

**“A pointer is the object it points to.”** Incorrect. A pointer has its **own value** (typically representing a target), while the target object has its **own value**. `p = &y` changes the pointer's target; `*p = 7` writes to the target.

**“An address is a stable ID for data.”** An address is meaningful within a certain environment/lifetime and can change upon reallocation. For domain records, use an appropriate identifier key.

**“Two equal pointers mean two copies of data.”** Two pointer values can point to **one** object; mutating via one alias modifies the shared object.

**“Copying a variable always copies all nested data underneath.”** In C, copying a struct containing a pointer does not copy the pointed-to memory. In Python, name assignment does not copy the object; shallow copy can still share child objects.

**“Python references are just C++ references.”** Python binds names to objects and allows rebinding names; a C++ lvalue reference is an initialized alias that cannot be rebound. C and Java also have their own argument-passing rules.

**“A non-null pointer is definitely safe.”** A non-null pointer can still be dangling, uninitialized, out of bounds, or fail access conditions.

**“Freeing through `p` automatically turns all aliases to null.”** No. Other pointer copies do not automatically know that the memory region's lifetime has ended.

**“Every O(1) access is equally fast.”** Array indexing and hash table key lookup can both be O(1) under suitable conditions, yet lookup steps, collisions, locality, and allocation make real costs differ.

## 12. Guided Practice Exercises

### Exercise 1. Distinguishing `p`, `*p`, `&p`

Given the C code:

~~~c
int a = 5;
int b = 8;
int *p = &a;
int *q = p;
*q = 10;
p = &b;
*p = 12;
~~~

Answer: what are the final values of `a`, `b`, `*p`, and `*q`? What object does `&p` point to?

**Self-check hint:** `q` holds `a`'s address when assigned from `p`; rebinding `p` does not rebind `q`. **Answer:** `a = 10`, `b = 12`, `*p = 12`, `*q = 10`; `&p` is the address of pointer variable `p` itself.

### Exercise 2. Predicting Aliasing Results in Python

~~~python
numbers = [1]
first = numbers
second = numbers.copy()

first.append(2)
second.append(3)
~~~

State the final `numbers`, `first`, and `second`, and identify which pair refers to the same object.

**Answer:** `numbers == [1, 2]`, `first == [1, 2]`, `second == [1, 3]`; `first is numbers` is `True`, `second is numbers` is `False`.

### Exercise 3. Choosing Representations for a Task List

There are `n` tasks; frequent operations are (a) reading the `i`-th task, (b) finding a task by ID, (c) retrieving the earliest arrived task, and (d) retrieving the highest priority task. Should a single singly linked list be used for all four?

**Hint:** no single representation is simultaneously optimal for all four operations. An array suits indexed access; a map suits ID lookup; a queue maintains FIFO; a heap serves priority. If combining them, specify how canceling or updating a task synchronizes the structures.

### Exercise 4. Why Does a Heap Have Parent–Child Relationships Without Pointers?

Consider a binary heap stored in array `[2, 5, 8, 9, 7, 10]`. Which children does the node at index 1 have? Why are `left` and `right` fields unnecessary?

**Answer:** the left child is at index `2 × 1 + 1 = 3` (value 9), and the right child is at index `2 × 1 + 2 = 4` (value 7). Child positions are determined by formulas, so relationships can be interpreted via **indices**, avoiding two pointer fields per node.

### Exercise 5. Spotting Lifetime Bugs Before Running

~~~c
/* Buggy code for analysis, do not execute. */
int *p = malloc(sizeof *p);
if (p != NULL) {
    int *q = p;
    *p = 3;
    free(p);
    /* printf("%d", *q); */
}
~~~

Is the commented line safe if `q != NULL`? Suggest a design fix.

**Answer:** no. After `free(p)`, `q` is a dangling alias; checking `q != NULL` does not prove the target is still alive. Only read `*q` before freeing, or designate a single owner responsible for keeping the memory alive until all users are finished; avoid aliases used past the lifetime.

### Exercise 6. Trade-off Between Links and Locality

Two ways to store `n` nodes:
- (A) an array containing `n` contiguous records;
- (B) `n` linked nodes, each allocated individually, holding `next`.

If both traverse all `n` nodes in O(n), why can A be faster? In what situation does B still have an advantage?

**Hint:** A typically utilizes cache and does not need to read `next` to find the next position; B can insert/delete at a position **where a reference to the appropriate node is already held** by changing links, without shifting all elements of an array.

## 13. Summary

**Value** answers “what is the data”; **address** answers “where does the object reside in the memory model”; **pointer** holds information about the target; **reference** provides access to an object through another name/mechanism depending on the language; **indirection** means reaching data via pointers, references, indices, or IDs.

When reading or designing data structures, ask three groups of questions simultaneously:

1. **Representation:** does data reside contiguously, connected by links, or accessed via an index/key table?
2. **Correctness:** where does each link point, is the target still alive, who owns it, and what conditions must hold after an update?
3. **Performance:** how many steps does the operation take in Big-O, how much extra memory is required, and are the steps contiguous in cache or chasing multiple indirections?

The same dataset can admit multiple representations. A good choice is one that supports the dominant operations, protects invariants, and has time/memory costs suited to the problem.
