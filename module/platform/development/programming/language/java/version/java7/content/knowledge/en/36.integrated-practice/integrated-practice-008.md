# Coordinating Phases with Phaser and Handoff via TransferQueue

## 1. Practice Problem and Objectives

Consider a two-stage data processing pipeline:

1. **Stage 1:** two workers receive tasks with input values `1, 2, 3, 4`, square each value, and record the results.
2. **Stage 2:** two workers receive the completed results from Stage 1, add `10`, and record the final outputs.

Critical requirement: Stage 2 **must start only after all Stage 1 tasks have actually finished processing**. Within each stage, the producer must **hand off directly** each task to a worker instead of merely dropping tasks into a queue and assuming they are done.

Two synchronization APIs in `java.util.concurrent` fit this coordination cleanly:

- **`Phaser`:** coordinates repeated synchronization points among participating parties, numbered by phase. Each phase advances only when all registered parties signal arrival; it also supports dynamic registration/deregistration when needed.
- **`TransferQueue<E>`:** a data-transfer queue enabling producers to **wait until a consumer actually receives the element**. `LinkedTransferQueue<E>` is a common implementation without a fixed capacity bound.

**Key distinction:** a worker **receiving** a task does not mean the worker has **finished processing** it. `TransferQueue.transfer` or `tryTransfer(..., timeout, ...)` only confirms **handoff to a consumer**; `Phaser` at the end of a stage confirms **all workers have reached the stage completion point**.

These APIs were introduced in Java 7 and **remain supported in current Java**. The example below targets Java 17+, uses public APIs, and avoids third-party libraries or obsolete concurrency utilities.

## 2. Understanding Phaser: Multi-Phase Synchronization Barrier

### 2.1. Parties, Phases, and Rendezvous Points

Create a `Phaser` for one coordinator (main thread) and two workers:

```java
Phaser phaser = new Phaser(3); // main + worker A + worker B
```

This is an **illustrative snippet**, requiring `import java.util.concurrent.Phaser`. A `Phaser` starts at phase `0`. Registered parties must invoke `arrive()`, `arriveAndAwaitAdvance()`, or `arriveAndDeregister()` to advance the current phase. Once all three parties arrive, the phaser advances to the next phase.

A processing round can use **two rendezvous points**:

1. **START barrier:** parties wait for one another before beginning the stage together.
2. **FINISH barrier:** after workers finish all assigned work, every party waits; only past this barrier may the coordinator consume the full results.

With two stages, an example that does not deregister mid-run steps through phases `0 → 1 → 2 → 3 → 4`:

```text
                  START stage 1         FINISH stage 1
Main:             arrive + wait ----> transfer tasks -> arrive + wait
Worker 1:         arrive + wait ----> process 2 tasks -> arrive + wait
Worker 2:         arrive + wait ----> process 2 tasks -> arrive + wait
                           phase 1                  phase 2

                  START stage 2         FINISH stage 2
Main:             arrive + wait ----> transfer tasks -> arrive + wait
Worker 1:         arrive + wait ----> process 2 tasks -> arrive + wait
Worker 2:         arrive + wait ----> process 2 tasks -> arrive + wait
                           phase 3                  phase 4
```

Critical point: **every party must call arrive the exact number of times for each phase**. If the coordinator waits at a barrier while a worker never arrives, the program can hang indefinitely without timeouts or cancellation.

### 2.2. Common Operations

| Method | Practical meaning |
| --- | --- |
| `register()` | Adds one party to the phaser. |
| `bulkRegister(n)` | Adds multiple parties; use only when exact participating thread/task count is known. |
| `arrive()` | Signals arrival at the current phase **without waiting** for other parties. |
| `arriveAndAwaitAdvance()` | Signals arrival and waits for the phase to advance; suitable when timeouts/interruptible waits are unnecessary. |
| `awaitAdvance(phase)` | Waits for the phase to change **without signaling arrival**; does not respond to interrupts the way many expect. |
| `awaitAdvanceInterruptibly(phase, timeout, unit)` | Interruptible and timed wait; on timeout, **the phaser is not automatically terminated**. |
| `arriveAndDeregister()` | Signals arrival while deregistering the party from future phases. |
| `forceTermination()` | Forces the phaser into terminated state, releasing waiting parties—useful during error/cancellation handling. |
| `getPhase()`, `getRegisteredParties()`, `getUnarrivedParties()` | Reads instantaneous state; never use these snapshot values as synchronization control conditions. |

**Memory visibility:** by the `Phaser` contract, actions prior to a party's `arrive` have a *happens-before* relationship with the phase advance, and with actions after another party passes the advance. Thus results written into an array in Stage 1 can safely be read by the coordinator after the Stage 1 FINISH barrier, provided workers never overwrite the same slots. There is no need to make individual array slots `volatile` just for visibility across that rendezvous.

### 2.3. When Timed Synchronization Is Needed

Instead of waiting forever with `arriveAndAwaitAdvance()`, a common helper pattern:

```java
int phase = phaser.arrive(); // This party has arrived.
int next = phaser.awaitAdvanceInterruptibly(
        phase, 30, TimeUnit.SECONDS);
if (next < 0) {
    throw new IllegalStateException("Phaser terminated");
}
```

This is an **illustrative snippet inside a method** holding `phaser`; `InterruptedException` and `TimeoutException` must be handled. If `awaitAdvanceInterruptibly` times out, it throws `TimeoutException` without automatically removing the party from the phaser; usually you should cancel the pipeline via `forceTermination()` or run explicit recovery.

## 3. Understanding TransferQueue: Receiving Work vs. Completing Work

`TransferQueue<E>` extends `BlockingQueue<E>`. Beyond standard `put`/`take`/`poll`, it adds handoff operations confirming **a consumer has received the item**.

| Producer calls | When does it return? | Does it wait for consumer receipt? |
| --- | --- | --- |
| `queue.put(task)` | Once inserted into queue (for unbounded `LinkedTransferQueue`, usually immediately). | **No**; task may still sit in the queue. |
| `queue.transfer(task)` | Once a consumer takes the task via `take()`/`poll()`; may block indefinitely. | **Yes**; does not guarantee the consumer finished processing. |
| `queue.tryTransfer(task)` | Immediately: `true` if a waiting consumer took it; otherwise `false`, **without enqueuing the task**. | Does not wait. |
| `queue.tryTransfer(task, 30, TimeUnit.SECONDS)` | Waits up to 30 seconds for a consumer to receive it; `true` if handed off, `false` on timeout. | **Bounded wait**; on timeout, the task is not left pending in the queue. |
| Consumer `queue.take()` | Waits until an element is available. | This is the **receiving end**; does not signal processing completion. |
| Consumer `queue.poll(timeout, unit)` | Waits with a bound; returns `null` if nothing arrives before timeout. | Helps avoid waiting indefinitely. |

`hasWaitingConsumer()` and `getWaitingConsumerCount()` return **instantaneous** estimates that can change immediately after reading; never use them to replace proper handoff semantics.

`LinkedTransferQueue` is **unbounded in capacity**. If multiple producers call `put`/`offer` faster than consumers drain, backlog can grow and pressure memory. `transfer`/`tryTransfer(timeout)` provides throttling at handoff time, yet **does not bound in-flight processing work** when multiple producers/consumers run concurrently. Real pipelines may need quotas, in-flight caps, semaphores, or bounded queues as required.

## 4. Combined Architecture: Two Barriers per Stage, Queue for Handoff

In this practice, each stage has **4 tasks**, two workers, and each worker receives **2 tasks**. The coordinator shares one queue and one phaser:

```mermaid
flowchart TD
    A["Coordinator: start stage N"] --> B["Phaser: START barrier"]
    B --> C["Producer tryTransfer each Task"]
    C --> D["TransferQueue ↔ worker poll"]
    D --> E["Worker computes and writes result"]
    E --> F["Phaser: FINISH barrier"]
    F --> G{"More stages?"}
    G -->|Yes| H["Coordinator reads stage N results"]
    H --> A
    G -->|No| I["Await Futures, publish results, shut down executor"]
```

Two rules prevent deadlocks:

- **Never transfer tasks before opening the START barrier** while workers are waiting at START: `transfer` blocks for a consumer while consumers cannot yet call `poll`.
- **Never let workers wait at the FINISH barrier before receiving their allotted tasks**. Here two workers each accept two tasks, totaling four `poll` calls. The task-count contract must be explicit; if task counts vary dynamically, add appropriate distribution or termination logic.

At the end of each stage, the coordinator reads results only after the **FINISH barrier** advances—meaning all workers finished writing their assigned result slots.

## 5. Complete Java 17+ Program

Create **`PhasedTransferDemo.java`** saved as UTF-8. It has two stages, two workers, one `TransferQueue`, and one `Phaser` registered with 3 parties. Every wait uses a timeout to avoid hanging forever if one side fails. Each worker writes results into its task's dedicated index so final stdout **does not depend on thread scheduling order**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedTransferQueue;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.TransferQueue;

public final class PhasedTransferDemo {
    private static final int WORKERS = 2;
    private static final int ITEMS_PER_WORKER = 2;
    private static final int ITEMS_PER_STAGE = WORKERS * ITEMS_PER_WORKER;
    private static final int STAGES = 2;
    private static final long TIMEOUT_SECONDS = 30;

    private record Task(int stage, int index, int value) {}

    private static void checkpoint(Phaser phaser)
            throws InterruptedException, TimeoutException {
        int phase = phaser.arrive();
        int next = phaser.awaitAdvanceInterruptibly(
                phase, TIMEOUT_SECONDS, TimeUnit.SECONDS);

        if (next < 0) {
            throw new IllegalStateException("Phaser was terminated");
        }
    }

    private static void consume(TransferQueue<Task> queue,
            Phaser phaser, int[][] results) throws Exception {
        try {
            for (int stage = 0; stage < STAGES; stage++) {
                checkpoint(phaser); // START barrier.

                for (int slot = 0; slot < ITEMS_PER_WORKER; slot++) {
                    Task task = queue.poll(TIMEOUT_SECONDS, TimeUnit.SECONDS);
                    if (task == null) {
                        throw new TimeoutException("Worker waited too long for task");
                    }
                    if (task.stage() != stage) {
                        throw new IllegalStateException("Task has wrong stage");
                    }

                    int value = stage == 0
                            ? task.value() * task.value()
                            : task.value() + 10;
                    results[stage][task.index()] = value;
                }

                checkpoint(phaser); // FINISH barrier: processing complete.
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            phaser.forceTermination();
            throw ex;
        } catch (Exception ex) {
            phaser.forceTermination();
            throw ex;
        }
    }

    public static void main(String[] args) throws Exception {
        TransferQueue<Task> queue = new LinkedTransferQueue<>();
        Phaser phaser = new Phaser(WORKERS + 1); // 2 workers + main.
        int[][] results = new int[STAGES][ITEMS_PER_STAGE];

        ExecutorService executor = Executors.newFixedThreadPool(WORKERS);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                futures.add(executor.submit(() -> {
                    consume(queue, phaser, results);
                    return null;
                }));
            }

            for (int stage = 0; stage < STAGES; stage++) {
                checkpoint(phaser); // Main and workers start together.

                for (int index = 0; index < ITEMS_PER_STAGE; index++) {
                    int input = stage == 0
                            ? index + 1
                            : results[0][index];

                    Task task = new Task(stage, index, input);
                    boolean taken = queue.tryTransfer(
                            task, TIMEOUT_SECONDS, TimeUnit.SECONDS);
                    if (!taken) {
                        throw new TimeoutException("No worker received task");
                    }
                }

                checkpoint(phaser); // Wait for all workers to finish stage.
            }

            for (Future<?> future : futures) {
                future.get(TIMEOUT_SECONDS, TimeUnit.SECONDS);
            }

            System.out.println("Stage 1: "
                    + Arrays.toString(results[0]));
            System.out.println("Stage 2: "
                    + Arrays.toString(results[1]));
        } finally {
            phaser.forceTermination(); // Release any waiting party on error.
            executor.shutdownNow();    // Interrupt any remaining workers.
        }
    }
}
```

Compile and run with **JDK 17+** (no extra libraries needed):

```bash
javac -encoding UTF-8 PhasedTransferDemo.java
java PhasedTransferDemo
```

Stdout when stages complete successfully:

```text
Stage 1: [1, 4, 9, 16]
Stage 2: [11, 14, 19, 26]
```

**Why is stdout deterministic?** Which worker receives `index=0` or `index=3` can differ on each run, yet every task owns a distinct index and writes only to `results[stage][index]`. The coordinator never prints in worker-completion order; it waits on the final barrier and all `Future` objects before printing the arrays by index.

### 5.1. Step-by-Step Walkthrough

1. **Exact party registration:** `new Phaser(WORKERS + 1)` registers 3 parties—main plus 2 workers. `newFixedThreadPool(2)` ensures both workers can run concurrently; never create a phaser expecting three workers on a two-thread pool where threads block.
2. **Workers wait at START:** each worker calls `checkpoint(phaser)` before `poll`; main does too. Once all 3 arrive, the phase advances and workers can accept tasks.
3. **Producer transfers each task:** `tryTransfer(task, 30, SECONDS)` succeeds only when a consumer pulls the task via `poll`. On timeout, it returns `false` and the program throws. The producer never assumes a task is finished just because `tryTransfer` returned `true`.
4. **Workers process two tasks:** bounded `poll` awaits a task, verifies `stage`, computes, and writes into `results` by index. With 4 tasks per stage and 2 tasks per worker, no worker keeps waiting once main has transferred all 4 tasks.
5. **FINISH barrier confirms processing completion:** main and every worker invoke `checkpoint` a second time. Main exits this barrier only after all workers finish processing the current stage.
6. **Next stage depends on previous stage:** Stage 2 inputs read `results[0][index]`. Stage 1's FINISH barrier ensures main reads results after all workers finished writing and guarantees memory visibility.
7. **Futures and cleanup:** `Future.get` surfaces worker exceptions. In `finally`, `forceTermination` unblocks any threads waiting at barriers; `shutdownNow` interrupts active workers. Every waiting call in the example supports interruption and timeouts.

**Executor lifecycle on Java 17:** `ExecutorService` is managed via `shutdown()/shutdownNow()` and `awaitTermination` where needed. Do not rely on `try (ExecutorService ...)` if code must compile on Java 17, because `ExecutorService` extending `AutoCloseable` arrived in a newer JDK.

### 5.2. Guarantees and Limits of the Example

The example avoids **many infinite-wait scenarios** via timeouts, yet is not a full transactional job engine:

- If a failure occurs mid-stage, some result slots may already be written. In that case the array is never published as a valid result; the example throws and runs `finally`.
- The 30-second timeout is only an illustrative limit. For real workloads, tune timeouts to SLAs and environment, separating handoff, processing, and pipeline-wide timeouts.
- `shutdownNow()` **requests** thread interruption rather than guaranteeing instant termination. Real applications typically add `awaitTermination` after cancellation and monitor tasks unresponsive to interrupts.
- The example indexes the result array by task so workers never write the same slot. If tasks share indices or unsynchronized mutable state, `Phaser` will not fix data races.
- The coordinator transfers tasks sequentially and **waits for consumer receipt**, providing handoff-level backpressure. For millions of tasks, durable storage, exactly-once retries, or distributed workers, queue architecture and failure semantics require dedicated design.

## 6. Analyzing Common Synchronization Errors

### 6.1. Deadlock from wrong barrier and handoff ordering

**Wrong:** main calls `queue.transfer(task)` **before** reaching the START barrier while all workers are waiting at START. Main waits for a worker to receive, while workers wait for main at the barrier. Both wait forever.

**Right:** main and workers pass the START barrier together, then run `tryTransfer`/`poll`. After workers finish processing, both main and workers reach the FINISH barrier.

### 6.2. Handoff is not completion acknowledgement

Illustrative snippet:

```java
queue.transfer(task);
publishResult(); // Too early if consumer only just received the task.
```

This is **Java pseudocode** assuming `queue`, `task`, and `publishResult` exist; not a standalone program. When `transfer` returns, we only know a consumer **received** the task. To publish results upon completion, await the FINISH barrier, a `Future`, a `CompletionStage`, or an explicit completion acknowledgement.

### 6.3. Wrong party count

Creating `new Phaser(4)` when only three parties ever arrive prevents the phase from advancing. Conversely, an unregistered party calling `arrive` corrupts arrival accounting. Design explicitly **who registers, how many times each party arrives, and who deregisters**.

For dynamic worker counts, use `register()`/`arriveAndDeregister()`, guarding against races during phase transitions. Never deregister prematurely before assigned work is complete.

### 6.4. Timing out without releasing other parties

`awaitAdvanceInterruptibly(..., timeout, ...)` throws `TimeoutException` **without terminating the phaser**. If one party times out and exits, remaining parties stay stuck at a barrier lacking enough parties. When aborting the pipeline, invoke `forceTermination()` and signal cancellation to workers, as in the example.

`forceTermination` moves the phaser to terminated state, yet **does not interrupt** a thread blocked in `TransferQueue.transfer` or `BlockingQueue.take`. Pair it with interrupts, timeouts, or explicit shutdown protocols for queue waits.

### 6.5. Making decisions from `queue.size()` or `hasWaitingConsumer()`

In concurrent code, `queue.size()` is a snapshot stale the moment it is read; for `LinkedTransferQueue`, counting elements is not a cheap control primitive either. `hasWaitingConsumer()` only reports instantaneous status. Never rely on either to infer "all tasks are done" or "transfer definitely won't block".

Rely on semantic synchronization: `tryTransfer` return value, `Future` state, `Phaser` barriers, and explicit task-count contracts.

### 6.6. Ignoring worker exceptions

Submitting tasks via `ExecutorService.submit(...)` and discarding the `Future` leaves worker exceptions trapped inside the `Future`, unseen by main. In the example, `future.get(...)` propagates failures to the coordinator; larger systems need prompt **failure propagation, cancellation, and worker monitoring**.

### 6.7. Blocking an undersized thread pool

If each worker blocks on a `Phaser`, the pool must have enough threads for **every waiting registered party** to run. A single-threaded pool given two workers sharing a barrier with main deadlocks: the first worker blocks at the barrier holding the thread, while the second never gets scheduled.

Size fixed pools to match blocking models. Never assume a thread pool automatically spawns extra threads whenever tasks block.

## 7. Failure, Cancellation, and Shutdown Strategies in Real Systems

Beyond the happy path, production usage requires explicit failure policies:

| Issue | Handling strategy |
| --- | --- |
| Producer interrupted during `transfer` | Respect `InterruptedException`; abort stage/pipeline. An item interrupted while waiting to transfer **is not left pending** per `TransferQueue` contract. |
| Timed `tryTransfer` expires | Treat `false` as **not handed off**; stop or retry under explicit policy; never assume processing started. |
| Consumer fails after receiving task | Handoff succeeded but processing failed; notify coordinator, cancel, or perform controlled retry. |
| Worker misses barrier deadline | Use timed waits, `forceTermination()` to release barriers, then interrupt/cancel pending queue operations. |
| Dynamic party registration/partitioning | Call `register()/arriveAndDeregister()` strictly per protocol; track real task and worker counts. |
| Shutting down workers cleanly | Use stage end conditions, future completion, or **well-defined poison pills**; never drop poison pills while valid tasks could be bypassed. |
| Controlling memory backlog | Bound submitted work, apply in-flight quotas, or choose bounded queues if needed; `LinkedTransferQueue.put` is unbounded. |
| Persisting work / crash recovery | `TransferQueue` lives only in JVM memory; use a durable job store or message broker when persistence is required. |

### 7.1. ExecutorService cleanup pattern

For confirmed shutdown, add the following to real cleanup blocks:

```java
executor.shutdownNow(); // Request interruption of unfinished workers.
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        System.err.println("Workers still have not terminated");
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
```

This is an **illustrative snippet** where `executor` exists, not a standalone program. `awaitTermination` only waits for executor shutdown; it cannot rescue tasks ignoring interrupts. To catch genuinely hung tasks, design tasks to cooperate with cancellation.

### 7.2. Flexible deregistration with Phaser

When some tasks finish and need not participate in subsequent phases, they can call `phaser.arriveAndDeregister()`, reducing registered parties. This is only valid when remaining parties agree and do not assume those parties stay in later phases.

In this practice, party count is **fixed** across exactly two stages, so terminating the phaser after all `Future` calls complete is simpler. Avoid unnecessary phasers or inflated party counts.

## 8. Testing to Trust Pipeline Correctness

More informative checks than casual log inspection:

1. **Semantic correctness:** run repeatedly; outputs remain `[1, 4, 9, 16]` and `[11, 14, 19, 26]` regardless of which worker grabs tasks first.
2. **No premature stage advance:** deliberately slow down one worker in Stage 1. Verify Stage 2 starts only after the slow worker finishes; never inject `Thread.sleep` into the main program to force event ordering.
3. **Handoff vs. completion:** set a breakpoint after `queue.poll` before writing `results`; observe the producer can already receive `true` from `tryTransfer` while the coordinator remains held at the FINISH barrier.
4. **Timeout/cancellation:** simulate an abnormal worker exit and verify the coordinator errors/times out instead of hanging; avoid tests that deliberately block forever.
5. **Interruption:** interrupt execution while a worker waits on the queue or phaser; confirm the worker honors interruption and cleanup never reports false success.
6. **More stages:** extend to three stages with matching task counts and barriers; observe phase numbers advancing across each START/FINISH pair.
7. **Varying worker counts:** scale workers and tasks/worker consistently. Never mismatch `ITEMS_PER_STAGE` against total tasks workers consume, or workers will wait endlessly or miss tasks.

**Timing test note:** reliable concurrency tests rely on barriers/latches/events, not `sleep(100)` "hoping" a thread runs first. Under CI load, schedulers vary order and timing dramatically.

## 9. When to Choose Each API?

| Need | Suitable API |
| --- | --- |
| Multiple threads synchronizing across **multiple sequential phases**, possibly changing party counts | `Phaser`. |
| Producer needs confirmation a consumer **received** an item before continuing | `TransferQueue.transfer` / `tryTransfer(timeout)`. |
| Producer only enqueues tasks for later processing regardless of receipt timing | `BlockingQueue.put` or appropriate queue. |
| Pure rendezvous between two sides with zero backlog | `SynchronousQueue` has zero-capacity semantics; evaluate requirements first. |
| Per-task **completion** signal/result | `Future`, `CompletableFuture`, dedicated acknowledgements, or barrier combinations. |
| Single repeating rendezvous with fixed party count | `CyclicBarrier` works; `Phaser` fits better when flexible phases/parties are needed. |

There is no need to force both `Phaser` and `TransferQueue` into every multithreaded program. They pair well when **two separate questions exist**: "has a worker received this task?" and "have all workers finished this stage?".

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Treating `transfer` completion as task completion | Consumes unfinished results. | Wait for FINISH barrier or processing acknowledgement. |
| Calling `transfer` before opening START barrier | Producer and workers deadlock waiting on each other. | Pass START first, then hand off tasks. |
| `new Phaser(4)` when only 3 parties arrive | Phase never advances. | Count parties accurately. |
| Using `awaitAdvance` expecting interrupts to abort wait | Does not behave interruptibly as expected. | Use `awaitAdvanceInterruptibly` with timeout where needed. |
| Using timeouts with no cancellation protocol | Other workers remain blocked on queue/barrier. | `forceTermination` + interrupt + cleanup. |
| Using `hasWaitingConsumer()` as a guarantee | Snapshot value subject to races. | Call `tryTransfer`/`transfer` directly. |
| Calling `put` into unbounded `LinkedTransferQueue` | Unbounded memory growth under backlog. | Design backpressure / in-flight caps. |
| Ignoring `Future.get` | Worker failures remain hidden from coordinator. | Await and propagate errors to caller. |
| Workers writing shared result variables unsynchronized | Races and lost updates. | Partition indices, or use queues/atomics/locks per contract. |
| Pool smaller than waiting phaser parties | Waiting parties never get scheduled. | Size executor threads properly or redesign. |

## 11. Self-Practice Exercises

1. Change Stage 1 inputs from `1,2,3,4` to `2,3,4,5` and compute the exact new stdout before running.
2. Add a third stage computing `value * 2`, updating `STAGES` and transform logic. Verify Stage 3 never reads incomplete Stage 2 results.
3. Replace `tryTransfer(task, timeout)` with `transfer(task)` in a test branch, then explain why interruption/cancellation is essential to avoid infinite hangs when no worker receives.
4. Deliberately reduce pool size to 1 while keeping `WORKERS=2` and a 3-party phaser to reproduce a timeout failure; explain what a missing party causes.
5. Try untimed `tryTransfer(task)` and predict when it returns `false`. Why can it not guarantee handoff when consumers are not yet waiting?
6. Have a worker throw an exception right after receiving a Stage 1 task. Analyze why `tryTransfer` may already have returned `true` even though the pipeline must fail.
7. Design a pipeline where stage task counts are not evenly divisible by worker count. How would you change distribution or termination so no worker waits forever?
8. Write a test proving the coordinator reads Stage 1 results only after the FINISH barrier without using `Thread.sleep` for synchronization.

## 12. Official Reference Documentation

- [Java SE 21 — Phaser](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html): parties, phase advancement, `arrive`, `awaitAdvanceInterruptibly`, `forceTermination`, and memory consistency.
- [Java SE 21 — TransferQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/TransferQueue.html): differences between `put`, `transfer`, `tryTransfer`, and `take`/`poll`.
- [Java SE 21 — LinkedTransferQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): handoff queue without fixed capacity limits.
- [Java SE 21 — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `Future`, `shutdownNow`, `awaitTermination`.
- [Java SE 21 — Package java.util.concurrent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html): synchronization utilities and memory consistency rules.

**Key takeaway:** `Phaser` coordinates **stage boundaries**; `TransferQueue` confirms **per-task receipt**. Combining both requires exact party counts, proper barrier/handoff ordering, clear task counts, timeouts, and a cancellation protocol. Never confuse a received task with a completed task.
