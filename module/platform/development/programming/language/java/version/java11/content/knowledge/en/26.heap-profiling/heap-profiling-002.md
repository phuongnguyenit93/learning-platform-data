# SampledObjectAlloc and JVM Support (Heap Profiling, Java 11+)

**Parent topic: Heap profiling.** When a Java application continuously creates objects, heap occupancy after a GC may sometimes remain low while CPU, GC activity, and latency increase. To identify **where objects are being allocated** without recording every allocation, JDK 11 introduced the **`SampledObjectAlloc`** event into the JVM Tool Interface (**JVMTI**) via **JEP 331 — Low-Overhead Heap Profiling**. A native profiler can receive callbacks when the JVM selects an object allocation as a sample, obtaining its size, class, thread, and—depending on policy—querying the stack to find the call site.

**Key takeaway:** `SampledObjectAlloc` is a **JVMTI event (Java 11+)**, *not* the `jdk.ObjectAllocationSample` event of **Java Flight Recorder (JFR)**. The JFR event named `jdk.ObjectAllocationSample` was only added in **JDK 16**. Furthermore, a standard JVMTI API does not guarantee every JVM supports it: an agent must check and request the **optional capability** `can_generate_sampled_object_alloc_events` on the actual runtime. This knowledge **remains applicable today**, without needing to rely on legacy pre-Java 11 approaches.

This lesson explains sampling, capability negotiation, `SetHeapSamplingInterval`, event notification, statistical limitations, how to build a working Java 11 native agent on Linux, and how to choose modern JFR when JVMTI is unsuitable. The Java programs use APIs still supported today; requirements for JDK 17+ are explicitly noted where applicable.

## 1. How Allocation Profiling Differs from Heap Dumps and Memory Leak Analysis

A program can allocate gigabytes of objects in a few minutes while using very little heap at any instant, because many objects die quickly and are reclaimed by GC.

```java
for (int i = 0; i < 10_000; i++) {
    byte[] temporary = new byte[16 * 1024];
    consume(temporary);
}
```

This is an **illustrative snippet**: `consume(byte[])` must be declared separately. It demonstrates the idea of generating many allocations; the compiler/JIT may optimize differently depending on how the data is actually used.

| Question | Appropriate Tool | What Must Not Be Inferred |
| --- | --- | --- |
| Where and at what rate are objects allocated? | Allocation sampling/profiling, stack attribution | Does not automatically tell whether objects live long |
| Which objects still occupy the heap? | Heap histogram/dump, retained-size analysis | Does not show all objects allocated and already GC'd |
| Why is GC slow? | GC logs, JFR GC events, and heap metrics | Cannot rely solely on allocation callbacks |
| Which method uses the most CPU? | CPU profiler and JFR execution samples | Allocation count is not CPU time |
| Is there a memory leak? | Live set over time, heap dump/dominator | An allocation sample does not prove a leak |

**The JVMTI event fires when an object is allocated**, not when the object is still alive in the heap at the present moment. A sampled object may already be dead before the profiling file is viewed. If you want to track live/dead objects, you need properly designed weak references, tagging, or GC analysis mechanisms.

## 2. What Is SampledObjectAlloc?

JVMTI is a native interface for agents, profilers, and debuggers running **inside** the JVM. Java 11 added:

- `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` (event number **86**), callback named `SampledObjectAlloc`.
- Capability `can_generate_sampled_object_alloc_events`.
- Function `SetHeapSamplingInterval(jint sampling_interval)` to adjust the average interval in **allocated bytes**.

Diagram:

```text
Java application: new Object(), new byte[], libraries, JNI, ...
                         |
                         v
               Java heap allocation
                         |
                 JVMTI heap sampler
                         |
                selected allocation?
                  /             \
                no              yes
                |                |
                v                v
          no callback     SampledObjectAlloc(
                            jvmtiEnv, JNIEnv,
                            thread, object, klass, size)
                                      |
                                      v
                        native profiler aggregate results
```

An agent receiving a sample can inspect the **object's class**, **object size**, and **allocating thread**. It can capture call stacks with `GetStackTrace` or a corresponding profiler mechanism, but must account for overhead and keep the callback short.

### Do Not Confuse It with VMObjectAlloc

JVMTI has long had a `VMObjectAlloc` event. It describes allocations performed directly by the VM in certain cases; it is **not** a source covering every bytecode `new` instruction. `SampledObjectAlloc` is an allocation sampling mechanism with broader application coverage for heap profiling.

| Mechanism | Meaning |
| --- | --- |
| `SampledObjectAlloc` | JVMTI statistically samples a Java heap allocation |
| `VMObjectAlloc` | JVM TI event for allocations performed directly by the VM per specific rules |
| `ObjectFree` | JVMTI event when a tagged object is freed; serves a different analysis |
| `jdk.ObjectAllocationSample` | JFR event, added in JDK 16 |
| `jdk.ObjectAllocationInNewTLAB` | JFR event present in Java 11, with different semantics/overhead |
| `jdk.ObjectAllocationOutsideTLAB` | JFR event present in Java 11, with different semantics/overhead |

## 3. How Does Sampling Work?

Per the JVMTI specification, each thread has a counter for bytes allocated since the last sample, combined with a **semi-random** sampling point. This helps avoid bias when an application has a uniform, repeating allocation pattern.

- The documented default is **512 KB** (524,288 bytes on average per sample).
- After each average interval, an allocation is selected to be reported via callback.
- It is **not** a timer: the interval is measured in **bytes**, not seconds.
- It does **not** mean strictly one event per 512 KB: the actual intervals and selected objects can vary.
- Per-thread tracking/sampling means sample distribution is influenced by thread count and workload patterns.
- When changing the interval, the JVM may require additional allocations to update sampling state; taking effect on the very next allocation is not guaranteed.

Conceptual example:

```text
Thread A:
[16KB][64KB][4KB][100KB][...sample...][8KB]...
           semi-random interval

Thread B:
[256B][256B][...][...sample...]...
           separate counter

Over a long period: sample count is proportional to allocation volume,
but does not give exact object counts or total bytes per interval.
```

### SetHeapSamplingInterval

JVMTI signature:

```c
jvmtiError SetHeapSamplingInterval(
    jvmtiEnv *env, jint sampling_interval);
```

Calling through the C function table:

```c
jvmtiError err =
    (*ti)->SetHeapSamplingInterval(ti, 512 * 1024);
```

**The snippet above is illustrative**, assuming `jvmtiEnv *ti` has been created and the agent possesses the capability.

| Interval | Average Meaning | Trade-off |
| --- | --- | --- |
| `0` | Attempts to sample **every supported allocation** | Very high overhead; test only under controlled conditions |
| `1024` bytes | Roughly 1 KB/sample | Many callbacks; can be noisy and heavy |
| `65536` bytes | Roughly 64 KB/sample | More detail, higher cost |
| `524288` bytes | Roughly 512 KB/sample | Default value documented by JVMTI |
| `4194304` bytes | Roughly 4 MB/sample | Fewer samples, reduced overhead |

**Critically important:** `SetHeapSamplingInterval(0)` **does not disable sampling**. To stop events, use `SetEventNotificationMode(JVMTI_DISABLE, JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, ...)` or a properly designed profiler management mechanism. A negative argument returns `JVMTI_ERROR_ILLEGAL_ARGUMENT`; calling without the capability may return `JVMTI_ERROR_MUST_POSSESS_CAPABILITY`.

In production, choose a statistically meaningful interval and measure real overhead. Do not enable system-wide every-allocation sampling just to build an "exact" counter table.

## 4. What Data Does the Callback Receive?

Signature in the JVMTI spec:

```c
void JNICALL SampledObjectAlloc(
    jvmtiEnv *jvmti_env,
    JNIEnv *jni_env,
    jthread thread,
    jobject object,
    jclass object_klass,
    jlong size);
```

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `jvmti_env` | Agent's JVMTI environment | Used to call JVMTI functions in valid phases |
| `jni_env` | Associated thread's JNI environment | Do not share with other threads |
| `thread` | Thread performing the allocation | Used to capture stack if needed by profiler |
| `object` | JNI local reference to the sampled object | Do not retain outside callback without valid reference management |
| `object_klass` | JNI local reference to the object's class | Used to classify the object |
| `size` | Size of the **selected object**, in bytes | Not the JVM's total allocated bytes |

The callback occurs **after** the object allocation is performed. Class/size/stack can be combined to identify call sites causing allocation pressure. However:

- Stacks are affected by JIT inlining, native frames, and debug metadata; exact source lines are not always guaranteed.
- Do not log every sample, perform expensive I/O, or create countless additional objects from the callback; doing so skews measurements and increases overhead.
- JNI local references must not be retained arbitrarily beyond the callback's lifecycle.
- If you need to track an object after the callback, design appropriate weak-reference/tagging logic. Profiler strong refs can **artificially keep objects alive**.
- Do not infer GC behavior or memory leaks from allocation callbacks alone.

## 5. The Capability Is Optional: Not Every JVM Supports It

The Java 11 specification marks `SampledObjectAlloc` and `SetHeapSamplingInterval` as **Optional Functionality**. Therefore, a JVM that provides JVMTI in general but does not grant this capability still conforms to the specification.

An agent must perform:

```text
JavaVM
  |
  +-- GetEnv(...JVMTI_VERSION_1_2)
  |        +-- fail -> no suitable JVMTI interface
  |
  +-- GetPotentialCapabilities
  |        +-- bit can_generate_sampled_object_alloc_events = 0
  |                     -> UNSUPPORTED/UNAVAILABLE in current phase
  |
  +-- AddCapabilities(requested)
  |        +-- error -> not granted
  |
  +-- GetCapabilities
  |        +-- bit still 0 -> do not proceed
  |
  +-- SetHeapSamplingInterval
  |
  +-- SetEventCallbacks
  |
  +-- SetEventNotificationMode(
  |         JVMTI_ENABLE,
  |         JVMTI_EVENT_SAMPLED_OBJECT_ALLOC,
  |         NULL)
  |
  +-- SampledObjectAlloc callbacks
```

**Distinguishing the three check functions:**

1. `GetPotentialCapabilities`: capabilities **available to request** at the current time/phase. Absence of this bit may mean the JVM does not support it or no longer allows requesting it in that phase.
2. `AddCapabilities`: actually **requests the permission**. Must check `jvmtiError`; the result cannot be ignored.
3. `GetCapabilities`: verifies the agent **now possesses** that bit after requesting it.

**`java -version` is not a capability probe.** It only reports build/version/vendor; HotSpot, OpenJ9, GraalVM, native-image, or minimal runtimes have varying levels of support. Do not conclude from "Java 11+" or "JFR.start works" that JVMTI `SampledObjectAlloc` is available.

In production environments, multiple agents may compete for capabilities or set different sampling intervals; review profiler policies and test on the actual runtime.

## 6. C Native Agent Example: Checking Capability Then Recording Samples

This is a **real JVMTI program**, not simulated with Java object counters. It runs on **Linux + JDK 11+ with `jvmti.h` + GCC supporting C11**. On Windows/macOS, you must adapt the toolchain, platform includes, and shared library extension. The agent is loaded at JVM startup, not attached to an already-running process.

### File `sampled_alloc_agent.c`

```c
#include <jni.h>
#include <jvmti.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

static atomic_ullong samples = 0;
static atomic_ullong sampled_object_bytes = 0;

static void JNICALL on_sample(
        jvmtiEnv *ti, JNIEnv *jni,
        jthread thread, jobject object,
        jclass object_klass, jlong size) {
    // Do not retain JNI references; callback must be short and thread-safe.
    (void)ti; (void)jni; (void)thread;
    (void)object; (void)object_klass;

    atomic_fetch_add_explicit(&samples, 1ULL,
                              memory_order_relaxed);
    if (size > 0) {
        atomic_fetch_add_explicit(
            &sampled_object_bytes,
            (unsigned long long)size,
            memory_order_relaxed);
    }
}

static jint fail(const char *phase, jvmtiError err) {
    fprintf(stderr, "JVMTI error at %s: %d\n", phase, (int)err);
    return JNI_ERR;
}

JNIEXPORT jint JNICALL Agent_OnLoad(
        JavaVM *vm, char *options, void *reserved) {
    (void)options;
    (void)reserved;
    jvmtiEnv *ti = NULL;

    jint jniStatus =
            (*vm)->GetEnv(vm, (void **)&ti, JVMTI_VERSION_1_2);
    if (jniStatus != JNI_OK || ti == NULL) {
        fprintf(stderr, "JVMTI interface unavailable\n");
        return JNI_ERR;
    }

    jvmtiCapabilities potential;
    memset(&potential, 0, sizeof(potential));
    jvmtiError err =
            (*ti)->GetPotentialCapabilities(ti, &potential);
    if (err != JVMTI_ERROR_NONE) {
        return fail("GetPotentialCapabilities", err);
    }

    if (!potential.can_generate_sampled_object_alloc_events) {
        fprintf(stderr,
                "UNSUPPORTED: sampled allocation capability\n");
        return JNI_ERR;
    }

    jvmtiCapabilities requested;
    memset(&requested, 0, sizeof(requested));
    requested.can_generate_sampled_object_alloc_events = 1;

    err = (*ti)->AddCapabilities(ti, &requested);
    if (err != JVMTI_ERROR_NONE) {
        return fail("AddCapabilities", err);
    }

    jvmtiCapabilities granted;
    memset(&granted, 0, sizeof(granted));
    err = (*ti)->GetCapabilities(ti, &granted);
    if (err != JVMTI_ERROR_NONE) {
        return fail("GetCapabilities", err);
    }
    if (!granted.can_generate_sampled_object_alloc_events) {
        fprintf(stderr, "Sampled allocation capability not granted\n");
        return JNI_ERR;
    }

    err = (*ti)->SetHeapSamplingInterval(ti, 512 * 1024);
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetHeapSamplingInterval", err);
    }

    jvmtiEventCallbacks callbacks;
    memset(&callbacks, 0, sizeof(callbacks));
    callbacks.SampledObjectAlloc = &on_sample;

    err = (*ti)->SetEventCallbacks(
            ti, &callbacks, (jint)sizeof(callbacks));
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetEventCallbacks", err);
    }

    err = (*ti)->SetEventNotificationMode(
            ti, JVMTI_ENABLE,
            JVMTI_EVENT_SAMPLED_OBJECT_ALLOC, NULL);
    if (err != JVMTI_ERROR_NONE) {
        return fail("SetEventNotificationMode", err);
    }

    fprintf(stderr,
            "SampledObjectAlloc enabled: interval=524288 bytes\n");
    return JNI_OK;
}

JNIEXPORT void JNICALL Agent_OnUnload(JavaVM *vm) {
    (void)vm;

    unsigned long long count =
            atomic_load_explicit(&samples, memory_order_relaxed);
    unsigned long long sizes =
            atomic_load_explicit(&sampled_object_bytes,
                                 memory_order_relaxed);

    fprintf(stderr, "sample callbacks: %llu\n", count);
    fprintf(stderr,
            "sum of sampled object sizes: %llu bytes\n", sizes);
}
```

### What Does This Agent Do?

- Obtains the JVMTI environment, checks the potential capability, grants it, and verifies again before enabling the event.
- Sets a 512 KB interval. The callback updates atomic counters so there is no data race when multiple Java threads allocate.
- Does not call Java code, retain references beyond the callback, or print logs on each allocation.
- Prints results in `Agent_OnUnload` when the JVM exits **normally**. If the JVM crashes or is killed abruptly, cleanup may not run and demo data can be lost.
- Returns `JNI_ERR` when unsupported, meaning **the demo intentionally refuses to start the JVM** to report the error clearly. A production profiler must have a fallback/feature flag and must not prevent a service from starting simply because profiling is unavailable.

**The metric `sum of sampled object sizes` is the sum of sizes of objects actually selected as samples**, not total allocation traffic. Estimating bytes allocated per stack requires an appropriate sampling/weighting model. Do not simply multiply callback count by 512 KB and claim an exact measurement.

## 7. Java 11 Workload for the Agent

The following Java file creates `byte[]` arrays and retains some objects via a ring buffer. This ensures enough actual heap allocations occur to observe the sampler instead of assuming a source-level allocation count is always preserved by the JIT.

### File `HeapSampleWorkload.java`

```java
public final class HeapSampleWorkload {
    private static volatile byte[][] retained;

    public static void main(String[] args) {
        final int count = 20_000;
        final int size = 16 * 1024;

        byte[][] ring = new byte[256][];
        for (int i = 0; i < count; i++) {
            byte[] block = new byte[size];
            block[0] = (byte)i;
            ring[i % ring.length] = block;
        }

        retained = ring;
        System.out.println("allocated blocks: " + count);
        System.out.println("block payload bytes: " + size);
    }
}
```

Compile on **Linux + JDK 11+ + GCC** (requires `$JAVA_HOME/include/jni.h` and `jvmti.h`):

```bash
javac --release 11 -encoding UTF-8 HeapSampleWorkload.java

gcc -std=c11 -O2 -fPIC -shared \
  -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" \
  sampled_alloc_agent.c -o libsampled_alloc_agent.so

java -Xmx128m -agentpath:"$(pwd)/libsampled_alloc_agent.so" \
  HeapSampleWorkload
```

Make sure `JAVA_HOME` points to a real JDK containing headers and a compatible Java version. The `\` character is **Bash** line-continuation syntax; do not copy it verbatim into PowerShell.

Successful output looks like:

```text
SampledObjectAlloc enabled: interval=524288 bytes
allocated blocks: 20000
block payload bytes: 16384
sample callbacks: <varying-value>
sum of sampled object sizes: <varying-value> bytes
```

**The first two lines/block values are fixed in the demo**, whereas `sample callbacks` and total sampled sizes **do not have fixed stdout**. Do not test for exact "`N` callbacks = allocated bytes divided by 524288" because sampling is random and object size overhead differs from payload.

If it logs `UNSUPPORTED`, or `AddCapabilities`/`SetEventNotificationMode` errors, the agent has correctly fulfilled its role of **reporting actual runtime support**. Do not remove capability checks to force a successful result.

## 8. Permissions, Phases, and Agent Loading Methods

`-agentpath:/full/path/libsampled_alloc_agent.so` uses `Agent_OnLoad` **at JVM startup**. It is not syntax for controlling an already-running JVM; attaching an agent at runtime requires implementing `Agent_OnAttach` along with a JVM supporting attach, proper OS permissions, security policies, and the ability to grant capabilities in the **live phase**.

Limitations to keep in mind:

1. **OnLoad vs live:** a capability might be requestable at startup but unavailable or already claimed in the live phase; always check via `GetPotentialCapabilities` at the right time.
2. **Native library:** matching architecture, ABI, toolchain, and operating system. A Linux `.so` file does not run directly on Windows.
3. **Security:** a native agent has strong privileges over the process; load only trusted agents.
4. **Containers:** a JVM inside a container may lack toolchains/headers; build outside the runtime image, copy the valid library, and grant minimal permissions.
5. **Overhead:** start with a relatively large interval, and measure CPU/latency/throughput and GC before and after.
6. **Error prevention:** disable profiling safely when the capability is missing; do not replace the main JVM with a risky debug build just to run samples.
7. **Do not assume remote attach:** default JVMTI agent commands run local/in-process. Remote control requires the profiler's own security mechanisms.

## 9. JFR and JVMTI: Two Different Event Systems

Java 11 introduced the JVMTI sample allocation mechanism, whereas the low-overhead JFR event named **`jdk.ObjectAllocationSample` appeared in JDK 16**. Oracle announced this event is enabled in the `default` and `profile` JFR presets of JDK 16, with initial throttles of 150 and 300 events/second respectively. Do not treat JDK 16 throttle numbers as permanent defaults across every JDK/provider.

| Name | Mechanism | On JDK 11 | On JDK 17/21+ |
| --- | --- | --- | --- |
| `SampledObjectAlloc` | JVMTI callback, requires capability | **Available per JEP 331 if VM supports it** | Available in JVMs that continue supporting the capability |
| `jdk.ObjectAllocationSample` | JFR event | **Not yet provided by standard Java 11 JFR** | Usually present on HotSpot with JFR |
| `jdk.ObjectAllocationInNewTLAB` | JFR event | Available, depending on enable/disable | Available, but usually disabled in the default preset |
| `jdk.ObjectAllocationOutsideTLAB` | JFR event | Available, depending on enable/disable | Available, but usually disabled in the default preset |

**Do not do this:**

```java
// Wrong: "SampledObjectAlloc" is a JVMTI event name,
// not a JFR event name that can be enabled like below.
// recording.enable("SampledObjectAlloc");
```

If using JFR, select **an actual JFR event name present in the JVM**, then check settings, throttle, sampling, and schema in the file. If using JVMTI, you must request the capability and enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC`.

### Differences in Data

The JVMTI callback provides `object_klass`, `size`, `thread`, and an object reference. For the JFR event `jdk.ObjectAllocationSample`, some JDK versions include `objectClass` and `weight` (sample weight) fields, along with thread/stack when configured. **Do not treat `weight` as if it were the `size` passed from the JVMTI callback**; they have different semantics.

## 10. Checking JFR Event Types Directly Inside the JVM

If using JFR for profiling, the following Java code lists the availability of allocation events **without assuming based on the version string**.

### File `AllocationEventAvailability.java`

```java
import java.util.HashSet;
import java.util.Set;

import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;

public class AllocationEventAvailability {
    public static void main(String[] args) {
        Set<String> eventNames = new HashSet<>();

        for (EventType type :
                FlightRecorder.getFlightRecorder().getEventTypes()) {
            eventNames.add(type.getName());
        }

        System.out.println("feature version: "
                + Runtime.version().feature());
        System.out.println("JFR allocation sample: "
                + eventNames.contains("jdk.ObjectAllocationSample"));
        System.out.println("JFR new TLAB event: "
                + eventNames.contains("jdk.ObjectAllocationInNewTLAB"));
        System.out.println("JFR outside TLAB event: "
                + eventNames.contains("jdk.ObjectAllocationOutsideTLAB"));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 AllocationEventAvailability.java
java AllocationEventAvailability
```

Stdout varies by JVM; on standard HotSpot JDK 11 you may see `JFR allocation sample` = `false`, and on HotSpot JDK 17+ usually `true`. **Do not hardcode the result in an assertion** because custom JVMs may differ. If the JFR module is absent or cannot initialize, the program may not run; that is not evidence regarding JVMTI capability.

**Limitation:** `FlightRecorder.getEventTypes()` inspects the **JFR event registry**, not JVMTI `can_generate_sampled_object_alloc_events`. A Java program does not replace the native capability probe in Section 6.

## 11. JFR Allocation Sampling Example on JDK 17+

This is a **Java 17+** program that only uses the event if the runtime actually publishes `jdk.ObjectAllocationSample`. It creates a recording, generates allocation pressure, writes a file, and counts samples. Because it is a JFR program rather than JVMTI, it does **not** perform `GetPotentialCapabilities`.

### File `JfrAllocationSampleDemo.java`

```java
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;

import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrAllocationSampleDemo {
    private static volatile byte[][] retained;

    static void allocate() {
        byte[][] ring = new byte[256][];
        for (int i = 0; i < 50_000; i++) {
            byte[] data = new byte[4096];
            data[0] = (byte)i;
            ring[i % ring.length] = data;
        }
        retained = ring;
    }

    public static void main(String[] args) throws Exception {
        Set<String> types = new HashSet<>();
        for (EventType e :
                FlightRecorder.getFlightRecorder().getEventTypes()) {
            types.add(e.getName());
        }

        if (!types.contains("jdk.ObjectAllocationSample")) {
            System.out.println("JFR allocation sample unavailable");
            return;
        }

        Path path = Path.of("allocation-sample.jfr");

        try (Recording recording = new Recording()) {
            recording.enable("jdk.ObjectAllocationSample")
                    .withStackTrace();
            recording.start();
            allocate();
            recording.stop();
            recording.dump(path);
        }

        long count = 0;
        long weight = 0;
        try (RecordingFile reader = new RecordingFile(path)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if (!"jdk.ObjectAllocationSample".equals(
                        event.getEventType().getName())) {
                    continue;
                }
                count++;
                if (event.hasField("weight")) {
                    weight += event.getLong("weight");
                }
            }
        }

        System.out.println("file created: " + path);
        System.out.println("samples observed: " + count);
        System.out.println("sum sample weights: " + weight);
    }
}
```

```bash
javac --release 17 -encoding UTF-8 JfrAllocationSampleDemo.java
java JfrAllocationSampleDemo
jfr summary allocation-sample.jfr
```

Sample count and total weight **are not fixed**; they can be very small or 0 if not enough events are emitted during the capture window, due to runtime throttling or other settings. The `.jfr` file can be viewed with JDK Mission Control, `jfr print`, or `RecordingFile`. Draw conclusions only about **observed events**; do not turn the absence of samples into proof of zero allocations.

### For an Already-Running Process

On a JVM with suitable JFR events and control permissions, a short investigation workflow:

```bash
jcmd 12345 JFR.start name=alloc settings=profile duration=60s filename=/var/tmp/alloc.jfr
jcmd 12345 JFR.check name=alloc verbose=true

# After the recording exports the file:
jfr summary /var/tmp/alloc.jfr
jfr print --events jdk.ObjectAllocationSample /var/tmp/alloc.jfr
```

**PID 12345 is illustrative only**; use the real PID. The exact event name must be supported by the JVM; on JDK 11 **do not expect** `jdk.ObjectAllocationSample` if the runtime only has the older TLAB events.

## 12. Choosing an Approach on Java 11

If you are on Java 11 and want to analyze allocations:

1. If you need **native low-overhead heap sampling**, use a profiler implementing JVMTI JEP 331 and **check the capability** as in the C example.
2. If you only have JFR and cannot use a native agent, check the event types `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`; enable them with care since overhead can be high.
3. If you need to find **retained objects**, use heap dumps/histograms and retained heap analysis, not allocation sampling alone.
4. If you can upgrade to a supported JVM, JDK 17/21+ provides JFR `jdk.ObjectAllocationSample` in runtimes offering this event; use proper JFR configuration rather than assuming it exists on JDK 11.
5. If the JVM does not support the JVMTI capability/attach, do not try to bypass security controls; choose another vendor-approved profiler/JFR tool.

The following JFR snippet only **illustrates** the API in a test environment (requires a `jdk.jfr.Recording recording` object). Enabling both TLAB events on JDK 11 can incur overhead and is **not** equivalent to the JDK 16 sampled allocation event:

```java
recording.enable("jdk.ObjectAllocationInNewTLAB")
         .withStackTrace();
recording.enable("jdk.ObjectAllocationOutsideTLAB")
         .withStackTrace();
```

JFR in Java 11 can use `.jfc` configurations to control them; capture in short windows, verify settings/thresholds with `JFR.check verbose=true`, and benchmark overhead. Do not assume each event corresponds to **one** ordinary object allocation: TLAB events and size/heap capacity fields have distinct semantics.

## 13. Reading Statistics Correctly: Sampled Size Is Not Total Allocation

Suppose a report shows:

```text
Stack A: 120 samples
Stack B:  20 samples
Stack C:   5 samples
```

You cannot simply deduce that stack A created exactly 120 objects, has 120 live objects, or allocated exactly 120 × 512 KB.

| Metric | What Can Be Understood | What Must Not Be Inferred |
| --- | --- | --- |
| JVMTI callback count | How many allocations the sampler selected in the window | Total objects created |
| Sum of callback `size` | Total size of the **sampled objects** | Total bytes allocated |
| JFR `weight` | Sample weight per JFR schema/algorithm | JVMTI callback size or live heap |
| Heap used after GC | Heap snapshot at that moment | Total allocation rate |
| GC pause duration | Duration of recorded GC events | Total request slowdown time |

To estimate allocation **rate**, you need the capture duration and an appropriate aggregation/statistical estimator. To attribute allocation pressure to a **call site**, you need stack attribution. To confirm a leak, you must analyze object retention.

### Note on Size Differences

`new byte[16384]` has a 16,384-byte payload, but on the heap there are also headers, alignment, and layout overhead; the object's `size` reported by the JVM can exceed the payload. The exact size varies by runtime and layout. Do not write tests expecting `size == array.length`.

### Do Not Blindly Divide Event Count by Thread Count

Each thread has its own sampling state, yet total pressure also depends on allocation volume and active time. To compare thread A/B, analyze observation duration, sampling interval, newly created/terminated threads, and worker context. A thread doing little work with large objects can generate different samples from a thread creating many small objects.

## 14. Testing by Properties Rather Than Fixed Counts

| Test Case | How to Execute | Valid Criterion |
| --- | --- | --- |
| JVM has capability | Run sample agent | `GetPotentialCapabilities`/`AddCapabilities`/`GetCapabilities` succeed |
| JVM lacks capability | Run on unsupported runtime | Reports UNSUPPORTED clearly; does not fabricate samples |
| Callback enabled | Agent registers event 86 properly | Samples appear under a sufficiently large workload on a supported VM |
| Larger interval | Run in staging with 4 MB | Samples are generally sparser, without a fixed ratio |
| Smaller interval | Run in staging with 64 KB | Overhead may rise; sample count is generally higher |
| Interval 0 | Test only in an isolated environment | Known to be very expensive, **do not use in production** |
| Java 11 JFR registry | Run `AllocationEventAvailability` | Do not assume `jdk.ObjectAllocationSample` appears |
| Java 17+ JFR registry | Run `AllocationEventAvailability` | Observe the runtime's actual events |
| JFR sample recording | Run `JfrAllocationSampleDemo` | File created if event exists; do not demand a fixed sample count |
| Heap leak | Compare live objects over time | Do not rely solely on allocation callbacks |

**The core QA requirement** is that support is detected accurately, the agent does not ignore errors, the workload genuinely creates allocations, and reports clearly label figures as **sampled/estimated** rather than exact counts.

## 15. Common Mistakes and How to Fix Them

| Mistake | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "Java 11 means every JVM has SampledObjectAlloc" | Optional JVMTI capability | Probe on the actual runtime and phase |
| Using `recording.enable("SampledObjectAlloc")` | Confuses JVMTI with JFR | Choose the right event namespace |
| Using `SetHeapSamplingInterval(0)` to disable | 0 means sample every supported allocation | `SetEventNotificationMode(JVMTI_DISABLE,...)` |
| Treating interval as time | It is average allocated bytes | Specify bytes as the unit |
| Thinking callbacks fire strictly every 512 KB | Semi-random, per-thread sampling | Evaluate statistically |
| Summing `size` as total allocated | Only the size of sampled objects | Use a proper estimator |
| Using `VMObjectAlloc` to count every `new` | Event has a different scope | Choose `SampledObjectAlloc` if capability supported |
| Keeping `jobject` in a global variable from callback | JNI local ref has no global lifetime | Use valid reference management |
| Logging every sampled allocation | Overhead and may create additional allocations | Buffer/aggregate compactly, apply limits |
| Updating a `long` counter unsynchronized | Callback may run on multiple threads | Atomics/thread-safe design |
| Treating a sample as meaning the object is still alive | Event fires at allocation | Use retained analysis if a leak is suspected |
| Running unvetted native agents | Agents have strong privileges and can crash the JVM | Use trusted agents, stage first |
| Thinking `Agent_OnLoad` attaches to a live JVM | `OnLoad` is startup only | Attach requires a different entry point/permissions |
| Thinking JDK 11 JFR has `jdk.ObjectAllocationSample` | JFR event is from JDK 16 | Use JDK 11 TLAB events or JVMTI |
| Seeing no samples means no allocations | Event may be disabled or sampling too sparse | Check support/config/workload |

## 16. Production Rollout Checklist

- [ ] Know the JVM vendor, build, Java feature/update, GC, and container/OS.
- [ ] Check `can_generate_sampled_object_alloc_events` in the required phase.
- [ ] Verify `AddCapabilities` and `GetCapabilities` succeed.
- [ ] Set a reasonable interval in bytes and measure overhead on real workloads.
- [ ] Enable `JVMTI_EVENT_SAMPLED_OBJECT_ALLOC` properly.
- [ ] Keep callback handling thread-safe, short, and free of secret/object-content logging.
- [ ] Do not retain JNI local references beyond the callback lifecycle.
- [ ] Enforce windows, rate limiters, buffers/exporters, and a stop-profiling policy.
- [ ] Have a fallback when the capability is unsupported so the service is not disrupted.
- [ ] Distinguish JVMTI samples from JFR events/schemas/weights.
- [ ] Do not use sample size as exact live heap or total allocation statistics.
- [ ] Protect profiling files/heap dumps and restrict access.
- [ ] When suspecting a leak, combine with retained heap analysis.

## 17. Self-Check Questions

**1.** Does `SampledObjectAlloc` belong to JVMTI or JFR? Since which Java version?

**2.** Why is `java -version` insufficient to confirm the JVM supports it?

**3.** What is the name of the capability to request? What are the three functions related to permissions?

**4.** Does a sampling interval of 524288 guarantee events occur exactly 524288 bytes apart?

**5.** Does `SetHeapSamplingInterval(0)` disable sampling?

**6.** Is `size` in the callback the total memory allocation of the Java heap?

**7.** Does a low callback count prove the application is not creating objects?

**8.** In which JDK did JFR `jdk.ObjectAllocationSample` appear?

**9.** Can native code with `Agent_OnLoad` using `-agentpath` attach to an already-running JVM?

**10.** If heap after GC is stable while allocation sampling is high, can you immediately conclude there is a memory leak?

**Answers:** (1) JVMTI, Java 11/JEP 331; (2) the capability is optional and varies by vendor/phase; (3) `can_generate_sampled_object_alloc_events`, `GetPotentialCapabilities`/`AddCapabilities`/`GetCapabilities`; (4) no, semi-random average sampling; (5) no, 0 has high cost; (6) no, only the sampled object; (7) no; (8) JDK 16; (9) no, `OnLoad` runs at startup; (10) no, retained heap analysis is required.

## 18. Conclusion

**`SampledObjectAlloc` is a JVMTI event introduced in Java 11 for low-overhead heap-allocation sampling (JEP 331).** It differs from JFR's `jdk.ObjectAllocationSample` introduced in JDK 16. Because it is an optional capability, implementations must **probe directly on the target JVM**, properly grant permissions, configure the interval in bytes, and understand that callbacks return sample data rather than an exact heap census. When the JVM does not support the capability, choose another verified JFR event/profiler rather than making assumptions or trying to bypass runtime restrictions.

## Official and Current Documentation

- [OpenJDK JEP 331 — Low-Overhead Heap Profiling (Java 11)](https://openjdk.org/jeps/331).
- [Oracle Java 11 — JVM TI Specification: Sampled Object Allocation, SetHeapSamplingInterval, Capabilities](https://docs.oracle.com/en/java/javase/11/docs/specs/jvmti.html).
- [Oracle JDK 11 Release Notes — JEP 331](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html).
- [Oracle JDK 16 Release Notes — New jdk.ObjectAllocationSample JFR event](https://www.oracle.com/java/technologies/javase/16all-relnotes.html).
- [Java SE 11 — JFR FlightRecorder API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html).
- [Java SE 11 — JFR Recording API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Java SE 11 — JFR RecordingFile API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [OpenJDK JFR metadata — ObjectAllocationSample weight](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml).
