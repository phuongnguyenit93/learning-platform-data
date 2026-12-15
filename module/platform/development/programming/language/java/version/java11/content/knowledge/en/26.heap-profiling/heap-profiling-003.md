# SetHeapSamplingInterval and Sampling Frequency — Heap Profiling in Java 11

## Objectives

**`SetHeapSamplingInterval`** is an API of the **JVM Tool Interface (JVMTI)** introduced in Java 11 under **JEP 331 — Low-Overhead Heap Profiling**. It is a **native** function called by a profiling agent through `jvmtiEnv`, not a pure Java method or a JFR setting. It adjusts the **average allocated-byte interval between samples** for the `SampledObjectAlloc` event, helping profilers investigate allocation origins at lower cost than observing every object.

This lesson moves from the API contract and statistical meaning of the sampling interval to building a runnable C++ agent and Java workload; it focuses on knowledge **still supported on Java 11 and modern JDKs**, without using deprecated internal APIs.

After this lesson you will be able to:

1. Distinguish **allocation sampling**, heap dumps, GC metrics, retained-heap leak analysis, `VMObjectAlloc`, and JFR.
2. Understand that `sampling_interval` is measured in **average bytes per thread**, not time or object count.
3. Explain the **512 KiB** default, special value `0`, rejection of negative values, and how overhead changes with the chosen interval.
4. Know that sampling is **pseudo-random** to reduce bias; do not assert exact callback counts from a given amount of allocated bytes.
5. Request the `can_generate_sampled_object_alloc_events` capability, install the callback, call `SetHeapSamplingInterval`, and enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`.
6. Distinguish `JVMTI_ERROR_MUST_POSSESS_CAPABILITY`, `JVMTI_ERROR_ILLEGAL_ARGUMENT`, `JVMTI_ERROR_WRONG_PHASE`, and understand **Callback Safe: No**.
7. Compile a **C++17 native JVMTI agent** and a **Java 11-compatible** workload program, and observe callback count trends at different intervals.
8. Avoid confusing the sum of sizes of *sampled objects* with total bytes allocated by the application; understand limitations when concluding memory leaks.
9. Choose a sampling interval based on **resolution, statistical noise, overhead, and observation duration**.
10. Avoid turning profiling into a cause of slowdowns, reference leaks, or sensitive data logging.

## 1. Concept and Position in the JVM

### 1.1. JVMTI Is a Native Interface

JVMTI allows monitoring/profiling tools running **in the same process as the JVM** to receive callbacks, query information, and control certain JVM behaviors. An agent is packaged as a shared library:

| Operating System | Native Agent | How to Load |
| --- | --- | --- |
| Linux | `libheapsample.so` | `-agentpath:/path/libheapsample.so=65536` |
| Windows | `heapsample.dll` | `-agentpath:C:\path\heapsample.dll=65536` |
| macOS | `libheapsample.dylib` | `-agentpath:/path/libheapsample.dylib=65536` |

`=65536` is an **options string** parsed by the agent itself and converted to `jint` when calling JVM TI; the JVM does not automatically turn that option into a sampling interval if a library has not implemented the parsing logic. `-agentpath` is the syntax supported by the JVM to load a native agent at startup. The example agent defines `Agent_OnLoad`, **not `Agent_OnAttach`**, so it does not implement dynamic attach.

Minimal flow:

~~~text
JVM startup
   |
   +--> Agent_OnLoad(JavaVM*, options, ...)
            |
            +--> GetEnv(JVMTI_VERSION_1_2)
            +--> AddCapabilities(sampled object allocation)
            +--> GetCapabilities() to verify
            +--> SetEventCallbacks(SampledObjectAlloc)
            +--> SetHeapSamplingInterval(intervalBytes)
            +--> SetEventNotificationMode(JVMTI_ENABLE, event 86, NULL)
                  |
                  v
        JVM records a subset of object allocations
                  |
                  v
        SampledObjectAlloc(... thread, object, class, size)
                  |
                  v
        Agent aggregates counters/stack data
                  |
                  v
          Agent_OnUnload: print report
~~~

### 1.2. Differences Between Heap Tools

| Mechanism | Reflects | Notes |
| --- | --- | --- |
| **`SampledObjectAlloc`** | A sampled subset of Java heap allocations, with thread/class/object/size | Controlled by `SetHeapSamplingInterval`. |
| **`VMObjectAlloc`** | Certain allocations performed directly by the VM | Not a callback for every bytecode `new/newarray`; differs from `SampledObjectAlloc`. |
| **JFR allocation events** | Allocation events provided by Java Flight Recorder | Useful, but not identical to this JVMTI API. |
| **Heap dump** | Snapshot of currently present objects and their references | Does not itself provide allocation history. |
| **Retained-object analysis** | Objects still retained over time/after GC | Closer to memory leak goals than raw allocation rate. |
| **GC statistics** | GC count, pause, heap usage | Does not itself pinpoint allocating call sites. |
| **Native memory tracking** | Native memory/metaspace/malloc | Outside the scope of Java object sampling of this function. |

In particular, a high allocation rate **does not by itself prove a memory leak**: many objects created and reclaimed quickly can cause GC pressure without increasing retained heap.

## 2. The SetHeapSamplingInterval Contract

### 2.1. Standard Java 11 Signature

JVM TI C specification:

~~~c
jvmtiError SetHeapSamplingInterval(
        jvmtiEnv* env,
        jint sampling_interval);
~~~

In the C++ wrapper from `jvmti.h`:

~~~cpp
jvmtiError err = jvmti->SetHeapSamplingInterval(65536);
~~~

In the native C API:

~~~c
jvmtiError err =
    (*jvmti)->SetHeapSamplingInterval(jvmti, 65536);
~~~

The snippets above are **illustrative**, excluding obtaining `jvmtiEnv*`, capabilities, and callbacks; the full runnable program is in Section 6.

**`sampling_interval` is the average number of bytes between samples**, measured **separately per thread**. The JVM uses a statistical approach rather than incrementing a global counter and firing a callback at every exact multiple of 65536. Changing the interval may require **a number of allocations** for internal state to update.

### 2.2. Values to Remember

| Interval | Meaning | Impact |
| --- | --- | --- |
| **Function not called** | JVMTI `SampledObjectAlloc` defaults to **512 KiB = 524288 bytes** | Moderate sampling level. |
| `1048576` (1 MiB) | About 1 sample per MiB allocated/thread | Typically fewer callbacks, lower overhead. |
| `65536` (64 KiB) | About 1 sample per 64 KiB allocated/thread | More samples, higher overhead. |
| `1024` | About 1 sample per KiB allocated/thread | Can be very expensive for allocation-heavy workloads. |
| **`0`** | **Every supported allocation**, once the new interval takes effect | Does not disable profiling; overhead can be very high. |
| `-1` or any negative number | **Invalid** | Returns `JVMTI_ERROR_ILLEGAL_ARGUMENT` if passed to the function. |
| Value exceeding `jint` range | Unrepresentable | The agent must validate before casting. |

**`jint` is a signed 32-bit integer**; valid non-negative representable values lie in **0..2,147,483,647**. Do not allow parsing overflow or casting a very large `long` to produce an unintended negative value.

**Common pitfall:** calling `SetHeapSamplingInterval(0)` **does not disable** the sampler; instead, it switches to emitting events for each supported allocation. To disable notifications, use **`SetEventNotificationMode(JVMTI_DISABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr)`** on the JVMTI environment. Stopping event delivery and choosing the interval are two separate operations.

### 2.3. Why Do the Bytes Unit and "Per-Thread" Matter?

Two-thread example:

~~~text
Thread A: allocates 64 MiB
Thread B: allocates  4 MiB
sampling_interval = 1 MiB

Intuitive expected callback count over a sufficiently long observation:
 A ~64 samples
 B ~4 samples

Does NOT mean:
 - calling 1 callback every second;
 - two threads sharing one 1 MiB counter;
 - exactly every Nth allocation is always selected;
 - only objects >=1 MiB are selected;
 - an event is guaranteed after exactly 1,048,576 bytes.
~~~

Java 11 JVMTI specifies that the sampler tracks byte allocations **per thread** and chooses **pseudo-random** distances, so a thread allocating little during a short measurement window may produce zero samples. Callback distribution is also affected by JVM startup, class loading, allocator, JIT, GC, object sizes, scheduling, and measurement duration.

### 2.4. Why Is Pseudo-Random Needed?

Suppose a program repeats allocations in an `A,B,C,D` pattern on an exact 32 KiB cycle. If the sampler always picked exact multiples of 32 KiB, it could inadvertently oversample type D and miss A/B/C. Choosing a **pseudo-random distance with a fixed mean** helps reduce this kind of **phase/pattern bias**.

That does not mean objects of different sizes have identical selection probabilities. A large allocation covers more bytes, so you must understand the profiler's sampling/statistical weighting policy before estimating **object counts or allocated bytes by type/call site**.

### 2.5. Expected Sample Count Is Only an Estimate

When the interval is greater than 0, an **intuitive** formula:

~~~text
expected_sample_count ~ allocated_bytes / sampling_interval_bytes
~~~

With **64 MiB = 67,108,864 payload bytes**:

| Interval | Rough Estimate |
| --- | ---: |
| 1 MiB | ~64 samples |
| 512 KiB | ~128 samples |
| 64 KiB | ~1024 samples |
| 1 KiB | ~65536 samples |
| 0 | Do not divide by 0; nearly every supported object allocation |

These **are not numbers to verify with exact assertions**. Payload bytes exclude array object headers/alignment, other JVM allocations, and pseudo-random variance. With interval 0, callback count relates to the **number of allocations**, which cannot be derived from bytes by simple division.

### 2.6. Warning: Sample Size Does Not Equal Total Allocation Size

The `SampledObjectAlloc` callback receives `size`, representing the size of the **sampled object**. The example agent sums these sizes:

~~~text
sampled_object_bytes_sum = SUM(size of sampled objects)
~~~

This sum **is not** the total bytes the program allocated. If a JVM allocates 64 MiB yet receives 52 samples of ~2 KiB objects each, a `sampled_object_bytes_sum` of only ~100 KiB is normal. Inferring the whole population by call stack/class requires an appropriate statistical/weighting model, enough samples, and understanding of object sizes.

## 3. Capabilities, Events, and Phases

### 3.1. Required Capability

JVMTI sampled allocation is **optional functionality**; having the method name in the header **does not guarantee every JVM implementation supports it**. An agent must request:

~~~cpp
jvmtiCapabilities caps{};
caps.can_generate_sampled_object_alloc_events = 1;
jvmtiError error = jvmti->AddCapabilities(&caps);
~~~

After `AddCapabilities`, check the return value and call `GetCapabilities`. If the environment does not possess the capability, `SetHeapSamplingInterval` returns **`JVMTI_ERROR_MUST_POSSESS_CAPABILITY`**. Never silently transition a profiler into a "sampling active" state if setup actually failed.

### 3.2. SampledObjectAlloc Callback

Event **`JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`** (event number **86**, Since Java 11) has callback:

~~~cpp
void JNICALL SampledObjectAlloc(
    jvmtiEnv* jvmti_env,
    JNIEnv* jni_env,
    jthread thread,
    jobject object,
    jclass object_klass,
    jlong size);
~~~

It is emitted **after an object is allocated and chosen by the sampler** in the **live phase**.

- `thread`: the thread performing the allocation.
- `object`: JNI reference to the object; do not retain beyond the callback without managing JNI reference lifetime.
- `object_klass`: class of the object.
- `size`: byte size of the object per `GetObjectSize` semantics.
- `JNIEnv*` and `jvmtiEnv*`: the corresponding environments during the callback.

Callbacks can occur **concurrently from multiple threads**. Shared counters must be thread-safe; logging every callback, allocating additional objects, blocking on I/O, or holding locks inside the callback can skew profile results or severely degrade throughput.

### 3.3. Phase and Callback Safety

Java 11 JVM TI specification:

~~~text
Function    : SetHeapSamplingInterval
Since       : 11
Phases      : OnLoad or live
Callback Safe: No
~~~

Because **Callback Safe: No**, **do not call `SetHeapSamplingInterval` directly inside the `SampledObjectAlloc` callback**. To change the interval at runtime, use a separate control path of the agent in a valid context/phase. The sample agent configures it once in `Agent_OnLoad` and keeps it unchanged.

### 3.4. Important Error Codes

| Code | Meaning |
| --- | --- |
| `JVMTI_ERROR_NONE` | Success. |
| `JVMTI_ERROR_MUST_POSSESS_CAPABILITY` | Missing `can_generate_sampled_object_alloc_events`. |
| `JVMTI_ERROR_ILLEGAL_ARGUMENT` | Interval **< 0**. |
| `JVMTI_ERROR_WRONG_PHASE` | Called outside OnLoad/live phase. |
| `JVMTI_ERROR_UNATTACHED_THREAD` | Calling thread is not properly attached to the JVM. |
| `JVMTI_ERROR_INVALID_ENVIRONMENT` | JVMTI env is no longer valid. |
| `JVMTI_ERROR_OUT_OF_MEMORY`, `JVMTI_ERROR_INTERNAL` | Resource/system error. |

These are key diagnostic situations, not the full list of universal JVMTI errors. Check the **`jvmtiError` returned from every step**, and do not assume success just because the Java program finished running.

## 4. Complete Native Agent in C++17

### 4.1. File `HeapSampleAgent.cpp`

This program demonstrates a **startup agent** that parses an optional interval in bytes, checks capabilities, configures the callback, and increments **two atomic counters**. The callback does minimal work to avoid profiler-induced overhead. `Agent_OnUnload` prints only aggregate counters, not per-object information.

~~~cpp
#include <jni.h>
#include <jvmti.h>
#include <atomic>
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>

static std::atomic<unsigned long long> sampledCount{0};
static std::atomic<unsigned long long> sampledObjectBytes{0};

static void JNICALL onSampledAllocation(jvmtiEnv* jvmti, JNIEnv* jni,
        jthread thread, jobject object, jclass objectClass, jlong size) {
    (void)jvmti;
    (void)jni;
    (void)thread;
    (void)object;
    (void)objectClass;
    sampledCount.fetch_add(1, std::memory_order_relaxed);
    if (size > 0) {
        sampledObjectBytes.fetch_add(static_cast<unsigned long long>(size),
                                     std::memory_order_relaxed);
    }
}

static bool check(jvmtiError error, const char* operation) {
    if (error == JVMTI_ERROR_NONE) return true;
    std::fprintf(stderr, "[agent] %s failed: JVMTI error %d\n",
                 operation, static_cast<int>(error));
    return false;
}

extern "C" JNIEXPORT jint JNICALL Agent_OnLoad(JavaVM* vm,
        char* options, void* reserved) {
    (void)reserved;
    long interval = 512L * 1024L;
    if (options != nullptr && options[0] != '\0') {
        errno = 0;
        char* end = nullptr;
        interval = std::strtol(options, &end, 10);
        if (errno == ERANGE || end == options || *end != '\0'
                || interval < 0 || interval > INT_MAX) {
            std::fprintf(stderr,
                         "[agent] interval must be a nonnegative jint byte count\n");
            return JNI_ERR;
        }
    }

    jvmtiEnv* jvmti = nullptr;
    if (vm->GetEnv(reinterpret_cast<void**>(&jvmti), JVMTI_VERSION_1_2)
            != JNI_OK || jvmti == nullptr) {
        std::fprintf(stderr, "[agent] JVM TI 1.2 not available\n");
        return JNI_ERR;
    }

    jvmtiCapabilities request{};
    request.can_generate_sampled_object_alloc_events = 1;
    if (!check(jvmti->AddCapabilities(&request), "AddCapabilities")) {
        return JNI_ERR;
    }
    jvmtiCapabilities actual{};
    if (!check(jvmti->GetCapabilities(&actual), "GetCapabilities")
            || !actual.can_generate_sampled_object_alloc_events) {
        std::fprintf(stderr, "[agent] sampling capability unavailable\n");
        return JNI_ERR;
    }

    jvmtiEventCallbacks callbacks{};
    callbacks.SampledObjectAlloc = &onSampledAllocation;
    if (!check(jvmti->SetEventCallbacks(&callbacks, sizeof(callbacks)),
               "SetEventCallbacks")) {
        return JNI_ERR;
    }
    if (!check(jvmti->SetHeapSamplingInterval(static_cast<jint>(interval)),
               "SetHeapSamplingInterval")) {
        return JNI_ERR;
    }
    if (!check(jvmti->SetEventNotificationMode(
            JVMTI_ENABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr),
            "SetEventNotificationMode")) {
        return JNI_ERR;
    }
    std::fprintf(stderr, "[agent] interval_bytes=%ld\n", interval);
    return JNI_OK;
}

extern "C" JNIEXPORT void JNICALL Agent_OnUnload(JavaVM* vm) {
    (void)vm;
    std::fprintf(stderr,
                 "[agent] sampled_events=%llu sampled_object_bytes_sum=%llu\n",
                 sampledCount.load(std::memory_order_relaxed),
                 sampledObjectBytes.load(std::memory_order_relaxed));
}
~~~

### 4.2. Analyzing the Initialization Order

1. **Parse input:** `Agent_OnLoad` receives options as a string. `strtol` checks syntax/overflow, rejecting negatives and values outside `jint` range; do not cast a large number into a negative value.
2. **GetEnv:** obtains `jvmtiEnv*` via `JavaVM::GetEnv` and `JVMTI_VERSION_1_2`. A VM without a suitable environment causes the agent to return `JNI_ERR`.
3. **AddCapabilities:** requests the sampled allocation capability; `GetCapabilities` confirms. Without the capability, setup fails rather than claiming the profiler is running.
4. **SetEventCallbacks:** installs the `SampledObjectAlloc` callback before enabling, avoiding notifications arriving before a handler is set.
5. **SetHeapSamplingInterval:** configures the interval in bytes while the agent is in the OnLoad phase.
6. **SetEventNotificationMode:** enables `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` across all threads using thread argument `nullptr`.
7. **Callback:** updates only atomic counters, does not retain `jobject`, and does not call I/O or `SetHeapSamplingInterval` here.
8. **Unload:** prints callback count and the sum of sizes of **sampled objects**. Do not treat this sum as total heap allocations.

**This is a limited experimental agent**, not a full commercial profiler. It does not capture stack traces/call sites, does not store thread attribution, and does not implement ring buffers, sampling weights, or security policies. If extending it, avoid allocating inside the callback, handle backpressure, limit retention, and verify callback-safe APIs.

## 5. Java 11-Compatible Workload

### 5.1. File `HeapSamplingWorkload.java`

Goal: create enough allocations to observe interval trends. Each of **4 threads** creates **8192** `byte[2048]` arrays, equivalent to **64 MiB total payload**. A `volatile` reference escaping the loop ensures allocations do not become dead data easily eliminated by the JIT.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class HeapSamplingWorkload {
    private static final int THREADS = 4;
    private static final int ARRAYS_PER_THREAD = 8192;
    private static final int BYTES_PER_ARRAY = 2048;
    private static volatile byte[] lastAllocation;

    private static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        AtomicLong plannedPayloadBytes = new AtomicLong();
        AtomicInteger finishedWorkers = new AtomicInteger();
        Thread[] threads = new Thread[THREADS];

        for (int t = 0; t < THREADS; t++) {
            threads[t] = new Thread(() -> {
                long localBytes = 0;
                for (int i = 0; i < ARRAYS_PER_THREAD; i++) {
                    byte[] payload = new byte[BYTES_PER_ARRAY];
                    payload[0] = (byte) i;
                    lastAllocation = payload; // volatile escape
                    localBytes += payload.length;
                }
                plannedPayloadBytes.addAndGet(localBytes);
                finishedWorkers.incrementAndGet();
            }, "alloc-worker-" + t);
            threads[t].start();
        }

        for (Thread thread : threads) {
            thread.join();
        }

        check(finishedWorkers.get() == THREADS, "all threads finished");
        System.out.println("PASS four allocation threads completed");

        long expected = (long) THREADS * ARRAYS_PER_THREAD * BYTES_PER_ARRAY;
        check(expected == 67_108_864L, "expected payload arithmetic");
        check(plannedPayloadBytes.get() == expected,
                "all requested array payload bytes counted");
        System.out.println("PASS requested array payload bytes = 67108864");

        check(lastAllocation != null
                && lastAllocation.length == BYTES_PER_ARRAY,
                "allocated arrays escaped via volatile reference");
        System.out.println("PASS allocations remain observable");

        System.out.println("ALL HEAP WORKLOAD TESTS PASSED");
    }
}
~~~

**Interpretation note:** `67,108,864` is the **total payload bytes requested by the application**, not total `GetObjectSize`. Actual heap allocation includes array object headers, padding/alignment, JVM allocations, and other objects. Therefore, do not assert that the sampler must emit exactly `67,108,864 / interval` callbacks.

## 6. Compilation and Testing

### 6.1. Linux: C++17 + JDK 11 and Above

From the directory containing `HeapSampleAgent.cpp` and `HeapSamplingWorkload.java`. Requires `g++` and JDK headers:

~~~bash
export JAVA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")"

g++ -std=c++17 -Wall -Wextra -Werror -O2 -fPIC -shared \
  -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" \
  -o libheapsample.so HeapSampleAgent.cpp

javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java

java -Xms64m -Xmx128m -cp . HeapSamplingWorkload

java -Xms64m -Xmx128m "-agentpath:$PWD/libheapsample.so=1048576" -cp . HeapSamplingWorkload
java -Xms64m -Xmx128m "-agentpath:$PWD/libheapsample.so=65536" -cp . HeapSamplingWorkload
java -Xms64m -Xmx128m "-agentpath:$PWD/libheapsample.so=0" -cp . HeapSamplingWorkload
~~~

`javac --release 11` checks that the Java source is compatible with the Java 11 baseline. **The actual test suite was run on Linux with JDK 21 and g++14** (native agent compiled `-Wall -Wextra -Werror`), **not on a Java 11 runtime**. If an application targets Java 11, a separate CI run on a real JDK 11 vendor/build is required.

### 6.2. Windows (Requires MSVC C++ Build Tools)

In **Developer PowerShell for Visual Studio**, with `cl.exe` and `JAVA_HOME` pointing to the JDK:

~~~powershell
cl /nologo /std:c++17 /EHsc /LD /I "$env:JAVA_HOME\include" /I "$env:JAVA_HOME\include\win32" HeapSampleAgent.cpp /link /OUT:heapsample.dll

javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java

$dll = (Resolve-Path .\heapsample.dll).Path
java -Xms64m -Xmx128m "-agentpath:$dll=65536" -cp . HeapSamplingWorkload
~~~

These are **Windows build instructions**, not executed in testing on Windows during authoring because no C++ compiler was available on the Windows machine. Do not pass GCC flags `-fPIC/-shared` directly to MSVC. Build the agent for the matching JVM architecture and ensure JNI/JVMTI headers from the JDK are present.

### 6.3. Deterministic Java Stdout

When running the workload without an agent or with a properly configured agent, Java stdout is:

~~~text
PASS four allocation threads completed
PASS requested array payload bytes = 67108864
PASS allocations remain observable
ALL HEAP WORKLOAD TESTS PASSED
~~~

When the agent is loaded, `[agent]` lines print to **stderr**, so relative ordering may vary due to buffering. Callback count **is not a required exact stdout**. On **one Linux/JDK 21 run**, the observed output was:

~~~text
# 1 MiB interval:
[agent] interval_bytes=1048576
[agent] sampled_events=52 sampled_object_bytes_sum=107328

# 64 KiB interval:
[agent] interval_bytes=65536
[agent] sampled_events=1009 sampled_object_bytes_sum=2080536

# Interval 0:
[agent] interval_bytes=0
[agent] sampled_events=33772 sampled_object_bytes_sum=67679112

# Without options, agent uses 512 KiB:
[agent] interval_bytes=524288
[agent] sampled_events=139 sampled_object_bytes_sum=284856
~~~

The values above are **empirical examples, not numbers that must match**: they vary with random sampling, runtime, thread scheduling, JIT, GC, allocations beyond the 64 MiB payload, and execution duration. What matters is the trend: smaller intervals increase callback counts and potentially increase profiling overhead.

### 6.4. Testing a Negative Value

~~~bash
java "-agentpath:$PWD/libheapsample.so=-1" -cp . HeapSamplingWorkload
~~~

The sample agent **validates upfront** so it does not call JVM TI with a negative number, reporting:

~~~text
[agent] interval must be a nonnegative jint byte count
~~~

The JVM may print an additional `agent library failed Agent_OnLoad` message and exit with a non-zero exit code. If validation were omitted and `SetHeapSamplingInterval(-1)` called directly, JVM TI returns **`JVMTI_ERROR_ILLEGAL_ARGUMENT`** per the spec.

## 7. Changing Interval, Disabling Callbacks, and Lifecycle Management

### 7.1. Changing Interval vs Disabling

Illustrative snippet in an agent with a valid `jvmtiEnv*`:

~~~cpp
// Switch to an average of 1 MiB per sample:
jvmti->SetHeapSamplingInterval(1024 * 1024);

// Disable sampled allocation notifications:
jvmti->SetEventNotificationMode(
        JVMTI_DISABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr);

// When needed, re-enable notifications:
jvmti->SetEventNotificationMode(
        JVMTI_ENABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr);
~~~

**All three calls must check `jvmtiError` in production**, and `SetHeapSamplingInterval` may only be called in a callback-safe context and valid phase. **Do not use 0 to disable events.** If multiple JVMTI environments/agents observe the JVM simultaneously, configurations and behavior can interact; a profiler needs a clear setup/disable management policy.

### 7.2. Changing the Interval While the Application Is Running

The spec allows calling it in the **live phase**, but the new setting may take several allocations to update internal state. Therefore:

1. Apply configuration changes from the **agent's control thread**, never directly from the sample callback.
2. Record the effective timestamp/interval per measurement policy to avoid ambiguity during transitions.
3. Allow a warm-up/transient period before comparing metrics.
4. Do not use the first callback after changing the interval as an exact boundary marker.
5. Check API errors; if it fails, do not report to a dashboard that the new interval is active.

### 7.3. Sampling Interval 0 Can Distort the Measurement Itself

At interval 0, callbacks fire for nearly every supported allocation once the update takes effect. If the callback logs, formats stack traces, allocates data structures, or performs external I/O, it can generate **massive overhead**, increase GC pressure, create bottlenecks, and even alter the allocation behavior being measured.

The sample agent uses **atomic increments with `memory_order_relaxed`** and retains no object references, reducing cost. Even so, interval 0 on a heavy workload can still consume significant CPU; use it only in **controlled test environments**, never enabled by default in production.

## 8. Choosing an Interval for Practical Goals

### 8.1. Resolution and Overhead Are a Trade-off

| Goal | Interval Guidance |
| --- | --- |
| Long-running observation at low cost | Start with **1 MiB or 512 KiB**, measure overhead and stability. |
| Investigating hot allocation sites in staging | Consider **256 KiB, 128 KiB, or 64 KiB**, keeping workload comparable. |
| Very detailed short-term analysis needed | Pick smaller values only after verifying CPU/memory/disk overhead and callback cost. |
| Want to see every supported allocation to test an agent | `0` in **short, bounded** tests. |
| No longer want callbacks | **`JVMTI_DISABLE`**, not interval 0. |

There is no single "best" number for every application. Choose based on **allocation throughput**, request mix, profile duration, CPU/latency budget, sample storage capacity, statistical objectives, and callback logic. A service allocating 2 GiB/s might generate roughly 2,048 callbacks/s at a 1 MiB interval and 32,768 callbacks/s at 64 KiB; if the callback captures deep stack traces and ships them over the network, overhead will differ vastly from a simple atomic increment.

### 8.2. Proper Benchmarking Workflow

1. **Baseline:** run without the agent; record throughput, p95/p99 latency, CPU, GC, and heap.
2. **Profile at a large interval:** run 1 MiB or 512 KiB for a sufficiently long window; check which samples are statistically meaningful.
3. **Profile at a lower interval:** reduce to 128/64 KiB when more detail is needed, comparing overhead and stability.
4. **Warm-up:** keep the same Java/JDK vendor/version, GC, heap, JIT warm-up, thread count, and request mix.
5. **Repeat multiple times:** compare trends and confidence, rather than concluding from a single short run.
6. **Analyze by thread/class/stack:** requires an agent or profiler with corresponding aggregation; a total sample counter alone is only for learning the API.
7. **Bound duration/retention:** avoid keeping strong raw `jobject` references, and do not print secrets.
8. **Post-measurement synthesis:** cross-check against JFR/GC/allocation metrics; do not substitute JVMTI sample counts for a heap dump.

### 8.3. Why "Zero Samples" Is Not Necessarily a Bug

If a thread allocates only a few KiB while the interval is 1 MiB, having no samples yet is completely normal. A workload lasting only a few milliseconds may also produce too few allocations. When debugging, increase **workload duration or volume** first, verify enable/capability/phase, and only then lower the interval; do not set 0 in production just to see a few callbacks.

## 9. Troubleshooting

| Symptom | Diagnosis |
| --- | --- |
| `-agentpath` fails to load library | Wrong DLL/so path or architecture, missing runtime dependencies, permissions. |
| `GetEnv` fails | JVM TI unavailable or requested version/VM incompatible. |
| `AddCapabilities` fails | VM does not support the optional capability or cannot add it in the current phase. |
| `MUST_POSSESS_CAPABILITY` | Agent does not yet possess `can_generate_sampled_object_alloc_events`. |
| `ILLEGAL_ARGUMENT` | Negative interval; check parsing and overflow. |
| `WRONG_PHASE` | Called outside OnLoad/live or from an invalid callback context. |
| No `SampledObjectAlloc` received | `SetEventCallbacks` missing, event notification not enabled, missing capability, workload too small/interval too large. |
| Interval 0 does not fire on the very first object | Spec permits delay in updating internal sampler state. |
| Sample counts vary across runs | Pseudo-random/per-thread/JIT/GC/thread scheduling and differing overhead. |
| Total sampled size is smaller than workload bytes | It is only the **sum of sizes of sampled objects**, not total allocation. |
| Java still reports PASS even with no agent lines | Java workload is independent of the agent; check **stderr** and confirm the library loaded. |
| High object count but heap does not grow | Objects may be short-lived and GC'd, not automatically a leak. |
| CPU rises at small intervals | Callback overhead is too high; increase interval, reduce work in callback. |
| Windows lacks `cl` or `jvmti.h` | Missing C++ Build Tools/Developer PowerShell or `JAVA_HOME/include/win32`. |
| Results differ on JDK 11 | `javac --release 11` does not substitute for running the native agent/JVMTI on an actual JDK 11 runtime. |

## 10. Self-Assessment Questions

**1. Is `SetHeapSamplingInterval` a Java method or a JVMTI function?** — It is a **native JVMTI function** in `jvmti.h`, since Java 11.

**2. How is the interval measured?** — **Average allocated bytes per thread**, not in seconds or a fixed number of objects.

**3. What is the default value?** — **512 KiB = 524288 bytes**.

**4. Does setting 0 disable callbacks?** — **No.** It requests sampling every supported allocation once effective; to disable, use `SetEventNotificationMode(JVMTI_DISABLE, ...)`.

**5. What error does a negative value return?** — `JVMTI_ERROR_ILLEGAL_ARGUMENT` when passed to JVM TI. The sample agent blocks it early with input validation.

**6. Which capability is required?** — `can_generate_sampled_object_alloc_events`, requested via `AddCapabilities` and verified via `GetCapabilities`.

**7. Can `SetHeapSamplingInterval` be called directly inside the `SampledObjectAlloc` callback?** — **No**, because `Callback Safe: No`.

**8. Is a callback guaranteed right on every 65536-byte boundary?** — **No**. The sampler is pseudo-random and per-thread, averaging over sufficiently long observations.

**9. Is `SampledObjectAlloc` the same as `VMObjectAlloc`?** — No; they are two JVMTI events with different semantics.

**10. Is `sampled_object_bytes_sum` total heap allocations?** — No, only the sum of sizes of objects chosen as samples.

**11. Do many allocations necessarily mean a memory leak?** — No; you must combine with retained heap/GC/reachability.

**12. Why does the callback use atomics?** — It can run concurrently across multiple threads and must update counters safely.

**13. Why keep a `volatile` escape in the Java workload?** — So allocations have an observable side effect, reducing the likelihood of the JIT eliminating loop-local objects.

**14. Why is `--release 11` insufficient to prove a native agent works on Java 11?** — Targeting Java compilation only checks Java source API/syntax; native libraries/JVMTI must be tested on the specific **runtime**.

## 11. Checklist

- [ ] Distinguish `SetHeapSamplingInterval` (native JVMTI) from JFR, heap dumps, and `VMObjectAlloc`.
- [ ] Understand **per-thread** byte interval, 512 KiB default, pseudo-random behavior.
- [ ] Remember `0` does not disable sampling and negative values are invalid.
- [ ] Request and verify `can_generate_sampled_object_alloc_events`.
- [ ] Install the callback and enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`.
- [ ] Never call `SetHeapSamplingInterval` from the callback; use valid OnLoad/live phases.
- [ ] Keep callback thread-safe, without strong references or heavy I/O/allocations.
- [ ] Run both source files (C++ native + Java) and verify Java stdout.
- [ ] Do not assert exact sample counts or treat sum of sampled sizes as total bytes.
- [ ] Measure throughput/latency/GC impact before applying small intervals.
- [ ] Run integration tests on a JDK 11 runtime if the product targets Java 11.

## 12. Official and Current References

1. [JVMTI Specification Java 11 — Set Heap Sampling Interval](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html) (Heap Monitoring).
2. [JVMTI Specification Java 11 — Sampled Object Allocation](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html) (event 86, default 512KB).
3. [JVMTI Specification Java 11 — Capabilities and Event Management](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html).
4. [OpenJDK JEP 331 — Low-Overhead Heap Profiling](https://openjdk.org/jeps/331).
5. [JVMTI Specification Java 26 — Set Heap Sampling Interval and SampledObjectAlloc still supported](https://docs.oracle.com/en/java/javase/26/docs/specs/jvmti.html).
6. [Java SE 11 — JNI Specification](https://docs.oracle.com/en/java/javase/11/docs/specs/jni/index.html).
7. [Java SE 11 Tools — java launcher and -agentpath](https://docs.oracle.com/en/java/javase/11/tools/java.html).
