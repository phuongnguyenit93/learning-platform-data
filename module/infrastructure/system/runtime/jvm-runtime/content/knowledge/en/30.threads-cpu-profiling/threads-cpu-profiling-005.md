# Detecting Deadlocks and Identifying Resource-Holding Threads

## Lesson Objectives

After this lesson, you will be able to:
- Explain deadlock and the four necessary conditions for a deadlock to occur.
- Read thread dumps to locate waiters, owners, and lock identities.
- Use `ThreadMXBean` and `jcmd` to detect deadlocks.
- Distinguish deadlocks from contention, starvation, livelock, and I/O wait.

## 1. What Is a Deadlock?

A deadlock is a state where a group of threads are trapped in a circular wait for resources. Each thread holds a resource while waiting for a resource held by another thread in the cycle. None of the threads can proceed to release the resource needed by the next thread.

~~~text
Thread A holds Lock A, waits for Lock B
Thread B holds Lock B, waits for Lock A
~~~

Deadlocks can halt a request path even when CPU is low. A single dump showing many `BLOCKED` threads is not enough to prove a deadlock; you must identify the owners and the wait cycle.

## 2. Four Coffman Conditions

1. **Mutual exclusion:** a resource can be owned by only one thread at a time.
2. **Hold and wait:** a thread holds one resource while waiting for another.
3. **No preemption:** resources cannot be forcibly taken away; the owner must release them voluntarily.
4. **Circular wait:** a chain of waiting threads forms a closed loop.

Prevent deadlocks by breaking at least one condition, most commonly by enforcing a consistent lock acquisition order, avoiding I/O waits while holding locks, and using timeouts with rollback.

## 3. Wait-For Graph

A graph with thread and resource nodes. An edge `thread -> resource` means the thread is waiting for the resource; an edge `resource -> thread` means the thread owns the resource.

~~~text
Thread A -> Lock B -> Thread B -> Lock A -> Thread A
~~~

To construct the graph from a dump:

1. Record the lock a thread is waiting on.
2. Find the thread holding that exact lock identity.
3. From that owner, identify the next lock the owner is waiting on.
4. Repeat until encountering a thread already visited.
5. If the wait path returns to the starting thread, a cycle exists.

Do not match locks by class name alone. Two objects of the same class can be two distinct monitors. Match exact lock identities within the same snapshot.

## 4. Deadlock with `synchronized` Monitors

Example of two methods acquiring locks in opposite order:

~~~java
final class TransferService {
    private final Object accountA = new Object();
    private final Object accountB = new Object();

    void transferAtoB() {
        synchronized (accountA) {
            synchronized (accountB) {
                applyTransfer();
            }
        }
    }

    void transferBtoA() {
        synchronized (accountB) {
            synchronized (accountA) {
                applyTransfer();
            }
        }
    }

    private void applyTransfer() {
        // Update state protected by both monitors.
    }
}
~~~

If both methods execute concurrently under the right interleaving, the first thread holds A and waits for B while the second holds B and waits for A. In tests, `CountDownLatch` or `CyclicBarrier` can be used to force both threads to acquire their first locks before requesting the second locks.

A HotSpot thread dump may display:

~~~text
"transfer-AtoB"
   java.lang.Thread.State: BLOCKED (on object monitor)
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)

"transfer-BtoA"
   java.lang.Thread.State: BLOCKED (on object monitor)
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)

Found one Java-level deadlock
~~~

The `waiting to lock` line indicates the awaited monitor. The `locked` line indicates the monitor the thread currently holds. Match object identities to locate owners. Exact formatting varies by JDK/vendor.

## 5. `ReentrantLock` and Ownable Synchronizers

`ReentrantLock` does not use intrinsic monitors, yet has exclusive ownership. Threads waiting on the lock typically park via `LockSupport`/AQS. When running:

~~~bash
jcmd <pid> Thread.print -l
~~~

inspect each thread's `Locked ownable synchronizers` section. The thread owning the lock lists the corresponding synchronizer; waiters may show stacks in `ReentrantLock.lock` or AQS `acquire` along with `parking to wait` details.

Do not confuse a parked thread with the thread owning the lock. Match the synchronizer identity and thread ID. Not every synchronizer has a single exclusive owner; shared-mode semaphores and queues have different semantics.

## 6. Collecting Evidence

Verify the exact JVM:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Capture dumps:

~~~bash
jcmd <pid> Thread.print -l
jstack -l <pid>
~~~

Check `help` on your exact JDK since options and output can differ. Capture T0 during the incident and take T1/T2 a few seconds later to distinguish transient contention from a persistent cycle. Record timestamp, PID, process start time, JDK, host/container, latency, CPU, and queue metrics.

On Unix-like HotSpot systems, SIGQUIT typically requests a dump:

~~~bash
kill -3 <pid>
~~~

The dump usually goes to stdout/stderr. On Windows, Ctrl+Break in an appropriate console can produce a dump. For background services, use a supported attach command.

## 7. Detecting with `ThreadMXBean`

Distinguish two APIs:

- `findMonitorDeadlockedThreads()`: finds deadlocks involving intrinsic object monitors.
- `findDeadlockedThreads()`: finds deadlocks involving object monitors and ownable synchronizers if supported by the JVM.

Example:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void inspect() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isObjectMonitorUsageSupported()
                || !bean.isSynchronizerUsageSupported()) {
            System.out.println("Monitor/synchronizer data is not fully supported");
            return;
        }

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No JVM monitor/synchronizer deadlock found");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }
            System.out.printf(
                    "thread=%s id=%d state=%s waitingFor=%s owner=%s ownerId=%d%n",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockInfo(),
                    info.getLockOwnerName(),
                    info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
            System.out.println("    monitors=" +
                    java.util.Arrays.toString(info.getLockedMonitors()));
            System.out.println("    synchronizers=" +
                    java.util.Arrays.toString(info.getLockedSynchronizers()));
        }
    }
}
~~~

`getLockInfo()` describes the lock the thread is waiting on; `getLockOwnerName()`/`getLockOwnerId()` show the JVM-reported owner; `getLockedMonitors()` and `getLockedSynchronizers()` list resources held by the thread. `ThreadInfo` can be null if the thread terminates between fetching IDs and reading details.

These APIs do not detect every dependency cycle. Database locks, RPC dependencies, file locks, queues, or `Future` dependencies may require tools specific to the system owning the resource.

## 8. Reading Owners and Waiters

### Intrinsic Monitors

- Find threads with `waiting to lock` object X.
- Find the thread listing `locked` object X.
- Read the owner's stack to see what it is doing while holding the lock.
- Find the next lock that the owner is waiting on.
- Repeat to construct the cycle.

### `ReentrantLock`

- Find waiters parked in `ReentrantLock.lock`/AQS.
- Find the owner listing that synchronizer in `Locked ownable synchronizers`.
- Match the synchronizer identity.
- Read both owner and waiter stacks.

### `Object.wait` and `Condition.await`

`Object.wait()` releases the monitor when entering the wait set and must reacquire it before continuing. `Condition.await()` also releases the associated lock while waiting and reacquires it before returning. Thus, a `WAITING` thread is not necessarily holding the monitor/lock it previously used.

### `ReadWriteLock`

Multiple readers can hold the read lock concurrently; writers require exclusive ownership. Do not apply a single-owner model across readers. Identify lock mode and semantics before building the graph.

## 9. Distinguishing Deadlock from Other Stalls

| Phenomenon | Symptom | Distinction |
|---|---|---|
| Contention | Many waiters on same lock | Owner can finish and release the lock |
| Deadlock | Owner/waiter cycle | No thread in the cycle can advance on its own |
| Starvation | One thread fails to get resources | Other threads still advance |
| Livelock | Threads run/retry continuously | No stable lock cycle |
| I/O wait | Stacks in socket/file/database | Waiting on dependency or timeout |
| Pool starvation | Workers exhausted, tasks waiting for workers in queue | Not necessarily a lock cycle |

`RUNNABLE` does not prove high CPU. `WAITING` can be an idle worker. `BLOCKED` only indicates waiting on an intrinsic monitor, not automatically a deadlock.

## 10. Production Investigation Workflow

1. Record endpoint, latency, throughput, timeouts, CPU, queue depth, and start time.
2. Confirm PID, process start time, JDK, and instance.
3. Capture full thread dumps with lock info before restarting if safe to do so.
4. Take additional snapshots to verify whether the cycle persists over time.
5. Check for deadlock reports or invoke `ThreadMXBean`.
6. Record waiters, lock identities, owners, and the next lock each owner awaits.
7. Build the wait-for graph and confirm the cycle.
8. Read application stacks to locate lock acquisition order, callbacks, or I/O inside critical sections.
9. If no JVM cycle exists, check database diagnostics, connection pools, RPCs, and queue dependencies.
10. Choose mitigation, collect evidence, and only then restart if required.
11. Fix lock ordering/ownership and add concurrency tests.
12. Verify deadlock counts, lock wait duration, p99 latency, and throughput after deployment.

Never use `Thread.stop()` to free a lock. Forcibly stopping a thread can leave objects in inconsistent states.

## 11. Preventing Deadlocks

### Global Lock Ordering

All code paths acquire the same set of locks in one fixed order, such as ascending account ID:

~~~java
void transfer(Account from, Account to) {
    Account first = from.id() < to.id() ? from : to;
    Account second = from.id() < to.id() ? to : from;

    synchronized (first) {
        synchronized (second) {
            applyTransfer(from, to);
        }
    }
}
~~~

Every helper, callback, and code path must obey the same rule. Include a stable tie-breaker if IDs can ever be equal.

### Short Critical Sections

- Do not call HTTP, database, or file I/O while holding locks.
- Do not invoke arbitrary callbacks inside `synchronized` blocks if they might call back into the component.
- Only guard state reads/updates that require atomicity.
- Prepare data outside the lock and commit only a short update if semantics allow.

### `tryLock` and Timeouts

~~~java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
~~~

Timeouts limit wait duration yet do not automatically resolve every cycle. If a caller holds other locks, it must roll back and release them properly. Simultaneous retries can create livelock; consider backoff and jitter.

### Reducing the Need for Locks

Consider immutable state, atomic variables, concurrent collections, message passing, event loops, or actor-style ownership. Only replace locks after verifying atomicity and business invariants.

## 12. Testing and Observability

Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to reproduce dangerous interleavings in a controlled manner. Tests must have timeouts so runners do not hang forever.

Stress-test multiple workers over the same resource set and monitor:

- Completed operation count.
- Lock wait duration.
- Timeout/retry counts.
- Thread states and stacks.
- Deadlock detector results.
- Latency percentiles.

JFR can add `JavaMonitorEnter`, `ThreadPark`, `ExecutionSample`, and thread lifecycle events depending on JDK/settings. JFR pinpoints timestamps and call paths; thread dumps/`ThreadMXBean` pinpoint owners and cycles. Do not treat missing events as proof of zero contention if events are disabled or thresholds are too high.

## 13. Investigation Example

A money transfer service has two endpoints transferring A to B and B to A. Under rising concurrent load, requests time out while CPU remains low.

Evidence:

- Active request workers equal pool size.
- Many threads are `BLOCKED`.
- Thread `AtoB` holds Account A and waits on Account B.
- Thread `BtoA` holds Account B and waits on Account A.
- Dumps confirm identical monitor identities between waiters and owners.

Wait-for graph:

~~~text
Thread AtoB -> Account B -> Thread BtoA
     ^                           |
     |                           v
  Account A <--------------------+
~~~

The cause is two code paths acquiring locks in opposite order. Fix by ordering by ascending account ID, keeping critical sections short, and moving notifications outside locks. Verify with barrier tests, stress tests, `ThreadMXBean`, and latency metrics.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Many `BLOCKED` threads mean deadlock | Must construct the owner/waiter cycle |
| `WAITING` threads always hold monitors | `Object.wait()` releases its monitor while waiting |
| A parked thread is the lock owner | Parked threads are usually waiters; identify the owner separately |
| Same class name means same lock | Match exact lock identity |
| `findMonitorDeadlockedThreads` detects `ReentrantLock` | Use `findDeadlockedThreads` if synchronizers are supported |
| `findDeadlockedThreads` detects every dependency cycle | Only inspects monitors and ownable synchronizers supported by the JVM |
| No deadlock report means the system is not hung | Could be starvation, I/O wait, or external deadlock |
| Increasing timeouts solves deadlocks | Needs rollback/release and fixed lock order |
| `Thread.stop()` safely releases locks | Can leave state inconsistent |
| Restart is a root-cause fix | Restart only restores temporarily and can destroy evidence |

## 15. Checklist

- [ ] Confirm exact PID, process start time, JDK, and instance.
- [ ] Capture thread dumps with lock details.
- [ ] Record timestamps, uptime, latency, CPU, and queue metrics.
- [ ] Check deadlock reports or use `ThreadMXBean`.
- [ ] Record waiters, lock identities, and owners.
- [ ] Build the wait-for graph and confirm the cycle.
- [ ] Distinguish intrinsic monitors from ownable synchronizers.
- [ ] Check whether `Object.wait`/`Condition.await` released locks.
- [ ] Inspect database/RPC/queues if no JVM cycle is found.
- [ ] Collect evidence before restarting if safe.
- [ ] Never use `Thread.stop()`.
- [ ] Fix lock ordering/critical sections and add concurrency tests.
- [ ] Verify with stress tests, JFR, and latency metrics.

## 16. Self-Check Questions

1. How does deadlock differ from contention?
2. What are the four Coffman conditions?
3. What relationships does a wait-for graph represent?
4. In a dump, what do `waiting to lock` and `locked` indicate?
5. How do you determine the owner of an intrinsic monitor?
6. How is `ReentrantLock` represented under ownable synchronizers?
7. When do you use `findMonitorDeadlockedThreads` vs. `findDeadlockedThreads`?
8. Why does `ThreadMXBean` not detect every database or distributed deadlock?
9. How do `Object.wait()` and `Condition.await()` handle ownership?
10. Distinguish deadlock, starvation, livelock, and pool starvation.
11. Why should `Thread.stop()` never be used?
12. How does a global lock order prevent circular wait?
13. How should `tryLock(timeout)` handle rollback?
14. What evidence should be collected before restarting?

## References

- [ThreadMXBean API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadInfo API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [ReentrantLock API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Lock API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Object API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [jcmd documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Key Takeaways

Deadlock is a circular wait for resources, not merely many `BLOCKED` threads. Identify waiters, lock identities, owners, and the next lock each owner awaits; construct a wait-for graph to prove the cycle. For `synchronized`, inspect `waiting to lock` and `locked` monitors; for `ReentrantLock`, use dumps with ownable synchronizer data and locate the thread listing the lock under held synchronizers. `ThreadMXBean` `findMonitorDeadlockedThreads` covers monitors only; `findDeadlockedThreads` covers monitors and ownable synchronizers when supported by the JVM. These APIs do not detect all database, RPC, queue, or distributed dependency cycles. Prevent deadlocks with consistent lock ordering, short critical sections, avoiding I/O or callbacks while holding locks, timeouts with rollback, and interleaving tests. Capture thread dumps, metrics, and JFR before intervening whenever possible; never use `Thread.stop()` to release locks.
