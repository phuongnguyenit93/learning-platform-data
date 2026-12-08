# Memory Leaks, Dangling References, and Use-After-Free

A learning service runs normally for a few minutes, but after days of use it consumes more and more RAM. A C program frees a memory region and then accesses that region again—sometimes it still reads the "old value", and sometimes it terminates abnormally. A JavaScript application closes a screen, yet an event listener still retains the screen's objects, preventing the garbage collector from freeing them. These three phenomena are related to the **in-memory lifecycle of data**, but they are **not the same kind of bug**.

A **memory leak** is primarily an issue where memory no longer serves a need yet is not reclaimed when required. A **dangling reference/pointer** is a path to an object or memory region that **is no longer validly alive**. **Use-after-free (UAF)** occurs when a program **accesses a memory region through a reference that is no longer valid after the object or memory region has ended its lifecycle**. A UAF bug can cause data corruption, undefined behavior, or security risks, rather than merely consuming RAM.

This lesson belongs to the **Programs and Memory** chapter of Computer Science Fundamentals. We will connect the allocate–use–reclaim concept to data structures, algorithms, runtimes, operating systems, processes, threads, virtual machines, databases, and network services. The goal is to understand **why bugs arise, how to design to avoid them, and how to verify safety**, rather than relying on the accidental outcomes of a single run.

## Learning Objectives

After this lesson, you will be able to:

1. Describe **object lifecycle** and the differences between an **allocated memory region**, a **live object**, a **variable name**, a **pointer**, and a **reference**.
2. Accurately distinguish **memory leak**, **dangling pointer**, **use-after-free**, **double free**, and **use-after-scope**.
3. Explain why `free` in C does not automatically set all pointer aliases to `NULL`, and why "not crashing yet" does not prove an access is valid.
4. Use the principles of **ownership**, **lifetime**, and **RAII** to reduce the risks of manual memory management.
5. Understand reference-retention bugs in **garbage-collected** languages: unbounded caches, unregistered listeners, global objects, and special reference cycles.
6. Analyze how **Rust** checks **borrowing** in safe code, and the limits of this guarantee with `unsafe`, FFI, and external systems.
7. Identify detection tools such as **AddressSanitizer**, **LeakSanitizer**, **Valgrind**, `tracemalloc`, and heap profilers according to their proper scope.
8. Design load/idle ramp tests, measure memory appropriately, isolate root causes, and distinguish RAM leaks from operating system resource leaks.

## 1. From Variables to Objects: Where Does Data Live and for How Long?

A program consists of **instructions** and **state**. State may include local values, dynamically created objects, I/O buffers, mapped memory, and runtime-managed data. Not every value is stored the same way across all languages.

We commonly distinguish at a conceptual level:

| Region or mechanism | Common role | What to remember |
| --- | --- | --- |
| **Call stack** | Holds state for active calls | A call frame ends when control leaves the corresponding scope; physical placement depends on the runtime |
| **Heap / dynamically allocated memory** | Holds objects whose lifetimes do not necessarily match a single call | Requires an ownership/reclamation mechanism |
| **Static/global memory** | Stores values and references with long lifetimes | Easy to accidentally keep data alive for the lifetime of the process |
| **Runtime/allocator buffers** | Supports efficient allocation and execution | Being retained does not mean a leak |
| **Mapped memory / OS resources** | File sharing, page mapping, system buffers | Has its own limits and reclamation mechanisms |

In CPython, a local variable name typically holds a **reference to an object**, not a full copy of every object on the "stack". In C, a local automatic variable has storage following C's storage-duration rules, though physical location depends on the compiler. Therefore, one should not state "every variable lives on the stack, every object lives on the heap" as an absolute truth.

### 1.1. Variable Names, Pointers, References, and Objects Are Not Identical

Python example:

```python
a = [71, 72]
b = a
b.append(73)

print(a)  # [71, 72, 73]
print(b)  # [71, 72, 73]
```

The two names `a` and `b` both refer to **the same list object**. Reassigning `b` to another list only changes the name binding; `b.append(...)` mutates the shared list itself.

In C, a pointer can hold the address of a memory region, but **a numeric address is not proof that the object there is still alive**. After an object's lifecycle ends, using the old pointer as if the object still existed is invalid, regardless of whether the address looks the same as before.

### 1.2. Lifetime Matters More Than Address Location

When inspecting a pointer, you need to answer:

1. By what operation was the memory region created?
2. Who has the authority to decide when it is freed?
3. Is the object still within a **valid lifetime** at the time of use?
4. How many aliases are pointing to it?
5. Could another thread modify or reclaim it concurrently?

These questions matter more than merely looking at a hex address in a debugger.

## 2. The Allocate–Use–Reclaim Lifecycle

For a dynamically allocated region in C, a simple sequence can be:

```text
Request malloc(n)
    |
    v
malloc succeeds: receive pointer to n-byte block
    |
    v
Read/write within valid bounds and lifetime
    |
    v
Data no longer needed; ensure no valid user still uses it
    |
    v
free(ptr)
    |
    v
Block has been freed; all old access paths must stop being used
```

A conceptual diagram:

```mermaid
flowchart TD
    A["Unallocated"] --> B["malloc / create object"]
    B --> C{"Allocation succeeded?"}
    C -- "No" --> D["Handle resource shortage"]
    C -- "Yes" --> E["Object alive; valid access permitted"]
    E --> F["End of use / release properly"]
    F --> G["Memory no longer belongs to old object"]
    G -. "Access via old pointer" .-> H["Use-after-free: bug"]
    E -. "Forget to free when needed" .-> I["Possible memory leak"]
```

In garbage-collected languages, reclamation may be performed by the runtime after an object becomes **unreachable from access roots**. In safe Rust, many resources are reclaimed when **the owner goes out of scope** under ownership rules. One should not impose the `malloc/free` model directly onto every ecosystem.

### 2.1. "No Longer Needed" and "No Longer Referenced" Are Two Different States

An application cache can retain objects even though no user needs them anymore. That object is still **reachable** from a global dict and therefore cannot be collected as an unreferenced object.

Conversely, in C, a block may have **no pointer left that can reach it**, yet the program never called `free`. That block has usually leaked because the address needed to free it has been lost.

The key distinction is that **remaining access paths**, **remaining business need**, and **reclaimability** do not always coincide.

## 3. The Three Core Bugs: Definitions and Differences

### 3.1. Memory Leak

A common form of leak is **memory that was allocated but is no longer used or no longer has a valid path to be freed**, while the resource remains held. In GC languages, a similar phenomenon can appear when an object **still has strong references** yet no longer serves any requirement.

Typical consequences include:

- Memory consumption grows with the number of requests, screen openings, or events.
- The process can slow down due to garbage collection pressure, paging, or low memory.
- The service can be terminated by the operating system or container when exceeding limits.
- The system loses stability gradually over time, even though each individual operation appears correct.

**A memory leak does not necessarily cause an immediate crash.** Nor is it necessarily an invalid-pointer bug.

### 3.2. Dangling Pointer / Reference

A reference becomes **dangling** when the referenced object/memory region has **ended its lifecycle**, while an old path to it is still retained.

For example, two C pointers hold the address of the same block. When one pointer is used to free the block, the other pointer **does not automatically become safe**. It remains an alias to memory that no longer belongs to the old object.

**Merely having a dangling alias exist and actually using it are two different situations.** Not dereferencing or misusing it is required to avoid the bug; accessing through it can lead to UAF.

### 3.3. Use-After-Free (UAF)

UAF occurs when a program **uses an object/memory region after its valid lifetime has ended**, usually through a dangling pointer or alias. This is a severe memory-safety bug in languages that permit low-level access without full checking.

Possible consequences include:

- Reading stale or arbitrary data.
- Accidentally writing into memory already reused for another object.
- Corrupting allocator state or program data.
- Crashing the process; under some circumstances it can create a security vulnerability.

In C/C++, many UAF accesses produce **undefined behavior (UB)**: the language standard does not promise that the program will stop, report an error, or return any specific value.

### 3.4. Comparison Table

| Question | Memory leak | Dangling reference | Use-after-free |
| --- | --- | --- | --- |
| Core issue | Memory not reclaimed when needed | Reference path points to an expired object | Using an invalid reference path after reclamation |
| Has the old region necessarily been freed? | **No** | Usually its lifetime has ended | **Yes**, in the sense that its lifetime ended / allocation was reclaimed |
| Has an invalid access necessarily occurred? | No | No | **Yes** |
| Common symptom | Long-term memory growth | May not show an immediate symptom | Crash, data corruption, hard-to-reproduce bugs |
| Possible in manual C code? | Yes | Yes | Yes |
| Does GC eliminate all risk? | Does not eliminate holding useless memory | Prevents many kinds of dangling managed references | Does not eliminate UAF in native/FFI |

**Key takeaway:** a program can leak without UAF; it can have UAF without leaking; and a dangling pointer can exist before it is ever used.

## 4. Related Bugs: Double Free, Invalid Free, and Use-After-Scope

Leaks and UAF often appear alongside other lifecycle mistakes.

### 4.1. Double Free

A block is freed and then the program attempts to free the same block again using an old pointer. With standard C allocators, this is invalid and can corrupt heap management structures or be caught by tooling.

Example purely for **reading and analysis**—do not run the buggy line:

```c
#include <stdlib.h>

void example_bad(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;

    free(p);
    /* WRONG: free(p); - attempting to free an already freed block. */
}
```

### 4.2. Freeing Memory Without Authority to Free

Not every address may be passed to `free`. For instance, do not call `free` on a local automatic variable or a pointer into the middle of a `malloc` block in an invalid way.

```c
/* WRONG example if executed:
int x = 5;
free(&x);  // x was not allocated by malloc.
*/
```

Similarly, a function may **borrow** a pointer only to read it; the borrower must not decide on its own to free it when the contract does not transfer ownership.

### 4.3. Use-After-Scope

A local variable has a limited storage duration. Returning the address of a local automatic variable in C leaves the caller holding a pointer to storage that is no longer valid once the function returns.

```c
/* WRONG example; do not use:
int *bad_pointer(void) {
    int local = 42;
    return &local;  // address is no longer valid after leaving the function.
}
*/
```

This is an **object lifetime** bug, even without any `malloc` or `free`. It connects directly to reasoning about dangling references.

### 4.4. Out-of-Bounds Write Is Not the Same as UAF

Writing `array[n]` when an array only has valid indices `0..n-1` is an **out-of-bounds write**. It can corrupt the heap and produce symptoms similar to UAF, but the cause is different. When diagnosing, you must identify the kind of access rather than lumping every memory bug under "leak".

## 5. C in Practice: Allocation, Checking, and Owner-Based Deallocation

The C language provides dynamic memory management via APIs such as `malloc` and `free`. This flexibility comes with the responsibility of **tracking who owns each block and when the block remains valid**.

### 5.1. A Properly Managed Example

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 3;
    int *scores = malloc(count * sizeof *scores);

    if (scores == NULL) {
        fputs("Not enough memory\n", stderr);
        return EXIT_FAILURE;
    }

    scores[0] = 75;
    scores[1] = 80;
    scores[2] = 90;

    int total = scores[0] + scores[1] + scores[2];
    printf("Total = %d\n", total);

    free(scores);
    scores = NULL;  /* Avoid reuse through this variable itself. */
    return EXIT_SUCCESS;
}
```

In this example:

1. `malloc` requests a block for three integers.
2. `scores == NULL` checks for allocation failure.
3. Only elements within valid bounds are accessed.
4. Once finished, `free(scores)` reclaims the block.
5. `scores = NULL` reduces the risk of accidental reuse **through the variable `scores`**.

However, setting a variable to `NULL` **does not turn every alias to that block into NULL**. This is a crucial point.

### 5.2. Leaking by Losing the Original Pointer

```c
/* WRONG example, for analysis only:
int *p = malloc(100 * sizeof *p);
if (p == NULL) return;

p = malloc(200 * sizeof *p);
// No pointer to the first block remains to free it.
*/
```

If the second allocation succeeds and no other alias holds the first block, **the address of the first block is lost**, so the program has no normal access path left to free it. Depending on context, the second allocation also needs failure checking and freeing when no longer needed.

### 5.3. Another Pointer Still Dangles After `free`

```c
/* WRONG example if the commented accesses are performed:
int *a = malloc(sizeof *a);
if (a == NULL) return;

*a = 71;
int *b = a;      // b is an alias for the same block.
free(a);
a = NULL;       // Only a is changed to NULL.

// int lesson_id = *b;  // USE-AFTER-FREE: invalid.
// free(b);             // DOUBLE-FREE: invalid.
*/
```

The two pointers held the same **address** before deallocation, yet there is no automatic mechanism updating both. If a library retains `b` while the caller calls `free(a)`, the bug can manifest far away from the original deallocation site.

### 5.4. Do Not Use "Still Reads Correctly" to Judge Safety

An allocator might not have overwritten freshly freed bytes yet, so a buggy run may still "print 71". On another run, the block may already have been reused. Furthermore, the compiler is allowed to optimize assuming language rules hold, so the behavior of code containing UB is not something predictable from a memory dump.

**A seemingly correct output after UAF is not proof that the program is valid.**

## 6. Ownership Contracts in C APIs

Functions that allocate and functions that accept pointers need **ownership contracts**, not just parameter types.

For example, three distinct meanings:

```c
/* Function names and signatures are illustrative. */

/* Returns a pointer that the caller must free. */
char *create_title_copy(const char *source);

/* Borrows a pointer only for reading during the call. */
size_t title_length(const char *title);

/* Receives and takes over ownership of a block. */
void take_ownership(char *allocated_title);
```

A C signature **does not by itself fully encode** whether a pointer is borrowed, owned, nullable, or allowed to be retained after the call. Therefore, API documentation and agreements across library boundaries are essential.

### 6.1. Example Returning a Copy Owned by the Caller

```c
#include <stdlib.h>
#include <string.h>

char *copy_text(const char *source) {
    if (source == NULL) return NULL;

    size_t length = strlen(source);
    if (length == (size_t)-1) return NULL; /* Prevent length+1 overflow. */

    char *copy = malloc(length + 1);
    if (copy == NULL) return NULL;

    memcpy(copy, source, length + 1);
    return copy;
}

/* Caller example:
char *title = copy_text("Computer Science");
if (title != NULL) {
    // Use title while still owning it.
    free(title);
    title = NULL;
}
*/
```

In this example, the function allocates and **transfers ownership** to the caller. If no caller frees it, memory can leak. `source` must point to a valid NUL-terminated C string; that is a **precondition** that must be documented.

### 6.2. Error Paths Must Free Already Created Resources

A function initializing multiple objects can fail on the third step. If it already allocated two blocks in earlier steps, the error path must free the blocks it owns, rather than simply doing `return NULL`.

One way to reason about it:

```text
Create A succeeds -> now own A
Create B succeeds -> now own A and B
Create C fails    -> free B then A if not handed off to anyone
Return error      -> no orphaned blocks remain
```

In C, a centralized cleanup branch with a `cleanup` label sometimes helps avoid duplicating deallocation logic. The exact structure depends on the contract, as long as **each resource is reclaimed exactly once by the party with authority**.

### 6.3. `realloc` Can Invalidate Old Pointers

Do not overwrite an owning pointer directly with the result of `realloc` without checking, because `realloc` can fail and return `NULL` while the old block remains allocated.

```c
#include <stdlib.h>

/* owned points to a POINTER VARIABLE owned by the caller;
   new_size > 0; returns 1 on success, 0 on failure. */
int try_grow_buffer(unsigned char **owned, size_t new_size) {
    if (owned == NULL || new_size == 0) return 0;

    void *candidate = realloc(*owned, new_size);
    if (candidate == NULL) {
        /* On failure, *owned still holds the old block and ownership. */
        return 0;
    }

    *owned = candidate;  /* Update the pointer only on success. */
    return 1;
}
```

The function above takes the **address of the owning pointer variable**, so on failure it does not lose the address of the old block. Another simple approach is calling `realloc` into a **temporary variable right where `buf` is owned** and updating `buf` only on success:

```c
/* Suppose buf points to a valid malloc block and new_size > 0:
void *candidate = realloc(buf, new_size);
if (candidate != NULL) {
    buf = candidate;
} else {
    // buf still owns the old block;
    // handle error or continue using the old block.
}
*/
```

When `realloc` succeeds, the memory region may **move**; previous aliases into the old block must be considered invalid. Do not dereference them just because the address appears unchanged.

## 7. RAII and Smart Pointers in C++

C++ provides **RAII — Resource Acquisition Is Initialization**: binding resource ownership to the lifetime of an object; when the owning object is destroyed, its destructor is responsible for cleanup.

RAII applies not only to memory; it can also manage files, mutexes, and other resources.

### 7.1. `std::unique_ptr`: Single Owner

```cpp
#include <iostream>
#include <memory>
#include <string>

int main() {
    auto title = std::make_unique<std::string>("CS Fundamentals");
    std::cout << *title << '\n';

    // title manages the object automatically when leaving scope.
    return 0;
}
```

`std::unique_ptr` expresses **exclusive ownership** by type contract. No manual `delete` is needed in the normal execution path of this example.

### 7.2. Transferring Ownership with Move

```cpp
#include <memory>

void consume(std::unique_ptr<int> value) {
    // value is the owner within the function's scope.
}

int main() {
    auto p = std::make_unique<int>(71);
    consume(std::move(p));
    // After move, p no longer owns the previous object.
}
```

This is a major difference from a C function taking a raw pointer with unstated ownership. However, if you extract a **raw pointer** from a `unique_ptr` and use it after the owner is destroyed, you can still create a dangling pointer. Smart pointers help manage ownership, **not validate every non-owning alias**.

### 7.3. `std::shared_ptr`: Shared Ownership

`std::shared_ptr` manages object lifetime via shared ownership counting. The object is normally reclaimed when **no strong owners remain**.

```cpp
#include <memory>
#include <string>

int main() {
    auto a = std::make_shared<std::string>("Algorithms");
    auto b = a;  // Share ownership of the object.

    a.reset();
    // b still owns the object and can use it validly.
    return 0;
}
```

`shared_ptr` does not mean all concurrent accesses to the **managed object** are automatically thread-safe. Owner reference counting and mutating the inner data are two separate issues.

### 7.4. `shared_ptr` Cycles Can Cause Leaks

Two objects holding `shared_ptr`s to each other can keep **the ownership count from ever reaching 0**, even when no external owner remains.

```cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> next;
};

void make_cycle() {
    auto a = std::make_shared<Node>();
    auto b = std::make_shared<Node>();

    a->next = b;
    b->next = a;
    // End of function: both Nodes still hold strong ownership of each other.
}
```

The usual solution is `std::weak_ptr` for **non-owning links**, especially parent–child relationships or back-links. For example:

```cpp
#include <memory>

struct Child {
    std::weak_ptr<Child> peer;
};

void example() {
    auto a = std::make_shared<Child>();
    auto b = std::make_shared<Child>();
    a->peer = b;
    b->peer = a;
}
```

When you need to use the object from a `weak_ptr`, call `lock()` to obtain a live `shared_ptr` if the object still exists. **Never blindly turn a weak reference into a live pointer without checking.**

## 8. Rust: Ownership, Borrowing, and Lifetimes in Safe Code

Rust designs **ownership** and **borrowing** rules so that many memory management bugs are caught **at compile time**, before the program runs.

### 8.1. A Value Has an Owner

```rust
fn main() {
    let title = String::from("Computer Science");
    print_title(&title);  // Borrow for reading.
    println!("{}", title);  // Owner can still use it.
}

fn print_title(title: &str) {
    println!("{}", title);
}
```

The `&str` parameter in the example borrows the string data for reading. The function does not own the `String` and does not decide to drop it.

### 8.2. Move Leaves the Old Name Without Ownership

```rust
fn main() {
    let a = String::from("CS");
    let b = a; // Ownership transferred.
    println!("{}", b);

    // println!("{}", a); // Compile error: moved out of a.
}
```

For values with move semantics such as `String`, the compiler prevents using the old name after ownership has moved. This is not "setting `a = NULL` at runtime", but a static check enforced by the language.

### 8.3. The Borrow Checker Prevents References From Outliving Data

```rust
/* Example that does not compile, for illustration only:
fn invalid() -> &String {
    let s = String::from("CS");
    &s // Returning a reference to s, which is dropped on function exit.
}
*/
```

Safe Rust rejects this kind of invalid-lifetime reference use. The checker's scope also covers rules for **exclusive mutable borrows** and **shared read-only borrows**.

### 8.4. Guarantees Must Be Stated Accurately

- **Safe** Rust provides strong guarantees against common UAF bugs governed by borrow/ownership rules.
- `unsafe` code, **raw pointers**, C/C++ FFI, or library implementations that violate safety invariants can still produce UAF/UB.
- Ownership **does not automatically prevent every kind of leak**. For example, `Rc` can form strong reference cycles; `std::mem::forget` can intentionally skip running destructors.
- No language automatically ensures that business design, transactions, or distributed systems are correct.

Therefore, the accurate statement is that **Rust shifts many lifetime bugs to static checks in safe code**, rather than "Rust cannot possibly have any memory bug or leak".

## 9. GC: What Does Garbage Collection Help With, and What Does It Not?

**Garbage collection (GC)** manages object reclamation via the runtime, typically based on **reachability from a set of reference roots**.

In GC languages, programs normally do not manually `free` ordinary managed objects. This avoids a broad class of dangling pointer/UAF bugs caused by manual deallocation.

### 9.1. Reachable Objects Cannot Be Treated as Garbage

Python example:

```python
all_reports: list[dict] = []


def record_report(report: dict) -> None:
    all_reports.append(report)


record_report({"course_id": 7, "learners": 100})
```

Every report appended to `all_reports` remains **reachable from a global variable**. Even though the rest of the program no longer needs older reports, the GC cannot guess "this data has lost its business value" and free it.

### 9.2. GC Does Not Mean RAM Is Always Returned Immediately to the OS

A runtime may reclaim objects while keeping memory regions for future allocations. The allocator may also retain arenas or caches. Hence, **process memory (RSS) not dropping** is insufficient to conclude objects are leaking.

Distinguish between:

- Memory of **live objects**.
- Memory the allocator retains but can **reuse**.
- Fragmented memory.
- Native memory and system buffers.
- Resident/virtual memory as measured by the OS.

### 9.3. Python: Reference Counting and Cycle Collection

In **CPython**, reference counting plays the primary role in managing many objects, and a cyclic garbage collector handles eligible groups of objects with reference cycles.

```python
class Node:
    def __init__(self):
        self.next = None


a = Node()
b = Node()
a.next = b
b.next = a

del a, b
# Under CPython and appropriate collection conditions, GC can reclaim
# the cycle once it is no longer reachable from reference roots.
```

A Python reference cycle does not automatically mean a "permanent leak", unlike a **strong ownership cycle via `std::shared_ptr`** in C++ without a GC for it.

However, objects still referenced from globals, caches, callbacks, tracebacks, or native code can still stay alive longer than intended.

### 9.4. Other Languages' GCs Have Their Own Specific Rules

Java, JavaScript, and other managed runtimes use different GC strategies involving generations, mark-sweep, compaction, or related algorithms. You should not treat the observation "CPython typically frees when reference count hits zero" as a collection-timing guarantee across all GC languages.

## 10. Memory Leaks in Python: Caches and Strong References

A common real-world bug is not "forgetting to call `free`", but **continuously adding objects to a long-lived structure**.

### 10.1. Unbounded Cache Example

```python
unbounded_cache: dict[int, bytes] = {}


def cache_payload(course_id: int, payload: bytes) -> None:
    unbounded_cache[course_id] = payload
```

If IDs keep growing or older data is no longer needed, the entry count in `unbounded_cache` can grow without bound under load. GC will not collect `payload`s still referenced by the cache.

A bounded cache is one option:

```python
from functools import lru_cache


@lru_cache(maxsize=128)
def compute_course_summary(course_id: int) -> tuple[int, int]:
    # Illustrative computation; not a DB query.
    return course_id, course_id * 2


print(compute_course_summary(7))  # (7, 14)
```

`maxsize=128` limits the number of entries retained under the decorator's policy. It does not guarantee a fixed **total byte size** if keys and values vary widely in size. Choosing limits must account for memory targets, latency, correctness, and cache invalidation.

### 10.2. User-Dependent Data and Caches

Caching learner profile data raises additional questions:

- Do keys include appropriate **tenant and access permissions**?
- When data is updated, how does the cache expire or invalidate?
- Is personal data retained longer than policy allows?
- Is there a TTL or capacity limit?

A cache can simultaneously cause memory pressure, **stale data** bugs, or **cross-scope data leaks**. The fix is not always removing the cache, but designing it with **clear lifecycle and access contracts**.

### 10.3. References Retained by Closures/Callbacks

```python
callbacks = []


def register_callback(large_report: bytes) -> None:
    def callback() -> int:
        return len(large_report)

    callbacks.append(callback)
```

Each closure references `large_report`. If `callbacks` is a long-lived list and old callbacks are never removed, large data can remain retained even after the screen is closed or the task finishes.

The solution is to **unregister at end of lifecycle**, or avoid capturing large data in the closure if only a small value like its length is needed:

```python
callbacks = []


def register_length_callback(report: bytes) -> None:
    length = len(report)
    callbacks.append(lambda: length)
```

The second version only captures `length` rather than holding the entire `report` inside the closure. It still requires a policy to bound callback count.

## 11. Weak References: Observing Objects Without Extending Lifetimes

A **strong reference** contributes to keeping an object reachable. A **weak reference** allows observing an object **without preventing it from being reclaimed**.

### 11.1. Python `weakref`

```python
import weakref


class Course:
    def __init__(self, code: str):
        self.code = code


course = Course("CS101")
weak_course = weakref.ref(course)

current = weak_course()
if current is not None:
    print(current.code)  # CS101

del current
del course

# Once no strong references remain and the object has been reclaimed,
# weak_course() returns None.
```

Not all Python objects support weak references directly; for example, certain built-in types and classes with specific `__slots__` configurations have restrictions. Nor should you assume **GC timing** is identical across every Python implementation.

### 11.2. A Weak Reference Is Not Guaranteed Access

When the caller invokes `weak_course()`, the object may already have been reclaimed, yielding `None`. Therefore:

1. Obtain a temporary strong reference when needed.
2. Check that the object is still alive.
3. Use it only while holding an appropriate strong reference.

Do not use a weak reference for data the program **must keep alive**, unless another strong owner holds it by contract.

### 11.3. When Are Weak References Useful?

- Auxiliary lookup tables that do not need to own the object.
- Observer lists that must avoid keeping subjects alive too long.
- Secondary caches that may lose entries when no external owner remains.

Weak references do not replace lifecycle management for listeners, locks, or transactions. They are **a tool for non-owning relationships**.

## 12. JavaScript: Retained Listeners, Timers, and DOM Objects

In a web application, repeatedly opening and closing screens can create callbacks, timers, or references to DOM objects. If a long-lived component retains those callbacks, the screen's memory may not be reclaimed when the user navigates away.

### 12.1. Registering and Unregistering Along the Lifecycle

```javascript
function attachClickCounter(button) {
  let clicks = 0;
  function onClick() {
    clicks += 1;
    console.log(clicks);
  }

  button.addEventListener("click", onClick);

  // Return a cleanup function for when the component no longer needs the listener.
  return function detach() {
    button.removeEventListener("click", onClick);
  };
}

// const detach = attachClickCounter(button);
// When the screen/component ends: detach();
```

`removeEventListener` requires a reference to the **exact callback** that was registered, along with relevant options such as capture flags. Passing a new anonymous function does not match the old callback.

### 12.2. A Listener Does Not Automatically Mean a Leak

If the DOM button, the listener, and the closure all become unreachable from access roots, the GC can reclaim the entire connected group. A leak happens when **a long-lived source still retains** the node/callback or data through them, such as:

- A global event registry.
- A listener on an object outliving the screen, such as `window`.
- An uncancelled timer.
- A callback collection in a singleton service.

Therefore, **inspect the retaining path** with heap snapshot tools rather than concluding a leak solely from seeing a listener.

### 12.3. When Is `WeakMap` Useful?

In JavaScript, `WeakMap` lets you associate data with **object keys** weakly, suitable for metadata where you do not want to extend the key object's lifetime just because an entry remains in the map. It is **not a general-purpose dictionary** for string or number keys like `Map`.

```javascript
const metadata = new WeakMap();
const node = { id: 71 };

metadata.set(node, { selected: true });
console.log(metadata.get(node)); // { selected: true }
```

Using `WeakMap` should be driven by lifecycle relationships, not mechanically replacing every `Map` to "prevent leaks".

## 13. Memory Leaks vs. OS Resource Leaks

Not every resource problem is a **heap leak**.

| Resource | Leak example | Consequence |
| --- | --- | --- |
| Heap memory | No-longer-needed objects still retained | RAM growth, GC pressure |
| File descriptor / handle | Opening files without closing | Hitting handle limit |
| Socket / network connection | Creating connections without releasing | Exhausting ports/resources, retaining buffers |
| DB connection | Not returning connections to pool | Pool exhaustion, waiting requests |
| Threads / tasks | Spawning continuously without termination | Stack memory and scheduler resource growth |
| Timers / subscriptions | Registering endlessly without unsubscribing | Callbacks and related objects retained |

A file-managing object might take very little RAM while holding a file descriptor whose limit is much smaller than RAM capacity.

### 13.1. `with` Binds Resource Lifetime in Python

```python
from pathlib import Path


def read_lesson(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
```

A context manager calls the file-closing step when exiting the block, including when errors arise per the object's protocol. This reduces the risk of forgetting to close.

### 13.2. Not Every Context Manager Closes a Connection

With `sqlite3`, using `with conn:` primarily manages transactions; it **does not automatically close the connection**. To ensure closing, you can use `contextlib.closing` or an appropriate lifecycle manager:

```python
from contextlib import closing
import sqlite3


def count_courses() -> int:
    with closing(sqlite3.connect(":memory:")) as conn:
        with conn:
            conn.execute("CREATE TABLE course (id INTEGER PRIMARY KEY)")
            conn.execute("INSERT INTO course (id) VALUES (7)")

        row = conn.execute("SELECT COUNT(*) FROM course").fetchone()
        assert row is not None
        return int(row[0])


print(count_courses())  # 1
```

In real database systems, a **connection pool** may be used. "Closing" at the application layer sometimes means **returning the connection to the pool**, not always closing the physical socket immediately; you must understand the library interface in use.

### 13.3. Managed Resources vs. Native Resources

A Python object may wrap a native buffer or OS connection. Having the GC reclaim it "at some point" does not always satisfy the need for **timely release**. For resources requiring prompt release, prefer explicit lifecycle mechanisms such as `with`/`close`, RAII, or scoped ownership.

## 14. Dangling References From Data Movement or Structural Mutation

Direct `free` is not the only thing that invalidates an old access path. A data structure can **relocate its storage** when growing or deleting elements.

### 14.1. `std::vector` in C++

```cpp
#include <vector>

int main() {
    std::vector<int> values{71, 72};
    int *first = &values[0];

    values.push_back(73);
    // If the vector reallocates, first is no longer valid.
    // DO NOT dereference first here.

    return 0;
}
```

`push_back` **can** trigger reallocation when capacity is insufficient; when that happens, old element pointers, references, and iterators become invalid. A single run not reallocating does not make code relying on `first` after mutation generally safe.

### 14.2. Identity Invariants vs. Address Invariants

An object can be identified by a **business ID** in a database, whereas a memory address is just a transient detail. For data that can move or be restructured, keeping a **re-validated ID/index** or a reference with a clear lifetime contract can be safer than holding long-lived raw pointers.

Not every index is stable either: deleting an element from a list can shift the positions of subsequent elements. You must know **the contract of the data structure itself**.

### 14.3. Iterator Invalidation Is a Close Cousin of UAF

After mutating a container, an iterator may become invalid even though the program never explicitly called `free`. In C++, iterator invalidation rules differ across `vector`, `list`, `unordered_map`, and specific operations. Never apply a blanket rule like "every iterator lives until the container is destroyed".

## 15. Concurrency: Who Is Using It While Another Frees It?

In multithreaded programs, lifecycle bugs gain a **cross-thread timing** dimension.

A conceptual scenario:

```text
Thread A: receives pointer to object X.
Thread B: decides X is no longer needed, frees X.
Thread A: continues reading attributes of X.
        -> possible use-after-free.
```

### 15.1. Check-Then-Use Is Not Atomic

The rule "if the pointer is not NULL, read it" cannot guarantee safety if another thread can free the object **right after the check**.

Correctness requires synchronization and lifetime contracts, such as:

- Appropriate locks/mutexes protecting the entire access window.
- Properly synchronized shared ownership.
- Reading immutable snapshots with guaranteed lifetimes.
- Specialized techniques like hazard pointers or epoch-based reclamation in concurrent structures, when justified and well understood.

Do not build custom lock-free reclamation schemes just to replace a mutex without strong performance requirements and thorough verification.

### 15.2. The ABA Problem

Conceptually, a memory location can:

1. Hold object A.
2. Be freed.
3. Be reallocated and hold object B **at the exact same address**.

If an algorithm only compares addresses, it may assume "nothing changed". This is one source of the **ABA problem** in certain concurrent algorithms. Equal addresses **do not prove the same object lifecycle**.

### 15.3. Persistent Data Still Needs Its Own Mechanisms

Even when a program uses safe Rust or proper GC, two concurrent requests updating a course record can still cause a **lost update** in the database. Memory safety and transactional consistency are **two different problems**.

## 16. Analyzing Memory Cost by Request Count

A small but repeated leak can grow into a major problem.

Suppose each request retains an additional object of effective size `b` bytes; after `r` requests:

$$
M(r) = M_0 + b\,r.
$$

With `b=2\ \text{KiB}` and `r=500\,000`:

$$
\Delta M = 2\times500\,000\ \text{KiB}
=1\,000\,000\ \text{KiB}
\approx 976.6\ \text{MiB}.
$$

This is an **illustrative model**, not a promise that process RSS will increase by that exact amount. Object overhead, allocator metadata, and GC behavior can make actual measurements differ.

### 16.1. Linear Leaks vs. Legitimate Data Growth

Suppose a service needs to keep 100 lessons in a cache and the number of lessons is stable. If every full-content read appends another 100 copies to a global list, usage trends upward with read count: that is a sign of a load-driven leak.

Conversely, a system that just ingested 1 million records that **genuinely need to stay in memory** may use more RAM without having a memory leak. Ask: **is the data still needed, or has its business lifecycle ended?**

### 16.2. Peak Memory and Total Allocations Are Different Quantities

An algorithm can:

- Allocate many GiB cumulatively across thousands of iterations.
- Free/reuse continuously.
- Have only a few MiB **live at any moment**.

Thus, distinguish **total allocated bytes**, **live/retained bytes**, **peak memory**, and **RSS**. They answer different performance questions.

### 16.3. Space Complexity

If every request adds a new entry to an unbounded cache, space can be `O(r)` in the number of distinct requests. A cache bounded by entry count can hold `O(K)` entries, where `K` is the limit; however, **entry size** and peak memory may still need separate bounds.

## 17. Low-Level Bug Detection: AddressSanitizer and LeakSanitizer

**Sanitizers** are diagnostic tools that can detect certain memory errors when running a program built or configured with instrumentation.

### 17.1. AddressSanitizer (ASan)

ASan is commonly useful for detecting:

- Heap use-after-free accesses.
- Certain out-of-bounds memory accesses.
- Certain forms of use-after-scope / use-after-return.
- Other memory bugs depending on compiler and runtime support.

**Illustrative** compilation command for a C environment supporting Clang or GCC with ASan:

```bash
cc -g -O1 -fsanitize=address -fno-omit-frame-pointer \
   example.c -o example_asan

./example_asan
```

In this lesson's workflow, **do not run the command above**. Command-line syntax and availability depend on the platform, compiler, and linking setup. When using the tool, run it on controlled test code.

### 17.2. ASan Detects Issues When the Buggy Path Executes

A program with a UAF bug on an unexecuted branch may go undetected simply because the build enabled a sanitizer. Appropriate test cases are needed to **exercise the buggy path**.

Moreover, an ASan report describes what was observed in the instrumented environment; it is not a formal proof that the program is completely bug-free.

### 17.3. LeakSanitizer (LSan)

LSan detects allocations that remain unfreed in scenarios the tool can track. It can integrate with ASan on certain platforms or run with separate configuration depending on the compiler/runtime.

Points to remember:

- Not all operating systems/compilers offer identical support.
- Native libraries, custom allocators, or process termination behavior can affect reports.
- A block referenced from a global variable may be classified differently from a truly orphaned block; do not lump every "still reachable" report together as the same kind of business leak.

### 17.4. Allocation and Deallocation Traces

A useful report typically answers:

1. Where was the memory **allocated**?
2. Where was it **freed**?
3. On **which line and call path** did the invalid access happen?

For UAF, these three milestones form a far clearer causal chain than looking solely at a memory address or the final crashing instruction.

## 18. Valgrind, Debuggers, and Each Tool's Limits

**Valgrind Memcheck** on supported platforms can help detect:

- Certain invalid memory accesses.
- Uses of uninitialized values under the tool's tracking model.
- Orphaned or still-reachable memory blocks at program exit.

Illustrative command on a platform with Valgrind installed:

```bash
valgrind --leak-check=full --show-leak-kinds=all ./example
```

Valgrind can slow program execution significantly. Nor does it replace every verification mechanism or enjoy full support across every OS, architecture, or program type.

### 18.1. Debuggers Help Inspect State

A debugger can:

- Set breakpoints at allocation and deallocation functions.
- Inspect call backtraces.
- Examine pointer variables and owner state.
- Track when an object is destroyed.

However, relying solely on a debugger cannot catch every bug, especially timing-dependent concurrency bugs, compiler optimization effects, or long-term load leaks.

### 18.2. Sanitizers and Memory Profilers Serve Different Goals

| Tool | Primary goal | What it does not guarantee |
| --- | --- | --- |
| ASan | Detect many invalid memory accesses while running instrumented code | Does not cover unexecuted branches or every allocator |
| LSan | Find many forms of unfreed allocations | Does not automatically determine business necessity of caches |
| Valgrind Memcheck | Track many heap/uninitialized-value bugs on supported platforms | Not optimal or supported in every environment |
| Debugger | Trace specific control flows and concrete state | Does not prove absence of memory bugs |
| Heap profiler | Measure live objects, retaining paths, or allocations | Does not necessarily pinpoint a low-level UAF |
| RSS monitoring | Observe process resident RAM usage | Does not prove presence or absence of leaks |

**Combining tools according to a bug hypothesis** is usually more effective than turning on one tool and expecting every answer.

## 19. Python `tracemalloc`: Tracking Runtime-Recorded Allocations

In Python, `tracemalloc` records many memory allocations traced by Python, allowing snapshot comparisons to find where growth originates.

### 19.1. Before-and-After Snapshot Example

```python
import tracemalloc


def build_reports(n: int) -> list[bytes]:
    return [bytes(2048) for _ in range(n)]


tracemalloc.start()
before = tracemalloc.take_snapshot()

reports = build_reports(1000)

after = tracemalloc.take_snapshot()
for stat in after.compare_to(before, "lineno")[:5]:
    print(stat)

# Drop reference when no longer needed:
del reports
tracemalloc.stop()
```

Note: because `reports` is still held when `after` is taken, growth in that snapshot **is intentional in the example**. To conclude a leak, inspect after the data's business lifecycle has ended and across repeated load–idle cycles.

### 19.2. Why `tracemalloc` Does Not Measure All RAM

`tracemalloc` tracks allocations integrated with Python's tracing hooks. It may **not fully see native memory** managed outside that mechanism, such as certain C extensions or libraries performing their own allocations. If RSS grows while Python snapshots stay flat, investigate native allocations, allocator caches, mmap, and other resources.

### 19.3. Reading Snapshots by Retaining Path

An allocation site appearing high in statistics is not enough to conclude it is buggy. Determine:

1. Which operation allocated the objects?
2. After the operation completes, what still holds references to them?
3. Does the count of **live** objects grow with distinct requests?
4. Is a legitimate cache or buffer retaining them for reuse?

In runtimes offering heap snapshots and retaining paths, a chain like `root -> global cache -> callback -> large data` is far stronger evidence than an RSS number alone.

## 20. Systematic Diagnosis: From Symptom to Hypothesis

A workflow for investigating leaks in a learning service:

### Step 1 — Identify the Symptom and Unit of Measurement

Record which memory is growing: RSS, heap used, Python object count, native heap, file descriptors, or DB connections. Different metrics can climb together yet require different fixes.

### Step 2 — Create a Repeatable Workload

Simulated example:

```text
1. Start the service in a known state.
2. Call the lesson-reading API 1,000 times with the same set of IDs.
3. Let tasks finish and allow GC to run per runtime behavior.
4. Measure live heap and unclosed resources.
5. Repeat 3–5 cycles under comparable conditions.
```

Do not draw conclusions from a single measurement taken right as the system warms up a cache.

### Step 3 — Compare After Idle Phases

If live objects grow steadily after each load–idle cycle while business data does not grow, search for retaining paths. If only RSS rises once and then plateaus, it may be **warm-up, buffer allocation, or the allocator retaining memory for reuse**.

### Step 4 — Isolate by Feature Group

Compare processing paths:

- Read-only course list API.
- Large report generation API.
- CSV import pipeline.
- Listener registration/unregistration.
- Periodic background jobs.

A growth pattern appearing only when opening and closing reports suggests inspecting listeners, caches, and closures on that flow.

### Step 5 — Pick Tools Matching Language and Bug Type

If C/C++ crashes on a freed address, prioritize sanitizers and allocation/deallocation backtraces. If long-lived Python objects accumulate, use snapshots and heap profilers. If DB connections remain held, inspect pools and `close` paths.

### Step 6 — Fix Ownership/Lifecycle, Not Just Symptoms

Restarting the process nightly or adding RAM can be temporary mitigation, but neither fixes retained references or stale-memory accesses.

### Step 7 — Write Regression Tests

Create tests for:

- Error paths after part of a resource set has been acquired.
- Repeated creation and destruction of objects.
- Empty inputs and large payloads.
- Concurrent updates when shared state exists.
- Behavior when the allocator or an external service reports errors.

**A report should tie back to a root cause and reproduction condition**, not merely state "memory seems to go up".

## 21. Designing to Avoid Bugs in Real Services and Systems

### 21.1. Clear Lifecycle Rules Beat Memorizing Every `free` Call

In any language, answer:

- Who creates the resource?
- Who owns it?
- Who may **borrow** it and until when?
- Who frees it?
- If an error occurs midway, where is the cleanup path?

A module with a clear API reduces free-roaming resource paths; conversely, **too many layers of abstraction without contracts** obscure who the real owner is.

### 21.2. Prefer Structures With Deterministic Lifetimes

For example:

- C++: `std::vector`, `std::string`, `std::unique_ptr` instead of raw pointer management in many cases.
- Python: context managers for files and transactions; lists/dicts bounded to need.
- JavaScript: cancel listeners/timers/subscriptions when components unmount.
- Rust: apply ownership/borrowing, prefer safe code, and minimize `unsafe`.

### 21.3. Ensure Failures Leave No Orphaned Resources

A data-fetching API might open a file and then fail while parsing. A DB transaction might write partially before the network drops. Design for:

- Cleanup via `finally`/context managers/RAII.
- Rollback when a transaction does not complete per contract.
- Timeouts and controlled task cancellation.
- Never using references to buffers already returned to a pool.

### 21.4. Manage Caches According to Data and Real Load

A cache should declare:

- Keys and user/tenant scope.
- Item count and/or byte capacity bounds.
- Lifetime/TTL and eviction policy.
- Update/invalidation behavior when source data changes.
- Safeguards against retaining large objects via unnecessary closures or listeners.

### 21.5. Connection to Security

UAF in native code can become a **memory-safety vulnerability**. Attackers may manipulate data and timing to cause a program to use reallocated memory. Therefore:

- Do not treat UAF as "just a crash bug".
- Use compiler hardening and sanitizers during appropriate testing.
- Audit FFI boundaries, buffers, and native libraries.
- Reduce process privileges and limit attack surface.
- Patch bugs, update dependencies, and add regression tests.

The goal is **preventing lifecycle bugs by design** rather than relying on a single defense layer.

## 22. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "A memory leak is accessing after `free`" | A leak is failing to reclaim when needed; accessing after reclamation is UAF |
| "Having a pointer means the object still exists" | A pointer can dangle after the object's lifetime ends |
| "`free(p)` sets all aliases to NULL" | No; other pointers can still point to the freed block |
| "If it didn't crash, UAF is harmless" | It is undefined behavior; an accidental result is no guarantee |
| "A single forgotten `free` always raises RSS immediately" | Allocators, workload, and OS behavior can mask symptoms |
| "Every bad pointer bug is UAF" | It could be uninitialized, out-of-bounds, use-after-scope, etc. |
| "GC eliminates all memory leaks" | GC will not collect objects still strongly referenced even if unneeded |
| "Python reference cycles always leak" | CPython has an appropriate cycle collector |
| "`shared_ptr` never leaks" | Strong ownership cycles can keep objects alive forever |
| "Rust can never leak or have UAF in any case" | Safe Rust has strong guarantees, but `unsafe`/FFI and certain retention patterns still have limits |
| "`unique_ptr` automatically makes extracted raw pointers safe" | Raw pointers can dangle once the owner is destroyed |
| "`with conn` in sqlite3 always closes the connection" | The connection context manager handles transactions, not auto-closing |
| "RSS not dropping proves a memory leak" | The allocator/GC may keep memory for reuse |
| "One clean sanitizer run means code is bug-free" | Only executed paths and bugs within detection scope are checked |
| "Putting a dict cache in place is always a safe optimization" | Unbounded caches can grow RAM and retain stale data |
| "Async or classes solve everything" | Concurrency, ownership, and lifetimes still need explicit design |

## 23. Practice Exercises and Suggested Answers

### Exercise 1 — Distinguishing the Three Concepts

Given three scenarios:

1. A C function allocates a block and loses all pointers to it without calling `free`.
2. Variable `b` still holds the address of a block already freed via `a`.
3. The program reads `*b` after step 2.

Name each scenario accurately.

**Answer:** (1) memory leak, (2) dangling pointer, (3) use-after-free. Merely having a dangling pointer does not mean a UAF access has already occurred.

### Exercise 2 — Why Setting `NULL` Is Not Enough

A C snippet executes `int *a = malloc(...); int *b = a; free(a); a = NULL;`. Does `b` automatically become `NULL`? Is dereferencing `b` still allowed?

**Answer:** No. `b` is a separate alias and does not change automatically; the block's lifetime has ended, so `b` must not be dereferenced.

### Exercise 3 — A Program Still Prints the Old Number

A C program calls `free(p)`, yet `printf("%d", *p)` happens to print the previous value. Can you conclude the operation is safe?

**Answer:** No. This is undefined behavior caused by UAF; the output of one run guarantees nothing for the next run, another compiler, or different data.

### Exercise 4 — Double Free vs. Safe `NULL` Free

Why is `free(p); free(p);` typically wrong, whereas `free(NULL);` is permitted by C?

**Answer:** The first `free(p)` frees the block; if `p` still retains its old value, the second call tries to free an already reclaimed block, which is invalid. `free(NULL)` is defined to perform no operation. Setting `p = NULL` protects only that pointer variable, not its aliases.

### Exercise 5 — Reference to a Local Variable

A C function returns `&local` where `local` is an automatic variable. Why is the pointer no longer valid to use after the function returns?

**Answer:** The lifetime of the local variable ends upon leaving its scope, so the pointer becomes dangling. Calling `free` is not required to create an expired-lifetime bug.

### Exercise 6 — Unbounded Cache Entries

A global dict retains every report ever requested and never evicts entries. Why doesn't the GC "automatically clean up old reports"?

**Answer:** The dict holds strong references from a live root, so the reports remain reachable. You need cache bounds, expiration, or reference removal by contract.

### Exercise 7 — `shared_ptr` Cycles

Two C++ objects use `shared_ptr` to point to each other. Once no external variables hold them, what can happen? Name a mechanism to reduce this risk.

**Answer:** Each object's strong owner count can remain greater than 0 because they hold each other, causing a leak. Use `weak_ptr` for non-owning links where appropriate.

### Exercise 8 — Rust and Moves

With `let a = String::from("CS"); let b = a;`, why does safe Rust reject reusing `a` as the string owner? Does this guarantee `unsafe` code or FFI is always right?

**Answer:** Ownership of the `String` moved to `b`, so reusing `a` is rejected statically. `unsafe`/FFI still require the programmer to uphold safety invariants.

### Exercise 9 — Process Memory Does Not Drop

After finishing a heavy task, the RSS graph does not drop, yet a heap snapshot shows live object counts returned to a steady baseline. Can you conclude there is a memory leak?

**Answer:** Not yet. The allocator may be keeping memory for reuse. Measure live/retained objects, allocator/native memory, and trends over multiple cycles.

### Exercise 10 — Long-Lived Listeners

Each time a web screen opens, it registers a listener on `window` without unregistering on close. Explain why memory can grow.

**Answer:** `window` is long-lived; the listener and its closure can retain screen data, preventing GC from collecting it. Unregister the exact callback and inspect retaining paths.

### Exercise 11 — Why Not Use Only `tracemalloc`?

A C extension allocates large native buffers outside the hooks tracked by `tracemalloc`. Why might snapshots miss that memory?

**Answer:** `tracemalloc` does not measure all RAM used by a process; combine it with appropriate native memory, RSS, and allocator tracking tools.

### Exercise 12 — Choosing Tools

Choose an appropriate tool or method for three scenarios: C++ accessing a pointer after `delete`; Python retaining a report list forever; a service running out of DB connections.

**Suggested answer:** ASan and allocation/free backtraces for C++; heap snapshots/`tracemalloc` plus reference inspection for Python; pool/connection metrics and resource cleanup auditing for the DB.

### Exercise 13 — `std::vector` Reallocation

Why might `&values[0]` become unusable after `values.push_back(...)`?

**Answer:** `vector` may reallocate its storage buffer if capacity is insufficient. Pointers to old elements become invalid if that occurs; consult container invalidation rules.

### Exercise 14 — Growth Formula

Each handled request leaves behind 4 KiB of unneeded data. After 100,000 requests, roughly how many MiB of extra retained data accumulate, ignoring overhead?

**Answer:** `400,000` KiB, which equals roughly `390.625` MiB. This represents data volume under a simple model, not an exact RSS prediction.

### Exercise 15 — RAM Leak vs. OS Resource Leak

A process opens files across thousands of requests and forgets to close them; the heap barely grows, yet the process can no longer open files. Why?

**Answer:** File descriptors/handles are resources with their own limit. This is a **resource leak**, which does not necessarily appear as large heap growth. Use `with` or an equivalent closing mechanism.

### Exercise 16 — Proposing a Strategy for a Learning Service

A Python service builds progress reports by querying a DB, assembling a result dict, placing it in a global cache, and returning JSON. Over days, memory rises steadily. Outline investigation steps and two remediation approaches.

**Suggestion:** Measure cache entry count and size across load–idle cycles; compare snapshots; check whether entries are expired or still actively needed; check closures/listeners and native allocations. Options include using a bounded cache/TTL, dropping references when lifetimes end, or caching only compact summaries under stable keys with an invalidation policy.

## 24. Checklist Before Completing a Memory-Using Feature

1. **Lifecycle:** When is data created and when is it no longer needed?
2. **Ownership:** Who is responsible for reclaiming the resource?
3. **Borrows and aliases:** Which components hold references to the same object?
4. **Deallocation:** Is there any path that frees too early, twice, or never?
5. **Lifetimes:** Are there pointers to local variables or invalidated container elements?
6. **Error paths:** If an allocation or query step fails, are prior resources cleaned up?
7. **Caches:** Are entry/byte limits, TTLs, and invalidation rules explicitly defined?
8. **GC:** Do any strong references from globals, callbacks, closures, or registries hold unneeded objects?
9. **Weak references:** Are non-owning relationships appropriate, and is a vanished target handled?
10. **OS resources:** Are files, sockets, timers, tasks, and connection pools closed/returned per lifecycle?
11. **Concurrency:** Could anyone access the object while another thread reclaims it?
12. **Data structures:** Do insertions/deletions invalidate existing iterators or pointers?
13. **Tooling:** Which sanitizer, heap profiler, or pool statistics match the bug hypothesis?
14. **Measurement:** Have RSS, live heap, peak, total allocations, and native memory been separated?
15. **Testing:** Have repeated load, error paths, large inputs, empty inputs, and concurrent updates been tested?
16. **Security:** Do native/FFI layers have clear ownership boundaries and memory-safety testing?
17. **Contracts:** Does the caller know whether a function transfers ownership or returns only a borrowed reference?
18. **Reproduction:** Can the failure condition be stated clearly and verified with a regression test?

**Remember:** A **memory leak** is the problem of **failing to reclaim data or resources when no longer needed**; a **dangling reference** is a path to an expired object; **use-after-free** is **using that path after the memory has been reclaimed**, which can cause undefined behavior and security vulnerabilities. GC reduces the burden of manual deallocation but cannot tell which cache entry or listener has lost its business value; RAII, smart pointers, and safe Rust clarify ownership in different ways yet still require honoring their contracts. To build durable programs, design **ownership and lifetimes from the start**, bound long-lived resources, handle concurrency and errors properly, and verify with **appropriate memory measurements, sanitizers/profilers, and repeatable load–idle tests**.
