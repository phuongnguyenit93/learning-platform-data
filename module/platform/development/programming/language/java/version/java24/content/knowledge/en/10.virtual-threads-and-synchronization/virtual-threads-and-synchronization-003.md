# Behavior of `synchronized` and Monitors When a Virtual Thread Blocks in JDK 24

> **Scope — Virtual threads and `synchronized`.** In **JDK 24**, **JEP 491 — Synchronize Virtual Threads without Pinning** changes how the JVM coordinates *virtual threads* with **Java object monitors**. A virtual thread can release its *carrier thread* in blocking cases associated with `synchronized` or `Object.wait()` that previously caused pinning. This is a **generally available JVM improvement**, not preview and not requiring `--enable-preview`. Java synchronization rules remain intact; JDK 24 is no longer within its common update cycle as of **29/11/2026**, so long-lived applications should run on a maintained JDK line, such as **JDK 25 LTS** or another suitable newer release.

## 1. The problem that JEP 491 solves

**Virtual threads** became a standard Java feature in **JDK 21 (JEP 444)**. They allow each I/O-blocking task to be represented by a lightweight `Thread`, rather than having to hold an OS thread for the entire wait duration.

When a virtual thread is executing Java code, the JVM **mounts** it onto a **carrier thread** (platform thread) to run. If it encounters a blocking operation supported by the JVM, the virtual thread can **unmount**, freeing the carrier for other tasks. When eligible to continue running, the virtual thread may be mounted on **a different carrier**.

**Pinning** occurs when a virtual thread is blocking yet **cannot unmount**. The carrier and associated OS thread remain occupied until the blocking condition ends. If many virtual threads are pinned for long durations and frequently, the system may run short of carriers to serve remaining tasks.

**Before JDK 24**, a common pinning scenario was calling a blocking operation **inside a `synchronized` block/method**; waiting to enter an occupied monitor could also hold the carrier. **Starting in JDK 24**, JEP 491 eliminates pinning caused by **Java monitors** in ordinary cases.

| Situation | JDK 21–23 | JDK 24+ with JEP 491 |
| --- | --- | --- |
| Virtual thread sleeps/waits on unmount-capable I/O while holding `synchronized` | May **pin carrier** due to holding the monitor | Can **unmount while still holding the monitor** |
| Virtual thread blocks while **contending to enter a monitor** | May cause carrier to block | Can **unmount** while waiting for the monitor |
| `Object.wait()` / waiting to reacquire monitor after `notify` | Had carrier and scalability limitations | Can **unmount** while waiting; still follows the `wait`/`notify` protocol |
| Blocking with a **native/JNI or FFM frame** | Could still pin | **Can still pin**; JEP 491 does not address this cause |
| Lock contention, deadlocks, locks held too long | Still a risk | **Still a risk**; JEP 491 does not change mutual exclusion |

Key point: **“being able to unmount” does not mean “the monitor has been released”**. A virtual thread can stop running on a carrier yet **still own the monitor** while waiting on I/O or sleeping inside `synchronized`.

## 2. Three concepts to keep separate

### Carrier thread

A carrier is the **platform thread** executing a virtual thread's Java code while the virtual thread is mounted. A virtual thread is not fixed to a single carrier for its entire lifetime.

### Object monitor

Every ordinary Java object has an **intrinsic monitor** used for `synchronized`. Only one thread at a time may own a monitor, with **reentrancy** rules: the same thread already holding a monitor can re-enter that monitor.

Java provides two basic syntactic forms:

```java
// Locks the monitor of LOCK.
synchronized (LOCK) {
    updateSharedState();
}

// Locks the monitor of this.
synchronized void updateSharedState() {
    // Only one thread at a time can enter this instance's monitor.
}
```

`static synchronized` methods use the monitor of the corresponding `Class` object. `synchronized` also guarantees **happens-before** between unlocking and the subsequent locking of the same monitor; JEP 491 **does not change the Java Memory Model**.

### Pinning

Pinning is the binding between a **virtual thread and its carrier** while the virtual thread is blocked. It is completely distinct from monitor ownership:

- **Holding a monitor:** other threads must wait before entering the *same monitor*; this is a locking rule.
- **Carrier pinning:** the OS thread cannot take another virtual thread during the wait; this is a scheduling scalability issue.
- **JEP 491:** reduces **monitor-related carrier pinning**, not eliminating the rule of **holding a monitor**.

An application can **have no carrier pinning and still suffer low throughput** because hundreds of virtual threads queue behind the same monitor.

## 3. Execution flow when a virtual thread blocks inside `synchronized`

Suppose a virtual thread enters the block:

```java
synchronized (lock) {
    Thread.sleep(200);
}
```

On **JDK 24 with JEP 491**, the normal scenario proceeds as follows:

1. Virtual thread **V1** is mounted on carrier **C1**.
2. V1 enters monitor `lock` and owns it.
3. V1 calls `Thread.sleep(200)`. Because this is a wait operation the JVM can suspend, V1 can **unmount** from C1 **even while holding the monitor**.
4. C1 is free to run another virtual thread. However, virtual thread **V2** wanting to enter the **same monitor `lock`** still has to wait.
5. When the sleep time expires, V1 is resumed by the scheduler on a carrier (possibly different from C1), exits the `synchronized` region, and releases the monitor; V2 can then enter the monitor per JVM scheduling.

```mermaid
sequenceDiagram
    participant V1 as Virtual thread V1
    participant M as Monitor lock
    participant C as Carrier C1
    participant V2 as Virtual thread V2
    V1->>C: Mount, run Java
    V1->>M: synchronized(lock) - acquire monitor
    V1-->>C: sleep - unmount
    Note over C: Carrier free for another virtual thread
    V2->>M: Wants to enter the same monitor
    M-->>V2: Waits, does not yet own monitor
    Note over V1,M: V1 still owns monitor while sleeping
    V1->>C: Resumed by scheduler (any carrier)
    V1->>M: Exit synchronized, release monitor
    M-->>V2: May enter when granted monitor by JVM
```

This is a **conceptual model**, not a guarantee about specific carrier IDs or exact ordering among multiple waiters. Do not infer that `Thread.sleep` always causes a virtual thread to unmount in **every** call stack, because a **native frame** or special JVM state can still cause pinning.

## 4. Contending to enter a monitor: a virtual thread does not hold an OS thread just to wait

Second scenario: V1 already holds lock `lock`, and V2 reaches `synchronized (lock)` but cannot enter yet.

```java
synchronized (lock) {
    // Only the thread owning the monitor may proceed.
}
```

Starting in JDK 24, the JVM supports a virtual thread **waiting on a monitor in an unmount-capable state**, without occupying a carrier for the entire duration of ordinary Java monitor contention. When the monitor becomes available and V2 is permitted to proceed, the scheduler can mount V2 to run.

What **does not change**:

- V2 is **not** allowed to execute inside the critical section before acquiring the lock.
- The monitor remains mutually exclusive.
- There is no promise of **fairness** or FIFO ordering for waiting virtual threads.
- `synchronized` can still become a bottleneck when the critical section is large or very many threads contend.
- A program acquiring locks in an inconsistent order can still **deadlock**.

Distinguish **carrier not pinned** from **task not having to wait**: work still has to wait for the monitor; OS threads are simply utilized more efficiently.

## 5. `Object.wait()`: releasing monitor, sleeping, and reacquiring monitor

`Object.wait()` differs from `Thread.sleep()` inside `synchronized`.

| Behavior | `Thread.sleep(...)` inside `synchronized` | `lock.wait(...)` |
| --- | --- | --- |
| Call prerequisite | Can be called inside or outside `synchronized` | Current thread **must own `lock`'s monitor** |
| Owned monitor | **Retains** the monitor while sleeping | **Releases `lock`'s monitor** when beginning to wait |
| Can another thread enter `lock` while waiting? | No, while the monitor is still held by V1 | Yes, once V1 has released the monitor and another thread acquires it |
| When wait ends | Resumes after `sleep`; monitor is still held if inside the block | Must **reacquire `lock`'s monitor** before `wait` returns |
| JEP 491 mechanism | Can unmount instead of pinning | Can unmount during wait/reacquire |
| Risks to watch | Holding monitor too long, delaying other threads | Spurious wakeups, missed signals if condition is written wrongly, interruption |

**`wait`/`notify` rules did not change** because of JEP 491:

- Only call `lock.wait()`, `lock.notify()`, `lock.notifyAll()` when the thread owns **`lock`'s monitor**; otherwise `IllegalMonitorStateException` is thrown.
- `wait()` releases **the monitor of the waited-upon object**; other monitors the thread holds are not automatically released.
- After `notify` or `notifyAll`, a woken thread **does not immediately continue** until it reacquires the monitor.
- Always use a **`while` loop checking the condition**, because of *spurious wakeups* and because the condition may change before the lock is reacquired.
- `InterruptedException` must be handled deliberately; when catching and not propagating, usually restore the interrupt flag so callers see the cancellation signal.

### `wait`/`notifyAll` example with two virtual threads

Create `MonitorWaitDemo.java`:

```java
public class MonitorWaitDemo {
    private static final Object LOCK = new Object();
    private static boolean ready;

    public static void main(String[] args) throws InterruptedException {
        Thread waiter = Thread.ofVirtual().name("waiter").start(() -> {
            try {
                synchronized (LOCK) {
                    while (!ready) {
                        LOCK.wait();
                    }
                    System.out.println("Waiter: ready = " + ready);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println("Waiter interrupted");
            }
        });

        Thread notifier = Thread.ofVirtual().name("notifier").start(() -> {
            try {
                Thread.sleep(100);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return;
            }
            synchronized (LOCK) {
                ready = true;
                LOCK.notifyAll();
            }
        });

        waiter.join();
        notifier.join();
    }
}
```

Compile/run on JDK 24:

```sh
javac --release 24 MonitorWaitDemo.java
java MonitorWaitDemo
```

Expected output:

```text
Waiter: ready = true
```

When `waiter` calls `LOCK.wait()`, it **releases the monitor** so `notifier` can update `ready`; waiting by `waiter` does not force holding a carrier simply because this is Java's `Object.wait()`. Exact scheduling order is not guaranteed, but the **`while` loop and modifying `ready` under the same monitor** allow the protocol to avoid missed notifications in the example.

## 6. Example of holding a monitor too long: no pinning yet still serialized

Create `SynchronizedContentionDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SynchronizedContentionDemo {
    private static final Object LOCK = new Object();
    private static int completed;

    public static void main(String[] args) throws Exception {
        List<Future<Integer>> futures = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 10; i++) {
                futures.add(executor.submit(() -> {
                    synchronized (LOCK) {
                        Thread.sleep(50); // Example intentionally holding monitor while waiting.
                        return ++completed;
                    }
                }));
            }
            for (Future<Integer> future : futures) {
                future.get(); // Wait and receive task exception, if any.
            }
        }

        System.out.println("completed = " + completed);
    }
}
```

Run:

```sh
javac --release 24 SynchronizedContentionDemo.java
java SynchronizedContentionDemo
```

Output:

```text
completed = 10
```

Even with **10 virtual threads**, only **one thread** at a time is inside monitor `LOCK`, and each task holds the monitor for about 50 ms. Thus overall time tends to be **serialized** near the sum of wait times plus scheduling overhead. JEP 491 ensures **carriers do not get stuck merely because of this Java monitor region**, yet **does not make the same monitor allow multiple threads to access it concurrently**.

### How to improve if the wait does not need the lock

If the waiting part does not share state requiring protection, shorten the critical section:

```java
int sequence;
synchronized (LOCK) {
    sequence = ++completed;
}

// Simulated waiting/I/O operation executed outside the monitor.
Thread.sleep(50);
return sequence;
```

The snippet illustrates **reducing lock hold time**; place it in the `Callable<Integer>` body instead of the `synchronized` block in the example. It allows tasks to perform `sleep` more concurrently while incrementing `completed` remains protected. In real applications, only move operations outside a lock when doing so **does not break invariants, atomicity, or business ordering**.

## 7. When should `synchronized` still be used and when to choose `ReentrantLock`?

**JDK 24 does not require converting every `synchronized` to `ReentrantLock`.** Old advice saying “virtual threads pin inside synchronized so replace them all” is **obsolete with JEP 491**.

Use `synchronized` when:

- Protecting small state, short critical sections, simple protocols.
- No need for timed lock waiting or interruptible lock acquisition.
- Clarity and invariant checking matter more than advanced lock management features.

Choose `ReentrantLock` or other concurrency primitives when **their specific capabilities are genuinely needed**, such as:

- `tryLock()`, `tryLock(timeout, unit)`, `lockInterruptibly()`.
- One or more `Condition`s with separate wait queues.
- Cases requiring explicit lock policy control/observation or redesigned granularity.

Valid `ReentrantLock` example:

```java
import java.util.concurrent.locks.ReentrantLock;

class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int count;

    int reserve() {
        lock.lock();
        try {
            return ++count;
        } finally {
            lock.unlock(); // Always release lock, even when an exception occurs.
        }
    }
}
```

`ReentrantLock` **does not automatically make a program faster**, nor should it be used to mask holding a lock across long I/O calls. Choose the lock type based on the **synchronization contract** and actual contention metrics.

## 8. Which pinning remains after JEP 491?

JEP 491 focuses on **Java object monitors**. A virtual thread can still be pinned if the call stack contains a **native method**, **JNI**, or a **Foreign Function & Memory API (FFM)** call when a blocking operation occurs that cannot unmount. Some internal JVM states, notably **class initialization**, may also affect unmounting; exact behavior depends on the JDK, VM implementation, and patch version.

| Blocking type | Assessment on JDK 24+ |
| --- | --- |
| `Thread.sleep`/unmount-capable I/O inside **Java `synchronized`** | **Not pinned solely due to monitor** |
| Contending to acquire a **Java monitor** | Can unmount while waiting |
| `Object.wait` on a Java monitor | Can unmount; monitor and wait/notify rules still apply |
| Active native/JNI/FFM frame followed by blocking | **Can pin**; must measure |
| Some class loading / class initialization paths | **May hold carrier** depending on execution path/JDK |
| Blocking I/O without unmount support on a specific platform | May still occupy platform thread; measure on actual OS/JDK |
| CPU-bound loop | Not blocking-related pinning; virtual threads do not accelerate CPU processing |

**Do not conclude from a stack trace containing `synchronized` that JEP 491 is not working.** Check **blocking cause, native frames, class initialization, and JFR events**. Nor should you conclude a program “has no pinning left” merely because `jdk.VirtualThreadPinned` is absent in a light run; the event has a duration threshold and requires an appropriate workload.

For systems using native libraries, JNI, FFM, or specialized I/O, evaluate against the **target JDK release, vendor, and platform** before deployment.

## 9. Observing pinning and monitor contention with JFR

**Java Flight Recorder (JFR)** is the right tool for observing virtual threads and remaining pinning occurrences.

Useful events:

| JFR event | Meaning |
| --- | --- |
| `jdk.VirtualThreadPinned` | Virtual thread blocked **while pinned**; enabled by default with a threshold around **20 ms** |
| `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Virtual thread lifecycle statistics; usually **disabled by default** to reduce overhead |
| `jdk.VirtualThreadSubmitFailed` | Failure when scheduler could not submit/schedule a virtual thread task |
| `jdk.JavaMonitorEnter` | Time a thread had to wait to enter a contended monitor |
| `jdk.JavaMonitorWait` | Monitor wait activity via `Object.wait` |

`jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait` help locate **monitor bottlenecks** even when **no pinning occurs**. Event recording capability, thresholds, and specific fields depend on the **JDK's JFR profile**.

### Capturing a recording in a test run

```sh
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true SynchronizedContentionDemo
```

Inspect the events:

```sh
jfr summary virtual-threads.jfr

jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait virtual-threads.jfr
```

For a running application, start recording with `jcmd`:

```sh
jcmd <PID> JFR.start name=virtual-monitor duration=60s filename=virtual-monitor.jfr settings=profile
```

Replace `<PID>` with the **actual PID** of the JVM; recording duration and JFR configuration can be adjusted. Certain events may not appear due to thresholds or current configuration; this is **not** a guarantee of zero blocking/pinning.

When the JDK provides detailed fields, `jdk.VirtualThreadPinned` may specify **blocking operation**, **pinned reason**, stack trace, and **carrier thread**. Prefer actual JVM JFR data over hardcoding a single field schema across all vendors/releases.

### Obsolete flag

**Do not use `-Djdk.tracePinnedThreads=full` or `short` as a diagnostic method on JDK 24+.** This was an option for the JDK 21–23 generation; JEP 491 removed this diagnostic mechanism when improving monitors. Use **JFR** and current thread dump tools instead. The old flag no longer printing logs **does not prove the application has no pinning**.

## 10. Thread dumps and distinguishing WAITING/BLOCKED/pinning

JDK 24 provides thread dumps including virtual threads via `jcmd`:

```sh
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

In the dump, look for virtual threads waiting on I/O, waiting on monitors, or waiting on conditions. Use JSON if feeding into analysis tools.

Distinguish carefully:

- **Java thread state `BLOCKED`** typically indicates a thread waiting to acquire an intrinsic monitor; **it does not mean the carrier is pinned**.
- **`WAITING`/`TIMED_WAITING`** describes waiting conditions; it likewise **does not by itself indicate** whether the carrier was released.
- JFR's **`jdk.VirtualThreadPinned`** reports pinning events exceeding the threshold, and is a more appropriate source for diagnosing held carriers.
- **JFR monitor contention** indicates time waiting for a monitor, an issue independent of pinning.

For a deadlock or high latency, combine dumps, JFR, business logs, and resource pool states. Virtual thread dumps may **lack full** object addresses/monitor details compared to traditional platform thread dumps; do not assume all legacy thread dump analyzers understand virtual threads.

## 11. Testing scalability after upgrading to JDK 24+

Evaluation under realistic load should separate at least **three categories of metrics**:

| Issue | Symptoms | How to measure |
| --- | --- | --- |
| **Carrier pinning** | Virtual threads block while holding carriers | `jdk.VirtualThreadPinned`, JFR reason/stack, throughput as concurrency increases |
| **Monitor contention** | Many tasks wait on the same lock, critical section too long | `jdk.JavaMonitorEnter`/`Wait`, thread dumps, profiling |
| **Downstream/resource bottleneck** | Exhausted connection pool, file descriptors, rate limits, DB/socket and rising p99 | System metrics, DB pool, queue length, timeouts, error rates, request latency |

A meaningful test suite:

1. **Baseline:** run the same code on the older JDK (if a compatible test environment remains), then on the newer JDK with the same workload.
2. **Blocking duration inside monitors:** have virtual threads sleep/wait on I/O inside `synchronized` and observe `jdk.VirtualThreadPinned`; note that monitor contention can still appear.
3. **Waiting to acquire monitors:** have multiple virtual threads enter the same lock to measure monitor wait times and verify no monitor-only pinning occurs.
4. **`Object.wait`/notify:** test `while` loops, timeouts, interrupts, notifying the right monitor, and lock reacquisition.
5. **Native/FFM:** if the application calls native libraries, create representative blocking test cases to verify remaining pinning.
6. **Production-like load test:** test OS, container CPU quotas, scheduler parallelism, DB connection counts, and downstream error/timeout rates.

**Do not use `jdk.virtualThreadScheduler.parallelism` as a “pinning fix flag”.** It is a runtime-dependent **diagnostic/tuning** option; lowering parallelism can make benchmarks more sensitive to held carriers while distorting real performance. Appropriate parameters must be decided from workload, JVM, and resource limits.

## 12. Technology choices and current feature status

Some concepts in the Java 24 ecosystem have easily confused statuses:

| Capability | Status in JDK 24 | Usage guidance |
| --- | --- | --- |
| Virtual threads (`Thread.ofVirtual`, executor per task) | **Standard feature since Java 21, JEP 444** | Use for I/O-waiting workloads |
| Synchronize Virtual Threads without Pinning | **JVM improvement in JDK 24, JEP 491** | No preview required; upgrade JDK to receive the improvement |
| `synchronized` and `Object.wait/notify` | **Long-standing standard Java mechanism** | Maintain proper locking, happens-before, and wait/notify protocols |
| Scoped Values / Structured Concurrency | Preview APIs in JDK 24 | Check their separate status on the target JDK; not required to use JEP 491 |
| Stream Gatherers / Class-File API | **Final in Java 24** | Separate standard APIs; do not control monitor pinning |
| AOT / post-quantum cryptography | Independent JVM/JDK/API capabilities | Requires checking flags, providers, and actual JDK; unrelated directly to monitors |

**Choosing a deployment release:** Java 24 is a non-LTS release from March 2025 and has already finished its normal update window in 2025. If the goal is long-term use of JEP 491, choose **JDK 25 LTS or another maintained release** with security updates and verify vendor support appropriately. Do not stay on JDK 24 simply because the `synchronized` improvement landed in that release.

JDKs with different **VM implementations** may have different detailed support roadmaps; for carrier/pinning-sensitive workloads, **do not use the name “JDK 24” as proof that all distributions share identical patches and operational behavior**.

## 13. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| “`synchronized` always pins virtual threads.” | Outdated for **JDK 24+ with JEP 491** in ordinary Java monitor cases |
| “When unmounting, the lock is also released.” | **False**: monitors in `synchronized` remain held across `sleep`/I/O; only `Object.wait` releases the waited monitor |
| “Without pinning, lock contention disappears.” | **False**: threads still wait when a monitor is owned |
| “Using `ReentrantLock` is always faster.” | Not guaranteed; must consider business logic and measure contention |
| “`Thread.State.BLOCKED` means the carrier is pinned.” | Two distinct concepts |
| “No JFR pinned events means no pinning.” | JFR depends on thresholds, configuration, and load |
| “All native operations also unmount starting in Java 24.” | **False**: JNI/FFM and certain VM states can still hold carriers |
| “Must enable `--enable-preview` to use JEP 491.” | **False**: this is an official JVM change from Java 24 |
| “The `jdk.tracePinnedThreads` flag is still the recommended method on Java 24.” | Old diagnostic flag was removed; use JFR |
| “Virtual threads make CPU processing faster.” | They mainly increase concurrency **when tasks wait**, not CPU computation speed |

## 14. Checklist for code review and operations

- [ ] Know that the environment runs **JDK 24+ with JEP 491 integrated**, while belonging to a **currently updated** line in production.
- [ ] Identified **which monitor** is held, which threads are waiting, and whether native/FFM frames may be on the stack.
- [ ] Do not automatically replace all `synchronized` with `ReentrantLock`; keep simple designs when correct.
- [ ] Reduced lock hold times where actual contention exists; avoided unnecessary I/O inside critical sections.
- [ ] `Object.wait` is inside `synchronized` on the right object, uses a `while` loop to check the condition, and handles interrupts.
- [ ] Have **JFR** `jdk.VirtualThreadPinned` and appropriate monitor events, instead of relying on the old `jdk.tracePinnedThreads` flag.
- [ ] Tested under realistic load, observing **throughput, p95/p99 latency, connection pools, timeouts**, CPU, and carrier saturation.
- [ ] For native libraries, FFM, or class initialization paths, verified remaining pinning cases.
- [ ] Do not use virtual threads as a fixed pool to limit resources; use **`Semaphore`**, connection pools, or rate limiters suited to demand.
- [ ] Tested specifically on the **JDK vendor/patch, OS, and container** where the system will deploy.

## Official references

- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — design and monitor changes in JDK 24.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads as a standard feature in Java 21 and the pinning concept.
- [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — carriers, unmounting, remaining pinning, JFR, thread dumps, and usage guidelines.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html) — confirms diagnostic and deployment guidance on the newer LTS line.
- [Oracle Java 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) — diagnostic info on `jdk.VirtualThreadPinned` and detailed fields.
- [Java SE 24 API — `Object.wait`/`notify`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Object.html) — monitor relationships, wait sets, notify/reacquire, interruption.
- [Java SE 24 API — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — `Thread.ofVirtual()`, `sleep`, `join` operations.
- [Java SE 24 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — lock modes, timeouts, and interruption.
- [Oracle JDK 24 — `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — generating JFR and thread dumps.
- [Oracle JDK 24 — `jfr`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — exporting/reading Flight Recorder events.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — cross-referencing JDK support and lifecycle when choosing a deployment release.
