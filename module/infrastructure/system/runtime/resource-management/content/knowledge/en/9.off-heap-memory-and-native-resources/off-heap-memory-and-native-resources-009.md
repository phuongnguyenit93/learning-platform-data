# Risks of Use-After-Free and Double-Free

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. For off-heap memory and native resources, lifecycle management is especially critical because many APIs allow explicit memory deallocation. If a component continues accessing a memory region after it has been freed, or frees the same region multiple times, the application can suffer data corruption, crashes, or memory-safety vulnerabilities.

The two central bugs of this lesson are **use-after-free** and **double-free**. They typically appear when ownership is unclear, multiple components hold aliases to the same memory, buffers are returned to a pool while consumers still use them, or one thread closes a resource while another thread is accessing it. Prevention starts with defining who owns the memory, who merely borrows it, when it becomes invalid, and the synchronization mechanism when multiple threads share it.

## 1. Off-heap and native resources have their own lifecycles

### Heap and off-heap memory

Ordinary Java objects are allocated on the heap and reclaimed by the garbage collector when no longer reachable from GC roots. **Off-heap memory** is memory outside the Java heap, typically allocated or managed through the JVM, native libraries, or the operating system. Examples include:

- Direct `ByteBuffer` using native memory for I/O or data exchange.
- Memory allocated via `malloc`, `calloc`, `new`, or C/C++ library allocators.
- Memory allocated by JNI or received from native libraries.
- Memory-mapped files and file-backed mapped regions.
- Buffer pools of networking frameworks, database drivers, or data-processing libraries.
- Memory managed through the Java Foreign Function & Memory API (FFM).

Off-heap is not managed like ordinary heap objects. A Java wrapper may still exist on the heap while the native memory it points to has already been freed; conversely, the wrapper may be unreachable while the native allocation has not yet been reclaimed. The Java object lifecycle must be separated from the native memory lifecycle.

### Native resources are not just memory

Native resources can also be file descriptors, sockets, OS handles, GPU buffers, locks, or contexts managed by native libraries. Some resources require calling dedicated release/close functions; you cannot wait for GC to reclaim them on time.

A resource may have multiple wrapper layers:

\[
Java\ object \rightarrow Native\ handle/pointer \rightarrow Native\ allocation
\]

Each layer can have different lifetime rules. Closing a wrapper does not necessarily close the native memory if the wrapper only borrows the pointer; freeing a native pointer does not automatically invalidate all Java aliases either.

## 2. What is use-after-free?

**Use-after-free (UAF)** occurs when a program accesses a memory region after it has been freed or returned to an allocator/pool. The old pointer or view becomes a dangling reference: the variable still holds the address, yet the memory at that address no longer belongs to the old object.

Simple C example:

```c
#include <stdlib.h>

int main(void) {
    int *value = malloc(sizeof(*value));
    if (value == NULL) return 1;

    *value = 42;
    free(value);

    /* BUG: value no longer points to valid memory to access. */
    int copy = *value;
    (void)copy;
    return 0;
}
```

After `free(value)`, the program no longer has permission to read or write through that pointer. Subsequent access is undefined behavior in C. The program may crash immediately, return stale data, read data the allocator reassigned to another object, or exhibit intermittent failures only under specific load conditions.

### Why is UAF hard to reproduce?

Allocators frequently reuse freed memory. If the block has not been reallocated yet, an invalid access may coincidentally read the old data and appear to work. When load increases, another thread allocates a new object at the same address, and the old pointer may read/write the new object's data. Changing compiler versions, allocators, batch sizes, or thread scheduling can also make the bug appear or disappear.

UAF does not necessarily crash right at the invalid access site. Corrupted memory may only cause a failure in a later operation, leaving a stack trace at crash time that does not point to where the lifetime was violated.

### What consequences can UAF cause?

- Reading freed data or data belonging to another object.
- Overwriting allocator structures, metadata, or business data.
- Corrupting computation results, checksums, requests, or transactions.
- Crashing native code or the JVM process.
- Leaking data if the region was reused for sensitive content.
- Creating security risks by accessing or modifying memory outside its intended lifetime.

In native code, UAF is typically undefined behavior. Never rely on a single test run "still working" to conclude code is safe.

## 3. What is double-free?

**Double-free** occurs when the same allocation is freed multiple times. Example:

```c
#include <stdlib.h>

int main(void) {
    char *buffer = malloc(256);
    if (buffer == NULL) return 1;

    free(buffer);

    /* BUG: the same allocation is freed a second time. */
    free(buffer);
    return 0;
}
```

After the first `free`, ownership of the allocation has ended. A subsequent `free` on the same allocation is undefined behavior. Some allocators detect it and abort the program; in some cases it can corrupt metadata or memory management state before the error is caught.

### Common causes

- Two error-handling branches both assume they must free a pointer.
- Both caller and callee assume they own the resource.
- Cleanup in `finally`/destructor runs after another branch already released.
- Two threads simultaneously call `close()` or `release()` without synchronization.
- A buffer is returned to a pool twice.
- A reference count is decremented more times than acquired/retained.
- Wrapper and delegate both close a native handle even though the wrapper does not own the delegate.

### Why is setting the pointer to `NULL` not enough?

In C, `free(NULL)` is a no-op. Therefore, setting the owning pointer to `NULL` after freeing can prevent repeats on that specific variable:

```c
free(buffer);
buffer = NULL;
```

However, every other alias still holds the old address. If another struct, callback, or thread holds a copy of the pointer, it is not automatically set to `NULL`. Nor does this resolve race conditions when another thread is reading the pointer variable concurrently. The root solution remains clear ownership and lifecycle synchronization.

## 4. Aliases, slices, and views can outlive the original memory

A native memory region may be referenced from multiple variables or wrappers. Those references are often called aliases. Creating an alias does not mean it receives independent ownership.

Conceptual illustration:

```text
Owner ───────┐
             ├──> Native allocation A
View 1 ──────┤
View 2 ──────┘
```

If the owner frees allocation A while View 1 or View 2 is still in use, those views become dangling views. If all three objects independently free A, there is a risk of double-free.

### Buffer slices and duplicates

`ByteBuffer.slice()` and `duplicate()` create views with separate position/limit while sharing backing memory content with the original buffer. Creating a view does not mean bytes were copied into an independent memory region. If the backing memory is explicitly managed by a native API, every view must obey the original region's lifetime.

For `ByteBuffer.allocateDirect()`, Java manages direct memory lifecycle through an internal/JVM mechanism; the standard `ByteBuffer` API provides no public `close()` for callers to free manually. Never call internal APIs or free backing memory while buffers/views are still in use. If explicit native lifetimes are needed, consider FFM `MemorySegment` and `Arena` on supported JDKs.

### Buffer pools and use-after-release

Buffer pools commonly reuse the same memory region to reduce allocation cost. When a borrower calls `release()`, the region can be returned to the pool and issued to another borrower. If the old borrower keeps an alias and continues reading/writing, it can corrupt the new borrower's data.

This is a use-after-release bug even though the physical memory was not returned to the OS. "Released" means the old borrower lost usage rights per the pool contract, not that the bytes instantaneously vanish.

## 5. Ownership is the foundation of prevention

Every allocation needs an explicit rule for owner and borrower:

| Role | Responsibility | Deallocation Right |
|---|---|---|
| Owner | Allocates or receives ownership; manages lifetime; ends resource on time | Has the right and duty to release exactly once |
| Borrower | Uses within the permitted window | Does not free the original allocation, unless the contract transfers ownership |
| Shared owner/refcount manager | Coordinates multiple concurrent consumers | Frees when lifetime/refcount conditions permit |
| Pool | Manages allocations and reuse | Receives released buffers and decides re-issuance |

A useful rule: **each allocation has one defined lifetime termination path; all aliases must stop being used before that point**.

APIs must clarify:

- Does a function returning a new pointer/segment/buffer transfer ownership to the caller?
- Is a passed-in pointer parameter borrowed or an ownership transfer?
- Do `close()`, `free()`, `release()` free memory or merely return it to a pool?
- Do views/slices share backing memory and reference counts?
- After release, which operations are forbidden?
- If initialization fails midway, who is responsible for cleaning up resources?

Do not rely on variable names like `buffer`, `sharedBuffer`, or `nativeHandle` to guess ownership when the contract is unclear.

## 6. RAII and smart pointers in C++

In C++, **RAII (Resource Acquisition Is Initialization)** binds resource lifetime to the lifetime of a managing object. When the owning object leaves scope or is destroyed, the destructor frees the resource. This avoids many manual cleanup branches.

Example using `std::unique_ptr` for single ownership:

```cpp
#include <memory>

struct NativeState {
    int value;
};

void process() {
    auto state = std::make_unique<NativeState>();
    state->value = 42;
    // When state leaves scope, the allocation is freed automatically.
}
```

`unique_ptr` expresses exclusive ownership. Owners cannot be copied; ownership can be transferred via `std::move`. Raw pointers obtained from `get()` should only be treated as borrowed pointers within the owner's lifetime.

For resources not freed with `delete`, a custom deleter can be used:

```cpp
#include <memory>

struct NativeHandle {};
NativeHandle* create_native_handle();
void close_native_handle(NativeHandle* handle);

using HandlePtr = std::unique_ptr<NativeHandle,
                                  decltype(&close_native_handle)>;

HandlePtr open_handle() {
    return HandlePtr(create_native_handle(), &close_native_handle);
}
```

This illustrative code requires `create_native_handle()` to return a valid handle or `nullptr`. A custom deleter pairs the exact release function with the owner and avoids accidentally calling `delete` on resources requiring a dedicated close API.

### `shared_ptr` does not eliminate every risk

`std::shared_ptr` manages lifetime via the control block's reference count. When the last owner is destroyed, the deleter is invoked. However:

- Raw pointers obtained from `shared_ptr.get()` do not keep the reference count alive.
- If a raw pointer is used after all `shared_ptr` instances have expired, UAF still occurs.
- Reference cycles between `shared_ptr` instances can keep objects alive forever; use `weak_ptr` when non-owning references are needed.
- `shared_ptr` does not automatically make the underlying data thread-safe.

Smart pointers help express ownership, yet borrowers must still keep an owner alive throughout access and synchronize shared data access.

## 7. Java direct buffers and JNI

### Direct ByteBuffer allocated by Java

`ByteBuffer.allocateDirect(size)` creates a direct buffer with off-heap backing memory. The JVM manages reclamation of this region; the buffer object and related views must be managed per the API's lifetime rules. Never assume calling `clear()` or `flip()` frees memory: those methods only change the buffer's read/write state.

The following operations do not free native memory:

- `buffer.clear()` resets position/limit.
- `buffer.flip()` switches from write to read mode.
- `buffer.compact()` preserves remaining data and prepares for further writes.
- Setting a Java variable to `null` only drops one reference; it does not guarantee native memory is reclaimed immediately.

Do not use reflection or internal APIs like `Unsafe` to force freeing a direct buffer while aliases may still exist. For scoped deterministic release needs, see FFM in the next section.

### Direct ByteBuffer created by JNI

JNI can use `NewDirectByteBuffer(address, capacity)` to create a Java `ByteBuffer` pointing to native memory. Creating the wrapper does not automatically transfer ownership of the native allocation to Java. Native code must ensure the memory remains valid for as long as Java may access the buffer.

Example of a lifetime bug:

```c
#include <jni.h>
#include <stdlib.h>

jobject create_buffer_view(JNIEnv *env) {
    void *memory = malloc(4096);
    if (memory == NULL) return NULL;

    jobject buffer = (*env)->NewDirectByteBuffer(env, memory, 4096);
    if (buffer == NULL) {
        free(memory);
        return NULL;
    }

    free(memory); /* BUG if Java still retains or uses the buffer. */
    /* The Java buffer may still exist while backing memory lifetime has ended. */
    return buffer;
}
```

The example above only illustrates the bug. A proper design needs a native owner that lives long enough, or an explicit close/lease API for Java to signal when it is no longer using the buffer. If Java can retain the buffer asynchronously, native code must not free just because the initial JNI method returned.

### Safer JNI design

- Tie native allocations to an owner handle/object with an explicit release method.
- Never let raw pointers escape the agreed lifetime scope.
- Synchronize closing with all Java/native operations using the memory region.
- If there are multiple borrowers, use leases/reference counts with explicit contracts or copy data to independent memory.
- After closing, mark the handle invalid and reject further access.
- Never let both Java and native code assume they are the sole owner.

JNI local references also have their own JNI frame lifetime; holding a global reference does not automatically keep backing native memory alive longer. Java reference lifetime and native memory lifetime are two separate concerns to manage.

## 8. Java Foreign Function & Memory API

Since JDK 22, the Foreign Function & Memory API has been standardized for working with native memory and native functions under the segment/arena model. `MemorySegment` represents a memory region; `Arena` manages lifetime and frees memory allocated within the arena.

Example using an arena with block-scoped lifetime:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public int calculate() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = arena.allocate(4);
        segment.set(ValueLayout.JAVA_INT, 0, 42);
        return segment.get(ValueLayout.JAVA_INT, 0);
    } // Arena closes and frees allocations belonging to the arena.
}
```

`Arena.ofConfined()` creates an arena bound to the creating thread; segment accesses from unauthorized threads are checked and rejected by the API. When the arena closes, segments belonging to it become invalid; subsequent accesses fail with a lifetime-check exception rather than allowing code to continue reading freed memory.

### Choosing the right arena

- `Arena.ofConfined()`: suitable when one thread owns and uses the memory within a scope.
- `Arena.ofShared()`: used when segments must be accessed from multiple threads; still requires coordination so the arena is not closed while another thread is using it.
- `Arena.global()`: lifetime tied to the process/JVM and never closed under normal scopes; use only when long lifetime is intentional.
- `Arena.ofAuto()`: arena with automatically managed lifetime; unsuitable when deterministic release timing is needed.

Do not pick a shared arena merely to skip designing ownership. Allowing multiple threads to access does not mean data is protected from races or the arena is safe to close at any time.

### Rules when using MemorySegment

- Keep `Arena` alive for the entire duration segments are accessed.
- Do not return segments outside the scope if the owner will close the arena before the caller finishes.
- For asynchronous tasks, submit segments only when the arena is kept alive until tasks finish.
- Do not call `close()` concurrently with ongoing reads/writes; use a lifecycle coordinator to drain borrowers first.
- Transfer segments across threads only according to the arena type and API contract.
- Put allocation and closing in `try-with-resources` so cleanup runs even on exceptions.

## 9. Reference counting and buffer pools

Some libraries use reference counts to manage shared memory. Each acquire/retain increments usage count; each release decrements it. When the count reaches 0, the resource is freed or returned to the pool.

Conceptual model:

\[
refCount_{new} = refCount_{old} + retainCount - releaseCount
\]

If releases exceed retains/acquires, the count can reach 0 too early or become invalid. If retains exceed releases, allocations may never be reclaimed.

### Netty ByteBuf

In Netty, `ByteBuf` can be reference-counted. `release()` decrements the reference count; when the count hits 0, the buffer is freed or returned to the allocator/pool. Views like `slice()` and `duplicate()` share contents and do not automatically increment the reference count; variants like `retainedSlice()` or `retainedDuplicate()` are used when an additional reference is needed per the API contract.

Example illustrating handoff rules:

```java
ByteBuf message = receiveMessage();
try {
    process(message);
} finally {
    message.release(); // this consumer ends its lease
}
```

This snippet is valid only if the current method received ownership of the handed-off reference. If passing `message` to an async consumer, retain/transfer according to Netty's exact rules and release only where the corresponding lease ends. Never release in the producer while letting the consumer continue using the same reference.

### Balancing rules

- Every acquire/retain must have a matching release.
- Never release a reference owned by another component.
- If creating a retained view, release that exact view/reference per the library contract.
- Never access a buffer after the final release.
- Never assume every `close()`/`release()` method is idempotent.
- Use the library's leak detection in test environments when available.

Reference counting alone does not resolve races when one thread acquires a new reference while another thread releases the final reference. A mechanism is needed to ensure new acquires succeed only while the owner/reference remains valid, such as locks, ownership transfer over queues, or safe lease APIs.

## 10. Race condition: one thread uses, another frees

A classic scenario:

```text
Thread A                         Thread B
--------                         --------
read pointer P
                                 free(P)
read/write via P ---> UAF
```

Reading the pointer before `free` does not guarantee the memory stays alive until access finishes. If Thread B closes the resource while Thread A is still processing, the lifetime was terminated prematurely.

### Why a simple atomic reference count may be insufficient

An atomic counter guarantees increment/decrement operations are atomic, yet does not automatically guarantee Thread A can safely increment the count if Thread B has already decremented to 0 and freed the memory before A acquired a reference. A synchronization mechanism is needed across both the "acquire permission" step and the "terminate lifetime" step.

Common safe patterns:

- **Lifecycle-protecting lock:** threads acquire the lock before accessing; close acquires the same lock and frees only after no borrowers remain.
- **Ownership transfer:** transfer the resource through a queue/channel; after transfer, the producer stops using the transferred reference.
- **Synchronized lease/reference counting:** acquire succeeds only while the resource remains open; close waits for borrowers to drop to 0 before freeing.
- **Read-copy-update/epoch/hazard pointers:** used in complex native systems to defer reclamation until no readers can hold old pointers.
- **Data copy:** if the shared region is small, copying to a consumer-owned buffer can be simpler and safer than managing aliases.

Choose the mechanism based on complexity and cost. Do not implement custom lock-free reclamation if a simple ownership model suffices or the library already provides safe primitives.

## 11. Lifetime bugs that are easy to miss

### Callback runs after the owner has closed

A component registers a callback to process a native buffer later. The component shuts down and frees the buffer, yet the callback remains in an executor/queue. When the callback runs, it uses memory whose lifetime has ended. Cancel callbacks, drain queues, or keep leases alive until callbacks finish.

### Timeout does not truly cancel work

A request timeout may only stop the caller from waiting while the native operation keeps running. If timeout code frees the buffer immediately, the native worker is still accessing the buffer and can trigger UAF. Confirm the operation has stopped or enforce cancel/quiescence before releasing.

### Reusing buffers too early

A producer sends a buffer to a consumer and immediately returns the buffer to the pool. Before the consumer finishes processing, the producer or another task writes new data into the same region. Use leases/ownership transfer to return to the pool only when the last consumer finishes.

### Exception path freeing multiple times

An error-handling branch calls release and then rethrows an exception outward, where `finally` also releases the same resource. Place cleanup in a single owner or use a wrapper with explicit lifecycle state; do not let multiple layers independently decide to free.

### Closing while another object holds a view

The owner closes an arena or native handle while a view/slice remains stored in a cache or another component's field. Bound view lifetimes within the owner's scope or transfer ownership/leases explicitly.

## 12. API design to reduce errors

Good APIs make lifetimes visible and hard to misuse:

- Prefer returning resource-managing objects rather than raw pointers/bare addresses.
- Use clear names like `borrow`, `retain`, `release`, `takeOwnership`, `close` and document semantics.
- Distinguish methods returning borrowed views from methods creating new allocations.
- Use scopes/arenas/RAII to bound lifetimes to blocks.
- Never store borrowed pointers in fields with longer lifetimes than the owner.
- When handing resources to async tasks, transfer ownership or create bounded leases.
- Coordinate close/release at a single clear lifecycle point.
- If an API can be called concurrently, document thread-safety and rules for closing while in use.
- For pools, provide wrappers/handles checking released state to catch misuse early in debug environments.

Do not merely add a `closed` flag to a wrapper and consider the problem solved. A flag may block a second close through that wrapper, yet it does not invalidate raw pointer aliases, prevent another thread currently using it, or protect pointers copied outward.

## 13. Detecting UAF and double-free

### AddressSanitizer

AddressSanitizer (ASan) is a common instrumentation tool for detecting memory access bugs such as heap use-after-free, heap buffer overflow, and double-free in native code. Build code with the sanitizer and run representative workloads/tests.

Example with Clang on supported environments:

```bash
clang -O1 -g -fsanitize=address -fno-omit-frame-pointer \
  native_module.c -o native_module_asan
```

ASan carries CPU and memory overhead; it fits test, staging, or controlled canary runs. Do not assume uninstrumented production binaries provide the same level of detection.

### UndefinedBehaviorSanitizer and ThreadSanitizer

- **UBSan** detects certain forms of undefined behavior in native code, such as alignment or arithmetic errors depending on instrumentation config.
- **TSan** detects data races between threads; races can be why close/free happens while a reader is still active.
- ASan and TSan typically require separate builds/configurations; not all sanitizers can be combined in the same binary or platform.

### Valgrind Memcheck

Memcheck can detect invalid reads/writes, use-after-free, double-free, and certain leaks in native programs. The tool generally slows programs substantially, so use it in suitable testing environments.

### JVM and native tools

- **JFR:** tracks allocations, GC, threads, and JVM activity; useful for finding allocation pressure, though it does not replace sanitizers for native UAF.
- **Native Memory Tracking:** tracks several HotSpot-managed native memory categories; does not cover all allocations across every JNI library.
- **BufferPoolMXBean:** tracks count/capacity/memory of JVM-exposed direct buffer pools.
- **Core dumps + debugger:** analyzes native crashes, stack traces, and pointer state at failure time.
- **Framework leak detection:** e.g., Netty offers unreleased-buffer detection modes in test environments.

No single tool proves lifetime completely safe. Combine static ownership reviews, sanitizer-enabled tests, stress/concurrency tests, and runtime metrics.

## 14. Metrics and alerts for off-heap/native memory

Track the following metrics per process, pool, or owning component:

| Category | Metric | Signs Requiring Investigation |
|---|---|---|
| Native allocation | Bytes allocated, bytes freed, outstanding bytes | Outstanding grows over time without returning to baseline |
| Allocation count | Allocation/free counts, allocation failures | Allocation and free counts diverge or allocation errors rise |
| Buffer pool | Active, idle, pooled, in-use, released count | In-use buffers climb after workload finishes |
| Reference count | Retain/release, outstanding buffer count | Count fails to return to expected state or release errors occur |
| Direct buffer | Count, memory used, total capacity | Direct memory rises while heap stays stable |
| Native process/container | RSS, cgroup memory current/max, OOM events | Container memory rises without heap explaining it |
| Errors | Invalid accesses, allocator aborts, double-releases, leak warnings | Errors appear under concurrent load or shutdown |

Custom metrics must have clear units and semantics. Cumulative `allocated bytes` cannot be compared directly with `outstanding bytes`; measure both allocations and frees or live bytes at measurement time. Avoid high-cardinality metric labels like pointer addresses or buffer IDs.

For JVM-managed direct buffers, read `BufferPoolMXBean` to observe `direct`/`mapped` pools depending on the JVM. For custom native libraries, instrument the library's allocator/owner because NMT may not observe allocations outside HotSpot.

## 15. Procedure for investigating suspected UAF or double-free

1. **Identify resource and owner:** native allocation, direct buffer, JNI pointer, pooled buffer, segment, or handle; identify the component responsible for release.
2. **Trace lifetime:** allocate/acquire time, publish/transfer, borrower start/end, close/release, and when memory becomes eligible for reuse.
3. **List aliases:** raw pointers, Java wrappers, slices/duplicates, callbacks, closures, async tasks, and references stored in fields/caches.
4. **Inspect all exit paths:** success, exception, timeout, cancellation, retry, shutdown, and partial initialization.
5. **Inspect concurrency:** can close run concurrently with read/write; is acquire synchronized with final release; do queues still hold tasks retaining buffers?
6. **Reproduce in instrumented tests:** run appropriate ASan/TSan/UBSan or Memcheck, increase concurrency, and repeat lifecycles.
7. **Analyze crash/allocator reports:** identify allocation/free stacks and invalid accesses if provided by tools.
8. **Fix ownership contract:** consolidate to one owner, scoped lifetimes, safe leases/refcounts, or copies; remove invalid aliases.
9. **Stress test and soak test:** test normal load, bursts, timeouts, cancellations, and shutdown.
10. **Monitor after fix:** outstanding native bytes, buffer pools, direct memory, crash rates, and memory trends.

Merely adding null checks or catching exceptions around native calls leaves the lifetime bug intact. UAF/double-free is an access-right and deallocation-right bug; fix ownership paths and synchronization rather than masking symptoms.

## 16. End-to-end example: native buffers in an asynchronous pipeline

A service receives payloads, copies them into a native buffer for a compression library to process, and sends the compressed buffer to a socket-writing thread. The initial design has three components:

- `CompressionService` allocates the buffer.
- `CompressionWorker` writes compressed data into the buffer.
- `NetworkWorker` sends the buffer over the socket.

The bug occurs when `CompressionService` releases the buffer right after submitting the task to `NetworkWorker`. The network worker still holds a view and reads memory already returned to the pool. That is use-after-release; if the old worker also releases again, the pool can hit double-release or corrupt reference count state.

A safer design:

1. `CompressionService` creates the resource and holds initial ownership.
2. When passing to `CompressionWorker`, ownership or a lease is explicitly transferred.
3. After compression completes, the worker transfers the buffer along with the lease to `NetworkWorker`; it stops using the buffer after transfer.
4. Once `NetworkWorker` finishes sending or fails, it ends its lease.
5. Only when no borrowers remain does the owner/pool free or reuse the buffer.
6. On shutdown, stop accepting new tasks and drain/cancel tasks still holding leases before closing the allocator/pool.

If the buffer library supports reference counting, follow the library's retain/release contract at each handoff to a new consumer. If using FFM, the arena must stay alive until both workers complete and must not close before then. If lifetime across multiple threads cannot be guaranteed, copying the payload into a consumer-owned buffer can be a simpler option.

## 17. Lifetime review checklist

When reviewing code containing `free`, `delete`, `close`, `release`, `retain`, `Arena.close()`, or JNI pointers, check:

1. Who allocates and who is the final owner?
2. Does the function return an owned or borrowed resource?
3. Are there aliases, slices, duplicates, callbacks, or async tasks retaining addresses/memory?
4. Can the owner free before borrowers finish?
5. Do any exception/timeout/cancel branches release twice or fail to release?
6. Are allocator/deallocator pairs matched (`malloc/free`, `new/delete`, `new[]/delete[]`, or corresponding custom APIs)?
7. Are reference counts balanced, and is final acquire synchronized with final release?
8. Can buffer pools reuse memory while old aliases remain alive?
9. Does shutdown drain borrowers and in-flight tasks before closing allocators/clients?
10. Are sanitizers, stress tests, and metrics in place to detect invalid accesses or outstanding resources?

## 18. Key takeaways

- **Use-after-free** is accessing memory after its lifetime has ended; **double-free** is freeing the same allocation multiple times.
- UAF can read/write reused data, causing corruption or crashes; double-free can corrupt allocator state. In native code, both are typically undefined behavior.
- Aliases, slices, duplicates, JNI wrappers, and pooled buffers can share backing memory; creating a view does not grant independent ownership.
- Every allocation needs an explicit owner; borrowers must stop using it before the owner releases.
- RAII/`unique_ptr`, FFM `Arena`/`MemorySegment`, leases, and reference counting help express lifetimes, yet aliases and concurrency still require proper handling.
- Simple atomic reference counts alone do not solve races between acquire and final release; use locks, ownership transfers, safe leases, or suitable reclamation mechanisms.
- JNI `NewDirectByteBuffer` creates a wrapper for native memory; the native owner must keep the memory valid for as long as Java may access it.
- Netty `ByteBuf` has specific retain/release rules; ordinary views and retained views have different semantics.
- ASan, TSan, UBSan, Valgrind, JFR, NMT, and leak detection tools provide different observation angles; combine multiple verification methods.
- On shutdown, stop accepting new work, drain borrowers/tasks, and free native memory only after no valid accesses remain.

Explicit lifetime and ownership management prevents accessing invalidated memory, avoids repeated deallocations, and reduces hard-to-reproduce bugs in applications using off-heap/native resources. Design so all aliases stop using the memory before the allocation is reclaimed, and so only the proper owner performs the final deallocation.
