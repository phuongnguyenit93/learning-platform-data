# Arena, Lifetime Scope, and MemorySegment Ownership

Native memory resides outside the Java heap, yet it remains the application's responsibility to manage. If native memory is allocated without clear ownership and reclamation rules, the process can grow its RSS, hit the container memory limit, or retain memory longer than the work's lifetime. The garbage collector manages Java objects, but does not provide deterministic release timing for all native memory regions.

The Foreign Function & Memory API (FFM) provides `Arena` and `MemorySegment` to manage off-heap memory with explicit lifetime scopes. `Arena` allocates and controls the lifecycle of a group of segments. `MemorySegment` is a handle describing a memory region, providing read/write operations with checks for size, alignment, thread access, and lifetime. Proper design requires defining who owns the arena, how long segments are borrowed, and when all usages have finished so the arena can be safely closed.

## 1. What problem do MemorySegment and Arena solve?

Before FFM, Java applications typically used direct `ByteBuffer`, JNI, or library-specific native APIs to work with off-heap memory. These approaches can be effective, yet easily lead to difficulties with ownership, access bounds, pointer management, and release timing.

FFM introduces two primary abstractions:

- **`MemorySegment`:** represents a contiguous memory region with a defined size and access scope. A segment can represent native memory or certain heap memory regions such as Java arrays.
- **`Arena`:** allocates native segments and manages their lifetime. When an arena is closed, segments allocated from that arena are no longer valid.

Arena implements `SegmentAllocator` and `AutoCloseable`, allowing multiple memory regions to be allocated within the same scope and reclaimed together. This fits requests, batches, native tasks, or processing phases with finite lifecycles.

### 1.1. Distinguishing the memory region from the Java handle

When calling `arena.allocate(...)`, the JVM returns a `MemorySegment` object on the heap describing the native memory region. This Java object is not the entire allocated memory region. The native memory can be much larger than the wrapper object.

```text
Java heap                              Native memory
---------                              -------------
Arena object ------------------------> Arena scope / allocator
MemorySegment object ----------------> contiguous memory region
                                      [ byte ][ byte ][ byte ] ...
```

A segment can be split into multiple slices or views. These views still reference the same memory region and the same lifetime; creating additional slices does not allocate an additional copy of native memory.

### 1.2. Arena does not manage every runtime resource

An arena manages the lifetime of allocations belonging to that arena. It does not automatically close files, sockets, JDBC connections, or executors just because they are used within the same request. Those resources still require their own owners and cleanup APIs such as `close()`, `shutdown()`, or returning a lease to a pool.

`MemorySegment.ofArray(...)` creates a segment backed by a Java array; the underlying memory remains managed by GC. Not every `MemorySegment` is a native allocation belonging to an arena.

## 2. Allocating and accessing MemorySegment

In the FFM API standardized since JDK 22, you can create an arena and allocate native memory as follows:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SegmentExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(16, 8);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println(value);
        }
    }
}
```

`arena.allocate(16, 8)` allocates a 16-byte native memory region with 8-byte alignment. `ValueLayout.JAVA_INT` describes how to read/write an `int` value; offset 0 satisfies the layout's alignment. Upon exiting the `try` block, the arena is closed and allocations belonging to the arena are reclaimed per the FFM contract.

### 2.1. Size, alignment, and lifetime checks

MemorySegment provides checks that help limit memory access errors:

- **Bounds:** read/write operations must fall within the segment's size range.
- **Alignment:** offset and layout must satisfy the operation's alignment requirement.
- **Lifetime:** the segment must still be alive; segments belonging to a closed arena can no longer be accessed.
- **Thread access:** the segment must be accessed from a thread permitted by the arena type.

These checks help catch many errors earlier than raw pointer manipulation. Nevertheless, they do not automatically guarantee valid data formatting, replace input validation, or synchronize data between threads.

### 2.2. Slices and views share the same lifetime

`asSlice(offset, size)` creates a sub-segment pointing to a portion of the original memory region. `asReadOnly()` creates a read-only view. These views do not own independent allocations; they share the same scope as the original segment.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment whole = arena.allocate(128, 8);
    MemorySegment header = whole.asSlice(0, 16);
    MemorySegment payload = whole.asSlice(16, 112);

    MemorySegment readOnlyHeader = header.asReadOnly();
    // Views are valid while the arena remains open.
}
```

When the arena closes, `whole`, `header`, `payload`, and `readOnlyHeader` all become invalid. Keeping a slice in a long-lived field does not extend the lifetime of the native memory after the arena has closed.

## 3. Ownership: who owns Arena and MemorySegment?

A crucial principle is that each arena has one owner responsible for its lifecycle. The owner decides when to allocate, when to stop allocating, when all borrowers have finished, and when to close the arena.

`MemorySegment` is generally a capability to access memory within the arena's scope. Passing a segment to a method or task typically lends access permission; it does not automatically transfer ownership of the arena.

| Component | Ownership Role | Responsibility |
| --- | --- | --- |
| Arena owner | Owns the scope and allocations in the arena | Closes the arena once all usages have finished |
| Segment borrower | Borrows access to the memory region | Never uses after scope expires; does not close the arena if not the owner |
| Slice/view holder | Holds a view into the original memory region | Obeys the same lifetime and thread access rules as the original segment |
| Native callee | May borrow the pointer during a native call | Must not retain the pointer past what the contract allows if the arena will close |
| Async task | Borrows the segment while the task runs | Completes or stops accessing before the owner closes the arena |

### 3.1. One owner closes all allocations

Closing an arena reclaims all allocations belonging to that arena without needing individual `free()` calls for each segment. Therefore, an arena should group allocations with similar lifetimes.

For example, a request might need three native regions: input buffer, scratch buffer, and output buffer. If all three are only used during the request, a per-request arena allows closing them together when the request completes.

Conversely, do not place a buffer that needs to live for the entire application lifetime and a temporary buffer used for only a few milliseconds into the same arena if doing so forces the temporary region to be retained too long.

### 3.2. Never return a segment outside a closed scope

The following pattern has a lifetime bug:

```java
MemorySegment createBuffer() {
    try (Arena arena = Arena.ofConfined()) {
        return arena.allocate(1024);
    }
}
```

The method returns after the `try` block ends, so the arena has already closed before the caller receives the segment. The returned segment is no longer valid. This is an ownership error even though the `MemorySegment` variable still exists on the Java heap.

There are two safe design approaches:

1. The caller passes the arena in and retains control over lifetime.
2. The component returns an owner object encapsulating both the arena and the segment, providing a `close()` method for the caller to end the entire scope.

Do not return a segment whose lifetime depends on a local arena that has already been closed.

## 4. Arena types and lifetime scopes

FFM provides arena types suited to various lifetime models. Choosing the wrong type can cause thread access errors or retain native memory longer than needed.

### 4.1. `Arena.ofConfined()`

A confined arena is bound to the thread that created it. Segments allocated from the arena can only be accessed by the owning thread; the confined arena must also be closed by that owning thread.

This is the right choice for synchronous work with a clear single-thread lifecycle, such as handling a synchronous request, parsing a data block, or calling a synchronous native function.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment scratch = arena.allocate(64 * 1024);
    processSynchronously(scratch);
}
```

After `processSynchronously` finishes, the owner closes the arena. Do not pass `scratch` to another worker thread while the arena is confined.

### 4.2. `Arena.ofShared()`

A shared arena allows different threads to access segments allocated from the arena. The arena can be closed from a thread different from the one that created it.

A shared arena fits when a memory region needs to be used by multiple tasks or threads during the same phase. However, a shared arena only permits sharing lifetime-scoped access; it does not automatically provide locks, transactions, or protection against concurrent writes.

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(4096, 8);
    CompletableFuture<Void> task = CompletableFuture.runAsync(
            () -> processOnWorker(segment), executor);

    task.join(); // Wait for the task to finish before the arena closes.
}
```

In this example, `task.join()` waits for the task to complete normally or exceptionally before the `try` block closes the arena. If multiple tasks share the segment, the owner must wait for all tasks to finish. During cancellation or shutdown, ensure tasks have genuinely stopped accessing before closing the arena; merely sending a cancel signal does not always mean native access has ended.

### 4.3. `Arena.ofAuto()`

An automatic arena uses automatic lifetime management tied to reachability and garbage collection. It may suit reproducible native data that does not require deterministic release timing.

In return, the application does not precisely control when native allocations are reclaimed. As long as the segment or arena remains reachable, the memory can stay allocated. Using an automatic arena for large buffers, frequent allocations, or workloads with tight memory budgets can make the native footprint unpredictable.

Do not use `ofAuto()` to replace `try-with-resources` for requests that need immediate native memory release upon completion. For resources requiring explicit close timing, confined or shared arenas are usually more suitable.

### 4.4. `Arena.global()`

A global arena has a lifetime tied to the entire JVM lifecycle and is not closed under normal application scopes. Segments allocated from a global arena persist for the entire time the process runs.

Only consider a global arena for small, fixed, clearly bounded data that genuinely needs to live for the entire process. Do not use it for request buffers, batch buffers, or load-proportional data; allocations in a global arena are not reclaimed per unit of work.

### 4.5. Comparing Arena types

| Arena | Thread Access | Lifetime | Suitable Use Cases |
| --- | --- | --- | --- |
| `ofConfined()` | Owning thread only | Explicitly closed by owning thread | Synchronous scopes, single-thread requests/tasks |
| `ofShared()` | Multiple threads | Explicitly closed, possibly from another thread | Parallel tasks or shared memory regions |
| `ofAuto()` | Shareable | GC-managed, non-deterministic timing | Reproducible native data not needing deterministic release |
| `global()` | Multiple threads | Entire JVM lifetime | Small, fixed process-lifetime data |

The FFM API was standardized in JDK 22. JDK 19–21 provided FFM as preview releases with different APIs and runtime flags; consult documentation for your exact JDK version rather than copying code across API generations.

## 5. Segment lifetimes and common bugs

A segment's lifetime is bound by the scope of the arena that created it. Once the arena closes, all segments and views depending on that scope become invalid.

### 5.1. Using a segment after the arena closes

```java
MemorySegment segment;
try (Arena arena = Arena.ofConfined()) {
    segment = arena.allocate(128);
}

// Accessing the segment here: the scope has already closed.
byte first = segment.get(ValueLayout.JAVA_BYTE, 0);
```

Reading or writing after the arena closes will fail because the segment is no longer alive. Never use the fact that a segment object still has a reference as proof that the native memory region is still valid.

### 5.2. Slices do not extend lifetime

A slice only narrows the access range. It creates no new owner, copies no data, and does not extend the arena's lifetime. If an API returns a slice to a caller, documentation must state clearly that the caller may only use it while the arena remains open.

### 5.3. Closing an arena while native code still holds a pointer

A native function may store a passed-in pointer for use after the call returns. Java does not automatically know that native code retained that pointer in global state, a callback, or a separate worker.

If the arena closes before native code finishes, native code can access already-freed memory. This is a use-after-free bug at the Java/native boundary and can cause crashes or data corruption.

The contract with a native API must specify one of two patterns:

- **Borrow during call:** the native function uses the pointer only during the call and does not retain it after returning. The arena can close once the call finishes.
- **Asynchronous retain:** the native function keeps the pointer for later use. The owner must keep the arena alive until an explicit completion signal arrives and no native access remains.

If a native library stores pointers, provide an unregister/release API or completion callback so the owner knows when it is safe to close the arena. Do not infer lifetime from when the Java method returns.

### 5.4. Do not mix unrelated lifetimes in one arena

A long-lived arena can retain allocations that only needed to exist briefly. An arena that is too short-lived can be closed while another task is still using a segment. Separating arenas along ownership and lifetime boundaries prevents both problems.

## 6. Choosing confined vs. shared for concurrent work

The decision depends on where segments are accessed and who is responsible for closing.

| Scenario | Typically Suitable Choice | Reason |
| --- | --- | --- |
| One thread parses and processes data synchronously | Confined | Owner and borrower share the same thread, closing at end of scope |
| One request shares a buffer across multiple workers | Shared | Permits cross-thread access; owner waits for all workers |
| Batch split into independent partitions | Multiple confined arenas or shared by design | Each partition has its own lifetime/owner or an explicit shared scope |
| Native buffer used throughout the application | Avoid temporary arenas; consider global only when truly fixed | Long lifetimes need explicit budgeting and ownership |
| Temporary reproducible data without deterministic release | Automatic may be considered | Trade-off is lack of control over reclamation timing |

### 6.1. Shared does not mean data thread-safe

A shared arena lets multiple threads access the same segment. If two threads write to the same memory region, the application still needs synchronization to prevent data races or inconsistent data.

You can partition a segment into non-overlapping slices per worker. If multiple workers must read/write a shared region, use locks, synchronization primitives, or atomic mechanisms matching the layout and memory ordering.

Never let multiple threads write to the same offset just because the arena is shared. Memory access permission and concurrent algorithm correctness are two separate concerns.

### 6.2. Do not close the arena before tasks finish

The owner must track the set of tasks borrowing the segment. Only close the arena after all tasks have finished or are confirmed to no longer access it. Upon task failure, cancellation, or executor shutdown, ensure there is a path guaranteeing no native access remains before cleanup.

With async APIs, you can wrap the arena in a resource owner that completes alongside a `CompletionStage` or task-management scope. Clearly define who is responsible if a task is not submitted, rejected, or never signals completion.

## 7. Ownership when designing APIs

An API accepting or returning a `MemorySegment` must document lifetime and access rights. The type itself does not indicate whether the caller may keep the segment after the method returns.

### 7.1. Caller passes in the Arena

If the caller needs to control lifetime, pass `Arena` into the allocating method:

```java
static MemorySegment encode(Arena arena, byte[] source) {
    MemorySegment target = arena.allocate(source.length, 1);
    for (int i = 0; i < source.length; i++) {
        target.set(ValueLayout.JAVA_BYTE, i, source[i]);
    }
    return target;
}

try (Arena arena = Arena.ofConfined()) {
    MemorySegment encoded = encode(arena, inputBytes);
    consume(encoded);
}
```

`encode`'s contract should state that the returned segment belongs to the caller-supplied arena. The method does not close the arena, and the caller must not use the result after the arena ends.

### 7.2. Component owns the Arena and returns a closable handle

If a component creates its own arena, it should encapsulate both the arena and the segment inside an abstraction with `close()`. The caller receives ownership of the wrapper and closes it when done. The wrapper must prevent segment access after closing and keep callers from inadvertently retaining views past the lifetime.

The design can offer a `withSegment(...)` method limiting caller usage to a callback, or return an `AutoCloseable` owner handle. Which option to pick depends on whether callers need to hold the segment longer or simply operate within a short scope.

### 7.3. Borrowing a segment inside a callback

A callback API can keep ownership internal:

```java
static <T> T withScratchMemory(
        long size,
        Function<MemorySegment, T> action) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(size);
        return action.apply(scratch);
    }
}
```

The caller may only use the segment during the callback. It must not store the segment in a field, return it outside, or hand it to an asynchronous task continuing past the callback. If async is required, the API must keep the arena open until the task finishes.

The example uses `Function` to illustrate a synchronous callback; if operations throw checked exceptions, define a dedicated functional interface to express the exception contract.

## 8. The Java/native boundary and pointer lifetime

FFM allows Java to call native functions through Linker and pass `MemorySegment` as a well-described memory region. Calling native code does not change arena ownership.

Before passing a segment across the native boundary, determine:

- Does the native function only read, or can it write to the region?
- Is the region size passed separately or inferred from the API?
- Does the native function retain the pointer after returning?
- Do callbacks or native workers use the memory asynchronously?
- Can the native function call back into Java while the arena remains open?
- Is there a completion signal and mechanism to release native-side references?

### 8.1. Synchronous pointer borrowing

If the native function only uses the pointer during the downcall, the owner can keep the arena open around the call:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocate(inputSize, 8);
    fillInput(input);

    callNativeSynchronously(input, inputSize);
}
```

`callNativeSynchronously` represents a native call linked via FFM. The native contract must guarantee it does not retain the pointer after returning. The arena is closed only after the downcall finishes.

### 8.2. Native code retaining a pointer asynchronously

If native code enqueues the pointer internally or registers a deferred callback, the arena must remain alive until the native operation finishes. A shared arena can be used if native callbacks or another thread must access it, yet the owner still needs a completion mechanism to know when to close.

Do not solve this by switching to a global arena. That merely extends lifetime indefinitely and can turn an ownership bug into a native memory leak.

### 8.3. Data sizes and structures

Native code often takes a pointer alongside a size, count, or struct layout. Java and native code must agree on:

- Numeric types and field widths.
- Byte order.
- Struct alignment and padding.
- Array sizes and measurement units.
- Null/optional pointer rules.
- Who allocates and who frees the memory region.

FFM `MemoryLayout` and `ValueLayout` help describe data layouts, yet the layout must match the native library's ABI and headers. Do not assume Java structs share identical padding with C structs.

## 9. Arena and the native memory budget

Arenas help group lifetimes, but an arena itself does not automatically enforce a total byte limit for the application. An arena can allocate many segments and keep growing if code does not bound it. Therefore, maintain a dedicated budget for native allocations.

### 9.1. Estimating active memory

A simple model for per-request arenas:

\[
M_{active} \approx N_{concurrent} \times M_{per\ request}
\]

With 80 concurrent requests, each potentially holding up to 2 MiB of native memory, the dedicated budget for that request group can reach roughly 160 MiB. This figure excludes long-lived arenas, direct buffers, native libraries, thread stacks, metaspace, and other allocations.

With multiple work types:

\[
M_{native,total} = \sum_i N_i \times M_i + M_{long-lived} + M_{other}
\]

Where `N_i` is the concurrent task count of type `i`, `M_i` is the allocation limit per task, `M_long-lived` is long-lived native memory, and `M_other` is other native memory.

This is an estimated budget, not an exact RSS measurement. Add allocator overhead, alignment/padding, and allocations created by native libraries if they belong to the same process.

### 9.2. Task-level and process-wide limits

A sound design typically includes:

- A byte limit per request or batch.
- A limit on concurrent tasks allowed to hold native buffers.
- A process-wide native memory limit for the service.
- A rejection or backpressure policy when budget runs out.
- Timeouts/deadlines so tasks do not retain arenas indefinitely.
- Metrics for allocations, closes, active arenas, and lifetimes.

Because `Arena` is not a budget manager by default, you can place an allocator/wrapper layer that tracks total allocated bytes and rejects allocations exceeding the threshold. This layer must account for failed allocations, closes, and allocation alignments; do not count slices as new allocations.

### 9.3. Do not confuse heap limits with native memory limits

`-Xmx` caps the Java heap, not total process memory. Native memory allocated by Arena sits outside the Java heap and still contributes to RSS/container memory. Increasing `-Xmx` does not increase safety headroom for native allocations; on the contrary, it can push the total footprint past the memory limit.

Do not assume `-XX:MaxDirectMemorySize` controls every allocation from FFM Arenas. That flag relates to the JVM's direct buffer mechanism; the scope of FFM/native allocation management depends on the JDK and allocation path. Measure and verify on the running runtime while maintaining application/container-level budgets.

## 10. Monitoring and diagnosing native memory

Heap metrics do not reveal full native memory usage. When using Arenas, combine application-level, JVM, and OS metrics.

| Measurement Source | Metric | Meaning |
| --- | --- | --- |
| Application metrics | Total arena bytes allocated, active arena count, lifetime, close count | Tracks application-managed budgets and lifecycles |
| Process/container | RSS, working set, cgroup memory current/limit | Total memory pressure borne by the process/container |
| JVM | Heap used/committed, thread count, metaspace, code cache | Distinguishes heap from runtime components |
| Native Memory Tracking | JVM native memory categories within supported scope | Aids investigation of JVM-tracked native allocations |
| JFR/profiler | Java allocations, threads, and runtime events | Finds wrapper objects, call sites, and related costs |
| BufferPoolMXBean | Direct/mapped buffer counts and memory used | Tracks JVM-exposed buffer pools; does not represent all FFM allocations |

### 10.1. Native Memory Tracking

On HotSpot, Native Memory Tracking (NMT) can be enabled at startup, for example:

```text
-XX:NativeMemoryTracking=summary
```

You can then use `jcmd` to inspect the summary:

```text
jcmd <pid> VM.native_memory summary
```

NMT has overhead, and its tracking scope depends on the allocation paths the JVM instruments. Do not treat NMT as a complete inventory of every native allocation from third-party libraries or every FFM path. Cross-reference with RSS, container memory, and application-recorded allocation metrics.

### 10.2. Distinguishing leaks from intentionally retained memory

If the active arena count rises continuously or arenas are not closed after tasks finish, there may be a lifecycle bug. If active arenas are steady while RSS is high, the workload may be holding valid buffers, the native allocator may retain pages for reuse, or allocations may come from another component.

To investigate:

1. Record where each arena is created, who owns it, and its intended lifetime.
2. Record total allocated bytes and active segment/arena counts.
3. Record task start, task completion, and arena close timestamps.
4. Compare active allocations after load subsides.
5. Cross-reference the native budget against RSS and container memory.
6. Check whether native libraries retain pointers after the Java scope ends.

Do not conclude a leak solely because RSS does not drop immediately after `Arena.close()`. Native allocators and the OS can retain memory regions for reuse; what matters is that arena-owned allocations are freed per contract and active native usage tends to return to baseline.

## 11. Common mistakes when managing Arenas

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Returning a segment after a local arena closes | Segment's lifetime ends immediately when caller receives it | Caller passes the arena or returns a closable owner handle |
| Using a confined segment from another worker | Thread access fails | Use a shared arena or execute entirely on the owning thread |
| Closing a shared arena while tasks still run | Tasks may access memory past its lifetime | Wait for all borrowers/native operations to finish before close |
| Using a global arena for request buffers | Native memory lives until the JVM stops | Use per-request/batch arenas with deterministic close |
| Using an automatic arena for large allocations needing prompt release | Reclamation timing becomes hard to predict | Use confined/shared arenas and try-with-resources |
| Assuming slices create copies | Misjudges budgets or ownership | Remember slices are views sharing memory and scope |
| Assuming a shared arena synchronizes data automatically | Data races or corrupted data | Use locks, atomics, or partitioned memory regions |
| Native code retains pointer after arena closes | Use-after-free, crashes, or corruption | Specify borrow/retain rules and completion signals |
| Monitoring only the Java heap | Misses native memory pressure | Monitor RSS, cgroups, NMT, and application metrics |
| Treating Arena as a memory cap | Allocations still grow unboundedly | Add per-request and process-wide budgets |

## 12. Arena lifecycle design workflow

When introducing `Arena` and `MemorySegment` into a service, follow this sequence:

1. **Identify the memory type:** native allocation, heap segment, or view of another region.
2. **Identify the owner:** which component creates the arena and is responsible for closing it?
3. **Determine lifetime:** method, request, batch, application, or async task?
4. **Choose the arena type:** confined for single-thread, shared for cross-thread, automatic/global only when lifetime matches.
5. **Define borrowers:** which methods, callbacks, workers, or native libraries receive the segment?
6. **Define completion point:** what condition proves no Java/native access remains?
7. **Close by scope:** use try-with-resources or an owner handle for deterministic release.
8. **Set budgets:** cap bytes per task, concurrency, and process-wide usage.
9. **Instrument metrics:** record active arenas, allocations, closes, RSS, and container memory.
10. **Test failure paths:** exceptions, timeouts, cancellations, rejections, and shutdown must all traverse cleanup.

### 12.1. Testing lifetimes

Useful tests include:

- Segment is accessible before the arena closes.
- Segment and all slices are inaccessible after the arena closes.
- Confined arena rejects invalid access from another thread.
- Shared arena allows cross-thread access while tests still verify data synchronization.
- Arena does not close before asynchronous tasks finish.
- Native callbacks do not continue using pointers after the owner closes.
- Exceptions during processing still pass through cleanup.
- Total allocations are returned to the budget after the scope ends.

Do not use `System.gc()` to test arena close timing. For confined/shared arenas, tests must verify explicit closing and lifetime enforcement without depending on GC.

### 12.2. Service shutdown

If an arena lives at component scope, shutdown must stop accepting new work, wait for tasks using segments to finish, terminate native operations, and then close the arena. Never close the arena while native callbacks or workers can still read/write the memory.

With multiple arenas, maintain a registry or owner handle to track active scopes and detect forgotten scopes. The registry itself must not retain arenas indefinitely; remove entries upon close and emit metrics for over-aged arenas.

## 13. End-to-end example: handling requests with native scratch memory

A service needs to allocate a scratch buffer to transform payloads before calling a synchronous native library. The buffer only needs to live for the current request:

```java
Result handle(byte[] payload) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(payload.length, 8);
        copyPayload(payload, scratch);

        return invokeNativeSynchronously(scratch, payload.length);
    }
}
```

This design has the following properties:

- Each invocation gets its own arena.
- The arena is confined because all operations occur on the same thread.
- The scratch segment never escapes the scope.
- The native function is only allowed to borrow the pointer during the synchronous call.
- The arena is closed when the method exits, even if copying or the native call throws an exception.

If the native function retains the pointer for background processing, this design is no longer valid. In that case, a shared arena or owner handle whose lifetime extends until callback completion is needed, along with timeouts and a budget for pending native memory.

## 14. Practical guidelines

- Treat `Arena` as the owner of a group of allocations and `MemorySegment` as a handle to access memory within that scope.
- Group allocations with matching lifetimes so they can be reclaimed together.
- Use `Arena.ofConfined()` for synchronous work on one thread and `Arena.ofShared()` when cross-thread access is required.
- Use `ofAuto()` only when GC-managed lifetimes are acceptable; avoid it for native memory requiring timely release.
- Use `global()` only for small, fixed allocations that genuinely must live for the entire process.
- Never return segments outside a closed scope; use caller-owned arenas or owner handles.
- Remember that slices and read-only views share the original segment's lifetime.
- Wait for all Java tasks and native operations to finish before closing an arena.
- A shared arena does not replace data synchronization; protect shared memory regions with appropriate mechanisms.
- Do not treat Arena as a memory budget manager; enforce allocation and concurrency limits at the application level.
- Monitor RSS, container memory, active arenas, and native allocations; do not watch only the Java heap.
- Use try-with-resources and test exceptions, cancellations, rejections, and shutdown.

Arena and MemorySegment help manage native memory with verifiable scopes, yet they are only safe when ownership and lifetime are explicitly designed. The owner closes the arena; borrowers access segments only during valid periods; every slice and native pointer must stop being used before the scope ends. Combining appropriate confined/shared arenas, deterministic cleanup, allocation budgets, and native memory observability reduces the risk of use-after-free, leaks, and process- or container-level OOMs.
