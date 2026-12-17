# Native Method Stack and Implementation-Dependent Details

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of the native method stack in the JVM's runtime data area model.
- Distinguish the JVM stack, native method stack, and operating system thread stack.
- Describe the call flow from Java to native code via JNI and how a thread transitions between the two execution environments.
- Recognize implementation-dependent details such as how HotSpot lays out stacks, stack size, guard pages, and native memory allocation.
- Distinguish platform threads from virtual threads with respect to stacks and native method calls.
- Diagnose `StackOverflowError`, `OutOfMemoryError: unable to create native thread`, native crashes, and native memory pressure.
- Use thread dumps, `jstack`, `jcmd`, Native Memory Tracking, and crash logs to investigate native-stack issues.

## 1. Where Does the Native Method Stack Fit in the JVM Model?

A Java thread has its own execution state. In the runtime data area model of the Java Virtual Machine Specification (JVMS), each thread has a JVM stack and a PC register; implementations may additionally provide a native method stack to support executing native methods.

The JVM stack serves Java method invocations. On each method call, the JVM creates a frame holding local variables, an operand stack, and data supporting method invocation/completion. The native method stack supports executing native code—typically written in C or C++ and invoked via JNI.

The native method stack is a concept in the JVM model. The JVMS does not require every implementation to maintain a separate native stack memory region distinct from the JVM stack. One implementation might use the thread's native OS stack for both Java frames and native frames; another implementation might organize these areas differently. Therefore, we must distinguish the **specified logical model** from the **actual memory layout of a concrete JVM**.

```mermaid
flowchart TB
    subgraph JVM[A JVM process]
        H[Shared heap]
        M[Class metadata and runtime services]
        subgraph T1[Platform thread A]
            P1[PC register]
            J1[JVM stack frames]
            N1[Native method frames]
        end
        subgraph T2[Platform thread B]
            P2[PC register]
            J2[JVM stack frames]
            N2[Native method frames]
        end
    end
    J1 -->|JNI call| N1
    J2 -->|JNI call| N2
    N1 -->|JNI references| H
    N2 -->|JNI references| H
```

The diagram depicts the components conceptually. On HotSpot with platform threads, the JVM typically uses the OS thread's native stack to store both Java frames and native frames during execution; do not interpret the diagram as implying two always separately allocated physical regions.

## 2. JVM Stack, Native Method Stack, and OS Thread Stack

These three terms are related but not entirely synonymous:

| Concept | Role | Level of description |
|---|---|---|
| JVM stack | Holds frames of active Java methods | Runtime data area in JVMS, tied to each thread |
| Native method stack | Supports executing native methods | Runtime data area described by JVMS, implementation varies by JVM |
| OS thread stack | Stack allocated by the operating system for a native thread, following platform ABI and mechanisms | Operating system resource, not a mandatory JVMS logical region name |

On HotSpot, a platform thread typically corresponds to a native OS thread. The OS thread's native stack is used by the JVM to execute both Java code and native code. The Java interpreter, JIT-compiled code, runtime stubs, and JNI/native libraries can all operate on that thread's stack. Frame layout differs across interpreters, compilers, CPU architectures, and JVM versions.

This explains why a thread dump may show Java frames, `Native Method`, or native frames depending on the tool and collection method. Those lines describe execution positions; they do not prove the JVM always allocates a separate Java stack and an independent native stack for each platform thread.

### 2.1. Native methods have no Java bytecode body

A method declared with the `native` keyword has no Java body:

```java
public final class NativeDigest {
    static {
        System.loadLibrary("digest");
    }

    public native byte[] hash(byte[] input);
}
```

The compiler records the native method in the class file. When the method is called, the JVM locates the native implementation via registered bindings or JNI naming rules. The actual work executes inside the native library rather than as a sequence of Java bytecode like an ordinary method.

Native libraries can call back into Java via JNI. In that case, the same thread can cross back and forth between Java and native code multiple times in a single processing flow.

## 3. Call Flow from Java to Native Code via JNI

JNI (Java Native Interface) is the standard interface for native code to interact with the JVM. It enables Java to call native functions, while native code can read/write fields, invoke Java methods, create objects, and manage references to Java objects.

Typical call flow:

1. The Java thread is executing a Java method and has a current stack frame.
2. Bytecode invokes a native method; the JVM locates the linked or registered native implementation.
3. The JVM transitions the thread to a state appropriate for running native code and sets up the JNI context, including `JNIEnv*`.
4. The native function runs on the thread's native stack and can invoke JNI APIs to interact with Java objects.
5. When the native function returns, the JVM transitions back to Java context, resumes the caller method, and handles the return value or exception.

```mermaid
sequenceDiagram
    participant J as Java method
    participant V as JVM / JNI bridge
    participant N as Native library
    participant H as Java heap
    J->>V: Call native method
    V->>N: Transition to native code
    N->>V: Use JNIEnv and JNI API
    V->>H: Create/look up objects and references
    H-->>V: Return result
    V-->>N: JNI result
    N-->>V: Return from native function
    V-->>J: Return to Java frame
```

The JVM must track thread state across transitions between Java and native to coordinate garbage collection, safepoints, exceptions, and other runtime activities. Internal transition details vary across JVMs and versions.

### 3.1. Native method and JNI example

Java side:

```java
public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    public static native int add(int left, int right);
}
```

C side using traditional JNI naming conventions:

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_NativeMath_add(JNIEnv *env, jclass type, jint left, jint right) {
    return left + right;
}
```

The function name illustrates name-based JNI resolution. In real projects, packages, class names, overloads, and build configurations affect symbol names; `javac -h` can generate matching JNI headers. JNI also supports `RegisterNatives()` for explicit implementation registration.

### 3.2. `JNIEnv*` is bound to a thread

`JNIEnv*` is the JNI interface for the current thread. Native code must never take a `JNIEnv*` from one thread and arbitrarily use it on another thread. Each thread has its own JNI context.

Threads created by Java and invoking native methods are already JVM-managed. If a native library creates its own OS thread and wants to call JNI, that thread must attach to the JVM via APIs such as `AttachCurrentThread()` or `AttachCurrentThreadAsDaemon()` before using JNI. When the thread finishes, native code must detach according to the appropriate lifecycle.

An attached native thread can create local references and global references. Local references typically have a lifetime tied to the native call/frame; global references persist until deleted via `DeleteGlobalRef()`. Retaining global references longer than needed can prevent Java objects from being reclaimed by GC.

### 3.3. JNI references are not ordinary native pointers

JNI typically provides `jobject`, `jclass`, `jstring`, and similar handle types. Native code should treat them as JVM-managed reference handles rather than interpreting them as raw Java object addresses or saving them as plain C pointers.

To retain an object across multiple native calls, use global references properly. Do not keep pointers to array elements or string characters after releasing pointers granted by JNI. Violating lifetime rules can corrupt native memory, crash the JVM, or corrupt data.

## 4. Native Stacks and Implementation-Dependent Details

### 4.1. The JVM does not mandate a single physical stack layout

The JVMS describes the native method stack as a runtime area that can be used to support native methods. However, an implementation may:

- Omit a separate native method stack if its native method execution approach does not require that structure.
- Use the OS thread's native stack for both Java frames and native frames.
- Manage stacks by reserving address space upfront and committing pages incrementally on demand.
- Use guard pages or other protection mechanisms to detect when a stack is about to overflow its limit.
- Apply different rules across platform threads, virtual threads, and special runtime environments.

Consequently, you cannot deduce a fixed native stack size for all JVMs or all operating systems solely from the JVMS.

### 4.2. HotSpot and platform threads

On HotSpot, a platform thread typically maps to an OS native thread. The JVM requests the OS to create the thread and configures the stack according to settings, OS limits, and architecture. `-Xss` is the common option for configuring Java thread stack size in HotSpot.

That stack is used during Java execution and upon entering native code. Calling JNI from a Java method does not mean HotSpot must switch to a completely independent second stack; native frames typically sit on the same OS thread's stack per platform conventions.

Stack size, reserve/commit behavior, guard pages, and memory overhead vary by OS, architecture, JVM build, and runtime flags. Interpreting `-Xss` as a guaranteed amount of resident RAM per thread is inaccurate: part of the stack may only be reserved in virtual address space and committed on demand.

### 4.3. Java frames under interpreter and JIT execution

A Java frame can be realized differently depending on whether a method runs in the interpreter or JIT-compiled code. The interpreter uses frame structures suited for maintaining local variables and operand stacks. JIT code may place some values in registers, eliminate frames, or inline methods through optimization while still preserving observable Java semantics.

When a thread enters a native method, the JVM must provide a suitable transition path for native code to invoke JNI APIs and return to Java. Stubs, wrappers, and transition frames may appear in stack traces or internal logs. Their names and display format are implementation details.

### 4.4. Allocation and limit rules in the JVMS

The JVMS allows native method stacks to be fixed-size or dynamically expandable/contractible, depending on the implementation. If a thread requires more native stack than the maximum allowed, the JVM may throw `StackOverflowError`. If the implementation supports dynamic expansion but cannot allocate more memory when needed, the JVM may throw `OutOfMemoryError`.

These two situations reflect distinct limits: one has hit the permitted stack ceiling; the other cannot allocate the memory required to expand. Detection mechanisms and exact messages depend on the JVM, OS, and native runtime. If native code corrupts the stack or bypasses guard pages outside JVM control, the process may crash instead of throwing a Java error.

## 5. Stack Size, Guard Pages, and Stack Overflow Errors

### 5.1. `StackOverflowError`

`StackOverflowError` typically occurs when a thread needs additional stack space for Java frames or native methods beyond the limit allowed by the JVM or implementation. A common cause is overly deep recursion:

```java
static int recurse(int value) {
    return 1 + recurse(value + 1);
}
```

This method lacks a base case, so each call creates another frame. Eventually the thread can no longer extend the stack and the JVM throws `StackOverflowError` if it detects the condition.

Stack overflow can also result from deeply nested call chains, parsers handling deeply nested input, cyclic callbacks, or native code consuming excessive stack space. Recursion is not the sole cause. For dynamically expanding native stacks, an allocation failure during expansion may be surfaced as `OutOfMemoryError` per JVMS rules.

### 5.2. Guard pages

Some JVMs and operating systems place guard pages or protected regions near stack boundaries. When a thread touches the protected region, the runtime can detect stack overflow and convert it into `StackOverflowError` or perform special handling.

Guard pages are an implementation/OS mechanism, not a mandatory named runtime data area in the JVMS. Their placement, count, and behavior when hit depend on the platform.

Misbehaving native code that writes past stack bounds or corrupts guard pages can crash the process rather than raising a catchable Java exception. Do not assume every stack overflow will be converted into `StackOverflowError`.

### 5.3. Tuning `-Xss`

For example:

```bash
java -Xss1m -jar application.jar
```

This option asks HotSpot for roughly 1 MiB of stack size per platform thread, with exact application depending on platform and version. Consult the documentation for your deployed JDK.

Lowering `-Xss` can reduce reserved stack space per thread while increasing the risk of `StackOverflowError`. Raising `-Xss` can help applications requiring deep call stacks, but with many threads, total native memory and address space demand can grow substantially.

Do not change `-Xss` before confirming whether the call stack is genuinely deep. For unbounded recursion, increasing stack size only postpones the error.

## 6. Native Stacks and Native Memory Pressure

### 6.1. Stacks across many platform threads

Each platform thread requires native OS resources, including a stack and thread management structures. When an application creates too many threads, the process can run out of resources even while the Java heap has ample free space.

For example, a server spawning thousands of platform threads with large stack sizes can consume significant address space or native memory. In practice, resident RAM does not necessarily equal thread count multiplied by `-Xss`, because stacks may be reserved and committed differently. Still, thread count and stack size remain two critical factors when evaluating resource limits.

### 6.2. `OutOfMemoryError: unable to create native thread`

This message usually appears when the JVM or OS cannot create an additional native thread. Causes can include:

- Too many platform threads already exist.
- User or container process/thread limits have been reached.
- Insufficient native memory or virtual address space to allocate the stack and thread structures.
- Stack size configured too large relative to the expected thread count.
- OS, container, or runtime resource quotas restricting allocation.

This error differs from `OutOfMemoryError: Java heap space`. Raising `-Xmx` does not resolve OS inability to create more threads; in some configurations, increasing heap size leaves even less native memory available for threads and the runtime.

### 6.3. Native memory beyond stacks

The native method stack is only one slice of native memory. A JVM process can also consume native memory for:

- Metaspace and class metadata in HotSpot.
- JIT code cache.
- Native thread stacks and thread management structures.
- Direct byte buffers and off-heap regions.
- JNI libraries, C/C++ libraries, and custom allocators.
- GC structures, compilers, symbol tables, and runtime services.

Consequently, a heap dump cannot show the full memory consumption of the process. When RSS or native memory rises without corresponding heap growth, inspect NMT, thread count, direct buffers, and native libraries.

## 7. Native Methods and Garbage Collection

Native code can retain references to Java objects via JNI. A global reference created with `NewGlobalRef()` keeps the object alive until native code calls `DeleteGlobalRef()`. Forgetting to delete global references can make objects persist longer than expected and inflate heap usage.

Local references have shorter scope. In a normal native method, local references are freed when the native call finishes. For native code creating many local references inside a long loop, `DeleteLocalRef()` or `PushLocalFrame()`/`PopLocalFrame()` can manage reference counts.

When using `GetPrimitiveArrayCritical()` or `GetStringCritical()`, native code must keep the critical region short and obey JNI restrictions. Within the critical window, the JVM may be restricted from performing certain GC activities or moving objects depending on the implementation. Avoid blocking, holding locks for long periods, or doing unnecessary work while holding critical pointers.

Native memory allocated via `malloc()` or library allocators is not automatically reclaimed by GC. Native code must free it via the matching mechanism. For `DirectByteBuffer`, foreign memory, or other native APIs, manage lifecycles according to the API; do not assume the GC will immediately reclaim native allocations once a Java variable leaves scope.

## 8. Platform Threads and Virtual Threads

### 8.1. Platform threads

A platform thread is normally backed by a native OS thread. It has an OS-allocated native stack used by HotSpot for Java frames, native frames, and runtime transitions. The cost of creating and maintaining many platform threads is therefore constrained by OS limits and native memory.

### 8.2. Virtual threads

A virtual thread is a lightweight Java thread scheduled by the JVM onto a pool of platform threads called carrier threads. A virtual thread does not require a dedicated native OS thread for its entire lifecycle.

In HotSpot, a virtual thread's stack is represented as stack chunks managed on the Java heap. When mounted on a carrier, it executes on that carrier; when unmounted, its stack state is preserved in those chunks to resume later. This representation differs from platform threads that have dedicated native stacks.

Therefore:

- `-Xss` adjusts platform/native thread stacks; it does not mean every virtual thread is allocated an OS stack of that size.
- A large number of virtual threads does not imply creating the same number of native threads.
- Native methods must still execute on a carrier platform thread. During a native method call, a virtual thread generally cannot unmount from its carrier the way a suspendable Java operation can; native calls can pin a virtual thread.
- A long-blocking native library call can occupy a carrier and reduce capacity for other virtual threads. Consider native API design, timeouts, and offloading when needed.

Pinning details and observability evolve across JDK versions. For instance, JDK 24 improved pinning behavior caused by `synchronized` in virtual threads, yet native method calls remain a case requiring care. When investigating, rely on documentation and tools matching your exact running JDK.

## 9. Native Crashes vs. Java Exceptions

A Java exception is normally represented by a `Throwable` object and can be caught if a handler exists. Native crashes, however, can occur when C/C++ libraries violate memory or ABI rules, such as:

- Dereferencing a null or freed pointer.
- Writing past buffer bounds.
- Using a JNI reference past its lifetime.
- Accessing `JNIEnv*` from a thread that does not own it.
- Calling JNI APIs in an invalid state or wrong order.
- Corrupting the stack, native heap, or internal JVM structures.
- Loading a native library with an incompatible ABI or architecture.

These errors can terminate the JVM process with a fatal signal such as a segmentation fault or access violation. The JVM usually writes an error log `hs_err_pid*.log` when possible. This file can include:

- The fatal signal or OS exception.
- The offending thread and its state.
- Native and Java frames around the fault site.
- Involved native libraries and instruction addresses.
- JVM, OS, CPU, and memory map details.

A native crash can bring down the entire JVM process, unlike an uncaught Java exception which only terminates the affected thread. When an `hs_err_pid` file is present, investigate the native library and faulting frames rather than merely increasing heap size.

## 10. Observing Native Stacks with JDK Tools

### 10.1. Thread dumps

Capture a thread dump:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Thread dumps show which method a Java thread is in, its state, and partial lock information. Native methods are typically shown as frames labeled `Native Method` or frames associated with native transitions. Level of detail depends on the JVM and stack-unwinding capabilities.

### 10.2. Mixed Java/native stacks

On supported platforms and JDKs, `jstack -m` requests a mixed-mode stack trace containing both Java frames and native frames:

```bash
jstack -m <pid>
```

This is helpful when suspecting a native library is blocking, recursing, or crashing. The tool may require appropriate symbols and attach permissions; native frame output may omit function names if binaries lack symbols or have been stripped.

### 10.3. Native Memory Tracking (NMT)

HotSpot includes Native Memory Tracking to monitor a portion of JVM-managed native memory. NMT must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then inspect the summary:

```bash
jcmd <pid> VM.native_memory summary
```

You can create a baseline and diff changes:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

For greater detail, enable `-XX:NativeMemoryTracking=detail` from startup and run the corresponding NMT commands. NMT cannot be retroactively enabled for an already running process started without tracking configured.

NMT has overhead and does not track every allocation made directly by third-party native libraries. Therefore, NMT is not a complete map of every byte in the process RSS. Combine it with OS metrics and native profiling tools when needed.

## 11. Checking Operating System Thread and Stack Limits

When encountering `unable to create native thread`, inspect both the JVM and the OS simultaneously:

1. Current platform thread count and thread creation rate.
2. `-Xss` configuration and expected thread count.
3. User or container process/thread limits.
4. Native memory, virtual address space, and process RAM usage.
5. Whether thread pools are unbounded or creating a thread per request.

On Linux, inspect thread counts and related limits using system tools such as:

```bash
ps -o nlwp= -p <pid>
cat /proc/<pid>/status
cat /proc/<pid>/limits
```

`NLWP` shows the number of lightweight processes/threads in the process. `/proc/<pid>/status` includes the `Threads` field; `/proc/<pid>/limits` displays process resource limits. Inside containers, also verify cgroup PID and memory limits.

On Windows, use Task Manager, Process Explorer, or memory map inspection tools to observe thread counts, virtual address space, and commit usage. Metric names and locations differ from Linux; do not apply `/proc` commands on Windows.

## 12. Distinguishing Stack and Native Memory Errors

| Symptom | Suspected area/resource | First investigation direction |
|---|---|---|
| `StackOverflowError` during Java recursion | Thread's JVM stack | Thread dump, stack trace, recursion depth, `-Xss` |
| Process crashes inside a native function | Native stack or corrupted memory | `hs_err_pid*.log`, mixed stack, native symbols, core dump |
| `OutOfMemoryError: unable to create native thread` | Native threads/stacks and OS limits | Thread count, `-Xss`, cgroup/user limits, NMT |
| `OutOfMemoryError: Java heap space` | Java heap | Heap dump, GC log, retained objects |
| Native memory grows while heap is stable | Metaspace, code cache, stacks, direct buffers, or native libraries | NMT, OS memory map, direct buffer metrics, thread count |
| Java objects not reclaimed after JNI call | JNI global/local references or retaining structures | Inspect `NewGlobalRef`/`DeleteGlobalRef`, heap dump, and GC roots |

Do not raise `-Xmx` for every error containing the words `OutOfMemory`. Identify which resource is exhausted before changing configurations.

## 13. Diagnostic Workflow for the Native Method Stack

When suspecting a native stack or JNI bug, proceed in order:

1. **Classify the symptom:** `StackOverflowError`, thread creation error, native crash, or native memory growth?
2. **Identify involved threads:** take a thread dump and locate `Native Method`, JNI transitions, or native frames.
3. **Collect crash logs:** if the process terminated abnormally, preserve `hs_err_pid*.log`, core dumps, or OS crash dumps.
4. **Check stack settings:** record JDK, OS, architecture, `-Xss`, thread count, and container limits.
5. **Audit JNI lifecycles:** review local/global references, thread attach/detach, `JNIEnv*`, critical array/string accesses, and pointer lifetimes.
6. **Measure native memory:** use NMT if enabled, cross-referencing RSS/commit and OS metrics.
7. **Analyze native frames:** use mixed stacks, library symbols, native debuggers, or platform-appropriate profilers.
8. **Reproduce under control:** reduce workload, enable logging, and test matching native library versions.
9. **Verify after fix:** check thread count, native memory, crash rate, and stability under load.

If the native library is developed in-house, enable AddressSanitizer or appropriate memory-checking tools in native builds/tests whenever possible. These tools help catch use-after-free, buffer overflows, and pointer errors before deploying to production JVMs.

## 14. Designing Safe Native Integration

- Keep native methods short and deterministic; avoid holding native stacks across unbounded waits.
- Use bounded thread pools for platform threads; do not spawn native threads arbitrarily per request.
- Manage local/global JNI references with explicit lifetimes.
- Never share `JNIEnv*` across threads.
- Attach and detach natively created threads properly.
- Never retain pointers from `GetStringChars`, `GetByteArrayElements`, or critical APIs after release.
- Never block or invoke disallowed JNI APIs inside critical sections.
- Free native allocations and handles via their matching mechanisms.
- Test native libraries on the exact target OS, architecture, and JDK.
- Record native library paths, versions, and ABI metadata to aid diagnostics.
- When using virtual threads, avoid letting long native calls occupy carriers unnecessarily; consider offloading to a dedicated platform thread pool.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| The JVMS forces every JVM to have a separate native stack | The JVMS describes the native method stack, but implementations may merge or organize it differently |
| The JVM stack and OS thread stack are always two independent physical areas | HotSpot usually uses the native OS stack for both Java frames and native frames of platform threads |
| Every native method gets its own thread | Native methods typically execute on the thread that invoked them |
| `JNIEnv*` can be shared across threads | `JNIEnv*` is bound to the current thread |
| Native pointers keep Java objects alive | Only properly managed JNI references keep objects alive under GC rules |
| The GC automatically frees all native memory | Native allocations need matching owner/API cleanup; JNI global references must also be deleted |
| `-Xss` allocates a fixed amount of resident RAM per thread | Stacks may be reserved/committed depending on the implementation and OS |
| `-Xss` solves every `unable to create native thread` | Errors can also stem from thread count, native memory, and OS/container limits |
| Virtual threads each have a dedicated OS stack like platform threads | Virtual threads use stack chunks on the heap and run on carriers when mounted |
| Native crashes are always converted into Java exceptions | Native bugs can crash the entire JVM process |

## 16. Post-Lesson Self-Check

1. What purpose does the native method stack serve in the JVMS model?
2. Why can we not assert that every JVM allocates a separate physical native stack outside the JVM stack?
3. When Java invokes a native method, which thread executes the native function?
4. Why must `JNIEnv*` not be shared across threads?
5. Distinguish local references and global references in JNI. How does forgetting to delete a global reference affect GC?
6. Why do `StackOverflowError` and `OutOfMemoryError: unable to create native thread` require two different investigation paths?
7. Does `-Xss` affect virtual threads the same way as platform threads?
8. How can NMT help, and what are its limitations when analyzing native memory?
9. How can a virtual thread calling a long-blocking native method affect carrier threads?
10. When the JVM crashes inside a native library, which artifacts should be collected before concluding the bug is caused by the heap?

## Key Takeaways

The native method stack is part of the runtime model used to support native methods, though the JVM Specification does not mandate a separate physical layout for every implementation. On HotSpot, platform threads typically use the native OS stack for both Java and native frames; `-Xss`, guard pages, and reserve/commit behavior depend on the platform. JNI enables native code to interact with the Java heap via reference handles and per-thread `JNIEnv*`. Virtual threads use stack chunks on the heap and run on carriers, so there is no dedicated OS stack per virtual thread; long native calls can pin carriers. When diagnosing, distinguish stack overflow, native thread exhaustion, native memory pressure, and native crashes; combine thread dumps, mixed stacks, NMT, OS metrics, and `hs_err_pid` to pinpoint the exact resource or native component at fault.
