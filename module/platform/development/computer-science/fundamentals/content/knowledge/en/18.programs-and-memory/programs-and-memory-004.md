# Heap, Dynamic Allocation, and Lifetimes Beyond a Function Call

A function creates a list of students and returns that list to its caller. After the creator function finishes, **does the list still exist?** If so, where is it stored, who is responsible for freeing its memory, and what happens when multiple places reference the list? This seemingly simple question leads to three core topics: **dynamic allocation**, **the heap memory region**, and **object lifetime**.

In C, returning a pointer to an automatic local variable can cause the program to read memory whose lifetime has ended; yet returning a pointer to memory successfully allocated by `malloc` can be valid if the caller is responsible for `free`ing it. In Python, a function can return a `list` or create a **closure** holding state after the call finishes. In C++ and Rust, RAII and ownership mechanisms help specify clearly who manages resources. The difference is not merely "which language uses the heap," but **how the language, runtime, and program determine data lifecycles**.

This lesson belongs to the **Programs and Memory** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its content connects information representation, algorithmic thinking, data structures, complexity, and correctness with how programs operate on operating systems, networks, databases, and real-world applications.

## Learning objectives

After this lesson, you can:

1. Distinguish the **call stack**, **dynamic allocation region (heap)**, **static storage region**, and objects with different lifetimes.
2. Explain why **name visibility** (*scope*) does not equate to **object lifetime** (*lifetime*).
3. Determine when data **can continue existing after the function that created it returns** and the conditions for safe continued access.
4. Read reference/pointer diagrams and identify **owner**, **alias**, **reachable**, **dangling reference**, and **memory leak**.
5. Write C code with `malloc`/`calloc`/`realloc`/`free` including error checks and avoiding returning pointers to expired objects.
6. Compare manual memory management, **RAII**, smart pointers, ownership/borrowing, reference counting, and garbage collection.
7. Explain closures, returned objects, objects stored in containers, and the effects of multiple references.
8. Analyze costs of allocation, deallocation, caches, fragmentation, memory limits, and impacts on performance/stability.
9. Identify **use-after-free**, **double-free**, **memory leak**, **dangling pointer**, **out-of-memory**, and retaining resources too long.
10. Choose appropriate lifecycle strategies for data inside a function, application cache, network request, or long-running service.

## 1. First: "heap" refers to two different concepts

The word *heap* is used in at least two contexts in computer science:

| Term | Meaning | Examples |
| --- | --- | --- |
| **Memory heap** / dynamic allocation region | Region/mechanism managing memory allocated on demand, with lifetimes not necessarily tied to a single function call | `malloc` in C, runtime-managed objects |
| **Binary heap** / heap data structure | Nearly complete binary tree typically represented as an array, satisfying parent–child priority order | `heapq`, priority queue |

The two concepts are **not equivalent**. A **binary heap** can be stored in an array placed on the stack, in static storage, or in dynamic allocation; conversely, a memory block obtained from the **memory heap** does not automatically have priority-queue properties.

In the remainder of this lesson, **heap** primarily means *memory heap* — the region or mechanism for **dynamic allocation**.

## 2. We need a memory model, but must not treat it as a mandatory physical map

A process typically has multiple kinds of storage. The diagram below is a **pedagogical model** for a typical process, not a standard address map for every OS or every runtime.

~~~mermaid
flowchart TB
    P["Process"] --> C["Machine code / execution region"]
    P --> S["Static data: global, static"]
    P --> H["Dynamic allocator: heap/allocator"]
    P --> T["Call stack: call frames"]
    P --> O["Memory mappings, libraries, and other regions"]
    T -. "May hold pointers" .-> H
    S -. "May hold pointers" .-> H
~~~

Common roles:

- **Call stack** supports function calls: return addresses, bookkeeping info, and some local data, depending on ABI, compiler, and optimizations.
- **Dynamic allocator (heap/allocator)** allocates blocks whose lifecycles are managed independently of a single call.
- **Regions with static storage duration** hold objects existing throughout program execution per language rules, such as many global and `static` variables in C.
- **Memory-mapped regions** can be used for files, libraries, shared memory, and other purposes.

On modern operating systems, addresses seen by a program typically belong to a **virtual address space**; mapping to physical RAM, memory pages, or swap is managed by the OS. Therefore a drawing with "stack on top, heap on bottom" is illustrative only.

### 2.1. Do not equate local variables with the stack

In one compiled build, a local variable may live in a stack frame; in another it may live only in a **register**, be eliminated by optimization, or be moved to another structure. Languages like Python manage frames and objects via their own runtime mechanisms.

A safer statement is:

> "Objects with **automatic storage duration** in C normally end their lifetime upon leaving their corresponding block; the program must not continue using pointers to such objects afterward."

This statement focuses on **lifecycle rules**, rather than assuming a fixed physical address.

## 3. Scope, lifetime, storage duration, and ownership differ

These terms are often used interchangeably yet describe different things.

| Concept | Question | Example |
| --- | --- | --- |
| **Scope** | Where in code can the name `x` be written/looked up? | `x` is a function's local name |
| **Lifetime** | Until when can the object/value still be validly used? | A `malloc` block remains valid until `free`d |
| **Storage duration** | Under language rules, for what duration is storage maintained for the object? | Automatic, static, allocated in C |
| **Ownership** | Who bears ultimate responsibility for freeing/managing the resource? | Caller receives pointer and must `free` it |
| **Reachability** | Is there a reference path from live roots to the object? | A list stored in a global dictionary |

**Scope does not directly dictate lifetime.** A pointer declared inside a function has scope only inside the function, yet the memory block it points to can continue existing after the function returns. Conversely, a global variable holding a pointer does not keep that block alive forever if the program has already freed it.

### 3.1. Three separate questions

For each data item, ask in order:

1. **Where is it created and held?**
2. **When does its valid existence end?**
3. **Who or what mechanism guarantees that ending safely?**

Some models use `free`, some use destructors, ownership, or a garbage collector. There is no single command that applies to every language.

## 4. First example: returning a value after a function finishes

In Python:

~~~python
def build_student_ids() -> list[str]:
    ids = ["SV001", "SV002", "SV003"]
    return ids


students = build_student_ids()
assert students == ["SV001", "SV002", "SV003"]
students.append("SV004")
assert len(students) == 4
~~~

The local name `ids` can no longer be accessed by that name from the caller after the call completes. However, **the list object** remains usable through the name `students`, because the return value establishes a valid reference path to the object.

This is a classic example of **data continuing to exist after the function call that created it**.

### 4.1. Do not describe this as "returning the whole stack frame"

A function does not need to keep the entire call frame just so the caller can use the list. A runtime may manage frames and lists via separate mechanisms. What learners need to recognize is that **the list object's lifetime is not forced to end with the local name `ids`**.

### 4.2. Why is the same question different in C?

In C, if returning **an integer value**:

~~~c
int square(int x) {
    return x * x;
}
~~~

The caller receives **the resulting value**. However, if returning an **address**, you must know which object it points to and whether that object is still alive. This boundary is what produces many severe memory bugs.

## 5. C: the mistake of returning a pointer to an automatic local variable

Example **not to use**:

~~~c
/* WRONG: for analysis only, not runnable code. */
int *bad_counter(void) {
    int value = 42;
    return &value; /* Returns address of an automatic object. */
}

/* int *p = bad_counter();
   printf("%d\n", *p);  // Must not access like this. */
~~~

`value` has **automatic storage duration**. When the function ends, `value`'s lifetime ends; the returned address no longer allows the caller to access the old object.

Even if a test program accidentally prints 42, that output **does not prove the code is valid**. Compiler optimizations, subsequent calls, or memory layout can make the bug manifest differently.

### 5.1. Distinguishing a pointer from the pointed-to object

In `int *p`, variable `p` carries a **pointer value** (a way of identifying an address). A pointer **does not itself own** memory. When analyzing safety, do not only ask "does `p` still exist?" — ask "**does the object `p` points to still have a valid lifetime?**"

A pointer can:

- Point to an existing live object.
- Equal `NULL`.
- Point one-past-the-end under C's permitted rules (but must not be dereferenced).
- Become a dangling pointer when the target object's lifetime ends.

Do not assume every address value that looks plausible is permitted to be dereferenced.

## 6. C: dynamic allocation for objects that can outlive a call

One way to create an integer value that remains valid after a function returns is **dynamic allocation** with `malloc`:

~~~c
#include <stdio.h>
#include <stdlib.h>

int *make_counter(int initial) {
    int *result = malloc(sizeof *result);
    if (result == NULL) {
        return NULL;
    }
    *result = initial;
    return result;
}

int main(void) {
    int *count = make_counter(42);
    if (count == NULL) {
        fputs("Khong du bo nho\n", stderr);
        return EXIT_FAILURE;
    }

    printf("%d\n", *count);
    *count += 1;
    printf("%d\n", *count);

    free(count);
    count = NULL;
    return EXIT_SUCCESS;
}
~~~

In the example:

1. Local variable `result` exists during the `make_counter` call.
2. `malloc(sizeof *result)` requests dynamically allocated storage enough for one `int`.
3. If allocation fails, the function returns `NULL`; the program **must not dereference** `NULL`.
4. If successful, `*result = initial` initializes the value in the newly allocated region.
5. The function returns the **pointer value**, not the stack frame.
6. The caller continues using the `int` object via `count`.
7. When no longer needed, the caller calls `free(count)` **exactly once**.

### 6.1. Lifecycle diagram

~~~mermaid
flowchart LR
    A["make_counter: name result"] --> B["malloc: int object"]
    B --> C["return: caller receives count"]
    C --> D["Caller reads/writes *count"]
    D --> E["free(count): lifetime ends"]
    E --> F["Do not dereference old aliases"]
~~~

The key point is that **a dynamically allocated block has a lifetime that does not automatically end when `make_counter` returns**. In C, absent special application-level mechanisms, the owning party must call `free` to end that allocation's lifecycle.

### 6.2. Allocation and deallocation must match properly

For the standard C allocator:

- `malloc`, `calloc`, `realloc` create or adjust storage managed by the C allocator family.
- `free` deallocates a region properly allocated and not yet freed.
- `free(NULL)` is valid and does nothing.

Never pass `free` the address of an automatic variable, an already freed address, or an address in the middle of an allocated block. Erroneous cases can produce **undefined behavior**.

## 7. Dynamic allocation: `malloc`, `calloc`, `realloc`, `free`

| C function | Typical role | Important notes |
| --- | --- | --- |
| `malloc(size)` | Request storage of `size` bytes | Initial contents are not initialized to meaningful values; must check return |
| `calloc(count, size)` | Request storage for multiple elements; initial bytes are 0 | Do not assume "all-bits-zero" equals a valid initial value for every arbitrary type |
| `realloc(ptr, new_size)` | Attempt to resize an allocated region | May change address; old pointer must not be used after a successful realloc |
| `free(ptr)` | End an appropriate allocated region | Do not reuse the old object or aliases |

### 7.1. Element count and byte count

To allocate an array of `n` integers:

\[
B=n\cdot\operatorname{sizeof}(\texttt{int}).
\]

However, multiplying in type `size_t` can **overflow** if `n` is too large. Therefore check before multiplying:

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

int *allocate_ints(size_t n) {
    if (n == 0 || n > SIZE_MAX / sizeof(int)) {
        return NULL;
    }
    int *values = malloc(n * sizeof *values);
    return values; /* Caller must free if non-NULL. */
}
~~~

In this example, we **deliberately reject `n = 0`** for a simple contract. The C standard permits implementation-defined behavior for some zero-sized allocation calls; do not assume `malloc(0)` always returns `NULL` or always returns a dereferenceable pointer.

### 7.2. `malloc` does not initialize elements to 0

~~~c
int *values = malloc(3 * sizeof *values);
if (values != NULL) {
    values[0] = 10;
    values[1] = 20;
    values[2] = 30;
    /* Only now are three int values explicitly assigned. */
    free(values);
}
~~~

Reading elements before they are properly initialized is unsafe. If you want an array of initially zeroed bytes, consider `calloc`, while still understanding element types and data contracts.

### 7.3. `realloc` pattern that avoids losing the pointer on failure

~~~c
#include <stdint.h>
#include <stdlib.h>

int grow_int_array(int **data, size_t new_count) {
    if (data == NULL || new_count == 0 ||
        new_count > SIZE_MAX / sizeof **data) {
        return 0;
    }

    int *tmp = realloc(*data, new_count * sizeof **data);
    if (tmp == NULL) {
        /* Old region remains owned by the caller. */
        return 0;
    }

    *data = tmp;
    /* Newly added elements do not yet have assigned values. */
    return 1;
}
~~~

This is illustrative code assuming `*data` is `NULL` or a valid unfreed pointer from the C allocator family; the caller must track old/new sizes and read only initialized elements.

**Never write `p = realloc(p, ...)` directly and treat `p == NULL` as meaning the old region disappeared.** When `realloc` fails on a positive size request, the old region remains valid; overwriting the old pointer can cause a **memory leak**.

## 8. Lifecycle of dynamically allocated memory in C

For a successful `malloc`:

~~~text
Allocation request
      |
      v
malloc succeeds -> region exists, caller owns it
      |
      +--> initialize values
      |       |
      |       v
      |    valid read/write within block bounds
      |
      +--> transfer ownership if contract permits
      |
      v
free the exact block, exactly once
      |
      v
no pointer/alias used to access old block
~~~

### 8.1. "The pointer vanished" does not mean memory was freed

~~~c
void leak_example(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return;
    }
    *p = 42;
    /* Did not call free; p leaves scope after }. */
}
~~~

When the function returns, local variable `p` is no longer accessible by that name, yet **the allocated block has not been `free`d**. With no way left to retrieve the address, the program cannot free the block via the lost pointer: that is a **memory leak** in the manual management model.

### 8.2. "The pointer still exists" does not mean data is still alive

~~~c
int *p = malloc(sizeof *p);
if (p != NULL) {
    int *alias = p;
    *p = 42;
    free(p);
    p = NULL;

    /* WRONG: alias still holds a pointer value to the freed block. */
    /* printf("%d\n", *alias); */
}
~~~

Assigning `p = NULL` changes only **one pointer variable**. It does not automatically set `alias` to `NULL` and does not "resurrect" freed memory.

**Two independent problems:** leaking by **not freeing**, and dangling pointers by **continuing to access after freeing**.

## 9. Why can data live longer than a function call?

Three common cases:

1. A function creates a **dynamically allocated object** and transfers access/ownership to the caller.
2. A function **places an object into a longer-lived structure**, such as a map/cache or another object.
3. A function creates a **closure** or callback holding references to state it will need in the future.

The lifetime of a **local name** typically ends on exiting scope, whereas the lifetime of the **referenced object** can extend according to the language's ownership or reachability rules.

### 9.1. Lifecycle along reference paths

~~~mermaid
flowchart LR
    F["Function creates object"] --> O["Data object"]
    F --> C["Returns reference to caller"]
    C --> O
    C --> K["Stores reference in cache"]
    K --> O
    F -. "Call ends" .-> X["Local name leaves scope"]
~~~

An object does not become useless just because one local name disappears; it can remain accessible via the caller and cache. Yet when a cache keeps data too long, **memory living longer than actually needed** is also an operational issue.

## 10. Python: references, objects, and lifetime

Python manages objects via the runtime; users do not normally call `malloc`/`free` directly for lists, dicts, or strings.

~~~python
def create_roster():
    roster = ["An", "Bình"]
    return roster


first = create_roster()
second = first
second.append("Chi")

assert first == ["An", "Bình", "Chi"]
assert first is second
~~~

`first` and `second` reference **the same list**. Assigning `second = first` does not copy the list; appending an element through one name mutates the object and is observed from the other name.

### 10.1. Changing a reference does not necessarily delete the object

~~~python
left = {"count": 1}
right = left
left = None

assert right["count"] == 1
~~~

After `left = None`, `right` still holds a reference to the dictionary. You cannot infer from **one name being rebound** that the object immediately ceases to live.

### 10.2. Reclamation timing is a runtime detail

Traditional CPython uses **reference counting** combined with a garbage collector for collectible reference cycles; other Python implementations may use different strategies. Therefore:

- Do not write applications relying on destructors being called **immediately when** a name leaves scope.
- For files, sockets, and DB connections, use **context managers** (`with`) or explicit closing instead of waiting for GC.
- A language managing memory does not mean a program cannot consume excessive RAM.

### 10.3. Logical leaks in GC languages

~~~python
cache = {}

def keep_every_report(report_id: str, payload: bytes) -> None:
    cache[report_id] = payload
~~~

If `cache` keeps growing with no eviction policy, objects remain **reachable**, so GC has no reason to reclaim them. This is a form of **unintended memory retention** in application design, even though it is not C's lost-pointer leak.

**Lesson:** GC handles objects that are **no longer reachable under the collector's model**; it cannot guess which data is no longer needed for business logic.

## 11. Closures: state remains accessible after the creator function finishes

A closure is a function bundled with access to bindings from its defining environment.

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


counter_a = make_counter()
assert counter_a() == 1
assert counter_a() == 2

counter_b = make_counter()
assert counter_b() == 1
assert counter_a() == 3
~~~

Two calls to `make_counter` create two independent states. After `make_counter` returns, `increment` can still access its respective `count` because **the closure retains the required environment**.

### 11.1. Does this mean the entire call stack is kept?

Not necessarily. The runtime can turn captured variables into **cell/environment objects**, storing or managing them outside ordinary call frames. The physical mechanism depends on language and compiler.

The semantic rule is: **captured variables remain usable under the closure's contract**, even after the call creating the closure has finished.

### 11.2. Closures can also retain data too long

~~~python
def make_lookup(large_data: dict[str, str]):
    def lookup(key: str):
        return large_data.get(key)
    return lookup


lookup_fn = make_lookup({"A": "alpha", "B": "beta"})
assert lookup_fn("A") == "alpha"
~~~

In this case, the closure retains a reference to `large_data`. If the data is huge and `lookup_fn` is stored in a global cache, the entire dictionary can live longer than expected.

**Use closures consciously regarding the lifetimes and sizes of captured objects.**

## 12. JavaScript: closures and objects retained by callbacks

The same principle applies in JavaScript:

~~~javascript
function makeCounter() {
  let count = 0;
  return function increment() {
    count += 1;
    return count;
  };
}

const counter = makeCounter();
console.assert(counter() === 1);
console.assert(counter() === 2);
~~~

The returned function can still use the `count` binding after `makeCounter()` ends.

### 12.1. Event listeners and callbacks extend lifetimes

When a callback is registered with an event system, timer, or subscription manager, the registry can continue holding references to the callback and the objects the callback captures.

~~~javascript
function subscribeButton(button, largeModel) {
  const onClick = () => {
    console.log(largeModel.title);
  };
  button.addEventListener("click", onClick);

  // Return an unsubscribe function; caller must use it when no longer needed.
  return () => button.removeEventListener("click", onClick);
}
~~~

This example focuses on **subscription ownership**. While the callback remains retained under the runtime's reachability model, `largeModel` can remain retained because the closure references it. However, a collector can also reclaim **cycles unreachable from roots**; not every reference cycle is a memory leak in a GC system.

### 12.2. A callback is not a promise to execute forever

Callback lifetime also depends on the registering host object, listener removal, timer cancellation, component teardown, and runtime constraints. Do not assume "registered an event" guarantees the callback will definitely run or retain objects regardless of environment.

## 13. C++: RAII ties resources to object lifetime

C++ uses **RAII** (*Resource Acquisition Is Initialization*): resources are bound to the lifetime of a managing object, and the destructor is responsible for cleanup when that managing object's lifetime ends.

`std::vector` example:

~~~cpp
#include <vector>

std::vector<int> make_scores() {
    std::vector<int> scores{60, 80, 90};
    return scores;
}

int main() {
    auto scores = make_scores();
    scores.push_back(100);
    return scores.size() == 4 ? 0 : 1;
}
~~~

`std::vector` typically manages dynamic storage for its elements. Returning a vector by value is **valid**: C++ has move/copy mechanisms and optimizations like copy elision as applicable, without requiring the caller to hold a reference to a dead local object.

When the vector owning the data ends its lifetime, its destructor reclaims resources per library rules. There is no need to write `delete` for memory managed by the vector itself.

### 13.1. `unique_ptr` expresses a single owner

~~~cpp
#include <memory>

std::unique_ptr<int> make_counter(int initial) {
    return std::make_unique<int>(initial);
}

int main() {
    auto counter = make_counter(42);
    ++(*counter);
    return *counter == 43 ? 0 : 1;
}
~~~

`std::unique_ptr` holds **exclusive ownership** of the object it manages. When the smart pointer is destroyed or reset, the resource is freed via its deleter. Ownership can be transferred via **move**; it cannot arbitrarily be copied into two owners both calling `delete` on one object.

### 13.2. `shared_ptr` and `weak_ptr`

If multiple owners genuinely need to share a lifecycle, C++ provides `std::shared_ptr` (counts owners) and `std::weak_ptr` (observes without owning).

~~~cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> next;
    std::weak_ptr<Node> parent; // Does not retain ownership of parent.
};
~~~

Two objects holding `shared_ptr`s to each other in a cycle can prevent owner counts from reaching 0; this is an **ownership cycle** that must be broken with `weak_ptr` or a different design.

**Do not use `shared_ptr` for every pointer just to "be safe."** It carries reference-counting cost and complicates the ownership model if used indiscriminately.

## 14. Rust: ownership and borrowing control lifetimes

Rust uses **ownership** and **borrowing** to check many lifetime rules at compile time in safe code. Each value normally has an owner; when the owner leaves scope without transferring ownership, `Drop` releases the corresponding resource.

~~~rust
fn make_numbers() -> Vec<i32> {
    let numbers = vec![10, 20, 30];
    numbers
}

fn main() {
    let mut values = make_numbers();
    values.push(40);
    assert_eq!(values.len(), 4);
}
~~~

`Vec<i32>` typically manages a dynamically allocated buffer. The `Vec` value **transfers ownership** out of the function. The caller does not use a dangling reference to a dropped local variable.

### 14.1. `Box<T>` creates ownership for dynamically allocated data

~~~rust
fn make_counter(initial: i32) -> Box<i32> {
    Box::new(initial)
}

fn main() {
    let mut counter = make_counter(42);
    *counter += 1;
    assert_eq!(*counter, 43);
}
~~~

`Box<T>` represents **ownership of a dynamically allocated value**. When `counter` is dropped while still holding ownership, the managed region is freed per Rust's mechanism.

### 14.2. Why not return a reference to a local variable?

~~~rust
// WRONG: does not compile as written.
// fn bad_counter() -> &'static i32 {
//     let x = 42;
//     &x
// }
~~~

A reference to automatic variable `x` cannot be valid as a `'static` reference. The borrow checker prevents many cases of using references past the object's lifetime.

Yet Rust does not eliminate all program bugs: `unsafe`, FFI, deadlocks, logic bugs, overload, and application-level issues still require evaluation.

## 15. Scope ends while data transfers ownership: a comparison

| Language/mechanism | Returned value after function | What keeps data valid? | Who reclaims it? |
| --- | --- | --- | --- |
| C: return `int` by value | Copy of logical value | Result does not depend on local object | No allocation to free for this `int` |
| C: `malloc` then return `int *` | Pointer to live allocation | Not yet `free`d, caller obeys ownership | Receiver is responsible for `free` per contract |
| C: return `&local` | Pointer to expired automatic object | **Invalid** | Must not use that pointer |
| Python: return `list` | Reference to list | Kept alive along valid reference paths | Runtime manages object |
| JavaScript: return closure | Function and captured environment | Runtime keeps environment while reachable | Runtime GC under its conditions |
| C++: return `std::vector` | Vector value with valid ownership | Move/copy/elision per language rules | Vector's destructor |
| C++: return `unique_ptr<T>` | Transfers pointer ownership | Owner moved to caller | Deleter when owner ends |
| Rust: return `Vec<T>`/`Box<T>` | Transfers ownership | Borrow/ownership rules | `Drop` when owner ends |

The table compares **usable semantics of data**, without claiming fixed physical stack/heap locations for all objects.

## 16. Dangerous bugs: dangling, use-after-free, and double-free

A **dangling pointer/reference** is a pointer or reference that no longer points to a validly live object. Two ways this happens:

- Returning the address of an **expired automatic object**.
- `free`ing an allocated region while keeping an **alias** through which the program tries to access the old region.

### 16.1. Use-after-free

~~~c
/* WRONG: illustrates behavior that must not be executed. */
#include <stdlib.h>

void bad_use(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return;
    }
    *p = 10;
    free(p);
    /* int result = *p; */ /* Use-after-free: undefined behavior. */
}
~~~

After `free(p)`, the program **no longer has permission to access the old object**. The allocator may reuse that region for another object or detect the error; seeing old data on one run does not make the access valid.

### 16.2. Double-free

~~~c
/* WRONG: illustrates two assumed owners freeing the same block. */
void bad_double_free(int *p) {
    free(p);
    /* free(p); */ /* Must not free the same block again. */
}
~~~

Double-free can corrupt allocator state. Setting a pointer to `NULL` after `free` can guard against **one accidental reuse through that exact variable**, yet does not handle other aliases.

### 16.3. Buffer overflow and out-of-bounds

~~~c
#include <stdlib.h>

void safe_bounds_example(void) {
    size_t count = 3;
    int *a = malloc(count * sizeof *a);
    if (a == NULL) {
        return;
    }
    for (size_t i = 0; i < count; ++i) {
        a[i] = (int)i;
    }
    /* a[3] = 99; */ /* WRONG: valid indices are 0,1,2. */
    free(a);
}
~~~

An out-of-bounds access **does not require the object to have been freed**. A program can write outside a block while the block is still alive; this belongs to **bounds checking and memory safety**.

### 16.4. When are these bugs not equivalent?

| Bug | Is the object still alive? | Core issue |
| --- | --- | --- |
| Use-after-free | Lifetime has ended | Still accessing via old pointer |
| Double-free | Previously freed | Attempting to free again |
| Out-of-bounds | May still be alive | Accessing addresses outside permitted range |
| Memory leak | May still be held by allocator | No path or mechanism to free on time |

In C/C++ code with undefined behavior, never predict "it will definitely crash." Bugs can **hide**, surface late, or have their observable behavior altered by optimization.

## 17. Garbage collection: reachability and observable lifetime

**Garbage collection (GC)** is a family of automatic memory management techniques. A common model starts from **roots** known to the runtime, determines which objects remain reachable, and reclaims objects that are no longer reachable.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Object A"]
    A --> B["Object B"]
    A --> C["Object C"]
    X["Object X"] --> Y["Object Y"]
    Y --> X
    note["X and Y have no path from roots: eligible for collection"]
    note -.-> X
~~~

**Reference cycles** by themselves do not mean a leak in a tracing collector. X and Y may point to each other yet be unreachable from roots, so they can be reclaimed.

### 17.1. Reference counting

**Reference counting** tracks the number of counted references to an object. When the count drops to 0, the runtime can reclaim the object per its mechanism.

Common strengths:

- Many objects can be handled promptly when references disappear.
- The reference ownership model is relatively intuitive in some libraries/runtimes.

Limitations:

- Updating references incurs counter maintenance cost.
- Owner cycles can keep counts from reaching 0 automatically.
- Callback/object destruction timing remains subject to language and runtime rules.

Python in CPython combines reference counting with a cycle collector; C++ `shared_ptr` typically manages lifetimes by ownership reference counting. These are **two distinct ecosystems** and their behaviors must not be completely equated.

### 17.2. Tracing GC and its variants

A collector may use ideas such as:

- **Mark–sweep**: mark reachable objects, then reclaim unmarked ones.
- **Copying/compacting**: move/compact live objects to manage space more efficiently in suitable configurations.
- **Generational GC**: group objects by age under the hypothesis that many objects are short-lived.
- **Incremental/concurrent collection**: spread out or perform parts of collection alongside program execution.

Not every runtime uses all of these techniques. **Check the specific GC version and configuration** when analyzing latency, throughput, or RAM limits.

### 17.3. Reachable does not mean still useful

~~~python
all_results = []

def remember_result(result: bytes) -> None:
    all_results.append(result)
~~~

If the application runs continuously and `all_results` is unbounded, old `bytes` remain reachable. GC does not know the business rule "only keep results for 30 minutes."

A **size/TTL-bounded cache** and eviction policy usually matter more than trying to force the collector to run repeatedly.

### 17.4. Do not wait on GC to close non-RAM resources

A Python object holding a file descriptor or socket may be processed by the collector at a time unspecified to the application; meanwhile, the operating system has **limits on open handles**, connections, and similar resources. Waiting for memory to become unreachable does not replace **closing connections when no longer needed**.

## 18. Freeing memory differs from releasing OS resources

A process uses multiple kinds of resources:

| Resource | Examples | How does its lifecycle end? |
| --- | --- | --- |
| Dynamic memory | Allocated blocks, buffers | `free`, destructor, `Drop`, or GC per model |
| Open files | File descriptors/handles | `close` or RAII/context manager |
| Network sockets | TCP connections | `close`, shutdown, timeout handling |
| DB connections | Connections/transactions | Return to pool, commit/rollback, close |
| Sync locks | Mutex/lock | Unlock per contract |
| Subscriptions | Event listeners, callbacks | Unsubscribe when no longer needed |
| GPU buffers | VRAM | Device/library release API |

These resources **can be represented by heap objects**, yet the resource itself is not merely a few bytes of RAM in that object.

### 18.1. Context managers in Python

~~~python
from pathlib import Path

def first_line(path: Path) -> str:
    with path.open("r", encoding="utf-8") as file:
        return file.readline().rstrip("\n")
~~~

`with` **closes the file** when leaving context, even if code in the block throws an exception under the context manager mechanism. The returned string data remains valid after the file has closed.

### 18.2. RAII in C++

~~~cpp
#include <fstream>
#include <string>

std::string read_first_line(const std::string& path) {
    std::ifstream file(path);
    std::string line;
    std::getline(file, line);
    return line;
}
~~~

The `std::ifstream` object manages the file. When its lifetime ends, the destructor releases the file resource under library semantics. **Returning the string** does not require keeping the file open.

This is an important distinction: **result data** can outlive the function, whereas **temporary resources used to compute the result** should be released as soon as they are no longer needed.

## 19. Ownership and aliasing: who is allowed to free?

When multiple pointers or references point to the same object, we must identify **who owns it** and who merely **borrows it for use**.

### 19.1. Three common contract patterns

| Contract | What can the caller do? | Responsibility |
| --- | --- | --- |
| **Owned result** | Keep result beyond call, transfer ownership if allowed | Free via the proper API |
| **Borrowed view/reference** | Read/write within published scope and conditions | Must not free the object |
| **Shared ownership** | Multiple owners retain the object together | Manage ownership counts or corresponding mechanism |

In C, the type `int *` **does not by itself state** whether it is an owned or borrowed pointer. You must rely on API docs, conventions, or wrappers.

### 19.2. A C API is clearer when ownership is explicit

~~~c
/* Example API:
 * create_buffer(count): returns owned pointer; NULL on error or count=0
 * consume_buffer(data, count): borrows only, does not free
 * destroy_buffer(data): frees pointer allocated by create_buffer
 */
~~~

With such a contract, clearly distinguish `NULL` on **successful `count=0`** from `NULL` on **allocation failure**. A good API can return a separate **status code** and pass the result via an out-parameter.

### 19.3. Shallow copy and deep copy

In Python:

~~~python
original = [[1], [2]]
shallow = original.copy()
shallow[0].append(99)

assert original[0] == [1, 99]
assert shallow is not original
assert shallow[0] is original[0]
~~~

`original.copy()` creates a **new outer list**, yet the sublists remain shared. If the contract demands a **completely independent copy of the whole structure**, consider deep copying for suitable object types and links.

**Deep copy is not always desirable:** for DB connections, file descriptors, locks, or resource-managing objects, blind copying can be meaningless or dangerous.

## 20. Object diagram: one owner, multiple views, and termination time

Suppose in C++ a `std::vector` owns a data region while other code holds only a view or pointer:

~~~text
owner: std::vector<int>
      |
      +---- owns ----> buffer [10, 20, 30]
                            ^           ^
                            |           |
                      borrowed view   pointer

After owner frees buffer:
  - old views and pointers must no longer be used to access data.
~~~

A view **does not keep an object alive** if its contract is non-owning. For example, `std::span`, `std::string_view`, and raw C++ pointers can become dangling if the owner finishes or moves storage.

### 20.1. C++: returning a `string_view` to a local string is a bug

~~~cpp
// WRONG: for analysis only.
#include <string>
#include <string_view>

std::string_view bad_title() {
    std::string title = "Hello";
    return std::string_view(title);
}
~~~

`std::string_view` does not own the string. When `title`'s lifetime ends, the returned view no longer references a live string.

Replace with a **`std::string` returned by value** if the caller needs to own the contents, or return a view to data with a longer **contractually guaranteed** lifetime.

### 20.2. Pointers into a vector can be invalidated after resize

~~~cpp
#include <vector>

void invalidation_example() {
    std::vector<int> data{1, 2};
    int *old = data.data();
    data.push_back(3);
    // Do not assume old is usable: push_back may reallocate.
}
~~~

Even while owner `data` remains alive, **changing storage layout** can invalidate old pointers/views. Thus lifetime analysis must account for **mutating operations**, not only when the managing object is destroyed.

## 21. Escape analysis and deciding where to place data

Some compilers/runtimes perform **escape analysis**: analyzing whether a reference/object can be used outside its current scope, and choosing storage and optimizations accordingly.

### 21.1. Go example

~~~go
package main

import "fmt"

func MakeCounter() *int {
    x := 42
    return &x
}

func main() {
    p := MakeCounter()
    fmt.Println(*p)
}
~~~

The Go example is **valid in the language**: the compiler/runtime must ensure the object remains alive while the caller uses the valid pointer. The compiler may choose to place `x` on the heap if needed, yet **actual allocation placement is a compiler analysis and optimization decision**, not a simplistic rule that every `&x` always goes on the heap.

Compare with C in Section 5: `return &local` in C creates a pointer to an automatic object whose lifetime has ended; you cannot copy habits from Go to C while ignoring **language semantics**.

### 21.2. Not every "object-like" entity must go on the heap

An optimizing compiler can:

- Keep data in registers.
- Eliminate the allocation entirely if no physical object is needed.
- Place data in a suitably scoped region when safety is proven.
- Use stack allocation or scalar replacement where supported by the runtime.

In the JVM and other JIT systems, certain allocations can be optimized away via escape analysis. **Do not infer from a `new` statement that a physical heap block always exists as initially pictured** on every run.

### 21.3. Distinguishing language guarantees from implementation details

| Statement | Belongs to |
| --- | --- |
| "The caller can validly use the returned result" | Language/API semantics and contract |
| "The object sits at heap address X" | Runtime, allocator, optimization, and environment details |
| "The object is reclaimed right when line Y executes" | Only true if the language/API gives that guarantee |
| "The compiler definitely moves this local variable to the heap" | Must be verified per compiler, version, and specific code |

**Conclusion:** base design on **lifetime guarantees**, and use profilers and runtime docs when you need to know **physical allocation**.

## 22. How does the OS supply memory and the allocator manage blocks?

Inside a process, `malloc` typically works through an **allocator in the runtime library**. The allocator can reuse existing blocks and, when needed, request additional address regions/memory from the OS via the appropriate mechanisms.

~~~mermaid
flowchart TD
    A["Application: malloc/new/object allocation"] --> B["Runtime allocator"]
    B --> C["Allocated blocks and reusable blocks"]
    B --> D["OS API / page mapping"]
    D --> E["Process virtual address space"]
    E --> F["Physical pages/swap per OS policy"]
~~~

**Do not conclude** that every `malloc(32)` corresponds to one OS call or a new RAM page. Allocators normally maintain management structures to serve many small requests without calling the OS for each block.

### 22.1. Virtual addresses differ from physical RAM

- **Virtual address space** comprises addresses a process can use via mappings.
- **Physical RAM** is real hardware resource on the machine.
- **Page tables**, virtual memory, and paging mechanisms coordinate mappings.
- In some configurations, an allocated address region may not yet have enough physical pages touched and backed ready.

Hence "malloc succeeded" is not an absolute guarantee that all subsequent writes will never hit resource errors on every OS/configuration. You must understand **overcommit**, cgroup/container limits, quotas, and OOM policies suited to the environment.

### 22.2. Calling `free` does not immediately return RAM to the OS

When `free` is called, the allocator may **keep the block** for reuse inside the process; it does not necessarily return pages to the OS right away. Consequently, a process's RSS measurement does not always drop immediately after a `free`.

**Object liveness**, **allocator-managed capacity**, and **measured physical memory** are related yet distinct concepts.

## 23. Memory fragmentation and locality

Allocating and freeing many differently sized blocks can create **fragmentation**, making space hard to use efficiently.

### 23.1. Two meanings of fragmentation

- **External fragmentation**: free space is split into small pieces, making it hard to satisfy a large contiguous block request in an allocator requiring contiguity.
- **Internal fragmentation**: the allocator gives a larger block than actually requested due to size classes, alignment, or metadata.

When describing fragmentation, specify the allocator and address-management scheme. Virtual memory and modern allocators have many ways to mitigate impact; do not treat a simplified diagram as mandatory state for every heap.

### 23.2. Cache locality and data layout

A `vector` or contiguous data array can be friendly to CPU caches during sequential traversal. A linked list made of many scattered allocated nodes may have to chase pointers across distant locations, causing many cache misses.

This is why two implementations both having O(n) traversal complexity can still differ significantly in **constant factors and memory behavior**.

### 23.3. Pools, arenas, and bump allocators

When an application creates many objects of the same type or sharing a lifecycle boundary, you can consider:

- **Object pool**: reuse objects/blocks according to policy.
- **Arena/region allocator**: allocate many objects in one region and free the whole region at one milestone.
- **Bump allocator**: allocate by advancing a pointer within a prepared region.

These techniques can cut allocation cost and fragmentation in the right workload, yet **change the ownership model**. If an object in an arena must outlive the arena's deallocation, references to it become invalid. Do not use an arena merely for "speed" without proving lifetimes align.

## 24. Allocation cost and Big-O

We often analyze algorithms via O(n), O(log n) time and auxiliary space. With dynamic allocation, clarify **which costs are counted**.

### 24.1. An object is more than its payload

Suppose we want to store `n` integers:

\[
B_{\text{payload}}=n\cdot \operatorname{sizeof}(\texttt{int}).
\]

Actual memory may also include:

- Allocator metadata, alignment, and size classes.
- Container overhead, pointers, and reserved capacity.
- Runtime objects, headers, type info, or GC metadata.
- Caches, stacks, and resources from other libraries.

Therefore **`n × value size`** is only part of peak memory.

### 24.2. Dynamic arrays: amortized O(1) append

A dynamic array can grow capacity geometrically when full. When growing from `c` to roughly `2c`, copying `c` elements may be required, making **a single append** cost O(c).

However, total elements copied over a sequence of `n` appends can be bounded by a geometric series:

\[
1+2+4+\cdots+2^k < 2^{k+1}=O(n).
\]

Thus **append is amortized O(1)** under a suitable capacity growth model, not worst-case O(1) for every individual append. Actual cost also depends on allocator, element type, and language.

### 24.3. Creating `n` individual objects vs. one array is not the same

Two designs can have the same O(n) total payload size yet differ in:

- Number of allocator calls.
- Number of headers and pointers.
- Data locality.
- GC/destructor cost.
- Number of memory pages touched.

When **`n` is large**, allocation count and data layout can matter greatly. A contiguous struct array, struct-of-arrays, or binary buffer can outperform millions of small objects if the problem and language permit.

### 24.4. There is no theorem that "`malloc` is always O(1)"

The time of `malloc`/`free` depends on allocator, request size, contention, fragmentation, memory pages, and runtime policy. Do not write "`malloc` is worst-case O(1)" without a corresponding model and guarantee.

## 25. A complete C example: create an array in a function, use in caller, then free

Contract of the example:

- `build_ids(count, out)` creates an array of `count` non-negative integers from `0` to `count - 1`.
- For `count=0`, returns **success**, `*out=NULL`, caller has no elements to access.
- For `count>0`, success returns a **caller-owned pointer** via `*out`.
- If out of memory or invalid size, returns 0 and keeps `*out=NULL`.
- The caller is responsible for calling `free(*out)` exactly once when finished.

~~~c
#include <limits.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

/* Returns 1 on success, 0 on failure.
   Caller owns *out when returning 1 with count > 0. */
int build_ids(size_t count, int **out) {
    if (out == NULL) {
        return 0;
    }

    *out = NULL;
    if (count > SIZE_MAX / sizeof(int) ||
        count > (size_t)INT_MAX) {
        return 0;
    }
    if (count == 0) {
        return 1;
    }

    int *buffer = malloc(count * sizeof *buffer);
    if (buffer == NULL) {
        return 0;
    }

    for (size_t i = 0; i < count; ++i) {
        buffer[i] = (int)i; /* i is less than INT_MAX. */
    }

    *out = buffer;
    return 1;
}

int main(void) {
    int *ids = NULL;
    const size_t count = 5;

    if (!build_ids(count, &ids)) {
        fputs("Khong tao duoc mang\n", stderr);
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < count; ++i) {
        printf("%d\n", ids[i]);
    }

    free(ids);
    ids = NULL;
    return EXIT_SUCCESS;
}
~~~

**Why this code is safe under the chosen contract:**

1. Checks `out` before writing.
2. Sets `*out=NULL` so caller has a clear state on failure.
3. Checks **byte-size overflow** and `int` value limits.
4. Handles `count=0` without relying on `malloc(0)` behavior.
5. Checks allocation result before writing.
6. Writes only elements in the index range `0 <= i < count`.
7. Explicitly transfers ownership via out-parameter.
8. Caller reads up to the exact length and calls **`free` once**.

This code is meant for **learners to compile/test independently**. There is no claim that this lesson has executed the program or passed memory analysis tools. In real applications, you must add tests, business size limits, and handling for multiple error branches.

### 25.1. What if the caller forgets `free`?

The allocated block may persist until the process terminates or the environment reclaims resources, yet **that does not replace proper lifecycle management in a running program**. A server running for days and repeatedly allocating without freeing can consume more and more RAM.

### 25.2. What if the function frees immediately and returns the pointer?

~~~c
/* WRONG: must not return a pointer to a freed block. */
int *bad_build(void) {
    int *data = malloc(sizeof *data);
    if (data == NULL) {
        return NULL;
    }
    *data = 42;
    free(data);
    return data;
}
~~~

The returned pointer no longer references a live valid object. The core rule **does not depend on where the function ends**: after `free`, the block cannot be used anymore.

## 26. In a real service: lifetimes spanning multiple requests

A server can hold data with different lifetimes:

| Data | Desired lifetime | Appropriate strategy |
| --- | --- | --- |
| JSON parse buffer of one request | Until request processing finishes | Free when request finishes |
| Validated command object | During business processing | Owned by request/task or transferred with contract |
| DB connection in a pool | Lives for pool lifetime, yet each request **borrows** briefly | Return connection to pool promptly |
| Lesson-key cache | Spans multiple requests, bounded | TTL/LRU or controlled eviction |
| In-RAM queue | Within process lifetime | Evaluate durability needs and backpressure |
| Data needed for years | Exceeds process lifetime | Write to DB/file/object storage |
| API result | Lives long enough to serialize and send | Do not expose internal pointers instead of payload |

### 26.1. Data on disk is not the same as heap objects

When a process stops, its heap objects are no longer live objects for a new program to access directly. If data must survive restarts, you must **serialize** the information to durable storage.

Serializing to JSON or Protobuf turns values into a storable/transmittable representation. **Pointer addresses** in a process are not stable identifiers across restarts or across different processes.

### 26.2. Do not send heap addresses over the network to share objects

Suppose process A has `0x1234` as the address of a memory region. Process B cannot simply use that same address number to read A's object: they have different address spaces and access permissions. Sharing data requires:

- A byte-transfer protocol with a schema.
- An IPC mechanism or properly configured shared memory.
- Management of permissions, synchronization, and lifetime of the shared region.

**Data values** are what must be exchanged, not arbitrary internal pointer addresses.

### 26.3. Async tasks can retain data after a request

If a request spawns a background task and the task retains a large payload or closure, memory can live longer than the time it takes the handler to return a response. Define:

1. Is the task allowed to continue after the request?
2. Who owns the data and can cancel the task?
3. Must data be copied before detaching the task?
4. If the server stops, is the job durably persisted?
5. Are there limits on queued task counts and bytes?

Data lifecycle is **part of concurrency architecture**, not merely a minor allocator detail.

## 27. Concurrency: a live object can still be accessed improperly

Lifetime validity **does not guarantee concurrency safety**.

For example, two threads updating a shared variable without synchronization:

~~~text
Initial value: 10
Thread A: reads 10
Thread B: reads 10
Thread A: computes 11
Thread B: computes 11
Thread A: writes 11
Thread B: writes 11
Possible result: 11 (one increment lost)
~~~

No pointer necessarily expired, yet the system is still **logically wrong**. In C/C++, data races on non-atomic accesses can create **undefined behavior** under the language memory model.

### 27.1. Lifetime and synchronization must be designed together

If one thread frees an object while another thread still accesses it, use-after-free can occur. Appropriate mechanisms include:

- Clear ownership, forbidding other threads from using after the release point.
- Mutexes, atomics, message passing, or synchronization primitives.
- Synchronized reference counting when the contract genuinely calls for shared ownership.
- Passing immutable data or transferring ownership to reduce sharing.

**Atomic reference counting** helps manage part of the lifetime, yet **does not automatically protect all mutations to data inside the object**. Those are two distinct issues.

### 27.2. Do not use pointers to a mutated buffer without a contract

A reader may hold a pointer/view into a buffer managed by a writer. If the writer `realloc`s, clears, or mutates data while the reader uses it, lifetime bugs or data races can occur. You need rules for "who may modify the buffer, when, and under what synchronization."

## 28. Measuring, detecting, and classifying memory incidents

When suspecting a memory bug, distinguish:

- **Allocation failure/OOM**: inability to allocate additional memory.
- **True memory leak**: allocated region with no remaining path to manage/free it properly.
- **Retaining data too long**: still reachable yet no longer needed (caches, closures, queues).
- **Fragmentation/allocator retention**: freed at the object level yet not returned to the OS.
- **Use-after-free/out-of-bounds**: invalid memory region access, cannot be fixed simply by adding RAM.
- **Stack overflow**: exceeding stack limits, often from deep recursion or large automatic objects depending on environment.

### 28.1. Inspection tools suited to each context

| Environment | Tool groups to consider | To investigate |
| --- | --- | --- |
| C/C++ | AddressSanitizer (ASan) | Use-after-free, out-of-bounds, and certain memory errors |
| C/C++ | LeakSanitizer, Valgrind/Memcheck depending on platform | Leaks, invalid accesses within tool capabilities |
| C/C++ | UndefinedBehaviorSanitizer (UBSan) | Certain runtime-checkable undefined behaviors |
| Python | `tracemalloc`, memory profilers, GC diagnostics | Sources of Python allocations and object retention |
| Java/JVM | Heap dumps, profilers, GC logs | Object graphs, retained size, GC pauses |
| JavaScript | Heap snapshots, engine profilers | Retaining paths, listeners/caches holding objects |
| Rust | Compiler/borrow checker, profilers, toolchain sanitizers | Lifetimes and runtime bugs outside static guarantees |
| OS/container | RSS, page faults, cgroup metrics, OOM logs | Actual resource usage |

**Limitations:** every tool detects only a subset of bugs under the conditions it observes. ASan does not prove a program is bug-free; memory snapshots do not identify which data is useful to business logic; a single benchmark does not prove worst-case behavior.

### 28.2. Tracing a RAM increase

Investigation steps:

1. Record the **workload** and when RAM started growing.
2. Distinguish **live object count**, **allocator capacity**, and **RSS**.
3. Find **retaining reference paths** to large objects: caches, closures, queues, subscriptions.
4. Check whether **TTL/max entries/max bytes** limits exist.
5. For unmanaged code, check whether every error branch frees properly.
6. For data no longer needed, try clearing references/closing resources per contract.
7. Re-measure under a comparable workload and observe long enough.

Do not call `gc.collect()` repeatedly as a "leak fix" while objects remain reachable; fix **the cause of retention**.

## 29. Design lessons from a system retaining data long-term

Suppose a reporting service needs to store learning-analytics results.

### 29.1. Design A — Keep all results in memory

~~~python
reports: dict[str, bytes] = {}

def save_report_in_memory(report_id: str, content: bytes) -> None:
    reports[report_id] = content
~~~

Advantage: convenient direct lookup while the process lives.

Risks: report count and total bytes can grow forever, lost on restart, vulnerable to concurrent contention or RAM limits.

### 29.2. Design B — Durable storage and bounded cache

Conceptual example:

~~~text
API receives request
  -> Authenticate and validate
  -> Write report to durable storage
  -> Store metadata/index
  -> Optionally cache recently accessed reports
  -> Evict by TTL/max bytes
  -> When request finishes: free temporary buffers and return connection to pool
~~~

Design B adds I/O and implementation cost, yet addresses **data durability** and **memory bounding** much more clearly. Specific choices must weigh transactions, consistency, and product latency requirements.

### 29.3. Data ownership when producing asynchronous results

Suppose a background task needs `content` after a request finishes. Options:

- Transfer ownership of an independent buffer to the task.
- Serialize data into a durable queue before the request finishes.
- Keep a reference to the object under managed runtime mechanisms while **bounding the task count**.

Never hold only a pointer to a **request-scoped temporary buffer** if the buffer is freed when the request completes.

## 30. Common mistakes about heap and lifetime

| Mistake | Consequence/flaw | Fix |
| --- | --- | --- |
| "The memory heap is the binary heap" | Confuses storage region with priority structure | Distinguish the terms from the start |
| "Local variables definitely always live on the stack" | Ignores compiler/runtime and optimizations | Distinguish scope, lifetime, and physical storage |
| "Leaving a function kills every created object" | Misses returned values, closures, caches | Track owners/references |
| "If a pointer still holds an address, the object is alive" | Dangling pointer/use-after-free | Use lifetime rules, not address numbers |
| "Returning `&local` in C is like Go" | Wrong language semantics | Check storage duration/escape rules |
| "`malloc` returns zeroed memory" | Reading uninitialized data | Assign explicit values or use suitable initialization API |
| "`malloc(0)` always returns NULL" | Implementation-defined | Define an explicit contract for size 0 |
| "If `realloc` fails, the old region is lost" | Easy to drop pointer and leak | Use a temporary pointer; preserve old region on failure |
| "`free(p)` sets all aliases to NULL" | Aliases still point to old region | Design ownership and avoid dangerous aliases |
| "Free twice just to be sure" | Double-free | Each allocation has one valid deallocation responsibility |
| "With GC, leaks are impossible" | Caches/closures/listeners retain objects | Bound retention, remove subscriptions |
| "GC will close files on time" | Runs out of file descriptors/sockets | Use `with`, RAII, or explicit close |
| "All `shared_ptr`s are good" | Ownership cycles, overhead, hard to reason about | Use unique ownership where possible, weak references properly |
| "`string_view` keeps data alive" | View can dangle | Ensure owner outlives view |
| "`malloc` is always O(1)" | No universal guarantee | Consider allocator and workload |
| "Calling `free` makes RSS drop immediately" | Allocator can retain pages | Distinguish live objects, allocator, and OS memory |
| "A valid pointer is safe across threads" | Data races can still occur | Synchronize/manage ownership for both access and lifetime |
| "A heap address works in another process" | Address spaces differ | Serialize or use IPC/shared memory with a contract |
| "Putting data in RAM survives restarts" | State is lost when the process ends | Persist durably by design |

## 31. Self-practice exercises

### Exercise 1 — Which heap?

Distinguish: (a) memory allocated by `malloc`; (b) a min-heap used to process priority tasks. Can a min-heap be stored in a dynamically allocated array? Are the two concepts synonymous?

### Exercise 2 — Scope and lifetime

Given C function `int *f(){ int x=42; return &x; }`. Explain where name `x` has scope, how long object `x` lives, and why the caller must not dereference the result.

### Exercise 3 — Caller owns the result

Write a C function that dynamically creates an `int` with a caller-supplied value, returns `NULL` on allocation failure, plus caller code that checks for error, uses it, and frees it exactly once.

### Exercise 4 — Two distinct bugs

Given an `int *p` returned by `malloc`, distinguish:

1. Never calling `free(p)` and losing all references.
2. Calling `free(p)` then dereferencing `*p`.
3. Calling `free(p)` twice.

Name and explain the risk of each case.

### Exercise 5 — Safe `realloc`

Why use `tmp = realloc(p, size)` and check before replacing `p`? If `realloc` returns `NULL` for a positive size, does the old region still belong to the caller? If it succeeds, may the caller keep using old aliases?

### Exercise 6 — Size overflow

Write the check before allocating `n * sizeof(double)`. Why must `n > SIZE_MAX / sizeof(double)` be checked **before** multiplying? How is `n = 0` specified in your API?

### Exercise 7 — Python closures

Predict the output:

~~~python
counter_1 = make_counter()
counter_2 = make_counter()
print(counter_1(), counter_1(), counter_2(), counter_1())
~~~

Answer: `1 2 1 3`. Explain why the two closures maintain two independent states even though the creating calls ended.

### Exercise 8 — Aliasing

Given `a=[1,2]`, `b=a`, `c=a.copy()`. After `b.append(3)`, what are the values of `a`, `b`, `c`? If `a` contains **sublists**, is shallow copy enough to create an independent copy?

### Exercise 9 — Reference counting and cycles

Why might two C++ objects holding `shared_ptr`s to each other fail to be destroyed when external owners disappear? What role does `weak_ptr` play? How can a tracing GC handle unreachable cycles differently?

### Exercise 10 — Rust and Go

In Rust, why is returning `&x` to an automatic local variable invalid in the example? How does `Box<i32>` change the ownership model? In Go, why can `return &x` be valid, and why should you not conclude every such `x` is definitely physically allocated on the heap?

### Exercise 11 — Vector and view

A C++ function returns `std::string_view` to a locally created `std::string`. Find the bug. If it returns `std::string` by value, what changes? When a vector `push_back`s, which pointers can be invalidated?

### Exercise 12 — Memory cost

A program creates 10 million small objects. Why does "each object has a 16-byte payload" not mean RAM is exactly 160 MB? List overheads and conditions that can cause a large discrepancy.

### Exercise 13 — Measuring memory

After `free`ing many blocks, RSS has not dropped. Is this definitely a memory leak? Describe how to distinguish **live objects**, **allocator retention**, and **unused yet reachable data**.

### Exercise 14 — Non-RAM resources

A function opens a file, reads one line, and returns the string. Explain why the string can still be used once the file is closed. Rewrite using `with` in Python or RAII in C++.

### Exercise 15 — Network data

Why can't you send `0x1234` — a pointer address from process A — and use it directly as a data address in process B? Propose an exchange approach using JSON, Protobuf, or shared memory with an explicit contract.

### Exercise 16 — Cache and GC

A Python cache always inserts `report_id -> payload` without removing entries. Why does calling `gc.collect()` not necessarily reduce RAM? Propose TTL, byte limits, or eviction policies.

### Exercise 17 — Concurrency

One thread is reading a buffer while another thread frees that buffer. Explain the lifetime risk. Even with no freeing, if both threads modify a counter together, why can it still fail?

### Exercise 18 — Arena allocator

Suppose a request creates 100,000 temporary objects in an arena. What is the benefit of freeing the entire arena when the request finishes? If a background task keeps a pointer to an object in the arena, what is the risk?

### Exercise 19 — Checking `build_ids`

Trace outcomes when `count=0`, `count=5`, oversized count, and allocator returning `NULL`. In each case, how can the caller use `*out`, and when must it `free`?

### Exercise 20 — Service design

An API service holds a request-parse buffer, DB connection, lesson cache, and background task for aggregating reports. Build a table of **owner, desired lifetime, cleanup mechanism, and retention risk** for all four resource types.

### Exercise 21 — Choosing a data structure

A program needs to scan 5 million records sequentially. Compare storing data in a contiguous array versus 5 million linked-list nodes in terms of allocation, overhead, and locality. Is Big-O analysis enough to conclude actual speed?

### Exercise 22 — Reading a bug report

Suppose a profiler shows live object count stays flat while RSS climbs in steps; or live object count grows alongside cache entries. Outline an appropriate investigation path and avoid unsupported conclusions.

## 32. Checklist when designing and reviewing memory lifecycles

1. **Which heap are we talking about?** Dynamic allocation region or binary heap structure?
2. **Which lifetime does each object have?** Automatic, static, dynamically allocated, or managed object?
3. **Where is the variable name scoped?** Are we confusing scope with lifetime?
4. **Who owns the object?** Single owner, shared ownership, or borrowed view only?
5. **Must the object outlive the function call?** If so, what is the valid ownership/reference transfer mechanism?
6. **Are we returning a pointer/view to an expiring automatic object?**
7. **Have allocation failures, size overflows, and `n=0` been checked?**
8. **Does every allocation have a single valid deallocation path?** Are there bugs on early return/exception branches?
9. **Are any aliases used after the owner frees/reallocates/destroys?**
10. **Is a managed runtime retaining data too long?** Caches, listeners, closures, queues, background tasks?
11. **Have memory and OS resources been separated?** Do files, sockets, transactions, and locks have explicit cleanup?
12. **Is concurrency safe?** Who may mutate, who may free, are there data races?
13. **Are total RAM and peak memory bounded?** Were overhead, allocator, stack, and outputs accounted for?
14. **Have fragmentation and locality been considered?** Many small objects vs. contiguous buffers?
15. **Must data persist across restarts?** If so, use durable storage, not longer-lived heap memory.
16. **How does data cross process/network boundaries?** Pass values by schema, not raw pointers.
17. **Have large inputs and resource errors been tested?** Were allocation failures and task cancellations tested?
18. **Are appropriate diagnostic tools in place?** Sanitizers, heap profilers, runtime logs, OS metrics?
19. **Are conclusions grounded in language semantics?** Avoid generalizing from one run or a memory diagram.
20. **Are unverified assumptions noted?** Runtime, compiler, allocator, platform, version?

## Key takeaways

- **The memory heap is not a binary heap.** One is a dynamic allocation mechanism/region; the other is a priority data structure.
- **Name scope** and **object lifetime** differ. A local name ending does not mean a returned or captured object is destroyed.
- In **C**, `malloc` creates an allocated region with a lifetime independent of the function call; the caller must check for errors and free per contract. Returning `&local` to an automatic object and dereferencing after the function ends is wrong.
- **Ownership and aliasing** determine who manages lifetime and who merely borrows data. After `free`, destructors, or reallocation invalidates an object/view, old pointers must not be reused.
- **Python/JavaScript** have objects and closures persisting across calls via runtime-managed references/environments. GC cannot know which caches or listeners are no longer needed by business logic.
- **C++ RAII/smart pointers** and **Rust ownership/borrowing** help express and manage lifecycles; each mechanism has conditions, costs, and limits.
- **Dynamic memory** also involves allocators, virtual addresses, fragmentation, caches, peak RAM, and resource limits. Do not equate `free` with RSS dropping immediately.
- **Correct lifetimes are not enough for a correct system**: you also need synchronization, access safety, file/socket/DB cleanup, data durability, and security.
- Always distinguish **language guarantees** from **compiler/runtime optimization details**. When concluding about actual memory usage, use appropriate measurements and tools.

**Self-check question:** A function creates a buffer in RAM, returns a reference to the caller, simultaneously registers a callback using the buffer, and spawns a background task holding onto that buffer. When is the buffer still valid? Who is responsible for closing related resources? Which aliases could dangle if memory is freed or moved? What ownership contracts, retention limits, and tests do you need to prove the program safe on a specific runtime?
