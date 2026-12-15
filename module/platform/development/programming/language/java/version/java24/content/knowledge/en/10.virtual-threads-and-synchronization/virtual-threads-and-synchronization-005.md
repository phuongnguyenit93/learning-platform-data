# Remaining Pinning Cases Involving Native Code and Callbacks

> **Chapter:** Virtual threads and `synchronized` — **JAVA_VERSION_JAVA24**. This lesson analyzes scenarios where a virtual thread still tightly holds its carrier thread when passing through native code (JNI, Foreign Function & Memory API), then calling back into Java and performing a waiting operation. The content helps detect bottlenecks when upgrading applications to newer JDKs, combining Java Flight Recorder (JFR) observation with appropriate design solutions. This is one piece of the Java 24 roadmap alongside Stream Gatherers, the Class-File API, AOT, and post-quantum cryptography.

**Current scope (November 2026):** Virtual threads have been a **standard feature since Java 21** (JEP 444). **Java 24 (JEP 491)** eliminated common pinning caused by Java monitors/`synchronized` in pure-Java execution, yet **native frames and callbacks performing blocking operations can still pin**. Starting in **JDK 26**, **JDK-8369238** further addresses most cases of waiting for another thread to initialize a class. Therefore, do not copy JDK 21–23 diagnostic instructions and `synchronized` replacements verbatim as though they still apply to all JDK 24+.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain `virtual thread`, `carrier thread`, `mount`, `unmount`, and `pinning`.
2. Accurately describe the sequence `virtual thread → JNI/FFM → native frame → Java callback → blocking` and why pinning still occurs.
3. Distinguish **blocking inside native code** from **blocking in a Java callback while a native frame remains on the stack**.
4. Know which `synchronized` and `Object.wait()` cases were improved by JEP 491; further distinguish the JDK 26 change for class initialization.
5. Build a minimal JNI example to observe pinning, along with a pure-Java baseline example.
6. Use `jdk.VirtualThreadPinned`, `jfr`, and `jcmd` to gather evidence before modifying code.
7. Propose ways to reduce pinning by separating fast callbacks from waiting operations, or offloading mandatory native work to a bounded pool of platform threads.

**Practice prerequisites:** JDK 24+ and a terminal. The pure-Java observation part only requires the JDK; **the JNI part requires a C compiler** along with the JNI headers included in the JDK. If you do not have a C compiler yet, you can still study the diagrams, run the baseline, and analyze JFR recordings from existing applications.

## 2. Understanding pinning before changing code

A virtual thread is a `java.lang.Thread` scheduled by the JVM. When executing code, it is **mounted** onto a platform thread, typically called a **carrier**. For many blocking I/O operations supported by the JDK, a virtual thread can **unmount** so the carrier can run other work while the virtual thread is waiting.

~~~mermaid
flowchart TD
    A["Virtual thread running"] --> B["Mounted on carrier"]
    B --> C{"Must wait for operation?"}
    C -->|"No"| D["Continue computing"]
    C -->|"Yes, not pinned"| E["Unmount; free carrier"]
    C -->|"Yes, currently pinned"| F["Carrier must wait with virtual thread"]
    E --> G["When ready, remount"]
    F --> H["Increases platform thread occupancy"]
~~~

**Pinning** is the state where a virtual thread **cannot unmount from its carrier at a point where it needs to block**. It does not mean data is corrupted, a JVM deadlock will inevitably occur, or every `native` call is considered a performance incident.

- A very brief native call that merely computes and returns may keep the virtual thread mounted momentarily without **causing significant wait time**.
- If a native frame remains on the stack while a Java callback performs `Thread.sleep`, `LockSupport.park`, waits on I/O, or waits on a monitor, the virtual thread cannot freely unmount as it does in pure Java: **the carrier is held for the wait**.
- When many callbacks wait for a long time concurrently, carriers can become occupied, reducing scheduling capacity for other virtual threads; risk of *starvation* or increased latency arises.
- Virtual threads increase capacity for serving I/O-waiting work; **they do not make CPU or native operations run faster**.

The diagnostic goal is to measure the **duration and frequency of carriers being held when they could otherwise be released**, rather than simply counting occurrences of `native` or `synchronized` in source code.

## 3. Comparing JDK generations: what has been solved?

| Situation | JDK 21–23 | JDK 24–25 | JDK 26+ |
|---|---|---|---|
| Blocking while holding an ordinary Java `synchronized` monitor | May pin carrier | **No longer pins solely for holding the monitor**, thanks to JEP 491 | Retains JEP 491 improvement |
| Waiting to enter a contended monitor (pure Java) | May hold carrier | JVM supports virtual thread unmounting in many monitor cases | Continues support |
| `Object.wait()` in pure Java code | Had pinning/carrier-wait limitations in older JDKs | Improved by JEP 491; not treated as a pinning source solely for `wait()` | Retains improvement |
| Native/JNI/FFM frame still on stack, Java callback **blocks** | May pin | **May still pin** | **May still pin** |
| Virtual thread waits for another thread to finish **class initialization** | May pin on certain VM paths | Still a case to check | **Most common paths can now unmount** thanks to JDK-8369238; exceptions remain |
| Native operation blocks directly outside Java code | May hold platform thread | May still hold platform thread | Must still measure and review native integration |

Key point to remember: **JEP 491 (JDK 24)** addresses monitor issues; it **does not change the nature of native stack frames**. Thus, old advice such as “just replace `synchronized` with `ReentrantLock` to cure pinning” is no longer the default diagnosis on Java 24+.

**Two caveats for the table:** Class initialization behavior depends on the **JDK build and VM execution path**; some native operations are platform-specific. Do not assume a JFR event will appear for every JNI call, or that every `synchronized` is a bug.

## 4. Native frames and callback mechanics

### 4.1. JNI callbacks run on the very thread that called native

A Java application can call down into a C/C++ library via JNI:

~~~text
Virtual thread V
  └─ Java method callLibrary()
      └─ JNI native method          [native frame still active]
          └─ JNI CallStaticVoidMethod / CallVoidMethod
              └─ Java callback      [still the same virtual thread V]
                  └─ Thread.sleep(300) / BlockingQueue.take()
                      └─ needs to block but cannot unmount V
                         → holds carrier
~~~

Native code can call back into Java via JNI, for instance `CallVoidMethod`/`CallStaticVoidMethod`. In a **synchronous callback on the caller's own thread**, the native frame **has not left the stack** while the Java callback runs. This is why the limitation arises.

Distinguish carefully:

| Call chain | Same virtual thread? | What to observe |
|---|---|---|
| Java virtual thread → native → returns to Java → later calls `sleep` | Yes, but native frame **has returned** | `sleep` can unmount normally; the earlier native call does not automatically pin subsequent waits. |
| Java virtual thread → native → JNI calls Java callback synchronously → callback calls `sleep` | **Yes, and native frame is active** | Classic example of **pinning when blocking**. |
| Native code spawns its own OS thread → `AttachCurrentThread` → Java callback | Callback runs on the attached native thread, not automatically the original virtual thread | Do not confuse the new callback thread with the virtual thread that invoked native. |
| Java virtual thread → FFM downcall → native calls FFM upcall Java callback → callback blocks | Can be the same virtual thread on the call/upcall chain | Must inspect native stack and wait points similarly to JNI. |

A brief compute-only native call that **does not block** still needs to execute on an OS thread. It does not necessarily bottleneck the system because virtual threads are not designed to optimize pure CPU work.

### 4.2. Foreign Function & Memory API also requires attention

The Foreign Function & Memory API (FFM) was **standardized in JDK 22 (JEP 454)**. The `Linker` API provides downcalls to native functions and upcalls from native back into Java code. Fundamentally, a **native/foreign frame** on the execution path can also prevent unmounting.

Illustrative path example, **not complete FFM code**:

~~~text
Java (virtual thread)
  → Linker downcall to external library
    → C function receives callback pointer
      → Linker upcall stub invokes Java callback
        → callback waits on Future.get() or Thread.sleep()
          → may hold carrier
~~~

FFM and JNI differ in declaration/binding mechanics, yet here share the limitation of **not being able to move a call stack containing native frames to another carrier when blocking**. With FFM, you must also properly manage `Arena`/upcall stub lifetimes and grant native access permissions per JDK version; not every JNI example can be mechanically translated to FFM.

### 4.3. Direct native blocking: hard to observe with JFR

If a native function calls an OS API itself and **waits entirely inside C**, the carrier stays occupied until the native call finishes. However, **not all wait time inside native emits `jdk.VirtualThreadPinned`**: the event is tied to certain **Java/VM blocking paths while pinned**, whereas an OS thread waiting entirely in native may require other profiling/native tracing tools to observe.

Therefore:

- **Having pinned events** is useful evidence that the carrier was not released during the recorded interval.
- **Seeing no events** is not sufficient proof that the native path is not consuming carriers.
- When slow native I/O is suspected, inspect native call duration, thread dumps, CPU samples/native profilers, real load, and occupied carrier counts.

## 5. Pure-Java practice: `synchronized` is no longer the default culprit

Create **`MonitorBaseline.java`**:

~~~java
public class MonitorBaseline {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual().name("monitor-baseline").start(() -> {
            synchronized (LOCK) {
                try {
                    Thread.sleep(250);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        worker.join();
        System.out.println("Baseline completed");
    }
}
~~~

Run with JDK 24 or later:

~~~shell
javac MonitorBaseline.java
java MonitorBaseline
~~~

Output:

~~~text
Baseline completed
~~~

The program still contains `synchronized` and `Thread.sleep`. On Java 24+, **this combination alone in pure Java code is no longer an inherent cause of pinning** as it was on JDK 21–23. The test **does not prove every synchronization scenario is optimal**: monitors still enforce mutual exclusion and can serialize tasks if the critical section is held long. Avoid holding locks during network/database calls when unnecessary for business logic.

> **Important:** If this same `synchronized` block is invoked from a **callback inside an active JNI/FFM native frame**, the native frame can still cause the virtual thread to pin. Removing `synchronized` in the callback **will not necessarily solve pinning** if the wait point remains beneath a native frame.

## 6. JNI practice: native calls back into Java and the Java callback blocks

The following two-source-file example creates the path **Java virtual → JNI native → Java callback → sleep**. You will compile the native library yourself, then record JFR. This is an optional hands-on part if you have a C compiler; it requires no network access, admin privileges, or third-party libraries.

### 6.1. Write `NativeCallbackPinning.java`

~~~java
public final class NativeCallbackPinning {
    static {
        System.loadLibrary("pin_demo");
    }

    private static native void invokeCallbackFromNative();

    // JNI will call this callback on the very virtual thread calling native.
    private static void onCallback() {
        System.out.println("In callback, virtual = "
                + Thread.currentThread().isVirtual());

        try {
            Thread.sleep(300);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual()
                .name("jni-callback-virtual")
                .start(NativeCallbackPinning::invokeCallbackFromNative);

        worker.join();
        System.out.println("Completed");
    }
}
~~~

This is **standard Java 21+ code**, requiring no preview. The native method `invokeCallbackFromNative` has signature `()V` (no parameters, returns `void`). The callback `onCallback` is a `private` static method; JNI can still look up this method by name/signature from the current class.

### 6.2. Write `native_pin_demo.c`

~~~c
#include <jni.h>

JNIEXPORT void JNICALL
Java_NativeCallbackPinning_invokeCallbackFromNative(
        JNIEnv *env, jclass clazz) {

    jmethodID callback = (*env)->GetStaticMethodID(
            env, clazz, "onCallback", "()V");

    if (callback == NULL) {
        return;  // JVM has set a pending exception if lookup failed.
    }

    // Calls back into Java synchronously; native frame remains on stack when callback blocks.
    (*env)->CallStaticVoidMethod(env, clazz, callback);
}
~~~

C does not call `sleep` itself; it simply calls back into Java via JNI. **`Thread.sleep(300)` occurs in the Java callback yet underneath a native frame**, unlike `MonitorBaseline`.

If the callback throws an exception, JNI leaves a Java exception pending; production code must design handling/propagation policies and resource cleanup compliant with the JNI spec. This minimal example holds no long-lived native references and performs no native heap allocation.

### 6.3. Compiling on Linux (with GCC/Clang)

Ensure the `JAVA_HOME` environment variable points to the **JDK in use**, and a C compiler is installed. Run the commands in the directory containing both files:

~~~bash
javac -h . NativeCallbackPinning.java

cc -fPIC -shared \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o libpin_demo.so native_pin_demo.c
~~~

`javac -h .` generates the JNI header with exact names/signatures. The C example above uses the exact function name `Java_NativeCallbackPinning_invokeCallbackFromNative`; verify against the generated header if changing package, class name, or native method signature.

On **macOS**, use the `darwin` include directory and name the library `libpin_demo.dylib`:

~~~bash
javac -h . NativeCallbackPinning.java
cc -dynamiclib -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/darwin" \
  -o libpin_demo.dylib native_pin_demo.c
~~~

On **Windows**, a compatible C compiler and JNI headers in `%JAVA_HOME%\include` and `%JAVA_HOME%\include\win32` are needed; the corresponding library is `pin_demo.dll`. Compiler name/invocation depends on the installed toolchain. In all three cases, `System.loadLibrary("pin_demo")` expects the logical name `pin_demo` without `.so`/`.dylib`/`.dll`.

### 6.4. Running and recording JFR

Example on Linux/macOS/Windows when the library is in the current directory:

~~~shell
java -Djava.library.path=. NativeCallbackPinning
~~~

Typical output:

~~~text
In callback, virtual = true
Completed
~~~

To record JFR to `pinning.jfr`:

~~~shell
java -Djava.library.path=. \
     -XX:StartFlightRecording=filename=pinning.jfr,dumponexit=true \
     NativeCallbackPinning
~~~

> **If using PowerShell/Command Prompt:** Place `java` options on **a single line**, without Bash's `\` line continuation.

After the program exits, read the JFR file:

~~~shell
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
~~~

In a supported JDK environment with appropriate event recording settings, `Thread.sleep(300)` under a JNI frame is a **path capable of producing a pinning event**. The `jdk.VirtualThreadPinned` event is typically enabled by default with a **20 ms** duration threshold. Exact results depend on JDK version/build, duration, JFR settings, and JVM execution paths; **do not fabricate a fixed JFR record** claiming reproduction if you have not actually observed it.

If JFR emits the event, inspect:

| Field/data | How to read |
|---|---|
| `duration` | How long the virtual thread was blocked while pinned, not the duration of the entire native call. |
| `eventThread` | Virtual thread that emitted the event. |
| `stackTrace` | Java frames at the blocking point; typically includes the callback and `Thread.sleep`/park. |
| `blockingOperation` (JDKs with this field) | Wait operation at the Java/VM layer, e.g. `LockSupport.park`. |
| `pinnedReason` (JDKs with this field) | E.g. `Native or VM frame on stack`. |
| `carrierThread` (JDKs with this field) | Platform thread held when the virtual thread could not unmount. |

Use `jfr print --events jdk.VirtualThreadPinned` to query events; if none appear, inspect `jfr summary`, duration, event/threshold configuration, and actual results on your JDK before concluding.

## 7. Where can callbacks block?

`Thread.sleep` is merely an easy-to-reproduce example. In applications integrating native libraries, callbacks can also wait on:

| Java callback executes | Wait type | Risk if native frame remains active |
|---|---|---|
| `Thread.sleep(...)` | Timed wait | Carrier may be held for the entire sleep duration. |
| `BlockingQueue.take()` | Waiting for an item | Can hold the carrier long when the queue is empty. |
| `Future.get()` / `CompletableFuture.join()` | Waiting for async result | Easily drags out if the target task is unfinished or depends on scarce resources. |
| `LockSupport.park(...)` | Park thread | Cannot unmount if a native frame blocks the continuation. |
| `Object.wait(...)` / waiting on a monitor | Waiting for signal or monitor ownership | JEP 491 addresses pure Java monitors; an **active native frame** remains an independent pinning cause. |
| Performing blocking network/database I/O in callback | Waiting on external system | If the path needs to park the virtual thread with a native frame present, the carrier may stay occupied. |

Not every callback is dangerous. Callbacks that **run fast, do not wait, and do not hold locks long** are rarely concerning. Look for long **and frequent** blocking under native frames, especially when many virtual threads pass through a native wrapper concurrently.

### Easily confused callback patterns

- **Synchronous JNI:** Native directly calls a Java method on the caller thread itself; this is the exercise's scenario.
- **Synchronous FFM upcall:** A foreign function calls a Java `MethodHandle` via an upcall stub; if invoked on the same virtual thread with a native frame, the risk is similar.
- **Callback on a native-owned OS thread:** A native library creates its own thread, attaches to the JVM, and calls Java. The callback runs on that thread, **not automatically a virtual thread**, so do not attribute every delay to virtual-thread pinning.
- **Library internal event loop:** Callbacks run on a dedicated thread managed by the library/framework; know the real threading model before changing design.

Calling `Thread.currentThread().isVirtual()` in the callback is a practical check, though it **only tells the thread type**, not whether a native frame is pinning. Combine with JFR, stack traces, and library documentation.

## 8. Reducing pinning by designing fast callbacks

The goal is to **exit the native frame as soon as reasonably possible**, then execute potentially blocking Java work on an independent virtual thread or existing event-processing system.

Suppose a native callback reports an event and **does not require a synchronous reply**. Instead of:

~~~java
// Avoid long waits inside synchronous callbacks from JNI/FFM:
static void onEvent(String payload) throws InterruptedException {
    Thread.sleep(300);
    process(payload);
}
~~~

Separate intake from processing:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.LongAdder;

public class CallbackHandoff {
    private static final BlockingQueue<String> EVENTS =
            new ArrayBlockingQueue<>(1024);
    private static final LongAdder DROPPED = new LongAdder();

    // Native callback calls this method: fast, no put()/take().
    public static void onEventFromNative(String payload) {
        if (!EVENTS.offer(payload)) {
            DROPPED.increment(); // Example policy: record rejected events.
        }
    }

    // Runs on a separate virtual thread, outside the callback's JNI stack.
    public static void consumeForever() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            String event = EVENTS.take();
            process(event);
        }
    }

    private static void process(String payload) {
        System.out.println("Processed: " + payload);
    }
}
~~~

This example is an **architectural fragment**, not spawning or starting the consumer itself. In a real application, you must launch the consumer with lifecycle management, shutdown/interrupt handling, backpressure policy, retries, and durable storage if event loss is disallowed.

**Do not carelessly change `offer` to `put`** in the callback: `put` can wait when the queue is full, bringing blocking right back under the native frame. If zero data loss is mandatory, you need an acknowledgment protocol and native-side buffering/threading support, or synchronous processing with explicit concurrency limits.

If the JNI/FFM callback **must immediately return a result** to the native caller, you **cannot** arbitrarily make it asynchronous and return early. In that case, consider changing the protocol, shortening the callback, or moving the entire native interaction onto a dedicated thread group.

## 9. When synchronous native calls cannot be avoided

For legacy libraries or devices forcing long native calls, a practical option is to **isolate native work** from the carrier pool using a **bounded pool of platform threads**, letting the calling virtual thread wait on `Future.get()`.

Diagram:

~~~mermaid
flowchart LR
    A["Virtual thread handling request"] -->|"submit"| B["Bounded queue"]
    B --> C["Platform thread pool"]
    C --> D["Call native/JNI/FFM"]
    D --> E["Return result"]
    E --> A
    A -. "Future.get() waits:<br/>virtual thread usually unmounts" .-> C
~~~

Example body of a service having `ExecutorService nativeWorkers`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

public class NativeIsolation {
    // Initialize with bounded workers; shut down executor on application exit.
    private static final ExecutorService NATIVE_WORKERS =
            Executors.newFixedThreadPool(4);

    static int performFromVirtualThread() throws Exception {
        Future<Integer> task = NATIVE_WORKERS.submit(
                NativeIsolation::nativeDependentWork);
        return task.get();
    }

    private static int nativeDependentWork() {
        // Replace with actual blocking JNI/FFM call of the application.
        return 42;
    }

    public static void main(String[] args) throws Exception {
        try {
            Thread worker = Thread.ofVirtual().start(() -> {
                try {
                    System.out.println(performFromVirtualThread());
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            });
            worker.join();
        } finally {
            NATIVE_WORKERS.shutdown();
        }
    }
}
~~~

This snippet runs in pure Java to illustrate the **coordination flow**; `nativeDependentWork()` is a stub containing no actual native work. When replaced with a real native call, the threads executing the native call are **platform threads**, bounding concurrent native calls and avoiding holding virtual thread scheduler carriers on those calls.

Trade-offs:

- You still **consume OS threads** in the platform pool; the goal is to **set bounds** and **isolate resources**.
- `Executors.newFixedThreadPool(4)` has an **unbounded default queue**, and should not be used verbatim when request volume can grow without bound. Real applications should use `ThreadPoolExecutor` with a **bounded queue**, timeouts/rejection policies, and backlog monitoring.
- `Future.get()` can unmount the waiting virtual thread on modern JDKs, yet does not fix native code that itself blocks/hangs long or ignores interruption.
- Explicitly design timeouts, cancellation, shutdown, and exception propagation; `Future.cancel(true)` **does not guarantee** an uninterruptible native call stops immediately.
- If all requests wait on a sequential native API, throughput remains bounded by that native resource.

Only choose this approach **after measuring** that the native boundary genuinely consumes carriers and isolation is needed. Do not apply it blindly to every small JNI call, because thread switching/queuing has overhead and can affect event ordering.

## 10. Diagnosing with JFR, thread dumps, and load measurements

### 10.1. Recording JFR at application startup

Common command to record a run of a Java application:

~~~shell
java -XX:StartFlightRecording=filename=app.jfr,dumponexit=true \
     -jar your-app.jar
~~~

Put on a single line on Windows. The recording finishes when the JVM exits, then inspect:

~~~shell
jfr summary app.jfr
jfr print --events jdk.VirtualThreadPinned app.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed app.jfr
~~~

Per Oracle guidance, `jdk.VirtualThreadPinned` is enabled by default with a **20 ms** threshold in common configurations. If you want to detect shorter events or if JDK versions/JFR configs differ, inspect event configuration in **JDK Mission Control/JFR settings** rather than assuming a fixed threshold for every recording.

For a running server process with a known PID, start a JFR recording:

~~~shell
jcmd <PID> JFR.start name=pin-check settings=profile duration=60s filename=pin-check.jfr
~~~

Once the recording finishes, inspect its contents:

~~~shell
jfr print --events jdk.VirtualThreadPinned pin-check.jfr
~~~

Use `jcmd <PID> JFR.check` to check recording status if needed.

### 10.2. Thread dumps to inspect thread types and call stacks

~~~shell
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

These dumps help inspect platform/virtual threads in the system, though they **do not replace** JFR events carrying pin durations. Seeing native frames or callbacks in a dump is a clue; cross-reference with JFR metrics, native traces, or stuck requests.

Some newer JDKs also provide scheduler diagnostic commands like `Thread.vthread_scheduler`, yet **you must verify available commands using `jcmd <PID> help`** on the exact JDK running; do not assume every JDK 26 command exists on JDK 24.

### 10.3. Reading evidence before prioritizing fixes

| Symptom | How to check | Reasonable action |
|---|---|---|
| Many long `jdk.VirtualThreadPinned` events, stack in JNI callback | JFR events and call stack | Shorten callback or avoid blocking under native frames. |
| Slow load, no pinned events, native calls still occupy many OS threads | Native profiler, thread dumps, call durations | Measure native time directly; consider bounded platform worker pool. |
| `synchronized` holds lock long with no native frame | Monitor profiling, lock contention/latency | Shrink critical section / remove I/O from lock **due to contention**, do not blindly classify as Java 24 pinning. |
| Pinned events related to class initialization | JFR, stack trace, specific JDK build | Check version; JDK 26+ reduced most waiting on another thread's initializer, though exceptions remain. |
| Callback runs on a thread created by the native library | `Thread.currentThread().isVirtual()`, thread name, native docs | Verify actual threading model before changing handling. |
| Native worker queue grows continuously | Queue length, reject count, p95/p99 wait time | Add backpressure and request rate limits; size pool to native capacity. |

A reliable investigation workflow is **measure real load** → **capture JFR/thread dumps** → **identify call stack and version** → **fix blocking boundary** → **re-measure throughput/latency, carrier utilization, and errors**. Rare events lasting a few tens of milliseconds carry a very different priority from thousands of callbacks pinning carriers for seconds.

## 11. Special notes on class initialization and legacy guidance

Virtual threads documentation written for JDK 21–23 often shows:

~~~java
synchronized (lock) {
    blockingOperation();
}
~~~

And then recommends replacing it with `ReentrantLock` to avoid pinning. **On Java 24+**, JEP 491 changed how the JVM handles monitors; that rule should not be applied as a blanket requirement. If `blockingOperation()` passes through a native frame with a synchronous callback, **changing the Java lock will not resolve the native frame**.

Another branch to distinguish is **class initialization**:

- On JDK 24–25, a virtual thread waiting on a class being initialized by another thread can still hold its carrier along certain internal VM paths.
- **JDK 26 (JDK-8369238)** improves common initialization paths: virtual threads **can usually unmount** while waiting for another thread to finish initializing a class.
- This is **not** a guarantee that “no class initializer ever pins” on every path. Code intentionally performing long waits inside `static { ... }` still needs testing per environment; paths through native methods/special VM paths can still differ.

To reduce risks unrelated to pure pinning:

- Avoid network I/O, lock waiting, or mutual waiting on other threads inside `static initializer` blocks.
- Do not allow class initialization to form circular dependencies between tasks waiting on one another.
- If suspecting a class initialization wait issue, check the build and JDK 26+ release notes before copying workarounds meant for JDK 24.

**The primary focus of this lesson remains native code and callbacks** — this limitation is still explicitly documented by Oracle in current JDK virtual threads guides.

## 12. Exercises and self-assessment questions

1. **Explain the diagram:** Draw the flow `virtual thread → JNI → Java callback → BlockingQueue.take()`. Identify when the native frame exists and when the carrier cannot unmount.
2. **Distinguish same vs. different thread:** Compare synchronous JNI `CallVoidMethod` with native code spawning an OS thread and attaching to the JVM to invoke a callback. In which case does the callback run on the original virtual thread?
3. **Baseline:** Run `MonitorBaseline.java` on JDK 24+ and explain why plain `synchronized` is no longer a pinning cause as in JDK 21–23.
4. **JNI hands-on:** If you have a C compiler, compile `NativeCallbackPinning.java` and `native_pin_demo.c`, then record `pinning.jfr`. Report whether you **actually observed** the event; if not, check possible causes.
5. **Detecting wait points:** Replace `Thread.sleep(300)` in the callback with waiting on `BlockingQueue.take()` with a safe release mechanism; observe pin duration. Do not let the demo hang indefinitely.
6. **Boundary-splitting design:** Propose a bounded queue for one-way event callbacks. Describe the policy when the queue is full and why `queue.put(...)` can reintroduce pinning.
7. **Native worker pool:** Explain why `Future.get()` on a virtual thread can wait without holding a carrier while a platform worker stays busy in the native call. State how to bound the backlog.
8. **Version check:** State the changes in JEP 491 (JDK 24) and JDK-8369238 (JDK 26) that older articles do not reflect.
9. **Monitoring distinction:** Why is the absence of `jdk.VirtualThreadPinned` **not sufficient** to claim a native function does not occupy an OS thread?
10. **Impact assessment:** With 200 callbacks per second, each waiting 300 ms under a native frame, estimate the average number of carriers that could be occupied without concurrency limits; explain why real load measurement and burst modeling are needed.

**Completion criteria:** You can distinguish **pinning due to an active native frame** from `synchronized` issues improved by JEP 491; you can read JFR indicators, describe synchronous callbacks, and propose a fix with resource bounds, timeouts/backpressure, and re-testing.

## 13. References

1. OpenJDK, [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor/`Object.wait()` improvements in JDK 24 and pinning observation mechanisms.
2. Oracle, [Virtual Threads — Java 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — carriers, mount/unmount, remaining pinning in native/foreign functions, and JFR events.
3. Oracle, [Virtual Threads — Java 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — updated guidance on native pinning and `jdk.VirtualThreadPinned`.
4. Oracle, [JDK 26 Release Notes — JDK-8369238](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — virtual threads normally unmount when waiting on another thread to initialize a class.
5. Oracle, [Java Native Interface Specification — Design Overview](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/design.html) — JNI model, native methods, `JNIEnv`, and callbacks.
6. Oracle, [Java Native Interface Specification — Functions](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/functions.html) — `GetStaticMethodID`, `CallStaticVoidMethod`, `AttachCurrentThread`.
7. Oracle, [Linker — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Linker.html) — FFM downcalls/upcalls and native interaction.
8. Oracle, [jfr Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — reading, summarizing, and printing events from JFR recordings.

> **Operational rule:** Use a JDK still receiving security updates appropriate for your deployment environment, test every JNI/FFM library on the target build/OS, and rely on measurement results. **Pinning does not by itself prove code is wrong**; it warrants intervention when **frequent, prolonged, and materially affecting scalability**.
