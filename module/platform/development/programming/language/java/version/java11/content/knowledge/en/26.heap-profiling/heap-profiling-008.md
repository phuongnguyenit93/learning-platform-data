# Heap Profiling — Managing Agent Lifecycle, Callbacks, and Sample Data (Java 11)

## 1. Problem Statement

Heap profiling answers: **which objects are being allocated, from which threads/stacks, at what sizes, and whether that activity puts pressure on GC or performance?** In Java 11, **JEP 331 — Low-Overhead Heap Profiling** adds **sampled allocations** via the **JVM Tool Interface (JVMTI)**, enabling a *native agent* to register for callbacks when the JVM selects an allocation as a sample.

The core focus of this lesson is not just "turning on a profiler," but managing the **entire lifecycle**:

1. **Agent loaded:** the JVM locates the native library and calls `Agent_OnLoad` at startup or `Agent_OnAttach` if attaching to a running JVM is supported.
2. **Agent requests capability:** `can_generate_sampled_object_alloc_events` is an **optional** feature; you cannot assume every JVM supports it.
3. **Register callback:** configure `jvmtiEventCallbacks.SampledObjectAlloc` with `SetEventCallbacks`.
4. **Set sampling rate:** `SetHeapSamplingInterval` sets an average budget in **bytes allocated per thread**, not "every Nth object."
5. **Enable event:** `SetEventNotificationMode(JVMTI_ENABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, nullptr)`.
6. **Receive data:** callbacks receive `thread`, `object`, `object_klass`, and `size`; keep handling short, GC-safe, and thread-safe.
7. **Store/aggregate samples with bounds:** avoid retaining strong object references indefinitely, logging every allocation, or using unbounded queues.
8. **Stop and clean up:** disable the event while still in a valid phase, drain in-flight callbacks when needed, export controlled statistics, and release resources in `VMDeath`/`Agent_OnUnload`.

These principles **remain applicable on modern JDKs** and do not rely on legacy Java APIs. JVMTI is the JVM's native interface, distinct from `java.lang.instrument` Java agents; JFR also offers higher-level allocation tracking tools, yet is **not identical** to the JVMTI callbacks covered here.

**After this lesson**, you will understand agent entry points, lifecycle/capability/event callbacks, how to interpret probabilistic samples, JNI reference ownership limits, buffer/aggregation models, safe shutdown, testing/benchmarking, and differences between sample histograms and live-heap dumps.

## 2. JVM TI, Native Agents, and Components

**JVM Tool Interface (JVMTI)** is a C/C++ interface for profilers, debuggers, and JVM observability tools. A native agent runs **inside the same process** as the Java application via a dynamic library (`.so` on Linux, `.dylib` on macOS, `.dll` on Windows). It can receive events without requiring modifications to application source code.

| Component | Role | Lifecycle |
| --- | --- | --- |
| `JavaVM*` | Handle to the Java VM; used with `GetEnv` to obtain JVMTI environment | Managed by JVM |
| `jvmtiEnv*` | Environment for **one agent**, holding capabilities/callbacks/event settings | From successful acquisition until no longer valid |
| `JNIEnv*` | JNI interface **bound to the current callback thread** | Do not share arbitrarily across threads |
| `jvmtiCapabilities` | Permissions requested by the agent from the JVM | Requested before using optional events |
| `jvmtiEventCallbacks` | Function table of callbacks registered by the agent | Copied by JVM when `SetEventCallbacks` succeeds |
| `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` | Event received when an allocation is chosen as a sample | Only emitted in the JVM **live phase** |
| `SetHeapSamplingInterval` | Configures average sampling interval | Called in `OnLoad` or live phase |
| `Agent_OnLoad/OnAttach` | Agent initialization entry points | Startup/attach per supported mechanism |
| `VMDeath/Agent_OnUnload` | Signal of JVM termination / library about to unload | Not guaranteed to run if the process is forcibly killed |

**Important characteristic:** multiple JVMTI agents can coexist in the same JVM, each with its own environment and callbacks, yet they **jointly affect the JVM and share the native environment**. Do not assume concurrent profilers are completely independent in overhead, sampling behavior, or JVM state.

### 2.1. Do Not Confuse Memory Tracking Mechanisms

| Tool/Mechanism | What It Tracks | Boundary |
| --- | --- | --- |
| JVMTI `SampledObjectAlloc` | **Samples of object allocations** while the program runs | Not a full census or retained heap |
| JVMTI `VMObjectAlloc` | Allocations performed by the VM within that event's scope | Does **not** replace sampled events for all bytecode allocations |
| JVMTI `ObjectFree` / object tagging | Events about objects reclaimed by GC when using the appropriate capability | Requires explicit tags/liveness design; not included in `SampledObjectAlloc` |
| JFR allocation events | Allocation events under the JFR/JDK mechanism | Different API/configuration from JVMTI callbacks |
| Heap dump/histogram | Snapshot of objects present at a point in time | Can be costly in time/space; does not give full allocation history |
| `MemoryMXBean`/GC metrics | Heap used/committed/GC statistics | Does not directly pinpoint allocation call sites |

**Sampled allocation ≠ memory leak.** High allocation sample counts can come from a loop creating temporary objects cleaned up by GC. Memory leaks require analyzing **retention**, reference graphs, rising post-GC live heap, or corresponding indicators over time.

## 3. Overall Lifecycle Flow

```text
java -agentpath:/path/to/native-agent.so ...
              |
              v
         Agent_OnLoad
              |
          JavaVM.GetEnv
              |
      GetPotentialCapabilities
              |
         AddCapabilities
              |
        SetEventCallbacks
              |
      SetHeapSamplingInterval
              |
     SetEventNotificationMode
              |
       JVM live (application)
              |
  SampledObjectAlloc callback(s)
     (many threads, many times)
              |
   atomic counters / bounded buffer
              |
        JVM shutdown
              |
      VMDeath (if it occurs)
              |
       Agent_OnUnload
              |
          release state
```

With **dynamic attach**, the entry point is `Agent_OnAttach` instead of `Agent_OnLoad` when supported by the runtime/attach mechanism; the agent starts observing **from the moment of attach**, without retroactively recovering allocations that occurred earlier.

JVMTI phases:

- **OnLoad:** while `Agent_OnLoad` is running; many JNI/JVMTI operations are not yet valid, though requesting capabilities and registering callbacks are permitted.
- **Primordial/start:** the JVM is not yet fully live; sampled allocation callbacks are only emitted once the JVM is **live**.
- **Live:** application running; sampled events can be emitted, events can be enabled/disabled, and sampling intervals can be changed per spec rules.
- **Dead:** after VM death or startup failure; do not call JVMTI functions requiring the live phase.

**Do not** save `JNIEnv*` from a callback and use it on an exporter thread. Each thread has its own JNI environment; if a native worker must interact with the JVM, it must attach properly and respect phase/permissions, though it is best to keep the callback path as JVM-independent as possible.

## 4. Initializing the Agent: `Agent_OnLoad` and `Agent_OnAttach`

Standard signatures for a dynamic native agent:

```cpp
extern "C" JNIEXPORT jint JNICALL Agent_OnLoad(
        JavaVM* vm, char* options, void* reserved);

extern "C" JNIEXPORT jint JNICALL Agent_OnAttach(
        JavaVM* vm, char* options, void* reserved);

extern "C" JNIEXPORT void JNICALL Agent_OnUnload(JavaVM* vm);
```

- `extern "C"` is required in C++ to export unmangled symbols.
- `JNIEXPORT`/`JNICALL` match platform/JNI calling conventions.
- `options` is the string supplied via `-agentpath`/`-agentlib` or the attach command; **its lifetime is bounded to the entry-point call itself**. To use it later, **copy validated content** into agent-owned storage.
- `reserved` is unused; do not dereference.
- `Agent_OnLoad` returns **0** on success; a non-zero return causes JVM startup to **fail** per specification.
- `Agent_OnAttach` returning non-zero reports attach failure; normally a running JVM is not terminated merely because an attach failed, though error reporting varies by runtime.
- `Agent_OnUnload` is a cleanup hook when the library is about to be unloaded; **do not** assume it runs when the OS abruptly kills the process.

**Remember security choices:** a native agent executes code inside the application process. Load only trusted libraries with controlled versions, provenance, and OS permissions. Whether attach is permitted depends on runtime, OS/container privileges, and operational policy; **do not** treat attach as a default privilege every account possesses.

### 4.1. Obtaining `jvmtiEnv*` Properly

```cpp
jvmtiEnv* ti = nullptr;
if (vm->GetEnv(reinterpret_cast<void**>(&ti),
               JVMTI_VERSION_1_2) != JNI_OK || ti == nullptr) {
    return JNI_ERR;
}
```

This is an **excerpt** inside an init function requiring JNI/JVMTI headers. `JVMTI_VERSION_1_2` is the appropriate version identifier in JDK 11 `jvmti.h`; do not pass `JNI_VERSION_1_8` to request a JVMTI environment, as that belongs to a different API. The sampled allocation event was added alongside Java 11's JVMTI implementation; the capability still must be checked.

When using multiple JVMTI environments/agents, do not take a pointer from one agent and attach another agent's callbacks arbitrarily.

## 5. Capabilities: Prerequisite Before Registering Events

`SampledObjectAlloc` is an **optional capability**. You must check whether the current JVM can grant it:

```cpp
jvmtiCapabilities potential{};
if (ti->GetPotentialCapabilities(&potential)
        != JVMTI_ERROR_NONE) {
    return JNI_ERR;
}
if (!potential.can_generate_sampled_object_alloc_events) {
    return JNI_ERR; // Runtime does not provide the capability.
}

jvmtiCapabilities requested{};
requested.can_generate_sampled_object_alloc_events = 1;
if (ti->AddCapabilities(&requested)
        != JVMTI_ERROR_NONE) {
    return JNI_ERR;
}
```

This is an **excerpt** of an init method. Error `JVMTI_ERROR_MUST_POSSESS_CAPABILITY` indicates the agent called an event/sampling function without possessing the corresponding capability.

Why **not request all capabilities**: many debugging/profiling permissions can alter JVM optimization paths or increase overhead, and some capabilities conflict across agents. Following the principle of least privilege, request only the capability needed.

If a service permits starting without the profiler active, production can opt for **graceful degradation** with clear logging rather than failing startup. The demo uses fail-fast to avoid claiming "sampling active" when sampling could not be enabled.

## 6. The `SampledObjectAlloc` Callback: Signature and Semantics

Java 11 JVMTI specification:

```cpp
void JNICALL on_sample(
    jvmtiEnv* jvmti_env,
    JNIEnv* jni_env,
    jthread thread,
    jobject object,
    jclass object_klass,
    jlong size);
```

The callback is invoked only when an allocation is **selected as a sample**, not on every allocation when interval is positive. Parameters:

| Parameter | Meaning | Usage Rules |
| --- | --- | --- |
| `jvmti_env` | Environment emitting the event | Do not use outside valid phases/lifecycle |
| `jni_env` | JNI of the current callback thread | Do not retain for use on another thread |
| `thread` | Thread creating the object | JNI reference valid only within allowed scope |
| `object` | Newly allocated object, passed as a **JNI local reference** | Do not store raw pointer for post-callback processing |
| `object_klass` | Java class of the object, also a JNI local reference | Do not retain past callback without proper reference creation |
| `size` | Size of the allocated object, in **bytes** | Size of the **sampled object**, not total heap |

The event is emitted in the **live phase**. Inside the callback, avoid work that could allocate Java objects or trigger recursive sampling callbacks. Key recommendations from the JVMTI spec:

- Callbacks are invoked synchronously on the event-executing thread, and the JVM **does not automatically queue** them for the agent.
- Callbacks must be **re-entrant**, as they can execute concurrently across many application threads.
- A JNI call inside a callback can raise a Java exception and **overwrite the application's pending exception** if mishandled.
- A slow callback prolongs the application thread's object allocation path; overhead does not sit solely on a profiler thread.
- Receiving object/thread/class info in a callback does not mean references remain valid afterward.
- Do not assume every callback comes with a pre-resolved stack trace; capturing stacks requires selective collection with separate overhead and JVMTI rules.

**Do not confuse with `JVMTI_EVENT_VM_OBJECT_ALLOC`:** that event has different semantics covering VM-allocated objects; JEP 331 targets sampled object allocations during program execution, including allocations you want to observe statistically.

## 7. Configuring Sampling Interval: Byte Budget, Not Object Count

`SetHeapSamplingInterval(jint sampling_interval)` has existed since Java 11. Per the JVMTI spec:

- Each thread maintains a counter of **allocated bytes**.
- A sampled event is emitted via a **pseudo-random** mechanism averaging roughly `sampling_interval` bytes allocated **per thread** between samples.
- **Default is 512 KiB** on JVMs implementing this specification.
- `sampling_interval = 1024 * 1024` is a test value of **1 MiB**, typically yielding fewer callbacks than 1 KiB.
- `sampling_interval = 0` requests an event for nearly every supported allocation once the setting takes effect; **very high cost**, should not be used by default in production.
- Changing the interval **does not take effect synchronously across all threads immediately**; further allocations are needed for internal state to update.
- Negative arguments are invalid and may return `JVMTI_ERROR_ILLEGAL_ARGUMENT`.

```cpp
const jint interval_bytes = 1024 * 1024; // 1 MiB
jvmtiError err = ti->SetHeapSamplingInterval(interval_bytes);
if (err != JVMTI_ERROR_NONE) {
    return JNI_ERR;
}
```

This is an **init excerpt** with `jvmtiEnv* ti`. Depending on the provider, sampling support cannot be assumed across all JVMs; check capabilities and error codes before claiming it is enabled.

### 7.1. Sample Count Does Not Equal Total Allocation Count

Suppose Java code creates 4,096 `byte[8192]` arrays. The Java-requested payload is:

```text
4096 * 8192 = 33,554,432 bytes
```

Yet the agent should **not** expect to report:

```text
sample_count = 4096
sampled_object_bytes = 33,554,432
```

because that is **not guaranteed** by sampling. Besides the test's allocations, there are VM/JDK allocations, array headers/alignment, and JIT optimizations; sample counts vary across runs, threads, GC, intervals, and workloads.

Even `sampled_object_bytes`, being the sum of `size` of selected objects, **is not total bytes allocated across the JVM**. Estimating allocation rates or weighted histograms requires a **statistical method suited to the sampling mechanism**, accounting for bias and confidence; never treat `count * interval` as an exact, error-free total.

## 8. C++ Native Agent Example: Lifecycle, Callback, and Atomic Counters

This example intentionally **does not retain `jobject`, does not call JNI inside the hot callback, does not allocate unbounded queues, and does not log every sample**. It clearly shows the mandatory steps in Java 11 JVMTI.

File **`heap_sample_agent.cpp`**:

```cpp
#include <jni.h>
#include <jvmti.h>
#include <atomic>
#include <cstdio>

static std::atomic<unsigned long long> g_samples{0};
static std::atomic<unsigned long long> g_sampled_bytes{0};
static std::atomic<bool> g_enabled{false};
static std::atomic<bool> g_started{false};
static std::atomic<bool> g_reported{false};

static void report_once() {
    if (!g_started.load(std::memory_order_acquire)) {
        return;
    }
    if (g_reported.exchange(true, std::memory_order_acq_rel)) {
        return;
    }
    std::fprintf(
        stderr,
        "[heap-agent] samples=%llu sampled_object_bytes=%llu\n",
        g_samples.load(std::memory_order_relaxed),
        g_sampled_bytes.load(std::memory_order_relaxed));
}

static void JNICALL on_sample(
        jvmtiEnv*,
        JNIEnv*,
        jthread,
        jobject,
        jclass,
        jlong size) {
    if (!g_enabled.load(std::memory_order_acquire)) {
        return;
    }
    g_samples.fetch_add(1, std::memory_order_relaxed);
    if (size > 0) {
        g_sampled_bytes.fetch_add(
            static_cast<unsigned long long>(size),
            std::memory_order_relaxed);
    }
}

static void JNICALL on_vm_death(jvmtiEnv*, JNIEnv*) {
    // JVM emits no events after VMDeath; report once.
    g_enabled.store(false, std::memory_order_release);
    report_once();
}

static jint configure(JavaVM* vm) {
    if (g_started.load(std::memory_order_acquire)) {
        return JNI_ERR; // Demo only supports single init.
    }

    jvmtiEnv* ti = nullptr;
    if (vm->GetEnv(reinterpret_cast<void**>(&ti),
                   JVMTI_VERSION_1_2) != JNI_OK ||
        ti == nullptr) {
        return JNI_ERR;
    }

    jvmtiCapabilities potential{};
    if (ti->GetPotentialCapabilities(&potential)
            != JVMTI_ERROR_NONE ||
        !potential.can_generate_sampled_object_alloc_events) {
        return JNI_ERR;
    }

    jvmtiCapabilities requested{};
    requested.can_generate_sampled_object_alloc_events = 1;
    if (ti->AddCapabilities(&requested)
            != JVMTI_ERROR_NONE) {
        return JNI_ERR;
    }

    jvmtiEventCallbacks callbacks{};
    callbacks.SampledObjectAlloc = &on_sample;
    callbacks.VMDeath = &on_vm_death;
    if (ti->SetEventCallbacks(
            &callbacks, sizeof(callbacks)) != JVMTI_ERROR_NONE) {
        return JNI_ERR;
    }

    const jint interval_bytes = 1024 * 1024; // 1 MiB.
    if (ti->SetHeapSamplingInterval(interval_bytes)
            != JVMTI_ERROR_NONE) {
        return JNI_ERR;
    }

    g_started.store(true, std::memory_order_release);
    g_enabled.store(true, std::memory_order_release);

    if (ti->SetEventNotificationMode(
            JVMTI_ENABLE,
            JVMTI_EVENT_SAMPLED_OBJECT_ALLOC,
            nullptr) != JVMTI_ERROR_NONE) {
        g_enabled.store(false, std::memory_order_release);
        g_started.store(false, std::memory_order_release);
        return JNI_ERR;
    }

    if (ti->SetEventNotificationMode(
            JVMTI_ENABLE,
            JVMTI_EVENT_VM_DEATH,
            nullptr) != JVMTI_ERROR_NONE) {
        (void) ti->SetEventNotificationMode(
            JVMTI_DISABLE,
            JVMTI_EVENT_SAMPLED_OBJECT_ALLOC,
            nullptr);
        g_enabled.store(false, std::memory_order_release);
        g_started.store(false, std::memory_order_release);
        return JNI_ERR;
    }
    return JNI_OK;
}

extern "C" JNIEXPORT jint JNICALL Agent_OnLoad(
        JavaVM* vm, char*, void*) {
    return configure(vm);
}

extern "C" JNIEXPORT jint JNICALL Agent_OnAttach(
        JavaVM* vm, char*, void*) {
    return configure(vm);
}

extern "C" JNIEXPORT void JNICALL Agent_OnUnload(JavaVM*) {
    g_enabled.store(false, std::memory_order_release);
    report_once();
}
```

### 8.1. What This Code Guarantees — and Does Not Guarantee

**Included in the example:**

- Uses `JVMTI_VERSION_1_2`, constants `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`, `JVMTI_EVENT_VM_DEATH`, and field `can_generate_sampled_object_alloc_events` per JDK headers.
- Checks capability and return errors at each critical step.
- Registers the callback table and enables events in valid lifecycle order.
- Uses only **atomic increments/loads** in the hot callback, avoiding native/Java memory allocation per sample.
- Uses `std::atomic` so multiple application threads update counts/bytes without data races on statistical variables.
- Prints results at shutdown via `VMDeath` or `Agent_OnUnload`, guarded by a flag to avoid printing twice.

**Not a complete production profiler:**

- Lacks control-plane pause/resume, configurable sampling intervals, bounded ring buffers, per-class histograms, or stack capture.
- Does not export metrics to an endpoint while running continuously; prints only on controlled shutdown.
- Does not wait for all in-flight callbacks after flipping the disable flag. In the demo, counters are **static storage surviving until process exit**, never `free()`d during callbacks, avoiding one class of use-after-free; complex agents with heap-allocated buffers need stronger synchronization/draining.
- `g_samples` and `g_sampled_bytes` grow over the process lifetime and could overflow if used unboundedly in long-running processes; production uses epochs/snapshots/resets or overflow prevention.
- `SetHeapSamplingInterval` can affect overall sampling behavior, and multiple profilers/agents may interact with the JVMTI implementation; test multi-agent setups explicitly.
- Does not classify detailed `jvmtiError`/JNI/OS errors; production should use clear error codes and resolve error names via JVMTI APIs on a **control path** in an appropriate phase (not in the hot callback).
- `Agent_OnUnload` may not run when a process is forcibly killed; do not treat the summary line as a durable audit log.

**Compilation confidence:** JVMTI signatures/constants in the C++ snippet were verified against `jvmti.h` of a modern JDK and the JVM TI 11 specification. However, this native code **must be built and run on the target compiler + JDK + OS** before use; callback execution must never be claimed to produce fixed sample counts.

### 8.2. Why Use `std::atomic`?

Callbacks can run **concurrently** from multiple application threads. `++ordinary_global_count` on an unsynchronized global variable causes a **C++ data race**, leading to undefined behavior and corrupted counts.

`fetch_add(..., std::memory_order_relaxed)` suffices for **independent counting** when the counter does not publish other data. `g_enabled` uses acquire-release load/store for state visibility. Do not treat atomic counters as guaranteeing a globally consistent multi-field snapshot: reading two counters while callbacks still arrive may capture two slightly different moments. For consistent snapshots, use epochs, buffered handoffs, or quiescence by design.

### 8.3. Why Not `printf` Inside `on_sample`?

Calling `fprintf` to stderr/files during frequent callbacks can:

- Hold I/O library locks and cause contention.
- Alter the application's allocation timing distribution.
- Saturate disk or log pipelines.
- Create overhead larger than the operation being measured.
- Distort profiler statistics via the **observer effect**.

Principle: the callback should only **record minimal data into preallocated structures**, while an exporter/control component outside the callback aggregates periodically. If a ring buffer fills up, apply a **drop and increment dropped counter** policy rather than blocking application allocation threads indefinitely.

## 9. Compiling the Native Agent and Loading with `-agentpath`

Requires **JDK headers** `jni.h`/`jvmti.h` and a native compiler matching the OS/JVM architecture. These are **sample commands on an actual build machine**; adjust paths and compiler for your environment. The native demo was not compiled in an environment lacking a C++ compiler; check compiler/ABI output when deploying.

### 9.1. Linux + GCC/Clang C++

```bash
g++ -std=c++11 -O2 -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o libheapsample.so heap_sample_agent.cpp

javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java
java -agentpath:"$(pwd)/libheapsample.so" HeapSamplingWorkload
```

If the project uses packages/classpath, add `-cp` appropriately. `JAVA_HOME` must point to a **JDK**, not a JRE/custom image missing headers; compiler architecture must match JVM architecture.

### 9.2. macOS

```bash
c++ -std=c++11 -O2 -dynamiclib \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/darwin" \
  -o libheapsample.dylib heap_sample_agent.cpp

javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java
java -agentpath:"$(pwd)/libheapsample.dylib" HeapSamplingWorkload
```

Requires matching compiler/toolchain and architecture; macOS ARM64 and x86_64 libraries cannot be mixed.

### 9.3. Windows MSVC (Developer Command Prompt)

```bat
cl /nologo /EHsc /std:c++14 /LD ^
  /I"%JAVA_HOME%\include" ^
  /I"%JAVA_HOME%\include\win32" ^
  heap_sample_agent.cpp /Fe:heapsample.dll

javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java
java -agentpath:C:\agents\heapsample.dll HeapSamplingWorkload
```

These are **sample commands**; place `heapsample.dll` at the expected path or adjust `-agentpath` to the build location. If the DLL depends on runtime libraries, the JVM environment must be able to locate them. `cl` runs in **Developer Command Prompt**, not a plain PowerShell lacking the MSVC environment. Never overwrite an agent DLL actively loaded by a JVM in production.

### 9.4. Distinguishing `-agentpath`, `-agentlib`, and `-javaagent`

| Loading Method | Intended For | Entry Point |
| --- | --- | --- |
| `-agentpath:/absolute/path/library.so` | Native JVMTI agent by explicit path | `Agent_OnLoad` |
| `-agentlib:heapsample` | Native agent by library name and library search path | `Agent_OnLoad` |
| `-javaagent:/path/agent.jar` | Java Instrumentation agent | `premain`, **not** `Agent_OnLoad` |
| Dynamic native attach | Only when runtime/permissions allow | `Agent_OnAttach` |

You cannot substitute `-javaagent` for `-agentpath` merely because both are called "agents." The two APIs have different lifecycles and privileges.

## 10. Java 11 Workload Program with Deterministic Stdout

To observe sampling, generate enough allocations and prevent complete optimization away. Create file **`HeapSamplingWorkload.java`**:

```java
public final class HeapSamplingWorkload {
    private static volatile byte[] last;

    public static void main(String[] args) {
        final int allocations = 4096;
        final int payloadBytes = 8192;

        for (int i = 0; i < allocations; i++) {
            byte[] bytes = new byte[payloadBytes];
            bytes[0] = (byte) i;
            last = bytes;
        }

        System.out.println("requested_arrays=" + allocations);
        System.out.println("requested_payload_bytes="
                + ((long) allocations * payloadBytes));
        System.out.println("last_array_length=" + last.length);
    }
}
```

Compile/run **without the agent** first:

```bash
javac --release 11 -encoding UTF-8 HeapSamplingWorkload.java
java HeapSamplingWorkload
```

**Deterministic stdout of the Java workload** — compiled with `--release 11` and verified by running:

```text
requested_arrays=4096
requested_payload_bytes=33554432
last_array_length=8192
```

When run with the native agent as in Section 9, the Java program still prints the three lines above on success; the native agent may additionally print to **stderr**:

```text
[heap-agent] samples=<varying value> sampled_object_bytes=<varying value>
```

The second line is a **format illustration**, not fixed stdout: both values can vary each run and only appear if the agent initializes, the JVM supports sampling, and the shutdown hook executes. Relative stdout/stderr ordering when merged by a terminal is **not guaranteed**.

### 10.1. Why `volatile last`?

Assigning each newly created array to a `volatile` field gives the allocation/mutation an observable effect, helping the demo avoid having all allocations optimized away in trivial ways. Even so, JIT/GC/runtime remain free to optimize details allowed by the Java Memory Model; **do not** interpret requested payload bytes as a measurement of total JVM allocation.

### 10.2. Distinguishing Types of Sizes

| Figure | Meaning | Equals Total Allocated Heap? |
| --- | --- | --- |
| `4096` | Loop iteration count creating arrays in Java source | Excludes other JVM/JDK allocations |
| `8192` | `byte[]` array payload length | Excludes array header/alignment |
| `33,554,432` | Total requested payload bytes | **No**, excludes overhead and runtime |
| Callback `size` | Size of the **sampled object** | Not the size of every object |
| `g_sampled_bytes` | Sum of `size` of **sampled objects** | **Not** total bytes allocated |
| Post-GC heap used | Live object volume + JVM specifics | Not total cumulative allocations |

Do not write an assertion `samples == 32` just because the workload generates ~32 MiB of payload at a 1 MiB interval. Sampling is random and per-thread, and the runtime allocates objects beyond demo code.

## 11. Sample Data Ownership: JNI Local Refs, Weak Refs, and Lifetimes

In a sample, `object` and `object_klass` are JNI references, not two "stable heap pointers" to hold forever:

- **JNI local references** from a callback are valid only within the corresponding JNI/local frame. Do not push raw `jobject`/`jclass` into a queue for a worker thread to read later.
- **Strong global references** (`NewGlobalRef`) keep objects alive, altering the very heap/liveness the profiler measures and increasing memory pressure; do not automatically create a strong ref for every sampled allocation.
- **Weak global references** (`NewWeakGlobalRef`) are an option in lifetime-tracking designs, yet still carry overhead/table limits and require `DeleteWeakGlobalRef` when finished; dereferencing requires checking liveness per JNI semantics.
- A sampled object may **already be dead by the time you analyze it**, even though aggregated allocation type/size metadata remains.
- `GetObjectSize` or `size` refers to the object's size at measurement time, not "how many bytes that object retains across the entire object graph."

### 11.1. A Safer Record Structure Than Raw Object References

A minimal value-only sample record:

```cpp
struct SampleRecord {
    unsigned long long sequence;
    unsigned long long sampled_size_bytes;
    unsigned long long monotonic_time_ns;
    unsigned int class_id;
    unsigned int thread_id;
};
```

This is an **illustrative schema** for a system with profiler-managed ID mapping; JVMTI **does not automatically provide** `sequence`, `monotonic_time_ns`, `class_id`, or `thread_id` in a single callback. You must assign them yourself and clarify timestamp/ID sources. **Do not copy raw JNI local refs** by casting into `class_id` or `thread_id` for long-term use.

For a basic demo, keeping **atomic count** and **sum(sampled sizes)** suffices to illustrate the lifecycle. To build a per-class histogram, extract/identify classes cleanly via JVMTI/JNI into bounded structures; never treat a local `jclass` reference as a durable ID.

### 11.2. Capturing Stack Traces Has Its Own Cost

JVMTI provides `GetStackTrace` to inspect frames. Doing so on every sampled callback can sharply increase cost:

- May need to walk frames, resolve method/class names, and handle class unloading.
- May touch metadata locks or allocate native memory.
- Stack data can reveal internal packages/methods/logic.
- Callbacks execute on the **application thread**, so heavy processing directly hurts latency.

If allocation call sites are truly needed, choose an appropriate interval, bound frame depth, free strings via JVMTI `Deallocate`, handle errors/phases/exceptions carefully, and measure overhead. This exercise omits stack capture inside the callback to avoid conflating a minimal example with a commercial profiler.

## 12. Concurrent Callbacks, Re-entrancy, and Avoiding Feedback Loops

A common flawed design:

```cpp
// Illustrative anti-pattern: do not use in a hot callback.
static std::vector<jobject> all_objects;
void bad_callback(jobject object) {
    all_objects.push_back(object);
    std::printf("new object = %p\n", object);
}
```

This **incomplete** snippet has multiple bugs:

- `std::vector` grows unboundedly, and `push_back` may reallocate native memory or hold a mutex lock if guarded.
- `jobject` from the callback is a local ref and cannot be used long-term inside a vector.
- Unsynchronized access causes a data race.
- `printf` per sample incurs heavy I/O and lock contention.
- Misassuming all samples stay alive leads to creating strong global refs, inadvertently keeping objects alive.

**Better model:**

```text
SampledObjectAlloc callback (app thread)
  |
  +-- read size / cheap counters
  +-- optionally enqueue bounded, preallocated scalar record
           |
           +-- success: exporter worker periodically aggregates
           |
           +-- full: increment dropped counter, return quickly

Exporter/control thread
  |
  +-- snapshot counts / histogram
  +-- rate-limited export
  +-- apply retention and privacy policy
```

If using a lock-free ring buffer, ensure proper memory ordering, slot ownership, backpressure, and stop/drain semantics; never use `volatile` in C++ as a substitute for atomics. For multi-producer single-consumer queues, pick a tested MPSC structure; **never** claim a mutex-guarded `std::vector` is "zero overhead."

### 12.1. Error Handling Inside Callbacks

Per the JVMTI spec, callbacks usually execute in the context of an application thread; JNI calls can leave or alter a pending Java exception. Therefore:

1. Avoid unnecessary JNI calls on the hot path.
2. If JNI must be used, check `ExceptionCheck` and preserve exception state per a verified strategy; never silently swallow business exceptions.
3. Never throw C++ exceptions across a `JNICALL` callback boundary.
4. Never create Java objects or trigger logging callbacks that cause allocation recursion.
5. Never block indefinitely on filesystem/network I/O.
6. Maintain `errors`/`drops` counters; error logging paths must be lightweight and rate-limited.
7. Native allocations/strings returned by JVMTI APIs must be freed via `Deallocate` in the right place and phase to prevent native leaks.

## 13. Pausing and Shutting Down: Distinguishing Four Operations

There are at least four distinct operations:

| Operation | Meaning | When to Use |
| --- | --- | --- |
| `JVMTI_DISABLE` event | Stops delivering new `SampledObjectAlloc` events for the environment per configuration | Pausing profiling / controlled shutdown |
| `SetEventCallbacks` changing callback table | Replaces/removes callback functions | Swapping handlers, cleanup when phase allows |
| `VMDeath` callback | JVM notifies that live lifecycle is about to end | Lightweight flush/snapshot and marking termination |
| `Agent_OnUnload` | JVM unloads the agent library | Cleaning up native resources at the right time |

### 13.1. Disabling the Event While Still in the Live Phase

Inside a control function invoked validly while the JVM is still live:

```cpp
jvmtiError error = ti->SetEventNotificationMode(
    JVMTI_DISABLE,
    JVMTI_EVENT_SAMPLED_OBJECT_ALLOC,
    nullptr);
if (error != JVMTI_ERROR_NONE) {
    // Report error cleanly in the control plane.
}
```

This is an **excerpt** requiring a valid `jvmtiEnv* ti` and an allowed phase. **Do not call it arbitrarily inside `Agent_OnUnload` when the JVM may already be dead.** Disabling the event does not mean all concurrent callbacks have finished the instant the call returns; for state that may be `free`d, design an explicit quiescence/drain mechanism.

Production code should use a state machine:

```text
CREATED -> CONFIGURED -> RUNNING -> STOPPING -> STOPPED
                              |
                              +-> FAILED (with safe cleanup)
```

**Do not** transition to `STOPPED` before completing the disable request, error handling, and contract-mandated drain. Interval or config changes can happen in `RUNNING`, but require epoch separation and safe **metadata** logging to mark when policy changed.

### 13.2. Recommended Shutdown Sequence

1. Stop accepting new start commands.
2. Transition to `STOPPING` and disable the sampled event **while still live**.
3. Prevent new callbacks from touching state about to be freed; ensure in-flight callbacks finish or state remains alive.
4. Snapshot counts/buffers with proper synchronization.
5. Flush metrics in a separate exporter with defined timeouts and access controls.
6. Clean up JNI weak/global refs, JVMTI-allocated memory, and locks/buffers if used, using their respective APIs.
7. Mark `STOPPED`; do not use invalidated `jvmtiEnv*`/`JNIEnv*` pointers.

On normal application exit, `VMDeath` occurs **before** `Agent_OnUnload` when `VMDeath` is enabled; however, neither is guaranteed across all failure modes. **Never rely solely on shutdown hooks for data requiring strict durability.**

### 13.3. Why Does the Example Only Print in `VMDeath`/`OnUnload`?

This is a short demo. Counters are never destroyed before callbacks finish, so printing a summary at the end illustrates a simple lifecycle. For services running for days, shutdown-only reporting is insufficient. Production profilers require **periodic export**, epoch snapshots, health metrics, and bounded retention, while still keeping heavy work out of the hot callback.

## 14. Which Sample Data Should Be Kept, and Which Bounded?

| Field | Diagnostic Value | Cost/Risk |
| --- | --- | --- |
| Sample `size` in bytes | Supports size histograms | Simple, easy to aggregate |
| Allocation class | Identifies heavily allocated classes | Resolving class names has overhead; cache metadata |
| Thread identifier | Identifies allocating threads | Thread names can contain internal data; do not use as request ID |
| Stack trace | Locates allocation call sites | Expensive and can expose internal code |
| Timestamp/epoch | Aligns with metric/GC timelines | Requires accurate clock/format; not passed as callback parameter |
| Weak reference/liveness | Checks whether sampled objects survive | Complex reference management, adds overhead |
| Full object graph/payload | Rarely needed to measure allocation rate | PII/secrets risk and heavy heap impact |

**Never store object payloads/contents simply because the callback provides `jobject`.** The heap can hold passwords, access tokens, user info, request bodies, and encryption keys. Profilers should aggregate technical metadata via an allowlist with appropriate retention and access controls.

### 14.1. Memory Limits for Sample Buffers

If a profiler tries to record 100,000 samples/second at 64 bytes per record, raw data alone reaches roughly:

```text
100,000 samples/s * 64 bytes = 6,400,000 bytes/s
10 minutes ≈ 3.84 GB
```

This is an **illustrative calculation** excluding queue objects/allocator overhead. An agent cannot be called "low overhead" if it retains every sample indefinitely in heap or native memory.

Apply bounds:

- Fixed queue size, e.g. `maxRecords`, sized to a measured budget.
- `droppedSamples` when the buffer is full; report drops to communicate data quality.
- `maxStackDepth` and limits on class/string lengths.
- Bounded observation duration and epoch counts.
- Aggregate into buckets rather than storing raw records if only histograms are needed.
- Export rate limits and file rotation; avoid writing hundreds of files per second.
- Controlled counter resets/rollovers without silent overflow.

## 15. Sampled Allocations and Retained Heap: Valid vs Invalid Conclusions

**Samples may legitimately suggest:**

- Which object types/call sites appear frequently in allocation activity.
- Relative changes in allocation pressure between two comparable load tests.
- Which workload groups increase allocation rate.
- Trends when varying sampling intervals/GC/JIT, noting margins of error.

**You cannot conclude from callback counts alone:**

- Total objects ever created by the JVM.
- Exact total allocated bytes.
- Which objects survive GC.
- Size of the object graph retained by a reference.
- That a class is leaking simply because it has many allocation samples.
- Exact object lifetimes without additional tracking.

To track **liveness** of sampled objects, investigate JNI weak global references combined with GC/liveness tracking on supporting JVMs. Adding strong global refs **directly alters the system under measurement**. When suspecting a memory leak, correlate **post-GC heap, GC logs/JFR metrics, and heap dump/retained-size analysis**, rather than treating allocation sampling as a heap census.

## 16. Testing the Agent and Probabilistic Results

### 16.1. Valid Test Conditions

| Scenario | Expectation |
| --- | --- |
| JDK/runtime supports capability | Agent acquires it and enables successfully |
| Runtime does not support | Agent reports a clear error; never reports sampling as active |
| Without `-agentpath` | Java workload still runs normally |
| Agent added with positive interval | Events/counters **may** appear; sample counts must not be asserted exactly |
| Very large interval | Fewer samples on average for comparable workloads |
| Small interval | More samples on average and higher overhead |
| Interval 0 | Can cause extreme overhead; not default in production |
| Multi-thread allocation | Concurrent callbacks, atomics free of data races |
| Live pause/resume | Event mode switches properly; in-flight callbacks handled |
| Normal JVM exit | Reports once if lifecycle hook fires |
| Process forcibly killed | Do not expect flush to succeed |
| Disk/exporter full fails | Emits dropped/error metrics; does not crash app per policy |
| Queue full | Drops with counting or degrades gracefully; never blocks indefinitely |
| Class/thread refs | No JNI local refs kept past callback |
| Multiple agents | No double-counting or assumption of independent overhead |
| Special modules/classloaders | No misattributed class/stack names or over-retained refs |
| Native error | Agent returns actionable init/attach error and cleans up cleanly |

### 16.2. Do Not Assert Fixed Callback Counts

A flaky test looks like:

```text
Expected samples = 32
Actual samples   = 29
Test failed
```

That is **not necessarily a bug**. Sampling intervals are averages with randomness; JIT, GC, thread interleaving, and JVM internal allocations vary across runs.

Better tests:

1. Verify the native library loads and `Agent_OnLoad`/`Agent_OnAttach` returns success.
2. Verify callback registration and enable return `JVMTI_ERROR_NONE`.
3. Run a sufficiently large workload across multiple iterations in a controlled environment.
4. Measure the **distribution** of sampled events/overhead instead of a single exact sample count.
5. Test small vs large intervals, checking the statistical trend given sufficient samples.
6. Verify `sampled_object_bytes` is never mislabeled as `total_allocated_bytes`.
7. Benchmark baseline vs enabled sampling on p95/p99 latency, CPU, GC, and RSS/native heap.
8. Verify shutdown neither crashes nor hangs and leaks no buffers/refs.
9. Record JVM/vendor/version, thread count, GC, warm-up, runtime duration, and interval.

### 16.3. Independently Verified Java Code

`HeapSamplingWorkload.java` from Section 10 was **compiled and executed** with `--release 11`, producing deterministic stdout:

```text
requested_arrays=4096
requested_payload_bytes=33554432
last_array_length=8192
```

Meanwhile, agent-reported sample counts are **non-deterministic**. The lesson therefore separates **exact assertions** (Java workload) from **statistical evaluation** (sampled callbacks).

## 17. Common Mistakes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Treating `SampledObjectAlloc` as a callback for every allocation | Wrong total counts | Understand probabilistic/average interval sampling |
| Forgetting to request `can_generate_sampled_object_alloc_events` | Enable/config fails | `GetPotentialCapabilities` + `AddCapabilities` |
| Setting callback without enabling event | Zero samples | Both `SetEventCallbacks` **and** `SetEventNotificationMode` |
| Enabling without installing callback | No events received | Register both steps |
| Taking `JNIEnv*` in OnLoad as if on a live thread | Wrong-phase API call | Distinguish `JavaVM*`, `jvmtiEnv*`, `JNIEnv*` |
| Calling `SetHeapSamplingInterval(-1)` | Illegal argument | Use byte interval >= 0, positive recommended |
| Picking interval 0 on heavy-load services | Very high overhead | Use positive intervals and benchmark |
| Assuming interval changes take effect instantly | Misinterpreted sample epochs | Record config-change timestamp, wait for stabilization |
| Using unsynchronized `std::vector` in callback | Data race / crash | Thread-safe atomics or bounded queues |
| `printf` per sample | Slows app, floods logs | Counters/aggregation, separate exporter |
| Retaining raw `jobject` after callback | Invalidated reference | Keep only scalar metadata or managed weak/global refs |
| Holding strong global refs to every sampled object | Prevents reclamation, skews profiler | Avoid strong refs; evaluate weak refs |
| Forgetting JVMTI `Deallocate` | Native memory leak | Free per corresponding API contract |
| Claiming `sum(sampled size)` is total heap | Wrong conclusion | Clearly label sampled bytes vs estimated vs retained |
| Treating heavy sampled allocations as a memory leak | May only be temporary objects | Check live heap/retained graph/GC |
| Using `JVMTI_EVENT_VM_OBJECT_ALLOC` as a replacement | Missed events/wrong semantics | Use `SAMPLED_OBJECT_ALLOC` for this goal |
| Using `-javaagent` for a DLL | Wrong entry point | `-agentpath`/`-agentlib` for native |
| Expecting `Agent_OnUnload` to run on `kill -9` | May never execute | Periodic export and a separate durable pipeline |
| Freeing state right on disable without waiting for callbacks | Use-after-free | Quiescence/drain or static storage lifetime |
| Calling live-only JVMTI after VM death | Phase error/crash | Clean up per phase; avoid arbitrary JVMTI calls on unload |
| Putting raw object contents/stacks on public dashboards | Sensitive data leak | Allowlists, access control, retention |
| Asserting exact 32 samples in a unit test | Flaky due to probabilistic sampling | Statistical testing, never hardcode exact samples |

## 18. Pre-Production Checklist

- [ ] Clearly defined the goal: allocation pressure, hot allocation sites, or **retained leak**? Not conflating them?
- [ ] Using Java 11+ JVM TI properly and verified the provider implements the capability?
- [ ] Native library matches the target JVM's signatures, ABI, arch, and compiler?
- [ ] Distinguished `Agent_OnLoad`/`Agent_OnAttach`/`VMDeath`/`Agent_OnUnload`?
- [ ] Requested only `can_generate_sampled_object_alloc_events`, avoiding excess permissions?
- [ ] Both `SetEventCallbacks` and `SetEventNotificationMode` succeeded?
- [ ] `SetHeapSamplingInterval` is valid and sufficiently sparse per benchmarks?
- [ ] Callback avoids unbounded allocations/logs/blocking and is safe under concurrent calls?
- [ ] Never retains `JNIEnv*` or local `jobject`/`jclass` past the callback?
- [ ] If using weak refs/tags/stacks, have a liveness/cleanup/cost plan?
- [ ] Aggregation/buffers have capacity, drop policy, epochs, and overflow handling?
- [ ] `sample_count`/`sampled_object_bytes` are not presented as exact total heap?
- [ ] Pause/stop mechanism runs in **live phase**, preventing in-flight callbacks from touching freed state?
- [ ] Periodic export/retention implemented for long-running services, not just `OnUnload`?
- [ ] Tested unsupported runtimes, disabled attach, multiple agents, and abnormal shutdowns?
- [ ] Measured baseline vs enabled CPU, p95/p99 latency, RSS, native heap, and GC?
- [ ] Class/thread/stack data excludes secrets/PII and enforces access controls?
- [ ] Versioning and re-testing planned after JDK upgrades or GC/architecture changes?

## 19. Practice Exercises with Answers

**Exercise 1.** An agent sets `callbacks.SampledObjectAlloc` without calling `SetEventNotificationMode`. Why are there no samples?

**Answer:** Per JVMTI, callbacks must be both **registered and enabled**; setting the callback table does not automatically enable the event.

**Exercise 2.** `GetPotentialCapabilities` returns `can_generate_sampled_object_alloc_events = false`. Should you still call `SetHeapSamplingInterval` and ignore the return code?

**Answer:** No. It is an optional capability; report unsupported and either fail-fast or degrade gracefully with accurate status per policy. Never present fake sampling metrics.

**Exercise 3.** An app creates 4,096 8 KiB payload arrays with a 1 MiB agent interval. Can you assert the callback fires exactly 32 times?

**Answer:** No. The interval is a pseudo-random byte/thread average, alongside JVM allocations, headers/alignment, and JIT effects. Only the Java workload's stdout has fixed counts/payloads.

**Exercise 4.** Why should the `SampledObjectAlloc` callback not call `NewGlobalRef` on every object?

**Answer:** Strong global refs keep objects alive, distorting liveness/heap and increasing memory; lifetime tracking requires reviewed alternatives such as weak refs with cleanup.

**Exercise 5.** Can you push `JNIEnv*` and `jobject` from the callback into a vector for a native worker to read later?

**Answer:** No. `JNIEnv*` is per-thread; `jobject` is issued as a callback-scoped local ref with a limited lifetime. Transfer only scalar metadata or properly managed references.

**Exercise 6.** Why is `std::atomic.fetch_add(relaxed)` suitable for two independent counters?

**Answer:** It guarantees each increment is atomic, preventing data races without needing ordering between counters and other data. However, reading both counters concurrently does not automatically give a transactionally consistent snapshot.

**Exercise 7.** Is `Agent_OnUnload` sufficient to guarantee saving all samples when a pod is killed?

**Answer:** No. On forced kills or crashes, the hook may not run. Use periodic exports, quotas, and separate retention if higher durability is required.

**Exercise 8.** Does a class with very many allocation samples definitely cause a memory leak?

**Answer:** No. It may simply be creating many short-lived temporary objects. A leak requires checking retained/live heap, GC, and object references over time.

**Exercise 9.** When changing the sampling interval from 1 MiB down to 256 KiB at runtime, what must you note?

**Answer:** Call `SetHeapSamplingInterval` in a valid phase, check errors/capabilities, record the epoch change, wait for per-thread state updates, and benchmark overhead; do not assume event frequency shifts instantaneously or precisely.

**Exercise 10.** An agent uses `-javaagent:heapsample.dll`. Will it work as a native JVMTI agent?

**Answer:** No. `-javaagent` is for Java Instrumentation JARs (typically `premain`/`agentmain`). JVMTI DLLs use `-agentpath` or `-agentlib`, with `Agent_OnLoad`/`Agent_OnAttach` respectively.

## 20. Summary and References

**Remember the model:**

```text
Load/Attach agent
  -> request capability
  -> register callback
  -> set interval
  -> enable sampled event
  -> record bounded scalar metadata
  -> aggregate/export with privacy and quotas
  -> disable/drain/cleanup while phases permit
  -> VMDeath / Agent_OnUnload
```

**Three crucial distinctions:** (1) callbacks observe **sampled allocations**, not every allocation; (2) `size`/sampled bytes are not retained heap; (3) a JVMTI native agent runs inside the process and must manage thread safety, JNI references, failures, and shutdown like production systems code. For applications that prefer not to maintain a native agent, consider vetted profilers/JFR rather than building production native code straight from a sample.

**Official, still-applicable references:**

- [Oracle Java SE 11 — JVM Tool Interface, Overview and Agent Start-Up/Shutdown](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html): `Agent_OnLoad`, `Agent_OnAttach`, `Agent_OnUnload`, phases, callback model.
- [Oracle Java SE 11 — Heap Monitoring / SetHeapSamplingInterval](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html#HeapMonitoring): sample intervals, capability, error semantics.
- [Oracle Java SE 11 — Sampled Object Allocation event](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html#SampledObjectAllocation): callback arguments, live phase, 512 KiB default.
- [Oracle Java SE 11 — Event Management](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html#EventManagement): `SetEventCallbacks` and `SetEventNotificationMode`.
- [OpenJDK JEP 331 — Low-Overhead Heap Profiling](https://openjdk.org/jeps/331): introduces JVMTI sampling in Java 11.
- [Oracle Java SE 11 — Java launcher / -agentpath](https://docs.oracle.com/en/java/javase/11/tools/java.html): loading native JVMTI agents at startup.
- [Oracle JNI specification](https://docs.oracle.com/en/java/javase/11/docs/specs/jni/index.html): local/global/weak JNI references, ownership, and thread handling.
- [Oracle Java SE 25 — JVM Tool Interface](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): same sampling mechanism continues to be supported on modern runtimes.
