# Synchronizing a Group of Tasks Across Multiple Stages with Phaser in Java

**Topic:** Java 7 — Phaser  
**Lesson:** Synchronizing a group of tasks across multiple stages  
**Version:** Java 17+; `java.util.concurrent.Phaser` was introduced in Java 7 and **remains supported on modern Java releases**. The programs use standard JDK APIs, `ExecutorService`, and timeouts for testing; no external libraries are required.

## 1. The problem: multiple workers progressing through a sequence of stages

Suppose a data-processing job has three steps:

1. **Preparation stage:** each worker reads or generates the slice of data it owns.
2. **Processing stage:** each worker uses results produced by other workers from the previous step.
3. **Finalization stage:** each worker builds the final result, and then the system publishes the output.

If a worker reads data that another worker **has not finished writing**, the result can be wrong. We need a **staged synchronization point (barrier)** to prevent any worker from starting the dependent work of the next stage before enough participants from the current stage have arrived.

```text
Worker A: [stage 0] --arrive--|             [stage 1] --arrive--|  [stage 2]
Worker B: [stage 0] ------arrive--|         [stage 1] ----arrive--| [stage 2]
Worker C: [stage 0] ----arrive--|           [stage 1] ------arrive--| [stage 2]
                               |                         |
                         all arrived                all arrived
                               |                         |
                          phase 0→1                  phase 1→2
                               |                         |
                     release all waiters          release all waiters
```

Key point: **the barrier does not perform the work on behalf of the workers**. It only coordinates signaling **arrival at the synchronization point** and allows advancing to the next phase only when the registered participants have arrived.

`Phaser` is a **reusable synchronization barrier** that supports multiple phase advances and a **variable number of participants**. This makes it suitable for multi-stage pipelines and worker groups that may join or leave.

### 1.1. How is Phaser different from a regular counter?

| Concept | Purpose | Difference from Phaser |
| --- | --- | --- |
| `CountDownLatch` | Single event: counts down to 0 and unblocks waiters | One-shot: does not automatically reset into a new phase |
| `CyclicBarrier` | A fixed group of parties waiting for each other across multiple rounds | Suited for fixed groups; different reset/broken-barrier mechanism |
| `Phaser` | Reusable barrier with phase numbers and flexible registration/deregistration | Can increase/decrease parties, separates **arrive** and **await**, customizable `onAdvance` |
| `CountDownLatch.await()` | Waits for a shared event | No multi-phase registration relationship and does not require each worker to hold a party |
| `Future.get()` | Waits for the result of a single task | Does not automatically synchronize workers at multiple points across multiple rounds |
| `CompletableFuture.allOf` | Waits for a set of Futures to complete | Can model a batch of tasks, but does not directly replace a multi-round barrier state machine |
| `Thread.join()` | Waits for a thread to finish | Does not reuse the same thread as a continuous worker across multiple phases |

**Phaser is not a "new replacement version of CyclicBarrier".** Both APIs remain valid; choose based on whether the number of participants is fixed or needs to change, as well as needs for observing phases, timeouts, termination, and complexity.

## 2. Vocabulary: party, arrival, phase, await, and termination

To avoid confusion, distinguish these five concepts.

**Party:** a registered **logical participant**. `new Phaser(3)` has three registered parties. Phaser **does not store which thread identity** corresponds to which party; that is the program's responsibility.

**Arrival:** a party signaling that **it has finished its part of the current phase** via `arrive()`, `arriveAndAwaitAdvance()`, or `arriveAndDeregister()`. Each party may **arrive only once per phase**. Calling it multiple times is a usage error and may not be detected immediately.

**Phase:** the current synchronization generation. A new phaser starts at phase `0`. When all registered parties for that phase arrive, the phaser advances to `1`; then to `2`…; in theory, the phase number can wrap around after `Integer.MAX_VALUE`.

**Await:** waiting for the phase to change, or returning sooner if the phaser has already advanced. `awaitAdvance(phase)` waits until a **specific phase value** is no longer the current phase. An observing thread **does not have to be a registered party** if it only calls await.

**Termination:** the ended state of the barrier. A terminated phaser cannot continue normal synchronization rounds; synchronization methods return a **negative phase value**, commonly used as a stop signal. `forceTermination()` helps release waiters in error or shutdown scenarios.

### 2.1. Easy-to-visualize internal state

```text
New Phaser: phase=0, registered=3, arrived=0, unarrived=3

Worker A arrives:
  phase=0, registered=3, arrived=1, unarrived=2

Worker B arrives:
  phase=0, registered=3, arrived=2, unarrived=1

Worker C arrives:
  phase=0, registered=3, arrived=3, unarrived=0
  -> onAdvance(0,3)
  -> phase=1, registered=3, arrived=0, unarrived=3
```

The diagram describes a **logical model**, not necessarily a sequence of snapshots observed atomically by a monitoring thread. `getRegisteredParties()`, `getArrivedParties()`, and `getUnarrivedParties()` return information that **can change immediately**; do not use these numbers in place of synchronization operations themselves.

### 2.2. Phaser does not bind a party to a Thread object

This is an easily overlooked point. `Phaser` manages **counters**, not a list of thread identities. One thread can represent one party, or a coordinator can manage multiple parties according to an application protocol; however, if you do not track ownership yourself, calling `arrive` twice in one phase can break the barrier.

Therefore, in real programs:

- Register a number of parties **matching the participants that will report arrivals**.
- Clearly define that **each worker must arrive exactly once per phase**.
- A departing worker must use `arriveAndDeregister` at the right time.
- When an exception occurs, do not blindly "arrive extra to be safe"; use a failure coordinator and `forceTermination` if the whole group cannot safely continue.
- Do not let an unregistered thread call arrival on its own; an observer should only await/monitor.

## 3. APIs to know

| API | Meaning | Does it wait? |
| --- | --- | --- |
| `new Phaser()` | Creates a phaser at phase 0, initially **0 parties** | No |
| `new Phaser(n)` | Creates with `n` registered, unarrived parties | No |
| `register()` | Adds one party | May wait if a phase advance is in progress, depending on implementation |
| `bulkRegister(n)` | Registers `n` additional parties | May wait in some cases |
| `arrive()` | Records one arrival, returns the phase of the arrival | **Does not wait for other parties** |
| `arriveAndAwaitAdvance()` | Arrives and waits for the phase to advance | **May wait** |
| `arriveAndDeregister()` | Arrives and deregisters the party | **Does not wait for other parties** |
| `awaitAdvance(phase)` | Waits for the phase to change from a known value | May wait, **uninterruptible** in the sense of not throwing `InterruptedException` |
| `awaitAdvanceInterruptibly(phase)` | Waits for the phase to change, may throw `InterruptedException` | Yes |
| `awaitAdvanceInterruptibly(phase,timeout,unit)` | Waits with a timeout | Yes, reports `TimeoutException` on timeout |
| `getPhase()` | Observes the current phase | No |
| `getRegisteredParties()` | Snapshot of registered parties | No |
| `getArrivedParties()` | Snapshot of parties arrived in the current phase | No |
| `getUnarrivedParties()` | Snapshot of parties yet to arrive in the current phase | No |
| `isTerminated()` | Whether the phaser has terminated | No |
| `forceTermination()` | Requests termination and releases waiters | No |
| `onAdvance(phase,registeredParties)` | Hook when all arrivals are reached; can control termination | Executes on the advance path |

**Be careful:** `arriveAndAwaitAdvance()` **does not accept a timeout**. If you need interrupt/timeout support, use the pattern `int phase = phaser.arrive(); phaser.awaitAdvanceInterruptibly(phase, timeout, unit);`. These two operations **must not be accompanied by a second arrive** for the same phase.

## 4. Main example: three workers going through three stages

Create `PhaserMultiStageDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserMultiStageDemo {
  public static void main(String[] args) throws Exception {
    int workers=3, stages=3;
    Phaser barrier=new Phaser(workers);
    int[][] values=new int[stages][workers];
    ExecutorService pool=Executors.newFixedThreadPool(workers);
    try {
      @SuppressWarnings("unchecked")
      Future<Void>[] futures=(Future<Void>[])new Future<?>[workers];
      for(int worker=0;worker<workers;worker++){
        final int id=worker;
        futures[worker]=pool.submit(()->{
          for(int stage=0;stage<stages;stage++){
            values[stage][id]=(stage+1)*(id+1);
            int next=barrier.arriveAndAwaitAdvance();
            if(next<0)throw new IllegalStateException("Unexpected termination");
          }
          barrier.arriveAndDeregister();
          return null;
        });
      }
      for(Future<Void> future:futures)future.get(5,TimeUnit.SECONDS);
      for(int stage=0;stage<stages;stage++){
        int sum=0;for(int number:values[stage])sum+=number;
        System.out.println("stage"+stage+"-sum="+sum);
      }
      System.out.println("terminated="+barrier.isTerminated());
    }finally{
      barrier.forceTermination();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

Run with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all PhaserMultiStageDemo.java
java PhaserMultiStageDemo
```

**Verified stdout:**

```text
stage0-sum=6
stage1-sum=12
stage2-sum=18
terminated=true
```

### 4.1. Reading the program phase by phase

- There are **3 workers**, so `new Phaser(3)` registers three parties from the start.
- Each worker `id` writes data to its own element `values[stage][id]`, avoiding two threads writing to the same slot.
- After writing each stage, the worker calls `arriveAndAwaitAdvance()`, **never starting the next stage prematurely** before all three arrivals occur.
- The starting phase is 0. Completing the first round moves to phase 1; completing the second round moves to phase 2; the final round moves to phase 3.
- After three rounds, each worker calls `arriveAndDeregister()` in the next phase to leave the group.
- When the last party deregisters, the default `onAdvance` is triggered with registered parties equal to 0 and **terminates** the phaser.
- Main calls `Future.get(5,SECONDS)` from the coordinator thread, confirming all tasks have completed before reading the array.
- `finally` uses `forceTermination` to avoid leaving waiters blocked if an exception occurs, then shuts down the executor.

### 4.2. Why not print results inside each worker?

Thread execution order **is not guaranteed by Java**. If each worker called `System.out.println` at the end of a stage, the line order could change even when the algorithm is correct. The example prints only from main **after the futures succeed**, so stdout is deterministic.

### 4.3. What if a worker throws an exception mid-way?

Suppose two workers have called `arriveAndAwaitAdvance()` but the third worker fails **before arriving**. Without recovery, both could wait indefinitely. The coordinator's `finally` calling `forceTermination()` is one layer of protection, but if main is waiting on a Future in sequence without a timeout, main could also get stuck.

In production, a **failure supervisor** is needed: when any worker fails, notify the coordinator and **forceTerminate** the group immediately, complete/fail the promises, and clean up resources. Use deadlines for coordinator-level waits and do not treat a barrier as transaction/rollback.

## 5. The coordinator can also be a registered party

When the main thread needs to decide stage transitions itself or publish results at the exact right moment, you can register the coordinator as the first party:

```java
Phaser phaser = new Phaser(1); // Main/coordinator
phaser.bulkRegister(workerCount); // Workers that will participate
```

This is a snippet; `workerCount` must be declared and valid. Both the workers and the coordinator must arrive at every stage. If main **only wants to observe**, do not register main and then forget to arrive — doing so will leave all workers waiting.

### 5.1. Runnable example: coordinator participating in two stages

Create `PhaserCoordinatorDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserCoordinatorDemo {
  public static void main(String[] args)throws Exception{
    Phaser barrier=new Phaser(1); // coordinator is one party
    barrier.bulkRegister(2);
    int[][] produced=new int[2][2];
    ExecutorService workers=Executors.newFixedThreadPool(2);
    try{
      Future<?>[] futures=new Future<?>[2];
      for(int w=0;w<2;w++){
        final int id=w;
        futures[w]=workers.submit(()->{
          for(int stage=0;stage<2;stage++){
            produced[stage][id]=10*stage+id+1;
            if(barrier.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
          }
          barrier.arriveAndDeregister();
        });
      }
      for(int stage=0;stage<2;stage++){
        if(barrier.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
      }
      for(Future<?> future:futures)future.get(5,TimeUnit.SECONDS);
      System.out.println("stage0-sum="+(produced[0][0]+produced[0][1]));
      System.out.println("stage1-sum="+(produced[1][0]+produced[1][1]));
      System.out.println("coordinator-only="+(barrier.getRegisteredParties()==1));
      barrier.arriveAndDeregister();
      System.out.println("terminated="+barrier.isTerminated());
    }finally{
      barrier.forceTermination();
      workers.shutdownNow();
      workers.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserCoordinatorDemo.java
java PhaserCoordinatorDemo
```

**Verified stdout:**

```text
stage0-sum=3
stage1-sum=23
coordinator-only=true
terminated=true
```

Two workers write values 1, 2 at stage 0 and 11, 12 at stage 1; main participates in both barriers without modifying the array. After the two worker tasks leave, only one party remains — the coordinator. When the coordinator calls `arriveAndDeregister`, registered parties drop to 0 and the phaser terminates.

**Important design point:** a coordinator is a party, **different** from an observer. If you register the coordinator just to "track progress" without calling arrival, the entire phase will stall. If you only need to wait for a phase transition without being a member, use `awaitAdvance` as shown later.

## 6. Dynamically registering/deregistering parties between stages

Unlike a barrier with a fixed number of members, `Phaser` supports:

- `register()` adds **one** party.
- `bulkRegister(n)` adds **n** parties.
- `arriveAndDeregister()` reports arrival at the barrier and **leaves the group**.
- `getRegisteredParties()` observes the current number of members.

**Dynamic does not mean arbitrary.** If you register a newcomer after some workers have already arrived, the unarrived count of the current phase can change. Your design should clearly specify **points for admitting/removing participants** so you do not accidentally force an almost-finished phase to wait for a task not yet submitted.

A clean approach is having the **coordinator orchestrate between two stages**, registering new workers after old workers have departed and the previous phase has completed.

### 6.1. Runnable example: two workers participating alternately across two phases

Create `PhaserDynamicPartiesDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserDynamicPartiesDemo {
  public static void main(String[] args)throws Exception{
    Phaser phaser=new Phaser(1);
    ExecutorService workers=Executors.newSingleThreadExecutor();
    try{
      phaser.register();
      Future<?> first=workers.submit(()->{
        if(phaser.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
        phaser.arriveAndDeregister();
      });
      phaser.arriveAndAwaitAdvance();
      first.get(5,TimeUnit.SECONDS);
      System.out.println("phase-after-first="+phaser.getPhase());
      System.out.println("parties-after-first="+phaser.getRegisteredParties());
      phaser.register();
      Future<?> second=workers.submit(()->{
        if(phaser.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
        phaser.arriveAndDeregister();
      });
      phaser.arriveAndAwaitAdvance();
      second.get(5,TimeUnit.SECONDS);
      System.out.println("phase-after-second="+phaser.getPhase());
      System.out.println("parties-after-second="+phaser.getRegisteredParties());
      phaser.arriveAndDeregister();
      System.out.println("terminated="+phaser.isTerminated());
    }finally{
      phaser.forceTermination();
      workers.shutdownNow();
      workers.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserDynamicPartiesDemo.java
java PhaserDynamicPartiesDemo
```

**Verified stdout:**

```text
phase-after-first=1
parties-after-first=1
phase-after-second=2
parties-after-second=1
terminated=true
```

Flow:

1. The phaser starts with the coordinator (1 party).
2. The coordinator calls `register()` to add the first worker → 2 parties.
3. The first worker and the coordinator both arrive → phase 0 advances to phase 1.
4. The first worker calls `arriveAndDeregister()` in phase 1 and finishes; only the coordinator remains.
5. The coordinator **waits for the first Future to complete** before registering the second worker → avoiding any race with the first worker still being a party.
6. The coordinator + second worker both arrive → phase 1 becomes phase 2.
7. The second worker deregisters; the coordinator remains registered, then also deregisters → termination.

**Why does using a single-thread executor still work fine?** The two worker tasks **do not have to wait simultaneously**: the first task finishes before the second task is submitted. The number of worker threads is sufficient for the parties actually waiting at any one time (the coordinator runs on main). In a pipeline running multiple workers concurrently, a pool that is too small can cause starvation as warned later.

### 6.2. Register before submitting or self-register inside the worker?

Both styles can be valid, depending on who owns the party. However, for a new batch, it is usually easiest to control as follows:

1. The coordinator knows the exact number of workers and calls `bulkRegister(n)`.
2. The coordinator submits all `n` tasks to an executor with the capacity to run them.
3. Each task takes ownership of one party and calls arrive according to contract.
4. After finishing all stages it needs to participate in, it calls `arriveAndDeregister()`.
5. If submission fails after registration, the coordinator must **handle the registered party that has no worker** — possibly via `forceTermination`/failing the whole phase; never leave the barrier waiting forever.

### 6.3. When to leave the group

`arriveAndDeregister()` **both counts as an arrival in the current phase and reduces the number of parties required in subsequent phases**. It **does not wait** for the remaining parties.

If a worker wants to leave the group yet still **wait for the phase it just exited to complete**, the JavaDoc pattern is:

```java
int oldPhase = phaser.arriveAndDeregister();
int nextPhase = phaser.awaitAdvance(oldPhase);
```

This is a snippet; `phaser` is already declared and the worker still holds a valid registration immediately before `arriveAndDeregister`. Do not call `arrive()` again afterward in the same phase. If no parties remain, the phaser may terminate and `nextPhase` will be negative.

## 7. Separating arrival and waiting: an observer that is not a party

`arrive()` **does not wait** for the phase to advance. It returns **the phase to which the arrival just applied**.

`awaitAdvance(phase)` **does not count an arrival itself**. It only waits until the phase **differs** from the passed value — or returns immediately if the phase has already changed or terminated. This makes it possible to have an **observer that only wants progress notifications** without increasing the registered party count.

### 7.1. Runnable example: two workers only arrive, main observes

Create `PhaserObserverDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserObserverDemo {
  public static void main(String[] args)throws Exception{
    Phaser phaser=new Phaser(2);
    ExecutorService workers=Executors.newFixedThreadPool(2);
    try{
      Future<Integer> a=workers.submit(phaser::arrive);
      Future<Integer> b=workers.submit(phaser::arrive);
      int phase=phaser.awaitAdvanceInterruptibly(0,5,TimeUnit.SECONDS);
      System.out.println("arrival-a="+a.get(5,TimeUnit.SECONDS));
      System.out.println("arrival-b="+b.get(5,TimeUnit.SECONDS));
      System.out.println("observed-phase="+phase);
      System.out.println("still-registered="+phaser.getRegisteredParties());
      phaser.forceTermination();
      System.out.println("terminated="+phaser.isTerminated());
    }finally{
      phaser.forceTermination();
      workers.shutdownNow();
      workers.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserObserverDemo.java
java PhaserObserverDemo
```

**Verified stdout:**

```text
arrival-a=0
arrival-b=0
observed-phase=1
still-registered=2
terminated=true
```

Because both workers call `arrive` in **phase 0**, both receive the old phase 0. Main is **not registered**, and only waits via `awaitAdvanceInterruptibly(0,5,SECONDS)`; once both have arrived, it sees phase 1.

**Specifically:** after calling `arrive()` without deregistering, the parties remain registered. In the example, no workers continue to phase 1, so the coordinator calls `forceTermination()` to finish. If you simply forgot to clean up and kept waiting on phase 1, nobody would arrive and the observer could wait forever.

### 7.2. The race between getPhase and awaitAdvance

An observer might do:

```java
int phase = phaser.getPhase();
// ... another worker has already completed the phase here ...
int next = phaser.awaitAdvance(phase);
```

This is a snippet, not a standalone program. If the phase already advanced before the `awaitAdvance` call, the method **returns immediately** because the current phase is no longer equal to the passed phase — this behavior is designed to avoid the classic "check-then-wait" missed-signal problem.

**However:** if an observer skips past multiple phases too quickly, the return value reflects the state at observation time; it should not be treated as a complete event log of every phase transition. If you need to record every stage event, the application must maintain its own logging/queue/sequence.

### 7.3. Unregistered observers must not arrive

An observer only has the right to wait and read state. `Phaser` does not manage party identities, so the API might **not immediately detect** an unregistered thread calling `arrive`. Enforce this rule at the design layer rather than relying on a runtime exception for protection.

## 8. Timeouts: you must have a plan to release the whole group

A major risk in multi-stage execution is a worker stopping due to an error while other workers wait forever. Phaser **does not automatically count a crashed worker as an arrival**.

If you need a timeout:

```java
int phase = phaser.arrive();
try {
    phaser.awaitAdvanceInterruptibly(phase, 5, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    phaser.forceTermination();
    // Fail the workflow and clean up tasks; do not treat the phase as successful.
}
```

This is a snippet; imports and `InterruptedException` handling are required. **Important:** `arrive()` has already counted one arrival. If the timeout expires, you **must not "fix" it by calling arrive a second time** in the same phase. A timeout/interrupt on `awaitAdvanceInterruptibly` **does not automatically update or terminate the phaser**; you must decide the recovery, usually failing the entire barrier.

### 8.1. Runnable example: missing one party then forceTermination

Create `PhaserTimeoutRecoveryDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserTimeoutRecoveryDemo {
  public static void main(String[] args)throws Exception{
    Phaser phaser=new Phaser(2);
    int phase=phaser.arrive();
    boolean timeout=false;
    try{
      phaser.awaitAdvanceInterruptibly(phase,20,TimeUnit.MILLISECONDS);
    }catch(TimeoutException ex){timeout=true;}
    System.out.println("timeout="+timeout);
    System.out.println("phase-before="+phaser.getPhase());
    System.out.println("unarrived-before="+phaser.getUnarrivedParties());
    phaser.forceTermination();
    System.out.println("terminated="+phaser.isTerminated());
    System.out.println("negative-after="+(phaser.awaitAdvance(phase)<0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserTimeoutRecoveryDemo.java
java PhaserTimeoutRecoveryDemo
```

**Verified stdout:**

```text
timeout=true
phase-before=0
unarrived-before=1
terminated=true
negative-after=true
```

The example has **two registered parties** but only one arrival. The other party is simulated as a participant that never arrives; therefore `awaitAdvanceInterruptibly` cannot possibly receive a phase advance within 20 ms.

After timeout, `getUnarrivedParties()==1`; the Phaser **has not terminated on its own**. Calling `forceTermination` signals workflow failure and releases any other waiters. Calling `awaitAdvance` after termination returns a negative value.

### 8.2. Interruption is not the same as timeout

- `awaitAdvanceInterruptibly(phase)` can throw `InterruptedException`.
- The timed overload can throw **both** `InterruptedException` and `TimeoutException`.
- `awaitAdvance(phase)` and `arriveAndAwaitAdvance()` **do not respond to interrupts by throwing `InterruptedException`**; `shutdownNow()` alone is not enough to unblock a group of workers waiting at the barrier.
- After a wait exception, Phaser's party/phase state **is not automatically adjusted**.
- `InterruptedException` should be handled at an appropriate boundary, usually restoring `Thread.currentThread().interrupt()` if not propagating; and triggering the failure coordinator when the phase cannot continue.

**Never blindly continue to the next stage if waiting at the barrier times out.** Other workers may not have finished producing the data needed by the next stage.

### 8.3. Why doesn't a timeout drop registration?

A party that arrived in phase 0 remains a **registered party** for subsequent phases unless it deregisters. A timeout only concerns the thread waiting for the phase advance; it is not a command to cancel registration. Good handling usually **terminates the workflow** when a stage cannot complete within the deadline, rather than adjusting unarrived counts to fake success.

## 9. One worker fails: signaling all waiting sides

In a synchronized pipeline, one participant's error can block all the rest. Therefore a task can use:

```java
try {
    doStage();
    phaser.arriveAndAwaitAdvance();
} catch (RuntimeException failure) {
    phaser.forceTermination();
    throw failure;
}
```

This is a snippet; `doStage` and `phaser` must be defined. The goal is to **notify the whole group** when an error prevents the workflow from completing, without waiting for the coordinator's timeout to expire.

### 9.1. Runnable example: one task throws an exception, waiter is woken up

Create `PhaserFailureRecoveryDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserFailureRecoveryDemo {
  public static void main(String[] args)throws Exception{
    Phaser phaser=new Phaser(2);
    ExecutorService pool=Executors.newFixedThreadPool(2);
    try{
      Future<?> failing=pool.submit((Runnable)()->{
        try{
          throw new IllegalStateException("invalid data");
        }finally{phaser.forceTermination();}
      });
      Future<Boolean> waiting=pool.submit(()->phaser.arriveAndAwaitAdvance()<0);
      boolean errorSeen=false;
      try{failing.get(5,TimeUnit.SECONDS);}
      catch(ExecutionException ex){errorSeen=ex.getCause() instanceof IllegalStateException;}
      System.out.println("error-seen="+errorSeen);
      System.out.println("waiter-released="+waiting.get(5,TimeUnit.SECONDS));
      System.out.println("terminated="+phaser.isTerminated());
    }finally{
      phaser.forceTermination();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserFailureRecoveryDemo.java
java PhaserFailureRecoveryDemo
```

**Verified stdout:**

```text
error-seen=true
waiter-released=true
terminated=true
```

One task fails and calls `forceTermination` in `finally`; main catches the exact cause `IllegalStateException` via `ExecutionException.getCause()`. The remaining task, whether already waiting or starting to wait after termination, receives a **negative phase value** and does not hang.

**Important behavior:** `forceTermination` is a **barrier termination signal**; it does not automatically cancel all Futures, stop CPU jobs, roll back data, or return a valid result. You must combine it with task and executor cancellation/release policies.

### 9.2. Do not blindly deregister in finally

An error-prone pattern:

```java
try {
    phaser.arriveAndAwaitAdvance();
} finally {
    phaser.arriveAndDeregister();
}
```

This is a snippet that should not be used mechanically. The `arriveAndAwaitAdvance` call may have already arrived in this phase, but due to termination/exception logic in the application, a subsequent `arriveAndDeregister` **could apply to a different phase or become a duplicate arrival** if state is not coordinated.

Explicitly track the party's state and the phase it owns; deregister **exactly once** in a valid phase. When the entire workflow has failed, `forceTermination` is usually safer than forcing every thread to "arrive extra" to open the barrier.

## 10. onAdvance: executing an action when a phase completes

Whenever enough arrivals occur, Phaser calls:

```java
protected boolean onAdvance(int phase, int registeredParties);
```

This method is invoked by **the party triggering the phase advance**. It receives the phase just completed (before incrementing) and the number of registered parties, and can perform a very brief action such as incrementing metrics or deciding to stop after a fixed number of phases.

**Return value:**

- `false`: continue to the next phase.
- `true`: terminate the Phaser; waiters receive a negative phase signal.

The default `onAdvance` terminates when registered parties become 0 due to deregistration. Overriding it can change this policy (for example, stopping after three phases even while workers remain registered).

### 10.1. Runnable example: auto-stopping after three stages

Create `PhaserOnAdvanceDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class PhaserOnAdvanceDemo {
  public static void main(String[] args)throws Exception{
    AtomicInteger calls=new AtomicInteger();
    Phaser phaser=new Phaser(2){
      @Override protected boolean onAdvance(int phase,int registeredParties){
        calls.incrementAndGet();
        return phase>=2 || registeredParties==0;
      }
    };
    ExecutorService pool=Executors.newFixedThreadPool(2);
    int[][] output=new int[3][2];
    try{
      Future<?>[] futures=new Future<?>[2];
      for(int worker=0;worker<2;worker++){
        final int id=worker;
        futures[worker]=pool.submit(()->{
          for(int stage=0;stage<3;stage++){
            output[stage][id]=(stage+1)*(id+1);
            int next=phaser.arriveAndAwaitAdvance();
            if(stage<2&&next<0)throw new IllegalStateException("Early termination");
          }
        });
      }
      for(Future<?> future:futures)future.get(5,TimeUnit.SECONDS);
      int sum=0;for(int[] line:output)for(int number:line)sum+=number;
      System.out.println("on-advance-calls="+calls.get());
      System.out.println("sum="+sum);
      System.out.println("terminated="+phaser.isTerminated());
    }finally{
      phaser.forceTermination();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserOnAdvanceDemo.java
java PhaserOnAdvanceDemo
```

**Verified stdout:**

```text
on-advance-calls=3
sum=18
terminated=true
```

At phases 0 and 1, `onAdvance` returns false; when phase 2 completes, it returns true. There are exactly **three hook invocations**. On the final phase, `arriveAndAwaitAdvance` may return a **negative value** due to termination; the demo only treats a negative phase as an error **before the final stage**.

**Important note:** once a phaser terminates, `getPhase()` is negative. Do not rely on `getPhase()==3` to prove three phases ran. Use output data, hook call counts, or application-maintained state.

### 10.2. Should onAdvance wait on I/O or another participant?

No. This hook runs **on the path that lets waiters proceed to the next phase**. If it:

- Waits for a worker currently blocked at the barrier itself.
- Calls `awaitAdvance` for the very phase the hook is responsible for completing.
- Makes a slow JDBC/HTTP request.
- Holds a lock that other workers need to release a resource.
- Submits a task to a pool and blocks waiting for it when the pool has no free workers.

...you can cause a deadlock or severe tail latency.

**Keep `onAdvance` short**: update bounded state/metrics, decide whether to terminate, and return. If complex work must run between stages, model it as **a separate party/coordinator** or an explicit processing step outside the hook. Per JavaDoc, the effects of calling arrival/registration/waiting methods on the same phaser **inside `onAdvance` are unspecified**; avoid doing so.

## 11. Cross-dependent pipeline: proving data from the previous phase is ready

The most practical problem is worker B needing data just produced by worker A in the previous phase. When used properly, Phaser provides **memory consistency effects**: actions prior to a phase arrival **happen-before** the phase advance and subsequent actions after the advance.

This goes beyond merely having the right count. It ensures workers can observe results from the previous phase **after the barrier completes**, provided other reads/writes are properly structured.

### 11.1. Runnable example: each worker reads the neighboring worker's data

Create `PhaserPipelineDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.*;
public class PhaserPipelineDemo {
  public static void main(String[] args)throws Exception{
    Phaser phaser=new Phaser(3);
    int[] produced=new int[3],combined=new int[3];
    ExecutorService pool=Executors.newFixedThreadPool(3);
    try{
      Future<?>[] futures=new Future<?>[3];
      for(int worker=0;worker<3;worker++){
        final int id=worker;
        futures[worker]=pool.submit(()->{
          produced[id]=(id+1)*10;
          if(phaser.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
          combined[id]=produced[id]+produced[(id+1)%produced.length];
          if(phaser.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
          phaser.arriveAndDeregister();
        });
      }
      for(Future<?> future:futures)future.get(5,TimeUnit.SECONDS);
      System.out.println("produced="+Arrays.toString(produced));
      System.out.println("combined="+Arrays.toString(combined));
      System.out.println("terminated="+phaser.isTerminated());
    }finally{
      phaser.forceTermination();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserPipelineDemo.java
java PhaserPipelineDemo
```

**Verified stdout:**

```text
produced=[10, 20, 30]
combined=[30, 50, 40]
terminated=true
```

Data flow:

- **Phase 0:** worker 0 writes 10, worker 1 writes 20, worker 2 writes 30 into three disjoint slots.
- **Barrier 0→1:** only after all three finish writing does each worker read another worker's `produced`.
- **Phase 1:** worker 0 computes 10+20=30; worker 1 computes 20+30=50; worker 2 computes 30+10=40.
- **Barrier 1→2:** all of `combined` is complete and ready for the next part to use.
- **Leaving the group:** workers deregister, and main reads the output after all futures complete.

**Why not just use `volatile` on the array?** In Java, `volatile int[]` only guarantees visibility for the **reference**, not synchronization of all array elements without a protocol. Here, the **phaser barrier** provides the happens-before relationship across phases; each worker also owns its own disjoint slot.

### 11.2. A barrier cannot fix a data race within the same stage

If worker 0 and worker 1 **both update `produced[0]++`** in phase 0, the barrier at the end of the stage **does not make the two increments atomic**. You still get a lost update because the race occurs **before** the barrier.

Partition data, use immutable partial results, or use appropriate atomic/lock mechanisms for data that must be shared. Phaser only coordinates **boundaries between stages**; it does not automatically make logic inside a stage thread-safe.

## 12. Tiered Phasers: multiple subgroups, one global barrier

With a very large number of parties, a single Phaser can experience contention on its counters. Java supports **tiered phasers**: subgroups with their own Phaser linked to a parent phaser.

```text
                    Root Phaser
                   /           \
          Child Phaser A    Child Phaser B
             /      \          /       \
          A1         A2      B1         B2

A1 and A2 arrive at child A -> child A notifies parent
B1 and B2 arrive at child B -> child B notifies parent
Root reaches enough arrivals -> phase advances for the whole tree
```

Child phasers **automatically register with the parent** when they have members, and **automatically deregister from the parent** when members drop to 0. A child with **two** local parties represents only **one party** on the parent, reducing contention on the root. Tiering adds overhead and is not always faster.

### 12.1. Runnable example: two subgroups, four workers, two stages

Create `PhaserTieredDemo.java`:

```java
import java.util.concurrent.*;
public class PhaserTieredDemo {
  public static void main(String[] args)throws Exception{
    Phaser parent=new Phaser();
    Phaser left=new Phaser(parent,2),right=new Phaser(parent,2);
    System.out.println("root-parties-initial="+parent.getRegisteredParties());
    ExecutorService pool=Executors.newFixedThreadPool(4);
    try{
      Future<?>[] futures=new Future<?>[4];
      for(int worker=0;worker<4;worker++){
        Phaser child=worker<2?left:right;
        futures[worker]=pool.submit(()->{
          for(int phase=0;phase<2;phase++){
            if(child.arriveAndAwaitAdvance()<0)throw new IllegalStateException("Terminated");
          }
          child.arriveAndDeregister();
        });
      }
      for(Future<?> future:futures)future.get(5,TimeUnit.SECONDS);
      System.out.println("workers-complete="+futures.length);
      System.out.println("root-parties-final="+parent.getRegisteredParties());
      System.out.println("root-terminated="+parent.isTerminated());
    }finally{
      parent.forceTermination();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all PhaserTieredDemo.java
java PhaserTieredDemo
```

**Verified stdout:**

```text
root-parties-initial=2
workers-complete=4
root-parties-final=0
root-terminated=true
```

**Explanation:**

- Root is created with **0 parties**, then the left child has 2 workers and the right child has 2 workers.
- When each child has nonzero registered parties, the parent is registered with **one party representing that child**.
- Root sees exactly **2 parties**, not 4.
- Both children must complete a stage before the root phase can advance.
- Each worker goes through two stages, then deregisters on its child.
- When each child runs out of members, it automatically unregisters from root. Root reaches 0 parties and terminates by default.

**Do not call `parent.register()` manually** for each worker in this model; child registration is already linked to the parent. If you do, root will wait for parties with nobody arriving and risk deadlock.

### 12.2. When is tiering worth using?

- There is a large number of participants, and measured contention exists on a single Phaser.
- The worker group has a natural structure by partitions/tenants/NUMA/work units.
- The system needs to reduce contention on the root and accepts multi-level coordination overhead.

**Do not apply this to 4 workers just because the example shows a tiered Phaser.** For small groups, a single Phaser is usually simple and fast enough. Benchmark before adding structural complexity.

## 13. Termination: default, custom, and forced

A Phaser can stop operating in three main ways:

**1. Default termination:** when the default `onAdvance` sees registered parties drop to 0 via `arriveAndDeregister` and a phase advance occurs.

**2. Custom termination:** overriding `onAdvance(phase, parties)` to return true when reaching max phases or a completion condition.

**3. Forceful termination:** `forceTermination()` from the coordinator on error, timeout, or shutdown.

### 13.1. Do not ignore negative values

When `isTerminated()==true`, wait/registration operations no longer behave as a normal reusable barrier. Many methods return a **negative** phase as a termination signal. For example:

```java
int next = phaser.arriveAndAwaitAdvance();
if (next < 0) {
    // Workflow terminated; do not treat stage as successful.
}
```

This is a snippet. Specifically, if you **intentionally terminate after the final phase via `onAdvance`**, a negative value on the last round can signify **successful completion**. Distinguish **intentional termination** from **error-induced `forceTermination`** in business state; `isTerminated()` alone does not record the cause.

### 13.2. forceTermination does not "reset" a Phaser

`forceTermination` **does not reset registrations to 0** and does not produce a clean Phaser for a new batch. Attempts to `register` after termination will not bring the Phaser back to an active state.

If a new workflow needs to run stages from scratch, create a **new Phaser instance** with new parties, or design the proper lifecycle from the beginning. Do not modify phase fields via reflection/`Unsafe` or rely on internal implementation behavior.

### 13.3. Does a Phaser starting with 0 parties auto-terminate?

`new Phaser()` creates phase 0 with **0 parties** and has not automatically undergone a phase advance. It is useful when workers register later. Default termination normally happens when **deregistration reduces parties to 0** and the phaser advances. Thus "having nobody right at creation" and "just deregistered the last party" are **two different lifecycle situations**.

## 14. Deadlock warning: more parties than runnable worker threads

An especially common bug:

```text
Phaser registered parties = 3
ExecutorService fixed thread pool = 2

Submit Task A -> runs -> arriveAndAwaitAdvance() -> BLOCKED
Submit Task B -> runs -> arriveAndAwaitAdvance() -> BLOCKED
Submit Task C -> queued, no free thread

Phase cannot advance: C has not arrived.
C cannot run: A and B are holding both threads.
```

**This is a thread-pool starvation deadlock caused by configuration and dependencies**, not a Phaser bug. Adding timeouts or `shutdownNow` does not fix the design by itself, especially since `arriveAndAwaitAdvance` does not throw `InterruptedException`.

### 14.1. Guidelines for choosing the number of worker threads

- If each registered party is a blocking task needing a thread to reach the barrier, there must be **enough capacity** for all parties to reach the barrier.
- If the coordinator is registered as a party, remember **the coordinator must also arrive**.
- If tasks are split into batches, do not let a later batch contain a required party while an earlier batch blocks and holds the entire executor.
- With shared thread pools, another subsystem may consume threads; use isolation/bounded submission when needed.
- If there is heavy I/O waiting, consider asynchronous models or virtual threads on supported versions, while still avoiding dependency cycles, quotas, and resource exhaustion.
- When using `ForkJoinPool`, understand blocking and pool parallelism; JavaDoc notes progress is guaranteed if parallelism accommodates the parties that may block concurrently. Do not assume work stealing automatically unblocks every wait.

**There is no universal "threads = parties" formula**: parties are logical participants, the main thread can be a party, tasks can arrive without waiting, or the same thread can represent multiple parties when designed properly. What matters is that **every required arrival has a viable execution path**.

### 14.2. Deadlock due to a shared lock

One worker holds lock L and waits at the barrier; the other worker needs lock L to finish the stage before arriving. Even with 100 threads in the pool, that is still a **wait-for cycle**.

Fix this by **not holding locks needed by other parties while calling the barrier**; keep critical sections short and release locks before waiting. Phaser only solves waiting for "enough arrivals"; it does not fix improper lock ownership.

### 14.3. Deadlock because the coordinator forgot to arrive

A `Phaser(1)` has a registered coordinator. If the coordinator calls `Future.get()` waiting on workers while workers are waiting for the coordinator party itself to arrive, the system has a wait cycle:

```text
Coordinator -> Future workers done
Workers -> Phaser phase advance
Phaser -> Coordinator must arrive
Coordinator -> waits for workers done so does not arrive
```

**Fix:** the coordinator must arrive at the appropriate stage **before waiting** for Futures to complete. Or if the coordinator is only observing, **do not register it as a party**; use `awaitAdvance(phase)`.

## 15. Memory consistency and data correctness across phases

`Phaser` JavaDoc states:

- Actions prior to any form of `arrive` **happen-before** the corresponding phase advance and `onAdvance` action (if any).
- Those actions, via the phase advance, **happen-before** actions after the phase advance.

This allows designing clean **produce → barrier → consume** chains without manually making every array element `volatile`.

**However, conditions must hold:**

1. Producers **finish writing** before arriving.
2. Consumers **only read the previous stage's data** after a successful phase advance.
3. No other producer concurrently modifies that data while it is being read, unless another synchronization mechanism is used.
4. Each worker arrives exactly once; do not trigger false barrier advances via double-arrival.
5. If terminated due to error/timeout, consumers must not treat it as a successful phase.
6. If workers have side effects outside the JVM (DB/network), Phaser does not replace transactions/acknowledgements.

### 15.1. What happens if a worker reads too early?

If worker A has written to `produced[0]` without arriving yet, and worker B reads `produced[0]` before the barrier opens, you can get a data race or read phase-inconsistent state. Simply place `arriveAndAwaitAdvance` at the end of each stage **and before any dependent reads** in the next stage, as in the pipeline demo.

### 15.2. Correctness does not depend on worker completion order

Phaser makes no guarantee about which worker wakes up first. Results must rely on **data and phase ordering**, not scheduler ordering. If downstream ordered output is needed, collect into an array by index and publish from the coordinator after the barrier.

## 16. Programming with errors, cancellation, and shutdown

A production workflow needs **its own state** such as `RUNNING / CANCELLING / FAILED / COMPLETED`. Phaser only knows registered counts, arrivals, and termination; it **does not record error causes** and does not roll back.

### 16.1. Safe coordinator pattern

1. Create the Phaser and register parties before starting stages, following an ownership policy.
2. Create an `ExecutorService` with proper capacity and bounded submissions.
3. When a worker succeeds, it arrives exactly once for the current phase.
4. When a worker fails, record the cause, call `forceTermination`, and fail the job.
5. The coordinator does not wait indefinitely; use deadlines with `Future` or interruptible timed waits.
6. When the coordinator observes a negative phase, inspect state/error reason before deciding the outcome.
7. Clean up resources in the right order: terminate the barrier to unblock waiters; request worker stop; collect Futures within a deadline; shut down the executor.
8. Do not reuse a terminated Phaser for a new job.
9. Do not publish partial output when a stage has a worker failure.
10. Do not log sensitive payloads or create unbounded task queues.

### 16.2. Why isn't shutdownNow before forceTermination enough?

`shutdownNow` typically interrupts worker threads. However, `arriveAndAwaitAdvance` and `awaitAdvance` **are not interruptible waits in the sense of throwing `InterruptedException`**, so interrupting alone does not necessarily wake them.

**Better cleanup pattern:** first call `phaser.forceTermination()`, then request executor shutdown/cancellation per policy and wait with a deadline. Even then, if a worker is blocked on external I/O, Phaser termination **does not automatically cancel that socket/database operation**; component-level cleanup is still needed.

### 16.3. Do not deregister after already arriving in the same phase

If a task has called `arrive()` for phase 0 and is waiting on `awaitAdvance(0)`, calling `arriveAndDeregister()` in phase 0 from another code path could **count an extra arrival** erroneously. Clearly manage the party's state, and do not call deregister in `finally` as an unconditional "always do this" pattern without checking the current phase.

In a batch that can no longer make progress, **`forceTermination`** is a clearer way to signal "whole job failed" instead of trying to pad arrivals to unblock waiters.

## 17. Monitoring without turning metrics into synchronization

A `Phaser` provides monitoring methods:

| Method | How to read properly |
| --- | --- |
| `getPhase()` | Current phase number; may be negative if terminated |
| `getRegisteredParties()` | Number of registered parties **at the moment of observation** |
| `getArrivedParties()` | Number of parties arrived in the current phase |
| `getUnarrivedParties()` | Number of parties unarrived in the current phase |
| `isTerminated()` | Whether the Phaser has terminated |
| `toString()` | Snapshot for debugging, not a serialization contract |

These values can change immediately as workers arrive or leave. **Do not use**:

```java
while (phaser.getUnarrivedParties() > 0) {
    // Busy-spin or rely on snapshot to decide starting the next stage.
}
```

This is an **anti-pattern snippet**. Busy-spinning can burn CPU without giving the memory semantics you need; snapshots do not replace `awaitAdvance`/barrier operations.

Instead, use `arriveAndAwaitAdvance` or `awaitAdvanceInterruptibly`, and use counters only for **observation, bounded logging, or metrics**.

### 17.1. Metrics to collect in a service

- Number of active jobs, active parties, and completed phases.
- Phase duration, stage P95/P99 latency.
- Number of worker failures, forced terminations, timeouts, and interrupts.
- Number of jobs waiting unusually long at a barrier.
- Thread pool active count, queue length/rejections, and task age.
- Job-level deadlines, retry counts, and outputs published only after success.
- Rate of dynamic register/deregister.
- With tiered Phasers, contention/throughput before and after tiering.

**Do not log on every arrival under high load** if the appender blocks or skews benchmarks.

## 18. Does Phaser work well with ForkJoinPool and virtual threads?

`Phaser` works with many kinds of threads and executors. What matters is understanding the **blocking-wait model and participant count**.

### 18.1. ForkJoinPool

If workers in a `ForkJoinPool` wait at a Phaser, ensure the pool has enough capacity to run the unarrived parties. Java documentation states progress is guaranteed when parallelism accommodates the number of parties that can be blocked simultaneously. Work stealing/compensation can help in some situations, but **must not be relied upon to break deadlocks caused by logical cycles**.

For CPU-bound Fork/Join workloads, it is best to design independent subtasks and use `fork/join` appropriately. Phaser is useful when there genuinely are **multiple synchronization rounds on the same group**; do not force every reduction into a multi-phase barrier.

### 18.2. Java 21+ virtual threads

Virtual threads allow expressing many waiting tasks in a sequential style without needing a platform thread per task, but they do not automatically fix:

- A party that never arrives.
- A coordinator that forgets arrival.
- A wait cycle where A waits for B and B waits for A.
- A shared lock held across the barrier.
- DB connection or network bandwidth quotas.
- Partially written output from a failed task.

The lesson examples use `Executors.newFixedThreadPool` because they target **Java 17+**, without requiring Java 21. On Java 21+, you can consider virtual threads when workloads have many waiting tasks, while still clearly defining party lifecycle, deadlines, and resource limits.

## 19. How to choose a reusable barrier

| Situation | Consideration |
| --- | --- |
| Fixed N workers across multiple rounds, simple barrier | Either `CyclicBarrier` or `Phaser` can work |
| Number of workers can grow/shrink between stages | `Phaser` is more convenient with register/deregister |
| A group of workers only signals completion once | `CountDownLatch` is usually simpler |
| Coordinator wants to observe phases without increasing party count | `Phaser.awaitAdvance(phase)` |
| Requirement to stop after K phases | Override `Phaser.onAdvance` |
| Need to collect results from N independent tasks once | `Future`/`CompletableFuture.allOf`/`ExecutorService.invokeAll` may be simpler |
| Multiple phases with cross-dependent data | `Phaser` expresses phase boundaries clearly |
| Very many parties with measurable contention | Consider a **tiered Phaser** |
| Workers wait on long I/O and the pool saturates | Choose an appropriate executor/async model, not just more parties |
| Need to roll back data when a worker fails | A barrier does not solve this; use transactions/output staging |

### 19.1. Do not confuse Phaser with a "phased task scheduler"

Phaser knows **when a phase completes**, but it does not decide what each worker does, does not load-balance, has no input queue, does not record event order, and does not store results. Those responsibilities belong to the application or executor.

## 20. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `new Phaser(3)` but only two workers call arrival | Two workers wait forever | Registered parties must match participants |
| Coordinator registers as a party but only waits on Futures | Workers block at the barrier | Coordinator must arrive, or only await as an observer |
| One party calls `arrive` twice in the same phase | Counter becomes wrong; may be detected late | Track per-party phase/ownership |
| Using `arrive()` thinking it blocks automatically | Worker proceeds ahead of others | Call `awaitAdvance(oldPhase)` if waiting is needed |
| Using an observer's `awaitAdvance` to count as an arrival | Phase will not advance if a party is missing | Parties call arrive; observers only await |
| Forgetting to deregister a worker that left the workflow | Later phases keep waiting for the absent worker | Call `arriveAndDeregister` at the right time |
| Deregistering twice "to be safe" | Party/unarrived count errors | One controlled exit transition |
| Registering a new worker but task submission fails | Orphaned party with nobody to arrive | Failure supervisor, `forceTermination`/recover |
| Using pool size 2 for 3 parties that all wait | Third task never gets scheduled | Ensure every arrival has an execution path |
| Holding a lock while waiting at the barrier | Can create a wait-for cycle | Release locks before the barrier |
| Waiting with `awaitAdvance` without timeout/policy | Workflow can hang for a long time | Deadlines, error signal, `forceTermination` |
| Thinking timeout automatically deregisters the party | Counts stay unchanged, phase does not advance | Explicit recovery |
| Using `shutdownNow` without terminating the phaser | Noninterruptible waiters may keep waiting | `forceTermination` first, then shutdown |
| Treating negative phase results as success in all cases | Masks errors or partial output | Distinguish expected vs forced termination |
| Overriding `onAdvance` to perform blocking I/O | Impedes phase advance | Keep hook fast and nonblocking |
| Calling arrival/registration from inside `onAdvance` | API leaves effects unspecified | Do not manipulate Phaser from the hook |
| Thinking Phaser automatically rolls back outputs | Data can remain half-modified | Output staging + publish after success |
| Using `getUnarrivedParties` to busy-spin | CPU overhead, racy snapshots | Use await methods |
| Assuming `getPhase` increases monotonically forever | Can be negative or overflow/wrap | Do not use as an unbounded global sequence ID |
| Registering every leaf of a tree with only a few worker threads | Starvation | Design parties and execution capacity together |
| Always creating a tiered tree even with a few workers | Overhead and code complexity | Measure contention before tiering |
| Reusing a terminated Phaser for a new batch | Does not act as a new barrier | Create a new instance |
| Joining the right phase but reading data before the barrier | Data race/partial results | Produce → barrier → consume |
| Thinking `volatile int[]` protects every element | Volatile reference does not make elements atomic | Partition ownership and use phase happens-before |

## 21. Code review checklist

1. How many **registered parties** are there in each phase? Who owns each party?
2. Can any worker lose the ability to arrive (exception, rejected submit, cancellation)?
3. Does a **coordinator** participate in the barrier? If so, does the coordinator actually arrive on time?
4. If main only wants to observe, does it use observer await instead of registering another party?
5. Does each party arrive **exactly once per phase**?
6. Do workers call `arriveAndAwaitAdvance` before depending on the previous stage's data?
7. Is `nextPhase < 0` handled, distinguishing expected termination from forced failure?
8. Does a departing worker call `arriveAndDeregister` **in the right phase and exactly once**?
9. Are enough parties registered before starting a stage, or are dynamic join points clearly defined?
10. Is `bulkRegister(n)` used with valid `n`? Is anyone left out?
11. Does the executor have enough capacity for required parties to reach the barrier?
12. Is there a risk of queued tasks never running because threads are blocked at the barrier?
13. Is any lock needed by another worker held across an `await`/barrier?
14. Are blocking I/O and wait loops avoided inside `onAdvance`?
15. Are calls to the phaser's own arrival/registration methods avoided inside `onAdvance`?
16. If a timeout is needed, are `arrive()` and `awaitAdvanceInterruptibly` used properly?
17. Is it understood that timeout does not adjust counts or cancel workers?
18. When a task fails, is there `forceTermination` and clear failure propagation?
19. Is it ensured that `shutdownNow` is not the sole mechanism relied on to unblock noninterruptible waiters?
20. Is double-arrival avoided after an exception/timeout?
21. Is output withheld from publishing until all stages finish successfully?
22. Is data partitioned to avoid races within the same stage?
23. Do you rely on happens-before across phase boundaries rather than just reading snapshot counts?
24. Are negative `getPhase` values after termination and phase wraparound to 0 handled?
25. Is a terminated phaser never reused for a new job?
26. Are parties, phase duration, timeouts, and thread pool state monitored to detect starvation?
27. Is a tiered Phaser used only when contention and scale justify it?
28. Are manual root registrations per worker avoided when a child already represents the parent?
29. Are graceful shutdown, job cancellation, and resource ownership policies in place?
30. Are tests covering worker failure before arrival, missing worker, dynamic join/leave, and expected termination?

## 22. Exercises

**Exercise 1 — Three basic stages.** Run `PhaserMultiStageDemo`; trace phases 0→1→2→3 and point out when each worker is allowed to start a new stage.

**Exercise 2 — Changing the worker count.** Change the worker count to 4 in `PhaserMultiStageDemo` and adjust array/pool sizes. Predict the stage sums before running; verify correctness does not depend on schedule order.

**Exercise 3 — Coordinator party.** Run `PhaserCoordinatorDemo`. Explain why main must arrive twice. If main only called `Future.get` without arriving, draw the wait cycle.

**Exercise 4 — Observer.** Run `PhaserObserverDemo` and add a second unregistered observer. Why does `getRegisteredParties()` remain 2?

**Exercise 5 — Split arrival.** Replace `arriveAndAwaitAdvance` with `int phase=arrive(); awaitAdvance(phase)`. Verify there is only **one arrival**/party/phase.

**Exercise 6 — Dynamic membership.** Run `PhaserDynamicPartiesDemo` and then register two workers simultaneously in the second phase. Ensure enough threads and a cleanup policy.

**Exercise 7 — Early-exiting worker.** One worker only performs stage 0 and then deregisters. Design it so the remaining workers **do not wait for the departed worker** in stage 1.

**Exercise 8 — Timeout.** Run `PhaserTimeoutRecoveryDemo`. Why is `getUnarrivedParties()==1` right after timeout? When should `forceTermination` be called?

**Exercise 9 — Failure.** Run `PhaserFailureRecoveryDemo`. Replace the exception with a validation error and record a FAILED job status. Distinguish terminating the barrier from canceling workers.

**Exercise 10 — onAdvance.** Run `PhaserOnAdvanceDemo` and change the stop condition to 5 phases. Do not rely on `getPhase==5` as the required result after termination.

**Exercise 11 — Pipeline memory visibility.** Run `PhaserPipelineDemo`. Add a stage 2 step that sums `combined`; read the data only after phase 1 has completed.

**Exercise 12 — Data race within one phase.** Intentionally have two workers both write `produced[0]++` in a sandbox test, identify the race, and then fix it with disjoint ownership/atomic operations.

**Exercise 13 — Tiered groups.** Run `PhaserTieredDemo` with 3 child groups of 2 workers each. Verify initial parent parties equal the **number of groups**, not the number of workers.

**Exercise 14 — Shutdown.** Design a coordinator with `try/finally`, `forceTermination`, `shutdownNow`, and bounded `awaitTermination`; test when a worker fails before arriving.

**Exercise 15 — Executor starvation.** Analyze a 3-party model with a 2-thread pool. Do not create an integration test that hangs forever; use a timeout/failure watchdog and explain how to adjust execution capacity.

**Exercise 16 — Per-party ownership.** Create a wrapper record holding the worker ID, expected phase, and registered flag. Ensure no double-arrival occurs on retry or exception.

**Exercise 17 — Metrics.** Collect phase duration and worker failure counts. Why should `getArrivedParties` only be used for monitoring, not as a condition to start the next stage?

**Exercise 18 — CyclicBarrier comparison.** Write the same pipeline problem with `CyclicBarrier` and `Phaser`. Point out when a fixed party count is simpler and when dynamic registration matters.

**Exercise 19 — Virtual threads.** On Java 21+, design workers with virtual threads; analyze why missing-arrival logic or deadlock still occurs if the coordinator forgets to arrive.

**Exercise 20 — Production workflow.** Design a three-stage data processor with a bounded executor, task failures, timeouts, output staging, graceful shutdown, and monitoring; publish results only after **all stages succeed**.

## 23. Summary

- `Phaser` is a **reusable barrier** that lets a group of tasks synchronize across multiple stages and **change the number of participants**.
- Each **registered party must arrive exactly once per phase**. Phaser does not track thread identities; the application manages ownership itself.
- `arriveAndAwaitAdvance` both signals completion of the current phase and waits for the new phase. `arrive` **does not wait**; `awaitAdvance(phase)` only waits for the phase to differ and can be used by unregistered observers.
- `register`/`bulkRegister` and `arriveAndDeregister` support groups that change between stages, but join/leave timing and submission failures must be managed.
- When timeouts/interrupts are needed, use `arrive()` followed by `awaitAdvanceInterruptibly` with a **recovery policy**. Timeout does not fix counts automatically.
- `onAdvance` is a hook on phase advance that can decide termination; keep it short and avoid calling registration/arrival methods from inside it.
- Default termination occurs when no registered parties remain due to deregistration; `forceTermination` is a termination signal on error/shutdown and **does not roll back/cancel work**.
- Phaser establishes **happens-before across phase boundaries**: producers finish and then arrive; consumers read only in the next phase. It does not fix races within the same phase.
- The executor must have enough capacity for every party to reach the barrier; too few workers, a coordinator forgetting to arrive, or improper lock holding can all cause deadlock.
- Tiered Phasers help when large groups have measurable contention, but are not a mandatory optimization.
- All examples use **current Java 17+ APIs** and run on modern JDKs without external libraries.

## Official Documentation

- [Phaser — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html): registration, arrival, waiting, memory effects, termination, tiered phasers, and multi-phase synchronization examples.
- [Phaser — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): corresponding contract on Java 17.
- [CyclicBarrier — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): fixed-party reusable barrier and differences.
- [CountDownLatch — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html): single synchronization event counting down to 0.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, Future, shutdown/shutdownNow, awaitTermination.
- [Future — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): waiting for results, interruption, and timeouts.
- [ForkJoinPool — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work stealing and waiting/blocking scenarios.
- [Java Language Specification, Chapter 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html): memory model and happens-before.
