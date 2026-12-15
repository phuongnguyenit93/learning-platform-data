# Object.wait, Monitor Contention, and Impact on Scalability

> **Chapter:** Virtual threads and synchronized · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson studies how `Object.wait` and Java monitors interact with virtual threads, the key change of **JEP 491 in JDK 24**, bottlenecks that remain after removing monitor pinning, and how to inspect them using Java Flight Recorder (JFR). This knowledge still applies on newer JDKs such as 25/26/27; verify the **running** JVM version before drawing conclusions about scalability.

## 1. Key takeaway before reading code

**JEP 491 — Synchronize Virtual Threads without Pinning** was officially integrated in **JDK 24**. When a virtual thread must wait to enter a `synchronized` block/method, is waiting in `Object.wait()`, or executes an unmount-capable blocking operation inside `synchronized`, the JVM **can normally unmount the virtual thread from its carrier thread**. A carrier is the platform thread used by the JVM to execute the virtual thread; after unmounting, the carrier can serve another virtual thread.

However, **JEP 491 does not remove mutual exclusion**: the same monitor still allows only one thread to hold the lock at a time. A slow `synchronized` region or heavily contended monitor still lowers throughput and raises latency, even when it no longer occupies a carrier.

| Phenomenon | Java 21–23 | **Java 24 onward** | Proper interpretation |
| --- | --- | --- | --- |
| Virtual thread waits to enter an occupied monitor | May block carrier due to **monitor pinning** | Normally **unmounts**, carrier is reused | **Monitor contention still exists**; only the waiting mechanism changed |
| Virtual thread performs a blocking operation inside `synchronized` | Often pinned due to holding monitor | Normally can unmount, even while **still holding the lock** | Carrier is yielded, yet threads needing the same monitor must keep waiting |
| Virtual thread calls `Object.wait()` properly | Had unmount restrictions; scheduler had carrier compensation in some cases | **Ordinary monitor waiting can unmount** | `wait` must still release the monitor and reacquire it before returning |
| Blocking inside native/foreign frames or certain VM paths | May pin | **May still pin** | Do not infer from the name `Object.wait`/`synchronized`; inspect the **cause** |
| CPU-bound loop or CPU-busy critical section | Holds carrier while running | Still holds carrier while running | This may be **CPU saturation**, not necessarily pinning |

Verification sources: [Oracle — Significant Changes JDK 24 (JEP 491)](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle — Virtual Threads JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Inside Java — Java 24 Stops Pinning Virtual Threads (Almost)](https://inside.java/newscast/80/), and [JEP 491](https://openjdk.org/jeps/491).

**No longer appropriate** when developing on JDK 24+ is the old advice “whenever there is `synchronized`, virtual threads always pin; replace all of them with `ReentrantLock`.” Measure **monitor wait time**, **lock hold time**, **remaining pinning**, and **downstream resource limits** before refactoring. JEP 491 is a **shipped JVM implementation change**, not a preview API and does not require `--enable-preview`.

## 2. Distinguishing carrier, monitor, contention, waiting, and pinning

A virtual thread is still a Java `Thread`. It is **mounted** onto a platform thread (carrier) by the JVM when it needs to execute code; when a wait is supported by the runtime, the JVM can **unmount** it to free the carrier. Do not confuse the number of virtual threads with the number of carriers or CPU cores.

| Concept | Meaning | Can still happen even though JEP 491 fixed pinning? |
| --- | --- | --- |
| **Carrier** | Platform thread executing a virtual thread while mounted | Yes |
| **Monitor** | Intrinsic lock mechanism of an object, used via `synchronized`; paired with a wait set | Yes |
| **Monitor contention** | A thread wants to enter a monitor while another thread holds it | **Yes**, because the lock remains exclusive |
| **`Object.wait`** | Thread holding a monitor **releases that exact object's monitor**, waits for notify/interrupt/timeout, and must reacquire the monitor before continuing | Yes |
| **Pinning** | Virtual thread is blocked yet **cannot unmount**, thus occupying the carrier | Can still occur due to native/VM frames and certain special cases |
| **CPU-bound work** | Thread is computing rather than waiting on I/O or synchronization | Yes; virtual threads do not make calculations faster |
| **Backpressure** | Limiting how much work/resources may be processed concurrently | Still needed, especially when virtual thread counts are very high |

### Thread state is not a pinning cause

A virtual thread can be in `BLOCKED` (waiting to acquire a monitor), `WAITING`, or `TIMED_WAITING` (waiting on an event) yet **not hold a carrier** on JDK 24+. Conversely, a seemingly ordinary wait can pin if the stack has a native/VM frame that cannot unmount.

`Thread.State` helps identify the type of wait; it **does not prove by itself** that a carrier is being held. To know whether pinning occurs, examine **JFR events and stack traces**, combined with measuring contention and throughput.

```mermaid
flowchart TD
    A["Virtual thread running on carrier"] --> B{"Next operation"}
    B -- "CPU execution" --> C["Continues using carrier for computation"]
    B -- "Wait on monitor or Object.wait" --> D{"JDK 24+ and no unmount blockers?"}
    D -- "Yes" --> E["Virtual thread unmounts; carrier serves other work"]
    D -- "No" --> F["May pin; check pinnedReason in JFR"]
    B -- "Wait on unmount-capable I/O" --> G["Virtual thread unmounts; releases carrier"]
    E --> H["Woken up/resumed; must acquire monitor if needed"]
    F --> I["Analyze native/VM frames, class initialization, and JDK vendor"]
```

## 3. Standard semantics of `Object.wait` have not changed

`Object.wait()`, `wait(long)`, `wait(long,int)`, `notify()`, and `notifyAll()` remain methods directly tied to the **monitor of the receiving object**. JEP 491 changes how the JVM manages virtual thread waiting; it **does not change Java's synchronization contract**.

### 3.1. Mandatory rules

1. **Must own the exact object's monitor.** `lock.wait()`, `lock.notify()`, and `lock.notifyAll()` must normally be inside `synchronized(lock)`; otherwise, `IllegalMonitorStateException` may be thrown.
2. **`wait` releases all lock acquisitions of `lock` itself**, placing the thread in `lock`'s wait set. It does **not** automatically release monitors of other objects the thread holds.
3. Another thread alters the condition and calls `notify()` or `notifyAll()` on the **same object**. `notify` chooses one arbitrary waiter; `notifyAll` wakes all eligible waiters.
4. A woken thread **does not immediately proceed past `wait`**: it must reacquire `lock`'s monitor. If the notifier still holds the monitor or multiple threads contend for the lock, the waiter continues waiting.
5. Wakeups can occur via **notification**, **timeout**, **interrupt**, or **spurious wakeup**. Therefore, **always check the condition in a `while` loop**, never a plain `if`.
6. `InterruptedException` is thrown after the lock has been reacquired per specification, with the interrupt status cleared upon throwing; calling code must decide whether to cancel work or restore the interrupt at the appropriate layer.

Sources: [Java SE 27 — `Object.wait` and `notifyAll`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html), [Java Language Specification `17.2 — Wait Sets and Notification`](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.2).

### 3.2. Correct sequence when a virtual thread waits for a signal

```text
Consumer (virtual thread)                 Producer (platform or virtual thread)
-------------------------------------     ---------------------------------------
synchronized(monitor) {                   ...
  while (!ready) {                        synchronized(monitor) {
    monitor.wait();  --- release monitor ->   ready = true;
    [normal carrier unmount]                  monitor.notifyAll();
  }                                       } --- release monitor
  // reacquire monitor before proceeding    |
}                                         Consumer competes to acquire monitor
                                          and rechecks ready
```

`monitor.notifyAll()` is **not** a mechanism that “stores an event for later use.” If no waiter is present yet, the notification may wake nobody; thus the `ready` state or work data must be stored in a variable/collection **protected by the same monitor**. When the producer updates `ready` and exits `synchronized`, the consumer reacquiring the monitor will observe the update according to the Java Memory Model's **happens-before** rules.

`wait(0)` means wait **indefinitely**, not wait 0 milliseconds. With `wait(timeout)`, the duration is only the wait limit; after being woken up or timing out, the thread still has to wait to **reacquire the monitor**, so total return time can exceed the timeout.

## 4. Practice: `Object.wait` on virtual threads after JDK 24

Self-contained example without preview, using only standard APIs (virtual threads standardized in Java 21, and JEP 491 changed JVM behavior in Java 24).

Create `VirtualWaitDemo.java`:

```java
public class VirtualWaitDemo {
    static final class Gate {
        private final Object monitor = new Object();
        private boolean open; // All accesses hold the monitor; separate volatile not needed.

        void awaitOpen() throws InterruptedException {
            synchronized (monitor) {
                while (!open) {
                    monitor.wait();  // Releases monitor; JDK 24+ can unmount carrier.
                }
            }
        }

        void open() {
            synchronized (monitor) {
                open = true;
                monitor.notifyAll();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Gate gate = new Gate();

        Thread consumer = Thread.ofVirtual().name("consumer").start(() -> {
            try {
                gate.awaitOpen();
                System.out.println("Consumer: condition satisfied");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Consumer cancelled");
            }
        });

        Thread producer = Thread.ofVirtual().name("producer").start(() -> {
            try {
                Thread.sleep(100); // Just adds slight delay for observation.
                gate.open();
                System.out.println("Producer: opened");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.join();
        consumer.join();
    }
}
```

Compile and run on JDK **24 or newer**:

```text
java -version
javac -version
javac --release 24 VirtualWaitDemo.java
java VirtualWaitDemo
```

The two messages may appear in either order depending on the scheduler. What matters is that `consumer` **never proceeds before `open == true`** and does not lose the signal even if `producer` runs before `consumer` enters `wait`.

**Do not assume** after seeing the example work that every `Object.wait` never pins: if there is a native/VM frame on the call path, the JVM may still restrict unmounting. Tests on a specific JVM should be cross-checked with JFR when evaluating pinning.

### 4.1. Wrong example: using `if` and relying on `notify` as the condition

```java
synchronized (monitor) {
    if (!ready) {
        monitor.wait();  // Wrong: spurious wakeup or another waiter changes the condition.
    }
    consume(); // Can run when ready is still false.
}
```

Fix it to:

```java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
    consume();
}
```

Similarly, `notify()` wakes **one arbitrary waiter**, not necessarily the desired thread. With multiple distinct conditions on the same monitor, `notifyAll()` + condition loop is usually safer, though it creates more wakeups and contention. If separate condition queues are needed, consider `Condition`.

### 4.2. Wrong example: calling `wait` without owning the monitor

```java
Object monitor = new Object();
monitor.wait(); // IllegalMonitorStateException, both virtual and platform threads.
```

Cannot be fixed by enabling `--enable-preview` or increasing carrier counts; this is a **synchronization protocol error**.

## 5. Common confusion: `wait` releases the monitor, `sleep` does not

Consider two snippets:

```java
// A. Releases monitor while waiting; another thread can enter and update state.
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
}
```

```java
// B. Holds monitor throughout the entire sleep duration.
synchronized (lock) {
    Thread.sleep(1_000);
}
```

In **A**, `wait` releases `lock`'s monitor. On JDK 24+, the virtual thread can normally also **unmount**, so another thread can acquire `lock`, modify `ready`, and call `notifyAll`.

In **B**, `Thread.sleep` only yields execution time; it **never releases the lock**. On JDK 24+, a sleeping virtual thread can **unmount from its carrier** yet still hold the monitor. Every other thread needing the same `lock` must wait nearly one second. Hence, eliminating pinning **does not mean** `synchronized` regions become parallel.

### 5.1. Nested monitors: `wait` only releases the target monitor

```java
Object outer = new Object();
Object inner = new Object();

synchronized (outer) {
    synchronized (inner) {
        inner.wait();   // Releases inner, BUT still holds outer.
    }
}
```

If the signaling thread needs `outer` to execute, the program can **stall due to lock structure**, even though the carrier is freed. Redesign lock scope or coordination protocol; do not increase virtual thread counts to fix this logic bug.

## 6. Monitor contention still limits throughput

JEP 491 eliminates most **monitor-related carrier pinning**, yet a shared monitor still turns a critical section into a sequential queue.

Suppose each request holds the **same monitor** for 100 ms. With N requests arriving nearly concurrently, only one enters at a time; processing time can approximate N × 100 ms if the monitor-held segment dominates. When each request has an **independent monitor**, `Thread.sleep`-style waits can overlap concurrently; actual results still depend on JVM configuration, CPU, memory, scheduler, and downstream systems.

Illustrative experiment (not a formal benchmark):

```java
public class MonitorContentionDemo {
    static long runCase(int count, boolean oneSharedMonitor)
            throws InterruptedException {
        Object shared = new Object();
        Thread[] tasks = new Thread[count];
        long start = System.nanoTime();

        for (int i = 0; i < count; i++) {
            Object monitor = oneSharedMonitor ? shared : new Object();
            tasks[i] = Thread.ofVirtual().start(() -> {
                synchronized (monitor) {
                    try {
                        Thread.sleep(100); // Holds monitor while sleeping.
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });
        }

        for (Thread task : tasks) {
            task.join();
        }
        return (System.nanoTime() - start) / 1_000_000;
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println("One monitor: " + runCase(30, true) + " ms");
        System.out.println("One monitor per task: " + runCase(30, false) + " ms");
    }
}
```

```text
javac --release 24 MonitorContentionDemo.java
java MonitorContentionDemo
```

The time for **one monitor** is typically noticeably larger, because 30 segments of 100 ms must largely serialize; exact numbers vary. **Do not** use the result as proof of pinning: the JVM can yield the carrier while each task sleeps, while the bottleneck is the monitor being **held exclusively**.

Improvements must address why the lock is needed:

- Keep critical sections **short**, protecting only state reads/writes that truly need atomicity; move slow I/O outside the lock **when correctness allows**.
- Partition monitors by business key when data groups are **genuinely independent** (e.g., per account or partition).
- Use concurrent structures like `ConcurrentHashMap`, `LongAdder`, `BlockingQueue` when matching the access pattern.
- If serialization per entity is required, **accept the concurrency limit for that entity** and use bounded queues/backpressure so waiting work does not pile up unboundedly.
- Inspect lock hold times and downstream dependencies before switching lock types.

Do not replace `synchronized` with `ReentrantLock` merely hoping the critical section becomes parallel; both allow only one thread to hold the same lock at a time.

## 7. Remaining pinning after JEP 491 and how to interpret JFR

**Normal-case `Object.wait` on JDK 24+ does not pin merely because it involves a monitor.** Yet JFR can still record `jdk.VirtualThreadPinned` with `blockingOperation="Object.wait"` or `"Contended monitor enter"` when unmounting is impossible due to **another cause on the stack or in the VM**.

Cases to analyze:

| Situation | Accurate understanding from JDK 24 onward |
| --- | --- |
| Plain `Object.wait`, no special frames | Usually unmounts; not pinning by default |
| Contended pure-Java `synchronized` | Usually unmounts; lock contention can still slow the application |
| Native method/JNI or foreign function calling back into Java then blocking | May fail to unmount due to **native frames** on the stack |
| Accessing a class currently being initialized by another thread or certain VM paths | **VM pinning** may occur; inspect `pinnedReason` |
| Long CPU loop without wait points | Carrier is busy working; does not necessarily emit `jdk.VirtualThreadPinned` |
| Many threads waiting on a connection pool or semaphore | May not pin yet still suffer resource exhaustion/long queues |

In Java 27, Oracle documentation illustrates JFR events with fields `duration`, `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread`, and `stackTrace`. Illustrative example:

```text
jdk.VirtualThreadPinned {
    duration = 150 ms
    blockingOperation = "Object.wait"
    pinnedReason = "Native or VM frame on stack"
    carrierThread = "ForkJoinPool-1-worker-4"
    stackTrace = [ ... ]
}
```

Read this example as **“virtual thread called Object.wait while a native/VM frame prevented unmounting”**; do not conclude “JEP 491 failed for all `Object.wait`.” Observations depend on JDK/vendor/build and actual execution path, especially when the application uses JNI libraries, FFM, native drivers, or code in class initialization sections.

Sources: [Oracle — Virtual Threads Java 27, JFR Pinning Examples](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

### 7.1. The right tool: JFR instead of the old pinning debug flag

Java 21–23 guides sometimes used `-Djdk.tracePinnedThreads=full`. **That flag was removed in JDK 24** and is not a pinning diagnostic tool for current JVMs. Use JFR:

```bash
# Start application with flight recording (artifact name varies by project).
java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true \
     -jar app.jar

# After the application exits, read recorded events:
jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait \
    monitor.jfr
```

On **Windows PowerShell**, you can put `java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true -jar app.jar` on a single line to avoid line-continuation differences. File names and paths must match application write permissions.

Key events:

- **`jdk.VirtualThreadPinned`**: virtual thread occupied a carrier while blocked; inspect **duration + blockingOperation + pinnedReason + stackTrace**. In the JDK's default JFR configuration, the event is typically recorded when lasting **from around 20 ms**; absence of events **does not prove** there is no pinning shorter than the threshold.
- **`jdk.JavaMonitorEnter`**: helps analyze time spent waiting **to enter a contended monitor**. This signals **lock contention**, not `jdk.VirtualThreadPinned`.
- **`jdk.JavaMonitorWait`**: tracks waiting on `Object.wait`; time waiting for notification/timeout **is not automatically carrier pinning**.
- **`jdk.VirtualThreadSubmitFailed`**: if present, investigate resource/scheduling issues; do not use its count as a standalone pinning metric.

If you need a thread dump while the application is running:

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

`<PID>` is the Java process ID; replace it with the real number in your shell. Dumps include virtual thread information and may contain lock details, though they are **not instantaneous consistent snapshots** and `Thread.dump_to_file` does not automatically detect every deadlock. Cross-reference multiple snapshots/JFR recordings when issues appear only under load.

Sources: [Oracle Virtual Threads Java 27 — Debugging and JFR](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Oracle JFR Troubleshooting Java 24](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html), [OpenJDK JFR Default Configuration](https://github.com/openjdk/jdk/blob/master/src/jdk.jfr/share/conf/jfr/default.jfc).

### 7.2. Diagnostic questions when throughput drops

```mermaid
flowchart TD
    A["Throughput drops or p99 latency rises"] --> B{"JFR records long VirtualThreadPinned?"}
    B -- "Yes" --> C["Read pinnedReason, stack trace, JDK vendor/build"]
    C --> D["Investigate native/VM frames and actual blocking point"]
    B -- "No or few" --> E{"JavaMonitorEnter/Wait spikes?"}
    E -- "Yes" --> F["Locate hot monitors, lock hold times, wakeups"]
    E -- "No" --> G["Check CPU, GC, connection pools, I/O, semaphores"]
    F --> H["Shrink critical sections / change synchronization design"]
    D --> I["Fix native path or upgrade dependency version if needed"]
    G --> J["Resource limits, timeouts, and backpressure"]
```

**Important:** pinning events, lock contention, and downstream saturation can coexist. Measure **throughput, p95/p99 latency, in-flight requests, monitor wait counts, connection pool wait times, CPU, and GC** before and after changes.

## 8. When to use `ReentrantLock`, `Condition`, and standard concurrency APIs?

`Object.wait` remains valid and can work well with virtual threads after JDK 24. However, new applications should choose abstractions that express the **exact coordination intent**, rather than hand-writing every wait/notify protocol.

| Need | Choice | Notes |
| --- | --- | --- |
| Protect small state updates, low contention | `synchronized` | Concise, auditable; from JDK 24 not an ordinary pinning cause |
| Wait on a simple monitor-bound condition | `Object.wait` + `while` + `notifyAll` | Must hold exact monitor; handle interrupts, timeouts, missed signals |
| Multiple condition queues; interruptible lock; timed lock acquisition | `ReentrantLock` + `Condition` | Use `await`/`signalAll` properly, keep `try/finally` to unlock |
| Bounded producer–consumer queue | `BlockingQueue`, e.g. `ArrayBlockingQueue` | Built-in backpressure, `put/take` handle higher-level waiting protocol |
| Wait for a single completion event | `CountDownLatch` or `CompletableFuture` | Reduces need for manual `wait/notify` logic |
| Limit concurrency calling a service | `Semaphore` + external timeouts/rate limits | Large virtual thread counts do **not** make DBs/APIs handle infinite load |
| Protect very frequently updated counters | `LongAdder`/atomic classes as needed | Reduces contention on a single global monitor |

### 8.1. Same condition-waiting problem with `Condition`

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class ConditionGate {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean ready;

    public void awaitOpen() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!ready) {
                opened.await(); // Releases ReentrantLock and waits; reacquires before returning.
            }
        } finally {
            lock.unlock();
        }
    }

    public void open() {
        lock.lock();
        try {
            ready = true;
            opened.signalAll();
        } finally {
            lock.unlock();
        }
    }
}
```

`Condition.await` also needs a loop because spurious wakeups can occur, and do not mix `notifyAll` on a monitor with `Condition.signalAll` on a different lock expecting them to wake the same wait queue. Choosing `Condition` is an **API and protocol design decision**, not mandatory just to avoid monitor pinning on JDK 24+.

### 8.2. A bounded queue is often a better replacement for manual wait/notify

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueueDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        Thread producer = Thread.ofVirtual().start(() -> {
            try {
                queue.put("event-1");  // Waits if queue is full.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = Thread.ofVirtual().start(() -> {
            try {
                System.out.println(queue.take()); // Waits if queue is empty.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.join();
        consumer.join();
    }
}
```

`BlockingQueue` already handles the synchronization protocol and data storage. Choose capacity based on actual pressure; production also needs shutdown, timeout, error, and cancellation policies. Do not replace a bounded queue with an unbounded list merely because virtual threads are lighter than platform threads.

## 9. Why eliminating monitor pinning still does not yield infinite scalability

Virtual threads lower the cost of **a waiting unit of work**, yet **do not** alter resource laws or business ordering.

### 9.1. Three independent limits

1. **Mutual exclusion:** a shared monitor or `ReentrantLock` allows only one thread in the critical section. If each request must hold the lock for 50 ms, that lock is a bottleneck even if waiting threads have unmounted.
2. **Downstream capacity:** a DB service with a 20-connection pool cannot execute thousands of DB queries concurrently just because they are invoked from virtual threads. Requests waiting on the pool can pile up, worsening p99 and increasing timeouts.
3. **CPU and memory:** virtual threads do not add CPU cores; stacks, ThreadLocals, request data, and heap objects still consume resources. Excessively high thread counts can increase GC pressure.

### 9.2. Use concurrency limits for real resources

```java
import java.util.concurrent.Semaphore;

public class BoundedCalls {
    private final Semaphore permits = new Semaphore(20);

    public String fetch(String id) throws InterruptedException {
        permits.acquire();
        try {
            // Example: calling a capacity-limited downstream service.
            return callRemoteService(id);
        } finally {
            permits.release();
        }
    }

    private String callRemoteService(String id) {
        return "result-" + id; // Replace with a client having timeouts in real apps.
    }
}
```

`Semaphore` protects the number of in-flight calls, not carrier pool size; load testing must determine `20` from **downstream capacity**, not by default. In real workflows, add timeouts for both permit acquisition and I/O, queue limits, and cancellation handling.

### 9.3. `--release` does not change the runtime scheduler's behavior

An application compiled with `javac --release 21` yet running on **JDK 25** still receives the monitor behavior of **JVM 25** (which includes JEP 491). Conversely, class file target 24 will not make **JVM 21** support major version 68. Verify separately:

```text
java -version
javac -version
java -XshowSettings:properties -version
```

Check `java.home`, `java.vendor`, `java.version`, and the **actual** running image/container. Do not rely on IDE configuration or Java compiler version to draw conclusions about pinning on the server.

## 10. Meaningful testing before and after JDK upgrades

To reliably evaluate JEP 491's impact, hold most environment variables fixed and vary only the **runtime** when comparing. Testing does not need to be restricted to JDK 24: for new systems in 2026, prioritize supported lines like **JDK 25 LTS** and use JDK 21/23 only as a baseline if legacy applications exist.

| Test | Expectation / what to measure |
| --- | --- |
| N virtual threads calling `Object.wait` on an unopened gate | Should not consume N carriers just to wait; criteria are monitor wait and pin events on the real JDK |
| Producer calls `notifyAll` after updating condition | Waiters wake, compete for monitor, recheck `while`; no lost data |
| Producer notifies **before** consumer enters `wait` | Consumer reads `ready=true` and proceeds, not hanging from missed notification |
| Spurious wakeup / notification when predicate is still false | Consumer keeps waiting, does not process erroneously |
| Interrupt while consumer waits | Consumer exits per cancellation policy, does not swallow interrupt |
| N virtual threads holding **one monitor** to `sleep` | Duration grows with contention; pinning is not necessarily the cause |
| N virtual threads holding **separate monitors** | Wait durations can overlap; confirm by measurement rather than assumption |
| Native callback/VM frame with blocking | JFR may record `jdk.VirtualThreadPinned`; inspect reason |
| DB pool smaller than request count | Requests wait on pool; measure latency, timeouts, and connection count |
| Enable/disable JFR under the same load | Check diagnostic overhead; do not compare numbers from mismatched benchmark configs |

### Testing workflow

1. **Choose real JVM:** record vendor, update level, OS/CPU, and flags affecting the scheduler. Use JDK 25 LTS or a supported release when evaluating new deployments.
2. **Generate representative load:** I/O ratio, in-flight requests, hot `synchronized` regions, `wait/notify` patterns, and downstream latency.
3. **Enable JFR when investigating:** record `jdk.VirtualThreadPinned`, `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, I/O blocking durations, and stack traces.
4. **Classify by evidence:** carrier pinning, lock contention, CPU saturation, GC, and downstream resource bottlenecks are distinct causes.
5. **Test one small change:** shorten locks, fix protocol, add backpressure, or address native calls, then re-measure throughput/p99/CPU.
6. **Verify correctness:** run tests for memory visibility, spurious wakeups, interruption, timeouts, shutdown, and deadlocks; throughput gains must not sacrifice correctness.

## 11. Common issues and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Many virtual threads are `BLOCKED` | A monitor is held long or heavily contended | Find hot locks via JFR/thread dumps; shorten critical section, split independent state |
| Long `jdk.JavaMonitorWait` yet few `jdk.VirtualThreadPinned` | Waiters are waiting on a condition; carriers may have yielded | Check producer, predicate, notify/timeouts, and protocol; do not diagnose as pinning |
| `Object.wait` still appears in `jdk.VirtualThreadPinned` on JDK 25/27 | Native/VM frame, class initialization, or special implementation case | Inspect `pinnedReason`, `stackTrace`, vendor/build; build a minimal reproducer |
| `Thread.sleep` inside `synchronized` slows other requests | Sleep does not release the monitor | Redesign lock hold times; do not use sleep as a condition-waiting mechanism |
| `IllegalMonitorStateException` | `wait/notify` called without owning the corresponding object's monitor | Group check/update/notify inside `synchronized(monitor)` on the right object |
| Consumer hangs even though producer “sent notify” | Relied on signal instead of state-backed predicate; wrong monitor | Use `while` on a lock-protected condition variable, `notifyAll` on update |
| Deadlock in nested monitors | `wait(inner)` releases only `inner`, still holding `outer` | Analyze lock order, lock scope, and producer call paths |
| No output from `-Djdk.tracePinnedThreads` on Java 24+ | Old diagnostic flag was removed | Use JFR `jdk.VirtualThreadPinned` |
| Increasing virtual threads does not increase throughput | CPU, global monitor, DB pool, rate limits, or downstream saturation | Measure resource budgets, limit concurrency, and load test |
| JFR has no pinned events | No pinning exceeded current recording threshold or wrong load window | Check config/threshold and event source; **does not** prove pinning is strictly 0 |

## 12. Review questions

**1. Does JEP 491 remove the need to hold locks in `synchronized`?** No. It changes how virtual threads **wait without holding a carrier**; mutual exclusion remains unchanged.

**2. Does a virtual thread calling `Object.wait()` on Java 25 always pin its carrier?** No. On ordinary monitor wait paths, JEP 491 allows unmounting. However, if a native/VM frame prevents unmounting, JFR can still record pinning, even with `blockingOperation="Object.wait"`.

**3. Why can `Thread.sleep` inside `synchronized` still cause high latency even after the JVM fixed pinning?** Because `sleep` does not release the monitor. The carrier may be freed, yet requests needing the same monitor still have to wait.

**4. Why is `if (!ready) lock.wait()` dangerous?** Because of spurious wakeups or condition contention; always use `while (!ready) lock.wait()` and check under the same monitor.

**5. Should all `synchronized` be replaced with `ReentrantLock` when upgrading to JDK 25?** No. Measure monitor contention and choose synchronization constructs based on business requirements; JEP 491 addressed ordinary monitor pinning starting in Java 24.

**6. Which JFR event indicates `Object.wait` waiting for a signal, and which indicates only pinned cases?** `jdk.JavaMonitorWait` helps observe monitor waiting; `jdk.VirtualThreadPinned` indicates a carrier was not yielded while blocked. Inspect both `pinnedReason` and the stack trace.

## Official references

1. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — changes in JDK 24; monitor enter and `Object.wait` no longer cause ordinary pinning.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 491 as a Java 24 JVM improvement.
3. [Oracle Java 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — carriers, remaining pinning, `jdk.VirtualThreadPinned`, thread dumps, and current diagnostics.
4. [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — using virtual threads and JFR after JEP 491.
5. [Java SE 27 — `Object.wait`, `notify`, `notifyAll`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html) — monitor contract, wait sets, spurious wakeups, interrupts.
6. [Java Language Specification 27 `17.2 — Wait Sets and Notification`](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.2) — Java protocol semantics, implementation-independent.
7. [Oracle Troubleshoot Performance Issues Using JFR (JDK 24)](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html) — monitor contention and JFR events.
8. [Inside Java — Java 24 Stops Pinning Virtual Threads (Almost)](https://inside.java/newscast/80/) — official introduction to most pinning being eliminated.
9. [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — impact and compatibility notes when upgrading.

> **Takeaway:** starting in Java 24, **`Object.wait` and ordinary monitor contention no longer force virtual threads to hold carriers** thanks to JEP 491. However, **`wait` must still release/reacquire the right monitor**, contention still serializes work, and pinning can still occur via native/VM frames. To scale safely on current JDKs, combine proper synchronization protocols, JFR, contention measurement, and downstream resource limits.
