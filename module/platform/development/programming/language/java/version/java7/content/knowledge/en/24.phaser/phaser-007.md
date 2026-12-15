# Phaser in Java: Interruptible or Timed Waiting

## 1. Lesson objectives

`java.util.concurrent.Phaser` appeared in **Java 7** and remains a useful *phase-based barrier* in **Java 17+**. Unlike a single-use latch, Phaser can advance through multiple phases, allowing participants (*parties*) to register, arrive at synchronization points, and leave the group over the task lifecycle.

The lesson **"Interruptible or timed waiting"** focuses on two methods:

```java
int next = phaser.awaitAdvanceInterruptibly(phase);

int nextWithDeadline = phaser.awaitAdvanceInterruptibly(
        phase, timeout, TimeUnit.MILLISECONDS);
```

This is a snippet: `phaser`, `phase`, and `timeout` must be defined, and the caller must handle `InterruptedException` and, for the timed overload, `TimeoutException`.

After this lesson you should clearly understand:

- Distinguish **recording a party's arrival** (`arrive`) from **waiting for the phase to change** (`awaitAdvance...`).
- `arriveAndAwaitAdvance()` and `awaitAdvance(int)` are two ways of **waiting that do not throw `InterruptedException` and have no built-in timeout**.
- `awaitAdvanceInterruptibly(int)` can throw `InterruptedException` if the waiting thread is interrupted.
- `awaitAdvanceInterruptibly(int,long,TimeUnit)` can throw both `InterruptedException` and `TimeoutException`.
- **An interrupt or timeout during a wait does not automatically alter the phase, party count, or arrival counts.**
- A party that already called `arrive()` **must not call arrival again in the same phase** just because waiting timed out.
- `forceTermination()` is a recovery option when the whole batch can no longer proceed, not a cancellation operation for all business work.
- You must distinguish **normal phase advance**, **phase already advanced before waiting began**, **timeout**, **interrupt**, and **Phaser terminated**.

All of this remains valid in Java SE 17+. The Java code at the end of the lesson has been compiled and executed in practice with exact output and without relying on `Thread.sleep` to synchronize concurrency tests.

## 2. Background: registered parties, arrival, and phase number

### 2.1. What is a registered party?

Each party represents a participant that Phaser expects to **arrive** in a phase. You can construct one directly:

```java
Phaser phaser = new Phaser(2);
```

This phaser begins at **phase 0** with **2 registered parties**, both unarrived. Observational methods include:

- `getPhase()`: current phase, starting at 0 and incrementing once all parties arrive. When terminated, negative.
- `getRegisteredParties()`: total number of registered parties.
- `getArrivedParties()`: number of parties arrived in the current phase.
- `getUnarrivedParties()`: number of parties remaining to arrive in the current phase.
- `isTerminated()`: whether the Phaser has entered the terminated state.

`getArrivedParties()`/`getUnarrivedParties()` are **snapshots for observation/diagnostics**. Once the Phaser has terminated, the Javadoc states arrived/unarrived counts can be **meaningless**; do not build business logic on them after termination.

Phaser does not track which thread identity corresponds to a party: `register/arrive/deregister` adjust counters rather than creating a "thread X registered" list. The application must manage ownership of each arrival itself and avoid calling multiple times under the false assumption that each thread automatically owns a slot.

### 2.2. `arrive()`: arrive without waiting

```java
int phase = phaser.arrive();
```

`arrive()` marks **one party as arrived in the current phase** and returns **the phase to which that arrival applied**. If arrivals are not yet complete, the phase does not change. If it was the last party required to arrive, the call may advance the phase.

`arrive()` **does not wait**, making it well-suited for separating "completed this phase's work" from "whether to wait for the other parties".

### 2.3. `awaitAdvance(phase)`: only wait for phase change

```java
int arrivedAt = phaser.arrive();
int nextPhase = phaser.awaitAdvance(arrivedAt);
```

`awaitAdvance` waits until the current phase **differs from `arrivedAt`** or the Phaser terminates. `awaitAdvance` **does not increment the arrival count**, because the caller already did so with `arrive()`.

Important: a thread that is **not a party** can still read `int phase = phaser.getPhase()` and call `awaitAdvance(phase)` as an **observer**. An observer is not required to arrive at the barrier; never call `arrive()` if not counted among registered parties.

### 2.4. Sequence of two parties crossing a barrier

```text
Phaser(2), phase=0, registered=2, unarrived=2

Party A: arrive() -> returns phase 0
         unarrived=1
         awaitAdvanceInterruptibly(0, 2, SECONDS)
                | waits...
Party B: arrive() -> returns phase 0
         unarrived=0 => phase becomes 1
                |
Party A: await returns phase 1
Party B: can observe phase 1
```

Only when **enough arrivals occur** does the phase advance. Deadline/interrupt is a capability of **the waiting caller**, not a command that automatically reduces total parties.

## 3. Five arrival/wait APIs to distinguish

| API | Records arrival? | Waits? | Interruptible? | Built-in timeout? | Main value |
| --- | --- | --- | --- | --- | --- |
| `arrive()` | **Yes** | No | Does not wait | No | Arrival phase |
| `arriveAndAwaitAdvance()` | **Yes** | Yes | **No** | No | New phase or negative if terminated |
| `awaitAdvance(phase)` | No | Yes if phase still matches | **No** | No | Phase after change/termination |
| `awaitAdvanceInterruptibly(phase)` | No | Yes if phase still matches | **Yes** | No | New phase or `InterruptedException` |
| `awaitAdvanceInterruptibly(phase, timeout, unit)` | No | Yes if phase still matches | **Yes** | **Yes** | New phase or checked exception |

Additionally, `arriveAndDeregister()` both records arrival and **removes the party from subsequent phases** without waiting. It is not a "wait cancellation" if the party already called `arrive()` in that same phase.

Per Oracle Java SE 17, `arriveAndAwaitAdvance()` is equivalent in effect to `awaitAdvance(arrive())`. If you need an interruptible or timed wait, separate arrival from waiting:

```java
int current = phaser.arrive();
int next = phaser.awaitAdvanceInterruptibly(
        current, 5, TimeUnit.SECONDS);
```

**Both lines must live inside a policy handling `InterruptedException`/`TimeoutException`.** In a multi-threaded environment, do not inspect `getPhase()` and assume it is the phase that just recorded the arrival; use the value **returned from `arrive()`**.

## 4. Interruptible waiting: `awaitAdvanceInterruptibly(int phase)`

### 4.1. Signature

```java
public int awaitAdvanceInterruptibly(int phase)
        throws InterruptedException
```

The method waits for the phase to transition from `phase` to another phase. If the thread is interrupted while waiting, the call **throws `InterruptedException`**. If the phase already differs or the Phaser has terminated, the method can **return immediately**.

Unlike `awaitAdvance(phase)`, this overload gives the caller a chance to respond promptly when the system requests stopping the waiting thread.

### 4.2. Pattern for catching interruption

```java
int arrivalPhase = phaser.arrive();

try {
    int next = phaser.awaitAdvanceInterruptibly(arrivalPhase);
    if (next < 0) {
        throw new IllegalStateException("Phaser was terminated");
    }
    // Phase advanced.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Switch to recovery policy; do not arrive at the barrier a second time.
    phaser.forceTermination();
    throw interrupted;
}
```

This is a **snippet inside a method declaring `throws InterruptedException`** and **assumes this scope owns the entire Phaser/job**, allowing it to call `forceTermination()`. In a shared Phaser, a helper must not arbitrarily force-terminate the whole system just because it alone was interrupted; notify the coordinator and follow the service's policy.

**Restoring the interrupt flag:** `InterruptedException` normally clears the thread's interrupted flag when thrown. If code must continue cleanup/propagate or avoid losing the stop request, call `Thread.currentThread().interrupt()` in `catch` (as above). Never swallow `InterruptedException` in a loop and wait forever.

### 4.3. Interrupt does not alter the Phaser automatically

Crucial point: when `awaitAdvanceInterruptibly` throws `InterruptedException`, **registered parties and arrival state do not change automatically**. If the caller called `arrive()` beforehand, it remains counted as arrived for the awaited phase.

For instance, with 2 parties where A called `arrive()` and B has not arrived: after A is interrupted out of waiting, the Phaser still has 2 registered parties, 1 arrived, and **1 unarrived**. If B never arrives, other waiters can still get stuck unless the application recovers properly.

### 4.4. Interrupting one thread does not necessarily cancel other parties' work

`Thread.interrupt()` targets **a single thread**, not a broadcast to every participant. Other threads may keep running or waiting via uninterruptible `awaitAdvance()`. If the entire job must stop, you need an application-level cancellation policy and/or `forceTermination()`.

If the caller waits on a phase that **already advanced before the wait call**, the method can return immediately without throwing `InterruptedException`. Never write a test asserting "if the interrupt flag is set, every `awaitAdvanceInterruptibly` call must throw" while ignoring the current phase state.

## 5. Timed waiting: `awaitAdvanceInterruptibly(phase, timeout, unit)`

### 5.1. Signature and outcomes

```java
public int awaitAdvanceInterruptibly(
        int phase, long timeout, TimeUnit unit)
        throws InterruptedException, TimeoutException
```

There are three key outcomes:

1. **Phase advances or Phaser terminates:** returns current phase/termination value per contract.
2. **Thread interrupted while waiting:** throws `InterruptedException`.
3. **Timeout elapses before phase changes:** throws `TimeoutException`.

`timeout` is a wait duration interpreted according to `TimeUnit`, **not an absolute wall-clock timestamp**. For example, `awaitAdvanceInterruptibly(phase, 3, TimeUnit.SECONDS)` waits up to three seconds.

### 5.2. Pattern for job boundaries

```java
int phase = phaser.arrive();

try {
    int nextPhase = phaser.awaitAdvanceInterruptibly(
            phase, 3, TimeUnit.SECONDS);
    if (nextPhase < 0) {
        throw new IllegalStateException("Synchronization aborted");
    }
    // All required parties arrived; new phase starts.
} catch (TimeoutException timedOut) {
    // Log timeout, ask coordinator to handle missing party.
    phaser.forceTermination(); // Only if this is the owner of the entire job.
    throw timedOut;
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    phaser.forceTermination(); // Same ownership condition.
    throw interrupted;
}
```

This snippet sits inside a method declaring `throws InterruptedException, TimeoutException` with `import java.util.concurrent.*`. **Only the coordinator/job owner should decide to terminate a shared Phaser**. If the job wants to retry or grant a slow party more time, an agreed decision must be made across participants.

### 5.3. Timeout does not auto-deregister

Phaser is an arrival-counting barrier; when a thread waits too long:
- `getPhase()` stays at the current phase if arrivals are incomplete.
- `getRegisteredParties()` stays the same.
- `getUnarrivedParties()` stays the same (unless another participant arrives while waiting).
- A party that called `arrive()` remains **arrived** for that phase.

`TimeoutException` does not call `arriveAndDeregister()`, remove registration, advance the phase, or cancel other workers. Never write code that "catches timeout and calls `arrive()` again to rescue the barrier"; a party must not arrive twice in one phase.

### 5.4. Zero or already-expired deadline

If the phase already differs from the parameter when called, `awaitAdvanceInterruptibly(oldPhase, 0, NANOSECONDS)` can **immediately return the new phase** without throwing a timeout. If the phase still hasn't changed, a zero/negative timeout provides no useful wait time and can time out immediately.

Do not equate "passing `timeout=0`" with "the method always throws `TimeoutException`"; **phase state** is checked before deciding whether to wait.

### 5.5. Timeout and interrupt can race

If an interrupt occurs right near the timeout deadline or right as the phase transitions, the observed outcome can depend on scheduling/races. Unit tests should control ordering with latches or use clear acceptance bounds; never build business logic requiring a rigid exception order when two events race.

## 6. Why don't interrupt/timeout events automatically break the barrier?

Phaser benefits from separating **arrival** and **wait**. A caller might stop waiting due to a deadline while the work it completed in that phase remains valid and other parties can still arrive later. If the API arbitrarily dropped registrations or forced termination whenever one thread got interrupted, an auxiliary operation could ruin synchronization for the whole job.

Hence the Java SE 17 documentation clearly states: **exceptions during interruptible/timed waits do not modify Phaser state**. The application is responsible for choosing recovery:

- Allow the phase to advance once remaining parties arrive.
- Report the error and stop submitting new work.
- If the whole job failed, call `forceTermination` to unblock waiters.
- Design a deregistration flow for **future phases** if a party stops participating.
- Ensure work owners and resources do not keep running contrary to policy.

There is no mechanism where "party A's individual timeout automatically opens the barrier for B" while B hasn't arrived and remains counted among registered parties.

## 7. Never arrive twice in the same phase

### 7.1. Rule: one arrival / one registered party / per phase

A registered party participating in a phase must **record only one arrival** for that phase. If you already called:

```java
int phase = phaser.arrive();
```

and `awaitAdvanceInterruptibly(phase, timeout, unit)` timed out, the following is **wrong**:

```java
catch (TimeoutException timedOut) {
    phaser.arriveAndDeregister(); // Wrong if still in the phase already arrived in.
}
```

Because `arriveAndDeregister()` also **records an arrival**, calling it when the party already arrived in the same phase causes a **double-arrival** and corrupts counters, potentially causing `IllegalStateException` or advancing the barrier without a participant.

### 7.2. Alternative recovery policies

If the whole job is no longer worth continuing, the owner can call `forceTermination`, moving the Phaser to the terminated state so waiters return. If only one party wants to leave later phases while the current phase must still finish, that party must:
1. Have recorded its arrival for the current phase exactly once.
2. Let the current phase advance validly or be handled by the coordinator.
3. Deregister **starting from the next phase** when eligible to arrive again, or design the deregistration lifecycle prior to arriving from the outset.

Do not try to invent an `unarrive()` or `deregisterWithoutArrival()`: Phaser provides no such methods in the Java 17 API.

### 7.3. Waiting and registration are two separate responsibilities

An unregistered observer can wait on a phase via `getPhase` + `awaitAdvanceInterruptibly` without calling `arrive`. In that case, a timeout creates no arrival to "undo". If an observer wants to become a participant, it must `register` at a point matching the protocol.

## 8. `forceTermination()`: exiting a stuck state by policy

### 8.1. Practical effects

`forceTermination()` forces the Phaser into the terminated state:

- `isTerminated()` becomes `true`.
- `getPhase()` becomes a **negative** number.
- Active waits on the Phaser wake up per termination semantics.
- Subsequent wait calls on the terminated Phaser return immediately with a negative termination state per contract.
- `getRegisteredParties()` is **not decremented** merely by calling `forceTermination`.
- In hierarchical phasers, `forceTermination` of one node can terminate the entire hierarchy per contract.

Example:

```java
Phaser phaser = new Phaser(2);
int phase = phaser.arrive();

phaser.forceTermination();
int ended = phaser.awaitAdvanceInterruptibly(
        phase, 1, TimeUnit.SECONDS);

System.out.println(phaser.isTerminated()); // true
System.out.println(ended < 0);             // true
```

This snippet sits inside a method handling checked exceptions. `forceTermination()` does not close network connections or files, does not interrupt CPU-bound workers, and does not roll back database writes.

### 8.2. When to use it?

Appropriate when the coordinator determines this barrier **can no longer be used for a valid synchronization**, e.g., an unrecoverable participant failure, global deadline expired, or service shutting down.

Not appropriate if:
- The Phaser still serves independent requests/parties.
- Only one observer timed out while the job is still allowed to proceed.
- You want to pause a few seconds and then reuse **the same terminated Phaser**.
- You are using `forceTermination` as a substitute for cancellation signals to worker bodies.

To retry a terminated workflow, usually create a **new Phaser** for the new lifecycle rather than trying to re-register into a terminated Phaser.

### 8.3. A negative value is not a successful phase

`awaitAdvanceInterruptibly(...)` **does not have only two outcomes ("return a phase" or "throw an exception")**. It can return a **negative number** when terminated:

```java
int next = phaser.awaitAdvanceInterruptibly(
        phase, 2, TimeUnit.SECONDS);

if (next < 0) {
    // Phaser terminated; do not report success.
} else {
    // Phase changed per contract.
}
```

Never check only `next != phase` and log "SUCCESS" while ignoring `next < 0`. Phases can also advance through multiple generations before the caller observes, not necessarily incrementing by exactly 1 in complex environments.

## 9. Distinguishing uninterruptible vs. interruptible waits

### 9.1. `awaitAdvance(phase)`

Per the Java SE 17 docs, `awaitAdvance(phase)` keeps waiting **even if the waiting thread is interrupted**. It does not throw `InterruptedException`. Java may preserve/restore the interrupt status when the method returns.

If a program must respond to stop requests while waiting, use `awaitAdvanceInterruptibly` instead of polling a flag around `awaitAdvance` hoping it wakes promptly.

### 9.2. `arriveAndAwaitAdvance()`

`arriveAndAwaitAdvance()` is equivalent in effect to `awaitAdvance(arrive())`. It is convenient when all participants need an untimed, uninterruptible barrier. However, if a participant disappears or a thread needs to stop, the wait can last indefinitely without a phase advance or termination.

There is no `arriveAndAwaitAdvance(timeout, unit)` overload in the Java 17 API; for a timed wait you must split into `arrive()` and `awaitAdvanceInterruptibly(...)`.

### 9.3. Comparison test

The program at the end of the lesson uses two threads:

- One thread calls `awaitAdvanceInterruptibly` and receives `InterruptedException` when the main thread calls `interrupt()`.
- Another thread calls `awaitAdvance`; the main thread interrupts it yet also provides the final party arrival so the phase advances. The worker still returns the new phase and **the interrupted flag is preserved**.

This demonstrates the difference in **ability to exit the wait**, not in party count: neither wait method alters arrival state on its own.

## 10. Case where the phase already changed before waiting

`awaitAdvanceInterruptibly(phase)` is not a command to "always wait for one future barrier". It compares the **current phase** with the argument:

- If equal, waits.
- If different, returns immediately.
- If the Phaser is terminated, returns immediately with the terminated state.
- If the argument is negative, returns that negative number immediately.

Example:

```java
Phaser phaser = new Phaser(1);
int oldPhase = phaser.getPhase(); // 0
phaser.arrive();                   // Sole party arrives: phase becomes 1

int observed = phaser.awaitAdvanceInterruptibly(
        oldPhase, 0, TimeUnit.NANOSECONDS);
// observed == 1, no TimeoutException.
```

This snippet sits inside a method handling checked exceptions; for cleanup you can call `phaser.arriveAndDeregister()` **in phase 1**, at which point the default Phaser terminates because no parties remain.

Lesson learned: pass **the phase whose change the caller actually wants to observe**, usually the result of `arrive()`. Do not pass an arbitrary stale phase and interpret the immediate return as a brand-new barrier just completing.

## 11. Registration, deregistration, and multi-phase lifecycle

### 11.1. `register()` and `bulkRegister(int)`

`Phaser.register()` adds one unarrived party; `bulkRegister(n)` adds `n` parties. An application can change participant counts between phases, provided it clearly defines who calls them and when.

If you want to wait for newly created workers, register **before** those workers are counted among required arrivals so the barrier does not advance prematurely. Registering at the wrong moment can cause a deadlock or skip a phase.

### 11.2. `arriveAndDeregister()`

Records arrival for the **current phase** while removing the party from future phases. In a normal lifecycle:

```java
try {
    for (...) {
        int phase = phaser.arrive();
        int next = phaser.awaitAdvanceInterruptibly(
                phase, 10, TimeUnit.SECONDS);
        if (next < 0) break;
        // Work for next phase.
    }
} finally {
    // Only deregister if the party is still registered, has not arrived
    // in the current phase, and the protocol allows this arrival.
}
```

This is **pseudocode**, because an unconditional `finally { arriveAndDeregister(); }` is wrong if the task already arrived in the phase that timed out or was interrupted. The resource owner must track each party's arrival state in each phase.

### 11.3. Default termination when no registered parties remain

The Java SE 17 Javadoc explains that the default `onAdvance` terminates the Phaser when a deregistration drops registered parties to **0**. Then `getPhase()` is negative and wait calls return the termination state. You can override `onAdvance` for a different policy, while ensuring callbacks do not call arrival/register/wait APIs on the same Phaser in unspecified ways.

### 11.4. Unregistered observer

An observer contributes no parties. It can observe via:

```java
int snapshot = phaser.getPhase();
int updated = phaser.awaitAdvanceInterruptibly(
        snapshot, 2, TimeUnit.SECONDS);
```

This observer must not call `arriveAndDeregister` to "clean up registration" because it **never registered**. When you only want to know a phase advanced without contributing work, this pattern is appropriate.

## 12. Complete Java 17+ example: normal, timeout, interrupt, and termination

The program below tests five distinct scenarios on five independent Phasers:

1. **Normal phase advance:** two parties; one worker uses `awaitAdvanceInterruptibly(phase,2,SECONDS)`; main arrives later, phase advances from 0 to 1; both deregister in the next phase.
2. **Timeout:** create 2 parties, only one arrival; timed wait throws `TimeoutException`; snapshot confirms `registered=2` and `unarrived=1`, phase unchanged. Then the coordinator calls `forceTermination` and verifies a negative return value.
3. **Interrupt:** worker arrives and waits interruptibly; main sends an interrupt, worker catches `InterruptedException` and restores the interrupt flag. Phase and arrivals remain unchanged.
4. **Noninterruptible:** worker uses `awaitAdvance(phase)`; main interrupts the worker and then arrives at the barrier. The worker still returns phase 1 and preserves the interrupt flag.
5. **Already advanced:** one party already advanced the phase before calling timed wait with timeout 0; the wait returns the new phase immediately without throwing timeout.

Latches control ordering in the **test**; they are not used to simulate CPU workloads. The code creates dedicated threads with bounded `Thread.join`; `finally` releases/terminates as needed so no waiter is left hanging forever. Results do not depend on thread names or exact scheduling timing.

Save as **`PhaserInterruptibleWaitDemo.java`**:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class PhaserInterruptibleWaitDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static void joinChecked(Thread thread) throws InterruptedException {
        thread.join(3000);
        if (thread.isAlive()) {
            thread.interrupt();
            throw new AssertionError("Worker did not finish");
        }
    }

    static void normalAdvance() throws Exception {
        Phaser phaser = new Phaser(2);
        CountDownLatch ready = new CountDownLatch(1);
        AtomicInteger workerNextPhase = new AtomicInteger(-99);
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread worker = new Thread(() -> {
            int phase = phaser.arrive();
            ready.countDown();
            try {
                workerNextPhase.set(phaser.awaitAdvanceInterruptibly(
                        phase, 2, TimeUnit.SECONDS));
                phaser.arriveAndDeregister();
            } catch (Throwable t) {
                failure.set(t);
                phaser.forceTermination();
            }
        }, "phase-normal");
        worker.start();
        try {
            check(ready.await(2, TimeUnit.SECONDS), "worker not ready");
            int next = phaser.arriveAndAwaitAdvance();
            phaser.arriveAndDeregister();
            joinChecked(worker);
            check(failure.get() == null, "worker failed: " + failure.get());
            check(next == 1 && workerNextPhase.get() == 1,
                    "unexpected phase");
            check(phaser.getRegisteredParties() == 0
                    && phaser.isTerminated(), "cleanup");
            System.out.println("normal.nextPhase=" + next);
            System.out.println("normal.workerNextPhase="
                    + workerNextPhase.get());
            System.out.println("normal.allDeregistered=true");
        } finally {
            phaser.forceTermination();
            worker.interrupt();
            joinChecked(worker);
        }
    }

    static void timedWait() throws Exception {
        Phaser phaser = new Phaser(2);
        int phase = phaser.arrive();
        boolean timedOut = false;
        try {
            phaser.awaitAdvanceInterruptibly(
                    phase, 80, TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            timedOut = true;
        }
        check(timedOut, "expected timeout");
        check(phaser.getPhase() == 0, "phase changed on timeout");
        check(phaser.getRegisteredParties() == 2,
                "parties changed on timeout");
        check(phaser.getUnarrivedParties() == 1,
                "arrival changed on timeout");
        System.out.println("timeout.caught=" + timedOut);
        System.out.println("timeout.phaseUnchanged=true");
        System.out.println("timeout.registered="
                + phaser.getRegisteredParties());
        System.out.println("timeout.unarrived="
                + phaser.getUnarrivedParties());
        phaser.forceTermination();
        int result = phaser.awaitAdvanceInterruptibly(
                phase, 1, TimeUnit.SECONDS);
        check(phaser.isTerminated() && result < 0, "termination");
        check(phaser.getRegisteredParties() == 2,
                "forceTermination changed registration");
        System.out.println("timeout.forceTerminated=true");
        System.out.println("timeout.waitReturnsNegative=true");
    }

    static void interruptedWait() throws Exception {
        Phaser phaser = new Phaser(2);
        CountDownLatch ready = new CountDownLatch(1);
        AtomicBoolean caught = new AtomicBoolean();
        AtomicBoolean clearedInCatch = new AtomicBoolean();
        AtomicBoolean restored = new AtomicBoolean();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Thread worker = new Thread(() -> {
            int phase = phaser.arrive();
            ready.countDown();
            try {
                phaser.awaitAdvanceInterruptibly(phase);
                failure.set(new AssertionError(
                        "Wait should have been interrupted"));
            } catch (InterruptedException expected) {
                caught.set(true);
                clearedInCatch.set(!Thread.currentThread().isInterrupted());
                Thread.currentThread().interrupt();
                restored.set(Thread.currentThread().isInterrupted());
            } catch (Throwable t) {
                failure.set(t);
            }
        }, "phase-interrupt");

        worker.start();
        try {
            check(ready.await(2, TimeUnit.SECONDS), "worker not ready");
            worker.interrupt();
            joinChecked(worker);
            check(failure.get() == null, "unexpected worker error");
            check(caught.get() && clearedInCatch.get() && restored.get(),
                    "wrong interrupt behavior");
            check(phaser.getPhase() == 0
                    && phaser.getUnarrivedParties() == 1
                    && phaser.getRegisteredParties() == 2,
                    "interrupt unexpectedly changed phaser");
            System.out.println("interrupt.caught=true");
            System.out.println("interrupt.clearedInCatch=true");
            System.out.println("interrupt.flagRestored=true");
            System.out.println("interrupt.phaseUnchanged=true");
            System.out.println("interrupt.unarrived=1");
        } finally {
            phaser.forceTermination();
            worker.interrupt();
            joinChecked(worker);
        }
    }

    static void uninterruptibleWait() throws Exception {
        Phaser phaser = new Phaser(2);
        CountDownLatch ready = new CountDownLatch(1);
        AtomicInteger phaseAfter = new AtomicInteger(-99);
        AtomicBoolean preserved = new AtomicBoolean();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Thread worker = new Thread(() -> {
            try {
                int phase = phaser.arrive();
                ready.countDown();
                phaseAfter.set(phaser.awaitAdvance(phase));
                preserved.set(Thread.currentThread().isInterrupted());
                phaser.arriveAndDeregister();
            } catch (Throwable t) {
                failure.set(t);
                phaser.forceTermination();
            }
        }, "phase-uninterruptible");

        worker.start();
        try {
            check(ready.await(2, TimeUnit.SECONDS), "worker not ready");
            worker.interrupt();
            int next = phaser.arriveAndAwaitAdvance();
            phaser.arriveAndDeregister();
            joinChecked(worker);
            check(failure.get() == null, "worker error");
            check(next == 1 && phaseAfter.get() == 1
                    && preserved.get(), "uninterruptible semantics");
            System.out.println("uninterruptible.nextPhase=1");
            System.out.println(
                    "uninterruptible.interruptFlagPreserved=true");
        } finally {
            phaser.forceTermination();
            worker.interrupt();
            joinChecked(worker);
        }
    }

    static void alreadyAdvanced() throws Exception {
        Phaser phaser = new Phaser(1);
        int old = phaser.getPhase();
        phaser.arrive();
        int next = phaser.awaitAdvanceInterruptibly(
                old, 0, TimeUnit.NANOSECONDS);
        check(next == 1, "must return current phase immediately");
        phaser.arriveAndDeregister();
        check(phaser.isTerminated(), "deregister must terminate");
        System.out.println("advanced.immediatePhase=" + next);
        System.out.println("advanced.terminated=true");
    }

    public static void main(String[] args) throws Exception {
        normalAdvance();
        timedWait();
        interruptedWait();
        uninterruptibleWait();
        alreadyAdvanced();
        System.out.println("checks=PASS");
    }
}
```

Compile and run on a machine with JDK 17+:

```bash
javac -encoding UTF-8 PhaserInterruptibleWaitDemo.java
java PhaserInterruptibleWaitDemo
```

**Exact verified stdout from test run:**

```text
normal.nextPhase=1
normal.workerNextPhase=1
normal.allDeregistered=true
timeout.caught=true
timeout.phaseUnchanged=true
timeout.registered=2
timeout.unarrived=1
timeout.forceTerminated=true
timeout.waitReturnsNegative=true
interrupt.caught=true
interrupt.clearedInCatch=true
interrupt.flagRestored=true
interrupt.phaseUnchanged=true
interrupt.unarrived=1
uninterruptible.nextPhase=1
uninterruptible.interruptFlagPreserved=true
advanced.immediatePhase=1
advanced.terminated=true
checks=PASS
```

### 12.1. Explaining the `normal.*` group

The worker calls `arrive()` for phase 0 and then `awaitAdvanceInterruptibly(0,2,SECONDS)`. Main also arrives, advancing the phase to 1. The worker observes phase 1; both call `arriveAndDeregister()` **in phase 1**, avoiding a double-arrival in phase 0. With no registered parties left, the default Phaser terminates. Hence `normal.allDeregistered=true`.

### 12.2. Explaining the `timeout.*` group

`Phaser(2)` initially has 2 unarrived parties. One `arrive()` leaves 1 unarrived, and the second arrival never occurs. The timed wait is guaranteed to throw `TimeoutException` after the 80 ms demo deadline; state remains phase 0, registered=2, and unarrived=1. After `forceTermination`, the wait immediately returns a negative number. **Registered count remains 2** because `forceTermination` does not auto-deregister.

### 12.3. Explaining the `interrupt.*` group

The worker arrived before main called `interrupt()`. `awaitAdvanceInterruptibly(phase)` throws `InterruptedException` without altering phase/arrivals. When catching the exception, the interrupted flag had been cleared; the worker calls `Thread.currentThread().interrupt()` to restore it. Hence output reports `interrupt.clearedInCatch=true` and `interrupt.flagRestored=true`.

No second party arrives in this scenario. The demo calls `forceTermination` in `finally` for cleanup rather than leaving the barrier waiting forever.

### 12.4. Explaining the `uninterruptible.*` group

The worker calls `awaitAdvance(phase)`, while main sends an interrupt and then performs the missing arrival so the phase advances. The worker **does not throw `InterruptedException`**, sees phase 1, and retains the interrupted flag. This contrasts with the interruptible overload; it does not mean the interrupt signal was "completely discarded".

### 12.5. Explaining the `advanced.*` group

The Phaser has only one party, so `phaser.arrive()` immediately advances the phase from 0 to 1. Afterward a timed wait with `old=0` and `timeout=0` still returns **phase 1** instantly. The caller deregisters **in phase 1** so the Phaser ends cleanly.

### 12.6. What was verified and what was not?

Verified that the Java 17+ program **compiles and runs successfully** on a real JDK. The demo uses no I/O, requires no network, modifies no user data, and does not rely on thread sleep. It does not prove every scheduler/OS runs at the same speed; deadlines may need raising in slow or CPU-saturated CI environments. The semantic differences come from the Javadoc, not benchmarks.

## 13. Owned error handling, cancellation, and termination flow

Phaser can be used in a multi-round service. A policy is needed when a party is interrupted or times out:

```text
Party performs work for phase N
             |
        phase = arrive()
             |
    awaitAdvanceInterruptibly(phase, deadline)
             |
       +-----+----------------------+------------------+
       |                            |                  |
  phase changed               Interrupted          Timed out
       |                            |                  |
 Check negative?                restore flag       log deadline
   |         |                       |                  |
 <0       >=0                  notify coordinator  notify coordinator
   |         |                       |                  |
 terminated  next phase        stop/cancel policy  retry/abort policy
       |
 coordinator determines if job aborts
       |
 notify other work + forceTermination if appropriate
       |
 confirm worker bodies/resources quiescent
       |
 close owned resources, report failure
```

**Do not `forceTerminate` a Phaser shared across different requests just because a single request hit its own deadline.** The coordinator decides system-wide impact. In isolated jobs, if one participant cannot continue, `forceTermination` can be the right choice so other parties do not wait forever.

### 13.1. Do not automatically retry arrive in the same phase after timeout

If you already called `arrive()` in phase N and timed out, retrying a **wait** call with the same phase can be valid when policy permits, since waiting adds no arrival. Never call `arrive()` a second time. If the whole job aborted, terminate cleanly and start a fresh lifecycle.

### 13.2. Do not double deregister

`arriveAndDeregister()` both arrives and removes registration; calling it twice under the same protocol or after `arrive()` in the same phase corrupts counters. Code using `finally` must know which phase the party is in and whether it already arrived, never calling deregister unconditionally.

### 13.3. Waiting for a thread to leave Phaser vs. stopping its body

`forceTermination` wakes **Phaser waits**. It does not interrupt a thread busy on CPU, waiting on external I/O, or waiting on another lock. To truly stop a job, use cooperative cancellation flags, close job-owned resources, or send appropriate signals and then **join/await** worker bodies.

### 13.4. Cleanup after InterruptedException

If a thread catches `InterruptedException`, the code must make a decision:
- If stopping: restore the interrupt flag, notify the coordinator, and proceed to cleanup.
- If policy deliberately ignores and continues: do so only by explicit design, never swallowing the signal indefinitely.
- If holding resources: avoid closing them before other workers finish using those resources.

## 14. Common mistakes and fixes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Using `arriveAndAwaitAdvance()` expecting `InterruptedException` | Method is uninterruptible | Separate `arrive` + `awaitAdvanceInterruptibly` |
| Expecting `arriveAndAwaitAdvance(timeout)` to exist | No such overload | Use timed `awaitAdvanceInterruptibly` |
| Calling `awaitAdvanceInterruptibly` without arriving despite being a party | Barrier still awaits its own arrival | `arrive` first then use returned phase |
| Observer calling `arrive` itself | Corrupts party count | Observer only calls `getPhase` + wait |
| Calling `arrive` twice in the same phase | Double-arrival, corrupts counters | One arrival / one party / one phase |
| Timing out then calling `arriveAndDeregister` right after `arrive` | Deregister also records arrival | Choose coordinator recovery or deregister next phase |
| Thinking `TimeoutException` auto-deregisters | Does not alter Phaser state | Build explicit recovery policy |
| Thinking `InterruptedException` force-terminates Phaser | Does not auto-terminate | Owner decides `forceTermination` |
| Swallowing `InterruptedException` | Loses stop request, waits forever | Restore flag, propagate/clean up |
| Not checking `nextPhase<0` | Termination mistaken for success | Handle negative state |
| Checking only `timeout=0` to predict outcome | Phase may already have advanced | Compare current phase with argument |
| Calling `forceTermination` inside a shared helper | Stops a Phaser used by many parties | Only owner/coordinator decides |
| Thinking `forceTermination` reduces registered parties to 0 | Contract keeps counts unchanged | Do not use post-terminate counts as cleanup signals |
| Thinking `forceTermination` stops CPU tasks | Only wakes Phaser waits | Cooperative stop/worker join |
| Creating a party and forgetting arrival | Others can hang | Register at right time, ensure arrival/cancel policy |
| Relying on `getUnarrivedParties` for protocol after termination | Snapshot meaningless after termination | Use `isTerminated` and business state |
| Hardcoding phase always increments by 1 | Races/multiple phases or wraparound possible | Compare properly against observed phase |
| Calling `register` on a terminated Phaser expecting reuse | Register cannot revive a terminated phaser | Create a new Phaser for a new lifecycle |
| Using `Thread.sleep` to test interrupts | Flaky tests | Latches, deadlines, and signals |
| Letting workers wait in an undersized pool | Starvation if workers wait on each other | Control blocked parties and pool parallelism |

## 15. Minimal test matrix

| Test | Setup | Assertion |
| --- | --- | --- |
| Normal phase | 2 parties, all arrivals | `awaitAdvanceInterruptibly` returns new phase |
| Interrupted worker | 2 parties, 1 unarrived left | `InterruptedException` and phase unchanged |
| Timed wait expires | 2 parties, only 1 arrival | `TimeoutException`, party counts unchanged |
| Force termination | Last party never arrives | `isTerminated=true`, next wait returns negative |
| Uninterruptible | `awaitAdvance` + `interrupt` | Keeps waiting for phase advance, flag preserved |
| Stale phase | One party already advanced | Timed await returns immediately even with timeout 0 |
| Party registered then forgotten | No coordinator recovery | Barrier risks hanging |
| Observer wait | No register/arrive | Does not alter registered/arrived |
| Double arrival same phase | Caller invokes two arrival methods | Must be prevented by protocol, not tested on shared data |
| Normal deregistration | Each party leaves in valid phase | Registered parties drop to 0, default termination |
| Overlapping interrupt/timeout | Two events close together | Test accepts race unless explicitly sequenced |
| Shared Phaser | One party times out | Only coordinator applies global abort |

Tests use **bounded latches**, `Thread.join`, or verified phase counters. Never write tests depending on "the worker always runs after 50 ms".

## 16. FAQ

**1. Does `awaitAdvanceInterruptibly` call `arrive()` automatically?**  
No. It only waits for a phase differing from the passed `phase`. If the caller is a registered party, it must normally call `arrive()` once before waiting.

**2. Why pass `phase` from `arrive()`?**  
That value is the phase in which the arrival was recorded, avoiding waiting on the wrong phase when other threads advance the barrier concurrently.

**3. Does `awaitAdvanceInterruptibly(phase)` have a timeout?**  
No. Use the overload taking `long timeout, TimeUnit unit` when a deadline is needed.

**4. Does `awaitAdvanceInterruptibly(phase, timeout, unit)` return a success boolean?**  
No. It returns an **int phase**, or throws a checked exception; a negative number signals termination.

**5. When a thread is interrupted, does the Phaser auto-terminate?**  
No. `InterruptedException` does not change Phaser state.

**6. Does timeout automatically reduce party counts?**  
No. Registration and arrival counts stay unchanged unless modified by other parties.

**7. I already called `arrive()`; after timeout should I call `arriveAndDeregister()` immediately?**  
Not if still in the same phase: it causes double-arrival. Use coordinator policy, force termination if aborting the batch, or deregister in a later phase.

**8. Does `awaitAdvance(phase)` throw `InterruptedException`?**  
No. Per documentation, it keeps waiting even if the thread is interrupted.

**9. Can `arriveAndAwaitAdvance()` be used for a timed barrier?**  
Not directly. Separate `arrive` and timed `awaitAdvanceInterruptibly`.

**10. What if the phase already changed before I call timed wait?**  
The method returns the new phase immediately, even with `timeout=0`.

**11. Does `forceTermination` interrupt worker threads?**  
No. It terminates the Phaser and unblocks Phaser waits; the application must manage worker cancellation separately.

**12. Can you call `register` on a terminated Phaser to reopen it?**  
No. Create a new Phaser if another lifecycle is needed.

**13. What does `getPhase() < 0` mean?**  
The Phaser is terminated. Do not treat a negative number as a normal successful phase.

**14. Why do tests use `CountDownLatch` when studying Phaser?**  
Latches only control test timing to verify interrupt/timeout reliably; the subject being studied remains `Phaser.awaitAdvanceInterruptibly`.

**15. Can an observer use timed wait without registering as a party?**  
Yes. The observer takes a `getPhase` snapshot and waits for change, without calling arrival or deregister.

**16. If only one party times out in a shared system, can it call `forceTermination`?**  
Only when decided by the system's coordinator/owner. A helper should not stop all parties for its own timeout.

## 17. Code review checklist

- [ ] Identify which scope owns the Phaser and who is allowed to `forceTerminate`.
- [ ] Registered parties have exact counts and are registered before they need to be awaited.
- [ ] Distinguish `arrive` from `awaitAdvance`.
- [ ] If interruptible waiting is desired, use `awaitAdvanceInterruptibly`.
- [ ] If a deadline is desired, use the overload with `timeout` and `TimeUnit`.
- [ ] Use the arrival phase returned by `arrive()` when the caller is a party.
- [ ] No double-arrive within the same phase.
- [ ] Never call `arriveAndDeregister` after an `arrive` in the same phase.
- [ ] Catch `InterruptedException`, restore the flag, and apply the cleanup policy.
- [ ] Catch `TimeoutException` and notify the coordinator.
- [ ] Never assume timeout/interrupt auto-deregistered or terminated.
- [ ] Upon returning from await, check for negative value / `isTerminated`.
- [ ] Never treat `getUnarrivedParties` snapshot as meaningful after termination.
- [ ] Never confuse interrupting the waiting thread with interrupting/canceling all tasks.
- [ ] Never call global `forceTermination` from a component that does not own the Phaser.
- [ ] On abort, wake waiters and separately request worker bodies to stop.
- [ ] Wait for quiescence before closing shared resources.
- [ ] Do not block inside an undersized pool preventing parties from making progress.
- [ ] Test normal, timeout, interrupt, noninterruptible, already advanced, and termination.
- [ ] Tests have deadlines and do not rely on `Thread.sleep` timing.
- [ ] Java code/stdout compiled and verified on an appropriate JDK.

## 18. Conclusion and official documentation

For **Phaser — Interruptible or timed waiting**, safe usage in Java 17+ is:

1. A party that finishes its work for the current phase calls **`arrive()` once**.
2. Take the returned phase to use with `awaitAdvanceInterruptibly(phase)` or `awaitAdvanceInterruptibly(phase, timeout, TimeUnit)`.
3. Separately classify **normal phase advance**, **phaser terminated**, **`InterruptedException`**, and **`TimeoutException`**.
4. Remember that exceptions while waiting **do not change party counts or arrival counts**.
5. If aborting is required, the coordinator can call `forceTermination` while managing cancellation and cleanup of actual work.
6. Never deregister or arrive a second time in the same phase; never release shared resources before worker bodies finish safely.

This is a Java 7 API that remains valuable and maintained in Java 17+.

### Official Java SE 17 documentation

- [Oracle `Phaser`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): phases, arrival/wait separation, interruptible/timed waits, termination, and party lifecycle.
- [Oracle `InterruptedException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/InterruptedException.html): signal when a thread is interrupted while waiting.
- [Oracle `TimeoutException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeoutException.html): checked exception when an operation times out.
- [Oracle `TimeUnit`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): units for timeouts and duration conversion.
- [Oracle `CountDownLatch`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): deterministic timing coordination in tests across threads.
- [Oracle `ForkJoinPool`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): caveats when many parties block in a worker pool.
