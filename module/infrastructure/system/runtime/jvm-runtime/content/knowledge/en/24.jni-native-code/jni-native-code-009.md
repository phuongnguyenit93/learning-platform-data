# Distinguishing JNI, Bridge Libraries, and Standard Native Access APIs

## Lesson Objectives

Java can call C/C++ code and system libraries to leverage existing libraries, interact with hardware, or perform tasks that Java APIs do not provide directly. There are multiple ways to connect Java to native code, differing in level of control, portability, runtime overhead, and memory management.

Three commonly discussed categories are:

- **JNI (Java Native Interface):** the standard native interface of the Java platform, allowing native code to call into the JVM and Java to call native code.
- **Bridge libraries (bridge/FFI libraries):** libraries such as JNA or JNR-FFI that map Java calls to native functions, reducing the amount of JNI code to write and compile.
- **Foreign Function & Memory API (FFM):** the standard Java SE API for calling native functions and manipulating off-heap memory using abstractions such as `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment`, and `Arena`.

No single option is best for every case. JNI fits when deep control and complex native integration are needed; bridge libraries fit when calling C libraries with minimal glue code; FFM is the modern standard choice for downcalls/upcalls and native memory on supported JDKs.

This lesson helps you pick the right mechanism and avoid common mistakes such as wrong ABIs, freeing pointers at the wrong lifetime, leaking JNI references, crashing from native memory corruption, or depending on a bridge outside Java SE.

After this lesson, you will be able to:

- Explain the roles and boundaries of JNI, bridge libraries, and FFM.
- Distinguish downcalls from upcalls.
- Understand ABIs, calling conventions, native symbols, and data layouts.
- Write a simple JNI method and understand how headers are generated.
- Describe how JNA/JNR-FFI map Java interfaces to native functions.
- Use `Linker`, `SymbolLookup`, `FunctionDescriptor`, and `Arena` to call C functions with FFM.
- Choose the appropriate API based on complexity, performance, portability, and lifecycle.
- Manage native memory, threads, callbacks, and exceptions safely.
- Diagnose native issues using JVM logs, core dumps, debuggers, and profilers.

## 1. Three Ways to Connect Java with Native Code

### 1.1. JNI: Java's Native Interface

JNI is part of the Java platform. It defines rules for native code to access the JVM, invoke Java methods, read/write fields, create objects, manage references, and exchange data.

Java declares native methods with the `native` keyword. The implementation is written in a native language, usually C or C++, and compiled into a shared library matching the OS and CPU architecture.

JNI provides deep control but entails many details to handle:

- JNI types and mappings between Java and native types.
- `JNIEnv` and `JavaVM`.
- Local, global, and weak global references.
- Pending exceptions and exception propagation.
- Thread attach/detach.
- String/array access and release modes.
- Native library loading and symbol naming.
- Memory ownership and ABI.

### 1.2. Bridge Libraries: The Bridging Layer

A bridge library is a Java library or runtime helper that maps Java calls to native functions. Instead of writing a JNI implementation per method, developers describe function signatures, structs, or interfaces; the library handles most symbol resolution, type conversion, and native ABI invocation.

Examples:

- **JNA (Java Native Access):** maps Java interfaces and type mappings to native libraries.
- **JNR-FFI:** provides interface/signature-based FFI, often used to call C libraries without writing custom JNI wrappers.
- Framework-specific native bindings for codecs, databases, networking, or cryptography.

Bridge libraries are not guaranteed Java SE APIs. They are external dependencies with their own versioning, platform support, and runtime implementations. Bridges typically rely on JNI, `libffi`, or another native runtime mechanism underneath; details depend on the library.

### 1.3. FFM: Standard Native API in Java

The Foreign Function & Memory API (FFM) is the Java SE API for calling foreign functions and manipulating foreign memory. The API was finalized in JDK 22 under JEP 454.

FFM provides explicit abstractions:

- `Linker`: builds method handles calling according to the native ABI.
- `SymbolLookup`: resolves symbols in a native library or symbol scope.
- `FunctionDescriptor`: describes parameter types and return type of a native function.
- `MemorySegment`: represents a memory region with bounds and scope.
- `Arena`: manages the lifecycle of one or more segments.
- `MemoryLayout`: describes data layout and alignment.

FFM belongs to Java SE in JDKs providing this API, yet it still requires native libraries built for the right OS/architecture and compatible ABI. A standard API does not automatically make native code portable.

## 2. Downcalls and Upcalls

Two call directions to distinguish:

- **Downcall:** Java calls a native function, e.g., calling `compress()` in a C library.
- **Upcall:** native code calls back into Java, e.g., a C library invoking a Java callback when an event completes.

~~~mermaid
flowchart LR
    J["Java application"] -->|"Downcall"| N["Native function / C library"]
    N -->|"Upcall / callback"| J
    J -->|"FFM, JNI, or bridge"| N
~~~

JNI supports both directions. JNA/JNR-FFI provide library-specific callback mechanisms. FFM provides downcall handles and upcall stubs so native code can invoke a Java method handle following the described ABI.

### 2.1. Downcall Example

A Java service calls `add(int, int)` in a C library:

~~~c
int add(int left, int right) {
    return left + right;
}
~~~

Java can call it via JNI, JNA/JNR-FFI, or FFM. The C function remains identical in meaning, while signature declaration, library loading, and data conversion differ.

### 2.2. Upcall Example

A native library accepts a callback function pointer:

~~~c
typedef void (*event_callback)(int code);

void register_callback(event_callback callback);
~~~

Java must provide a callback compatible with the native ABI. The callback may be invoked from a native thread different from the registering thread. Therefore, thread attachment, concurrency, exception handling, and callback expiration must be clearly defined.

Never keep a function pointer or callback handle alive after the Java-side arena or library scope has closed. With FFM, the upcall stub must outlive all potential native invocations of it.

## 3. High-Level Comparison

| Criterion | JNI | Bridge Library (JNA/JNR-FFI) | FFM |
|---|---|---|---|
| Java SE Standard | Yes | No; external dependency | Yes, from JDK 22 |
| Native wrapper | Hand-written C/C++ | Usually no wrapper needed for supported APIs | Usually no JNI wrapper needed |
| Function declaration | `native` method and JNI signature | Java interface/annotations/signatures | `FunctionDescriptor` and `MethodHandle` |
| Symbol resolution | Native implementation / dynamic loading | Handled by bridge per library API | `SymbolLookup` |
| Native memory | Manually managed via JNI/C allocator or another API | Library-specific mappings/wrappers and lifecycles | `MemorySegment` and `Arena` |
| Callbacks | JNI callbacks via `JNIEnv` | Bridge-specific callback mechanism | Upcall stubs |
| Low-level control | Very high | Depends on library abstractions | High, via explicit APIs |
| Initial complexity | High | Low to moderate | Moderate |
| Performance | Tunable closely to the use case | Bridge-dependent mapping/dispatch overhead | Optimizable; must benchmark |
| Portability | Must build native library per platform | Bridge may support multiple platforms depending on packaging | Portable API; native ABI/library remains platform-dependent |
| Runtime dependencies | JNI/JVM and native binaries | JVM, bridge JAR, and native runtime dependencies if any | JDK with FFM and native library |
| Best suited for | Complex native integrations, custom wrappers | Quick binding to common C libraries with less glue code | Modern standard API, FFI, and explicit memory lifecycle |

Do not choose solely from a comparison table without measuring. A bridge library may be fast enough for a simple binding; JNI may be needed for intricate callbacks or deep JVM hooks; FFM can trim glue code while still requiring ABI and memory-lifetime understanding.

## 4. ABI, Symbols, and Data Layouts

Whether using JNI, a bridge, or FFM, native calls must conform to the platform's Application Binary Interface (ABI).

The ABI specifies details such as:

- C calling conventions and argument passing.
- Return value conventions.
- Register and stack usage.
- Data type sizes, alignment, and padding.
- Exported symbol names.
- Rules governing compiler and runtime interaction.

### 4.1. Data Types Are Not Automatically Equivalent

Java `long` is a signed 64-bit integer. C `long` can be 32-bit on certain Windows ABIs and 64-bit on many 64-bit Unix ABIs. Therefore, never map C `long` to Java `long` based purely on the name.

Similarly:

- C `size_t` has an architecture-dependent size.
- C `char` has compiler/platform-dependent signedness.
- C `wchar_t` differs in size across platforms.
- C `struct` has ABI-dependent padding and alignment.
- C `enum` representation depends on compiler/options.

Use FFM canonical types or mappings prescribed by the bridge/JNI. For structs, verify `sizeof`, `alignof`, and `offsetof` on the C side and match the layout on the Java side.

### 4.2. Native Symbols

Symbols must exist and be exported by the library. Common failures:

- Wrong library name or missing from search path.
- Symbol renamed by C++ name mangling.
- Function not exported.
- Wrong library version loaded.
- Symbol present with incompatible signature/ABI.

For C++ libraries, a C-compatible wrapper using `extern "C"` is commonly needed to prevent name mangling when looking up symbols by stable C names.

### 4.3. Struct Layout

A C struct:

~~~c
struct Point {
    int x;
    int y;
};
~~~

must not be mapped by guessing offsets. Padding and alignment can vary by ABI. FFM provides `MemoryLayout` to describe structs, sequences, and padding; JNA/JNR-FFI provide their own structure mappings; JNI can read/write fields or pass buffers following an agreed layout.

If the two sides disagree on layout, bugs can manifest as wrong numbers, memory overwrites, or crashes.

## 5. Practical JNI: Declaring and Implementing Native Methods

### 5.1. Java Declaration

Example class with a native method adding two integers:

~~~java
package com.example;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    private NativeMath() {}

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println(add(20, 22));
    }
}
~~~

`System.loadLibrary("nativemath")` directs the JVM to load the library using platform naming and search paths—for instance, `nativemath.dll`, `libnativemath.so`, or `libnativemath.dylib`.

### 5.2. Generating the JNI Header

Use `javac -h` to generate a header matching the package, class, and method names:

~~~bash
javac -h native -d out src/com/example/NativeMath.java
~~~

The generated header contains the JNI prototype with the exact symbol name and parameter types. Prefer compiler-generated headers over guessing JNI function names.

### 5.3. C Implementation

Example implementation:

~~~c
#include "com_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env, jclass clazz,
                                jint left, jint right) {
    return left + right;
}
~~~

- `JNIEXPORT` and `JNICALL` provide platform-specific linkage and calling convention macros.
- `JNIEnv *env` is the current thread's JNI interface.
- `jclass clazz` is passed because the method is static.
- `jint` maps to Java `int`.

A native function must never save `JNIEnv*` for use from another thread. `JNIEnv` belongs to the current thread; if native code spawns its own thread, that thread must attach to the JVM and acquire its own `JNIEnv`.

### 5.4. Compiling and Loading the Library

Exact compiler commands depend on the OS, compiler toolchain, JDK include directories, and architecture. Include the JDK `include` directory and its platform subdirectory, then build a shared library with the proper name and ABI.

After building, place the library in the native library search path or call `System.load(absolutePath)` under controlled deployment configuration.

If the library cannot be found, `UnsatisfiedLinkError` typically occurs. If the library is found but symbols are missing or the ABI mismatches, failures occur during method resolution or invocation.

## 6. JNI References and Exceptions

JNI does not permit treating Java objects as raw C pointers. Native code accesses objects via JNI references and APIs.

### 6.1. Local References

Local references are typically valid only within the current native call and are reclaimed by the JVM when the native method returns. If a native method runs a long loop creating many local references, delete them in batches with `DeleteLocalRef` or use local frame APIs.

### 6.2. Global and Weak Global References

- `NewGlobalRef` creates a global reference keeping the object reachable until `DeleteGlobalRef` is called.
- `NewWeakGlobalRef` creates a weak global reference, which does not prevent GC from reclaiming the object.
- Cleanup and access synchronization must be managed when multiple threads share a reference.

Forgetting to delete global references can retain entire Java object graphs long-term, causing heap retention even without native memory growth.

### 6.3. Pending Exceptions

Some JNI operations can leave a Java exception pending. Native code must check `ExceptionCheck`/`ExceptionOccurred` and handle it per the JNI contract.

While an exception is pending, you must not arbitrarily keep calling other JNI functions as if no error happened. Typically, return control to Java so the exception is thrown at the caller, or handle the exception using permitted APIs.

### 6.4. String and Array Access

JNI provides APIs to access string and array contents. Some APIs return pointers that may point to copies or temporary pins; paired release calls must be invoked per contract.

Conceptual example:

~~~c
const char *chars = (*env)->GetStringUTFChars(env, text, NULL);
if (chars == NULL) {
    return; // an exception may already be pending
}

/* Use chars while valid. */

(*env)->ReleaseStringUTFChars(env, text, chars);
~~~

Never retain pointers after release. Never assume returned strings are standard UTF-8; JNI Modified UTF-8 has distinct rules.

`GetPrimitiveArrayCritical`/`ReleasePrimitiveArrayCritical` carry strict constraints. Holding a critical pointer too long or performing blocking operations or arbitrary JNI calls inside a critical region can disrupt GC and the runtime. Use them only when you understand the contract thoroughly.

## 7. Bridge Libraries: JNA and JNR-FFI

Bridge libraries reduce the JNI code you must write by mapping Java methods to native symbols.

### 7.1. JNA Interface

A simple JNA example:

~~~java
import com.sun.jna.Library;
import com.sun.jna.Native;

public interface MathLibrary extends Library {
    MathLibrary INSTANCE = Native.load("nativemath", MathLibrary.class);

    int add(int left, int right);
}
~~~

Invoking it:

~~~java
int result = MathLibrary.INSTANCE.add(20, 22);
~~~

JNA handles library loading, symbol lookup, and supported type conversions. For structs, pointers, callbacks, or custom types, declare mappings accurately per JNA documentation.

### 7.2. JNR-FFI

JNR-FFI likewise offers an interface/signature mechanism to call native functions. It can be helpful when an application wants to call C libraries without writing custom JNI glue per function.

Specific APIs, dependencies, and native library configuration vary by version. Do not mix JNA and JNR-FFI annotations or type mappings; consult the docs for the exact artifact and version.

### 7.3. When Are Bridge Libraries Appropriate?

- Calling a relatively stable C API.
- Wanting to minimize native source code and build pipelines.
- Type mappings can be expressed via the bridge's API.
- Bridge dependencies and target platform support matrix are acceptable.
- Benchmarked performance meets requirements.

### 7.4. Costs and Limitations

Bridge libraries can introduce runtime dependencies, version compatibility constraints, reflection/proxy or dynamic dispatch overhead, native runtime dependencies such as `libffi` depending on implementation, bridge-specific struct/pointer/callback mapping rules, and behavioral differences across OS/architectures.

Do not assume JNA is always slow or JNR is always faster than JNI. Costs depend on call frequency, signatures, data copying, marshalling, and bridge implementation. For small functions invoked millions of times, real benchmarking is essential.

## 8. FFM: Calling Native Functions with the Standard Java API

FFM was finalized in JDK 22. It allows describing native ABIs and creating `MethodHandle`s to call native functions without writing separate JNI wrappers.

### 8.1. Core Components

- `Linker.nativeLinker()`: obtains the linker for the process's native ABI.
- `SymbolLookup.libraryLookup(...)`: loads a library and looks up symbols.
- `FunctionDescriptor`: describes return and parameter layouts.
- `Linker.downcallHandle(...)`: builds a method handle for a Java → native call.
- `Arena`: manages the lifecycle of library lookups and memory segments.
- `MemorySegment`: represents a native or Java memory region.

### 8.2. Downcall Example with C `int`

Suppose a C library exports:

~~~c
int add(int left, int right) {
    return left + right;
}
~~~

Java example on JDK 22+:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;

public class FfmMath {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        MemoryLayout cInt = Linker.canonicalLayouts().get("int");

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup lookup =
                    SymbolLookup.libraryLookup("nativemath", arena);

            var symbol = lookup.find("add").orElseThrow();

            FunctionDescriptor descriptor =
                    FunctionDescriptor.of(cInt, cInt, cInt);

            MethodHandle add =
                    linker.downcallHandle(symbol, descriptor);

            int result = (int) add.invokeExact(20, 22);
            System.out.println(result);
        }
    }
}
~~~

Using the canonical layout for C `int` tracks the process's native ABI instead of guessing layouts. The Java carrier type for canonical C `int` is `int` on supported ABIs. The `MethodHandle` signature must match the descriptor exactly; `invokeExact` enforces type checks at runtime.

This example assumes the `nativemath` library can be loaded and exports `add`. Exact search paths and filenames depend on the OS. On JDKs/modules enforcing native-access policies, the application must be granted native access per JDK instructions, e.g., `--enable-native-access` for the appropriate module.

### 8.3. `MemorySegment` and `Arena`

FFM uses `MemorySegment` to represent bounded memory regions with lifetimes. `Arena` groups allocations under a closeable scope.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(1024);
    data.set(ValueLayout.JAVA_INT, 0, 42);

    int value = data.get(ValueLayout.JAVA_INT, 0);
}
~~~

Once the arena closes, segments belonging to it can no longer be validly accessed. This provides clearer lifecycle management than raw pointers, yet it does not prevent native code from saving a pointer and using it after the arena closes.

Choose an arena matching ownership:

- `Arena.ofConfined()`: segment access is thread-confined.
- `Arena.ofShared()`: segment can be shared across threads with proper synchronization.
- `Arena.global()`: lifetime tied to the process/runtime and never closed normally; use cautiously as memory may persist indefinitely.

### 8.4. Upcall Stubs

FFM can create function pointers so native code can call back into Java. Conceptually:

~~~java
MemorySegment callbackStub =
        linker.upcallStub(javaMethodHandle, callbackDescriptor, arena);
~~~

`callbackStub` is a native address representing the Java callback. Keep the arena alive for the entire duration the native library might invoke the callback. When the callback is no longer needed, unregister it from the native library before closing the arena.

Callbacks can run on native threads. Define thread behavior, exception boundaries, and synchronization. Never let Java exceptions escape across a native ABI like ordinary C errors.

## 9. Comparing Memory and Lifecycle Management

| Aspect | JNI | Bridge Library | FFM |
|---|---|---|---|
| Native allocation | C/C++ allocator or custom API | Bridge wrapper/API or native library | `Arena.allocate`, native API, or mapped segment |
| Deallocation | `free`/paired API managed by code | Depends on bridge and lifecycle APIs | Closing the arena or appropriate scope |
| Bounds | Checked manually by native code | Depends on mappings/wrappers | `MemorySegment` enforces bounds for Java accesses; native code can still violate |
| Pointer lifetime | Designed and controlled manually | Depends on bridge contract | Scope/lifetime expressed explicitly via segment/arena |
| Double-free/use-after-free | Possible if mismanaged | Still possible through pointers/native APIs | Scopes reduce Java-side bugs, though native code using expired pointers is still vulnerable |
| Leak detection | Native profilers, allocator stats, partial NMT | Similar tools, bridge-dependent | NMT/JFR/OS and segment lifecycles |

No Java API automatically fixes memory-ownership bugs inside C libraries. If native code retains a pointer after the owner releases it, use-after-free, corruption, or crashes can still occur.

## 10. Threading and Callback Safety

Native integrations frequently fail when callbacks or pointers are accessed from other threads.

### 10.1. JNI Thread Attachment

A native-created thread that wants to call JNI must attach to the JVM using `AttachCurrentThread` or an appropriate API. When the thread exits, detach per the JNI contract if the thread was attached by native code.

`JNIEnv*` is thread-specific. Never store a global `JNIEnv*` to share across threads. You may retain `JavaVM*` so each thread can obtain its own `JNIEnv*` when needed.

### 10.2. Callback Concurrency

If a native library invokes callbacks concurrently from multiple threads:

- Java callbacks can execute in parallel.
- Shared state must be thread-safe.
- Do not hold Java locks while native code invokes callbacks if lock inversion is possible.
- Do not assume callbacks run on the thread that registered them.
- Unregister callbacks before freeing handles or arenas.

### 10.3. Reentrancy and Deadlock

Native code can invoke a Java callback while Java is waiting for a native call to finish. If the callback calls back into the same native library or acquires a lock held by the outer call, deadlocks or reentrancy bugs can result.

Keep callbacks bounded in work, avoid holding locks across Java/native boundaries, and define an explicit shutdown sequence.

## 11. Error Handling and Failure Modes

### 11.1. Library Load Errors

`UnsatisfiedLinkError` can occur when:

- The library is not found.
- Architecture does not match.
- A native dependency is missing.
- A symbol does not exist.
- A native method lacks an implementation.
- The library is already loaded in another class loader or conflicts in name/path.

Inspect binary files, dependency chains, search paths, exported symbols, and full JDK/OS architectures.

### 11.2. ABI or Type Mapping Errors

Wrong calling conventions, sizes, alignments, or struct layouts can cause parameters to be misread, return values to be wrong, or memory to be overwritten. These are dangerous bugs because they may not raise any clean Java exception.

Verify C prototypes, compiler flags, ABI documentation, and Java-side layouts. With FFM, descriptors must match the exact function signature; with bridges, use version-appropriate mappings.

### 11.3. Native Crashes

Segmentation faults, access violations, heap corruption, or stack corruption can bring down the entire JVM process. Java exception handlers cannot safely recover from arbitrary memory corruption.

Collect `hs_err` logs, core dumps, or Windows crash dumps; symbolicate native stacks using matching symbols/debug info to pinpoint the faulty library and frame.

### 11.4. Native Resource Leaks

Signs:

- Heap used is stable while RSS grows.
- Direct buffer or native pool metrics rise.
- NMT rises in categories tracked by HotSpot.
- Native allocator stats show growing allocated bytes.
- Thread counts/TLS or native handles grow over time.

Do not conclude a leak from RSS alone; allocators may keep arenas for reuse. Compare live allocations, retained allocations, and process memory across multiple cycles.

## 12. Performance and Benchmarking

Never declare JNI, JNA, JNR, or FFM fastest without considering the workload.

Contributing factors:

- Frequency of crossing the Java/native boundary.
- Number and types of arguments.
- Marshalling/copy overhead.
- String/array conversions.
- Struct layouts and pointer indirection.
- Callback/upcall frequency.
- Native function duration.
- Allocations and cleanup.
- Warmup/JIT compilation.
- Whether library loading or symbol lookup sits on the hot path.

### 12.1. Batch Data Instead of Tiny Native Calls

If Java calls a native function per small item, boundary-crossing overhead can dominate runtime. You can improve this by batching many items into a buffer/segment and invoking native code once.

For example, rather than calling `transformOne(value)` a million times, pass a segment containing a batch and invoke `transformBatch(pointer, count)`.

### 12.2. Benchmark Properly

Benchmarks should:

1. Use the exact same native algorithm and identical data.
2. Separate library load time from call time.
3. Warm up both the Java path and the native library.
4. Measure throughput and latency distributions.
5. Measure bytes allocated and copied.
6. Measure CPU and RSS.
7. Run on each target OS and architecture.
8. Repeat under production-like concurrency.
9. Record JDK vendor/version and bridge library versions.

JMH can help benchmark Java-side call overhead, but must be designed carefully to avoid dead-code elimination, constant folding, and inadvertently timing setup work.

## 13. Which Mechanism Should You Choose?

### Choose JNI When

- Low-level JVM APIs or complex native integrations are required.
- Existing native code is present and strict lifecycle/ABI control is needed.
- Specialized callbacks or handling are awkward via bridges.
- A team maintains C/C++ builds and cross-platform testing.
- Performance or control requirements are proven by measurements.

### Choose a Bridge Library When

- You only need to call a relatively stable set of C functions.
- You want to avoid writing and building JNI wrappers per API.
- The bridge's type/struct/callback mappings cover your requirements.
- The bridge's dependency and platform support matrix are acceptable.
- Benchmarked performance meets targets.

### Choose FFM When

- Targeting JDK 22+ where FFM is finalized.
- You want a standard Java SE API for downcalls/upcalls and foreign memory.
- You want explicit lifetimes/bounds via `MemorySegment`/`Arena`.
- You want to trim JNI glue code and avoid bridge dependencies for suitable bindings.
- Your team understands ABIs, native layouts, threads, and native-access policies.

### Keep Logic in Java When

- Java APIs already provide equivalent functionality.
- Native integration is intended purely for optimization without supporting benchmarks.
- Multi-platform build/support costs outweigh benefits.
- The native library lacks reliable maintenance or security support.

## 14. Workflow for Safe Native Integration

1. **Identify the need:** which native APIs are genuinely required and why do Java APIs not suffice?
2. **Choose the mechanism:** JNI, bridge, or FFM based on control, portability, dependencies, and JDK baseline.
3. **Define the ABI:** OS, architecture, calling conventions, type sizes, alignment, and symbols.
4. **Define ownership:** who allocates, who frees, and lifetimes of pointers/segments/callbacks.
5. **Design thread behavior:** which threads call native, where callbacks execute, and attach/detach rules.
6. **Define the error contract:** native error codes, Java exceptions, pending exceptions, and failure propagation.
7. **Build the pipeline:** compile/package per platform, verify dependencies and symbols.
8. **Write boundary tests:** null, empty, size 0, large sizes, overflow, invalid handles, concurrent close, and callback shutdown.
9. **Benchmark:** call overhead, batch sizes, throughput, p99, CPU, and memory.
10. **Observe in production:** GC/JFR, NMT, RSS, native profilers, crash logs, and library metrics.
11. **Plan upgrades:** check JDKs, ABIs, bridge libraries, and native binaries during version upgrades.

## 15. Java/Native Code Review Checklist

- Do Java and native signatures match completely?
- Do C data types match canonical ABI layouts?
- Have struct sizes, alignments, and field offsets been verified?
- Are native symbols exported and looked up accurately?
- Do library binaries match the target OS and architecture?
- Do pointers/segments have explicit owners and lifetimes?
- Are there cleanup paths on exceptions and early returns?
- Are there any double-free, use-after-free, or stale-handle risks?
- Are JNI local/global references managed properly?
- Do native-created threads attach/detach properly?
- Can callbacks execute concurrently or reentrantly?
- Is native access enabled/authorized appropriately under JDK module policy?
- Do tests cover invalid inputs and concurrent shutdown?
- Are native symbols/debug info available for crash diagnostics?
- Do benchmarks measure latency, throughput, CPU, and memory?

## 16. Hands-On Exercises

### Exercise 1: Same C Function via JNI and FFM

Using the C function `int add(int, int)`:

1. Write a Java native declaration and run `javac -h` to generate the JNI header.
2. Write the C implementation and build a shared library on one platform.
3. Run the Java program and verify the result.
4. Use FFM on JDK 22+ to look up the same symbol and create a downcall handle.
5. Compare glue code volume, library loading, signatures, and lifecycles.
6. Note differences when running on another OS/architecture.

### Exercise 2: Calling Through a Bridge Library

1. Add JNA or JNR-FFI dependencies to a test project.
2. Declare an interface mapping to the same `add` function.
3. Call the function with the same inputs as JNI/FFM.
4. Inspect dependencies and the native library search path.
5. Measure execution time after warmup.
6. Compare complexity and portability.

### Exercise 3: Structs and Layouts

Create a C struct with an integer and another field having a different alignment. Use `sizeof`, `alignof`, and `offsetof` in C to record the actual layout. Describe the same layout with FFM `MemoryLayout` or a bridge structure mapping. Test round-tripping data to catch wrong offsets or padding.

### Exercise 4: Native Memory Lifetimes

1. Allocate a native memory region.
2. Write and read data.
3. Identify the owner and cleanup path.
4. Try closing the arena or releasing the native pointer.
5. Verify no access occurs after close.
6. Observe RSS/NMT/direct buffer metrics over time.
7. Add tests for double close, concurrent close, and exception paths.

### Exercise 5: Callbacks and Shutdown

1. Register a Java callback with a native library.
2. Have native code invoke the callback from a worker thread.
3. Log thread names and concurrency.
4. Unregister the callback before freeing the stub/arena.
5. Test shutting down while callbacks are running.
6. Confirm no callback executes against an expired function pointer.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| JNI is the only way to call native code | Bridge libraries and FFM also exist |
| JNA/JNR are Java SE standards | They are external dependencies whose APIs and support depend on those libraries |
| FFM eliminates all native risks | ABI bugs, pointer lifetimes, data races, and native crashes can still happen |
| Java `long` is always equivalent to C `long` | C `long` size depends on the ABI |
| Loading a library successfully means signatures are right | Symbols may exist while ABI/type layouts are still mismatched |
| GC frees all native pointers | Native resources require separate owners and cleanup |
| JNI local references live forever | Local references are scoped; global references must be deleted |
| `JNIEnv` can be shared across threads | `JNIEnv` is bound to the current thread |
| Callbacks always run on the registering thread | Native libraries can invoke them from other threads |
| Bridges are always slower than JNI | Performance depends on mapping, call patterns, and implementation |
| FFM automatically makes code portable | Native libraries and ABIs remain OS/architecture-dependent |
| Heap dumps show all native payloads | Heap dumps primarily reflect the Java heap and wrappers/references |

## Key Takeaways

JNI is the standard native interface, yet requires manual management of references, exceptions, threads, and memory. Bridge libraries like JNA/JNR-FFI cut down glue code by mapping Java signatures to native functions, in exchange for depending on external libraries and their mapping rules. FFM is the standard Java SE API since JDK 22, providing `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment`, and `Arena` for downcalls, upcalls, and foreign memory. Regardless of mechanism, native calls must adhere to exact ABIs, symbols, and layouts; pointers/callbacks require clear lifetimes; threads and exceptions need explicit contracts. Choose based on JDK baseline, platform matrix, required control, lifecycles, and real benchmarks rather than assuming one mechanism is universally fastest or safest.
