# Program-Managed Memory and Automatically Garbage-Collected Memory

When a program creates variables, data structures, or objects, it needs memory to hold their state. That memory must remain alive long enough for the program to use it and must be reclaimed when no longer needed. If reclaimed too early, the program may access invalid memory. If never reclaimed, allocated memory continues occupying space and causes the program to consume ever more resources.

Programming languages handle memory lifetimes in several ways. With **explicit memory management**, the program or programmer is responsible for requesting and releasing memory. With **garbage collection (GC)**, the runtime environment tracks which objects are still reachable and reclaims unreachable ones. Some languages use ownership systems and compile-time checks to automatically free memory when a usage scope ends.

Understanding these mechanisms explains why programs leak memory, access freed memory, experience pauses from garbage collection, or consume large amounts of memory even when no longer processing much data.

## 1. The Lifecycle of a Memory Allocation

Memory used by a program typically passes through three stages:

1. **Allocation:** the program or runtime reserves a memory block of an appropriate size.
2. **Use:** the program reads from and writes to the memory while it remains valid.
3. **Reclamation:** the memory is returned to the allocator so it can serve future uses.

For example, an image-processing program may allocate an array for pixels, decode image data into the array, and free the array once finished. If the array is freed before the decoder finishes reading it, the program can fail. If it is never freed despite no longer being used, memory is wasted.

Two familiar concepts are the **stack** and the **heap**. The stack typically holds call frames and local data whose lifetime is tied to a function invocation. The heap typically serves allocations with flexible lifetimes, such as objects created dynamically at runtime. While this organization is common, storage location should not be conflated with ownership: a pointer variable on the stack can point to memory on the heap, and multiple variables can reference the same object.

In C, ordinary local variables have automatic storage duration: their memory is reclaimed when control leaves their scope. In contrast, memory obtained from `malloc` persists until the program calls `free` or the process exits. Therefore, "automatic" in this lesson primarily refers to system-managed object lifetimes—especially garbage collection—rather than merely stack-allocated local variables.

## 2. Explicit Memory Management

In the explicit model, program code decides when to allocate and when to free memory. Giving programmers this control lets them manage reclamation timing directly, while also imposing the responsibility to manage every allocation's lifetime accurately.

### 2.1. Allocation and Deallocation in C

`malloc` requests a memory region sized in bytes. It returns a pointer to the memory or `NULL` if allocation fails. When the memory is no longer needed, the program calls `free` to return it to the allocator.

```c
#include <stdlib.h>

int main(void) {
    size_t count = 4;
    int *values = malloc(count * sizeof *values);

    if (values == NULL) {
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)i;
    }

    free(values);
    values = NULL;

    return EXIT_SUCCESS;
}
```

This snippet performs the following steps:

- Requests enough space for four `int` elements.
- Checks the allocation result before accessing the memory.
- Writes data within bounds from index `0` to `count - 1`.
- Calls `free` exactly once for the allocated block.
- Sets the local pointer to `NULL` after freeing to avoid accidentally reusing that pointer variable.

Setting `values = NULL` does not automatically invalidate other copies of the pointer. If another variable saved the old address, that variable remains a dangling pointer after the memory is freed.

### 2.2. Ownership and Common Errors

A core rule of explicit management is deciding who is responsible for freeing each block of memory. When multiple parts of a program hold a pointer, there must be a clear contract: who owns the memory, who merely borrows it to read or write, and until when it remains valid.

| Error | Cause | Possible Consequence |
|---|---|---|
| Memory leak | Allocated memory becomes unreachable or is never freed | Memory consumption grows steadily |
| Dangling pointer | Pointer still holds an address after its memory was freed | Accesses invalid memory |
| Use-after-free | Reading or writing through a pointer after `free` | Corrupted data, hard-to-reproduce bugs, or security vulnerabilities |
| Double free | Calling `free` multiple times on the same allocation | Corrupts allocator state, potentially crashing the program |
| Freeing an invalid pointer | Passing `free` an address not returned by the matching allocation call | Undefined behavior in C |

The following example has a bug because the program reads memory after freeing it:

```c
#include <stdlib.h>

int main(void) {
    int *number = malloc(sizeof *number);
    if (number == NULL) {
        return EXIT_FAILURE;
    }

    *number = 42;
    free(number);

    /* Bug: the memory is no longer owned by the program. */
    /* printf("%d\n", *number); */

    return EXIT_SUCCESS;
}
```

To avoid this class of bugs, establish consistent ownership conventions, limit pointer scope, free allocations on all exit paths, and prefer data structures with clear lifetimes. For dynamically sized data, validate both the requested size and the allocation result before use.

## 3. Automatic Garbage Collection

In garbage-collected environments, programs generally create objects without calling a free function for each one. A garbage collector runs inside the execution environment to determine which objects remain reachable by the program. Objects with no reference path from starting roots are considered unreachable and eligible for reclamation.

These starting points are commonly called **GC roots**, and may include active local variables, static references, and references held by the runtime in registers or internal structures. Exact details depend on the language and collector.

### 3.1. Object Reachability

Suppose an application has a reference from an active variable to a session object, and from the session object to a user profile. All three objects are reachable. If another object has no reference path from any GC root, the collector can treat it as no longer needed.

```mermaid
flowchart TD
    R[GC root: active variable] --> S[Session object]
    S --> P[User profile]
    X[Unreachable object]
    style X stroke-dasharray: 5 5
```

A GC does not necessarily reclaim an object the moment its last reference disappears. At that point, the object merely becomes **eligible for collection**. The collector may wait for an appropriate cycle depending on runtime policies.

Java example:

```java
import java.util.ArrayList;
import java.util.List;

class MemoryExample {
    static void process() {
        List<byte[]> cache = new ArrayList<>();
        byte[] block = new byte[1024];

        cache.add(block);
        block = null;

        // The array is still reachable via cache.
        cache.clear();

        // If no other references remain, the array becomes eligible for GC.
    }
}
```

Assigning `block = null` does not make the array unreachable because the `cache` list still holds a reference. Once the list is cleared, if no other references exist, the array can be collected. Collection timing is decided by the runtime.

### 3.2. Common GC Implementation Techniques

No single garbage collection algorithm fits every program. Collectors often combine multiple techniques to balance throughput, memory footprint, and latency.

**Mark-and-sweep:** the collector starts from GC roots, traverses references, and marks reachable objects. It then sweeps the managed heap and reclaims unmarked objects. This handles circular references naturally if the entire cycle has no path from roots. However, memory can become fragmented depending on the implementation.

**Copying:** the collector moves live objects from one region to another, updates references, and reclaims the old region wholesale. This compacts live memory into contiguous space and reduces fragmentation, yet requires spare space for copying.

**Generational collection:** the collector partitions objects by age, typically into young and old generations. Because many application objects are short-lived, the collector inspects the young generation more frequently and older generations less often. This exploits common object lifetime patterns, while requiring mechanisms to track cross-generation references.

**Reference counting:** each object tracks the number of references pointing to it. When the count drops to zero, the object's memory can be reclaimed immediately. While timely, reference cycles pose a problem: two objects pointing only to each other keep positive counts even though the rest of the program cannot reach them. Some runtimes pair reference counting with cycle detectors to handle this.

Techniques are often combined. Modern collectors may also perform parts of their work concurrently with the program or split work into phases to reduce pause times. This increases collector complexity and does not guarantee every GC cycle has zero latency impact.

## 4. Automatic Management via Scope and Ownership

Garbage collection is not the only way to avoid manually freeing every object. Some languages use scopes, destructors, and ownership systems to determine reclamation points at compile time or when execution leaves a scope.

### 4.1. RAII in C++

RAII (Resource Acquisition Is Initialization) binds resource ownership to an object's lifetime. When the object leaves scope, its destructor runs and releases the resource. This works for memory as well as many other resource types.

```cpp
#include <vector>

int main() {
    std::vector<int> values(4);
    values[0] = 42;

    // Upon leaving main's scope, values is destroyed and its memory is returned.
    return 0;
}
```

`std::vector` manages its internal array allocation. Programmers can add and remove elements through the container interface without calling `free` directly. For single objects, `std::unique_ptr` expresses exclusive ownership and automatically frees the object when its owner is destroyed.

RAII gives deterministic release timing tied to object lifetimes. It also handles early returns and exceptions more reliably than scattering manual free calls across multiple branches.

### 4.2. Ownership in Rust

Rust uses an ownership and borrowing system to verify how programs use data. Every value has a primary owner; when the owner goes out of scope or transfers ownership, the value is handled per its type's rules. The compiler enforces borrowing rules to prevent many classes of invalid references.

```rust
fn main() {
    {
        let values = vec![10, 20, 30];
        println!("{}", values[0]);
    } // values leaves scope and the vector's memory is reclaimed.
}
```

This example needs no runtime garbage collector tracing reachability of the vector. Reclamation is tied to ownership and scope exit. One should therefore distinguish **ownership-based automatic management** from **runtime garbage collection**: both reduce manual deallocation burden, yet rely on distinct mechanisms and exhibit different timing properties.

## 5. Comparing Memory Management Models

| Criterion | Explicit Management | Garbage Collection | Ownership and Scope |
|---|---|---|---|
| Who determines reclamation time? | Program code or programmer | Runtime collector | Language rules and object lifetimes |
| Timing predictability | Deterministic if conventions are followed | Exact collection cycles not guaranteed | Typically deterministic at scope exit or ownership transfer |
| Programmer responsibility | High; must manage allocation, freeing, and pointer aliasing | Lower for GC-managed object lifetimes | Must design ownership and borrowing relationships |
| Characteristic bugs | Leaks, double free, use-after-free | Retaining unneeded references, heap growth, GC pauses | Designing ownership models; some sharing patterns are trickier |
| Performance profile | Fine-grained control, though cost and bugs depend on implementation | Tracking and collection overhead; potential pauses | Avoids full-heap GC cycles, though allocation/drop costs remain |

No model is universally fastest or best. Results depend on data sizes, allocation rates, object lifetimes, latency constraints, runtime capabilities, and implementation quality.

### 5.1. Practical Strengths and Limitations

Explicit management is valuable when a program needs tight control over allocation and reclamation timing, such as OS kernels, high-performance libraries, or embedded systems. However, memory lifetime bugs can cause elusive crashes and security vulnerabilities.

GC lets code focus more on object relationships, especially with heavily branched data structures or reference cycles. In return, the collector consumes CPU and memory to trace and reclaim objects. Collection cycles can increase latency or temporarily inflate memory footprint. Programs can still leak memory by accidentally holding references to obsolete data, such as appending every historical request to a global list.

Ownership-based management achieves deterministic reclamation without manual free calls for every value. In return, developers must understand ownership and borrowing semantics. Complex shared data structures may require more careful design to express lifetimes cleanly.

## 6. Memory and Other Resources

Reclaiming an object's memory does not automatically ensure other resources held by that object are released on time. Open files, network sockets, synchronization locks, and database connections have their own lifecycles. An unreachable Java object may become eligible for GC, yet the program should still close files or connections deterministically.

Therefore, distinguish two responsibilities:

- **Memory management:** ensuring memory regions are properly allocated, used, and reclaimed.
- **Resource management:** ensuring external resources are closed or returned when finished.

Constructs such as RAII in C++, `try-with-resources` in Java, and `with` in Python tie resource closing to an execution scope. Do not rely on GC timing to close files or release connections.

## 7. Selecting and Testing a Memory Management Model

When designing a component, analyze data lifetimes before selecting a mechanism:

1. Identify where data is created, who owns it, and how long it must live.
2. Determine whether data is shared across components; if so, clarify how access ends.
3. Evaluate latency, throughput, memory budget, and reclamation predictability requirements.
4. Prefer standard language containers, types, and resource-management constructs before building custom allocators.
5. Measure memory usage under realistic loads and test error paths, early returns, and exceptions.

For C or C++ programs, memory analyzers such as AddressSanitizer or Valgrind help detect access and deallocation bugs. For GC-based applications, monitor heap size, reference chains retaining objects, and collection frequency. In both cases, distinguish high memory usage from genuinely live data versus retained garbage or leaked allocations.

### Illustrative Scenario: Request-Handling Server Memory

A server receives requests from many clients. Each request creates an object holding input data and processing results. After sending the response, temporary request data is no longer needed.

- In C, the handler must free temporary buffers along every exit path, including malformed requests and error cases.
- In Java, temporary objects can be collected by the GC once unreferenced. However, if a global cache keeps referencing them, they stay alive and cause continuous heap growth.
- In C++ using RAII, local objects and containers release resources automatically when the request-handling scope exits.
- In Rust, ownership of request data can be transferred across functions; when the final owner's lifetime ends, the data is reclaimed per type rules.

This scenario shows that memory management choices must align with request architecture and data sharing. Regardless of the model, programs must avoid retaining data longer than needed.

## 8. Key Takeaways

- Every allocation has a lifecycle of allocation, use, and reclamation.
- With explicit management, programs must ensure the right memory is freed at the right time and exactly once.
- GC collects objects no longer reachable from GC roots; objects eligible for collection are not necessarily reclaimed immediately.
- GC does not eliminate all memory leaks: unneeded references can still keep objects alive.
- RAII and ownership manage lifetimes automatically via scopes or ownership; they differ from runtime reachability-based GC.
- Memory and external resources such as files, sockets, or connections each require lifecycle management suited to their kind.

When reading or designing a program, trace an object from creation, through every place holding a reference or ownership, until it is no longer used. Tracing that path makes it much easier to verify proper memory reclamation and choose the right management model.
