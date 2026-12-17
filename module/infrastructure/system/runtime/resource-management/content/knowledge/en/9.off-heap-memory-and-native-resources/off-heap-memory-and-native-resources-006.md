# Foreign Function and Memory API Across JDK Versions

Java applications sometimes need to work with off-heap memory or call functions from native libraries written in C/C++. Common scenarios include image/video processing, data compression, cryptography, drivers, scientific libraries, networking, and legacy system integration. Previously, Java typically used JNI or library-specific native APIs. JNI is capable, yet it requires native code, platform-specific build pipelines, and fairly complex pointer and memory management rules.

The Foreign Function and Memory API (FFM) provides a unified Java model for allocating, accessing, and freeing native memory, describing data layouts, looking up symbols in native libraries, and invoking functions according to the platform ABI. The API also provides lifecycle management and access bounds checking for memory regions represented by MemorySegment.

Crucially, FFM evolved across several JDK versions. Code using jdk.incubator.foreign from JDK 17–20 cannot be treated as directly compatible with the stabilized java.lang.foreign API from JDK 22 onward. When building or upgrading an application, determine the target JDK first, then select the right package, lifecycle management style, and native access enablement method.

This lesson falls under **RUNTIME_RESOURCE_MANAGEMENT**: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, setting timeouts, limiting load, and monitoring JVM/container metrics. The focus is on using FFM appropriately for the target JDK version to work with native memory more safely and avoid leaks or accessing memory after its lifecycle has ended.

## 1. What problem does the Foreign Function and Memory API solve?

FFM consists of two related groups of capabilities:

- **Memory API:** represents memory regions with MemorySegment, describes structure with MemoryLayout, accesses data in a typed manner, and manages lifetime with Arena.
- **Foreign Function API:** links to native functions via Linker, resolves function addresses via SymbolLookup, describes C signatures via FunctionDescriptor, and invokes functions via MethodHandle.

These capabilities allow Java to:

- Allocate native memory off-heap and free it at a deterministic lifecycle boundary.
- Read/write native data with bounds checking and layout-based alignment.
- Describe structs, unions, arrays, and explicitly sized data types.
- Call functions in native libraries without writing a JNI wrapper layer for every function.
- Create callbacks for native code to call back into Java via upcall stubs.
- Work with memory mapped from files or shared from other APIs.

FFM does not turn native memory into GC-managed heap. MemorySegment is a Java object representing a memory region; the native data the segment points to still has its own lifecycle. Once the arena has closed or the native allocation has been freed, accessing the segment can fail or cause severe errors if the memory is mismanaged outside the API.

Nor does FFM automatically make a native library safe. Developers must still understand the ABI, C type sizes, alignment, pointer ownership, deallocation rules, and library thread-safety.

## 2. API milestones across JDK versions

This is the first point to establish before writing code.

| JDK Version | FFM Status | Notable Package / Model |
|---|---|---|
| JDK 17 | First incubator | jdk.incubator.foreign; experimental API and scope model |
| JDK 18 | Second incubator | Continued API changes in the incubator module |
| JDK 19–20 | Incubator | Updates further refined the Memory/Linker API; type names and lifecycles still differ from the final release |
| JDK 21 | Preview | API moved to java.lang.foreign, using Arena, MemorySegment, Linker |
| JDK 22 | Final | FFM finalized via JEP 454; java.lang.foreign is a stable API |
| JDK 23 onward | Finalized API | Uses the java.lang.foreign API foundation; check release notes if relying on new features or JDK-specific behavior |

### 2.1. JDK 17–20: incubator API

JDK 17–20 provide FFM as an incubator feature in the jdk.incubator.foreign module. Code must enable the module at compile/run time, for example:

~~~bash
javac --add-modules jdk.incubator.foreign Example.java
java --add-modules jdk.incubator.foreign Example
~~~

Across these releases, the API changed with each incubation round. Older examples may use types such as CLinker, ResourceScope, MemoryAddress, MemoryAccess, or different segment creation methods than the current API. Do not take JDK 17/18 code and merely change imports to run on JDK 22.

When maintaining an application on JDK 17–20, read the documentation for that exact version and pin the JDK/module in the build. If planning an upgrade, build an internal adapter layer to isolate the incubator API, then migrate the adapter to the final API when upgrading the JDK.

### 2.2. JDK 21: preview API

JDK 21 moved the API to the java.lang.foreign package and introduced the model based on Arena, MemorySegment, Linker, and SymbolLookup. However, it was still a preview feature. Compiling and running required enabling preview accordingly:

~~~bash
javac --release 21 --enable-preview Example.java
java --enable-preview Example
~~~

A preview API is not a stable contract. A subsequent preview or final release can alter signatures or usage compared to the earlier version. JDK 21 code must be reviewed and migrated before building on JDK 22.

### 2.3. JDK 22 onward: final API

FFM was finalized in JDK 22 via JEP 454. For JDK 22 onward, use the java.lang.foreign package and the stable Arena/MemorySegment/Linker model:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Use segment while the arena remains open.
}
// Arena closes; native segments managed by the arena become invalid.
~~~

The example above uses the final API from JDK 22. `--enable-preview` is not required to use finalized FFM. For code on the classpath or modules not granted native access, certain linking/calling native operations require enabling the corresponding permission; this is covered in the native access section.

For newer JDKs, consult the API documentation of the exact JDK being deployed. The concepts and final API described in this lesson form the foundation, though JVM options, native access restrictions, and implementation details can vary by release.

## 3. Choosing a strategy for the target JDK

Before writing or upgrading FFM code, answer:

1. Which JDK must the application run on in production?
2. Can the build require that exact JDK, or must it support multiple versions?
3. Is the FFM API in use incubator, preview, or final?
4. Are native libraries available for the target operating systems and CPU architectures?
5. Who owns the memory and who is responsible for freeing it?
6. Are the modules/classpath granted native access under deployment policy?

If a project still runs on JDK 17, it cannot use the final java.lang.foreign API as if it were available there. You may continue using JNI or the incubator API with explicit acceptance of upgrade risk; for new projects, consider upgrading to a JDK with finalized FFM if product requirements allow.

Avoid scattering multiple FFM code branches throughout the application. Isolate native interaction behind a Java interface, such as NativeImageCodec, NativeCompressor, or NativeCryptoProvider. Business components call the interface; a dedicated implementation handles API version, library loading, layouts, and lifecycles.

## 4. Core types in the final API

| Type | Role |
|---|---|
| Arena | Manages the lifecycle of segments allocated from or associated with the arena |
| MemorySegment | Represents a memory region with a defined size and access scope |
| MemoryLayout | Describes data structure, size, alignment, and member elements |
| ValueLayout | Describes value types such as byte, short, int, long, float, double, and address |
| Linker | Bridges Java signatures with the platform's calling convention |
| SymbolLookup | Looks up symbols/functions in native libraries or the native environment |
| FunctionDescriptor | Describes return type and parameter types of a native function |
| MethodHandle | Represents a linked function call invokable from Java |

These types work together. Arena controls lifetime; MemorySegment defines the memory region; MemoryLayout defines how bytes are interpreted; Linker and FunctionDescriptor describe the call; SymbolLookup locates the function address.

## 5. Arena and native memory lifecycle

Native memory is not reclaimed by GC like heap objects. Therefore, FFM introduces Arena to define who owns a memory region and when that memory becomes invalid.

Common arena types in the final API:

| Arena | Characteristics | Use Case |
|---|---|---|
| Arena.ofConfined() | Thread-confined owner; access/close obey confinement | Synchronous requests or operations within a single thread |
| Arena.ofShared() | Accessible from multiple threads; callers synchronize shared data themselves | Memory regions shared across workers |
| Arena.global() | Process-wide lifetime; never explicitly closed | Native data that must live for the entire JVM lifetime |
| Arena.ofAuto() | Automatically managed lifetime; unsuitable when deterministic release timing is needed | Cases where non-deterministic reclamation timing is acceptable |

### 5.1. Arena.ofConfined()

This is usually a good choice for memory used within a single execution flow:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

void processRequest() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(64 * 1024);
        performNativeWork(scratch);
    }
}
~~~

Upon exiting try-with-resources, the arena closes and allocations managed by the arena are freed. The segment can no longer be accessed after the arena closes. This creates a readable lifetime boundary and reduces the risk of forgetting to free memory.

Do not return a segment belonging to a confined arena outside the closed scope. If results must outlive the scope, copy the needed data to a heap object or allocate in an arena with an appropriate lifetime.

### 5.2. Arena.ofShared()

Use a shared arena when multiple threads need to access the same segment:

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(4096);
    executor.submit(() -> updateNativeBuffer(shared));
    executor.submit(() -> inspectNativeBuffer(shared));
    waitForTasksToFinish();
}
~~~

This is an illustrative example; waitForTasksToFinish() must ensure all tasks have finished before closing the arena. A shared arena permits multi-thread access but does not automatically synchronize data. If two threads write to the same location or one reads while another writes, the application still needs locks, atomic protocols, or suitable ownership rules.

Never close a shared arena while threads might still access the segment. Closing the arena is the reclamation boundary; stop/await all workers, callbacks, and native calls beforehand.

### 5.3. Arena.global() and Arena.ofAuto()

Arena.global() suits data whose lifetime matches the JVM, yet allocations in this arena are never explicitly freed before the process exits. Do not use a global arena for requests or frequently created buffers because native memory can accumulate over the process lifetime.

Arena.ofAuto() uses automatic reclamation when the arena is no longer referenced. This can be useful when non-deterministic lifetime is acceptable, though it does not replace explicit resource management for sockets, buffers, or large regions requiring timely release. For servers handling continuous load, arenas with explicit close boundaries are generally more predictable.

## 6. Allocating and accessing MemorySegment

With the final API, native memory can be allocated from an arena:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
    segment.set(ValueLayout.JAVA_LONG, 8, 9000L);

    int count = segment.get(ValueLayout.JAVA_INT, 0);
    long timestamp = segment.get(ValueLayout.JAVA_LONG, 8);
}
~~~

Each access operation specifies a layout and an offset. FFM checks segment bounds and layout alignment constraints; out-of-bounds or misaligned accesses throw errors rather than silently reading/writing outside the segment.

When allocating, alignment can be specified:

~~~java
MemorySegment aligned = arena.allocate(256, 16);
~~~

Alignment must match the structure expected by the native library. Do not pick arbitrary alignments if data will be passed to C; use the appropriate layout or ABI.

### 6.1. MemorySegment does not equate to native memory

MemorySegment is an abstraction for a memory region—not every segment is allocated off-heap. The API can create segments from heap arrays, ByteBuffers, file mappings, or native allocations. Identify the source and ownership of a segment before deciding who may close or retain it.

Example:

~~~java
byte[] bytes = new byte[1024];
MemorySegment heapSegment = MemorySegment.ofArray(bytes);
~~~

The segment above represents a byte array on the heap. It cannot be freed by closing a native arena. Likewise, segments created from buffers or file mappings must follow the lifecycle of their respective backing source.

## 7. MemoryLayout, data types, and ABI

Native code views data according to the platform ABI rules: C type sizes, alignment, padding, byte order, and parameter passing conventions. Never assume Java `long` always corresponds to C `long` or that every struct can be described by simply concatenating fields contiguously.

MemoryLayout describes data layouts:

- ValueLayout: scalar types such as byte, short, int, long, float, double, address.
- SequenceLayout: sequence of elements of the same type, typically used for arrays.
- GroupLayout: groups fields sequentially with structLayout(), or describes fields sharing the same byte region with unionLayout(); pay attention to padding/alignment.
- paddingLayout: spacing required to match native layout.

Example describing a simple struct:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout pointLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);
~~~

The struct above has two int fields. For real C structs, verify sizes and alignments per compiler/ABI. Use Linker.nativeLinker().canonicalLayouts() to reference canonical C layouts provided by the linker rather than assuming every C type has the same size across all platforms.

Types such as size_t, long, wchar_t, pointers, and structs can differ across LP64, LLP64, and other ABIs. For instance, C `long` is 64-bit on many 64-bit Unix systems but typically 32-bit on 64-bit Windows. Java `long` is always 64-bit; therefore, do not map mechanically.

## 8. Reading/writing fields by layout

Once you have a layout, you can obtain field offsets and access the segment. The example below illustrates a struct containing two integers:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemoryLayout pointLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);

long xOffset = pointLayout.byteOffset(
        MemoryLayout.PathElement.groupElement("x"));
long yOffset = pointLayout.byteOffset(
        MemoryLayout.PathElement.groupElement("y"));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(pointLayout);
    point.set(ValueLayout.JAVA_INT, xOffset, 10);
    point.set(ValueLayout.JAVA_INT, yOffset, 20);
}
~~~

This snippet illustrates accessing fields by offsets computed from the layout. If a C struct has padding, add padding layouts or use appropriate canonical layouts. Do not substitute JAVA_INT for C `int` everywhere when exact ABI modeling is needed; verify the linker's canonical layouts and library documentation.

## 9. Calling native functions with Linker

Linker.nativeLinker() provides the linker matching the process's native ABI. SymbolLookup locates symbols in loaded libraries; FunctionDescriptor describes return and parameter types; downcallHandle creates a MethodHandle to invoke the function from Java. For C signatures, prefer obtaining layouts from linker.canonicalLayouts() to match the platform ABI.

For example, suppose a C library has the function:

~~~c
int add(int left, int right);
~~~

Java code using the final API:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

static int callAdd() throws Throwable {
    Linker linker = Linker.nativeLinker();
    try (Arena arena = Arena.ofConfined()) {
        SymbolLookup library = SymbolLookup.libraryLookup(
                Path.of("/opt/app/lib/libsample.so"), arena);
        MemorySegment addSymbol = library.find("add")
                .orElseThrow(() -> new IllegalStateException("add not found"));

        var cInt = linker.canonicalLayouts().get("int");
        FunctionDescriptor descriptor = FunctionDescriptor.of(cInt, cInt, cInt);
        MethodHandle add = linker.downcallHandle(addSymbol, descriptor);
        return (int) add.invokeExact(10, 20);
    }
}
~~~

The path in the example is an absolute path to a Linux library; Windows and macOS follow different naming conventions. The library must be built for the exact operating system, CPU architecture, and process ABI. The descriptor signature must match the C function exactly; mismatched return or parameter types can produce wrong results or crash the JVM.

invokeExact is a statically typed call. The variable receiving the result and parameter types must match the handle's method type. Because native calls can throw Throwable, the enclosing method must declare or handle it appropriately.

Do not pass arbitrary pointers, structs, or strings just because they can be represented as MemorySegments. You must understand the parameter passing conventions and ownership required by the native library.

## 10. Library and symbol lookup

Common lookup sources:

- SymbolLookup.libraryLookup(path, arena): loads/looks up symbols from a specific library; lookup lifetime is bound to the arena.
- SymbolLookup.loaderLookup(): looks up symbols from libraries already loaded via the class loader or corresponding mechanism.
- SymbolLookup.systemLookup(): looks up symbols from system libraries provided by the JVM for lookup.

Use library paths controlled by the application or deployment environment. Never accept arbitrary paths from external requests to load native libraries; doing so could execute arbitrary code with the process's privileges.

A symbol may not exist or its name may be altered due to name mangling, visibility, or build settings. For C++, expose a stable C ABI—typically via extern "C" on the library side—or use a small C wrapper layer to avoid depending on a specific C++ ABI.

## 11. Native access and JVM permissions

Certain FFM operations can access native memory or execute native code and are considered restricted operations. Depending on the JDK, the JVM may emit warnings or require explicitly granting native access.

For code on the classpath, a common configuration is:

~~~bash
java --enable-native-access=ALL-UNNAMED -jar service.jar
~~~

For applications using named modules, specify the permitted module:

~~~bash
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

Grant permission only to modules that genuinely need native access. Do not enable it broadly across the entire application if the native bridge layer can be isolated. Read the warnings of your target JDK and security documentation for the running release, as native access policies can change across versions.

Native access is a security boundary, not a data safety check. Once permission is granted, code must still validate library paths, bound sizes, control pointers, and enforce lifetimes.

## 12. Upcalls: native code calling back into Java

FFM supports creating upcall stubs so native code can invoke a Java MethodHandle according to a function descriptor. This stub usually must live for as long as the native library can invoke it, so it must be bound to an arena with a sufficiently long lifetime.

Use cases:

- C libraries requiring callbacks upon completing asynchronous operations.
- Native libraries reporting progress or events.
- C APIs taking a function pointer as a callback handler.

When designing callbacks:

- Do not close the arena containing the upcall stub while native code can still call it.
- Do not hold locks for long or perform blocking work inside a callback if the native library invokes it from its own thread.
- Clearly identify which thread executes the callback and whether it is permitted to call related Java APIs.
- Catch and handle exceptions inside the callback; never allow Java exceptions to escape arbitrarily across the native boundary.
- Provide a mechanism to unregister callbacks and wait for in-flight callbacks to finish before freeing the stub.

Callback lifecycle is part of native resource management. A stub freed while native code still holds the function pointer can cause crashes or undefined behavior.

## 13. Ownership: who frees native memory?

This is the most important principle when working with pointers and native memory. Three common cases arise:

1. **Java allocates via Arena:** the arena owns the allocation and frees it when closed. Do not additionally call free() from C for the same region.
2. **Native library allocates and returns a pointer:** the library typically specifies a corresponding deallocation function. Closing an arena does not automatically free allocations created by the library.
3. **Java only borrows memory owned externally:** Java must not free the memory; you must know when the external owner may reclaim it.

Never call free() twice, never use a different allocator than the one that allocated the memory, and never retain a segment after the owner has freed the memory. The C runtime's free() is not necessarily compatible with another library's allocator or a framework's custom allocator.

If a library provides create/destroy, allocate/release, or open/close function pairs, use that exact pair. Wrap creation and destruction in a Java class implementing AutoCloseable to make ownership explicit:

~~~java
final class NativeHandle implements AutoCloseable {
    private final MemorySegment handle;
    private boolean closed;

    NativeHandle(MemorySegment handle) {
        this.handle = handle;
    }

    MemorySegment handle() {
        if (closed) {
            throw new IllegalStateException("Handle already closed");
        }
        return handle;
    }

    @Override
    public void close() {
        if (!closed) {
            destroyNativeHandle(handle);
            closed = true;
        }
    }
}
~~~

This is an illustrative structure. destroyNativeHandle must invoke the library's exact destroy function and handle errors per the real signature. If the destroy operation fails, the closed state should reflect the library's contract; do not mark it as successfully freed when the outcome is unknown. If the class is used concurrently across multiple threads, synchronize ownership and closing.

## 14. Size limits and alignment when using native memory

Native memory can OOM the process even when heap remains available. Therefore, apply limits just as with the heap:

- Limit total native bytes allocated per request or task.
- Limit the number of concurrently live segments/buffers.
- Bound payload sizes and data sizes passed to native libraries.
- Set timeouts on native calls if the library supports cancellation or timeouts.
- Never allocate based on client-supplied sizes without checking for overflow and maximums.

When computing array or struct sizes, guard against integer overflow:

~~~java
if (elementCount < 0 || elementSize <= 0) {
    throw new IllegalArgumentException("Invalid element size");
}
long bytes = Math.multiplyExact((long) elementCount, elementSize);
if (bytes > MAX_NATIVE_BYTES) {
    throw new IllegalArgumentException("Native allocation exceeds limit");
}
MemorySegment data = arena.allocate(bytes, alignment);
~~~

Math.multiplyExact throws ArithmeticException if multiplication overflows. Validate non-negative elementCount, valid elementSize, and suitable alignment before allocating.

Never allocate native memory from unbounded sizes supplied by requests, file headers, or native library outputs. An invalid length value can cause the application to allocate excessively or access outside valid data regions.

## 15. Thread-safety and sharing segments

A confined arena permits access only from the owning thread. A shared arena permits multiple threads, yet does not automatically make data safe under concurrent access.

Choose a model:

- Each request/thread has its own arena and does not share segments.
- One shared arena managed by an owning component with explicit synchronization.
- Copy small data to the heap to pass to another thread when copy cost is acceptable.

Never pass a segment from a confined arena to another worker and close the arena while the worker is still using it. With asynchronous native calls, the arena must stay alive until the callback or completion stage confirms the native operation has finished.

If a native library retains a pointer after the function returns, the segment must outlive the time the library holds the pointer. Check the library contract: does the function copy data immediately, or retain the pointer for later use? This is a critical distinction between synchronous and asynchronous APIs.

## 16. Memory mapping and file-backed segments

FFM can work with memory regions mapped from files. Memory mapping is useful when processing large files or sharing data between Java and native code without reading the whole file into the heap.

However, mapping does not mean data is free or consumes no memory. Accessed file pages can become resident in memory; containers and operating systems have their own page cache accounting. File mappings also require lifecycle management, access permissions, and error handling.

When using mapped segments:

- Close mappings/arenas according to the API and JDK in use.
- Do not delete or replace a file while a mapping is still in use unless the OS safely supports that behavior.
- Synchronize writes and flushes according to durability requirements.
- Limit file sizes and mapped regions.
- Monitor RSS, page faults, and container memory.

## 17. Comparing FFM and JNI

| Criterion | FFM API | JNI |
|---|---|---|
| Calling native code | Linker, symbol lookup, MethodHandle | Native methods and JNI function table |
| Memory access | MemorySegment and MemoryLayout | Pointers and JNI APIs |
| Lifecycle | Arena and segment scopes | Managed manually by JNI/native code |
| Bounds checking | Segments have bounds and lifetime checks in the API | Depends on native code |
| Build | No per-function JNI wrappers needed, though the native library is still required | Requires building/maintaining native bindings |
| Compatibility | Depends on JDK and ABI/library | Depends on JNI and ABI/library |
| Safety | Reduces certain bugs via abstractions, does not eliminate native bugs | Prone to pointer bugs if code is not strict |

FFM fits well when calling a C ABI, working with structured native memory, and reducing JNI glue code. JNI may still be needed for specialized APIs, legacy integrations, or when libraries depend deeply on JNI. Do not migrate merely because FFM is newer; evaluate performance, compatibility, native access permissions, and operational cost.

## 18. Workflow for implementing FFM by JDK version

A practical workflow:

1. **Lock down production JDK:** identify version/vendor and module/classpath; do not guess from a developer workstation.
2. **Choose the right API:** incubator for JDK 17–20 if forced to use it, preview for JDK 21, final API for JDK 22 onward.
3. **Read the library ABI:** identify C types, calling conventions, struct layouts, ownership, and thread-safety.
4. **Design a native bridge layer:** isolate Linker, SymbolLookup, MethodHandle, and MemoryLayout from business logic.
5. **Define ownership:** determine which Arena owns segments, who closes the arena, and whether the native library retains pointers after returning.
6. **Set limits:** byte budgets, segment counts, concurrency, timeouts, and input/output sizes.
7. **Grant native access:** only to modules that need it, and document JVM flags in deployment configs.
8. **Test per platform:** run on every supported OS/architecture/ABI, checking data types, alignment, and symbols.
9. **Test failure modes:** test missing symbols, library load failures, failed native calls, late callbacks, and closing arenas while work is running.
10. **Measure resources:** track heap, direct/native memory, RSS, allocations, native call duration, and open handle counts.
11. **Load and lifecycle test:** run concurrent requests, repeated create/destroy cycles, timeouts, and shutdowns; verify native memory does not grow unboundedly.
12. **Document JDK requirements:** build/run docs must specify modules, preview flags if any, and native access flags.

When upgrading from JDK 21 to JDK 22, do not merely remove `--enable-preview`. Re-verify preview code against the final API, update changed imports/signatures, and run tests on the exact target JDK.

## 19. Common mistakes

1. **Using packages from the wrong version:** incubator, preview, and final code are not directly compatible.
2. **Failing to close Arena:** native allocations live longer than necessary and can steadily raise RSS.
3. **Closing Arena too early:** native calls or workers still use segments past their lifetime.
4. **Using global arena for short-lived data:** memory is only reclaimed when the JVM exits.
5. **Assuming shared arena is automatically thread-safe:** lifetime may be shared, yet data still requires synchronization.
6. **Mapping Java types to C types by name:** ignores size, alignment, and ABI differences.
7. **Not verifying symbols and libraries per platform:** load failures or calling the wrong ABI can crash the JVM.
8. **Freeing with the wrong allocator:** calling free() on memory not allocated by the matching allocator.
9. **Retaining pointers after a native call ends:** failing to check whether the library copies or retains pointers asynchronously.
10. **Ignoring native access policy:** deployment emits warnings or blocks restricted operations.
11. **Allocating based on external sizes:** overflows or huge payloads exhaust native memory.
12. **Letting exceptions escape through native callbacks:** breaks the calling protocol between Java and native code.
13. **Not waiting for callbacks/workers before closing arena:** frees segments while operations are still running.
14. **Monitoring only the heap:** misses native memory, direct buffers, mappings, and RSS.

## 20. Definition of done

An FFM implementation is ready for production operation when:

- The target JDK and API status (incubator, preview, final) are accurately identified.
- Code uses the proper packages and build/run flags for that JDK version.
- ABI, C types, layouts, alignments, and calling conventions are verified.
- Every native allocation has an explicit owner and release point.
- Arenas are chosen to match the thread/lifetime model; never closed while tasks still use them.
- Native access is granted only to modules that need it.
- Symbols/libraries are loaded from trusted sources matching the platform.
- Native pointers are never double-freed or used past their lifetime.
- Allocation sizes, concurrency, and timeouts are bounded.
- Callbacks/upcalls have unregister rules, error handling, and shutdown procedures.
- Dashboards track heap, direct/native memory, RSS, handle counts, and native call durations.
- Load tests confirm native memory does not grow unboundedly and the JVM does not crash on errors or shutdown.

The Foreign Function and Memory API helps Java manage native memory and invoke native functions using abstractions with bounds, layout, and lifetime checks. When choosing the right API for the JDK, understanding the ABI, establishing ownership, and using Arena to close memory regions at the right time, applications can integrate native code with fewer lifecycle bugs while keeping off-heap consumption within the runtime budget.
