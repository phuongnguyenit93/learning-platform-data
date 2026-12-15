# Observing GC behavior with unified logging, JFR, and workloads containing native calls

G1 Region Pinning is a change in how HotSpot G1 handles memory regions currently accessed by native code through JNI critical regions. Previously, some collectors could have to delay or restrict garbage collection while native code held pointers to data on the Java heap. Since JDK 22, G1 can continue collecting other areas while keeping objects currently used by native code in place.

This is a G1 implementation change under JEP 423, not a Java API, not preview, and does not need a separate flag to enable. On JDK 27, G1 is the default garbage collector in all environments under JEP 523. JDK 27 is the latest feature release as of 2026-11-25; JDK 25 is the latest LTS. This article uses current standard observability tools: JVM Unified Logging, Java Flight Recorder (JFR), `jfr`, JDK Mission Control, and `-Xcheck:jni`.

## 1. What problem does Region Pinning solve?

G1 divides the Java heap into many regions. When collecting a collection set, G1 typically moves live objects from source regions to destination regions, updates references, and then reuses the old memory. This evacuation mechanism allows G1 to reclaim memory incrementally and limit fragmentation.

JNI has several functions allowing native code to directly access Java array or String data. For example:

- `GetPrimitiveArrayCritical` and `ReleasePrimitiveArrayCritical` access elements of a primitive array.
- `GetStringCritical` and `ReleaseStringCritical` access the contents of a Java String as UTF-16.

When the VM returns a direct pointer to data on the Java heap, the corresponding object must keep its address for the entire duration native code uses the pointer. G1 cannot move that object during an ongoing evacuation. G1 Region Pinning allows G1 to pin the relevant object/region and continue collecting other areas of the heap.

<text color="secondary" weight="medium" size="sm">Conceptual model</text>

```text
Java heap divided into regions

+-----------+  +-----------+  +-----------+  +-----------+
| Region A  |  | Region B  |  | Region C  |  | Region D  |
| object    |  | object    |  | object    |  | object    |
+-----------+  +-----------+  +-----------+  +-----------+
                    ^
                    |
          JNI critical pointer
                    |
               Native code

During a GC pause:
- Region with pinned object: does not move the object currently used by native code.
- Other regions: G1 can still evacuate and reclaim normally.
```

Region pinning does not mean GC has no pauses or that every object can be moved. G1 still performs necessary pauses; only objects whose pointers are held by native code cannot be moved during that time.

## 2. Current status of JNI critical functions and G1

`GetPrimitiveArrayCritical` and `GetStringCritical` are not new Java 22 APIs. They have existed in JNI since JDK/JRE 1.2 and are still listed in the Java SE 27 JNI Specification. JEP 423 added pinning support to G1 in JDK 22.

| Component | Status in JDK 27 |
| --- | --- |
| `GetPrimitiveArrayCritical` / `ReleasePrimitiveArrayCritical` | Current JNI API; exists since JDK/JRE 1.2. |
| `GetStringCritical` / `ReleaseStringCritical` | Current JNI API; exists since JDK/JRE 1.2. |
| G1 Region Pinning | HotSpot G1 implementation, introduced in JDK 22 via JEP 423. |
| Unified Logging with `-Xlog` | Current JVM logging mechanism. |
| Java Flight Recorder | Current profiling/diagnostic tool in the JDK. |

G1 is the default collector in all environments in JDK 27. No separate pinning option needs to be enabled. You can use `-XX:+UseG1GC` to explicitly specify the collector when you want the same test configuration to run across multiple environments or JDK versions.

Scope limitation: JEP 423 describes a change for HotSpot G1. Do not generalize this same internal behavior to every collector or every JVM implementation. JNI critical functions can still return a copy of the data instead of a direct pointer; the `isCopy` parameter lets native code know when that happens.

## 3. Constraints that must be obeyed inside critical regions

After calling `GetPrimitiveArrayCritical`, native code must call `ReleasePrimitiveArrayCritical` as soon as possible. Between the two calls, the JNI Specification requires native code to:

- Not call other JNI functions.
- Not make system calls that may block and wait for another Java thread.
- Not hold the critical region for a long time.
- Check whether the returned pointer is `NULL` before accessing it.

Similar restrictions apply to the `GetStringCritical` / `ReleaseStringCritical` pair. Region Pinning allows G1 to continue collecting unpinned regions; it does not remove these JNI rules and does not guarantee performance if native code holds pointers too long.

Example native function that only reads a primitive array. All necessary JNI calls are performed before the critical region; inside the critical region it only iterates over the data; afterward it releases the pointer:

```c
#include <jni.h>

JNIEXPORT jlong JNICALL
Java_G1PinningLoad_checksum(JNIEnv *env, jclass type, jintArray input) {
    if (input == NULL) {
        jclass exceptionClass = (*env)->FindClass(
                env, "java/lang/NullPointerException");
        if (exceptionClass != NULL) {
            (*env)->ThrowNew(env, exceptionClass, "input");
        }
        return 0;
    }

    // Get size before entering the critical region.
    const jsize length = (*env)->GetArrayLength(env, input);

    jboolean isCopy = JNI_FALSE;
    jint *elements = (*env)->GetPrimitiveArrayCritical(env, input, &isCopy);
    if (elements == NULL) {
        // VM may have set a pending exception, such as OutOfMemoryError.
        return 0;
    }

    jlong sum = 0;
    for (jsize i = 0; i < length; i++) {
        sum += elements[i];
    }

    // Read-only access, so JNI_ABORT is appropriate if the VM created a copy.
    (*env)->ReleasePrimitiveArrayCritical(env, input, elements, JNI_ABORT);
    return sum;
}
```

`JNI_ABORT` does not write data from a copy back to the Java array. If native code modifies elements and wants to write changes back to the Java array, choose the release mode matching that intent. Never skip the release step or use a pointer after it has been released.

In this example, `isCopy` only reports whether the VM made a copy or returned the data directly; it does not change the requirement to release. Do not call `GetArrayLength`, `FindClass`, perform logging via JNI, or call any other JNI function after entering the critical region and before releasing.

If native code needs long processing, I/O waits, or other JNI calls, consider copying the data to a native buffer first and processing after exiting the critical region. `GetIntArrayRegion` / `SetIntArrayRegion` and the corresponding region functions for primitive types can be appropriate when partial data copying is acceptable.

## 4. Reading pinning signals with JVM Unified Logging

The most direct and easiest-to-check G1 signal is the evacuation failure reason in the GC log. The Java SE 27 G1 documentation describes log lines of the form:

```text
[9,740s][info ][gc] GC(26) Pause Young (Normal) (G1 Evacuation Pause)
    (Evacuation Failure: Allocation/Pinned) 2159M->402M(3000M) 6,108ms
```

The two reasons in parentheses have different meanings:

| Reason | Meaning |
| --- | --- |
| `Allocation` | G1 could not find enough destination space to move objects. |
| `Pinned` | G1 encountered an object that cannot be moved because it is held fixed for safe native code access, e.g., via `GetPrimitiveArrayCritical`. |

Both reasons can appear together. If G1 cannot evacuate all objects out of a region, that region is temporarily not used for allocation. G1 places evacuation-failure regions into the candidate group to retry evacuation in later GCs. In the worst case, if GC cannot reclaim memory, G1 may have to run a Full GC.

### Enabling unified logging

To observe reasons and phase durations, run the application with:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -Xlog:gc=info,gc+phases=debug:file=gc.log:time,uptime,level,tags \
  -Djava.library.path=native \
  -cp out G1PinningLoad
```

`-Xlog:gc=info` logs collection details and `Evacuation Failure: ...` lines. `-Xlog:gc+phases=debug` adds the durations of phases within pauses. When deeper investigation is needed, `-Xlog:gc*=debug` can be used; this option produces more logs and should be collected for a limited time.

Legacy GC logging options such as `-XX:+PrintGCDetails`, `-XX:+PrintGC`, and `-Xloggc` should not be used in new configurations. Unified Logging is the current way to observe GC.

### How to read the output

1. Search for `Evacuation Failure: Pinned` in `gc.log`.
2. Correlate GC ID, collection type, and pause duration.
3. If `Allocation/Pinned` appears, separate the two reasons; do not blame the entire failure on pinning.
4. Check subsequent collections to see whether failed regions were evacuated and reclaimed.
5. Correlate with when the workload called native critical functions and the application's allocation volume.

Not every `GetPrimitiveArrayCritical` call produces a `Pinned` line. This line appears only when evacuation actually encounters a pinned object in a region being moved. Therefore, not seeing `Pinned` in a run does not prove the application has no JNI critical regions.

## 5. Using JFR to analyze pauses and correlate workloads

JFR provides a timeline perspective. Recordings can be used to inspect GC pauses, phases, pre-/post-collection heap sizes, allocations, and thread activity. JFR is well suited to answer questions such as:

- Which pauses are longest and when do they occur?
- How do pre- and post-GC heap sizes change?
- Does allocation rate spike while the native workload is running?
- Is the thread executing the native workload continuously active or waiting?
- Which native method samples or stack samples appear in the timeframe under investigation, if those events are enabled and supported by the platform?

JFR is a correlation and timing analysis tool. When you need to confirm G1's specific `Pinned` reason, use Unified Logging as the direct signal; do not assume every JFR recording has a dedicated event corresponding to each pinned region.

### Recording JFR at startup

You can enable recording with the `profile` configuration:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -XX:StartFlightRecording=filename=g1-pinning.jfr,settings=profile,dumponexit=true \
  -Djava.library.path=native \
  -cp out G1PinningLoad
```

JFR is built into modern JDKs; there is no need to add `-XX:+FlightRecorder`. That flag has been deprecated and unnecessary since JDK 8u40.

After the application finishes, view the summary and print GC events:

```bash
jfr summary g1-pinning.jfr
jfr print --events jdk.GCPhasePause,jdk.GCHeapSummary g1-pinning.jfr
```

If the recording enabled native method sampling and the JDK/CPU supports it, you can also inspect:

```bash
jfr print --events jdk.NativeMethodSample g1-pinning.jfr
```

Event names and configurations can be checked on the exact running JDK with `jfr metadata`. If an event is absent from the recording, check the recording configuration before concluding there is no native activity.

Open the `.jfr` file in JDK Mission Control to view charts of GC pauses, heap usage, allocations, and threads. Compare periods before, during, and after the native workload to identify correlations. JFR data does not replace GC logs when you need to read the `Pinned` reason.

## 6. Generating a test load with native calls

To observe this, you can build a Java program that calls a JNI native method on a primitive array while another thread continuously allocates objects. The allocation load makes GC happen more frequently; the native worker creates repeated short critical regions.

Java example `G1PinningLoad.java`:

```java
import java.util.Arrays;
import java.util.concurrent.TimeUnit;

public class G1PinningLoad {
    static {
        System.loadLibrary("g1pin");
    }

    private static native long checksum(int[] input);

    private static volatile long checksumSink;
    private static volatile int allocationSink;

    public static void main(String[] args) throws InterruptedException {
        int[] input = new int[1_000_000];
        Arrays.setAll(input, index -> index);

        Thread nativeWorker = Thread.ofPlatform().start(() -> {
            long total = 0;
            while (!Thread.currentThread().isInterrupted()) {
                total += checksum(input);
            }
            checksumSink = total;
        });

        Thread allocator = Thread.ofPlatform().start(() -> {
            int value = 0;
            while (!Thread.currentThread().isInterrupted()) {
                byte[] garbage = new byte[256 * 1024];
                garbage[0] = (byte) value++;
                allocationSink = garbage[0];
            }
        });

        TimeUnit.SECONDS.sleep(30);
        nativeWorker.interrupt();
        allocator.interrupt();
        nativeWorker.join();
        allocator.join();

        System.out.println("checksum=" + checksumSink);
        System.out.println("allocationSink=" + allocationSink);
    }
}
```

The native implementation `g1pin.c` uses the checksum function from the previous section. Generate the JNI header and compile the Java code:

```bash
mkdir -p out native
javac -h native -d out G1PinningLoad.java
```

Example of compiling the library on Linux with GCC/Clang and `JAVA_HOME` pointing to JDK 27:

```bash
cc -O2 -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o native/libg1pin.so native/g1pin.c
```

On macOS and Windows, adjust the JNI header subdirectory (`darwin` or `win32`), linker options, and library extension according to the OS toolchain. The library name remains `g1pin` when calling `System.loadLibrary("g1pin")`.

Run the program with unified logging and JFR as in the two examples above. If you want to test `-Xcheck:jni`, perform a separate diagnostic run:

```bash
java -Xcheck:jni \
  -XX:+UseG1GC \
  -Djava.library.path=native \
  -cp out G1PinningLoad
```

`-Xcheck:jni` adds checks on JNI usage and can warn if native code calls other JNI functions inside a critical region. This option adds overhead; do not use performance numbers from a diagnostic run as benchmark measurements.

### Designing a comparison

Perform multiple runs with the same heap size, thread count, duration, and allocation rate:

| Run | Workload | Goal |
| --- | --- | --- |
| A | Java allocation only, no JNI calls | GC baseline. |
| B | Java allocation and native checksum calls with short critical regions | Observe G1 under normal JNI critical calls. |
| C | Increase the size of data processed natively per call, in a lab environment only | Increase the chance GC hits a pinned object to understand the `Pinned` signal. |

Do not intentionally block, sleep, perform I/O, or call other JNI functions inside a critical region to generate load. If you want to test longer pin durations, only increase CPU computation in the lab example, run briefly, and always release the pointer. This is not a code pattern for production deployment; the JNI Specification advises against holding critical regions for long.

There is no guarantee Run C will always print `Pinned`: that depends on GC timing, the collection set, and the location of the pinned object. The goal is to correlate workload, GC logs, and JFR together, not to force a fixed log line.

## 7. Interpreting results and diagnosing

When analyzing, examine both pause times and memory pressure:

| Observation | Interpretation |
| --- | --- |
| `Evacuation Failure: Pinned` appears | G1 encountered a pinned object in a region requiring evacuation. Check the native workload and critical pointer hold time. |
| `Evacuation Failure: Allocation` appears | G1 lacked destination space to move objects; this is a destination-space issue, not synonymous with pinning. |
| `Allocation/Pinned` appears | Both causes occurred together during that collection. |
| Region temporarily unavailable for allocation | G1 could not yet evacuate all objects out of the region; inspect subsequent collections to see how the region is reclaimed. |
| Pauses increase without `Pinned` | Investigate GC phases, allocation rate, heap occupancy, humongous allocations, and other causes. Do not conclude pinning solely from long pauses. |
| JFR shows pauses rising while native worker is active | This is a temporal correlation; GC logs and workload control are needed to determine the cause. |

G1 is not a real-time collector. Having region pinning does not guarantee every pause stays under target or that no Full GC occurs. If failed regions are not reclaimed quickly enough, heap pressure can still rise. Read logs across multiple GC cycles rather than a single isolated line.

## 8. Checklist for applications using JNI

- Keep `GetPrimitiveArrayCritical` / `GetStringCritical` as short as possible.
- Do not call other JNI functions, do not block, and do not perform I/O inside critical regions.
- Check returned pointers; always call the corresponding release function when a valid pointer has been received.
- Choose the release mode matching whether native code only reads or modifies data.
- Use `-Xlog:gc=info` to identify `Pinned` and `Allocation`; add `gc+phases=debug` when phase breakdown is needed.
- Use JFR to measure pauses, heap, and thread/native workload correlation; confirm specific pinning via GC logs.
- Run `-Xcheck:jni` when testing native code; do not use that run as a performance benchmark.
- Compare baseline and native load with identical heap configuration and runtime duration.
- Do not treat Region Pinning as an API or universal guarantee across all JVMs/collectors.

G1 Region Pinning helps HotSpot G1 continue collecting the heap while native code holds pointers to certain Java objects. On JDK 27, this behavior is part of the default G1 collector and requires enabling no preview or incubator API. When investigating performance, unified logging reports whether an evacuation failure had the `Pinned` reason; JFR helps place that event in the context of pauses, heap usage, and application activity. JNI critical region rules must still be strictly obeyed.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423) — HotSpot G1 implementation change in JDK 22.
- [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — default G1 change in JDK 27.
- [JDK 27 Release Notes: Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — status of changes in JDK 27.
- [Garbage-First (G1) Garbage Collector, Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — evacuation failure, `Pinned`, regions, and GC cycles.
- [Garbage-First Garbage Collector Tuning, Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — diagnosing and tuning G1 with logging.
- [JNI Functions, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html) — `GetPrimitiveArrayCritical`, `GetStringCritical`, and critical region constraints.
- [The java Command, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — Unified Logging, JFR startup options, and `-Xcheck:jni`.
- [Diagnostic Tools, Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JDK Mission Control, and diagnostic tools.
