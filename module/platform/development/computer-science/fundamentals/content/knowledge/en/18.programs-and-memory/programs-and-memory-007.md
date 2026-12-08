# Ownership, Resource Borrowing, and Cleanup Responsibility

A program opens a file to read data, allocates memory for processing, holds a lock to update a shared structure, and then writes results to a database. Files, memory, locks, and transactions all have lifecycles. If the program **forgets to release**, it can exhaust resources; if it **releases too early**, code that still needs the resource can fail; if **two places both think they are responsible for cleanup**, it can close or free twice. Such bugs often stay hidden in small examples yet make long-running services unstable.

Suppose a function opens a file and raises an exception before closing:

~~~python
def load_first_line_bad(path: str) -> str:
    stream = open(path, "r", encoding="utf-8")
    line = stream.readline()
    process(line)             # May throw an exception.
    stream.close()            # Not executed if process fails.
    return line
~~~

In this example, `stream.close()` has no guaranteed execution path when `process` fails. A better approach for Python file objects is placing the operation inside a **resource management context**:

~~~python
def load_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        process(line)
        return line
~~~

The `with` block invokes the context exit mechanism both on normal exit and when the body raises an exception. For ordinary files, that mechanism closes the file; still, errors during close/flush must be understood per the specific contract.

The lesson **"Ownership, Resource Borrowing, and Cleanup Responsibility"** belongs to the **Programs and Memory** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its goal is to build computer science foundations through information representation, data structures, logic, algorithms, and correctness, while connecting these concepts to OS mechanisms, networks, databases, and real-world programs. We will explore **who owns a resource**, **who borrows it for use**, **how long the resource remains valid**, and **who must reclaim it along every execution path**.

## 1. Learning objectives

After this lesson, you can:

1. Explain **resources**, **lifecycles**, **ownership**, **borrowing**, and **cleanup/release** using concrete examples.
2. Distinguish **object identity**, **references/pointers**, **mutation rights**, **ownership**, and **lifetime**; avoid equating a variable holding a reference with the owner.
3. Identify **memory leaks, resource leaks, use-after-free, dangling references, double free, double close**, and cases of using locks after state has changed.
4. Distinguish **stack/heap memory**, manually managed memory, garbage-collected memory, and non-memory resources.
5. Trace **move, immutable borrow, mutable borrow, and lifetime** rules in Rust at a basic level.
6. Describe **RAII** and the differences among `std::unique_ptr`, `std::shared_ptr`, and `std::weak_ptr` in C++.
7. Use Python's `with`/context managers and `try/finally`, and Java's `try-with-resources` to clean up properly on errors.
8. Design API contracts for **returning ownership, taking ownership, read-only borrowing, mutable borrowing**, and bounding return-value lifetimes.
9. Manage lifecycles of **files, sockets, locks, DB transactions, workers, and asynchronous tasks** under an explicit coordinator.
10. Analyze trade-offs among **copying and sharing**, reference counting, garbage collection, immutable structures, and zero-copy.
11. Write lifecycle invariants, test error paths, and reason why an operation must have exactly one cleanup policy.
12. Connect resource ownership to correctness, performance, concurrency, and system operability.

## 2. What is a resource and why does it have a lifecycle?

In programming, a **resource** is anything a program uses whose acquisition, sharing, or release must obey a rule. Not every resource is a high-level object or a region of RAM.

| Resource | Acquisition/initialization action | Release/termination action | Risk if forgotten |
|---|---|---|---|
| Dynamically allocated memory | `malloc`, `new`, or allocator | `free`, `delete`, or corresponding manager | Memory growth, heap exhaustion |
| Open file | `open`/open handle | `close`, context manager/RAII | Descriptor exhaustion, lost flush timing |
| Network socket | Create/connect socket | Appropriate close or shutdown | Descriptor exhaustion, hanging connections |
| Synchronization lock | `lock.acquire()` | `lock.release()` | Deadlocks, other tasks waiting forever |
| DB connection | Borrow/create connection | Return to pool or close per contract | Pool exhaustion, timeouts |
| Transaction | Begin transaction | Commit or rollback | Held locks, incomplete changes |
| Buffer/memory map | Map/allocate | Unmap/release | Consumes address space, file handles |
| Worker/thread task | Start task | Join/cancel/await or transfer supervision | Stray tasks, hanging shutdown |
| Callback/subscription | Subscribe/register | Unsubscribe/dispose | Callback keeps running, retains objects |
| Session/lease | Acquire lease | Release or wait for expiration per contract | Long logic locks, stale data |

A minimal lifecycle can be pictured as:

~~~text
UNACQUIRED ──acquire──> OWNED ──release──> TERMINATED
                          │
                          ├─ borrow/use ──> in use, no ownership transfer
                          │
                          └─ transfer ownership ──> another owner
~~~

**Acquire can fail**, **release can also fail**, and many resources allow multiple concurrent readers while disallowing concurrent modification. Therefore the simple diagram above must be paired with each resource's contract.

### 2.1. Three questions that must always be answered

For a specific resource, establish:

1. **Who is the owner?** Which component must ensure the resource is terminated per rules?
2. **Who may use it, and with what permissions?** Read, modify, retain long-term, send to another thread, or use only for a single call?
3. **Until when does the resource stay valid?** Scope exit, after calling `close`, when a transaction commits, after a callback, or when another owner decides?

Without clarity here, bugs like "the caller thought the function would close it, while the function thought the caller would close it" occur easily.

### 2.2. Ownership is not synonymous with access permission

For instance, a service may **borrow** a connection from a pool. While borrowing, the service may run queries per contract, yet **the pool remains responsible for owning/maintaining the physical connection**, while the service is responsible for **returning its borrow lease** properly.

Similarly, a function receiving `const std::string&` in C++ has permission to read the string, yet normally **does not own** the object and must not call `delete` on that address. A Rust function taking `&str` borrows string data without taking ownership of the `String`.

### 2.3. Ownership is a contract, not a physical address

A pointer, reference, or ID tells you **how to reach an object/resource**, yet does not by itself tell you:

- Is modifying the object allowed?
- Can the pointer be kept after the function returns?
- Is freeing it allowed?
- Is the object still alive when used?
- Who ensures the resource is freed exactly once?

In C/C++, a raw pointer can be **owning** or **non-owning** depending on the contract; the syntax `T*` alone does not resolve that distinction. In Python, holding a reference to an object keeps the object referenced in the appropriate runtime, yet does not automatically make the reference holder responsible for closing a socket/file.

## 3. Ownership models: exclusive, shared, and borrowed

There are several ways to organize ownership; three fundamental models are:

### 3.1. Unique/exclusive ownership

At any given time, one party is the owner responsible for terminating the resource. It can **lend** bounded access, or **transfer ownership** to another party per contract.

~~~text
Owner A ──owns──> Resource R
   │
   ├── borrow read ──> Function F
   └── transfer ownership ──> Owner B
                               │
                               └── now responsible for release
~~~

Advantages: termination time is easy to determine; reduces double-free and owner-counter synchronization overhead. Disadvantage: requires clear design when multiple components need access or when lifetimes do not nest simply.

### 3.2. Shared ownership

Multiple parties jointly **hold ownership** of an object; the resource is terminated when owners under that mechanism are gone or when the contract explicitly ends.

For example, C++ has `std::shared_ptr<T>` using shared reference management. However:

- Shared ownership **does not imply thread-safety of `T` itself**.
- Strong reference cycles can prevent reference counting from reclaiming.
- Sharing ownership does not grant every owner arbitrary mutation rights.

### 3.3. Borrowing a resource

A party is permitted to access a resource **within a bounded scope or lifetime**, without owning it or deciding its termination. Borrowing can be:

- **Read-only:** observing data without modifying through that borrow.
- **Mutable:** modifying data within defined bounds.
- **Borrowed from a pool:** holding a turn to use a resource that must be returned to the owner/pool, without destroying the physical resource.
- **Borrowing a view/slice:** accessing part of an owner's data without making a copy.

This distinction is vital: **permission to use does not mean permission to free**.

## 4. Typical lifecycle bugs

### 4.1. Memory leak

The program allocates memory yet loses the path or responsibility to free it, preventing the region from being reused per policy.

~~~c
#include <stdlib.h>

void leaking(void) {
    int *data = malloc(1000 * sizeof *data);
    if (data == NULL) return;
    data[0] = 42;
    // Missing free(data): memory is not freed before leaving function.
}
~~~

If `leaking()` is called repeatedly in a long-running process, memory usage can climb steadily. The fact that the OS reclaims process resources **when the process exits** does not fix consequences while the process is running.

### 4.2. Use-after-free

~~~c
#include <stdlib.h>

void bad_use(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;
    *p = 7;
    free(p);
    // Must not read *p from here: memory has been freed.
}
~~~

Reading or writing through an expired pointer can create **undefined behavior** in C/C++, not merely a "wrong value." In practice, the bug can crash, corrupt data, or create security vulnerabilities. **Never run post-free accesses to test your luck.**

### 4.3. Double free

~~~c
#include <stdlib.h>

void bad_double_free(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return;
    free(p);
    // Calling free(p) again is invalid.
}
~~~

This often arises when two components both believe they own a pointer, or when an error path frees and the normal exit path frees again.

### 4.4. Dangling reference

A function returns the address of a local variable whose lifetime has ended:

~~~c
// WRONG EXAMPLE: do not use this function.
int *invalid_pointer(void) {
    int local = 10;
    return &local; // Pointer to automatic object whose lifetime ends on return.
}
~~~

You cannot conclude a reference is valid just because the numeric address "still looks like it holds data." **Lifetime** is a semantic condition, not merely whether old bytes still sit in RAM.

### 4.5. Non-memory resource leaks

A file opened and never closed; a connection never returned to its pool; a lock acquired and never released; an abandoned transaction — all can cause operational failures even when object memory is reclaimed by a garbage collector.

### 4.6. Premature release and unfinished borrows

If a function accepts a pointer to caller-owned memory yet calls `free(pointer)` itself, the caller may continue using expired memory. Conversely, if the caller frees while an asynchronous callback still uses a borrowed pointer, the callback can access a resource that is no longer alive.

**Core invariant:** never use a resource through an access path after the resource's valid lifetime has ended.

## 5. Memory, scope, and lifetime are not the same concept

### 5.1. Scope is where a name is accessible; lifetime is when an object is valid

**Scope** is usually the source-code region where a name is recognized under language rules. **Lifetime** is the period during which an object or storage location validly exists. The two can relate yet are not identical.

In C:

~~~c
int *create_number(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return NULL;
    *p = 42;
    return p;
}
~~~

Local name `p` leaves scope when the function returns, yet the memory it points to has **not been freed** and the caller assumes responsibility per contract. Conversely:

~~~c
int *invalid(void) {
    int x = 42;
    return &x;  // Wrong: x's lifetime ends when function finishes.
}
~~~

Local name `x` and the automatic object have lifetimes ending on return. Returning `&x` does not extend `x`'s lifetime.

### 5.2. Stack and heap are storage models, not ownership labels

In common implementation models:

- **Stack/call stack** holds call information and many objects with automatic lifetime; allocation and reclamation are typically tied to function calls/returns.
- **Heap/dynamic storage** supports objects whose lifetimes are not fixed to a single call frame, managed via allocators, RAII, runtime/GC, or other mechanisms.
- **Static/global storage** has its own lifecycle, typically tied to program or module runtime.

However, do not claim every local variable definitely lives physically on the stack, every object lives on the heap, or every heap-allocated object must have multiple owners. Compilers can optimize variables into registers, eliminate allocations, or organize data by other strategies. **Language rules and valid lifetimes are the proper basis for reasoning.**

### 5.3. A borrow can be shorter than the resource's lifetime

~~~text
time ───────────────────────────────────────────────────────>
Owner creates R ──┬───────────────────────────────┬── ends R
                  │                               │
                  ├─ borrow read ──┐              │
                  │                └─ borrow ends │
                  │                               │
                  └────────── R stays valid ──────┘
~~~

When a borrow ends, **the resource is not necessarily freed**. The owner can keep using or re-lend R. Conversely, a resource should not end while valid borrowers still need to use it, unless the contract defines and safely enforces lease revocation/cancellation.

### 5.4. A name can change while the old object remains

In Python:

~~~python
a = ["P01"]
b = a
a = ["P02"]

print(b)  # ['P01']
print(a)  # ['P02']
~~~

Rebinding `a` does not "delete" the old list, because `b` still references it. In a memory-managed runtime, object lifetime cannot be inferred solely from one name being rebound; other references, reference cycles, GC, and external objects all matter.

## 6. C: cleanup responsibility must be expressed by contract

C provides `malloc`/`calloc`/`realloc` and `free` for dynamic memory, along with resource APIs such as `fopen`/`fclose` and `socket`/`close` on suitable platforms. The language does not supply a universal static ownership system for all pointers. Thus API authors must explicitly state **who allocates, who frees, and who only borrows**.

### 6.1. Allocating and transferring ownership to the caller

~~~c
#include <stdlib.h>

int *make_number(int value) {
    int *p = malloc(sizeof *p);
    if (p == NULL) return NULL;
    *p = value;
    return p;
}

int main(void) {
    int *number = make_number(42);
    if (number == NULL) return 1;

    /* number is now an owning pointer under this contract. */
    int answer = *number;
    free(number);
    number = NULL;

    return answer == 42 ? 0 : 1;
}
~~~

Contract of `make_number`: on success, **transfers ownership of the memory region** to the caller. The caller must call `free` exactly once when finished and stop using the old pointer. Setting `number = NULL` after `free` helps avoid accidentally reusing **that specific variable**, yet does not turn other aliases into `NULL`.

### 6.2. A function that only borrows a pointer

~~~c
#include <stddef.h>

long sum_array(const int *values, size_t length) {
    long sum = 0;
    for (size_t i = 0; i < length; ++i) {
        sum += values[i];
    }
    return sum;
}
~~~

Illustrative contract: `values` points to at least `length` valid `int` elements; the function **reads, does not own**, and **does not call `free(values)`**. The caller remains responsible for the array's lifetime. `const int *` restricts mutating values through this pointer path; it does not guarantee no other task is modifying the array, nor does it check physical memory length.

For very large sums, `long` can still overflow depending on input range, causing a bug independent of ownership. This shows **algorithmic correctness and resource validity** must be evaluated together.

### 6.3. Using one shared cleanup path when multiple steps can fail

In C, the `goto cleanup` pattern clarifies responsibility when a function owns multiple resources:

~~~c
#include <stdio.h>
#include <stdlib.h>

int read_one_line(const char *path) {
    FILE *file = NULL;
    char *buffer = NULL;
    int result = -1;

    file = fopen(path, "r");
    if (file == NULL) goto cleanup;

    buffer = malloc(256);
    if (buffer == NULL) goto cleanup;

    if (fgets(buffer, 256, file) == NULL) goto cleanup;

    /* Process buffer here; do not keep pointer past free. */
    result = 0;

cleanup:
    free(buffer);  /* free(NULL) is defined as valid. */
    if (file != NULL && fclose(file) != 0) {
        result = -1;
    }
    return result;
}
~~~

Different error paths all pass through **one cleanup section**, reducing the chance of forgetting `free` or `fclose`. Here the file is closed even if `malloc` or `fgets` fails. The function returns an error code instead of silently ignoring close errors.

This is one of several valid patterns. With multiple resources, they are usually released **in reverse order of acquisition** to avoid closing a resource that another resource depends on.

### 6.4. When does a function receive and take over ownership?

Suppose an API:

~~~c
/* Hypothetical contract: consume_buffer TAKES OWNERSHIP of buffer on receipt.
   Caller must not use or free(buffer) after successful transfer. */
void consume_buffer(char *buffer);
~~~

Looking at the `char *` signature alone does not reveal this. Documentation/contracts must specify:

- Pointer validity requirements and compatible allocator.
- On success, who owns it and which function frees it.
- If the function returns an error, did it take ownership or does the caller retain it?
- Does any asynchronous call path retain the buffer after the function returns?

Without explicit contracts, both sides easily produce **double free** or **leaks**. Naming conventions like `create/destroy`, `take/borrow`, and static analysis tools improve readability yet do not by themselves turn pointer syntax into a safe ownership system.

### 6.5. `realloc`: failure must not lose the old pointer

A common C bug:

~~~c
/* WRONG EXAMPLE if realloc fails:
   p = realloc(p, new_size);
   => if NULL is returned, the old memory pointer can be lost. */
~~~

How to preserve the old pointer:

~~~c
#include <stdlib.h>

int grow_int_buffer(int **owner, size_t new_count) {
    if (owner == NULL) return -1;
    /* Assumes new_count > 0 and size multiplication does not overflow. */
    void *candidate = realloc(*owner, new_count * sizeof(int));
    if (candidate == NULL) return -1;

    *owner = candidate;
    return 0;
}
~~~

This is only a minimal interface sketch; production code must check **size-multiplication overflow**, the size-0 case, and ownership state on every branch. When `realloc` succeeds, the memory region may move and **all aliases to the old region must be revisited** — never blindly keep using sub-pointers into old positions.

## 7. C++ and RAII: tying cleanup to managing-object lifetime

**Resource Acquisition Is Initialization (RAII)** is a C++ idiom placing resource ownership inside an object with a constructor/destructor, so when the owning object exits its normal lifetime, the destructor releases the resource without requiring callers to invoke cleanup on every path.

### 7.1. Scoped objects managing resources

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

std::string first_line(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) {
        throw std::runtime_error("Không mở được tệp");
    }

    std::string line;
    std::getline(input, line);
    return line;  // input is destroyed on scope exit via RAII.
}
~~~

There is no need to call `input.close()` on every `return`/exception branch; `std::ifstream`'s destructor closes the handle it owns. Still, I/O errors during work and flush/close errors must be checked per stream contract; destructors are not a mechanism for reporting detailed cleanup errors to callers.

### 7.2. `std::unique_ptr`: single owner

~~~cpp
#include <iostream>
#include <memory>
#include <utility>

int main() {
    auto owner_a = std::make_unique<int>(42);

    // auto owner_b = owner_a;   // Invalid: cannot copy unique_ptr.
    auto owner_b = std::move(owner_a);

    if (!owner_a) {
        std::cout << "Ownership đã được chuyển\n";
    }
    std::cout << *owner_b << '\n';  // 42
}
~~~

`std::unique_ptr<T>` manages a pointer under **unique ownership**. `std::move` allows transferring ownership via `unique_ptr`'s move operation; after the move, `owner_a` is empty in the example, while `owner_b` becomes responsible for destroying the object when its lifetime ends.

**Important:** `std::move` is a type cast enabling selection of a move operation; it does not itself "move every byte" or free anything. Actual effect is determined by the type's move constructor/assignment.

### 7.3. A function borrowing data without owning it

~~~cpp
#include <string>

std::size_t name_size(const std::string& name) {
    return name.size();
}
~~~

`const std::string&` here **borrows for reading** a valid string during the call. The function does not own the string and does not call `delete`. The caller must ensure the string stays alive while needed. A const reference does not create global object immutability if other aliases exist or unprotected concurrent access occurs.

### 7.4. RAII for locks

~~~cpp
#include <mutex>

std::mutex mu;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(mu);
    ++counter;
}  // guard is destroyed and unlocks mu at end of scope.
~~~

If the body throws an exception, RAII still releases the lock along normal unwinding paths. However, the program must still avoid deadlocks from acquiring multiple locks in inconsistent orders, callbacks calling back in, or holding locks across slow I/O. RAII **guarantees releasing lock ownership**, rather than automatically proving all concurrency invariants hold.

### 7.5. `std::shared_ptr` and `std::weak_ptr`

When multiple components genuinely need shared ownership of an object, C++ offers `std::shared_ptr<T>`. Reference-counted control blocks destroy the object when **the last strong ownership ends** (subject to deleter, conditions, and lifecycle).

~~~cpp
#include <memory>
#include <string>

int main() {
    auto first = std::make_shared<std::string>("hello");
    auto second = first;  // Co-own one string object.
    first.reset();        // second still holds ownership.
    return second->size() == 5 ? 0 : 1;
}
~~~

If object A holds a `shared_ptr` to B and B holds a `shared_ptr` to A, strong reference cycles can prevent either from being reclaimed by reference counting. `std::weak_ptr` represents a **non-owning observation** that can be `lock()`ed into a temporary strong reference if the object is still alive.

~~~cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> child;
    std::weak_ptr<Node> parent;  // Avoids two-way strong owner cycle.
};
~~~

Shared ownership carries reference-count/control-block overhead; thread-safety of managing references across threads has specific guarantees yet **does not make the pointed-to object automatically thread-safe**. Accessing and mutating `*ptr` must still follow data synchronization rules.

### 7.6. Views and references can become invalidated

A `std::span<T>`, `std::string_view`, iterator, or pointer to a vector element is typically a **non-owning view**. Using them must respect lifetime and *invalidation* conditions.

~~~cpp
#include <vector>

void example() {
    std::vector<int> values{1, 2, 3};
    int* first = &values[0];

    // If a growth operation causes vector reallocation,
    // first can be invalidated.
    values.push_back(4);

    // Do not use *first unless known that first is still valid.
}
~~~

An owning object staying alive **does not guarantee pointers/views into its internals remain valid** after structural changes. Ownership, lifetime, and **container invalidation conditions** are separate contract layers.

### 7.7. RAII caveats to remember

- Normal destructors should **not throw exceptions**; throwing during stack unwinding can terminate the program.
- Resources needing detailed error reporting on close/commit may need an **explicit completion method** before the destructor, leaving the destructor as safe fallback cleanup per policy.
- Never construct two independent `unique_ptr`s from the same raw pointer; that results in two owners both deleting.
- For `new[]`/`delete[]`, `malloc`/`free`, or specialized APIs, allocator and deallocator must **match**. Never pass memory allocated with `new` to `free`.

## 8. Rust: ownership, borrowing, move, and lifetime

Rust embeds ownership and borrowing rules into **its type system and borrow checker**. Many use-after-free bugs, invalid ownership transfers, or short-lived references are caught **at compile time** for safe code obeying Rust's rules.

This does not mean Rust cannot have leaks, deadlocks, logic bugs, or any safety bugs; `unsafe` and FFI require additional contracts, and reference-counted patterns can still retain resources indefinitely.

### 8.1. A value has one primary owner in the common model

~~~rust
fn main() {
    let owner_a = String::from("Xin chào");
    let owner_b = owner_a; // Ownership of String is moved.

    // println!("{}", owner_a); // Does not compile: owner_a was moved.
    println!("{}", owner_b);
}
~~~

`String` owns a dynamically allocated string buffer. Here, `let owner_b = owner_a` is a **move**, not a deep copy of contents. `owner_a` is no longer allowed to use that value. When `owner_b` leaves scope, `String`'s `Drop` reclaims its managed memory.

For `Copy` types such as `i32`, ordinary assignment copies the value instead:

~~~rust
fn main() {
    let a: i32 = 7;
    let b = a;
    println!("{} {}", a, b); // 7 7
}
~~~

**Do not infer** from the `String` example that every Rust assignment moves; behavior depends on the type and the `Copy` trait.

### 8.2. Transferring ownership into a function

~~~rust
fn consume(text: String) {
    println!("{}", text);
} // text leaves scope and is dropped unless transferred onward.

fn main() {
    let name = String::from("Lan");
    consume(name);

    // println!("{}", name); // Invalid: name has been moved.
}
~~~

`consume` takes ownership of the `String` via signature `text: String`. If the caller wants to keep the data without transferring ownership, it can **borrow** via a reference.

### 8.3. Read-only borrowing with `&T`

~~~rust
fn length(text: &str) -> usize {
    text.len()
}

fn main() {
    let owner = String::from("hello");
    let n = length(&owner);

    println!("{} {}", owner, n); // hello 5
}
~~~

`length` takes `&str` — a borrowed reference to a UTF-8 string slice; it does not own the buffer. The string managed by `owner` remains valid after the call.

Note that `str.len()` in Rust returns **UTF-8 byte count**, not Unicode scalar count or user-perceived grapheme clusters. For accented Vietnamese strings, this distinction matters when computing buffer sizes.

### 8.4. Multiple concurrent read-only borrows are allowed

~~~rust
fn main() {
    let name = String::from("An");
    let first = &name;
    let second = &name;

    println!("{} {}", first, second);
}
~~~

Valid read-only references can coexist. The borrow checker uses lifetime information to prevent mutations that would break reference rules within safe code.

### 8.5. Mutable borrowing with `&mut T`

~~~rust
fn append_mark(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut title = String::from("Chào");
    append_mark(&mut title);
    println!("{}", title); // Chào!
}
~~~

The function takes a mutable borrow and may mutate the original `String` object. In Rust's standard reference model, an active mutable borrow **cannot overlap with another borrow** of the same data that could create conflicting access.

Example showing a rejected overlap:

~~~rust
fn main() {
    let mut text = String::from("abc");
    let view = &text;

    // If uncommented while view is still used below,
    // code is invalid because an immutable borrow is active:
    // text.push('d');

    println!("{}", view);
}
~~~

Modern Rust has **non-lexical lifetimes (NLL)**: a borrow can end at its last use rather than being forced to last until the end of the lexical block. When analyzing examples, consider **the span where the borrow is actually used**, not just curly braces.

### 8.6. Do not return a reference to a soon-to-be-dropped local variable

~~~rust
// The following idea does not compile:
//
// fn bad_reference() -> &String {
//     let local = String::from("hello");
//     &local
// }
~~~

`local`'s lifetime ends when the function returns, so returning `&local` would create a dangling reference. The borrow checker rejects this invalid construct. To return an independent string, **return ownership**:

~~~rust
fn make_text() -> String {
    String::from("hello")
}

fn main() {
    let name = make_text();
    println!("{}", name);
}
~~~

The `String` value transfers ownership via the return value, rather than returning a reference to a finished local owner.

### 8.7. Lifetime annotations describe valid relationships

A function returning one of two references must specify how lifetimes relate to its parameters:

~~~rust
fn longer<'a>(x: &'a str, y: &'a str) -> &'a str {
    if x.len() >= y.len() { x } else { y }
}

fn main() {
    let a = String::from("hello");
    let b = String::from("hi");
    let chosen = longer(&a, &b);
    println!("{}", chosen);
}
~~~

The annotation `'a` expresses a lifetime relationship between input and output under Rust constraints. **It does not extend the actual lifetime of data** and does not create a copy. The caller must ensure the returned reference is used only while the target data remains valid.

In the example, `len()` compares the **UTF-8 byte lengths** of the two strings, not visible character counts.

### 8.8. Clone vs. borrow

~~~rust
fn main() {
    let a = String::from("data");
    let b = a.clone();  // Creates an independent String copy.
    println!("{} {}", a, b);
}
~~~

`clone()` can incur cost proportional to data size, unlike borrowing `&a` which copies no string contents. Do not sprinkle `clone` blindly to "silence" every borrow-checker error when sharing or splitting ownership is cleaner, yet do not avoid copying when the contract genuinely requires an independent copy.

### 8.9. `Box`, `Rc`, `Arc`, and ownership

| Type/mechanism | Common meaning | Caution |
|---|---|---|
| `Box<T>` | Single owner for a dynamically allocated `T` | Value moves per ownership |
| `Rc<T>` | Reference counting sharing ownership in single-threaded contexts | Do not use `Rc` to share directly across threads |
| `Arc<T>` | Atomic reference counting for multithreaded ownership when traits permit | Does not automatically make `T` safe to mutate |
| `&T` | Read-only borrow | Must remain valid within lifetime |
| `&mut T` | Exclusive mutable borrow under standard rules | Must not overlap conflicting borrows |
| `RefCell<T>` | Runtime borrow-rule checking with interior mutability | Violating borrow rules can panic |
| `Mutex<T>` | Guards access with a lock, usable across threads under suitable traits | Deadlocks, poisoning, and lock order still need handling |

Sharing a counter across threads requires both ownership and synchronization:

~~~rust
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let shared = Arc::new(Mutex::new(0));

    let worker_view = Arc::clone(&shared);
    let handle = thread::spawn(move || {
        let mut value = worker_view.lock().unwrap();
        *value += 1;
    });

    handle.join().unwrap();
    let result = *shared.lock().unwrap();
    assert_eq!(result, 1);
}
~~~

`Arc` manages shared ownership of `Mutex<i32>`; `Mutex` manages synchronized access. `Arc` alone is **insufficient** for multiple threads to mutate an ordinary integer safely without a suitable synchronization mechanism.

### 8.10. Rust can still leak resources

A strong reference cycle such as `Rc<RefCell<Node>>` where two nodes hold `Rc`s to each other can fail to be freed by reference counting. Using `Weak<T>` for back-links breaks strong ownership cycles. Rust code can also intentionally skip destructors via APIs like `std::mem::forget`, or simply retain data longer than needed.

Thus **enforcing ownership eliminates whole classes of bugs**, yet lifecycle design, resource management, and testing remain necessary.

## 9. Python: garbage collection does not replace context managers

Python manages many memory objects via reference counting and garbage collection depending on runtime/implementation. However, **garbage collection does not mean timely cleanup of every non-memory resource**.

### 9.1. `with` defines file usage scope

~~~python
def read_header(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline().rstrip("\n")
~~~

Upon exiting the `with` block, the file object is closed via its context manager, even if a statement inside the body raises an exception.

**Note:** a `return` inside the block still runs `__exit__` before the function actually returns the result. `with` does not automatically swallow exceptions: that depends on whether the context manager chooses to suppress exceptions per its contract.

### 9.2. `try/finally` for resources with acquire/release APIs

~~~python
def use_resource(resource) -> None:
    resource.acquire()
    try:
        resource.do_work()
    finally:
        resource.release()
~~~

Along normal Python control paths leaving the `try` body, `finally` runs even if `do_work()` fails. However, if `acquire()` fails before entering `try`, `release()` is not called in this snippet; that is normally right when acquisition failed, though some APIs have **partial acquisition** requiring a specific contract.

Another limitation: no ordinary Python mechanism guarantees `finally` runs if the process is killed immediately, the machine loses power, or the runtime crashes fatally. Hence distributed resources or long-lived locks/leases also need **timeouts, leases, and recovery**.

### 9.3. Writing a custom context manager

~~~python
from contextlib import contextmanager

@contextmanager
def managed_lock(lock):
    lock.acquire()
    try:
        yield
    finally:
        lock.release()


from threading import Lock

lock = Lock()

with managed_lock(lock):
    print("Trong critical section")
~~~

This snippet illustrates a lock-holding context. In practice, Python's `threading.Lock` also supports `with lock:` directly, which is cleaner and avoids redundant wrapper code.

### 9.4. Do not close a resource you only borrowed

Suppose a function receives a caller-owned stream:

~~~python
def parse_first_line(stream) -> str:
    return stream.readline().strip()
~~~

A sensible contract is: **the function only borrows the stream to read; the caller is responsible for closing**.

~~~python
with open("input.txt", encoding="utf-8") as stream:
    title = parse_first_line(stream)
    # Caller still owns stream until the end of the with block.
~~~

If `parse_first_line` closed the stream itself, it would break the caller's expectation when reading subsequent lines. General rule: **a function should not close a caller-owned resource without an explicit ownership-transfer contract**.

### 9.5. Garbage-collected objects can still hold resources too long

~~~python
saved_streams = []

def keep_open_bad(path: str) -> None:
    stream = open(path, "rb")
    saved_streams.append(stream)
~~~

Because `saved_streams` retains references to the streams, the program can accumulate many open handles with no reason for GC to reclaim those objects. Even when no longer used, they remain **reachable** and the resources stay held.

Do not rely on when `__del__` runs to close critical resources. Finalization details vary across runtimes, reference cycles, and shutdown timing. For finite resources, prefer **explicit cleanup or context managers**.

### 9.6. Shared object references do not mean separate close rights

~~~python
stream = open("report.txt", "w", encoding="utf-8")
first = stream
second = stream

first.close()
# second is still a reference to the same object,
# yet writing through second is no longer valid.
~~~

Having two aliases to an object does not grant two independent "open file rights." Closing via one alias affects usability through the other. If sharing a stream across components, establish **a single owner responsible for closing**, and **which borrows must finish before close**.

## 10. Java and other resource-cleanup mechanisms

### 10.1. Java: `try-with-resources`

Java has a garbage collector for memory objects, yet files, sockets, or connections still need timely closing. For objects implementing `AutoCloseable`:

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

public class Example {
    static String readFirstLine(String path) throws IOException {
        try (BufferedReader reader = new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

`try-with-resources` calls `close()` automatically upon exiting the block, including ordinary exception paths. If both the body and `close()` throw exceptions, Java supports **suppressed exceptions** so the primary cause is not silently lost under the construct's rules.

**Key distinction:** the garbage collector manages object memory lifecycles under runtime rules; `AutoCloseable.close()` manages **logical/external resource lifecycles** at programmer-defined points.

### 10.2. JavaScript: `try/finally` and contractual APIs

In JavaScript, an operation requiring release can be wrapped in `try/finally`:

~~~javascript
async function withResource(pool, operation) {
  const resource = await pool.acquire();
  try {
    return await operation(resource);
  } finally {
    await pool.release(resource);
  }
}
~~~

This works only when `pool.acquire()` succeeding requires release, and `pool.release(resource)` matches the pool's API. If `operation` retains a reference and keeps using it **after the promise resolves**, releasing in `finally` happens too early. The designer must stipulate that `operation` finishes **all work using the resource** before the scope ends.

If `release` itself fails, that error must be logged/reported appropriately and may affect earlier errors per promise semantics; never swallow it silently.

### 10.3. Go: `defer` ties cleanup to a function

In Go:

~~~go
package main

import "os"

func readFile(path string) error {
    file, err := os.Open(path)
    if err != nil {
        return err
    }
    defer file.Close()

    // Read and process file here.
    return nil
}
~~~

`defer` schedules `file.Close()` when the enclosing function returns normally or unwinds during a panic. However, the example **ignores the error returned by `Close`**; for resources where close/flush errors affect correctness, handle them via an appropriate contract and structure. `defer` also does not guarantee cleanup if the process is terminated forcibly.

### 10.4. GC, reference counting, RAII, and borrow checking

| Mechanism | Primarily manages | Strengths | Limitations to understand |
|---|---|---|---|
| **Manual memory management** | Programmer calls allocate/free | Explicit control, minimal runtime management | Leaks, double free, use-after-free on mistakes |
| **C++ RAII** | Owning objects with lifetime destructors | Automatic scope/ownership cleanup, exception-safe | Needs sound owner design, avoid `shared_ptr` cycles, destructors cannot easily report every cleanup error |
| **Rust ownership + borrow checker** | Move/borrow/lifetime constraints at compile time | Prevents many memory bugs in safe code | Does not automatically prevent leaks, deadlocks, domain bugs, or `unsafe`/FFI issues |
| **Reference counting** | Counts owning references | Reclamation can follow loss of last strong reference | Strong reference cycles, counting overhead, does not manage all resources automatically |
| **Tracing GC** | Finds reachable/unreachable objects | Relieves manual memory deallocation burden | Collection timing is not necessarily predictable; does not replace closing files |
| **Context manager/try-with-resources/defer** | Cleanup on exiting block/scope/function | Clarifies exit paths and responsibility | Must choose the right scope; cleanup can fail; does not solve distributed failures or forced kills |

Mechanisms **can be combined**: Java has GC and `try-with-resources`; Python has memory management and context managers; Rust has ownership checking and libraries using `Drop`/RAII; C++ has RAII and shared ownership. Do not treat the table as mutually exclusive language camps.

## 11. Resource cleanup on errors, exceptions, and partial operations

Working only on the "happy path" is insufficient. Error paths often have **partially acquired state**:

~~~text
Acquire A  ──> Acquire B  ──> Acquire C ──> Do work ──> Release C,B,A
    |               |              |          |
    v               v              v          v
  fail A          fail B         fail C      work fails
                   must           must        must
                 release A     release B,A  release C,B,A
~~~

**Cleanup invariant:** for every resource successfully acquired and not yet transferred in ownership, there must be an appropriate completion/release path across all supported exits.

### 11.1. Cleanup in reverse order of acquisition

If B depends on A staying open, acquire A then B and **release B before A**. Example:

~~~python
from contextlib import ExitStack

def process_two_files(path_a: str, path_b: str) -> tuple[str, str]:
    with ExitStack() as stack:
        a = stack.enter_context(open(path_a, encoding="utf-8"))
        b = stack.enter_context(open(path_b, encoding="utf-8"))

        return a.readline(), b.readline()
~~~

If opening file B fails, `ExitStack` still closes A; on processing errors or early returns, entered context managers exit in reverse order. There is no need to hand-write nested `try/finally` blocks for multiple scoped resources.

### 11.2. Failing midway during acquisition

An API might partially allocate and then throw. The API owner **must document** whether it rolled back internally or left the caller responsible for cleaning up the rest. Never call `release` blindly when `acquire` did not yield a valid resource; conversely, never drop an already-allocated handle.

For instance, `open()` might succeed and then `connect()` fails. If both belong to one initialization step, ensure the acquired file/socket handle is reclaimed along the error branch per contract.

### 11.3. Errors inside cleanup itself

Cleanup is not guaranteed to succeed:

- `fclose` can report a flush error.
- `commit` can fail or return an ambiguous outcome on network drop.
- `socket.close` has OS-dependent semantics and states.
- `pool.release` can reject an already-returned lease or detect a broken connection.
- A cleanup callback can raise an exception.

You need policies for **primary errors vs. cleanup errors**, **logging**, **safe retries**, **rollback**, and knowing whether the operation took effect. A program must never silently report "success" simply because cleanup didn't throw, nor discard the original failure cause needed for diagnosis.

### 11.4. Do not clean up by masking important errors

~~~python
def risky_cleanup(resource) -> None:
    try:
        resource.do_work()
    finally:
        resource.close()
~~~

This pattern guarantees calling `close` on normal exits. If `close` itself throws, the close exception can alter the exception seen by the caller; when designing libraries, decide how to preserve **both the processing error and the close error**.

This does not mean every function should swallow close errors. Sometimes a flush/commit error is a **critical data failure** that must not be ignored. Error priority and reporting interfaces must match the contract.

### 11.5. "Guaranteed cleanup" has bounded scope

Ordinary `finally`/destructors/RAII guarantee exit paths while code still runs under the language runtime. No in-process mechanism always runs when:

- The machine loses power;
- The OS forcibly kills the process;
- Memory/process corruption occurs severely;
- The process terminates without unwinding;
- A remote service loses connectivity.

For distributed resources, use **leases, timeouts, heartbeats, recovery, and state reconciliation** instead of assuming every resource gets "closed" synchronously if a host vanishes.

## 12. Synchronization locks: borrowing access inside a critical section

A lock is not just an object; it grants **permission to enter a critical section** for a bounded time. The logical owner of the shared data is responsible for enclosing operations in the right critical-section scope, and every lock acquisition must be released per rules.

### 12.1. Check-then-update must be protected together

~~~python
from threading import Lock

class Inventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Số lượng ban đầu phải nguyên không âm")
        self._stock = dict(initial)
        self._lock = Lock()

    def reserve(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("quantity phải nguyên dương")

        with self._lock:
            current = self._stock.get(product_id, 0)
            if current < quantity:
                return False
            self._stock[product_id] = current - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)
~~~

`with self._lock` acquires/releases by context. More importantly, **read–check–write all sit inside one critical section**, preserving the invariant against overselling on this instance when all operations obey the lock.

Locking only the read, releasing, then locking the write **does not prevent** data from changing in between. That is atomicity of **the whole business operation**, not a single statement.

### 12.2. Locking at the right spot yet wrong sharing scope

If a server runs four **processes**, each creating an `Inventory` instance with its own `Lock`, none of those locks protect a shared inventory row in a DB accessed independently by all processes. Synchronization must occur at the **shared source of truth** via transactions or appropriate storage primitives.

Do not cite Python's GIL as proof that application-level read-modify-write is atomic; bytecode/runtime details do not replace concurrency invariants and lock contracts.

### 12.3. Deadlocks and lock ordering

Two threads can wait on each other forever:

~~~text
Thread A: acquire(lock_X) ──> waits for lock_Y
Thread B: acquire(lock_Y) ──> waits for lock_X
~~~

RAII and `with lock` ensure release when scope exits, yet in a deadlock neither scope **can finish** because both wait on the other lock. Risk-reduction strategies include:

- Establish a consistent global lock acquisition order.
- Avoid slow I/O or uncontrolled callbacks while holding multiple locks whenever possible.
- Shrink the scope of shared state.
- Use primitives supporting multi-lock acquisition where available.
- Add timeouts/monitoring where suitable, without mistaking timeouts for invariant-preserving design.

### 12.4. Threads and responsibility to join

A launched thread can keep running after the function that spawned it returns. If the thread borrows a pointer to function-local data, that data may expire before the thread uses it unless proper synchronization and ownership exist.

In C++ with `std::thread`, a joinable thread object whose destructor runs without `join()`/`detach()` calls `std::terminate()`. This is a concrete enforcement of **the owner must manage worker lifetime**. C++20 adds `std::jthread` with different lifecycle policies that simplify many cases, yet code must still design stopping signals and resources used by workers.

In Python, `Thread.join()` waits for the thread to finish, yet does not itself stop work. For controlled shutdown, use a stop signal/event and manage timeouts, exceptions, and shared data.

## 13. Connection pools and transactions: "returning" differs from "closing"

### 13.1. Who owns a connection?

A pool may own multiple physical connections to a DB. When a request borrows a connection:

~~~text
ConnectionPool
  ├── owns connection A
  ├── owns connection B
  └── owns connection C

Request 1 ──borrow──> connection B
       │
       └── release lease ──> pool gets B back for reuse
~~~

A request calling `pool.release(connection)` does not necessarily close the DB socket; it can **return the connection to the pool**. If code confuses "borrowing" with "owning" and closes/destroys the connection itself, it can break reuse policies, cause connection churn, or break other callers.

### 13.2. An interface with clear scope

Python-style pseudocode:

~~~python
def run_query(pool, sql, params):
    connection = pool.acquire()
    try:
        return connection.execute(sql, params)
    finally:
        pool.release(connection)
~~~

This pattern illustrates managing a **connection borrow lease**; it assumes `pool.acquire()` succeeding obligates the caller to release once, and `execute` returns a result **not needing the connection afterward**.

If `execute` returns a **lazy cursor or iterator**, the result may keep borrowing the connection to read rows. Releasing before the caller finishes iterating invalidates the result. In that case, either keep **the entire cursor consumption** inside the borrow scope or materialize results before returning, depending on contract and cost.

### 13.3. A transaction has its own lifecycle

A transaction does not automatically end just because a connection was returned to a pool. Specify:

- **Begin**: start transaction boundary.
- **Commit**: confirm changes under DB guarantees.
- **Rollback**: discard uncommitted changes per contract.
- **Release/return connection**: return connection usage to pool after transaction resolution per contract.

~~~text
borrow connection ──> begin transaction ──> operations
                            │
                            ├── success ──> commit ──┐
                            └── failure ──> rollback┤
                                                     v
                                            return connection
~~~

Some libraries auto-commit/rollback on context exit; others require explicit calls. **Read the library's contract** before relying on `with connection:` or destructors, rather than assuming all connection context managers behave identically.

### 13.4. Conditional inventory update example

~~~sql
UPDATE inventory
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
~~~

The application must validate positive integer `quantity`, check the actual affected row count, manage transactions, and handle errors/rollbacks. When recording an order and decrementing stock together, both steps may need to sit inside **the same transaction** if residing in a single DB with appropriate support.

Owning a repository object does not create transaction atomicity; **a transaction is a business resource with its own boundary to manage**.

### 13.5. What if `commit` receives no clear response?

Suppose `commit` was sent to the DB, yet the network drops before the application receives the reply. "No response seen" does not prove the DB rolled back. Blind retries can create duplicate rows or double-deduct stock if operations are not idempotent.

You need **business IDs, constraints, idempotency, state re-reads, and recovery workflows**, rather than calling `rollback()` after a timeout and assuming reality reversed.

## 14. Async, cancellation, and tasks still borrowing resources

### 14.1. Asynchronous scope

An async task can begin work and yield control at `await`. If an owner closes a resource while scheduled work is still using it, "resource already closed" errors or accesses to invalid objects can occur.

~~~python
import asyncio

async def use_connection(pool):
    connection = await pool.acquire()
    try:
        return await connection.fetch("SELECT 1")
    finally:
        await pool.release(connection)
~~~

This pattern assumes `fetch` completes before the function returns and the pool accepts `release` per contract. If the operation spawns an **independent background task** without awaiting it, `finally` can release too early while the task still uses `connection`.

### 14.2. Structured concurrency: child lifetimes nested inside parent lifetime

A helpful principle is that **child work has a clear owner**, and the parent scope does not exit while child tasks still use resources owned by the parent scope.

In modern Python, `asyncio.TaskGroup` organizes child tasks to await completion or cancel/collect errors per contract:

~~~python
import asyncio

async def fetch_one(client, item_id: str):
    return await client.get(item_id)

async def fetch_all(client, ids: list[str]):
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_one(client, item_id))
            for item_id in ids
        ]
    return [task.result() for task in tasks]
~~~

Upon exiting `async with TaskGroup()` successfully, child tasks have finished, so no child task silently keeps using `client` past that boundary by construction. The example assumes `client` stays valid across the `TaskGroup` and `client.get()` is a suitable coroutine. A failure can cause `TaskGroup` to cancel remaining tasks and raise via exception groups; check the Python version and exact contract for production use.

### 14.3. Cancellation does not guarantee async cleanup finishes

When a coroutine is cancelled, `finally` can run along the cancellation path per runtime semantics, yet if cleanup **must `await` an operation that itself can be cancelled or time out**, specify policies:

- Can cleanup be cancelled further?
- Should cleanup have a timeout?
- Should a broken resource be marked tainted and discarded instead of returned to the pool?
- How to avoid losing the primary exception if cleanup also fails?
- If the process disconnects, who cleans up remote resources?

Runtime tools like `asyncio.shield` or structured cancellation scopes exist in various libraries, yet **no tool guarantees a process cannot be forcibly killed**. Use them only with clear understanding of contracts and side effects.

### 14.4. Detached tasks need another owner

If an API spawns a background task and returns immediately:

~~~python
# Illustrative idea requiring caution:
task = asyncio.create_task(background_send(message))
~~~

who is responsible for retaining `task`, retrieving exceptions, cancelling at shutdown, and keeping `message`/connections alive? Without an owner, the task can be forgotten or use resources after the request scope finishes.

Good design uses a supervisor, queue, `TaskGroup`, or task-tracking component. **Moving work to the background transfers lifecycle responsibility**, rather than erasing it.

## 15. Buffers, views, and zero-copy: trading performance for lifetime constraints

### 15.1. Independent copies vs. borrowed views

A `bytes` object in Python is an immutable value by interface; `bytearray` is mutable. A `memoryview` can provide **zero-copy access** to an underlying buffer.

~~~python
buffer = bytearray(b"ABCDE")
view = memoryview(buffer)[1:4]

print(bytes(view))  # b'BCD'
buffer[2] = ord("x")
print(bytes(view))  # b'BxD'

view.release()
~~~

`view` observes `buffer`'s data, so modifying `buffer` within the viewed range changes what `view` sees. A view is not an independent copy. Releasing the view **ends the view's usage turn**, without deleting `buffer` if another owner remains.

In Python, operations trying to **resize** a `bytearray` while buffer views remain exported can be forbidden because resizing could invalidate views. This is an example of the runtime enforcing part of a borrow contract.

### 15.2. Zero-copy does not mean zero cost

Avoiding copying a `B`-byte buffer saves \(O(B)\) byte-copying work, yet holding a view:

- Requires the owning buffer to remain valid.
- Can prevent resizing or keep large memory alive longer.
- Can create races if mutable data is modified concurrently.
- Requires defining whether a return value is a **snapshot or live view**.
- Does not eliminate subsequent reading, processing, and I/O costs.

When sending data to another process over a network, the runtime may still encode, copy, or hand off through the kernel per transport mechanisms. An API named "zero-copy" does not prove every layer performs zero copies.

### 15.3. Borrowed slices must not outlive their owner

In C++ or Rust, a borrowed slice/view must not be used after the underlying container's lifetime ends or it is invalidated per contract. When an API returns a view, callers need to know:

- How long does the view stay valid?
- Is it invalidated if the owner modifies, reallocates, closes, or unmaps?
- Is it read-only or mutable?
- Can it be used from another thread?
- Can it be held across callbacks/`await`?

When these cannot be guaranteed, **returning an independent copy** can be safer and simpler despite extra memory cost.

## 16. Designing APIs with explicit ownership

A good API never forces callers to guess who cleans up. Even when a language lacks static ownership types, contracts should state it clearly.

### 16.1. Common responsibility patterns

| API behavior | Ownership rule | Examples |
|---|---|---|
| **Create and grant ownership** | Caller becomes responsible for termination | C function returning owning pointer; Rust function returning `String` |
| **Read borrow** | Caller keeps ownership; callee uses only while valid | C++ `const T&`; Rust `&T`; Python stream passed in to read |
| **Mutable borrow** | Caller keeps ownership; callee may mutate per contract | Rust `&mut T`; Python `modify_in_place` |
| **Receive and consume** | Caller transfers ownership; must not reuse old rights on success | Rust function taking `String`; documented C `take_buffer` API |
| **Shared ownership** | Multiple owners under a management mechanism | C++ `shared_ptr`; Rust `Arc` |
| **Pool borrow** | Pool owns resource; caller must return lease | Connection pool, worker pool |

A type like `FileHandle` may both **own the wrapper object** and **borrow an OS resource** from a broader owner. Avoid using "owns" loosely across layers without naming which layer is meant.

### 16.2. Naming conventions and documentation

Function names can communicate intent:

- `open_connection()` / `close_connection()`.
- `borrow_connection()` / `return_connection()`.
- `get_snapshot()` / `get_live_view()`.
- `with_transaction(...)` or `transaction_scope()`.
- `consume_buffer(...)` / `read_buffer(...)`.
- `copy_items()` / `items_view()`.

Names help, yet **do not replace contracts**. Docs must specify what happens on errors, double close, already-closed resources, active callbacks, and program shutdown.

### 16.3. Do not hide ownership behind getters

~~~python
class Cache:
    def __init__(self):
        self._items = []

    def get_items(self):
        return self._items  # Directly returns internal mutable list.
~~~

Callers can mutate `cache._items` through the return value, bypassing validation. If the contract forbids that, return a tuple/snapshot or a suitable read interface. Yet a tuple containing mutable records still does not achieve deep immutability; do not change outer container syntax alone and declare safety.

### 16.4. Do not close caller resources by default

For a function taking a `stream`:

~~~python
def count_lines(stream) -> int:
    return sum(1 for _ in stream)
~~~

Document that the function **borrows `stream` and reads through it**, yet **does not close** it; the caller retains close responsibility afterward. This lets a pipeline reuse or orchestrate streams freely. Conversely, if a function opens a file from a `path`, it should normally **own and close the file it opened** within its own scope.

### 16.5. Return-value lifetimes must be defined

A function may return:

- **An independent copied value**: caller can keep it after the old owner finishes.
- **A borrowed view/slice**: valid only while owner lives and is not invalidated.
- **An ownership-transferred handle**: caller is obligated to close it.
- **A pool lease**: caller must return it and never use it afterward.
- **A future/task**: caller or supervisor must track and await/cancel it per contract.

This is part of **design-level typing**, even if the language does not encode all these constraints in a type checker.

## 17. Performance trade-offs: copy, borrow, share, and release

Resource management impacts performance directly, yet you cannot claim **"borrowing is always faster than copying"** or **"GC is always slower than manual deallocation"** without specifying the model and actual data.

### 17.1. Copying \(B\) bytes vs. passing a reference

Suppose a buffer is \(B\) bytes long:

- **Full copy** typically requires work and auxiliary memory proportional to \(B\): \(\Theta(B)\) under a constant-per-byte model.
- **Passing a pointer/view** can need only a small descriptor in the RAM model, often treated as \(O(1)\) for passing the access handle.
- **Traversing contents** through the pointer still reads data to process; total algorithm cost does not magically become \(O(1)\).

Hence:

\[
T_{\mathrm{copy+process}}(B)
\approx T_{\mathrm{copy}}(B)+T_{\mathrm{process}}(B),
\]

whereas:

\[
T_{\mathrm{borrow+process}}(B)
\approx T_{\mathrm{borrow}}+T_{\mathrm{process}}(B).
\]

These expressions are **cost-separation models**, excluding caches, paging, NUMA, allocators, copy-on-write, or compiler optimizations. For tiny payloads, asymptotic complexity alone does not decide which is faster.

### 17.2. When copying reduces wait time

Suppose a lock guards a data structure and a reader needs to analyze a large list. Options:

1. Hold the lock while scanning all data ⇒ lock hold time scales with total work.
2. Hold the lock briefly to take a snapshot, release it, and process the snapshot unlocked ⇒ increases copy cost yet shrinks contention time (depending on snapshot creation).

**Trade-off:** extra memory and copying can improve throughput or latency of other tasks. However, the snapshot must truly be consistent and deep enough per contract; a shallow copy may still share mutable contents modified concurrently.

### 17.3. Reference counting and garbage collection

Reference counting adds overhead whenever strong owners are added/removed; atomic reference counting across threads can also incur count-layer synchronization. Tracing GC can incur periodic mark/sweep costs and affect latency depending on the runtime.

Conversely, many GCs feature region optimizations, bump-pointer allocation, or generational collection, so never conclude all GC programs run slower than manual memory management. **Measuring on real workloads** gives the required evidence.

### 17.4. Resource pools and capacity limits

A pool of at most \(C\) connections avoids repeatedly opening connections, yet if concurrent requests needing connections exceed \(C\), requests queue. If one request borrows a connection and fails to return it, available capacity drops; once exhausted, the whole system can time out.

Establish:

- What is the pool's maximum capacity?
- How long is each lease held?
- Is there an acquire timeout when the pool is full?
- Are broken connections discarded or reused?
- Are active lease counts and borrow durations metered?
- What releases the lease if a request is cancelled?

Optimizing a resource pool is not merely raising \(C\); too many connections can overload the DB/OS beyond capacity.

### 17.5. Memory is reclaimed yet latency remains poor

A program can have zero leaks while still allocating and freeing millions of short-lived objects, causing allocator/GC churn. Conversely, a program using a large pool may retain memory long-term without leaking by design, yet cause memory pressure.

Distinguish:

- **Leak**: resources retained with no purpose and unable/failing to be reclaimed per contract.
- **Intentional retention**: caches/pools holding resources for reuse within limits.
- **Over-allocation/churn**: high allocation volume or rate despite proper freeing.
- **Dangling/stale reference**: invalid access even if memory usage does not grow.

Metrics must reflect the right target: live memory, allocation rate, file descriptors, connection leases, lock waits, lock hold times, and unfinished tasks.

## 18. Designing tests and reasoning about lifecycles

Ensuring "resources are reclaimed" must be tested on **success paths, error paths, and cancellation paths**, not just one normal call.

### 18.1. State invariants and release counts

A resource has a state model:

~~~text
NEW ──acquire──> OPEN ──release──> CLOSED
                  │
                  └──use() valid
CLOSED ──use()──> error per contract
CLOSED ──release() again──> error or no-op depending on API
~~~

Sample invariants:

- Never use a resource in state `CLOSED`.
- A **single owner** is responsible for one logical release in unique ownership models.
- Once ownership transfers successfully, the old owner must not call release.
- Borrows must not outlive the resource per contract.
- If acquire succeeds, every supported exit path has cleanup or **recorded ownership transfer**.
- If one resource depends on another, release order must not violate contracts.
- Never consume a lazy iterator after releasing the connection supplying its data.

Note that specific APIs may permit calling `close()` multiple times as an idempotent operation. Then "never call close twice" is not a universal rule; what matters is **not terminating a resource while valid borrows remain and never assuming idempotency without knowing the contract**.

### 18.2. A fake resource for observing cleanup

~~~python
class FakeResource:
    def __init__(self, fail_on_work: bool = False):
        self.open = False
        self.acquire_count = 0
        self.release_count = 0
        self.fail_on_work = fail_on_work

    def acquire(self) -> None:
        if self.open:
            raise RuntimeError("Đã acquire")
        self.open = True
        self.acquire_count += 1

    def do_work(self) -> str:
        if not self.open:
            raise RuntimeError("Không còn resource")
        if self.fail_on_work:
            raise ValueError("Lỗi công việc giả lập")
        return "ok"

    def release(self) -> None:
        if not self.open:
            raise RuntimeError("Đã release hoặc chưa acquire")
        self.open = False
        self.release_count += 1


def run_with_resource(resource: FakeResource) -> str:
    resource.acquire()
    try:
        return resource.do_work()
    finally:
        resource.release()


success = FakeResource()
assert run_with_resource(success) == "ok"
assert success.acquire_count == 1
assert success.release_count == 1
assert success.open is False

failure = FakeResource(fail_on_work=True)
try:
    run_with_resource(failure)
except ValueError:
    pass
else:
    raise AssertionError("Lỗi công việc chưa được báo")

assert failure.acquire_count == 1
assert failure.release_count == 1
assert failure.open is False
~~~

The test verifies the behavior of **this simulated management pattern** in both branches; it does not prove real sockets or DBs are safe under network drops, process kills, or release failures. Additional tests can make `release()` fail to verify **dual-error** reporting.

### 18.3. Testing ownership transfer

A unique-ownership API should test:

1. When the creator succeeds, the caller receives a valid handle.
2. When a consuming/transferring API takes ownership, the caller can no longer use old rights (checked statically if the language supports it).
3. When a function uses a borrowed resource, it does not release the resource itself.
4. When a function fails, ownership stays with whichever party the contract specifies.
5. Release occurs at the right time: after the last borrow; never before a running callback/task finishes.

In safe Rust, many invalid cases can be expressed as **compile-fail tests**; in C/C++, static analysis and sanitizers help catch some dynamic errors. Do not treat sanitizers as mathematical proof that zero lifetime bugs remain.

### 18.4. Fault injection

In real systems, deliberately inject failures at each step:

| Failure point | What to observe |
|---|---|
| `open/acquire` fails | Do not release an unacquired handle; do not leak previously acquired handles |
| Computation inside scope fails | Context manager/`finally`/destructor cleans up properly |
| `close/release` fails | Report and handle error per contract; do not fake success |
| Lock wait times out | Do not leave half-updated state |
| Connection drops mid-transaction | Do not blindly assume success; use recovery/idempotency |
| Task cancelled while holding socket | Cleanup is scheduled/supervised; lease not used after return |
| Request retried after timeout | Does not create duplicate business transactions |
| Pool out of connections | System times out/applies backpressure instead of hanging forever |
| Buffer resized while view exists | Runtime/API detects and preserves valid contract |
| Owner shuts down while workers remain | Workers are joined/cancelled or transferred to a suitable owner |

### 18.5. Observation tools

Depending on platform, you can use:

- **MemorySanitizer/AddressSanitizer/UndefinedBehaviorSanitizer** and leak detectors for native code within each tool's scope.
- **Static analysis** for ownership, nullability, and cleanup paths.
- **Profilers** counting allocated bytes, heap snapshots, and object retention.
- **Operational metrics** for descriptors/sockets/connection pools.
- **Tracing** lock hold times, acquire wait times, and transaction lifetimes.
- **Unit and integration tests** exercising error paths, exceptions, and cancellation.

Tools help find bugs, yet cannot replace architectural and business contracts for deciding "who should own what."

### 18.6. Step-by-step workflow analysis

For a function reading a file and writing to a DB:

~~~text
1. Borrow connection from pool
2. Open file
3. Read data
4. Begin transaction
5. Validate and write
6. Commit on success; rollback on error
7. Close file
8. Return connection to pool
~~~

Check failure scenarios at **any step 1–8**: e.g., failure at step 2 must return the connection; failure at step 5 must roll back, close the file, and return the connection; commit failures need status-verification policies; a file-close error must not misreport an already-committed transaction as rolled back. A solid sequence also considers **separating data reading from the transaction** to avoid holding connections/locks too long while reading huge files.

## 19. Common misconceptions and design mistakes

| Misconception / mistake | Consequence | Accurate reasoning |
|---|---|---|
| "Having a pointer means owning it" | Callee frees caller's data | Signatures/contracts must distinguish owning from borrowing |
| "After borrowing, call free" | Double free or freeing owner's resource | Borrowing grants bounded use only |
| "Variable leaves scope, so all memory it pointed to is gone" | Misunderstands heap/lifetime | Name scope differs from object lifetime |
| "Memory still holds old bits, so it's valid" | Use-after-free, undefined behavior | Valid lifetime is not decided by leftover bits |
| "Setting NULL after free clears all aliases" | Other aliases still dangle | Control all access paths |
| "Two `unique_ptr`s owning the same raw pointer is fine" | Double deletion | Transfer unique ownership properly |
| "`shared_ptr` cannot leak" | Strong-reference cycles keep objects alive forever | Use `weak_ptr`/clean ownership graphs |
| "`shared_ptr`/`Arc` makes object mutation thread-safe" | Data races | Ownership and mutation synchronization are two separate tasks |
| "Rust cannot leak memory" | `Rc` cycles, `forget`, or long-lived retention | Ownership checker does not guarantee every object is eventually dropped |
| "`Clone` is always cheap" | Copies large object graphs | Account for size and `Clone` rules |
| "Stack/heap determines ownership" | Confuses physical storage with semantics | Ownership is contractual, not an address |
| "GC will soon close files/sockets" | Handle exhaustion, wrong flush timing | Use `with`/`AutoCloseable`/RAII/explicit close |
| "Using `with` means everything rolls back" | DB data committed/rolled back unexpectedly | Read the DB's context manager contract |
| "A function receiving a stream can close it anytime" | Caller cannot keep using stream | Borrowing excludes termination rights |
| "Returning a DB iterator lets you return the connection immediately" | Lazy iterator loses data source | Keep lease until iteration ends or materialize |
| "`finally` definitely runs on `kill -9`/power loss" | Missing recovery | In-process cleanup has limits; use leases/recovery |
| "Release never fails" | Masks I/O/flush/commit errors | Define cleanup error handling |
| "Close resources as early as possible" | Running callbacks/tasks fail | Close after the last valid borrow |
| "Locking only the read protects business logic" | Lost updates | Guard the entire check–write sequence |
| "RAII prevents all deadlocks" | Two threads wait forever | RAII unlocks on scope exit; it does not auto-resolve lock cycles |
| "A lock in one worker protects a multi-worker DB" | Cross-process races | Synchronize at the shared source of truth |
| "Returning a pool connection closes the real socket" | Defeats pool reuse | Pool owns physical resource; caller returns lease |
| "Commit timeout definitely rolled back" | Retries cause duplicates | Status may be unknown; need idempotency/recovery |
| "Spawned tasks need not be tracked" | Stray tasks, unhandled exceptions | Have a supervisor/owner tracking tasks |
| "Using async eliminates contention" | Coroutines interleave at `await` | Manage access rights and lifetimes across scopes |
| "Zero-copy uses no resources" | Large buffers retained, stale views, races | Account for lifetime, cache, I/O, and mutation |
| "Read-only views are always snapshots" | Results change when owner mutates data | Distinguish live views from independent copies |
| "Proper cleanup guarantees good latency" | Churn/GC pauses/pool contention | Measure allocation rate, retention, and latency |
| "Testing the success path is enough" | Leaks on errors, cancellation, partial acquire | Test every meaningful exit path |

## 20. Practice exercises with guided solutions

Exercises require identifying **owner**, **borrower**, **lifetime**, and **cleanup path**. For buggy native code, never execute undefined behavior; explain using language rules.

### Exercise 1 — Identifying ownership

A request borrows a connection from a pool, runs a query, then returns the connection to the pool. Distinguish:

- Who owns the physical connection resource?
- What is the request's obligation?
- After returning the connection, may the request keep a lazy cursor and continue reading?

**Solution guide:** The pool owns/manages physical connections; the request holds a **lease/borrow** and must return it per contract. The request must not continue using a cursor requiring the connection once the lease is returned. If data is needed afterward, iterate/materialize before returning or design streaming with a scope holding the connection validly.

### Exercise 2 — Memory leak in C

~~~c
#include <stdlib.h>

void f(void) {
    int *p = malloc(100 * sizeof *p);
    if (p == NULL) return;
    p[0] = 1;
}
~~~

**Task:** What bug occurs when calling `f()` repeatedly? How to fix it?

**Solution guide:** The function acquires dynamic memory without calling `free(p)` or transferring ownership; the region leaks per contract. If data is only used internally, call `free(p)` before the function ends. If it must be returned to the caller, return the owning pointer and document that the caller is responsible for `free`.

### Exercise 3 — Double free from two parties misunderstanding ownership

~~~c
int *p = malloc(sizeof *p);
/* Assume p was allocated successfully. */
int *q = p;
free(p);
/* Should free(q) be called next? */
~~~

**Solution guide:** No. `p` and `q` point to the same allocated region; `free(p)` ended that region's lifetime. `free(q)` would attempt to free the same region again and is invalid. Creating two aliases **does not create two memory regions** and does not create managed shared ownership.

### Exercise 4 — Dangling pointer to automatic variable

~~~c
int *bad(void) {
    int temp = 7;
    return &temp;
}
~~~

**Task:** Why is this invalid, even if the caller immediately receives the address and bytes seem intact?

**Solution guide:** `temp` has automatic lifetime ending when the function returns; returning `&temp` creates a dangling pointer. Leftover bytes on the stack do not grant valid access permission. Alternatives: return an **integer value**, or allocate properly and transfer ownership if a longer-lived pointer is genuinely required.

### Exercise 5 — Read-borrowing a C array

~~~c
long sum_array(const int *values, size_t n);
~~~

**Task:** Does this signature itself guarantee the array has `n` elements and the pointer is not dangling? May the function call `free(values)`?

**Solution guide:** No. `const int *` restricts mutating data through that pointer, yet does not verify length/lifetime. The function must only **read-borrow** and not free unless the contract transfers ownership. The caller must supply a valid region throughout the borrow; the function must still check count bounds and sum overflow risk.

### Exercise 6 — Handling partial acquire

A function opens file A, then opens file B. Opening B fails.

**Task:** What must the function do? Write a short Python pattern.

**Solution guide:** File A, already opened, must be closed even though opening B failed. Use:

~~~python
from contextlib import ExitStack

def two_headers(a_path: str, b_path: str):
    with ExitStack() as stack:
        a = stack.enter_context(open(a_path, encoding="utf-8"))
        b = stack.enter_context(open(b_path, encoding="utf-8"))
        return a.readline(), b.readline()
~~~

If B fails to open, `stack` exits A's context. The resource-management construct **wraps the entire region that can fail** after acquiring A.

### Exercise 7 — Moving `unique_ptr`

~~~cpp
#include <memory>
#include <utility>

auto first = std::make_unique<int>(10);
auto second = std::move(first);
~~~

**Task:** Afterward, who owns the integer? Should `first` be dereferenced?

**Solution guide:** `second` owns the integer object after the move. `first` is in an empty state for `unique_ptr` and must not be dereferenced. When `second`'s lifetime ends, it is responsible for deleting the object unless ownership is transferred further.

### Exercise 8 — Two `unique_ptr`s from the same raw pointer

~~~cpp
int* raw = new int(7);
std::unique_ptr<int> a(raw);
std::unique_ptr<int> b(raw);  // Wrong.
~~~

**Task:** Why is this dangerous? Choose a fix.

**Solution guide:** Two independent `unique_ptr`s both think they are the owner and can both delete the same memory. Create a single `unique_ptr` via `std::make_unique<int>(7)` and **move** it when transferring ownership. If business logic genuinely needs multiple strong owners, use `shared_ptr` sharing one control block via proper creation rather than building separate control blocks from the same raw pointer.

### Exercise 9 — Strong reference cycle

Object A holds `shared_ptr<B>`, B holds `shared_ptr<A>`; outside code drops all references.

**Task:** Are A and B guaranteed to be freed by reference counting?

**Solution guide:** No. Each object still has a strong reference from the other, so strong owner counts stay above 0. If the relationship is "B knows parent A without owning parent," using `weak_ptr<A>` for the back-link breaks the cycle. Look at the ownership topology of the entire graph, not just external variables.

### Exercise 10 — Rust: move or copy?

~~~rust
fn main() {
    let s = String::from("abc");
    let t = s;
    // println!("{}", s);

    let x: i32 = 3;
    let y = x;
    println!("{} {}", x, y);
}
~~~

**Task:** Why is `s` no longer usable while `x` stays usable?

**Solution guide:** `String` does not implement `Copy`, so ownership moves to `t`; using `s` afterward is rejected at compile time. `i32` is `Copy`, so `y=x` copies the value and both `x` and `y` remain valid.

### Exercise 11 — Rust: borrowing and mutating

~~~rust
fn main() {
    let mut text = String::from("hello");
    let read_view = &text;

    // text.push('!'); // If read_view is still used after this line.
    println!("{}", read_view);
}
~~~

**Task:** If `text.push('!')` is uncommented, why does the borrow checker reject it?

**Solution guide:** An immutable borrow `read_view` is still used after the mutation site. Mutating via `text.push` while a read-only borrow is active violates borrow rules. Finish reading first and mutate once the borrow ends under NLL, or reorganize scopes.

### Exercise 12 — Rust: returning a reference to a local value

~~~rust
// fn wrong() -> &String {
//     let text = String::from("temporary");
//     &text
// }
~~~

**Task:** Why doesn't this compile? What is a simple safe way to return it?

**Solution guide:** `text` is dropped when the function finishes, so returning a reference to it is invalid. Return ownership with `fn make() -> String { String::from("temporary") }`. To return a borrow, the reference must tie to data whose owner lives long enough, such as a borrowed parameter with an appropriate lifetime.

### Exercise 13 — Python: `return` inside `with`

~~~python
def read_line(path):
    with open(path, encoding="utf-8") as stream:
        return stream.readline()
~~~

**Task:** Is the file closed on the early return path? Is the return value still usable?

**Solution guide:** The file's context manager exits before actually returning; the handle closes along the normal exit path. The return value is the string produced by `readline()`, not a view requiring an open stream, so it remains usable afterward. If returning the stream itself or a lazy iterator depending on the stream, rethink lifetime.

### Exercise 14 — Python: receiving a caller's stream

~~~python
def read_title(stream):
    return stream.readline().strip()
~~~

**Task:** Should the function call `stream.close()` itself?

**Solution guide:** By default, specify that it **borrows `stream`** and does not close it, unless the contract explicitly transfers ownership to the callee. The caller may still want to read later lines. If the function opens the file itself from a path, it should normally own and close the file it opened.

### Exercise 15 — Java: GC and non-memory resources

A Java service repeatedly opens `BufferedReader`, never closes it explicitly, and relies on GC to free it promptly.

**Task:** Is this design safe for a long-running service? Propose a language mechanism.

**Solution guide:** Never rely on GC timing to close file descriptors. Use `try-with-resources` for `AutoCloseable` objects. Object memory collection and OS handle reclamation are two lifecycles with different responsibilities.

### Exercise 16 — Lock scope

Two threads both deduct 1 unit from inventory. Each thread locks the read, unlocks, then locks the write.

**Task:** Can a lost update happen? How should it be fixed?

**Solution guide:** Yes. The read value can go stale before the write; both threads can see enough stock and both confirm. Hold **the same lock** across the read–check–write sequence and ensure every accessor obeys it; if the shared source is a multi-process DB, use DB transactions/atomic updates.

### Exercise 17 — Lazy cursor and connection pool

~~~python
def rows(pool):
    connection = pool.acquire()
    try:
        return connection.query_lazy("SELECT * FROM items")
    finally:
        pool.release(connection)
~~~

**Task:** Where is the ownership/lifetime bug?

**Solution guide:** If `query_lazy` returns an iterator needing the connection open while the caller iterates, the function returned the connection to the pool **too early**. Use a context manager/generator managing the connection across the whole iteration, or materialize results before releasing (trading memory). The contract of `query_lazy` determines the choice.

### Exercise 18 — Commit timeout

An application sends `COMMIT` and the connection drops. It wants to retry creating the same order with a new ID.

**Task:** What bug can this cause? Propose a design approach.

**Solution guide:** The DB may have already committed even though the application received no reply; retrying with a new ID can create two orders or deduct stock twice. Use durable business IDs/idempotency keys, unique constraints, state re-reads/reconciliation, and status-based retries instead of assuming a timeout means rollback.

### Exercise 19 — Background task still using a resource

~~~python
async def start_job(client):
    asyncio.create_task(send_report(client))
    return "started"
~~~

The caller closes `client` right after `start_job` returns.

**Task:** What is the risk? Who should manage it?

**Solution guide:** The task can still be running when `client` closes, causing expired-resource errors. The task needs an **owner/supervisor/`TaskGroup`** that keeps `client` valid, tracks outcomes, collects exceptions, and defines cancellation/shutdown policies. If simply waiting for completion suffices, await it directly before closing.

### Exercise 20 — Buffer view vs. independent copy

~~~python
data = bytearray(b"ABCDE")
view = memoryview(data)[1:4]
copy = bytes(view)

data[2] = ord("x")
print(bytes(view), copy)
~~~

**Task:** Predict the output and explain ownership.

**Solution guide:** Prints `b'BxD' b'BCD'`. `view` borrows access to the original buffer; editing `data[2]` updates the middle byte of the viewed slice. `copy = bytes(view)` creates independent, immutable bytes data; it does not change when the original buffer mutates. Choosing a view avoids copying contents while constraining buffer lifetime and not preventing race mutations.

### Exercise 21 — Cost analysis

Given a `B`-byte buffer, two functions both process the entire buffer in one pass; function A makes a copy first, while function B uses a valid borrowed view.

**Task:** What is the asymptotic total time of each function in a constant-per-byte model? Auxiliary memory?

**Solution guide:** Both typically take \(\Theta(B)\) total time because **both must process \(B\) bytes**. A adds \(\Theta(B)\) copying work and \(\Theta(B)\) auxiliary memory for the copy; B may need only \(O(1)\) view bookkeeping data aside from the processing algorithm and runtime. In return, B requires the owner to keep the buffer valid and needs synchronization if conflicting mutations can happen.

### Exercise 22 — Designing an API with explicit ownership

An image-processing library must:

- Open an image file.
- Read metadata without modifying the file.
- Return a large pixel region to another algorithm.
- Write the image to a new file.
- Clean up all resources even when writing fails.

**Task:** Identify owners/borrowers and sketch a lifecycle diagram.

**Solution guide:** Design an `ImageReader` owning the file handle and closing via RAII/context manager; `metadata()` reads read-only within scope; the pixel buffer can either **transfer independent ownership** if the other algorithm must keep it after the reader closes, or return a **borrowed view** with explicit lifetime bounds. `ImageWriter` owns the output file handle, manages flush/close and failure states, possibly writing a temp file and atomically renaming per filesystem capabilities to avoid partial files. If the writer fails, all opened handles must be released by scope. Clarify who frees the pixel buffer and whether it remains usable after the reader finishes.

## 21. Summary and checklist

**Ownership–borrowing–cleanup** can be summarized in five questions:

1. **What is the resource?** Memory region, file, socket, lock, transaction, lease, buffer, or task?
2. **Who owns it?** Who is responsible for termination and can ownership be transferred?
3. **Who borrows it?** Permitted to read, mutate, hold long-term, or send to another thread/task?
4. **Until when is it valid?** Scope, lifetime, close, commit, resize, or shutdown?
5. **How is it reclaimed on every exit path?** Success, error, exception, cancellation, timeout, partial acquire, process crash?

### 21.1. Ownership and lifetime checklist

- [ ] Does the resource have a clear **single owner or managed shared ownership**?
- [ ] Does the contract distinguish **take/consume**, **borrow read**, **borrow mutable**, and **return ownership**?
- [ ] Do borrowers avoid releasing the owner's resource?
- [ ] On ownership transfer, does the old owner stop using/relinquish transferred rights?
- [ ] Do pointers/views/iterators stay valid under lifetime and invalidation rules?
- [ ] Are **name scope**, **object lifetime**, and **stack/heap** distinguished?
- [ ] Are use-after-free, double free, mismatched allocators, and dangling references avoided?
- [ ] With shared ownership, are strong-reference cycles and appropriate weak references considered?
- [ ] Is ownership distinguished from mutation/concurrent access rights?

### 21.2. Cleanup and error checklist

- [ ] For every successful acquire, is there a valid release or ownership transfer path?
- [ ] When acquiring multiple resources, does cleanup follow **sensible dependency order**?
- [ ] Are early `return`s, exceptions, and per-step failures handled?
- [ ] Do `close`/`commit`/`release` errors have clear reporting without hiding critical errors?
- [ ] Are we avoiding reliance on GC/`__del__` for timely external resource cleanup?
- [ ] Are RAII/`with`/`try-with-resources`/`defer` used per language contract?
- [ ] Is it understood that forced shutdown bypasses in-process cleanup?
- [ ] For distributed resources, are timeouts/leases/recovery/idempotency present where needed?

### 21.3. Concurrency and systems checklist

- [ ] Do locks guard the entire **read–check–write invariant**, not single statements?
- [ ] Is there a lock acquisition order avoiding deadlocks or surprise callbacks in critical sections?
- [ ] Do locks match the **scope of shared subjects** (threads, processes, DB)?
- [ ] Are pool connections **returned via lease** rather than closed arbitrarily as if physically owned?
- [ ] Do transactions commit/rollback per contract, handling ambiguous commit outcomes?
- [ ] Do iterators/cursors/tasks finish using resources before release?
- [ ] Does async cancellation have suitable cleanup paths, timeouts, and supervisors?
- [ ] Do zero-copy buffers/views obey lifetime, mutation, and resize rules?
- [ ] Are handle counts, connections, memory retention, and wait times measured instead of only heap?

### 21.4. Testing checklist

- [ ] Were success, acquire failure, work failure, and cleanup failure all tested?
- [ ] Are **no use-after-close** and **no release by borrower** tested?
- [ ] Are acquire/release counts verified across controllable paths?
- [ ] Are cancellation/retry/timeout paths tested at the right system layer?
- [ ] Are transaction invariants tested under concurrent requests?
- [ ] Are sanitizers/static analyzers/profilers used within their proper scope, not as substitutes for reasoning?
- [ ] Were copy, borrow, shared ownership, GC, pool, and lock costs measured on realistic workloads?

### 21.5. Six key takeaways

1. **Ownership answers who is responsible**, not just where a pointer points.
2. **Borrowing answers who gets temporary use**, without granting deallocation rights.
3. **Lifetime decides whether access is valid**, not whether old bytes remain.
4. **Cleanup must follow every supported exit path**, including errors and cancellation; yet in-process cleanup alone cannot cover sudden process disappearance.
5. **Memory management differs from external resource management**: GC does not replace close, RAII does not automatically prevent deadlocks, and DI does not create transactions.
6. **Correctness and performance both tie to ownership**: copying gives independence at resource cost; borrowing avoids copying yet needs clear lifetimes; shared ownership eases coordination yet adds overhead and reference-cycle concerns.

**Conclusion:** Designing resource lifecycles properly helps programs avoid leaks, use-after-free, and hard-to-reproduce failures under exceptions or concurrency. For every object, pointer, handle, connection, or task, define **owner, borrower, access rights, valid duration, and cleanup responsibility**. When those boundaries are expressed clearly through contracts and language mechanisms, they become reason-able, testable, and maintainable parts of the program — from a small function and in-process memory up to operating systems, networks, and databases.
