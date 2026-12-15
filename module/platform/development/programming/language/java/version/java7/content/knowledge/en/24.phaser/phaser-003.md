# Java 7 — Phaser: Flexible Registration with register and bulkRegister

## 1. Why does Phaser need flexible registration?

A parallel processing problem often has stages (*phases*): data preparation, computation, aggregation, and result handoff. Before moving to the next stage, a group of tasks must signal **arrival at the synchronization point**. When the number of participants is fixed, `CountDownLatch` or `CyclicBarrier` can satisfy some needs. However, if the number of tasks can **grow or shrink at runtime**, `java.util.concurrent.Phaser` provides a more flexible model.

Two primary methods:

- `register()`: registers **one additional unarrived party** with the phaser.
- `bulkRegister(int parties)`: registers **multiple unarrived parties at once**, avoiding repeated `register` calls and helping initialize a batch of work with clear structure.

The corresponding method when a party finishes and no longer participates in subsequent stages is `arriveAndDeregister()`: **both reporting arrival at the current phase and reducing the registered party count for later phases**.

This lesson explains exactly how registration works, when registration takes effect, party/unarrived counts, handling return values, registering while a phase is active, race risks with task submission, termination lifecycle, mistakes when misusing arrival, and runnable Java 17+ examples. The `Phaser` API has existed since Java 7 and **remains current on Java SE 17+**.

## 2. Core vocabulary: party, phase, arrival

A **party** is a **synchronization participation obligation** tracked inside the phaser. A party is **not a thread ID** automatically stored by Java. Calling `register()` only increments counters; Java **does not create a thread**, does not maintain a list of registered threads, and does not guarantee that the thread calling `register` will be the thread calling `arrive`.

A **phase** is a synchronization round, starting at **0**. When all parties accounted for in that phase have reported arrival, the phaser **advances** to the next phase. Phases can repeat across many stages.

**Arrival** is the act of a party signaling it has finished its work for the current phase. A party can choose:

- `arrive()` — arrives **without waiting** and **stays registered** for the next phase.
- `arriveAndAwaitAdvance()` — arrives and **waits for the phase to advance**.
- `arriveAndDeregister()` — arrives while **leaving the registered group**.

These calls are not equivalent to `register()`: **`register` adds an obligation to arrive**, whereas `arrive` fulfills an obligation in the current phase.

### 2.1. Three key counters

| Method | Meaning |
| --- | --- |
| `getRegisteredParties()` | Total number of currently registered parties |
| `getUnarrivedParties()` | Number of parties that have **not yet** reported arrival for the current phase |
| `getArrivedParties()` | Number of parties that have reported arrival for the current phase |
| `getPhase()` | Current phase; negative value if the phaser has terminated |
| `isTerminated()` | Whether the phaser has entered the terminated state |

Before concurrent activity, when the phaser is normally active:

```text
registered parties = arrived parties + unarrived parties
```

However, getters are **observational snapshots** that can change immediately as other threads register/arrive/deregister. Do not treat multiple separate reads as a single atomic snapshot, and **do not use `getUnarrivedParties()` as a substitute for properly arriving at the barrier**.

### 2.2. Diagram of a phase

```text
Phaser phase 0, parties=3, unarrived=3

Party A arrive() --------------> unarrived=2
Party B arrive() --------------> unarrived=1
Party C arrive() --------------> unarrived=0
                                         |
                                         v
                                  ADVANCE 0 -> 1
                                         |
                           phase 1, unarrived=3
```

If during phase 0 a party calls `arriveAndDeregister()`, the total number of parties in the new phase will be **smaller**, because that party no longer participates. If right in the middle of phase 0 a new task registers, the unarrived count of the current phase can **increase**. This is the most important difference from a barrier with a fixed number of participants.

## 3. Registration API and return values

Signatures:

```java
public int register();
public int bulkRegister(int parties);
```

These are **API signatures**, not a standalone program snippet.

| Call | Effect when phaser is active | Return value | Notes |
| --- | --- | --- | --- |
| `register()` | Adds 1 registered, 1 unarrived | Phase to which registration applied | May wait for an in-progress `onAdvance` |
| `bulkRegister(n)`, positive n | Adds n registered, n unarrived | Phase to which registration applied | `n` is **additional** parties, not total |
| `bulkRegister(0)` | Does not change party count | Current phase | Useful for checking edge cases, creates no party |
| `bulkRegister(n)`, negative n | Invalid | Throws `IllegalArgumentException` | Validate count beforehand |
| Register on a terminated phaser | Does **not** add any party | Negative phase number | Must not be treated as successful registration |
| Exceeding maximum supported parties | Cannot add that many | Throws `IllegalStateException` | Finite implementation/API limit |

**Note:** `register()` and `bulkRegister(...)` **do not return a party ID**. The `int` value they return is **the phase number to which registration applied**, not the current party count and not a generic 0/1 success code.

### 3.1. Example immediately after initialization

```java
Phaser phaser = new Phaser(1);  // One party: controller.
int p1 = phaser.register();      // Adds one party.
int p2 = phaser.bulkRegister(3); // Adds three parties.
int count = phaser.getRegisteredParties(); // 5 if no concurrent mutation yet.
```

This snippet sits inside a Java method with `import java.util.concurrent.Phaser;`. Both `p1` and `p2` are the phase to which registration applied; if nobody has advanced the phase, both equal **0**. Do not interpret `bulkRegister(3)` as "setting total parties to 3" — it **adds three more**.

### 3.2. Why must you check for a negative value?

A phaser may already be terminated because all parties left, `onAdvance(...)` returned true, or `forceTermination()` was called. At that point:

```java
int phase = phaser.register();
if (phase < 0) {
    throw new IllegalStateException("Phaser is already terminated");
}
```

This snippet is inside a method with an existing `Phaser phaser`. Check `bulkRegister(n)` the same way. Ignoring a negative value and launching a worker to call `arriveAndAwaitAdvance()` can break "joined" logic: **registration never actually took place**.

### 3.3. bulkRegister(0) does not mean releasing anyone

`phaser.bulkRegister(0)` is an operation that **adds no parties**. It does not call arrive, does not deregister, does not advance on its own, and does not release waiting threads. Do not use it in place of reporting completion.

## 4. Initialize parties via constructor or register later?

`Phaser` provides:

```java
Phaser empty = new Phaser();  // 0 parties, phase 0.
Phaser three = new Phaser(3); // 3 registered parties, all unarrived.
```

These two standalone lines are valid inside a Java 17+ method. They are close in meaning to pre-registration, but have different lifecycle structures:

- `new Phaser()`: starts with **no parties**, still unterminated; participants must be registered as needed.
- `new Phaser(3)`: starts immediately with three arrival obligations in phase 0.
- `new Phaser(1)`: commonly used when the **controller/main thread also participates in the barrier**; the controller is responsible for calling arrive each phase or deregistering.
- `new Phaser(0)` also creates an empty active phaser; do not assume it terminates immediately upon construction.

### 4.1. When to use the constructor count?

Use it when the initial party count is known with certainty, especially if all workers are created/registered right away. For instance, with 4 fixed workers, use `new Phaser(4)` and each worker performs one arrival per phase.

However, if the controller also participates, count **+1**. With four workers + controller, that is **5 parties**, not 4.

### 4.2. When to use register()?

When tasks are added one by one, for example a new worker taking responsibility for completing future phases:

```java
int joinedPhase = phaser.register();
if (joinedPhase < 0) {
    // Do not submit task because registration did not succeed.
}
```

This is convenient in code where a task registers itself, provided you ensure the task **gets submitted/executed or has cleanup** after registration. If submission is rejected and the party stays registered without arriving, the barrier can hang.

### 4.3. When to use bulkRegister(n)?

When you already have a **batch of n tasks** jointly responsible for participating, especially before submitting via `ExecutorService`:

```java
Phaser phaser = new Phaser(1);  // Controller.
int registeredAt = phaser.bulkRegister(tasks.size());
if (registeredAt < 0) {
    throw new IllegalStateException("Cannot register batch");
}
```

This snippet sits inside a method where `List<?> tasks` is defined. Submit the corresponding tasks afterward; every task must complete the exact number of arrivals and leave the group when its lifecycle ends.

The benefit of bulk registration: **updating a batch in a single call** instead of multiple `register()` calls, making it easy to ensure "all workers are registered before the controller starts waiting". However, it **does not create/submit tasks itself**, and does not issue identifying tokens per party.

## 5. Registration during an active phase

Phaser differs from `CyclicBarrier` in that the party count can change **between phases**, or even **while a phase is waiting for its final arrivals**.

Suppose:

```text
phase 0: parties=2, unarrived=2
A has called arrive(): parties=2, unarrived=1
C calls register(): parties=3, unarrived=2  <-- adds obligation to phase 0
C calls arriveAndDeregister(): parties=2, unarrived=1
Controller calls arriveAndAwaitAdvance():
    unarrived drops to 0 -> phase advances to 1
```

If C neither arrives nor deregisters in phase 0, the controller still has to wait for C. **Late registration can delay the current barrier.** When an application runs multi-threaded, the timing of when registration applies can race with a phase advance; use the **returned phase number** to know which phase the registration belongs to. Do not guess by reading `getPhase()` beforehand and assuming it is atomic with the `register` call.

### 5.1. register() while onAdvance is running

The Java SE 17 Javadoc notes that if `onAdvance(int,int)` is currently being invoked, `register()` and `bulkRegister()` **may have to wait for the `onAdvance` callback to finish** before returning. Therefore, do not advertise `register` as "never blocks".

Consequence: `onAdvance` should be **brief, free of long blocking I/O, and must not call back into register/arrival/waiting methods on the same phaser**. The Javadoc states the effects of registration/arrival/waiting inside `onAdvance` are unspecified.

### 5.2. Race to avoid: checking phase before registering

It is faulty coordination if code assumes:

```java
int observed = phaser.getPhase();
// Another thread could complete the barrier right here!
int registrationPhase = phaser.register();
// registrationPhase may differ from observed.
```

This is an illustrative snippet, not a bug that triggers every time. The right practice is **using `registrationPhase`** as the phase to which registration applied. If business logic requires a task to belong to a specific wave/phase, there must be an **application-level protocol** that closes participant admission for that wave before letting the barrier advance.

### 5.3. No separate deregister method without arrival

The standard API has `arriveAndDeregister()`, meaning departure **coincides with reporting arrival for the current phase**. If you just registered and the task never gets submitted, the controller must coordinate **a corresponding `arriveAndDeregister`** or force termination per the failure policy, rather than trying to "subtract using `getRegisteredParties()`".

## 6. Three arrival and waiting styles to distinguish

| API | Marks arrival? | Waits for phase advance? | Keeps party for next phase? |
| --- | --- | --- | --- |
| `arrive()` | Yes | No | Yes |
| `arriveAndAwaitAdvance()` | Yes | Yes | Yes |
| `arriveAndDeregister()` | Yes | No | **No** |
| `awaitAdvance(phase)` | **No** | Yes, if still at passed phase | Does not change party count |
| `awaitAdvanceInterruptibly(phase)` | **No** | Yes, interruptible | Does not change party count |
| `awaitAdvanceInterruptibly(phase,timeout,unit)` | **No** | Yes, bounded by timeout | Does not change party count |

### 6.1. A party arrives without waiting

```java
int arrivalPhase = phaser.arrive();
doOtherIndependentWork();
int nextPhase = phaser.awaitAdvance(arrivalPhase);
```

This snippet is inside a method with `Phaser phaser`, where `doOtherIndependentWork()` is an illustrative business method. You must ensure the party **arrives only once in that phase**. When a thread wants to split "arrive" and "wait", `awaitAdvance(arrivalPhase)` is the standard approach: **`awaitAdvance` does not arrive on its own**.

### 6.2. Arrive and wait in one call

```java
int nextPhase = phaser.arriveAndAwaitAdvance();
if (nextPhase < 0) {
    // Phaser has terminated; handle shutdown/failure.
}
```

This snippet is inside a method. The method waits until all registered parties arrive (or the phaser terminates), so it **can block the thread**. On normal phase advance, it returns the new phase number. If terminated, it returns a negative value.

### 6.3. Leave the group at the arrival point

```java
int phaseOfDeparture = phaser.arriveAndDeregister();
```

It decrements **registered** and **unarrived** for the current phase and does not wait. Suitable inside a worker's `finally` only when the worker is guaranteed to still own an underegistered registration.

**Important:** never call `arriveAndDeregister()` **again** on behalf of the same party if it has already deregistered earlier. Phaser does not verify identity, so doing so can silently skew counters or throw `IllegalStateException` on a later operation.

### 6.4. awaitAdvance does not require the caller to be registered

A thread can simply **observe the phase** without being a registered party and call `awaitAdvance(phase)`. It waits for the phase to change, while **not decrementing unarrived**. So do not write main as an observer yet include it in the worker party count, or conversely forget that the controller was registered.

### 6.5. Interruptible and timeout waits do not remove registration

`awaitAdvanceInterruptibly(...)` can throw `InterruptedException` or `TimeoutException`. **Phaser does not automatically alter arrival/registration state** just because a waiting thread gave up. If the party already called `arrive()`, do not arrive a second time. If a worker has not arrived upon timeout, you must handle that obligation explicitly (arrive/deregister once if valid, or `forceTermination()` to release the entire system). Never swallow a timeout and abandon a registered party.

## 7. Complete Java 17+ program: register, bulkRegister, and counters

**File: `RegistrationStateDemo.java`**

This is a **single-threaded** demo simulating four **logical parties** (controller, A, B, C). The goal is to see the counts change across each API without scheduler nondeterminism. Having one thread call `arrive` for logical parties in the demo clearly illustrates that Phaser **does not store thread identity per party**; in real applications each task/owner must fulfill its own obligation.

```java
import java.util.concurrent.Phaser;

public class RegistrationStateDemo {
    private static void state(String label, Phaser p) {
        System.out.println(label + ": phase=" + p.getPhase()
                + ", parties=" + p.getRegisteredParties()
                + ", unarrived=" + p.getUnarrivedParties());
    }

    public static void main(String[] args) {
        Phaser p = new Phaser(1); // Controller is one logical party.
        state("initial", p);
        System.out.println("bulkRegister(0) = " + p.bulkRegister(0));
        System.out.println("register phase = " + p.register());
        System.out.println("bulkRegister(2) phase = " + p.bulkRegister(2));
        state("after registering", p);

        p.arrive(); // Logical party A arrives but stays registered.
        state("A arrived", p);
        p.arriveAndDeregister(); // Logical party B leaves.
        state("B left", p);
        p.arriveAndDeregister(); // Logical party C leaves.
        state("C left", p);

        int advanced = p.arriveAndAwaitAdvance(); // Controller completes phase 0.
        System.out.println("controller advanced to = " + advanced);
        state("after barrier", p);

        p.arriveAndDeregister(); // A leaves phase 1.
        p.arriveAndDeregister(); // Controller leaves phase 1.
        System.out.println("terminated = " + p.isTerminated());
        System.out.println("remaining parties = " + p.getRegisteredParties());
        System.out.println("register after termination negative = " + (p.register() < 0));
        System.out.println("bulk after termination negative = " + (p.bulkRegister(2) < 0));
    }
}
```

Compile and run:

```bash
javac --release 17 RegistrationStateDemo.java
java RegistrationStateDemo
```

**Verified stdout on Windows/JDK 24, Java 17+ compatible:**

```text
initial: phase=0, parties=1, unarrived=1
bulkRegister(0) = 0
register phase = 0
bulkRegister(2) phase = 0
after registering: phase=0, parties=4, unarrived=4
A arrived: phase=0, parties=4, unarrived=3
B left: phase=0, parties=3, unarrived=2
C left: phase=0, parties=2, unarrived=1
controller advanced to = 1
after barrier: phase=1, parties=2, unarrived=2
terminated = true
remaining parties = 0
register after termination negative = true
bulk after termination negative = true
```

### 7.1. Counter analysis

| Operation | Phase | Registered | Unarrived |
| --- | ---: | ---: | ---: |
| `new Phaser(1)` | 0 | 1 | 1 |
| `bulkRegister(0)` | 0 | 1 | 1 |
| `register()` | 0 | 2 | 2 |
| `bulkRegister(2)` | 0 | 4 | 4 |
| A `arrive()` | 0 | 4 | 3 |
| B `arriveAndDeregister()` | 0 | 3 | 2 |
| C `arriveAndDeregister()` | 0 | 2 | 1 |
| Controller `arriveAndAwaitAdvance()` | 1 | 2 | 2 |
| A and controller deregister sequentially | Terminated | 0 | Not used for synchronization |

Key point: **register increments two counters** (registered and unarrived), while **deregister on arrival decrements two counters**. `arrive()` only decrements unarrived without reducing registered, since that party still participates in the next phase.

### 7.2. Why did the phaser terminate after everyone left?

In the default `Phaser`, `onAdvance(phase,registeredParties)` returns true when a deregistration brings registered parties to 0. At that moment the phaser terminates. After termination, `register()`/`bulkRegister(2)` return a **negative phase**, without reviving the barrier.

### 7.3. Why are the phase numbers in output 0 then 1?

The phaser starts at phase 0. A, B, and C completed their phase 0 obligations; the controller was the final party to arrive, advancing the phase to 1. Because A stayed registered after `arrive()`, phase 1 has two parties (A and controller). Only when both call `arriveAndDeregister()` does the total drop to 0 and terminate by default.

## 8. Complete Java 17+ program: late registration mid-phase

**File: `LateRegistrationDemo.java`**

This demo still uses a single thread to drive **three logical parties** so the exact timing of late registration is deterministic. After A arrives in phase 0 while the controller has not arrived yet, newcomer C calls `register()`. The phaser increases **unarrived from 1 to 2**, showing that a late-registering party **can alter the current barrier**.

```java
import java.util.concurrent.Phaser;

public class LateRegistrationDemo {
    public static void main(String[] args) {
        Phaser phaser = new Phaser(2); // Two logical parties: controller and A.
        phaser.arrive(); // A arrives at phase 0; controller has not arrived.
        System.out.println("unarrived before late registration = " +
                phaser.getUnarrivedParties());

        int joinedAt = phaser.register(); // C joins the current phase.
        System.out.println("late registration phase = " + joinedAt);
        System.out.println("unarrived after late registration = " +
                phaser.getUnarrivedParties());

        phaser.arriveAndDeregister(); // C arrives and leaves.
        System.out.println("phase before controller arrival = " + phaser.getPhase());

        int next = phaser.arriveAndAwaitAdvance(); // Controller advances the phase.
        System.out.println("phase after controller arrival = " + next);

        phaser.arriveAndDeregister(); // A leaves phase 1.
        phaser.arriveAndDeregister(); // Controller leaves; zero parties.
        System.out.println("terminated = " + phaser.isTerminated());
    }
}
```

Commands:

```bash
javac --release 17 LateRegistrationDemo.java
java LateRegistrationDemo
```

**Verified stdout on Windows/JDK 24:**

```text
unarrived before late registration = 1
late registration phase = 0
unarrived after late registration = 2
phase before controller arrival = 0
phase after controller arrival = 1
terminated = true
```

### 8.1. Lessons from late registration

In a real system, thread A, controller, and C may run concurrently. A `register` call can race with the final arrival. **Do not infer which phase a registration applied to from a task name or a previously read phase number.** Use **the return value of `register()`** along with an appropriate admission/ownership rule if business logic needs to know exactly which task belongs to which batch.

If you do not want C to join phase 0, the application must **close registration for phase 0 before the final arrival** and register C for the next phase under a synchronized protocol. `Phaser` itself **provides no API to "register directly for future phase N"**.

## 9. Complete Java 17+ program: bulkRegister before running multiple workers

**File: `BatchWorkersDemo.java`**

This is a **genuinely multi-threaded** example, not just incrementing counters on one thread. A controller pre-registers **3 worker parties via `bulkRegister(3)`**, submits three workers to an `ExecutorService` with three threads, and coordinates with them across **2 stages**.

The workers:

1. Increment the counter for the stage they just processed.
2. Call `arriveAndAwaitAdvance()` to wait for all three workers **and the controller** to reach the barrier.
3. Perform the next stage.
4. Finally call `arriveAndDeregister()` exactly once.

The controller also arrives at each stage's barrier and checks how many workers completed the stage after the advance. All output is printed from main after synchronization, so it **does not depend on individual worker execution order**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public class BatchWorkersDemo {
    private static final int WORKERS = 3;
    private static final int STAGES = 2;

    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(1); // Controller is registered.
        int phaseAtRegistration = p.bulkRegister(WORKERS);
        System.out.println("registration phase = " + phaseAtRegistration);
        System.out.println("registered parties = " + p.getRegisteredParties());

        AtomicIntegerArray completed = new AtomicIntegerArray(STAGES);
        ExecutorService workers = Executors.newFixedThreadPool(WORKERS);
        List<Future<?>> jobs = new ArrayList<>();
        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                jobs.add(workers.submit(() -> {
                    try {
                        for (int stage = 0; stage < STAGES; stage++) {
                            completed.incrementAndGet(stage);
                            int phase = p.arriveAndAwaitAdvance();
                            if (phase < 0) {
                                throw new IllegalStateException("Phaser terminated");
                            }
                        }
                    } catch (RuntimeException | Error failure) {
                        p.forceTermination();
                        throw failure;
                    } finally {
                        p.arriveAndDeregister();
                    }
                }));
            }

            for (int stage = 0; stage < STAGES; stage++) {
                int nextPhase = p.arriveAndAwaitAdvance();
                if (nextPhase < 0) {
                    throw new IllegalStateException("Phaser terminated");
                }
                System.out.println("completed stage " + stage + " = " +
                        completed.get(stage));
                System.out.println("advanced to phase = " + nextPhase);
            }
            for (Future<?> job : jobs) {
                job.get(5, TimeUnit.SECONDS);
            }
        } catch (Exception error) {
            p.forceTermination();
            throw error;
        } finally {
            p.arriveAndDeregister(); // Controller leaves.
            workers.shutdownNow();
            workers.awaitTermination(5, TimeUnit.SECONDS);
        }

        System.out.println("all workers finished = " +
                jobs.stream().allMatch(Future::isDone));
        System.out.println("registered after exit = " + p.getRegisteredParties());
        System.out.println("terminated = " + p.isTerminated());
    }
}
```

Compile and run:

```bash
javac --release 17 BatchWorkersDemo.java
java BatchWorkersDemo
```

**Verified stdout on Windows/JDK 24; Java 17 compatible code:**

```text
registration phase = 0
registered parties = 4
completed stage 0 = 3
advanced to phase = 1
completed stage 1 = 3
advanced to phase = 2
all workers finished = true
registered after exit = 0
terminated = true
```

### 9.1. Why register all parties before submitting?

If you submit workers first and call `register()` one by one afterward, a fast worker could call `arriveAndAwaitAdvance()` before the remaining workers finish registering. The barrier could advance prematurely, while a slow worker ends up in a later phase. Calling `bulkRegister(WORKERS)` **before submitting** immediately establishes the entire group's obligation for the first phase.

### 9.2. Why is registered parties equal to 4?

The controller is counted from `new Phaser(1)`; three workers are added via `bulkRegister(3)`. Total is 4. Each phase advances only when all three workers **and the controller** arrive.

### 9.3. Why use AtomicIntegerArray for the counter?

Three threads update the stage counter concurrently. Using `AtomicIntegerArray` prevents data races. After the controller's `arriveAndAwaitAdvance()` returns, all parties have arrived in that stage. The counter increments happen **before arrive**, so reading the result after the advance is safe under Phaser's memory consistency effects.

### 9.4. Why does each worker deregister in finally?

Workers participate in both stages and then leave. The controller also deregisters in finally. Once everyone has left, the registered count becomes 0 and the phaser terminates by default.

Remember: `finally` is only correct here if each worker was bulk-registered for **exactly one slot**, and the worker has not deregistered elsewhere. For complex workflows, maintain a lifecycle flag/owner so you never double-deregister.

### 9.5. Why call forceTermination on failure?

If one worker throws a `RuntimeException` while other workers are waiting at the barrier, they could wait forever. `p.forceTermination()` terminates the phaser and releases waits, allowing threads to observe a negative result, fail the request, and clean up.

The example avoids demonstrating random failures so stdout stays deterministic. In production, pair `forceTermination` with logging, error-cause propagation, timeouts, and a cancellation policy; do not treat `forceTermination` as a rollback of completed work.

### 9.6. Why do we need a worker pool with enough threads?

If three workers are registered, yet the executor has only one thread and the first worker calls `arriveAndAwaitAdvance()` immediately, the other two workers remain sitting in the queue and never run to reach the barrier. **Thread starvation/deadlock** is an obvious risk. The example uses three worker threads so every worker can reach the barrier.

In production you might choose another design such as `ForkJoinPool` or virtual threads (Java 21+) where appropriate, but you must analyze **the total number of blocking participants** and capacity. Never assume a small pool can execute every task sequentially if each task waits for tasks still queued.

## 10. Distinguishing register from arriveAndDeregister in real workflows

### 10.1. Register before submitting work

A batch management pattern:

```text
Controller
    |
    +-- register controller: new Phaser(1)
    |
    +-- bulkRegister(N) --------------> N unarrived obligations
    |
    +-- submit N jobs
    |          |
    |          +-- job 1 stage 0 --> arriveAndAwaitAdvance()
    |          +-- job 2 stage 0 --> arriveAndAwaitAdvance()
    |          +-- ...
    |
    +-- controller stage 0 ----------> arriveAndAwaitAdvance()
                                       |
                                       v
                                    phase 1
                                       |
                                 next stage
                                       |
                                    cleanup
                                       |
                               arriveAndDeregister()
```

Point to manage carefully: if only **K fewer than N** jobs are submitted successfully, then `N-K` slots will never have a worker to report arrival. This must be handled with a clear policy: **deregister the slots never assigned to real tasks**, or force-terminate the entire batch. Never abandon the barrier.

### 10.2. Worker self-registration

A worker can call `register()` itself, but if the controller is already at the barrier, there is a race between the late worker's registration and the phase advance. Coordinating via a launch gate/admission lock or having the controller bulk-register beforehand is usually easier to prove correct.

### 10.3. Dynamic addition between stages

A service may decide to add a new worker to join **subsequent phases**. For correctness, define when newcomers are admitted: e.g., the controller stops accepting registrations, waits for the old wave to finish, opens the new wave, and registers before allowing new-wave parties to start.

Calling `register()` mid-phase **does not mean** "this worker joins the next phase"; it applies to whichever phase the method returns.

### 10.4. Dynamic removal

A worker can drop out using `arriveAndDeregister()` upon completing a phase or when no longer needed in later phases. If a worker is canceled before reaching the phase, its owner must ensure an appropriate arrival/deregistration or force termination. There is no API to "decrement registered count via `setCount()`".

## 11. What happens when a phaser has no parties left?

### 11.1. Default termination when parties reach 0

`Phaser` invokes `onAdvance(int phase, int registeredParties)` when a phase is about to advance. By default it returns `true` if the registration count becomes **0 due to deregistration**. Thus a phaser whose workers all leave usually transitions to **terminated**.

Once terminated:

- `isTerminated() == true`.
- `getPhase()` returns a **negative** value.
- `register()` and `bulkRegister(n)` add no parties and return a negative value.
- Wait methods return immediately per termination semantics.
- You cannot use `register()` to "revive" a terminated phaser; for a new independent batch of work, usually create a new `Phaser`.

### 11.2. Initial zero parties is not terminated

`new Phaser()` initially has 0 parties **yet is active**. The first worker can register later. This differs from **dropping to 0 parties via deregistration** in the default implementation, which triggers termination.

### 11.3. forceTermination()

`phaser.forceTermination()` forces the phaser into the terminated state so waiting threads do not stay stuck. It is suited for aborting an entire batch due to error, deadline, or shutdown. It **does not** automatically interrupt/cancel all workers, roll back database/file writes, or cancel Futures submitted by the application.

After force termination, the party owner still must clean up resources, report errors, stop workers, and control new submissions. Never treat a negative phase as "batch completed successfully".

### 11.4. Overriding onAdvance for a custom lifecycle policy

Illustrative example (not a standalone program):

```java
Phaser reusable = new Phaser() {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return false; // Do not terminate merely because parties == 0.
    }
};
```

When you want a phaser to remain active even with 0 parties, you can override as above. However, if the registered count drops to 0, you still need a protocol to register new parties; it does not mean the phaser spawns new work or guarantees timing.

Another policy:

```java
Phaser limited = new Phaser(3) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return phase >= 1 || registeredParties == 0;
    }
};
```

This snippet is inside a method. It terminates after the intended stage (when advancing from phase 1), or when no parties remain. **Do not** call `register()`/`arrive()`/`awaitAdvance()` on the phaser itself from inside `onAdvance`: the Javadoc warns the effects are unspecified.

### 11.5. Phase limits and wraparound

Phases start at 0 and increment on each advance; the Javadoc states that after `Integer.MAX_VALUE` it wraps back to 0. Do not use phase as a permanently unique global batch ID, or compute `newPhase - oldPhase` as an absolute duration across a very long lifetime without accounting for wraparound/termination.

## 12. Mistakes that hang the barrier

### 12.1. Registering more slots than actual workers

```java
Phaser p = new Phaser(1);
p.bulkRegister(5);
// Only 4 workers submitted; controller waits on stage 0.
p.arriveAndAwaitAdvance(); // Can wait forever because the 5th slot never arrives.
```

This is an **anti-pattern**; do not run it as a test. If a submission is rejected, clean up the unlaunched task's obligation or force-terminate the batch.

### 12.2. Forgetting the controller is a party

```java
Phaser p = new Phaser(1);
p.bulkRegister(3); // Total 4, not 3.
```

If only three workers arrive and the controller does not arrive, one unarrived party remains. When the controller only wants to **observe the phase** without participating, you can use `new Phaser(0)` + `bulkRegister(workers)`, then `awaitAdvance(currentPhase)` from an **unregistered** observer.

### 12.3. Calling arrive() twice for one party in the same phase

Phaser stores no thread identity, so multiple `arrive()` calls have no "auth token". If code calls arrive twice for the same logical party, counts decrement incorrectly or may throw `IllegalStateException` when unarrived goes negative. Especially dangerous: the bug may surface only in a later operation.

**Maintain logical state so each worker arrives exactly once per phase.**

### 12.4. Registering when the task never runs

`ExecutorService` can throw `RejectedExecutionException` if the pool is shut down or the queue is full. Therefore registration before submission must be paired with submission-failure management; do not just log the error and abandon the registered slot.

### 12.5. Waiting in a pool smaller than the blocking tasks

For example, three tasks must reach the barrier together, yet the pool has only one worker thread; the first task runs and blocks at the barrier while the other tasks sit queued. That is pool-design starvation, not a Phaser bug.

### 12.6. Waiting on the wrong phase

`awaitAdvance(phase)` returns immediately if the current phase differs from the passed phase. If you read `getPhase()` too late or pass a stale phase, it may not wait as expected. Use the **return value of `arrive()`/`arriveAndDeregister()`** when waiting for the corresponding phase.

### 12.7. Registering on a terminated phaser

A negative return means registration **had no effect**. If you still submit the worker thinking it is registered, the worker may skip the barrier, fail synchronization, or report wrong completion counts. Always check the return value.

### 12.8. Swallowing worker exceptions

If a worker throws an exception before arriving, other parties may wait forever. You need `forceTermination` or a state-aware `arriveAndDeregister` policy, while propagating errors via `Future`/`CompletionStage`/callbacks. Never treat "worker exited with an error" as "worker arrived at the barrier".

## 13. Timeouts, interruption, and party cleanup on error

### 13.1. arriveAndAwaitAdvance() is not a timed wait

`arriveAndAwaitAdvance()` is simple, but it **has no timeout overload**. When a timeout is needed:

```java
int current = phaser.arrive();
try {
    int next = phaser.awaitAdvanceInterruptibly(
            current, 5, TimeUnit.SECONDS);
    if (next < 0) {
        // Phaser terminated; handle failure/shutdown.
    }
} catch (TimeoutException timeout) {
    phaser.forceTermination();
    // Report deadline failure to owner.
} catch (InterruptedException interrupted) {
    phaser.forceTermination();
    Thread.currentThread().interrupt();
}
```

This is a **snippet inside a method**. The caller must be a registered party when calling `arrive()`; imports for `Phaser`, `TimeUnit`, and `TimeoutException` are required. `arrive()` occurs **once before waiting**, so after a timeout **do not call arrive again**. `forceTermination` releases other waiters, without rolling back business work.

### 13.2. awaitAdvance is not interruptible in the sense of exiting on interrupt

The Javadoc states `awaitAdvance(int)` keeps waiting even if the waiter is interrupted. When prompt error reporting per an interrupt policy is required, use `awaitAdvanceInterruptibly(...)` and handle the checked exception. Do not assume an interrupt will release another party from the barrier.

### 13.3. Timeout does not auto-deregister

If a thread times out while waiting, the phaser **retains the registered party** unless you actively coordinate its lifecycle. If cancellation applies to the entire batch, `forceTermination()` is usually simpler and safer than each worker guessing how many times it needs to arrive/deregister.

### 13.4. Do not double-arrive in finally

Wrong:

```java
phaser.arrive(); 
try {
    phaser.awaitAdvanceInterruptibly(phase);
} finally {
    phaser.arriveAndDeregister(); // Wrong if still in the phase already arrived in.
}
```

This is an **anti-pattern**: `arriveAndDeregister()` performs **another arrival** even though the party already arrived. If you need to end participation after an arrival before the next phase, design an appropriate registration/termination protocol; never make two arrivals in the same phase.

For simple workflows, you can have a worker **only call `arriveAndDeregister()` in the final phase**, without a separate `arrive()` in that final phase. In earlier phases, call `arriveAndAwaitAdvance()` once per phase.

## 14. Register has no per-party bookkeeping: design consequences

This is a core detail emphasized by the Javadoc:

> Registration/deregistration only updates counters; individual party identities are not recorded.

Consequently, `Phaser` has no:

- `isRegistered(Thread)`.
- `removeParty(partyId)`.
- Public list of registered Threads.
- Registration handle for automatic cancellation.
- Enforcement that "party 123 can only arrive once".
- Mapping from a `bulkRegister(n)` batch to `n` Future objects.

If business logic needs strict tracking:

```text
Application PartyLease
    ├── batchId
    ├── taskId
    ├── registeredAtPhase
    ├── hasArrivedForCurrentPhase
    ├── deregistered
    └── owner: task/session
             |
             v
           Phaser counters
```

This is an **application-layer architecture pattern**, not a standard Java class. Each lease needs an owner and thread-safe transitions to prevent duplicate arrivals, forgotten slots, and wrong cleanup.

### 14.1. Who calls register matters less than who handles arrival

A controller thread can call `bulkRegister(10)` on behalf of 10 tasks. Each task then performs one arrival per phase. This is valid usage; Phaser does not require the same thread to call register and arrive.

### 14.2. bulkRegister does not generate party IDs

`bulkRegister(10)` returns **one** phase number, not a collection of 10 tokens. If task A or B is canceled, the application layer must know which slot still holds an obligation; Phaser does not identify it automatically.

### 14.3. Monitoring cannot replace protocol

`getRegisteredParties()` is only a count; it does not say who hasn't arrived. `getUnarrivedParties() == 0` can appear very briefly right before a phase advance. Do not poll getters to decide "cancel worker X"; use futures, task registries, and application-level success/failure messages.

## 15. Parent-child Phaser and bulkRegister

To reduce contention when **very many parties** are active, Phasers can be organized into a tree structure:

```java
Phaser root = new Phaser();
Phaser childA = new Phaser(root);
Phaser childB = new Phaser(root);
childA.bulkRegister(10);
childB.bulkRegister(10);
```

This snippet sits inside a method. When a child increases from 0 parties to a positive count, **the child automatically registers itself with the parent** as one party on the parent. When the child drops back to 0 via `arriveAndDeregister()`, it automatically deregisters from the parent.

Diagram:

```text
Root Phaser
   |
   +-- Child A (10 local parties)
   |        10 local arrivals -> Child A reports one arrival upward
   |
   +-- Child B (10 local parties)
            10 local arrivals -> Child B reports one arrival upward

Root advances when its registered children/parties have arrived
```

Do not assume root has 20 parties: root typically manages **each active child as one party**, not each subtask directly as a party. Building a tree adds overhead and lifecycle complexity; use it only when measured contention needs improvement.

### 15.1. Do not manually call parent.register for a child that already has a parent

Child constructors and registration/deregistration APIs already manage the parent relationship automatically. If the application also manually adds a parent party for the same child and forgets to arrive, root can hang.

### 15.2. bulkRegister(0) on a child does not register the child with the parent

If a child currently has 0 parties, `bulkRegister(0)` is a no-op: the child does not transition from empty to active and creates no parent registration. Calling `bulkRegister(n)` with positive `n` transitions the child from 0 to >0 and automatically registers it with the parent.

### 15.3. Tiering performance

Most small or low-party problems do not need tiering. With large participant counts and heavy contention, a Phaser tree can boost throughput; however, propagating phases across levels also adds cost. Benchmark rather than treating tiering as the default.

## 16. Comparing Phaser with CountDownLatch and CyclicBarrier

| Criterion | `CountDownLatch` | `CyclicBarrier` | `Phaser` |
| --- | --- | --- | --- |
| Reusable across phases | **No** (one-shot latch) | Yes | Yes |
| Dynamic participant additions/removals | No | No, fixed party count | **Yes: register/bulkRegister/deregister** |
| How participant signals arrival | `countDown()` | `await()` | `arrive/arriveAndAwaitAdvance/arriveAndDeregister` |
| Arrive without waiting | Yes via `countDown` | No via `await` | Yes via `arrive` |
| Has phase number | No | Internal generation, not the same public API | Yes, `getPhase()`/return values |
| Error and termination state | Waits until latch count hits zero | Barrier can be broken/reset | Termination via `onAdvance`/`forceTermination` |
| Registering a batch of participants at once | Fixed count at creation | Fixed count at creation | `bulkRegister(n)` |

Use Phaser when **party count changes over time** or you need multiple phases and the ability to separate arrival from waiting. If you only wait once for a group of tasks to finish, `CountDownLatch` or `CompletableFuture.allOf` can be simpler. If participants are fixed and there is a single barrier pattern, `CyclicBarrier` can be easier to read. Do not pick Phaser just because it is a "newer API" — all of these APIs remain useful depending on the situation.

## 17. Memory visibility and shared data

Phaser does more than count: the Java SE 17 Javadoc describes **memory consistency effects**. Actions prior to an arrival **happen-before** the phase advance and `onAdvance` (if any), and the phase advance happens-before actions after the phase has advanced.

This lets a worker:

1. Write results into memory owned by it.
2. Call `arriveAndAwaitAdvance()`.
3. After the barrier advances, let other parties read the results published prior to arrival.

However, distinguish carefully:

- Phaser **does not resolve data races** if two workers concurrently write to the same unsynchronized variable **before the barrier**.
- The barrier only orders data across stages; use disjoint partitioning, immutable objects, atomics, or locks for concurrent writes.
- In `BatchWorkersDemo`, `AtomicIntegerArray` is used for counters; the barrier ensures every stage update has occurred before the controller reads after the advance.
- Do not read/write data of the next stage while any worker has not completed the previous stage's barrier, unless explicitly allowed by design.

### 17.1. What if the controller is not registered?

An observer calling only `awaitAdvance(phase)` can still wait for the phase to advance, without **changing the party count**. If business rules require the controller to decide when a stage finishes, the controller should be a registered party and arrive; if it only monitors passively, observer mode can suffice. Pick a consistent model.

## 18. Capacity limits and registration performance

Phaser has a **maximum number of registered parties** supported by the implementation. Attempting to exceed the limit can cause `register()`/`bulkRegister(n)` to throw `IllegalStateException`. Do not force a single Phaser to handle unbounded counts; consider tiering or multiple task groups at large scale.

### 18.1. Is bulkRegister always faster than n calls to register?

A bulk call can reduce the number of updates/method calls compared to looping `register()` `n` times, especially when registering batches. However, measurable gains depend on contention, platform, and how you submit/organize tasks. Do not use `bulkRegister(1000000)` just to test speed when party limits apply.

### 18.2. Register is not "reserving CPU capacity"

Registering 100 parties does not increase threads in an executor or CPU cores. If every worker reaches the barrier and blocks while the pool lacks worker capacity for the remaining tasks, deadlock/starvation can occur. Phaser only controls **phase advance conditions**, not CPU scheduling.

### 18.3. Do not poll counters in a tight loop

`getRegisteredParties()` and `getUnarrivedParties()` are monitoring snapshots, not waiting primitives. Tight busy-spinning wastes CPU and can observe rapidly changing state. Use `arriveAndAwaitAdvance`/`awaitAdvance`/timeout APIs to wait properly.

## 19. Important exceptions

| Situation | Behavior/exception | Handling |
| --- | --- | --- |
| `bulkRegister(-1)` | `IllegalArgumentException` | Validate non-negative `n` |
| `register` exceeding max parties | `IllegalStateException` | Split groups/tier if appropriate |
| `bulkRegister(n)` exceeding capacity | `IllegalStateException` | Reduce batch size; do not over-register |
| `register/bulkRegister` on terminated phaser | Returns **negative phase**, adds no party | Do not submit task whose registration failed |
| Extra `arrive()` by a party in one phase | Usage error, may throw `IllegalStateException` | Track each party arriving exactly once |
| `arriveAndDeregister()` when no longer registered | Usage error | Manage ownership/avoid double cleanup |
| `awaitAdvanceInterruptibly` interrupted | `InterruptedException` | Do not auto-deregister; handle interrupt policy |
| Timed await exceeds deadline | `TimeoutException` | Handle failure/cancellation and phase lifecycle |
| `arriveAndAwaitAdvance` sees terminated phaser | Negative return | Abandon success flow, clean up |
| Worker throws before barrier | May leave other parties waiting | Force terminate or coordinate properly |
| Task submission rejected after `bulkRegister` | `RejectedExecutionException` | Reconcile slots/terminate batch |
| `onAdvance` throws unchecked exception | Propagates to advancing party; no advance | Avoid heavy/error-prone handlers |
| `forceTermination()` | Transitions to terminated state | Clean up workers/tasks; not a rollback |

One detail to remember: an **invalid arrival** might not be detected right away because Phaser does not track party identity. Do not write logic that assumes an exception will always be thrown immediately on double-arrival.

## 20. Common mistakes

**1. "`register()` creates a new thread."** False; it only adds an unarrived obligation in the phaser.

**2. "`register()` returns the party's ID."** False; it returns the phase to which registration applied.

**3. "`bulkRegister(3)` sets total parties to 3."** False; it adds **3 parties** to the current count.

**4. "`bulkRegister(0)` releases waiters."** False; it adds nothing, does not arrive, and does not deregister.

**5. "If `register` returns -1, you can still treat the party as added."** False; a negative value means registration had no effect due to termination.

**6. "Phaser knows whether Thread A has registered."** False; there is no per-thread bookkeeping.

**7. "The same thread that called register must call arrive."** No; registration tracks logical parties, not thread identity.

**8. "A self-registering worker always belongs to the next phase."** False; the returned phase indicates where it applied, which may be the current phase.

**9. "Reading `getPhase()` and then registering is atomic."** False; the phase can advance between the two calls.

**10. "A Phaser with 0 parties is always terminated."** False when newly created via `new Phaser()`; it is active at phase 0.

**11. "The last deregister only drops the count; the phaser stays reusable by default."** False; default `onAdvance` can terminate when registered hits 0.

**12. "A terminated Phaser can be revived by registering again."** False; `register` returns a negative phase and adds nothing.

**13. "`arrive()` removes the party from all future phases."** False; it only marks arrival for the current phase.

**14. "`arriveAndDeregister()` only removes registration, without marking arrival."** False; it does both.

**15. "`awaitAdvance()` automatically marks arrival."** False; it only waits for the phase to change.

**16. "`arriveAndAwaitAdvance()` does not block."** False; it can wait for the other parties.

**17. "`arriveAndAwaitAdvance()` has a built-in timeout parameter."** No; use `arrive()` and `awaitAdvanceInterruptibly(...timeout...)`.

**18. "A timed await automatically removes the party from the phaser."** False; timeout/interrupt does not alter registration/arrival.

**19. "After an await timeout, just call `arriveAndDeregister` in finally."** Unsafe if the party already arrived; it can double-arrive.

**20. "If a worker fails, the barrier automatically knows a party is missing."** False; the app must reconcile or `forceTermination`.

**21. "`bulkRegister` N and submitting only N-1 jobs is fine."** False; one arrival is missing, which can hang.

**22. "A 1-thread pool can run 10 worker tasks that all wait at a barrier because the scheduler runs them one by one."** Not if the first worker blocks while remaining tasks haven't run yet; risk of starvation.

**23. "`getUnarrivedParties()` is a sufficient lock-free signal to conclude all workers finished."** False; monitoring snapshot only.

**24. "A parent phaser always counts every child worker directly."** False; a hierarchical phaser typically registers each active child as one party with the parent.

**25. "`bulkRegister(0)` on a child registers the child with its parent."** False; it creates no parties.

**26. "`forceTermination` rolls back all business writes."** False; it only releases synchronization waiters.

**27. "Phaser solves every data race in a stage."** False; the barrier only establishes ordering at phase boundaries.

**28. "You can safely call `register`/`arrive` inside `onAdvance`."** The Javadoc leaves effects unspecified; avoid it.

**29. "`register`/`bulkRegister` never wait."** False; they may wait for an in-progress `onAdvance`.

**30. "No need to bound party counts."** False; there is a supported maximum plus resource risks.

## 21. Review checklist

- [ ] Clearly identified who owns each **logical party**, without relying on thread identity?
- [ ] Clear whether controller/main is counted in registered parties or only observes?
- [ ] If the controller uses `new Phaser(1)`, does it arrive/deregister properly each phase?
- [ ] When creating a batch of workers, is `bulkRegister(n)` called **before** submitting if needed to prevent early advance?
- [ ] Is `n` the number of additional parties, not the total party count?
- [ ] Checked for negative phase return values from `register`/`bulkRegister`?
- [ ] Validated `n >= 0` and capacity when bulk-registering?
- [ ] Handled `bulkRegister(0)` as a no-op?
- [ ] Do late registrations have an explicit admission/gating protocol?
- [ ] Avoided assuming `getPhase()` read before `register` is the phase where registration applies?
- [ ] Defined which phases each worker is responsible for arriving in?
- [ ] Avoided double arrive/deregister for one party in the same phase?
- [ ] Do departing workers call `arriveAndDeregister()` at the right moment?
- [ ] If submission fails after registration, are missing slots reconciled?
- [ ] If a worker fails, is there a termination/recovery policy so waiters do not hang?
- [ ] Avoided swallowing `TimeoutException`/`InterruptedException` and abandoning the phaser?
- [ ] When timeout is needed, used `awaitAdvanceInterruptibly` properly without double arrival?
- [ ] Avoided turning `getUnarrivedParties()` into a busy-spin loop?
- [ ] Understood that `register` may wait for an executing `onAdvance`?
- [ ] Kept `onAdvance` short and free of calls back into `register`/`await` on the same phaser?
- [ ] Understood that the phaser terminates by default when the last deregister reaches 0?
- [ ] Checked `isTerminated()` before reusing the object?
- [ ] Switched a new batch to a new phaser if the previous batch terminated?
- [ ] If overriding `onAdvance`, tested the termination policy and edge cases?
- [ ] If using a Phaser tree, avoided manually registering the parent a second time?
- [ ] Does the worker pool have enough capacity for registered parties to reach the barrier?
- [ ] Is shared data before/across phases published and read with proper memory ordering?
- [ ] Do tests verify stage counts, phases, and cleanup without relying on thread scheduling?
- [ ] Benchmarked with large party counts to avoid unnecessary registration/unregistration overhead?
- [ ] Is the Java code compatible with Java 17+ without legacy APIs?

## 22. Self-assessment questions

**1.** How many parties does `register()` add? — One **unarrived party**.

**2.** How many does `bulkRegister(5)` add? — Five additional parties.

**3.** What does `bulkRegister(0)` do? — Changes no parties; returns the current phase.

**4.** What does `bulkRegister(-2)` cause? — `IllegalArgumentException`.

**5.** What value does `register()` return? — The phase number to which registration applied.

**6.** What does a negative return value mean? — The phaser has terminated; registration had no effect.

**7.** Does `register` create a Java Thread? — No.

**8.** Does Phaser store each party's identity? — No, it only counts.

**9.** How many parties does `new Phaser()` start with? — 0, initially unterminated.

**10.** Who can `new Phaser(1)` represent? — The controller/main, if the controller must also arrive.

**11.** What does `getRegisteredParties()` report? — Total registered parties at the time of observation.

**12.** What does `getUnarrivedParties()` report? — Number of parties not yet arrived in the current phase, as a snapshot.

**13.** Does `arrive()` deregister? — No.

**14.** How does `arriveAndDeregister()` differ from `arrive`? — It both arrives and removes registration.

**15.** Can `arriveAndAwaitAdvance()` block? — Yes.

**16.** Does `awaitAdvance(phase)` arrive on its own? — No.

**17.** Can an unregistered observer call `awaitAdvance`? — Yes, and it does not change counters.

**18.** Can a late registration increase the unarrived count of the current phase? — Yes.

**19.** How do you know which phase a registration applied to? — Use the return value of `register/bulkRegister`.

**20.** When might `register` have to wait? — When `onAdvance` is currently executing.

**21.** If all parties deregister, what happens to a default phaser? — It terminates.

**22.** Can a terminated phaser be registered again? — It has no effect; returns a negative phase.

**23.** Can you keep a phaser active when parties drop to 0? — Yes, by overriding `onAdvance` to return false with an appropriate protocol.

**24.** What does `forceTermination()` solve? — Forces phase synchronization to end and releases waiters.

**25.** Does a timed `awaitAdvanceInterruptibly` timeout auto-deregister? — No.

**26.** Why `bulkRegister` before submitting workers? — To prevent the phase from advancing before all obligations are registered.

**27.** If a worker fails before arriving, who handles it? — The owner/application, e.g., force-terminating or reconciling parties.

**28.** Why can a pool with too few worker threads deadlock? — The first worker blocks at the barrier, preventing remaining tasks from running.

**29.** Does Phaser replace locks for mutable shared state? — No; data races must still be prevented.

**30.** When should you use a hierarchical Phaser? — When contention is high and benchmarks prove a tree helps.

## 23. Official documentation — Java SE 17

- [Phaser — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): registration, `bulkRegister`, arrivals, dynamic parties, hierarchical phasers, termination, memory consistency effects.
- [CountDownLatch — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): one-shot barrier with a fixed count.
- [CyclicBarrier — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): cyclic barrier with fixed party count.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, `Future`, shutdown, and rejection handling.
- [AtomicIntegerArray — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html): thread-safe counters.
- [TimeoutException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeoutException.html): timeout when waiting on a time-bounded synchronization.

**Key takeaway:** `register()` adds **one** party, `bulkRegister(n)` adds **n** parties, and both return **the phase to which registration applied** rather than a party ID. New registrations increase remaining arrivals; if done mid-phase, they can extend the current barrier. `arrive()` only reports arrival, `arriveAndAwaitAdvance()` arrives and waits, and `arriveAndDeregister()` arrives while leaving the group. Registration/deregistration **does not store thread identity**, so applications must manage ownership, task failures, cleanup, and avoid double arrivals. When a default phaser reaches 0 parties due to deregistration, it terminates and cannot be registered again; create a new phaser or override `onAdvance` with a clear policy.
