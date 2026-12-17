# Memory Ownership Agreements and Deallocation Responsibilities

## 1. Why Does an ABI Boundary Need an Ownership Contract?

When two software components exchange data across an ABI (Application Binary Interface), they may be built with different languages, compilers, runtimes, or libraries. One component allocates a buffer while the other reads it; a library returns an object handle while the application calls a function to close it; a callback is registered today yet only invoked when a request completes later.

In each case, specific questions must be answered:

- Who creates the memory or resource?
- Who owns it after the function returns?
- Which component is allowed to read, modify, or retain references?
- How long does the reference remain valid?
- Who is responsible for freeing it, and via which API?
- What happens if the operation fails, is canceled, or completes asynchronously?

Those rules form the **memory ownership contract** — an agreement on memory ownership and deallocation responsibility. If the two sides disagree, the program can leak memory, double-free, use expired memory, overwrite each other's data, or call the wrong allocator.

This lesson belongs to the **ABI and Interoperability** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module. Runtime here refers to the runtime of programs and software in general, belonging to no single programming language. These principles apply to shared libraries, plugins, FFI, process boundaries, different runtimes, and modules with separate allocators; C-style API examples merely illustrate contracts usable across many languages.

After this lesson, the learner will be able to:

- Distinguish ownership, borrowing, sharing, transfer, and lifetime.
- Identify the allocator, deallocator, and corresponding allocator contract.
- Design APIs that return buffers, receive caller-provided buffers, and return object handles.
- Handle borrowed data, retained data, and callback contexts.
- Define ownership for asynchronous operations and cancellation.
- Handle errors, partial initialization, and abnormal exit paths.
- Avoid allocator mismatch bugs when exchanging across an ABI.
- Write ownership documentation clear enough for multiple languages/runtimes to implement compatibly.

## 2. What Is Ownership?

**Ownership** defines which component is responsible for managing a resource's lifetime. For memory, the owner typically decides when the memory is freed, reused, or transferred to another owner.

The owner is not necessarily the only component accessing the data. Multiple components may read a memory region while only one is responsible for freeing it; or multiple parties share ownership via reference counting or another sharing protocol.

A clear contract must distinguish:

- **Owner:** component responsible for lifetime and release.
- **Borrower:** component permitted to use the resource for an agreed duration.
- **Shared owner:** multiple parties jointly holding ownership under reference counting or shared management.
- **Ownership transfer:** ownership moving from one side to another.
- **Lifetime:** duration during which a resource remains valid to access.

Do not infer ownership solely from a pointer type. A pointer might be a borrowed view, an owned allocation, an opaque handle, or device-managed memory. The ABI must document semantics beyond raw data types.

## 3. Five Common Ownership Models

| Model | Who Frees? | Access Rights |
| --- | --- | --- |
| **Owned** | Current owner. | Owner may use and dictates lifetime. |
| **Borrowed** | Original owner. | Borrower uses only within stated duration. |
| **Transferred** | Recipient after successful transfer. | Sender stops using per contract. |
| **Shared** | Defined shared ownership mechanism. | Multiple parties hold valid references. |
| **Static/process lifetime** | Module/runtime manages, or no per-call release needed. | Valid within documented scope. |

~~~mermaid
flowchart TD
    A["Resource created"]
    B{"Ownership rule"}
    C["Owned: single owner"]
    D["Borrowed: owner retains lifetime"]
    E["Transfer: change owner"]
    F["Shared: multiple references"]
    G["Static: long lifetime"]
    A --> B
    B --> C
    B --> D
    B --> E
    B --> F
    B --> G
~~~

Models can be combined. For instance, a library owns an object while lending the caller a view into an internal buffer; or a callback holds a shared reference to a context used concurrently by multiple requests.

## 4. Lifetimes Must Be Defined by Events

Phrases like "temporarily," "during the call," or "when processing finishes" are often too vague. Contracts should specify exact start and end events for lifetimes:

- Only while the function is executing.
- Until the next API call is made.
- Until the caller invokes the matching release function.
- Until the callback finishes.
- Until the asynchronous operation emits completion.
- Until the handle is destroyed.
- Until the process exits.

Example: "The input pointer is borrowed only while `parse` executes; the library does not retain the pointer after the function returns." This is far easier to verify than "input is used temporarily."

If a component wants to retain data after an API returns, it must copy the data or use an explicit retain/ownership-transfer mechanism. A borrowed pointer does not become permanently valid simply because the address still resides in memory.

## 5. Allocator and Deallocator Must Belong to the Same Contract

The memory allocator manages allocation; the deallocator manages freeing. Two sides of an ABI may use:

- The same allocator/runtime and allocation rules.
- A library-private allocator.
- A pool, arena, or region allocator.
- OS- or device-provided memory.
- Managed heap memory controlled by a garbage-collected runtime.

Do not assume every memory region can be freed by an arbitrary `free` function. A block allocated by allocator A may carry metadata understood only by allocator A. Freeing with allocator B can corrupt the heap, crash, or cause elusive bugs.

The safe rule is that **the allocating component supplies the corresponding deallocation operation**, or the contract explicitly states both sides share a compatible allocator.

## 6. Allocator Mismatches Across Module Boundaries

A classic bug:

~~~text
Library A:
    p = allocate_with_A()
    return p

Application B:
    release_with_B(p)
~~~

If allocators A and B are incompatible, calling release can corrupt heap metadata. Even if both provide a function named `free`, that does not guarantee they share the same heap, C runtime (CRT), build configuration, or memory manager.

In some environments, two modules may link against different C runtime versions. A DLL allocating with its CRT and a caller freeing with a different CRT can encounter allocator mismatch. C++ `new/delete`, standard container allocators, and custom allocators face the same ABI compatibility issue.

### 6.1. Safe Design Practices

- The library exports matching `release`/`destroy` functions for objects or buffers it allocates.
- Callers never guess a deallocator.
- If the caller provides the buffer, the library writes only within capacity and never frees it.
- If both sides must share an allocator, pass an allocator interface with context, allocate, and deallocate with explicit semantics.
- Document which module is responsible for cleanup along every exit path.

## 7. APIs Returning Library-Allocated Memory

A common pattern has the library allocate a buffer and return pointer and length:

~~~text
status = library_get_data(&data, &length)

on success:
    caller uses data[0:length]
    library_release_data(data)
~~~

The contract must clarify:

- Which module allocates the buffer.
- Under which conditions the pointer may be null.
- Whether `length` is in bytes or elements.
- Whether the buffer is null-terminated.
- Whether the caller may modify contents.
- Whether the buffer contains binary data or a specific encoding.
- Which release API corresponds to it.
- What values the output pointer and length hold on error.

Do not have callers call `free(data)` unless the API explicitly guarantees compatible allocators and permits it. A library-provided release function keeps allocator control within the right module.

## 8. Caller-Provided Buffers

Another API requires the caller to allocate memory and pass capacity:

~~~text
buffer = caller_allocate(capacity)
status = library_write_result(buffer, capacity, &written)
~~~

In this model, the caller retains ownership of the buffer. The library may write only within capacity and must not free or retain the pointer after returning unless contracted otherwise.

The contract must specify:

- Whether `capacity` is in bytes or elements.
- Where the actual written byte count is returned.
- Whether insufficient buffer space reports required size, truncates, or errors.
- Whether partial writes may happen before reporting an error.
- Whether the buffer requires special alignment.
- Whether the API writes an extra terminator or metadata.

### 8.1. Query-Size-Then-Allocate Pattern

An API can let the caller query the required size first:

~~~text
required = library_get_required_size(input)
buffer = allocate(required)
status = library_write_result(input, buffer, required, &written)
~~~

Between the two calls, required size may change if underlying data changes. The API must ensure a snapshot/version or return a buffer-too-small status so the caller can safely retry.

## 9. Borrowed Input: Library Borrows Caller Data

A parse function may accept pointer and length:

~~~text
status = library_parse(input_ptr, input_length, &result)
~~~

If input is borrowed:

- Caller retains ownership and lifetime responsibility.
- Library reads or mutates only per published permissions.
- Library must not free input.
- Library must not retain the pointer after returning unless the API specifies retain/copy.
- Caller must not free or mutate the buffer while the function uses it.

For APIs that may keep data, state explicitly whether the library copies or retains. Do not leave input pointer lifetime semantics implementation-defined.

## 10. Borrowed Output and Views Into Internal Memory

A library may return a view into data it owns:

~~~text
view = library_get_name(handle)
~~~

The view may remain valid only:

- Until the next API call on the same handle.
- Until the handle is destroyed.
- Until a new version is published.
- Until a lock or read transaction is released.

If the caller stores the pointer past that boundary, it may point to overwritten or reused memory. The API should state lifetime clearly and provide a copy/retain option if the caller needs longer retention.

An immutable view may permit concurrent reads yet still requires a lifetime contract. "Read-only" does not mean "valid forever."

## 11. Ownership Transfer

**Ownership transfer** moves resource management responsibility from sender to receiver. After transfer succeeds, the sender may no longer use or free the resource per contract.

~~~text
caller creates object
caller calls library_adopt(object)

if succeeded:
    library owns object
    caller stops using or releasing object
if failed:
    caller still owns object
~~~

The contract must specify when transfer occurs: upon calling the function, upon returning success, upon accepting an async operation, or upon successful completion. If unspecified, both sides may assume the other will clean up.

### 11.1. Transfer When a Function Fails

There are at least two valid policies:

- **Transfer-on-call:** ownership transfers immediately when the API receives the resource, even if later processing fails; the library must clean up.
- **Transfer-on-success:** ownership transfers only when the API returns success; on error, the caller retains ownership.

Neither policy is universally right for every API. Publish one and apply it consistently across all error branches.

## 12. Shared Ownership and Reference Counting

When multiple components must hold the same object, shared ownership can use reference counts:

1. Create the object with an initial reference.
2. Another component calls retain to hold an additional reference.
3. Each owner calls release exactly once.
4. When the count hits 0, the owning module destroys it.

~~~mermaid
flowchart TD
    A["Object created<br/>refcount = 1"]
    B["Module A: retain"]
    C["Module B: retain"]
    D["A: release"]
    E["B: release"]
    F["refcount = 0"]
    G["Destroy object"]
    A --> B --> C --> D --> E --> F --> G
~~~

Reference counts must be updated safely if multiple threads retain/release concurrently. Define behavior when retaining an object already undergoing destruction, handle overflow/underflow, and forbid releasing more times than references were acquired.

### 12.1. Refcounting Does Not Solve Every Lifetime Problem

Reference counting can create ownership cycles where objects never drop to 0. Nor does it make an object thread-safe; two owners can still mutate data concurrently. Refcounting manages only lifetime, while synchronization and invariants require separate contracts.

### 12.2. Do Not Mix Refcounts Across Runtimes Arbitrarily

If an object is managed by runtime A's garbage collector, runtime B should not increment/decrement an internal counter without using exported APIs. Official handle/pin/reference APIs are needed so the object is not reclaimed while the other side still uses it.

## 13. Opaque Handles Instead of Internal Struct Pointers

A stable ABI typically uses **opaque handles**: the caller receives an identifier or pointer to an unpublished type without accessing internal layout.

~~~text
handle = library_create(config)
library_execute(handle)
library_destroy(handle)
~~~

The module creating the handle also defines how to destroy it. Callers do not manually `free` or dereference internal structures.

Opaque handles allow the library to change layouts, allocators, synchronization structures, and storage formats without coupling callers to implementation details. The contract still must state whether handles can be null, are thread-safe, whether destroy is idempotent, and until what event handles remain valid.

## 14. Buffer Contract: Pointer, Length, Capacity, and Encoding

A bare pointer cannot describe a buffer. The ABI should pass necessary metadata:

| Component | Meaning |
| --- | --- |
| `data` | Start address of memory region. |
| `length` | Number of bytes/elements currently holding valid data. |
| `capacity` | Maximum accessible capacity. |
| `element_size` | Size of each element if buffer is not a byte stream. |
| `alignment` | Alignment requirement, if any. |
| `encoding` | UTF-8, UTF-16, binary, or other specific rules. |
| `ownership` | Owned, borrowed, transferred, or shared. |

Distinguish length from capacity. Reading past length can expose uninitialized data; writing past capacity corrupts memory. If an API returns strings, clarify whether length includes a terminator and which encoding is used.

## 15. Null, Zero-Length, and Empty States

An ABI contract must define edge cases:

- `data == null` and `length == 0`.
- `data != null` yet `length == 0`.
- `data == null` yet `length > 0`.
- Null object handle.
- Valid buffer with zero elements.

Some APIs accept null pointers with length 0; others require valid non-null pointers even when length is 0. Do not assume all libraries follow identical rules.

If null means "no value" while zero-length means "empty value," preserve the distinction. This is particularly important when bridging languages with nullable types and languages using raw pointers.

## 16. Alignment, Layout, and Memory That Is Not Always a Byte Array

A buffer may contain data structures requiring specific alignment. If a caller supplies under-aligned memory and passes it to another module that casts it to a struct or SIMD type, behavior can be erroneous or illegal on some architectures.

The ABI must define:

- Minimum alignment.
- Struct size and layout if layout is shared directly.
- Byte order for multi-byte data if wire/binary format.
- Whether padding/reserved fields exist.
- Who is allowed to mutate fields.
- Structure versioning.

When possible, use opaque handles or getter/setter APIs instead of requiring two modules to share complex internal layouts. If structs must be shared, use fixed-width types and explicitly defined packing/alignment rules.

## 17. Errors and Partial Initialization

An object creation function may fail after allocating some resources:

~~~text
create():
    allocate main object
    allocate internal buffer
    open file
    initialize lock
    if any step fails:
        clean up succeeded steps in reverse order
        return error
    return handle
~~~

The contract must state what happens when the function returns an error:

- Is the output handle always set to null?
- Does the caller receive ownership of a partially initialized object?
- Has the library cleaned up all internal resources?
- Can destroy be called on the output after an error?
- Who allocates and releases error objects/messages?

A clean convention is that the output handle is valid only when status indicates success; on error, the library sets output to null and cleans up partially initialized state itself. If an API chooses otherwise, document it explicitly.

## 18. Callback Contexts and Ownership

An API may take a callback together with a caller-supplied context pointer:

~~~text
register_callback(handle, callback, user_context)
~~~

The contract must answer:

- Does the library borrow `user_context` only during callback invocation, or retain it across invocations?
- Must the caller keep the context alive until unregistration completes?
- Can callbacks run concurrently on multiple threads?
- Does unregister wait for active callbacks to finish?
- Can a callback unregister itself?
- Who frees the context and when?

If the library retains the context, the caller must keep it alive until the library confirms no callbacks can access it anymore. If the API supports retain/release on callback contexts, specify exact call counts and ordering.

### 18.1. Unregister Does Not Automatically Mean Callbacks Have Stopped

An unregister call may only prevent future callbacks; already-enqueued or running callbacks may continue. If the caller frees the context immediately after unregistering, a running callback may access expired memory.

APIs must distinguish non-blocking unregister from unregister-and-wait/quiescence. Callers must use the appropriate variant before releasing contexts.

## 19. Ownership in Asynchronous Operations

In asynchronous APIs, the submit call's execution time is typically shorter than the operation's lifetime. Buffers may still be read after submit returns:

~~~text
operation = library_submit(input_buffer, length, callback)
// API may continue reading input_buffer in the background
~~~

The contract must specify:

- Does the API copy input before returning or hold a borrowed pointer?
- If holding the pointer, until which completion event must the caller keep the buffer alive?
- When the operation is canceled, when is the buffer released?
- Can completion and cancellation race?
- Until when does the callback context remain valid?
- Who owns output buffers created in the background?

If the API cannot guarantee callers keep buffers alive long enough, it should copy data or accept an object with a clear ownership/retain protocol.

## 20. Cancellation and Completion Must Not Double-Free

An asynchronous operation may complete at the exact moment the caller requests cancellation. Both paths might try to clean up buffers or contexts:

~~~mermaid
flowchart TD
    A["Operation pending"]
    B["Completion"]
    C["Cancellation"]
    D["Race for termination"]
    E["Single terminal outcome"]
    F["Clean up exactly once"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F
~~~

There should be a single terminal state arbitrated via atomic transitions, locks, or scheduler serialization. Only the winning path performs final cleanup; the losing path treats itself as a late event.

If an operation holds multiple resource types, track ownership state per resource so nothing is released twice or leaked.

## 21. Thread Safety and Concurrent Release

Ownership does not automatically protect data against concurrent access. Two threads can hold shared references yet still trigger data races if they mutate the object without synchronization.

Contracts should clarify:

- Can the object be used concurrently from multiple threads?
- Are retain/release thread-safe?
- Can destroy be called while another API is running?
- Which operations must the caller serialize?
- Can callbacks re-enter APIs on the same handle?
- Are there lock ordering or reentrancy limits?

A destroy API may need to transition the handle to Closing, reject new requests, wait for active operations to finish, and only then release resources. Do not let callers freely destroy an object while another thread uses it without explicit lifetime rules.

## 22. Exceptions, Panics, and Abnormal Exit Paths

Functions across an ABI need clear rules when errors occur. Exceptions or panics must not inadvertently cross a C ABI or module boundary if both sides lack the same runtime/exception ABI.

If a callback invoked by module A into module B throws an exception/panic and unwinds through A's stack, the two runtimes may have incompatible unwinding, cleanup, or exception metadata. Safe designs catch errors on the originating side, translate them into ABI status codes/result objects, and clean up before returning.

Contracts must specify:

- Are exceptions permitted to cross the boundary?
- How are error codes or error objects represented?
- Who allocates error messages?
- How does cleanup run when a callback fails?
- Can panics/fatal errors terminate the process?

## 23. Managed Heaps, Garbage Collectors, and FFI

A garbage-collected runtime may relocate objects or reclaim them when no collector-visible references remain. Raw pointers passed to native modules are not always treated as live references by the GC.

Runtimes may provide:

- Handles keeping objects alive across FFI boundaries.
- Pinning to prevent objects from moving temporarily.
- Copying data into native buffers.
- Callback/GC handles with explicit release operations.

Do not retain raw pointers to managed objects after an FFI call returns unless the runtime guarantees lifetime and address stability. If native code must keep objects long-term, use official runtime handle/pin/retain mechanisms.

### 23.1. Pinning Has Costs Too

Pinning can hinder heap compaction or cause fragmentation depending on the collector. Pin only as long as needed; for long operations, copying to native buffers or using stable handles may be better.

## 24. Allocator Callbacks and Custom Memory Managers

An ABI may let the caller pass an allocator interface so the library allocates using the caller's allocator:

~~~text
Allocator:
    context
    allocate(context, size, alignment)
    deallocate(context, pointer, size, alignment)
~~~

The library must call the matching deallocate callback, pass parameters per contract, and not retain the allocator context longer than its lifetime. Callers must ensure allocator callbacks are thread-safe if the library may invoke them from multiple threads.

If an API supports multiple allocators, each object/buffer must record its associated allocator or release function. Never free an object with a default allocator merely because the original allocator info was discarded.

## 25. Arenas, Pools, and Region Lifetimes

Not every allocation is freed individually. A module may use:

- **Arena/region:** many objects share one region and are freed together.
- **Pool:** reuses objects/blocks of similar sizes or kinds.
- **Slab:** allocates by size/object classes.
- **Frame allocator:** resets per frame or work cycle.

If a pointer from an arena is returned across an ABI, the caller must not retain it past arena reset. The contract must describe region-based lifetime rather than just saying the pointer is "library-allocated."

If the caller needs data longer than the region lives, the API must copy or transfer it into a longer-lived allocation.

## 26. Ownership Table for an API

A practical technique is tabulating each parameter and return value:

| API Element | Ownership | Lifetime | Release |
| --- | --- | --- | --- |
| `input_data` | Borrowed read-only | Duration of call | Caller keeps and frees |
| `output_data` | Owned by library after success | Until caller releases | `library_release_data` |
| `handle` | Owned by library | From create success to destroy | `library_destroy` |
| `user_context` | Borrowed or retained per API | Until unregister/quiescence if retained | Caller frees once safe |
| `async_buffer` | Borrowed until completion or copied on submit | Per submit contract | Caller frees after completion if borrowed |

This is only an illustrative example. A real API must fill in exact semantics for every parameter, including pointer-to-pointer, callbacks, handle arrays, or error objects.

## 27. Example Complete API Contract

A C-style interface can document ownership via function names and comments:

~~~c
typedef struct service_handle service_handle;

/* input is borrowed read-only for this call only.
   On success, *out_handle is owned by the caller and must be
   released with service_destroy(). On failure, *out_handle is NULL. */
int service_create(
    const unsigned char *input,
    size_t input_length,
    service_handle **out_handle
);

/* handle remains owned by caller. The function borrows it for this call. */
int service_get_result(
    service_handle *handle,
    unsigned char *output,
    size_t output_capacity,
    size_t *output_length
);

/* Consumes the caller's ownership reference. Do not use handle afterward. */
void service_destroy(service_handle *handle);
~~~

What matters is not C syntax but the contract:

- Input is borrowed only for the call duration.
- Handle is created by the library and owned by the caller after success.
- Output buffer is caller-provided and remains caller-owned.
- `output_capacity` bounds how many bytes the library may write.
- `service_destroy` is the sole way to release the handle.
- After destroy, the caller must not use the handle.

## 28. Testing Ownership Contracts

Ownership contracts must be tested on both success and failure paths:

- Allocate and release exactly once.
- Releasing a null handle if permitted by the API.
- Calling destroy twice: forbidden or supported idempotently?
- Does create failing at each step leak resources?
- Does an undersized buffer overflow or return the wrong length?
- Is borrowed input retained after the function returns?
- Does callback unregister wait for running callbacks?
- Can cancellation and completion both attempt cleanup?
- Is an object destroyed while another thread uses it?
- Are allocator callbacks invoked with the right context, alignment, and size?

Tools like AddressSanitizer, heap verifiers, leak detectors, guard pages, or runtime diagnostics help detect bugs. Yet tools do not replace ownership documentation: lifetime bugs can surface only under load or rare timing.

## 29. Common Misconceptions

**"Having a pointer means the caller owns the memory."** No. A pointer may be a borrowed view, opaque handle, or memory managed by another module.

**"Anyone can call free."** No. Allocator and deallocator must be compatible per contract.

**"Borrowed pointers can be kept after the function returns."** No, unless the API permits retaining or specifies a longer lifetime.

**"Ownership transfer happens immediately when passing a pointer."** Not necessarily. It may occur only when the API returns success or accepts an operation.

**"Shared ownership makes an object thread-safe."** No. Refcounting manages lifetime; data synchronization is a separate concern.

**"Once an async operation is canceled, the buffer can be freed immediately."** Only when the contract confirms the operation can no longer touch the buffer.

**"Unregistering a callback means no callbacks are running anymore."** Not necessarily. Enqueued or active callbacks may remain; quiescence is needed before releasing contexts.

**"The GC automatically tracks all native pointers."** No. Runtime-supported handles, pinning, or FFI mechanisms are required.

**"Opaque handles can be freed with free."** No. The module creating the handle must provide the appropriate destroy/release function.

**"If a function fails, no resources were created."** No. The API may have partially initialized state; the contract must specify cleanup and output state.

## 30. Self-Check Scenarios

**Scenario A — Allocator mismatch.** Library A allocates a buffer; application B calls its own allocator to free it. What is the risk? **Heap corruption or runtime crashes**, because allocator/deallocator do not share the same contract.

**Scenario B — Borrowed input.** A parse function only borrows input during the call. Can the caller release the buffer right after the function returns? **Yes**, if the function completed synchronously and the contract confirms it retains no pointers.

**Scenario C — Async input.** An async submit API returns immediately while a background operation still reads the buffer. Can the caller reuse the buffer? **No**, until completion or the ownership milestone specified by the API.

**Scenario D — Transfer-on-success.** An adopt function returns an error. Who still owns the object? **The caller**, if the contract specifies ownership transfers only on success.

**Scenario E — Opaque handle.** A caller receives a handle from a library. Should it call `free(handle)`? **No.** Use the destroy function provided by the library.

**Scenario F — Callback context.** Unregister returns immediately while an old callback is still running. Can the context be freed? **No**, if the callback might still access it; wait for quiescence or use another ownership mechanism.

**Scenario G — Shared reference.** Two modules share a refcounted object. When refcount hits 0, which module destroys it? **The module designated by the contract as owner/deallocator**, typically the module that created the object.

**Scenario H — GC object.** Native code saves a raw pointer to a managed object after the FFI call ends. What is the risk? **The GC may reclaim or move the object** without proper handles/pinning.

**Scenario I — Partial initialization.** A create function allocates an object and then fails to open a file. What must happen? **Clean up created resources, set outputs per contract, and return an error without leaving ambiguous ownership.**

**Scenario J — Concurrent destroy.** Thread A is using a handle while thread B destroys it. What must be defined? **Thread safety, closing state, waiting for in-flight operations, and when resources are released.**

## 31. Takeaways

An ABI does not merely exchange memory addresses; it must exchange **ownership and lifetimes**. Every pointer, buffer, handle, and callback context requires a clear owner, read/write permissions, expiration event, and release mechanism. The allocator creating a resource must be paired with a compatible deallocator; modules creating opaque handles should supply destroy functions.

Distinguish borrowed, owned, transferred, and shared ownership. For async operations, buffers and contexts must stay alive until completion/quiescence per contract; canceling or unregistering does not by itself prove callbacks have stopped. Handling error paths, partial initialization, exceptions, GC, and concurrent release is just as vital as the happy path. When components use different languages or runtimes, an explicit ownership contract is essential for safe and predictable interoperability.
