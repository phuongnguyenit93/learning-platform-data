# Java 11+ — Heap Profiling: Allocation Sampling via JVMTI

## 1. Why Sample Allocations on the Java Heap?

When a Java application uses a lot of memory or puts pressure on the Garbage Collector (GC), the key question is not only **how many bytes the heap is currently holding**, but also **which locations are continuously creating new objects**. Allocating very rapidly even with short-lived objects can increase GC frequency, memory bandwidth, and latency; conversely, a memory leak can come from a modest amount of allocation that is retained for too long.

**Heap allocation profiling** helps answer:

- Which object/array types are frequently created?
- Which threads create many objects, and which stacks are likely the allocation sources?
- Which code paths create many bytes over a time interval?
- Does a change after optimization reduce **allocation pressure**?
- Are the sampled numbers statistically reliable yet, and is the profiler's impact acceptable?

Starting in **Java 11**, **JEP 331 — Low-Overhead Heap Profiling** introduces a mechanism for **sampling object allocations on the Java heap via JVMTI (JVM Tool Interface)**. This is a native capability for agents/profilers and **is still defined in the JVMTI of modern JDKs**.

Key point to remember:

> **JVMTI sampled allocation does not count every object by default.** It generates callbacks based on an **average allocated-byte interval per thread**. The observed events are **samples**, not a full heap census or direct proof of a memory leak.

This lesson follows the flow: **JVMTI specification → capability/callback → sampling interval → native agent → Java workload → reading results statistically → safety and operations**. The Java examples are compiled and run with Java 11 APIs; the native agent must be compiled with the C++ compiler corresponding to the operating system.

## 2. Where Does JVMTI Sit in the Java Architecture?

**JVMTI** is a native interface in the JVM for debuggers, profilers, and monitoring agents. Unlike a typical Java library, a JVMTI agent is usually a native library (Linux `.so`, Windows `.dll`, macOS `.dylib`) loaded **into the JVM process itself**.

```text
                       Java application (JDK 11+)
                 +---------------------------------+
                 | Thread A: new byte[4096]        |
                 | Thread B: new byte[4096]        |
                 |     Allocation / GC / heap      |
                 +------------------+--------------+
                                    |
                              JVM / HotSpot
                                    |
                       JVM TI heap sampling engine
                       per-thread allocation state
                                    |
                  after sampled allocation completes
                                    v
          JVMTI_EVENT_SAMPLED_OBJECT_ALLOC callback
                         native agent .so/.dll
                                    |
                         counters / metadata
                                    |
                         profiling report
```

The agent is loaded at JVM startup using:

```bash
java -agentpath:/absolute/path/to/libsample_alloc_agent.so AllocationWorkload
```

The path is illustrative for Linux; in the hands-on exercise in Section 7 there are corresponding build/load instructions. **`-agentpath` is the option for loading a native library**, not `-javaagent` from the Java Instrumentation API. A regular Java `.jar` file cannot register `SampledObjectAlloc` merely by setting a `Premain-Class` manifest entry.

JVM TI has other capabilities such as inspecting threads/stacks and tracking GC and the heap, but this lesson is limited to **allocation sampling**. You neither need nor ought to enable every event/capability just to identify allocation hotspots.

## 3. Core API of JEP 331

Java 11 JVMTI provides the following components:

| Component | Function | Notes |
| --- | --- | --- |
| `can_generate_sampled_object_alloc_events` | **Optional capability** allowing sampled allocation events to be generated. | The agent must request the capability via `AddCapabilities` and should check `GetPotentialCapabilities`; a JVM/provider may not support it. |
| `SetHeapSamplingInterval(jint)` | Sets the **average sampling interval in bytes**. | Called in the **OnLoad or live phase**, **not callback-safe**; a negative value is an error. |
| `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` | Event type numbered **86** (per the specification). | **Sent in the live phase**; must be enabled via `SetEventNotificationMode`. |
| `jvmtiEventCallbacks.SampledObjectAlloc` | Callback pointer supplied by the native agent. | Registered using `SetEventCallbacks`. |
| `jvmtiEventSampledObjectAlloc` | Callback prototype receiving thread, object, class, and size. | The event is emitted **after the sampled allocation completes**. |
| `Agent_OnLoad` | Agent entry point when the JVM loads the native library at startup. | Obtains `jvmtiEnv`, requests the capability, configures the callback/sampling, and enables the event. |
| `Agent_OnUnload` | Agent hook when the JVM exits/unloads. | Can print a summary report; not guaranteed to run after a crash/forced kill. |

Prototype in the JVMTI documentation:

```cpp
void JNICALL SampledObjectAlloc(
    jvmtiEnv* jvmti_env,
    JNIEnv* jni_env,
    jthread thread,
    jobject object,
    jclass object_klass,
    jlong size);
```

Explanation of parameters:

- `jvmti_env`: the agent's JVMTI environment for querying the JVM according to API rules.
- `jni_env`: the JNI environment of the thread currently in the callback; do **not** use a `JNIEnv*` from another thread.
- `thread`: the Java thread whose allocation was sampled.
- `object`: a JNI local reference to the created object; do **not** retain the raw `jobject` across callbacks without understanding the reference lifecycle.
- `object_klass`: a JNI local reference to the object's class, used to identify the type.
- `size`: the size of the **sampled object**, in bytes, following `GetObjectSize` rules. It is **not** the total bytes allocated since the previous sample.

An in-depth analysis agent may call `GetStackTrace` to learn the executing code path and `GetClassSignature` to identify the class, but querying/symbolization operations inside the callback increase overhead. The demo in Section 6 intentionally uses only atomic counters, avoiding printing logs, allocating memory, or retaining objects on every allocation sample.

## 4. How Does the Sampling Mechanism Actually Work?

According to Java 11 JVMTI:

- By default, the **sampling interval** is approximately **512 KiB = 524,288 bytes**.
- Each thread has state tracking the amount of bytes allocated since the previous sample.
- The sampler uses a **semi-random/pseudo-random** mechanism to avoid bias caused by a periodically repeating allocation pattern.
- An event occurs **on average** after roughly `sampling_interval` bytes allocated on **that thread**.
- It does **not** mean there is a callback after every exact 512 KiB, nor that each callback represents a 512 KiB object.
- Changing the interval takes time for the sampler state to take effect; allocations immediately following the configuration command may not yet fully reflect the new interval.

### 4.1. Choosing an Interval Based on Detail and Cost

| Interval | Meaning | Trade-off |
| --- | --- | --- |
| `512 * 1024` | Samples on average every **512 KiB/thread**. | Good starting baseline for evaluation; not a guaranteed event count. |
| `1024 * 1024` | On average every **1 MiB/thread**. | Fewer callbacks, lower overhead, but may miss smaller allocation hotspots. |
| `64 * 1024` | On average every **64 KiB/thread**. | More samples, increasing resolution and callback cost. |
| `1024` | On average every **1 KiB/thread**. | Can create very high overhead; do not choose arbitrarily in production. |
| `0` | After the setting takes effect, requests an event for **every allocation supported by the system**. | No longer low-overhead sampling; use only when strictly necessary and controlled. |
| Negative value | Invalid. | `JVMTI_ERROR_ILLEGAL_ARGUMENT`. |

`SetHeapSamplingInterval` does not accept percentages, events/second, milliseconds, or object counts. **The parameter is in bytes** and has type `jint`; do not pass a value exceeding the integer range. The specification requires calling it when the agent **already possesses the capability** `can_generate_sampled_object_alloc_events`, otherwise it may return `JVMTI_ERROR_MUST_POSSESS_CAPABILITY`.

Example setting via the native API:

```cpp
// Illustrative code in Agent_OnLoad, once jvmtiEnv* jvmti has been obtained
// and the corresponding capability has been requested.
jvmtiError err = jvmti->SetHeapSamplingInterval(512 * 1024);
if (err != JVMTI_ERROR_NONE) {
    // Fail closed / report error from the profiling tool.
}
```

**Do not call `SetHeapSamplingInterval` inside the sampling callback.** Per the specification, this function is **not callback-safe**. Configure it at startup or at a valid control point managed by the agent.

### 4.2. Sampling Does Not Mean "Every Nth Object"

Suppose a thread uniformly creates 4 KiB arrays and sets an interval of 512 KiB. The intuition of "one event every 128 arrays" is only an **expected-value approximation** (`512 KiB / 4 KiB = 128`), not a fixed schedule. In reality there are object/header/alignment overheads, other allocations on the same thread, sampler randomness, and provider details.

Nor can you deduce that `sampled_event_count * 512KiB` yields the exact total bytes of the process. That number can serve as **a rough estimate** under an appropriate sampling model, but it is not an exact measurement directly comparable to heap size or GC metrics.

## 5. Distinguishing Sampled Allocation from Other Heap Tools

| Mechanism | What Is It Measuring? | When Is It Appropriate? |
| --- | --- | --- |
| **JVMTI `SampledObjectAlloc`** | A subset of allocation events **sampled** by allocated byte volume; callback has thread/class/object/size. | Finding object creation sources, allocation pressure, and stack hotspots with controlled overhead. |
| **JVMTI `VMObjectAlloc`** | A subset of allocations performed directly by the VM in specific cases per the spec, **not every `new` bytecode**. | Analyzing allocations created directly by the VM; **does not replace `SampledObjectAlloc`**. |
| **Heap dump** | Snapshot of **live** objects and references at the time of the dump. | Retained heap, dominator tree, suspected leaks; can be resource-intensive and sensitive. |
| **Live-object/retention profiling** | Tracks sampled objects surviving after GC, sometimes using **weak references** and lifetimes. | Finding allocation sites with long-lived objects, but requires separate mechanisms beyond the basic callback. |
| **JFR allocation events** | Allocation event types supported by a specific JFR/JDK version. | Analyzing with `jfr`/JDK Mission Control; **event types and semantics depend on the JDK**. |
| **GC/heap metrics** | Occupancy, GC count/pause, throughput, committed/reserved memory. | Analyzing GC consequences and heap pressure; does not itself pinpoint allocation stacks. |
| **CPU profiling** | Samples where the CPU is executing or CPU-related metrics. | Finding CPU-intensive code; does not imply that code allocates heavily. |

**Java 11 note:** do not assume `jdk.ObjectAllocationSample` exists in Java 11 JFR simply because modern JDK documentation mentions this event. JFR allocation event names and support mechanisms vary by JDK version. **JVMTI `SampledObjectAlloc`, specified since Java 11**, is the focus of this lesson, separate from JFR event names.

### Why Is `VMObjectAlloc` Not the Same as `SampledObjectAlloc`?

According to the JVMTI documentation, `VMObjectAlloc` primarily relates to allocations performed directly by the JVM; objects created by `new`/`newarray` in regular bytecode are generally **not** covered by this event. `SampledObjectAlloc` was added to observe **Java heap allocations in general**, including allocations from bytecode, JNI, or the VM, according to the provider's sampling semantics.

Therefore, an agent that registers **only `VMObjectAlloc`** and sees very few events cannot conclude that Java code allocates little. Choose the event that matches the analytical question.

## 6. Sample JVMTI Native Agent: Counting Callbacks Without Retaining Objects

JVMTI is not a Java SE class API. To receive `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` in your program, you need a **native agent**. The code below uses **C++11** and the **`jni.h`/`jvmti.h`** headers from the JDK.

The design is intentionally minimal:

- Uses `JVMTI_VERSION_11` when obtaining the environment.
- Checks `GetPotentialCapabilities` and requests `can_generate_sampled_object_alloc_events`.
- Registers the `SampledObjectAlloc` callback.
- Sets a 512 KiB sampling interval.
- Enables `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`.
- The callback only increments **two `std::atomic` variables**, without logging per object, retaining JNI references, or adding significant allocations.
- On normal unload, prints **the sample count and the sum of sizes of the sampled objects**.

**Important:** this native counter does not measure retained heap and does **not** estimate total allocation bytes. It only counts observed callback events and sums the sizes **of the sampled objects**.

Save as **`sample_alloc_agent.cpp`**:

```cpp
#include <jni.h>
#include <jvmti.h>

#include <atomic>
#include <cstdio>
#include <cstring>

static std::atomic<unsigned long long> g_samples(0);
static std::atomic<unsigned long long> g_sampled_object_bytes(0);

static void JNICALL on_sample(
        jvmtiEnv* jvmti,
        JNIEnv* jni,
        jthread thread,
        jobject object,
        jclass object_class,
        jlong size) {
    (void) jvmti;
    (void) jni;
    (void) thread;
    (void) object;
    (void) object_class;

    // Only constant-time atomic operations. No logging or JNI object retention.
    g_samples.fetch_add(1, std::memory_order_relaxed);
    if (size > 0) {
        g_sampled_object_bytes.fetch_add(
                static_cast<unsigned long long>(size),
                std::memory_order_relaxed);
    }
}

static jint fail(const char* stage, jint code) {
    std::fprintf(stderr, "JVMTI failed at %s: code=%d\n", stage, code);
    return JNI_ERR;
}

extern "C" JNIEXPORT jint JNICALL Agent_OnLoad(
        JavaVM* vm, char* options, void* reserved) {
    (void) options;
    (void) reserved;

    jvmtiEnv* jvmti = nullptr;
    jint status = vm->GetEnv(
            reinterpret_cast<void**>(&jvmti), JVMTI_VERSION_11);
    if (status != JNI_OK || jvmti == nullptr) {
        return fail("GetEnv", status);
    }

    jvmtiCapabilities available = {};
    jvmtiError err = jvmti->GetPotentialCapabilities(&available);
    if (err != JVMTI_ERROR_NONE) {
        return fail("GetPotentialCapabilities", err);
    }
    if (!available.can_generate_sampled_object_alloc_events) {
        return fail("sampled allocation capability unavailable",
                    JVMTI_ERROR_NOT_AVAILABLE);
    }

    jvmtiCapabilities requested = {};
    requested.can_generate_sampled_object_alloc_events = 1;
    err = jvmti->AddCapabilities(&requested);
    if (err != JVMTI_ERROR_NONE) {
        return fail("AddCapabilities", err);
    }

    jvmtiEventCallbacks callbacks = {};
    callbacks.SampledObjectAlloc = &on_sample;
    err = jvmti->SetEventCallbacks(
            &callbacks, static_cast<jint>(sizeof(callbacks)));
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetEventCallbacks", err);
    }

    err = jvmti->SetHeapSamplingInterval(512 * 1024);
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetHeapSamplingInterval", err);
    }

    err = jvmti->SetEventNotificationMode(
            JVMTI_ENABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr);
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetEventNotificationMode", err);
    }

    std::fprintf(stderr, "jvmti-sampling-enabled=true\n");
    return JNI_OK;
}

extern "C" JNIEXPORT void JNICALL Agent_OnUnload(JavaVM* vm) {
    (void) vm;

    std::fprintf(stderr, "sampled-events=%llu\n",
                 g_samples.load(std::memory_order_relaxed));
    std::fprintf(stderr, "sampled-object-size-sum=%llu\n",
                 g_sampled_object_bytes.load(std::memory_order_relaxed));
}
```

### 6.1. Why Does the Callback Not Access `object`?

The two parameters `object` and `object_class` are **JNI local references** whose lifetimes are tied to the callback. Do not store a `jobject` in a global native vector and use it on another thread or after the callback returns — the reference may no longer be valid. If object lifetime tracking is needed, a dedicated profiler can create **weak global references** and manage them properly, releasing them when done. Doing that incorrectly can create a leak **inside the profiler itself** or interfere with the application's GC lifecycle.

For simple allocation hotspots, retaining the object is unnecessary. The callback should be as lightweight as possible, avoiding:

- `printf` on every event, writing files/JSON, or sending over the network directly on the application thread.
- Triggering a full method/class lookup or stack trace **on every callback** at a very small interval.
- Allocating new objects, calling Java code, causing lock contention, or performing non-reentrant work in the callback.
- Using a plain `long long++` counter across multiple threads (risking a data race); the example uses `std::atomic`.
- Retaining `JNIEnv*` and local `jobject` for later use on another thread.
- Calling `SetHeapSamplingInterval` from the callback, as it is not callback-safe.

**For a production profiler**, bounded buffer design, off-thread batch processing/symbolization, bounded loss handling, and thread-safety error handling must be vetted separately. This example only keeps atomic counters and is not a full sampling profiler with stack aggregation.

### 6.2. Why Are Capabilities and Step-by-Step Error Checking Needed?

JVMTI uses the concept of **optional capabilities**. Not every VM/vendor supports every feature. If `can_generate_sampled_object_alloc_events` is unavailable or cannot be granted, the agent should refuse to start that feature and print a specific reason, **not** silently pretend to be profiling.

Initialization sequence in the example:

```text
Agent_OnLoad
  |
  +-- JavaVM.GetEnv(JVMTI_VERSION_11)
  |
  +-- GetPotentialCapabilities
  |
  +-- AddCapabilities(can_generate_sampled_object_alloc_events)
  |
  +-- SetEventCallbacks(SampledObjectAlloc = on_sample)
  |
  +-- SetHeapSamplingInterval(512 * 1024)
  |
  +-- SetEventNotificationMode(ENABLE, SAMPLED_OBJECT_ALLOC)
  |
  +-- JVMTI receives callbacks during live phase
  |
  +-- Agent_OnUnload: print aggregate counters
```

`SetHeapSamplingInterval` must be called in the **OnLoad or live phase**, not inside the sampling callback itself. Configuring the event with `SetEventNotificationMode` does not replace requesting the capability. `GetEnv` must succeed, and the agent must run on a JVM that actually implements that JVMTI API.

**The native portion requires a toolchain outside `javac`.** The code has been cross-checked against prototypes in `jvmti.h`/Oracle JVMTI 11; native compilation depends on the compiler, OS/JDK headers, and provider. The Java portion in Section 7 has verified run results; **do not treat the native agent's callback count as a deterministic result without running the agent on each platform**.

## 7. Java 11 Program Generating Allocation Load to Test the Agent

A sampler is hard to test if a program only creates a few objects. This example creates a sufficiently large number of objects across **two separate threads**, with a ring buffer retaining a small number of objects to reduce the chance of the JIT completely optimizing away the allocations. Most older arrays become eligible for GC.

Design:

- Each worker creates **20,000 `byte[4096]` arrays**.
- There are **two workers**, totaling **40,000 array allocation iterations**, **163,840,000 bytes** of payload.
- Each worker retains the **last 128 arrays** in a ring and publishes the ring through a **`volatile` reference**.
- The main thread `join`s the two workers and checks the retained result: **256 arrays**, **1,048,576 bytes** of payload.
- These numbers are **loop counts and payload sizes from application code**, not JVMTI sampling counts or total object size on the heap.

Save **`AllocationWorkload.java`**:

```java
public final class AllocationWorkload {
    private static final int PER_THREAD = 20000;
    private static final int ARRAY_BYTES = 4096;
    private static final int RING_SIZE = 128;
    private static volatile Object sinkA;
    private static volatile Object sinkB;

    private static byte[][] allocate() {
        byte[][] ring = new byte[RING_SIZE][];
        for (int i = 0; i < PER_THREAD; i++) {
            byte[] bytes = new byte[ARRAY_BYTES];
            bytes[0] = (byte) i;
            ring[i % RING_SIZE] = bytes;
        }
        return ring;
    }

    public static void main(String[] args) throws InterruptedException {
        Thread a = new Thread(() -> sinkA = allocate(), "allocation-A");
        Thread b = new Thread(() -> sinkB = allocate(), "allocation-B");
        a.start();
        b.start();
        a.join();
        b.join();

        byte[][] retainedA = (byte[][]) sinkA;
        byte[][] retainedB = (byte[][]) sinkB;
        int retained = 0;
        long retainedPayload = 0;
        for (byte[] data : retainedA) {
            if (data != null) {
                retained++;
                retainedPayload += data.length;
            }
        }
        for (byte[] data : retainedB) {
            if (data != null) {
                retained++;
                retainedPayload += data.length;
            }
        }

        System.out.println("workers=2");
        System.out.println("allocation-loops=" + (2 * PER_THREAD));
        System.out.println("payload-bytes=" + (2L * PER_THREAD * ARRAY_BYTES));
        System.out.println("retained-arrays=" + retained);
        System.out.println("retained-payload-bytes=" + retainedPayload);
    }
}
```

### 7.1. Compiling and Running Java Without the Native Agent

Place the file in a separate test directory and use **JDK 11 or newer**:

```bash
javac -encoding UTF-8 --release 11 AllocationWorkload.java
java -Xmx96m AllocationWorkload
```

**Exact verified stdout:**

```text
workers=2
allocation-loops=40000
payload-bytes=163840000
retained-arrays=256
retained-payload-bytes=1048576
```

Explanation:

- `workers=2`: the code creates two Java threads performing the same allocation workload.
- `allocation-loops=40000`: two threads × 20,000 iterations. This is not the sampling callback count.
- `payload-bytes=163840000`: total `40000 × 4096` **requested array data bytes**, excluding object headers/alignment, ring arrays, and thread/runtime allocations.
- `retained-arrays=256`: each worker returns a ring of 128 non-null array elements.
- `retained-payload-bytes=1048576`: `256 × 4096` bytes of payload of the arrays currently retained via the rings. It is **not** the entire retained heap size of the process.

**Do not hardcode `sampled-events` to an example number in stdout.** The pseudo-random sampler, JVM/provider/JIT, startup period, library allocations, and system threads can cause the total callback count to vary between runs.

### 7.2. Building the Native Agent on Linux

Requires a C++ compiler supporting C++11 and the development headers from the JDK:

```bash
# Assumes JAVA_HOME points to the right JDK and you are in the directory with both sources.
g++ -std=c++11 -O2 -fPIC -shared \
  -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" \
  sample_alloc_agent.cpp -o libsample_alloc_agent.so

javac -encoding UTF-8 --release 11 AllocationWorkload.java
java -Xmx96m \
  -agentpath:"$(pwd)/libsample_alloc_agent.so" \
  AllocationWorkload
```

Valid JVM command-line option order: `-Xmx` and `-agentpath` must appear **before** the Java class name.

### 7.3. Building the Native Agent on Windows

Using **Visual Studio Developer Command Prompt** with the MSVC C++ compiler and JDK headers:

```bat
cl /std:c++17 /EHsc /O2 /LD /I"%JAVA_HOME%\include" /I"%JAVA_HOME%\include\win32" sample_alloc_agent.cpp /link /OUT:sample_alloc_agent.dll
javac -encoding UTF-8 --release 11 AllocationWorkload.java
java -Xmx96m "-agentpath:C:\absolute\path\sample_alloc_agent.dll" AllocationWorkload
```

Replace the agent path with the **absolute path** on your machine. In PowerShell, ensure the entire `-agentpath:...` argument is quoted if the path contains spaces. Windows and Linux native binaries differ; do **not** load a `.so` on Windows or a `.dll` on Linux. The C++ build may need the matching target architecture (for example, an x64 agent for an x64 JVM).

**The native build commands here are toolchain-dependent instructions.** Without `g++`/MSVC and headers, you can only run the Java program in Section 7.1 and **cannot yet claim that JVMTI callbacks were executed**. Do not equate `javac` succeeding with the native agent having been built or loaded successfully.

### 7.4. When the Agent Runs Successfully, How Should the Output Be Interpreted?

With the sample native agent, you may see lines like:

```text
jvmti-sampling-enabled=true
...
sampled-events=<actual number of events received>
sampled-object-size-sum=<sum of sizes of sampled objects>
```

The `<...>` placeholders above are **descriptions of output format**, **not test stdout or expected values**. The agent writes to **stderr**, while the Java application prints five deterministic lines to **stdout**. The callback count and size sum depend on actual sampling and must not be fabricated as concrete numbers before running.

- `jvmti-sampling-enabled=true`: `GetEnv`, capability acquisition, callback registration, interval setting, and event enabling all returned success statuses in `Agent_OnLoad`.
- `sampled-events`: the number of times the `SampledObjectAlloc` callback was actually invoked during the JVM's lifetime; it may include samples from threads/allocations outside the workload.
- `sampled-object-size-sum`: the sum of **`size` of only the sampled objects**, typically **much smaller** than the total bytes allocated by the entire JVM. You cannot use a simple division/multiplication to automatically derive retained heap.
- `Agent_OnUnload` may not run if the JVM is killed abruptly, crashes, or the agent fails to load; missing the summary after a crash does **not** mean sampling did not happen.

When running real native tests, capture stdout/stderr separately, check the exit code, measure sample counts across multiple iterations, and compare distributions against the workload. A test asserting "`sampled-events` must equal exactly 312" is inappropriate for statistical sampling.

## 8. Obtaining Allocation Site and Stack Trace Information

The sample agent in Section 6 only **counts**; to build a useful profiler, you need to group by **class, thread, and stack**. The `SampledObjectAlloc` callback already provides `object_klass`, `thread`, and `size`. If call stacks are needed, JVM TI provides **`GetStackTrace`**, though its cost must be carefully designed.

Concept:

```text
SampledObjectAlloc(thread, object_class, size)
       |
       +-- Identify class (GetClassSignature if needed)
       |
       +-- Capture stack (GetStackTrace with frame limit)
       |
       +-- Normalize method/frame IDs
       |
       +-- Write compact record to bounded buffer
       |
       v
Worker/symbolizer analyzes outside callback
       |
       v
Group by allocation site/thread/class
       |
       v
Allocation hotspot chart + confidence intervals
```

An API call snippet illustrating the implementation direction, **not standalone**:

```cpp
// Inside callback with valid jvmtiEnv* jvmti and jthread thread.
jvmtiFrameInfo frames[16];
jint frame_count = 0;
jvmtiError err = jvmti->GetStackTrace(
        thread, 0, 16, frames, &frame_count);
// Handle err; avoid expensive symbolization/logging directly in the callback.
```

Notes:

- Stacks may be incomplete or truncated, depending on the allocation path, inlining, and provider. Do not treat a stack trace as a complete snapshot of every Java source frame.
- `GetClassSignature` returns a string allocated by JVMTI; if called, you must use **`Deallocate`** per the API contract, not `free` like a plain C pointer.
- Do not retain `JNIEnv*` or local `jobject` for use on a background thread.
- Symbolizing `jmethodID`, resolving class/method names, and emitting JSON/logs all incur cost; consider batching and bounded buffers.
- Stacks may contain code paths handling sensitive data. A production profiler must enforce access and retention controls.
- APIs that interact with JNI inside a callback can affect an application thread's pending exception; consult JVMTI **Handling Events** and preserve exception state per the specification.
- If **object lifetime/retained heap** is needed, you must add weak-reference/GC-tracking logic; the allocation callback alone does not prove how long an object stays alive.

## 9. Interpreting Samples: Callback Count Is Not Allocation Count

Suppose we observe a profiler session with `N` sampled callbacks. We need to distinguish **the quantities**:

| Metric | Meaning | Reliability |
| --- | --- | --- |
| `allocation-loops` from Java workload | Number of loop iterations executed by the test program. | Deterministic for the demo code; does not represent the whole JVM. |
| `payload-bytes` | Total length of **`byte[]` contents** requested by code. | Deterministic; excludes object overhead and other objects. |
| `sampled-events` | Number of events delivered by the JVMTI sampler to the agent. | Statistical, depends on interval/JVM/runtime. |
| `sampled-object-size-sum` | Sum of `size` of the objects chosen as samples. | **Not** total allocation bytes for the whole process. |
| `sampling_interval` | Average allocated bytes between samples on **each thread**. | Statistical target, **not** an exact interval. |
| `heap-used-after-GC` | Memory of objects still retained per GC/heap metric. | Different from allocation volume. |
| `retained heap` from heap dump | Object graph currently holding memory. | Requires heap/GC analysis, not directly available from sample callback count. |

### Do Not Misuse Samples to "Prove a Leak"

For example, a loop creating millions of `byte[]` arrays without **retaining references** can cause a **high allocation rate** and frequent GCs, yet not necessarily cause a retained heap leak. Conversely, a slowly growing cache or collection that holds objects indefinitely can cause a leak even with relatively few allocation samples.

A practical analysis plan:

1. Confirm the JVM/agent supports sampling and the event is enabled.
2. Record the interval, measurement duration, throughput, heap/GC settings, and JVM vendor/version.
3. Collect samples over a sufficient duration and workload; avoid inferring from a few rare samples.
4. Group by class/stack/thread, and examine the **distribution** and stability across multiple trials.
5. Correlate with GC pauses, allocation rate counters, heap occupancy, and business traffic.
6. If a leak is suspected, investigate retained objects/paths with a controlled heap dump or live-object profiling.
7. Measure the overhead of the agent itself; take a baseline without the profiler and profile with different intervals.
8. Report statistical uncertainty limits, sampling bias, and uncollected events.

### Estimating Total Allocation Requires Proper Modeling

A profiling tool can use statistical algorithms and weights to estimate allocation pressure from samples. However, you must not simply take `sum(sample.size)` and call it total bytes, or multiply each `sample.size` by `sampling_interval` without a probabilistic basis; doing so easily produces wrong units and bias.

If you use **sample count × mean interval** as a rough estimate of total observed traffic under steady-state conditions, state clearly that it is only an **approximation** (and depends on thread count, warm-up, optimized-away allocations, and sampler/provider behavior). For reports requiring accuracy, use the tool's validated estimator and cross-check against independent counters.

## 10. Optimizing Overhead and Callback Reentrancy

JVMTI callbacks are typically delivered on the **application thread**, without an automatic queue managed by JVMTI. Therefore, callback cost adds directly to running work and can alter application behavior/timing.

| Action in Callback | Potential Impact | Recommendation |
| --- | --- | --- |
| Incrementing atomic counter | Relatively small cost. | Acceptable for demos; high thread contention still causes cache contention. |
| `fprintf` per sample | C runtime I/O and locks, can be very expensive. | Do not print per event in production. |
| Capturing full deep stacks | Stack walking and profiling overhead. | Limit depth; measure on real workloads. |
| Resolving class/method names per sample | Allocation/symbol resolution, long callbacks. | Cache carefully or process outside the callback. |
| Storing global strong JNI refs to objects | Keeps objects alive, distorts GC/heap. | Avoid; use weak refs if building a real retention profiler. |
| Unbounded buffer | Consumes RAM, creates profiler-induced pressure. | Use bounded queue/ring, handle loss/overflow explicitly. |
| Locking a global mutex per sample | Contention with many allocating threads. | Use thread-local structures or sharded counters where needed. |
| Changing interval inside callback | Violates the API's callback-safety requirement. | Set interval at valid points outside the callback. |

**An overly heavy profiler can alter the very system it is measuring.** Thus JEP 331 aims for sufficiently good sampling with low overhead *when properly configured*, not a guarantee of negligible overhead for every interval or callback implementation.

If the feature is configured simultaneously by two agents/profilers, behavior and intervals may interact depending on the JVM/vendor; do not run multiple allocation profilers in parallel and assume they measure independently. Test compatibility and per-agent impact.

## 11. Native Agent Lifecycle and JVM Phases

**`Agent_OnLoad`:** callback when loading the library via `-agentpath` at JVM startup. This is the right place to:

- Call `GetEnv` to obtain `jvmtiEnv*`.
- Check `GetPotentialCapabilities` and call `AddCapabilities`.
- Register `SetEventCallbacks`.
- Call `SetHeapSamplingInterval`.
- Enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` before the workload runs.

**Live phase:** the `SampledObjectAlloc` event is only sent in the live phase; the agent can receive concurrent callbacks as multiple Java threads allocate. Specific runtimes may allow live attachment, but do **not** assume every VM always permits attaching or granting optional capabilities at any time.

**`Agent_OnUnload`:** can print/summarize final totals, but do not rely on this hook as a mandatory mechanism to flush critical data if the process risks being crashed or killed. A production profiler needs an independent snapshot/flush mechanism and proper lifecycle management.

**Stopping the event:** a tool can call `SetEventNotificationMode(JVMTI_DISABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr)` in a valid phase when disabling sampling. Do not tear down callback memory/buffers while callbacks are still running; synchronization and quiescence design must be explicit in a multi-threaded agent.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| JVM fails to load native agent | Wrong `-agentpath`, DLL/so mismatch with OS/architecture, missing dependency, or wrong exported symbol. | Use an **absolute path**, build for matching x64/x86, check runtime loader. |
| `GetEnv` fails | JVMTI version unavailable or VM unsupported. | Check JDK/vendor; do not continue with a null pointer. |
| Capability unavailable | `can_generate_sampled_object_alloc_events` is optional. | Check `GetPotentialCapabilities` and fail clearly. |
| `SetHeapSamplingInterval` returns `MUST_POSSESS_CAPABILITY` | `AddCapabilities` has not succeeded yet. | Request the capability first; check every return code. |
| Negative interval returns `ILLEGAL_ARGUMENT` | Byte count < 0 passed. | Validate configuration before calling. |
| Agent loaded but `sampled-events=0` | Event not enabled, interval too large, workload too short, sampler setting not yet applied, provider/attach restriction, or allocations optimized away. | Verify activation path and sufficient workload; do not conclude "zero allocations". |
| Too many callbacks / high latency | Interval too small, heavy callback work, or logging every sample. | Increase interval, optimize callback, measure overhead. |
| Agent crashes when retaining `jobject` | JNI local reference used beyond its lifetime/thread. | Do not retain local refs; manage weak/global refs properly if needed. |
| Agent causes a heap leak | Profiler retains strong refs or unbounded buffers. | Bound state and release references/buffers. |
| Samples exist but no stacks | Agent only counts without calling `GetStackTrace`, or provider/stack depth limits. | Design stack capture separately and measure cost; do not infer from counts. |
| `sampled-object-size-sum` differs from payload bytes | Two different quantities: one is **sampled objects**, the other is code payload total. | Do not compare using exact equality. |
| Small heap dump despite heavy sampling | Short-lived objects reclaimed by GC. | Distinguish allocation pressure from retained heap. |
| Different runs yield different sample counts | Per-thread pseudo-random sampling and runtime variations. | Collect statistics across multiple runs, state interval/workload, use confidence ranges if appropriate. |
| New agent degrades performance | Profiling overhead/locks/I/O inside callback. | Run baseline, A/B test, and measure overhead. |

### Exceptions/Errors That Should Not Be "Ignored and Continued"

If JVM TI returns `JVMTI_ERROR_MUST_POSSESS_CAPABILITY` or `JVMTI_ERROR_NOT_AVAILABLE`, do not print a report showing sample=0 and describe it as "observed application performing zero allocations." That is an error where **the agent lacked permission or the feature was unavailable**. Tools must distinguish **profiling disabled/failed** from **profiling enabled with zero events collected**.

## 13. Security and Access Control in Profiling

A native JVMTI agent runs **inside the process** and has deep visibility into the JVM. Therefore:

1. **Load only trusted agents** that have been vetted and match the runtime/version.
2. Protect write permissions on `.so`/`.dll` libraries and their containing directories; prevent unauthorized replacement of agents.
3. Never attach or enable an agent on someone else's JVM without authorization; profiling can impact performance and expose data.
4. Allocation class signatures, stack traces, thread names, and custom metadata can reveal business names, paths, endpoints, and personal information.
5. Avoid logging object contents/secret keys; an allocation profiler rarely needs to read object plaintext to locate hotspots.
6. Enforce **quotas, retention, and access controls** for logs, raw samples, and symbolization databases.
7. Do not let the profiler become a source of OOM due to unbounded buffers or retained strong references.
8. Measure and bound overhead in test/staging before enabling in production.
9. For sensitive applications, coordinate with security/observability teams before enabling attach or native agents.
10. If multiple profilers/agents are present, evaluate potential interference with sampling intervals and callback rates.

**Note:** `JVMTI` is a native API capable of controlling/inspecting the VM, not a security sandbox. Loading an untrusted agent opens the door to process manipulation, even though the sampling algorithm itself does not inspect object contents.

## 14. Test Strategy for JVMTI Allocation Sampling

A good test suite should separate **functional API tests**, **statistical behavior tests**, and **performance impact tests**:

| Test Group | What to Verify | What Not to Assert |
| --- | --- | --- |
| Agent startup | `Agent_OnLoad` is invoked; `GetEnv`/`AddCapabilities`/`SetEventCallbacks`/`SetEventNotificationMode` return success. | Do not infer success solely because Java `main` ran while ignoring agent stderr. |
| Java workload | Run `AllocationWorkload`; 2 threads create 40,000 4 KiB arrays with deterministic output. | Do not treat loop count as JVMTI sample count. |
| Event callback | After a sufficient workload, sample count can be >0 when the feature is active. | **Do not** hardcode a fixed sample count across runs. |
| Interval comparison | Compare 64 KiB, 512 KiB, and 1 MiB over large workloads/repeated runs. | Do not expect event counts to be strictly inversely proportional in individual short runs. |
| Disabled event | Disable notification and verify no further callbacks arrive within the proper test scope. | Do not overlook concurrency/quiescence when disabling events. |
| Invalid interval | `SetHeapSamplingInterval(-1)` returns the appropriate error. | Do not allow negative values or wrap overflow from text config. |
| Missing capability | If a VM lacks support or the agent cannot acquire it, fail clearly. | Do not report "heap had 0 allocations". |
| Class/thread grouping | If capturing extra metadata, aggregation does not retain unbounded refs. | Do not retain JNI local `jobject` after the callback. |
| Stack capture | Verify stack symbolization and overhead at a fixed depth. | Do not assume every sample has a full Java stack. |
| Memory behavior | Agent does not cause continuously growing retained heap via buffers/references. | Do not rely solely on sample counts to detect leaks. |
| Overhead | Baseline vs with agent under identical workload/heap/JDK. | Do not use a single micro-run to prove zero overhead. |
| Portability | Build `.so`/`.dll` for the target JDK11+ headers/CPU/OS. | Do not run binaries from another OS/architecture. |

A good repeated test runs the **workload multiple times**, collects callback counts per run, and computes the average distribution/variance range; then increases the interval and checks the downward trend in callbacks/overhead. If results contradict expectations, check startup conditions, workload size, JIT warm-up, GC, sampler settings, and other agents.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "JVMTI is a Java library imported with `import`." | JVMTI is the native VM Tool Interface, requiring a suitable agent/tool. |
| "Running `javac` builds the native JVMTI agent." | No; a C/C++ compiler and JDK native headers are required. |
| "`SampledObjectAlloc` exists in all older JDKs." | JVMTI sampled allocation was added **in Java 11** via JEP 331. |
| "`SampledObjectAlloc` only catches objects created by the native VM." | No: it is designed to observe Java heap allocations via sampling; `VMObjectAlloc` has a different scope. |
| "You can enable the event without requesting the capability." | No: `can_generate_sampled_object_alloc_events` must be granted. |
| "Interval = number of objects per sample." | False: interval is measured in **average allocated bytes per thread**. |
| "Exactly one callback every 512 KiB." | False: pseudo-random sampling, accurate only as a long-term average. |
| "Interval 0 is still low-overhead by default." | No: requests an event for every supported allocation once applied, high overhead. |
| "Callback `size` is the bytes allocated since the last sample." | No: it is the **size of the sampled object**. |
| "Sum of sampled object sizes is total heap allocated." | No: sampled subset, not the total. |
| "Sample count equals number of executed `new`/`newarray`." | No: count depends on the sampler, GC/JIT, and runtime. |
| "An allocation hotspot is a memory leak." | No: you must inspect retained objects/lifetimes/GC. |
| "Since the callback provides `jobject`, keep it forever for analysis." | Dangerous: JNI local references have limited lifetimes; strong refs can cause leaks. |
| "Printing stacks and objects on every sample is free." | No: profiler overhead can distort the workload. |
| "Interval can be changed anytime, including inside the callback." | No: `SetHeapSamplingInterval` is not callback-safe. |
| "Every JVM supporting JVMTI can grant this capability." | No: optional capability, implementation-dependent. |
| "Every new JFR event exists in Java 11." | No: distinguish JFR versions from the JVMTI event available since 11. |
| "0 callbacks means the application performs no allocations." | No: verify the agent is properly enabled, along with interval and duration. |
| "A heap dump replaces an allocation profile." | No: a heap dump reflects retained heap at capture time. |
| "Printing estimated sample counts without running native code counts as a successful test." | No: only print measured output; sample counts must come from an actual VM run. |

## 16. Java 11+ Adoption Checklist

1. Clarify whether **allocation pressure** or a **retained heap leak** is the measurement goal.
2. Choose **JVMTI `SampledObjectAlloc`** when you want sampled allocation sites; do not confuse it with `VMObjectAlloc`.
3. Check `GetEnv(JVMTI_VERSION_11)` and the optional capability `can_generate_sampled_object_alloc_events`.
4. Register `SetEventCallbacks`, configure the interval in bytes, and enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`.
5. Start with an interval with appropriate overhead (e.g., 512 KiB); do not enable 0 in production by default.
6. Keep callbacks lightweight, thread-safe, and reentrant; limit direct stack walking/symbolization/logging.
7. Do not retain JNI local object refs after the callback to avoid altering GC or causing memory leaks in the profiler.
8. Record the interval, duration, JVM/JDK/vendor, threads, workload, and profiling permissions.
9. Do not treat raw `size` sums or callback counts as total allocation/retained heap.
10. When statistical estimation is needed, use a sound estimator and repeat tests with enough samples.
11. Distinguish allocation profiles, JFR events, GC metrics, and heap dumps; combine them when finding root causes.
12. Compile the Java workload with `javac --release 11` and the native agent with the matching C++ compiler.
13. Verify native sources, headers, callback signatures, and agent loading on the target OS/JDK; do not claim unexecuted native results.
14. Protect agent binaries and profile outputs; restrict permissions, sensitive data, storage, and overhead.
15. Use only JVMTI APIs present in **Java 11 and modern JDKs**, without relying on deprecated flags/tools or JFR events absent on the target JDK.

### Official References

- [OpenJDK JEP 331 — Low-Overhead Heap Profiling (Java 11)](https://openjdk.org/jeps/331)
- [Oracle Java SE 11 — JVM Tool Interface, Heap Monitoring / SetHeapSamplingInterval and Sampled Object Allocation](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html)
- [Oracle Java SE 25 — JVM Tool Interface, same modern sampling APIs](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html)
- [Oracle Java SE 11 — JVM TI architecture, writing agents, callbacks, and native library loading](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html#writing-agents)
- [Oracle Java SE 11 — JFR API as a separate observability mechanism, distinct from JVMTI events](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/module-summary.html)
