# Java Phaser: Distinguishing arrive() and arriveAndAwaitAdvance()

## 1. The problem: "reached the synchronization point" vs. "wait for everyone to arrive"

A group of workers processes data in rounds. In the first round, each worker needs to finish computing a slice of data and signal completion before the group starts the second round. Yet not every worker needs to pause immediately upon reporting completion. One worker may want to **record its arrival** and continue doing independent work; another must **stop at the barrier** until every participant arrives.

`java.util.concurrent.Phaser` solves multi-**phase** synchronization where the number of **registered parties** can change over time. Two core methods:

- **`arrive()`**: records **one party arriving in the current phase**, without waiting for the remaining parties. Returns **the phase number in which the arrival was recorded** (or a negative number if the Phaser has terminated).
- **`arriveAndAwaitAdvance()`**: records the party's arrival **and waits** until the phase advances or the Phaser terminates. Effectively equivalent to **`awaitAdvance(arrive())`**. On the normal path, the call returns only after the phase transitions; starting from phase 0, the observed result is 1 once the whole group arrives. When terminated, the result is a negative phase number per contract.

These are **not** interchangeable names for the same action: they differ in whether they wait at the barrier and how the work pipeline is structured.

This section belongs to the **Phaser** topic in Java 7. `Phaser`, `arrive`, `arriveAndAwaitAdvance`, `awaitAdvance`, and `arriveAndDeregister` were introduced in **Java 7** and remain standard, non-deprecated APIs in modern JDKs. The hands-on programs below use modern Java syntax and were verified on **JDK 17**.

### What you will learn

1. Understand `registered`, `arrived`, `unarrived`, `phase` states and phase transition conditions.
2. Use `arrive()` when you only want to record an arrival event **without blocking the caller**.
3. Use `arriveAndAwaitAdvance()` as a synchronization barrier at the end of each round.
4. Separate `arrive()` and `awaitAdvance(...)` when you need extra logic in between or timeout/interruption support.
5. Know why `awaitAdvance` alone **does not** record a party's arrival.
6. Manage registration/deregistration at the right time and avoid double arrivals.
7. Handle task failures, indefinite waits, timeouts, interrupts, and Phaser termination.
8. Interpret returned phase numbers, snapshot state, and memory visibility rules.
9. Run Java 17 code to verify all key behaviors yourself.

## 2. Core components of a Phaser

Let's start with:

```java
import java.util.concurrent.Phaser;

Phaser phaser = new Phaser(3);
```

This is an initialization snippet usable in a Java method/class with three initial **registered parties**. No three `Thread` objects are created automatically: `3` is simply **the number of arrivals required** for the current phase to finish, enforced by the application's protocol.

A Phaser tracks these states:

| Component | Meaning | How to observe |
| --- | --- | --- |
| `phase` | Current synchronization round, starting at 0 | `getPhase()` |
| `registered parties` | Total number of registered parties | `getRegisteredParties()` |
| `arrived parties` | Number of parties arrived in the current phase | `getArrivedParties()` |
| `unarrived parties` | Number of parties not yet arrived in the current phase | `getUnarrivedParties()` |
| `terminated` | Phaser has ended; waiters are released | `isTerminated()` |

With `new Phaser(3)` at phase 0:

```text
registered = 3
arrived    = 0
unarrived  = 3
phase      = 0

Party A calls arrive(): unarrived becomes 2
Party B calls arrive(): unarrived becomes 1
Party C calls arrive(): unarrived hits 0 -> transitions to phase 1

Right after phase advances (if registrations unchanged):
registered = 3
arrived    = 0
unarrived  = 3
phase      = 1
```

Phaser advances when **all parties still needing arrival in that phase have arrived**. For a default `Phaser`, if registered parties become 0 via `arriveAndDeregister`, the default `onAdvance` terminates the Phaser.

### 2.1. "Party" is not synonymous with "thread"

Rather than binding a registration ID to each thread, `Phaser` manages a **count** of parties. It does not maintain a list of registered threads or verify "thread A already called arrive this phase". Per the Javadoc, calling an arrival method from an unregistered party is a **usage error**, though it may be detected late, if at all.

Therefore:

- The application must define which worker/task/coordinator corresponds to each party.
- Do not let a party call `arrive` twice in the **same phase**.
- Do not call `arriveAndAwaitAdvance` after `arrive` for the same party before the phase transitions: the second call counts another arrival.
- Do not let a deregistered party continue calling arrival as if still registered.
- Do not treat `getRegisteredParties()` as a task identity registry.

**The party count must accurately reflect the business protocol**; Phaser does not validate this for you.

### 2.2. Initializing with and without parties

```java
Phaser empty = new Phaser();
Phaser pair = new Phaser(2);
```

`new Phaser()` starts with **0 registered parties**, phase 0; `register()` is required before a party may arrive. Never call `arrive` on an unregistered Phaser expecting it to count as a valid turn.

`new Phaser(2)` has two registered parties from the start. Those two parties can be represented by two workers, or a worker and a main coordinator. If main also calls `arriveAndAwaitAdvance`, main **must be included in the registered party count**.

### 2.3. Monitoring values are snapshots

`getPhase`, `getRegisteredParties`, `getArrivedParties`, and `getUnarrivedParties` are suitable for observation and debugging, but can change instantly when other threads call `arrive`, `register`, or `arriveAndDeregister`.

Do not build coordination logic solely on:

```java
if (phaser.getUnarrivedParties() == 1) {
    // Cannot reliably assume you will remain the last party.
}
```

This snippet illustrates a race warning; a snapshot must never be treated as a mutual-exclusion lock.

## 3. `arrive()`: report arrival without waiting

Signature:

```java
public int arrive()
```

This is an **API signature**, not a method to reimplement yourself.

Meaning:

1. Records one arrival of a party in the current phase.
2. Decrements the `unarrived parties` count for that phase.
3. If this is the final arrival, Phaser may invoke `onAdvance` and advance to the next phase.
4. **Does not wait** for other parties to arrive; the caller can proceed immediately after recording. However, invoking `onAdvance` by the final party can take time if the callback is slow: do not interpret "does not wait for other parties" as a guarantee that the method is always instantaneous in every situation.
5. Returns **the phase number to which the arrival applied**, or a negative number if the Phaser terminated.

### 3.1. Example of one party arriving early

```java
Phaser p = new Phaser(2);
int oldPhase = p.arrive();

System.out.println(oldPhase);
System.out.println(p.getPhase());
System.out.println(p.getUnarrivedParties());
```

This is an illustrative snippet **running sequentially before the second party arrives**; output:

```text
0
0
1
```

The first party arrived in phase 0, yet the phase remains 0 because one party has not arrived yet. `arrive()` **does not wait** for the remaining party.

### 3.2. `arrive()` does not deregister

This is a common misconception: calling `arrive()` **does not decrement total registered parties**. The registered party must still report arrival in the next phase if the Phaser remains active.

For example, with `new Phaser(2)`, after both call arrive to transition to phase 1, the Phaser still has 2 registered parties, and phase 1 also requires 2 arrivals to advance further.

To leave future rounds permanently, call `arriveAndDeregister()` at the appropriate time.

### 3.3. When should you use `arrive()`?

When a worker needs to:

- Report that it has finished its data for the current round.
- **Continue processing independent work** that does not touch data other workers haven't published yet.
- Wait for the phase transition only at a later point.

Example:

```java
int phase = phaser.arrive();

// Perform work independent of the next phase's data.
// Do not touch shared state where the protocol requires a barrier.

int newPhase = phaser.awaitAdvance(phase);
```

This is an illustrative snippet with `phaser` already registered for this party. `awaitAdvance(phase)` may block if other parties haven't arrived, but **does not record an additional arrival**.

### 3.4. Why does it return the old phase as a token?

`arrive()` returns the phase in which your arrival **was counted**, not a guarantee that everyone has arrived.

Specifically:

- In phase 0, `arrive()` returns 0 even if it happened to be the final arrival advancing the phase to 1.
- To wait for the exact phase transition you just reported to, call `awaitAdvance(arrivalPhase)`.
- Never call `awaitAdvance(phaser.getPhase())` as an unconditional substitute: between `arrive()` and `getPhase()`, the phase may already have advanced, causing you to accidentally wait on **the next phase**.

Saving the **return value of `arrive()`** is how you avoid this race.

## 4. `arriveAndAwaitAdvance()`: arrive and wait together

Signature:

```java
public int arriveAndAwaitAdvance()
```

The method:

1. Records the party's arrival in the current phase, like `arrive()`.
2. Waits until the remaining parties complete their arrivals and the phase advances, or the Phaser is terminated.
3. Returns so the caller can begin the next synchronized step.

Per the Javadoc, its effect is equivalent to:

```java
int phase = phaser.arrive();
int next = phaser.awaitAdvance(phase);
```

This is a two-step decomposition equivalent to one `arriveAndAwaitAdvance` call, **not** advice to perform both for the same arrival.

### 4.1. A repeatable barrier

```java
for (int round = 0; round < 3; round++) {
    doWork(round);
    int newPhase = phaser.arriveAndAwaitAdvance();

    if (newPhase < 0) {
        break; // Group has terminated.
    }
}
```

This is a non-standalone snippet: `doWork` and `phaser` must be defined, each party must be pre-registered, and other parties must arrive for the same number of rounds. A new round starts only after the synchronization phase advances.

### 4.2. Returned phase vs. current phase

In a normal example verified on JDK 17:

```text
Start phase = 0
Party A: arriveAndAwaitAdvance() is waiting
Party B: arriveAndAwaitAdvance() is the final arrival

When both return:
current phase = 1
return value = 1 on both calls
```

Meanwhile `arrive()` executed for the same phase 0 returns **0**. Distinguishing **the phase recording the arrival** from **the phase reached after waiting for transition** prevents off-by-one bugs.

When a Phaser is terminated, `arriveAndAwaitAdvance()` can return a **negative number**; do not treat that value as a normal phase.

### 4.3. Wait method cannot be interrupted directly

`arriveAndAwaitAdvance()` **does not declare `InterruptedException`**, and its internal wait mechanism equivalent to `awaitAdvance` **does not stop waiting just because the thread is interrupted**. The thread's interrupt status is preserved/restored per contract.

Thus the following does **not** create a barrier with timeout or interruptible waiting:

```java
phaser.arriveAndAwaitAdvance();
```

If timeout/interruption is needed, call `arrive()` first and then `awaitAdvanceInterruptibly(phase,...)`. Details and recovery flows are in section 8.

### 4.4. Do not use with an unregistered party

Like `arrive()`, `arriveAndAwaitAdvance()` requires the caller to represent a registered party. If unregistered or already deregistered, this is a **usage error**; Java may not detect it immediately because party identity is not bound to threads.

Never allow "anyone to call the barrier" on a `Phaser(1)` just because the compiler allows it.

## 5. Quick comparison table of related methods

| API | Records arrival? | Waits for phase transition? | Removes party registration? | Result |
| --- | --- | --- | --- | --- |
| `arrive()` | **Yes** | **No** | **No** | Phase where arrival applied, or negative if terminated |
| `arriveAndAwaitAdvance()` | **Yes** | **Yes** | **No** | Result after phase transition wait, or negative if terminated |
| `awaitAdvance(phase)` | **No** | **Yes**, if current phase still equals `phase` | **No** | Reached phase or negative value if terminated |
| `awaitAdvanceInterruptibly(phase, timeout, unit)` | **No** | **Yes**, interruptible and with deadline | **No** | Reached phase; may throw `InterruptedException`/`TimeoutException` |
| `arriveAndDeregister()` | **Yes** | **No** | **Yes** | Phase where arrival applied, or negative if terminated |
| `register()` | **No** | Does not wait on normal barrier, but may wait on running `onAdvance` | **Adds one party** | Registration phase, or negative if terminated |
| `forceTermination()` | No | No; releases waiters | Does not change registered count itself | Returns void |

Point to remember: **`awaitAdvance` only waits; `arrive` only reports arrival; `arriveAndAwaitAdvance` does both; `arriveAndDeregister` arrives and leaves the group.**

### 5.1. Combinable variations

A call pair:

```java
int p = phaser.arrive();
int next = phaser.awaitAdvance(p);
```

has the same basic synchronization effect as `arriveAndAwaitAdvance`. However, writing them separately lets you:

- Perform independent work between the two calls.
- Call `awaitAdvanceInterruptibly` to apply a timeout.
- Hand off the phase token to an appropriate coordination component.
- Record telemetry for arrival time and barrier completion time.

Be careful: from the moment of `arrive` until the new phase, the party **has arrived**; do not invoke another arrival method on the same party during that phase.

### 5.2. Never call `awaitAdvance` in place of arrival

If you are the second party of `Phaser(2)`, yet only call:

```java
phaser.awaitAdvance(phaser.getPhase());
```

then **no arrival** is recorded from this party. If the other party already called `arriveAndAwaitAdvance` and is waiting for you, the group will not advance until a valid party performs the missing arrival.

An **unregistered** observer can use `awaitAdvance` to monitor phases, but that observer must not be counted as a party needing to arrive. This is an advanced usage requiring clarity on who is responsible for advancing the phase.

## 6. Timeline explanation: two workers and one coordinator

Suppose `new Phaser(3)` consists of Worker A, Worker B, and a main coordinator:

```text
Phase 0 -- registered 3, unarrived 3

Worker A: do A0 ---> arriveAndAwaitAdvance() ---\
Worker B: do B0 ----------> arriveAndAwaitAdvance() --+-- wait
Main    : check setup -> arriveAndAwaitAdvance() ---/

Once 3 arrivals are reached:
                   phase 0 -> phase 1
                   all waiters continue

Phase 1 -- registered 3, unarrived 3

Worker A: do A1 ---> arriveAndAwaitAdvance() ---\
Worker B: do B1 ---> arriveAndAwaitAdvance() ----+-- wait
Main    : main task -> arriveAndAwaitAdvance() --/

Once 3 arrivals are reached:
                   phase 1 -> phase 2
```

Each side arrives **once per phase**. If main is strictly an observer, you can leave main unregistered and use `new Phaser(2)` instead; main can then use `awaitAdvance` to monitor, **but must not call arrival as a third party**.

### 6.1. When Worker A wants to arrive early and continue independent work

Instead of:

```java
phaser.arriveAndAwaitAdvance(); // A will stop and wait.
```

A can do:

```java
int arrived = phaser.arrive();
performIndependentWork();
int next = phaser.awaitAdvance(arrived);
```

This is illustrative code with an application-defined `performIndependentWork` method. The crucial condition is that the independent work **does not depend on data protected by the barrier**. If A modifies shared state for the next round before B arrives, it can break the protocol despite calling Phaser.

### 6.2. When Worker A will not work on the next round

A can call `arriveAndDeregister()` instead of `arrive()`. The current arrival is still counted, yet **A is no longer a party required to arrive in later phases**.

Do not count completed tasks with `arrive` and assume the registered count drops accordingly: they are two different concepts.

## 7. Registration and deregistration protocols

### 7.1. Fixed registration

If there are exactly `N` parties across all rounds:

```java
Phaser phaser = new Phaser(N);
```

This is an illustrative snippet with `N` declared and validated beforehand. You must ensure all `N` participants actually execute; if only `N-1` call arrival, the barrier will never advance.

### 7.2. Dynamic registration

Phaser allows:

```java
Phaser phaser = new Phaser(1); // Coordinator already registered.
phaser.register();             // One new worker.
phaser.bulkRegister(3);        // Three new workers.
```

Registration calls return the corresponding phase number; they may wait for an in-progress `onAdvance` action, so never claim `register` is strictly non-blocking in all cases.

**Register before submitting or starting the worker**, not after submitting, because the worker might run ahead and arrive before a slot exists, or the barrier might advance before you manage to increment the party count.

### 7.3. A flexible starting gate

Common pattern:

```java
Phaser gate = new Phaser(1); // Coordinator.
for (Runnable task : tasks) {
    gate.register();
    executor.execute(() -> {
        int p = gate.arriveAndAwaitAdvance();
        if (p < 0) return;
        task.run();
        gate.arriveAndDeregister();
    });
}
gate.arriveAndDeregister(); // Coordinator does not block waiting.
```

This is a **non-standalone skeleton**, as `tasks`, `executor`, and error/shutdown handling must be fully implemented. The takeaway is that the coordinator can use `arriveAndDeregister()` to **open the gate** for registered workers without having to wait itself.

**Important:** this minimal example does not handle `task.run()` throwing an exception that skips deregistration. In production, use `try/finally` **only when guaranteed no arrival has yet occurred in the current phase**, or use `forceTermination`/proper failure propagation. Never blindly put `arriveAndDeregister` in every `finally` and trigger double arrivals.

### 7.4. Deregistering without waiting

`arriveAndDeregister()` differs from `arriveAndAwaitAdvance()`:

- `arriveAndDeregister` records arrival, decrements the registered party count, and does not wait for other parties.
- `arriveAndAwaitAdvance` records arrival, **does not decrement the registered count**, and waits for the phase to transition.
- `arrive` records arrival, does not wait, and does not decrement the registered count.

When the last party deregisters in a default Phaser, default `onAdvance` leads to **termination**; `getPhase()` becomes negative.

### 7.5. Why does deregistering after the final round still require an arrival?

Every party still belongs to a phase at the moment it leaves. `arriveAndDeregister` contributes **one arrival for the current phase** while canceling responsibility for later phases. If the party already called `arrive` in that phase, **do not immediately call `arriveAndDeregister`** because that would be a second arrival; wait for the phase transition or rethink the ownership model.

## 8. When timeout or interruptible waiting is needed

### 8.1. Two steps enabling timeout

`arriveAndAwaitAdvance()` does not take a timeout. When a deadline is required:

```java
int phase = phaser.arrive();
try {
    int next = phaser.awaitAdvanceInterruptibly(
            phase, 5, TimeUnit.SECONDS);
    if (next < 0) {
        // Phaser terminated; notify workflow.
    }
} catch (TimeoutException timeout) {
    // Must apply group failure/cancellation policy.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Notify/recover per application contract.
}
```

This is an **illustrative snippet inside a method**, with `TimeUnit`, `TimeoutException` imported and `phaser` initialized. In production, the owner decides whether to continue waiting, abort via `forceTermination`, or transition the processing session state.

### 8.2. Timeout does not undo the recorded arrival

A dangerous misconception:

> `awaitAdvanceInterruptibly(phase, timeout, unit)` timed out, so Phaser automatically decrements party count or erases the arrival.

**False.** The exception occurs during the **waiting** step and does not roll back the earlier `arrive()`. The party remains registered, and the current arrival remains counted. If the remaining parties never arrive, the Phaser can stay stuck in that phase.

Do not try to "fix" this by immediately calling `arriveAndDeregister()` from the same party in the unadvanced phase — that can **count the arrival twice**.

### 8.3. Recovery when one party fails

If a task hits an exception **before** arriving, other waiting parties can hang indefinitely. Depending on semantics, you can:

1. Report the error into a thread-safe channel.
2. Have the coordinator decide **`phaser.forceTermination()`** to wake waiters.
3. Cancel/close related source tasks per contract.
4. Wait for all workers to stop and then publish the collective failure result.
5. If you want to keep running with fewer parties, design an explicit deregistration workflow, **never casually calling arrival twice**.

`forceTermination` is useful for **aborting a batch**, but affects all parties of the phaser and **is not an unconditional retry mechanism for a single request**.

### 8.4. Does `awaitAdvanceInterruptibly` automatically break the barrier?

Per the Javadoc, timeout/interruption while waiting **does not automatically alter Phaser state**. This differs from some synchronization primitives with broken-barrier semantics.

Therefore one side timing out does not guarantee the other side is released. The coordinator needs an explicit recovery policy.

### 8.5. Interrupt behavior of arriveAndAwaitAdvance

`arriveAndAwaitAdvance()` uses uninterruptible waiting. If the thread is interrupted while waiting, the call can still keep waiting until the phase advances or terminates; the thread's interrupt status is preserved per contract.

Do not try wrapping:

```java
try {
    phaser.arriveAndAwaitAdvance();
} catch (InterruptedException ignored) {
    // Wrong: arriveAndAwaitAdvance does not declare InterruptedException.
}
```

This is an **intentionally invalid snippet that will not compile** unless another call inside `try` throws that checked exception. To allow the application to stop on interrupt/deadline, use the two-step approach with `awaitAdvanceInterruptibly`.

## 9. When the Phaser terminates

A `Phaser` can terminate when:

- `onAdvance` returns `true`, e.g., overridden to stop after a fixed number of rounds.
- With the default implementation, `arriveAndDeregister` drops registered parties to 0 and a phase advance occurs.
- The owner calls `forceTermination()`.

After termination:

- `isTerminated()==true`.
- `getPhase()` is a **negative number** encoding the terminated phase.
- Wait/synchronization methods no longer block waiting for normal phase advances; calls return a negative number per contract.
- Calling `register` does not revive a terminated phaser.
- To run a new independent batch, normally create **a new Phaser**, unless designed with an appropriate `onAdvance` override from the beginning.

```java
Phaser p = new Phaser(1);
int arrival = p.arriveAndDeregister();
boolean stopped = p.isTerminated();

System.out.println(arrival);
System.out.println(stopped);
```

In this standalone snippet, output:

```text
0
true
```

`arriveAndDeregister` returns **the phase where the arrival was counted** (0), while the Phaser state **afterward** is terminated. Do not treat the 0 returned by the call that triggered termination as "not terminated yet".

### 9.1. Never compare negative phases like normal phases

If `int p = phaser.arriveAndAwaitAdvance()` returns a negative number, the application should treat it as a stop/abort signal rather than using `p` as an array index or work-loop counter.

A common check:

```java
int next = phaser.arriveAndAwaitAdvance();
if (next < 0) {
    return; // Stop processing per business contract.
}
```

This snippet sits inside a `void` method. Never omit the negative check in workflows that can terminate.

### 9.2. Phase number wraparound

Phases start at 0 and can increment up to `Integer.MAX_VALUE` and then **wrap around to 0**. Do not write production logic assuming phase numbers increase monotonically forever or simply comparing `current >= target` on a very long-lived task without accounting for overflow/wrap.

Over a few test rounds, phase numbers 0, 1, 2 are easy to read, but that is a **small example**, not a contract that phases only take three values.

## 10. Memory and data ordering across phases

`Phaser` is not just for counting: the Java API specifies **happens-before** effects tied to phase advances.

Per the memory consistency contract, actions of a party **prior to** any form of arrival *happen-before* the phase advance and `onAdvance` action, which in turn *happen-before* actions **following the phase advance**.

This enables using Phaser to partition interdependent processing steps by phase: each worker writes round-0 data into the region it owns, reports arrival, and waits for all workers; after the barrier, round-0 data can be read per protocol.

### 10.1. Correct pattern

```java
results[workerIndex] = calculateForThisWorker();
int next = phaser.arriveAndAwaitAdvance();

if (next >= 0) {
    consumeAllResults(results);
}
```

This is **illustrative code**, not a standalone program: `results`, `workerIndex`, `calculateForThisWorker`, and `consumeAllResults` must be defined. Ensure each worker writes only to its own slice before the barrier, and every consumer reads shared data **only after the phase has advanced**.

### 10.2. Arriving does not mean the caller has crossed the barrier

If worker A calls `arrive()` and immediately reads a `results` slice that worker B hasn't written yet, A **has not waited** at the barrier. Happens-before through phase advance applies only when a phase-transition synchronization has actually occurred; a bare `arrive()` call does not grant permission to read future data.

Therefore use `arriveAndAwaitAdvance` or wait on `awaitAdvance(token)` before consuming data that the protocol requires the whole group to finish.

### 10.3. A barrier does not replace all other synchronization

If two workers write to **the same slot** in a shared array **before** the barrier, Phaser does not fix the data race or decide who wins. Partition data by party, use atomics/locks when needed, or design explicit phases.

Phaser guarantees ordering between **stages**, without automatically making arbitrary mutable object accesses thread-safe.

## 11. Java 17+ example compiled, run, and verified

The program `PhaserArrivalsDemo.java` tests:

1. Creating `Phaser(2)`. The first party calls `arrive()`; assert phase is still 0 and `getUnarrivedParties()==1`.
2. The second party in an executor calls `arriveAndAwaitAdvance()`. The first party (already arrived) uses **`awaitAdvanceInterruptibly(oldPhase, 5, SECONDS)`** and observes phase 1. The second party also receives 1.
3. Using `Phaser(3)` to synchronize **two workers + main** across two phases. Workers update `AtomicInteger` before the barrier; main checks only after all parties arrive. Workers deregister after the second phase; main deregisters, **the last party causing the Phaser to terminate by default**.
4. Simulating one party arriving while the second never arrives. `awaitAdvanceInterruptibly(phase, 50ms)` times out; assert the arrival remains recorded. Call `forceTermination` and verify the wait result has a negative phase.
5. Verifying `arriveAndAwaitAdvance` does not throw `InterruptedException` by interrupting a thread before/while waiting, then letting the barrier advance. The thread exits and the interrupt flag is retained.
6. All assertions pass, and the executor is shut down/awaited in `finally`.

To make stdout easy to compare, **only the main thread prints result lines**. Workers may complete in different orders, while assertions and printed output do not depend on worker print ordering.

### 11.1. Complete file `PhaserArrivalsDemo.java`

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Phaser;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class PhaserArrivalsDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Phaser split = new Phaser(2);
            int arrivedPhase = split.arrive();
            check(arrivedPhase == 0,
                    "arrive must report the old phase");
            check(split.getPhase() == 0
                    && split.getUnarrivedParties() == 1,
                    "arrive must not wait for the other party");
            System.out.println("arrive returned phase = "
                    + arrivedPhase);
            System.out.println("phase before peer arrives = "
                    + split.getPhase());

            Future<Integer> peer =
                    executor.submit(split::arriveAndAwaitAdvance);
            int observed = split.awaitAdvanceInterruptibly(
                    arrivedPhase, 5, TimeUnit.SECONDS);
            int peerResult = peer.get(5, TimeUnit.SECONDS);
            check(observed == 1 && peerResult == 1,
                    "phase must advance after final arrival");
            System.out.println("awaitAdvance moved to = " + observed);
            System.out.println(
                    "peer arriveAndAwaitAdvance returned = " + peerResult);
            split.forceTermination();

            Phaser rounds = new Phaser(3);
            AtomicInteger stageOne = new AtomicInteger();
            AtomicInteger stageTwo = new AtomicInteger();

            Callable<int[]> worker = () -> {
                stageOne.incrementAndGet();
                int first = rounds.arriveAndAwaitAdvance();
                check(first == 1, "first advanced phase");
                stageTwo.incrementAndGet();
                int second = rounds.arriveAndAwaitAdvance();
                check(second == 2, "second advanced phase");
                rounds.arriveAndDeregister();
                return new int[] {first, second};
            };

            Future<int[]> firstWorker = executor.submit(worker);
            Future<int[]> secondWorker = executor.submit(worker);

            int round1 = rounds.arriveAndAwaitAdvance();
            check(round1 == 1 && stageOne.get() == 2,
                    "all parties must complete first stage");
            int round2 = rounds.arriveAndAwaitAdvance();
            check(round2 == 2 && stageTwo.get() == 2,
                    "all parties must complete second stage");

            rounds.arriveAndDeregister();
            int[] a = firstWorker.get(5, TimeUnit.SECONDS);
            int[] b = secondWorker.get(5, TimeUnit.SECONDS);
            check(a[0] == 1 && a[1] == 2
                    && b[0] == 1 && b[1] == 2,
                    "all workers must see both advances");
            check(rounds.isTerminated(),
                    "last deregistration terminates");
            System.out.println("two synchronized rounds = "
                    + round1 + "," + round2);
            System.out.println(
                    "last deregistration terminated = true");

            Phaser timed = new Phaser(2);
            int phase = timed.arrive();
            boolean timedOut = false;
            try {
                timed.awaitAdvanceInterruptibly(
                        phase, 50, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                timedOut = true;
            }
            check(timedOut && timed.getPhase() == 0
                    && timed.getUnarrivedParties() == 1,
                    "timeout must not undo arrival");
            timed.forceTermination();
            check(timed.isTerminated()
                    && timed.awaitAdvance(phase) < 0,
                    "forced termination releases waiters");
            System.out.println(
                    "timeout leaves arrival recorded = true");
            System.out.println(
                    "forceTermination returned negative = true");

            Phaser uninterruptible = new Phaser(2);
            CountDownLatch started = new CountDownLatch(1);
            AtomicBoolean interruptRetained = new AtomicBoolean();
            Thread thread = new Thread(() -> {
                started.countDown();
                int next = uninterruptible.arriveAndAwaitAdvance();
                interruptRetained.set(next == 1
                        && Thread.currentThread().isInterrupted());
            }, "phaser-waiter");

            thread.start();
            check(started.await(5, TimeUnit.SECONDS),
                    "waiter did not start");
            thread.interrupt();

            int mainNext = uninterruptible.arriveAndAwaitAdvance();
            thread.join(5_000L);
            check(!thread.isAlive() && mainNext == 1
                    && interruptRetained.get(),
                    "uninterruptible wait should retain interrupt status");
            System.out.println(
                    "arriveAndAwaitAdvance retained interrupt = true");

            System.out.println("checks = PASS");
        } finally {
            executor.shutdownNow();
            check(executor.awaitTermination(5, TimeUnit.SECONDS),
                    "executor did not terminate");
        }
        System.out.println("executor terminated = true");
    }
}
```

### 11.2. Compile and run

Make sure you have **JDK 17+** and save the file matching the class name:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 PhaserArrivalsDemo.java
java PhaserArrivalsDemo
```

Actually verified with strict compilation on Java 17; **exact 11-line stdout**:

```text
arrive returned phase = 0
phase before peer arrives = 0
awaitAdvance moved to = 1
peer arriveAndAwaitAdvance returned = 1
two synchronized rounds = 1,2
last deregistration terminated = true
timeout leaves arrival recorded = true
forceTermination returned negative = true
arriveAndAwaitAdvance retained interrupt = true
checks = PASS
executor terminated = true
```

### 11.3. Why doesn't `arrive` wait?

After the first party calls `split.arrive()`, `split.getPhase()==0` and `getUnarrivedParties()==1`. Main does not wait for the other side: it continues running code to print state and submit the peer. This is a controlled demonstration that `arrive` is not a barrier wait.

### 11.4. Why not call `arriveAndAwaitAdvance` after `arrive`?

Main already arrived in phase 0 via `split.arrive()`. If main also called `split.arriveAndAwaitAdvance()` before the phase advanced, it could **count another erroneous arrival**, tricking Phaser into thinking the other party arrived.

Instead, main calls `split.awaitAdvanceInterruptibly(arrivedPhase, ...)`, only waiting for phase 0 to transition. The second party calls `arriveAndAwaitAdvance` to contribute the missing arrival.

### 11.5. Why is `peerResult==1`?

The peer is the side that lets the phase transition from 0 to 1. `arriveAndAwaitAdvance` does not return to proceed to the next step before the phase completes per protocol. On the tested JDK 17, the peer's method result is 1; main's `awaitAdvanceInterruptibly` also returns 1.

### 11.6. Why use two workers and one main in the two-round example?

`rounds = new Phaser(3)` has 3 parties. Two workers execute work steps and stop at the barrier; main contributes the third party via `arriveAndAwaitAdvance`. Only when all three arrivals occur does phase 0 transition to 1; likewise phase 1 transitions to 2.

If main forgot to call the barrier, or declared `Phaser(2)` yet still had all three parties call arrival, the counts would be wrong, causing indefinite waiting or double-arrival bugs.

### 11.7. Why deregister after two rounds?

Everyone remains registered after `arriveAndAwaitAdvance` in phase 0 and phase 1. Reaching phase 2, the group needs no further rounds, so each party calls **`arriveAndDeregister` once**. The final party drops the registered count to 0 and the Phaser terminates by default.

If you only called `arrive` at the end, the registered count would stay 3; the Phaser could keep expecting future rounds.

### 11.8. Why didn't timeout "undo" the arrival?

`timed.arrive()` decremented `unarrived` from 2 to 1. After waiting 50ms without the second party arriving, `awaitAdvanceInterruptibly` threw `TimeoutException`; `phase==0` and `unarrived==1` remained intact.

`forceTermination` afterward is **the demo's choice** so a Phaser isn't left waiting forever; in a real product the owner must decide the impact on the whole group.

### 11.9. Why did the interrupt example still produce a result?

The background thread called `arriveAndAwaitAdvance`, main issued an interrupt, and then contributed the remaining arrival. Since this wait is uninterruptible, the worker did not throw `InterruptedException` and was able to advance to phase 1; the interrupt flag was retained. If the worker is required to stop immediately on interrupt, use the interruptible wait method and design recovery.

### 11.10. Why not use `Thread.sleep` to synchronize ordering?

The two main phase transitions rely on the actual barrier, `Future.get` with a timeout, and assertions. The interrupt case uses a `CountDownLatch` to confirm the thread started before sending the interrupt, rather than sleeping for an arbitrary duration.

The 50ms interval in the timeout test is an **intentional deadline**, not sleeping to hope a thread gets scheduled in a predetermined order.

## 12. Designing a safe multi-phase pipeline

Consider a system with these steps:

1. Workers analyze a chunk.
2. All workers wait for analysis to complete.
3. Each worker aggregates from other sides' chunks.
4. Everyone waits for aggregation to complete.
5. Coordinator publishes results and terminates.

A suitable model:

```text
Phaser registered = number of workers + coordinator

phase 0:
  worker i: analyze(chunk[i])
  all: arriveAndAwaitAdvance()

phase 1:
  worker i: merge(partial results)
  all: arriveAndAwaitAdvance()

phase 2:
  all: arriveAndDeregister()
  phaser terminates when last party deregisters
```

### 12.1. Use arriveAndAwaitAdvance only at dependency boundaries

If all workers must wait for data before proceeding, `arriveAndAwaitAdvance` is clear and maintainable.

If a worker has additional independent work after completing the current stage, it can `arrive` first and `awaitAdvance` later. However, clearly delineate what is independent; never touch the next stage's data early.

### 12.2. Controlling party count alongside the executor

If `N=10` workers are registered yet the executor has only 2 threads, and each worker reaches the barrier before the other 8 get scheduled, the first two threads can become **blocked** and the remaining tasks never run. This bug comes not from `Phaser`, but from **worker/queue sizing design**.

To run a blocking barrier group:

- Ensure enough threads/parallelism so **required parties have a chance to arrive**.
- Or coordinate stages in a way that does not hold workers blocked.
- Do not submit more barrier participants than concurrent execution capacity if all will block before remaining tasks are scheduled.
- Have deadline, shutdown, and failure-propagation policies.

Phaser can be used inside `ForkJoinPool`, though do not assume every work-stealing configuration automatically fixes a wait cycle lacking runnable workers.

### 12.3. Ensuring lifecycle safety on unexpected errors

A task failing before arrival can leave other parties waiting forever. A safe recovery flow typically:

- Records the error cause in a thread-safe structure.
- Has the coordinator call `forceTermination` when wanting to abort the whole group.
- Has workers check `next < 0` or `phaser.isTerminated()` upon release.
- Stops work/rolls back or releases resources per policy.
- Waits for `Future`/threads to finish; never just forceTerminate and return a success result.

Never use `forceTermination` merely to save waiting time during normal phases; it is a termination signal for the entire Phaser.

### 12.4. `onAdvance` runs on the party triggering the phase transition

You can override:

```java
Phaser phaser = new Phaser(3) {
    @Override
    protected boolean onAdvance(int phase, int registeredParties) {
        return phase >= 1 || registeredParties == 0;
    }
};
```

This is an illustrative snippet: once phase 1 completes, the Phaser terminates; the `registeredParties==0` condition preserves default semantics as well. `onAdvance` is executed by the party triggering the phase advance and **should not perform heavy work, wait on this Phaser, or perform reentrant registration/arrival**. If the callback throws an unchecked exception, the phase transition may fail to occur, creating a hard-to-recover state.

## 13. Pitfalls when combining awaitAdvance and arrive

### 13.1. Wrong: using a re-read phase instead of the token

```java
phaser.arrive();
// Another party might have just caused phase 0 -> 1.
phaser.awaitAdvance(phaser.getPhase());
```

If the phase is already 1 when `getPhase()` runs, the caller waits for **phase 1 -> 2** instead of waiting for the phase 0 it arrived in. In a workflow with no next round, this can block the caller indefinitely.

Correct:

```java
int arrivalPhase = phaser.arrive();
phaser.awaitAdvance(arrivalPhase);
```

Passing the token returned by `arrive` ensures you wait for the matching phase. If the phase has already advanced, `awaitAdvance(arrivalPhase)` returns immediately.

### 13.2. Wrong: arriving twice in the same phase

```java
phaser.arrive();
phaser.arriveAndAwaitAdvance();
```

If the same party calls both before the phase advances, it records two arrivals. Java does not automatically bind thread identity to parties, so the bug might not throw an exception at the exact offending line yet still break synchronization at a later step.

### 13.3. Wrong: using arrive when you actually need to wait

```java
writeMyPartialResult();
phaser.arrive();
readEverybodyResults(); // May be too early.
```

If `readEverybodyResults()` depends on all workers, code must wait for the phase to advance first. A bare arrival does not establish happens-before on the consumer side if the consumer does not wait at the proper barrier.

### 13.4. Wrong: awaitAdvance without the party arriving

```java
phaser.awaitAdvance(0);
```

This call **does not decrement the unarrived count**. If this party was supposed to arrive in phase 0, everyone may get stuck waiting for it. Pure `awaitAdvance` is appropriate for an observer with no arrival obligation, or for a party that already called `arrive`.

### 13.5. Wrong: arriving after deregistering

A party that called `arriveAndDeregister` is no longer expected to report arrival in new phases. Continuing to call arrival as if registered can corrupt counts; re-register if logic truly needs to participate in a new phase and the phaser has not terminated.

### 13.6. Wrong: deregistering immediately in the same phase after timeout

When a party already called `arrive()`, receiving a timeout from `awaitAdvanceInterruptibly` does not reset the arrival. Calling `arriveAndDeregister` right away risks a **double arrival**.

The recovery policy should belong to the group coordinator, such as `forceTermination` to signal batch abort and clean up related resources, or waiting until the phase transitions before deregistering cleanly in the new phase.

### 13.7. Wrong: failing to check for a negative phase

If the Phaser has terminated and `arriveAndAwaitAdvance` returns a negative number, processing data as if the group completed normally is wrong. You must distinguish a round succeeding from termination/abort.

### 13.8. Wrong: not enough eligible parties able to run

Registering 6 workers with a fixed pool of 2, where each task blocks at phase 0. The first two workers hold both pool threads while the other four sit queued; `arriveAndAwaitAdvance` does not cause queued tasks to get scheduled. Redesign the concurrency model.

### 13.9. Wrong: using a metric snapshot to decide arrival

A `while(phaser.getUnarrivedParties() > 0)` loop does not replace `awaitAdvance`. Snapshots provide no proper blocking/wakeup protocol and can burn CPU spinning.

### 13.10. Wrong: confusing Phaser with a one-shot task completion counter

If you only need a one-time notification that "N tasks are done", `CountDownLatch` can be simpler. Phaser pays off when you need multiple phases or dynamic membership.

## 14. Comparison with CountDownLatch and CyclicBarrier

| Criterion | `Phaser` | `CountDownLatch` | `CyclicBarrier` |
| --- | --- | --- | --- |
| Reusable across rounds | **Yes** | **No**: latch does not reset | **Yes** |
| Variable participant count | `register`/`arriveAndDeregister` | Fixed one-time count | Fixed parties at constructor |
| Record arrival without waiting | `arrive` | `countDown` | No separate arrival-only API in this sense |
| Arrive and wait | `arriveAndAwaitAdvance` | `await` waits for latch, not arrival | `await` |
| Wait on phase via token | `awaitAdvance` | No phase | Uses internal generation |
| Timeout/interruption | `awaitAdvanceInterruptibly` | `await(timeout)` and interrupt | `await(timeout)` and interrupt |
| Does wait timeout auto-break shared barrier? | **No**: does not auto-mutate Phaser state | Count stays intact | Has broken-barrier semantics |
| Leave subsequent rounds | `arriveAndDeregister` | No dynamic membership equivalent | No standard dynamic deregistration |

Phaser is not automatically "better" than the other two classes in every scenario. If you have only one synchronization pass, `CountDownLatch` is easy to read. If parties are fixed and the pattern is everyone calling `await` together, `CyclicBarrier` can be simpler. Use `Phaser` for multiple phases, dynamic parties, or when separating arrival from waiting.

## 15. Performance, observability, and progress guarantees

### 15.1. A barrier does not make tasks run more concurrently

Adding `arriveAndAwaitAdvance` helps synchronize correctly, yet also forces fast workers to wait for slow workers. Total phase time is roughly governed by **the slowest party** plus scheduling/synchronization overhead.

Do not "optimize" by replacing every `arriveAndAwaitAdvance` with `arrive` if the next step **needs synchronized data**: being fast with wrong results is not a speedup.

### 15.2. Large party counts and tiering

`Phaser` supports **tiering** (trees of parent/child phasers) to reduce contention when party counts are very large. This is a current Java capability, not a deprecated API. Still, this lesson focuses on `arrive` and `arriveAndAwaitAdvance`: before using tiered phasers, master arrival ordering and phase advancement on a single Phaser.

### 15.3. Measure metrics, but don't use metrics for correctness

`getArrivedParties`, `getUnarrivedParties`, `getRegisteredParties`, and `getPhase` can be printed for telemetry/debugging, but being snapshots they must be used responsibly. For reliable synchronization points, use `arriveAndAwaitAdvance` or `awaitAdvance(token)` rather than polling snapshots continuously.

### 15.4. Avoid "overly dense barriers"

Placing a barrier after every tiny operation can let scheduling overhead and waiting for stragglers outweigh parallel speedup. Choose a sufficiently coarse granularity per phase, partition data to reduce contention, and measure wall-clock time/throughput/p95 under realistic workloads.

## 16. Practice exercises with answers

### Exercise 1 — Distinguishing arrive and arriveAndAwaitAdvance

One party calls `arrive()` while the other party has not arrived yet. Does the caller continue immediately?

**Answer:** Yes, once the arrival is recorded (aside from special costs like running the advance callback if it is the final party); it does not wait for other parties. `arriveAndAwaitAdvance()` would wait for the phase to advance.

### Exercise 2 — Calculating unarrived

`Phaser p = new Phaser(3)`, nobody arrived yet. One party calls `arrive()`. What is `getUnarrivedParties` if no other operations occur?

**Answer:** `2`, within the same phase 0. Registered remains 3.

### Exercise 3 — Old phase vs. new phase

Both parties of `Phaser(2)` complete phase 0 together. What number does the first party's `arrive()` report? After the second party's `arriveAndAwaitAdvance()` returns normally on JDK 17, which phase has been reached?

**Answer:** `arrive()` returns `0`, while waiting for the transition reaches `1`; if the Phaser terminated, check for negative phase separately.

### Exercise 4 — Token avoids race

Why is `int p = phaser.arrive(); phaser.awaitAdvance(p);` safer than calling `awaitAdvance(phaser.getPhase())` after arrival?

**Answer:** If the phase advances between the two calls, `getPhase` can return the **new** phase and cause the waiter to wait for the next round. Token `p` is the exact phase to which the arrival applied.

### Exercise 5 — Caller already arrived

A worker called `arrive()` in phase 0, but phase 0 has not advanced yet. Can it call `arriveAndAwaitAdvance()` to wait?

**Answer:** No, because that would record a **second** arrival for the same party in that phase. Use `awaitAdvance(token)` or `awaitAdvanceInterruptibly`.

### Exercise 6 — Waiting only without arriving

`Phaser(2)` has one arrived party; the other party only calls `awaitAdvance(0)`. Does the phase transition?

**Answer:** No, because one arrival is still missing. `awaitAdvance` does not decrement the unarrived count.

### Exercise 7 — Three parties including main

There are two workers and main also calls `arriveAndAwaitAdvance` each phase. Should you initialize `new Phaser(2)` or `new Phaser(3)`?

**Answer:** `new Phaser(3)` if all three parties are responsible for arriving. `2` is only right if main is an observer that does not call arrival.

### Exercise 8 — Arrive does not deregister

A party calls `arrive()` and then the phase transitions. Is it still counted in registered in the next phase?

**Answer:** Yes. It must continue arriving in the next phase or use `arriveAndDeregister` at the appropriate time.

### Exercise 9 — Leaving the group

A worker finishes its work and will not participate in future rounds. Which method fits?

**Answer:** `arriveAndDeregister()`, which both records the current arrival and cancels registration for future phases without waiting.

### Exercise 10 — Timeout does not roll back

A party calls `arrive()` and then `awaitAdvanceInterruptibly(p,100,MILLISECONDS)` times out. Is the old arrival erased?

**Answer:** No. The arrival remains recorded; a wait timeout does not automatically alter Phaser state.

### Exercise 11 — Error recovery

One worker throws an exception before reporting arrival; other workers are waiting at the barrier. What approach releases the waiting group when aborting the whole batch?

**Answer:** The coordinator can call `forceTermination()`, and parties must handle negative phase/termination per the workflow while cleaning up tasks/resources. It has no automatic data-rollback effect.

### Exercise 12 — Interruption

Does `arriveAndAwaitAdvance` throw `InterruptedException` when the waiting thread is interrupted?

**Answer:** No. For interruptible waiting, combine `arrive()` with `awaitAdvanceInterruptibly`.

### Exercise 13 — Party count and thread identity

Does Phaser know "thread A has already registered" to forbid thread A from arriving twice?

**Answer:** No. Phaser manages counts rather than recording per-party IDs. The application must manage party identity at a higher layer.

### Exercise 14 — Snapshot

Does `getUnarrivedParties()==1` guarantee you will always be the last party if you keep doing work?

**Answer:** No. Other threads can mutate state between reading and calling arrival. It is only an observational snapshot.

### Exercise 15 — Last party deregistration

`new Phaser(1)` and the party calls `arriveAndDeregister()`. Does the default Phaser terminate?

**Answer:** Yes; registered drops to 0, default `onAdvance` returns true, and the phaser terminates.

### Exercise 16 — Negative phase

An `arriveAndAwaitAdvance()` call returns a negative number. Can you use that number as a normal round loop index?

**Answer:** No. That is a termination signal; you must stop or handle the error per application contract.

### Exercise 17 — Executor short on workers

There are 10 parties, yet the fixed executor pool has only 2 workers, and the first tasks all wait at the barrier before the remaining 8 tasks get to run. What is the risk?

**Answer:** Starvation/deadlock due to not enough threads for all parties to arrive. Increase/coordinate concurrency appropriately or design non-blocking stages; do not expect Phaser to resolve it automatically.

### Exercise 18 — Memory and publication

Each worker writes to its own array slot before `arriveAndAwaitAdvance`; after the barrier, everyone's results are read. Which mechanism supports visibility?

**Answer:** Memory consistency/happens-before, where actions prior to arrival happen-before the phase advance and actions after the advance. You must still avoid conflicting writes to the same slot.

### Exercise 19 — Choosing the right tool

A system only needs to know once when five independent tasks have finished before continuing. Must you choose Phaser?

**Answer:** No. `CountDownLatch` is usually simpler for one-shot synchronization; Phaser is useful for multiple phases or dynamic parties.

### Exercise 20 — Phase-based waiting method

An unregistered observer wants to know when phase 4 advances. Can it call `awaitAdvance(4)` without arriving?

**Answer:** It can wait as an observer when the current phase is indeed 4; the call records no arrival. However, if the phase is already not 4 or terminated, it returns immediately; the observer must control its assumptions about current phase and rollover.

### Exercise 21 — Reducing barrier granularity

Every single addition has an `arriveAndAwaitAdvance`, making threads wait on each other too much. Should you use `arrive()` to "speed up" regardless of correctness?

**Answer:** No. Choose sufficiently large stages, reduce barrier count where the protocol permits, and then measure. Switching to `arrive` and skipping waiting can corrupt data ordering.

### Exercise 22 — onAdvance

Who executes `onAdvance`, and should you call `arrive` on the same Phaser from inside that callback?

**Answer:** It is run by the party triggering the phase advance. Java does not guarantee defined semantics for registration/arrival/wait operations on the same Phaser from within `onAdvance`; avoid reentrancy and keep the callback lightweight.

## 17. Project adoption checklist

- [ ] Determine the party count and who owns each arrival; **is main a party?**
- [ ] Initialize/register before workers can arrive.
- [ ] Record `arrive` **once per party per phase**.
- [ ] Choose `arrive()` when you only need to report arrival **without waiting immediately**.
- [ ] Choose `arriveAndAwaitAdvance()` if the next stage must wait for all sides.
- [ ] If splitting arrival and waiting, save the **return token from `arrive()`**.
- [ ] Never call `awaitAdvance(phaser.getPhase())` after `arrive` when a phase-advance race exists.
- [ ] Never call `arriveAndAwaitAdvance` after `arrive` for the same party in an unadvanced phase.
- [ ] Understand `awaitAdvance` **does not record an arrival**.
- [ ] Use `awaitAdvanceInterruptibly` when timeouts/interrupts are needed; have a clear failure policy.
- [ ] Do not treat timeouts or `InterruptedException` as having rolled back the arrival turn.
- [ ] If a task fails before the barrier, have an abort/`forceTermination` or safe deregistration mechanism.
- [ ] Every caller checks for termination/negative phase when the workflow can terminate.
- [ ] When leaving future phases, use `arriveAndDeregister` **for exactly one turn**.
- [ ] Do not rely on phantom party identity since Phaser does not verify whether a thread registered.
- [ ] Never use state getters as a transaction/synchronization primitive.
- [ ] Ensure the executor has enough capacity to run all parties that need to arrive.
- [ ] Read shared results only once the barrier has advanced per protocol.
- [ ] Choose `CountDownLatch`/`CyclicBarrier` if simpler for the workload.
- [ ] Do not use Phaser as a mutex protecting competing writes within one phase.
- [ ] When multi-phase termination is needed, consider `onAdvance` and keep the callback bounded.
- [ ] Test at least two phases to verify reusability.
- [ ] Test missing party failures, timeouts, interrupts, termination, and cleanup.
- [ ] Document clearly the difference between `arrive` returning the old phase and the post-`arriveAndAwaitAdvance` result.
- [ ] Run examples on Java 17+, understanding core APIs exist since Java 7 and remain current.

## 18. Official documentation

- [Oracle Java SE 17 — Phaser](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): definitions of phase, `arrive`, `arriveAndAwaitAdvance`, `awaitAdvance`, registration/deregistration, termination, memory consistency, and usage examples.
- [Oracle Java SE 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, `Future`, and shutdown lifecycle.
- [Oracle Java SE 17 — TimeUnit](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units for bounded waits.
- [Oracle Java SE 17 — CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): simpler option for one-shot waiting.
- [Oracle Java SE 17 — CyclicBarrier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): fixed-party barrier.

## 19. Summary

Both `arrive()` and `arriveAndAwaitAdvance()` **record a party's arrival** into Phaser, yet only **`arriveAndAwaitAdvance()` simultaneously waits for the remaining parties so the phase can advance**. Therefore:

- Use `arrive()` when a party needs to signal finishing the current stage and can continue **independent** work; when a barrier is needed, call `awaitAdvance(returnedPhase)`.
- Use `arriveAndAwaitAdvance()` when all parties must meet at the end of a stage to publish results and start a new stage.
- When timeouts or interruptible waits are needed, separate `arrive()` from `awaitAdvanceInterruptibly`; never assume timeout undoes arrival.
- When no longer participating, choose `arriveAndDeregister()` in the right phase; when a batch must abort, the coordinator can use `forceTermination()` per contract.
- Register the right party count, never arrive twice, never leave out a worker, never use snapshots as barrier conditions, and always distinguish negative phase values upon termination.

**`Phaser` remains a useful synchronization tool in modern Java** for multiple rounds with flexible party counts. Using it properly starts with clearly understanding the two actions **"arrive"** and **"arrive and wait"**, not merely memorizing method names.
