# What Is JNI and the Boundary Between Java Code and Machine Code Outside the JVM

Java is designed to run bytecode in the JVM, where the runtime manages classes, objects, threads, and heap memory. However, an application sometimes needs to call an existing C/C++ library, access operating system APIs, use a driver, or integrate a native component optimized for hardware. Java Native Interface (JNI) is the standard interface that allows Java code and native code to interact with each other within the same process.

JNI creates a technical boundary between two execution environments. The Java side uses the JVM's data types, object references, exceptions, and garbage collector. The native side uses the data types, pointers, memory allocation, and lifecycle rules of C/C++ and the operating system. When crossing this boundary, developers must properly manage references, buffers, threads, and exceptions. A native bug such as a buffer overwrite or using a freed pointer can corrupt the entire JVM process.

This lesson belongs to the JNI and native code chapter of the `RUNTIME_JVM_RUNTIME` module. The content introduces the role of JNI, the path from a Java call to native machine code, how to declare and link native methods, JNI data types, the responsibilities of `JNIEnv`/`JavaVM`, object and thread lifecycles, as well as the costs and risks of crossing the runtime boundary.

## Objectives

After this lesson, you will be able to:

- Explain what JNI is and why the JVM needs an interface to call native code.
- Distinguish Java bytecode, JIT machine code, and the machine code of a native library.
- Describe the call flow from Java to native and from native back into Java.
- Declare native methods and load libraries using `System.loadLibrary`.
- Understand the role of `JNIEnv`, `JavaVM`, and JNI data types.
- Explain local/global references, pending exceptions, and thread attachment.
- Identify memory responsibilities that are no longer automatically managed by the garbage collector.
- Know how to generate JNI headers and compile a native library at a basic level.
- Evaluate when JNI is appropriate and when other APIs should be considered.

## 1. What Is JNI?

JNI is a programming interface specification that allows Java code running in the JVM to call functions written in native languages such as C or C++, while also allowing native code to interact back with the JVM. JNI defines how data types are represented, how object references are passed, how Java methods are invoked, how fields are accessed, how exceptions are handled, and how native threads are attached to the JVM.

JNI is not another JVM and is not a child process. In typical integration, the native library is loaded into the same process as the JVM. Java code and native code share the process address space, but follow two different resource management models.

### 1.1. Why Is JNI Needed?

Common reasons include:

- Reusing a battle-tested C/C++ library or one already used across multiple systems.
- Calling operating system APIs or drivers that lack a suitable Java API.
- Integrating devices, codecs, graphics libraries, audio processing, or signal processing.
- Connecting with legacy software that exposes a native interface.
- Using a specialized library with native algorithms or hardware support.
- Executing a native computation path after benchmarking and proving a benefit.

You should not use JNI merely because you assume C/C++ is always faster than Java. The JVM has a JIT compiler, runtime optimizations, and a garbage collector. A JNI call incurs boundary-crossing overhead, may require converting or copying data, and can reduce the JIT's optimization scope. Only move work to native code when there is an integration requirement or measured data proving a benefit.

### 1.2. JNI Is Not a Sandbox

A native library runs in the same process as the JVM and typically has access to the process's memory according to the process's privileges. Writing to an invalid address can corrupt the native heap, JVM data, or runtime structures. Native code can also invoke system calls, open files, create sockets, or consume OS resources.

Therefore:

- JNI does not isolate native faults from the JVM.
- The JVM cannot automatically reclaim arbitrary memory allocated by C/C++.
- Java exceptions cannot catch every native crash.
- Native code can corrupt data without the JVM knowing.
- Native libraries must be governed as components that hold process-level privileges and risks.

If you need crash isolation or to restrict the privileges of an untrusted library, consider running it in a separate process/service and communicating over IPC or a network protocol.

## 2. The Boundary Between Java, the JVM, and Native Machine Code

In the JVM, Java source code is typically compiled into bytecode inside class files. The JVM verifies and executes bytecode using an interpreter or JIT-compiled machine code. JNI allows the JVM to transfer control to a native function in a loaded library.

~~~text
Java source
    |
    v
javac
    |
    v
Java bytecode (.class)
    |
    v
JVM execution
    |
    +---- interpreter / JIT-compiled code
    |
    +---- Java method calls native method
                 |
                 v
             JNI bridge
                 |
                 v
          Native shared library
             C / C++ machine code
                 |
                 v
       OS API, CPU, files, sockets, devices
~~~

Both JIT-compiled code and a native library are machine code running on the CPU, but their origins and runtime contracts differ:

| Aspect | Java/JIT code | JNI native code |
|---|---|---|
| Input | Java bytecode | Native binary compiled for OS/CPU/ABI |
| Execution | Managed by the JVM | Executed by the CPU within the process |
| Data types | Java types and object references | C/C++ types along with JNI types |
| Object memory | Heap managed by JVM/GC | Can use JNI references or native allocations |
| Exceptions | Java exceptions | Native errors/exceptions and pending Java exceptions |
| Memory safety | Checked at the Java/JVM level | Native pointers can access invalid memory regions |
| Portability | Bytecode generally runs on compatible JVMs | Binaries depend on OS, architecture, and ABI |

### 2.1. The JVM Still Manages the Process

When a native method is called, the JVM does not disappear. The JVM still owns threads, the heap, class metadata, GC, and runtime structures. The thread executing the native method is still a thread of the JVM process; when the native method returns, control can continue in the Java caller.

Native code must not arbitrarily modify internal JVM structures or write directly to object layouts. Use the specified JNI API to access objects, fields, methods, and exceptions.

### 2.2. JNI Is an ABI/API Boundary

JNI defines function signatures, data types, and calling conventions at the Java/native boundary. A native library must also match:

- Target operating system.
- CPU architecture, such as x86-64 or ARM64.
- Platform ABI and calling convention.
- JDK/JVM implementation and supported JNI version.
- Other native dependencies of the library.

A library file compiled for Linux cannot be loaded directly as a DLL on Windows. A binary with the wrong architecture or ABI can cause library loading to fail before any native method is called.

## 3. Two-Way Communication

JNI supports both directions.

### 3.1. Java Calling Native

This is the common flow:

1. Java declares a method with the `native` keyword.
2. The JVM loads the native library.
3. The JVM links the native method to a function in the library.
4. Java code calls the method just like a regular method.
5. The JVM transfers control to the native function and passes `JNIEnv` along with arguments.
6. The native function performs its work and returns a result or sets a pending exception.
7. The JVM resumes execution of the Java caller.

### 3.2. Native Calling Back into Java

Native code can use JNI to:

- Find classes.
- Obtain method IDs or field IDs.
- Invoke instance/static methods.
- Read or write fields.
- Create objects and arrays.
- Create and throw Java exceptions.

For example, a native library can receive a callback object from Java, store a global reference with a managed lifetime, and then invoke a callback method when work completes. This approach requires handling thread attachment and reference lifetimes accurately.

### 3.3. Native Creating a JVM: The Invocation API

JNI also defines the Invocation API so a native application can initialize or attach to a JVM and then call Java code. This is the reverse integration direction: the C/C++ program acts as the host and embeds the JVM inside the process.

Conceptually, the operations include:

- Creating a JVM with configuration and classpath/options.
- Obtaining a `JavaVM` handle.
- Attaching a native thread if that thread needs to call Java.
- Invoking Java methods via JNI.
- Detaching threads and destroying the JVM when the host lifecycle ends.

Not every application needs the Invocation API. Most typical Java applications simply load a native library and call native methods.

## 4. Declaring Native Methods in Java

A native method is declared with the `native` keyword and has no Java method body:

~~~java
package com.example.nativecode;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);

    public static native long checksum(byte[] data);
}
~~~

In this example:

- `add` is an instance native method, so the native function receives an object reference representing `this`.
- `checksum` is a static native method, so the native function receives a `jclass` representing the class.
- `System.loadLibrary` asks the JVM to load the library by logical name, omitting platform-specific prefixes and suffixes.

Common platform library filename examples:

| Operating System | Example Filename | Name Passed to `loadLibrary` |
|---|---|---|
| Linux | `libnativemath.so` | `nativemath` |
| macOS | `libnativemath.dylib` | `nativemath` |
| Windows | `nativemath.dll` | `nativemath` |

Actual filenames and locations also depend on the toolchain, packaging configuration, and library search path.

### 4.1. `System.loadLibrary` and `System.load`

`System.loadLibrary` takes a logical library name, without an absolute path and typically without a file extension. The JVM searches for the library using runtime and platform search mechanisms, which may involve `java.library.path` or the OS loader mechanism.

`System.load` takes an absolute path to the library file:

~~~java
System.load("/opt/myapp/native/libnativemath.so");
~~~

Do not pass an arbitrary relative path to `System.load`. If an application needs exact control over which artifact is loaded, use a verified path and ensure appropriate access permissions.

### 4.2. Loading a Library Once and Class Loader Lifecycle

A native library is associated with the class loader that loaded it according to JVM rules. A native library generally cannot be arbitrarily loaded again concurrently by another class loader; duplicate loading can lead to an `UnsatisfiedLinkError`.

In applications using plugins or multiple class loaders, design clear ownership for the native library. Avoid letting multiple independent modules attempt to load the same native file without a unified lifecycle.

## 5. Generating JNI Headers and Linking Native Functions

The JDK provides `javac` to compile Java code and generate C/C++ headers for native methods.

### 5.1. Generating Headers with `javac -h`

With an example structure:

~~~text
src/
  com/example/nativecode/NativeMath.java
native/
out/
~~~

You can run:

~~~bash
javac -h native -d out src/com/example/nativecode/NativeMath.java
~~~

The `-h` option generates the JNI header in the `native` directory. The header describes the function names, parameters, and return types so C/C++ code implements the exact signature.

You should use headers generated from the actual classes rather than guessing function names manually, especially when methods are overloaded or have complex package/class names.

### 5.2. C Implementation

A simple implementation:

~~~c
#include "com_example_nativecode_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_nativecode_NativeMath_add(
        JNIEnv *env,
        jobject self,
        jint left,
        jint right) {
    return left + right;
}
~~~

Components:

- `JNIEXPORT`: macro to export the symbol according to JNI/platform conventions.
- `JNICALL`: platform-specific calling convention.
- `jint`: JNI integer type corresponding to Java `int`.
- `JNIEnv*`: JNI function table bound to the current thread.
- `jobject`: reference to the `this` instance.

For a static native method, the second parameter is typically `jclass` instead of `jobject`.

### 5.3. Overloading and Native Symbol Names

When methods are overloaded, the default symbol name must encode the parameter signatures to disambiguate them. Mangling rules can be complex with packages, classes, arrays, and object types. Use the header generated by `javac -h` to avoid name mismatches.

An alternative is explicit registration using `RegisterNatives` in `JNI_OnLoad`. This maps method names and JNI descriptors directly to function pointers, avoiding reliance on default mangled symbol names.

### 5.4. Compiling the Library

Example on Linux with GCC:

~~~bash
gcc -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -shared \
  -o libnativemath.so \
  native/nativemath.c
~~~

Include paths depend on `JAVA_HOME` and the platform. On macOS, the platform header directory is typically `darwin`; on Windows, it is `win32` and the toolchain may be MSVC. Compiler flags and symbol export mechanisms must match the toolchain.

After compiling, run the application with the library in the search path:

~~~bash
java -Djava.library.path=./native -cp out \
  com.example.nativecode.Main
~~~

This example is only a minimal flow. Real-world projects typically need a build system such as CMake, Make, Maven/Gradle integration, or a dedicated native pipeline to manage multiple architectures and dependencies.

## 6. Data Types at the JNI Boundary

JNI does not directly use arbitrary C/C++ types. It defines its own data types to establish a stable contract between Java and native code.

| Java Type | Commonly Used JNI Type |
|---|---|
| `boolean` | `jboolean` |
| `byte` | `jbyte` |
| `char` | `jchar` |
| `short` | `jshort` |
| `int` | `jint` |
| `long` | `jlong` |
| `float` | `jfloat` |
| `double` | `jdouble` |
| `Object` | `jobject` |
| `Class` | `jclass` |
| `String` | `jstring` |
| `Array` | `jarray` and specialized array types |
| `Throwable` | `jobject`/`jthrowable` |

Do not arbitrarily replace `jint` with a C type whose size is not guaranteed to match. Use the JNI types declared in `jni.h`.

### 6.1. Primitives and References

Primitive values are typically passed by value. Objects, strings, and arrays are passed via JNI references. A reference is not a C/C++ address that can be directly dereferenced.

To access an object, native code must call the appropriate JNI functions, such as `GetObjectClass`, `GetFieldID`, `GetIntField`, or `CallObjectMethod`.

### 6.2. Strings and Modified UTF-8

JNI provides functions such as `GetStringChars` and `GetStringUTFChars` to access the contents of a `jstring`. `GetStringUTFChars` returns Modified UTF-8 according to the JNI specification, which is not always identical to standard UTF-8 in all Unicode cases.

If you receive a pointer from `GetStringUTFChars`, you must call `ReleaseStringUTFChars` with the matching object and pointer when finished. Do not retain the pointer after releasing it.

### 6.3. Arrays and Copy Behavior

Functions such as `GetIntArrayElements` may return a direct pointer or a copy depending on the JVM. Native code must not assume it is always a direct pointer into the heap.

When finished, you must call `ReleaseIntArrayElements` with the appropriate mode:

- `0`: copy data back if needed and release/cancel the access region according to the contract.
- `JNI_ABORT`: do not copy changes back to the Java array.
- `JNI_COMMIT`: commit changes while keeping the access region active for continued use until an appropriate final release.

Exact rules must follow the JNI specification and the API being called. Do not retain pointers after release.

### 6.4. Direct ByteBuffer

A Direct `ByteBuffer` can provide a native memory region suitable for exchanging data with a native library. JNI can use `GetDirectBufferAddress` and `GetDirectBufferCapacity` to obtain the address and capacity when the buffer supports direct access.

Native code must ensure:

- The buffer remains alive for the entire duration the pointer is used.
- The offset and length stay within capacity.
- No access occurs after the buffer's lifecycle ends.
- Access is synchronized if both Java and native code read/write concurrently.

A direct buffer can reduce some copies in I/O paths, but it does not automatically make every JNI call faster and still consumes native memory.

## 7. `JNIEnv` and `JavaVM`

The two most important types in JNI are `JNIEnv` and `JavaVM`.

### 7.1. `JNIEnv`

`JNIEnv` is the interface of JNI functions that native code uses to interact with the JVM. It is bound to the current thread. Do not store a `JNIEnv*` and use it from another thread.

A native method called by the JVM receives `JNIEnv*` as its first parameter. If native code creates its own thread and that thread needs to call JNI, it must attach the thread to the JVM to obtain a valid `JNIEnv` for that thread.

### 7.2. `JavaVM`

`JavaVM` is a handle representing the JVM instance. Native code can retain `JavaVM*` to attach/detach threads and perform JVM-level operations.

Unlike `JNIEnv`, a `JavaVM` handle can be shared across threads under the JNI contract. Each thread must obtain its own `JNIEnv` using `GetEnv` or `AttachCurrentThread`.

### 7.3. Pattern for Obtaining `JNIEnv` on a Native Thread

Conceptual example:

~~~c
JNIEnv *env = NULL;
jint result = (*javaVm)->GetEnv(
        javaVm,
        (void **)&env,
        JNI_VERSION_1_8);

if (result == JNI_EDETACHED) {
    result = (*javaVm)->AttachCurrentThread(
            javaVm,
            (void **)&env,
            NULL);
    /* Record that the thread was attached by this code. */
}

if (result == JNI_OK) {
    /* Use env on this exact current thread. */
}
~~~

This is an illustrative example of the workflow, not a complete production-ready function. Exact signatures and parameter types should be checked against the JNI headers of the JDK/toolchain in use.

When a native-created thread finishes, if that code attached the thread, it must detach before the thread exits. Do not arbitrarily detach a Java thread managed by the JVM.

## 8. References and Object Lifecycle

Java objects are managed by the garbage collector, but native code must not hold a raw pointer to a Java object. JNI provides reference handles with different types and lifecycles.

### 8.1. Local References

Local references typically exist for the scope of the current native method invocation. When the native method returns, the JVM can free the local references created during that invocation.

Local references are suitable for short-lived operations within a single JNI call. In a long native loop that creates many objects, you must free local references or use a local frame to avoid accumulating too many references.

### 8.2. Global References

Global references persist across multiple native calls and can be retained for later use. They keep the object reachable to the GC until native code calls `DeleteGlobalRef`.

If you forget to delete a global reference, the Java object may never be reclaimed, causing retention or a memory leak.

### 8.3. Weak Global References

A weak global reference does not keep an object alive the way a regular global reference does. The object can still be reclaimed by GC; native code must check whether the reference still points to a valid object using `IsSameObject` or create an appropriate local reference before using it.

### 8.4. Local Frames

JNI provides `PushLocalFrame` and `PopLocalFrame` to manage a group of local references within an operation block. This is useful when native code iterates over many objects:

~~~c
if ((*env)->PushLocalFrame(env, 32) < 0) {
    return; /* An exception may be pending. */
}

/* Create and use local references within the frame. */

(*env)->PopLocalFrame(env, NULL);
~~~

If you need to retain an object after popping the frame, you can pass the reference to keep into `PopLocalFrame` per the API. Always check for pending exceptions if `PushLocalFrame` fails.

### 8.5. Do Not Dereference `jobject` Like a C Pointer

`jobject` and JNI reference types are handles managed by the JVM. Do not cast them to internal structs or access fields using guessed offsets. Use the JNI API to access fields/methods or transfer data into native buffers with clear ownership.

## 9. Exceptions Across the JNI Boundary

Java exceptions and C/C++ errors do not automatically convert into one another. JNI defines pending exceptions so native code can report a Java exception to the caller.

### 9.1. Setting a Java Exception from Native Code

Example:

~~~c
if (length < 0) {
    jclass exClass = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (exClass != NULL) {
        (*env)->ThrowNew(
                env, exClass, "length must be non-negative");
    }
    return;
}
~~~

After `Throw` or `ThrowNew` succeeds, the exception is in a pending state. Native code typically needs to stop the current execution flow and return so the JVM throws the exception on the Java side.

### 9.2. Checking for Pending Exceptions

JNI functions can raise a Java exception. Native code must check:

~~~c
if ((*env)->ExceptionCheck(env)) {
    return;
}
~~~

Do not continue arbitrarily calling JNI functions while an exception is pending. Only a small set of JNI functions are permitted in this state—for example, checking or describing the exception, or clearing it when the design explicitly calls for handling it.

### 9.3. Native Errors Are Not Java Exceptions

Segmentation faults, stack corruption, aborts, or access violations do not automatically turn into catchable Java exceptions. They can crash the JVM process. Do not use Java `try/catch` as a protection mechanism for errors originating in a native library.

Native code must validate inputs, buffer sizes, null pointers, handle states, and OS API results. For recoverable errors, translate them into error codes or Java exceptions according to a defined contract.

## 10. Threads and Synchronization at the Boundary

A Java thread calling a native method is still executing within the JVM. A native library may also spawn its own threads or use a native thread pool.

### 10.1. Native-Created Threads

Threads created by native code do not automatically have a `JNIEnv`. If they need to call Java, they must attach to the JVM first. When JNI interaction is no longer needed, the thread must detach according to its lifecycle.

Common mistakes:

- Using thread A's `JNIEnv` inside thread B.
- A native thread calling JNI before attaching.
- Forgetting to detach a native-created thread.
- Holding a global reference for a callback without deleting it.
- The JVM beginning shutdown while a native thread is still calling JNI.

### 10.2. Synchronization Between Java and Native

If Java and native code access the same memory region, ownership and memory visibility must be defined. Do not assume that crossing JNI automatically resolves data races.

Options:

- Only one side owns and mutates the data at a time.
- Use Java locks or native mutexes with a clear lock ordering.
- Copy data across buffers rather than sharing mutable memory.
- Define a state-transition and lifetime protocol.

Avoid invoking a Java callback while holding a native mutex if the callback can re-enter the same library or acquire locks in the reverse order. Doing so can cause deadlock.

### 10.3. Native Threads and Shutdown

JVM shutdown does not guarantee that every native-created thread will terminate cleanly as the application expects. Library design needs mechanisms to stop, interrupt/cancel, join, and release resources. Native threads must not continue calling JNI after the JVM has been destroyed.

## 11. Memory: GC Does Not Manage Everything

This is the most critical difference when integrating JNI.

### 11.1. Java Heap and Native Memory

Java objects on the heap are managed by the JVM and can be reclaimed by GC when no longer reachable. However, memory allocated by C/C++ with `malloc`/`new` or a custom allocator must be freed according to the native contract.

Example:

~~~c
void *buffer = malloc(size);
if (buffer == NULL) {
    /* Propagate an appropriate error to Java. */
    return;
}

/* Use buffer. */

free(buffer);
~~~

If an error branch returns before `free`, native memory can leak even while the Java heap remains stable.

### 11.2. Ownership Must Be Explicit

For every native handle or buffer, document clearly:

- Who allocates it?
- Who owns it?
- Who is allowed to read/write it?
- Who frees it?
- When does the handle become invalid?
- If a Java exception or native error occurs midway, how is cleanup performed?

A good API makes ownership clear in function names and contracts, such as `create`/`close` or `acquire`/`release`.

### 11.3. Pointer Lifetime

Do not retain pointers obtained from JNI arrays/strings after releasing them. Do not retain the address of a direct buffer after the Java buffer can be reclaimed or the native backing memory expires. If a native operation runs asynchronously, retain the object/reference or use a separate native-owned buffer until the operation completes.

### 11.4. NMT and Observation Limits

HotSpot Native Memory Tracking (NMT) can categorize a portion of native memory tracked by the JVM. It does not necessarily see every `malloc`/`new` managed independently by a JNI library.

When RSS grows while the Java heap does not:

- Inspect NMT summary/diff.
- Check the direct buffer pool.
- Check thread counts and stack sizes.
- Inspect native library allocators.
- Inspect OS memory mappings and RSS/PSS.

Do not conclude there is no native leak simply because NMT does not report growth.

## 12. Cost and Performance Impact of JNI

JNI is useful, but it has costs. The cost depends on the number of boundary crossings, parameter types, copied data, APIs called, and JVM implementation.

### 12.1. Crossing Overhead

A native call may involve thread state transitions, runtime checks, reference handling, and calling conventions. A tiny call repeated millions of times can cost more than performing the computation directly in Java.

If work can be batched, consider passing a large array/buffer to a single native call instead of calling JNI per element.

### 12.2. Copying and Pinning

JNI array/string APIs may copy data or pin memory depending on the JVM. Copying increases memory bandwidth and allocation; prolonged pinning or critical access can affect GC.

Do not assume an API is always zero-copy. Measure on the exact target JDK and workload.

### 12.3. JIT Optimization Boundary

A native call is a boundary across which the JIT cannot optimize as it does for a normal Java method. The JVM does not know the full semantics inside a native library. This can restrict inlining and certain inter-procedural optimizations.

That does not mean every native call is slow; a native library can perform heavy computation very efficiently. You must measure end-to-end, including data transfer and synchronization costs.

### 12.4. Measure Instead of Guessing

Compare:

- A Java-only implementation.
- A JNI implementation with identical inputs/outputs.
- Number of native calls.
- Batch size and bytes transferred.
- CPU time, allocation rate, and GC time.
- Latency p50/p95/p99.
- Native memory and RSS.

Benchmarks must use representative data and concurrency. Microbenchmarking a tiny function may not reflect real service overhead.

## 13. Common Mistakes at the Java/Native Boundary

| Mistake | Possible Consequence | Prevention |
|---|---|---|
| Wrong JNI signature | `UnsatisfiedLinkError` or linkage error | Generate headers with `javac -h` |
| Loading wrong library/architecture | Load failure | Verify OS, architecture, ABI, and dependencies |
| Using `JNIEnv` on another thread | Invalid behavior or crash | Obtain a separate `JNIEnv` per thread |
| Forgetting `DeleteGlobalRef` | Java objects kept alive | Manage lifecycle and cleanup |
| Using pointer after `Release` | Use-after-free or data corruption | Bound pointer lifetime strictly |
| Forgetting to `free` native allocation | Native memory leak | Clear ownership and cleanup on all paths |
| Ignoring pending exception | Hard-to-diagnose JNI errors | `ExceptionCheck` and return properly |
| Invoking callback while holding mutex | Deadlock/reentrancy | Avoid callbacks inside critical sections |
| Invalid buffer length/offset | Out-of-bounds access | Validate capacity and integer overflow |
| Native thread not detached | Thread/resource leak | Attach/detach following lifecycle |

## 14. JNI and Alternative Integration Options

JNI is not the only option for calling native code from Java.

### 14.1. Java Native Access (JNA)

JNA is a third-party library providing a way to call native libraries based on Java declarations, often reducing the amount of JNI C/C++ code you have to write. It still requires a platform-appropriate native library and incurs mapping/call overhead. JNA does not eliminate native memory or ABI risks.

### 14.2. Foreign Function & Memory API

The Foreign Function & Memory API (FFM) provides a way for Java to interact with native functions and memory without writing traditional JNI wrappers in many cases. This API was standardized in Java 22. Check the JDK version, native access permissions, and API limits for the runtime in use.

FFM can be well suited for new C library integrations, especially when you want to manage native memory via Java abstractions. It does not automatically replace JNI in every application, particularly where mature JNI libraries already exist or specialized callbacks/integrations are required.

### 14.3. Running Native Code in a Separate Process

If a native library is unstable, requires crash isolation, or needs privilege restrictions, you can run it in a separate process/service and communicate over IPC, sockets, or a message protocol.

Trade-offs:

- Additional serialization and network/IPC overhead.
- Ability to restart the native worker without restarting the JVM.
- Clearer security boundaries and failure isolation.
- Need to manage timeouts, retries, protocol versions, and backpressure.

### 14.4. How to Choose

| Need | Option to Consider |
|---|---|
| Existing stable JNI library needing compatibility | Continue with JNI |
| Calling simple C APIs, wanting minimal native wrappers | JNA or FFM |
| New native integration on a supported JDK | Evaluate FFM |
| Crash isolation or untrusted native code | Separate process/service |
| Purely high performance | Measure Java/JIT first; do not default to native |

## 15. Minimal Workflow When Adding a JNI Integration

1. Identify why native code is needed and define success criteria.
2. Identify supported OS, CPU architecture, ABI, and JDK.
3. Design the Java API along with ownership of objects/buffers/handles.
4. Declare native methods and generate headers with `javac -h`.
5. Implement C/C++ functions using proper JNI types.
6. Handle references, pending exceptions, threads, and memory lifetimes.
7. Compile the library for each target platform.
8. Load the library and verify linkage.
9. Write tests for boundary inputs, error paths, concurrency, and shutdown.
10. Run with `-Xcheck:jni` in an appropriate test environment.
11. Measure end-to-end performance and memory footprint.
12. Prepare logging, fatal error files, and native diagnostic procedures.

## 16. Minimal End-to-End Example

### 16.1. Java Class

~~~java
package com.example.nativecode;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public native int add(int left, int right);
}
~~~

### 16.2. Generate Header

~~~bash
javac -h native -d out src/com/example/nativecode/NativeMath.java
~~~

The generated header will contain the function declaration with the matching name and signature.

### 16.3. C Implementation

~~~c
#include "com_example_nativecode_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_nativecode_NativeMath_add(
        JNIEnv *env,
        jobject self,
        jint left,
        jint right) {
    return left + right;
}
~~~

### 16.4. Build and Run

On Linux, for example:

~~~bash
gcc -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -shared \
  -o native/libnativemath.so \
  native/nativemath.c

java -Djava.library.path=native \
  -cp out com.example.nativecode.Main
~~~

The `Main` application can instantiate `NativeMath` and call `add`. If the JVM cannot find the library file or a symbol does not match, an `UnsatisfiedLinkError` may occur. If the library loads but the function implementation is incorrect, errors may appear when the method is called.

This example illustrates only the basic path. Production code needs to handle overflow per business requirements, perform error checking, build across platforms, manage versioning, and test concurrency.

## 17. Common Misconceptions

1. **“JNI creates a separate process.”** False. A typical JNI library runs in the same process as the JVM.
2. **“The JVM protects native code from invalid memory access.”** False. An invalid native pointer can crash or corrupt process data.
3. **“GC will free all memory created by JNI.”** False. Native allocations must be freed according to C/C++ ownership.
4. **“`jobject` is an object pointer that can be dereferenced directly.”** False. It is a reference handle; use the JNI API to access objects.
5. **“`JNIEnv` can be shared across threads.”** False. `JNIEnv` is tied to the current thread.
6. **“Native methods have no Java caller stack.”** False. The JVM can still display Java frames around the native method.
7. **“All JNI array APIs are zero-copy.”** False. The JVM may copy or pin depending on the API and implementation.
8. **“Java `try/catch` catches `SIGSEGV`.”** False. Native crashes generally do not turn into catchable Java exceptions.
9. **“Loading a library successfully means all native methods are linked correctly.”** Not necessarily. Linkage may be resolved when a method is called or via explicit registration.
10. **“C/C++ is always faster than Java.”** False. The JIT can optimize very effectively; JNI boundaries and copying can make the overall path slower.
11. **“You can keep a pointer after releasing a JNI array/string.”** False. The pointer is no longer valid under the API contract.
12. **“A native thread can call Java without attaching.”** False. A native thread must attach to obtain a valid `JNIEnv`.

## 18. Pre-Integration JNI Checklist

- Clear technical justification exists for crossing the JVM boundary.
- Target JDK, OS, CPU architecture, and ABI are defined.
- Java API clearly documents inputs, outputs, errors, and ownership.
- Native signatures match headers generated by `javac -h` or `RegisterNatives`.
- Libraries and dependencies are packaged appropriately per platform.
- `JNIEnv` is never shared across threads.
- Local/global/weak references have explicit lifecycles.
- Pending exceptions are checked and handled properly.
- Pointers, arrays, strings, and direct buffers are never used after release.
- Native allocations have cleanup on every execution path.
- Native-created threads are properly attached and detached.
- Tests cover error cases, concurrency, shutdown, and boundary inputs.
- JNI checks have been executed in an appropriate test environment.
- Latency, throughput, allocations, and native memory have been measured.
- Logging, fatal error files, and core dump procedures are ready for diagnostics when needed.

## Conclusion

JNI is the standard interface for Java and native code to communicate within the same process. Java invokes native methods via signatures linked to C/C++ functions; native code can use `JNIEnv` to manipulate JVM objects, fields, methods, and exceptions. JNI also supports attaching native threads to the JVM and allows native applications to embed the JVM via the Invocation API.

This boundary provides library reuse and OS access, but shifts additional responsibility onto the developer: managing JNI references, pointer lifetimes, native allocations, thread attachment, exceptions, and synchronization. GC does not manage all native memory, and pointer bugs can crash the entire JVM. Use JNI when there is a concrete integration need, design explicit ownership, test on target platforms, and measure end-to-end performance before deploying.
