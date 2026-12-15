# Java 7 — Concurrent Queues: Thread Interruption, Task Cancellation, and Shutdown Protocols

## 1. Scope and Objectives

`BlockingQueue`, `ConcurrentLinkedQueue`, `SynchronousQueue`, and other concurrent queues let threads exchange work. However, queues do not know when an application should stop. When producers/consumers are waiting, **interrupting a thread**, **canceling a `Future`**, **shutting down an executor**, **signaling end-of-data**, and **reclaiming unprocessed work** are all distinct operations.

This lesson belongs to the parent topic **Concurrent Queues**, directly covering **Thread Interruption, Task Cancellation, and Shutdown Protocols**, using APIs still supported on **Java 17+**. Java concurrent queue APIs predating Java 7 remain applicable today; they are not considered legacy simply because they were introduced earlier.

After finishing this lesson, you will be able to:

- Distinguish blocking `BlockingQueue.take/put` from immediate `offer/poll` and timed overloads.
- Understand that an interrupt is a **cooperative signal**, not a thread kill.
- Catch `InterruptedException` properly and know when to call `Thread.currentThread().interrupt()`.
- Know that `Future.cancel(true)` and `ExecutorService.shutdownNow()` only attempt to stop work; they do not undo side effects.
- Understand that `BlockingQueue` provides no `close()` or `shutdown()`; a separate protocol is needed.
- Design poison pills matching the exact consumer count and issued only after all producers stop submitting work.
- Choose timed `poll` with a stop flag when sentinels are undesirable, enforcing conditions to prevent producer/stop races.
- Avoid treating `queue.isEmpty()` as proof all jobs succeeded, since tasks may still be in-flight.
- Track accepted / queued / in-flight / processed / failed / acknowledged states with a recovery policy.
- Know the differences between bounded, unbounded, zero-capacity, and nonblocking queues.
- Properly manage executor ownership/lifecycle and deadlines.
- Run and understand 16 verified Java 17 programs.

**Core principle:** A queue is only a data structure for exchanging work. Correct shutdown requires a **protocol across producer, consumer, coordinator, and executor owner**.

## 2. Producer–Consumer Lifecycle Model

```text
             [ACCEPTING]
 Producer P1 --------------------> +-----------------+
 Producer P2 --------------------> | BlockingQueue<E>| --> Consumer C1 --> work/ack
                                  +-----------------+ --> Consumer C2 --> work/ack
                                             |
                                      [STOPPING]
       1. Stop accepting new inputs
       2. Stop/join all producers
       3. Drain or handle accepted work
       4. Send enough stop signals / enable stop protocol
       5. Await consumers and collect outcomes
       6. Owner shuts down executor, awaitTermination
       7. Reconcile queued/in-flight/failed items
```

Several states must be distinguished:

| State | Meaning |
| --- | --- |
| Accepted | Producer enqueued successfully; `offer=false` is not accepted |
| Queued | Item still sits in the queue |
| In-flight | Consumer took the item from the queue but has not finished processing |
| Processed | Handler finished business processing |
| Acknowledged | Outcome durably recorded if the system requires it |
| Failed | Handler reported an error or was canceled; may require retry |
| Stop ingress | Reject new incoming requests |
| Producers done | No producer can enqueue anything further past the cutoff |
| Consumers done | Worker loops exited and Futures were collected |
| Executor terminated | Pool is shut down and threads/tasks have finished |

**`queue.isEmpty() == true` does not mean `allProcessed == true`.** Once an item is retrieved via `take`, it disappears from the queue even if the handler subsequently fails.

## 3. `BlockingQueue` Operations When Full or Empty

Java 17 `BlockingQueue<E>` groups operations into four forms:

| | Throws exception | Returns immediately | Blocks indefinitely | Timed wait |
| --- | --- | --- | --- | --- |
| Insert item | `add(e)` | `offer(e)` | `put(e)` | `offer(e, time, unit)` |
| Remove item | `remove()` | `poll()` | `take()` | `poll(time, unit)` |
| Inspect head | `element()` | `peek()` | — | — |

When a bounded queue is **full**, `offer(e)` returns `false`, `add(e)` throws `IllegalStateException`, `put(e)` waits for space, and timed `offer` returns `false` on timeout.

When a queue is **empty**, `poll()` returns `null`, `remove()` throws `NoSuchElementException`, `take()` waits for an item, and timed `poll` returns `null` on timeout.

`put`, `take`, and both timed overloads can throw `InterruptedException`. The immediate overloads `offer(e)`/`poll()` **do not wait** for queue state changes.

### 3.1. Do Not Use `null` as `STOP`

`BlockingQueue` **rejects `null` elements**. `poll()` uses `null` to indicate no item is available, so `q.put(null)` cannot serve as "end-of-stream"; use a non-null typed token or an external signal.

### 3.2. Do Not Use `isEmpty` Followed by `take`

```java
if (!queue.isEmpty()) {
    queue.take();
}
```

This is an **anti-pattern snippet**: another thread can remove the item after `isEmpty`, causing `take` to block anyway. To take immediately, call `poll()`; to wait with a deadline, call `poll(timeout, unit)`.

## 4. Program A — `QueueOperationsDemo.java`

```java
import java.util.concurrent.*;

public final class QueueOperationsDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   boolean first = q.offer("A");
   boolean second = q.offer("B");
   boolean addThrew = false;
   try { q.add("C"); }
   catch (IllegalStateException ex) { addThrew = true; }
   boolean timedOffer = q.offer("D", 30, TimeUnit.MILLISECONDS);
   String taken = q.take();
   boolean emptyPoll = q.poll() == null;
   boolean timedEmpty = q.poll(30, TimeUnit.MILLISECONDS) == null;
   System.out.println("offerFirst=" + first);
   System.out.println("offerSecond=" + second);
   System.out.println("addFullRejected=" + addThrew);
   System.out.println("timedOfferFull=" + timedOffer);
   System.out.println("take=" + taken);
   System.out.println("pollEmpty=" + emptyPoll);
   System.out.println("timedPollEmpty=" + timedEmpty);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 QueueOperationsDemo.java
java QueueOperationsDemo
```

Verified stdout:

```text
offerFirst=true
offerSecond=false
addFullRejected=true
timedOfferFull=false
take=A
pollEmpty=true
timedPollEmpty=true
```

With capacity 1, the queue accepts only `A`. `offer("B")` returns `false`, `add("C")` throws, and timed `offer` expires because there is no consumer. After `take`, the queue is empty, so `poll` returns `null`.

**Never ignore a `false` return:** if a producer skips checking `offer`'s result, it may report "job sent" even though the queue rejected it. Bounded queues provide backpressure, but callers must handle the outcome.

## 5. `Thread.interrupt` Is Not a Kill

`Thread.interrupt()` sets the interruption signal; blocking operations like `BlockingQueue.take()` and `BlockingQueue.put()` throw `InterruptedException` while waiting.

When a consumer is interrupted:
- It can stop `take` and exit its loop.
- It **does not automatically close the queue** or interrupt other consumers.
- It must report its outcome/cancellation to the coordinator if business rules require it.
- If catching `InterruptedException` at a task exit boundary, usually restore the flag with `Thread.currentThread().interrupt()`.

When a producer is interrupted during `put`, the item being enqueued **must not be assumed accepted simply because the call was invoked**. Track request outcomes and job IDs.

### 5.1. Catching the Exception and Looping Forever Is a Bug

```java
for (;;) {
    try {
        queue.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Continuing endlessly is wrong.
    }
}
```

This is an illustrative anti-pattern. With the interrupt flag remaining set, the next `take` may immediately throw again, creating a busy loop. When deciding to stop, **`break`/`return`**; when deciding to continue, apply an explicit interruption policy.

## 6. Program B — `InterruptTakeDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class InterruptTakeDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   CountDownLatch ready = new CountDownLatch(1);
   AtomicBoolean caught = new AtomicBoolean();
   AtomicBoolean restored = new AtomicBoolean();
   Thread worker = new Thread(() -> {
     ready.countDown();
     try { q.take(); }
     catch (InterruptedException e) {
       caught.set(true);
       Thread.currentThread().interrupt();
       restored.set(Thread.currentThread().isInterrupted());
     }
   });
   try {
     worker.start();
     if (!ready.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     worker.interrupt();
     worker.join(5000);
     if (worker.isAlive()) throw new IllegalStateException("worker still alive");
     System.out.println("caughtInterrupt=" + caught.get());
     System.out.println("restoredFlag=" + restored.get());
     System.out.println("queueEmpty=" + q.isEmpty());
     System.out.println("workerExited=" + (!worker.isAlive()));
   } finally {
     worker.interrupt();
     worker.join(5000);
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InterruptTakeDemo.java
java InterruptTakeDemo
```

Verified stdout:

```text
caughtInterrupt=true
restoredFlag=true
queueEmpty=true
workerExited=true
```

The worker is interrupted and exits `take` via exception. The demo restores the interrupt flag and leaves the thread. The queue stays empty; no implicit queue-closed state exists.

**Test determinism:** `ready` confirms only that the worker started; the interrupt may arrive just before or inside `take`, both of which are valid. Never assume the thread scheduler finishes within a fixed number of milliseconds.

## 7. Producer Blocked in `put` When the Queue Is Full

If consumers stop while a producer is calling `put` on a full bounded queue, the producer can wait forever. Therefore, shutdown must plan for **both producers and consumers**, not merely send `STOP` to one side.

## 8. Program C — `InterruptPutDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class InterruptPutDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   q.put("A");
   CountDownLatch ready = new CountDownLatch(1);
   AtomicBoolean interrupted = new AtomicBoolean();
   AtomicBoolean restored = new AtomicBoolean();
   Thread producer = new Thread(() -> {
     ready.countDown();
     try { q.put("B"); }
     catch (InterruptedException e) {
       interrupted.set(true);
       Thread.currentThread().interrupt();
       restored.set(Thread.currentThread().isInterrupted());
     }
   });
   try {
     producer.start();
     if (!ready.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     producer.interrupt();
     producer.join(5000);
     if (producer.isAlive()) throw new IllegalStateException();
     System.out.println("putInterrupted=" + interrupted.get());
     System.out.println("restoredFlag=" + restored.get());
     System.out.println("headRemains=" + q.take());
     System.out.println("secondNotEnqueued=" + q.isEmpty());
   } finally {
     producer.interrupt();
     producer.join(5000);
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InterruptPutDemo.java
java InterruptPutDemo
```

Verified stdout:

```text
putInterrupted=true
restoredFlag=true
headRemains=A
secondNotEnqueued=true
```

`A` already fills capacity; the producer attempts `put("B")` and is interrupted, so `B` is not enqueued in this scenario. **Do not generalize** that canceling a producer undoes previously completed enqueues.

## 9. `Future.cancel`: Canceling a Task Is Not Canceling the Entire Queue

`ExecutorService.submit` returns a `Future`. In Java 17:

- `cancel(false)` can prevent a task **not yet started** from running; it does not request interrupting a running task.
- `cancel(true)` attempts to interrupt the thread running the task if known to the implementation.
- `isCancelled` indicates the future was canceled per contract; it does not confirm cleanup code or side effects stopped immediately.
- `Future.get` on a canceled `Future` throws `CancellationException`.
- A `Future.get(timeout)` timeout **does not automatically cancel** the task.
- Canceling a consumer task does not automatically drain or remove business jobs still sitting in the queue.
- A job already retrieved via `take` does not automatically return to the queue if the task is canceled.

`Thread.interrupt` and `Future.cancel` should form part of a **cooperative cancellation protocol**: handlers honor the signal, clean up, and owners track in-flight work.

## 10. Program D — `FutureCancellationDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class FutureCancellationDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   CountDownLatch entered = new CountDownLatch(1);
   CountDownLatch exited = new CountDownLatch(1);
   AtomicBoolean observed = new AtomicBoolean();
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<Integer> f = pool.submit(() -> {
       entered.countDown();
       try { q.take(); return 1; }
       catch (InterruptedException e) {
         observed.set(true);
         Thread.currentThread().interrupt();
         return -1;
       } finally { exited.countDown(); }
     });
     if (!entered.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     boolean requested = f.cancel(true);
     if (!exited.await(5, TimeUnit.SECONDS))
       throw new IllegalStateException("worker stuck");
     System.out.println("cancelRequested=" + requested);
     System.out.println("futureCancelled=" + f.isCancelled());
     System.out.println("workerObservedInterrupt=" + observed.get());
     System.out.println("queueEmpty=" + q.isEmpty());
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FutureCancellationDemo.java
java FutureCancellationDemo
```

Verified stdout:

```text
cancelRequested=true
futureCancelled=true
workerObservedInterrupt=true
queueEmpty=true
```

The test checks not only `isCancelled` but also awaits `exited` to verify the worker actually caught the interrupt. Even though the task caught it and returned `-1`, the `Future` is canceled, so callers cannot call `get` to obtain `-1` as a successful result.

## 11. Canceling a Queued Task Without Interrupting the Running Worker

When an executor has only one busy worker, a second `Future` waits in the executor's internal queue. `cancel(false)` can prevent that second `Future` from running. Distinguish the **executor task queue** from the business **`BlockingQueue`**.

## 12. Program E — `CancelQueuedTaskDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class CancelQueuedTaskDemo {
 public static void main(String[] args) throws Exception {
   ExecutorService pool = Executors.newSingleThreadExecutor();
   CountDownLatch started = new CountDownLatch(1);
   CountDownLatch release = new CountDownLatch(1);
   AtomicBoolean queuedRan = new AtomicBoolean();
   try {
     Future<?> first = pool.submit(() -> {
       started.countDown();
       release.await();
       return null;
     });
     if (!started.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     Future<?> second = pool.submit(() -> {
       queuedRan.set(true);
       return null;
     });
     boolean cancelled = second.cancel(false);
     release.countDown();
     first.get(5, TimeUnit.SECONDS);
     pool.shutdown();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
     System.out.println("cancelQueued=" + cancelled);
     System.out.println("futureCancelled=" + second.isCancelled());
     System.out.println("queuedTaskRan=" + queuedRan.get());
   } finally {
     release.countDown();
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CancelQueuedTaskDemo.java
java CancelQueuedTaskDemo
```

Verified stdout:

```text
cancelQueued=true
futureCancelled=true
queuedTaskRan=false
```

`first` occupies the worker until main releases the latch, so `second` is canceled before having a chance to run. Never assert executor queue length as a fixed output, as implementations vary.

## 13. Poison Pill Stop Signal

`BlockingQueue` **has no close method**. For FIFO queues, a graceful protocol often uses a **non-null `STOP` token**:

```text
[legitimate-job-1] [legitimate-job-2] [STOP]
             consumer take -> process 1 -> process 2 -> STOP -> exit
```

Key conditions:

1. **No producer enqueues anything after `STOP`**.
2. The consumer takes `STOP` and **exits** without treating the token as a business payload.
3. With N independent consumers, **N tokens** are typically needed (or a proven forwarding protocol).
4. The queue must have space or consumers must keep progressing so `put(STOP)` does not block forever.
5. Never use `null` as `STOP`.
6. Never use a `STOP` value that a user could also send unless distinguished by type/identity.
7. `STOP` on priority/delay queues may not sort behind all work; FIFO ordering cannot be assumed there.

### 13.1. Prefer Typed Messages

Java 17 supports `record` and sealed types to model `WorkMessage` distinctly from `StopMessage`. In the simple demo below, a unique `String` object serves as a sentinel; `item == STOP` compares **object identity**, not user text equality.

## 14. Program F — `PoisonPillOneDemo.java`

```java
import java.util.concurrent.*;

public final class PoisonPillOneDemo {
 private static final String STOP = new String("STOP");
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(3);
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<String> f = pool.submit(() -> {
       StringBuilder out = new StringBuilder();
       while (true) {
         String item = q.take();
         if (item == STOP) return out.toString();
         out.append(item);
       }
     });
     q.put("A");
     q.put("B");
     q.put(STOP);
     String result = f.get(5, TimeUnit.SECONDS);
     System.out.println("processed=" + result);
     System.out.println("queueEmpty=" + q.isEmpty());
     System.out.println("stopWasLast=true");
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PoisonPillOneDemo.java
java PoisonPillOneDemo
```

Verified stdout:

```text
processed=AB
queueEmpty=true
stopWasLast=true
```

`STOP` follows `A` and `B` in the FIFO queue. The consumer returns after seeing the token. In a multi-producer system, the coordinator must **wait for all producers to finish** before sending the final token.

## 15. Two Consumers Require Two `STOP` Tokens

If you send only one `STOP` to two consumers waiting in `take`, one worker exits and the other keeps waiting forever. `executor.shutdown()` does not supply a second token on the queue's behalf.

```text
Queue: [job1][job2][STOP][STOP]
C1: work ... takes STOP -> exits
C2: work ... takes STOP -> exits
```

Do not try to predict which jobs C1 handles; scheduling is nondeterministic. Verify outcomes via job IDs and Futures instead of hardcoding consumer order.

## 16. Program G — `MultiConsumerStopDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.*;

public final class MultiConsumerStopDemo {
 record Job(int id, boolean stop) {}
 public static void main(String[] args) throws Exception {
   BlockingQueue<Job> q = new ArrayBlockingQueue<>(8);
   Job STOP = new Job(-1, true);
   for (int i = 1; i <= 6; i++) q.add(new Job(i, false));
   q.add(STOP);
   q.add(STOP);
   Set<Integer> seen = ConcurrentHashMap.newKeySet();
   AtomicInteger processed = new AtomicInteger();
   AtomicInteger stopped = new AtomicInteger();
   ExecutorService pool = Executors.newFixedThreadPool(2);
   try {
     Callable<Void> consumer = () -> {
       while (true) {
         Job j = q.take();
         if (j.stop()) {
           stopped.incrementAndGet();
           return null;
         }
         if (!seen.add(j.id()))
           throw new AssertionError("duplicate " + j.id());
         processed.incrementAndGet();
       }
     };
     Future<Void> a = pool.submit(consumer);
     Future<Void> b = pool.submit(consumer);
     a.get(5, TimeUnit.SECONDS);
     b.get(5, TimeUnit.SECONDS);
     System.out.println("processed=" + processed.get());
     System.out.println("unique=" + seen.size());
     System.out.println("stoppedConsumers=" + stopped.get());
     System.out.println("queueEmpty=" + q.isEmpty());
     System.out.println("allIdsPresent=" +
       seen.equals(Set.of(1,2,3,4,5,6)));
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MultiConsumerStopDemo.java
java MultiConsumerStopDemo
```

Verified stdout:

```text
processed=6
unique=6
stoppedConsumers=2
queueEmpty=true
allIdsPresent=true
```

Two `STOP` tokens are placed **after six jobs**, with capacity 8 so setup does not block. Both workers exit; 6 distinct jobs are processed. **Never** rely on which consumer finishes first or how many items each handles.

Note: `record` is Java 16+ and valid under `--release 17`. For projects strictly compiling on original Java 7, use a plain class instead of `record`; this guide uses Java 17 as its baseline.

## 17. Multiple Producers: Join All Producers Before Sending `STOP`

Suppose P1 is still calling `put` when the coordinator sends `STOP` because P2 just finished. Consumers may see `STOP` ahead of P1's late item, leaving that item stranded. Therefore:

- Close ingress and stop creating new jobs.
- Wait for **all** producer Futures to succeed, or apply a policy for failed producers.
- Only then send the required `STOP` tokens.
- Wait for all consumer Futures and verify outcomes.

**An `AtomicBoolean` stop flag alone does not eliminate races.** A producer might read `accepting == true` and get preempted; the coordinator sets it false and sends `STOP`; then the producer resumes and calls `offer(job)`. You need a lifecycle gate or actual producer joining.

## 18. Program H — `ProducerCompletionDemo.java`

```java
import java.util.concurrent.*;
import java.util.*;

public final class ProducerCompletionDemo {
 private static final String STOP = new String("STOP");
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(3);
   ExecutorService producers = Executors.newFixedThreadPool(2);
   ExecutorService consumers = Executors.newSingleThreadExecutor();
   try {
     Future<Set<String>> received = consumers.submit(() -> {
       Set<String> found = new TreeSet<>();
       while (true) {
         String item = q.take();
         if (item == STOP) return found;
         found.add(item);
       }
     });
     Future<?> one = producers.submit(() -> {
       q.put("P1");
       return null;
     });
     Future<?> two = producers.submit(() -> {
       q.put("P2");
       return null;
     });
     one.get(5, TimeUnit.SECONDS);
     two.get(5, TimeUnit.SECONDS);
     q.put(STOP);
     Set<String> result = received.get(5, TimeUnit.SECONDS);
     System.out.println("received=" + result);
     System.out.println("allProducersDone=true");
     System.out.println("queueEmpty=" + q.isEmpty());
   } finally {
     producers.shutdownNow();
     consumers.shutdownNow();
     if (!producers.awaitTermination(5, TimeUnit.SECONDS) ||
         !consumers.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ProducerCompletionDemo.java
java ProducerCompletionDemo
```

Verified stdout:

```text
received=[P1, P2]
allProducersDone=true
queueEmpty=true
```

Do not guess the enqueue order of P1/P2; `TreeSet` ensures deterministic output. The coordinator waits for both producers to finish before sending `STOP`. If a producer Future fails, the owner must determine which work was accepted vs. unaccepted rather than blindly reporting completion.

## 19. Timed `poll` and Stop Flag Instead of Poison Pills

A consumer loop can look like:

```java
while (accepting.get() || !queue.isEmpty()) {
    E item = queue.poll(100, TimeUnit.MILLISECONDS);
    if (item != null) process(item);
}
```

This is **pseudocode**: `E`, `queue`, `accepting`, and `process` need declarations. The idea is that the consumer wakes up periodically to check the stop condition without needing a `STOP` token.

**Safety condition:** `accepting = false` must be set only when **no producer can possibly enqueue anymore**. If set to false while producers are still running, a consumer could see an empty queue and exit right before a producer enqueues an item.

Timed `poll` avoids busy-spinning, yet **the poll timeout does not bound the execution time of `process(item)`**.

## 20. Program I — `TimedPollStopDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class TimedPollStopDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(2);
   AtomicBoolean accepting = new AtomicBoolean(true);
   CountDownLatch received = new CountDownLatch(1);
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<String> worker = pool.submit(() -> {
       StringBuilder sb = new StringBuilder();
       while (accepting.get() || !q.isEmpty()) {
         String item = q.poll(50, TimeUnit.MILLISECONDS);
         if (item != null) {
           sb.append(item);
           received.countDown();
         }
       }
       return sb.toString();
     });
     q.put("A");
     if (!received.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     accepting.set(false);
     System.out.println("processed=" + worker.get(5, TimeUnit.SECONDS));
     System.out.println("finishedWithoutPoison=true");
     System.out.println("queueEmpty=" + q.isEmpty());
   } finally {
     accepting.set(false);
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TimedPollStopDemo.java
java TimedPollStopDemo
```

Verified stdout:

```text
processed=A
finishedWithoutPoison=true
queueEmpty=true
```

Main is the sole producer; it waits for the worker to receive `A` before setting `false`. No other producer can add items. Real multi-producer systems need an explicit stop/join protocol; do not take this example as proof that an `AtomicBoolean` alone handles every race.

## 21. `ExecutorService.shutdown()` Does Not Wake `queue.take()`

`ExecutorService.shutdown()` rejects **new task submissions to the executor**, while allowing already-submitted tasks to continue. It **does not** put a `BlockingQueue` into a closed state and does not send `STOP`.

```text
Consumer task: q.take() on empty queue, waiting
Owner: executor.shutdown()
Consumer task: still waiting
Owner: executor.awaitTermination(40ms) -> false
Coordinator: q.put(STOP)
Consumer task: returns
Owner: awaitTermination(...) -> true
```

Shutting down an executor and terminating a business queue are **two separate protocols**. Stop producers/consumers first and then have the owner close the executor, or at least send signals allowing internal tasks to finish.

## 22. Program J — `GracefulExecutorDemo.java`

```java
import java.util.concurrent.*;

public final class GracefulExecutorDemo {
 private static final String STOP = new String("STOP");
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   ExecutorService pool = Executors.newSingleThreadExecutor();
   CountDownLatch ready = new CountDownLatch(1);
   try {
     Future<String> f = pool.submit(() -> {
       ready.countDown();
       while (true) {
         String item = q.take();
         if (item == STOP) return "stopped";
       }
     });
     if (!ready.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     pool.shutdown();
     boolean early = pool.awaitTermination(40, TimeUnit.MILLISECONDS);
     q.put(STOP);
     String answer = f.get(5, TimeUnit.SECONDS);
     boolean later = pool.awaitTermination(5, TimeUnit.SECONDS);
     System.out.println("terminatedBeforeSignal=" + early);
     System.out.println("consumerResult=" + answer);
     System.out.println("terminatedAfterSignal=" + later);
   } finally {
     q.offer(STOP);
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 GracefulExecutorDemo.java
java GracefulExecutorDemo
```

Verified stdout:

```text
terminatedBeforeSignal=false
consumerResult=stopped
terminatedAfterSignal=true
```

`executor.shutdown()` does not affect the separate queue. Main can still call `q.put(STOP)` after shutting down the executor because that is **not** submitting a task to the executor. Only once the consumer receives `STOP` does the executor finish.

## 23. `ExecutorService.shutdownNow()`: Best Effort, No Rollback

`shutdownNow()` typically attempts to stop unstarted tasks and interrupt running tasks, then **returns immediately**. It does not wait for termination automatically; call `awaitTermination`.

What it does NOT promise:

- Does not guarantee stopping CPU-bound jobs that ignore interrupts.
- Does not guarantee rolling back database or file writes already performed.
- Does not guarantee a uniform pending-task list across all implementations.
- `ForkJoinPool.shutdownNow()` has its own contract, returning an empty list on Java 17.
- Does not close business queues or discard items inside them.

`ThreadPoolExecutor` and `ForkJoinPool` differ in detailed behavior. Retain job IDs/Futures at the application layer if retries are needed.

## 24. Program K — `ImmediateShutdownDemo.java`

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class ImmediateShutdownDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(1);
   ExecutorService pool = Executors.newSingleThreadExecutor();
   CountDownLatch entered = new CountDownLatch(1);
   CountDownLatch exited = new CountDownLatch(1);
   AtomicBoolean interrupted = new AtomicBoolean();
   try {
     Future<?> f = pool.submit(() -> {
       entered.countDown();
       try { q.take(); }
       catch (InterruptedException ex) {
         interrupted.set(true);
         Thread.currentThread().interrupt();
       } finally { exited.countDown(); }
     });
     if (!entered.await(5, TimeUnit.SECONDS)) throw new AssertionError();
     pool.shutdownNow();
     if (!exited.await(5, TimeUnit.SECONDS))
       throw new IllegalStateException("not exited");
     boolean done = pool.awaitTermination(5, TimeUnit.SECONDS);
     System.out.println("consumerSawInterrupt=" + interrupted.get());
     System.out.println("workerExited=" + (exited.getCount() == 0));
     System.out.println("poolTerminated=" + done);
     System.out.println("queueStillEmpty=" + q.isEmpty());
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ImmediateShutdownDemo.java
java ImmediateShutdownDemo
```

Verified stdout:

```text
consumerSawInterrupt=true
workerExited=true
poolTerminated=true
queueStillEmpty=true
```

In the demo, there is no unprocessed business item; `shutdownNow` makes the blocked `take` throw. In production, if a consumer is inside `process(job)`, interruption may not stop logic instantly; build cancellation checkpoints and recovery policies.

## 25. Empty Queue Does Not Mean Processed: Errors After `take()`

```java
Job job = queue.take();
process(job);
```

This is pseudocode requiring a `Job` class and `process` handler. `take` has already removed the item, so if `process` throws or the process crashes, the queue **does not re-enqueue it automatically**. Therefore:

- Track accepted/queued/in-flight/processed/failed counts separately.
- Track job ID, attempts, error category, and retry policy.
- If survival across process crashes is needed, use a durable broker/job store and acknowledgments.
- If exactly-once business effects are needed, use idempotency/transactions/dedup; an in-heap queue does not provide them.
- Never blindly re-offer when partial side effects may have occurred.

## 26. Program L — `FailedConsumerDemo.java`

```java
import java.util.concurrent.*;

public final class FailedConsumerDemo {
 public static void main(String[] args) throws Exception {
   BlockingQueue<String> q = new LinkedBlockingQueue<>(2);
   q.put("BAD");
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<Integer> consumer = pool.submit(() -> {
       String value = q.take();
       if (value.equals("BAD"))
         throw new IllegalStateException("failed-item");
       return 1;
     });
     boolean failed = false;
     try { consumer.get(5, TimeUnit.SECONDS); }
     catch (ExecutionException e) {
       failed = e.getCause() instanceof IllegalStateException;
     }
     System.out.println("failureObserved=" + failed);
     System.out.println("itemAlreadyRemoved=" + q.isEmpty());
     System.out.println("queueNotDurable=true");
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FailedConsumerDemo.java
java FailedConsumerDemo
```

Verified stdout:

```text
failureObserved=true
itemAlreadyRemoved=true
queueNotDurable=true
```

The queue is empty because the consumer already took `BAD`; the `Future` reports the error via `ExecutionException`. Never infer successful business work from `q.isEmpty() == true`.

## 27. `drainTo` Takes Only What Remains in the Queue

`BlockingQueue.drainTo(collection, maxElements)` transfers at most `maxElements` items **currently available** into a collection. It **does not** reclaim items already taken and being processed by consumers.

Warnings:

- If producers are still enqueuing, draining does not close the queue; new items can keep arriving.
- If the target collection throws an exception during insertion, items may be transferred partially.
- Under concurrency, `size`/`remainingCapacity` are not fixed snapshots.
- Poison tokens can be drained accidentally, leaving consumers waiting.
- Never treat `drainTo` as a persisted checkpoint or transaction.

## 28. Program M — `DrainToDemo.java`

```java
import java.util.concurrent.*;
import java.util.*;

public final class DrainToDemo {
 public static void main(String[] args) {
   BlockingQueue<String> q = new ArrayBlockingQueue<>(4);
   q.add("A");
   q.add("B");
   q.add("C");
   q.add("D");
   List<String> drained = new ArrayList<>();
   int removed = q.drainTo(drained, 2);
   System.out.println("removed=" + removed);
   System.out.println("drained=" + drained);
   System.out.println("queueHead=" + q.peek());
   System.out.println("remaining=" + q.size());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DrainToDemo.java
java DrainToDemo
```

Verified stdout:

```text
removed=2
drained=[A, B]
queueHead=C
remaining=2
```

No concurrent producers or consumers run during this drain, so the result is deterministic. In concurrent systems, coordinate before using `drainTo` for recovery.

## 29. Memory Publication Through `BlockingQueue`

Java 17 guarantees **memory consistency**: actions prior to a producer placing an object into a concurrent queue **happen-before** actions by a consumer subsequent to accessing or removing that object.

Thus, the producer writes message fields and calls `put`; the consumer calls `take` and reads fields seeing the published writes. This does **not** make post-`put` object mutations automatically thread-safe; keep data immutable or coordinate synchronization properly.

## 30. Program N — `MemoryVisibilityQueueDemo.java`

```java
import java.util.concurrent.*;

public final class MemoryVisibilityQueueDemo {
 static final class Message { int data; }
 public static void main(String[] args) throws Exception {
   BlockingQueue<Message> q = new ArrayBlockingQueue<>(1);
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<Integer> received = pool.submit(() -> q.take().data);
     Message msg = new Message();
     msg.data = 42;
     q.put(msg);
     int result = received.get(5, TimeUnit.SECONDS);
     System.out.println("readValue=" + result);
     System.out.println("publishedBeforePut=" + (result == 42));
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MemoryVisibilityQueueDemo.java
java MemoryVisibilityQueueDemo
```

Verified stdout:

```text
readValue=42
publishedBeforePut=true
```

`Message.data` is not declared `volatile`, yet it is written before `put` and read after `take`, so the memory-ordering contract applies. Published data does not imply the business handler has acked or committed.

## 31. `SynchronousQueue`: Unbuffered Handoff

`SynchronousQueue` has capacity **0** and stores no elements internally. Each `put(e)` needs a matching `take()`; without a receiver, `offer(e)` returns false immediately.

Shutdown is riskier with poison tokens:

- If no consumer remains, `put(STOP)` can block forever.
- `remainingCapacity() == 0` and `size() == 0` do not mean it cannot hand off.
- Never measure queue backlog via `SynchronousQueue.size()`.
- When using timed `offer` to send `STOP`, handle `false` and track live consumer status.

## 32. Program O — `SynchronousHandoffDemo.java`

```java
import java.util.concurrent.*;

public final class SynchronousHandoffDemo {
 public static void main(String[] args) throws Exception {
   SynchronousQueue<String> q = new SynchronousQueue<>(true);
   boolean withoutReceiver = q.offer("X");
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<String> produced = pool.submit(() -> {
       q.put("Y");
       return "sent";
     });
     String got = q.take();
     String producerResult = produced.get(5, TimeUnit.SECONDS);
     System.out.println("offerWithoutReceiver=" + withoutReceiver);
     System.out.println("received=" + got);
     System.out.println("producerResult=" + producerResult);
     System.out.println("remainingCapacity=" + q.remainingCapacity());
     System.out.println("size=" + q.size());
   } finally {
     pool.shutdownNow();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SynchronousHandoffDemo.java
java SynchronousHandoffDemo
```

Verified stdout:

```text
offerWithoutReceiver=false
received=Y
producerResult=sent
remainingCapacity=0
size=0
```

`offer("X")` fails because no receiver is ready; when the producer calls `put("Y")` and main calls `take`, data is handed off directly. Nothing stays inside an internal queue.

## 33. `ConcurrentLinkedQueue` Has No `take`/`put`

`ConcurrentLinkedQueue` is a nonblocking, unbounded FIFO queue; it provides `offer`, `poll`, and `peek`, but **does not implement `BlockingQueue`**, so it has no `take`/`put`/timed `poll`.

- `while (q.poll() == null)` can busy-spin and burn CPU.
- `size()` is not constant-time and may be inaccurate under concurrent mutations.
- If consumers must sleep while waiting, use a `BlockingQueue` or external signaling such as a `Semaphore`.
- Because it is unbounded, enforce producer rate/backpressure at the application layer.
- Nonblocking does not mean native close or guaranteed cancellation.

## 34. Program P — `ConcurrentLinkedQueueDemo.java`

```java
import java.util.concurrent.*;

public final class ConcurrentLinkedQueueDemo {
 public static void main(String[] args) {
   ConcurrentLinkedQueue<String> q = new ConcurrentLinkedQueue<>();
   q.offer("A");
   q.offer("B");
   System.out.println("peek=" + q.peek());
   System.out.println("first=" + q.poll());
   System.out.println("second=" + q.poll());
   System.out.println("pollEmpty=" + (q.poll() == null));
   System.out.println("supportsBlockingTake=false");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConcurrentLinkedQueueDemo.java
java ConcurrentLinkedQueueDemo
```

Verified stdout:

```text
peek=A
first=A
second=B
pollEmpty=true
supportsBlockingTake=false
```

`supportsBlockingTake=false` is printed by the demo as an API reminder, not a reflection test. Do not write `q.take()` on `ConcurrentLinkedQueue` expecting it to compile.

## 35. Different Queue Types Require Different Shutdown Protocols

| Queue | Backpressure/capacity | Notes |
| --- | --- | --- |
| `ArrayBlockingQueue(n)` | Bounded, FIFO | Poison after jobs once producers stop |
| `LinkedBlockingQueue(n)` | Bounded, FIFO | Can use the same protocol |
| `LinkedBlockingQueue()` | Default `Integer.MAX_VALUE` | Practically near-unbounded, memory risk |
| `SynchronousQueue` | Capacity 0, handoff | `STOP` requires a concurrently waiting consumer |
| `ConcurrentLinkedQueue` | Unbounded, nonblocking | No `take`; needs wakeup mechanism |
| `PriorityBlockingQueue` | Unbounded, priority | `STOP` may be retrieved ahead of jobs |
| `DelayQueue` | Unbounded, delayed items | `STOP` may be delayed or taken out of order |
| `LinkedTransferQueue` | Unbounded, transfer semantics | `transfer` can wait for receiver; does not auto-close |
| `LinkedBlockingDeque` | Optionally bounded, double-ended | Pick matching enqueue/dequeue ends; avoid inverting `STOP` |

For priority/time-ordered queues, **never** mechanically apply FIFO poison-pill logic. Use a protocol confirming all required work finished, or external cancellation/stop conditions.

## 36. Ordered Graceful Shutdown Protocol

A recommended workflow for a **FIFO `BlockingQueue`**, multiple producers, and N consumers:

```text
[1] STOP_INGRESS
    -> reject new business work

[2] STOP + JOIN_PRODUCERS
    -> no thread can enqueue past cutoff
    -> collect outcomes of producer Futures

[3] DRAIN_ACCEPTED_WORK
    -> consumers keep processing already-accepted jobs
    -> coordinator inserts N STOP tokens behind jobs, if using sentinels
    -> put/offer of tokens must be checked, with deadlines if needed

[4] JOIN_CONSUMERS
    -> await N consumer Futures, handle ExecutionException/Cancellation
    -> verify accepted / processed / failed / pending

[5] SHUTDOWN_OWNED_EXECUTORS
    -> shutdown(), awaitTermination(deadline)
    -> if stuck, escalate to shutdownNow() per policy
    -> still account for unfinished items

[6] RECONCILE
    -> retry/dead-letter/ack per business contract
```

### 36.1. Who Has Authority to Send `STOP`?

The coordinator/owner knows **when producers finish** and **how many consumers must stop**. An individual producer should not send `STOP` upon finishing while other producers can still enqueue.

### 36.2. A Full Bounded Queue Stalls `STOP`

`put(STOP)` can block when the queue is full and consumers stop progressing. When shutdown needs a deadline, use `offer(STOP, timeout, unit)` and check `false`; if that fails, report failure/abort per policy. Never log "stopped" when the token was not accepted.

### 36.3. Do Not Use `queue.isEmpty` as a Join

As soon as a consumer takes the last item, the queue can be empty even while the handler is still executing. Await consumer Futures and job acknowledgements, not `size`/`isEmpty` alone.

### 36.4. Race Between `accepting` and `offer`

`if (accepting.get()) q.offer(job)` is not atomic with the coordinator's `accepting.set(false)`. A producer can pass the check and enqueue late after `STOP`. Use a lifecycle gate / producer join, not just a boolean.

## 37. Abort, Deadlines, and Recovery

If a deadline expires or the system hits an unrecoverable failure:

1. Close ingress and prevent producers from creating new work.
2. Signal cancellation to coordinator-owned worker tasks/Futures.
3. Wait for workers to respond to interrupt/cancellation if applicable.
4. Executor owner calls `shutdownNow()` when policy dictates.
5. Call `awaitTermination` with a timeout and inspect the return value.
6. Reclaim pending items in the queue when appropriate, remembering in-flight work remains.
7. Record failed job IDs, and retry/dead-letter from durable storage if needed.

`shutdownNow()` **does not roll back** side effects. A job may have written to a DB or sent an external request before being interrupted. Critical jobs need idempotency keys, transactions, or compensation.

### 37.1. `drainTo` Is Not Close

`drainTo` retrieves only items still in the queue, not those consumers already removed; it is not a transactional checkpoint. If producers/consumers are still active, drain results are subject to races.

### 37.2. Tracking Exceptional Futures

`Future.get` can throw `ExecutionException` wrapping the handler's cause, or `CancellationException` when canceled. `isDone() == true` can mean success, failure, or cancellation; it does not mean the job succeeded.

### 37.3. Timeouts Do Not Auto-Cancel

`Future.get(5, SECONDS)` timing out only stops the caller from waiting; the task may keep running. To abort it, the caller must explicitly call `cancel` and collect cleanup outcomes.

### 37.4. Only the Owner Shuts Down an Executor

A library borrowing an executor from DI/a container must not call `shutdown`/`shutdownNow`, which would reject work from other modules. `ExecutorService` on **Java 17 has no `close()`/`AutoCloseable`** (added in Java 19); these examples use `try/finally`.

## 38. Bounded Backpressure and Avoiding Starvation

Bounding the application `BlockingQueue` does not automatically bound the internal queue of `Executors.newFixedThreadPool`. To limit submissions to an executor, configure `ThreadPoolExecutor` with a bounded queue/capacity and an explicit rejection policy.

An easy deadlock:

```text
Executor has ONE worker.
Producer task gets worker and blocks put() on FULL business queue.
Consumer task is submitted to SAME executor but is queued.
Consumer cannot run to take() because producer holds only worker.
Producer cannot unblock because consumer cannot run.
```

Allocate enough worker threads, separate producer/consumer executors, or use a nonblocking/async design. `Thread.interrupt`/`shutdownNow` can help abort, but they are not correctness solutions.

Other risks:

- Unbounded `LinkedBlockingQueue()` grows memory when producers are fast.
- Multiple queues/pools combined exceed CPU/memory budgets.
- Handlers perform blocking I/O without timeouts.
- Producers ignore `false` from timed `offer`.
- Consumers busy-spin on `ConcurrentLinkedQueue.poll`.
- Relying on `q.size` as an exact metric under high concurrency.

## 39. QA Matrix of the 16 Programs

| Program | Verified goal | Key result |
| --- | --- | --- |
| `QueueOperationsDemo` | Four `BlockingQueue` forms | `offer` false, timed false, `take` A |
| `InterruptTakeDemo` | Interrupt blocked `take` | caught, restored, worker exited |
| `InterruptPutDemo` | Interrupt blocked `put` | A remains, B not enqueued |
| `FutureCancellationDemo` | `cancel(true)` during `take` | future canceled, worker saw interrupt |
| `CancelQueuedTaskDemo` | `cancel(false)` pending task | task did not run, canceled |
| `PoisonPillOneDemo` | 1 consumer + 1 `STOP` | processed AB, queue empty |
| `MultiConsumerStopDemo` | 2 consumers + 2 `STOP` | 6 unique, stopped 2 |
| `ProducerCompletionDemo` | Await 2 producers then `STOP` | P1 and P2 received |
| `TimedPollStopDemo` | stop flag + timed `poll` | processed A, no poison |
| `GracefulExecutorDemo` | `shutdown` does not wake `take` | false before token, true after |
| `ImmediateShutdownDemo` | `shutdownNow` interrupts `take` | worker exited, pool terminated |
| `FailedConsumerDemo` | Consumer fails after `take` | item removed but Future failed |
| `DrainToDemo` | Drain pending items | A B drained, C D remain |
| `MemoryVisibilityQueueDemo` | Happens-before via queue | read 42 |
| `SynchronousHandoffDemo` | Capacity 0 / receiver handoff | `offer` false, Y delivered |
| `ConcurrentLinkedQueueDemo` | Nonblocking `poll` | A B null, no `take` |

All sixteen standalone classes compiled with `javac --release 17 -encoding UTF-8` and ran cleanly, producing the stdout shown. The 30ms/40ms/5s timeouts in the demos prevent tests from hanging indefinitely—they are **not latency guarantees**.

### 39.1. Avoid Schedule-Dependent Golden Tests

Never assert that thread A must receive job 1, exact active thread counts, or that a `get` finishes within 1ms. Assert unique jobs, count of exited consumers, completion/cancellation/exception outcomes, and resource cleanup.

## 40. Common Mistakes

1. Assuming `BlockingQueue` has a `close()` method in Java 17.
2. Calling `executor.shutdown()` and expecting `queue.take` to wake up.
3. Putting `null` into a queue as `STOP`.
4. Sending only one `STOP` token for multiple consumers.
5. Sending `STOP` while a producer can still enqueue.
6. Failing to check `offer(STOP)` returning `false` on a bounded queue.
7. Sending `STOP` into a full queue after consumers have stopped.
8. Using FIFO `STOP` logic on `PriorityBlockingQueue` or `DelayQueue`.
9. Catching `InterruptedException` and looping forever while the interrupt flag stays set.
10. Catching an interrupt and discarding the signal without a policy.
11. Assuming `cancel(true)` immediately stops computation and side effects.
12. Thinking `Future.get(timeout)` cancels the job.
13. Using `queue.isEmpty`/`size == 0` as "all work done."
14. Consumer taking an item and throwing without retry/idempotency.
15. Treating `drainTo` as a transaction reclaiming in-flight work.
16. Ignoring `ExecutionException` from consumer Futures.
17. Calling `shutdownNow` without `awaitTermination`.
18. Not checking `awaitTermination` returning `false`.
19. Using unbounded queues with uncapped producer rates.
20. Busy-spinning `ConcurrentLinkedQueue.poll()` when empty.
21. Assuming `ConcurrentLinkedQueue` has `take`/`put`.
22. Treating `SynchronousQueue.size == 0` as meaning no `put` is waiting.
23. Sharing a single-worker pool between a blocked producer `put` and a queued consumer.
24. Shutting down an executor borrowed from another library.
25. Using `null`, user text, or a shared mutable token as an ambiguous `STOP`.
26. Treating `Future.isDone` as success.
27. Using sleeps to simulate synchronization in tests.
28. Having no separate shutdown steps for producers, consumers, and pools.
29. Having no recovery strategy for process crashes.
30. Claiming "exactly once" solely from an in-heap `BlockingQueue`.

## 41. Questions and Answers

**1.** Does `BlockingQueue` have `close()`? **No**; design a shutdown protocol.

**2.** What does `take()` on an empty queue do? **Waits for an item or an interrupt**.

**3.** What does `poll()` on an empty queue do? **Returns `null` immediately**.

**4.** What does `poll(1, SECONDS)` on an empty queue do? **Waits up to about 1 second, returning `null` on timeout; can be interrupted**.

**5.** What does `offer(e)` on a full queue do? **`false`**.

**6.** What does `put(e)` on a full queue do? **Waits for space or `InterruptedException`**.

**7.** Can `null` be used as `STOP`? **No**.

**8.** When catching `InterruptedException` and deciding to exit? **Propagate or restore the flag at the appropriate boundary**.

**9.** Is `Thread.interrupt` a thread kill? **No**, it is a cooperative signal.

**10.** Does `Future.cancel(true)` guarantee the handler rolled back? **No**.

**11.** Does `get()` on a canceled `Future` return partial results? **No; `CancellationException`**.

**12.** Can `cancel(false)` prevent an unstarted job from running? **Yes**.

**13.** Does `executor.shutdown()` wake `queue.take`? **No**.

**14.** How many simple `STOP` tokens do two consumers need? **Two**.

**15.** What can happen if `STOP` is sent before producers finish? **Consumers exit and items enqueued after `STOP` are left stranded**.

**16.** What condition does timed `poll` + stop flag require? **No producer can enqueue after stop is published**.

**17.** Does `isEmpty() == true` prove all work is processed? **No; in-flight work may remain**.

**18.** If a handler throws after `take`, does the item return to the queue? **No**.

**19.** What is needed to survive a JVM crash? **Durable broker/store, acks, retries/idempotency**.

**20.** Does `drainTo` reclaim items already taken by workers? **No**.

**21.** What is `SynchronousQueue` capacity? **0**.

**22.** Can `SynchronousQueue.offer` return false without a receiver? **Yes**.

**23.** Does `ConcurrentLinkedQueue` have `take`? **No**.

**24.** What is the risk of a non-waiting poll loop on an empty queue? **CPU busy-spinning**.

**25.** What is the default capacity of `LinkedBlockingQueue()`? **`Integer.MAX_VALUE`**, requiring memory awareness.

**26.** Does `shutdownNow()` always stop tasks that ignore interrupts? **No**.

**27.** Why shouldn't a borrower shut down a shared executor? **It disrupts tasks from other modules**.

**28.** Does `Future.get(timeout)` cancel the task? **No**.

**29.** What ensures data written before `put` is visible to consumers? **Happens-before**.

**30.** Does an `AtomicBoolean` stopping producers synchronize atomically with `offer`? **No**; coordination/joining is needed.

**31.** Executor has a worker blocked on `put` and a consumer queued in the same single-worker pool: what bug is this? **Starvation/deadlock**.

**32.** Order of graceful shutdown? **Stop ingress → join producers → send stop signals → join consumers → shut down executors → reconcile jobs**.

## 42. Pre-Production Checklist

- [ ] Queue type and capacity fit the workload; backpressure is configured.
- [ ] Business queue is distinguished from the executor's internal queue.
- [ ] `offer` returning `false` and `poll` returning `null` are checked.
- [ ] Callers handle `InterruptedException` on `put/take` and timed variants.
- [ ] `null` is never used as a poison pill.
- [ ] A typed `STOP` / non-null sentinel is used.
- [ ] One `STOP` per consumer per protocol.
- [ ] Producers are completely stopped before sending `STOP`.
- [ ] Full queue when sending `STOP` is handled with timeout/recovery.
- [ ] FIFO `STOP` is not blindly used on priority/delay queues.
- [ ] Timed `poll` + stop flag exits only when no new enqueues are possible.
- [ ] `InterruptedException` is propagated/restored properly and the worker exits.
- [ ] Interrupts are never restored only to loop indefinitely.
- [ ] `cancel(true)` and `shutdownNow` are treated as best-effort.
- [ ] Consumer Futures are awaited and exceptions/cancellations inspected.
- [ ] Owners manage `shutdown`/`awaitTermination` of owned executors.
- [ ] Borrowed executors and the common pool are never shut down.
- [ ] `isEmpty` is never taken as meaning all processed.
- [ ] Accepted, queued, in-flight, processed, failed, and ack states are tracked.
- [ ] Durable store/ack/retry/idempotency exist when zero-loss is required.
- [ ] `drainTo` is never substituted for a durable checkpoint.
- [ ] `ConcurrentLinkedQueue` is never busy-spun.
- [ ] Bounded/full/empty/interrupt/cancel/`STOP`/deadline cases are tested.
- [ ] Tests do not depend on thread scheduling or exact timings.
- [ ] APIs used remain active in Java 17+.

## 43. Official Java SE 17 Documentation

- [`BlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): four operation groups, interruption, absence of intrinsic close/shutdown, memory consistency.
- [`ArrayBlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO queue.
- [`LinkedBlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): bounded/unbounded capacity choices.
- [`SynchronousQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): direct handoff, zero capacity.
- [`ConcurrentLinkedQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): nonblocking FIFO, `size()` characteristics.
- [`PriorityBlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority ordering.
- [`DelayQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/DelayQueue.html): timed/expired elements.
- [`ExecutorService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `shutdown`, `shutdownNow`, `awaitTermination`.
- [`ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): work queues, rejection, `shutdownNow`.
- [`ForkJoinPool`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): implementation-specific `shutdownNow`.
- [`Future<V>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): cancellation/get status.
- [`Thread`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html): interruption.
- [`TimeUnit`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): deadline parameters.

**Conclusion:** **Interrupting a thread**, **canceling a `Future`**, **exiting a consumer loop**, and **shutting down an executor** are not interchangeable. Queues lack native close; to stop cleanly, first stop producers from enqueuing, process/record accepted work, issue enough stop signals or use conditional polling, and wait for consumers before the owner closes the executor. When an abort is needed, interrupt/cancel/`shutdownNow` are best-effort; track in-flight work, failures, and recovery instead of believing an empty queue means all work succeeded.