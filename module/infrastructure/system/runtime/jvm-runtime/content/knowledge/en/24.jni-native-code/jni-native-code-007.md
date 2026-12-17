# Native Errors, Invalid Memory Access, and Process-Wide Impact

Java normally protects programs from many memory-access errors using its type system, array bounds checks, and garbage collector. However, when an application calls C/C++ code through JNI, part of the program executes outside those guarantees. Native code can read or write through an invalid pointer, use freed memory, write past a buffer, free memory twice, or introduce data races. A single such bug can corrupt the state of the entire JVM process, even if the bug occurs inside a library invoked by just one request.

A typical JNI library is loaded into the same process as the JVM. Consequently, native code shares the process address space, resources, and process lifecycle with the Java application. If native code triggers a `SIGSEGV`, access violation, stack corruption, or corrupts runtime structures, the JVM cannot guarantee safe continued execution. The outcome can be a fatal error log, a core dump, and process termination; all other Java threads in the same process are affected as well.

This lesson belongs to the JNI and native code chapter of the `RUNTIME_JVM_RUNTIME` module. The content explains classes of native memory-safety bugs, how faults propagate across the whole JVM, common risks at the JNI boundary, how to read crash evidence, using sanitizers/debuggers, and designing ownership, lifetimes, and synchronization to prevent them.

## Objectives

After this lesson, you will be able to:

- Explain why a native bug can bring down the entire JVM process.
- Distinguish Java exceptions from native crashes and process corruption.
- Identify null/dangling pointers, use-after-free, out-of-bounds access, double free, invalid free, and data races.
- Analyze lifetime bugs when using JNI references, arrays, strings, and direct buffers.
- Understand why memory corruption can surface belatedly and in a frame other than where the bug occurred.
- Read the key sections of a HotSpot fatal error log and native backtraces.
- Use AddressSanitizer, UndefinedBehaviorSanitizer, ThreadSanitizer, Valgrind, and debuggers in appropriate environments.
- Design ownership, cleanup, bounds checking, and synchronization at the Java/native boundary.
- Establish a workflow to reproduce incidents, verify fixes, and reduce deployment risk.

## 1. Why Does a Native Bug Affect the Entire JVM?

A typical JNI library runs inside the same process as the JVM. The JVM, Java heap, thread stacks, native libraries, and runtime structures all reside within the process's address space. Native code can invoke OS APIs and access memory directly through pointers.

~~~text
A JVM process
|
+-- JVM runtime (libjvm)
|   +-- Java heap
|   +-- class metadata / code cache
|   +-- GC structures
|   +-- runtime threads
|
+-- Java application and frameworks
|
+-- JNI shared library A
|   +-- native heap allocations
|   +-- native globals / mutexes
|
+-- JNI shared library B
|
+-- OS resources: sockets, files, mappings, handles
~~~

If a native library accidentally writes to an address belonging to the JVM's memory, the impact is not confined to that library. It can corrupt object headers, metadata, native allocator state, thread stacks, or synchronization structures. The JVM may keep running briefly and then crash during a GC, JIT, or class-loading operation unrelated to the faulty write.

### 1.1. No Process Isolation Between Java and JNI

JNI does not create a separate process. It only provides a call interface between Java and native code within the same process. A segmentation fault in a JNI library can terminate the process hosting the entire Java application.

If fault isolation is needed, run the native component in a separate process or service and communicate via IPC, sockets, or a message protocol. This adds communication and operational overhead, yet a crash in the native worker does not necessarily take down the JVM host.

### 1.2. The JVM Cannot Recover from Arbitrary Memory Corruption

The JVM may detect certain faults and write a fatal error log. However, once native code has corrupted memory, the runtime cannot be sure its internal structures remain valid. Continuing to run could cause further data corruption or unpredictable crashes.

Therefore, fatal native errors typically result in process termination rather than catching the error and continuing to serve requests.

## 2. Java Exceptions Differ from Native Crashes

Java exceptions are a control-flow mechanism managed by the JVM. Applications can catch appropriate exceptions and perform cleanup. A native crash is a process/OS-level event, such as a signal or access violation, that does not automatically turn into a normal Java exception.

| Situation | How It Manifests | Catchable with Java `try/catch`? |
|---|---|---|
| `IllegalArgumentException` from Java validation | Java exception | Yes |
| `OutOfMemoryError` from heap allocation | Java `Error` thrown by JVM | Catchable syntactically, though you should not assume the process has enough resources to continue safely |
| `UnsatisfiedLinkError` | Java `Error` when loading/linking native method | Yes |
| `SIGSEGV` from invalid pointer dereference | Native process crash | Not as a normal Java exception |
| Windows access violation in native code | Native exception/process fault | Not as a normal Java exception |
| Stack corruption or allocator corruption | Undefined behavior, potentially delayed crash | No |

Do not use `try/catch` as a substitute for pointer, bounds, or ownership checks in C/C++.

### 2.1. Some Native Errors Can Return Error Codes

Not every native error has to crash. A native API can return error codes for invalid inputs, insufficient resources, or OS operation failures. JNI wrappers should translate recoverable errors into an explicit contract, such as returning a result code or raising a Java exception.

Invalid memory accesses, stack corruption, and undefined behavior are not business errors that can be handled by returning a simple result code.

## 3. Common Memory-Access Bug Classes

### 3.1. Null Pointer Dereference

A null pointer dereference occurs when code reads or writes through a null pointer.

~~~c
int read_value(const int *value) {
    return *value; /* Invalid if value == NULL. */
}
~~~

In Java, `null` normally produces a `NullPointerException` at the dereference site. In C/C++, dereferencing null can cause a `SIGSEGV` or access violation, though exact manifestations depend on architecture and OS.

Validate pointers before use:

~~~c
if (value == NULL) {
    return ERROR_INVALID_ARGUMENT;
}
~~~

A null check alone does not prove a pointer is valid: a non-`NULL` pointer may still be past its lifetime or point to memory no longer owned.

### 3.2. Dangling Pointers and Use-After-Free

A dangling pointer retains the address of memory whose lifetime has ended. Use-after-free occurs when code continues reading or writing memory after calling `free` or `delete`.

~~~c
char *buffer = malloc(128);
if (buffer == NULL) {
    return ERROR_NO_MEMORY;
}

free(buffer);

buffer[0] = 'A'; /* Use-after-free. */
~~~

After `free`, the allocator may reuse that memory for another allocation. The write may:

- Corrupt allocator metadata.
- Overwrite another native object's data.
- Corrupt structures used by the JVM or another library.
- Cause no immediate error, surfacing only later.

One mitigation is setting pointers to `NULL` after freeing within the scope of mutable variables:

~~~c
free(buffer);
buffer = NULL;
~~~

This does not fix other aliases holding the same address. Ownership must be designed so only one owner frees and no consumers access the pointer afterward.

### 3.3. Out-of-Bounds Read/Write

Out-of-bounds access occurs when reading or writing before the start or past the end of an allocated region.

~~~c
char name[8];
memcpy(name, source, source_length); /* Missing bounds check on source_length. */
~~~

Writing out of bounds can corrupt adjacent variables, stack canaries, return addresses, or allocator metadata. Reading out of bounds can leak data or yield undefined results.

Before copying:

- Determine the destination's actual capacity.
- Verify length is non-negative.
- Verify `offset + length` does not overflow.
- Verify the source has at least `length` valid bytes.
- Handle empty and null buffers.

### 3.4. Double Free

Double free occurs when freeing the same allocation multiple times:

~~~c
free(buffer);
free(buffer); /* Double free. */
~~~

The allocator may detect it and abort, or heap state may become corrupted. Setting the pointer to `NULL` after the first `free` prevents repeats through that variable because `free(NULL)` is a valid no-op in C, though it does not fix other aliases.

### 3.5. Invalid Free

Invalid free occurs when passing `free`/`delete` an address that is not a valid allocation from the matching allocator, or releasing improperly:

- Freeing an interior pointer inside an allocation.
- Freeing a pointer backed by stack or static storage.
- Mixing `malloc` with `delete`.
- Mixing `new` with `free`.
- Freeing the same region across two different allocators.

Always pair allocation and deallocation properly:

| Allocation | Matching Deallocation |
|---|---|
| `malloc`/`calloc`/`realloc` | `free` |
| `new T` | `delete` |
| `new T[n]` | `delete[]` |
| Library create API | Library-specified destroy/release API |

### 3.6. Uninitialized Memory

Reading uninitialized memory can return garbage data, cause wrong control-flow decisions, or expose stale data. `malloc` allocations do not zero-initialize contents; `calloc` zero-initializes the allocated region.

Initialize all fields before reading and never rely on accidental values left by the allocator.

### 3.7. Integer Overflow Leading to Undersized Allocations or Bad Bounds

When computing buffer sizes, multiplication or addition can overflow:

~~~c
size_t bytes = count * element_size;
void *data = malloc(bytes);
~~~

If `count * element_size` overflows, the program may allocate a smaller buffer than expected and then write past its bounds. Check before multiplying:

~~~c
if (element_size != 0 &&
    count > SIZE_MAX / element_size) {
    return ERROR_SIZE_OVERFLOW;
}
size_t bytes = count * element_size;
~~~

## 4. Lifetime Bugs at the JNI Boundary

JNI references, arrays, and strings have explicit lifetime rules. Violating them can lead to JNI errors, memory corruption, or crashes.

### 4.1. Using Expired JNI References

Local references typically expire when the native method invocation returns. Never store a local reference in a C global variable and reuse it in a later call.

If an object must persist across native calls, create a global reference via `NewGlobalRef` and delete it with `DeleteGlobalRef` when done.

Weak global references do not keep objects alive; always check the referent and promote to a valid local reference before use.

### 4.2. Using `JNIEnv` on Another Thread

`JNIEnv` is bound to the current thread. Never take `JNIEnv` from thread A and share it with thread B. Native-created threads must attach to the JVM and obtain their own `JNIEnv` before calling JNI.

`JavaVM` handles can be shared under the JNI contract; `JNIEnv` cannot.

### 4.3. Using Pointers After Release

Functions such as `GetByteArrayElements`, `GetStringUTFChars`, or `GetPrimitiveArrayCritical` return pointers governed by release rules. The JVM may have copied data or pinned memory. After calling the corresponding `Release` function, native code must stop using that pointer.

~~~c
jbyte *bytes = (*env)->GetByteArrayElements(env, array, NULL);
if (bytes == NULL) {
    return; /* An exception may be pending. */
}

/* Use bytes within the allowed lifetime. */

(*env)->ReleaseByteArrayElements(env, array, bytes, JNI_ABORT);
bytes = NULL;
~~~

`JNI_ABORT` does not copy changes from a copy back to the Java array; if the JVM returned a direct pointer, there is no copy to roll back. Choose the release mode matching the intent and API contract.

### 4.4. Direct Buffers and Native Pointers

`GetDirectBufferAddress` can return the data address of a direct `ByteBuffer`. Native code must ensure the buffer remains alive for the entire duration the pointer is used.

For asynchronous operations:

- Retain a proper strong reference to the buffer or copy/own a separate native allocation.
- Do not return from Java scope and assume the buffer stays alive.
- Synchronize so Java does not modify or close the resource while native code uses it.
- Validate capacity, offset, and length before accessing.

Never keep a raw pointer after its backing memory's lifetime has ended.

### 4.5. JNI Critical Arrays

`GetPrimitiveArrayCritical` can allow array access under strict constraints. Inside a critical region, native code must not perform potentially blocking operations or call disallowed JNI functions. Call `ReleasePrimitiveArrayCritical` as soon as possible per the contract.

Holding critical regions too long can interfere with GC and cause pauses or throughput degradation. Do not use this API as the default way to achieve zero-copy.

## 5. Data Races and Synchronization Bugs

Two threads accessing the same memory region—with at least one write and without valid synchronization—create a data race in C/C++.

Consequences:

- Reading inconsistent values.
- Observing partially updated object/handle state.
- Use-after-free when one thread frees while another uses.
- Corrupting linked lists, queues, or allocator state.
- Non-deterministic bugs depending on timing and CPU scheduling.

### 5.1. Example Race with a Native Pointer

~~~c
static char *shared_buffer;

void release_buffer(void) {
    free(shared_buffer);
    shared_buffer = NULL;
}

void use_buffer(void) {
    if (shared_buffer != NULL) {
        consume(shared_buffer); /* May be freed by another thread. */
    }
}
~~~

A `NULL` check does not protect the window between checking and using. Another thread can free the buffer after the check passes.

Solutions require an ownership/synchronization mechanism, such as a mutex covering both check and use, properly implemented reference counting, or passing ownership via a message queue so only one thread owns it at a time.

### 5.2. Do Not Arbitrarily Mix Java Monitors and Native Mutexes

Java `synchronized`/`Lock` and native mutexes are separate mechanisms. If one thread acquires a Java lock and then native code acquires a mutex, while another thread acquires the mutex and invokes a Java callback that tries to acquire the Java lock, a deadlock can form.

Design a consistent lock ordering, avoid Java callbacks while holding native locks, and keep critical sections brief.

## 6. Undefined Behavior and Unpredictable Consequences

In C/C++, certain operations are undefined behavior (UB), such as dereferencing an expired pointer or accessing outside an object's bounds. Once UB occurs, the compiler does not have to preserve the behavior a programmer expects.

As a result, bugs can manifest differently across:

- Debug vs. release builds.
- Different compilers or compiler versions.
- x86-64 vs. ARM64 architectures.
- Running under a debugger vs. running normally.
- Small workloads vs. production workloads.

A bug may vanish when logging is added because timing or memory layout changes. Never treat "it no longer crashes under debug" as proof of a fix.

### 6.1. Delayed Crashes

An out-of-bounds write can overwrite metadata without crashing immediately. The crash may only happen later when the allocator processes the next allocation, GC walks objects, a thread exits, or a library reads the corrupted data.

The stack at crash time may point to where corruption was *detected*, not where corruption was *caused*. Sanitizers or memory-debugging tools are needed to catch errors close to their origin.

### 6.2. Memory Corruption Can Corrupt Data Before Crashing

Not every memory corruption triggers an immediate crash. A value can be overwritten with another value that still looks valid, causing the application to return wrong answers or violate invariants. Therefore, tests must verify correctness of results, not merely whether the process stays alive.

## 7. Signs of a Native Crash in HotSpot

When HotSpot hits a fatal error, it typically attempts to write a fatal error log, usually named `hs_err_pid<PID>.log`. You can configure the path:

~~~bash
-XX:ErrorFile=/evidence/hs_err_pid%p.log
~~~

On some HotSpot builds and platforms, you can request a core dump on crash:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Core dump generation also depends on OS settings, permissions, file size limits, `core_pattern` configuration, and disk space.

### 7.1. Key Sections to Read in `hs_err`

- Signal or exception code.
- Problematic frame.
- Current thread and stack.
- Native frames if available.
- Registers at crash time.
- Loaded libraries and memory map.
- JDK version, VM arguments, and OS details.
- Core dump info if available.

### 7.2. The Problematic Frame Is Not Always the Root Cause

If the problematic frame is in a C/C++ library, inspect the native source, symbols, and matching binary build. If the frame is inside `libjvm`, do not jump to the conclusion that the JVM has a bug. A native library may have corrupted memory earlier, surfacing only when the JVM touches the damaged structure.

### 7.3. Common Signals

| Signal/Exception | Common Meaning | Next Investigation |
|---|---|---|
| `SIGSEGV` | Invalid memory address access | Pointer lifetime, bounds, null, use-after-free |
| `SIGBUS` | Invalid mapping/alignment access | File mappings, alignment, truncated file regions |
| `SIGILL` | Illegal CPU instruction | CPU feature mismatch, binary mismatch, code corruption |
| `SIGABRT` | Process aborted itself | Assertions, allocator detection, fatal checks |
| Windows access violation | Invalid memory access | Exception address, native stack, symbols |

The signal indicates how the fault was reported, which is not enough by itself to pinpoint the root cause.

## 8. Core Dumps and Native Debuggers

A core dump captures process state at crash time, including registers, thread stacks, and memory mappings depending on dump configuration. It is crucial evidence when reconstructing native call stacks.

### 8.1. Linux: Checking Core Dumps

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

In a lab, the shell may require:

~~~bash
ulimit -c unlimited
~~~

If the system uses `systemd-coredump`:

~~~bash
coredumpctl list
coredumpctl info <pid>
coredumpctl dump <pid> --output=/evidence/java-core
~~~

Exact commands and permissions vary by distribution. For containers, core dumps may require host configuration and a writable volume.

### 8.2. Opening a Core Dump with GDB

~~~bash
gdb /path/to/java /evidence/java-core
~~~

Inside GDB:

~~~text
info threads
thread apply all bt
thread <n>
bt
info registers
info sharedlibrary
frame <n>
info locals
~~~

These commands list native threads, print backtraces, inspect registers, and inspect loaded libraries. Local variables appear usefully only when appropriate symbols/debug info are present.

### 8.3. Matching Binaries and Symbols Are Required

For trustworthy backtraces, you need:

- The `java` executable from the exact JDK build.
- The matching `libjvm`.
- The exact versions of JNI shared libraries.
- Symbol/debug packages or unstripped binaries if available.
- Source revision matching the binaries.

Using symbols from a different build can produce wrong function names and line numbers. Record build IDs or hashes to verify binaries.

### 8.4. Java Stacks Inside Core Dumps

GDB primarily understands native frames. For compatible HotSpot core dumps, you can use the Serviceability Agent:

~~~bash
jhsdb jstack --exe /path/to/java --core /evidence/java-core
~~~

Reconstructing Java threads/heap depends on JDK, core completeness, and symbols. Not every core dump provides complete Java-level state.

### 8.5. Windows Dumps

On Windows, ProcDump can capture a full dump in a lab environment:

~~~powershell
procdump -ma <pid> C:\evidence\java-full.dmp
~~~

Open with WinDbg and use appropriate exception/thread/module analysis commands:

~~~text
!analyze -v
~* kb
lm
~~~

Full dumps can contain sensitive data and be very large. Protect the files and use matching symbols.

## 9. Using Sanitizers to Catch Bugs Near Their Origin

Sanitizers are often more effective than reading post-crash stacks alone because they instrument binaries to detect memory/concurrency errors close to when they occur.

### 9.1. AddressSanitizer (ASan)

ASan detects many memory-safety errors such as:

- Heap/stack/global buffer overflows.
- Use-after-free.
- Double free and certain invalid frees.
- Certain forms of use-after-return depending on configuration.

Example build of a native library on a supported toolchain:

~~~bash
clang -O1 -g -fno-omit-frame-pointer \
  -fsanitize=address \
  -fPIC -shared \
  -o libnative_debug.so native.c
~~~

At runtime, ASan prints allocation, free, and invalid-access stacks. A compatible ASan runtime and proper preload/link configuration with the Java process are required. Integration details depend on OS, compiler, and library loading.

ASan incurs memory and CPU overhead. Prefer running it in test/staging or reproduction environments rather than enabling it indiscriminately across all production instances.

### 9.2. UndefinedBehaviorSanitizer (UBSan)

UBSan detects certain forms of undefined behavior such as:

- Signed integer overflow in instrumented paths.
- Misaligned accesses.
- Certain invalid shifts or conversions.
- Certain invalid type/memory accesses.

Example:

~~~bash
clang -O1 -g -fsanitize=undefined \
  -fPIC -shared -o libnative_ubsan.so native.c
~~~

UBSan does not catch all UB. Results depend on the compiler and enabled checks.

### 9.3. ThreadSanitizer (TSan)

TSan detects data races in instrumented code. It is helpful when a native library has shared state, callbacks, or worker threads.

~~~bash
clang -O1 -g -fsanitize=thread \
  -fPIC -shared -o libnative_tsan.so native.c
~~~

TSan has significant overhead and compatibility constraints. Do not assume all sanitizers can be combined in the same binary or on every runtime. Check compiler documentation and run in a dedicated environment.

### 9.4. Valgrind Memcheck

Valgrind Memcheck can detect invalid reads/writes, use-after-free, uninitialized memory, and leaks in compatible binaries.

Example lab run:

~~~bash
valgrind --tool=memcheck --leak-check=full \
  --track-origins=yes \
  java -jar application.jar
~~~

Running a JVM under Valgrind can be very slow and generate many runtime reports. Apply appropriate filters/suppressions and focus on application-owned native libraries. Valgrind suits controlled reproductions rather than production load.

### 9.5. Sanitizers Do Not Replace Testing

Sanitizers only detect errors along executed paths and for instrumented bug classes. Clean reports do not prove code is completely safe. Combine unit tests, fuzzing, stress/concurrency tests, and code reviews.

## 10. JNI Checks and API Contract Verification

HotSpot provides an option:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

This option adds checks for certain invalid JNI usages, such as reference, thread, or API call errors. It adds overhead and does not catch arbitrary C/C++ memory corruption.

Run it in test environments when:

- Adding new native methods.
- Changing reference lifetimes.
- Adding callbacks or native-created threads.
- Changing array/string/direct-buffer access.
- Investigating hard-to-reproduce JNI bugs.

Do not treat `-Xcheck:jni` as a replacement for ASan/UBSan/TSan or native debuggers.

## 11. Designing Safe Ownership and Lifetimes

Most use-after-free, double-free, and leak bugs arise from unclear ownership.

### 11.1. Every Resource Needs a Single Owner

For every native buffer or handle, define:

- Who creates it?
- Who owns it?
- Who may read/write it?
- Who is allowed to free it?
- When does its lifetime end?
- If initialization partially fails, who cleans up?
- If a request times out or is cancelled, who stops the native operation?

Never let two modules both believe they own the right to call `free`.

### 11.2. Using RAII in C++

RAII ties resource lifetimes to C++ object lifetimes. When the object goes out of scope, the destructor frees the resource.

~~~cpp
#include <memory>
#include <cstdlib>

struct FreeDeleter {
    void operator()(void *p) const noexcept {
        std::free(p);
    }
};

using NativeBuffer = std::unique_ptr<void, FreeDeleter>;

NativeBuffer make_buffer(std::size_t size) {
    return NativeBuffer(std::malloc(size));
}
~~~

For complex APIs, use wrappers whose destructors invoke the library's matching release functions. Avoid raw owning pointers whenever smart pointers or RAII handles can be used.

### 11.3. Never Return Pointers Without a Contract

If a JNI method returns a native handle as a `long` to Java, specify:

- Is the handle valid until `close`, or only for one operation?
- Is `close` idempotent?
- How is using the handle after `close` handled?
- Can `close` happen while an operation is active?
- Who is responsible for closing if the Java object is garbage collected?

Do not rely solely on finalizers or `Cleaner` to guarantee timely closing of native resources. Provide an explicit `close` such as `AutoCloseable`, using `Cleaner` only as an appropriate fallback.

### 11.4. Cleanup on All Paths

Cleanup must execute when:

- The native call succeeds.
- A JNI function sets a pending exception.
- A subsequent allocation fails.
- Timeout/cancellation occurs.
- A callback throws an exception.
- Shutdown occurs mid-operation.

In C++, RAII reduces manual cleanup branches. In C, use a single explicit cleanup path and check every error return.

## 12. Bounds Checks and Type Conversions

JNI typically receives `jsize`, `jint`, `jlong`, and fixed-width types. When converting to `size_t` or other C types, validate value ranges.

Example:

~~~c
if (length < 0) {
    return ERROR_INVALID_LENGTH;
}

size_t n = (size_t)length;
if (n > MAX_ALLOWED_BYTES) {
    return ERROR_TOO_LARGE;
}
~~~

Before accessing:

- Check whether references are `NULL`.
- Check for pending JNI exceptions.
- Fetch array length/capacity via the proper API.
- Verify `offset <= capacity`.
- Verify `length <= capacity - offset` to avoid overflow.
- Confirm pointers have valid lifetimes.

Never write `offset + length <= capacity` if the addition can overflow before the comparison.

## 13. Safe Threading and Callbacks

Multithreaded native libraries must manage both Java threads and native threads.

### 13.1. `JNIEnv` Is Thread-Specific

Never pass `JNIEnv*` from one thread to another. Native-created threads must call `AttachCurrentThread` and obtain their own `JNIEnv`. When the thread exits, detach if native code attached it.

### 13.2. Avoid Callbacks While Holding Unnecessary Locks

A native callback can call back into Java, and Java can re-enter the native library. If the callback executes while holding a mutex, reentrancy or deadlock risks arise.

A safer design:

1. Read needed data under the lock.
2. Update native state.
3. Release the lock.
4. Invoke the Java callback.
5. Handle callback results and errors.

If objects must remain valid across callbacks, use appropriate reference lifecycles and synchronize `close` with active callbacks.

### 13.3. Shutdown

When the JVM begins shutting down:

- Stop accepting new native work.
- Prevent new callbacks from starting.
- Wait for running operations within a bounded timeout.
- Stop and join native workers.
- Delete global and weak global references.
- Free native buffers and handles.
- Never call JNI after the JVM has been destroyed.

`SIGKILL` or a process crash prevents native cleanup from running; process resources are reclaimed by the OS on exit, though unflushed data or external side effects may persist.

## 14. Testing Native Code Before Integration

### 14.1. Unit-Testing the Native Library

Test C/C++ code independently of the JVM whenever possible. This lets sanitizers report errors with simpler stacks and less runtime noise.

### 14.2. JNI Integration Tests

Test:

- Null and empty inputs.
- Maximum-size and out-of-range inputs.
- Invalid offset/length values.
- Allocation failures.
- Java exceptions raised mid-native operation.
- Concurrent callbacks.
- `close` while an operation is in progress.
- Thread attach/detach.
- Repeated create/use/close cycles.

### 14.3. Fuzzing

Fuzz inputs for native parsers/codecs to uncover bounds bugs and UB. Run inside isolated test processes with timeouts, memory limits, and sanitizers. Save reproducing seeds for every bug discovered.

### 14.4. Stress and Concurrency

Run many threads calling native APIs concurrently, interleaved with `close`/`cancel` and callbacks. Use TSan where compatible. Ensure tests are repeatable and record seeds, concurrency levels, inputs, and builds.

### 14.5. Cross-Platform Testing

Native binaries depend on OS/architecture/ABI. Test on every supported platform, not only developer machines. An alignment fault or data race may surface only on ARM64 or under different compiler optimizations.

## 15. Investigation Workflow When the JVM Crashes Due to Native Code

### Step 1: Preserve Evidence

Save application logs, `hs_err` logs, core dumps, JDK version, command line, native library versions, image digest, and timestamps. Do not restart or delete containers before saving volatile files.

### Step 2: Read the Fatal Error Log

Identify the signal/exception, problematic frame, current thread, native stack, and loaded libraries. Record PID, thread ID, and crash timestamp.

### Step 3: Verify Binaries and Symbols

Confirm the executable, `libjvm`, JNI libraries, and symbols match the exact build. Mismatched symbols lead to wrong conclusions.

### Step 4: Analyze the Core Dump

Use GDB/WinDbg to obtain native backtraces across threads. Use `jhsdb` if Java-level stacks are needed and the core dump is compatible.

### Step 5: Trace Back to the JNI Call Path

From native frames, locate functions and callers. Inspect nearby JNI entry points, inputs, buffer lifetimes, references, native handles, and cleanup paths.

### Step 6: Controlled Reproduction

Run the exact binary and workload in a lab. Enable `-Xcheck:jni`, ASan/UBSan/TSan, or Valgrind as appropriate. Save reproducing inputs and seeds.

### Step 7: Fix the Root Cause

Fix ownership, bounds, lifetimes, or synchronization. Never just add a null check at the crashing line when the true root cause is an earlier use-after-free or memory corruption.

### Step 8: Verify

Re-run regression tests, fuzzing, stress, concurrency, and shutdown tests. Compare crash rates, correctness, and resource usage.

## 16. Example: Buffer Overwrite Causing a Delayed JVM Crash

A service receives payloads from Java and passes them to a native decoder. Java checks that the payload is non-null but does not bound its size. Native code allocates a 1 KiB buffer and copies based on the length received from Java.

~~~c
JNIEXPORT jint JNICALL
Java_com_example_Decoder_decode(
        JNIEnv *env,
        jobject self,
        jbyteArray input) {

    jsize length = (*env)->GetArrayLength(env, input);
    char *buffer = malloc(1024);
    if (buffer == NULL) {
        return -1;
    }

    jbyte *bytes = (*env)->GetByteArrayElements(env, input, NULL);
    if (bytes == NULL) {
        free(buffer);
        return -1;
    }

    memcpy(buffer, bytes, (size_t)length); /* Can overwrite past 1024 bytes. */

    (*env)->ReleaseByteArrayElements(env, input, bytes, JNI_ABORT);
    int result = native_decode(buffer, (size_t)length);
    free(buffer);
    return result;
}
~~~

If `length` exceeds 1024, `memcpy` writes past the buffer. The crash might not happen inside `memcpy`; the allocator or another thread may detect the corruption later.

### 16.1. How to Fix

- Validate `length` before allocating/copying.
- Allocate the exact size with overflow checks.
- Check the result of `GetByteArrayElements`.
- Guarantee array release on all paths.
- Use RAII in C++ or an explicit cleanup path in C.
- Test boundary payloads and oversized payloads.

Validation example:

~~~c
if (length < 0 || (size_t)length > MAX_INPUT_SIZE) {
    jclass ex = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (ex != NULL) {
        (*env)->ThrowNew(env, ex, "input too large");
    }
    return -1;
}
~~~

Then allocate according to the verified length, or use a buffer with an explicitly checked capacity.

### 16.2. Verification Evidence

- ASan reports `heap-buffer-overflow` at the copy site.
- Stack points to the native decoder and JNI entry point.
- Tests with payloads under the limit succeed.
- Tests with oversized payloads return the intended Java exception.
- Stress tests show no further fatal errors.

## 17. Example: Use-After-Free from Asynchronous Callback

Java passes a direct buffer to a native library for asynchronous processing. Native code retrieves the address via `GetDirectBufferAddress`, pushes the pointer onto a task queue, and returns to Java. The Java method finishes and stops keeping the buffer alive. When the native worker later runs, the backing memory may no longer be valid.

### 17.1. Root Cause

A pointer is meaningful only within the lifetime of its backing memory. Pushing a raw pointer onto a queue does not keep the Java buffer or native allocation alive.

### 17.2. Remediation Approaches

One of these designs:

- Retain a global reference to the `ByteBuffer` inside the native task context and delete it when the task completes.
- Copy the data into a native-owned buffer with clear ownership.
- Design a synchronous API so the native operation completes before the Java buffer's lifetime ends.

If using a global reference, task cleanup must call `DeleteGlobalRef` on every success/error/cancel path. `close` must wait for active tasks before deleting references.

### 17.3. Verification

Run stress tests under GC pressure, high task concurrency, and cancellation. Enable `-Xcheck:jni` to catch certain JNI misuses; use ASan if the bug involves native allocations/lifetimes. Verify no pointer is accessed after the task context closes.

## 18. Reducing Blast Radius When Native Code Is Unstable

If a native library has a history of crashes or its source cannot be controlled:

- Run it in a separate worker process.
- Use a versioned protocol with an explicit schema.
- Enforce timeouts and message size limits.
- Design bounded retries and idempotency.
- Use a circuit breaker to avoid repeatedly calling a failing worker.
- Monitor worker restart/crash rates.
- Never share raw pointers across process boundaries.

The trade-off is additional serialization, IPC latency, deployment, and operational complexity. In exchange, the native worker can restart independently and a crash does not necessarily bring down the JVM host.

## 19. Common Misconceptions

1. **“A JNI crash only breaks the current request.”** False. JNI libraries run in the same process as the JVM; a native crash can terminate the entire application.
2. **“Java `try/catch` catches `SIGSEGV`.”** False. Native signals and access violations are not ordinary Java exceptions.
3. **“The problematic frame is always where corruption happened.”** False. It may merely be where earlier corruption was detected.
4. **“A non-`NULL` pointer is safe.”** False. A pointer can be dangling or point out of bounds.
5. **“Adding a null check fixes use-after-free.”** False. Proper ownership and lifetimes are required.
6. **“After `free`, RSS must drop immediately.”** False. Allocators may retain arenas or pages for reuse.
7. **“`-Xcheck:jni` catches every C/C++ bug.”** False. It checks certain JNI rules, not full memory safety like sanitizers.
8. **“No ASan report means the native code has no bugs.”** False. Only executed paths and instrumented bug classes can be caught.
9. **“A crash in `libjvm` proves a JVM bug.”** Insufficient. Earlier memory corruption from a native library can crash the JVM later.
10. **“Core dumps from any JDK can be analyzed interchangeably.”** False. Matching executables, libraries, and symbols from the exact build are required.
11. **“One passing test proves a race condition is gone.”** False. Races depend on timing; stress/concurrency tests and appropriate sanitizers are needed.
12. **“Native threads automatically have a `JNIEnv`.”** False. Native-created threads must attach before calling JNI.
13. **“GC will keep a direct buffer pointer alive because native code still uses it.”** False. Raw pointers do not create GC roots; references/lifetimes must be explicitly managed.
14. **“Process isolation is unnecessary because the JVM provides a sandbox.”** False. JNI native code runs with process privileges and is not sandboxed by Java's type system.

## 20. Checklist for Preventing and Handling Native Memory Errors

- Ownership is explicitly defined for every buffer, pointer, and native handle.
- Null, dangling, or out-of-bounds pointers are never dereferenced.
- Every allocation has cleanup on both success and failure paths.
- `malloc`/`free` and `new`/`delete` are never mixed.
- Pointers are never used after releasing JNI arrays/strings.
- Direct buffers are kept alive throughout native operations.
- JNI references are of the right type and used on the right thread.
- `JNIEnv` is never shared across threads.
- All offsets/lengths are validated against bounds and integer overflow.
- Shared state is synchronized; callbacks do not form lock-order cycles.
- Native-created threads have clear attach/detach and shutdown lifecycles.
- Tests run with `-Xcheck:jni` where appropriate.
- Native test builds use ASan/UBSan/TSan or Valgrind as appropriate.
- Fuzz/stress/concurrency tests are reproducible and save failing inputs.
- Fatal error logs, core dumps, and build-matched symbols have retention procedures.
- Fixes are verified across varied inputs, concurrency, and shutdown.
- Process isolation is considered if a native component's blast radius is too large.

## Conclusion

Native memory-safety errors can impact the entire JVM because JNI libraries typically execute in the same process as the runtime. Null/dangling pointers, use-after-free, out-of-bounds access, double free, invalid free, and data races can corrupt the native heap, stacks, or JVM structures. Crashes may happen immediately at the faulty instruction or later in an unrelated component.

To handle them reliably, preserve `hs_err` logs and core dumps, verify exact matching binaries/symbols, trace native backtraces to the JNI boundary, and reproduce using sanitizers/debuggers. Prevention starts with explicit ownership, lifetimes, bounds checking, exception handling, and synchronization. For unstable or untrusted libraries, process isolation limits crash blast radius. Consider an incident resolved only when correctness tests, sanitizers, concurrency tests, and stress tests all support that conclusion.
