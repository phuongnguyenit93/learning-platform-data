# Reviewing the Carrier, Mount, Unmount Model and Causes of Pinning Before Java 24

## 1. Why understand the legacy mechanism when working with newer JDKs?

**Virtual threads** make it possible to write programs handling high concurrent I/O in a *thread-per-task* style, without needing a dedicated OS thread for every request. They became an **official feature in Java 21 (JEP 444)**. However, from **JDK 21 through JDK 23**, an implementation limitation caused a virtual thread running inside `synchronized` to potentially suffer **pinning** to a platform thread upon encountering a blocking operation. This is important knowledge for analyzing benchmarks, thread dumps, and optimization advice in older documentation.

**Starting in JDK 24, JEP 491 — Synchronize Virtual Threads without Pinning — removed the pinning cause tied to Java monitors in `synchronized`.** This change belongs to the runtime, is **not preview**, and requires neither syntax changes nor `--enable-preview`. Other cases, especially native/foreign code, can still hold the carrier. Both JDK 24 and JDK 27 documentation confirm this remaining limitation. Therefore, a rule such as “whenever you have `synchronized`, switch to `ReentrantLock` to save virtual threads” is **no longer a general recommendation for JDK 24+**.

This lesson belongs to the **Virtual threads and synchronized** chapter of the **JAVA_VERSION_JAVA24** module. The focus is on **reviewing the carrier, mount, unmount model and causes of pinning before Java 24**, then connecting it to decisions on using newer JDKs, testing, and upgrading today. After this lesson, you will be able to:

1. Distinguish virtual threads, platform threads, and carriers; describe a **mount → unmount → remount** cycle.
2. Explain why in JDK 21–23, blocking while holding a monitor could degrade the virtual-thread scheduler's throughput.
3. Distinguish **pinning**, **monitor contention**, **blocking I/O**, **CPU saturation**, and **connection limits to external services**.
4. Accurately state JEP 491's changes in JDK 24, scenarios that can still hold a carrier, and how to diagnose them using JFR.
5. Run an example with **separate** monitors to compare two JDK generations, then make appropriate engineering choices for modern applications.

**Source documentation:** [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444), [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491), [Oracle JDK 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html), [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html), [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

## 2. Virtual thread, platform thread, and carrier are three distinct roles

### 2.1. Platform thread is the unit scheduled by the operating system

A **platform thread** is a `java.lang.Thread` object bound to an OS thread. The operating system decides when the OS thread runs on a CPU; stack and OS thread resources make having very many concurrent platform threads expensive. In a *thread-per-request* program using platform threads, each request waiting on the network or database typically continues holding its OS thread during the wait.

### 2.2. Virtual thread is still a `Thread`, but scheduled by the JVM

A **virtual thread** is also a `java.lang.Thread` object, with Java identity, stack trace, interrupt mechanism, and synchronization semantics. The difference is that the JVM can **suspend the virtual thread, save its execution state, and run another virtual thread on the available OS thread**. In typical HotSpot implementations, platform threads running virtual threads are called **carrier threads**, managed by a scheduler (usually related to `ForkJoinPool`).

**Carrier is not another name for a virtual thread.** A single carrier can sequentially run many virtual threads; a virtual thread can also run on different carriers across resumptions. At any point while executing Java code, a virtual thread is attached to one carrier, not running on two carriers simultaneously.

```mermaid
flowchart TD
    A[Virtual thread V1: ready] --> B[Mount V1 onto carrier C1]
    B --> C[Execute Java on C1's OS thread]
    C --> D{Does blocking operation support unmounting?}
    D -->|Yes and not pinned| E[Unmount V1: save waiting state]
    E --> F[Carrier C1 free, takes V2]
    E --> G[I/O completes or V1 is woken up]
    G --> H[Remount V1 onto an available carrier C1 or C2]
    H --> C
    D -->|No, carrier is held| I[V1 waits with C1]
    I --> J[C1 cannot run V2 yet]
```

This is a **conceptual model**, not a guarantee that *every* blocking call unmounts or that remounting will use a different carrier. Scheduling is an implementation detail and depends on the blocking situation, operating system, JDK, and native frames on the stack.

### 2.3. How do mount and unmount happen?

A simple lifecycle:

1. The program creates V1 using `Thread.ofVirtual().start(task)` or `Executors.newVirtualThreadPerTaskExecutor()`.
2. When V1 is ready to run, the scheduler **mounts** V1 onto carrier C1. The task's Java code executes on the OS thread backing C1.
3. V1 calls a waiting operation supported by the virtual thread mechanism, such as most blocking socket I/O. The JVM can **unmount** V1, preserve the virtual thread's waiting state, and let C1 run V2.
4. When data arrives or the task is woken up, V1 returns to runnable state and is **remounted** onto a free carrier, which may be C1 or C2.
5. V1 continues executing **with the same `Thread` identity**. `Thread.currentThread()` inside the task still returns **V1**, not a new virtual thread just because the carrier changed.

**First example, no preview needed on JDK 21 and later:**

```java
public class VirtualThreadBasics {
    public static void main(String[] args) throws InterruptedException {
        Thread virtual = Thread.ofVirtual().name("request-1").start(() -> {
            System.out.println(Thread.currentThread());
            try {
                Thread.sleep(150);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
            System.out.println("isVirtual=" + Thread.currentThread().isVirtual());
        });
        virtual.join();
    }
}
```

`Thread.sleep(150)` in a normal virtual thread typically allows unmounting. **The output does not prove which carrier V1 ran on**, nor does it guarantee exact scheduler timing order. The goal of the example is to show virtual thread identity and standard API syntax.

## 3. What exactly is pinning?

**Pinning** is a situation where a virtual thread **cannot unmount from its carrier at a point where it needs to wait**, causing the OS thread backing the carrier to remain occupied until the operation completes. The number of virtual threads can be very large, while **carriers are still finite OS threads**, so frequent long-running pinning can reduce throughput or cause latency spikes.

Let us distinguish easily confused terms:

| Phenomenon | Can the carrier run other tasks? | Primary consequence |
| --- | --- | --- |
| V1 waits on unmount-capable socket I/O | Usually **yes**, after V1 unmounts | Efficient OS thread usage when many requests are waiting |
| V1 waits but **is pinned** | **No**, while it must wait with the same carrier | Carrier is held; may starve the virtual-thread scheduler of workers |
| V1 performs continuous CPU computation | **No**, while V1 is using the carrier | CPU / execution time is occupied; **not automatically pinning** |
| V1 and V2 contend for one monitor | Only one enters the critical section | **Lock contention/serialization** per lock contract; can occur on any JDK |
| Many tasks wait on a semaphore/connection pool | Depends on the waiting operation and implementation | External resource limit; cannot be concluded as pinning |

> **Key takeaway:** A virtual thread **holding `synchronized`** is not automatically a performance incident. In JDK 21–23, severe impact occurred when it **performed frequent or sufficiently long blocking while still inside the monitor**. A short computational critical section operating solely in memory is usually not a pinning issue.

## 4. Why did `synchronized` pin carriers on JDK 21–23?

### 4.1. Monitors were tied to carrier identity

In the HotSpot model before JEP 491, Java object monitors were managed in a way that tied ownership to the **platform thread running the virtual thread**. If V1 entered `synchronized (lock)` and then reached a potentially blocking operation such as `Thread.sleep`, a socket read, or `BlockingQueue.take()`, the JVM **could not unmount V1 in the context of holding the monitor** in the normal way while maintaining monitor ownership. The virtual thread had to stay attached to the carrier while waiting.

An example that is **valid Java**, yet can cause carrier pinning on JDK 21–23:

```java
class LegacyMonitorCode {
    private final Object lock = new Object();

    void process() throws InterruptedException {
        synchronized (lock) {
            updateInMemoryState();
            Thread.sleep(300); // JDK 21-23: may hold carrier while waiting
        }
    }

    private void updateInMemoryState() { /* update state */ }
}
```

**Why is the code not wrong in terms of correctness?** Java still guarantees lock exclusivity, visibility, and *happens-before* relationships of `synchronized`. The issue is **runtime scalability**: the time V1 sleeps or waits on I/O prevents one carrier from serving other virtual threads. With a few isolated requests, the difference is hard to see; under high load, many carriers occupied simultaneously can cause new tasks to wait long even when CPU is underutilized.

### 4.2. Waiting to *enter* a monitor and `Object.wait()` are separate cases

Beyond **holding** a monitor and blocking, distinguish:

- **Contended monitor enter:** V1 wants to enter `synchronized (lock)`, but the lock is held by another thread. Before JEP 491, the monitor mechanism could cause the carrier to be held while waiting for the monitor; this kind of lock contention is **different** from holding the lock and calling socket I/O.
- **`Object.wait()`:** by Java rules, a thread calling `wait()` must own the monitor and must **temporarily release that object's monitor** while waiting, then **reacquire** the monitor before proceeding. Before JDK 24, monitor-tied waiting did not provide an unmount mechanism as flexible as after JEP 491; in some cases the JVM had to use compensating carriers to maintain progress. Do not describe `Object.wait()` as “still holding the monitor while waiting”—that is **wrong regarding lock semantics**.
- **True contention:** If very many requests must enter a single critical section and the inside runs slowly, Java will still **serialize them** even when JEP 491 no longer pins the carrier. Solutions may include narrowing the critical section, redesigning shared state, or avoiding I/O while holding locks; upgrading the JDK alone does not remove the sequential nature of a monitor.

### 4.3. Pinning can also come from native/foreign frames

Even in JDK 21–23, `synchronized` **was not the only cause**. Native methods (JNI) and foreign function calls may require maintaining binding to the OS thread when the stack contains native/VM frames, preventing the virtual thread from unmounting at blocking points. This limitation still needs evaluation on newer JDKs.

```text
JDK 21-23:
Virtual V1 → mount carrier C1 → synchronized → blocking I/O
                                  ↓
                     monitor-related pinning
                                  ↓
                  carrier C1 is held while V1 waits

JDK 24+ (JEP 491):
Virtual V1 → mount carrier C1 → synchronized → blocking I/O
                                  ↓
                V1 usually unmounts even while holding monitor
                                  ↓
              carrier C1 can serve V2
```

This is a difference in **runtime mechanism**, not a change in Java locking rules: outside the critical section, other threads still must wait until V1 actually exits `synchronized`.

## 5. What did JEP 491 in Java 24 change?

[JEP 491](https://openjdk.org/jeps/491) was delivered in **JDK 24** under the title **Synchronize Virtual Threads without Pinning**. The JVM changed how object monitors are handled so that lock ownership does not depend on the current carrier. A virtual thread can retain monitor ownership across unmount/remount phases, or wait to enter a monitor without by default occupying an OS thread for the entire wait duration.

| Situation | JDK 21–23 | JDK 24+ |
| --- | --- | --- |
| Blocking I/O / `sleep` inside `synchronized` | May pin carrier | **No longer pins solely due to holding a Java monitor**; can unmount when the blocking operation supports it |
| V1 must wait to enter an occupied monitor | May hold carrier while waiting | Monitor mechanism supports virtual threads waiting more efficiently |
| `Object.wait()`/`notify` | Waiting/reacquiring monitor had carrier-specific limitations | Can unmount more appropriately; **monitor release/reacquire rules unchanged** |
| Blocking in JNI/FFM or native/VM frame | May still pin | **May still pin**; JEP 491 does not solve every case |
| Long critical section due to lock contention | Threads still must wait for the lock | **Still must wait for the lock**; JEP 491 does not create parallelism for the same monitor |
| CPU-bound work, non-blocking | Uses carrier during execution | Still uses carrier during execution; virtual threads do not accelerate CPU |

JEP 491 is an **official runtime improvement**, not a new API to call and does not require `--enable-preview`. Valid compiled classes can benefit when moving the runtime to JDK 24+, though performance and library compatibility should be tested for the specific environment.

**Note on remaining pinning:** Both [Oracle JDK 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) and [Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) documentation still list native methods and foreign functions as pinning causes to watch for. In certain special VM paths, such as class initialization or native interactions, a carrier may also be held. Do not deduce that “JDK 24 eliminates all pinning.”

## 6. Experiment distinguishing carrier pinning from lock contention

The experiment below uses **a separate monitor per task**, in order to highlight historical pinning. If all tasks share one monitor, waiting time will be dominated by **lock contention**, making it hard to attribute to carriers.

Create `CarrierPinningLab.java`:

```java
import java.util.concurrent.Executors;

public class CarrierPinningLab {
    private static final Object SHARED_MONITOR = new Object();
    private static final int TASKS = 20;

    private static void doWork(boolean sharedMonitor) {
        Object monitor = sharedMonitor ? SHARED_MONITOR : new Object();
        synchronized (monitor) {
            try {
                Thread.sleep(200); // blocking while holding Java monitor
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) {
        boolean shared = args.length > 0 && args[0].equals("shared");
        long start = System.nanoTime();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < TASKS; i++) {
                executor.submit(() -> doWork(shared));
            }
        } // ExecutorService.close() waits for tasks to finish

        double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf("mode=%s, tasks=%d, elapsed=%.3f s%n",
                shared ? "shared-monitor" : "separate-monitors", TASKS, seconds);
    }
}
```

### 6.1. How to run for comparison

Compile using standard Java 21+ APIs (just run on **each respective JDK**, no preview needed):

```bash
java --version
javac --version
javac CarrierPinningLab.java
```

Run both modes with low virtual-thread scheduler parallelism to make differences easier to observe. This is an **experimental setup**, not a default configuration for production:

```bash
java -Djdk.virtualThreadScheduler.parallelism=2 CarrierPinningLab
java -Djdk.virtualThreadScheduler.parallelism=2 CarrierPinningLab shared
```

**How to interpret results (trends only, not a fixed-number benchmark):**

| Mode | JDK 21–23 | JDK 24+ |
| --- | --- | --- |
| `separate-monitors`: each virtual thread holds a separate lock then calls `sleep` | Many sleeping virtual threads **pin** carriers; total time can scale with available carriers | Virtual threads can **unmount** while sleeping even when holding a monitor; usually finish closer together |
| `shared-monitor`: all virtual threads contend for the **same** lock | Tasks must enter the critical section one by one; carrier pinning can worsen the situation | Tasks **still** must enter one by one; solving pinning does not remove lock contention |

`-Djdk.virtualThreadScheduler.parallelism=2` is a **JDK/implementation-specific** scheduler tuning property used to observe behavior, not a performance tuning contract across all vendors. Actual timings depend on CPU, machine load, JVM startup time, scheduler scheduling, and JDK version. Run multiple times, compare against a control, and avoid concluding “no more pinning” from a single `elapsed` number.

**Do not use this measurement to infer real system limits:** in production, network I/O, connection pools, databases, thread-locals, transactions, class loading, and native libraries can create other bottlenecks. The experiment only isolates a historical monitor mechanism.

### 6.2. Why shouldn't you convert every `synchronized` to `ReentrantLock`?

Before Java 24, if a piece of code had **long and frequent blocking inside `synchronized`** causing many carriers to be pinned, switching to `ReentrantLock` at that exact hotspot could help virtual threads park/unmount more effectively:

```java
import java.util.concurrent.locks.ReentrantLock;

class LockAlternative {
    private final ReentrantLock lock = new ReentrantLock();

    void update() throws InterruptedException {
        lock.lock();
        try {
            Thread.sleep(200);
        } finally {
            lock.unlock();
        }
    }
}
```

**This was a historical workaround for Java 21–23 pinning**, not a mandatory rule for JDK 24+. Moreover, `ReentrantLock` **is still a lock**: if 20 tasks share a single `LockAlternative` instance and each holds the lock for 200 ms, the tasks still have to serialize. On newer JDKs, choose `ReentrantLock` when you genuinely need its features (`tryLock`, timeouts, `lockInterruptibly`, multiple `Condition`s, etc.) or when a benchmark demonstrates a benefit.

For simple `synchronized` blocks protecting in-memory operations, keeping them as-is is usually more readable and less code. If the issue is holding a lock across I/O, consider **narrowing the lock scope, reducing shared state, or moving I/O outside the critical section** according to application semantics, rather than merely changing the lock type.

## 7. Common diagnostic mistakes

| Hasty claim | Accurate analysis |
| --- | --- |
| “Virtual thread is `WAITING` so it is occupying an OS thread” | Virtual thread may **unmount** while waiting; check whether pinning occurs and whether a carrier is actually held |
| “There is `synchronized`, so JDK 25 still pins like Java 21” | **False for monitor-related pinning:** JEP 491 was delivered in Java 24; check other native/VM causes as well |
| “Having many virtual threads makes the CPU run in parallel faster” | Virtual threads improve **concurrency of wait-heavy workloads**, not the number of CPU cores |
| “Lock contention means the JVM is pinning” | Lock contention is **competing for data access**; pinning is **failing to unmount from a carrier while waiting**. Both can coexist, yet they are different |
| “`Object.wait()` keeps holding the monitor while waiting” | `wait()` **releases the monitor of the waited object** and must reacquire it before continuing; carrier behavior is a separate matter |
| “JEP 491 removes all causes of pinning” | Native/FFM and certain VM paths can still hold carriers |
| “Using `ReentrantLock` makes all requests run in parallel” | Requests using the **same lock** still execute the critical section sequentially |
| “Seeing no JFR events means there is no bottleneck” | There are duration thresholds, event configurations, and other bottlenecks; cross-check CPU, lock contention, I/O, and system load |
| “Virtual threads are cheap so we must create a bounded pool of a few hundred threads” | Use **one virtual thread per task**; limit finite resources with semaphores/connection pools instead of pooling virtual threads |

**Example of limiting resources at the right layer:** If a database only allows 20 concurrent connections, configure a connection pool or `Semaphore(20)`, even if the application can have thousands of virtual threads. Do not use capping the total number of virtual threads as the sole mechanism to limit external service access.

## 8. Using JFR and thread dumps to inspect on current JDKs

### 8.1. JFR is the maintained pinning observation channel

Java Flight Recorder has the **`jdk.VirtualThreadPinned`** event to record when a virtual thread is pinned during blocking past a threshold. Oracle JDK 24 documentation states the event is enabled by default with a **20 ms threshold** in the described configuration; thresholds and collection should be verified against actual JFR configuration. Events `jdk.VirtualThreadStart`, `jdk.VirtualThreadEnd`, and `jdk.VirtualThreadSubmitFailed` also help observe lifecycle and scheduling failures.

Example enabling recording when running an application on JDK 24+:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true CarrierPinningLab
jfr print --events jdk.VirtualThreadPinned pinning.jfr
```

For a running application, a thread dump can be requested (replace `<PID>` with the actual process ID):

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thread dumps and JFR offer two different perspectives: **dumps** show where virtual threads are at a point in time, while **JFR** shows which events occurred during the recording window. A `jdk.VirtualThreadPinned` event typically includes a stack trace to locate native/VM paths causing carrier retention. In newer JDKs, the event may provide additional reason/blocking type fields depending on the release; do not rely on an old article's format and overlook the documentation and tools in use.

### 8.2. `jdk.tracePinnedThreads` is a historical option

Documents for **JDK 21–23** often instruct:

```bash
# Only use to reproduce and analyze JDK 21–23 systems
java -Djdk.tracePinnedThreads=full CarrierPinningLab
```

In those releases, the property prints stack traces when a virtual thread encounters pinning and may mark frames holding monitors. **Do not copy that instruction to diagnose pinning on JDK 24+**: the JEP 491 mechanism changed and the old diagnostic property is no longer the approach recommended by current documentation; use JFR `jdk.VirtualThreadPinned`. Do not add `--enable-preview` just to observe pinning, because both virtual threads and JEP 491 are official features in JDK 24.

### 8.3. When no pinned events appear yet the application is still slow

Ask further questions about **CPU saturation**, **connection pools**, **database locks**, **HTTP rate limits**, **GC pauses**, **class initialization**, **native calls**, and **monitor contention**. Combine operational metrics, wait times in external services, and realistic load patterns. Pinning is one possible cause of scalability problems, **not a catch-all name for every slowdown in an application using virtual threads**.

## 9. Checklist for upgrading from Java 21–23 to Java 24+

1. **Confirm the actual JDK:** record `java --version`, service runtime, and vendor. JDK 24 has JEP 491; newer JDKs inherit this change. If choosing a platform for long-term operations, check **currently supported releases** and security update schedules rather than staying on Java 24 just because it was the first release with JEP 491.
2. **Isolate I/O workloads:** measure throughput, tail latency, waiting task counts, CPU, and concurrency-limiting resources like connection pools. Do not just count virtual threads.
3. **Inventory `synchronized` blocks with long blocking** in JDK 21–23 applications to understand why old issues occurred. After switching JDKs, re-verify with JFR and load tests; it is **not mandatory** to replace them with `ReentrantLock` just to avoid monitor pinning.
4. **Distinguish remaining pinning** in JNI/FFM, class initialization, and operations that can hold OS threads per implementation details. If they occupy carriers on critical paths, consider changing/updating libraries or isolating native operations appropriately.
5. **Preserve lock semantics:** even though JDK 24 improves unmounting, `synchronized`, `wait`, and `notify` still obey the Java Memory Model; do not move blocking I/O outside locks if doing so alters data invariants without redesigning.
6. **Use virtual threads per task:** `Executors.newVirtualThreadPerTaskExecutor()` is the standard tool, not a fixed-size pool of virtual threads. Limit load on databases, downstream APIs, or other resources using appropriate mechanisms.
7. **Compare before/after on the same workload:** run with equivalent traffic, data, timeouts, and concurrency; measure JFR `jdk.VirtualThreadPinned`, monitor contention, latency, and errors. Also test shutdown, interruption, and external service overload.

### Connection to other Java 24 capabilities

JDK 24 also standardized **Stream Gatherers** (JEP 485), the **Class-File API** (JEP 484), improved **AOT class loading/linking** (JEP 483), and added **ML-KEM/ML-DSA** algorithms (JEP 496/497). They serve different goals and do not inherently solve pinning issues. Upgrade decisions should include separate tests for stream processing, bytecode tooling, startup time, and cryptographic configuration, while evaluating virtual thread performance according to the application's I/O characteristics.

## 10. Official sources and further reading

1. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): foundation of virtual thread scheduling, carriers, mount/unmount; virtual threads became an official feature in Java 21.
2. [Oracle JDK 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): **read as history** to understand `synchronized` pinning limitations in JDK 21 and the `ReentrantLock` guidance previously applied for long blocking.
3. [Oracle JDK 23 — Virtual Threads](https://docs.oracle.com/en/java/javase/23/core/virtual-threads.html): cross-reference monitor pinning limitations immediately before Java 24 and legacy diagnostic options.
4. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) and [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): official milestone of Java 24 monitor mechanism changes.
5. [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): current carrier model, remaining pinning causes, JFR events, and `jcmd Thread.dump_to_file`.
6. [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): verify applicability on newer JDKs when building current systems.
7. [Java SE 24 API — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html), [`Executors`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Executors.html), [`Object.wait`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Object.html): standard Java APIs; interrupt and monitor semantics did not change due to JEP 491.
