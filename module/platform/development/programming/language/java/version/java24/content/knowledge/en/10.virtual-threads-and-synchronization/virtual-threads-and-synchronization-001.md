# JEP 491: Synchronize Virtual Threads without Pinning

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Virtual threads and synchronized.
>
> **Objective:** explain virtual threads and carrier threads, identify the exact type of *pinning* addressed by JEP 491, distinguish holding a monitor from holding a carrier, use `synchronized` safely on JDK 24+, observe remaining pinning cases with JFR, and plan testing/upgrades.

**Release status:** **JEP 491 — Synchronize Virtual Threads without Pinning** was integrated as a **standard runtime improvement in JDK 24**. It is not a preview API or a feature requiring `--enable-preview`. Virtual threads have been a standard feature since **JDK 21 (JEP 444)**. From JDK 24 onward, ordinary `synchronized` is no longer a direct cause of a virtual thread being *pinned* to its carrier when waiting on a monitor or encountering a blocking operation inside a synchronized region. This continues to apply when running current JDK releases.

**Mandatory limitations to remember:** JEP 491 **does not eliminate all pinning**, does not make every blocking statement cost-free, does not fix race conditions/deadlocks, and does not turn virtual threads into a CPU acceleration solution. Old advice such as “whenever there is `synchronized`, you must convert it to `ReentrantLock` so virtual threads do not pin” applied to **JDK 21–23** behavior and should not be copied verbatim into code running on **JDK 24+**.

## 1. Why do virtual threads need not to hold the carrier while waiting?

### 1.1. Two kinds of threads and one scheduler

Java distinguishes between:

- **Platform thread**: a `Thread` bound to an operating system (OS) thread for its entire lifetime; having too many platform threads consumes OS memory and resources.
- **Virtual thread**: also a `java.lang.Thread`, but scheduled by the JVM; while executing Java code, it is *mounted* onto a platform thread called a **carrier**.
- **Unmount**: when a virtual thread enters a supported waiting operation, the JVM can suspend the virtual thread and release the carrier to run another virtual thread. When ready, it is mounted again, potentially on a different carrier.
- **Pinning**: in certain situations, a virtual thread cannot unmount while blocking, causing the carrier to remain held for the entire wait duration. If this occurs frequently and for long periods, system throughput may degrade.

```text
Virtual thread A ── mount ──> Carrier #1 ──> CPU
       │
       ├─ Executes Java code / processes request
       │
       ├─ Encounters a blocking operation that can unmount
       │       └─ A suspends; Carrier #1 serves Virtual thread B
       │
       └─ When ready: A is mounted again (does not need the same carrier)
```

Because virtual threads are lightweight, an application with many I/O-waiting requests can use a very large number of virtual threads without needing a corresponding number of carriers equal to the number of requests. **Virtual threads increase scalability for I/O-waiting tasks**; they do not inherently make a single CPU calculation faster.

### 1.2. When does holding a carrier become a problem?

Suppose a server has very many requests, each waiting on a database or the network. If virtual threads can unmount while waiting, the finite number of carriers will continue processing other requests. If many virtual threads are pinned during long waits, the number of available carriers drops; tasks that are ready to run may have to wait.

However, **pinning is not synonymous with a data bug**. It is a resource and concurrency-serving issue. Three conditions must be distinguished:

| Condition | Nature | Diagnostic question |
| --- | --- | --- |
| **Waiting on a monitor** | Thread is waiting to acquire the lock from `synchronized` | Who is holding the lock and for how long? |
| **Carrier pinning** | Virtual thread is blocking but cannot unmount | Is there a native/foreign/VM frame or another pinning cause? |
| **Deadlock** | Threads wait on each other's resources and cannot make progress | Is there a lock cycle or circular dependency? |

A thread **can wait on a monitor without pinning its carrier** on JDK 24+. This reduces carrier pressure, though it does not eliminate lock waiting time.

## 2. What does `synchronized` inherently guarantee?

Java uses an **intrinsic monitor** for an object. Syntax:

```java
private final Object lock = new Object();

void update() {
    synchronized (lock) {
        // Only one thread may hold this monitor at a time.
    }
}
```

Or locking the implicit monitor of `this`:

```java
synchronized void update() {
    // Equivalent to synchronized (this) around the method body.
}
```

Each monitor provides **mutual exclusion** and a **happens-before** relationship according to the Java Memory Model when one thread releases the monitor and another thread acquires that monitor later. `synchronized` helps protect invariants of shared state; JEP 491 **does not change** these fundamental guarantees.

An example usable on **Java 21+**:

```java
public final class ThreadSafeCounter {
    private long value;

    public synchronized void increment() {
        value++;
    }

    public synchronized long get() {
        return value;
    }
}
```

While threads concurrently increment `value`, `synchronized` ensures no increments are lost due to a race condition and `get()` observes a value consistent with synchronization. Using `volatile long value` instead is **not sufficient** to make the `value++` operation atomic. Another option could be `AtomicLong` if it better meets the requirements.

### 2.1. Pinning is not a semantic property of `synchronized`

Monitor rules in the Java language and how HotSpot manages **mounting/unmounting** virtual threads are two separate layers:

```text
          Java language / memory model
           synchronized and monitors
                    │
      mutual exclusion + happens-before
                    │
               HotSpot runtime
     ┌──────────────┴───────────────┐
     │                              │
JDK 21–23                        JDK 24+
monitor mechanism                 JEP 491
may pin carrier                   changes monitor management
when blocking                     so virtual thread unmounts
```

Therefore, upgrading the JDK can improve scalability **without needing to rewrite every `synchronized`**. Data protection and careful lock handling must still be maintained as before.

## 3. Before JDK 24, which monitor situations caused pinning?

In **JDK 21–23**, a virtual thread could be pinned when:

1. **Blocking on entering `synchronized`** because the monitor was held by another thread.
2. **Blocking inside `synchronized`**, such as `Thread.sleep`, network I/O waits, or parking.
3. **Calling `Object.wait()`** on a monitor and waiting to be woken up.

Example illustrating the old issue:

```java
private final Object lock = new Object();

void slowOperation() throws InterruptedException {
    synchronized (lock) {
        Thread.sleep(500); // JDK 21–23: sleeping while holding a monitor may pin.
    }
}
```

In JDK 21–23, a virtual thread calling `sleep` **inside a monitor region** could continue occupying its carrier. The exact same example on **JDK 24+** no longer pins the carrier solely for holding the monitor. It follows that replacing `synchronized` with `ReentrantLock` **solely because of monitor-related pinning** is no longer a general recommendation for JDK 24+.

**However:** even without pinning the carrier, `sleep` inside a synchronized block still **holds the monitor**. Other threads wanting to acquire the same `lock` still have to wait 500 ms or longer. JEP 491 changes **how the JVM waits**, not eliminating **contention over the resource protected by the lock**.

## 4. What did JEP 491 change in HotSpot?

The goal of JEP 491 is to allow virtual threads to wait on monitor operations without **forcing them to hold the mounted carrier**.

### 4.1. Three main improved scenarios

| Operation | JDK 21–23 | JDK 24+ with JEP 491 |
| --- | --- | --- |
| Waiting to enter `synchronized` because the monitor is held | May pin carrier while blocked | Can unmount; carrier serves other tasks |
| Supported I/O wait / `sleep` / `park` inside `synchronized` | Holding the monitor causes virtual thread pinning | Can unmount while maintaining proper monitor ownership |
| `Object.wait()` in a valid synchronized region | Old mechanism could pin | Can wait and be woken up without pinning **solely due to the monitor**; release/reacquire rules remain unchanged |

JEP 491 adjusts monitor execution so that ownership is properly tied to the **virtual thread** and does not pin it to the carrier. When the virtual thread is not running, the carrier is reused; when the virtual thread resumes, the JVM restores the context and monitor relationships according to the rules.

### 4.2. What does not change

- `synchronized` remains **mutually exclusive**: two virtual threads cannot concurrently own the monitor in a way that breaks critical section correctness.
- `wait()` must be called while **holding the monitor**; it releases the monitor to wait and reacquires the monitor before returning per its contract.
- `notify()`/`notifyAll()` only signal threads waiting on the monitor; they **do not immediately release the lock** until the notifying thread exits the synchronized region.
- Java still has deadlocks, starvation, and contention if developers design locking poorly.
- Native/foreign calls and certain JVM execution paths can still pin the carrier.
- If a blocking operation does not support unmounting or pins for a reason **other than a monitor**, JEP 491 does not guarantee the carrier will be released.

## 5. Practical example: monitor protecting state and blocking I/O

Consider a small cache service:

```java
import java.util.HashMap;
import java.util.Map;

public final class LockedCache {
    private final Map<String, String> cache = new HashMap<>();

    public String getOrLoad(String key) throws InterruptedException {
        synchronized (cache) {
            String result = cache.get(key);
            if (result != null) {
                return result;
            }

            // Simulate data source I/O: 100 ms.
            Thread.sleep(100);
            result = "value-" + key;
            cache.put(key, result);
            return result;
        }
    }
}
```

This code compiles on Java 21+. Starting in **JDK 24**, `Thread.sleep` inside `synchronized` is no longer a direct cause of carrier pinning. However, the code **still has a performance issue**: every request, whether for the same or different `key`, must queue up because the lock covers the entire data-loading process.

**Not pinning the carrier** and **not holding a lock for a long time** are two independent goals:

| Criterion | Inside `synchronized` in the example | If waiting work is moved outside the lock |
| --- | --- | --- |
| Monitor-related pinning on JDK 24+ | No | No |
| Monitor hold time | I/O duration plus Map operations | Shorter |
| Parallelism for independent keys | Restricted by a single lock | Can be improved |
| Risk of duplicate key loading | Usually avoided when only one thread loads | Must be handled separately if duplicate loading is undesirable |

Another design approach is using `ConcurrentHashMap`, per-key loading mechanisms, or controlled futures/promises, depending on cache requirements. **Do not arbitrarily move I/O outside a lock in a way that breaks invariants or causes unintended duplicate loads**; determine consistency requirements first.

### 5.1. Separate computation blocks from waiting time when possible

For a task waiting on an external service, if a lock only protects a statistics counter, keep the lock around the short update:

```java
import java.util.concurrent.atomic.AtomicLong;

public class RequestMetrics {
    private final AtomicLong completed = new AtomicLong();

    String request(String key) throws InterruptedException {
        String response = simulateRemote(key); // Wait outside the critical section.
        completed.incrementAndGet();
        return response;
    }

    private static String simulateRemote(String key)
            throws InterruptedException {
        Thread.sleep(100);
        return "response-" + key;
    }

    long completedCount() {
        return completed.get();
    }
}
```

`AtomicLong` is appropriate here because the requirement is simply an atomic increment. If an invariant involves **multiple fields that must change together**, a lock or another synchronization mechanism is required for the entire invariant; do not replace it with a single atomic field and assume the system is thread-safe.

## 6. Example running virtual threads through a synchronized block

The following program uses **standard APIs from Java 21** and is designed to run on both JDK 21 and JDK 24+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorWithVirtualThreads {
    private static final Object LOCK = new Object();
    private static long counter;

    private static void increment() {
        synchronized (LOCK) {
            counter++;
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> tasks = new ArrayList<>();
            for (int i = 0; i < 10_000; i++) {
                tasks.add(executor.submit(
                    MonitorWithVirtualThreads::increment
                ));
            }
            for (Future<?> task : tasks) {
                task.get(); // Ensure all tasks have completed.
            }
        }

        if (counter != 10_000) {
            throw new AssertionError("Expected 10000, got " + counter);
        }
        System.out.println("counter=" + counter);
    }
}
```

Expected output:

```text
counter=10000
```

This example helps verify **monitor correctness** and executor lifecycle. It **does not directly prove the presence or absence of pinning**, because the critical section only performs a very fast increment. To evaluate the impact of JEP 491, you must design a workload with long waits, appropriate contention, or I/O, and collect metrics rather than just looking at the runtime of a small loop.

### 6.1. Experiment demonstrating waiting inside a monitor

```java
import java.util.concurrent.CountDownLatch;

public class BlockingInsideMonitor {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch inside = new CountDownLatch(1);

        Thread sleeper = Thread.ofVirtual().start(() -> {
            synchronized (LOCK) {
                inside.countDown();
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        inside.await();

        Thread independent = Thread.ofVirtual().start(
            () -> System.out.println("Independent task completed")
        );

        independent.join();
        sleeper.join();
    }
}
```

Practice exercise:

1. Run the program on JDK 21 or 23 and on JDK 24+.
2. In an isolated test environment, you can add `-Djdk.virtualThreadScheduler.parallelism=1` to reduce the target number of carriers, making differences in serving the independent task easier to observe.
3. Use JFR to measure whether pinning occurs; do not rely solely on a single `println` line or a single timing measurement.

**Technical note:** the `jdk.virtualThreadScheduler.parallelism` flag is a scheduler parameter intended for testing, **not** a deadlock workaround or a default production optimization. Any single run is still affected by the JVM, OS, JIT, and execution schedule; base conclusions on multiple runs and JFR data.

## 7. `Object.wait` and `notifyAll` still follow loop conditions

JEP 491 also handles cases where virtual threads need to use monitor-based wait/signal mechanisms. Safe code still uses a `while` loop, not an `if`, because **spurious wakeups** can occur and multiple threads may compete for the condition after waking up.

```java
public final class Gate {
    private boolean open;

    public synchronized void awaitOpen() throws InterruptedException {
        while (!open) {
            wait(); // Releases monitor, waits, and must reacquire monitor before returning.
        }
    }

    public synchronized void open() {
        open = true;
        notifyAll();
    }
}
```

On JDK 24+, a virtual thread can wait in `Object.wait()` without pinning its carrier **solely due to this monitor mechanism**. However:

- `wait()` still releases the monitor of the waited-upon object; `notifyAll()` does not change monitor ownership.
- Calling `wait()` outside a corresponding synchronized block throws `IllegalMonitorStateException`.
- Do not assume `notifyAll()` guarantees every thread will immediately resume; they must compete to reacquire the monitor.
- Cancellation/interruption can still throw `InterruptedException`, which must be handled according to the API contract.
- For complex condition `await` requirements, timeouts, or multiple signal types, `ReentrantLock` and `Condition` remain useful options **for their synchronization features**, not because monitor pinning must be avoided on JDK 24+.

## 8. Is `ReentrantLock` still needed?

**Yes**, but the choice should be based on lock characteristics:

| Need | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Short lock protecting shared invariants | Usually sufficient and readable | Usable, but adds manual management |
| Non-blocking `tryLock()` | No direct API equivalent | Yes |
| Lock with timeout | No simple acquire-timeout syntax | `tryLock(timeout, unit)` |
| Interruptible lock acquisition | No direct interruptible monitorenter API | `lockInterruptibly()` |
| Multiple `Condition`s on the same lock | `wait/notify` is less expressive | Supports `newCondition()` |
| Sole purpose is avoiding monitor pinning **on JDK 24+** | **No need to replace** for this reason alone | Provides no special advantage for that |

Example when a timeout requirement is genuine:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public class TimedAccess {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public boolean incrementWithTimeout() throws InterruptedException {
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }
        try {
            value++;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`finally` ensures the lock is released if the inner code throws an exception. With `synchronized`, the compiler/JVM ensures the monitor is released when exiting the block due to an exception; there is no need to write `unlock()` manually.

**Caution:** mechanically replacing `synchronized` → `ReentrantLock` can break the original `wait/notify` design, introduce incorrect lock ordering, forget `unlock()`, or break compatibility. On JDK 24+, check actual performance and API requirements before refactoring.

## 9. Which pinning can still happen on JDK 24 and newer?

JEP 491 addresses **pinning related to ordinary Java monitors**. Remaining pinning can be caused by:

1. **Native methods/JNI and foreign functions**: a virtual thread executes through native/FFM code and cannot yet unmount safely on certain execution paths.
2. **Callbacks from native/foreign code back into Java** that then enter a blocking operation while native frames remain on the stack, preventing carrier release.
3. **Certain JVM operations related to class loading/initialization**, such as waiting for another thread to finish initializing a class.
4. **Certain I/O or OS operations that do not support unmounting at the wait point**, depending on implementation, platform, and runtime version.

These items are **possibilities to watch for**, not a guarantee that every JNI call, every class loading event, or every file operation will definitely emit a JFR pinning event. Even when an OS thread blocks, not every symptom of slowness shares the same pinning cause. You must inspect stack traces, JFR events, the type of operation, and specific load conditions.

Especially when an application uses JDBC libraries, TLS providers, native drivers, JNI agents, or FFM, identify **which parts actually go through native code** and test on the exact deployment JDK/runtime. Inspecting application code alone is not enough to conclude that underlying libraries always support unmounting.

## 10. Observing with Java Flight Recorder (JFR) and thread dumps

### 10.1. `jdk.VirtualThreadPinned`: the right diagnostic tool for JDK 24+

**JFR** provides the `jdk.VirtualThreadPinned` event to record when a virtual thread is pinned while waiting. On JDK 24, this event is enabled by default with a **20 ms threshold**; therefore, the absence of events **does not prove pinning is completely absent**. There may have been no pinning in the sample workload, or occurrences may have been shorter than the threshold.

Other related events:

| Event | Meaning | Usage guidance |
| --- | --- | --- |
| `jdk.VirtualThreadPinned` | Waiting while holding a carrier longer than the threshold | Find location, cause, frequency, and duration of pinning |
| `jdk.VirtualThreadSubmitFailed` | Scheduler failed to submit/unpark a virtual thread | Monitor signs of resource or scheduler issues |
| `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Virtual thread start/end (usually disabled by default) | Enable only when lifecycle analysis is needed, avoiding large event volume |

Enable recording at application startup:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,dumponexit=true -jar app.jar
```

Or capture from a running application using `jcmd`:

```bash
jcmd <PID> JFR.start name=pin-check settings=profile duration=60s filename=pinning.jfr
```

After the recording completes:

```bash
jfr print --events jdk.VirtualThreadPinned pinning.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed pinning.jfr
```

`<PID>` is a placeholder; replace it with the actual application process ID. Specific event details (stack trace, operation, reason, carrier, threshold) may vary by release and JFR configuration. If short pinning events need to be captured, adjust the **JFR event threshold** in JDK Mission Control/appropriate JFR configuration and consider data collection overhead.

### 10.2. Do not rely on obsolete diagnostic flags

JDK 21–23 guides often suggested:

```bash
# OLD WAY: only meaningful for older JDKs, do not use to diagnose JDK 24+.
java -Djdk.tracePinnedThreads=full -jar app.jar
```

Starting in **JDK 24**, `jdk.tracePinnedThreads` no longer provides the old diagnostic mechanism and **should not be used to check for pinning**. Because it is a Java system property, passing it may not cause a JVM error, but **having no stack traces does not mean pinning is gone**. The corresponding approach for JDK 24+ is JFR with `jdk.VirtualThreadPinned`.

### 10.3. Thread dumps for virtual threads

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Use thread dumps to inspect waiting virtual threads, blocking points, and call paths; combine with JFR to identify **long pinning**, **contention**, or **deadlocks**. The JSON format is convenient for automated tooling. This thread dump differs from some traditional thread dumps: do not assume it always contains all object/monitor addresses or JNI statistics.

When investigating scalability issues, collect **throughput**, **p95/p99 latency**, **pinning event frequency and duration**, **CPU**, **GC**, and connection/lock states together. A brief and rare `jdk.VirtualThreadPinned` event is not sufficient to conclude it is the cause of a system bottleneck.

## 11. Resource limits and preventing bottlenecks outside monitors

Virtual threads are cheaper than platform threads, but **they do not make external resources infinite**. For example, if a database only allows 20 connections, creating 10,000 virtual threads does not raise that limit. Use connection pools properly, rate limiting, or `Semaphore` when needed.

```java
import java.util.concurrent.Semaphore;

public final class ExternalServiceLimiter {
    private final Semaphore permits = new Semaphore(20);

    public String fetch(String key) throws InterruptedException {
        permits.acquire();
        try {
            // Replace with an actual call with timeout during system integration.
            Thread.sleep(50);
            return "data-" + key;
        } finally {
            permits.release();
        }
    }
}
```

Each virtual thread can wait on the semaphore without needing a 20-worker thread pool just to limit access. In production, add timeouts, cancellation, metrics, and error handling per service contract. If a connection pool already enforces an equivalent limit, do not automatically add a redundant semaphore.

**Do not pool virtual threads just to conserve virtual threads**; `Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread per task, while resource limits should use purpose-built tools.

## 12. JDK evaluation and upgrade workflow

### Step 1 — Verify the application's actual JDK

```bash
java --version
javac --version
```

Verify compiler, runtime, container image, vendor, and framework. For virtual threads, **JDK 21–23** and **JDK 24+** have different `synchronized` pinning behavior. Do not take old articles written for JDK 21 and apply all their conclusions to JDK 24/25/26/27.

### Step 2 — Define a meaningful workload

Choose a real request path with heavy blocking I/O or monitor contention; measure a baseline on the target JDK. Avoid synthetic benchmarks like 100 `System.out.println` tasks, because console I/O and logger serialization can introduce significant noise.

### Step 3 — Collect JFR and waiting characteristics

Distinguish between:

- Virtual thread waiting on a lock, with the carrier already released.
- Virtual thread waiting inside a native/VM frame so the carrier is held.
- Virtual thread doing CPU-bound work with no reason to unmount.
- System limited by database/network/connection pool.

Do not blame every high p99 latency on pinning. Identify the bottleneck with data to avoid misdirected refactoring.

### Step 4 — Verify concurrency correctness

JEP 491 fixing pinning **does not prove** the system is free of lost updates, races, deadlocks, or thread leaks. Run concurrency tests with boundary data, verify invariants and task lifecycles, and ensure interruption/cancellation is handled.

### Step 5 — Compare results and decide

If the application has upgrade resources, test JDK 24+ or an organization-supported JDK along with appropriate frameworks/drivers to benefit from JEP 491 improvements. Other JDK 24 improvements (Stream Gatherers, Class-File API, AOT, post-quantum cryptography) may have independent value; **JEP 491 is a runtime change and requires no source code edits simply to enable it**.

Evaluate release policy: **JDK 24 is not an LTS release**; production environments should typically choose a JDK release maintained by a vendor with appropriate security patches. Do not copy assumptions about vendors or diagnostic flags from an older JDK.

## 13. Common misconceptions

| Claim | Issue | Correct understanding |
| --- | --- | --- |
| “From Java 24, no blocking operation pins the carrier.” | Native/FFM and certain VM situations still exist | JEP 491 resolves most **monitor-related pinning** |
| “Not pinning means `synchronized` runs in parallel on the same lock.” | Confuses carrier with monitor ownership | Mutual exclusion is still guaranteed; other threads continue waiting for the lock |
| “Must convert all `synchronized` to `ReentrantLock`.” | Repeats pre-JDK 24 advice | Choose `ReentrantLock` for `tryLock`, timeouts, `Condition`, or specific requirements |
| “`Thread.sleep` inside a lock is always harmless starting in Java 24.” | Still holds the lock and blocks tasks needing that lock | Consider shrinking the critical section if invariants allow |
| “No JFR events means no pinning.” | Events have thresholds and a representative workload may be missing | Increase coverage, check thresholds, and inspect system metrics |
| “Virtual threads are a tool to speed up CPU-bound algorithms.” | Confuses I/O task throughput with computation speed | Apply concurrency based on the bottleneck; do not expect free CPU |
| “`-Djdk.tracePinnedThreads` is still the way to measure on JDK 24+.” | Old mechanism is obsolete | Use JFR `jdk.VirtualThreadPinned` |
| “JEP 491 fixes deadlocks.” | Monitor semantics are unchanged | Still need consistent lock ordering, bounded hold times, and deadlock testing |

## 14. Self-practice exercises

**Exercise 1 — Explain pre/post-JDK 24 advice.** A library uses `synchronized` around socket I/O. Describe the difference in carrier pinning on JDK 21 versus JDK 24. Why can holding a lock around I/O still be a bottleneck?

**Exercise 2 — Pinning experiment.** Run `BlockingInsideMonitor` on two JDKs (if available) with similar tests, then collect JFR. Separate conclusions about **whether carrier pinning occurs** and **whether multiple threads wait on the same monitor**.

**Exercise 3 — Observation and thresholds.** Record JFR on a high-request workload and filter `jdk.VirtualThreadPinned`. State two valid reasons why JFR has no events even though the application still has blocking operations.

**Exercise 4 — Resource control.** A service uses 5,000 virtual threads to call a backend limited to 30 connections. Write a solution using a connection pool or `Semaphore`; explain why a small thread pool is not the preferred way just to limit virtual threads.

**Exercise 5 — Monitor correctness.** Run `MonitorWithVirtualThreads` with 10,000 increments. Change `increment()` to be unsynchronized and identify why the result can be wrong; then replace it with `AtomicLong` and explain the difference regarding multi-field invariants.

**Exercise 6 — `Object.wait` behavior.** Write two virtual threads: one calling `awaitOpen()`, one calling `open()` after an event. Explain why `while (!open)` must be used and the effect of `notifyAll()` on the monitor.

**Exercise 7 — Reading legacy code.** A guide suggests replacing all `synchronized` with `ReentrantLock` and running `-Djdk.tracePinnedThreads=full`. Explain why this approach is outdated for JDK 24+, then propose an observation workflow on current JDKs.

## 15. References and version verification

- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): goals, scope, and changes in JDK 24.
- [Oracle JDK 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 491 is a runtime improvement without preview.
- [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): carriers, remaining pinning, guidance on `Semaphore`, `ExecutorService`, JFR, and `jcmd`.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads became a standard feature in JDK 21.
- [Inside Java — Performance Improvements in JDK 24, 19/03/2025](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): explains the impact of JEP 491 and dropping the recommendation to replace all monitors with locks.
- [Inside Java — New Loom Builds Improve Monitors, 22/06/2024](https://inside.java/2024/06/22/quality-heads-up/): handling monitorenter, blocking inside monitors, `Object.wait`, and how `jdk.tracePinnedThreads` no longer prints stack traces under the new design.
- [Oracle JDK 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) and [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): newer operational and JFR documentation.
- [Dev.java — Virtual Threads](https://dev.java/learn/new-features/virtual-threads/): explains the progression from JDK 21–23 to JDK 24+ improvements.

**Takeaway:** starting in JDK 24, `synchronized` and ordinary monitor operations **no longer force a virtual thread to hold its carrier when blocking**. This is an improvement in how the JVM schedules threads, **not a change to mutual exclusion rules**. Keep synchronization correct, avoid unnecessary critical sections, monitor remaining pinning with JFR, and optimize only after identifying real bottlenecks on the deployed JDK.
