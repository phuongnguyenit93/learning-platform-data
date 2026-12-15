# Concurrent Queues in Java: Distinguishing Enqueue From Transfer to Receiver

## 1. Why Does "Put in Queue" Not Mean "Received by Consumer"?

In a producer–consumer system, the producer often needs to know **at what level its submission succeeded**. The following two statements are not the same:

- **Enqueued:** the data has been accepted so a receiver can take it in the future.
- **Transferred to a receiver (`transfer`):** a consumer has received that exact element via a retrieval operation from the queue.

There is even a third independent level:

- **Business-processed:** the consumer not only received the data, but also executed business logic, persisted to a database, completed a transaction, or produced a result.

The lesson **"Distinguishing Enqueue From Transfer to Receiver"** in the **"Concurrent Queues"** topic focuses on `java.util.concurrent.TransferQueue<E>` and `LinkedTransferQueue<E>`. Introduced in **Java 7**, these APIs **still apply in Java 17+**. They allow a single data structure to support both standard enqueue and consumer-waiting handoff modes.

Core rules:

```text
put(e) / offer(e)
  Producer: queue accepts e
  Producer: returns
  Consumer: may NOT have received it yet

transfer(e)
  Producer: submits e to handoff / queue mechanism if needed
  Producer: WAITS until a consumer receives that exact e
  Consumer: take()/poll(...) retrieves e
  Producer: transfer(e) returns
  Consumer: may NOT have finished business processing yet

tryTransfer(e)
  Matching waiting consumer present: delivers immediately, returns true
  No waiting consumer: returns false, DOES NOT enqueue e

tryTransfer(e, timeout, unit)
  Waits for consumer receipt within deadline
  Success: returns true
  Expires before receipt: returns false; DOES NOT leave e in queue
```

**None of the APIs above prove by themselves that the consumer finished business work.** If final confirmation is required, design a separate acknowledgment.

## 2. Distinguishing `Queue`, `BlockingQueue`, and `TransferQueue`

### 2.1. `Queue<E>`

`Queue` defines basic operations:

- `offer(e)`: attempts to insert an element into the queue.
- `poll()`: retrieves and removes the head element, returning `null` if empty.
- `peek()`: inspects the head element without removing it.

`offer(e)` returning `true` usually only proves the queue accepted the element. It is **not a consumer acknowledgment**. On capacity-bounded queues, `offer` can return `false` when full.

### 2.2. `BlockingQueue<E>`

`BlockingQueue` adds `put(e)` and `take()`, along with timed variants of `offer`/`poll`.

- `put(e)` can wait when a bounded queue is full.
- `take()` waits until an element is available to remove.
- `poll(timeout, unit)` waits up to a limit, then returns `null` if no element is available.
- A producer waiting for **free capacity** is different from waiting for a **consumer to receive the element**.

For example, on a full `ArrayBlockingQueue`, `put(e)` waits because **no capacity remains**. Yet when `put(e)` finally returns, `e` has not necessarily been taken by a consumer.

### 2.3. `TransferQueue<E>`

`TransferQueue` **extends `BlockingQueue`**, adding:

- `transfer(e)`: waits for a consumer to receive the element if necessary.
- `tryTransfer(e)`: transfers immediately only if a consumer is waiting; otherwise returns false without enqueuing.
- `tryTransfer(e, timeout, unit)`: waits up to a deadline for consumer receipt.
- `hasWaitingConsumer()`: observes whether a waiting consumer currently exists.
- `getWaitingConsumerCount()`: **estimates** the number of waiting consumers.

Per Java SE 17 documentation, a `TransferQueue` may be bounded or unbounded depending on the implementation. Do not equate the `TransferQueue` interface with a single concrete class.

### 2.4. `LinkedTransferQueue<E>`

`LinkedTransferQueue` is a concurrent implementation **without a logical capacity limit** (unbounded), backed by linked nodes, supporting direct transfer. In Java 17:

- `offer(e)`, `add(e)`, `put(e)` insert at the tail of the queue.
- `put(e)` **does not wait for a consumer** because there is no capacity constraint.
- `remainingCapacity()` returns `Integer.MAX_VALUE`, **without promising infinite JVM memory**.
- `transfer(e)` waits until a consumer receives `e`.
- `tryTransfer(e)` succeeds only when a consumer is immediately waiting to receive.
- `tryTransfer(e, timeout, unit)` fails upon timeout without leaving `e` in the queue.
- `null` is rejected as an element.

Java may match producers and consumers using lock-free/nonblocking mechanisms depending on implementation, but never build business logic on assumptions about how internal nodes are linked or private queue state.

## 3. Comparison Table of `LinkedTransferQueue` Operations

| Producer API | Can wait? | Without a consumer | Success return condition | Left in queue when no receiver? |
| --- | --- | --- | --- | --- |
| `add(e)` | Does not wait for receiver | Inserts `e` | `e` accepted by queue | **Yes** |
| `offer(e)` | Does not wait for receiver | Inserts `e` | Returns `true` | **Yes** |
| `put(e)` | Does not wait for receiver in `LinkedTransferQueue` | Inserts `e` | Method returns | **Yes** |
| `offer(e, timeout, unit)` | Does not wait for capacity in this class | Inserts `e` | Returns `true` | **Yes** |
| `transfer(e)` | **Yes**; interruptible | `e` may sit in queue while producer waits | Consumer **received `e`** | Possibly while waiting; after returning true, already received |
| `tryTransfer(e)` | Does not wait | Returns `false` | Waiting consumer received immediately | **No** |
| `tryTransfer(e, timeout, unit)` | **Timed**; interruptible | Temporarily places `e` in wait state | `true` if received before deadline; `false` on timeout | **No** after timeout |

This table describes **`LinkedTransferQueue`**, not every `TransferQueue` implementation. Specifically, `put` on a bounded queue may block on **capacity**, while `transfer` waits for **reception**.

Consumer methods:

| Consumer API | When queue is empty | After success |
| --- | --- | --- |
| `take()` | Waits | Returns and removes one element |
| `poll()` | Returns `null` immediately | Returns and removes one element |
| `poll(timeout, unit)` | Waits up to deadline | Returns element or `null` |
| `peek()` | Returns `null` immediately | **Does not** remove, **does not** confirm transfer |
| `iterator()` | Weakly consistent view | Not a delivery confirmation mechanism |

When receiver-waiting semantics are needed, use **`transfer`/`tryTransfer`**, rather than inferring from `offer`, `put`, `peek`, or `size`.

## 4. Enqueue: `put` and `offer` Return Before Consumer Receipt

Consider:

```java
LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();

queue.put("PENDING");

System.out.println(queue.isEmpty()); // false
System.out.println(queue.take());    // PENDING
```

No consumer thread needs to be waiting when `put("PENDING")` returns. The element is ready for a consumer to take later. On an unbounded `LinkedTransferQueue`, `put` needs no capacity wait.

Suppose a request must complete within 5 minutes. Merely because `put` did not throw does not mean:
- Any consumer thread has run.
- Any consumer is still alive.
- A consumer has called `take`.
- A consumer has committed data.
- Data is durably persisted.
- The application will finish before the deadline.

**An in-memory queue is not a durable message broker.** If the JVM terminates before a consumer retrieves elements, in-memory items can be lost. Durability requires designs like a database, outbox, or appropriate message broker.

### 4.1. Why Is `put` Named "Blocking" Yet Does Not Block in This Class?

Because `put` is a `BlockingQueue` method; in other implementations, it can wait for free capacity. `LinkedTransferQueue` is not capacity-bounded, so inserting elements does not wait for space.

Do not generalize "`put` is always nonblocking" to every `BlockingQueue`. The difference lies in the implementation and when the queue must be constrained.

### 4.2. What If a Consumer Is Already Waiting in the Queue?

When a consumer is already blocked on `take()`, `put(e)` can immediately satisfy the consumer's request. However, **the `put` API does not force the producer to wait until a consumer receives it**; the producer receives no distinct receipt signal. If the requirement is "the producer proceeds only after a consumer receives `e`," use `transfer(e)` or another ack protocol.

### 4.3. When Is Plain Enqueue Right?

`put`/`offer` fit when:
- The producer should not wait on consumer availability.
- Tasks can be processed later.
- Queuing/retries/backpressure are managed at the system layer.
- Business logic does not need the producer to confirm the exact moment of receipt.
- Lag monitoring and shutdown handling exist to avoid losing in-memory data.

If the producer must wait for **processing completion**, neither enqueue nor transfer suffices; a separate business acknowledgment is required.

## 5. `transfer(e)`: Waiting for a Consumer to Receive That Exact `e`

### 5.1. API Contract

`TransferQueue.transfer(E e)` means:

> Transfers the element to a consumer, waiting if necessary to do so.

With `LinkedTransferQueue`, if a consumer is already waiting in `take()` or timed `poll(...)`, it can hand off immediately. Otherwise, the element is placed at the tail of the queue while the producer **waits until a consumer receives it**.

```java
LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();

// Producer thread:
queue.transfer("WORK"); // May wait until receiver takes WORK.

// Consumer thread:
String work = queue.take(); // Receives and removes WORK.
```

This is a **multi-threaded illustrative snippet**, not two sequential lines on the same thread; calling `transfer` before `take` on the same thread can wait forever.

### 5.2. Do Not Confuse "Currently in Queue" With "Producer Stopped Waiting"

When no consumer exists yet, `transfer(e)` may place the element in the queue while **the producer remains blocked**. At that moment:

```text
Producer: transfer("WORK") waiting
Queue:    [WORK]
Consumer: has not called take() yet
```

Seeing `queue.peek() == "WORK"` **does not prove** the producer received an acknowledgment. After the consumer takes `WORK`:

```text
Producer: transfer("WORK") returns
Queue:    no longer holds WORK from that operation
Consumer: received WORK, may be about to process it
```

This is the major difference between "inserted/visible" and "received by consumer."

### 5.3. `transfer` Does Not Wait for Consumer Business Processing

A consumer can call `take()`, receive `WORK`, and then spend several seconds writing to a database. `transfer("WORK")` may already have returned before the database is written.

If the requirement is **"the processor has finished,"** add a future/ack token or persistent acknowledgment mechanism rather than misusing `transfer` as a completion guarantee.

### 5.4. Interruption While the Producer Waits

`transfer` can throw `InterruptedException` if the producer thread is interrupted while waiting. The API contract states that **on interruption, the element is not left in the queue**. Similarly, `null` elements are rejected.

Handling interrupts properly:

```java
try {
    queue.transfer(payload);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Return cancelled status/propagate; do not retry indefinitely.
}
```

In practice, if an interrupt races with consumer receipt, the caller must rely on the actual completion outcome and an idempotency/ack protocol rather than building business correctness on unguaranteed scheduling assumptions.

## 6. `tryTransfer(e)`: Immediate Handoff or Rejection Without Enqueuing

Per Java SE 17 documentation:

- If a **waiting consumer is already present**, `tryTransfer(e)` delivers the element immediately and returns `true`.
- If **no waiting consumer exists**, it returns `false` and **does not insert `e` into the queue**.

```java
LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();

boolean sent = queue.tryTransfer("NOW");

System.out.println(sent);            // false: no waiting consumer yet.
System.out.println(queue.isEmpty()); // true: NOW was not enqueued.
```

This snippet runs with no consumer thread created. Note: you cannot assume "if `tryTransfer` is false, `e` can definitely be fetched later with `poll`" — because `e` **is not in the queue**.

### 6.1. Checking Waiting Consumers Properly

`hasWaitingConsumer()` reflects only an **instantaneous state**; a consumer may leave the waiting state right after you check. Avoid:

```java
if (queue.hasWaitingConsumer()) {
    queue.tryTransfer(work);
    // Wrong if boolean is ignored: race between check and transfer!
}
```

Instead of check-then-act, call `tryTransfer` directly and **check the resulting boolean**:

```java
if (!queue.tryTransfer(work)) {
    // No immediate handoff: fallback / reject / enqueue per policy.
    queue.offer(work); // Only if business logic permits queue backlog.
}
```

This snippet assumes `work` is defined. If fallback enqueuing is an option, recognize that it **changes semantics** from direct handoff to deferred delivery. Never fall back silently when a client requires an immediate receiver.

### 6.2. Appropriate Use-Case Example

Suppose a system tracks whether "an idle consumer is currently waiting for work":

- For best-effort direct assignment mode, call `tryTransfer`.
- If `true`, a consumer received it directly.
- If `false`, reject the work or route it to a separate backlog per policy.

**Do not use `hasWaitingConsumer()` as a lock guaranteeing direct assignment**, since it is only a snapshot.

## 7. `tryTransfer(e, timeout, unit)`: Bounded-Time Handoff

### 7.1. Outcomes

```java
boolean received = queue.tryTransfer(
        "REQUEST", 500, TimeUnit.MILLISECONDS);
```

Meaning:
- `true`: a consumer received `REQUEST` before the deadline.
- `false`: timeout elapsed before `REQUEST` was received; per contract, **it is not left in the queue**.
- `InterruptedException`: the waiting thread was interrupted; per contract, the element is not left in the queue in this branch.

This is a **receipt timeout**, not a deadline for completing business processing.

### 7.2. While Waiting, the Element May Be Present

On `LinkedTransferQueue`, when no consumer is ready, the producer can place `e` into the queue and wait. Thus before timeout, `peek()` may see `e`. Yet once the deadline passes and the method returns `false`, `e` **is no longer retained by the queue from that attempt**.

Do not glance at `isEmpty()` at a single instant to conclude whether a timed handoff succeeded or failed; the boolean/exception outcome of the operation is the authoritative signal.

### 7.3. Zero Timeout Is Not Equivalent to Enqueue

`tryTransfer(e, 0, NANOSECONDS)` provides no meaningful wait time: it can hand off only if a consumer is ready immediately; otherwise it returns `false` **without enqueuing**.

This differs completely from `offer(e)` on `LinkedTransferQueue`: `offer` can accept `e` even with no consumer present.

### 7.4. Choosing an Appropriate Timeout

A deadline must not be treated as proof that the system will finish processing before that deadline. If you want:
1. Wait up to 200ms for a receiver;
2. Then wait up to 2s for processing;

those are **two independent phases**. The second phase needs its own acknowledgment and must handle late results arriving after timeout.

### 7.5. Warning on Retries

If a handoff times out and the application retries the same request later, attach a **request id** so consumers do not process duplicates if another submission path, external retry, or network fault occurs. The `LinkedTransferQueue` contract does not turn end-to-end business logic into exactly-once.

## 8. How Does Handoff Differ From Business Processing Acknowledgment?

### 8.1. A Three-Level Pipeline

```text
Producer                    LinkedTransferQueue            Consumer
  |                                |                          |
  | ------ put(request) ---------> |                          |
  | <----- put returned --------- |                          |
  |       ENQUEUED                 |                          |
  |                                | ---- take() ------------>|
  |                                |      RECEIVED            |
  |                                |                          | process
  |                                |                          | database.commit()
  |                                |                          | DONE
  |
  | ------ transfer(request) ----> |                          |
  |         waits...               | ---- take() ------------>|
  | <----- transfer returns ------ |      RECEIVED            |
  |                                |                          | process
  |                                |                          | DONE
```

`transfer` only changes the point at which the producer **can proceed after a receiver takes the element**. It does not wait for the consumer's business processing method to return.

### 8.2. When Processing Ack Is Required

An illustrative approach using a future inside the payload:

```java
record Job(String requestId, String content,
           CompletableFuture<Boolean> processed) {}

LinkedTransferQueue<Job> queue = new LinkedTransferQueue<>();

// Producer side:
Job job = new Job("job-123", "payload", new CompletableFuture<>());
queue.transfer(job); // Waits for consumer to receive job.
boolean success = job.processed().get(2, TimeUnit.SECONDS);

// Consumer side, running on another thread:
Job incoming = queue.take();
try {
    // Business processing, e.g., DB write per protocol.
    incoming.processed().complete(true);
} catch (RuntimeException failed) {
    incoming.processed().completeExceptionally(failed);
}
```

This is **illustrative code combining two threads**, not a standalone runnable class. It requires importing `java.util.concurrent.*` and managing cancellation, shutdown, timeouts, and retries explicitly. `CompletableFuture.get` also throws `InterruptedException`, `ExecutionException`, and `TimeoutException`, which production code must handle.

**Limitations:** future acks exist only within the same JVM and do not provide durability. If the consumer dies after `take` before completing the future, the producer may time out. If the consumer finishes the DB write but dies before acking, a retry can cause duplicate side effects. Stronger guarantees require transactions/idempotent consumers or durable state persistence.

### 8.3. Why Not Call `transfer` "Processed"?

A `take()` return only **hands over the object**. Consumer code might:
- Be scheduled but not yet start processing.
- Throw an exception during processing.
- Be interrupted or shut down.
- Cause partial side effects before failing.
- Finish processing without yet recording the ack.

Never conflate receipt with completion or durability in API contracts.

## 9. Consumer Waiting via `take` and `poll(timeout)`

### 9.1. `take()`

`take()` is a blocking consumer operation: when the queue is empty, the thread waits. With `TransferQueue`, a producer calling `tryTransfer(e)` can match directly with a consumer waiting in `take()`.

### 9.2. Non-Waiting `poll()`

`poll()` returns `null` immediately when empty. If a consumer only calls `poll()` occasionally, a `tryTransfer(e)` call occurring when **no consumer is waiting** returns `false`. The queue is not broken; this follows the contract.

### 9.3. `poll(timeout, unit)`

Timed `poll` lets a consumer wait for an element up to a limit. While waiting, it acts as a **waiting consumer** eligible to receive `tryTransfer`/`transfer`. If the deadline expires and the consumer returns `null`, the producer loses the chance for an immediate handoff.

### 9.4. Do Not Use `peek` to Confirm Transfer

`peek` inspects the element **without removing it**. A producer waiting in `transfer` is not released merely because an observer called `peek` and saw the element. Release requires a consumer receiving/removing the element per queue semantics.

### 9.5. Multiple Consumers

With multiple consumers, a single element is received by only one consumer in the corresponding dequeue/handoff operation. However:
- Never assume a specific consumer will be chosen.
- Never infer that work will be processed in the completion order of concurrent producers.
- Never infer from `getWaitingConsumerCount()` that a certain number of consumers have "promised" to accept work.
- If routing to a specific consumer is needed, use an appropriately partitioned queue/channel structure.

## 10. Checking Waiting Consumer State Does Not Replace Transfer

`TransferQueue` offers:

```java
boolean hasWaiter = queue.hasWaitingConsumer();
int estimatedWaiters = queue.getWaitingConsumerCount();
```

These two indicators help with monitoring/heuristic scheduling but cannot substitute for the outcome of `tryTransfer`:

- `hasWaitingConsumer()` reflects state **at the time of the call**, which can change immediately afterward.
- `getWaitingConsumerCount()` is an **estimate**, unsuitable as an exact thread-count check.
- A consumer might enter `take()` right after the check.
- Another producer might match the consumer right between your check and your transfer.

### 10.1. Avoid Check-Then-Act

Wrong:

```java
if (queue.hasWaitingConsumer()) {
    queue.transfer(work); // May still block if consumer state changed.
}
```

Better if **non-blocking** behavior is required:

```java
boolean handedOff = queue.tryTransfer(work);
if (!handedOff) {
    // Return error / enqueue backlog / retry per policy.
}
```

If a **bounded block** is required:

```java
boolean handedOff = queue.tryTransfer(
        work, 500, TimeUnit.MILLISECONDS);
```

In the snippets above, `queue`/`work` must be defined in the method; handle checked `InterruptedException` in the timed variant.

### 10.2. Do Not Use `size`/`isEmpty` as a Correctness Boundary

`LinkedTransferQueue.size()` traverses nodes and may be **inaccurate if the structure is concurrently modified**. `isEmpty()` is likewise a snapshot. `remainingCapacity()` is always `Integer.MAX_VALUE` regardless of actual free JVM memory.

- Metrics: approximate `size` can be read for monitoring, keeping its traversal cost in mind.
- Correctness: rely on operation outcomes, ack protocols, and application-managed state.
- Backpressure: use quotas/semaphores or an appropriate bounded queue instead of continuous `size` polling.

## 11. Backpressure, Capacity, and Stalling Risks

### 11.1. `LinkedTransferQueue` Is Unbounded

If producers call `put` faster than consumers drain, the backlog can grow until the JVM runs out of memory. `remainingCapacity() == Integer.MAX_VALUE` is not a sensible memory limit.

To cap pending work:
- Use a bounded queue like `ArrayBlockingQueue`/`LinkedBlockingQueue(capacity)` when only enqueuing is needed.
- For handoffs, apply application-level quotas/semaphores and track tasks waiting in `transfer`.
- Configure producer concurrency, rate limits, deadlines, and monitoring.
- Do not tie up all producer workers of an executor waiting on consumers when no threads remain to run consumers.

### 11.2. `transfer` Can Block Indefinitely

`transfer(e)` has no built-in timeout. If no consumer ever calls `take/poll`, the producer can wait forever unless interrupted or handled externally.

If the system needs deadlines, prefer `tryTransfer(e, timeout, unit)`. If consumers might die, never call `transfer` from an event loop or non-blockable thread.

### 11.3. Handoff Does Not Equal a Zero-Capacity Queue

`SynchronousQueue<E>` is a **zero-capacity** `BlockingQueue` used for direct producer/consumer handoff. It is not a `TransferQueue` implementation, though `put` on `SynchronousQueue` waits for a receiver per its own semantics.

`LinkedTransferQueue` differs because it **can hold a backlog** when `put/offer` are used, combining enqueue and handoff in one implementation.

### 11.4. Avoid Same-Thread Deadlock

Do not do this:

```java
LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
queue.transfer("X"); // Waits for receiver...
String value = queue.take(); // Cannot reach here on the same thread.
```

Without another consumer thread, execution never gets past `transfer`. In tests, create a separate consumer thread and use latches/deadlines for verification instead of using `Thread.sleep` to "hope" the consumer ran.

## 12. Compiled and Verified Java 17+ Example

The program `QueueTransferSemanticsDemo.java` demonstrates five scenario groups:

1. **Enqueue `put/offer`:** returns without a consumer present; `take/poll` later retrieves the exact element.
2. **Immediate `tryTransfer`:** without a consumer, returns false and does not enqueue; with a consumer waiting in `take`, returns true and transfers the exact element.
3. **`transfer` waits for receipt:** producer begins `transfer` with no consumer yet; element appears in queue while producer still waits. Consumer takes `WORK`; producer returns **before consumer is allowed to do business processing**, proving receive differs from process.
4. **Timed `tryTransfer`:** without a consumer, times out without retaining the element; with a consumer arriving within the deadline, returns true.
5. **Interrupting pending `transfer`:** waiting producer is interrupted, catches `InterruptedException`, and the element does not remain in the queue.

The program uses `CountDownLatch` to confirm threads reached test checkpoints, `AtomicReference` to propagate errors across threads, bounded `Thread.join`, and a helper `until(...)` using `Thread.onSpinWait()` **strictly for testing** to observe controlled states. Do not copy continuous spin loops into production. No networking, file I/O, or backend is needed.

**Save the entire block below into `QueueTransferSemanticsDemo.java`**:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.function.BooleanSupplier;

public final class QueueTransferSemanticsDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static void await(CountDownLatch latch, String label)
            throws InterruptedException {
        check(latch.await(3, TimeUnit.SECONDS), label);
    }

    static void join(Thread thread) throws InterruptedException {
        thread.join(3000);
        if (thread.isAlive()) {
            thread.interrupt();
            throw new AssertionError("Thread did not finish: "
                    + thread.getName());
        }
    }

    static void until(BooleanSupplier predicate, String label) {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);
        while (!predicate.getAsBoolean()) {
            if (System.nanoTime() >= deadline) {
                throw new AssertionError(label);
            }
            Thread.onSpinWait(); // For this small deterministic test only.
        }
    }

    static void queuedOfferAndPut() throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
        queue.put("PENDING");
        check(queue.size() == 1, "put should enqueue");
        check(queue.remainingCapacity() == Integer.MAX_VALUE,
                "LinkedTransferQueue is unbounded");
        System.out.println("enqueue.putReturnedWithoutConsumer=true");
        System.out.println("enqueue.elementStillQueued=" + !queue.isEmpty());
        System.out.println("enqueue.take=" + queue.take());

        boolean offered = queue.offer("OFFERED");
        check(offered, "offer should succeed");
        System.out.println("enqueue.offerAccepted=" + offered);
        System.out.println("enqueue.poll=" + queue.poll());
        check(queue.isEmpty(), "enqueue cleanup");
    }

    static void nonblockingTransfer() throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
        boolean missed = queue.tryTransfer("NO_CONSUMER");
        check(!missed && queue.isEmpty(), "no waiting consumer");
        System.out.println("tryTransfer.noConsumer=" + missed);
        System.out.println("tryTransfer.noConsumerRetained=" + !queue.isEmpty());

        CountDownLatch ready = new CountDownLatch(1);
        AtomicReference<String> received = new AtomicReference<>();
        AtomicReference<Throwable> error = new AtomicReference<>();
        Thread consumer = new Thread(() -> {
            ready.countDown();
            try {
                received.set(queue.take());
            } catch (Throwable problem) {
                error.set(problem);
            }
        }, "direct-consumer");
        consumer.start();
        try {
            await(ready, "consumer not ready");
            until(queue::hasWaitingConsumer, "consumer not waiting");
            boolean sent = queue.tryTransfer("DIRECT");
            check(sent, "immediate transfer should match");
            join(consumer);
            check(error.get() == null, "consumer exception");
            check("DIRECT".equals(received.get()), "wrong receipt");
            check(queue.isEmpty(), "direct transfer cleanup");
            System.out.println("tryTransfer.waitingConsumer=" + sent);
            System.out.println("tryTransfer.received=" + received.get());
        } finally {
            consumer.interrupt();
            join(consumer);
        }
    }

    static void blockingHandoff() throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
        CountDownLatch producerStarted = new CountDownLatch(1);
        CountDownLatch producerReturned = new CountDownLatch(1);
        AtomicReference<Throwable> error = new AtomicReference<>();
        Thread producer = new Thread(() -> {
            producerStarted.countDown();
            try {
                queue.transfer("WORK");
            } catch (Throwable problem) {
                error.compareAndSet(null, problem);
            } finally {
                producerReturned.countDown();
            }
        }, "transfer-producer");

        producer.start();
        try {
            await(producerStarted, "producer did not start");
            until(() -> "WORK".equals(queue.peek()),
                    "transfer was not queued");
            check(producerReturned.getCount() == 1L,
                    "transfer returned before receipt");
            System.out.println("transfer.queuedWhileWaiting=true");
            System.out.println("transfer.blockedBeforeTake=true");

            CountDownLatch consumerReceived = new CountDownLatch(1);
            CountDownLatch allowProcessing = new CountDownLatch(1);
            CountDownLatch processed = new CountDownLatch(1);
            AtomicReference<String> value = new AtomicReference<>();
            Thread consumer = new Thread(() -> {
                try {
                    value.set(queue.take());
                    consumerReceived.countDown();
                    if (!allowProcessing.await(3, TimeUnit.SECONDS)) {
                        throw new AssertionError("processing gate timeout");
                    }
                    processed.countDown();
                } catch (Throwable problem) {
                    error.compareAndSet(null, problem);
                    consumerReceived.countDown();
                }
            }, "transfer-consumer");
            consumer.start();
            try {
                await(consumerReceived, "not received");
                await(producerReturned, "producer still blocked");
                check(error.get() == null, "handoff failed: " + error.get());
                check("WORK".equals(value.get()), "wrong work");
                check(processed.getCount() == 1L,
                        "business work was not gated");
                System.out.println("transfer.received=" + value.get());
                System.out.println("transfer.returnedBeforeProcessing=true");
            } finally {
                allowProcessing.countDown();
                join(consumer);
            }
            await(processed, "work not processed");
            check(queue.isEmpty(), "transfer cleanup");
            System.out.println("transfer.processingConfirmed=true");
        } finally {
            producer.interrupt();
            join(producer);
        }
    }

    static void timedTransfer() throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
        boolean noConsumer = queue.tryTransfer(
                "EXPIRE", 100, TimeUnit.MILLISECONDS);
        check(!noConsumer && queue.isEmpty(), "timed timeout");
        System.out.println("timed.noConsumer=" + noConsumer);
        System.out.println("timed.expiredElementRetained=" + !queue.isEmpty());

        CountDownLatch producerStarted = new CountDownLatch(1);
        AtomicBoolean successful = new AtomicBoolean();
        AtomicReference<Throwable> error = new AtomicReference<>();
        Thread producer = new Thread(() -> {
            producerStarted.countDown();
            try {
                successful.set(queue.tryTransfer(
                        "WITH_CONSUMER", 3, TimeUnit.SECONDS));
            } catch (Throwable problem) {
                error.set(problem);
            }
        }, "timed-producer");
        producer.start();
        try {
            await(producerStarted, "timed producer not ready");
            until(() -> "WITH_CONSUMER".equals(queue.peek()),
                    "timed element not visible");
            String received = queue.take();
            join(producer);
            check(error.get() == null, "timed transfer failed");
            check(successful.get() && "WITH_CONSUMER".equals(received),
                    "timed transfer not received");
            System.out.println("timed.withConsumer=" + successful.get());
            System.out.println("timed.received=" + received);
        } finally {
            producer.interrupt();
            join(producer);
        }
    }

    static void interruptedTransfer() throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();
        CountDownLatch entered = new CountDownLatch(1);
        AtomicBoolean caught = new AtomicBoolean();
        AtomicReference<Throwable> error = new AtomicReference<>();
        Thread producer = new Thread(() -> {
            entered.countDown();
            try {
                queue.transfer("ABORT");
            } catch (InterruptedException expected) {
                caught.set(true);
                Thread.currentThread().interrupt();
            } catch (Throwable problem) {
                error.set(problem);
            }
        }, "cancelled-producer");
        producer.start();
        try {
            await(entered, "producer not entered");
            until(() -> "ABORT".equals(queue.peek()),
                    "pending transfer not observed");
            producer.interrupt();
            join(producer);
            check(error.get() == null, "unexpected transfer error");
            check(caught.get() && queue.isEmpty(), "interrupt cleanup");
            System.out.println("interrupt.caught=" + caught.get());
            System.out.println("interrupt.elementRetained=" + !queue.isEmpty());
        } finally {
            producer.interrupt();
            join(producer);
        }
    }

    public static void main(String[] args) throws Exception {
        queuedOfferAndPut();
        nonblockingTransfer();
        blockingHandoff();
        timedTransfer();
        interruptedTransfer();
        System.out.println("checks=PASS");
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 QueueTransferSemanticsDemo.java
java QueueTransferSemanticsDemo
```

**Exact stdout verified with `javac` and `java`:**

```text
enqueue.putReturnedWithoutConsumer=true
enqueue.elementStillQueued=true
enqueue.take=PENDING
enqueue.offerAccepted=true
enqueue.poll=OFFERED
tryTransfer.noConsumer=false
tryTransfer.noConsumerRetained=false
tryTransfer.waitingConsumer=true
tryTransfer.received=DIRECT
transfer.queuedWhileWaiting=true
transfer.blockedBeforeTake=true
transfer.received=WORK
transfer.returnedBeforeProcessing=true
transfer.processingConfirmed=true
timed.noConsumer=false
timed.expiredElementRetained=false
timed.withConsumer=true
timed.received=WITH_CONSUMER
interrupt.caught=true
interrupt.elementRetained=false
checks=PASS
```

### 12.1. Explaining `enqueue.*`

`queue.put("PENDING")` returns without a consumer, leaving the element in the queue; `queue.take()` retrieves it later. `offer("OFFERED")` returns `true`, and `poll()` retrieves `OFFERED`. These results verify only **queue insertion acceptance**, not whether a worker processes them afterward.

### 12.2. Explaining `tryTransfer.*`

Without a consumer, `tryTransfer("NO_CONSUMER")` returns false and the queue remains empty. Once a consumer is waiting in `take()`, immediate transfer returns true and the consumer receives `DIRECT`.

In a **controlled test**, the program waits on `hasWaitingConsumer` to establish a waiting-consumer setup. That is only for synchronizing a single-producer/single-consumer test—**production code is not recommended to rely on `hasWaitingConsumer` for correctness** because of races.

### 12.3. Explaining `transfer.*`

The producer begins `transfer("WORK")` before creating the consumer. `peek()` sees `WORK` buffered by the queue while the producer still blocks. When the consumer calls `take()`, the producer is released while the consumer **is held at the processing gate**. The program prints `transfer.returnedBeforeProcessing=true`: empirical evidence of the difference between *received* and *processed*. After opening the gate, the consumer finishes and the test prints `processingConfirmed=true`.

### 12.4. Explaining `timed.*`

With no receiver, timed transfer returns false after the deadline and `EXPIRE` is no longer in the queue. In the second attempt, the producer calls `tryTransfer("WITH_CONSUMER", 3, SECONDS)`; main receives the element before the deadline and the producer returns true.

### 12.5. Explaining `interrupt.*`

The producer calls `transfer("ABORT")` with no receiver, so it blocks. Main interrupts the producer; the code catches `InterruptedException` and preserves the thread's interrupt flag. Per contract, `ABORT` is not left in the queue on this path. The test confirms `interrupt.elementRetained=false`.

### 12.6. Why Does the Test Use `Thread.onSpinWait()`?

The `until(...)` helper repeatedly observes a condition with a **3-second deadline**, purely to orchestrate a controlled concurrency test. This is **not** a production producer/consumer design; production uses blocking queues, condition/event notifications, deadlines, and proper monitoring. Never copy spin loops to poll queues at high frequency.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Assuming `put` means consumer received | Prematurely reporting delivered | Distinguish enqueue from receive |
| Assuming `offer=true` means processing finished | Lost business state | Use separate processing ack |
| Assuming `transfer` waits for business processing | Reporting committed on mere `take` | Ack via future/result store/transaction |
| `tryTransfer=false` then waiting on `poll` for `e` | `e` was never enqueued | Explicit fallback if backlog needed |
| Assuming expired timed `tryTransfer` keeps `e` in queue | Wrong retry/delivery logic | API guarantees `e` is not left on false |
| Assuming `transfer` never puts `e` into queue | Confusion when `peek` sees element | `e` can be queued while producer waits |
| Using `peek` to confirm producer handoff | `peek` does not remove/receive | Rely on `transfer`/`take` outcomes |
| Checking `hasWaitingConsumer` then calling `transfer` | Check-then-act race | Use `tryTransfer` return value |
| Using `getWaitingConsumerCount` for synchronization | Approximate value | Use a proper handoff protocol |
| Using `size` as an exact gauge | O(n), inaccurate under concurrency | Approximate metrics; drive logic from API results |
| Assuming unbounded means infinite memory | `OutOfMemoryError` | Bounded backlog/backpressure |
| Calling `transfer` on UI/event-loop thread | Thread blocked long/forever | Timed transfer/async design |
| Producer and consumer on same thread | Deadlock if `transfer` precedes `take` | Separate consumer thread |
| Ignoring `InterruptedException` | Unclean shutdown | Restore flag and clean up |
| Blindly retrying after timed `false` | Business duplicates from multiple sources | Request ID/idempotent consumer |
| Using `null` as poison pill | `NullPointerException` | Non-null sentinel with clear policy |
| Sending one stop token to multiple consumers | One consumer stops, others wait | Shutdown protocol for all workers |
| Closing producer service with pending transfers | Errors, thread leaks | Proper owner-managed signal/cancel/await |
| Treating in-memory queue as durable | Tasks lost on JVM crash | Outbox/store/broker if needed |
| Catching `Throwable` and reporting success | Swallowing critical errors | Propagate errors per policy |

## 14. Which Structure to Choose in Practice?

| Structure | Characteristics | When to use |
| --- | --- | --- |
| `ConcurrentLinkedQueue` | Concurrent queue without blocking consumer `take` or `transfer` | Producers/consumers coordinate polling or use separate signals |
| `ArrayBlockingQueue` | Bounded FIFO queue; `put` may block on capacity | Need fixed backlog and capacity backpressure |
| `LinkedBlockingQueue(capacity)` | Bounded if capacity passed, `take/put` | Bounded queue with blocking retrieval |
| `SynchronousQueue` | Zero-capacity handoff via `put/take` | Do not want to retain backlog |
| `LinkedTransferQueue` | Unbounded; supports both enqueue and `transfer` handoff | Want both semantics in one queue, with app-level in-flight limits |

**Questions to guide selection:**
1. Should the queue hold elements when consumers are not yet ready?
2. Should the producer wait for **capacity**, **receiver**, or **processing**?
3. Are explicit memory/backpressure limits required?
4. What are the business requirements for durability/retry/exactly-once?
5. Are there multiple consumers needing special routing/fairness/ordering?

Never pick `LinkedTransferQueue` just because "Transfer" is in its name and assume it satisfies every reliability requirement.

## 15. Visibility, Ordering, and Correctness in Multithreaded Systems

### 15.1. Memory Consistency

Java SE 17 defines the *happens-before* effects of concurrent collections: actions in a producer thread **prior to placing an object into `LinkedTransferQueue`** happen-before actions in a consumer thread **subsequent to accessing or removing that object**.

This guarantees safe publication of contents constructed prior to enqueue/transfer. However:
- It does not make a mutable object concurrently mutated afterward thread-safe.
- It does not guarantee business processing succeeded.
- It does not replace locks/atomics when concurrent post-publication updates occur.

Prefer passing **immutable** message objects (such as Java `record`s with appropriate fields) to reduce races.

### 15.2. FIFO and Concurrency

`LinkedTransferQueue` provides queue ordering semantics for enqueued elements, but with multiple concurrent producers/consumers, **execution times of concurrent calls** interleave. Do not equate the order in which a producer logs "submitted" with the order in which all consumers complete business processing.

If ordering per aggregate/customer is mandatory, partition messages by key or dedicate one consumer/serializer per partition instead of using one queue with many concurrent workers.

### 15.3. Do Not Poll `size` to Wait for Empty

`queue.isEmpty() == true` does not prove consumers finished processing; an element may just have been taken and is still being processed. `size() == 0` also does not prove no producer is about to submit more items.

During graceful shutdown, you must:
- Stop accepting new submissions.
- Await or signal producers with pending `transfer` calls.
- Wait for consumer workers to actually stop or ack.
- Verify completed/failed tasks via business mechanisms.
- Shut down the service-owned executor.

## 16. Testing and QA for Each Guarantee Level

### 16.1. Unit/Concurrency Tests

| Scenario | Outcome to verify |
| --- | --- |
| `put` with no consumer | Returns; `e` remains waiting in queue |
| `offer` with no consumer | Returns true; `e` can be polled later |
| `tryTransfer` with no consumer | False and no enqueue |
| `tryTransfer` with consumer in `take` | True; consumer receives exact `e` |
| `transfer` before consumer appears | Producer waits for receipt |
| Consumer calls `peek` without `take` | Producer keeps waiting |
| Consumer removes `e` | `transfer` returns |
| Consumer takes `e` but has not processed yet | `transfer` can return before processing |
| Timed transfer with no consumer | False, `e` no longer enqueued |
| Timed transfer with consumer | True and exact `e` received |
| Interrupted `transfer` while waiting | `InterruptedException`, `e` not left in queue |
| Null element | `NullPointerException` |
| `remainingCapacity` on `LinkedTransferQueue` | `Integer.MAX_VALUE`, not a memory budget |
| Consumer fails after `take` | `transfer` does not report business processing error |
| Multiple producers/consumers | Zero lost elements per protocol, no assumed processing completion order |
| Shutdown while producer blocked | No orphaned pending threads/elements |

### 16.2. Do Not Use `Thread.sleep` to Confirm Handoff

Concurrency tests should use `CountDownLatch`, `Future.get(timeout)`, `Thread.join(timeout)`, and conditional state checks. `Thread.sleep(100)` does not prove a consumer entered `take` or a producer is still waiting. In demos, use `Thread.onSpinWait` with a deadline only where verifying a controlled state.

### 16.3. Load Testing

Beyond correctness, production must measure:
- Throughput of enqueue/transfer and `take`.
- Producer wait time on `transfer`.
- Blocked producer count and waiting consumer count (estimated).
- Queue lag, backlog memory, and timeout rates.
- Processing ack success/failure rates.
- Behavior when consumers die or the executor shuts down.
- Recovery capabilities across service restarts/crashes.

Never interpret a single-machine benchmark as a universal performance guarantee across all JDK versions or CPUs.

## 17. FAQ

**1. Does `put(e)` on `LinkedTransferQueue` wait for a receiver?**  
No. The queue is unbounded, so `put` inserts the element and returns; a consumer can take it later.

**2. What does `transfer(e)` wait for?**  
It waits for a consumer to receive that exact `e` via a retrieval operation. It does not wait for business logic processing.

**3. Why do I see `e` in the queue while `transfer` has not returned?**  
On `LinkedTransferQueue`, if no consumer is waiting, `e` may be enqueued while the producer waits.

**4. Does `tryTransfer(e)` returning false lose a job that was promised to be enqueued?**  
`tryTransfer` never promises to enqueue. False means no immediate handoff occurred; `e` was not added to the queue.

**5. If `tryTransfer(e, timeout, unit)` returns false, can `e` still be taken later?**  
Per contract, `e` **is no longer retained in the queue from that operation** upon timeout. If another source sends the same content, that is a separate operation.

**6. Does `transfer` guarantee processing succeeded?**  
No. The consumer can receive the element and then fail.

**7. How do I wait for successful processing?**  
Use an ack/result future or a durable store, combined with timeouts, idempotency, and failure handling.

**8. Does `hasWaitingConsumer` guarantee the next `transfer` call will not block?**  
No. It is a snapshot; use `tryTransfer` when a non-waiting attempt is required.

**9. Is `getWaitingConsumerCount` strictly exact?**  
No. It is an estimate in a concurrent system.

**10. Does `remainingCapacity() == Integer.MAX_VALUE` mean the JVM cannot run out of memory?**  
No. `LinkedTransferQueue` is logically unbounded and still requires backpressure.

**11. Why does `SynchronousQueue.put` differ from `LinkedTransferQueue.put`?**  
`SynchronousQueue` has zero capacity and requires a matching receiver; `LinkedTransferQueue` holds a backlog.

**12. Can consumers use `poll()` instead of `take()`?**  
Yes, but `poll()` does not block. If no consumer happens to be waiting at the moment of `tryTransfer`, immediate handoff can fail.

**13. Does `peek` unblock a producer in `transfer`?**  
No; `peek` does not remove or receive the element.

**14. Does an interrupted `transfer` leave `e` in the queue?**  
Per contract, if `InterruptedException` is thrown while waiting, the element is not left enqueued.

**15. Should you retry infinitely whenever `tryTransfer` returns false?**  
No. Use backpressure, deadlines, rejection, or explicit fallbacks; avoid endless busy-spins.

**16. Must `TransferQueue` always be unbounded?**  
No. The interface allows bounded implementations; `LinkedTransferQueue` specifically is unbounded.

**17. Does `transfer` provide durability across a JVM crash?**  
No. Data consists of in-memory objects.

**18. If a consumer called `take` but has not called `processed.complete`, can `transfer` have returned already?**  
Yes. Receipt and processed-ack are two independent states.

## 18. Code Review Checklist

- [ ] Clearly identify whether the application needs **enqueue**, **receipt**, or **processing ack**.
- [ ] Do not use `put/offer` as proof that a consumer received the item.
- [ ] Do not use `transfer` as proof that business processing succeeded.
- [ ] Handle `tryTransfer=false` without assuming `e` was enqueued.
- [ ] Ensure timed transfer returning false or being interrupted does not leave `e` in the queue.
- [ ] Do not use `hasWaitingConsumer` in check-then-act logic to guarantee handoff.
- [ ] Do not use `getWaitingConsumerCount` as a lock or barrier.
- [ ] Do not use `size`/`isEmpty` as proof all jobs are finished.
- [ ] Do not call `transfer` on threads that must not block.
- [ ] For unbounded queues, design memory quotas/backpressure.
- [ ] Consumers use `take`/timed `poll` according to policy.
- [ ] Never pass `null`.
- [ ] Give each request an ID if retries/duplicates are possible.
- [ ] When ack is needed, have the consumer complete the future only after actual processing.
- [ ] Handle interrupts/timeouts/exceptions on both producer and consumer sides.
- [ ] Do not release shared resources just because the queue is empty.
- [ ] Shutdown accounts for pending producer transfers and consumer workers.
- [ ] Tests distinguish received from processed.
- [ ] Use immutable messages whenever possible.
- [ ] For durability/exactly-once, consider persistent storage solutions.
- [ ] README and examples use APIs still valid in Java 17+.

## 19. Conclusion and Official Documentation

**Enqueuing** and **transferring to a receiver** are two distinct progress milestones in a producer–consumer system:

1. `put(e)`, `offer(e)` on `LinkedTransferQueue`: **the queue accepted `e`**; the producer does not wait for a consumer.
2. `transfer(e)`: **producer waits for a consumer to receive `e`**; still does not guarantee the consumer finished processing.
3. `tryTransfer(e)`: **transfers immediately if a consumer is waiting**, otherwise returns false without enqueuing.
4. `tryTransfer(e, timeout, unit)`: **waits for receipt with a deadline**; timeout false/interrupt does not leave `e` in the queue.
5. `take()` / `poll()`: receiver retrieves data; confirming business processing requires a **separate ack**.
6. Unbounded `LinkedTransferQueue`: build **backpressure and lifecycle management** rather than relying solely on queue capacity.

Understanding the three stages **ENQUEUED → RECEIVED → PROCESSED** prevents premature success reporting, prevents producers from blocking indefinitely, and guides proper retries when consumers are not ready. These APIs date back to Java 7 and remain valid in Java 17+.

### Official Java SE 17 Documentation

- [Oracle `TransferQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TransferQueue.html): `transfer`, two `tryTransfer` overloads, waiting consumer hints, and producer handoff contract.
- [Oracle `LinkedTransferQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): enqueue/transfer semantics, interruption, timeout, unbounded capacity, memory consistency.
- [Oracle `BlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `put`, `take`, `offer`, `poll`, and capacity differences.
- [Oracle `SynchronousQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): zero-capacity handoff.
- [Oracle `ArrayBlockingQueue<E>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded queue and capacity-based backpressure.
- [Oracle `CompletableFuture<T>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): designing processing acknowledgments within the same JVM.
- [Oracle `CountDownLatch`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating concurrency tests.