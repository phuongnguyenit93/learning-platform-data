# Java 7 — Phaser: Waiting for a Phase Change with awaitAdvance

## 1. Goal, context, and the most important takeaway

`java.util.concurrent.Phaser` was introduced in **Java 7** and remains the current multi-phase synchronizer on **Java 17+**. It coordinates participants (*registered parties*) across rounds/phases. When all parties required to arrive in a phase have arrived, the phaser can **advance** to the next phase and release waiting threads.

**Direct topic of this lesson:** "Waiting for a phase change with `awaitAdvance`", under the parent topic "Phaser".

Core method:

```java
int nextPhase = phaser.awaitAdvance(phase);
```

This is an **illustrative snippet**: `phaser` must be a valid `Phaser` instance and `phase` is the phase number you want to observe.

**Core point:** `awaitAdvance(phase)` **does not call `arrive()` on your behalf, does not automatically register a party, does not advance the phase itself, and does not independently wait "until a phase with a larger number"**. It waits until **the current phase differs from the passed `phase` value**. If it already differs or the phaser has terminated, it returns immediately.

After this lesson, you will be able to:

1. Understand `getPhase()`, registered parties, and unarrived parties.
2. Distinguish `arrive()`, `arriveAndAwaitAdvance()`, `arriveAndDeregister()`, and `awaitAdvance(int)`.
3. Use `awaitAdvance` so an **unregistered observer** can wait for a phase transition event.
4. Separate **reporting arrival** (`arrive`) from **waiting for the round to complete** (`awaitAdvance`).
5. Avoid capturing the wrong phase, waiting an extra round, or waiting forever due to missing arrivals.
6. Handle interrupts, timeouts, forced termination, and negative phases with proper semantics.
7. Use `awaitAdvanceInterruptibly` when cancellation/deadlines are needed.
8. Know that timeout/interrupt while waiting **does not automatically change phaser state**.
9. Respect party registration/deregistration and avoid counting a party as "arrived" twice in the same phase.
10. Understand the memory-consistency guarantee when one thread writes data before arrival and another observes after phase advance.
11. Write tests independent of random thread scheduling.
12. Work with Java 17+ using 15 standalone programs with code, compilation commands, and verified stdout.

## 2. What is Phaser, and what does "phase" mean?

`Phaser` tracks a **synchronization generation/round** called `phase`. Initially the phase is usually **0**. Whenever all **unarrived registered parties** of the current phase complete their arrivals, the phaser advances to the next phase, runs `onAdvance` (if any), and appropriate observers/waiters can proceed.

Three-party example:

```text
                        PHASE 0
         Party A             Party B             Party C
       arrive()            arrive()            arrive()
            \                  |                  /
             \                 |                 /
              +-------- all arrivals -----------+
                               |
                       onAdvance(0,...)
                               |
                         PHASE 1
                               |
                 awaiting phase 0 is released
```

**Only when enough valid arrivals occur** does the phaser advance on its own. A thread calling `awaitAdvance(0)` only observes and waits; it **is not counted as an arrival**.

### 2.1. Values to observe

| API | Meaning |
| --- | --- |
| `getPhase()` | Current phase, or a negative number when terminated |
| `getRegisteredParties()` | Number of registered parties |
| `getArrivedParties()` | Number of parties arrived in the current phase |
| `getUnarrivedParties()` | Number of parties still needing to arrive in the current phase |
| `isTerminated()` | Whether the phaser has terminated |
| `register()` | Adds one party to the phaser |
| `bulkRegister(n)` | Adds multiple parties |
| `arrive()` | Records one arrival, **does not wait** |
| `arriveAndDeregister()` | Records arrival and removes party registration |
| `arriveAndAwaitAdvance()` | Records arrival and waits for phase change |
| `awaitAdvance(phase)` | Waits/observes phase change, **no arrival** |

Measurements are **snapshots** that can change immediately when other threads register/arrive/deregister; do not use them as a synchronization mechanism in place of Phaser itself.

### 2.2. Registered party is not synonymous with thread ID

`Phaser` manages **registration counts**. It does not bind each party to a thread identity or verify that every `arrive()` call comes from a thread that registered. Therefore the programmer must ensure each logical party:

- Is registered at the right time.
- Arrives **exactly once in each phase** it participates in.
- Deregisters per design when stopping participation.
- Does not create "phantom" registrations or double-arrive causing premature phase advances.

An observer calling only `awaitAdvance` may **skip registration**; conversely, a registered party that only awaits without arriving can stall the entire system.

## 3. Signature and semantics of awaitAdvance(int)

Java 17 provides:

```java
public int awaitAdvance(int phase)
```

This is an **API signature**, not a standalone program.

The method **waits until the current phase differs from the argument** or the phaser has terminated. Specifically:

| Situation at call time | Behavior |
| --- | --- |
| `getPhase() == phase` and phaser not terminated | May block until phase advances/terminates |
| `getPhase() != phase` | Returns current phase immediately |
| `phase < 0` | Immediately returns **the negative argument itself** |
| Phaser already terminated and `phase >= 0` | Immediately returns current **negative** phase |
| Thread interrupted while waiting | **Continues waiting**; does not throw `InterruptedException` |
| Waiting thread is not a registered party | **Valid**; waiter does not alter party counts |

**Return value:** the new/current phase after change, or a negative number if terminated (or the negative argument if the caller passed a negative number). Do not assume the result always equals `phase + 1`: the phaser may advance multiple phases before the waiter runs again, may have terminated, or the argument may have differed from the start.

### 3.1. awaitAdvance is not "await target phase"

`awaitAdvance(99)` when the phaser is at phase 1 **returns 1 immediately**, without waiting until phase 99, because `1 != 99`.

If you want to reach a target phase number, you must **loop with your own condition**, handling termination, rollover, and progress guarantees. Do not turn this method into `waitUntilPhase(target)` by passing a target number directly.

### 3.2. Negative phase is a termination signal

On Java 17, `getPhase()` becomes negative after termination. For `awaitAdvance(-7)`, the contract immediately returns **-7**. Thus general-purpose code should check:

```java
int next = phaser.awaitAdvance(previous);
if (next < 0) {
    // Phaser terminated, or caller passed negative argument.
    // Stop using this phase as a successful advance.
}
```

This is an **illustrative snippet**; `phaser` must exist. A negative return state **is not** "a new phase that just completed successfully".

## 4. Waiting for change does not advance the phase by itself

A fundamental mistake:

```java
Phaser phaser = new Phaser(1);
int phase = phaser.getPhase();
phaser.awaitAdvance(phase); // Nobody arrives -> can wait forever.
```

This is an **illustrative snippet that can wait indefinitely**; do not run it as a test program. A registered party is waiting for **itself** to arrive, yet `awaitAdvance` does not arrive. Without another party calling arrive for that registration, the phaser never advances.

The fix depends on ownership:

**You are a registered party and need to wait after arriving:**

```java
int arrivalPhase = phaser.arrive();
int next = phaser.awaitAdvance(arrivalPhase);
```

**You are an observer, not a party:**

```java
int observedPhase = phaser.getPhase();
int next = phaser.awaitAdvance(observedPhase);
// Another registered party is responsible for arriving.
```

In both cases, there must be an actual execution path that produces enough arrivals. Progress is never guaranteed by an await call alone.

## 5. Comparing three forms of arrival and waiting

| Call | Records arrival? | Waits for phase change? | Decrements registered parties? |
| --- | --- | --- | --- |
| `arrive()` | Yes | No | No |
| `awaitAdvance(phase)` | No | Yes if current phase matches | No |
| `arriveAndAwaitAdvance()` | Yes | Yes | No |
| `arriveAndDeregister()` | Yes | No | Yes |
| `awaitAdvance(arrive())` | Yes, in `arrive()` | Yes, in `awaitAdvance` | No |
| `awaitAdvance(arriveAndDeregister())` | Yes, in deregistration | Yes, in `awaitAdvance` | Yes |

The Javadoc describes `arriveAndAwaitAdvance()` as having the same effect as `awaitAdvance(arrive())`. When you want a **timeout or interruptible wait**, you can separate `arrive()` and `awaitAdvanceInterruptibly(...)`.

### 5.1. Why is separating arrive and await useful?

You can finish your own work and record arrival first, then perform phase-independent work, and finally wait:

```java
int old = phaser.arrive();
doIndependentWork();
int next = phaser.awaitAdvance(old);
```

This is **pseudocode**: `doIndependentWork` must be defined by the application. The prerequisite is that the independent work does not need the next phase's data and does not wrongly mutate registration/arrival.

### 5.2. Save the phase returned by arrive

**Recommended:**

```java
int phase = phaser.arrive();
int next = phaser.awaitAdvance(phase);
```

**Error-prone:**

```java
phaser.arrive();
int phase = phaser.getPhase();
int next = phaser.awaitAdvance(phase);
```

If `arrive()` happened to be the final arrival, it may **have already transitioned to the next phase** before `getPhase()`. In that case the buggy snippet waits for **one more phase**, potentially hanging if there are no arrivals in the next round.

`arrive()` returns **the phase of the arrival**; save it rather than re-reading the phase to guess.

## 6. Program A — ObserverAwaitDemo.java

This is a minimal example of an **unregistered observer** waiting for a phase change. Only the main thread owns the phaser registration; the executor worker waits in the observer role.

Save the file **`ObserverAwaitDemo.java`**:

```java
import java.util.concurrent.*;

public final class ObserverAwaitDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        CountDownLatch ready = new CountDownLatch(1);

        try {
            Future<Integer> observer = executor.submit(() -> {
                int phase = phaser.getPhase();
                ready.countDown();
                return phaser.awaitAdvance(phase);
            });

            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError("not ready");

            int parties = phaser.getRegisteredParties();
            int arrival = phaser.arrive();
            int advanced = observer.get(5, TimeUnit.SECONDS);

            System.out.println("arrivalPhase=" + arrival);
            System.out.println("observerPhase=" + advanced);
            System.out.println("registeredParties=" + parties);
            System.out.println("phaseNow=" + phaser.getPhase());
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException("executor");
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ObserverAwaitDemo.java
java ObserverAwaitDemo
```

**Verified stdout:**

```text
arrivalPhase=0
observerPhase=1
registeredParties=1
phaseNow=1
```

### 6.1. Explanation

- `new Phaser(1)` registers **one party** — main.
- The observer calls `getPhase()` to obtain 0, signals it captured the phase, and waits on `awaitAdvance(0)`.
- `ready` prevents main from arriving **before the observer reads the phase**, avoiding a test race.
- Main calls `arrive()`, which is the final arrival, so the phase transitions from 0 to 1.
- The observer returns 1. `registeredParties` remains 1, because **`awaitAdvance` does not register**.
- `forceTermination()` in `finally` is cleanup so that if an error occurs, the waiter is not left stuck.

### 6.2. Why not use Thread.sleep for timing?

Sleeping for tens of milliseconds does not guarantee the observer has begun observing; on a slow or overloaded machine, it might not have run yet. `CountDownLatch ready` expresses the **event** that the observer captured the phase, which is more reliable than guessing time.

## 7. Splitting arrive and awaitAdvance for a registered party

With `new Phaser(2)`, each phase requires **two arrivals**.

```text
Registered party A                   Registered party B
        |                                    |
  old = arrive()                             |
        |                                    |
 awaitAdvance(old) ------------- waiting     |
                                             |
                                         arrive()
                                             |
                                      phase 0 -> phase 1
                                             |
           <---------- waiter returns phase 1
```

`awaitAdvance(old)` does not count the second arrival itself; that is party B's responsibility.

## 8. Program B — SplitArrivalDemo.java

```java
import java.util.concurrent.*;

public final class SplitArrivalDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(2);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        CountDownLatch arrived = new CountDownLatch(1);

        try {
            Future<Integer> waiting = executor.submit(() -> {
                int phase = phaser.arrive();
                arrived.countDown();
                return phaser.awaitAdvance(phase);
            });

            if (!arrived.await(5, TimeUnit.SECONDS))
                throw new AssertionError("missing arrival");

            int unarrived = phaser.getUnarrivedParties();
            int mainArrival = phaser.arrive();
            int after = waiting.get(5, TimeUnit.SECONDS);

            System.out.println("remainingBeforeMain=" +
                    unarrived);
            System.out.println("mainArrivalPhase=" +
                    mainArrival);
            System.out.println("waiterContinuedAt=" + after);
            System.out.println("registeredParties=" +
                    phaser.getRegisteredParties());
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SplitArrivalDemo.java
java SplitArrivalDemo
```

**Verified stdout:**

```text
remainingBeforeMain=1
mainArrivalPhase=0
waiterContinuedAt=1
registeredParties=2
```

Takeaway: the worker called `arrive()`, which wasn't enough because registered parties is still 2. Main must arrive to complete the phase. Afterward the waiter returns phase 1. Neither party deregistered, so registered remains 2 for the next phase.

## 9. Fast path: if phase already differs, no waiting occurs

`awaitAdvance` is a **phase comparison at the moment of the call**, not a forced blocking signal. If the phase has already advanced, it returns immediately.

### 9.1. Program C — PhaseFastPathDemo.java

```java
import java.util.concurrent.*;

public final class PhaseFastPathDemo {
    public static void main(String[] args) {
        Phaser phaser = new Phaser(1);

        int captured = phaser.getPhase();
        int arrival = phaser.arrive();
        int alreadyAdvanced = phaser.awaitAdvance(captured);
        int mismatched = phaser.awaitAdvance(99);
        int negativeArgument = phaser.awaitAdvance(-7);

        System.out.println("captured=" + captured);
        System.out.println("arrival=" + arrival);
        System.out.println("alreadyAdvanced=" + alreadyAdvanced);
        System.out.println("differentArgumentReturned=" +
                mismatched);
        System.out.println("negativeArgumentReturned=" +
                negativeArgument);
        phaser.forceTermination();
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PhaseFastPathDemo.java
java PhaseFastPathDemo
```

**Verified stdout:**

```text
captured=0
arrival=0
alreadyAdvanced=1
differentArgumentReturned=1
negativeArgumentReturned=-7
```

### 9.2. Analysis

- `arrive()` on a 1-party phaser immediately advances phase 0 → 1.
- `awaitAdvance(captured=0)` sees current phase 1 and immediately returns 1.
- `awaitAdvance(99)` sees current phase 1 differs from 99 and also immediately returns **1**, without waiting for phase 99.
- `awaitAdvance(-7)` immediately returns **the argument -7 itself**, even when the phaser has not terminated.

Therefore **never automatically assume a negative result came from `forceTermination`** if the code passed a negative argument earlier.

## 10. Common mistake: capturing phase too late

Suppose you call `arrive()` on a phaser with only one unarrived party left. Your arrival may be the final arrival; the phase has changed. If you continue with:

```java
phaser.arrive();
int now = phaser.getPhase();
phaser.awaitAdvance(now);
```

then `awaitAdvance(now)` waits for **the new phase** (not the arrived phase you intended to synchronize on). If nobody arrives in the next round, the thread can wait forever.

### 10.1. Program D — CapturedPhaseDemo.java

We use the timed overload to **demonstrate the bug without creating an infinitely hanging test**.

```java
import java.util.concurrent.*;

public final class CapturedPhaseDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);

        int before = phaser.getPhase();
        phaser.arrive();

        int correct = phaser.awaitAdvance(before);

        boolean lateWaitTimedOut = false;
        try {
            phaser.awaitAdvanceInterruptibly(
                    phaser.getPhase(), 40,
                    TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            lateWaitTimedOut = true;
        } finally {
            phaser.forceTermination();
        }

        System.out.println("correctCaptureReturned=" + correct);
        System.out.println("lateCaptureTimedOut=" +
                lateWaitTimedOut);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CapturedPhaseDemo.java
java CapturedPhaseDemo
```

**Verified stdout:**

```text
correctCaptureReturned=1
lateCaptureTimedOut=true
```

**Why?** `before=0` was captured before arrival; after arrival the phase is 1, so `awaitAdvance(before)` returns 1. Meanwhile the call using `getPhase()` after arrival gets 1 and waits for phase 2; with no further arrivals, the timed wait expires.

**Rule:** When a party is responsible for arriving, use **the return value of `arrive()`**. When only observing, capture `getPhase()` **before the event of interest**.

## 11. awaitAdvance is an uninterruptible wait

An important difference between:

- `awaitAdvance(int)` — **does not throw `InterruptedException`**, keeps waiting even if the thread is interrupted.
- `awaitAdvanceInterruptibly(int)` — **throws `InterruptedException`** when the thread is interrupted while waiting.

With plain `awaitAdvance`, Java preserves the thread's interrupted status so subsequent code still sees the signal. This is **not** a reason to ignore cancellation forever: to stop a waiter in a workflow, you may need the timed/interruptible variant or `forceTermination` per policy.

### 11.1. Do not use Thread.interrupt to "unblock" awaitAdvance

The following can keep waiting:

```java
waiter.interrupt();
// waiter is in phaser.awaitAdvance(oldPhase);
// Interrupt alone does not cause awaitAdvance to exit.
```

This is an illustrative snippet. Without arrivals or termination, the waiter does not leave await merely from an interrupt.

## 12. Program E — InterruptPreservingDemo.java

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class InterruptPreservingDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        CountDownLatch ready = new CountDownLatch(1);
        AtomicInteger advanced = new AtomicInteger(-99);
        AtomicBoolean preserved = new AtomicBoolean();

        Thread waiter = new Thread(() -> {
            int phase = phaser.getPhase();
            ready.countDown();
            int next = phaser.awaitAdvance(phase);
            advanced.set(next);
            preserved.set(Thread.currentThread().isInterrupted());
        }, "await-waiter");

        try {
            waiter.start();
            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError("not ready");

            waiter.interrupt();
            waiter.join(80);
            boolean stillWaiting = waiter.isAlive();

            phaser.arrive();
            waiter.join(5000);

            if (waiter.isAlive())
                throw new IllegalStateException("still waiting");

            System.out.println("stillWaitingAfterInterrupt=" +
                    stillWaiting);
            System.out.println("advancedPhase=" +
                    advanced.get());
            System.out.println("interruptFlagPreserved=" +
                    preserved.get());
        } finally {
            phaser.forceTermination();
            waiter.join(5000);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InterruptPreservingDemo.java
java InterruptPreservingDemo
```

**Verified stdout:**

```text
stillWaitingAfterInterrupt=true
advancedPhase=1
interruptFlagPreserved=true
```

### 12.1. Why is the waiter still alive when interrupted?

The phaser had not transitioned phases; `awaitAdvance` does not exit solely due to interrupt. Main verified the thread was still waiting before any arrival, then called `arrive()`, releasing the waiter at phase 1.

### 12.2. Why check with isInterrupted instead of Thread.interrupted?

`Thread.currentThread().isInterrupted()` **does not clear the interrupt flag**, making it suitable for checking preserved state. `Thread.interrupted()` is a static method that **reads and clears the flag**, which could break checks if inspected again afterward.

### 12.3. Avoid production designs relying on join(80ms) milestones

`80ms` here only helps observe the pre-arrival state; algorithm correctness comes from the **ready latch** and ordered arrival. Do not use this timing as a scheduling SLA, and do not use sleep to decide when data is ready.

## 13. awaitAdvanceInterruptibly: when you need to react to interrupts

The method:

```java
int next = phaser.awaitAdvanceInterruptibly(phase);
```

can throw `InterruptedException`. This is an illustrative snippet; the caller must catch/declare throws appropriately.

**Important:** the Java 17 Javadoc specifies that exceptions encountered during interruptible or timed waits **do not change phaser state**. The wait method does not auto-arrive/deregister; if a business task stops participating, the application must have a **recovery protocol**.

### 13.1. InterruptedException does not automatically "remove a party"

If a phaser has an unarrived registered party, interrupting the waiting thread neither decrements `getRegisteredParties()` nor resets `getUnarrivedParties()` to 0. Other waiters may keep waiting. If the whole workflow cannot continue, the owner can usually call `forceTermination()` to prevent hanging.

### 13.2. What if a party already arrived and then times out or gets interrupted?

If a party called `arrive()` in phase 0 and then `awaitAdvanceInterruptibly(0)` is interrupted, **its arrival remains recorded**. Never carelessly call `arriveAndDeregister()` again in the same phase for "cleanup", as that could count a second arrival and advance the phase erroneously. Use a well-designed cancellation/recovery mechanism and consider `forceTermination` if the whole synchronization must stop.

`Phaser` manages *counts* without binding identity to parties, so double-arrival bugs sometimes do not throw immediately yet still break logic.

## 14. Program F — InterruptibleDemo.java

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class InterruptibleDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        CountDownLatch ready = new CountDownLatch(1);
        AtomicBoolean threw = new AtomicBoolean();

        Thread waiter = new Thread(() -> {
            int phase = phaser.getPhase();
            ready.countDown();
            try {
                phaser.awaitAdvanceInterruptibly(phase);
            } catch (InterruptedException e) {
                threw.set(true);
            }
        });

        try {
            waiter.start();
            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError();

            waiter.interrupt();
            waiter.join(5000);
            if (waiter.isAlive())
                throw new IllegalStateException("not interrupted");

            System.out.println("interruptCaught=" +
                    threw.get());
            System.out.println("phaseUnchanged=" +
                    (phaser.getPhase() == 0));
            System.out.println("unarrivedParties=" +
                    phaser.getUnarrivedParties());
        } finally {
            phaser.forceTermination();
            waiter.join(5000);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InterruptibleDemo.java
java InterruptibleDemo
```

**Verified stdout:**

```text
interruptCaught=true
phaseUnchanged=true
unarrivedParties=1
```

The waiter was unregistered, only waiting on phase 0. When interrupted, it caught `InterruptedException` and exited waiting. The phaser stayed at phase 0 and still had one unarrived party. This distinction is the foundation of safe cancellation design.

## 15. Timeouts: awaitAdvanceInterruptibly(phase, timeout, unit)

On Java 17, the timed method:

```java
int next = phaser.awaitAdvanceInterruptibly(
        oldPhase, 5, TimeUnit.SECONDS);
```

can throw:

- `InterruptedException` if the thread is interrupted while waiting.
- `TimeoutException` if the phase change is not observed before the deadline.
- Returns the current phase if it differs from the argument or the phaser terminated.

**There is no uninterruptible `awaitAdvance(phase,timeout,unit)`** with that name. The timed version belongs to `awaitAdvanceInterruptibly`.

### 15.1. Timeout does not advance the phase on its own

`TimeoutException` only means the waiter **did not observe a phase advance within the deadline**. It does not deregister, cancel arrivals, reset the phaser, or roll back tasks.

### 15.2. Avoid waits without deadlines at application boundaries

For services/APIs requiring deadlines, use timed waits and a recovery policy instead of unbounded `awaitAdvance`. If a timeout indicates a registered party has died or cannot arrive, decide:

1. Can a valid replacement party recover/register?
2. Should other parties stop?
3. Is `forceTermination` needed?
4. Have any arrivals already been recorded?
5. Could the current phase's data be left incomplete?

**Never automatically call a fake `arrive()` for a lost party** without an explicit protocol. Waking waiters by forcing an invalid phase advance is more dangerous than failing cleanly.

## 16. Program G — TimedObserverDemo.java

```java
import java.util.concurrent.*;

public final class TimedObserverDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        boolean timedOut = false;
        int before = phaser.getPhase();

        try {
            phaser.awaitAdvanceInterruptibly(
                    before, 40, TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            timedOut = true;
        }

        System.out.println("timedOut=" + timedOut);
        System.out.println("phaseUnchanged=" +
                (phaser.getPhase() == before));
        System.out.println("registeredParties=" +
                phaser.getRegisteredParties());
        System.out.println("unarrivedParties=" +
                phaser.getUnarrivedParties());

        phaser.forceTermination();
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TimedObserverDemo.java
java TimedObserverDemo
```

**Verified stdout:**

```text
timedOut=true
phaseUnchanged=true
registeredParties=1
unarrivedParties=1
```

No task arrived, so the timer expired. The phaser remained at phase 0, 1 registered party, and 1 unarrived party. **Timeout does not rebalance arrivals.**

In production, the 40ms timeout here is just for testing. Choose deadlines based on business requirements, executor load, and runtime environment.

## 17. Termination: completely different from a successful phase advance

A phaser can terminate via:

1. `onAdvance(...)` returning `true` at a phase transition.
2. Calling `forceTermination()` for an emergency stop / releasing waiters.
3. Default `onAdvance` returning true when `registeredParties==0` due to the **last deregistration**.

Once terminated:

- `isTerminated()==true`.
- `getPhase()` is negative.
- Wait methods (including `awaitAdvance`) **stop blocking**.
- Callers must check for negative values and stop treating the outcome as "next phase succeeded".
- `register()`/`bulkRegister()` do not restart a terminated phaser.
- To start a new synchronization run, normally create **a new Phaser**.

### 17.1. forceTermination is not equivalent to all parties arriving

`forceTermination()` signals a stop; it **does not** prove every party finished its work and arrived. It keeps registered-party counts intact, simply transitioning state to terminated and releasing waiters.

If an observer waiting on phase 0 gets force-terminated, it receives a negative number. The application must not read intermediate outputs as if phase 0 had been completely processed by all workers.

## 18. Program H — TerminationReleaseDemo.java

```java
import java.util.concurrent.*;

public final class TerminationReleaseDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        CountDownLatch ready = new CountDownLatch(1);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<Integer> waiter = executor.submit(() -> {
                int phase = phaser.getPhase();
                ready.countDown();
                return phaser.awaitAdvance(phase);
            });

            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError();

            phaser.forceTermination();
            int answer = waiter.get(5, TimeUnit.SECONDS);

            System.out.println("terminated=" +
                    phaser.isTerminated());
            System.out.println("awaitReturnedNegative=" +
                    (answer < 0));
            System.out.println("phaseNegative=" +
                    (phaser.getPhase() < 0));
            System.out.println("registeredUnchanged=" +
                    (phaser.getRegisteredParties() == 1));
            System.out.println("negativeArgUnchanged=" +
                    (phaser.awaitAdvance(-17) == -17));
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TerminationReleaseDemo.java
java TerminationReleaseDemo
```

**Verified stdout:**

```text
terminated=true
awaitReturnedNegative=true
phaseNegative=true
registeredUnchanged=true
negativeArgUnchanged=true
```

### 18.1. Why didn't the party count change?

`forceTermination` does not invoke deregistration. Thus `getRegisteredParties()==1` even though the phaser terminated. Do not use `registered-count=0` as the sole indicator of termination.

### 18.2. Why not print the exact negative phase in expected stdout?

Java specifies a negative phase after termination and has internal encoding rules; tests should check **negative** and `isTerminated`. There is no need to couple business logic to a specific negative number beyond the contract. When passed a negative argument, `awaitAdvance` returns that argument back.

## 19. The last deregistration can terminate the phaser automatically

`arriveAndDeregister()` both records an arrival and **decrements the registered party count**. Under default `onAdvance`, when a deregistration drops parties to 0, the phaser **terminates**.

This is an important reason: if an observer still wants to wait for a new phase while all parties deregister simultaneously, the result of `awaitAdvance` can be a **negative phase**, not 1 or 2.

### 19.1. Do not abuse deregister to "skip" a phase

A registered party deregisters only once per its registration lifecycle. If the party already arrived in the same phase, never call `arriveAndDeregister` right after a timeout/interrupt without analyzing unarrived counts and the current stage. Because `Phaser` does not track thread identity, a wrong call can release others too early.

## 20. Program I — LastDeregisterDemo.java

```java
import java.util.concurrent.*;

public final class LastDeregisterDemo {
    public static void main(String[] args) {
        Phaser phaser = new Phaser(2);

        int first = phaser.arriveAndDeregister();
        int left = phaser.getRegisteredParties();
        boolean before = phaser.isTerminated();

        phaser.arriveAndDeregister();

        System.out.println("firstArrivalPhase=" + first);
        System.out.println("remainingAfterFirst=" + left);
        System.out.println("terminatedBeforeLast=" + before);
        System.out.println("terminatedAfterLast=" +
                phaser.isTerminated());
        System.out.println("registeredAfterLast=" +
                phaser.getRegisteredParties());
        System.out.println("awaitAfterTerminationNegative=" +
                (phaser.awaitAdvance(0) < 0));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LastDeregisterDemo.java
java LastDeregisterDemo
```

**Verified stdout:**

```text
firstArrivalPhase=0
remainingAfterFirst=1
terminatedBeforeLast=false
terminatedAfterLast=true
registeredAfterLast=0
awaitAfterTerminationNegative=true
```

Initially one registered party remained. The second deregistration dropped parties to 0, and default `onAdvance` terminated. `awaitAdvance(0)` after termination returns negative immediately.

### 20.1. When you do not want auto-termination after 0 parties

Phaser allows overriding `onAdvance`, e.g., returning `false` so it does not stop merely because there are temporarily no parties. However, that must match the lifecycle. On a phaser with nobody able to arrive and no new registrations, an observer waiting on the phase still won't advance; avoid creating an immortal phaser with no path to progress.

## 21. Unregistered observers: multiple viewers watching one phase

A common design: a set of workers are **registered parties**, while metrics collectors, coordinators, or clients merely **observe** phase changes.

`awaitAdvance` allows observers to read the phase and wait without **increasing registered parties**. This is useful because an observer pausing or leaving should never accidentally block workers from completing a phase.

Example:

```text
Party P1 -------- arrive phase 0 -------+
                                       +---- advance phase 0 -> 1
Party P2 -------------------- arrive ---+

Observer O1  awaitAdvance(0) ------------------> released at 1
Observer O2  awaitAdvance(0) ------------------> released at 1
Observer O3  awaitAdvance(0) ------------------> released at 1

Registered parties remain 2, not 5.
```

**Note:** An unregistered observer can miss a phase if it captures `getPhase()` after the target event. To guarantee no missed **business events**, use an event queue/log with sequence IDs; Phaser is a phase-state synchronizer, **not an event log**.

## 22. Program J — ObserverNotRegisteredDemo.java

```java
import java.util.*;
import java.util.concurrent.*;

public final class ObserverNotRegisteredDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(2);
        ExecutorService executor =
                Executors.newFixedThreadPool(3);
        CountDownLatch ready = new CountDownLatch(3);
        List<Future<Integer>> results = new ArrayList<>();

        try {
            for (int i = 0; i < 3; i++) {
                results.add(executor.submit(() -> {
                    int phase = phaser.getPhase();
                    ready.countDown();
                    return phaser.awaitAdvance(phase);
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError();

            int registered = phaser.getRegisteredParties();

            phaser.arrive();
            int remaining = phaser.getUnarrivedParties();
            phaser.arrive();

            boolean allAtOne = true;
            for (Future<Integer> f : results) {
                allAtOne &=
                        (f.get(5, TimeUnit.SECONDS) == 1);
            }

            System.out.println("observerCount=" + results.size());
            System.out.println("registeredParties=" + registered);
            System.out.println("unarrivedAfterOneArrival=" +
                    remaining);
            System.out.println("allResumedAtOne=" +
                    allAtOne);
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ObserverNotRegisteredDemo.java
java ObserverNotRegisteredDemo
```

**Verified stdout:**

```text
observerCount=3
registeredParties=2
unarrivedAfterOneArrival=1
allResumedAtOne=true
```

There are 3 observer threads yet `registeredParties` stays 2. Once one party arrives, one unarrived party remains. Once the second party arrives, all three observers are released at phase 1.

**Important note:** this example uses the main thread to issue two arrivals representing **two logical registrations** in the test. Phaser does not bind registrations to thread identities; in real applications, each logical party should manage its own arrival once.

## 23. Multiple consecutive phases: must arrive again each round

After phase 0 advances to 1, if registered parties remain N, round 1 requires **N new arrivals**. `arrive` only marks **the current round**; it does not exempt later rounds from arrivals.

Example of a phaser with 3 parties and two rounds:

```text
               ROUND 0                         ROUND 1
  Worker A      arrive(0)                         arrive(1)
  Worker B      arrive(0)                         arrive(1)
  Coordinator   arrive(0)                         arrive(1)

           phase 0 -> 1                       phase 1 -> 2
           all continue                       all continue
```

If one party leaves the system after round 0, it must call `arriveAndDeregister` at the right time; otherwise the remaining parties will wait for an arrival that never comes in the next round.

### 23.1. Do not reuse the old phase for the new round

In a loop, capture the new `phase` from the **current round's** `arrive()` and then call `awaitAdvance(phase)`. If you keep passing 0 once already at phase 1, `awaitAdvance(0)` returns immediately and no longer acts as a round-1 barrier.

## 24. Program K — TwoPhasesDemo.java

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class TwoPhasesDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(3);
        ExecutorService executor =
                Executors.newFixedThreadPool(2);
        AtomicInteger work = new AtomicInteger();
        List<Future<?>> workers = new ArrayList<>();

        try {
            for (int w = 0; w < 2; w++) {
                workers.add(executor.submit(() -> {
                    for (int round = 0; round < 2; round++) {
                        work.incrementAndGet();
                        int old = phaser.arrive();
                        int next = phaser.awaitAdvance(old);
                        if (next < 0)
                            throw new IllegalStateException(
                                    "terminated");
                    }
                }));
            }

            for (int round = 0; round < 2; round++) {
                int old = phaser.arrive();
                int next = phaser.awaitAdvance(old);
                if (next != round + 1)
                    throw new AssertionError(
                            "next phase " + next);
            }

            for (Future<?> f : workers)
                f.get(5, TimeUnit.SECONDS);

            System.out.println("completedWork=" + work.get());
            System.out.println("phaseNow=" + phaser.getPhase());
            System.out.println("registeredParties=" +
                    phaser.getRegisteredParties());
            System.out.println("unarrivedParties=" +
                    phaser.getUnarrivedParties());
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TwoPhasesDemo.java
java TwoPhasesDemo
```

**Verified stdout:**

```text
completedWork=4
phaseNow=2
registeredParties=3
unarrivedParties=3
```

Two workers handle 2 rounds → 4 leaf work units counted. Main is the third party and arrives in each round. After two advances, phase=2; no party deregistered so 3 registrations remain. At the start of phase 2, all three are unarrived.

### 24.1. Why AtomicInteger here?

Two workers update `work` concurrently. `AtomicInteger` safely counts work; `work++` on a shared unsynchronized `int` would be a data race.

### 24.2. Why wait on Futures as well?

`awaitAdvance` enforces phase boundaries, yet main should still retrieve Future results to learn **whether a task threw an exception** and verify the entire workflow completed. If a worker fails, waiting without a deadline could hang; `Future.get(timeout)` in the demo bounds the wait.

## 25. Memory consistency: data written before arrive is published after advance

Java `Phaser` has a memory-consistency guarantee. In essence:

- Actions prior to any form of `arrive`
- **happen-before** the corresponding phase advance and `onAdvance`
- which **happen-before** actions observed after the phase advance.

This allows Phaser to serve as a **synchronization barrier** for shared data, not just a phase clock.

Example:

```text
Writer: shared[0] = 42;
Writer: phaser.arrive();     -- synchronization boundary --

                               -- phase advances --

Observer: phaser.awaitAdvance(oldPhase);
Observer: int result = shared[0]; // sees 42 under proper protocol
```

**Condition:** parties must use the barrier properly, data must be accessed within a valid protocol, and there must be no competing reads/writes outside the barrier. Phaser does not make all shared state thread-safe when read/written arbitrarily outside coordinated boundaries.

## 26. Program L — MemoryVisibilityDemo.java

```java
import java.util.concurrent.*;

public final class MemoryVisibilityDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1);
        int[] shared = {0};
        CountDownLatch ready = new CountDownLatch(1);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<Integer> observed = executor.submit(() -> {
                int phase = phaser.getPhase();
                ready.countDown();

                int advanced = phaser.awaitAdvance(phase);
                if (advanced < 0)
                    throw new IllegalStateException(
                            "unexpected termination");
                return shared[0];
            });

            if (!ready.await(5, TimeUnit.SECONDS))
                throw new AssertionError();

            shared[0] = 42;
            phaser.arrive();

            int value = observed.get(5, TimeUnit.SECONDS);
            System.out.println("observed=" + value);
            System.out.println("visibleAfterPhaseAdvance=" +
                    (value == 42));
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MemoryVisibilityDemo.java
java MemoryVisibilityDemo
```

**Verified stdout:**

```text
observed=42
visibleAfterPhaseAdvance=true
```

### 26.1. Why doesn't shared[0] need volatile in this specific demo?

Main writes `shared[0]=42` **before arrival**, and the observer reads **after `awaitAdvance` returns successfully**. Phaser provides memory ordering for those actions. Outside this protocol (e.g., if main keeps mutating `shared` while the observer reads), you would still need other synchronization/`volatile`/immutable snapshots.

### 26.2. Do not read after forced termination as if it succeeded

If a worker fails and the coordinator calls `forceTermination`, the observer may be released even though the worker **never finished writing the data**. Hence the demo checks `advanced<0` and throws an error. Memory consistency does not mean a phase's data completed successfully if the phaser was force-terminated.

## 27. onAdvance: phase transition callback and termination policy

Overridable method:

```java
@Override
protected boolean onAdvance(int phase, int registeredParties) {
    // Called at an impending phase transition.
    return phase >= maxPhase || registeredParties == 0;
}
```

This is an **illustrative snippet**; `maxPhase` must be defined.

- `onAdvance` is invoked by the party triggering the phase transition, before announcing the new phase.
- `phase` is the phase just ending, not the post-advance phase.
- `registeredParties` is the number of parties at the transition per contract.
- Returning `true` → the phaser **terminates** instead of continuing normally.
- Returning `false` → allows proceeding to the next phase.
- Default usually terminates when registered parties drop to 0 after deregistration.
- Do not use `onAdvance` to call `arrive/register/awaitAdvance` on the advancing phaser itself; the API states behavior is unspecified/should not be relied on.
- Avoid slow/blocking/database-reading callbacks here: every party waiting on the advance can be affected.

### 27.1. onAdvance is not a business transaction hook with rollback

If the callback throws an unchecked exception/Error, the Javadoc states it may propagate to the party triggering the advance and **no phase advance occurs**. Waiting parties may get stuck. Keep the callback simple, deterministic, and backed by a recovery plan (such as coordinator `forceTermination` on serious errors).

## 28. Program M — OnAdvanceDemo.java

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class OnAdvanceDemo {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        Phaser phaser = new Phaser(1) {
            protected boolean onAdvance(
                    int phase, int parties) {
                calls.incrementAndGet();
                return phase >= 1 || parties == 0;
            }
        };

        int first = phaser.arrive();
        int current = phaser.getPhase();
        int second = phaser.arrive();

        System.out.println("firstArrivalPhase=" + first);
        System.out.println("phaseAfterFirst=" + current);
        System.out.println("secondArrivalPhase=" + second);
        System.out.println("onAdvanceCalls=" + calls.get());
        System.out.println("terminatedAfterSecond=" +
                phaser.isTerminated());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OnAdvanceDemo.java
java OnAdvanceDemo
```

**Verified stdout:**

```text
firstArrivalPhase=0
phaseAfterFirst=1
secondArrivalPhase=1
onAdvanceCalls=2
terminatedAfterSecond=true
```

At the first transition, `onAdvance(0,1)` returns false so the phase moves to 1. At the second transition, `onAdvance(1,1)` returns true so the phaser terminates. The example counts callbacks without using sleeps or multiple threads to obscure the mechanism.

## 29. arriveAndAwaitAdvance() vs. two separate calls

The Javadoc states:

```java
int next = phaser.arriveAndAwaitAdvance();
```

has an effect equivalent to:

```java
int old = phaser.arrive();
int next = phaser.awaitAdvance(old);
```

These are two **illustrative snippets**. In real code, do not call **both** for the same party in a single phase, as that records two arrivals.

### 29.1. Which one to choose?

- **`arriveAndAwaitAdvance`:** concise when every registered party always arrives and waits at the barrier without needing separate timeouts/interruptibility.
- **`arrive + awaitAdvance`:** flexible when you want to do independent work after arriving or observe the phase separately.
- **`arrive + awaitAdvanceInterruptibly`:** when the caller needs an interrupt/timeout policy. Do not auto-deregister when the wait fails.

## 30. Program N — ArriveAndAwaitComparisonDemo.java

```java
import java.util.concurrent.*;

public final class ArriveAndAwaitComparisonDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(2);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<Integer> worker =
                    executor.submit(phaser::arriveAndAwaitAdvance);

            int mainReturn = phaser.arriveAndAwaitAdvance();
            int workerReturn = worker.get(5, TimeUnit.SECONDS);

            System.out.println("mainReturnedPhase=" +
                    mainReturn);
            System.out.println("workerReturnedPhase=" +
                    workerReturn);
            System.out.println("phaseNow=" +
                    phaser.getPhase());
            System.out.println("registeredParties=" +
                    phaser.getRegisteredParties());
        } finally {
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ArriveAndAwaitComparisonDemo.java
java ArriveAndAwaitComparisonDemo
```

**Verified stdout:**

```text
mainReturnedPhase=1
workerReturnedPhase=1
phaseNow=1
registeredParties=2
```

Both main and worker call arrive and wait. Once two arrivals occur, phase 0 → 1; both receive return value 1. Registrations stay unchanged because neither deregistered.

## 31. Waiting after deregistering: awaitAdvance(arriveAndDeregister())

The Javadoc also recommends the pattern:

```java
int old = phaser.arriveAndDeregister();
int next = phaser.awaitAdvance(old);
```

This fits when the caller **leaves the registered set** immediately upon arriving yet still wants to observe the prior phase completing among the remaining parties.

### 31.1. Difference from waiting after normal arrive

- `arrive()` keeps registration for the next phase.
- `arriveAndDeregister()` drops registration; the caller **does not have to arrive in subsequent phases**.
- `awaitAdvance(old)` can be called by a thread no longer registered because it only observes.
- If it was the final deregistration, a default phaser can **terminate**, and the wait result will be **negative**.
- Never call `arriveAndDeregister` twice for the same logical registration.

## 32. Program O — DeregisterThenAwaitDemo.java

```java
import java.util.concurrent.*;

public final class DeregisterThenAwaitDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(3);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<Integer> last = executor.submit(() -> {
                if (!release.await(5, TimeUnit.SECONDS))
                    throw new IllegalStateException();
                return phaser.arrive();
            });

            int old = phaser.arriveAndDeregister();
            int registered = phaser.getRegisteredParties();
            int unarrived = phaser.getUnarrivedParties();

            phaser.arrive();
            release.countDown();

            int lastPhase = last.get(5, TimeUnit.SECONDS);
            int advanced = phaser.awaitAdvance(old);

            System.out.println("deregisteredAt=" + old);
            System.out.println("registeredAfterDeregister=" +
                    registered);
            System.out.println("unarrivedAfterDeregister=" +
                    unarrived);
            System.out.println("lastArrivalPhase=" + lastPhase);
            System.out.println("observerAdvancedAt=" + advanced);
            System.out.println("terminated=" +
                    phaser.isTerminated());
        } finally {
            release.countDown();
            phaser.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DeregisterThenAwaitDemo.java
java DeregisterThenAwaitDemo
```

**Verified stdout:**

```text
deregisteredAt=0
registeredAfterDeregister=2
unarrivedAfterDeregister=2
lastArrivalPhase=0
observerAdvancedAt=1
terminated=false
```

### 32.1. Analysis

- Initially there are 3 registrations in phase 0.
- The first caller calls `arriveAndDeregister()`: records its arrival, drops registered from 3 to 2; two parties remain unarrived.
- Another party arrives on main; the final party arrives from the executor.
- Once satisfied, phaser transitions phase 0 → 1 and still has two registered parties for phase 1.
- The deregistered caller can still call `awaitAdvance(old=0)` to observe phase 1.
- `terminated=false` because registered parties remain 2.

### 32.2. Why did the example use one thread to invoke two logical arrivals?

The code illustrates that a coordinator can represent distinct logical registrations. `Phaser` does not bind each registration to a thread ID. In a real product, the owner must ensure arrivals come from the right logical parties, avoiding double-arrivals.

## 33. awaitAdvance does not auto-"register" an observer

Some people confuse `awaitAdvance(phase)` with `CountDownLatch.await()` using a fixed countdown. Differences:

- `CountDownLatch` only counts down to 0 once, with no repeating phase number.
- `CyclicBarrier.await()` normally **records arrival and waits** in a single call by registered participants.
- `Phaser.arriveAndAwaitAdvance()` is similar to barrier arrive-and-wait.
- `Phaser.awaitAdvance(phase)` only observes a **phase change**, without counting a party.
- `Phaser` supports dynamic register/deregister and multiple rounds.

Therefore, when choosing a synchronization API, ask clearly **whether the caller is a party or an observer**. If a party, you usually need `arrive` before await; if an observer, awaiting alone is right and creates no extra registration.

## 34. Waiters, phase numbers, and event ordering

### 34.1. An observer is not guaranteed to receive every individual "event"

Phaser stores the **current phase**, not a log of every transition. If the phaser increments phase 0 → 1 → 2 before the observer gets CPU time again, `awaitAdvance(0)` can return current phase 2. It does not invoke a callback twice to replay phase 1.

If the system needs to process every event reliably, use a queue/log/sequence-number mechanism with replay or acknowledgment. Do not use Phaser as an event broker with history.

### 34.2. Phase rollover

The Java 17 Javadoc specifies that phases start at 0 and wrap back to 0 after `Integer.MAX_VALUE`. Small examples never hit this, but **do not design "greater than" phase comparisons forever** for extremely long-running systems. `awaitAdvance` checks for phase inequality, not whether the phase is greater than the argument.

### 34.3. Multiple observers and fairness

`awaitAdvance` releases waiters when the phase changes, yet **guarantees no order** in which those threads are scheduled afterward. The scheduler decides. Do not write logic requiring observer A to run before B unless separate synchronization exists.

### 34.4. No registered parties and liveness

If there are no parties or nobody arrives, an observer waiting on a phase can wait forever unless new registrations/arrivals happen or the phaser is terminated. Plain `awaitAdvance` has no "auto-timeout". For services with deadlines, pick the interruptible/timed variant.

## 35. Programming bugs that can hang the application

### 35.1. Registered party only awaits, forgetting to arrive

`new Phaser(1)`; the sole party calls `awaitAdvance(0)` and ends up waiting for its own arrival. It should have called `arrive` or `arriveAndAwaitAdvance` per protocol.

### 35.2. Party fails before arriving

If one of N parties throws an exception before arriving and there is no recovery, the remaining parties can wait forever. A coordinator is needed to detect the failure and call `forceTermination` when the entire synchronization is no longer valid.

### 35.3. Capturing getPhase after the final arrival

Calling `arrive` triggers a phase advance, and then `awaitAdvance(getPhase())` accidentally waits on **the next** phase. Use the phase returned by `arrive()`.

### 35.4. Double-counting arrival

A logical party calling `arrive()` twice in the same phase can advance the phaser prematurely or corrupt state. `Phaser` does not validate party identity on every operation.

### 35.5. Adding a registration without a worker

Calling `register()` or `bulkRegister(n)` increases the required arrivals. If a party was added with no task ever arriving, the phase stalls. Registration must be tied to the task's actual lifecycle.

### 35.6. Deregistering in the wrong phase

If a task already arrived and timed out while waiting, calling `arriveAndDeregister()` in the same phase can count as **a second arrival**. Choose the right recovery policy; use force termination when synchronization cannot recover.

### 35.7. Waiting inside onAdvance

`onAdvance` runs at the transition point; calling registration/arrival/await inside the callback has no guaranteed semantics. A slow blocking callback also stalls the entire phase transition. Keep the callback short.

### 35.8. Failing to check negative returns

`forceTermination` releases waiters with a negative phase. If code still processes results as a successful phase, it may consume incomplete data.

### 35.9. Treating Future.get timeout as canceling the workflow

A `Future.get(5,SECONDS)` timeout only stops the caller from waiting on the Future; the task may still be stuck in `awaitAdvance`. Proactively trigger `forceTermination` or an ownership-based cancellation policy rather than abandoning the thread.

### 35.10. Blocking all ForkJoinPool workers

Phaser is designed to work inside `ForkJoinPool`, though the Javadoc notes progress requires matching parallelism to the number of blocked parties. If every worker blocks at a barrier while the missing party can only run as a queued task in the same pool, the system may stall.

Do not blindly rely on work-stealing to fix every kind of blocking; worker counts, pool ownership, and work partitioning must be designed properly.

## 36. Safe practical architecture

### 36.1. Separating three roles

- **Coordinator/owner:** creates the phaser, decides party counts, handles failures/termination, owns the executor and cleanup.
- **Registered workers:** do each round's work, call `arrive` once, wait on the phase per protocol, deregister when done.
- **Observers:** capture the phase before the event, wait via `awaitAdvance(phase)`, never arrive or register, and handle negative results.

### 36.2. Example protocol

```text
Coordinator:
  create Phaser(n + coordinator?)
  create workers, register correctly
  start tasks
  for each round:
    prepare own work
    arrivalPhase = arrive()
    next = awaitAdvance(arrivalPhase)
    if next < 0: fail/stop

Worker:
  for each round:
    do work for this phase
    arrivalPhase = arrive()
    next = awaitAdvance(arrivalPhase)
    if next < 0: stop

Observer:
  phase = getPhase() BEFORE event
  next = awaitAdvance(phase)
  if next < 0: report terminated
  else: consume committed phase results

Coordinator cleanup on errors:
  forceTermination()
  collect task outcomes
  shutdown owned executor
  await termination
```

This is role-based pseudocode, **not a runnable class**. The coordinator's registered party inclusion must be decided upfront; if the coordinator does not arrive, **do not** include it in the count.

### 36.3. Alternative choices

If a system only needs to wait once, `CountDownLatch` can be simpler. If all participants arrive-and-wait together in fixed numbers, `CyclicBarrier` can be easier to understand. When multiple rounds, dynamic parties, or separate observers are needed, `Phaser` brings clear value.

## 37. Safer timeout and recovery pattern

A pure, unregistered observer can do:

```java
int old = phaser.getPhase();

try {
    int next = phaser.awaitAdvanceInterruptibly(
            old, 5, TimeUnit.SECONDS);

    if (next < 0) {
        // The workflow was terminated.
    } else {
        // A different phase was observed.
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Report cancellation; only owner decides whether to terminate.
} catch (TimeoutException e) {
    // Report deadline expiry; observer does not modify party counts.
}
```

This is an illustrative snippet, not a standalone program. Separate an observer reporting errors from the coordinator authorized to call `forceTermination`. If a registered worker already arrived before waiting, timeouts need different handling — never assume it still has another arrival turn.

### 37.1. Do not judge error causes solely by timeout duration

A 5-second timeout could come from CPU overload, a legitimately slow task, blocked I/O, or a failed party. It is a **deadline signal**, not an automatic root-cause diagnosis. Record metrics and party outcomes, and do not corrupt data before knowing the state.

### 37.2. Choosing forceTermination when the workflow cannot recover

When a worker throws an exception and cannot finish the round, the coordinator can call `forceTermination()` to release all waiters and collect exceptions. Do not call force termination from every minor observer if the phaser is a shared resource not owned by that observer.

## 38. Comparing wait methods and choosing the right one

| Need | Appropriate API | Key point to remember |
| --- | --- | --- |
| Party only records arrival | `arrive()` | Does not wait |
| Party arrives and waits | `arriveAndAwaitAdvance()` | Not interruptible/timed |
| Party arrives and wants separate wait | `arrive()` + `awaitAdvance(returnedPhase)` | Save the phase first |
| Party arrives and waits with timeout | `arrive()` + `awaitAdvanceInterruptibly(old,t,u)` | Timeout does not undo arrival |
| Party leaves registration yet waits for phase completion | `arriveAndDeregister()` + `awaitAdvance(old)` | Can terminate if last party |
| Unregistered observer | `awaitAdvance(getPhase before event)` | Does not increment parties |
| Observer must react to interrupts | `awaitAdvanceInterruptibly(phase)` | May throw `InterruptedException` |
| Observer needs a deadline | `awaitAdvanceInterruptibly(phase,t,u)` | May throw `TimeoutException` |
| Workflow hits unrecoverable error | `forceTermination()` | Negative release; does not guarantee complete results |
| Check party counts/phase | `getPhase/getUnarrivedParties` | Snapshot, not for arrival/wait logic |

**No method in this table automatically guarantees all business work succeeded**. Barrier phases are synchronization mechanisms; task failures/outcomes must be collected separately.

## 39. Test matrix of the 15 Java 17 programs

| Program | QA purpose | Stable result |
| --- | --- | --- |
| `ObserverAwaitDemo` | Unregistered observer can still wait | Phase 0 → 1; parties 1 |
| `SplitArrivalDemo` | One party arrives and waits for the remaining party | Unarrived before main=1, next 1 |
| `PhaseFastPathDemo` | Current phase differs from argument returns immediately | 1; negative arg stays -7 |
| `CapturedPhaseDemo` | Capturing phase before event vs. reading late | Correct 1, late timedOut |
| `InterruptPreservingDemo` | `awaitAdvance` does not exit on interrupt | Keeps waiting; flag preserved |
| `InterruptibleDemo` | Interruptible version throws exception | Phase 0 and unarrived 1 unchanged |
| `TimedObserverDemo` | Timeout does not change phaser state | TimedOut, phase 0, parties 1 |
| `TerminationReleaseDemo` | Force termination releases waiters | Negative phase, count unchanged |
| `LastDeregisterDemo` | Default terminates when parties reach 0 | `terminated=true`, await negative |
| `ObserverNotRegisteredDemo` | Multiple observers do not increase registrations | 3 observers, 2 registered |
| `TwoPhasesDemo` | Two rounds require new arrivals | Phase 2, work 4 |
| `MemoryVisibilityDemo` | Happens-before across phase advance | Observed 42 |
| `OnAdvanceDemo` | Callback and conditional termination | Two callbacks, terminates after phase 1 |
| `ArriveAndAwaitComparisonDemo` | `arriveAndAwaitAdvance` combines arrive + wait | Both callers return 1 |
| `DeregisterThenAwaitDemo` | Deregister then still observe phase | Registered stays 2, next 1 |

All programs compiled with `javac --release 17 -encoding UTF-8` and ran on a modern JDK; stdout comes from actual test runs. They avoid depending on thread names, CPU count, scheduler preemptions, or exact execution timing. All examples use bounded waits and proper cleanup so a failing test does not hang intentionally.

### 39.1. Never treat timing as a Java contract

Intervals like 40ms/80ms/5s in this lesson are QA control mechanisms, **not latency guarantees**. Loaded CI environments may need larger deadlines or test-appropriate scheduling primitives. Assertions should rely on phase/state/outcomes rather than claiming a thread must run within 1ms.

### 39.2. Things to test specifically in production

- Task exception before arrival.
- Registration changes while a phase is advancing.
- A party deregistering while observers wait.
- Observer starting to wait after the phase already advanced.
- Multiple phases advancing before the observer gets CPU time.
- Timeout/interrupt and recovery protocol.
- Forced termination and resource cleanup.
- Thread pool lacking workers causing starvation.
- Long-running phase numbers and wraparound.
- Proper visibility of outputs per phase.

## 40. Common mistakes and how to avoid them

1. **Calling only `awaitAdvance` with nobody arriving** → waits forever.
2. **Registered party thinking `awaitAdvance` records arrival** → missing arrival.
3. **Capturing `getPhase()` after the final `arrive()`** → waits an extra phase.
4. **Passing target phase 99 into `awaitAdvance(99)`** → returns immediately if current differs from 99, instead of waiting until 99.
5. **Not checking negative return** → treats termination as success.
6. **Calling `Thread.interrupt` expecting `awaitAdvance` to exit** → it is uninterruptible.
7. **Wanting a timeout yet calling plain `awaitAdvance`** → no timed overload with that name exists.
8. **`awaitAdvanceInterruptibly` times out and you decrement registered count yourself** → timeout does not auto-deregister.
9. **Worker already arrived, then calls `arriveAndDeregister` in the same phase after timeout** → double-arrival risk.
10. **Unregistered observer calls `arrive` itself** → corrupts logical party count.
11. **Party fails before arrival with no coordinator recovery** → waiters hang.
12. **Reading data after `forceTermination` as if the round succeeded** → data may be incomplete.
13. **Reading `getUnarrivedParties` once and assuming it is immutable** → snapshot can change.
14. **Unconditionally calling `register` for every observer** → increases required arrivals, risking deadlock.
15. **Reusing hardcoded phase 0 every round** → after round 0, waits return immediately.
16. **One party arriving twice** → Phaser tracks no identity, can advance erroneously.
17. **Forgetting to deregister a party leaving the workflow** → subsequent phases wait forever.
18. **Final deregister expecting a positive phase** → default termination.
19. **Assuming phase grows monotonically forever for greater-than checks** → rollover happens.
20. **Using Phaser as durable event history** → observers can miss phases.
21. **Blocking inside `onAdvance` or calling phaser methods from the callback** → progress impeded / undefined behavior.
22. **Not awaiting Futures when a worker throws an exception** → caller misses failure.
23. **All pool workers waiting with no arrival task able to run** → starvation.
24. **Swallowing `InterruptedException`** → loses cancellation policy.
25. **Not closing executor / calling `forceTermination` on test failure** → leak or hung test process.
26. **Thinking `onAdvance` count equals party count** → callback counts phase transitions, not threads.
27. **Reading shared data after negative return** → no guarantee the business stage finished.
28. **Creating registrations unbound to an actual worker lifecycle** → orphaned party.
29. **Waiting via sleep instead of signaling captured phase** → flaky tests.
30. **Treating Phaser like a one-shot `CountDownLatch`** → wrong for multi-phase/dynamic parties.

## 41. Hands-on exercises with answers

**Exercise 1.** `awaitAdvance(0)` on `Phaser(1)` with nobody arriving: result? **Can wait indefinitely**.

**Exercise 2.** Can an unregistered observer call `awaitAdvance`? **Yes**.

**Exercise 3.** Does an observer await increase `registeredParties` from 1 to 2? **No**.

**Exercise 4.** Which phase does `arrive()` return? **The phase of the arrival just recorded**, not necessarily the current phase when code runs the next line.

**Exercise 5.** Why not use `getPhase()` right after `arrive()` to wait? **It may have already advanced; you would wait for a different round**.

**Exercise 6.** With `Phaser(2)`, worker arrives, main has not arrived: what is `getUnarrivedParties`? **1**.

**Exercise 7.** Does `awaitAdvance(99)` when current phase is 1 wait until 99? **No**, returns 1 immediately.

**Exercise 8.** What does `awaitAdvance(-7)` return? **-7**.

**Exercise 9.** Does a thread interrupted in plain `awaitAdvance` exit? **Not solely because of the interrupt**.

**Exercise 10.** Thread interrupted in `awaitAdvanceInterruptibly`? **Throws `InterruptedException`**.

**Exercise 11.** Does timed wait expiration advance the phaser by one phase? **No**.

**Exercise 12.** Does timed wait expiration auto-deregister the party? **No**.

**Exercise 13.** Waiting in `awaitAdvance(0)` when the owner force-terminates: what is received? **A negative phase**.

**Exercise 14.** Does `forceTermination` set `registeredParties` to 0? **No**, counts are preserved.

**Exercise 15.** Both remaining parties call `arriveAndDeregister`; does a default phaser terminate? **Yes**.

**Exercise 16.** Party already arrived and then waiter was interrupted; should it `arrive` again? **No**, that phase's arrival is already recorded.

**Exercise 17.** What combination is `arriveAndAwaitAdvance()` effectively equivalent to? **`awaitAdvance(arrive())`**.

**Exercise 18.** After deregistering, can a party await completion of the old phase? **Yes**, with `awaitAdvance(arriveAndDeregister())`.

**Exercise 19.** A listener only needs to observe new phases; must it register? **No**.

**Exercise 20.** Observer captures phase after the event already happened and calls `awaitAdvance`; what can happen? **Waits for the next event**.

**Exercise 21.** When an observer sleeps across 3 phase transitions, does `awaitAdvance` return each transition? **No**, it only returns the current phase when it resumes.

**Exercise 22.** Does Phaser guarantee the order in which observers are scheduled after an advance? **No**.

**Exercise 23.** Each round with 3 parties needs how many arrivals? **Three valid arrivals**, unless registration changes per protocol.

**Exercise 24.** When can `getPhase()` be negative? **When the phaser is terminated**.

**Exercise 25.** Does `getPhase()` increase indefinitely beyond `Integer.MAX_VALUE`? **No**, wraps to 0.

**Exercise 26.** Reading `shared[0]` after phase advance sees writes before arrival thanks to what? **Phaser's happens-before / memory consistency guarantee**.

**Exercise 27.** Does that make all writes outside the barrier thread-safe? **No**.

**Exercise 28.** If a worker fails before arriving, how do you avoid stuck waiters? **The coordinator can `forceTermination` and collect failures**, per ownership.

**Exercise 29.** Should `onAdvance` wait on network I/O? **No**, it easily delays the entire advance.

**Exercise 30.** If an observer wants a deadline, which method? **`awaitAdvanceInterruptibly(phase,timeout,TimeUnit)`**.

**Exercise 31.** Does `Future.get(timeout)` on a waiting worker terminate the phaser? **No**.

**Exercise 32.** Does `awaitAdvance` compare phases by greater-than or inequality? **Phase inequality**.

**Exercise 33.** Can Phaser be used as a message queue capable of replaying every phase? **No**.

**Exercise 34.** Why did tests use `CountDownLatch ready`? **To guarantee the observer captured the phase before arrival, instead of guessing with sleep**.

**Exercise 35.** A thread is unexpectedly interrupted while `awaitAdvance` returns phase 1; what happens to the interrupt flag? **It is preserved**, so the caller can handle it afterward.

**Exercise 36.** When reading a negative phase, should you treat the round's outputs as completed successfully? **No**, error termination must be distinguished.

**Exercise 37.** If parties drop to 0 and you want the phaser to stay alive, how? **Intentionally override `onAdvance`**, while ensuring a path for progress/new registrations.

**Exercise 38.** How do `CountDownLatch` and `Phaser` differ across multiple rounds? **Latch is one-shot; Phaser has multiple phases and dynamic parties**.

**Exercise 39.** If a `ForkJoinPool` has fewer workers than concurrently waiting parties, what is the risk? **Starvation/progress issue if missing arrivals cannot execute**.

**Exercise 40.** If you only need to wait for one operation at a service boundary, must you use Phaser? **No**, choose a simpler tool when appropriate.

## 42. Pre-production checklist

- [ ] Matches the topic **`awaitAdvance`**, not confused with a barrier that always auto-arrives.
- [ ] Callers classified as registered party vs. unregistered observer.
- [ ] Registrations created accurately according to logical parties.
- [ ] Each party arrives once in each required phase.
- [ ] If splitting arrive and wait, use **the phase returned by `arrive()`**.
- [ ] If an observer, capture `getPhase()` before the event to observe.
- [ ] Do not pass a "target phase" into `awaitAdvance` expecting to wait until that target.
- [ ] Handle immediate return when the phase already differs from the argument.
- [ ] Handle negative results as termination/negative argument.
- [ ] Do not forget the registration/deregistration lifecycle.
- [ ] Never carelessly call `arriveAndDeregister` after timeout if already arrived.
- [ ] When cancellation/timeout is needed, use `awaitAdvanceInterruptibly`.
- [ ] Understand plain `awaitAdvance` does **not** stop on interrupt and preserves interrupt status.
- [ ] Timeout/interrupt does not mutate phaser state.
- [ ] Have a coordinator-owned recovery/`forceTermination` policy.
- [ ] Never treat `forceTermination` as business-phase success.
- [ ] Avoid long synchronous blocking inside `onAdvance`.
- [ ] Never rely on larger phase arithmetic across rollover.
- [ ] Never use phaser as an event log/replay queue.
- [ ] Await Futures to receive task exceptions.
- [ ] If using `ForkJoinPool`, ensure sufficient resources/progress for blocked parties.
- [ ] Protect shared data and use phase-boundary memory ordering properly.
- [ ] Unit tests do not depend on running thread count or OS timing.
- [ ] Clean up executor, waiter threads, and phaser after test failures.
- [ ] Code runs on Java 17+ using standard Java concurrency APIs.
- [ ] Special Note preserved: do not present outdated workarounds/legacy APIs as recommendations.

## 43. Official Java SE 17 documentation

- [`Phaser` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): `awaitAdvance(int)`, `arrive`, `arriveAndAwaitAdvance`, `arriveAndDeregister`, termination, `onAdvance`, memory consistency, tiering.
- [`CountDownLatch` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): comparison with one-shot waiting mechanism.
- [`CyclicBarrier` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): comparison with arrival-and-wait.
- [`ForkJoinPool` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): blocking/waiting behavior and thread-pool liveness when coordinating concurrency tasks.
- [`ExecutorService` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing executors and task futures in examples.
- [`Future` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get(timeout)` and difference from Phaser waiting.
- [`CountDownLatch.await` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html#await()): deterministic coordination in tests.
- [`TimeUnit` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): representing timeouts for the interruptible overload.
- [`InterruptedException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/InterruptedException.html): contract for interruptible waits.
- [`TimeoutException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeoutException.html): timeout does not mutate phaser automatically.

**Final summary:** `Phaser.awaitAdvance(phase)` waits until **the current phase differs from the given phase** — it does **not** register a party and does **not** call `arrive()` on the caller's behalf. Use the value returned by `arrive()` to avoid waiting on the wrong round; unregistered observers capture the phase **before** the event they want to track. The plain variant is **uninterruptible**, whereas `awaitAdvanceInterruptibly` supports interrupts/timeouts yet **does not** alter phaser state automatically. Distinguish successful phase advances from negative-returning termination, maintain a recovery policy, manage parties properly, and collect task outcomes independently. These principles remain applicable in Java 17+ and help avoid deadlocks caused by missing arrivals, double-arrivals, or phase-capture races.
