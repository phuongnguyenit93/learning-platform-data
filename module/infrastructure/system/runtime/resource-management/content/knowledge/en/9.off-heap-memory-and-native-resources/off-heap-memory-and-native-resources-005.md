# JNI and Native Library Costs in the Process Budget

## 1. Why do JNI and native libraries affect the runtime budget?

A Java application may call native code to use compression, cryptography, image processing, database, numerical computation, or operating system API libraries. JNI (Java Native Interface) provides the bridge between Java and C/C++ code. Native libraries can improve performance or unlock capabilities that Java APIs do not directly offer, yet they also introduce additional costs and management responsibilities into the process.

The key point is that the Java heap does not represent all memory used by a process. A native library can allocate memory using malloc/new, spawn its own threads, open files/sockets, map files into memory, or maintain internal caches. These regions may not show up in a heap dump as ordinary Java objects, yet they still consume the container's or host's memory limit.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers must be viewed as a unified budget. This lesson focuses on JNI and native library costs, including:

- Costs of crossing the Java/native boundary and converting data.
- Native memory, direct buffers, native threads, and library-owned resources.
- Allocation, handoff, and deallocation lifecycles.
- How to measure native memory, RSS/PSS, and container limits.
- How to detect leaks, CPU contention, JNI bugs, and native failures.

JNI does not automatically make an application faster. It is simply another mechanism for invoking code. Final performance depends on work size, boundary crossings, data passing method, copy costs, library efficiency, and lifecycle management.

## 2. Java heap and native memory are two distinct regions

The Java heap holds objects managed by the JVM's Garbage Collector. Native memory sits outside the heap and can be allocated by the JVM, JNI code, native libraries, or the operating system.

A process budget model may consist of:

    Process memory
      = Java heap
      + Metaspace
      + Code cache
      + Java thread stacks
      + Native-created thread stacks
      + Direct buffers
      + JNI / native library allocations
      + Memory-mapped regions
      + Shared libraries and runtime overhead

This is an investigative categorization model, not an exact additive formula for every operating system. Some regions are shared across multiple processes; RSS, PSS, and cgroup memory have different accounting rules.

### 2.1. Regions that typically reside off-heap

| Region | Allocation Source | Examples |
|---|---|---|
| JNI/native heap | malloc, calloc, realloc, C++ new, or custom allocator | C buffers, data structures, library caches |
| Direct memory | ByteBuffer.allocateDirect or corresponding native API | Buffers used for I/O |
| Thread stacks | JVM or library spawning threads | Java thread stacks and native thread stacks |
| Metaspace/code cache | JVM | Class metadata and JIT code |
| Memory mappings | mmap or OS mapping API | File mappings, libraries using shared regions |
| Native handles | OS or library API | File descriptors, sockets, GPU/context handles |
| Shared library pages | OS loader | Code and data of loaded library files |

Some libraries retain freed memory in allocator arenas or internal caches for reuse. Therefore, a successful free() call does not guarantee RSS drops immediately. Distinguish memory no longer used by the application from memory the allocator retains for reuse.

### 2.2. Why can a container still OOM when the heap has spare space?

Suppose the JVM sets max heap to 1 GiB and currently uses 500 MiB of heap. The container has a 2 GiB memory limit, yet a native library allocates additional buffers and threads. Total container memory charge can exceed 2 GiB even though the Java heap is nowhere near its limit.

In this situation:

- GC may run more frequently yet cannot reclaim malloc buffers owned by native code.
- Heap dumps may not pinpoint the native region consuming memory.
- The process may be terminated by the OS or container runtime for exceeding its memory limit.
- The JVM may not even have a chance to throw OutOfMemoryError Java heap space before the process is killed.

Therefore, when the heap is stable while RSS or cgroup memory rises, investigate off-heap and native allocations.

## 3. Costs of crossing the JNI boundary

A call from Java to native code can involve multiple steps:

1. The JVM transitions from a Java execution context to a native method.
2. JNI provides JNIEnv and APIs for native code to interact with the JVM.
3. Arguments are converted or referenced per JNI rules.
4. Native code executes its work and may call back into Java.
5. Results are passed back to Java and temporary references are cleaned up.

The boundary transition itself carries overhead. This cost may be small compared to a large native computation, yet becomes significant when a tiny operation is called millions of times.

### 3.1. Native calls that are too small and too frequent

For example, if Java calls native code for every element:

    for (int i = 0; i < values.length; i++) {
        values[i] = nativeTransform(values[i]);
    }

The application may pay the Java/native transition cost for every element. For simple transformations, the overhead of invoking JNI and passing arguments can exceed the actual work.

An alternative design batches data:

    nativeTransformBatch(values, values.length);

Native code processes the entire data range in one call. Batching reduces boundary crossings, though batch size, latency, temporary memory, and cancellation capability must be weighed.

The rule of thumb is to keep enough work inside each native call so JNI overhead does not dominate runtime.

### 3.2. Marshalling and copying data

When passing Java objects or arrays to native code, data may need format conversion or copying. For example, a Java String uses UTF-16 internally per the JVM model, whereas a native library may expect UTF-8. Encoding conversion creates CPU cost and temporary buffers.

For byte arrays or primitive arrays, JNI offers APIs like GetByteArrayElements. The JVM may return a direct pointer to the data region or create a copy, depending on implementation and runtime state. Code must never assume zero-copy at all times.

If JNI returns a copy, native code must call ReleaseByteArrayElements with the proper mode. Failing to release can retain resources or fail to synchronize data as intended. Common modes include:

- 0: copy modified data back to the array if needed and release the pointer.
- JNI_COMMIT: commit contents while keeping the pointer to continue using per API contract.
- JNI_ABORT: discard changes on the copy and release the pointer.

Read each API's exact semantics; do not pick modes based solely on their names.

### 3.3. Pinning and critical array access

Some APIs can pin Java memory while native code accesses it. Prolonged pinning can impede certain GC activities or reduce object-moving flexibility depending on the collector and implementation.

GetPrimitiveArrayCritical and ReleasePrimitiveArrayCritical are designed for short access sections sensitive to copying/pinning. Inside a critical section:

- Do not hold the pointer longer than necessary.
- Do not perform I/O or wait on locks.
- Do not call arbitrary JNI functions beyond those permitted inside critical sections.
- Always release the pointer on every execution path.

Do not use critical APIs by default to speed up a long native block. If work is lengthy, consider controlled copies, direct buffers, or a more suitable API.

## 4. Direct ByteBuffer and off-heap data transfer

Direct ByteBuffer can be used to share memory directly between Java and native code. JNI can retrieve the address and capacity of a direct buffer via GetDirectBufferAddress and GetDirectBufferCapacity.

Illustrative example:

    ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
    nativeProcess(buffer, buffer.remaining());

A native method can accept a ByteBuffer and read/write the corresponding data region. This approach can avoid certain copies between heap arrays and native buffers, especially on I/O paths or large data processing.

However, direct buffers do not guarantee an end-to-end zero-copy pipeline. A library or OS may still copy data at other layers. Direct buffers also consume native memory and must be bounded.

### 4.1. Keeping ByteBuffer alive while native code uses its address

An address obtained from a direct buffer is valid only according to the buffer's lifecycle and contract. Java code must keep a reference to the buffer for the entire time native code uses the memory region. Never store the pointer and continue using it once the buffer is no longer guaranteed alive.

If native code retains the pointer after the JNI call returns, the API must have a clear lifetime contract: who retains the buffer, when it is released, and how the Java object is kept alive. One option is for native code to use the buffer only synchronously within the call; this is easier to manage.

### 4.2. ByteBuffer position, limit, and slice

Native code needs to know the valid offset and byte count. Do not assume capacity equals remaining bytes. Java ByteBuffer has position, limit, and capacity; valid data is usually described by position/remaining.

When passing a buffer, explicitly pass offset and length, or establish a convention where native code starts from the address corresponding to the buffer base. When using slice or duplicate, check how the API returns address and capacity for that object.

### 4.3. Direct memory limits

Direct buffers do not reside on the Java heap. Depending on JVM configuration, direct memory volume may be capped by MaxDirectMemorySize or other runtime limits. When direct memory is exhausted, the application can receive direct buffer allocation errors even with spare heap.

Monitor:

- Direct buffer count and total capacity if supported by MXBeans.
- Direct memory usage via JMX or runtime metrics.
- Number of borrowed and idle buffers in pools.
- Buffer hold duration.
- Container memory and process RSS.

If using a buffer pool, return buffers exactly once after all consumers finish. Never return a buffer while native code is still reading or writing.

## 5. Native allocation and ownership

Native memory is not reclaimed by GC like ordinary Java objects. If code calls malloc/new, a matching free/delete or destroy API call is required.

### 5.1. Pairing allocation and deallocation

Every resource-creating API must have a matching release path:

| Allocate / Create | Free / Close |
|---|---|
| malloc / calloc | free |
| C++ new | delete |
| new[] | delete[] |
| library createHandle | library destroyHandle |
| create native context | close/destroy context |
| open native file/socket | corresponding close |
| spawn native thread | request stop and join or detach per contract |

Never mix allocation and deallocation pairs from different allocators. For instance, memory allocated by a library's custom allocator must be returned using that same library's release function, not by arbitrarily calling free().

### 5.2. One clear owner for a native handle

A Java wrapper can represent a native handle using a long or an opaque object. The wrapper should implement AutoCloseable so callers can use try-with-resources:

    try (NativeImage image = NativeImage.open(path)) {
        image.resize(width, height);
        image.write(outputPath);
    }

On the Java side, close() calls the corresponding native destroy/release. The API must specify:

- Who creates the handle and who owns it?
- Can it be shared across multiple threads?
- Is close() idempotent?
- After close(), what error do other methods throw?
- If native resource creation partially succeeds and then fails, who cleans up?
- If callbacks or asynchronous tasks still use the handle, should close wait or reject?

### 5.3. Safe closing and double-free prevention

A wrapper can guard against multiple close calls:

    public final class NativeImage implements AutoCloseable {
        private long handle;

        public synchronized void close() {
            if (handle != 0) {
                long current = handle;
                handle = 0;
                nativeDestroy(current);
            }
        }
    }

This is an illustrative example. In production code, synchronize handle-using methods with close() as well. If one thread calls a native method while another thread closes, native code can access freed memory. Use locks, reference counts, or leases to wait for in-flight operations to complete before destroying.

Resetting the handle to an invalid state before destroying prevents repeated close calls, yet does not by itself resolve races with in-flight native operations.

### 5.4. Cleaner does not replace deterministic close

Cleaner or fallback mechanisms can help reclaim resources when callers forget to close, yet execution timing is not guaranteed. Do not rely on Cleaner as the primary mechanism for bounded native resources or resources with side effects.

Prefer AutoCloseable and try-with-resources. You may use Cleaner as a safety net to log warnings or perform fallback cleanup, while still designing explicit close.

## 6. JNI references and object lifetime

JNI provides local references, global references, and weak global references so native code can hold references to Java objects.

### 6.1. Local references

Local references are typically valid only within a native method invocation and reclaimed by the JVM when the native method exits. However, if a native method runs long and creates many local references inside a large loop, reference counts can grow substantially before the method returns.

You can delete local references early with DeleteLocalRef or use PushLocalFrame/PopLocalFrame to manage a group of references:

    for (int i = 0; i < count; i++) {
        jobject item = createJavaObject(env, i);
        processObject(env, item);
        env->DeleteLocalRef(item);
    }

This is especially important in native methods processing thousands or millions of elements.

### 6.2. Global references

Global references keep Java objects alive across multiple native method invocations. They must be freed with DeleteGlobalRef when no longer needed.

If a library creates global references for callbacks, listeners, or caches and forgets to delete them, those Java objects and the entire object graph they retain cannot be reclaimed by GC. This is a form of retention caused by JNI even when native allocations themselves are not directly large.

### 6.3. Weak global references

Weak global references do not keep objects alive like ordinary global references. Native code must check whether the object still exists before using it and must not treat a weak reference as the object's owner.

Use weak global references when caches or callbacks do not need to keep objects alive long-term, while handling cases where the object has already been GC'd.

### 6.4. Pending Java exceptions

A JNI call can raise a Java exception. Native code must check exception status and handle it properly. While a Java exception is pending, many subsequent JNI calls cannot execute normally.

Use ExceptionCheck or ExceptionOccurred per the API, then return to Java or handle the exception deliberately. Never ignore an exception and continue operating on potentially invalid objects or handles.

## 7. Native threads and stack overhead

Native libraries can create their own threads for background processing, connection management, compression, decoding, or callbacks. These threads still belong to the process and consume native stacks along with other resources.

### 7.1. Threads created from Java vs. threads created from native code

If Java creates a thread and invokes a native method, the JVM already manages that thread. Native code receives the corresponding JNIEnv during the call.

If a C/C++ library creates its own thread and wants to invoke JNI, that thread must attach to the JVM before using JNI, and then detach when finished per contract.

Several rules:

- JNIEnv is thread-specific; never share a JNIEnv pointer across threads.
- Native-created threads must call AttachCurrentThread or the corresponding API before invoking JNI.
- Threads must call DetachCurrentThread when finished if manually attached.
- Do not detach JVM-managed threads originating from Java code.
- Global references used for callbacks must be freed when the callback finishes or is cancelled.

### 7.2. Thread stacks and thread count

Each native thread typically needs its own stack and metadata. If a library spawns too many threads, the process memory footprint can climb even when the Java thread count stays unchanged.

Some libraries also spawn internal worker pools. If an application runs many replicas or each request initializes a native context spawning extra threads, total threads can multiply rapidly.

Monitor:

- Total process thread count.
- Java thread count versus native thread count if distinguishable.
- Thread stack size and virtual memory.
- Per-thread CPU usage.
- Threads created by each library.
- Whether threads remain alive after a context closes.

Configure native worker counts according to CPU quota and actual concurrency. Do not let each request spawn a separate group of threads when a shared pool can serve the workload.

## 8. Callbacks from native to Java and asynchronous lifetimes

Some native libraries invoke Java callbacks when work finishes or events occur. Callbacks may be invoked from native-created threads, requiring proper thread attachment and reference lifetime management.

### 8.1. Retaining callback objects

If native code needs to call back into Java after the initial native method has returned, it usually must hold a global reference to the callback object. When registering a callback, provide an unregister/cancel API and release the global reference once the callback will no longer be invoked.

Do not keep callbacks indefinitely in a global map after a request or session ends. If a callback is tied to a task, cleanup must run when the task completes, fails, or is cancelled.

### 8.2. Never invoke callbacks after the owner has closed

A race can occur between a callback and close:

1. A native worker prepares to invoke the callback.
2. The Java owner calls close and frees the native context.
3. The native worker continues using the destroyed callback or context.

A lifecycle synchronization mechanism is required: stop dispatching new callbacks, wait for in-flight callbacks to finish, and only then destroy the context and delete global references. Never just clear the reference in Java while ignoring a native thread still using it.

### 8.3. Native cancellation does not automatically follow Java interrupts

Thread.interrupt() does not automatically stop a native function blocked inside a library. Dedicated cancellation APIs, native timeouts, closing handles to wake I/O, or library-supported stop mechanisms are needed.

If a native operation can run for a long time, the Java API should provide a deadline/cancel handle. When a caller times out, the owner must know whether the native operation genuinely stopped or is still holding buffers, threads, and handles.

## 9. Exceptions, native errors, and process safety

Java exceptions and native errors follow different models.

### 9.1. Translating native errors into Java exceptions

JNI code should detect errors from native libraries and translate them into appropriate exceptions, such as IOException, IllegalStateException, or specialized exceptions. Never let error codes go ignored and return invalid objects.

If native code throws a C++ exception, catch it inside the native boundary and convert it into a Java exception or error code. Never let C++ exceptions cross the JNI boundary.

### 9.2. Segmentation faults and memory corruption

Bugs such as use-after-free, buffer overflows, double-free, or invalid pointer dereferences can crash the entire JVM process. Unlike Java exceptions, native faults cannot be safely caught at the application layer.

Symptoms may include:

- Unexpected process termination.
- Appearance of an hs_err_pid file.
- Creation of a core dump or crash dump.
- Logs reporting SIGSEGV, SIGBUS, or corresponding native signals.
- Crash stack traces pointing to a native library or JNI method.

When encountering failures, preserve the JVM version, OS/architecture, library version, JVM flags, and appropriate crash dumps. Native crashes must be investigated using symbols and debug information matching the exact binary.

### 9.3. Checking JNI in test environments

HotSpot provides the -Xcheck:jni option to catch certain JNI usage errors such as invalid references, invalid arguments, or calling APIs from the wrong thread. This option has overhead and fits development/test environments or controlled verification runs.

For native code owned by the application team, use AddressSanitizer, UndefinedBehaviorSanitizer, Valgrind, or corresponding compiler/platform tools to locate memory errors. Only use tools compatible with the OS, toolchain, and how the library is built.

## 10. CPU costs of JNI and native libraries

Native code can outperform Java when using optimized algorithms, SIMD, specialized libraries, or OS APIs. However, total cost is not solely execution time inside the native function.

A call can consume:

- Java/native transition overhead.
- Type and encoding conversions.
- Copying input/output data.
- Temporary buffer allocations.
- Synchronization between Java threads and native threads.
- Repeated callbacks across the boundary.
- Handle and lifecycle management overhead.

If native code processes large data in one call, boundary overhead may be small relative to the work. If it processes only a few bytes per call and is invoked very frequently, overhead can dominate latency.

### 10.1. Benchmarking the actual path

When comparing Java and JNI, measure:

1. Time of the pure-Java algorithm.
2. Native computation time once data is already in native memory.
3. Total time including marshalling/copying and the JNI boundary.
4. Allocations and memory footprint of both approaches.
5. Throughput and tail latency under realistic concurrency.
6. Process and container CPU usage.

Never benchmark only the native function and conclude the whole application will be faster. Measure input/output data handling, conversions, allocations, and synchronization too.

### 10.2. Batching, reuse, and reducing copies

Ways to cut costs:

- Combine many small operations into a single batch call.
- Use buffers with clear lifetimes for reuse.
- Avoid passing Strings/arrays back and forth repeatedly.
- Pass only data the native code genuinely needs.
- Avoid cross-boundary callbacks inside hot loops.
- Reduce synchronization between Java threads and native workers.
- Use direct buffers when appropriate and measured to be beneficial.

Optimization must be profile-driven. Do not add a native layer merely on the expectation that C code is always faster than Java.

## 11. Memory budgeting for JNI and native libraries

Heap max only caps the Java heap, not the entire process. Allocate dedicated budget for native allocations, direct memory, thread stacks, and memory-mapped regions.

Illustrative example with a 2 GiB container memory limit:

| Item | Planned Budget |
|---|---:|
| Java heap max | 768 MiB |
| Metaspace | 128 MiB |
| Code cache | 64 MiB |
| Thread stacks | 128 MiB |
| Direct buffers | 192 MiB |
| JNI and native library allocations | 256 MiB |
| Mapped/shared/runtime overhead | 128 MiB |
| Safety headroom | 256 MiB |
| **Planned total** | **1,920 MiB** |
| Remaining unallocated | 128 MiB |

This is a planning example, not a default configuration. Real values must be measured against workload, thread counts, native libraries, and container limits. Not every item can be bounded by a single JVM flag.

### 11.1. Native budgets require an owner

For each native library, determine:

- Does the native library have internal caches or arenas?
- How much memory does each context/handle consume?
- Does each request create a new native context?
- Is there a cap on concurrent contexts, buffers, or native workers?
- Does the destroy API release all memory and threads?
- Does the memory allocator retain arenas after free?
- Are metrics available to measure native allocations or live handle counts?

If the library exposes no metrics, use appropriate profilers or instrumentation. Never assume native allocations are bounded simply because they are off-heap.

### 11.2. Calculating totals across replicas

If each replica has a maximum native budget of 256 MiB and the system runs 12 replicas, system-wide native memory consumption can reach 3 GiB, excluding other components.

Multiply budgets by max replica count and consider autoscaling. Also account for native threads, connections, and caches created per instance.

### 11.3. Setting limits for each memory type

You can use:

- Heap max to cap the Java heap.
- MaxDirectMemorySize to cap direct buffers per JVM-supported behavior.
- Thread/concurrency limits to control stacks and native contexts.
- Pool sizes to cap concurrent handles or contexts.
- Library-specific configuration to bound caches, workers, or allocators.
- Container memory limit as the final boundary for the process group.

The container limit is the last line of defense, not a substitute for internal budgeting. Relying solely on container kills can terminate the application abruptly before cleanup or controlled error responses.

## 12. Measuring native memory and reconciling RSS/PSS

### 12.1. Native Memory Tracking (NMT)

HotSpot includes Native Memory Tracking to monitor several native memory categories managed by the JVM. Enable it at startup:

    -XX:NativeMemoryTracking=summary

Or detail level:

    -XX:NativeMemoryTracking=detail

Then use jcmd:

    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> VM.native_memory baseline
    jcmd <pid> VM.native_memory summary.diff scale=MB

NMT is helpful for observing regions such as Java Heap, Class, Thread, Code, GC, and other JVM regions depending on version. NMT has overhead and must be enabled at JVM startup.

**Important limitation:** NMT is not guaranteed to track every malloc/new executed directly inside third-party libraries. A native library may allocate via its own allocator or call malloc directly without passing through HotSpot's tracking mechanism. Therefore, NMT does not replace OS or allocator native allocation tools.

### 12.2. RSS and PSS

On Linux:

- **RSS (Resident Set Size):** resident memory pages of the process. Shared pages can be counted in multiple processes' RSS.
- **PSS (Proportional Set Size):** apportions shared pages proportionally across processes sharing them.
- **Virtual size:** mapped or reserved virtual address space; not synonymous with occupying physical RAM.

Inspect using tools such as:

    ps -o pid,rss,vsz,nlwp,cmd -p <pid>
    pmap -x <pid>
    cat /proc/<pid>/smaps_rollup

RSS growth can come from heap, native malloc, direct buffers, thread stacks, mapped files, or shared library pages. PSS clarifies shared memory, yet still must be cross-referenced against cgroups.

### 12.3. Container memory and cgroups

In Linux cgroup v2, inspect files such as:

    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.stat
    cat /sys/fs/cgroup/memory.events

These files report memory usage, limits, accounting breakdown, and events such as OOM per cgroup. Actual paths depend on the runtime and mount namespace.

Cgroup memory can include anonymous memory, file-backed memory, and certain types of kernel memory. Do not mechanically sum individual process RSS values to derive memory.current; shared pages and accounting can make results differ.

On Windows, use Process Explorer, VMMap, and Performance Monitor to inspect working set, private bytes, mapped files, and threads. Choose tools matching the production OS, not only developer workstations.

### 12.4. Reconciling measurement sources

| Measurement Source | Reflects | Limitations |
|---|---|---|
| Heap metrics/JMX | Java heap used, committed, max | Does not cover native allocations |
| NMT | Several native memory categories managed by HotSpot | Does not cover every external library allocator |
| RSS | Resident pages of the process | Shared pages can be double-counted when summing across processes |
| PSS | Proportional share of shared pages | Does not replace cgroup accounting |
| cgroup memory.current | Memory charge of the container/cgroup | Does not always match sum of process RSS |
| Native allocator profiler | Allocations/frees of instrumented allocators | Requires matching allocator and may carry overhead |

## 13. Diagnosing native memory leaks

A native memory leak occurs when memory is allocated yet never released, or references/handles prevent resources from being reclaimed. It can occur even when Java heap after GC stays steady.

Symptoms:

- RSS or cgroup memory grows over time.
- Post-GC heap used remains relatively stable.
- NMT may show certain JVM categories rising, or fail to explain the growth.
- Native thread or native handle counts rise.
- Application fails native memory allocations or gets OOM killed by the container.
- Process restarts temporarily reduce memory usage.

### 13.1. Investigation workflow

1. Capture a baseline of heap, RSS/PSS, cgroup memory, and thread count.
2. Enable NMT if possible on the next startup.
3. Capture an NMT baseline and diffs across time windows.
4. Compare post-GC heap with RSS and cgroup memory.
5. Inspect direct buffer count/capacity.
6. Inspect native thread counts, file/socket handles, and native contexts.
7. Use a native allocator profiler or OS tools if NMT does not explain the growth.
8. Audit code paths creating handles, buffers, callbacks, and global references.
9. Check all branches: success, exception, timeout, cancellation, and shutdown.
10. Repeat a similar workload after fixing to verify memory growth no longer climbs continuously.

### 13.2. Distinguishing leaks from allocator retention

After free, an allocator may retain memory in arenas for reuse instead of returning it to the OS immediately. RSS may stay elevated even though the application no longer holds those allocations.

To distinguish:

- Track allocated/in-use bytes if exposed by the allocator.
- Compare heap/native allocation profilers against RSS.
- Check live context/handle counts.
- Observe whether memory usage plateaus after warm-up or grows continuously.
- Evaluate allocator behavior when workload subsides.

Do not call it a leak solely because RSS fails to drop right after free. Check whether memory is kept by the allocator for reuse or allocations remain unreleased.

## 14. Common JNI and native library integration mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Forgetting free/destroy | Native memory leak | AutoCloseable wrappers and clear ownership |
| Double free | Heap corruption or crash | Handle state, idempotent close, and lifetime synchronization |
| Using pointer after release | Use-after-free, crash, or corrupted data | Bound pointer lifetime and wait for consumers |
| Forgetting ReleaseByteArrayElements | Retains pointers/copies or breaks data sync | Pair acquire/release on every branch |
| Forgetting DeleteGlobalRef | Keeps Java objects alive unintentionally | Unregister callbacks and delete global references |
| Accumulating local references in loops | Increases reference/native bookkeeping pressure | DeleteLocalRef or local frames |
| Sharing JNIEnv across threads | JNI misuse, crash, or undefined behavior | Obtain thread-local JNIEnv after attach per thread |
| Native thread not detaching | Retains thread/JVM resources | Detach when thread finishes per contract |
| C++ exception crossing JNI boundary | Undefined behavior or termination | Catch and translate into Java exception/error |
| Ignoring pending Java exceptions | Subsequent JNI calls fail or misbehave | Check and handle pending exceptions |
| Native call blocking indefinitely | Holds threads, buffers, and handles | Timeout/cancel APIs at the native layer |
| ABI/library mismatch | UnsatisfiedLinkError or crash | Verify OS, architecture, ABI, and dependencies |

## 15. Library loading management and runtime compatibility

Native libraries depend on OS, CPU architecture, ABI, compiler/runtime versions, and dependent libraries. A binary built for Linux x86-64 cannot run directly on Windows or ARM64.

### 15.1. Loading libraries

Java typically loads libraries via System.loadLibrary or System.load. Identify:

- Actual library path.
- Binary version.
- Architecture and ABI.
- Native dependencies required on the host.
- Class loader mechanism and where the library is loaded.
- How binaries are updated or rolled back.

Errors can appear when libraries are missing, symbols are absent, or dependencies are incompatible. Inspect UnsatisfiedLinkError messages and binary dependency trees.

### 15.2. Library-level vs. request-level lifecycles

Libraries are usually loaded at application/class-loader scope, whereas native contexts may be created per request, session, or worker. Avoid loading/unloading libraries per request without a clear reason.

Distinguish:

- Library loaded: library code is loaded into the process.
- Native context created: a specific instance/resource managed by the library.
- Operation running: a processing step using the context.
- Context destroyed: instance resources are freed.
- Library unloaded: library code is unloaded per runtime/class loader mechanisms, if conditions permit.

Do not rely on JNI_OnUnload to clean up per-request resources. Library unload timing is not a deterministic lifecycle event for individual operations.

## 16. Designing safe native integration

A solid design keeps boundaries narrow and ownership contracts explicit.

### 16.1. Wrap native APIs in a Java facade

Do not let many modules call native methods directly. Create a Java facade responsible for:

- Validating inputs and bounding sizes.
- Creating native contexts.
- Converting data.
- Applying timeouts/cancellation if supported.
- Translating native errors into Java exceptions.
- Closing native handles on time.
- Recording metrics for duration, allocations, and resource counts.

A facade keeps business code insulated from malloc/free, JNIEnv, or native handle details.

### 16.2. Bound concurrency

A native library may not be thread-safe or may use global caches/allocators. Read documentation and test thread safety.

If a library has limits on contexts or native workers, use semaphores or pools to cap concurrency. Do not spawn unbounded native contexts proportional to concurrent requests.

### 16.3. Keep native call durations controllable

Long native calls can tie up Java workers, direct buffers, and native handles. Define:

- Maximum processing time.
- How to timeout or cancel.
- How to wake native I/O or workers.
- Which resources must close on cancellation.
- Whether native calls can end in an unsafe state.

If a library does not support cancellation, isolating work in a separate process may be needed to contain crashes or hung calls. This is an architectural trade-off carrying IPC and operational overhead, used only when reliability requirements demand it.

### 16.4. Consider the Foreign Function & Memory API

Modern JDKs offer the Foreign Function & Memory API (FFM) to invoke native functions and manage off-heap memory with abstractions like MemorySegment and Arena. This API can express lifetimes and scopes more clearly for certain new integrations.

FFM does not automatically eliminate native overhead, ABI risks, or library bugs. Check target JDK version, library support, and real benchmarks. For existing libraries already using JNI, there is no need to migrate solely to chase newer technology.

## 17. Testing, observability, and operations

Native integration requires testing both performance and lifecycle.

### 17.1. Lifecycle testing

Write tests for:

- Normal context creation and closing.
- Failure during partial initialization.
- Exceptions during native operations.
- Timeouts or cancellations while a native call is running.
- Closing twice.
- Closing while an operation is using the handle.
- Callbacks arriving concurrently with close.
- Native threads stopping and detaching.
- Repeatedly creating/destroying many contexts.
- Application shutdown while native resources remain.

After each test, check whether handle counts, threads, native allocations, and memory usage return to reasonable baseline levels.

### 17.2. Stress and soak testing

Stress tests raise concurrency to expose limits and races. Soak tests run long enough to detect gradual native memory growth or retained threads.

In these tests, record:

- Heap used/after GC.
- Direct memory.
- RSS/PSS and cgroup memory.
- Native allocated/in-use bytes if available.
- Thread counts and native worker counts.
- CPU time and latency of native calls.
- Open native handle/context counts.

A single short passing run does not prove the absence of native leaks.

### 17.3. Monitoring per library

If a process uses multiple native libraries, tag metrics by library or owning component. For instance, separate native context counts, buffer bytes, worker threads, and operation durations per library.

If all native allocations are tracked only at process level, pinpointing the component causing growth is difficult. Instrument the Java facade or resource management API to record counts and lifetimes.

## 18. JNI and native library review checklist

Before deploying a native integration to production, verify:

- Native library, OS, architecture, ABI, and dependency versions are compatible.
- Every native allocation has a matching release API.
- Ownership of handles, buffers, and contexts is clearly documented.
- Java facades implement AutoCloseable for resources with deterministic lifetimes.
- close() is protected against double-free and races with in-flight operations.
- All array element pointers are released with the right mode on every branch.
- Critical array sections are brief and perform no I/O or waiting.
- Direct buffers have limits and clear lifetimes.
- Global references are deleted when callbacks/listeners finish.
- Local references inside large loops are freed or grouped in frames.
- JNIEnv is never shared across threads.
- Native-created threads are properly attached and detached.
- C++ exceptions never cross the JNI boundary.
- Pending Java exceptions are checked.
- Blocking native calls have timeouts/cancellation or operational limits.
- Native worker/context concurrency is bounded.
- Heap max is not treated as the whole-process limit.
- Separate budgets exist for native allocations, direct buffers, and thread stacks.
- NMT is used within its actual scope and not treated as tracking every malloc.
- RSS/PSS are reconciled against cgroup memory.
- Leak, stress, soak, shutdown tests, and native crash diagnostics are in place.
- Component/library-level metrics exist to identify the owner when memory grows.

JNI and native libraries expand the JVM's capabilities while also expanding the scope of resources an application must manage. Account for boundary crossing, copying, and synchronization alongside CPU; account for native allocations, direct buffers, thread stacks, and mappings in the memory budget; and bind each handle to an owner responsible for closing it. When these lifetimes and limits are explicitly measured, applications can leverage native code while keeping memory footprint, latency, and process stability under control.
