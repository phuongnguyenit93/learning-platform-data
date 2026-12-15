# Termination Conditions and Customizing `onAdvance` in Java `Phaser`

## 1. Why does Phaser need termination conditions?

`java.util.concurrent.Phaser` is a **reusable synchronization barrier** for multiple rounds of work: participants (**parties**) register, complete their work for a **phase**, report arrival, and wait for other parties before advancing to the next phase. Unlike a single-use barrier, `Phaser` can be reused across many rounds and allows dynamically registering/deregistering parties.

However, not every workflow should run forever. Some workflows must stop after **N rounds**; some stop when **no parties remain**; some must **abort immediately when a worker fails**. Java provides two key mechanisms:

1. **Terminating right before a phase transition:** override `protected boolean onAdvance(int phase, int registeredParties)`. If it returns `true`, the phaser transitions to the terminated state; if `false`, it continues to the next phase.
2. **Forced termination at any time:** `forceTermination()`, commonly used in error/cancellation handling to unblock waiting parties.

Distinguishing these two mechanisms is important: `onAdvance` is a **hook at a phase boundary**, not run on every arrival call; whereas `forceTermination` is an **abort path without waiting for full arrivals**.

**Direct topic:** "Termination conditions and customizing onAdvance", parent group "Phaser".

**Currency / Special Note:** `Phaser`, `onAdvance`, `isTerminated`, and `forceTermination` have all existed since Java 7 and **remain current Java SE APIs on Java 17, 21, and newer JDKs**. Practical code uses Java 21 with no outdated or legacy APIs. Recommendations on errors, deadlines, data, and thread management reflect current best practices.

### After this lesson, you should know

- Why the default implementation of `onAdvance` terminates when an `arriveAndDeregister` brings registered parties to 0.
- When the hook is invoked, the meaning of both parameters, and the meaning of `true`/`false`.
- How to terminate after an exact number of rounds (avoiding `off-by-one` bugs).
- How **not to terminate at 0 parties**, allowing re-registration later.
- How to use `isTerminated()`, negative `getPhase()`, and the return values of `arrive`/`awaitAdvance`.
- How to unblock waiters on error via `forceTermination()`, and what **it does not do**.
- Important hook constraints: never call `register`, `arrive`, or wait methods on the same phaser inside the hook; never block for long; never throw unchecked exceptions.
- How to handle multiple threads, party withdrawal, callbacks, tiered phasers, timeouts, recovery, and executor cleanup by ownership.
- How to test with a Java 21 program covering default termination, custom fixed rounds, staying alive at `registered=0`, abort, and hook failure.

## 2. Before discussing termination: lifecycle of a phase

A phaser tracks these metrics:

| API | Meaning |
| --- | --- |
| `getPhase()` | Current phase number, starting at 0, incrementing after successful advances; **negative when terminated** |
| `getRegisteredParties()` | Total parties still registered at this phaser |
| `getArrivedParties()` | Number of registered parties that have arrived in the current phase |
| `getUnarrivedParties()` | Number of registered parties yet to arrive in the current phase |
| `isTerminated()` | Checks termination state |

A state not undergoing concurrent modification normally satisfies:

\[
\text{registered}=\text{arrived}+\text{unarrived}.
\]

Getters **do not form a single atomic snapshot**; if multiple threads update right during reading, you may read across different phases. They are primarily for monitoring, not a substitute for `arriveAndAwaitAdvance` or `awaitAdvance`.

Example `new Phaser(2)` has initial state:

~~~text
phase = 0
registered = 2
arrived = 0
unarrived = 2

Party A arrive() => arrived=1, unarrived=1, phase=0
Party B arrive() => final arrival, runs onAdvance(0, 2)
                     if onAdvance returns false:
                       phase=1, arrived=0, unarrived=2
                     if onAdvance returns true:
                       terminated state, negative phase
~~~

*This is a conceptual flow*, assuming two parties stay registered during phase 0. If a party deregisters while arriving, the `registeredParties` parameter reflects the transitioning state right when the hook is invoked.

### 2.1. A party is not a thread ID

`Phaser` manages a count of **logical parties**, without maintaining a verification list of threads or task IDs. If you create `Phaser(2)`, the application must ensure **exactly two registered parties** arrive per phase. Arrival/deregistration calls from an unregistered party or arriving twice in one phase are API usage errors, even if not detected at the exact offending call.

### 2.2. A phase advance differs from business task completion

A party calling `arrive()` means it reached that phase's barrier. If business work still has unfinished I/O, transactions, or responses yet code arrived early, the phaser can advance **before business work is actually complete**. The hook only sees arrival status, not whether all external systems have committed.

## 3. What exactly is `onAdvance(int phase, int registeredParties)`?

API signature:

~~~java
protected boolean onAdvance(int phase, int registeredParties)
~~~

This method belongs to `Phaser` and **is designed to be overridden** in a subclass or anonymous subclass. It is invoked when the **final party of a phase arrives**, i.e., right when preparing to advance phases.

- `phase`: the number of the **phase about to finish**, before advancing; not the new phase number.
- `registeredParties`: the number of registered parties at the phase transition, already reflecting prior deregistrations.
- Returning `false`: allows proceeding to the next phase.
- Returning `true`: transitions the phaser to the **terminated** state.
- The hook runs on the thread of **the party triggering the phase advance**, not an automatically spawned watcher thread.
- With tiered phasers, the hook runs on the **root phaser** for each tree-wide advance; do not assume every child's hook runs.
- If the hook throws an unchecked exception or `Error`, it **propagates to the party triggering the advance**, and **no phase advance occurs** per the Javadoc; a recovery policy is required.

### 3.1. Distinguishing the ending phase from the next phase

An example wanting to run **three** rounds has processing phases 0, 1, 2. The hook is called:

~~~text
onAdvance(phase=0, registered=R) -> false -> allows phase 1
onAdvance(phase=1, registered=R) -> false -> allows phase 2
onAdvance(phase=2, registered=R) -> true  -> TERMINATED
~~~

The right condition is:

~~~java
return phase >= rounds - 1 || registeredParties == 0;
~~~

when `rounds` is positive, phases start at 0, and business logic wants to terminate at the final round's boundary. Mistakenly writing `phase >= rounds` can let the workflow run **one extra phase**, because the `phase` argument is the completing phase number rather than the next phase number.

### 3.2. Why avoid long blocking work in the hook?

The final arrival must execute `onAdvance` to finish the phase transition, so other parties may **keep waiting** until the hook finishes. If the hook makes HTTP calls, waits on a database, sleeps via `Thread.sleep`, or waits for a task that can only run **after the phase advance**, the whole group stalls.

Keep the hook **fast and non-blocking**: check a stop condition, update a simple variable/metric with proper synchronization, or emit a safe signal. Heavy business steps should be structured **before arrival** or offloaded to another executor with an explicit lifecycle, never forcing the hook to wait on work depending on the advance.

### 3.3. Which Phaser methods must not be called from inside the hook?

The Java SE 21 Javadoc states that the effects of calling **arrival, registration, or waiting methods on the same phaser** inside `onAdvance` are **unspecified**. Therefore never write:

~~~java
@Override
protected boolean onAdvance(int phase, int parties) {
    register();                // Unsafe inside onAdvance.
    arriveAndAwaitAdvance();   // Unsafe; can self-stall.
    return false;
}
~~~

This is a **counter-example**, not code to run. Similarly, never call `awaitAdvance(phase)` inside the hook, since the hook is holding back the very event required for the wait to finish. To change party counts, coordinate `register/deregister` outside the hook with phase boundaries.

## 4. Default termination condition: no registered parties left

The default `Phaser.onAdvance` implementation returns `true` **when a deregistration brings registered parties to 0**. This is a sensible default: when nobody participates anymore, the barrier does not need to keep advancing phases.

~~~java
Phaser phaser = new Phaser(1);
int arrivedAtPhase = phaser.arriveAndDeregister();
boolean done = phaser.isTerminated();
~~~

This is an illustrative snippet (requires `import java.util.concurrent.Phaser;`). With a new one-party phaser and no concurrent activity:

- Before operation: phase 0, registered 1, unarrived 1.
- `arriveAndDeregister()` records arrival and drops registered to 0.
- Since this is also the final arrival, the default hook is called and returns true.
- `isTerminated() == true` and `getPhase() < 0`.
- `arrivedAtPhase == 0`, because `arriveAndDeregister()` returns **the arrival phase**, not the negative post-termination phase.

### 4.1. Why doesn't `new Phaser()` terminate immediately?

~~~java
Phaser phaser = new Phaser(); // 0 parties, phase = 0, not terminated.
int p = phaser.register();   // Registers one party, if not terminated.
~~~

The 0-party constructor is **not** an `arriveAndDeregister()` turn, so it does not trigger the default `onAdvance`. You can register parties after creation. Do not equate `getRegisteredParties()==0` with `isTerminated()==true` in all cases.

### 4.2. If any party remains, it does not auto-terminate

Suppose a phaser starts with three parties, one calls `arriveAndDeregister`, and the remaining two arrive to advance. When the default hook sees `registeredParties==2`, it returns false and the phaser enters a new round. It auto-terminates only when the last deregistration brings registered to 0 at a phase boundary.

### 4.3. When a party finishes work, which API should it use?

- Still participating in future rounds: `arrive()` or `arriveAndAwaitAdvance()` depending on waiting needs.
- Not participating in future rounds: `arriveAndDeregister()`.
- Only observing phases **without** being a registered party: `awaitAdvance(phase)`, never calling arrival.
- Error/cancellation needing to unblock the whole group: coordinate `forceTermination()` and cleanup, rather than simply letting one party disappear.

**A party should not call `arrive()` and then `arriveAndDeregister()` in the same phase**, as that is a double arrival for one registration; never use deregistration as an "arbitrary remove anytime" command divorced from arrival.

## 5. Customizing termination after N rounds with a subclass

To make the entire group execute **N complete phases**, subclass `Phaser` and override `onAdvance`:

~~~java
final class FixedRoundsPhaser extends Phaser {
    private final int rounds;

    FixedRoundsPhaser(int parties, int rounds) {
        super(parties);
        if (rounds <= 0) {
            throw new IllegalArgumentException("rounds must be positive");
        }
        this.rounds = rounds;
    }

    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return registeredParties == 0 || phase >= rounds - 1;
    }
}
~~~

This is an **illustrative standalone class** for hook logic (requires importing `Phaser`). The `FixedRoundsPhaser` class in the runnable program in section 9 also collects transition logs for easy verification.

### 5.1. Why check `registeredParties == 0`?

If every party withdraws early and nobody remains at the barrier, `registeredParties == 0` lets the phaser terminate instead of staying alive with zero participants. This policy **preserves default behavior** while adding a round cap. If business logic intentionally wants to keep the phaser alive with 0 parties, see section 6.

### 5.2. Meaning of `rounds - 1`

- `rounds=1` → when phase 0 completes, returns true, stopping after one round.
- `rounds=2` → phase 0 returns false, phase 1 returns true.
- `rounds=3` → phases 0, 1 return false; phase 2 returns true.
- `rounds=5` → phases 0..3 return false; phase 4 returns true.

This is a short-lifecycle example not addressing phase number wraparound from `Integer.MAX_VALUE` to 0 on extremely long runs. For round counts exceeding the phase range, use a separate safely coordinated counter/business condition rather than assuming phase is an unbounded unique ID.

### 5.3. Using `isTerminated()` to end the loop

A safe approach is checking termination after the barrier returns:

~~~java
while (!phaser.isTerminated()) {
    doWorkForCurrentRound();
    int result = phaser.arriveAndAwaitAdvance();
    if (phaser.isTerminated() || result < 0) {
        break;
    }
}
~~~

This is **illustrative code**; `doWorkForCurrentRound()` is an application-defined method; each party must be registered and able to reach the barrier. **Do not rely solely on the return value of `arriveAndAwaitAdvance()` on the exact turn that triggered termination:** the Javadoc distinguishes the arrival phase from the negative current phase after termination; proper code checks **phaser state** and avoids running extra rounds after termination.

In the runnable example, two workers each complete exactly three arrivals. `getPhase()` after termination is negative; the hook itself observed transitions for phases 0, 1, 2.

### 5.4. Avoid confusing `onAdvance` with a task's `onCompletion`

`Phaser.onAdvance` is a **barrier** hook, not a completion callback of a `Future`, `CompletableFuture`, or `ForkJoinTask`. It runs once per **phase advance**; the number of hook invocations does not necessarily equal the number of worker tasks, nor does it know which task failed unless the app propagates error state through another mechanism.

## 6. Overriding `onAdvance` to always return false: keeping Phaser alive at 0 parties

Sometimes a service needs to "restart" worker groups in waves: one wave finishes, leaving zero parties; later the system registers a new group on **the same phaser**. By default a phaser terminates if the final deregistration drops registered to 0, so you can override:

~~~java
Phaser reusable = new Phaser(1) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return false;
    }
};
~~~

This is an **anonymous subclass**. Returning false even when `registeredParties==0` lets the phase advance **without terminating**, so new parties can register later.

~~~text
Before leave:           phase=0 registered=1 isTerminated=false
arriveAndDeregister()
After leave:            phase=1 registered=0 isTerminated=false
register()              returns 1, registered=1
arriveAndDeregister()   phase=2 registered=0 isTerminated=false
forceTermination()      isTerminated=true, getPhase()<0
~~~

This scenario is tested by the section 9 program on JDK 21. **It does not mean the phaser acts on its own when `registered=0`**: if nobody registers/arrives, no new transition occurs. You must manage registering the next wave.

### 6.1. Do not use `onAdvance(false)` to skip cleanup

Keeping a phaser alive with 0 parties can help reusable workflows, yet when the owner no longer needs it there must be an **explicit termination point**; usually `forceTermination()` on shutdown or another stop condition inside the hook.

Never keep a non-terminating phaser around with daemon threads waiting forever hoping "someday" a new party shows up: registration/arrival must be coordinated by an active, responsible component.

### 6.2. Having 0 parties is not a failure state

`getRegisteredParties()==0` can coincide with `isTerminated()==false` if the phaser is newly created or a subclass prevents default termination. **Use `isTerminated()` to check termination**, not party count alone. Conversely, after `forceTermination()`, registered parties **do not automatically turn into 0**; never use the count in place of the termination flag.

## 7. `forceTermination()`: immediate abort without waiting for every party

When a worker fails before reporting arrival, other parties may be **waiting forever**. `forceTermination()` forces the phaser into the terminated state immediately and **releases waiters** per the API contract, without waiting for all parties to arrive.

~~~java
phaser.forceTermination();
if (phaser.isTerminated()) {
    // Do not proceed with work for a new phase.
}
~~~

The snippet above is **illustrative**; system job outcomes and cleanup must still be managed. `forceTermination` fits cleanly as part of an error-recovery path.

### 7.1. What does force termination NOT do?

- Does not automatically **interrupt or kill** running worker threads/tasks.
- Does not automatically cancel network I/O, database transactions, or ongoing file writes.
- Does not automatically roll back data that tasks have already modified.
- **Does not drop registered parties to 0**; counts are preserved per contract, and post-termination arrived/unarrived values must not be used as progress metrics.
- Does not turn a terminated phaser back into a reusable phaser; `register()` on a terminated phaser **has no effect**.
- In tiered phasers, `forceTermination` terminates **the entire phaser tree**, not just one isolated child.
- If already terminated, calling `forceTermination()` again produces no additional changes.

In a multi-round workflow, the manager needs to record the first error/termination reason in a separate structure (such as `AtomicReference<Throwable>` or a result object) if it needs to know **why** it stopped. `Phaser` only represents barrier state and does not record a business exception/reason itself.

### 7.2. Example where one waiter arrived while the other side never arrives

~~~text
Phaser(2): registered = 2
Worker A: arrive() -> unarrived = 1
Worker A: awaitAdvanceInterruptibly(phase, 5s) -> waiting
Coordinator: forceTermination() -> phaser terminated
Worker A: waiter returns negative phase
Worker B: does not need to arrive to open the barrier
~~~

This is the model of the full code section. In the test, `CountDownLatch` ensures the coordinator calls `forceTermination` **only after** the worker has recorded `arrive()`, without relying on `Thread.sleep`. Whether the worker enters the wait state before or after termination, `awaitAdvanceInterruptibly` observes the terminated phaser and returns immediately with a negative phase.

### 7.3. `awaitAdvanceInterruptibly` with timeout does not auto-terminate Phaser

~~~java
int arrivalPhase = phaser.arrive();
try {
    int next = phaser.awaitAdvanceInterruptibly(
            arrivalPhase, 5, TimeUnit.SECONDS);
    if (next < 0 || phaser.isTerminated()) {
        // Recovery: pipeline has stopped.
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    phaser.forceTermination(); // Example fail-fast policy.
} catch (TimeoutException e) {
    phaser.forceTermination(); // Explicit abort per policy.
}
~~~

This is illustrative code requiring imports and error propagation. **Timeout/interruption of a wait does not automatically alter Phaser state** per the Javadoc; `forceTermination()` here is an **explicit choice made by the application**. Cancellation, cleanup, and executor shutdown must still be coordinated by ownership.

### 7.4. `awaitAdvance` is uninterruptible

`awaitAdvance(phase)` does not stop waiting solely because the thread is interrupted; the interruptible variant `awaitAdvanceInterruptibly(...)` responds to interruption/timeout. When building bounded-deadline shutdowns, pick the right overload and have a `forceTermination` path so waiters do not hang.

## 8. Exceptions in `onAdvance`: why are they especially dangerous?

When the hook throws an unchecked exception or `Error`, the Javadoc guarantees the error propagates to **the party triggering the phase advance**, **and the phase advance does not occur**. Other parties may remain waiting for that phase to change.

~~~java
Phaser faulty = new Phaser(1) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        throw new IllegalStateException("hook failure");
    }
};
~~~

This is **illustrative code**. If the sole thread calls `faulty.arriveAndAwaitAdvance()`, it receives `IllegalStateException`, while `faulty.getPhase()` can still be phase 0. In the real demo program, we verify `faulty-phase-not-advanced=true`, then call `forceTermination()` in `finally`.

**Practical design rules:**

1. Keep the hook concise; do not invoke arbitrary application code that might fail.
2. If the hook must update metadata, restrict logic that could throw exceptions.
3. If the hook actually fails, **catch errors at the boundary** of the advancing party, report the global error, and call `forceTermination()` to unblock other waiters.
4. Never treat throwing inside the hook as a way to request termination. To end **normally**, return `true`.
5. Never keep sending arrivals to the same phaser stuck in a broken state as if nothing went wrong; terminate and create a new phaser after recovering.

### 8.1. Side effects in the hook require care

`onAdvance` can be invoked by whichever worker happens to be **the last arrival**, with no guarantee that it is the coordinator/main. If the hook writes logs/metrics or updates a `List`, choose an appropriate data structure and read timing. In the program below, the transitions list is written by the hook **once per phase** and read by main **only after all worker Futures finish**. Never expose such an `ArrayList` as a live status table for concurrent readers without synchronization.

### 8.2. The hook is not a "post-advance" callback

`onAdvance(phase,R)` executes **before the new phase state is published**. It runs while other parties are waiting. Therefore code inside the hook must never ask to "wait until the next phase" before returning, since that event can only complete **after the hook returns**.

### 8.3. Interaction with thread interruption

Do not place timed waits or `InterruptedException`-handling logic directly inside the hook to coordinate with another worker. The thread triggering the advance would be held up, stalling the entire phaser. If a business step genuinely must complete before letting parties reach the barrier, structure that step **before reporting arrival**.

## 9. Complete Java 21 program: five termination scenarios

To observe results deterministically **without needing network or external data**, `PhaserTerminationExample` tests:

1. **Default:** `new Phaser(1)`, last party `arriveAndDeregister` → terminated, negative `getPhase`.
2. **Custom round cap:** `FixedRoundsPhaser(2,3)`, two workers run three phases via `arriveAndAwaitAdvance`; hook logs transitions for phases 0, 1, 2 and stops.
3. **Stay alive at 0 parties:** anonymous subclass with `onAdvance` always false; last deregister → phase 1 yet **not** terminated; `register()` succeeds again.
4. **Abort on error:** one worker arrives and waits on `Phaser(2)`; coordinator calls `forceTermination()`, causing the waiter to receive a negative phase.
5. **Hook throws error:** subclass intentionally throws `IllegalStateException`; verifies the exception propagates and the phase does not advance; cleanup via `forceTermination()`.

The program **does not use sleep** to guess thread scheduling. The two workers for fixed rounds have a two-thread worker pool so every party can reach the barrier. Results print **only after `Future.get(timeout)`**, making output order deterministic. Hook transitions are recorded in exact phase order. The owned pool shuts down with a timeout.

Create file `src/main/java/demo/PhaserTerminationExample.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;

public final class PhaserTerminationExample {
    private PhaserTerminationExample() {}

    private static final class FixedRoundsPhaser extends Phaser {
        private final int rounds;
        private final List<String> transitions = new ArrayList<>();

        FixedRoundsPhaser(int parties, int rounds) {
            super(parties);
            if (rounds <= 0) {
                throw new IllegalArgumentException("rounds must be positive");
            }
            this.rounds = rounds;
        }

        @Override
        protected boolean onAdvance(int phase, int registeredParties) {
            transitions.add("phase=" + phase + ",parties=" + registeredParties);
            return registeredParties == 0 || phase >= rounds - 1;
        }

        List<String> transitions() {
            return List.copyOf(transitions);
        }
    }

    private static int doRounds(Phaser phaser, int rounds) {
        int completed = 0;
        for (int i = 0; i < rounds; i++) {
            int next = phaser.arriveAndAwaitAdvance();
            if (i < rounds - 1 && next < 0) {
                throw new IllegalStateException("Terminated too early");
            }
            if (i == rounds - 1 && !phaser.isTerminated()) {
                throw new IllegalStateException("Did not terminate");
            }
            completed++;
        }
        return completed;
    }

    public static void main(String[] args) throws Exception {
        Phaser defaultPhaser = new Phaser(1);
        int before = defaultPhaser.getPhase();
        int arrivedAt = defaultPhaser.arriveAndDeregister();
        System.out.println("default-arrival=" + arrivedAt);
        System.out.println("default-was-phase=" + before);
        System.out.println("default-terminated=" + defaultPhaser.isTerminated());
        System.out.println("default-phase-negative=" + (defaultPhaser.getPhase() < 0));

        FixedRoundsPhaser limited = new FixedRoundsPhaser(2, 3);
        Phaser reusable = new Phaser(1) {
            @Override
            protected boolean onAdvance(int phase, int registeredParties) {
                return false;
            }
        };
        Phaser forced = new Phaser(2);
        Phaser faulty = new Phaser(1) {
            @Override
            protected boolean onAdvance(int phase, int registeredParties) {
                throw new IllegalStateException("hook failure");
            }
        };
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> first = workers.submit(() -> doRounds(limited, 3));
            Future<Integer> second = workers.submit(() -> doRounds(limited, 3));
            int a = first.get(5, TimeUnit.SECONDS);
            int b = second.get(5, TimeUnit.SECONDS);
            System.out.println("fixed-worker-rounds=" + a + "," + b);
            System.out.println("fixed-hook-transitions=" + limited.transitions());
            System.out.println("fixed-terminated=" + limited.isTerminated());
            System.out.println("fixed-phase-negative=" + (limited.getPhase() < 0));
            System.out.println("fixed-registered=" + limited.getRegisteredParties());

            reusable.arriveAndDeregister();
            System.out.println("override-zero-registered="
                    + reusable.getRegisteredParties());
            System.out.println("override-zero-terminated="
                    + reusable.isTerminated());
            System.out.println("override-next-phase=" + reusable.getPhase());
            int registrationPhase = reusable.register();
            System.out.println("override-register-phase=" + registrationPhase);
            reusable.arriveAndDeregister();
            reusable.forceTermination();
            System.out.println("override-forced-terminated="
                    + reusable.isTerminated());

            CountDownLatch arrivalRecorded = new CountDownLatch(1);
            Future<Integer> waiter = workers.submit(() -> {
                int arrivalPhase = forced.arrive();
                arrivalRecorded.countDown();
                return forced.awaitAdvanceInterruptibly(
                        arrivalPhase, 5, TimeUnit.SECONDS);
            });
            if (!arrivalRecorded.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Waiter did not arrive");
            }
            forced.forceTermination();
            System.out.println("forced-waiter-negative="
                    + (waiter.get(5, TimeUnit.SECONDS) < 0));

            boolean hookThrew = false;
            try {
                faulty.arriveAndAwaitAdvance();
            } catch (IllegalStateException expected) {
                hookThrew = "hook failure".equals(expected.getMessage());
            }
            System.out.println("faulty-hook-threw=" + hookThrew);
            System.out.println("faulty-phase-not-advanced="
                    + (faulty.getPhase() == 0));
        } finally {
            limited.forceTermination();
            reusable.forceTermination();
            forced.forceTermination();
            faulty.forceTermination();
            workers.shutdown();
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                workers.shutdownNow();
                throw new IllegalStateException("Workers did not terminate");
            }
        }
        System.out.println("workers-terminated=" + workers.isTerminated());
    }
}
~~~

**Compile and run with JDK 21** from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/PhaserTerminationExample.java
java -cp out demo.PhaserTerminationExample
~~~

**Exact verified stdout on Java 21:**

~~~text
default-arrival=0
default-was-phase=0
default-terminated=true
default-phase-negative=true
fixed-worker-rounds=3,3
fixed-hook-transitions=[phase=0,parties=2, phase=1,parties=2, phase=2,parties=2]
fixed-terminated=true
fixed-phase-negative=true
fixed-registered=2
override-zero-registered=0
override-zero-terminated=false
override-next-phase=1
override-register-phase=1
override-forced-terminated=true
forced-waiter-negative=true
faulty-hook-threw=true
faulty-phase-not-advanced=true
workers-terminated=true
~~~

### 9.1. Reading the default result

`default-arrival=0` is **the phase of the `arriveAndDeregister` turn**; it **does not have to be negative** even though the phaser terminated right afterward. `default-terminated=true` and `default-phase-negative=true` confirm the final state. Specifically in `new Phaser(1)`, the final party withdrawing caused the default hook to terminate the phaser.

### 9.2. Reading the fixed-rounds result

- `fixed-worker-rounds=3,3`: both workers completed three rounds; code assumes no thread arrival order.
- `fixed-hook-transitions=[phase=0,parties=2, phase=1,parties=2, phase=2,parties=2]`: hook ran **once per phase**, receiving the **pre-transition** phase and 2 registered parties.
- `fixed-terminated=true`: hook returned true at phase 2 for the three-round limit.
- `fixed-phase-negative=true`: `getPhase` is negative after termination.
- `fixed-registered=2`: both parties **remain registered**; terminating via a round limit **does not auto-deregister** them. This differs from the default "registered drops to 0" case.

This is a crucial point: **termination does not mean all parties have deregistered**. `getRegisteredParties` is a registration count, whereas `isTerminated` is lifecycle state. Post-termination, never use `getArrivedParties`/`getUnarrivedParties` to track progress, since the Javadoc gives no guarantee on their meaning.

### 9.3. Reading the stay-alive-at-0-parties result

`override-zero-registered=0` alongside `override-zero-terminated=false` proves overriding `onAdvance` to return false allows the phaser to **stay alive with zero parties**. `override-next-phase=1` and `override-register-phase=1` prove re-registering at phase 1 works. After the second withdrawal, `forceTermination` stops it explicitly.

### 9.4. Reading the forceTermination result

`forced-waiter-negative=true` shows a waiter awaiting a phase on `Phaser(2)` receives a **negative phase** after `forceTermination()`, even though the second party never arrived. Force termination does not wait for a full barrier; it signals stopping synchronization so the program can handle errors.

### 9.5. Reading the hook-throwing-exception result

`faulty-hook-threw=true` proves the exception was not silently turned into `onAdvance(true)`. `faulty-phase-not-advanced=true` proves the phase did not advance after the hook failed. Hence whenever a hook can throw, design a proper error boundary/`forceTermination` instead of waiting for other sides to unblock on their own.

### 9.6. Cleaning up resources

`workers-terminated=true` confirms the demo-owned executor successfully `shutdown` and `awaitTermination`. `finally` also force-terminates test phasers before stopping the executor to release waiters on the error path. In production with many tasks, do not assume `forceTermination` interrupted all I/O or stopped business code automatically; tasks must observe cancellation/termination state.

## 10. Clearly distinguishing return values

| API | What it does | Return value |
| --- | --- | --- |
| `register()` | Registers an additional party | Arrival phase registered in; **negative if terminated** |
| `bulkRegister(n)` | Registers `n` additional parties | Phase applied to, or negative if terminated |
| `arrive()` | Reports arrival without waiting | **Arrival phase**, or negative if terminated |
| `arriveAndDeregister()` | Reports arrival and removes party | **Arrival phase**, or negative if terminated |
| `arriveAndAwaitAdvance()` | Reports arrival and waits for next phase | Result per arrival/advance contract; when terminated returns negative phase per API semantics |
| `awaitAdvance(int phase)` | Waits until `phase` argument is no longer current | Post-transition phase, negative argument, or negative phase if terminated |
| `awaitAdvanceInterruptibly(...)` | Waits with interrupt/timeout | Phase/negative or exception |
| `isTerminated()` | Observes termination state | `boolean` |
| `getPhase()` | Observes current phase | Non-negative phase, or **negative when terminated** |
| `forceTermination()` | Forces stop | `void` |

**Do not rely on a single indicator to infer every outcome:** a single arrival callback/return may not suffice as a business-level "shutdown complete" signal. Check `isTerminated`, propagate errors, and await executors/tasks with explicit deadlines.

### 10.1. Why is a negative phase the termination marker?

Normal phase numbers start at 0 and increment across transitions. When terminated, the API uses **a negative encoding**. Never use that negative value as "phase -1" or a valid business round index. If you need the last phase before termination, the Javadoc describes the encoding and bit extraction, though typical code simply uses `isTerminated()` and logs the last phase recorded by the application prior to stopping.

### 10.2. Phase numbers wrap around

`getPhase()` can wrap back to 0 after `Integer.MAX_VALUE` if a phaser runs through huge numbers of phases. Thus using `phase >= rounds - 1` to cap rounds should only be used for **short workflows starting at phase 0 that do not wrap**. For unbounded long-running workflows, use a separate lifecycle condition/round counter with proper overflow handling and synchronization.

## 11. Party lifecycle and the difference between termination and deregistration

There are three scenarios applications easily confuse:

~~~text
A. Final party calls arriveAndDeregister:
   registered -> 0
   default onAdvance -> true
   isTerminated -> true

B. Parties remain registered yet onAdvance returns true at the final phase:
   registered stays > 0
   isTerminated -> true
   getPhase -> negative

C. Application calls forceTermination due to error:
   registered does not auto-decrement
   waiters are released
   isTerminated -> true
~~~

From this it follows:

- **Registration** is the obligation to participate in the barrier.
- **Arrival** is reporting completion of one phase.
- **Deregistration** is withdrawing from obligations in later phases.
- **Termination** is the end of the phaser's synchronization lifecycle, not proof that every task/party finished business work.
- **Force termination** is aborting synchronization, without guaranteeing every worker has cleaned up.

In multi-worker applications, track job state, transactions, and outbound data independently of Phaser state. `isTerminated()` is not proof a file was completely flushed or a database transaction committed.

### 11.1. When an error occurs before arrival

If a registered party throws an exception before calling `arrive`, other parties may **wait forever** if the application only waits on the barrier. A recovery policy can catch errors at the worker boundary, store the cause in an `AtomicReference<Throwable>`, call `forceTermination()`, and report the result to the coordinator. Released workers must observe that the phaser is terminated and exit per policy.

Never try to "fix" this by having the coordinator call `arrive()` on behalf of the failed party without explicit ownership: Phaser does not track party identity, so arbitrary proxy arrivals can advance the phase before valid processing finishes.

### 11.2. When a deadline expires

`awaitAdvanceInterruptibly(phase, timeout, unit)` can throw `TimeoutException`, yet **it does not auto-deregister the party or auto-force-terminate**. The coordinator decides whether to keep waiting, retry, or abort the whole group. For fail-fast behavior, calling `forceTermination` (with error logs/metrics) prevents remaining parties from hanging.

If one task times out while the server wants other parties to continue, you must have a model to replace/deregister the party in the proper phase, never decrementing counts manually once the party already arrived in that phase.

## 12. Rules for safely overriding `onAdvance`

| Rule | Explanation |
| --- | --- |
| Return `true` to terminate, `false` to continue | Direct contract of the hook |
| Distinguish pre-transition `phase` | Avoid off-by-one when stopping after N rounds |
| Understand `registeredParties` at hook invocation | Not total tasks ever registered |
| Hook runs only when end of phase advances | Does not run on every arrival |
| Keep hook fast and non-blocking | Avoid delaying all waiters |
| Never call `register/arrive/await` on same phaser in hook | Effects are unspecified |
| Never use phase getters instead of barrier | Getter snapshots are not sync mechanisms |
| Never throw unchecked exceptions to "request stop" | Throwing prevents phase advance; use `return true` or `forceTermination` |
| If hook can throw, have recovery | Catch at boundary, `forceTermination` to unblock waiters |
| Track stop reason separately | Phaser only holds sync state, not business exceptions |
| Do not re-register after termination | Once terminated, register has no effect |
| Do not confuse `forceTermination` with canceling threads/I/O | Separate business/executor cleanup is mandatory |
| With tiered phasers, hook runs on root | Do not expect every child hook to run |
| Never assume a specific thread runs the hook | Final party can be any worker |
| Avoid publishing unsynchronized mutable logs | Read after completion or synchronize |
| If time-based stopping is needed, use a coordinator | Hook runs only at advance points; does not tick on a clock |

### 12.1. Caveats when deploying tiered phasers

`Phaser` can be arranged in a tree to reduce contention with many parties. For a **tiered group**, `onAdvance` is only invoked on the **root phaser** whenever the whole tree advances. Subclassing a child and expecting its `onAdvance` to control per-region termination violates the contract. Design termination conditions at the root, or split into independent phasers if separate stop policies are needed.

Calling `forceTermination()` on any phaser in a tree terminates all related phasers as well. This is strong behavior: make sure aborting one region does not inadvertently kill an unrelated workflow that should keep running.

### 12.2. Do not keep oversized aggregations inside `onAdvance`

The hook can update a small counter, yet it should not scan millions of records or merge huge structures. To aggregate worker outputs after each phase, have workers publish results under thread-safe ownership prior to arrival; the hook triggers only a lightweight step, while heavy processing runs in the next phase or on an appropriate business executor.

## 13. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `onAdvance` runs after every `arrive` | Wrong round counting | It runs when the final arrival causes an advance |
| Thinking `phase` parameter is the new phase | Stops one round too early or too late | It is the phase **being completed** |
| Writing `phase >= rounds` instead of `rounds-1` | Usually runs one extra round | Use 0-based phase math |
| Dropping `registeredParties==0` in custom hook while wanting default semantics | Phaser stays alive with no parties | Return true if `parties==0` |
| Overriding always false and waiting for auto-termination | Can wait forever | Have `forceTermination`/another stop condition |
| Thinking 0-party `new Phaser()` is terminated | Lifecycle confusion | Starts unterminated |
| Thinking `forceTermination` sets `registered=0` | Wrong metrics/state | Registered counts do not auto-decrement |
| Thinking hook returning true closes threads/executors | Resource leaks | Clean up executor and worker state separately |
| Reading arrived/unarrived after termination to coordinate | Values have no guarantees | Use `isTerminated` and app state |
| Re-registering on a terminated phaser | No effect | Create a new phaser when needed |
| Hook calling `arriveAndAwaitAdvance` on itself | Can hang / unspecified outcome | Never call arrival/wait inside hook |
| Hook calling `register()` during advance | Unspecified behavior | Coordinate registration outside hook |
| Hook throwing an error to stop | Phase does not advance, waiters hang | Return true or `forceTermination` |
| Doing blocking I/O in hook | Slows/stalls entire barrier | Fast hook, I/O outside |
| Using `Thread.sleep` to wait for phase | Races/flakiness | Use barrier, future, latch |
| Registering more parties than thread pool can drive to barrier | Starvation | Guarantee execution/progress capacity |
| Double-arriving in the same phase | Wrong counts / API usage error | One arrival per party per phase |
| Timeout in `awaitAdvanceInterruptibly` without cleanup | Other waiters can hang | Recovery/`forceTermination` per policy |
| Treating negative phase as business failure reason | Missing error details | Store exception/reason separately |
| Using phase as permanent monotonic ID | Wraps after `Integer.MAX_VALUE` | Use separate business generation ID |
| Hook writes `ArrayList` while another thread reads concurrently | Race on log | Read after futures or synchronize |
| Canceling a child in tiered phaser thinking only one region stops | Stops entire tree | Manage root/ownership explicitly |

## 14. Self-test exercises with answers

**Q1.** Is `Phaser.onAdvance` called after every registered party arrival?  
**Answer:** No. The hook is invoked when the last party prepares to advance the phase, once per normal phase transition.

**Q2.** If `onAdvance(2, 5)` returns true, does the phaser run phase 3 normally?  
**Answer:** No. It transitions to the terminated state at the phase 2 boundary.

**Q3.** To run four rounds starting at phase 0, what is the condition in the hook?  
**Answer:** `return phase >= 3 || registeredParties == 0;`, with `rounds=4`.

**Q4.** Why check `registeredParties==0` in a custom hook?  
**Answer:** To preserve the default stop condition when all parties leave, avoiding keeping a phaser alive pointlessly if that is the desired policy.

**Q5.** Does `new Phaser(0)` terminate immediately?  
**Answer:** No. It initializes at phase 0 with no parties and can still register.

**Q6.** `new Phaser(1)`, call `arriveAndDeregister`, what is the state?  
**Answer:** Registered drops to 0, default hook returns true, `isTerminated()==true`, `getPhase()<0`; initial arrival return value is 0.

**Q7.** Override `onAdvance` to always return false and deregister the last party; can the phaser still accept new registrations?  
**Answer:** Yes. It can advance even with `registered=0` without terminating, then accept new registrations.

**Q8.** If a terminated phaser has `register` called on it, does it revive?  
**Answer:** No. Registration has no effect and returns a negative phase. For a new workflow, create a new phaser or design beforehand not to terminate at 0.

**Q9.** Does `forceTermination` wait for all parties to arrive before terminating?  
**Answer:** No. It terminates immediately and releases waiters.

**Q10.** Does `forceTermination` stop all threads and roll back the database automatically?  
**Answer:** No. Thread/task/transaction cleanup is the application's responsibility.

**Q11.** When the hook throws `RuntimeException`, has the phase advanced?  
**Answer:** Not yet per the Javadoc; the exception propagates to the advancing party. Recovery (usually `forceTermination`) is required.

**Q12.** Inside the hook, can you call `awaitAdvance(phase)` on the same phaser to wait for the new round?  
**Answer:** No; effects are unspecified and risk waiting for the very event the hook is blocking.

**Q13.** Should you make a slow HTTP request inside the hook?  
**Answer:** No. The hook runs on the last-arrival thread and can delay all parties.

**Q14.** With tiered phasers, does every child's `onAdvance` run each phase?  
**Answer:** No. The hook runs on the root phaser per contract.

**Q15.** Why did the example use two workers with `FixedRoundsPhaser(2,3)`?  
**Answer:** So both registered parties have threads to reach the barrier and the demo avoids executor starvation.

**Q16.** Why can `registered` still equal 2 after custom termination?  
**Answer:** Returning true from the hook terminates the phaser without auto-deregistering parties; registration count and termination are separate concepts.

**Q17.** Why check `isTerminated()` in the final round instead of trusting `arriveAndAwaitAdvance()` always returns negative?  
**Answer:** Return values per arrival/advance semantics have nuances on the turn causing termination; `isTerminated` is the explicit termination check.

**Q18.** Does an `awaitAdvanceInterruptibly` timeout auto-terminate the phaser?  
**Answer:** No. Only an application call to `forceTermination` or custom policy terminates it.

**Q19.** What does `getPhase() < 0` indicate?  
**Answer:** The phaser is terminated. Use `isTerminated()` to express intent clearly.

**Q20.** Can the hook write a shared transitions list while a caller reads it live without synchronization?  
**Answer:** No. Use synchronization/concurrent data structures or read after `Future`/join guarantees hooks have finished.

**Q21.** Does `forceTermination` on one child tiered phaser stop only that child?  
**Answer:** No; per contract the entire tiered phaser group can terminate.

**Q22.** Once the hook completes three rounds, does that mean all requests are durably saved in the DB?  
**Answer:** No. Phaser guarantees arrivals/happens-before between phases, not transaction outcomes or application ACKs.

## 15. Code review checklist

- [ ] Clearly identified whether the policy is default stop, round cap, or abort on error.
- [ ] Overrode `protected boolean onAdvance(int phase,int registeredParties)` correctly.
- [ ] Understood `phase` argument is **pre-advance phase**, avoiding off-by-one.
- [ ] Validated `rounds > 0` and what constitutes one round.
- [ ] Preserved `registeredParties == 0` if default stop with no parties is desired.
- [ ] If allowing re-registration at count 0, intentionally overrode false with a shutdown path.
- [ ] Never equated `getRegisteredParties()==0` with `isTerminated()`.
- [ ] Never assumed termination drops registered to 0.
- [ ] Never called `register`/`arrive`/`await` on the same Phaser inside the hook.
- [ ] Hook does not block, do long I/O, or wait for post-phase tasks.
- [ ] Have recovery when the hook throws unchecked exceptions; typically `forceTermination` unblocks waiters.
- [ ] Never used unchecked throws as a normal stop mechanism; return true instead.
- [ ] Checked `isTerminated()`/negative phase after waiting, avoiding extra business rounds.
- [ ] Used `forceTermination` in the right scope, especially with tiered phasers.
- [ ] After `forceTermination`, separately propagated cancellation and cleaned up jobs/executor.
- [ ] Chose `awaitAdvanceInterruptibly` when interruption/timeout is needed; handled timeouts proactively.
- [ ] No double arrival/deregister in one phase.
- [ ] Registered parties before submitting tasks and ensured enough thread capacity to reach the barrier.
- [ ] Never relied on getters as synchronization mechanisms, since snapshots can be transient.
- [ ] Never read arrived/unarrived after termination to make decisions.
- [ ] Tested N=1, N=2, N=3, registered 0, `forceTermination`, hook throw, and reregistration.
- [ ] For tiered phasers, designed termination at root.
- [ ] Never used phase numbers as permanent unique IDs due to wraparound.
- [ ] Prevented multiple threads from reading a mutable hook log concurrently without coordination.
- [ ] Cleaned up resources/emitted error results per business protocol; never treated termination as rollback.
- [ ] Avoided legacy knowledge; aligned with current Java SE documentation.

## 16. Official Java SE 21 sources

- [Phaser](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html): default/custom `onAdvance`, hook invocation constraints, termination, `forceTermination`, tiered phasers, returns, parties, and phases.
- [CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating a stable observation point for the waiter in the demo.
- [ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle and cleanup responsibilities.
- [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): waiting on task results with timeout and error handling.
- [TimeUnit](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/TimeUnit.html): wait deadlines in sample programs.
- [Java Language Specification — Memory Model](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html): visibility/happens-before, complementing Phaser's synchronization contract.

**Conclusion:** `Phaser` has two distinct termination paths: the `onAdvance` hook decides **termination at a phase boundary** by returning `true`, whereas `forceTermination()` **forces immediate termination** to release waiters on error/cancellation. By default, deregistration dropping registered to 0 triggers termination; overriding can cap rounds or allow re-registration. To be correct on modern JDKs, understand the pre-transition phase parameter, avoid off-by-one, keep the hook fast without re-entering Phaser APIs, check `isTerminated()`, and clean up threads/transactions separately.
