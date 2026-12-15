# TransferQueue and LinkedTransferQueue — Thread-to-Thread Data Handoff in Java

**Topic:** Java 7 — Concurrent Queues  
**Lesson:** TransferQueue and LinkedTransferQueue  
**Environment:** Java 17+; the `java.util.concurrent.TransferQueue` and `java.util.concurrent.LinkedTransferQueue` APIs were introduced in Java 7 and **remain supported in current Java releases**. All examples run standalone on JDK 17+, requiring no Maven, Gradle, or external libraries.

## 1. The Problem: "Enqueued" Differs From "Received"

In a producer–consumer system, the producer creates tasks and the consumer retrieves them for processing. With an ordinary queue, the producer simply inserts the element into the queue:

```text
Producer                       Queue                       Consumer
   |                              |                             |
   +-- offer(job) ---------------->|                             |
   |<----- returns immediately ----+                             |
   |                              |---- take(job) -------------->|
   |                              |                             +-- process(job)
```

When `offer` succeeds, it only means the queue **accepted the element**—not that a consumer has taken it, and certainly not that business processing has finished.

Some applications need a stronger signal: the producer **waits until a consumer receives the element**, coordinating both sides:

```text
Producer                       LinkedTransferQueue              Consumer
   |                                  |                             |
   +-- transfer(job) ---------------->|                             |
   |         waits for consumer take  |                             |
   |                                  +-- take(job) ---------------->|
   |<--------- transfer returns ------+                             |
   |                                                                +-- process(job)
```

**`TransferQueue<E>`** is an interface supporting both styles: **enqueuing without waiting for a receiver** or **transferring with confirmation that a receiver took the element**. **`LinkedTransferQueue<E>`** is a linked-node implementation **without a configurable capacity bound**.

**Most important limitation:** `transfer(e)` waits until a consumer **receives** the element via `take` or `poll`; it **does not wait for the consumer to finish processing**, does not wait for a database commit, is not a transaction, and does not provide exactly-once business execution. If you need confirmation of **completed processing**, the application must implement a separate acknowledgment.

### 1.1. Lesson Objectives

After this lesson, you should be able to:

1. Explain the `TransferQueue` → `BlockingQueue` relationship and reasons to choose `LinkedTransferQueue`.
2. Distinguish `offer`, `put`, `transfer`, `tryTransfer`, and timed `tryTransfer`.
3. Know when the producer blocks and when an element is not enqueued.
4. Use `take`, `poll`, and interrupt/timeout mechanisms to build non-hanging producer–consumer flows.
5. Understand that `hasWaitingConsumer` and `getWaitingConsumerCount` represent snapshots/estimates, **not business synchronization mechanisms**.
6. Prevent unbounded-queue RAM growth risks; apply quotas or semaphores for backpressure.
7. Separate the "received" signal from the "processed" acknowledgment.
8. Design shutdown, error handling, memory visibility, and correctness under multiple concurrent producers/consumers.
9. Verify behavior using compilable, runnable Java 17+ programs whose outputs do not depend on random scheduling.

## 2. API Structure and Interface Meaning

Inheritance hierarchy:

```text
java.lang.Iterable<E>
        |
java.util.Collection<E>
        |
java.util.Queue<E>
        |
java.util.concurrent.BlockingQueue<E>
        |
java.util.concurrent.TransferQueue<E>           (interface)
        ^
        |
java.util.concurrent.LinkedTransferQueue<E>     (implementation)
```

`TransferQueue<E>` **extends `BlockingQueue<E>`**, so it still provides standard queue operations like `offer`, `put`, `take`, `poll`, `peek`, and `drainTo`. It **adds** operations allowing producers to choose to wait for consumer receipt.

In modern Java, the most familiar standard implementation is `LinkedTransferQueue<E>`. Declare against the interface if you want to preserve abstraction:

```java
TransferQueue<String> messages = new LinkedTransferQueue<>();
```

This snippet can sit inside a method or class that imports `java.util.concurrent.*`. If you need general operations like `size`/`drainTo`, they are inherited from the corresponding queue/collection interfaces.

### 2.1. Difference Between "Unbounded" and "Infinite Memory"

`LinkedTransferQueue` is defined as **unbounded**: there is no preconfigured **capacity limit** like `ArrayBlockingQueue<>(100)`. That does not mean the JVM has infinite RAM.

- `put(e)` does not block for capacity fullness, and `offer(e)` does not return false simply because configured slots ran out.
- The queue can still accumulate many nodes/objects, driving heap growth, GC pressure, and `OutOfMemoryError` under overload.
- `LinkedTransferQueue.remainingCapacity()` always returns `Integer.MAX_VALUE`, **not actual available RAM**.
- A service using an unbounded queue needs backpressure at **another layer** (e.g., an in-flight semaphore limit, admission control, rate limit, per-tenant quota), or should pick a bounded queue if handoff semantics are unnecessary.

**Do not use `LinkedTransferQueue.remainingCapacity()` to decide how much payload RAM can safely accommodate.**

### 2.2. Can the `TransferQueue` Interface Have a Bounded Implementation?

Yes. The `TransferQueue` contract **does not force all implementations to be unbounded**. The JavaDoc notes that implementations may have bounded capacity; on such an implementation, a producer might also have to wait for **free space** before waiting for consumer receipt. `LinkedTransferQueue` specifically is unbounded, so most examples here do not involve capacity waiting.

## 3. Comparing Producer Operations

| Operation | Goal | May wait for consumer receipt? | When no consumer is waiting |
| --- | --- | --- | --- |
| `offer(e)` | Insert element into queue, return boolean | **No** | On `LinkedTransferQueue`, returns `true` and element stays in queue |
| `add(e)` | Insert element, return boolean | **No** | On `LinkedTransferQueue`, returns `true` |
| `put(e)` | Insert element per `BlockingQueue` contract | **No capacity wait** on `LinkedTransferQueue` | Element is queued; method does not wait for consumer take |
| `offer(e, t, u)` | Insert element waiting up to timeout for space per `BlockingQueue` | **No capacity wait** on `LinkedTransferQueue` | Returns `true` immediately on unbounded queue; timeout does not become "wait for receipt" |
| `transfer(e)` | Deliver element **and wait for consumer receipt** | **Yes** | Enqueues element awaiting retrieval; producer blocks until received or interrupted |
| `tryTransfer(e)` | Deliver only if a consumer is **currently waiting** | **Non-blocking** | Returns `false` and **does not enqueue** |
| `tryTransfer(e, t, u)` | Wait up to timeout for consumer receipt | **Yes, bounded** | On timeout, returns `false` and **does not leave element in queue** |

**Note:** for other `TransferQueue` implementations, capacity policies may differ; this table focuses on `LinkedTransferQueue` when explaining inherited `BlockingQueue` operations.

### 3.1. Why Can the Name `put` Be Misleading?

In a **capacity-bounded** `BlockingQueue`, `put` can block when the queue is full. But `LinkedTransferQueue` has **no bounded capacity**, so its `put` only enqueues—it neither waits for consumer receipt nor waits for an empty slot.

**Incorrect expectation pattern:**

```java
queue.put(job);
// Wrong to assume that by this line, the consumer has received or processed the job.
markJobAsProcessed(job);
```

This is only a snippet illustrating flawed logic; `queue`/`job` and `markJobAsProcessed` are application components.

### 3.2. With `transfer`, Must a Consumer Already Be Waiting?

**No.** If a consumer is already waiting in `take` or timed `poll`, the element can be transferred directly. If no consumer is waiting, `LinkedTransferQueue.transfer` inserts the element into the queue and **waits** until a consumer receives it. Thus it differs from nonblocking `tryTransfer(e)`.

### 3.3. "Handoff" Does Not Guarantee Processing Completion

`transfer(e)` returns after the element is **received** by a consumer, not after the consumer's business logic succeeds. The consumer could crash right after `take()` and before DB commit.

If business logic requires "the producer knows the job was written successfully," use a `CompletableFuture<Result>`/correlation ID/response channel/ack protocol completed only after successful processing. For critical messages across process boundaries, consider durable messaging and idempotency; an in-memory transfer queue is not durable.

## 4. Main Example: Producer Waits Until Consumer Calls `take()`

Create `TransferQueueHandoffDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueHandoffDemo {
  public static void main(String[] args) throws Exception {
    TransferQueue<String> queue = new LinkedTransferQueue<>();
    ExecutorService executor = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(1);
    try {
      Future<?> producer = executor.submit(() -> {
        ready.countDown();
        queue.transfer("alpha");
        return null;
      });
      if (!ready.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("not started");
      System.out.println("producer-done-before-consumer=" + producer.isDone());
      Future<String> consumer = executor.submit(queue::take);
      System.out.println("taken=" + consumer.get(5, TimeUnit.SECONDS));
      producer.get(5, TimeUnit.SECONDS);
      System.out.println("producer-done-after-consumer=" + producer.isDone());
      System.out.println("queue-empty=" + queue.isEmpty());
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

Compile and run with Java 17+:

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueHandoffDemo.java
java TransferQueueHandoffDemo
```

**Verified stdout:**

```text
producer-done-before-consumer=false
taken=alpha
producer-done-after-consumer=true
queue-empty=true
```

### 4.1. Verifiable Ordering Analysis

1. The producer runs in the executor, signaling `ready` before calling `transfer("alpha")`.
2. Main waits on `ready` and prints `producer.isDone()`: before creating the consumer, the producer **has no way to complete the transfer**, so it is `false`.
3. Main submits the consumer calling `queue.take()`.
4. The consumer receives `alpha`, satisfying the transfer; both producer and consumer finish.
5. Main calls `get(5, SECONDS)` on both Futures **on the test thread**, avoiding indefinite worker waits.
6. Because the element was taken, `isEmpty()` is `true`.

**Testing technique:** uses `CountDownLatch` to mark that the producer started rather than using `Thread.sleep` to guess ordering. `Future.isDone()` is not used as an application handoff protocol; it only illustrates state in this harness.

### 4.2. Why Are Two Threads Enough?

One producer must be able to block at `transfer`, while the consumer needs a thread able to reach `take`. A two-worker thread pool allows both to progress. If you create a **single-thread pool** and submit the producer's `transfer` before the consumer's `take`, the producer holds the only thread waiting while the consumer sits queued in the executor unable to run → **thread-pool starvation deadlock**.

The solution is not blindly spawning unlimited threads: you can replace `transfer` with `offer` + an async consumer workflow when handoff isn't required, or ensure the executor/thread pool has enough capacity for dependencies alongside timeouts/recovery.

## 5. Standard Enqueue: `offer`, `put`, `add` Do Not Wait for Receipt

Create `TransferQueueOfferPutDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueOfferPutDemo {
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
    System.out.println("offer-success=" + queue.offer("A"));
    queue.put("B");
    queue.add("C");
    System.out.println("initial-size=" + queue.size());
    System.out.println("take1=" + queue.take());
    System.out.println("take2=" + queue.take());
    System.out.println("take3=" + queue.take());
    System.out.println("unbounded-capacity=" + (queue.remainingCapacity() == Integer.MAX_VALUE));
    boolean rejected = false;
    try { queue.offer(null); }
    catch (NullPointerException ex) { rejected = true; }
    System.out.println("reject-null=" + rejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueOfferPutDemo.java
java TransferQueueOfferPutDemo
```

**Verified stdout:**

```text
offer-success=true
initial-size=3
take1=A
take2=B
take3=C
unbounded-capacity=true
reject-null=true
```

**Why is FIFO reliable here?** Only **one producer** sequentially calls `offer("A")`, `put("B")`, `add("C")`, and then the same thread calls `take` three times; `LinkedTransferQueue` preserves FIFO order **with respect to a given producer**.

**Do not infer from this example that two concurrently running producers must have a predictable global order.** The queue can interleave elements from different producers depending on scheduling. If you need global business order, attach sequence numbers, serialize through a coordinator, or apply an ordering protocol outside the queue.

### 5.1. `null` Does Not Mean "No More Data"

`LinkedTransferQueue` **disallows `null` elements** and throws `NullPointerException`. `poll()` returns `null` when the queue is empty, so storing `null` would make real data indistinguishable from "no item available."

**Do not use a `null` sentinel for shutdown.** Use a type-safe special message/record (poison pill), a cancellation token, or shut down the component owning the workers via an explicit protocol. Section 13 shows an example with two consumers.

### 5.2. Does It Buffer Only When No Consumer Is Available?

Not quite. `offer`/`put` always express an **enqueue operation**. If a consumer is waiting, the implementation may pass the item directly to the consumer; if none is waiting, the item is stored for later retrieval. Regardless, **the producer does not wait for the consumer** on these standard operations.

## 6. `tryTransfer(e)`: Attempt Immediate Handoff Without Creating Backlog

`tryTransfer(e)` means **"is there a consumer waiting right now to receive `e`?"**

- If a consumer is waiting in `take` or timed `poll`, the method can hand off the element and return `true`.
- If none is waiting, it returns `false` **immediately** and **does not enqueue `e`**.
- Never write `queue.tryTransfer(job);` and ignore the boolean unless dropping jobs is acceptable.
- It is **not** an alias for `offer(e)`.

### 6.1. Runnable Example: No Consumer Means No Enqueue

Create `TransferQueueTryTransferNoConsumerDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueTryTransferNoConsumerDemo {
  public static void main(String[] args) throws Exception {
    TransferQueue<String> queue = new LinkedTransferQueue<>();
    System.out.println("immediate-transfer=" + queue.tryTransfer("not-queued"));
    System.out.println("empty-after-immediate=" + queue.isEmpty());
    System.out.println("timed-transfer=" + queue.tryTransfer("also-not-queued", 20, TimeUnit.MILLISECONDS));
    System.out.println("empty-after-timeout=" + queue.isEmpty());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueTryTransferNoConsumerDemo.java
java TransferQueueTryTransferNoConsumerDemo
```

**Verified stdout:**

```text
immediate-transfer=false
empty-after-immediate=true
timed-transfer=false
empty-after-timeout=true
```

No consumer was created, so neither the immediate attempt nor the 20 ms wait could hand off the item. Neither `false` return left an element in the queue.

**When is this useful?** When data may be dropped if no listener exists (for example, best-effort telemetry events with an explicit application drop policy). If jobs must not be lost, **handle `false`**: fall back to `offer` if quota allows, retry in a controlled manner, or report failure to the caller.

### 6.2. Anti-Pattern That Silently Loses Data

```java
queue.tryTransfer(job);      // Returns false, but return value is ignored.
markAsAccepted(job);         // Business logic thinks the job was delivered.
```

This snippet illustrates an anti-pattern, not a standalone program. Without a waiting consumer, the job **is not in the queue**, yet the system marked it accepted. Distinguish **rejected/no-receiver** from **delivered**.

## 7. `hasWaitingConsumer` and `getWaitingConsumerCount` Are Snapshots Only

`TransferQueue` provides:

- `hasWaitingConsumer()`: is at least one consumer waiting in `take()` or timed `poll()` at the moment of observation?
- `getWaitingConsumerCount()`: an **estimate** of waiting consumers, which may already change before the caller inspects the result.

Per the JavaDoc, **do not use waiting consumer counts for synchronization control**. After `hasWaitingConsumer() == true`, the consumer could time out/cancel or be matched by another producer before you call `tryTransfer`. This is a classic **check-then-act race**.

**Right:** call `tryTransfer(e)` and inspect the **actual boolean return**.  
**Wrong:** check `hasWaitingConsumer()` once and assume `transfer` will not block.

### 7.1. Runnable Example: Waiting Consumer and Successful `tryTransfer`

Create `TransferQueueTryTransferWaitingDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueTryTransferWaitingDemo {
  public static void main(String[] args) throws Exception {
    TransferQueue<String> queue = new LinkedTransferQueue<>();
    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
      Future<String> waiting = executor.submit(queue::take);
      long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
      while (!queue.hasWaitingConsumer() && System.nanoTime() < deadline) {
        Thread.onSpinWait(); // test harness only
      }
      if (!queue.hasWaitingConsumer()) throw new IllegalStateException("no waiting consumer");
      System.out.println("has-waiting-before=true");
      System.out.println("try-transfer=" + queue.tryTransfer("direct"));
      System.out.println("received=" + waiting.get(5, TimeUnit.SECONDS));
      System.out.println("has-waiting-after=" + queue.hasWaitingConsumer());
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueTryTransferWaitingDemo.java
java TransferQueueTryTransferWaitingDemo
```

**Verified stdout:**

```text
has-waiting-before=true
try-transfer=true
received=direct
has-waiting-after=false
```

**Test explanation:** the harness has only one waiting consumer and no other producer. The bounded 5-second `hasWaitingConsumer` loop lets the test wait until the consumer enters `take`; main then tries an immediate handoff and awaits the Future result.

**Do not copy the `Thread.onSpinWait()` loop into production.** It is a bounded test-harness tool that can burn CPU. In production code, `tryTransfer` **itself** is the decisive operation. Taking a snapshot and spinning can change under multi-threaded load and is not a reliable concurrency protocol.

### 7.2. Why Can `getWaitingConsumerCount` Be Expensive?

Counting waiting consumers may require traversing internal structures, and the JavaDoc calls it an **estimate**. It is useful for low-frequency monitoring/heuristics; do not poll it on every request to "wait for two consumers" before dispatching.

## 8. `tryTransfer(e, timeout, unit)`: Bounded-Time Handoff

Timed overload contract:

```java
boolean delivered =
        queue.tryTransfer(message, 2, TimeUnit.SECONDS);
```

This is a snippet. If a consumer receives the element in time, it returns `true`. If the timeout elapses with no consumer taking it, it returns `false` and **the element is not left in the queue**. If the waiting thread is interrupted, it throws `InterruptedException` and likewise does not leave the element queued per contract.

**Do not confuse with `LinkedTransferQueue.offer(e, timeout, unit)`:** `offer` is an enqueue without capacity waiting; timed `tryTransfer` waits for **consumer receipt**.

### 8.1. Runnable Example: Consumer Arrives Within Deadline

Create `TransferQueueTimedTransferSuccessDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueTimedTransferSuccessDemo {
  public static void main(String[] args) throws Exception {
    TransferQueue<String> queue = new LinkedTransferQueue<>();
    ExecutorService executor = Executors.newFixedThreadPool(2);
    CountDownLatch started = new CountDownLatch(1);
    try {
      Future<Boolean> producer = executor.submit(() -> {
        started.countDown();
        return queue.tryTransfer("timed-handoff", 5, TimeUnit.SECONDS);
      });
      if (!started.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("not started");
      Future<String> consumer = executor.submit(queue::take);
      System.out.println("transfer-success=" + producer.get(5, TimeUnit.SECONDS));
      System.out.println("taken=" + consumer.get(5, TimeUnit.SECONDS));
      System.out.println("remaining=" + queue.size());
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueTimedTransferSuccessDemo.java
java TransferQueueTimedTransferSuccessDemo
```

**Verified stdout:**

```text
transfer-success=true
taken=timed-handoff
remaining=0
```

The producer starts first, and the consumer is submitted after the producer signals it has started. The consumer takes the message within the 5-second limit; `tryTransfer` returns true. This is the **handoff** timeout, not the consumer's business processing deadline after `take`.

### 8.2. If It Times Out, Can You Blindly Retry the Same Message?

Only if the business contract allows it. `tryTransfer` returns `false` when no handoff occurred, so at the queue layer the element **was not left behind**. However, the application-level workflow may have done other steps earlier. Retries must consider identity/idempotency, retry limits, request deadlines, and resource quotas.

For example, a producer constructs a message with a request ID and a worker might receive a retry from another source. If duplicate work is forbidden, you need application-level deduplication.

### 8.3. Interruption While Waiting

`transfer` and timed `tryTransfer` are **interruptible blocking operations** per contract. The caller can receive `InterruptedException`; when that happens, no pending element is left in the queue. Following modern Java practice, if a method does not propagate the exception, restore the interrupt flag via `Thread.currentThread().interrupt()` before crossing the boundary.

**Do not catch `InterruptedException` and keep waiting indefinitely** without a cleanup/cancellation policy. During service shutdown, interruption is a critical signal.

## 9. Interrupt Example: Releasing a Waiting Producer

Create `TransferQueueInterruptDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
public class TransferQueueInterruptDemo {
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
    CountDownLatch started = new CountDownLatch(1);
    AtomicReference<String> outcome = new AtomicReference<>("PENDING");
    Thread producer = new Thread(() -> {
      started.countDown();
      try {
        queue.transfer("orphan");
        outcome.set("RECEIVED");
      } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        outcome.set("INTERRUPTED");
      }
    }, "waiting-producer");
    producer.start();
    try {
      if (!started.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("not started");
      long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
      while (!queue.contains("orphan") && System.nanoTime() < deadline) Thread.onSpinWait();
      if (!queue.contains("orphan")) throw new IllegalStateException("no waiting transfer");
      producer.interrupt();
      producer.join(5000);
      if (producer.isAlive()) throw new IllegalStateException("producer did not exit");
      System.out.println("outcome=" + outcome.get());
      System.out.println("queue-empty=" + queue.isEmpty());
    } finally {
      producer.interrupt();
      producer.join(5000);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueInterruptDemo.java
java TransferQueueInterruptDemo
```

**Verified stdout:**

```text
outcome=INTERRUPTED
queue-empty=true
```

No consumer exists in the test. The producer calls `transfer("orphan")`, leaving the element waiting in the queue. Main waits until `contains` observes the element and then interrupts the producer. The producer catches `InterruptedException`, restores the interrupt flag, and exits; the element does not remain in the queue per contract.

**Note:** `contains` may traverse nodes and is unsuitable for throughput monitoring on large queues; the `Thread.onSpinWait` loop is solely for a bounded test harness, not a production retry pattern.

### 9.1. Why Not Call `Future.cancel(true)` and Assume the Task Definitely Stopped?

`Future.cancel(true)` is a best-effort interrupt request; it does not guarantee arbitrary code stops instantly. In the demo, we own the thread directly, wait on `join`, and read the outcome to **verify it actually exited**.

In production systems with `ExecutorService`, use clear cancellation policies, timed waits, and inspect worker terminal states. `LinkedTransferQueue` itself has no `close()` API to wake all waiting producers/consumers; cleanup belongs to the component owning the workers and messages.

## 10. Memory Consistency: Data Written Before Handoff Is Visible After `take`

A producer can build an object or payload on one thread and put it into the queue; a consumer on another thread retrieves it. `LinkedTransferQueue` documentation guarantees **memory consistency effects**: actions prior to placing an object into the queue **happen-before** actions subsequent to accessing or removing that object in another thread.

This lets the producer safely publish data to the consumer instead of writing a reference into a non-volatile field and letting the consumer guess when it is ready.

### 10.1. Runnable Example: Consumer Sees Array Populated by Producer

Create `TransferQueueVisibilityDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueVisibilityDemo {
  public static void main(String[] args) throws Exception {
    TransferQueue<int[]> queue = new LinkedTransferQueue<>();
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
      Future<?> producer = executor.submit(() -> {
        int[] numbers = new int[3];
        numbers[0] = 3;
        numbers[1] = 5;
        numbers[2] = 7;
        queue.transfer(numbers);
        return null;
      });
      Future<Integer> consumer = executor.submit(() -> {
        int[] values = queue.take();
        return values[0] + values[1] + values[2];
      });
      System.out.println("visible-sum=" + consumer.get(5, TimeUnit.SECONDS));
      producer.get(5, TimeUnit.SECONDS);
      System.out.println("handoff-completed=true");
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueVisibilityDemo.java
java TransferQueueVisibilityDemo
```

**Verified stdout:**

```text
visible-sum=15
handoff-completed=true
```

The producer creates `int[]` and writes 3, 5, 7 **before** calling `transfer`. The consumer reads the exact values and sums them to 15. No `volatile` is needed for individual array elements because handoff through the concurrent collection establishes the proper happens-before relationship.

**Warning:** this guarantee does not make `int[]` immutable. If the producer **continues mutating the array after putting it into the queue**, the consumer can concurrently read/write and cause a race. Transfer ownership of the payload, use an immutable record, or copy when necessary. The queue safely manages elements inside its own structure; it does not synchronize subsequent mutations to those objects.

### 10.2. Using `record` to Pass Messages

Java 17 can use a `record` as an immutable message container:

```java
record Job(long id, String text) {}

TransferQueue<Job> queue = new LinkedTransferQueue<>();
queue.offer(new Job(42, "READY"));
```

This is a snippet. A `record` is immutable at the level of **field references/primitive values**, but if a component is a mutable `List` or `byte[]`, the record itself is **not deep-immutable**. Use `List.copyOf`/defensive copying if the business contract requires a snapshot.

## 11. Backpressure: An Unbounded Queue Still Needs a Quota

`LinkedTransferQueue` does not bound element count on its own. Under heavy load:

```text
Producers produce 100k messages/s
Consumers process 20k messages/s

Backlog grows ~80k messages/s
    -> heap retention
    -> GC overhead
    -> long queueing delay
    -> out-of-memory risk
```

This is a **mathematical illustration with hypothetical rates**, not a `LinkedTransferQueue` benchmark. Even though `offer`/`put` are fast, if the system **accepts work faster than it processes it**, the queue accumulates payloads.

**Solutions:**

1. Choose `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` when a bounded queue is needed without `transfer`.
2. If `TransferQueue` semantics are still required, use an **admission semaphore** or application-layer quota.
3. Release the permit only when the job has **finished processing** or reached a policy-defined terminal failure, not merely when the consumer calls `take`.
4. Set max payload size, max in-flight bytes/jobs, max concurrent producers, and per-tenant quotas.
5. Monitor rejections/queue age and respond with `BUSY`/throttling under overload.
6. Never wait for a permit on a thread that is itself needed to release that permit: that can still create a dependency cycle.

### 11.1. Runnable Example: Limiting Two In-Flight Jobs

Create `TransferQueueBoundedIngressDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueBoundedIngressDemo {
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<Integer> queue = new LinkedTransferQueue<>();
    Semaphore inFlight = new Semaphore(2);
    CountDownLatch twoQueued = new CountDownLatch(1);
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
      Future<?> producer = executor.submit(() -> {
        for (int i = 1; i <= 5; i++) {
          inFlight.acquire();
          queue.put(i);
          if (i == 2) twoQueued.countDown();
        }
        return null;
      });
      if (!twoQueued.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("not queued");
      System.out.println("queued-before-consumer=" + queue.size());
      System.out.println("permits-before-consumer=" + inFlight.availablePermits());
      Future<Integer> consumer = executor.submit(() -> {
        int total = 0;
        for (int i = 0; i < 5; i++) {
          int value = queue.take();
          total += value;
          inFlight.release(); // Release only after processing the item.
        }
        return total;
      });
      producer.get(5, TimeUnit.SECONDS);
      System.out.println("processed-sum=" + consumer.get(5, TimeUnit.SECONDS));
      System.out.println("permits-after=" + inFlight.availablePermits());
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueBoundedIngressDemo.java
java TransferQueueBoundedIngressDemo
```

**Verified stdout:**

```text
queued-before-consumer=2
permits-before-consumer=0
processed-sum=15
permits-after=2
```

**Explanation:**

- The `Semaphore` provides two permits. The producer must `acquire()` before each `put()`.
- Once the first two items are enqueued, permits run out; the producer **cannot enqueue the third item** until the consumer releases a permit.
- Main intentionally starts the consumer only after receiving `twoQueued`, so it deterministically observes 2 items in the queue and 0 permits.
- The consumer calls `take` and "processes" by summing before calling `release` on the permit.
- After 5 jobs, the sum is 15 and both permits are returned.

**This is a teaching model, not full production error handling.** If publishing to the queue fails after `acquire`, you must release the permit to avoid a quota leak. If the consumer fails during processing, release exactly once when the job enters a terminal state (e.g., `try/finally` tied to message lifecycle) while routing the job to a fail/retry policy. With retries, avoid double release. Each permit represents one **in-flight** job, not one thread.

### 11.2. Why Not Use `size()` as a Limit?

`LinkedTransferQueue.size()` can be **O(n)** because it traverses internal structures, and the returned count may be inaccurate under concurrent modification. Logic like:

```java
if (queue.size() < 1000) {
    queue.offer(job);
}
```

is an **unsafe snippet for enforcing a quota**: multiple producers can simultaneously observe `< 1000` and enqueue past the limit; checking `size` and calling `offer` are not atomic. Use a `Semaphore`, bounded queue, or admission controller.

### 11.3. Why Is `transfer()` Not End-to-End Backpressure?

`transfer` blocks the producer until a consumer **receives** the item, throttling the producer in some patterns. However, the consumer might pass the item into **a second processing queue** or take it without processing it yet. The producer is then unblocked even while the backend remains congested.

Thus **transfer backpressure sits at the receipt boundary**, not automatically at the DB commit/business completion boundary. For end-to-end load control, hold the quota until **processing is acknowledged**, as shown in the semaphore or reply-promise examples.

## 12. Critical Distinction: Received Is Not Processed

To prove this programmatically, we use a consumer that intentionally:

1. Receives the message via `take()`.
2. Signals receipt via a `CountDownLatch`.
3. Waits for main to permit processing via a second latch.
4. Only then completes a `CompletableFuture<String>` representing **business acknowledgment**.

The producer uses `transfer`. Main can observe the producer completing **while the consumer is still not allowed to process**.

### 12.1. Runnable Example: `transfer` Completes Before Business Ack

Create `TransferQueueReceiptVsAckDemo.java`:

```java
import java.util.concurrent.*;
public class TransferQueueReceiptVsAckDemo {
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
    CountDownLatch received = new CountDownLatch(1);
    CountDownLatch allowProcessing = new CountDownLatch(1);
    CompletableFuture<String> processed = new CompletableFuture<>();
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
      Future<?> consumer = executor.submit(() -> {
        String message = queue.take();
        received.countDown();
        allowProcessing.await();
        processed.complete(message + "-processed");
        return null;
      });
      Future<?> producer = executor.submit(() -> {
        queue.transfer("request");
        return null;
      });
      if (!received.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("not received");
      producer.get(5, TimeUnit.SECONDS);
      System.out.println("transfer-finished=true");
      System.out.println("processed-before-release=" + processed.isDone());
      allowProcessing.countDown();
      consumer.get(5, TimeUnit.SECONDS);
      System.out.println("processed-result=" + processed.get(5, TimeUnit.SECONDS));
    } finally {
      allowProcessing.countDown();
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueReceiptVsAckDemo.java
java TransferQueueReceiptVsAckDemo
```

**Verified stdout:**

```text
transfer-finished=true
processed-before-release=false
processed-result=request-processed
```

**Step-by-step interpretation:**

- The consumer calls `take()`, allowing the producer's `transfer("request")` to return.
- The consumer has not processed the message because it is waiting on `allowProcessing`.
- Main **confirms `producer.get` succeeded**, yet `processed.isDone() == false`.
- Only after main opens the latch does the consumer complete `processed` with `request-processed`.
- This is empirical proof that **queue receipt** and **business completion acknowledgment** are two independent events.

### 12.2. How to Design When Exact Processing Ack Is Needed?

A common pattern within the same JVM:

```text
record Request(id, payload, CompletableFuture<Result> reply)

Producer:
    create CompletableFuture<Result>
    transfer(request) or offer(request)
    await reply outside queue protocol, with timeout/cancellation policy

Consumer:
    take(request)
    try process
        reply.complete(result) on success
    catch failure
        reply.completeExceptionally(failure)
```

This is **architectural pseudocode**, not a standalone compilable Java program; it illustrates the handoff boundary vs. the business completion boundary.

**You must enforce in-flight limits, timeouts, and error handling:** if the consumer dies after `take` but before `complete`, the promise can stay pending forever. An in-memory queue has no automatic retries/ack persistence; for cross-JVM/process reliability, use a durable broker or appropriate transactional protocol.

## 13. Shutting Down Multiple Consumers With Poison Pills

`LinkedTransferQueue` has no `close()` method on its interface to make all `take()` calls throw an end-of-stream signal. A simple pattern for a fixed worker pool is the **poison pill** — a special message instructing the consumer to stop.

If there are **N consumers**, you must typically send **N poison pills**, because each consumer takes one message and exits its loop; there is no automatic broadcast.

### 13.1. Runnable Example: Two Consumers Process Four Jobs and Stop

Create `TransferQueuePoisonPillDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class TransferQueuePoisonPillDemo {
  record Job(int number, boolean stop) {}
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<Job> queue = new LinkedTransferQueue<>();
    for (int n = 1; n <= 4; n++) queue.offer(new Job(n, false));
    queue.offer(new Job(0, true));
    queue.offer(new Job(0, true));
    AtomicInteger total = new AtomicInteger();
    AtomicInteger stopped = new AtomicInteger();
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
      Future<?>[] consumers = new Future<?>[2];
      for (int worker = 0; worker < consumers.length; worker++) {
        consumers[worker] = executor.submit(() -> {
          while (true) {
            Job job = queue.take();
            if (job.stop()) { stopped.incrementAndGet(); return null; }
            total.addAndGet(job.number());
          }
        });
      }
      for (Future<?> consumer : consumers) consumer.get(5, TimeUnit.SECONDS);
      System.out.println("processed-total=" + total.get());
      System.out.println("stopped-consumers=" + stopped.get());
      System.out.println("remaining=" + queue.size());
    } finally {
      executor.shutdownNow();
      executor.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueuePoisonPillDemo.java
java TransferQueuePoisonPillDemo
```

**Verified stdout:**

```text
processed-total=10
stopped-consumers=2
remaining=0
```

Four messages carry numbers 1, 2, 3, 4, so the total summed via `AtomicInteger` is 10. Two poison pills placed after the messages by the same producer ensure both consumers eventually receive the stop signal after preceding items are taken. Which worker processes which job **is not predicted** and does not need to be predicted to compute the sum.

**Limitations to keep in mind:**

- Poison pills require an **ownership protocol**: after sending stop signals, no other producer may continue enqueuing business jobs unchecked.
- With multiple concurrent producers, block new submissions and drain/coordinate before sending poison pills; if a producer enqueues jobs *after* pills, those jobs may be abandoned.
- If a consumer fails unexpectedly, the number of live workers no longer matches the number of pills, and the coordinator must handle failure/shutdown.
- A poison pill using a record with `boolean stop` is an **example**; production systems should use sealed message types or explicit protocol states so valid jobs cannot be confused with control messages.
- If jobs must survive a JVM crash, an in-memory queue is insufficient; use persistent storage/a broker.

## 14. `drainTo`, `peek`, `poll`, and Batch Processing

Because `LinkedTransferQueue` is a `BlockingQueue`, you can use:

- `take()`: waits for, retrieves, and removes an element.
- `poll()`: retrieves and removes if available, returning `null` when empty.
- `poll(timeout, unit)`: waits up to a deadline to retrieve an item.
- `peek()`: views the head element **without removing**, or null if empty.
- `drainTo(collection, maxElements)`: moves up to `maxElements` **currently available** elements into a collection.
- `drainTo(collection)`: transfers available elements into a collection.

**Do not treat bulk operations as atomic snapshots** under concurrent producers/consumers. The JavaDoc notes that bulk operations on `LinkedTransferQueue` are not guaranteed to be atomic when other threads update the queue concurrently.

### 14.1. Runnable Example: Draining the First Two Elements in a Batch

Create `TransferQueueDrainDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class TransferQueueDrainDemo {
  public static void main(String[] args) throws Exception {
    LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
    queue.offer("a");
    queue.offer("b");
    queue.offer("c");
    List<String> batch = new ArrayList<>();
    System.out.println("removed=" + queue.drainTo(batch, 2));
    System.out.println("batch=" + batch);
    System.out.println("peek=" + queue.peek());
    System.out.println("last=" + queue.take());
    System.out.println("empty=" + queue.isEmpty());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all TransferQueueDrainDemo.java
java TransferQueueDrainDemo
```

**Verified stdout:**

```text
removed=2
batch=[a, b]
peek=c
last=c
empty=true
```

There are no concurrent producers/consumers in this example, so the batch contains `a, b` and the last element is `c`. In production, if workers concurrently take messages, `drainTo` retrieves **at most** `maxElements` from a changing state; do not treat it as a transaction that "takes exactly N messages and locks the queue."

### 14.2. `drainTo` and Pending `transfer` Calls

A producer waiting in `transfer` can be released when its element is **received by a consumer operation**. Queue removal operations carry receipt semantics, but do not turn `drainTo` into an assumption that the entire batch has been **business-processed**. The result only reflects items moved into the target collection.

If batch processing fails after draining, the items have already left the queue. For durable retries, the application needs a retry/dead-letter/durable persistence policy.

## 15. Ordering, Fairness, and Multiple Producers

The `LinkedTransferQueue` JavaDoc defines FIFO **with respect to a given producer**. If producer P1 sends A then B, the receipt order of P1's own elements reflects its enqueue order. But when multiple producers run concurrently, scheduling determines how they interleave.

```text
Producer P1: A1 ---- A2 ---- A3
Producer P2: ---- B1 ---- B2

Possible consumer sequence:
  A1, B1, A2, A3, B2

Never assert the system-wide order is always:
  A1, A2, A3, B1, B2
```

**Handoffs do not guarantee per-tenant/per-request fairness.** `LinkedTransferQueue` provides no fairness setting like some other concurrent queues. If business logic requires priority or strict global order, use another design: per-key partitions, sequence IDs, a single sequencer, a priority queue, or an ordered aggregator.

**Do not conclude from one ordered test run that every run will match.** Thread schedulers, CPU contention, and producer rates vary.

### 15.1. Mutable Objects and Shared References

The queue passes a **reference** to the object; it does not copy it. If you call `offer(mutableJob)` and then mutate its fields without synchronization, the consumer can observe uncontrolled changes. Prefer immutable messages/defensive copies, or enforce a clear ownership protocol.

### 15.2. Weakly Consistent Iterators

The `Iterator`/`Spliterator` of `LinkedTransferQueue` is **weakly consistent**: it can observe partial concurrent updates rather than a fixed snapshot, and it does not use fail-fast rules like `ArrayList`'s iterator.

Therefore:

- Do not use `iterator()` to confirm all jobs have been received.
- Do not use `stream()` on a mutating queue to compute deterministic accounting figures.
- Do not use `size()` as a synchronization mechanism, because it costs O(n) and its result can change immediately.
- To track accepted/processed job counts, maintain dedicated counters updated at lifecycle transitions with idempotency rules.

## 16. When to Choose `TransferQueue`, `SynchronousQueue`, or Another `BlockingQueue`?

| Structure | Capacity / behavior | Equivalent handoff semantics? | Best fit |
| --- | --- | --- | --- |
| `LinkedTransferQueue<E>` | **Unbounded** linked nodes | `transfer`/`tryTransfer` can wait for receiver; `offer`/`put` still enqueue | Producer sometimes needs "consumer received" confirmation, sometimes just enqueue |
| `SynchronousQueue<E>` | **Zero capacity**; each `put` needs a matching consumer | `put`/`take` form a rendezvous with no backlog storage | Direct handoff with zero queued message storage |
| `ArrayBlockingQueue<E>` | Bounded fixed-size array | `put` can wait for a slot, **not for receipt** | Simple capacity-based memory/backpressure |
| `LinkedBlockingQueue<E>` | Can be bounded via capacity constructor | `put` waits for a slot if full, not for receipt | Standard producer–consumer with element-count quota |
| `ConcurrentLinkedQueue<E>` | Unbounded nonblocking queue | **Does not** provide blocking `take` or `transfer` | Producers/consumers manage waiting/scheduling externally |
| `PriorityBlockingQueue<E>` | Unbounded priority-ordered | No `transfer` semantics | Retrieval by priority rather than FIFO |
| `DelayQueue<E>` | Unbounded, elements available only after delay expires | No `transfer` semantics | Scheduled delayed items |

### 16.1. Choosing by Business Question

**Need to push tasks into a queue that rejects when full?** Choose a bounded `ArrayBlockingQueue`/`LinkedBlockingQueue(capacity)` or an admission controller.

**Need a producer to know a consumer took the item?** `LinkedTransferQueue.transfer` or timed `tryTransfer` makes sense.

**Need a producer to know a consumer processed and committed to DB?** No queue primitive suffices on its own; use a completion promise/ack or a durable broker with explicit ack semantics.

**Need direct handoff with zero backlog storage?** `SynchronousQueue` fits when every producer and consumer must rendezvous, though it still does not confirm business processing.

**Need priority/ordering other than FIFO?** Use an appropriate queue/protocol instead of expecting `LinkedTransferQueue` to prioritize.

### 16.2. `SynchronousQueue` Is Not a Subclass of `TransferQueue`

The `TransferQueue` JavaDoc uses `SynchronousQueue` **as a comparison example** of a zero-capacity queue, but `SynchronousQueue` is a different `BlockingQueue` and **does not implement `TransferQueue`**. Never cast `SynchronousQueue` to `TransferQueue`.

## 17. Error Handling, Timeouts, and Consumer Lifecycle

A JVM pipeline involves at least four related states:

```text
CREATED → QUEUED → RECEIVED → PROCESSING → SUCCEEDED
                        |            |
                        |            +→ FAILED / RETRY / DEAD_LETTER
                        +→ PROCESSOR_CRASH_BEFORE_ACK
```

Queue methods describe only part of this lifecycle. For example, `offer` moves to `QUEUED`, and `transfer` returns at `RECEIVED`, while **PROCESSING/SUCCEEDED** are determined by consumer code.

### 17.1. Failure Paths to Handle

| Failure | Consequence | Appropriate response |
| --- | --- | --- |
| `tryTransfer` returns `false` | Message not delivered / not enqueued | Report no consumer, quota-controlled fallback, or policy retry |
| Timed `tryTransfer` expires | No handoff; message no longer in queue | Return timeout; do not mark delivered |
| `transfer` interrupted while waiting | Handoff canceled; element not left enqueued | Restore interrupt / propagate cancellation |
| `offer` succeeds, consumer crashes before `take` | Message may stay in JVM queue with no processor | Supervisor, restart consumer, or drain/stop |
| Consumer crashes **after `take`** | Message left the queue; risk of job loss | Ack/retry/durable design |
| Consumer finishes processing, ack lost | Producer may retry and cause duplicate side effects | Idempotency + request ID |
| Queue backlog grows unbounded | Heap/GC pressure and latency | Bounded admission/quota/rate limiting |
| Producer blocks forever in `transfer` | Thread leak/starvation/deadlock | Timed `tryTransfer`, cancellation, executor capacity |
| Worker waiting in `take` on service shutdown | Thread does not exit naturally | Interrupt or ownership-managed poison pill |
| Poison pill sent before stopping producers | New jobs queued behind poison are ignored | Stop submissions before draining/coordinating shutdown |
| Queue treated as durable storage | State lost on JVM crash | Persistent store/broker if durability required |

### 17.2. Do Not Retry Blindly

A request can be **received** by a consumer and fail at a later step; producer retries can then create duplicates. If business logic requires "exactly once," distinguish at-most-once/at-least-once processing, idempotency keys, transaction boundaries, and storage semantics.

**`TransferQueue` does not provide exactly-once.** It is an in-process Java memory synchronization primitive.

### 17.3. Consumer Errors Should Complete the Promise

If a message carries a `CompletableFuture<Result> reply`, the consumer should complete the promise on both branches:

```java
try {
    Result result = process(job);
    reply.complete(result);
} catch (Exception failure) {
    reply.completeExceptionally(failure);
}
```

This is an illustrative snippet; `Result`/`process`/`job`/`reply` are application components. Simply logging the error without `completeExceptionally` can leave the producer waiting forever. Do not catch `Throwable` and treat every JVM `Error` as a normal business error.

## 18. Modern Bounded Producer–Consumer Architecture

A baseline production design:

```text
Client/API request
      |
      v
Validate payload + authentication
      |
      v
Admission control (max in-flight, max payload bytes)
      |
      +--> reject with backpressure response if full
      |
      v
TransferQueue<Job> / bounded queue
      |
      v
Consumer worker pool (known capacity)
      |
      v
Business validation and processing
      |
      +--> complete reply Future on success/failure
      +--> release in-flight permit exactly once
      |
      v
Producer sees processing result/timeout through reply Future

Shutdown supervisor:
  stop producers -> stop admitting jobs -> drain/fail pending jobs
  -> signal consumers (poison/interrupt) -> await termination with deadline
```

### 18.1. Policies to Define Explicitly

- **Admission:** if no permit remains, does the producer do a timed wait or return BUSY?
- **Delivery:** require handoff (`transfer`), best-effort (`tryTransfer`), or enqueue (`offer`)?
- **Processing:** does the processor retry, how many times, and with what time limit?
- **Acknowledgment:** is queue receipt or business completion treated as success?
- **Ordering:** FIFO per producer, per-key order, or unordered?
- **Ownership:** who creates/closes the executor, issues poison pills, and releases permits?
- **Memory:** max messages/bytes retained in the JVM?
- **Failure:** if a consumer crashes after `take`, is the job recovered, and where is it stored?
- **Observability:** are accepted/received/completed/failed counts tracked separately?
- **Shutdown:** is dropping pending best-effort messages acceptable?

### 18.2. Security

A queue does not perform input validation. An unauthenticated producer could send huge payloads or flood `offer`; an unbounded queue creates a memory DoS risk. Apply authentication, per-client quotas, validation, and serialized payload limits.

Do not log API tokens, credentials, or sensitive message bodies when debugging backlogs. Ensure consumers never execute untrusted code directly just because a message arrived via a concurrent collection.

## 19. Performance and Proper Monitoring

`LinkedTransferQueue` can perform well under concurrent producer–consumer workloads, but results depend on:

- Producer/consumer ratio and core count.
- Balance between enqueuing and direct handoff.
- Payload sizes and object allocations.
- Frequency of blocking `transfer` vs. `offer`/`tryTransfer`.
- Thread count, context switches, and scheduler behavior.
- CPU cache contention, memory allocation, and GC.
- Downstream resources like database pools/network endpoints.
- Logging, instrumentation, and per-item processing cost.

**Never promise `LinkedTransferQueue` is always faster than `ArrayBlockingQueue` or `SynchronousQueue`.** Each structure has tradeoffs; benchmarks must compare equivalent semantics/capacity/backpressure.

### 19.1. Useful Metrics

| Metric | Interpretation |
| --- | --- |
| Accepted count | Jobs accepted by the queue/admission layer |
| Transfer success/failure/timeout count | Whether handoffs actually found a receiving consumer |
| Processing success/failure count | Business outcome, **distinct from receipt** |
| In-flight permits used | Pressure on real quota |
| Queue age (P50/P95/P99) | How long jobs wait before a consumer takes them |
| Processing latency (P50/P95/P99) | Consumer work duration |
| Active waiting producer threads | Are many transfers blocked? |
| Waiting consumers estimate | Are consumers idle waiting for work? **Heuristic only** |
| Consumer throughput | Actual processing rate |
| Executor queued tasks/rejections | Is the worker pool saturated? |
| Heap usage/GC pauses | Is an unbounded queue retaining too much data? |
| Dead-letter/retry volume | Processing quality and reliability |

**Do not read `size()` every millisecond as a primary metric:** the JavaDoc notes `size` is not constant-time and may be inaccurate under concurrent modifications. If you need a lightweight gauge, maintain an independent count updated consistently at lifecycle transitions, understanding that gauges still reflect concurrent observation limits.

### 19.2. Testing and Benchmarking

To measure throughput:

1. Build workloads representative of production (payload sizes, producers/consumers, processing cost).
2. Warm up the JVM/JIT, run multiple iterations, and use JMH for microbenchmarks.
3. Measure CPU, memory/allocations, GC, queue age, and percentiles—not only operations/second.
4. Compare `offer`, `transfer`, and `tryTransfer` **under equivalent semantic conditions**, since transfer involves blocking unlike enqueue.
5. Use an executor with adequate capacity to avoid artificial deadlocks.
6. Set deadlines on all integration tests that can block.
7. Never rely on `Thread.sleep(10)` to claim a consumer is waiting.
8. To test receipt behavior, use latches/futures or proper state synchronization in the harness.
9. Never assert multi-producer ordering unless the test enforces an order.
10. Test shutdown with producers blocked in `transfer` and consumers blocked in `take`.
11. Test full quota while the internal queue itself is not full.
12. Test consumer failure after `take` before business ack.
13. Test cancellation and verify zero permit leaks after failures.

### 19.3. Why `hasWaitingConsumer` Is Not a "Free Capacity" Signal

`hasWaitingConsumer` indicates a consumer was waiting **at the snapshot moment**. It does not tell you whether the consumer has enough CPU/DB capacity for heavy work, nor guarantee the consumer is still waiting when you hand off the work. A consumer might call `take` and immediately block on another resource.

Therefore, do not use `hasWaitingConsumer` to decide whether to admit requests or consume RAM past your quota.

## 20. Common Mistakes and Fixes

| Anti-pattern | Why it is wrong | Fix |
| --- | --- | --- |
| Calling `queue.put(e)` and assuming consumer received it | On `LinkedTransferQueue`, `put` only enqueues | Use `transfer` for receipt, or a separate ack |
| Calling `queue.transfer(e)` and assuming DB committed | `transfer` only waits for `take/poll` | Complete a reply promise after business success |
| Ignoring `tryTransfer(e)` returning false | Item is not enqueued and is lost | Handle `false`/explicit fallback |
| Assuming timed `tryTransfer` false retains message | Contract does not leave item in queue | Do not mark delivered; retry per policy |
| Assuming `offer(e, timeout)` waits for consumer | Unbounded `LinkedTransferQueue` just enqueues | Use timed `tryTransfer` |
| Assuming `remainingCapacity` reflects RAM | Always `Integer.MAX_VALUE` | Use quotas and monitor heap |
| Using `size() < N` then enqueue as bounded policy | Non-atomic, O(n)/racy `size` | Bounded queue/semaphore |
| Single-thread executor for producer `transfer` + consumer `take` | Producer holds thread, consumer cannot run | Allocate execution capacity or use nonblocking pattern |
| Blocking thousands of producers in `transfer` | Thread starvation/RAM | Timed handoff, admission limits |
| Checking `hasWaitingConsumer` to guarantee nonblocking `transfer` | Check-then-act race | Trust `tryTransfer` result |
| Using `getWaitingConsumerCount` as a barrier | Approximation, not synchronization | Latch/barrier/explicit coordination |
| Sending `null` as a poison pill | Queue rejects `null` | Type-safe control message |
| Using 1 poison pill for N consumers | One stops, N-1 wait forever | N pills / explicit interrupt / termination |
| Sending poison pills while producers still enqueue | Jobs may arrive after stop signals | Stop admission before shutdown |
| Producer mutating object after enqueue without sync | Data race | Immutable payload/ownership |
| Multiple producers needing strict global order | Per-producer FIFO does not define interleaving | Sequence IDs / ordered coordinator |
| Traversing iterator as accounting snapshot | Weakly consistent | Snapshot/metrics at another layer |
| Using `transfer` to "guarantee exactly-once" | No business ack/durable state | Idempotency, transactions, broker if needed |
| Consumer failing after `take` without notifying producer | Job left queue, reply stays pending | Ack error and retry/dead-letter policy |
| `shutdownNow` then forgetting workers in `transfer` | Unexited/uncleaned tasks may remain | Deadlines, cancellation, `awaitTermination` |
| Not restoring interrupt after catching it | Loses cancellation signal | Propagate or restore interrupt |
| Using unbounded queue for public API flood | Memory DoS | Auth/quota/backpressure |
| Benchmarking `offer` vs `transfer` and declaring winner | Operations have different blocking semantics | Compare equivalent workloads |
| Assuming queue is persistent | JVM crash loses data | Durable storage when required |

## 21. Code Review Checklist

1. Is the actual requirement **enqueue**, **consumer receipt**, or **business processing acknowledgment**?
2. Are the `TransferQueue` interface and `LinkedTransferQueue` implementation used appropriately?
3. Are `offer`/`put` clearly distinguished from `transfer`/`tryTransfer`?
4. Is the boolean return of `tryTransfer` checked instead of ignored?
5. With `tryTransfer(timeout)`, is `false` handled without marking delivered?
6. When `transfer` is interrupted, is it handled cleanly without blind retries?
7. Is it understood that `LinkedTransferQueue` is **unbounded** and `remainingCapacity == Integer.MAX_VALUE`?
8. Is there an admission limit by job count/bytes, or an appropriate bounded queue?
9. Is `size()` avoided for quotas due to O(n) cost and races?
10. Are `hasWaitingConsumer()`/`getWaitingConsumerCount()` avoided as synchronization controls?
11. Does the executor have thread capacity for both waiting producers and running consumers?
12. Are blocking `transfer` calls avoided inside callbacks/event loops needed by consumers to make progress?
13. Are immutable messages or an ownership protocol used for objects after enqueue?
14. Are queue delivery and processing completion separated via reply/ack?
15. Are request IDs/idempotency recorded when retries could cause duplicates?
16. Are consumer failures **after `take`** before ack handled?
17. Are producer failures after enqueue handled without creating double submissions?
18. Is `null` ever used as a message or sentinel? If so, fix it.
19. Are per-producer ordering vs. global ordering requirements clarified?
20. Do callers avoid mutating the collection during iterator/stream traversal and relying on snapshots?
21. Are memory consistency and post-publication immutability respected?
22. Is payload size capped to prevent RAM DoS?
23. During shutdown, are submissions stopped before sending poison pills?
24. Are enough stop signals sent for all running consumers?
25. Is there a policy for worker futures that are canceled, interrupted, or timed out?
26. Are semaphore permits released **exactly once** per terminal lifecycle?
27. Are transfer timeouts separated from processing timeouts?
28. Are accepted/received/processed/failed metrics and queue age tracked separately?
29. Is `drainTo` avoided as an atomic snapshot transaction under concurrency?
30. Are no-consumer, late-consumer, early-consumer, interrupted, and shutdown cases tested?
31. Are single-thread starvation and error paths tested without hanging CI?
32. Is it understood that these APIs remain active in Java 17+ and are not legacy?

## 22. Practice Exercises

**Exercise 1 — Enqueue and receipt.** Run `TransferQueueOfferPutDemo` and `TransferQueueHandoffDemo`. Diagram when the method returns for `offer`, `put`, and `transfer`. Why does only the last method prove consumer receipt?

**Exercise 2 — Single producer, multiple messages.** Send `A, B, C, D` from one producer via `offer`, then consume with one `take` consumer. Verify FIFO and contrast with concurrent producers.

**Exercise 3 — No consumer.** Run `TransferQueueTryTransferNoConsumerDemo`. Try timeouts of 0, 50, and 100 ms; explain why the queue remains empty.

**Exercise 4 — Waiting consumer.** Run `TransferQueueTryTransferWaitingDemo`. Replace waiting `take` with `poll(timeout)`; keep a harness deadline and avoid using snapshot counts for business synchronization.

**Exercise 5 — Timed handoff.** Run `TransferQueueTimedTransferSuccessDemo`; in another test, have the consumer arrive after timeout and verify the item is not retained. Ensure the test never hangs.

**Exercise 6 — Interruption.** Run `TransferQueueInterruptDemo`. Why does `InterruptedException` not automatically mean business processing failed in another workflow? Propose a safe retry policy.

**Exercise 7 — Memory publication.** Run `TransferQueueVisibilityDemo`. Replace the payload with an immutable record containing integer fields. Explain happens-before across the queue.

**Exercise 8 — Mutable payload.** Intentionally have the producer mutate an `int[]` after enqueue (in a test sandbox) to identify the data race. Fix it using copy-on-handoff or immutable data.

**Exercise 9 — Backpressure.** Run `TransferQueueBoundedIngressDemo` with 3 permits and 8 items; verify the queue never exceeds the quota before a consumer processes items.

**Exercise 10 — Ack after processing.** Run `TransferQueueReceiptVsAckDemo`. Add a case where the consumer fails after `take` and completes the promise exceptionally; the producer must see the error rather than treating transfer success as job success.

**Exercise 11 — Poison pills.** Run `TransferQueuePoisonPillDemo` with 3 consumers. Send three stop messages and ensure no other producer enqueues after stop.

**Exercise 12 — Controlled shutdown.** In a test, leave a consumer blocked on `take` and call `shutdownNow()`; wait for the Future/`awaitTermination` within a deadline. Compare with a worker receiving a poison pill.

**Exercise 13 — Drain.** Run `TransferQueueDrainDemo` with 5 messages and `drainTo(batch, 3)`. Explain why the drained batch is not automatically finished processing.

**Exercise 14 — `LinkedTransferQueue.size`.** Observe `size` without concurrency for illustration; under concurrent load, why can the value be racy and O(n)?

**Exercise 15 — `WaitingConsumerCount`.** Observe `getWaitingConsumerCount()` with 2 waiting consumers. Why must this number not be used to enforce exactly-once assignment?

**Exercise 16 — `SynchronousQueue`.** Write the same example using `SynchronousQueue` and `put`. What changes due to zero capacity, and why cannot it be cast to `TransferQueue`?

**Exercise 17 — Bounded queue.** Replace `LinkedTransferQueue` with `ArrayBlockingQueue<>(2)` and `put`. Compare the producer blocking condition: out of free space rather than waiting for consumer receipt of a specific job.

**Exercise 18 — Ordering.** Create two producers sending messages with sequence IDs; have consumers collect all messages and sort by producer ID/sequence. Explain the difference between per-producer FIFO and global business ordering.

**Exercise 19 — Resource limits.** Design a public API accepting messages with max payload bytes, per-client quota, active jobs limit, and processing deadlines; describe when to return BUSY.

**Exercise 20 — Production review.** Build a producer–consumer service with `LinkedTransferQueue<Job>`, fixed workers, ack futures, max in-flight semaphore, graceful shutdown, idempotency keys, and metrics; confirm business success only after processing.

## 23. Conclusion

- `TransferQueue<E>` extends `BlockingQueue<E>`, giving producers the choice to **enqueue** or **wait for consumer receipt**; `LinkedTransferQueue<E>` is an unbounded implementation still valid in Java 17+.
- `offer`/`put` **do not wait for consumer receipt** on `LinkedTransferQueue`; `transfer` **waits for receipt**; `tryTransfer(e)` succeeds only if a consumer is waiting; timed `tryTransfer` sets a deadline.
- When `tryTransfer` returns `false`, **the element is not enqueued**. Ignoring the boolean can lose data.
- `transfer` completes when a consumer calls **`take/poll`**, which **does not mean business processing succeeded**. For processing acknowledgment, use a separate reply/completion protocol.
- `LinkedTransferQueue` has **no capacity limit**, yet the heap is finite. Implement bounded admission/backpressure and avoid using `size()` as a quota.
- `hasWaitingConsumer`/`getWaitingConsumerCount` are snapshots/estimates; **never** use them for check-then-act synchronization.
- The queue provides happens-before when publishing an item to a consumer, but **does not make mutable payloads thread-safe**.
- Ensure enough execution capacity for blocked transfers and consumers to progress; also design interrupts, timeouts, and shutdown so threads are not held indefinitely.
- Poison pills can stop N consumers when N stop signals are issued at the right time; queues have no automatic close, transaction, or durable persistence.
- Choose the queue for the job: `SynchronousQueue` for zero-capacity rendezvous, a bounded `BlockingQueue` for capacity backpressure, and `LinkedTransferQueue` when mixing enqueue and handoff.
- The methods and principles in this lesson are based on current Java SE, without relying on obsolete or legacy knowledge.

## Official Documentation

- [TransferQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/TransferQueue.html): `transfer`, `tryTransfer`, timed transfer, waiting consumer counts, and behavior on timeout/interruption.
- [LinkedTransferQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): unbounded queue, per-producer FIFO, O(n) `size`, memory consistency, `put`/`offer`.
- [TransferQueue — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TransferQueue.html): baseline Java 17 compatible version.
- [LinkedTransferQueue — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): implementation contract on JDK 17.
- [BlockingQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `put`/`take`, memory effects, capacity, and `drainTo`.
- [SynchronousQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): zero-capacity rendezvous.
- [ArrayBlockingQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded queue with backpressure when full.
- [Semaphore — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): controlling the number of in-flight jobs.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, cancel, termination.
- [CompletableFuture — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): business processing acknowledgment for success/failure.