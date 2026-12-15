# Choosing Phaser Based on the Problem's Coordination Structure

> **Lesson in the Phaser group — Java 7:** Choose `java.util.concurrent.Phaser` based on **the shape of work coordination**, rather than defaulting to Phaser for every multi-threaded problem. Determine whether tasks meet only once or repeatedly, whether participants are fixed or variable, whether waiting is needed or only reporting arrival, whether subgroups share a common beat, and how the system behaves when a worker fails. `Phaser` has existed since Java 7 and **remains a current API in Java 17+**. Eleven standalone Java 17 programs in this lesson were actually compiled and run with `javac --release 17`; concurrency examples are designed to avoid scheduler-order dependencies. Legacy APIs are excluded from implementation advice.

## 1. Main problem: Choose the synchronization structure before choosing the class

Not every multi-worker system needs a barrier. Examine **how work flows**:

- Two queries run concurrently and their results are combined **once**: a dependency graph / result combination, usually fitting `CompletableFuture` better than `Phaser`.
- Two workers and a coordinator must complete **one round**: `CountDownLatch` or `Future` can suffice.
- Three parties run **multiple rounds**, all must arrive before the next round, and the count is fixed: `CyclicBarrier` is very natural.
- Multiple rounds where workers are added/removed between rounds, or a coordinator may only observe: `Phaser` expresses the requirement cleanly.
- Hundreds or thousands of parties divided into **subgroups**, where each group must finish its round before the whole system advances: a `Phaser` tree can reduce contention, though it is more complex than a flat Phaser.
- Producers continuously push data to consumers at their own pace: `BlockingQueue`/flow control; do not force every message through a Phaser.
- Capping how many requests run concurrently: `Semaphore`, not Phaser.
- A divide-and-conquer problem with no fixed checkpoints across workers: `ForkJoinPool`/`RecursiveTask` usually fits better than manual barriers.

**The first question is not "how do I use `Phaser`?" but "do the parties actually need to wait at a shared phase boundary?"**

### 1.1. Tool selection decision table

| Coordination shape | Tool to consider | Why |
| --- | --- | --- |
| One-time wait for N completion signals | `CountDownLatch` | Simple; count hits zero and finishes, no reset |
| One-time wait for typed task results | `Future` or `CompletableFuture` | Naturally carries results/exceptions, no separate party counter |
| Fixed N parties repeating across rounds | `CyclicBarrier` | Repeatable barrier configured with fixed party count |
| Variable N parties across/within phases | **`Phaser`** | `register`, `bulkRegister`, `arriveAndDeregister` |
| One side only observes phases without blocking them | **`Phaser.awaitAdvance`** | Observer does not become a registered party |
| Multiple subgroups syncing at a shared checkpoint | **Tiered `Phaser`** | Child phasers and parent, auto-coordinating registration |
| Need to decide stopping after K phases | **`Phaser.onAdvance`** | Specifies termination at phase boundaries |
| DAG: A and B run, then C uses results | `CompletableFuture.thenCombine/allOf` | Tasks do not all need to meet at a shared barrier |
| Producer/consumer with backpressure | `BlockingQueue`, appropriate stream model | Does not lock progress to a global phase |
| Bounding concurrency level | `Semaphore` or executor limit | Not an arrival-counting problem |
| Split for parallel execution then merge results | `ForkJoinPool`, `RecursiveTask` | Recursive join instead of fixed repeated barriers |

Tools can work together: `ExecutorService` runs tasks; `Phaser` coordinates round boundaries; `Future` carries completion/errors for each task; `CountDownLatch` is used solely for test startup. However, adding synchronization without a real dependency makes systems harder to debug.

### 1.2. Quick decision diagram

```text
Do tasks need to meet at a shared boundary?
   |
   +-- NO --> Use Future/CompletableFuture, queue, semaphore...
   |
   +-- YES
       |
       +-- Just once, counting completions? --> CountDownLatch / Future
       |
       +-- Repeated multiple times?
           |
           +-- Fixed participants, flat structure --> CyclicBarrier
           |
           +-- Dynamic join/leave or observer? --> Flat Phaser
           |
           +-- Multiple groups with shared checkpoint, high contention?
                 |
                 +-- Yes and benefit measured --> Tiered Phaser
                 +-- No --> Flat Phaser
```

This is a **design heuristic**, not a proof that one class will be fastest. Error-handling complexity, cancellation, and ownership matter just as much as performance.

## 2. What does Phaser's "Phase" mean?

`Phaser` is a *reusable synchronization barrier*. It exposes:
- `getPhase()`: current phase number (starting at 0, negative if terminated).
- `getRegisteredParties()`: number of registered **logical parties**.
- `getUnarrivedParties()`: number of parties not yet arrived in the current phase.
- `getArrivedParties()`: number of parties arrived in the current phase.

When all parties still responsible in that phase arrive, Phaser performs a phase advance. A party is a **registration slot**, not a `Thread` identity. The API does not enforce one Thread per party or catch every "this thread deregistered twice" bug.

### 2.1. Exact terminology to remember

| API | Effect | Does it wait? | Does it leave the group? |
| --- | --- | --- | --- |
| `register()` | Adds one unarrived party | May wait on internal transition | No |
| `bulkRegister(n)` | Adds `n` parties | May wait on internal transition | No |
| `arrive()` | Records arrival in current phase | Does not wait for other parties | No |
| `arriveAndAwaitAdvance()` | Arrives and waits for phase advance | Yes | No |
| `arriveAndDeregister()` | Arrives and leaves for future phases | Does not wait for other parties | **Yes** |
| `awaitAdvance(phase)` | Only observes/waits for phase change | Yes, if phase hasn't changed | No |
| `awaitAdvanceInterruptibly(phase,timeout,unit)` | Waits with interrupt/timeout | Bounded | No |
| `forceTermination()` | Forces Phaser terminated, releases waiters | Does not wait for arrivals | **Does not decrement registered count** |

`arriveAndDeregister()` is the natural choice when a worker **no longer participates in the next round**. A worker that arrives yet stays for the next round should choose `arrive()` or `arriveAndAwaitAdvance()` depending on waiting needs.

### 2.2. Return values and termination

Arrival methods return the phase in which the arrival was recorded; `awaitAdvance(phase)` waits **until the current phase differs from the given phase**. `arriveAndAwaitAdvance()` can return a non-negative phase value on the exact call that transitioned the phase even if `onAdvance` just decided termination; therefore, to check for stopping, check `isTerminated()` or `getPhase()<0`.

Do not assume every negative value from a method is an exception: Phaser uses negative phases to represent the terminated state. Nor should you assume from every non-negative return that the next round is still active.

### 2.3. Snapshots are not synchronization controls

`getRegisteredParties/getUnarrivedParties/getArrivedParties` are useful for logging/diagnostics, yet under concurrent workloads they can reflect a moment mid-arrival. Never write busy-wait loops `while (phaser.getUnarrivedParties() != 0) {}` thinking it equals a valid barrier. Use arrival/await methods and a timeout/cancellation policy.

## 3. One-time completion wait: choose CountDownLatch first

When you only want to wait for two jobs to finish, with no second phase round and no adding/removing parties at runtime, `CountDownLatch(2)` is usually easier to understand than creating a Phaser. Each job calls `countDown()`; the coordinator calls `await()`. Once the latch hits zero it stays zero: **it does not reset** for a second round.

### 3.1. Program 1 — one-shot latch, no Phaser created

Save `OneShotLatchDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class OneShotLatchDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch done = new CountDownLatch(2);
        AtomicInteger processed = new AtomicInteger();
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<?> a = workers.submit(() -> {
                processed.incrementAndGet();
                done.countDown();
            });
            Future<?> b = workers.submit(() -> {
                processed.incrementAndGet();
                done.countDown();
            });
            if (!done.await(2, TimeUnit.SECONDS))
                throw new AssertionError("latch did not reach zero");
            a.get(2, TimeUnit.SECONDS);
            b.get(2, TimeUnit.SECONDS);
            System.out.println("processed=" + processed.get());
            System.out.println("countAfterCompletion=" + done.getCount());
            System.out.println("awaitAgainImmediately=" +
                    done.await(1, TimeUnit.MILLISECONDS));
        } finally {
            workers.shutdownNow();
            if (!workers.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 OneShotLatchDemo.java
java OneShotLatchDemo
```

Verified stdout:

```text
processed=2
countAfterCompletion=0
awaitAgainImmediately=true
```

**Why not Phaser?** The coordinator only needs two signals once. Seeing `awaitAgainImmediately=true` shows a latch at zero does not start a "new phase". In production code, if tasks can throw exceptions, place `countDown()` in `finally` if the contract is "finished whether succeeded or failed", while reading `Future` to distinguish failure from successful completion. Never treat a latch hitting zero as proof all results succeeded.

### 3.2. When a one-shot task might still need Phaser

If the job count is only known **during registration**, and the coordinator must hold the gate closed until enough jobs are created, you can use `Phaser(1)` for the coordinator, `register()` each job, and finally have the coordinator deregister to open the gate. However, if the job count is already known and you only count completions, a latch has fewer moving parts.

## 4. Repeated barrier with fixed participants: CyclicBarrier is simpler

When exactly three parties must meet at the end of every round, **nobody leaves or joins**, and you want to repeat multiple rounds, `CyclicBarrier(3)` expresses the fixed participant count cleanly. The barrier resets automatically after each generation once everyone awaits. If a participant is interrupted or times out, the barrier can enter a broken state and other parties receive `BrokenBarrierException`.

Phaser can model this too, yet requires understanding registered counts, phase state, and termination, which is not always necessary.

### 4.1. Program 2 — fixed-participant barrier

Save `FixedCyclicBarrierDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class FixedCyclicBarrierDemo {
    public static void main(String[] args) throws Exception {
        CyclicBarrier barrier = new CyclicBarrier(3);
        AtomicInteger workCount = new AtomicInteger();
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<?> a = workers.submit(() -> runTwoRounds(barrier, workCount));
            Future<?> b = workers.submit(() -> runTwoRounds(barrier, workCount));
            for (int round = 0; round < 2; round++) {
                barrier.await(3, TimeUnit.SECONDS);
            }
            a.get(3, TimeUnit.SECONDS);
            b.get(3, TimeUnit.SECONDS);
            System.out.println("barrierParties=" + barrier.getParties());
            System.out.println("workerOperations=" + workCount.get());
            System.out.println("barrierBroken=" + barrier.isBroken());
        } finally {
            barrier.reset();
            workers.shutdownNow();
            if (!workers.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
    static void runTwoRounds(CyclicBarrier barrier, AtomicInteger count) {
        try {
            for (int round = 0; round < 2; round++) {
                count.incrementAndGet();
                barrier.await(3, TimeUnit.SECONDS);
            }
        } catch (Exception ex) {
            throw new RuntimeException(ex);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FixedCyclicBarrierDemo.java
java FixedCyclicBarrierDemo
```

Verified stdout:

```text
barrierParties=3
workerOperations=4
barrierBroken=false
```

Two workers each execute two turns; main is the third participant and must call `await` twice. `barrierParties=3` stays unchanged because `CyclicBarrier` has no `arriveAndDeregister()`. If the worker count drops after round one, a `CyclicBarrier` configured for 3 waits for the departed party until timeout/broken. When dynamic withdrawal is needed, that is the signal to use Phaser.

### 4.2. Difference on errors

`CyclicBarrier` has a *broken barrier* mechanism when a wait is interrupted or times out per contract. `Phaser.awaitAdvanceInterruptibly` throws `InterruptedException`/`TimeoutException`, yet **does not automatically alter counts or force termination**. Choosing Phaser requires designing explicit rollback/abort handling rather than expecting it to auto-"break" like `CyclicBarrier`.

## 5. Flat Phaser: multiple rounds with coordinator as a party

If each round requires workers to produce partial state and the coordinator must allow the next round only once all workers arrive, a **flat Phaser** is easy to audit.

```text
              Phaser phase k
       /             |             \
 worker A        worker B       coordinator
    |                |               |
 arriveAndAwait  arriveAndAwait  arriveAndAwait
       \             |            /
        +-- all 3 arrive --> phase k+1
```

- The coordinator registers its own party; if it forgets to arrive, all workers wait.
- Each worker owns exactly one registration; after completing the final round and entering the new phase, it can deregister.
- Create an `ExecutorService` with enough resources for all parties to reach the barrier; if there is only 1 worker thread for 2 tasks that both wait, the unstarted task may never reach the barrier.
- Register enough parties **before** submitting tasks so the root phaser does not advance prematurely.
- When a worker fails and phase data becomes invalid, `forceTermination` is a fail-fast policy.

### 5.1. Program 3 — 2 workers + coordinator, 3 rounds

Save `FlatPhaserRoundsDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class FlatPhaserRoundsDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(1); // Coordinator
        phaser.bulkRegister(2);        // Two worker parties
        AtomicInteger completed = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> first = pool.submit(() -> runThreeRounds(phaser, completed));
            Future<?> second = pool.submit(() -> runThreeRounds(phaser, completed));
            for (int round = 0; round < 3; round++) {
                int next = phaser.arriveAndAwaitAdvance();
                if (next < 0) throw new AssertionError("unexpected termination");
            }
            first.get(3, TimeUnit.SECONDS);
            second.get(3, TimeUnit.SECONDS);
            System.out.println("completedWorkerRounds=" + completed.get());
            System.out.println("phase=" + phaser.getPhase());
            System.out.println("coordinatorOnly=" +
                    (phaser.getRegisteredParties() == 1));
            phaser.arriveAndDeregister();
            System.out.println("terminated=" + phaser.isTerminated());
        } finally {
            phaser.forceTermination();
            pool.shutdownNow();
            if (!pool.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
    static void runThreeRounds(Phaser phaser, AtomicInteger completed) {
        try {
            for (int round = 0; round < 3; round++) {
                completed.incrementAndGet();
                int next = phaser.arriveAndAwaitAdvance();
                if (next < 0) throw new AssertionError("unexpected termination");
            }
            phaser.arriveAndDeregister(); // Phase 3: no more worker rounds
        } catch (RuntimeException | Error failure) {
            phaser.forceTermination(); // Do not double-arrive on a failed phase
            throw failure;
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FlatPhaserRoundsDemo.java
java FlatPhaserRoundsDemo
```

Verified stdout:

```text
completedWorkerRounds=6
phase=3
coordinatorOnly=true
terminated=true
```

**Explanation:** `Phaser(1)` reserves one slot for the coordinator; `bulkRegister(2)` adds two worker parties. Each worker runs 3 rounds and calls `arriveAndAwaitAdvance` with the coordinator, totaling 6 worker operations. After phase 3, workers deregister; coordinator remains alone. Coordinator deregistering last terminates the Phaser by default.

### 5.2. Why doesn't the exception path auto-deregister?

In the example, when a worker hits a runtime error, it calls `forceTermination()` and rethrows. It **does not** blindly put `arriveAndDeregister()` in `finally`, because the worker may already have called `arrive()` in the current phase; deregistering again could cause a **double arrival** and advance the barrier erroneously. In a workflow requiring outputs from all workers, aborting the whole group is more reliable than pretending a failed worker succeeded.

### 5.3. Should the coordinator be a party or just an observer?

If the coordinator must **authorize** the next phase after processing/checkpointing, it must be a party. If the coordinator only logs when workers finish and **must not slow down** phases, do not register the coordinator; use `awaitAdvance(phase)` as an observer (see program 5). This is a dependency decision, not a micro-optimization.

## 6. Dynamic Phaser: workers join/leave over the lifecycle

This is where `Phaser` has its clearest advantage over `CyclicBarrier`: registered party counts can change.

One worker runs two rounds, another runs four rounds. Trying to use `CyclicBarrier(3)` across four rounds leaves the coordinator and long worker waiting after the short worker exits for a party that never arrives again. With Phaser, the short worker calls `arriveAndDeregister()` in the final phase it participates in.

```text
Phase 0: coordinator + short-worker + long-worker  (3 parties)
Phase 1: coordinator + short-worker + long-worker  (3 parties)
          short-worker deregisters at phase 1
Phase 2: coordinator + long-worker                 (2 parties)
Phase 3: coordinator + long-worker                 (2 parties)
Phase 4: long-worker deregisters; coordinator leaves (termination)
```

The hard part is managing **party identity and phase state**: Phaser holds counts, not a list of registered Thread IDs. One logical party must not arrive/deregister twice in the same phase.

### 6.1. Program 4 — workers with different round counts

Save `DynamicPartyCountDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class DynamicPartyCountDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(1); // Coordinator
        p.bulkRegister(2);
        AtomicInteger early = new AtomicInteger();
        AtomicInteger longRunning = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> shortWorker = pool.submit(() -> {
                try {
                    for (int round = 0; round < 2; round++) {
                        early.incrementAndGet();
                        if (round == 1) {
                            p.arriveAndDeregister(); // Leave after second round
                        } else {
                            int next = p.arriveAndAwaitAdvance();
                            if (next < 0) throw new AssertionError("terminated");
                        }
                    }
                } catch (RuntimeException | Error failure) {
                    p.forceTermination();
                    throw failure;
                }
            });
            Future<?> longWorker = pool.submit(() -> {
                try {
                    for (int round = 0; round < 4; round++) {
                        longRunning.incrementAndGet();
                        int next = p.arriveAndAwaitAdvance();
                        if (next < 0) throw new AssertionError("terminated");
                    }
                    p.arriveAndDeregister(); // At phase 4
                } catch (RuntimeException | Error failure) {
                    p.forceTermination();
                    throw failure;
                }
            });
            for (int round = 0; round < 4; round++) {
                if (p.arriveAndAwaitAdvance() < 0)
                    throw new AssertionError("terminated unexpectedly");
            }
            shortWorker.get(3, TimeUnit.SECONDS);
            longWorker.get(3, TimeUnit.SECONDS);
            System.out.println("shortRounds=" + early.get());
            System.out.println("longRounds=" + longRunning.get());
            System.out.println("finalPhase=" + p.getPhase());
            System.out.println("registeredBeforeCoordinatorLeaves=" +
                    p.getRegisteredParties());
            p.arriveAndDeregister();
            System.out.println("terminated=" + p.isTerminated());
        } finally {
            p.forceTermination();
            pool.shutdownNow();
            if (!pool.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DynamicPartyCountDemo.java
java DynamicPartyCountDemo
```

Verified stdout:

```text
shortRounds=2
longRounds=4
finalPhase=4
registeredBeforeCoordinatorLeaves=1
terminated=true
```

After the second round, the short worker leaves **in the phase where it finished its work**, so later phases do not wait for it. The long worker completes all four phases. Once both workers deregister, only the coordinator holds a slot; the coordinator leaves last, terminating the Phaser.

### 6.2. Extending to adding workers between phases

`register()` adds an unarrived party in **the phase to which registration applies**, not necessarily right when the application wants the worker to start. If allowing mid-phase task additions:
- The coordinator needs an explicit lock/ownership protocol so it does not register late after the phase advances.
- The new worker should not take an old phase number and wait/arrive as if it had been present from the start.
- If a new task only belongs to the **next** phase, it is best to schedule registrations at a clearly managed phase boundary.
- `bulkRegister(n)` helps when an entire group joins together; it reduces `register` calls without resolving races against phase advances on its own.
- On rejected task submission, the caller must handle the already-registered slot; a task that never runs will not deregister itself.

## 7. An observer does not have to be a party

A common use case: an admin page displays the current phase, or a coordinator only wants to be notified once a stage completes **after workers coordinate themselves**.

If an observer is mistakenly registered as a party yet **never calls `arrive`**, the whole barrier stalls. This is a common design error. `Phaser.awaitAdvance(phase)` allows any thread to **observe** phase transitions without party registration and without recording an arrival.

```text
Worker A ---- arrive()
                        \
                         phase 0 -> 1 ----> Observer woken up
                        /
Worker B ---- arrive()

Observer: awaitAdvance(0)   [not counted among the 2 parties]
```

### 7.1. Program 5 — observer does not hold back the barrier

Save `ObserverPhaseDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ObserverPhaseDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(2); // Two logical worker parties
        CountDownLatch observerReady = new CountDownLatch(1);
        AtomicInteger observed = new AtomicInteger(Integer.MIN_VALUE);
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<?> observer = pool.submit(() -> {
                observerReady.countDown();
                observed.set(p.awaitAdvance(0)); // Observer is not a party.
            });
            if (!observerReady.await(2, TimeUnit.SECONDS))
                throw new AssertionError("observer not ready");
            p.arrive(); // Logical first worker in phase 0
            p.arrive(); // Logical second worker in phase 0
            observer.get(2, TimeUnit.SECONDS);
            System.out.println("observedPhase=" + observed.get());
            System.out.println("registeredAfterObservation=" +
                    p.getRegisteredParties());
            p.arriveAndDeregister(); // First logical worker leaves in phase 1
            p.arriveAndDeregister(); // Second leaves in phase 1
            System.out.println("terminated=" + p.isTerminated());
        } finally {
            p.forceTermination();
            pool.shutdownNow();
            if (!pool.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ObserverPhaseDemo.java
java ObserverPhaseDemo
```

Verified stdout:

```text
observedPhase=1
registeredAfterObservation=2
terminated=true
```

Two logical worker parties are represented by main calling `arrive()` twice in phase 0. The observer waits for phase 0 to change and wakes up, while `registeredAfterObservation` stays at 2. In phase 1, main deregisters on behalf of both parties; the Phaser terminates.

### 7.2. What if the observer arrives after the phase already changed?

`awaitAdvance(phase)` **returns immediately** if the current phase already differs from the argument. If an observer reads a phase and then pauses processing for too long, multiple phases may pass before it calls await. Never treat one `awaitAdvance` call as a queue of every phase event. To consume **every event** without losing messages, use an event queue or results with sequence numbers, not the phase integer as an event log.

### 7.3. Observer wanting a timeout

Use `awaitAdvanceInterruptibly(phase,timeout,unit)`. If waiting expires, it throws `TimeoutException`; **Phaser does not change state** and the observer does not become a party. If the observer is responsible for the group's lifecycle, it can explicitly call `forceTermination` per SLA; if it is just a dashboard, an observation timeout should not shut down someone else's pipeline.

## 8. When is a flat Phaser not good enough?

A flat Phaser is very easy to use: every party registers on one instance. With a large party count and **very small phase bodies**, many threads updating a single counter/phase state can cause contention. A tiered Phaser lets you split workers into subgroups; each child computes local arrivals, while the parent represents the global checkpoint.

**Choose tiering when the natural structure truly has groups or profiling shows significant flat contention.** Never create a 3-level tree by default just because the API supports it. Hierarchy adds complexity, is harder to debug, and is not always faster.

### 8.1. Example Phaser tree

```text
                          root Phaser
                     /         |         \
                coordinator  child-East  child-West
                    (1)         (1)         (1)
                                 / \         / \
                             East1 East2 West1 West2
                             (2 local)   (2 local)

root parties = 3, not 5
child-East parties = 2
child-West parties = 2
```

When a child has `registered parties > 0`, it automatically registers **one party** with its parent; when the child drops to 0, it auto-deregisters from the parent. Never manually call `root.arriveAndDeregister()` "for" a child unless you own that party directly.

### 8.2. Program 6 — two subgroups synchronizing on root

Save `TieredTeamPhaserDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class TieredTeamPhaserDemo {
    static void teamWorker(Phaser team, AtomicInteger work) {
        try {
            for (int round = 0; round < 2; round++) {
                work.incrementAndGet();
                int next = team.arriveAndAwaitAdvance();
                if (next < 0) throw new AssertionError("unexpected termination");
            }
            team.arriveAndDeregister(); // Worker leaves at new phase
        } catch (RuntimeException | Error failure) {
            team.forceTermination();
            throw failure;
        }
    }
    public static void main(String[] args) throws Exception {
        Phaser root = new Phaser(1); // Coordinator party
        Phaser east = new Phaser(root, 2);
        Phaser west = new Phaser(root, 2);
        AtomicInteger completed = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            System.out.println("rootPartiesInitially=" + root.getRegisteredParties());
            Future<?> e1 = pool.submit(() -> teamWorker(east, completed));
            Future<?> e2 = pool.submit(() -> teamWorker(east, completed));
            Future<?> w1 = pool.submit(() -> teamWorker(west, completed));
            Future<?> w2 = pool.submit(() -> teamWorker(west, completed));
            for (int round = 0; round < 2; round++) {
                int next = root.arriveAndAwaitAdvance();
                if (next < 0) throw new AssertionError("unexpected termination");
            }
            for (Future<?> f : new Future<?>[]{e1,e2,w1,w2})
                f.get(3, TimeUnit.SECONDS);
            System.out.println("workerOperations=" + completed.get());
            System.out.println("rootPhase=" + root.getPhase());
            System.out.println("eastParties=" + east.getRegisteredParties());
            System.out.println("westParties=" + west.getRegisteredParties());
            System.out.println("rootPartiesAfterTeamsLeave=" +
                    root.getRegisteredParties());
            root.arriveAndDeregister();
            System.out.println("rootTerminated=" + root.isTerminated());
        } finally {
            root.forceTermination();
            pool.shutdownNow();
            if (!pool.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TieredTeamPhaserDemo.java
java TieredTeamPhaserDemo
```

Verified stdout:

```text
rootPartiesInitially=3
workerOperations=8
rootPhase=2
eastParties=0
westParties=0
rootPartiesAfterTeamsLeave=1
rootTerminated=true
```

Each group has 2 workers × 2 rounds = 4 operations, totaling 8. Root starts with **3 parties**: coordinator + East representative + West representative. When East/West workers all depart after the final round, both children auto-deregister from root; root has one coordinator left, and the coordinator leaves last. There is no "root 5 parties" for four workers because the two children aggregate state upward to the parent.

### 8.3. Key facts about tiering

- `new Phaser(parent,n)` with `n>0` creates an already-registered child; parent automatically gains one party from the child.
- A child with `n=0` stays unregistered on the parent until its first party joins.
- When a child reaches zero via `arriveAndDeregister`, the parent automatically drops the child's slot.
- `getParent()` and `getRoot()` help inspect the structure.
- `onAdvance` in a tree runs on **root**, not on every child at each phase.
- `forceTermination` on one part of a tree can terminate all related phasers.
- Never use two Phaser layers if the two groups have **independent** phases: a shared parent unintentionally creates cross-group blocking.
- If workers completely withdraw inside a child, do not manually deregister the parent on the child's behalf again.
- With thousands of tiny tasks per phase, benchmark tiering by group size and iteration rate; still manage the thread pool and avoid creating an OS thread per logical party.

### 8.4. When to split into two independent Phasers?

If group A updates every 100 ms and group B every 5 seconds with no shared checkpoint requirement, **do not force them onto one root**. Use two independent Phasers or event/queue models so the fast group is not blocked waiting for the slow group. A tree is appropriate only when cross-group dependency is real.

## 9. Need to stop after a fixed number of phases? Use onAdvance

An important use case is a *simulation* or *iterative computation* running exactly K rounds. `Phaser` allows overriding `protected boolean onAdvance(int phase,int registeredParties)`, returning true to terminate right before advancing to the next phase. Unlike a callback repeated in every worker, this is a single action once all parties arrive.

```java
Phaser p = new Phaser(3) {
    @Override protected boolean onAdvance(int phase, int registeredParties) {
        return phase >= 4 || registeredParties == 0; // terminate after 5 phases
    }
};
```

This snippet fits inside an appropriate Java method; `phase` starts at 0. Once phase 4 finishes, `onAdvance(4,...)` returns true. Never call `register`/`arrive`/`await` on the **same** Phaser from `onAdvance`: the Javadoc states behavior is undefined. Keep the callback short with no network/database blocking or sleep, since the thread performing the final arrival executes it.

### 9.1. Program 7 — terminating after exactly two phases

Save `OnAdvancePolicyDemo.java`:

```java
import java.util.concurrent.Phaser;

public class OnAdvancePolicyDemo {
    public static void main(String[] args) {
        Phaser p = new Phaser(3) {
            @Override protected boolean onAdvance(int phase, int parties) {
                return phase >= 1 || parties == 0; // Two completed phases
            }
        };
        p.arrive();  // Logical A
        p.arrive();  // Logical B
        int afterFirst = p.arriveAndAwaitAdvance(); // Logical C
        System.out.println("afterFirstPhase=" + afterFirst);
        System.out.println("terminatedAfterFirst=" + p.isTerminated());
        p.arrive();
        p.arrive();
        int afterSecond = p.arriveAndAwaitAdvance();
        System.out.println("secondReturnArrivalPhase=" + afterSecond);
        System.out.println("terminatedAfterSecond=" + p.isTerminated());
        System.out.println("currentPhaseNegative=" + (p.getPhase() < 0));
        System.out.println("registeredNotAutoDeregistered=" +
                p.getRegisteredParties());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 OnAdvancePolicyDemo.java
java OnAdvancePolicyDemo
```

Verified stdout on JDK 17:

```text
afterFirstPhase=1
terminatedAfterFirst=false
secondReturnArrivalPhase=2
terminatedAfterSecond=true
currentPhaseNegative=true
registeredNotAutoDeregistered=3
```

On the second advance, `onAdvance(1,3)` decides termination. In this test itself, the final `arriveAndAwaitAdvance()` call returned `2`, yet `isTerminated()==true` and `getPhase()<0` right afterward. Never rely solely on whether a return value is negative to conclude another phase is running; check the termination policy. This is an **observed, verified behavior**, consistent with the final caller completing the transition; other waiting callers may receive a value indicating termination.

When terminating via `onAdvance` without deregistering, `registeredParties` stays 3 in the example. **Termination does not auto-deregister each logical party**, and the count is not an indicator of three live threads.

### 9.2. If you want to reuse a Phaser when parties drop to 0

`new Phaser(0)` upon creation is active and can register. However, a default Phaser that had parties and **dropped them all** has its default `onAdvance` terminate. If you intentionally want to allow "this wave leaves completely, next wave re-registers", override `onAdvance` to return false and manage shutdown explicitly via `forceTermination()`. Never set that policy if an empty phase could leave the application hanging with no owner left.

## 10. Worker error: may need forceTermination instead of reducing party count

When a worker fails in a phase requiring **complete results from all workers**, treating that worker as "finished" by deregistering can let other parties cross the barrier with bad data. **Fatal failures** should usually abort the entire group.

`Phaser.forceTermination()`:
- Transitions the Phaser to the terminated state;
- Releases current waiters;
- Does not auto-decrement registered parties;
- In a tiered group, termination can propagate across the entire structure;
- Does not store `Throwable` or stop running tasks' CPU/I/O; the application must cancel/clean up separately.

In a fail-fast design, each worker detecting a fatal failure sends the cause to a `Future`/error channel, calls `forceTermination()`, and the remaining coordinator/workers stop in a controlled way upon seeing termination.

### 10.1. Program 8 — coordinator does not wait forever when a worker fails

Save `AbortOnFailureDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;

public class AbortOnFailureDemo {
    public static void main(String[] args) throws Exception {
        Phaser phaser = new Phaser(2);
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread worker = new Thread(() -> {
            try {
                throw new IllegalStateException("test computation failed");
            } catch (RuntimeException cause) {
                failure.set(cause);
                phaser.forceTermination();
            }
        }, "bad-worker");
        worker.start();
        int result = phaser.arriveAndAwaitAdvance(); // Coordinator
        worker.join(2_000);
        if (worker.isAlive()) throw new AssertionError("worker stuck");
        System.out.println("observedFailure=" + (failure.get() != null));
        System.out.println("awaitReturnNegative=" + (result < 0));
        System.out.println("terminated=" + phaser.isTerminated());
        System.out.println("registeredStillTwo=" +
                (phaser.getRegisteredParties() == 2));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 AbortOnFailureDemo.java
java AbortOnFailureDemo
```

Verified stdout:

```text
observedFailure=true
awaitReturnNegative=true
terminated=true
registeredStillTwo=true
```

The worker errors and forces termination, waking the coordinator with a negative phase. `registeredStillTwo=true` does not mean both workers are still alive: `forceTermination()` does not decrement registrations. To know whether tasks actually finished, combine `Future.get()/Thread.join`, executor lifecycle, and cleanup.

### 10.2. Why not have every catch call arriveAndDeregister?

If the worker already called `arrive()` before being interrupted/timing out while waiting, calling `arriveAndDeregister()` next **in the same phase** can count as the arrival of another logical party. Phaser does not store Thread IDs to prevent double arrivals. When a party's state cannot be determined safely, fail-fast `forceTermination()` is better than silently breaking the barrier. For **normal** early exit, `arriveAndDeregister()` remains right.

## 11. Timeout and interruption: do not change party counts automatically

`awaitAdvanceInterruptibly(phase, timeout, TimeUnit)` is for a thread wanting a deadline, yet when it throws `TimeoutException`:
- Waiting expired; that **does not mean** the Phaser advanced phases;
- Does not auto-deregister the party;
- Does not auto-`forceTerminate`;
- If the caller called `arrive()` beforehand, it reported one arrival yet stays registered;
- A state machine/owner must decide whether to keep waiting, abort the whole group, or continue after the phase advances.

This is a key difference from `CyclicBarrier`, which has broken-barrier semantics.

### 11.1. Program 9 — timeout does not remove registration

Save `TimedObservationDemo.java`:

```java
import java.util.concurrent.*;

public class TimedObservationDemo {
    public static void main(String[] args) throws Exception {
        Phaser p = new Phaser(2);
        int phase = p.arrive(); // Logical A has arrived at phase 0
        boolean timedOut = false;
        try {
            p.awaitAdvanceInterruptibly(phase, 50, TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            timedOut = true;
        }
        System.out.println("timedOut=" + timedOut);
        System.out.println("registeredAfterTimeout=" + p.getRegisteredParties());
        System.out.println("unarrivedAfterTimeout=" + p.getUnarrivedParties());
        p.arriveAndDeregister(); // B withdraws in phase 0
        System.out.println("phaseAfterBLeaves=" + p.getPhase());
        p.arriveAndDeregister(); // A withdraws in phase 1, not twice in phase 0
        System.out.println("terminated=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TimedObservationDemo.java
java TimedObservationDemo
```

Verified stdout:

```text
timedOut=true
registeredAfterTimeout=2
unarrivedAfterTimeout=1
phaseAfterBLeaves=1
terminated=true
```

In phase 0, party A arrived and party B had not arrived. The observer timeout did not reduce the count from 2 to 1; party B actually had to arrive or deregister. When B left, the phase advanced to 1; A could then leave in phase 1, **not as a second arrival for phase 0**.

### 11.2. Very dangerous anti-pattern

```java
int phase = phaser.arrive();
try {
    phaser.awaitAdvanceInterruptibly(phase, 100, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    phaser.arriveAndDeregister(); // WRONG: may double-arrive in that phase
}
```

This is an **illustrative wrong pattern**; do not run standalone. When aborting on timeout, the coordinator manages `forceTermination()` and cleanup rather than spontaneously calling deregister after having arrived. `Phaser` does not guarantee detecting every "unregistered party arrival" at the exact offending call.

## 12. Registration timing: registration order is part of coordination structure

Suppose main creates `Phaser(1)`, has the coordinator `arrive()`, and **afterward** registers a worker. Phase 0 may already have advanced to phase 1, so the worker joining too late misses the phase 0 checkpoint. That is usually a bug if the goal is "wait for all workers from the first round".

### 12.1. Program 10 — late registration applies to a later phase

Save `RegistrationOrderingDemo.java`:

```java
import java.util.concurrent.Phaser;

public class RegistrationOrderingDemo {
    public static void main(String[] args) {
        Phaser p = new Phaser(1); // Coordinator alone for now
        int phaseAfterCoordinatorArrives = p.arrive(); // Advances to phase 1
        System.out.println("initialArrivalPhase=" + phaseAfterCoordinatorArrives);
        System.out.println("phaseBeforeLateRegister=" + p.getPhase());
        int registeredIn = p.register();
        System.out.println("lateRegisteredInPhase=" + registeredIn);
        System.out.println("partiesAfterLateRegister=" +
                p.getRegisteredParties());
        p.arriveAndDeregister(); // Logical late worker
        p.arriveAndDeregister(); // Coordinator
        System.out.println("terminated=" + p.isTerminated());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RegistrationOrderingDemo.java
java RegistrationOrderingDemo
```

Verified stdout:

```text
initialArrivalPhase=0
phaseBeforeLateRegister=1
lateRegisteredInPhase=1
partiesAfterLateRegister=2
terminated=true
```

The coordinator finished phase 0 alone. The worker registered afterward is only counted starting in phase 1. **Phaser does not "rewind" a phase** to include a late worker in an already-passed checkpoint.

### 12.2. Practical rules for submitting tasks

A safe pattern for `N` known tasks:
1. The coordinator registers its own party (if needing to participate in the barrier).
2. Register `N` worker parties **before** any phase is allowed to advance by the coordinator.
3. Submit tasks to an appropriate executor.
4. Accepted tasks take ownership of exactly one party; if `execute/submit` is rejected, the caller still owns that slot and must resolve the registration.
5. Workers report arrival/deregister **corresponding to the current phase**, never calling twice.
6. If a worker is canceled before running, do not assume `Future.cancel` auto-deregisters; the caller must handle registration ownership and may abort the entire workflow.
7. Fatal errors must translate into failure results/termination, never swallowed silently.
8. If a task must join **only starting in the next phase**, design a dedicated registration checkpoint rather than freely registering late while multiple threads advance.

### 12.3. `new Phaser(0)` vs. a terminated Phaser with 0 parties

`new Phaser()` or `new Phaser(0)` starts at phase 0 and is not terminated, so `register` afterward is valid. Conversely, a default Phaser that had parties until the final party called `arriveAndDeregister` dropping parties to 0 gets **terminated** by default `onAdvance`. Calling `register` after termination returns a negative phase and cannot restart it. If you need to reuse a zero-party phaser, override `onAdvance` or create a new instance per application lifecycle.

## 13. Task dependency graph: choose CompletableFuture if there is no real barrier

A one-shot pipeline of two parallel computations combined into a third result is a **dependency graph**, not three parties repeatedly synchronizing by phase.

`CompletableFuture.thenCombine` expresses this dependency very clearly: C computes only when both A and B complete. Results and exceptions flow through completion stages without the programmer manually managing registered/unarrived counters.

### 13.1. Program 11 — combining results without Phaser

Save `CompletableFutureGraphDemo.java`:

```java
import java.util.concurrent.*;

public class CompletableFutureGraphDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> a =
                    CompletableFuture.supplyAsync(() -> 20, pool);
            CompletableFuture<Integer> b =
                    CompletableFuture.supplyAsync(() -> 22, pool);
            CompletableFuture<Integer> result =
                    a.thenCombine(b, Integer::sum);
            System.out.println("combined=" + result.get(2, TimeUnit.SECONDS));
            System.out.println("phaserRequired=false");
        } finally {
            pool.shutdownNow();
            if (!pool.awaitTermination(3, TimeUnit.SECONDS))
                throw new AssertionError("worker pool did not terminate");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CompletableFutureGraphDemo.java
java CompletableFutureGraphDemo
```

Verified stdout:

```text
combined=42
phaserRequired=false
```

Stages pass an `Integer` result once without participating in repeated checkpoints. A Phaser would add complexity (`register`, `arrive`, `await`, `deregister`) without making the dependency clearer. When adding error handling or timeouts, use `CompletableFuture` APIs with error/result paths rather than turning a counter into an artificial completion condition.

## 14. More detailed classification of problem structures

### 14.1. One-time batch completion

**Signs:** No round two; need to wait for `N` tasks to complete. Prefer `CountDownLatch` or `Future`. If `N` grows before starting and a "starting gate" is needed, Phaser can help, though it is not the default.

### 14.2. Synchronized loop with fixed worker count

**Signs:** An 8-worker simulation where every round computes full state before the next round and all always participate. `CyclicBarrier(8)` expresses this well. Phaser is worth using only if you need phase numbers, independent observers, or rich `onAdvance`/termination logic.

### 14.3. Loop with workers leaving/joining

**Signs:** One worker runs out of work at round 3 while the rest continue to round 10; sometimes new workers join from a new batch. Use Phaser with `arriveAndDeregister/register`. The coordinator must ensure registrations apply to the right phase; party identity is application-managed.

### 14.4. Coordinator is a mandatory participant

**Signs:** The coordinator inspects phase data/results before agreeing to move to the next round. Register the coordinator as a party. It must call arrive in **every** phase it participates in, and deregister when no longer checkpointing.

### 14.5. Coordinator only observes or reports

**Signs:** UI/monitoring only needs phase-change notifications without holding back workers. Use `getPhase`/`awaitAdvance` **without registering a party**. If missing events is unacceptable, use an event queue/sequence IDs rather than just a phase observer.

### 14.6. Multiple groups with a global checkpoint

**Signs:** Each subgroup has independent workers, and the whole system advances only when all groups finish. Use a tiered Phaser with root and children. If there is no global dependency, keep groups independent.

### 14.7. No group-wide synchronization point

**Signs:** Streaming, continuous pipelines, irregular task graphs, asynchronous completion. Do not force Phaser, because adding one slow participant blocks everyone. Choose queues/stages/futures, bounded buffers/backpressure, and error propagation along the data stream.

## 15. One Phaser for all or multiple Phasers?

One root Phaser for all workers creates a system-wide synchronization point. This is good when you genuinely want a **global invariant** (for instance, every component finished writing snapshot K before reading snapshot K+1). However, if group A merely updates UI while group B computes aggregations, forcing them onto the same phase creates unnecessary coupling.

How to choose:
- **One flat Phaser:** moderate party count, one shared phase boundary, simplest.
- **One tiered Phaser:** one shared phase boundary yet many parties and/or natural team grouping, with measured contention justifying tiering.
- **Multiple independent Phasers:** multiple independent phase boundaries.
- **No Phaser:** work without round boundaries; use futures/queues.

### 15.1. What if a child fails?

In a tiered tree, `forceTermination` on a child can terminate the related structure; other groups cannot keep going as if error-free if business invariants require a global checkpoint. If each group must be allowed to recover independently, consider not linking them to the same root or designing application-level error isolation. Never use tiering just to divide CPU workers if there is no synchronization dependency.

## 16. Memory visibility and result correctness

Per the Phaser Javadoc, actions prior to any form of `arrive` *happen-before* the corresponding phase advance and `onAdvance` (if any), which happens-before actions after the phase advance. This lets workers exchange data across phase boundaries when using the lifecycle properly.

**However:**
- `arriveAndDeregister()` **does not wait**; a departed party is not automatically guaranteed to see data other workers write **after** it leaves.
- If a departed party still needs to wait for the whole group to finish the current phase, it can call `awaitAdvance(arriveAndDeregister())`; the await call only observes the phase without re-registering.
- A shared mutable collection still needs clear ownership structure, thread safety, and publication semantics; Phaser does not fix data races occurring **between** two checkpoints.
- `getRegisteredParties()` is only a snapshot; it does not replace synchronization on business data.
- Never use `Thread.sleep` as a memory barrier.

### 16.1. onAdvance and memory visibility

All workers reach the checkpoint and `onAdvance` can summarize the previous phase's state thanks to synchronization semantics; however, avoid overriding the callback with heavy/blocking logic or re-entering the same Phaser. If summarization can fail, define a failure and termination mechanism; an unchecked exception from `onAdvance` propagates to the thread advancing the phase and can prevent the phase from advancing, so never ignore it.

## 17. Cancellation, timeout, and registration ownership

Phaser does not issue a built-in "PartyToken" object proving who is registered. Hence the application needs:
- One logical party owner per slot.
- Registration before handing out work; handling rejected task submissions.
- At each phase, distinguishing unarrived, arrived, and deregistered parties.
- If two cancellation callbacks race, a state guard so only one completes cleanup.
- Never calling `arriveAndDeregister()` a second time in the same phase after `arrive()`.
- On fatal failure, `forceTermination` and recording the cause instead of advancing the phase with missing data.
- Closing executors/threads/resources by owner, never treating `isTerminated` as JVM tasks having stopped.

### 17.1. Anti-pattern: registering a worker after the phase already started

```java
Phaser p = new Phaser(1);
p.arrive();       // Coordinator alone -> phase 0 already completed
p.register();     // New worker only starts from phase 1
```

This snippet is **strictly for illustrating the bug**, not an implementation pattern. To have the worker join phase 0, register before the coordinator's first arrive.

### 17.2. Anti-pattern: arriving then deregistering twice

```java
int phase = p.arrive();
try {
    p.awaitAdvanceInterruptibly(phase, 100, TimeUnit.MILLISECONDS);
} catch (TimeoutException failure) {
    p.arriveAndDeregister(); // WRONG if still in the same phase
}
```

This is also an anti-pattern snippet. `TimeoutException` does not alter counts; issuing another arrival on the same logical party can break invariants, even if `IllegalStateException` only throws in a later operation. When the workflow cannot continue validly, the coordinator uses `forceTermination` per policy.

### 17.3. Does an interrupted wait automatically "break" the Phaser?

No. Plain `awaitAdvance(phase)` waits regardless of whether the thread is interrupted; `awaitAdvanceInterruptibly` can throw `InterruptedException`, yet Phaser counts do not auto-adjust. Do not confuse this with `CyclicBarrier` broken semantics. If a method swallows `InterruptedException` rather than propagating it, restore `Thread.currentThread().interrupt()` and take a clear cleanup decision.

### 17.4. When a task is canceled before running

If the caller called `register()` and `submit`ted a task, yet the `Future` is canceled before the task runs, **nobody is guaranteed to call arrival**. Manage register/accept/cancel as an owner-governed protocol. For batches where one mandatory result is canceled, fail-fast `forceTermination` is often easier to prove correct than trying to deregister all phantom parties from multiple callbacks.

## 18. Performance: flat vs. tiered and required thread count

Phaser supports flexible parties, though not for free:
- Every arrival involves counter synchronization.
- Many threads hitting one flat Phaser can contend when per-phase work is too small.
- A tiered Phaser splits contention while adding parent-level updates.
- Choose group counts / parties per child from **benchmarks** on realistic workloads, not a universal constant.
- A pool with fewer worker threads than tasks concurrently **blocking at the barrier** can cause starvation (unstarted tasks cannot reach the barrier). The Javadoc notes progress holds when parallelism suffices for simultaneously blocked parties.
- With `ForkJoinPool`, Phaser provides coordination support; still, pool/thread quotas and blocking work must be designed, not blindly expected to "auto-scale".
- If per-phase work is tiny, synchronization overhead can exceed useful computation.
- If one worker does heavier work, the barrier makes the whole group wait; rebalance partitioning rather than always swapping flat for tiered.
- Never measure via tight `getUnarrivedParties()` polling; use profilers/metrics sampling outside the hot path.

### 18.1. When to benchmark a tiered Phaser?

Only when you have a large workload, many parties, high phase rate, and evidence of contention. Compare:
1. Simple flat Phaser.
2. Tiered Phaser with several parties-per-group sizes.
3. End-to-end throughput and p95/p99 latency.
4. CPU utilization, thread scheduling, GC, contention, and cleanup complexity.

If results are similar or tiered is slower, prefer flat because it is easier to verify. Optimizing a microbenchmark metric while complicating production error handling is not automatically an improvement.

## 19. Exceptions and reading state

| Situation | Behavior / exception | Handling |
| --- | --- | --- |
| Party arrives more than unarrived count | May throw `IllegalStateException` (sometimes detected only on a later operation) | Fix party ownership / double arrival |
| `register/bulkRegister` exceeds implementation capacity | `IllegalStateException` | Design tiered phasers or reduce parties |
| `awaitAdvanceInterruptibly` expires | `TimeoutException` | Do not auto-deregister; decide abort policy |
| Thread in interruptible await is interrupted | `InterruptedException` | Propagate/restore interrupt, no double arrive |
| `onAdvance` throws unchecked error | Error reaches advancing party, transition may not occur | Do not let callback block or fail unchecked |
| Last party `arriveAndDeregister` | Default `onAdvance` triggers termination | Expected when job completes fully |
| `register` when terminated | Returns negative phase, adds no parties | Create new Phaser or reuse policy |
| `forceTermination` | Releases waiters, does not reduce registered | Report error via `Future`/separate channel |
| Worker never run by executor | Registered party never reaches barrier | Register before submit and handle rejection/cancel |
| Observer accidentally registered | Barrier waits for observer too | Use `awaitAdvance` without registering |
| Child has no parties left | Child auto-deregisters from parent | Do not deregister child on parent manually |
| Worker too slow | Whole group waits even though code is correct | Repartition workload/timeouts, reduce coupling |

**Do not** rely on exceptions as the sole tool to detect wrong party identity: Phaser does not check Thread IDs, so some bugs advance phases wrongly without throwing right away.

### 19.1. Party limit and phase numbers

The Java SE 17 Javadoc specifies an implementation maximum of **65,535 registered parties per Phaser**. For huge task counts, use a tiered tree or reorganize structure. `getPhase()` increments and wraps to 0 after `Integer.MAX_VALUE`; in very long-lived systems, never use a simple integer comparison as a permanent non-wrapping global sequence number.

## 20. Choosing in five realistic scenarios

### Scenario A — Processing a batch of image uploads

20 images converted in parallel, returning a response once all 20 finish once. **Use:** `CompletableFuture.allOf` or latch + Futures to collect results/errors. **No need for:** Phaser if there is no second phase.

### Scenario B — Per-frame simulation computation

Exactly 8 physics simulation workers, nobody joins/leaves, each frame must finish before moving to the next frame. **Use:** `CyclicBarrier(8)` or a flat Phaser if observer/`onAdvance` is needed. If workers are fixed and fail-fast broken semantics are wanted, `CyclicBarrier` is easier to read.

### Scenario C — Multi-round crawling with gradually departing workers

Some workers run out of documents after two rounds, others run many more rounds. **Use:** Phaser, with each logical party deregistering on its final round. If adding tasks dynamically, a controller must bind registrations to the right phase.

### Scenario D — Two groups processing a snapshot in sync

East and West each have a worker group and must publish snapshot k together before root moves to k+1. **Use:** Tiered Phaser if grouping makes sense and contention is significant. With only 4 workers, one flat Phaser suffices; do not build a tree just because the feature looks neat.

### Scenario E — Producer → consumer event stream

Producers do not have to wait for every consumer to finish **each message**; each consumer runs at its own pace. **Use:** queue/stream with backpressure and retry protocol, rather than putting a Phaser on every message. If there is a real checkpoint after each large batch, a Phaser can be used **strictly for that checkpoint**, not to replace the queue.

## 21. Step-by-step process to design a new Phaser

**Step 1 — Draw the dependency graph.** Note in each round who must wait for whom, who only observes, who may leave, and whether a global checkpoint is required.

**Step 2 — Decide if Phaser is genuinely needed.** If single-round, fixed barrier, or dependency chain, pick the simpler tool from the table at the start.

**Step 3 — Choose flat vs. tiered.** Start flat; tier when clear groups exist or profiling shows contention. Never connect independent workflows to the same root.

**Step 4 — Define logical party owners.** Who registers, who arrives, who deregisters, who force-terminates, who shuts down the executor. There is no Thread identity inside Phaser.

**Step 5 — Register before advancing phases.** Use `Phaser(1)` for the coordinator if it needs to checkpoint, `bulkRegister(n)` for workers, or `new Phaser(0)` if no initial owner is desired yet.

**Step 6 — Pick the method for each role.** Repeating worker: `arriveAndAwaitAdvance`; departing worker: `arriveAndDeregister`; observing-only coordinator: `awaitAdvance`; arrival-only: `arrive`. Never use one method for everything.

**Step 7 — Define termination.** Last party deregistering terminates by default; if K rounds or zero-party reuse is needed, override `onAdvance` with a clear policy; on fatal failure, `forceTermination` and error propagation.

**Step 8 — Design cancellation/timeout.** Timed await does not auto-deregister; avoid double arrival. Define recovery paths for rejected tasks, pre-start cancels, post-arrival timeouts, and crashed participants.

**Step 9 — Test with bounded waits.** Use `Future.get(timeout)`, `Thread.join(timeout)`, and `CountDownLatch` to stabilize startup ordering; clean up in `finally`, never relying on `Thread.sleep` to manufacture races.

**Step 10 — Measure production workloads.** Benchmark party counts, phase rates, slow participants, pool sizes, and contention; stay flat unless tiering shows measurable gains.

### 21.1. Short checklist for the coordinator owner

- Is the coordinator a party or an observer?
- If a party, will it `arrive` in **every** phase?
- Can shutdown happen while workers are waiting?
- If an error happens after a worker already arrived, is deregistering in the same phase avoided?
- Are an error channel and `forceTermination` call in place?
- Are executor rejections and pre-start cancellations handled?
- Once the final phase completes, do any registered parties remain?
- If re-registering is needed, has the Phaser already terminated?
- Are parent/child relationships managed automatically without manual interference?

## 22. Repeatable concurrency testing

### 22.1. Avoid asserting on println order

The scheduler can run any worker earlier or later. The lesson's programs use `Future.get(timeout)`, `CountDownLatch`, and inspect state at synchronized points. In real applications, never test by "sleep 50 ms and hope the worker arrived". A test using sleep can pass on a dev machine and flake in CI.

### 22.2. Separate algorithm testing from coordination testing

- **Algorithm test:** does each worker process data properly in isolation?
- **Barrier test:** must all parties arrive before allowing the new phase?
- **Dynamic membership test:** is a departed worker no longer awaited in later phases?
- **Failure test:** does a failing worker unblock waiters and propagate its cause?
- **Cancellation test:** does a task canceled before starting leave no phantom party?
- **Tiering test:** does an empty child auto-deregister from parent; does one group not skip another?
- **Observer test:** does an observer not increase registered parties?
- **Termination test:** do last-party deregister, `onAdvance` policy, and forced termination obey contract?
- **Resource test:** do executor threads shut down after the test instead of leaving the JVM hanging?

### 22.3. Properties to verify

Phaser must never allow "skipping ahead" when data isn't ready. For a workflow processing `k` phases, write a clear business invariant, e.g. "snapshot `k` of every group finishes before any worker reads snapshot `k+1`". If the invariant fails in stress tests, raising timeouts or adding sleep only hides the bug; fix registration, arrival, or shared data instead.

## 23. Code review checklist

1. Does the problem truly have a shared phase boundary, or just task dependencies?
2. If waiting once, were `CountDownLatch`/`Future` considered?
3. If fixed recurring, was `CyclicBarrier` considered?
4. If party count changes, is a Phaser registration policy defined?
5. If there is a coordinator, is it a party or an observer?
6. Is registering an observer avoided so it doesn't stall the barrier?
7. Is it understood that `awaitAdvance` does not auto-arrive?
8. Is it understood that `arrive` does not auto-wait?
9. Is it understood that `arriveAndDeregister` does not wait and removes future phases?
10. Does each logical party have exactly one registration owner?
11. Are double arrivals and double deregistrations in the same phase avoided?
12. Are enough parties registered before the first phase advances?
13. Are late registrations handled in the right phase?
14. Are tasks rejected by the executor handled?
15. Are tasks canceled before executing handled?
16. Is there an error channel to report failures instead of treating Phaser termination as success?
17. On fatal worker failure, is `forceTermination` called?
18. Is it understood `forceTermination` does not drop registered counts to 0?
19. Are `isTerminated`/`getPhase` checked in the termination policy?
20. Are last-party default termination and zero-party initial state distinguished?
21. If `onAdvance` is overridden, is the callback short and free of reentrant calls to the same Phaser?
22. Is there a timeout policy without double-arriving after a timed wait?
23. Are interrupts handled without corrupting party counts?
24. If tiered, is it understood the parent counts only one party per child?
25. Is manually deregistering the parent on the child's behalf avoided?
26. Do groups connected to root genuinely share a global checkpoint?
27. Were flat vs. tiered measured before adding tree structure?
28. Does the worker pool have enough parallelism for tasks waiting at the barrier?
29. Is using phase numbers as a lossless event queue avoided?
30. Are memory visibility and data races around phases tested?
31. Are party counts bounded and phase wraparound handled on very long runs?
32. Are `Future`/Thread joins bounded in tests?
33. Are phaser/executor/tasks cleaned up even when tests fail?
34. Is ownership of coordinator/root/children clearly documented?
35. Are the APIs used current Java 17 APIs?

## 24. Self-check questions and answers

**1. When should you NOT use Phaser?** When there is no real phase barrier, e.g., a one-shot result graph or streaming queue.

**2. How does CountDownLatch differ from Phaser?** Latch is a one-shot countdown without resets or dynamic phases; Phaser has reusable phases and dynamic registration.

**3. When does CyclicBarrier fit?** Fixed number of participants meeting across multiple rounds.

**4. Phaser's strongest advantages over CyclicBarrier?** Dynamic party register/deregister, phase numbers, observers, and tiering.

**5. Is a registered party synonymous with one Thread?** No, Phaser only keeps counts.

**6. Must a coordinator that only observes phases register?** No; call `awaitAdvance` with the observed phase.

**7. Must a coordinator that authorizes phase transitions register?** Yes, if it is a mandatory participant in the dependency.

**8. A worker finishes after round 2 while the group continues to round 3?** The worker calls `arriveAndDeregister()` in the last round it participates in.

**9. Does `arrive()` wait?** No.

**10. Does `arriveAndAwaitAdvance()` remove membership?** No.

**11. A child with two workers counts as how many parties on root?** One party representing the child while child `registered>0`.

**12. When a child completely withdraws, must the parent be manually deregistered?** No, the child auto-deregisters from its parent.

**13. Is `onAdvance` invoked on the child or root of a tree?** On root for each global phase advance.

**14. When should tiered be chosen?** Shared grouping/checkpoint and contention high enough for tiering to pay off.

**15. When timed await throws `TimeoutException`, do parties auto-decrement?** No.

**16. After `arrive()` then timing out, should you call `arriveAndDeregister()` in the same phase?** No; risks double arrival.

**17. On a fatal worker error, should it deregister normally as success?** Usually no, if the workflow needs complete output; `forceTermination` and propagate the error.

**18. Does `forceTermination` drop `registeredParties` to 0?** No.

**19. Does `register()` after termination create a new party?** No, returns a negative phase.

**20. Is `new Phaser(0)` terminated by default?** No.

**21. Can you "rewind" a phase to include a late-registered worker?** No.

**22. Does `awaitAdvance(phase)` always return exactly once per phase event?** No, it is not an event queue.

**23. Why not use Phaser for `CompletableFuture.thenCombine`?** Two results form a one-shot dependency, not a reusable group barrier.

**24. What goes wrong with a 4-party barrier on an executor that can only run 2 blocking workers?** Possible starvation/deadlock because unstarted tasks cannot reach the barrier.

**25. When `onAdvance` decides termination, is checking only for a non-negative return sufficient?** No, check `isTerminated`/current phase.

**26. Why not poll `getUnarrivedParties` as a barrier?** It is a changing snapshot, not a synchronization primitive.

**27. Is `Phaser` current in Java 17?** Yes, in `java.util.concurrent`, available since Java 7.

**28. How do you know all worker tasks actually stopped?** `Future`/Thread/executor lifecycle, not just `isTerminated` or party counts.

## 25. Hands-on exercises

### A. Dropping Phaser when there is no barrier

Run `OneShotLatchDemo` and `CompletableFutureGraphDemo`. Explain why two tasks meeting once do not require Phaser.

### B. Fixed barrier

Run `FixedCyclicBarrierDemo`, change 2 rounds to 3 rounds, and verify worker operation counts. Then make one worker skip round 3; use timed await and explain the broken barrier.

### C. Flat Phaser

Run `FlatPhaserRoundsDemo`, increase to 4 workers and keep the coordinator; register fully before submitting and use enough executor threads. Check `completedWorkerRounds` and the final registered count.

### D. Dynamic parties

Run `DynamicPartyCountDemo`, change the short worker to 1 or 3 rounds. Verify the coordinator and long worker do not wait for the departed party.

### E. Observer

Run `ObserverPhaseDemo`. Try also registering an observer without letting it arrive; explain why `forceTermination` or proper party deregistration is required to avoid hanging.

### F. Tiered teams

Run `TieredTeamPhaserDemo`. Add a third child with 2 workers and verify initial parent count increments by one, not two.

### G. Flat vs. tiered benchmark

With real phase work, compare flat and tiered with many parties and many rounds using the same pool/hardware. Track contention, throughput, and memory without inferring speed from a single run.

### H. onAdvance

Run `OnAdvancePolicyDemo`, change the termination condition to `phase>=2` (3 rounds). Observe the last caller's return value, `isTerminated`, and `getPhase`.

### I. Fatal failure

Run `AbortOnFailureDemo`. Add a normal waiting worker and have the coordinator receive the failure cause; ensure all waiters exit without faking success.

### J. Timed wait

Run `TimedObservationDemo`. Explain why an already-arrived party cannot "withdraw via another arrival" in the same phase on timeout.

### K. Registration race

Run `RegistrationOrderingDemo` and modify it to register the worker **before** the coordinator arrives. Compare phase advances and registered counts.

### L. Rejected task

Write a test with a shut-down executor: register and then submit a task to get `RejectedExecutionException`; clean up the unhanded-off slot or abort the entire phaser if the workflow can no longer proceed.

### M. Independent coordination scopes

Design two groups with 100 ms and 1 second intervals without a global checkpoint. Prove why two independent Phasers or queues beat a shared root.

### N. Coordinator party vs. observer

Build a problem where the coordinator reads a snapshot after workers complete phase 0; compare the version where the coordinator is a registered party confirming the checkpoint against an observer using `awaitAdvance`. State the differing invariants clearly.

## 26. Official Java documentation

- [Java SE 17 — Phaser](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): dynamic registration, arrivals, waiting, deregistration, termination, tiering, and memory consistency.
- [Java SE 17 — CyclicBarrier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): fixed-party reusable barrier and broken semantics.
- [Java SE 17 — CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): one-shot countdown.
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): dependency graphs, completion stages, and combining results.
- [Java SE 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): task submission, Futures, and lifecycle.
- [Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): result/error/cancellation.
- [Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): parallelism, tasks, and managing blocking.
- [Java SE 17 — BlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): data flow through producer/consumer pipelines.
- [Java SE 17 — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounding concurrent accesses.

**In summary:** `Phaser` fits problems with **multi-stage barriers having variable party counts, non-member observers, phase-based termination policies, or tiered subgroups sharing a checkpoint**. For one-time completion counts, choose latches/futures; for fixed-party repeated barriers, consider `CyclicBarrier`; for dependency graphs or stream queues, do not force Phaser. Every Phaser design must explicitly define pre-phase registration, ownership of each logical party, single arrival/deregistration per phase, failure/timeout policies, and shutdown mechanisms. Start flat, and add tiering only with a compelling business reason or convincing contention measurements.
