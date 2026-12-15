# Phaser: Leaving the Group with arriveAndDeregister()

> **Topic:** Using `Phaser.arriveAndDeregister()` so a *party* reports arrival at the current phase **and simultaneously withdraws from subsequent phases**, without waiting for other parties. This multi-phase synchronization capability with dynamically changing participants has existed since **Java 7** and remains supported in **Java 17+**. This lesson uses only current `java.util.concurrent` APIs without relying on deprecated synchronization methods. Java 17 examples were compiled, run standalone, and verified against stdout; concurrency illustrations deliberately avoid assuming unguaranteed scheduling orders.

## 1. Context: Why does Phaser need party deregistration?

A multi-round data-processing system may have three workers operating in phase 0, yet one worker finishes its duties early and does not participate in phase 1 or phase 2. If the barrier mechanism keeps **counting that worker in every round**, the remaining workers can wait forever because nobody emits an arrival signal for that registered slot anymore.

`Phaser` solves this with **dynamic registration and dynamic deregistration**. Each phase has a count of *registered parties* and *unarrived parties*. When all parties still counted for the current phase arrive, Phaser advances to the next phase. Once a party finishes its work, `arriveAndDeregister()` reduces the number of slots awaited in the current and subsequent phases.

```text
Phaser phase 0: A, B, C registered
      |
      +-- A: arrive()                 -- A stays registered for future phases
      +-- B: arriveAndDeregister()    -- B reports arrival and leaves permanently
      +-- C: arrive()                 -- C reports arrival
      |
      v
Phaser phase 1: only A, C remain registered
      |
      +-- A and C must arrive; no longer waits for B
```

**Key point:** `arriveAndDeregister()` does **not** mean "wait until everyone finishes and then leave". It records arrival and deregistration and **returns immediately**, aside from any internal coordination/phase-advance cost that may occur. If withdrawing reduces unarrived to 0, the calling thread itself may run `onAdvance()` and drive the phase transition.

### 1.1. Distinguishing threads from parties

In `Phaser`, a **party is a registration slot**, not a Thread object identified by ID inside the API. One thread can manage multiple logical parties, and a task may move across different threads. `Phaser` only maintains **counters**, not an identity list to check "has this thread already registered?".

Therefore:
- Do not assume "every Thread is automatically one party".
- Only the code owning a registration slot may report arrival/deregister for that slot.
- Calling `arriveAndDeregister()` twice from the same code path can **consume two different slots**, and the API will not necessarily detect that the second call came from the same logical party.
- A thread does not have a "name" bound inside Phaser; the application must manage tokens/ownership at its own layer.

This is why `try/finally` and cancellation design require great care.

## 2. Three easily confused methods: arrive, arriveAndAwaitAdvance, arriveAndDeregister

| Method | Records arrival in current phase | Withdraws from subsequent phases | Waits for phase change |
| --- | --- | --- | --- |
| `arrive()` | Yes | No | No |
| `arriveAndAwaitAdvance()` | Yes | No | Yes, unless already terminated |
| `arriveAndDeregister()` | Yes | **Yes** | **No** |
| `awaitAdvance(phase)` | **No** | **No** | Yes if current phase still matches specified phase |

`arrive()` reports finishing the current round while **remaining a member** for the next round. `arriveAndAwaitAdvance()` both reports arrival and waits for the remaining parties before entering the next round. `arriveAndDeregister()` both reports arrival and leaves the group, **without waiting itself**.

### 2.1. Return value of `arriveAndDeregister()`

Java signature:

```java
int arrivalPhase = phaser.arriveAndDeregister();
```

This is a snippet with a valid caller-managed `Phaser phaser`. The value `arrivalPhase` is **the phase number to which the arrival/deregistration applied**, not necessarily equal to `phaser.getPhase()` after the call. If this was the final arrival, `getPhase()` may already have incremented to the new phase (or turned negative upon termination), while the return value remains the phase just completed. If the Phaser had already terminated, the method returns a negative value.

**Do not** treat `arrivalPhase==phase+1` as a contract. To check the current state use `getPhase()` and `isTerminated()`, accepting they may change concurrently.

### 2.2. How do the counters change?

In an active phase, a normal valid deregistration:
- decrements `registeredParties` by 1;
- decrements `unarrivedParties` by 1 because the party simultaneously reports arrival;
- does not "lose" arrivals already recorded by the remaining parties;
- advances the phase if `unarrivedParties` drops to 0;
- starts **still-registered** parties in the unarrived state in the new phase.

Observational trio:
- `getRegisteredParties()` — total registered parties.
- `getUnarrivedParties()` — how many parties have not yet arrived in the current phase.
- `getArrivedParties()` — how many parties have arrived in the current phase.

These metrics are **monitoring snapshots**, not primitives for deciding synchronization via polling: values can change immediately. After termination, the Javadoc notes `getArrivedParties()` and `getUnarrivedParties()` can be meaningless/undefined; do not use them to infer event history once terminated.

### 2.3. Phase advance mechanism

Every phase starts at 0 and increments when all parties for that phase arrive. When the last thread arrives, `Phaser` invokes `onAdvance(currentPhase, registeredParties)` on the thread completing the transition; this method decides whether to **terminate**. The default implementation of `onAdvance` returns true when the party count becomes 0 due to deregistration.

Hence if a final party calls `arriveAndDeregister()`, the Phaser **terminates** by default, rather than merely turning into an empty barrier waiting for new registrations.

## 3. Program 1 — observing registered/unarrived changes step by step

Run an intentionally sequential order to observe clearly. Initialize three **logical parties** A, B, C; code in main acts for each party in turn to illustrate the counters. This is not a three-thread example.

Save as `PhaserCountsDemo.java`:

```java
import java.util.concurrent.Phaser;

public class PhaserCountsDemo {
    static void show(String label, Phaser p) {
        System.out.printf("%s phase=%d parties=%d unarrived=%d arrived=%d%n",
                label, p.getPhase(), p.getRegisteredParties(),
                p.getUnarrivedParties(), p.getArrivedParties());
    }
    public static void main(String[] args) {
        Phaser p = new Phaser(3);
        show("start", p);
        p.arrive();
        show("afterArrive", p);
        int leftAt = p.arriveAndDeregister();
        System.out.println("deregisterReturned=" + leftAt);
        show("afterDrop", p);
        p.arrive();
        show("afterLastArrival", p);
        p.arriveAndDeregister();
        System.out.println("afterSecondDropParties=" + p.getRegisteredParties());
        p.arriveAndDeregister();
        System.out.println("finalParties=" + p.getRegisteredParties());
        System.out.println("terminated=" + p.isTerminated());
        System.out.println("finalPhaseNegative=" + (p.getPhase() < 0));
    }
}
```

Java 17 commands:

```bash
javac -encoding UTF-8 --release 17 PhaserCountsDemo.java
java PhaserCountsDemo
```

**Compiled and verified** stdout:

```text
start phase=0 parties=3 unarrived=3 arrived=0
afterArrive phase=0 parties=3 unarrived=2 arrived=1
deregisterReturned=0
afterDrop phase=0 parties=2 unarrived=1 arrived=1
afterLastArrival phase=1 parties=2 unarrived=2 arrived=0
afterSecondDropParties=1
finalParties=0
terminated=true
finalPhaseNegative=true
```

**Step-by-step explanation:**
1. `new Phaser(3)` registers 3 parties, phase 0, none arrived.
2. Party A calls `arrive()`: total registered remains 3, unarrived drops to 2.
3. Party B calls `arriveAndDeregister()`: returns phase 0; total registered drops to 2, unarrived drops to 1. Party A remains counted as arrived.
4. Party C calls `arrive()`: unarrived drops to 0, phase advances to 1. **Only A and C continue needing to arrive in phase 1.**
5. In phase 1, A leaves and then C leaves (in the demo main acts for them). When the last party leaves, registered drops to 0 and the Phaser terminates by default.

The program does not print `getUnarrivedParties()` after termination because that value has no useful meaning per the Javadoc.

### 3.1. Do not treat `arriveAndDeregister` as "release everyone"

If there are three parties and one party deregisters while the other two have not arrived yet, the phase still does not transition. It only removes one awaited slot. The remaining parties must arrive or also leave, unless the application calls `forceTermination()` under a full-group cancellation policy.

## 4. Non-waiting method: one worker leaves while another can still be waiting

`arriveAndDeregister()` is a **non-waiting arrival**. This is especially useful when a worker finishes all its rounds while other workers still have work to do. That worker does not need to stick around just to wait at the barrier.

### 4.1. Program 2 — leaving the group does not release a waiter when another party remains

Save as `PhaserNonBlockingDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;

public class PhaserNonBlockingDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(3); // Three logical parties: waiter, leaver, finisher
        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch passed = new CountDownLatch(1);
        Thread waiter = new Thread(() -> {
            ready.countDown();
            int next = p.arriveAndAwaitAdvance();
            if (next < 0) throw new AssertionError("unexpected termination");
            passed.countDown();
        }, "waiter");
        waiter.start();
        if (!ready.await(2, TimeUnit.SECONDS)) throw new AssertionError("not ready");
        int returned = p.arriveAndDeregister(); // Simulated leaver on main thread
        System.out.println("dropReturned=" + returned);
        System.out.println("registeredAfterDrop=" + p.getRegisteredParties());
        System.out.println("waiterStillWaiting=" + (passed.getCount() == 1));
        p.arrive(); // Third logical party completes this phase
        if (!passed.await(2, TimeUnit.SECONDS)) throw new AssertionError("not released");
        waiter.join(2_000);
        System.out.println("phaseAfterRelease=" + p.getPhase());
        System.out.println("waiterReleased=" + (passed.getCount() == 0));
        p.forceTermination();
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserNonBlockingDemo.java
java PhaserNonBlockingDemo
```

Verified stdout:

```text
dropReturned=0
registeredAfterDrop=2
waiterStillWaiting=true
phaseAfterRelease=1
waiterReleased=true
```

The program uses `CountDownLatch` for deterministic test ordering rather than `Thread.sleep`. Main acts as the departing party and the final arriving party; `waiter` is a separate thread. After the drop, two logical parties remain: `waiter` is not eligible to cross the barrier until the last party calls `arrive()`. `forceTermination()` at the end is only test-state cleanup, not a step required after every deregistration.

**Note:** `ready.countDown()` happens right before `arriveAndAwaitAdvance()`. Even if the scheduler hasn't entered the call on `waiter` yet, the "not enough arrivals yet" condition guarantees `waiter` cannot pass the phase before the final party arrives.

## 5. Practical pattern: a worker runs multiple rounds then leaves early

An iterative computation application may have workers with differing round counts. A short worker finishes round 0 and calls **`arriveAndDeregister()`**; a long worker continues waiting in each remaining round. A coordinator can register one slot to participate and observe phase advances.

### 5.1. Why register before submitting tasks?

If main begins waiting on a phase before workers are registered, Phaser can advance too early because too few parties are counted. Good practice:
1. Identify the workers that will run in the first phase.
2. Call `register()` or `bulkRegister(n)` **before** letting the root/coordinator start waiting on the phase.
3. Submit tasks; if a submission throws `RejectedExecutionException`, remove the registered slot that the task will never use.
4. Workers complete each phase with `arriveAndAwaitAdvance()`; when exiting early or finishing completely, call `arriveAndDeregister()` once.
5. The coordinator must also handle its own party; never leave the coordinator registered indefinitely when it is no longer participating.

### 5.2. Program 3 — one worker leaves in the first round, the other runs three rounds

Save as `PhaserMultiRoundDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class PhaserMultiRoundDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(1); // Coordinator remains registered
        p.bulkRegister(2);
        AtomicInteger shortRounds = new AtomicInteger();
        AtomicInteger longRounds = new AtomicInteger();
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<?> shortTask = executor.submit(() -> {
                boolean registered = true;
                try {
                    shortRounds.incrementAndGet();
                    p.arriveAndDeregister(); // Finished after the first phase
                    registered = false;
                } finally {
                    if (registered) p.arriveAndDeregister();
                }
            });
            Future<?> longTask = executor.submit(() -> {
                boolean registered = true;
                try {
                    for (int round = 0; round < 3; round++) {
                        longRounds.incrementAndGet();
                        p.arriveAndAwaitAdvance();
                    }
                } finally {
                    if (registered) p.arriveAndDeregister();
                }
            });
            for (int round = 0; round < 3; round++) {
                int result = p.arriveAndAwaitAdvance();
                if (result < 0) throw new AssertionError("unexpected termination");
            }
            shortTask.get(3, TimeUnit.SECONDS);
            longTask.get(3, TimeUnit.SECONDS);
            System.out.println("shortWorkerRounds=" + shortRounds.get());
            System.out.println("longWorkerRounds=" + longRounds.get());
            System.out.println("phaseAfterThreeRounds=" + p.getPhase());
            System.out.println("coordinatorOnly=" + (p.getRegisteredParties() == 1));
            p.arriveAndDeregister(); // Coordinator leaves last
            System.out.println("terminated=" + p.isTerminated());
        } finally {
            p.forceTermination();
            executor.shutdownNow();
            if (!executor.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("pool still running");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserMultiRoundDemo.java
java PhaserMultiRoundDemo
```

Verified stdout:

```text
shortWorkerRounds=1
longWorkerRounds=3
phaseAfterThreeRounds=3
coordinatorOnly=true
terminated=true
```

Progression:
- Before round 0: 3 parties (coordinator + short worker + long worker).
- Short worker runs one round and deregisters; does not need to arrive in phases 1/2.
- Long worker and coordinator continue calling `arriveAndAwaitAdvance()` to coordinate the remaining two rounds.
- After three phase advances, long worker deregisters. Only coordinator remains registered.
- Coordinator leaves last, terminating the Phaser per default behavior.

### 5.3. Safe scope of finally in the example

The example demonstrates successful operations and a controlled normal exit path. `registered` is a **logical party ownership** flag, not state attached by Phaser to a Thread. In production code:
- If a worker might call `arrive()` before an error occurs in the same phase, do not call `arriveAndDeregister()` right inside `finally` **for the same phase** and accidentally report arrival a second time.
- Once `arriveAndAwaitAdvance()` has finished and a new phase has started, deregistering in the new phase is valid.
- If an application-overridden `onAdvance()` can throw unchecked exceptions or the workflow has mid-operation cancellation, maintain a per-party state machine to avoid double arrivals.
- When a worker fails and cannot safely leave the barrier healthy, the cleaner strategy is usually **`forceTermination` and reporting the failure to all workers**, rather than pretending work succeeded.

Do not turn the `finally` snippet of a simple example into a blind "always deregister on any error" rule.

## 6. The last party leaving can terminate the Phaser

`Phaser` calls `onAdvance()` by default when a phase has enough arrivals, and the default `onAdvance` returns true when **registered parties equal 0** due to deregistration. At that point:
- `isTerminated()` becomes true.
- `getPhase()` becomes negative (representing the terminated state).
- Subsequent synchronization calls no longer wait at the barrier and instead return appropriate negative values.
- `register()` after termination does **not** register new parties; it returns a negative value.
- You cannot "reopen" the same default terminated Phaser merely by calling register.

### 6.1. Program 4 — last party leaves and late register is rejected

Save as `PhaserLastPartyDemo.java`:

```java
import java.util.concurrent.Phaser;

public class PhaserLastPartyDemo {
    public static void main(String[] args) {
        Phaser p = new Phaser(1);
        System.out.println("beforeParties=" + p.getRegisteredParties());
        int returned = p.arriveAndDeregister();
        System.out.println("dropReturned=" + returned);
        System.out.println("afterParties=" + p.getRegisteredParties());
        System.out.println("terminated=" + p.isTerminated());
        System.out.println("negativePhase=" + (p.getPhase() < 0));
        int lateRegistration = p.register();
        System.out.println("lateRegisterRejected=" + (lateRegistration < 0));
        System.out.println("partiesStillZero=" + (p.getRegisteredParties() == 0));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserLastPartyDemo.java
java PhaserLastPartyDemo
```

Verified stdout:

```text
beforeParties=1
dropReturned=0
afterParties=0
terminated=true
negativePhase=true
lateRegisterRejected=true
partiesStillZero=true
```

**Distinction to keep in mind:** `new Phaser(0)` initially creates a Phaser with no parties that is **not terminated**. It can accept a first party via `register()`. By contrast, `new Phaser(1)` followed by `arriveAndDeregister()` of the last party makes the Phaser **terminated** by default. Both states have 0 parties, yet they do not share the same semantics.

### 6.2. When should Phaser stay active despite temporarily having 0 parties?

If an application has multiple waves of workers arriving and leaving, needing to support "zero parties" and re-registering later, you can override `onAdvance` to return false:

```java
Phaser reusable = new Phaser(1) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return false;
    }
};
```

This is a snippet. It disables the **default termination behavior when parties hit 0**; the application must explicitly decide when to stop via `forceTermination()` or another termination condition override. Keeping a Phaser permanently unterminated with nobody managing its lifecycle can create business-level resource/logic leaks.

### 6.3. Program 5 — overriding onAdvance to re-register

Save as `PhaserNonTerminatingDemo.java`:

```java
import java.util.concurrent.Phaser;

public class PhaserNonTerminatingDemo {
    public static void main(String[] args) {
        Phaser p = new Phaser(1) {
            @Override protected boolean onAdvance(int phase, int registeredParties) {
                return false; // Keep the phaser reusable with zero parties
            }
        };
        int leftAt = p.arriveAndDeregister();
        System.out.println("firstDropPhase=" + leftAt);
        System.out.println("partiesAfterDrop=" + p.getRegisteredParties());
        System.out.println("stillActive=" + !p.isTerminated());
        System.out.println("advancedPhase=" + p.getPhase());
        int newRegistration = p.register();
        System.out.println("newRegistrationPhase=" + newRegistration);
        System.out.println("newParties=" + p.getRegisteredParties());
        p.arriveAndDeregister();
        System.out.println("phaseAfterSecondDrop=" + p.getPhase());
        p.forceTermination();
        System.out.println("terminatedAfterForce=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserNonTerminatingDemo.java
java PhaserNonTerminatingDemo
```

Verified stdout:

```text
firstDropPhase=0
partiesAfterDrop=0
stillActive=true
advancedPhase=1
newRegistrationPhase=1
newParties=1
phaseAfterSecondDrop=2
terminatedAfterForce=true
```

**Explanation:** The first wave withdrew completely, yet the Phaser did not terminate because `onAdvance` always returned false. A new party registered in phase 1 and left in that phase, advancing to phase 2; finally the application explicitly called `forceTermination()`.

**Warning when overriding:** The Javadoc does not guarantee behavior when calling `register()`, arrival, or waiting methods on the **same Phaser** from inside `onAdvance()`. Keep the callback short, avoid long blocking, and do not re-enter the Phaser from the callback. Overriding the termination policy should follow a business contract, not treat "always false `onAdvance`" as a universal default.

## 7. Already deregistered, yet still able to wait for the phase via awaitAdvance

An easily confused case: a task wants to **leave the group** so it does not join future rounds, yet still needs to know those remaining have **completed the current phase** before proceeding with independent work.

The API allows combining:

```java
int arrivalPhase = phaser.arriveAndDeregister();
int next = phaser.awaitAdvance(arrivalPhase);
```

This is a snippet. `arriveAndDeregister()` records arrival and removes the party. `awaitAdvance(arrivalPhase)` afterward **only waits/observes** the phase transition, adding no new party and performing no extra arrival. This matches the pattern documented in the `Phaser` Javadoc.

Calling `awaitAdvance(phase)` does not require the caller to be registered. It returns immediately if the current phase already differs from the passed value or the Phaser has terminated. If you pass a wrong or stale phase value, it may return immediately instead of waiting for what you thought.

### 7.1. Program 6 — leave then wait for the remaining parties

Save as `PhaserDeregisterThenAwaitDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class PhaserDeregisterThenAwaitDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(3); // Two parties stay; one leaves
        int previous = p.arriveAndDeregister();
        AtomicInteger advanced = new AtomicInteger(Integer.MIN_VALUE);
        CountDownLatch started = new CountDownLatch(1);
        Thread observer = new Thread(() -> {
            started.countDown();
            advanced.set(p.awaitAdvance(previous)); // Observing only; not registered
        }, "observer");
        observer.start();
        if (!started.await(2, TimeUnit.SECONDS)) throw new AssertionError("not started");
        p.arrive();
        p.arrive();
        observer.join(2_000);
        if (observer.isAlive()) throw new AssertionError("observer stuck");
        System.out.println("deregisterAtPhase=" + previous);
        System.out.println("observedNextPhase=" + advanced.get());
        System.out.println("stillRegisteredParties=" + p.getRegisteredParties());
        p.arriveAndDeregister();
        p.arriveAndDeregister();
        System.out.println("terminatedAfterRemainingLeave=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserDeregisterThenAwaitDemo.java
java PhaserDeregisterThenAwaitDemo
```

Verified stdout:

```text
deregisterAtPhase=0
observedNextPhase=1
stillRegisteredParties=2
terminatedAfterRemainingLeave=true
```

There are three logical parties initially. One party leaves at phase 0; the observer does not become a registered party. The remaining two parties arrive, phase moves to 1; the observer receives the phase transition notification. At phase 1 there are still **2 registered parties**. They leave afterward and only then does the phaser terminate.

### 7.2. When should `awaitAdvance` not be used indefinitely?

If a remaining party crashes, plain `awaitAdvance` can wait forever. With application deadlines, use `awaitAdvanceInterruptibly(phase,timeout,unit)` to time out or handle interruption. Have a clear policy on timeout:
- Do not assume timeout auto-deregisters or force-terminates.
- If `arrive()` was already recorded in that phase, never call `arriveAndDeregister()` again in the same phase to "withdraw on behalf of" another party.
- If the barrier cannot safely proceed after an error, the coordinator can call `forceTermination()` and signal full-group cancellation.
- If it is only an unregistered observer, an observer's timeout does not alter party counts.

## 8. Timeout/interrupted wait does not automatically withdraw a party

`Phaser` has:
- `awaitAdvance(phase)`: waits for phase transition even if the waiting thread is interrupted; does not break the barrier on interrupt.
- `awaitAdvanceInterruptibly(phase)`: can throw `InterruptedException`.
- `awaitAdvanceInterruptibly(phase, timeout, TimeUnit)`: can throw `InterruptedException` or `TimeoutException`.
- `arriveAndAwaitAdvance()`: arrives and waits, equivalent in effect to `awaitAdvance(arrive())`.

Key shared rule in the Javadoc: exceptions during interruptible/timed waits **do not automatically change Phaser state**. Thus `Future.cancel(true)` or `Thread.interrupt` is not an automatic deregistration strategy when a task is already registered.

### 8.1. Program 7 — timeout after arrive does not change party counts

Save as `PhaserTimedAwaitDemo.java`:

```java
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class PhaserTimedAwaitDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(2); // Logical A and B
        int aArrivedAt = p.arrive(); // A arrived, does not withdraw
        boolean didTimeOut = false;
        try {
            p.awaitAdvanceInterruptibly(aArrivedAt, 50, TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            didTimeOut = true;
        }
        System.out.println("timedOut=" + didTimeOut);
        System.out.println("partiesAfterTimeout=" + p.getRegisteredParties());
        System.out.println("unarrivedAfterTimeout=" + p.getUnarrivedParties());
        p.arriveAndDeregister(); // Logical B withdraws from phase 0
        System.out.println("phaseAfterBLeaves=" + p.getPhase());
        System.out.println("partiesAfterBLeaves=" + p.getRegisteredParties());
        p.arriveAndDeregister(); // A leaves in phase 1, NOT again in phase 0
        System.out.println("terminatedAfterALeaves=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserTimedAwaitDemo.java
java PhaserTimedAwaitDemo
```

Verified stdout:

```text
timedOut=true
partiesAfterTimeout=2
unarrivedAfterTimeout=1
phaseAfterBLeaves=1
partiesAfterBLeaves=1
terminatedAfterALeaves=true
```

In phase 0, party A called `arrive()` and stayed registered. `awaitAdvanceInterruptibly` expired after 50 ms because party B had not arrived. **Phaser did not auto-decrement parties**: registered=2, unarrived=1 remained. Party B actually called `arriveAndDeregister()`, advancing the phase to 1. Only then could party A call `arriveAndDeregister()` in **phase 1**, rather than making another arrival in phase 0.

**Mistake to avoid:**

```java
int phase = phaser.arrive();
try {
    phaser.awaitAdvanceInterruptibly(phase, 100, TimeUnit.MILLISECONDS);
} catch (TimeoutException e) {
    phaser.arriveAndDeregister(); // WRONG: can report arrival twice in the same phase!
}
```

This is an **anti-pattern snippet**, not a program to run. Since the party already arrived in the current phase, deregistering right inside `catch` can cause a double arrival and accidentally advance the phase while another party isn't done. Depending on counter state, Java might detect the bug on the current operation or **a later operation**; never rely on exceptions to protect ownership.

A system wanting to cancel all rounds on timeout can call `forceTermination()` once from the owner/coordinator so other waiters exit rather than trying to recalculate party counts from late callbacks.

## 9. Worker error: normal exit or forceTerminate?

There are two very different kinds of ending:

**Normal exit:** The worker finishes its work and does not need to join later phases. It calls `arriveAndDeregister()`. The remaining parties continue and wait for each other normally.

**Error making the workflow untrustworthy:** The worker failed to complete its responsibility, and a phase requires all results/side effects to proceed. If the worker errors, deregistering "as if done" could let other workers cross the barrier with missing data. When a failure is **fatal** at the business level, record the error and call `forceTermination()` to release all waiters, then report failure to the caller.

### 9.1. `forceTermination()` preserves party counts

Per the Javadoc, `forceTermination()`:
- transitions the Phaser to terminated, releasing waiters;
- does not alter `registeredParties`;
- has no additional effect on repeated calls;
- propagates termination across the whole structure in related tiered Phasers;
- causes subsequent synchronization calls to return negative phases.

If after `forceTermination`, `getRegisteredParties()==2`, that does **not** mean "two workers are still alive", nor is it necessarily a token leak. It is simply that the count is not altered on forced termination. To observe whether workers actually stopped, track `Future`, thread lifecycle, and resource cleanup separately.

### 9.2. Program 8 — worker error releases coordinator

Save as `PhaserFailureTerminationDemo.java`:

```java
import java.util.concurrent.Phaser;
import java.util.concurrent.atomic.AtomicReference;

public class PhaserFailureTerminationDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(2); // Coordinator and worker
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread worker = new Thread(() -> {
            try {
                throw new IllegalStateException("synthetic worker failure");
            } catch (RuntimeException e) {
                failure.set(e);
                p.forceTermination();
            }
        }, "failing-worker");
        worker.start();
        int result = p.arriveAndAwaitAdvance();
        worker.join(2_000);
        if (worker.isAlive()) throw new AssertionError("worker did not stop");
        System.out.println("failureObserved=" + (failure.get() != null));
        System.out.println("waiterReleasedByTermination=" + (result < 0));
        System.out.println("terminated=" + p.isTerminated());
        System.out.println("registeredCountsUnchanged=" + (p.getRegisteredParties() == 2));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserFailureTerminationDemo.java
java PhaserFailureTerminationDemo
```

Verified stdout:

```text
failureObserved=true
waiterReleasedByTermination=true
terminated=true
registeredCountsUnchanged=true
```

The worker simulates an error, stores the cause, and calls `forceTermination`; the coordinator does not wait for an arrival from the failed worker. The example avoids treating `arriveAndDeregister()` as reasonable error handling: a failed party must not pretend it produced a valid result when the phase requires that result.

### 9.3. Errors must be reported through a separate channel

Phaser only synchronizes phases; it **does not store failure reasons**. If `forceTermination` makes `arriveAndAwaitAdvance()` return negative, callers still must read the failure from `Future.get()`, `AtomicReference<Throwable>`, or a result channel with a clear contract. Never treat "Phaser terminated" solely as success or timeout; it could be normal last-party shutdown or a fatal failure.

## 10. No party identity: preventing double deregistration

`Phaser` does not know "party A belongs to Thread T1". Suppose `new Phaser(2)` and A's code calls `arriveAndDeregister()` twice in the same phase; the second call can consume the awaited slot of **party B**, and the API is not guaranteed to detect "A is withdrawing twice". Worse, the barrier could advance prematurely with B's data unprepared.

How to prevent this:
- Each registration has a **single owner** at the application layer.
- Maintain `ACTIVE`/`ARRIVED`/`DEREGISTERED` state per phase.
- Never call `arriveAndDeregister()` after a logical party has already deregistered.
- Never call `arrive()` twice in the same phase.
- If a task executes multiple phases, update phase state from barrier results and handle errors in a coordinated way.
- If multiple callbacks can handle cancellation concurrently, use a guard like `AtomicBoolean.compareAndSet` for **one final deregistration**.
- Never use `getRegisteredParties()` as proof of ownership to decide how many times to deregister.

### 10.1. Program 9 — a one-shot party handle with idempotent close

This is an **illustrative wrapper specifically for single-round membership**: each handle calls `register()` for one slot, and `close()` calls `arriveAndDeregister()` on behalf of that slot **at most once**. It is not a complete abstraction for tasks spanning multiple phases; if a task already arrived in the current phase, state-aware cleanup as above is required.

Save as `PhaserPartyLeaseDemo.java`:

```java
import java.util.concurrent.Phaser;
import java.util.concurrent.atomic.AtomicBoolean;

public class PhaserPartyLeaseDemo {
    static final class OneShotParty implements AutoCloseable {
        final Phaser phaser;
        final AtomicBoolean active = new AtomicBoolean(true);
        OneShotParty(Phaser phaser) {
            this.phaser = phaser;
            int phase = phaser.register();
            if (phase < 0) throw new IllegalStateException("phaser terminated");
        }
        @Override public void close() {
            if (active.compareAndSet(true, false)) {
                phaser.arriveAndDeregister();
            }
        }
    }
    public static void main(String[] args) {
        Phaser p = new Phaser();
        OneShotParty a = new OneShotParty(p);
        OneShotParty b = new OneShotParty(p);
        System.out.println("initialParties=" + p.getRegisteredParties());
        a.close();
        System.out.println("afterFirstClose=" + p.getRegisteredParties());
        a.close(); // One-shot guard; do NOT deregister a different party
        System.out.println("afterDuplicateClose=" + p.getRegisteredParties());
        b.close();
        System.out.println("afterLastClose=" + p.getRegisteredParties());
        System.out.println("terminated=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserPartyLeaseDemo.java
java PhaserPartyLeaseDemo
```

Verified stdout:

```text
initialParties=2
afterFirstClose=1
afterDuplicateClose=1
afterLastClose=0
terminated=true
```

Two handles register two slots. `a.close()` drops from 2 to 1. Calling `a.close()` again **does not** drop from 1 to 0 thanks to the `AtomicBoolean` in the wrapper. Only when `b.close()` runs does the last party leave. This is **application-layer management of logical party identity**; Phaser itself does not issue a `RegistrationToken` object.

### 10.2. Risks of using AutoCloseable for multi-phase workers

`OneShotParty.close()` assumes the handle **has not yet reported any arrival in the current phase**. For a real worker that already called `arrive()` and is waiting, closing inside `catch`/`finally` of the same phase would be a **second arrival**. A multi-phase wrapper must store the current phase and arrived state, synchronize with callbacks/failures, and define resolution if the phase cannot complete. More simply, use `forceTermination` when the whole group must abort.

## 11. Phaser hierarchy: empty child automatically deregisters from parent

`Phaser` supports tree structures (*tiered phasers*) to reduce contention when there are very many parties. A child created with `new Phaser(parent, n)` where `n>0` is **registered as one party on its parent**. When the child reaches zero parties via `arriveAndDeregister()`, the child **automatically deregisters from its parent**.

This matters because if a child did not deregister from its parent, the parent could keep waiting for a branch with no workers left.

### 11.1. Program 10 — child runs out of parties, parent count decreases

Save as `PhaserTieredDropDemo.java`:

```java
import java.util.concurrent.Phaser;

public class PhaserTieredDropDemo {
    public static void main(String[] args) {
        Phaser parent = new Phaser(1); // Coordinator at parent
        Phaser child = new Phaser(parent, 2);
        System.out.println("parentInitiallyRegistered=" + parent.getRegisteredParties());
        child.arriveAndDeregister();
        System.out.println("childPartiesAfterOneDrop=" + child.getRegisteredParties());
        System.out.println("parentAfterOneDrop=" + parent.getRegisteredParties());
        child.arriveAndDeregister();
        System.out.println("childPartiesAfterLastDrop=" + child.getRegisteredParties());
        System.out.println("parentAfterChildZero=" + parent.getRegisteredParties());
        parent.arriveAndDeregister();
        System.out.println("parentTerminated=" + parent.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PhaserTieredDropDemo.java
java PhaserTieredDropDemo
```

Verified stdout:

```text
parentInitiallyRegistered=2
childPartiesAfterOneDrop=1
parentAfterOneDrop=2
childPartiesAfterLastDrop=0
parentAfterChildZero=1
parentTerminated=true
```

Parent starts with coordinator (1) plus child (1) = 2 parties. Child has two internal parties; dropping one leaves one, so parent remains 2. Child drops its last party => child has no parties left and auto-deregisters from parent, leaving parent at 1. Coordinator leaves last, and parent terminates.

### 11.2. Do not manually "deregister parent on behalf of child" a second time

Once a child is linked to a parent, registration/deregistration with the parent is managed automatically by Phaser. Never manually call `parent.arriveAndDeregister()` for the child **outside** the caller's own parent slot, or you will cause double deregistration and risk premature phase advance.

### 11.3. Party limit in the current implementation

The Java SE 17 Javadoc documents that the current `Phaser` implementation limits a single Phaser to a maximum of **65,535 parties**. Calling `register()`/`bulkRegister()` beyond that limit can throw `IllegalStateException`. For very large workloads, use tiered phasers or organize groups hierarchically rather than trying to register past the cap. This limit is a documented JDK implementation property, not advice to register tens of thousands of parties for a small workload.

## 12. Registering before submit and handling ExecutorService task rejection

A common bug:
1. Main calls `phaser.register()`.
2. `executor.submit(...)` is rejected due to pool shutdown or queue capacity.
3. The task never runs, so nobody deregisters the newly registered slot.
4. Remaining parties wait at the barrier indefinitely.

You must **remove the registration** if ownership was never handed off to the task. A one-shot logic pattern:

```java
phaser.register(); // Caller owns a newly created party slot.
try {
    executor.execute(() -> {
        try {
            doOneShotWork();
        } finally {
            phaser.arriveAndDeregister(); // Worker owns exactly this slot now.
        }
    });
} catch (RejectedExecutionException rejected) {
    phaser.arriveAndDeregister(); // Task was never accepted, caller still owns slot.
    throw rejected;
}
```

This is a **snippet** requiring declarations for `Phaser phaser`, `Executor executor`, `doOneShotWork`, and imports; **only safe when the task does not arrive earlier before `finally`**. If `execute` is accepted and the task fails inside `doOneShotWork`, deregistering may represent a policy of "this worker exits and its result isn't needed"; if the task's output is mandatory for another round, add an error signal and call `forceTermination()` to abort rather than pretending it succeeded.

For `ExecutorService.submit`, canceling the returned `Future` does not auto-deregister the party in all cases, especially if canceled before starting. Manage ownership in the wrapper/submission protocol, handling rejection, pre-start cancellation, and post-completion cleanup with state guards.

## 13. Phases, memory visibility, and waiting semantics

The `Phaser` Javadoc specifies *memory consistency effects*: actions prior to any form of `arrive` **happen-before** the corresponding phase advance and actions in `onAdvance`, which **happen-before** actions after the phase advance. Thus the barrier can provide memory synchronization between tasks at phase boundaries.

**However, leaving a party does not equal waiting:**
- A worker calling `arriveAndDeregister()` and immediately using data that remaining workers will write **afterward** is not guaranteed visibility merely because it deregistered.
- If it needs to see results at the end of the phase, the worker can call `awaitAdvance(arrivalPhase)` after deregistering, or synchronize via `Future`/latch/volatile/locks per contract.
- Shared mutable variables still require thread-safe design; Phaser does not automatically make all accesses to shared collections safe.
- `getRegisteredParties()` and `getUnarrivedParties()` are monitoring snapshots, not substitutes for happens-before/waiting.

### 13.1. onAdvance is no place for long blocking

`onAdvance` is invoked by the party that completes the phase. If the callback blocks for long, phase advances and waiters are delayed. Do not call `register`/arrival/await on the same Phaser inside `onAdvance`, as the documentation states behavior is unspecified. Keep work brief, deterministic, and aligned with termination policy.

## 14. Minimal state machine for a party

```text
UNREGISTERED
     |
     | register or bulkRegister before submit
     v
REGISTERED_UNARRIVED (phase p)
     |                  \
     | arrive()          \ arriveAndDeregister()
     v                    \
ARRIVED_WAITING (p)        \--> DEREGISTERED
     |                         | (does not wait itself)
     | awaitAdvance(p)         v
     v                       May awaitAdvance(p) as an observer
REGISTERED_UNARRIVED (phase p+1)
     |
     +-- continue next round
     +-- deregister once (if not yet arrived in this phase)
     |
     +-- fatal error --> forceTermination() decided by coordinator
```

This is an **application-level logical state machine**. `Phaser` does not keep a per-party enum internally. The `ARRIVED_WAITING` state of a party must not be handled by another `arriveAndDeregister()` right in phase `p`, as that reports a second arrival; wait for a valid phase advance or terminate the whole group per failure policy.

### 14.1. Three policies to state explicitly in code reviews

1. **Normal completion:** Party finishes and skips later phases; deregisters once.
2. **Recoverable cancellation:** Party has not arrived yet and can withdraw without breaking invariants; coordinator knows this party is not needed for output.
3. **Fatal failure:** Missing result invalidates the entire phase; `forceTermination` + failure propagation is a more appropriate policy than deregistering as success.

Depending on business rules, cancellation may fall into group 2 or 3. No single policy applies mechanically to all problems.

## 15. Common wrong examples and fixes

### 15.1. Wrong: calling arrive then deregister in the same phase

```java
int p = phaser.arrive();
if (cancelled) {
    phaser.arriveAndDeregister(); // WRONG: one party arrives twice in phase p
}
```

This is an **anti-pattern snippet**. Track which phase the party already arrived in. If the phase cannot finish due to cancellation, force-terminate per policy or let the party wait for the phase transition before deregistering in the new phase.

### 15.2. Wrong: deregistering again in both catch and finally

```java
try {
    work();
    phaser.arriveAndDeregister();
} catch (RuntimeException ex) {
    phaser.arriveAndDeregister(); // May add dereg even when work already withdrew
    throw ex;
} finally {
    phaser.arriveAndDeregister(); // Further corrupts counts, even worse
}
```

This is an anti-pattern; if one-shot cleanup is needed, place deregister in **a single** `finally` and ensure the body has no prior arrival. If competing paths exist, use an ownership guard rather than letting both exception handler and `finally` decrement.

### 15.3. Wrong: deregistering the coordinator and assuming Phaser always stays alive

```java
Phaser p = new Phaser(1);
p.arriveAndDeregister();
p.register(); // Cannot register new parties: default Phaser is terminated
```

This is an anti-pattern when expecting reuse. To allow zero parties and then re-register, override `onAdvance` to return false or create a new Phaser per application lifecycle.

### 15.4. Wrong: waiting indefinitely after a party vanishes

```java
Phaser p = new Phaser(2);
p.arriveAndAwaitAdvance(); // Another party never arrives -> waits forever
```

This is an anti-pattern when remaining code never reports arrival/deregister/termination. Ensure proper task lifecycle, cancellation paths, and a way to release the group on failure. Never use `Thread.sleep` hoping a barrier expires on its own.

### 15.5. Wrong: treating registered count as running threads

`getRegisteredParties()==3` is only the number of registration slots. Three parties could belong to one thread, or one party could be processed across multiple threads. To know whether tasks finished, check `Future`/executor lifecycle, not Phaser party count.

## 16. Table of exceptions and behaviors to distinguish

| Symptom / exception | Why it happens | Correct action |
| --- | --- | --- |
| `IllegalStateException` | Exceeded max parties, or unarrived/registered went negative from bad arrivals | Fix ownership and base cases; do not blindly retry |
| `arriveAndDeregister()` returns negative | Phaser already terminated | Do not treat as a successful deregistration in an open phase |
| `register()` returns negative | Phaser terminated; registration had no effect | Create a new Phaser or adjust lifecycle policy |
| `isTerminated()==true` after last party | Default termination when parties drop to 0 | Expected if workflow completely finished |
| `isTerminated()==true` from `forceTermination` | Coordinator forced whole group to stop | Read failure cause and clean up |
| `TimeoutException` from `awaitAdvanceInterruptibly` | Waiter expired; Phaser state did not auto-change | Coordinate cancel/`forceTermination` per policy |
| `InterruptedException` from interruptible await | Waiter interrupted; does not auto-deregister | Propagate/restore interrupt and avoid double arrival |
| `awaitAdvance()` unresponsive | Party still unarrived or nobody force-terminated | Diagnostics, bounded wait/termination policy |
| Unexpected counts | Register before rejected submit; double dereg; still-registered party | Manage membership ownership explicitly |
| Unexpected phase advance | One party arrived twice or registration race | Guard logical party/phase states |
| `forceTermination()` still reports `registered>0` | Per API, termination does not alter registered count | Do not treat as evidence of a task leak |
| Empty child lowers parent party count | Automatic tiered deregistration | Do not deregister parent on child's behalf again |

### 16.1. Why not just catch IllegalStateException?

The Javadoc states that an unregistered party calling `arrive()/arriveAndDeregister()` is a **usage error**, yet some mistakes may only surface as `IllegalStateException` in a **later operation**, or never throw at all. Therefore exceptions are not an identity-verification tool. Testing and application-level state guards are mandatory.

## 17. Testing concurrency without relying on lucky timing

A reliable test for `arriveAndDeregister()` should:
- Initialize explicit party counts and define who owns each slot.
- Use `CountDownLatch` to ensure test threads have started before main takes the next step.
- Use `Future.get(timeout)` or `Thread.join(timeout)` so tests never hang forever.
- Never infer thread scheduling from `println` order across threads.
- Verify phases and party counts at **coordinated** points.
- Avoid reading snapshot counts amid concurrent arrivals and asserting arbitrary absolute values.
- On errors/cancellation, separately inspect Phaser termination, task `Future` outcomes, and executor shutdown.
- After tests, call `forceTermination()` if needed to unblock waiters, then shut down the executor with a timeout.
- Do not abuse `Thread.sleep` instead of `CountDownLatch` for coordination.
- Run repeatedly and include race/registration edge cases in CI.

### 17.1. What cannot be verified using isTerminated alone?

`isTerminated()` does not tell you whether workers succeeded, outputs were right, exceptions propagated, or executor threads stopped. Tests must separately verify business outputs, `Future`s, and cleanup. Even when terminated, registered count may remain positive after `forceTermination`.

## 18. Comparing Phaser with other tools

| Tool | When it fits | How Phaser deregister differs |
| --- | --- | --- |
| `CountDownLatch` | Wait once for a group of tasks | Latch does not reset across phases and has no dynamic party registration |
| `CyclicBarrier` | Fixed N threads meeting repeatedly | Not designed for party count changing flexibly after each round |
| `Phaser` | Multiple rounds, changing party counts, subgroups | `arriveAndDeregister` both arrives and leaves subsequent phases |
| `CompletableFuture` | Coordinating async results/tasks | Not an N-party reusable phased barrier |
| `Structured concurrency` (if runtime supported) | Scoped parent/child task lifecycle management | Does not replace Phaser when a multi-round barrier with dynamic parties is needed |

In Java 17, `Phaser` is a stable API in `java.base`; no preview features are required. Avoid describing Java 17 as having a stable structured concurrency API equivalent to Phaser: as of Java 17, that is not a direct replacement for deregistering across phases.

## 19. Performance and scalability

`Phaser` supports flexible registration/withdrawal, yet every arrival has synchronization cost. Do not create a phase for every tiny calculation across huge worker counts expecting zero overhead.

Some factors:
- Phases per second and parties per phase.
- Frequency of register/deregister (high churn can cause contention).
- Cost of `onAdvance`, which should not block.
- Whether tiered phasers are needed to reduce contention at very high party counts.
- Number of waiting threads, parallelism limits of `ForkJoinPool` or `ExecutorService`.
- Presence of a coordinator party keeping the phaser alive yet risking deadlock if it forgets to arrive.
- Full-abort strategy when a worker fails.
- Risk of a worker being canceled before running after its slot was registered.
- Need to isolate worker groups per pipeline/task batch rather than reusing one Phaser with unclear ownership.

The Javadoc notes `Phaser` works with `ForkJoinPool`, and progress is guaranteed when parallelism suffices for the number of simultaneously blocked parties. Never use a pool too small for many tasks that all wait at the barrier before remaining tasks get scheduled; that causes starvation unfixable by `arriveAndDeregister` alone.

## 20. Code review checklist

1. Are logical parties distinguished from Threads?
2. Is an owner defined for every `register()`?
3. Are registrations done before tasks start needing synchronization?
4. Is the slot removed if submission is rejected?
5. Are `arrive()`, `arriveAndAwaitAdvance()`, and `arriveAndDeregister()` clearly distinguished?
6. Did the departing worker truly finish its responsibility in the current phase?
7. Is any worker still using the Phaser in later phases accidentally deregistered?
8. Is `arriveAndDeregister` called exactly once per logical party?
9. Is double arrival avoided (both `arrive()` and deregister in the same phase)?
10. Are competing callbacks/cancellation paths guarded?
11. Is it understood that `arriveAndDeregister` does not wait?
12. If leaving and then waiting is desired, is `awaitAdvance(returnedPhase)` used?
13. Are negative phase returns / termination handled?
14. Is it understood that the last party leaving terminates a default Phaser?
15. If re-registering from zero is needed, is `onAdvance` intentionally overridden or a new phaser created?
16. Are calls back into Phaser methods inside `onAdvance` avoided?
17. Is the `onAdvance` callback kept fast and non-blocking?
18. If a party times out after `arrive`, is immediate deregistration in the same phase avoided?
19. Is it understood that `awaitAdvanceInterruptibly` timeout/interrupt does not change registered count?
20. Are clear policies defined for recoverable withdrawal vs. fatal failure?
21. On fatal failure, is the cause propagated and `forceTermination` called by the owner?
22. Is it understood that `forceTermination` does not decrement registered counts?
23. Are `Future`/`ExecutorService` used to confirm actual tasks have stopped?
24. Are `getRegisteredParties/getUnarrivedParties` used strictly for monitoring, not synchronization control?
25. Is automatic parent-child deregistration handled when a child drops to zero?
26. Is double-deregistering the parent avoided?
27. Is the party limit checked (implementation 65,535)?
28. Is indefinite barrier waiting avoided when a worker vanishes?
29. Do tests use latches/futures/deadlines rather than sleep-based race assumptions?
30. Are executors/threads cleaned up after the Phaser completes?

## 21. Knowledge self-check

**Q1.** Does `arriveAndDeregister()` wait for other parties?  
**Answer:** No, the method records arrival and removes the registration slot without waiting at the barrier.

**Q2.** How does it differ from `arrive()`?  
**Answer:** `arrive()` does not remove the party from subsequent phases.

**Q3.** How does it differ from `arriveAndAwaitAdvance()`?  
**Answer:** The latter both arrives and waits, and stays registered.

**Q4.** Is the returned `int` value the new phase or the arrival phase?  
**Answer:** The phase in which the arrival was recorded; it may differ from `getPhase()` immediately afterward.

**Q5.** After `new Phaser(3)`, one arrive and one deregister, what are registered/unarrived?  
**Answer:** registered 2, unarrived 1, if the phase has not advanced yet.

**Q6.** Does a deregistered worker need to arrive in later phases?  
**Answer:** No; to rejoin, it must re-register appropriately while the Phaser is active.

**Q7.** What happens to a default Phaser when the last party leaves?  
**Answer:** Terminated by default `onAdvance`.

**Q8.** Does `register()` after termination revive the Phaser?  
**Answer:** No; returns a negative value and does not register.

**Q9.** Want zero parties while staying active to accept new registrations?  
**Answer:** Create an `onAdvance` policy returning false, or create a new Phaser when appropriate.

**Q10.** Can you call `awaitAdvance(arriveAndDeregister())`?  
**Answer:** Yes; waits for the phase transition after leaving without re-registering.

**Q11.** Does an `awaitAdvanceInterruptibly` timeout auto-deregister the party?  
**Answer:** No.

**Q12.** Is calling `arrive()` and then `arriveAndDeregister()` in the same phase on timeout safe?  
**Answer:** No; risks double arrival.

**Q13.** Does Phaser store a list of registered Thread IDs?  
**Answer:** No, it only manages counters, not identity.

**Q14.** How do you prevent two code paths from deregistering the same slot?  
**Answer:** Clear ownership and a guard such as `AtomicBoolean`/party state.

**Q15.** Should a worker that fails on mandatory output deregister normally?  
**Answer:** Usually no; fail-fast/`forceTermination` and failure propagation are needed.

**Q16.** Does `forceTermination` automatically decrement registered counts?  
**Answer:** No.

**Q17.** When a child phaser runs out of parties, what automatically happens on the parent?  
**Answer:** The child auto-deregisters from the parent per tiered behavior.

**Q18.** Is `getUnarrivedParties()` reliable after termination?  
**Answer:** No; Javadoc says the value can be meaningless/arbitrary.

**Q19.** Why register before submit?  
**Answer:** Prevents the phase from advancing before the task joins; if submit is rejected, deregister the slot.

**Q20.** Can Phaser be used stably on Java 17?  
**Answer:** Yes, `java.util.concurrent.Phaser` has been in Java SE since Java 7 and remains supported.

## 22. Hands-on exercises

### Exercise A — counter timeline

Run `PhaserCountsDemo`, write a table of phase/registered/unarrived before and after each call; explain why `deregReturned=0` yet `getPhase` can become 1 after the final arrival.

### Exercise B — non-waiting

Run `PhaserNonBlockingDemo`, replace the final party's `arrive()` with `arriveAndDeregister()`; observe the phase advance and remaining registered count. Do not change ownership carelessly.

### Exercise C — worker leaving early

Run `PhaserMultiRoundDemo`, have the short worker run two rounds instead of one. Ensure the coordinator and long worker still pass through three phases and the Phaser ultimately terminates.

### Exercise D — last party and lifecycle

Run `PhaserLastPartyDemo`; try `new Phaser(0)` and `register()` before any deregistration, comparing with registering after default termination.

### Exercise E — onAdvance policy

Run `PhaserNonTerminatingDemo`; replace `return false` with `return registeredParties == 0` and describe why you cannot re-register after the zero-party transition.

### Exercise F — leave then wait

Run `PhaserDeregisterThenAwaitDemo`; replace `awaitAdvance` with an interruptible timed await and describe handling `TimeoutException` without re-registering the party.

### Exercise G — timeout does not auto-mutate state

Run `PhaserTimedAwaitDemo`; after timeout explain why registered stays 2 and unarrived stays 1, then replace B's deregister with B's arrive.

### Exercise H — fail-fast

Run `PhaserFailureTerminationDemo`; track the failure cause separately alongside `isTerminated`, and verify `registeredCount` does not change after `forceTermination`.

### Exercise I — preventing double deregistration

Run `PhaserPartyLeaseDemo`; remove the `AtomicBoolean` guard in an isolated experiment and explain the risk of closing party B's slot by mistake. Restore the guard before deploying.

### Exercise J — tiered Phaser

Run `PhaserTieredDropDemo`; change the child from two to three parties, verifying the parent count does not drop until the child reaches zero.

### Exercise K — pre-start cancellation

Create an already-shutdown `ExecutorService` and try submitting a task after `register()`. Catch `RejectedExecutionException` and deregister the slot in the caller; verify no phantom party remains.

### Exercise L — multiple phases and post-arrival failure

Design a state machine per logical party with unarrived/arrived/deregistered states. When timed await fails after arrival, disallow double arrival; describe when to call `forceTermination`.

## 23. Official Java documentation

- [Oracle Java SE 17 — Phaser](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): `arriveAndDeregister`, counts, `onAdvance`, termination, tiering, waiting, memory effects, and max party limit.
- [Oracle Java SE 17 — CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordination in concurrency test examples.
- [Oracle Java SE 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing task submission, futures, and shutdown.
- [Oracle Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get` and cancellation.
- [Oracle Java SE 17 — TimeUnit](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): timed waits.
- [Oracle Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): relationship between pool parallelism and tasks that can block at a Phaser.

**Conclusion:** `arriveAndDeregister()` is how a logical party **both reports arrival and leaves subsequent phases without waiting**. It keeps remaining workers from being tied down by a participant that has already finished. Safe withdrawal requires managing ownership and phase state: never report arrival/deregister twice, never assume timeout/interruption auto-withdraws the group, distinguish normal withdrawal from fatal failure, understand last-party termination, and account for automatic parent-child behavior with tiered Phasers. Properly designed, `Phaser` remains a well-suited multi-phase dynamic-party synchronization tool for modern Java.
