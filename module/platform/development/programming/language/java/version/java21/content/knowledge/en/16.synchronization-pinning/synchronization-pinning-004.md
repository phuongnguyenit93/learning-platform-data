# Pinning Related to Native Calls and Diagnostic Limitations

Virtual threads can pause when encountering a blocking operation to yield their carrier thread to another virtual thread. However, when a virtual thread is executing a **native method** or **foreign function**, the JVM cannot safely unmount it from its carrier. This state is called **pinning**.

Pinning does not make a program functionally incorrect, but prolonged or frequent native calls can hold carrier threads for extended periods, reducing the capacity to serve many concurrent tasks. During investigation, combine JDK Flight Recorder (JFR), thread dumps, and native code observability tools; no single tool shows the complete picture across both Java and C/C++.

## 1. Carrier Threads and the Pinning Mechanism

The JVM schedules a virtual thread by mounting it onto a platform thread, also called a *carrier thread*. When the virtual thread performs a blocking operation for which the JVM supports suspension, the virtual thread can unmount; the carrier is released to run another virtual thread.

When a virtual thread is running in native code, the JVM cannot detach the virtual thread from the carrier while a native frame remains on the stack. If the native method waits on I/O, a native library lock, or an external resource, the carrier thread remains held for that duration.

```text
Virtual thread performing JVM-supported I/O:

Virtual thread:  [Java code] [waiting for I/O --------] [resume]
Carrier:         [run VT]    [freed for another VT    ] [run VT]

Virtual thread calling a native method:

Virtual thread:  [Java code] [native call running/waiting --------] [resume]
Carrier:         [run VT]    [held by native frame ---------------] [freed]
```

Pinning is a constraint on unmount capability, not an exception. The program can still return correct results, but scalability may drop if multiple virtual threads hold carriers during long native calls.

## 2. Calls That Can Cause Pinning

Important cases:

- **JNI native method:** a Java method declared with the `native` keyword and implemented in a native library, typically written in C or C++.
- **Foreign function:** a native function call via the Foreign Function and Memory API. These calls also keep the virtual thread on its carrier while executing the native function.

Example of declaring a JNI method:

```java
public final class NativeBridge {
    static {
        System.loadLibrary("nativebridge");
    }

    public native long calculate(byte[] input);
}
```

When a virtual thread calls `calculate(...)`, it enters the native implementation. If the implementation performs a long-running blocking call, the carrier running that virtual thread cannot be reused for another virtual thread until the native call returns control to the JVM.

Java 21 can also use the Foreign Function and Memory API, but this API is in preview state in JDK 21. Preview examples should not be used as default configuration for Java 21 projects without preview enabled. Whether using JNI or foreign functions, the rule to remember remains that native frames can hold carriers.

## 3. When Does Native Pinning Become a Problem?

A short native call with stable execution time that does not hold the carrier long typically poses no significant issue. Risk arises when native calls are both **long-running** and **frequent** or concurrent across many requests.

For example, an application has thousands of virtual threads, but the native library can only complete a few calls simultaneously. If many virtual threads enter the library and block in native code, many carriers are held. Other virtual threads must wait for the scheduler to have an eligible carrier to continue.

Impacts can include:

- Decreased throughput when carriers are held for long periods and fewer tasks can make progress.
- Increased latency and queuing time under high load.
- Requests not directly using the native library can still be affected if they share the same scheduler and carrier pool.
- Creating more virtual threads does not free carriers held by native code.

The JVM cannot arbitrarily unmount a virtual thread in the middle of a native call because native code may hold pointers or state tied to the current stack/thread. This is a safety constraint of Java-native interoperability, not a bug fixable merely by increasing the number of virtual threads.

## 4. Example: Calling Native Code from a Virtual Thread

The following snippet illustrates a virtual thread task calling a JNI method:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class NativeCallDemo {
    public static void main(String[] args) throws Exception {
        NativeBridge bridge = new NativeBridge();
        byte[] input = {1, 2, 3, 4};

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Long> result = executor.submit(() -> bridge.calculate(input));

            // Main thread waits for the result; the virtual thread executes the JNI call.
            System.out.println(result.get());
        }
    }
}
```

`NativeBridge` requires the corresponding `nativebridge` library and native implementation to be loaded successfully. The Java code illustrates the call pattern; by itself it does not provide a C/C++ library to run standalone.

If `calculate(...)` only performs short native computation, pinning may only exist briefly. If it calls a blocking OS API, waits for a device, or waits on an internal lock for a long time, the carrier will be held longer. Actual characteristics depend on the native implementation and library used by the application.

## 5. How to Isolate Blocking Native Calls

If a native library has long-running blocking calls and cannot be modified to support suspension, you can isolate them on a dedicated pool of platform threads with a bounded thread count and queue. The request's virtual thread submits the task to this pool and waits on the `Future`; while waiting on the `Future`, the virtual thread can unmount from its carrier.

Example of a dedicated executor for native work:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadFactory nativeThreadFactory =
        Thread.ofPlatform().name("native-worker-", 0).factory();

ThreadPoolExecutor nativeExecutor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        nativeThreadFactory,
        new ThreadPoolExecutor.AbortPolicy());
```

Then submit the native call to `nativeExecutor`:

```java
Future<Long> result = nativeExecutor.submit(() -> bridge.calculate(input));
long value = result.get();
```

A dedicated platform thread pool limits how many native calls run simultaneously; a bounded queue gives the application load-shedding behavior under overload rather than holding an unbounded number of waiting tasks. The numbers `4` and `64` are only examples and should be chosen based on the native library's capabilities, CPU, OS resources, and load levels.

This is an isolation boundary for native resources, not a recommendation to put all virtual-thread tasks into platform-thread pools. Only offload native blocking work that truly needs isolation. Ensure the executor is shut down when the application stops and have a policy to handle `RejectedExecutionException`, timeouts, cancellation, and native errors.

`Future.cancel(true)` only sends an interrupt request to the thread running the task. A native library might not respond to interrupts; therefore, a `Future` timeout does not guarantee the native call stops. Use timeouts or cancellation mechanisms provided by the native library itself if available, and design application timeouts to fit the native API's limitations.

## 6. Diagnosing Pinning with JDK Flight Recorder

JDK Flight Recorder provides the `jdk.VirtualThreadPinned` event to record cases where a virtual thread is pinned and the carrier is not released beyond a duration threshold. In JDK 21's default configuration, this event is enabled with a 20 ms threshold.

You can start JFR recording when running the application:

```shell
java -XX:StartFlightRecording:dumponexit=true,filename=pinning.jfr com.example.NativeCallDemo
```

After the recording is created, print the pinning events:

```shell
jfr print --events jdk.VirtualThreadPinned pinning.jfr
```

In JDK 21, the event helps identify the stack trace of a virtual thread pinned during a blocking operation. When reading the output, look for clues such as:

- Stack traces containing native methods or frames passing through JNI.
- Pinning duration and event frequency.
- Associated virtual thread and carrier if the event provides that information.
- The blocking operation causing the virtual thread to be unable to yield the carrier.

A single event does not prove the native library is the bottleneck of the entire system. Correlate with throughput, latency, CPU, busy carrier count, and execution time of the native API.

## 7. Limitations of JFR and Diagnostic Tools

JFR is useful, but it is not a complete log of every nanosecond a virtual thread spends in native code:

- The `jdk.VirtualThreadPinned` event has a default 20 ms threshold in JDK 21. Pinning shorter than the threshold may not appear in the default recording.
- The event focuses on prolonged pinning tied to blocking; the event count should not be treated as the total number of native calls or total CPU time spent in native code.
- The absence of events in a recording does not prove the application makes no native calls or has no short pinning.
- Java stack traces can indicate native method boundaries, but do not necessarily show the specific C/C++ function, native mutex, system call, or why the native library is waiting.
- Results depend on JFR configuration, recording duration, workload, and event thresholds.

Therefore, use JFR to find notable timestamps and Java call paths, then use native profilers or appropriate OS tools to analyze C/C++ internals in depth when needed.

## 8. Thread Dumps and Limitations on Observing Native Internals

In JDK 21, you can generate thread dumps containing platform threads and virtual threads using `jcmd`:

```shell
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thread dumps help observe virtual threads, states, and Java stack traces at capture time. However, this JDK 21 dump format does not include object addresses, lock details, JNI statistics, or heap statistics like some information in traditional thread dumps. It also does not replace a native stack profiler and does not fully explain internal state within C/C++ libraries.

A thread dump is a point-in-time snapshot. If an issue only occurs briefly, a single capture may miss the event. Capture under load that reproduces the issue and combine multiple samples with JFR recordings.

## 9. jdk.tracePinnedThreads in JDK 21

JDK 21 can use the `jdk.tracePinnedThreads` system property to print a stack trace when a virtual thread blocks while pinned:

```shell
java -Djdk.tracePinnedThreads=full com.example.NativeCallDemo
```

Two modes are provided:

- `full`: prints the full stack trace and highlights native frames as well as frames holding monitors.
- `short`: limits output to frames directly relevant to the pinning situation.

This is a diagnostic aid triggered when blocking occurs, not a continuous profiler; it does not measure total native call duration and can generate large amounts of logs if the situation occurs frequently. Enable it purposefully only in an investigation environment; JFR is better suited for collecting and analyzing events over a period of time.

When deploying on newer JDKs, do not rely on this property by default. JDK 24 changed the monitor pinning mechanism and removed the old trace mechanism; use JFR `jdk.VirtualThreadPinned` and observability tools supported by the actual running JDK version.

## 10. Distinguishing Java 21 Behavior from Newer JDKs

This is an important point when reading older pinning documentation or operating applications that have upgraded JDKs:

| Case | Java 21 | JDK 24 and Later |
|---|---|---|
| Virtual thread runs a native method or foreign function | Pinned to carrier | Still pinned to carrier |
| Virtual thread blocks in a `synchronized` block/method with no native frame | Can pin carrier | JEP 491 allows unmounting in this monitor case; no longer pins under the old mechanism |
| Calls a native method while holding a monitor | Pinned due to native frame and may simultaneously hold monitor | Still pinned due to native frame; JEP 491 does not eliminate native pinning |
| JFR `jdk.VirtualThreadPinned` | Available, default 20 ms threshold | Still the pinning diagnostic tool |
| `jdk.tracePinnedThreads` | Available in JDK 21 | No longer a supported diagnostic option after changes in JDK 24 |

Therefore, do not mechanically apply the old advice "replace every `synchronized` with `ReentrantLock`" to newer JDKs. For native calls, pinning remains an issue to evaluate in both Java 21 and newer JDKs. JEP 491 changes monitor pinning; it does not remove the safety constraint when a virtual thread is inside native code.

## 11. Native Pinning Investigation Workflow

When suspecting a native call holds carriers for too long, proceed in sequence:

1. **Identify native boundaries:** locate JNI methods, native libraries, or foreign functions called on request processing paths.
2. **Reproduce under representative load:** use a production-like workload to see whether pinning happens frequently and lasts long.
3. **Record JFR:** collect `jdk.VirtualThreadPinned`, then filter by duration, stack trace, and timestamps of latency spikes.
4. **Capture thread dumps:** use `jcmd` while the issue occurs to inspect virtual threads and Java call paths.
5. **Measure the native part:** use a profiler or OS tools to identify whether the native function is burning CPU, waiting on a lock, or waiting on I/O.
6. **Choose a mitigation:** optimize the native implementation, use native APIs with timeout/cancellation, or isolate native blocking on a bounded pool of platform threads.
7. **Re-measure:** compare throughput, p95/p99 latency, held carrier count, and error rate before and after the change.

Do not conclude solely from one thread dump or one JFR event. Correlate pinning evidence with observed system impact and verify on the exact JDK the application is using.

## 12. Checklist When Using Virtual Threads with Native Libraries

- Identify JNI native methods and foreign functions on request processing paths.
- Know how long native calls can wait on I/O, native locks, or external resources.
- Avoid letting long-running blocking native calls execute concurrently without bounds on virtual thread carriers.
- Consider isolating native blocking using a dedicated platform-thread executor with bounded workers and queue.
- Use timeouts/cancellation supported by the native API when available; do not assume `interrupt` can stop native code.
- Record JFR and monitor `jdk.VirtualThreadPinned`, while understanding event thresholds and limitations.
- Use thread dumps to locate Java call paths; use native profilers when deeper inspection of C/C++ stacks and system calls is needed.
- Distinguish JDK 21 pinning behavior from monitor pinning changed in JDK 24.
- Evaluate using realistic workloads, throughput, latency, and carrier resources rather than merely counting virtual threads.

Native calls can keep a virtual thread attached to its carrier until the native code returns control to the JVM. JFR and thread dumps help locate symptoms and call paths, but do not replace tools for analyzing native internals. Understanding diagnostic limitations and JDK versions lets you decide whether to optimize the library, bound native concurrency, or isolate blocking work without misapplying pinning guidance that changed in newer JDKs.

## References

- [Oracle Java 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle Java 24: Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
