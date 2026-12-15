# Phase, Registered Parties, and Unarrived Parties in Java's `Phaser`

## 1. Central question: where is a synchronization round at?

When multiple tasks process a multi-step workflow in parallel, sometimes all of them must **complete the current step** before any can start the next step. Java provides `java.util.concurrent.Phaser` — a **reusable synchronization barrier** that supports a dynamically changing number of participants at runtime.

`Phaser` maintains key pieces of information:

- **Phase**: the current synchronization generation/round, queried via `getPhase()`.
- **Registered parties**: the number of participating synchronization units, queried via `getRegisteredParties()`.
- **Arrived parties**: the number of parties that have reported completing their work for the **current phase**, queried via `getArrivedParties()`.
- **Unarrived parties**: the number of parties still required to report arrival so the current phase can advance, queried via `getUnarrivedParties()`.

This lesson explains the **exact meaning and relationship of those four values**; how `register()`, `bulkRegister(int)`, `arrive()`, `arriveAndAwaitAdvance()`, and `arriveAndDeregister()` modify them; the limits of reading metrics when multiple threads run concurrently; and how to recognize the terminated state.

**Direct topic:** "Phase, registered parties, and unarrived parties" in the **Phaser** group.

**Version note:** `Phaser` is an API available since Java 7 (Java SE 7) and **remains supported on Java 17, 21, and modern JDKs**. The complete programs use current APIs and were tested on **Java 21**. The content follows module guidelines: **use only still-applicable knowledge, without recommending outdated or legacy practices**.

### Learning objectives

After this lesson, you will be able to:

1. Diagram a `Phaser` state using the quadruple `(phase, registered, arrived, unarrived)`.
2. Explain why in **a quiescent snapshot**, `registered = arrived + unarrived`.
3. Distinguish **registering a party**, **arriving**, **arriving and awaiting**, and **arriving and deregistering**.
4. Understand the final event that causes `phase` to advance and the `arrived/unarrived` counters to start a new cycle.
5. Know that `getRegisteredParties()/getUnarrivedParties()` are strictly **monitoring** data, not a safe way to decide when to proceed with business steps.
6. Recognize negative `getPhase()` upon termination and why post-termination counters carry no meaning for decision-making.
7. Write a multi-threaded Java 21 example that accurately observes counts at coordinated points.
8. Avoid missing deregistrations, double arrivals, late registrations, timeouts without cleanup, or confusing a party with a thread.

## 2. What is a Phaser and what is a party?

`Phaser` is similar to a barrier for multiple iterations, except the number of participating **parties** can change. A **party** is a **registered unit in the synchronization protocol**, typically corresponding to a worker, task, or thread responsible for reporting arrival once per phase. **Phaser does not maintain a list of thread or task IDs.** Registration/arrival methods only adjust internal counts, so the application must ensure each party is registered, arrives, and deregisters the right number of times.

This explains two important conclusions:

- `getRegisteredParties()==3` means **three parties** are accounted for in the barrier, **not** that exactly three OS threads are currently running.
- One thread can coordinate multiple parties if the application structures it that way; however, if the same party calls `arrive()` twice in one phase, that is a **usage error**, even if it is the same thread.

### 2.1. Constructing a Phaser

~~~java
Phaser empty = new Phaser();
Phaser group = new Phaser(3);
~~~

This is a **standalone constructor illustration** (requires `import java.util.concurrent.Phaser;`).

- `new Phaser()` creates a phaser initially having **0 parties** and initial phase **0**. That **does not mean it is terminated** upon construction. `register()` can be called later.
- `new Phaser(3)` creates a phaser with three registered parties; initially at phase 0 with nobody arrived yet, so `registered=3, arrived=0, unarrived=3`.
- The initial party count cannot be negative or exceed the supported limit; if invalid, the constructor throws `IllegalArgumentException`. The Java SE 21 implementation limits a single Phaser to a maximum of **65,535 parties**, and tiered phasers can be used for very large groups.

### 2.2. Initial state by example

~~~text
Phaser p = new Phaser(3)

getPhase()             = 0
getRegisteredParties() = 3
getArrivedParties()    = 0
getUnarrivedParties()  = 3

Arrived:       [ ]
Unarrived:     [ A, B, C ]
Current phase: 0
~~~

These counts reflect an observation point where **no concurrent operations are modifying p**. If multiple threads concurrently arrive/register/deregister, four separate getter calls are not combined into a single atomic read transaction.

## 3. Phase — the synchronization round number

Each generation of a `Phaser` has a `phase` number:

~~~text
phase 0: A arrives, B arrives, C arrives -> transitions to phase 1
phase 1: A arrives, B arrives, C arrives -> transitions to phase 2
phase 2: A arrives, B arrives, C arrives -> transitions to phase 3
...
~~~

When all parties **registered for the current phase** have arrived, the barrier advances to the next phase (unless the advance process itself decides termination). Each new phase begins with the parties **still registered**:

~~~text
BEFORE advance                AFTER normal advance
phase = p                     phase = p + 1
registered = R                registered = R' (per actual registrations/deregistrations)
arrived = R                   arrived = 0
unarrived = 0                 unarrived = R'
~~~

In an example with no extra registrations/deregistrations right at the transition, `R'=R`. If concurrent operations occur, snapshots can change rapidly, so do not read this table as a guarantee on individual getter observation order.

### 3.1. What does `getPhase()` return?

~~~java
int phase = phaser.getPhase();
~~~

- In a normal state, the value is non-negative: starting at **0** and incrementing after each advance.
- Per the Javadoc, the phase number wraps around to **0** after exceeding `Integer.MAX_VALUE`; therefore, do not use phase as an unbounded unique ID across a very long lifetime.
- When terminated, `getPhase()` returns a **negative value**. The clear way to check is `phaser.isTerminated()`; do not rely on a specific negative number.
- `getPhase()` tells you the **current** phase, not "how much work has been processed" or when a task started.

### 3.2. When does the phase advance?

One of the parties calls an arrival method enough to **reduce unarrived to zero**. This final arrival triggers the optional hook `onAdvance(int phase, int registeredParties)`. If the hook returns `false`, the phaser proceeds to the new phase; if it returns `true`, it enters the terminated state. The default implementation of `onAdvance` returns `true` when **registered parties have reached 0 due to deregistration**.

Example of a phaser with only one party left:

~~~java
Phaser p = new Phaser(1);
int oldPhase = p.arriveAndAwaitAdvance();
int newPhase = p.getPhase();
// oldPhase is named here for the return value:
// arriveAndAwaitAdvance() returns the post-advance phase, not the prior phase.
~~~

This is a short illustrative snippet. After a single `arriveAndAwaitAdvance()`, the phase moves from 0 to 1, and the method returns **1**. Unlike `arrive()`: `arrive()` returns **the phase in which the arrival was recorded**, not the new phase after advancing. Confusing the two values easily causes an application to wait on the wrong stage.

## 4. Three important counters: registered, arrived, unarrived

### 4.1. `getRegisteredParties()` — total parties still registered

~~~java
int registered = phaser.getRegisteredParties();
~~~

This is the number of **parties registered with this phaser**, including both those **already arrived** and those **not yet arrived** in the current phase.

Total registered changes when:

- `register()` adds **one party**.
- `bulkRegister(n)` adds **n parties**.
- `arriveAndDeregister()` makes the arriving party **leave the phaser**, decrementing registered by one.
- Certain parent/tiered phaser scenarios affect parent-level registration; one phaser's count is not the total of all parties across the entire tree.

**`arrive()` and `arriveAndAwaitAdvance()` do not deregister automatically**, so the party will usually still need to arrive in the next phase.

### 4.2. `getArrivedParties()` — number of parties arrived in the phase

~~~java
int arrived = phaser.getArrivedParties();
~~~

Reflects the number of registered parties **that have completed their arrival for the current phase**.

Suppose phase 0 has 3 parties A, B, C, none arrived yet: arrived=0. When A calls `arrive()`, arrived increases to 1; when B arrives, arrived increases to 2; when C arrives, the phase can advance, and arrived for the **new phase** resets to 0. Hence seeing `arrived=0` **is not enough to prove nobody has done work**: the phase may have just transitioned.

If a party uses `arriveAndDeregister()`, that party itself **leaves the registered total**. You cannot deduce that arrived always increments by 1 in the same way as a party that remains registered. The state after a deregister operation must consider the decrease in registered/unarrived **together**.

### 4.3. `getUnarrivedParties()` — number of parties yet to arrive

~~~java
int remaining = phaser.getUnarrivedParties();
~~~

Reflects the number of parties **not yet arrived in the current phase**. This is not the number of "running" or "CPU-busy" parties. A thread that is hung, has finished running but hasn't called arrival yet, or newly registered mid-phase all contribute to unarrived.

In a stable non-terminated state:

\[
\text{registered}=\text{arrived}+\text{unarrived}.
\]

Example:

| Stable observation point | Phase | Registered | Arrived | Unarrived |
| --- | ---: | ---: | ---: | ---: |
| Initialize `new Phaser(3)` | 0 | 3 | 0 | 3 |
| A calls `arrive()` | 0 | 3 | 1 | 2 |
| B calls `arrive()` | 0 | 3 | 2 | 1 |
| C calls `arrive()` triggering advance | 1 | 3 | 0 | 3 |

The table assumes **no extra registrations/deregistrations** during the illustrated interval. The final arrival causes the phase to increment, so afterward `unarrived` typically returns to the number of remaining registered parties rather than staying at 0 long enough for application code to "wait to see 0" by polling.

### 4.4. Do not use getters as a coordination mechanism

The Java SE 21 Javadoc explicitly states that these query methods are intended for **monitoring**, because they can reflect transient states and are **unsuitable for synchronization control logic**.

**Counter-example:**

~~~java
while (phaser.getUnarrivedParties() > 0) {
    // Busy-wait until everyone arrives?
}
// Proceed to the next step: UNSAFE.
~~~

This is **code not to use**. Because when the last party arrives, the phase can transition immediately and unarrived resets to R. The loop can spin forever or reach the wrong conclusion. It also wastes CPU and lacks a proper waiting/cancellation contract.

**Correct way:** a registered party calls `arriveAndAwaitAdvance()` when completing a step; if it already used `arrive()`, wait with `awaitAdvance(arrivalPhase)`; when interrupt/timeout is needed, use `awaitAdvanceInterruptibly(...)`.

Additionally, calling getters sequentially **is not an atomic snapshot across them**. You might read phase at time t1, registered at t2, and unarrived at t3 — each valid when read, yet not from a single consistent state. When logging/collecting metrics, document them as **approximate observations**, and do not use them to assert exactly how many threads are currently active.

## 5. How `register()` and `bulkRegister()` change the counts

### 5.1. `register()` adds one unarrived party

~~~java
Phaser phaser = new Phaser(1);
int p = phaser.register();
~~~

Initially `(phase=0, registered=1, arrived=0, unarrived=1)`. After `register()` (if no other thread arrives): `(phase=0, registered=2, arrived=0, unarrived=2)`. The method returns the phase to which the registration applied, here `0`.

### 5.2. `bulkRegister(n)` adds n parties

~~~java
Phaser phaser = new Phaser(1);
int registeredAtPhase = phaser.bulkRegister(2);
~~~

In a quiescent state, the counts change from:

~~~text
Before: phase=0, registered=1, arrived=0, unarrived=1
After:  phase=0, registered=3, arrived=0, unarrived=3
Return of bulkRegister(2): 0
~~~

- `bulkRegister(0)` adds no parties and can be used as a related phase-observation operation; however, if you only need to read the phase, use `getPhase()`.
- `bulkRegister(n)` with `n<0` throws `IllegalArgumentException`.
- Registering beyond the supported limit throws `IllegalStateException`.
- When already terminated, registration has no effect and returns a **negative phase**.
- If `onAdvance` is executing, registration may have to wait for the transition to finish before returning.

### 5.3. Dynamic registration during a phase can make the barrier wait longer

Suppose phase 4 has registered=2, unarrived=1. If a new task calls `register()` **before the phase advances**, both registered and unarrived increase; consequently existing parties must wait for the new task to arrive as well to transition the phase. This is correct behavior, but can cause a design bug if parties are added unplanned, e.g., the new task is not submitted yet or the executor lacks capacity.

**Practical rule:** register **before** work can reach the barrier; clearly manage each registration and cleanup branch when a task cannot run. A party that is registered but never arrives or deregisters will leave waiting parties stuck indefinitely.

## 6. Arrival methods and their impact on counts

### 6.1. `arrive()`: arrive without waiting

~~~java
int arrivalPhase = phaser.arrive();
~~~

`arrive()` reports that a registered party has arrived at the current phase and **returns the phase of that arrival**. It **does not block waiting** for other parties. The party remains registered for later phases unless deregistered separately.

If the last party calls arrive, the phase can advance immediately. Hence after an `arrive()` call, `getPhase()` may be greater than `arrivalPhase`.

To wait for the other parties after having arrived:

~~~java
int arrivalPhase = phaser.arrive();
int nextPhase = phaser.awaitAdvance(arrivalPhase);
~~~

This is an illustrative snippet for a **registered party**, assuming there is no second arrive call for the same party in that phase. `awaitAdvance` takes **the original phase returned by arrive**. `awaitAdvance` by itself **does not count an additional arrival**.

### 6.2. `arriveAndAwaitAdvance()`: arrive and wait

~~~java
int nextPhase = phaser.arriveAndAwaitAdvance();
~~~

A registered party both arrives and **waits until all required parties arrive** and the phase advances. The method returns **the phase after advancing** (or a negative phase on termination). For an unterminated phaser, this is the most readable option for multi-round barriers.

Do not call `arrive()` and then `arriveAndAwaitAdvance()` **in the same phase for the same party**. That counts as a double arrival; it can throw `IllegalStateException` or corrupt counts at a hard-to-spot point.

### 6.3. `arriveAndDeregister()`: arrive and leave the phaser

~~~java
int arrivalPhase = phaser.arriveAndDeregister();
~~~

Unlike `arrive()`, this method **both reports arrival and decrements the registered party count** so subsequent phases no longer wait for that party. It does not wait for the other parties to finish. The return value is **the phase of the arrival**, or negative if the phaser terminated.

Example of a quiescent state:

~~~text
Before: phase=0, registered=3, arrived=1, unarrived=2
B calls arriveAndDeregister():
After:  phase=0, registered=2, arrived=1, unarrived=1
~~~

B is removed from registered; the arrived count of the remaining registered parties stays at 1. If the departing party was the **final arrival**, the operation may trigger an advance or termination when registered drops to 0.

### 6.4. There is no normal "deregister without arrival" method

`Phaser` provides `arriveAndDeregister()`; therefore party-management logic must know whether the party has already arrived in the current phase. Do not call it carelessly after an `arrive()` already made **for the same phase** just to decrement the count: that can be a double arrival and violate the contract.

A party wanting to leave future rounds should **deregister at the arrival of the last phase it still must complete**. For cancellation/errors after a phase arrival, the application needs a safe coordination protocol rather than manually fixing counts with an extra arrival.

### 6.5. Comparison table of return values

| Method | Adds an arrival? | Waits for new phase? | Removes registration? | Return |
| --- | --- | --- | --- | --- |
| `register()` | No | Not as a barrier; may wait on `onAdvance` | No | Phase where registration took effect |
| `bulkRegister(n)` | No | Not as a barrier | No | Phase where registration took effect |
| `arrive()` | Yes | No | No | **Arrival phase** |
| `arriveAndAwaitAdvance()` | Yes | Yes | No | **Post-advance phase** or negative |
| `arriveAndDeregister()` | Yes | No | Yes | **Arrival phase** |
| `awaitAdvance(phase)` | **No** | Yes, if still at given phase | No | Current phase after wait |
| `awaitAdvanceInterruptibly(phase,timeout,unit)` | **No** | Yes, with interruption/timeout | No | Phase after wait or exception |

Observing phase/counters with getters **neither makes a party arrive nor deregisters it**.

## 7. State-by-state illustration with three parties

Suppose A, B, C are registered at phase 0. A arrives, B deregisters, C arrives last:

~~~text
                          phase   registered   arrived   unarrived
new Phaser(3)                0         3          0          3
A: arrive()                  0         3          1          2
B: arriveAndDeregister()     0         2          1          1
C: arrive()                  1         2          0          2
~~~

Explanation:

1. A remains registered and will continue to be counted for phase 1.
2. B removes its registration so future phases no longer wait for B.
3. C's arrival exhausts phase 0's unarrived count, so the phaser transitions to phase 1.
4. In phase 1, **only A and C remain**: registered=2, arrived=0, unarrived=2.

This is a state simulation in a **controlled operation order**, not a recommendation to have one thread call on behalf of multiple parties in a production application. Phaser does not automatically track "A/B/C", so the application itself must guarantee identity/ownership.

### 7.1. Common confusion: when a new phase starts, unarrived can go back up

`unarrived` decreases as parties arrive within **the same phase**, but after advancing it **resets** to count those still required to arrive in the next phase. Thus:

- `unarrived=2` in phase 0 after one party arrives means "two arrivals remaining".
- `unarrived=2` in phase 1 after B leaves means "both remaining registered parties have not yet arrived in the new round".
- The same number 2 **does not have the same temporal meaning** across different phases.

A dashboard should display **phase, registered, arrived, and unarrived together** and note that they are snapshots, rather than showing just "remaining=2" without the phase.

## 8. Complete Java 21 program: observing counts at the right moments

Goal: run **two real workers** and a **main coordinator** sharing a `Phaser`, while still getting **deterministic** output independent of which worker the OS schedules first.

Procedure:

1. `Phaser(1)` registers main as the first party: phase=0, registered=1, arrived=0, unarrived=1.
2. `bulkRegister(2)` registers **two workers** before submitting to the executor: registered=3, unarrived=3.
3. Each worker calls `arrive()`, then decrements a `CountDownLatch` so main knows the arrival actually happened; the worker calls `awaitAdvance(arrivalPhase)` and waits.
4. Main waits on the latch using `await(5,SECONDS)`: since **main has not arrived**, phase 0 cannot advance yet. At that point there is a **verifiable stable window**: phase=0, registered=3, arrived=2, unarrived=1.
5. Main calls `arriveAndAwaitAdvance()` as the final party of phase 0 arrives; phase becomes 1.
6. The workers are released, then each worker calls `arriveAndDeregister()` **in phase 1** before returning its result; main receives two `Future<Integer>`s.
7. Only main remains registered: phase=1, registered=1, arrived=0, unarrived=1.
8. Main calls `arriveAndDeregister()`, registered drops to 0, and `Phaser` is **terminated** by default.
9. Print `isTerminated()` and only check `getPhase()<0`; do not read or infer meaning from counters after termination.
10. `finally` calls `forceTermination()` to release waiters on the error branch, then shuts down the executor with a timeout.

Counter reads are placed **before workers start**, **while main is holding phase 0**, or **after both worker Futures have completed**. This avoids relying on a getter snapshot being mutated concurrently by other threads.

Create the file `src/main/java/demo/PhaserCountsExample.java`:

~~~java
package demo;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;

public final class PhaserCountsExample {
    private PhaserCountsExample() {}

    private static String snapshot(Phaser phaser) {
        return "phase=" + phaser.getPhase()
                + ",registered=" + phaser.getRegisteredParties()
                + ",arrived=" + phaser.getArrivedParties()
                + ",unarrived=" + phaser.getUnarrivedParties();
    }

    private static Callable<Integer> worker(Phaser phaser,
                                              CountDownLatch bothArrived) {
        return () -> {
            int arrivalPhase = phaser.arrive();
            bothArrived.countDown();
            int nextPhase = phaser.awaitAdvance(arrivalPhase);
            phaser.arriveAndDeregister();
            return nextPhase;
        };
    }

    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1); // Main is a registered party.
        System.out.println("initial=" + snapshot(phaser));

        int registrationPhase = phaser.bulkRegister(2);
        System.out.println("registration-phase=" + registrationPhase);
        System.out.println("after-register=" + snapshot(phaser));

        CountDownLatch bothArrived = new CountDownLatch(2);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> first = executor.submit(worker(phaser, bothArrived));
            Future<Integer> second = executor.submit(worker(phaser, bothArrived));

            if (!bothArrived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not arrive");
            }
            System.out.println("workers-arrived=" + snapshot(phaser));

            int nextPhase = phaser.arriveAndAwaitAdvance();
            System.out.println("main-next-phase=" + nextPhase);

            int firstPhase = first.get(5, TimeUnit.SECONDS);
            int secondPhase = second.get(5, TimeUnit.SECONDS);
            System.out.println("workers-next-phase=" + firstPhase + "," + secondPhase);
            System.out.println("after-workers=" + snapshot(phaser));

            int deregistrationPhase = phaser.arriveAndDeregister();
            System.out.println("main-deregister-phase=" + deregistrationPhase);
            System.out.println("terminated=" + phaser.isTerminated());
            System.out.println("phase-negative=" + (phaser.getPhase() < 0));
        } finally {
            phaser.forceTermination(); // Release waiters if an earlier step fails.
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                throw new IllegalStateException("Executor did not terminate");
            }
        }
    }
}
~~~

Compile and run with **JDK 21** from the directory containing `src`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/PhaserCountsExample.java
java -cp out demo.PhaserCountsExample
~~~

**Exact verified stdout on Windows with Java 21:**

~~~text
initial=phase=0,registered=1,arrived=0,unarrived=1
registration-phase=0
after-register=phase=0,registered=3,arrived=0,unarrived=3
workers-arrived=phase=0,registered=3,arrived=2,unarrived=1
main-next-phase=1
workers-next-phase=1,1
after-workers=phase=1,registered=1,arrived=0,unarrived=1
main-deregister-phase=1
terminated=true
phase-negative=true
~~~

### 8.1. Line-by-line explanation and checked invariants

| Line | Explanation |
| --- | --- |
| `initial=phase=0,registered=1,arrived=0,unarrived=1` | Main coordinator is registered, has not arrived |
| `registration-phase=0` | `bulkRegister(2)` applied at phase 0, did not advance |
| `after-register=phase=0,registered=3,arrived=0,unarrived=3` | Main + two workers, all three unarrived |
| `workers-arrived=phase=0,registered=3,arrived=2,unarrived=1` | Latch confirmed both workers arrived; main is the last unarrived party |
| `main-next-phase=1` | Main makes final arrival and waits; barrier advances to phase 1 |
| `workers-next-phase=1,1` | Both workers' `awaitAdvance(0)` released; each sees phase 1 |
| `after-workers=phase=1,registered=1,arrived=0,unarrived=1` | Both workers called `arriveAndDeregister` from phase 1; main remains |
| `main-deregister-phase=1` | Main leaves phase 1; method returns arrival phase 1 |
| `terminated=true` | Registered count drops to 0; default `onAdvance` terminates phaser |
| `phase-negative=true` | Post-termination, `getPhase()` is negative per contract; do not assume a specific negative number |

This output intentionally **does not print thread names or scheduling order**. While the two workers arrive in phase 0, main has not arrived so the phase cannot advance on its own; after `Future.get`, both workers have deregistered, so counts are stable before main leaves. In a real program without these coordination points, getters can change immediately.

### 8.2. Why is `CountDownLatch` in the Phaser example?

`CountDownLatch` only lets **main know for sure that both workers have called `arrive()`** before reading the snapshot. It **does not replace the Phaser barrier**. `Phaser` itself is what ensures workers proceed only when main also arrives.

This is a choice for deterministic testing. In real applications, there is no need to pair a latch with every Phaser; use a latch only when you genuinely need an "observation point reached" event.

### 8.3. Why do workers use `arrive() + awaitAdvance()`?

Splitting into two steps lets the worker:

~~~java
int arrivalPhase = phaser.arrive();
bothArrived.countDown();
int nextPhase = phaser.awaitAdvance(arrivalPhase);
~~~

Notify main via the latch **after** the arrival has been recorded, and only then wait for the phase transition. Using `arriveAndAwaitAdvance()` directly would block the worker at the barrier with no intermediate "arrived" notification point for main to verify the counters. In business code that doesn't need counter observation, `arriveAndAwaitAdvance()` is usually more concise.

### 8.4. Why do workers deregister in phase 1 instead of phase 0?

Each worker called `arrive()` in phase 0 and waited for the advance. Once the phase transitions to 1, it is a new round; the worker calls `arriveAndDeregister()` **once for phase 1**, both arriving and leaving the barrier. This **avoids a double arrival in the same phase**.

If a worker called `arriveAndDeregister()` right after `arrive()` in phase 0, it would attempt to arrive twice for one registration in a single phase, violating the contract.

### 8.5. Why not print counts after termination?

The `getArrivedParties` and `getUnarrivedParties` Javadoc notes that when a phaser is terminated, their return values **have no meaningful guaranteed semantics**. Therefore the demo only verifies `isTerminated()==true` and the negative sign of `getPhase()`. Post-termination counts should not be used for job-management decisions.

### 8.6. Why is `forceTermination()` in `finally`?

If a worker fails or the coordinator hits an exception, the other side may be waiting in `awaitAdvance`. `forceTermination()` puts the phaser into the terminated state and unblocks waiters. The example also shuts down and awaits termination on its executor so threads do not outlive the test.

**Important:** `forceTermination()` **does not automatically interrupt/kill all workers** or guarantee business work is rolled back. Workers must have a policy to check termination/error so they do not keep processing a canceled step. In the demo, the executor is also shut down cleanly with a timeout.

## 9. Distinguishing `arriveAndAwaitAdvance` from `awaitAdvance`

Two easily confused methods:

~~~java
// Registered party, not yet arrived in the current phase:
int next = phaser.arriveAndAwaitAdvance();

// Party that already called arrive() and holds arrival phase p:
int next2 = phaser.awaitAdvance(p);
~~~

In the first line, the method **counts an arrival itself** and then waits. In the second line, `awaitAdvance` **does not count a new arrival**; it only waits for the given phase to change.

### 9.1. Can an unregistered observer wait?

Per the API, `awaitAdvance(int)` can be used by **any thread** as an observer with an appropriate phase number. The observer does not need to be a registered party because this method does not report an arrival.

Conversely, `arrive()`/`arriveAndAwaitAdvance()`/`arriveAndDeregister()` should only be called by **a registered party**, because they mutate internal counts. Phaser does not check thread identities; the caller is responsible for correctness.

### 9.2. `awaitAdvance(phase)` does not wait on the wrong phase

~~~java
int observedPhase = phaser.getPhase();
int after = phaser.awaitAdvance(observedPhase);
~~~

This is a simple observer example that **can wait forever** if nobody advances the phase anymore. If the phaser is already at a phase different from the argument when called, the method **returns immediately**; this is useful behavior to avoid missing an advance signal that occurred before waiting began. For production code needing interruption/timeout, choose the interruptible overload.

### 9.3. Timeout and interruption

~~~java
int observed = phaser.getPhase();
try {
    int next = phaser.awaitAdvanceInterruptibly(
            observed, 5, TimeUnit.SECONDS);
    if (next < 0 || phaser.isTerminated()) {
        // Phaser has terminated; do not treat as a successful phase.
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Signal cancellation/cleanup per policy.
} catch (TimeoutException ex) {
    // Wait timed out; Phaser does NOT auto-deregister or terminate.
}
~~~

This is **illustrative code** requiring imports and full business error handling. `awaitAdvanceInterruptibly` declares checked `InterruptedException` and `TimeoutException`. Per the Javadoc, **timeout/interruption of a wait does not automatically alter phaser state**. If a registered party stops participating after a timeout, there must be a **recovery policy** to avoid leaving others stuck; in many unexpected failures you can call `forceTermination()` to release all waiters, then close/cancel jobs.

The uninterruptible `awaitAdvance(int)` **keeps waiting even if the thread is interrupted**; do not use it when prompt stopping on interrupt is mandatory without another termination path.

## 10. Termination and counts after termination

A `Phaser` can become terminated via:

- `onAdvance(phase, registeredParties)` returning `true` when preparing to advance. By default, it returns true when parties drop to **0 via deregistration**.
- `forceTermination()` forcing the phaser to terminate and release waiters, e.g., when a pipeline fails.

### 10.1. Negative phase values

When `isTerminated() == true`:

- `getPhase()` returns a **negative** value.
- Sync methods usually return a negative phase immediately instead of waiting.
- `register()/bulkRegister()` **add no new parties** and return a negative phase.
- `getArrivedParties()/getUnarrivedParties()` counts are **meaningless without guarantees**; do not use them to estimate progress after termination.
- Repeated calls to `forceTermination()` when already terminated have no further effect; it does not automatically set registered count to 0.

**Do not treat a negative phase as "phase -1" in a business sequence sense:** the negative sign encodes the termination state. If you need to handle the termination reason (success, timeout, task error), the application must manage its own state/exceptions; `Phaser` does not hold a business-result object.

### 10.2. Overriding `onAdvance` for a fixed number of rounds

You can stop the phaser after N rounds complete:

~~~java
Phaser phaser = new Phaser(3) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return phase >= 4 || registeredParties == 0;
    }
};
~~~

This is **illustrative code**: at phases 0, 1, 2, 3, 4, registered parties make full arrivals; the final arrival at phase 4 makes the hook return true, terminating after **5 rounds**. Because this is an anonymous subclass in Java, imports are needed and parties must coordinate enough rounds; never call arrival from an unregistered party. Do not perform heavy blocking work inside `onAdvance`, since the hook runs on the party triggering the transition and can stall waiting threads.

### 10.3. Should you check `getUnarrivedParties()==0` to decide when to stop?

No. There is no contract that the application will manage to observe 0 between the final arrival and the transition; the phase may advance before the caller reads it. If you want to stop after N rounds, use `onAdvance` or a coordinator with phase-aware state, not spinning on getters.

## 11. Using Phaser in a multi-step processing workflow

Consider a pipeline of three tasks: data parsing, transformation, and reconciliation. Each round consists of tasks coordinating at one point:

~~~text
Phase 0:    worker A ... compute     -> arrive
            worker B ... compute     -> arrive
            worker C ... compute     -> arrive
                                     [ADVANCE]
Phase 1:    worker A ... next step   -> arrive
            worker B ... next step   -> arrive
            worker C ... next step   -> arrive
                                     [ADVANCE]
Phase 2:    ...
~~~

If all parties remain fixed across all rounds, the code is:

~~~java
for (int round = 0; round < 3; round++) {
    performIndependentStep(round);
    int nextPhase = phaser.arriveAndAwaitAdvance();
    if (nextPhase < 0) {
        break; // Termination/abort.
    }
}
phaser.arriveAndDeregister();
~~~

This is **illustrative Java pseudocode**; `performIndependentStep` and per-party registration are required, along with a policy ensuring no redundant `arriveAndDeregister()` is called after termination. It shows the barrier placed **after each round's work**.

If one party has less work, it can deregister upon completing the last round it participates in. Later rounds will then not wait for the departed party. However, adding/removing parties arbitrarily right while a phase is advancing must be designed carefully so you do not unexpectedly alter who must wait in the next round.

### 11.1. Dynamic party registration vs. dynamic thread creation

Some applications create new tasks at runtime. `register` increases the barrier population, yet **does not create or run a thread**. Conversely, starting a thread **does not automatically register it with a Phaser**. Both operations must be coordinated:

- Register before submitting a worker responsible for arrival.
- If submission fails and the worker never runs, handle the registered count properly.
- If a worker completes/leaves the workflow, deregister at the right time.
- Never leave a party registered with no code left able to report arrival, as other parties would wait forever.

In systems with timeouts/cancellation, build a lifecycle manager that tracks who has registered, which phase they are in, and whether they are still allowed to arrive/deregister. `Phaser` does not provide `isRegistered(Thread)` or party ID tracking.

### 11.2. Insufficient thread pool capacity causes stalls

If 5 parties are registered while the executor only has 2 threads, and the first two workers call `arriveAndAwaitAdvance()` and block at the barrier, the remaining three tasks have no threads to run on, resulting in starvation/application deadlock. Phaser **does not automatically increase pool size**. With `ForkJoinPool`, certain coordination/compensation mechanisms exist, but you still must design sufficient progress capacity and avoid uncontrolled locks/I/O blocking.

In the demo in section 8, the executor had **2 threads** for **2 workers**, while main was the third party running on its own thread. Thus every registered party had an execution path to the barrier.

### 11.3. Memory consistency

The Phaser Javadoc specifies that actions prior to an `arrive` operation **happen-before** the corresponding phase advance and `onAdvance`, which in turn happen-before actions following the phase advance. This is one reason phaser is a true synchronization primitive, stronger than polling a count variable without clear happens-before semantics.

Still, visibility guarantees do not eliminate every race. If multiple workers **write to the same element before the barrier**, the barrier does not automatically make those writes atomic or conflict-free. Partition data by region or use proper synchronization for mutable data.

## 12. Phaser compared with CountDownLatch and CyclicBarrier

| Criterion | `Phaser` | `CountDownLatch` | `CyclicBarrier` |
| --- | --- | --- | --- |
| Mechanism | Multi-phase barrier with variable parties | Count down to 0, one-shot | Reusable barrier with fixed parties |
| Number of parties | Flexible `register`/`deregister` | Fixed count at constructor, decrements to 0 | Fixed parties at creation |
| Reusable across rounds | Yes | Does not auto-reset | Yes |
| Read round number | `getPhase()` | No equivalent generation | Has `getNumberWaiting()`, not equivalent to phase ID |
| Read total parties | `getRegisteredParties()` | `getCount()` is a countdown, not registered parties | `getParties()` |
| Count unarrived in phase | `getUnarrivedParties()` | `getCount()` for one-shot | No equivalent public unarrived counter |
| Arrive and leave | `arriveAndDeregister()` | No registration/deregistration | No dynamic deregistration |
| Forced termination | `forceTermination()` | No equivalent termination | `reset()` with broken-barrier semantics, differs from Phaser |

**Do not choose Phaser just because it has more getters.** Choose it when you need a multi-phase barrier and/or changing party counts. If you only need to wait once for a fixed set of tasks, `CountDownLatch` can be simpler. If the barrier is multi-round with fixed parties and `CyclicBarrier`'s broken-barrier policy fits, it is also a valid modern choice.

## 13. Monitoring metrics are useful, but must not become race conditions

In operational dashboards, you can log:

~~~java
System.out.printf(
    "phase=%d registered=%d arrived=%d unarrived=%d%n",
    phaser.getPhase(),
    phaser.getRegisteredParties(),
    phaser.getArrivedParties(),
    phaser.getUnarrivedParties());
~~~

This is a monitoring illustration. These values can change while formatting the string; in particular, if the phase advances between two getter calls, `registered=arrived+unarrived` **may not match in that single log line**. That alone does not prove Phaser has a bug. If you need an absolutely consistent snapshot for business logic, build external synchronization/state or record data at coordinated quiescent points.

### 13.1. When is a snapshot valid for testing?

You can assert counters during **intervals guaranteed to have no threads mutating the Phaser**:

- Before launching workers, after registering all required parties.
- After a `CountDownLatch` confirms workers have `arrive`d, while a coordinator **has not arrived yet**, so the phase cannot advance and workers are blocked.
- After workers have finished and deregistered, while the coordinator still waits to arrive in the new phase.
- After a synchronous call guaranteeing phase completion, provided no other thread is concurrently mutating registration/arrival.

Do not use `Thread.sleep(100)` to "make sure workers have arrived". Sleep does not provide the necessary data or ordering guarantees.

### 13.2. When should you log the phase as well?

If a log only records `unarrived=2`, a reader does not know "two parties remaining of which phase". Including the phase in the log clarifies that unarrived resets after each phase, though it remains multiple non-atomic getter calls.

### 13.3. A getter returning 0 does not show all workflows are finished

`getRegisteredParties()==0` can indicate there are currently no parties on the phaser, but it does not prove every business request in the system has committed/flushed or that no new tasks are being submitted. `Phaser` only synchronizes **registered parties**. Unregistered work or external I/O still requires its own lifecycle tracking.

## 14. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Treating `registered` as the OS thread count | Parties are not bound to thread identities in the API | Manage logical participants separately |
| Treating `unarrived` as tasks not yet started | A task may have run and simply not reported arrival yet | Read it as parties not yet arrived |
| Treating `arrived=0` as nobody doing work | Phase may have just advanced and reset counts | Check phase and lifecycle events |
| Calling `arrive()` twice for one party in one phase | Double arrival, violates contract | Each party arrives exactly once |
| Calling `arrive()` then `arriveAndAwaitAdvance()` in the same phase | Counts two arrivals | Use `awaitAdvance(arrivalPhase)` after arrive |
| Calling `arriveAndDeregister()` after an arrive in the same phase | Can cause double arrival | Deregister on the proper arrival turn |
| Registering and forgetting to submit the worker | Unarrived can never reach 0 | Coordinate registration and submission/cleanup |
| Worker throws an exception without handling its registered party | Barrier hangs | Error policy, possibly `forceTermination` |
| Reading counts in a while loop as a barrier | Getters are only for monitoring | Use arrive/await |
| Treating `getPhase()` as an ID that never wraps | Wraps at `Integer.MAX_VALUE` | Do not use as a permanent unique ID |
| Treating negative phase as a business phase | Negative phase indicates termination | Check `isTerminated` |
| Reading `getUnarrivedParties` after termination for cleanup | Value has no contract meaning left | Track state/lifecycle separately |
| Assuming `awaitAdvanceInterruptibly` timeout auto-removes party | Timeout does not alter Phaser | Recover and deregister/terminate per policy |
| Using `awaitAdvance()` when interrupts are required | Method is uninterruptible | Choose the interruptible overload |
| Creating more workers than executor capacity and all block | Queued tasks cannot reach the barrier | Guarantee progress capacity |
| Overriding `onAdvance` to do long I/O/blocking | Final party gets stuck during transition | Keep hook short |
| Mistaking `arrive()` return for next phase | Return value is the arrival phase | Use `awaitAdvance` or `getPhase` by context |
| Mistaking `arriveAndAwaitAdvance()` return for arrival phase | It returns post-advance phase or negative | Handle accurately |
| Thinking `register()` starts a task | It only increments counts | Create/submit tasks yourself |
| Adding unlimited parties to a single Phaser | Maximum limit of 65,535 parties | Use tiered phasers or appropriate scaling |
| Using phase count instead of transaction count | Phase is not equivalent to business outcome | Track jobs/results separately |

## 15. Exercises with answers

**Q1.** What are the initial values of `getPhase/getRegistered/getArrived/getUnarrived` for `new Phaser(4)`?  
**Answer:** `(0,4,0,4)`.

**Q2.** If one party calls `arrive()` from state `(0,4,0,4)` with no concurrent operations, what is the new state?  
**Answer:** `(0,4,1,3)`.

**Q3.** If the remaining three parties arrive one by one, what is the typical state after the last one?  
**Answer:** `(1,4,0,4)`, because the phase advanced and arrived/unarrived reset for the new round.

**Q4.** Does `getRegisteredParties()==4` mean exactly four Java threads are currently running?  
**Answer:** No. Parties are logical registrations; Phaser has no thread identities inside.

**Q5.** What does `getUnarrivedParties()==1` mean?  
**Answer:** One registered party had not yet reported arrival for the current phase at the moment of observation.

**Q6.** Does `getArrivedParties()==0` mean no worker has ever arrived?  
**Answer:** No. A new phase may have just started, resetting all prior arrivals.

**Q7.** Why might `registered=arrived+unarrived` fail to match in a log?  
**Answer:** Getters read at different instants while phases/registrations can change; it is not an atomic snapshot.

**Q8.** What is the difference between `register` and `arrive`?  
**Answer:** Register adds an unarrived party; arrive reports that a party has arrived. They are two distinct actions.

**Q9.** Does `bulkRegister(3)` create three threads?  
**Answer:** No. It only adds three registrations; the application submits the three tasks itself.

**Q10.** Does `arrive()` return the current/arrival phase or the next phase?  
**Answer:** It returns the phase to which the arrival applied, which may differ from `getPhase()` after a final arrival triggers an advance.

**Q11.** What does `arriveAndAwaitAdvance()` return?  
**Answer:** The phase after advancing or a negative phase when terminated; it both arrives and waits.

**Q12.** Does `awaitAdvance(p)` count an additional arrival?  
**Answer:** No. It only waits for the phase to change from `p`, or returns immediately if already different/terminated.

**Q13.** When should `arriveAndDeregister` be used?  
**Answer:** When a party completes its arrival and no longer needs to be counted in future phases; do not call it if the party already arrived in the same phase.

**Q14.** Can a new party calling register while the current phase is still waiting slow down the barrier?  
**Answer:** Yes. It increases registered/unarrived counts that must be satisfied before the phase can advance.

**Q15.** What does `getPhase()<0` mean?  
**Answer:** The Phaser has terminated; verify explicitly with `isTerminated()`.

**Q16.** Should you read `getUnarrivedParties` after termination to see who hasn't finished?  
**Answer:** No. The Javadoc states that count has no guaranteed meaning; separate state is needed.

**Q17.** If `awaitAdvanceInterruptibly` times out, has the phaser auto-deregistered?  
**Answer:** No. Timeout does not modify the phaser; recovery must be designed by the application.

**Q18.** Does the default `Phaser()` with 0 parties terminate immediately?  
**Answer:** No, it starts at phase 0 and can `register` new parties. Default termination relates to a phase advance when parties reach 0 via deregistration.

**Q19.** Why did the example use `CountDownLatch(2)` alongside `Phaser`?  
**Answer:** So main knows both workers have arrived before snapshotting the counters. Phaser is still the barrier deciding the advance to phase 1.

**Q20.** In the demo, why is `registered=1` instead of 3 after both worker Futures complete?  
**Answer:** Both workers called `arriveAndDeregister()` in phase 1, leaving only main registered.

**Q21.** Why does main finally see `phase-negative=true`?  
**Answer:** Main removed the final registration; the default `onAdvance` terminated the phaser, giving `getPhase` a negative value.

**Q22.** If a worker fails before arriving, what must be done?  
**Answer:** Do not leave other parties waiting forever; apply a recovery policy such as `forceTermination` on the phaser, report the error to the workflow, and clean up executor/resources.

**Q23.** Is `getRegisteredParties()` on a child phaser in a tree model the total of all threads across the root and children?  
**Answer:** No. It reflects parties **registered on that phaser itself**; a child with parties can be registered as a single party on the parent in a tiered phaser.

**Q24.** If `arriveAndAwaitAdvance()` returns with no error, does it guarantee the business task has committed to the database?  
**Answer:** No. It only guarantees that participating parties arrived for synchronization; transaction/I/O state requires its own business mechanism.

## 16. Production checklist

- [ ] Clearly define what a party represents (worker, task, phase participant); do not confuse with OS threads.
- [ ] Register the exact count before tasks reach the barrier, with cleanup if submission fails.
- [ ] Each party arrives **once per phase**, with no double arrivals.
- [ ] Use `arriveAndAwaitAdvance` when a barrier is needed, `arrive()+awaitAdvance` when splitting the two steps is needed.
- [ ] Use `arriveAndDeregister` on the last arrival round the party participates in; never call it carelessly after another arrival in the same phase.
- [ ] Never use `getUnarrivedParties`/`getArrivedParties` in place of synchronization; monitoring only.
- [ ] When logging counters, include the phase and note that the snapshot is non-atomic.
- [ ] Never rely on `unarrived=0` to detect phase advances.
- [ ] Check for negative phase/`isTerminated` before continuing business logic.
- [ ] Never use post-termination counts to infer how many jobs are still running.
- [ ] Have a timeout/interruption strategy and fail-fast recovery; never leave a missing party dangling forever.
- [ ] Use `awaitAdvanceInterruptibly` if waiting needs a deadline/interrupt, knowing timeout does not mutate the phaser.
- [ ] Ensure executor capacity is sufficient for all parties that can concurrently wait at the barrier.
- [ ] Do not block for long in `onAdvance` and do not call arrival/wait methods inside the hook in unspecified ways.
- [ ] With many parties, consider tree/tiered phasers and understand counts are local to each phaser.
- [ ] Do not treat phase numbers as permanent unique IDs; mind wraparound when large.
- [ ] Use snapshots/input ownership and proper synchronization for shared data; Phaser does not fix all data races.
- [ ] Write unit tests for 0/1/n parties, register, arrive, deregister, timeout, termination, and phase transitions.
- [ ] Protect producers/consumers against registering tasks not guaranteed to run.
- [ ] Shut down application-owned threads/executors and release waiters on error.
- [ ] Use only current Java `Phaser` APIs and guidance applicable to modern JDKs.

## 17. Official documentation

- [Java SE 21 — Phaser](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html): `getPhase`, `getRegisteredParties`, `getArrivedParties`, `getUnarrivedParties`; registration/arrival semantics, monitoring, termination, `onAdvance` hook, and tiering.
- [Java SE 21 — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html): clear observation-point signal in the example (does not replace the main barrier).
- [Java SE 21 — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): submitting worker tasks, `Future`, and shutdown.
- [Java SE 21 — CyclicBarrier](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): comparison with a fixed-party reusable barrier.
- [Java SE 21 — TimeUnit](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/TimeUnit.html): configuring wait timeouts/deadlines.

**Conclusion:** `Phaser` manages a reusable barrier via a **phase number** and three counters: **registered / arrived / unarrived**. In a quiescent state, `registered = arrived + unarrived`; when the last party arrives, the phase increments and the arrival counters start a new round. `register` adds a party to wait for, `arrive` records a party's arrival, and `arriveAndDeregister` removes a party from future rounds. **Getters are only observational data**, not accurate coordination signals; use `arriveAndAwaitAdvance` or `awaitAdvance` for synchronization, and handle termination/errors explicitly on modern Java.
