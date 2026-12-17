# Foreign Function and Memory API by JDK Support Status

The Foreign Function and Memory API (FFM) is the modern Java API for calling native functions and accessing off-heap memory outside the Java heap. It provides an explicit memory model with clear lifetimes, bounds checking, and layout descriptions. It aims to replace many use cases that previously required JNI or internal APIs like `Unsafe`, while enabling Java to interact with C libraries and native systems in a more controllable way.

FFM went through several incubator and preview rounds before being finalized in JDK 22. Consequently, when reading older examples or upgrading applications, you must distinguish code written for JDK 17–21 from the stable API introduced in JDK 22. Preview iterations changed type names, lifetime management, and linker creation significantly; preview code generally will not compile unchanged on JDK 22.

This lesson explains FFM support history across JDKs, core components such as `MemorySegment`, `Arena`, `MemoryLayout`, and `Linker`, calling native functions, creating callbacks from Java, safety boundaries and native-access policies, and a workflow for choosing FFM versus JNI in a JVM application.

## 1. What Problem Does FFM Solve?

Java often needs to interact with code outside the JVM in scenarios such as:

- Calling C/C++ libraries to use existing algorithms, codecs, or drivers.
- Interacting with the operating system or native libraries.
- Passing large buffers between Java and native I/O.
- Reading/writing data structures matching the platform ABI.
- Allowing native libraries to call back into Java.
- Managing native memory regions whose lifetimes differ from Java objects.

Before FFM, JNI was the standard mechanism for Java to call native code. JNI is powerful and stable, yet often requires writing C/C++ glue code, declaring native methods, generating headers or registering methods, managing JNI references, and converting data across both sides.

FFM provides Java abstractions to describe native calls and memory directly:

- **`MemorySegment`** represents a memory region with defined bounds and lifetime.
- **`Arena`** manages the lifecycle of allocated native memory regions.
- **`MemoryLayout`** describes size, alignment, and data structures.
- **`Linker`** connects Java to native functions following the platform ABI.
- **`SymbolLookup`** resolves symbol addresses in a library or available symbol scope.
- **`FunctionDescriptor`** describes parameter types and return types of native functions.

FFM reduces glue code, yet it does not make native code safe Java code. A C function with a bad pointer or out-of-bounds write can still corrupt the JVM process.

## 2. FFM Support Status by JDK

FFM evolved across multiple releases. Key OpenJDK milestones:

| JDK | Status | JEP | Notes |
|---|---|---|---|
| JDK 17 | First Incubator | JEP 412 | Experimental API in incubator module |
| JDK 18 | Second Incubator | JEP 419 | API continued to evolve |
| JDK 19 | First Preview | JEP 424 | Transitioned to preview API |
| JDK 20 | Second Preview | JEP 434 | Further design refinements |
| JDK 21 | Third Preview | JEP 442 | Several types and usages still unstable |
| JDK 22 | Final / Standardized | JEP 454 | Stable API in `java.lang.foreign` |
| JDK 23 and later | Standard API | — | Uses finalized Java SE API; still check per-release changes and native-access policies |

### 2.1. JDK 17–18: Incubator API

During the incubator phase, the API lived in an incubator module and had to be explicitly enabled at compile and runtime. Historical flags looked like:

~~~shell
javac --add-modules jdk.incubator.foreign ...
java --add-modules jdk.incubator.foreign ...
~~~

Package, class, and method names in the incubator API do not match the final API directly. Do not take a JDK 17/18 example and merely tweak a couple of imports to run on JDK 22; migrate according to each JEP's documented changes.

### 2.2. JDK 19–21: Preview API

Preview releases required enabling preview features at compile and runtime. General example:

~~~shell
javac --enable-preview --release 21 ...
java --enable-preview ...
~~~

Each preview could change how segments, arenas, linkers, descriptors, or symbol lookups were constructed. Applications using preview APIs are also tied to that specific JDK release for compiling and running. Preview APIs should not be treated as a stable contract for multi-version shared libraries.

### 2.3. JDK 22: Standardized API

JEP 454 finalized the FFM API in JDK 22. Main packages:

- **`java.lang.foreign`**: `Arena`, `MemorySegment`, `MemoryLayout`, `Linker`, `SymbolLookup`, `FunctionDescriptor`, and related types.
- **`java.lang.invoke`**: `MethodHandle` used to invoke downcalls and construct upcall targets.

With JDK 22, **`--enable-preview`** is not required for the standard FFM API. New code should target the final API rather than old incubator/preview imports or classes.

### 2.4. JDK 23 and Later: Standard API and Native-Access Policy

From JDK 22 onward, FFM is a standard API, yet calling native code remains subject to the JVM's native-access policy. JDK 24 introduced a warning phase for restricted native-access operations not explicitly permitted. Exact configuration should be verified against the target JDK vendor and version.

For classpath applications, the common option to permit native access is:

~~~shell
java --enable-native-access=ALL-UNNAMED -jar service.jar
~~~

For modular applications, specify the module name requiring access:

~~~shell
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

This flag does not turn native code into a safe sandbox. It declares which modules are permitted to invoke native-access-restricted APIs. Future JDKs may evolve default policies along the warning-to-restriction roadmap; check target JDK release notes before upgrading.

## 3. `MemorySegment`: Representing Scoped Memory

`MemorySegment` is the central abstraction for accessing memory. A segment has an address range, byte size, and lifetime. It can represent:

- Native memory allocated from an `Arena`.
- Another portion of native memory permitted by the API.
- A Java array or heap region.
- A `ByteBuffer`.
- A mapped file region.

Not every segment can be passed directly as a native pointer. Native functions require valid native addresses; a segment backed by the Java heap does not automatically become a native pointer.

### 3.1. Bounds Checking

Every read/write through a `MemorySegment` is bounds-checked. Example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16);

    segment.set(ValueLayout.JAVA_INT, 0, 42);
    int value = segment.get(ValueLayout.JAVA_INT, 0);

    System.out.println(value);
}
~~~

This snippet allocates 16 bytes, writes an `int` at offset 0, and reads it back. Reading/writing past the segment's size or accessing after the arena is closed is detected by the API and throws an exception instead of letting Java code dereference an invalid address.

Bounds checking prevents many Java-side memory errors. It cannot protect against operations a native function performs internally after receiving a pointer.

### 3.2. Slices and Offsets

You can create sub-segments to constrain a portion of memory:

~~~java
MemorySegment header = segment.asSlice(0, 8);
MemorySegment payload = segment.asSlice(8, 8);
~~~

A slice shares the underlying storage and lifetime; it does not allocate new native memory. The slice's smaller size enforces narrower bounds, useful when passing a sub-region to other code.

Do not assume a slice is an independent copy. Since both segments point to the same storage, writes through one segment are visible through the other.

### 3.3. Heap Segments and Native Segments

Example:

~~~java
MemorySegment heapSegment = MemorySegment.ofArray(new byte[128]);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeSegment = arena.allocate(128);
}
~~~

A heap segment is backed by a Java array; a native segment is allocated off-heap. Both support the `MemorySegment` read/write APIs, yet they do not share identical capabilities with the native linker.

To pass data from a Java array to a C function, you can copy it into a native segment managed by an `Arena`, call the native function, and copy results back. Copying takes time, yet gives explicit lifetime control and avoids exposing heap object addresses to native code.

## 4. `Arena`: Managing Native Memory Lifetimes

`Arena` is the allocator and lifetime scope for `MemorySegment`. When an arena closes, native segments owned by it become invalid and the memory can be released.

The most common pattern is `try-with-resources`:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(4096);
    // Use buffer within this scope.
}
// Arena is closed; buffer can no longer be validly accessed.
~~~

This yields a more deterministic lifecycle than waiting for GC to discover an object is unreachable and run a `Cleaner`.

### 4.1. Types of Arenas

| API | Characteristics | Use Cases |
|---|---|---|
| **`Arena.ofConfined()`** | Only the creating thread can access segments; explicitly closed | Handling native memory within a single thread or lexical scope |
| **`Arena.ofShared()`** | Multiple threads can access segments; explicitly closed | Sharing memory across threads with appropriate synchronization |
| **`Arena.ofAuto()`** | Lifetime tied to automatic management; cannot be explicitly closed | Cases needing automatic lifetime where non-deterministic cleanup is acceptable |
| **`Arena.global()`** | Lifetime spans essentially the entire process; never closed | Native data genuinely meant to persist globally |

Prefer confined or shared arenas with explicit closing when resource bounds matter. Auto and global arenas can retain native memory longer than desired if lifecycles are not carefully designed.

### 4.2. Confined Arenas

A confined arena is bound to the thread that created it. Accessing its segments from another thread is invalid. This catches accidental cross-thread sharing bugs and simplifies ownership.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Only the thread owning this arena accesses this segment.
}
~~~

If data must move to another thread, copy the data, use a shared arena, or transfer ownership under an explicit protocol. Never share a confined segment assuming the API synchronizes it.

### 4.3. Shared Arenas

A shared arena allows multiple threads to access segments, but does not automatically make the data thread-safe. If two threads write to the same region or one reads while another writes, the application still needs locks, `VarHandle`, or a native synchronization protocol.

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(1024);
    // Can pass shared segment to other threads.
    // Synchronize shared reads/writes explicitly.
}
~~~

"Shared" refers to cross-thread accessibility and lifetime, not mutual exclusion.

### 4.4. Do Not Close an Arena While Native Code Still Holds a Pointer

If a native function saves a pointer for use after returning, the arena must remain open for as long as native code might dereference that pointer. Closing the arena early leaves native code holding an expired address that can access invalid memory.

Establish clearly:
- Who owns the memory?
- Does native code retain the pointer after returning?
- Can callbacks fire after the Java method ends?
- What event guarantees native code has stopped using the pointer?
- When is it safe to close the arena?

## 5. `MemoryLayout` Describes Data Structures

The native ABI dictates data type sizes and alignment. A Java `int` is not universally equivalent to every C integer type; `long`, `size_t`, pointers, and `wchar_t` can vary across OSes and ABIs.

`MemoryLayout` describes the data inside a segment:

- **`ValueLayout`:** primitive values such as `int`, `long`, `float`, `double`, or address.
- **`SequenceLayout`:** a sequence of elements sharing the same layout.
- **`GroupLayout`:** a composite layout of multiple members, typically corresponding to a struct or union.
- **`PaddingLayout`:** padding bytes required to satisfy alignment or ABI layout.

### 5.1. Struct Layouts

Example of a simple C struct:

~~~c
#include <stdint.h>

struct Point {
    int32_t x;
    int32_t y;
};
~~~

Corresponding Java description:

~~~java
import java.lang.foreign.GroupLayout;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

GroupLayout POINT_LAYOUT = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
);
~~~

With two consecutive 32-bit integers, this illustrative layout is 8 bytes. For more complex structs, padding, alignment, nested structs, and arrays must match the native library's compiler/ABI exactly.

Never assume every C struct can be modeled simply by concatenating fields without padding. C compilers may insert padding between fields or at the end of a struct.

### 5.2. Reading/Writing Structs by Offset

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(POINT_LAYOUT);

    point.set(ValueLayout.JAVA_INT, 0, 10);
    point.set(ValueLayout.JAVA_INT, 4, 20);

    int x = point.get(ValueLayout.JAVA_INT, 0);
    int y = point.get(ValueLayout.JAVA_INT, 4);
}
~~~

This example uses numeric offsets for readability. In production code, prefer layout paths or `VarHandle`s derived from the layout rather than scattering magic offset numbers. When modeling real ABI structs, verify `sizeof`, `alignof`, and `offsetof` on the C side.

### 5.3. C Canonical Layouts

`Linker` provides canonical layouts for C types matching the platform ABI. You can retrieve them via:

~~~java
var linker = java.lang.foreign.Linker.nativeLinker();
var cLayouts = linker.canonicalLayouts();

var cInt = cLayouts.get("int");
var cLong = cLayouts.get("long");
var sizeT = cLayouts.get("size_t");
var cPointer = java.lang.foreign.ValueLayout.ADDRESS;
~~~

Key names are defined by the JDK API. Using canonical layouts prevents the wrong assumption that C `long` is always 64-bit or `size_t` always matches Java `long` across all platforms.

Specifically, 64-bit Windows uses LLP64, where C `long` is typically 32-bit while pointers and `size_t` are 64-bit. Many 64-bit Unix systems use LP64, where C `long` and pointers are typically 64-bit. Never hard-code layouts if a library must run cross-platform.

## 6. `Linker`, `SymbolLookup`, and `FunctionDescriptor`

`Linker` bridges Java and the native ABI. Core pieces:

1. `Linker.nativeLinker()` obtains the linker for the system's native ABI.
2. `SymbolLookup` finds symbols in a library or runtime-provided symbol scope.
3. `FunctionDescriptor` describes a native function's return type and parameter types.
4. `Linker.downcallHandle()` builds a `MethodHandle` to call a native function from Java.
5. `Linker.upcallStub()` builds a function pointer so native code can call back into Java.

### 6.1. Finding Symbols in a Library

You can load a library by path:

~~~java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup(
        Path.of("libmathops.so"), arena);

    MemorySegment symbol = lookup.find("add_ints").orElseThrow();
}
~~~

Filenames vary by platform, e.g., `.so` on Linux, `.dylib` on macOS, or `.dll` on Windows. The path must point to a library compatible with the process's architecture and ABI.

`SymbolLookup.libraryLookup` ties lookup lifetime to the arena in this example. Closing the arena ends the lifetime of the lookup/library handle per the API contract. Do not close the arena while downcalls or callbacks can still use the symbol.

### 6.2. `FunctionDescriptor`

Suppose a native library exports:

~~~c
#include <stdint.h>

int32_t add_ints(int32_t left, int32_t right) {
    return left + right;
}
~~~

Corresponding `FunctionDescriptor`:

~~~java
FunctionDescriptor descriptor = FunctionDescriptor.of(
    ValueLayout.JAVA_INT,
    ValueLayout.JAVA_INT,
    ValueLayout.JAVA_INT
);
~~~

The first argument to `FunctionDescriptor.of` is the return layout. Subsequent arguments are parameter layouts. If the native function returns `void`, use `FunctionDescriptor.ofVoid(...)`.

The descriptor must match the actual native signature. Wrong types, parameter ordering, calling conventions, or layouts can lead to incorrect results, crashes, or memory corruption.

## 7. Downcalls: Java Calling Native Functions

A **downcall** is a call from Java to a native function. Complete example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class NativeAdd {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup library = SymbolLookup.libraryLookup(
                Path.of("libmathops.so"), arena);

            MemorySegment address =
                library.find("add_ints").orElseThrow();

            FunctionDescriptor descriptor = FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT
            );

            MethodHandle addInts =
                linker.downcallHandle(address, descriptor);

            int result = (int) addInts.invokeExact(20, 22);
            System.out.println(result);
        }
    }
}
~~~

The program acquires the linker, opens the library, locates symbol `add_ints`, describes the ABI with `FunctionDescriptor`, and builds a `MethodHandle`. `invokeExact` calls the native function with the described signature.

### 7.1. Compiling the C Library

On Linux, for example, create a shared library:

~~~shell
cc -fPIC -shared -o libmathops.so mathops.c
~~~

On macOS, use the appropriate dynamic library flag such as `-dynamiclib`; on Windows, use a C/C++ compiler with proper symbol export configuration. Symbol names and calling conventions must match the Java descriptor.

### 7.2. Configuring Native Access

When running on the classpath on a JDK enforcing native-access warnings, configure:

~~~shell
java --enable-native-access=ALL-UNNAMED NativeAdd
~~~

When running modularly, grant access to the specific module calling native APIs rather than granting permission to all unnamed modules. Grant access only to components that need it.

### 7.3. C Descriptors Must Match the ABI

Do not substitute Java `long` for C `long` out of habit. C `long` size depends on the ABI. Similarly, `size_t`, `intptr_t`, pointers, and struct alignments require canonical layouts or layouts verified against the library's headers and compiler.

For native APIs involving variadic arguments, structs passed by value, unions, or special calling conventions, consult the `Linker` and ABI documentation. Do not infer descriptors from Java method names or guesses.

## 8. Upcalls: Native Code Calling Back into Java

An **upcall** is a callback from native code into Java. FFM can generate a function pointer targeting a Java `MethodHandle` via `Linker.upcallStub`.

Callback example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

static int doubleValue(int value) {
    return value * 2;
}

MethodHandle target = MethodHandles.lookup().findStatic(
    NativeCallbacks.class,
    "doubleValue",
    MethodType.methodType(int.class, int.class)
);

try (Arena arena = Arena.ofShared()) {
    MemorySegment callbackPointer = Linker.nativeLinker().upcallStub(
        target,
        FunctionDescriptor.of(
            ValueLayout.JAVA_INT,
            ValueLayout.JAVA_INT
        ),
        arena
    );

    // Pass callbackPointer to the native function per the declared ABI.
}
~~~

Native code can invoke this function pointer under the corresponding C signature. The snippet above illustrates creating the stub; real usage requires a native function that accepts the function pointer and invokes it.

### 8.1. Lifetime of Upcall Stubs

An upcall stub's lifetime is bound to its `Arena`. If native code saves the callback pointer and calls it after the arena closes, the pointer is no longer valid. The arena must remain open until native code is guaranteed never to invoke the callback again.

For asynchronous callbacks, provide an unregister or shutdown protocol confirming the native side has stopped invoking the callback before closing the arena.

### 8.2. Exceptions Must Not Arbitrarily Cross the Native Boundary

Do not let Java exceptions escape out of a callback across the native ABI as though C understood Java exceptions. Callbacks should catch and handle exceptions inside Java, recording error state or returning an error code under the native contract.

Similarly, native functions should establish explicit error conventions: return codes, `errno`, output parameters, or callbacks. FFM does not automatically translate arbitrary C/C++ errors into domain-specific Java exceptions.

## 9. How Do FFM and JNI Differ?

| Criterion | FFM | JNI |
|---|---|---|
| Purpose | Call native functions and access native memory via Java APIs | General-purpose bridge between the Java VM and native code |
| Glue code | Functions and layouts can be described directly in Java | Typically requires C/C++ JNI implementation |
| Memory model | `MemorySegment`, `Arena`, `MemoryLayout` | JNI pointers, primitive arrays, object references, and native allocations |
| Lifetime | Explicit `Arena`/`MemorySegment` scopes | Manual management of JNI references and native resources via APIs |
| Callbacks | Upcall stubs from `MethodHandle` | Native methods or callbacks via JNI references |
| Backward compatibility | Standard API from JDK 22; earlier previews changed | JNI has existed long-term with broad compatibility |
| Bounds checking | Segment bounds/lifetime checks in Java API | Many pointer/native operations must be checked manually by developers |
| Native access policy | Subject to JDK native-access restrictions | Also subject to native-access policy in newer JDKs |
| Best suited for | Calling C ABIs, memory segments, libraries with clean native interfaces | Existing JNI libraries, deep VM integration, or APIs needing JNI semantics |

### 9.1. When to Choose FFM

FFM fits well when:

- You need to call C ABI functions without writing JNI glue code.
- You want to describe structs and memory regions via layouts.
- You want `Arena`-scoped native memory management.
- You want callbacks from Java via upcall stubs.
- The project can require JDK 22 or newer.
- The native library exposes a stable ABI readily expressed with `FunctionDescriptor`.

### 9.2. When to Keep JNI

JNI remains appropriate when:

- The application has large, tested, production-stable JNI codebases.
- The library requires deep interaction with Java objects, arrays, exceptions, or VM callbacks via JNI.
- Dependencies cannot be replaced immediately.
- Older JDKs prior to JDK 22 (before FFM finalized) must be supported.
- The native interface does not map cleanly to a C ABI or requires complex native glue logic.

There is no need to rewrite all JNI code just because FFM is finalized. You can migrate individual native boundaries incrementally, measure costs, and retain JNI where migration offers no clear gain.

## 10. Error Handling and Memory Safety

FFM improves Java-side validation, yet the native boundary remains high-risk.

### 10.1. Wrong `FunctionDescriptor`

If Java declares a parameter as `int` when the native function expects a pointer, the ABI may pass corrupted values. A wrong return layout can cause Java to read the wrong register or stack slot. Results can include crashes, wrong values, or memory corruption.

Verify against:
- Actual C/C++ headers.
- Compiler flags and calling conventions.
- Sizes, signedness, and alignment.
- Return types and argument ordering.
- OS/architecture ABI.

### 10.2. Use-After-Free

If a segment's lifetime expires or its arena closes, Java-side access through the segment is caught. However, if native code retains a raw pointer and uses it after the arena closes, the bug occurs on the native side and can crash the process.

Design clear ownership and never close an arena before native consumers finish.

### 10.3. Buffer Overflows in Native Code

`MemorySegment` bounds checks apply to accesses through the Java API. A C function receiving a pointer can still write past the segment's end if the C function itself is buggy or receives an incorrect length/descriptor.

Before calling a native function, verify:
- Does the buffer contain enough bytes for the operation?
- Is the length passed to C in bytes or elements as expected?
- Does native code write an extra terminator or padding?
- Does the function retain the pointer after returning?
- Are null pointers and error returns checked?

### 10.4. Native Functions Can Still Crash the JVM

FFM does not isolate native functions in a separate process. Segmentation faults, illegal instructions, stack corruption, or bad address writes can terminate the entire JVM. If a native library is untrusted or unstable, consider isolating it in a separate process via IPC.

## 11. Threading and Sharing Native Memory

An `Arena` defines thread access rights and memory lifetime, not content synchronization.

### 11.1. Confined Memory

Use confined arenas for memory manipulated by a single thread. This is straightforward to reason about and suits synchronous downcalls:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocate(1024);
    callNativeSynchronously(input);
}
~~~

Close the arena only after the native function returns and retains no pointer.

### 11.2. Shared Memory

Use a shared arena when multiple threads must access the same segment:

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(4096);
    // Pass segment to authorized threads.
}
~~~

Locks, atomic protocols, or native synchronization are needed to prevent data races. A shared arena only permits multi-threaded access; it does not prevent conflicting writes.

### 11.3. Native Side and the Java Memory Model

The Java Memory Model governs Java memory accesses. When native code reads/writes the same memory region, an explicit cross-boundary synchronization contract is required. Never assume calling a native function automatically establishes every happens-before relationship the application needs.

Specify clearly who writes first, who reads next, how data is published, how completion is signaled, and how concurrent access during deallocation is prevented.

## 12. Native Access Restrictions and Module Permissions

Starting in JDK 24, the native-access policy entered a warning phase preparing to restrict calling native code from modules not explicitly granted access. This affects both FFM and JNI.

Common configurations:

~~~shell
# All code on classpath (unnamed modules)
java --enable-native-access=ALL-UNNAMED -jar app.jar

# Only the specified named module
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

Grant permission specifically to the module containing the native bridge rather than granting permission application-wide whenever possible. With the module path, verify actual module names. On the classpath, code runs in the unnamed module, so `ALL-UNNAMED` is typically used.

Warning and restriction policies may evolve in subsequent JDKs. Check startup warnings and release notes. Do not silence warnings blindly; identify which module invokes native access and grant permission intentionally.

## 13. Diagnostics for FFM and Native Memory

### 13.1. Capturing Runtime Context

Start with:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Record:
- JDK vendor/version/build.
- Native-access flags.
- OS and architecture.
- Paths, versions, and architectures of native libraries.
- Heap, direct memory, and NMT flags.

### 13.2. Native Memory Tracking

NMT helps observe certain native memory categories managed by HotSpot:

~~~shell
java -XX:NativeMemoryTracking=summary --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

Then:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT is not a complete inventory of every allocation from JNI, native libraries, or third-party allocators. Never conclude native memory is not growing simply because NMT lacks a matching category.

### 13.3. `BufferPoolMXBean` Does Not Measure All FFM Allocations

`BufferPoolMXBean` is useful for tracking NIO direct and mapped buffers. Native memory allocated via `Arena`/`MemorySegment` is not automatically accounted for in the direct-buffer pool. Combine NMT, process RSS, OS mappings, and native library metrics.

### 13.4. JFR and Crash Diagnostics

JFR can help correlate native method samples, thread activity, allocations, and GC on a timeline. When the JVM crashes inside native code, inspect the fatal error log (usually an `hs_err_pid` file), native stacks, library lists, and core dumps per OS configuration.

Not every native allocation or memory corruption emits a direct JFR event. JFR is part of diagnostics, not a substitute for debuggers, sanitizers, or crash dumps.

## 14. Workflow for Integrating FFM into an Application

1. **Establish JDK baseline:** prefer JDK 22+ to use the final API; if on JDK 17–21, document the incubator/preview release and plan for migration.
2. **Define the native boundary:** list functions, structs, callbacks, and memory regions to exchange.
3. **Inspect headers/ABI:** verify C types, calling conventions, alignment, ownership, and error contracts.
4. **Choose lifetimes:** confined vs. shared arenas; identify who closes arenas and when the native side stops using pointers.
5. **Describe layouts:** use canonical C layouts where appropriate; verify struct size/alignment/offsets with the native compiler.
6. **Create symbol lookups and descriptors:** verify symbol names, function signatures, and return semantics.
7. **Grant native access:** enable only for required modules under JDK policy.
8. **Test boundaries:** null, length 0, large sizes, alignment, error returns, timeouts, and concurrent access.
9. **Verify lifecycles:** no use-after-free, no leaked arenas, callback stubs outlive native usage, and native resources are released.
10. **Measure performance:** compare FFM against existing JNI on the same workload; measure call overhead, copies, allocations, and CPU.
11. **Roll out in stages:** canary deployments, crash monitoring, native memory metrics, and a rollback plan.
12. **Upgrade cleanly:** remove preview flags/imports, verify native-access warnings, and build for each target JDK.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| FFM was final in JDK 17 | JDK 17/18 were incubator; JDK 19–21 were preview; JDK 22 finalized it |
| JDK 21 preview code runs unchanged on JDK 22 | The API changed; code must migrate to the final `java.lang.foreign` API |
| FFM replaces JNI in every case | FFM fits many C ABI boundaries; JNI remains needed for legacy and deep integrations |
| Every `MemorySegment` is a native pointer | Segments can be backed by Java heaps or `ByteBuffer`s; not every segment can pass to the native linker |
| Bounds checking protects native code too | Java-side segment access checks do not stop a C function from writing past a pointer |
| `Arena.ofShared` automatically synchronizes data | Shared only enables multi-thread access; synchronization is still required |
| Closing an arena only frees a Java object | Closing an arena ends native segment lifetimes and releases native storage per contract |
| Native code can keep a pointer after its arena closes | That is use-after-free; the arena must stay alive until the native side stops using the pointer |
| C `long` is always Java `long` | C `long` size depends on the ABI; use canonical layouts |
| `MaxDirectMemorySize` caps FFM native allocations | FFM `Arena` allocations are not part of the NIO direct-buffer cap merely because both are off-heap |
| FFM makes native code completely safe | Native functions can still crash or corrupt the entire JVM |
| No native-access flags are needed after JDK 22 | The final API is still governed by JDK native-access policy; JDK 24 introduces warnings |
| JFR/NMT capture every native allocation | Tools have specific measurement scopes; combine with OS and library metrics |

## 16. Key Takeaways

- FFM is Java's API for calling native functions and accessing native memory using layout- and lifetime-aware abstractions.
- JDK 17–18: incubator; JDK 19–21: preview; JDK 22: final under JEP 454.
- JDK 22+ uses `java.lang.foreign`; do not retain old incubator/preview APIs.
- `MemorySegment` represents memory with size and lifetime; Java-side accesses perform bounds/lifetime checks.
- `Arena` manages allocation and release of native memory; prefer confined/shared arenas with explicit close.
- Shared arenas do not provide mutual exclusion automatically; native and Java sides need a synchronization protocol.
- `MemoryLayout` describes primitives, sequences, structs, padding, and alignment.
- Use canonical C layouts to handle LP64/LLP64, `size_t`, `long`, and pointer differences.
- `Linker`, `SymbolLookup`, and `FunctionDescriptor` create downcalls; `upcallStub` creates callbacks from native into Java.
- Native code can still crash or corrupt the process if pointers, descriptors, or lifetimes are wrong.
- JDK 24 brings native-access warnings onto the restriction roadmap; grant explicit permission to modules needing native access.
- FFM native allocations are distinct from NIO direct-buffer memory; `MaxDirectMemorySize` is not a total native cap.
- Use JNI when compatibility or deep integration demands it; choose FFM when C ABIs and lifetimes can be modeled cleanly.
- During integration, verify ABIs, lifetimes, error contracts, native-access flags, and measure on the target JDK/OS.

When adopting FFM, determine the target JDK and the native library's ABI upfront. Starting with JDK 22, `MemorySegment`, `Arena`, `MemoryLayout`, and `Linker` provide the standard API for managing native memory and invoking C functions. Integration success depends on accurate descriptors, unshortened lifetimes, module-scoped native access, and measurements in the real deployment environment.

## Reference Version Documents

- JEP 412 — Foreign Function & Memory API (Incubator): https://openjdk.org/jeps/412
- JEP 419 — Foreign Function & Memory API (Second Incubator): https://openjdk.org/jeps/419
- JEP 424 — Foreign Function & Memory API (Preview): https://openjdk.org/jeps/424
- JEP 434 — Foreign Function & Memory API (Second Preview): https://openjdk.org/jeps/434
- JEP 442 — Foreign Function & Memory API (Third Preview): https://openjdk.org/jeps/442
- JEP 454 — Foreign Function & Memory API: https://openjdk.org/jeps/454
- JEP 472 — Prepare to Restrict the Use of JNI: https://openjdk.org/jeps/472
- Java 22 Foreign Function & Memory API package: https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/package-summary.html
