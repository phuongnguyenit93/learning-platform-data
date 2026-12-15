# Java 7 — Concurrent Queues: Handing Off Data Between Producers and Consumers

## 1. Goal: Safe Work Handoff Between Threads

In the *producer–consumer* model, the **producer** creates data/work and the **consumer** receives it for processing. The two sides do not necessarily run at the same speed, at the same time, or on the same thread. Exchanging elements through an ordinary `ArrayList`/`LinkedList` without synchronization can cause data races, lost elements, memory state corruption, or prevent the consumer from seeing newly created data.

Java provides **concurrent queues** in `java.util.concurrent`. For producer–consumer workflows that need to wait when no element is available, the key API is `BlockingQueue<E>`:

- Producer sends: `put(e)`, `offer(e)`, or `offer(e, timeout, unit)`.
- Consumer receives: `take()`, `poll()`, or `poll(timeout, unit)`.
- The queue synchronizes insertion/removal operations internally. Producers and consumers **do not have to write `synchronized` themselves** to protect individual `put/take` calls.
- An element removed by a consumer is no longer in that queue; multiple consumers compete to take different work items.
- Bounded queues provide **backpressure**: when full, the producer must wait, reject, or apply a loss policy chosen by the application.
- A queue **does not close automatically when the producer finishes**; a shutdown protocol is needed, such as poison pills, an external signal, timeouts/cancellation, and worker lifecycle management.

This lesson focuses on **handing off data between producers and consumers**, rather than turning into a general guide for every collection. The core APIs (`BlockingQueue`, `ArrayBlockingQueue`, `SynchronousQueue`, `LinkedTransferQueue`) all **still apply to Java SE 17+**. The examples are designed for deterministic results and have been verified on a modern JDK.

### 1.1. Model

```text
Producer thread(s)                      Consumer thread(s)
  ┌─────────────────┐                    ┌──────────────────┐
  │ create Work(...)│                    │ receive each Work│
  └────────┬────────┘                    └────────▲─────────┘
           │                                      │
           │ put / offer                          │ take / poll
           ▼                                      │
  ┌─────────────────────────────────────────────────────────┐
  │               BlockingQueue<Work>                       │
  │        [work-101] [work-102] [work-103]                  │
  │          finite capacity (if bounded)                    │
  └─────────────────────────────────────────────────────────┘
           │                                      │
       queue full                           queue empty
           │                                      │
     put may wait                           take may wait

Direct handoff: SynchronousQueue stores no elements;
producer and consumer must meet at the same handoff.
```

**Do not confuse:** a *successful enqueue* only means the queue accepted the element according to its contract; it does **not** confirm that the consumer has finished business processing, committed to a database, or persisted the data durably.

## 2. Core Terminology and Invariants

| Term | Meaning |
| --- | --- |
| Producer | Thread/task that creates a message/job and places it into the queue |
| Consumer | Thread/task that takes a message/job from the queue and processes it |
| Enqueue | Inserting an element into the queue |
| Dequeue | Taking and removing an element from the queue |
| Bounded capacity | Maximum limit of elements buffered simultaneously |
| Backpressure | Throttling/blocking the producer when the consumer cannot keep up |
| Handoff | Passing an element from producer to consumer, either through a queue or directly |
| Sentinel/poison pill | Special message signaling that no more work remains and telling the consumer to stop |
| Shutdown protocol | Rules for stopping new work admission, draining, signaling, and terminating workers |
| Happens-before | Memory visibility relationship between operations across threads |
| At-least-once/exactly-once | Business delivery semantics, **not** automatically provided by an in-memory queue alone |

**A thread-safe concurrent queue does not automatically make every object placed inside it immutable or thread-safe.** Placing an element into the queue establishes publication of prior writes; however, if the producer continues mutating the same object while the consumer reads it, a race can still occur.

### 2.1. A Queue Can Have Multiple Producers and Consumers

`BlockingQueue` supports multiple concurrent producers and consumers. The queue manages add/remove operations safely at the thread-safety level. With standard FIFO queues, elements are dequeued in queue order, but there is **no guarantee** that two concurrently running producers have a total order matching some application-imagined "job creation start time."

If you need routing to a specific consumer, global ordering by sequence number, or exactly-once business processing, additional design is required. The queue is only an in-process handoff mechanism.

## 3. BlockingQueue API: Four Modes When Immediate Add/Take Is Unavailable

Key methods of `BlockingQueue<E>`:

| Action | Throws exception when not immediately possible | Returns special value | Waits indefinitely (unless interrupted) | Timed wait |
| --- | --- | --- | --- | --- |
| Insert | `add(e)` | `offer(e)` → `false` | `put(e)` | `offer(e, timeout, unit)` |
| Remove | `remove()` | `poll()` → `null` | `take()` | `poll(timeout, unit)` → `null` |
| Examine head element | `element()` | `peek()` → `null` | Not available | Not available |

This is the **method contract** table; the "full" behavior is meaningful when the queue has a bounded capacity. With an inherently unbounded queue, `put` can keep inserting even when consumers are slow, causing **memory growth**.

### 3.1. `put(e)`: Producer Waits Until Space Is Available

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);
queue.put("job-A");
queue.put("job-B");
// queue.put("job-C") will wait if no consumer has taken an element yet.
```

This is an **in-method** snippet requiring concurrent imports and `InterruptedException` handling. It illustrates a queue with capacity 2. Do not run an additional `put("job-C")` in a single-threaded program with no consumer, as it will **wait indefinitely**.

**Do not use unconditional `put` on HTTP/UI request-handling threads** if you require deadlines. The producer will block when the queue is full, which can slow down the entire request chain or lead to thread starvation.

### 3.2. `offer(e)`: Non-Waiting

```java
boolean accepted = queue.offer("job-C");
if (!accepted) {
    // Queue is full or cannot accept immediately;
    // the application decides whether to retry, drop, or reject.
}
```

This is an in-method snippet with an already-initialized queue. `offer` returns `false` if it cannot insert immediately, which **does not mean the message has been saved for automatic retry**. If the app ignores `false`, it is actively dropping the message.

### 3.3. `offer(e, timeout, unit)`: Wait Up to a Deadline

```java
boolean accepted = queue.offer(
        "job-D", 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Still could not insert before timeout; handle overload.
}
```

This is an in-method snippet; the call can throw `InterruptedException`. A bounded wait helps the producer avoid hanging forever, but choose a timeout aligned with your SLA and consider cancellation.

### 3.4. `take()`: Consumer Waits for an Element

```java
String job = queue.take();
process(job);
```

This is an illustrative snippet: `process` is a business method, and checked `InterruptedException` must be handled. If the queue is empty, `take` waits until an element arrives or the thread is interrupted. It does **not** return `null` to indicate "the producer has finished."

### 3.5. `poll(timeout)`: Consumer Waits With a Chance to Check Stop State

```java
String job = queue.poll(500, TimeUnit.MILLISECONDS);
if (job == null) {
    // No element before deadline; check shutdown/cancellation.
} else {
    process(job);
}
```

This is an in-method snippet. `null` only indicates **no element was available before the timeout**, not that the queue is closed or that no future work will arrive.

### 3.6. `null` Is Not a Poison Pill

By contract, `BlockingQueue` **does not accept `null` elements**: `put(null)` or `offer(null)` throws `NullPointerException`. An important reason is that `poll()` uses `null` to signal an empty queue. If you want an end-of-stream marker, create a **non-null sentinel message** or use an external shutdown state.

## 4. Four Common Handoff Choices

| Structure | Buffered? | Can wait on enqueue? | Use when |
| --- | --- | --- | --- |
| `ArrayBlockingQueue<E>` | **Fixed bound**, FIFO | `put` waits when full | Need explicit backpressure and known capacity |
| `LinkedBlockingQueue<E>` | Optional capacity; no-arg constructor has a very large capacity | `put` waits if bound is reached | Want FIFO and configurable capacity; avoid forgetting the bound |
| `SynchronousQueue<E>` | **Zero capacity**, not even one element | `put` waits for consumer to receive | Direct handoff, rendezvous |
| `LinkedTransferQueue<E>` | Inherently unbounded, FIFO per producer | `transfer` waits for consumer receipt, while `put` does not wait for fullness | Need both normal enqueue and handoff waiting for *receipt* confirmation |
| `ConcurrentLinkedQueue<E>` | Inherently unbounded, nonblocking API | No `take/put` | Properly coordinated polling/event loops where consumers must not block on `take` |

This is a comparison of types **still usable on Java 17+**. Do not equate "lock-free" with "always faster"; actual performance depends on workload, contention, wakeup behavior, and memory.

### 4.1. Bounded or Unbounded?

A **bounded queue** limits the number of *message objects* waiting in the queue. When the producer outpaces the consumer over an extended period, a bounded queue forces a policy: block, timed wait, reject, shed load, or scale. It does not automatically bound total memory across all stages: payloads inside messages can be large, and there may also be messages actively processed by consumers outside the queue.

An **unbounded queue** can offer good throughput during short bursts, but if the producer rate continuously exceeds the consumer rate, backlog and memory will still grow. An API-reported capacity of `Integer.MAX_VALUE` is **not** a guarantee that the JVM has enough RAM for every element.

## 5. Complete Java 17+ Program: Bounded Producer–Consumer

The example has:

- An `ArrayBlockingQueue<Integer>` with **capacity 2**.
- A producer sending numbers 1 through 5 in order, followed by **sentinel -1**.
- A consumer repeatedly calling `take()` until it sees the sentinel; results are stored **on the consumer thread**.
- A 2-thread `ExecutorService` so the producer can proceed as the consumer removes elements, avoiding a producer waiting on a full queue with no consumer running.
- The main thread waits on both `Future` instances with a deadline and then prints the results, so stdout order is **deterministic** and independent of the scheduler.

**File: `BoundedHandoffDemo.java`**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BoundedHandoffDemo {
    private static final int END = -1;

    public static void main(String[] args) throws Exception {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Future<Integer> producer = executor.submit(() -> {
            for (int i = 1; i <= 5; i++) queue.put(i);
            queue.put(END);
            return 5;
        });

        Future<List<Integer>> consumer = executor.submit(() -> {
            List<Integer> received = new ArrayList<>();
            while (true) {
                int item = queue.take();
                if (item == END) return received;
                received.add(item);
            }
        });

        try {
            int produced = producer.get(5, TimeUnit.SECONDS);
            List<Integer> received = consumer.get(5, TimeUnit.SECONDS);
            int sum = received.stream().mapToInt(Integer::intValue).sum();
            System.out.println("produced = " + produced);
            System.out.println("received = " + received);
            System.out.println("sum = " + sum);
            System.out.println("queue empty = " + queue.isEmpty());
            System.out.println("capacity = 2");
        } finally {
            producer.cancel(true);
            consumer.cancel(true);
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 BoundedHandoffDemo.java
java BoundedHandoffDemo
```

**Stdout verified on Windows/JDK 24, Java 17+ compatible:**

```text
produced = 5
received = [1, 2, 3, 4, 5]
sum = 15
queue empty = true
capacity = 2
```

### 5.1. What Actually Happens at the Queue?

- Capacity=2 means the queue **never buffers more than 2 elements** at a time.
- The producer may call `put(3)` while the queue is full and must wait for the consumer to take an element.
- The consumer calls `take()` to retrieve data in the FIFO order of `ArrayBlockingQueue`.
- The sentinel is **one final element** placed by the producer, so the consumer sees it after the preceding numbers in the same queue.
- The consumer stops at the sentinel and returns `List<Integer>`, while the producer returns the produced count.
- Main prints only after `Future.get(timeout)` on both tasks, without relying on `Thread.sleep()` or log line ordering from two threads.

### 5.2. Why Is Sentinel `-1` Suitable Only for Demos?

`-1` is a **reserved value** that cannot collide with valid data 1–5. If an application processes normal negative numbers, `-1` could be real data and cause the consumer to stop prematurely. Production code should use a **message envelope** distinguishing `DATA`, `END`, `ERROR`, or a type-safe sealed hierarchy/record; do not rely on a "rare value."

### 5.3. What Is Guaranteed and What Is Not?

Guaranteed by the API: thread-safe queue operations, FIFO ordering of a single `ArrayBlockingQueue`, `Future.get` receiving the completed result, and memory consistency. Not guaranteed: that producer and consumer run on two threads **simultaneously at every instant**, specific wait durations, or that the message was successfully processed in a DB.

### 5.4. Why Not Call `get()` in a Single-Worker Pool?

If you use a single-threaded executor, the producer can block once the queue holds 2 elements; the consumer sits in the executor's task queue with no thread to run on, causing **thread starvation/deadlock**. The demo uses 2 workers. With N consumers waiting on a queue, you must evaluate thread capacity and dependencies rather than just counting producer threads.

## 6. Backpressure: When the Producer Is Faster Than the Consumer

Suppose:

```text
Producer: 1000 jobs/second
Consumer: 300 jobs/second

Backlog growth rate ≈ 700 jobs/second without a limiting policy.
After 60 seconds ≈ 42,000 unprocessed jobs (assuming steady rates).
```

This is a **hypothetical calculation example**, not a Java benchmark. An unbounded queue keeps accumulating backlog until load changes or memory runs out. A bounded queue hits capacity and forces the producer to confront overload.

### 6.1. Policy Options When the Queue Is Full

1. **Wait for space** with `put(e)` — suitable for batch workers when blocking the producer is acceptable; requires an interrupt/shutdown policy.
2. **Timed wait** with `offer(e, t, unit)` — balances latency and the chance of accepting the job.
3. **Reject immediately** when `offer(e)` returns false — return HTTP 429/503 or a business error depending on the API; never silently discard data.
4. **Drop/shed load** when data loss is acceptable, such as telemetry sampling — must have an observable policy, never applied to financial transactions that cannot be lost.
5. **Controlled retry** with a deadline and jitter/backoff — avoid tight retry loops that worsen overload.
6. **Scale consumers or throttle upstream rate** — effective only if the downstream bottleneck can actually scale.

No single queue provides all of these strategies automatically. **The queue is a primitive**; the policy is an application choice.

### 6.2. Do Not Treat `isFull` Followed by `put` as a Transaction

```java
if (queue.remainingCapacity() > 0) {
    queue.put(item);
}
```

This is an **anti-pattern if code must guarantee non-blocking behavior**. Between the check and `put`, another thread can fill the slot, causing `put` to block anyway. To try inserting immediately, call `offer(item)` directly; for a timed wait, use `offer(item, timeout, unit)`.

### 6.3. Queue Capacity Differs From Total Memory

A queue holding 100 messages can still consume huge memory if each message retains large arrays or references to huge object graphs. **Element count** capacity is not a byte-level memory budget. With variable large payloads, manage byte size or add leases/quotas.

## 7. Happens-Before: Why Does the Consumer See Producer-Prepared Data?

The Java SE 17 `BlockingQueue` Javadoc describes **memory consistency effects**:

> Actions in a thread prior to placing an object into a queue *happen-before* actions subsequent to the access or removal of that element from the queue in another thread.

Meaning:

1. The producer creates the message.
2. The producer populates its contents before a successful `put/offer`.
3. The consumer calls `take/poll` to obtain the message.
4. Producer writes **before publication** are visible in the consumer via the happens-before relationship.

```text
Producer thread                         Consumer thread
  Message m = new Message();
  m.payload = "ready";
  queue.put(m); ------------happens-before------> Message x = queue.take();
                                                 read x.payload -> "ready"
```

This is a conceptual diagram, not a standalone Java class.

### 7.1. A Concurrent Queue Does Not Freeze Objects

Wrong:

```java
Message m = new Message();
m.payload = "ready";
queue.put(m);
m.payload = "changed"; // Consumer might already be reading the same object!
```

If the producer mutates `m` **after enqueuing** while the consumer reads it, there is a data race without additional synchronization. Happens-before for writes **prior to insertion** does not legitimize arbitrary subsequent writes.

### 7.2. Transfer Ownership or Use Immutable Messages

Using a Java 17+ record:

```java
record Work(int id, String payload) {}
Work work = new Work(7, "ready");
queue.put(work);
```

This is an in-method snippet assuming a valid `BlockingQueue<Work> queue`. A record provides final fields for its components, making it suitable for small immutable messages; if the record holds a mutable `byte[]`, the array itself can still be modified — use defensive copying or ownership transfer.

**Ownership principle:** The producer finishes building the message and does not mutate it after enqueuing; the consumer owns processing and is responsible for publishing results downstream. If both sides share a mutable buffer, there must be an explicit ownership-transfer or synchronization protocol.

### 7.3. The Queue Guarantees Visibility, Not Processing Success

If a consumer takes a message and then throws an exception before committing to a DB, the queue **does not automatically re-enqueue the message**. In-memory handoff typically uses *dequeue-on-receive* semantics with no built-in ACK/retry/durable delivery. If the system needs crash recovery, use a durable message broker/queue or a write-ahead log/transactional outbox at the appropriate architectural layer.

## 8. `ArrayBlockingQueue` and `LinkedBlockingQueue`: Two Common FIFO Choices

### 8.1. `ArrayBlockingQueue`

```java
BlockingQueue<Work> queue = new ArrayBlockingQueue<>(256);
```

This is an in-method snippet with an application `Work` record/class. This queue has a **fixed capacity**, typically backed by an array and FIFO-ordered. When full, `put` blocks, `offer` returns false, or timed offer can time out. The constructor `new ArrayBlockingQueue<>(capacity, true)` configures **fairness** for waiting threads.

`fairness=true` can reduce starvation among waiting producers/consumers but usually carries a throughput cost; it does **not** guarantee business job processing order or completion order.

### 8.2. `LinkedBlockingQueue`

```java
BlockingQueue<Work> queue = new LinkedBlockingQueue<>(256);
```

This is an in-method snippet with `Work` declared. It is also FIFO and **bounded to 256** as configured, but backed by linked nodes, so its memory/throughput tradeoffs differ from `ArrayBlockingQueue`.

**Warning:** `new LinkedBlockingQueue<>()` without a capacity argument defaults to a very large bound (`Integer.MAX_VALUE`). It is not practically bounded for RAM protection. Specify an explicit capacity when backpressure is needed.

### 8.3. How to Choose

Use `ArrayBlockingQueue` when you want a fixed bound and simple structure. Use capacity-bounded `LinkedBlockingQueue` when node allocation and throughput characteristics suit your workload. Never assume one is always faster. Benchmark with realistic payload sizes, producer/consumer counts, contention, CPU/cache, processing times, and GC behavior.

## 9. `SynchronousQueue`: Direct Handoff Without Buffering

`SynchronousQueue<E>` has **no internal capacity**—it cannot hold even a single waiting element. It is a **rendezvous/handoff point**: every insertion must **meet** a removal by another thread.

- `put(e)` waits until a consumer actually receives the element.
- `take()` waits until a producer supplies an element.
- `offer(e)` returns false if no consumer is waiting at that moment.
- `offer(e, t, unit)` can wait up to the deadline for a consumer.
- `size() == 0`, `remainingCapacity() == 0`, and `isEmpty() == true` per the API; there is no queue backlog to traverse.
- The constructor `new SynchronousQueue<>(true)` applies a FIFO fairness policy to waiting producers/consumers; it does not guarantee business processing order.

### 9.1. When Is It Appropriate?

When you do not want intermediate buffering and the producer **should proceed only after handing the element to a consumer**, such as dispatching requests to an available worker. This provides **direct backpressure**: without a receiver, there is nowhere to place the message.

Do not confuse it with a queue of capacity=1. An `ArrayBlockingQueue<>(1)` can hold one element even without a consumer; `SynchronousQueue` cannot.

### 9.2. Complete Java 17+ Program: Direct Handoff

**File: `SynchronousHandoffDemo.java`**

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.TimeUnit;

public class SynchronousHandoffDemo {
    public static void main(String[] args) throws Exception {
        SynchronousQueue<String> queue = new SynchronousQueue<>();
        boolean beforeConsumer = queue.offer("before");

        ExecutorService executor = Executors.newSingleThreadExecutor();
        Future<String> consumer = executor.submit(() -> queue.take());
        try {
            boolean sent = queue.offer("ping", 5, TimeUnit.SECONDS);
            if (!sent) throw new IllegalStateException("No consumer");
            String received = consumer.get(5, TimeUnit.SECONDS);
            System.out.println("offer without consumer = " + beforeConsumer);
            System.out.println("handoff sent = " + sent);
            System.out.println("consumer received = " + received);
            System.out.println("queue size = " + queue.size());
            System.out.println("remaining capacity = " + queue.remainingCapacity());
        } finally {
            consumer.cancel(true);
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run:

```bash
javac --release 17 SynchronousHandoffDemo.java
java SynchronousHandoffDemo
```

**Stdout verified on Windows/JDK 24:**

```text
offer without consumer = false
handoff sent = true
consumer received = ping
queue size = 0
remaining capacity = 0
```

**Explanation:**

1. When `offer("before")` is called, no consumer is waiting, so it returns **false** and stores nothing.
2. The consumer is submitted to the executor; `take()` can wait for the producer.
3. `offer("ping", 5, SECONDS)` waits up to 5 seconds to hand off the message; once a consumer takes it, it returns true.
4. After the handoff, the consumer receives `ping`; `Future.get` returns the result to main.
5. `size()` and `remainingCapacity()` are both 0 by definition of `SynchronousQueue` — **no** buffer exists.

If the environment is overloaded and the consumer does not run before the deadline, the timed offer can return false and the demo throws an error; this is an intentional timeout, not a promise that every machine always completes the handoff within 5 seconds.

### 9.3. Handoff Is Not a Business Acknowledgment

`offer(...) == true` on `SynchronousQueue` confirms the message was **handed off to a consumer**, not that the consumer finished its logic or committed data. If you need to wait for successful processing, add a `Future`/`CompletionStage`/ACK with explicit semantics.

## 10. `TransferQueue` and `LinkedTransferQueue`: Waiting for Consumer Receipt While Allowing Buffering

`TransferQueue<E>` extends `BlockingQueue<E>` with the ability to **wait until a consumer actually receives the element**. Java 17 includes `LinkedTransferQueue<E>`, a linked queue with **no intrinsic capacity limit**.

Distinguishing the calls:

| Method | Meaning |
| --- | --- |
| `put(e)` on `LinkedTransferQueue` | Inserts into queue; **does not block for fullness** because the queue is unbounded |
| `offer(e)` | Inserts immediately, typically returning true on `LinkedTransferQueue` |
| `transfer(e)` | Delivers to a consumer, **waiting** if no consumer has received it yet |
| `tryTransfer(e)` | Delivers only if a consumer is **waiting right then**; otherwise returns false **and does not enqueue** |
| `tryTransfer(e, t, unit)` | Waits up to deadline for consumer receipt; timeout returns false and the element does not remain in the queue |
| `take()` | Consumer waits to receive an element |
| `hasWaitingConsumer()` | Hint whether a consumer is waiting; **not an atomic reservation** |

### 10.1. `transfer` Differs From `put`

`queue.put(job)` means the job has been **enqueued**, not that a consumer has taken it.

`queue.transfer(job)` waits until the job is **received by a consumer**, not until the consumer finishes processing it. If no consumer is waiting, the operation may enqueue the element and wait until it is taken.

### 10.2. `tryTransfer` Does Not Buffer Without a Receiver

`queue.tryTransfer(job)` returns false if there is no waiting consumer and **does not leave the job in the queue**. This differs from `offer(job)` on `LinkedTransferQueue`, which enqueues.

### 10.3. Complete Java 17+ Program: Three Delivery Modes

**File: `TransferQueueDemo.java`**

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedTransferQueue;
import java.util.concurrent.TimeUnit;

public class TransferQueueDemo {
    public static void main(String[] args) throws Exception {
        LinkedTransferQueue<String> queue = new LinkedTransferQueue<>();

        boolean immediate = queue.tryTransfer("orphan");
        boolean emptyAfterFailed = queue.isEmpty();

        queue.put("buffered");
        String buffered = queue.take();

        ExecutorService executor = Executors.newSingleThreadExecutor();
        Future<String> consumer = executor.submit(() -> queue.take());
        try {
            boolean transferred =
                    queue.tryTransfer("direct", 5, TimeUnit.SECONDS);
            String received = consumer.get(5, TimeUnit.SECONDS);
            System.out.println("tryTransfer without taker = " + immediate);
            System.out.println("empty after failed transfer = " + emptyAfterFailed);
            System.out.println("buffered item = " + buffered);
            System.out.println("timed transfer succeeded = " + transferred);
            System.out.println("directly received = " + received);
            System.out.println("queue empty = " + queue.isEmpty());
        } finally {
            consumer.cancel(true);
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 TransferQueueDemo.java
java TransferQueueDemo
```

**Stdout verified on Windows/JDK 24:**

```text
tryTransfer without taker = false
empty after failed transfer = true
buffered item = buffered
timed transfer succeeded = true
directly received = direct
queue empty = true
```

**Key takeaway:** `tryTransfer("orphan")` fails when no consumer is waiting, and the queue **remains empty**. `put("buffered")` inserts into the queue without waiting for a consumer. Timed `tryTransfer("direct", ...)` succeeds when another thread receives it via `take()`.

### 10.4. A Transfer Timeout Does Not Roll Back Business Work

Timed `tryTransfer` returns false when handoff does not occur before the deadline; per the API, the element **is no longer enqueued** upon timeout. Still, producers/consumers at the application layer must handle races, logging, and ID-based retry policies, because even a successful transfer does not mean the consumer finished its business work.

### 10.5. Do Not Treat `LinkedTransferQueue` as Bounded Backpressure Just Because It Has `transfer()`

`LinkedTransferQueue.put(e)` never blocks for capacity (the queue is unbounded). If code frequently uses `put/offer` instead of `transfer`, backlog can still grow very large. To protect memory, choose a bounded queue or a separate quota/semaphore; `transfer()` only constrains individual operations until **receipt**.

## 11. `ConcurrentLinkedQueue`: No `take()` to Wait

`ConcurrentLinkedQueue<E>` is a concurrent queue that does not block on standard enqueue/dequeue APIs. It provides:

- `offer(e)`: inserts an element.
- `poll()`: removes and returns an element, or returns null if empty.
- `peek()`: inspects the head element, or returns null if empty.

It **does not implement `BlockingQueue`**, so it **has no `take()`, `put()`, or `poll(timeout, unit)`**. If a consumer must wait without burning CPU, use a `BlockingQueue` or an appropriate signaling/wakeup mechanism; never busy-loop `while(queue.poll()==null){}`.

### 11.1. When `ConcurrentLinkedQueue` Is Appropriate

Use it when the application has its own event loop/notification mechanism or needs nonblocking handoff inside a well-coordinated architecture. However, it **does not provide backpressure by itself** and can grow memory if producers outpace consumers over time.

### 11.2. Do Not Use `size()` as a Synchronization Mechanism

On linked concurrent queues, `size()` may traverse many nodes, be slow, or fail to reflect an atomic snapshot during concurrent enqueues/dequeues. Do not use `size()` to determine exact "in-flight jobs" or as a race-free admission check. Track backlog using dedicated metrics, capacity/permits, and futures as needed.

## 12. Multiple Consumers: Stopping One by One With Poison Pills

With **one consumer**, a single sentinel at the end of the stream suffices for the consumer to receive the stop signal in our example. But if **three consumer threads are calling `take()`**, one sentinel normally wakes only **one** consumer; the other two can wait forever.

If there are C consumers and you want each worker to exit via the queue, a common pattern is placing **C poison-pill messages** after all producers have finished enqueuing data. Each consumer takes one pill and exits.

### 12.1. Correct Protocol for One Producer, Multiple Consumers

```text
Producer: DATA1 DATA2 ... DATA9 END END END
          |      |              |   |   |
          v      v              v   v   v
      ArrayBlockingQueue capacity=4
             |
        3 consumers
             |
        each consumer calls take() until END
             |
     collect Future results from all 3
```

Pills **are enqueued after all data**, so in a FIFO queue, no consumer can receive a pill before all preceding messages **have been dequeued**. However, when a pill is taken, another consumer may still be **processing** previously taken data: you must wait for **all consumer Futures** to finish to be sure all processing has completed.

### 12.2. Complete Java 17+ Program: Three Consumers and Three Poison Pills

The program uses `record Work(int id, boolean stop)` (standard Java 17) to avoid confusing valid business values with the sentinel. There are three consumer threads and one producer, with queue capacity 4. Each consumer may receive a different share of jobs depending on scheduling, but the total count and sum of IDs are deterministic.

**File: `MultiConsumerStopDemo.java`**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class MultiConsumerStopDemo {
    private record Work(int id, boolean stop) {}
    private static final Work END = new Work(0, true);
    private static final int CONSUMERS = 3;

    public static void main(String[] args) throws Exception {
        BlockingQueue<Work> queue = new ArrayBlockingQueue<>(4);
        ExecutorService executor = Executors.newFixedThreadPool(CONSUMERS + 1);
        List<Future<int[]>> consumerFutures = new ArrayList<>();

        for (int i = 0; i < CONSUMERS; i++) {
            consumerFutures.add(executor.submit(() -> {
                int count = 0, sum = 0;
                while (true) {
                    Work work = queue.take();
                    if (work.stop()) return new int[] { count, sum };
                    count++;
                    sum += work.id();
                }
            }));
        }

        Future<?> producer = executor.submit(() -> {
            for (int id = 1; id <= 9; id++)
                queue.put(new Work(id, false));
            for (int i = 0; i < CONSUMERS; i++) queue.put(END);
            return null;
        });

        try {
            producer.get(5, TimeUnit.SECONDS);
            int count = 0, sum = 0;
            for (Future<int[]> f : consumerFutures) {
                int[] value = f.get(5, TimeUnit.SECONDS);
                count += value[0];
                sum += value[1];
            }
            System.out.println("total handled = " + count);
            System.out.println("sum of ids = " + sum);
            System.out.println("consumers exited = " + consumerFutures.size());
            System.out.println("queue empty = " + queue.isEmpty());
        } finally {
            producer.cancel(true);
            for (Future<int[]> f : consumerFutures) f.cancel(true);
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 MultiConsumerStopDemo.java
java MultiConsumerStopDemo
```

**Stdout verified on Windows/JDK 24:**

```text
total handled = 9
sum of ids = 45
consumers exited = 3
queue empty = true
```

### 12.3. Why Not Print Job IDs in Order From Consumers?

The three consumers run in parallel, so **processing completion order** need not match the dequeue order. They might split the 9 jobs 4–3–2, 5–2–2, or another schedule. However, when no errors occur and all futures are awaited, the total count **9** and ID sum **45** are preserved.

### 12.4. Why `producer + consumers = 4 threads`?

If the executor has only one worker and the producer blocks because the queue is full, consumers queued in the executor never get to run → deadlock/starvation. The example allocates enough threads for 1 producer + 3 consumers. This configuration serves the demo; production may use separate executors and custom designs, but you must analyze **blocking** scenarios.

### 12.5. Poison Pill Weaknesses to Remember

- Queues do not provide `close()`/`shutdown()`; pills are an **application protocol**, not a built-in feature.
- If the producer throws an exception **before sending enough pills**, consumers can hang in `take()`.
- If a producer/consumer is canceled/interrupted while enqueuing pills into a full bounded queue, the stop protocol needs a fallback plan.
- With **multiple producers**, a **coordinator** must confirm all producers have finished enqueuing data before inserting pills. If one producer sends `END` while another is still submitting jobs, consumers can stop too early.
- The number of pills must match the consumers expected to exit via this mechanism; one pill does not broadcast automatically.
- In **zero-loss** systems, verify workers finished via Futures/ACKs rather than just checking for an empty queue.
- Never let `END` collide with valid business messages; use a distinct type/envelope.

The example yields deterministic output in normal execution; in production, design explicit shutdown state, error propagation, and appropriate rollback/retry instead of relying solely on a `finally` block putting pills.

## 13. Multiple Producers: When Is It Safe to Signal Completion?

Suppose P producers enqueue into a shared FIFO queue and C consumers process jobs. A correct pattern:

1. The coordinator decides to **stop accepting new producers**.
2. Wait for **all P producers** to complete or apply a clear failure policy.
3. If successful and draining is desired, the coordinator enqueues **C END messages**.
4. Wait for all C consumers to finish processing and receive END.
5. Reconcile job counts/ACKs and handle job failures.
6. Shut down executors per policy, record metrics, and report status.

Do **not** let each producer independently send `END` in a `finally` block; that can produce too many or too few pills and stop some consumers **before other producers finish sending**.

### 13.1. Separating Data and Control Messages

A message envelope model:

```java
sealed interface Message permits Data, End {}
record Data(long id, String payload) implements Message {}
record End() implements Message {}
```

These are valid **Java 17 type declarations**, which must be placed at top level or an appropriate scope. With `BlockingQueue<Message>`, the consumer distinguishes `Data` from `End` via `instanceof`. There is no need to rely on `null` or magic integer values.

If a message carries error/cancel/status semantics, the sealed hierarchy can be extended; avoid stuffing all business logic into the queue layer.

### 13.2. A Queue Is Not a Durable Message Broker

If a producer places data into process memory and the JVM crashes before a consumer processes it → the queue is lost. If you need replay, exactly-once business effects, or cross-service coordination, use durable messaging/transactional outbox, ID-based retries, and idempotent consumers. `BlockingQueue` provides neither durable storage nor distributed consensus.

## 14. Shutdown and Cancellation: Avoiding Consumers Waiting Forever

Because `BlockingQueue` has no `close()`, shutdown typically relies on one of these strategies:

- **Drain + END:** wait for producers to finish, send the exact number of END tokens, then wait for consumers.
- **External running flag + timed poll:** consumers periodically time out to check both the flag **and** remaining items; requires proper visibility like `volatile`/atomics and a lossless stop protocol.
- **Interrupt/cancel:** when urgent stop is needed, interrupt threads blocked on `put/take/poll(timeout)`. Handle `InterruptedException` properly.
- **Forceful shutdown:** `ExecutorService.shutdownNow()` attempts to interrupt running tasks, but does not guarantee every business operation stops immediately, nor does it roll back changes.
- **Graceful pool shutdown:** `shutdown()` stops accepting new executor tasks; already-submitted tasks continue running. It does **not** automatically send END to an application-managed queue.

### 14.1. Handling `InterruptedException`

A simple consumer:

```java
try {
    while (!Thread.currentThread().isInterrupted()) {
        Work work = queue.take();
        process(work);
    }
} catch (InterruptedException stop) {
    Thread.currentThread().interrupt();
    // Notify caller/owner and exit per shutdown policy.
}
```

This is a **snippet**, requiring `Work`, `queue`, and `process` to be defined. When interrupted inside `take()`, the worker has not necessarily obtained a job from that `take` call; however, if interrupted while *processing* a job from a previous `take`, handle the in-flight job's state to prevent business data loss.

### 14.2. Timed Poll With a Shutdown Flag

```java
while (running.get() || !queue.isEmpty()) {
    Work work = queue.poll(200, TimeUnit.MILLISECONDS);
    if (work != null) process(work);
}
```

This is an in-method snippet where `running` is an `AtomicBoolean`, `queue` is a `BlockingQueue`, and `process` is application-defined. **Critical condition:** the owner sets `running=false` only after closing admission for all producers and ensuring no new enqueues can occur. If the flag is lowered too early, a consumer may observe an empty queue and exit while a producer still has an incoming job.

`isEmpty()` alone is only a snapshot, so shutdown correctness depends on the **producer completion protocol**, not merely `running || !isEmpty`.

### 14.3. `put(END)` Can Also Block

If a bounded queue is full and consumers have stopped due to failure, a producer can block indefinitely on `put(END)`. Robust shutdown therefore requires deadlines/cancellation, such as `offer(END, timeout, unit)`, escalating to interrupt/forced termination per policy if `END` cannot be enqueued. Never assume "`finally put(poison pill)` always finishes."

### 14.4. Producer Stops While Consumer Keeps Waiting

If a producer exits without sending `END` or updating shutdown state, a consumer in `take()` receives no end-of-stream notification. There is no built-in `queue.isClosed()`. This is one of the most common operational bugs in producer–consumer systems.

## 15. Correctness With Multiple Consumers

### 15.1. "Taken by Only One Consumer" Differs From "Successfully Processed Once"

Under normal dequeue operations, an element is removed from the queue for a single consumer. However, the consumer can crash before completing the business operation. The queue neither tracks ACKs nor retries automatically. Therefore, do not interpret dequeueing as **exactly-once processing**.

With application retries, a job may be processed more than once. Use job IDs, idempotency keys, durable state, deduplication, and appropriate transactional boundaries.

### 15.2. FIFO Does Not Mean FIFO Completion

For instance, consumer A receives job 1 and takes 5 seconds, while consumer B receives job 2 and finishes in 10 ms. **Job 2 can finish before job 1** even though dequeue order was FIFO.

If results must be ordered, use a single consumer, partition by key with sequential processing per partition, use a reordering buffer with sequence IDs, or design explicit serialization.

### 15.3. Do Not Share a Non-Thread-Safe Result `List` Across Multiple Consumers

If all three consumers call `sharedArrayList.add(item)`, `ArrayList` is not thread-safe and data can be lost. The multi-consumer demo keeps per-thread counters and sums them in main after `Future.get`. Alternatively, use `ConcurrentLinkedQueue` as a result collection or synchronized collections when needed, though aggregating results after completion is usually easier to verify.

### 15.4. Fairness Differs From Data Ordering

Some blocking queues offer a fairness policy for **waiting threads**, not job prioritization or ID-ordered output. If priority is required, `PriorityBlockingQueue` is a separate structure using a `Comparator`—it is no longer general FIFO and has no intrinsic capacity bound.

## 16. Handling Producer and Consumer Errors

A well-designed handoff system must distinguish:

| Event | What does the queue know? | What must the application do? |
| --- | --- | --- |
| Producer submits task successfully | Not necessarily whether the task enqueued into a separate queue | Track producer Future/ACK |
| Queue `offer(e)` returns false | Enqueue did not succeed immediately | Intentionally reject/retry/drop |
| Producer interrupted while waiting in `put` | Call was interrupted | Fail/cancel job; do not report enqueued unless verified |
| Consumer finishes `take()` | Job has left the queue | Process and report success/failure |
| Consumer throws in business code | Queue does not retry automatically | Track job ID, retry/requeue/durable error channel |
| `END` enqueued successfully | Queue holds control message | Consumers still must take/exit |
| `END` taken | Consumer received stop signal | Wait for worker Future completion |
| `ExecutorService.shutdown()` called | Executor rejects new tasks | Separate queue does not close automatically |
| JVM crash | In-memory queue is not durable | Durable delivery if required |

### 16.1. Do Not Swallow `InterruptedException`

Wrong:

```java
try {
    queue.put(job);
} catch (InterruptedException ignored) {
    // Wrong: loses cancellation signal and leaves job enqueue status ambiguous.
}
```

This is an anti-pattern. In tasks supporting cancellation, propagate or restore the interrupt flag after cleanup and report the accurate outcome to the owner. Do not immediately loop back into an infinite `put` after an interrupt unless an explicit policy governs it.

### 16.2. Do Not Catch Every Exception and Assume Execution Can Continue

If a consumer fails to parse a single message, whether to retry, dead-letter, or halt the pipeline depends on criticality. If a consumer loses DB connectivity, continuing to pull thousands of jobs unchecked can prevent recovery. Use an error channel and coordinate admission/backpressure.

### 16.3. Do Not Use a Sentinel as a "Clear Queue" Command

If the producer sends `END` after data, consumers can still process data ahead of `END`. If you want **immediate cancellation without draining**, use a different protocol: stop producers, interrupt/cancel consumers, handle pending messages, and release resources. Sending `END` does not clear existing jobs in the queue.

## 17. Why `Thread.sleep` Does Not Build a Proper Handoff Mechanism

An anti-pattern:

```java
while (queue.isEmpty()) {
    Thread.sleep(10);
}
Work work = queue.poll();
```

This is a pseudo snippet with `Work`/`queue`, not a good pattern. After `isEmpty()`, another consumer can take the element, causing `poll()` to return null. Sleeping introduces artificial latency, still polls, and fails to handle shutdown/cancellation.

If a consumer needs to **wait**, use `take()` or `poll(timeout, unit)`. If a producer needs to **wait for space**, use `put()`/timed `offer`. Queues are built to handle waiting/wakeup properly without requiring developers to hand-roll monitor locks/notifications per element.

## 18. Other Queue Structures: When Not to Use Standard FIFO

### 18.1. `PriorityBlockingQueue`

Orders elements by natural ordering/`Comparator` and **does not guarantee FIFO by enqueue time**. It has no intrinsic capacity bound, so `put` never waits on fullness. Suitable for prioritizing important jobs, but watch for starvation of low-priority jobs.

### 18.2. `DelayQueue`

A queue of `Delayed` elements that become available for removal only after their delay expires. Useful for scheduling/deferred work. Not a simple FIFO choice for general producer–consumer pipelines; inherently unbounded capacity.

### 18.3. `LinkedBlockingDeque`

A blocking deque supporting insertion/removal at **both ends**, useful for work queues needing head-priority handling or specialized tasks. When only standard FIFO producer–consumer is needed, the double-ended API adds unnecessary complexity.

### 18.4. Do Not Share Non-Thread-Safe Queues Across Threads Without Synchronization

Plain `ArrayDeque`, `LinkedList`, or `ArrayList` do not guarantee thread-safety under concurrent access. If the app wraps all access in `synchronized`, it must manually handle waiting, notification, and shutdown; for standard producer–consumer, `BlockingQueue` is simpler and less error-prone.

## 19. Monitoring and Capacity Planning

Useful metrics:

- Enqueue rate, dequeue rate (jobs/s).
- Job latency from creation to `take`, and from `take` to business completion.
- Producer blocking time on `put` or timed `offer`.
- Rate of `offer(e)` rejections / timed offer timeouts.
- Queue length, high-watermark, remaining capacity (snapshots).
- Active, idle, and failed consumer counts, plus processing duration.
- Number of jobs processing outside the queue (**in-flight**).
- Retry count, dead-letter count, duplicate job IDs.
- Shutdown/drain duration and count of unprocessed jobs.
- Heap usage, GC pressure, and payload size.

**Queue size is an instantaneous observation, not a lock or synchronization signal.** On `LinkedTransferQueue` and `ConcurrentLinkedQueue`, `size` may not be O(1), and during concurrent modifications it is only a fluctuating estimate. Do not base correctness logic on polling `size`.

### 19.1. Capacity Based on Tolerable Backlog Duration

One way to reason: if producers can burst ~500 extra jobs and consumers lag for 2 seconds, capacity should factor in load profile, memory, and SLA rather than picking an arbitrary number. Even if a queue absorbs a burst, if the long-term producer rate exceeds the consumer rate, backlog still grows; capacity only buys time before backpressure kicks in.

### 19.2. Fairness Has a Cost

`ArrayBlockingQueue<>(capacity, true)` enforces a fairness policy for waiting threads, which can reduce wait-time variance under certain workloads at the expense of scheduling/throughput overhead. Enable it only when required and measure under realistic load.

### 19.3. Do Not Spawn Thousands of Consumers Just to Increase Throughput

Consumer concurrency may be constrained by CPU cores, DB connection pools, rate limits, or external APIs. Too many consumers can increase contention, memory usage, and downstream overload. Tune consumer count alongside queue capacity, job cost, and downstream limits.

## 20. Process for Designing a Safe Pipeline

A practical design should explicitly decide:

1. **Message type:** immutable or ownership-transfer? Does it have job ID, payload, status?
2. **Queue type:** bounded buffered, direct handoff, or transfer semantics?
3. **Capacity:** element count and memory budget; does it fit burst/SLA?
4. **Admission:** `put`, timed offer, reject, shed, or retry?
5. **Consumer concurrency:** how many workers can run and block? Are there downstream bottlenecks?
6. **Ordering:** is FIFO dequeue enough, or does business logic require per-key/order guarantees?
7. **Error semantics:** retries, dead-lettering, idempotency, crash recovery when a consumer fails?
8. **Shutdown:** stop producers then drain/END, or cancel immediately; control exact consumer count.
9. **Interrupts:** which thread owns cancellation? Do blocking operations have timeouts?
10. **Monitoring:** backlog metrics, enqueue failures, processing latency, and drain time.
11. **Testing:** exact values, job counts, zero loss on happy path; failure injection.
12. **Security/durability:** does the data require persistence, authentication, or access control?

### 20.1. End-to-End Pattern

```text
Receive request
      |
 Validate & assign job ID
      |
 try offer(job, deadline) ---- false ----> overload response / retry policy
      |
     true
      |
 bounded BlockingQueue
      |
 consumer take()
      |
 process with idempotency & error handling
      |
 record success / retry / dead letter
      |
 lifecycle owner coordinates producer stop -> drain -> consumer exit
```

Between enqueue success and business success lies a **risk window**. Define clearly when the API returns a response: after enqueue, after `take`, or after processing completes; each choice carries different semantics.

## 21. Testing Producer–Consumer Without Scheduler Dependence

### 21.1. What Should Tests Assert?

- Single producer, single consumer on FIFO: data 1..N received **in order**.
- Expected job count received, accurate checksum/sum.
- Queue is empty after all consumers finish.
- Bounded capacity is not exceeded (configured bound, and `offer` checks when full).
- Timed `offer` returns false when full and no consumer arrives before the deadline.
- Timed `poll` returns null when empty and no producer arrives before the deadline.
- `SynchronousQueue` retains no element; `offer` fails without a waiting consumer.
- `LinkedTransferQueue.tryTransfer` fails without enqueuing when no consumer is waiting.
- Multiple consumers receive the exact total number of jobs, without asserting how many each consumer gets.
- After shutdown protocol completes, all futures complete or report clear errors.

### 21.2. What Should Tests Not Assert?

- Consumer A always gets job 1 and consumer B gets job 2.
- Producer and consumer always run on different CPU cores.
- Logs from multiple threads print in one rigid order.
- Every handoff finishes in 1 ms on every system.
- `queue.size()` read before and after a concurrent operation is atomic.
- A `Thread.sleep(20)` proves a consumer has started.
- `SynchronousQueue` with `fairness=true` guarantees FIFO business processing.
- Every exception can be recovered by infinite retries.

### 21.3. Using `CountDownLatch`/`Future` to Coordinate Tests

For concurrency tests needing a "consumer has started waiting" state, `CountDownLatch` helps coordinate startup. However, a latch signaling that a thread **reached a line of code** does not strictly prove it is **already in the internal `take()` wait queue**. When testing `tryTransfer` with a waiting consumer, combine API observation with bounded timeouts/test coordination; never turn sensitive timing assertions into application logic rules.

Across all four demos, rather than relying on log timing, the programs use `Future.get(timeout)` and deterministic outputs. Timeouts act only as test bounds; an overloaded machine might time out instead of producing stdout, which is not a failure of the API contract.

## 22. Common Mistakes and Fixes

**1. "Sharing a `LinkedList` between producer and consumer is enough."** Wrong without synchronization; use `BlockingQueue` or an appropriate concurrent structure.

**2. "A concurrent queue makes messages automatically immutable."** Wrong. Do not mutate a message after publishing without ownership/synchronization.

**3. "The queue tells consumers when the producer has closed."** Wrong. `BlockingQueue` has no built-in close/shutdown.

**4. "`take()` returns null when the producer runs out of data."** Wrong. `take` waits; `null` is not a valid element.

**5. "`put(null)` is the standard poison pill."** Wrong. `BlockingQueue` rejects `null`.

**6. "`offer(e)` returning false still means the job was accepted and will be retried."** Wrong. Enqueue failed; the caller decides the policy.

**7. "`put` never blocks if the queue is thread-safe."** Wrong. A bounded queue can fill up.

**8. "`ArrayBlockingQueue<>(1)` is the same as `SynchronousQueue`."** Wrong. Capacity 1 buffers 1 element; a synchronous queue buffers none.

**9. "`SynchronousQueue.size()==0` proves no producers are waiting."** Wrong; `size` is always 0 per spec.

**10. "`SynchronousQueue.offer(e)` always saves `e` for a later consumer."** Wrong. Without a waiting consumer, it returns false and stores nothing.

**11. "`LinkedTransferQueue.put(e)` waits for consumer receipt."** Wrong; `put` enqueues immediately because it is unbounded. Only `transfer` waits for receipt.

**12. "`tryTransfer(e)==false` still leaves the message in the queue."** Wrong; it does not enqueue when immediate handoff fails.

**13. "Successful `transfer` means the DB has committed."** Wrong; only that a consumer received the element.

**14. "`LinkedTransferQueue` is bounded because it has `transfer`."** Wrong; `put/offer` can still grow backlog enormously.

**15. "One `END` suffices to stop three consumers."** Wrong; each `END` is taken by only one consumer.

**16. "Each producer sends `END` as soon as it finishes."** Dangerous if other producers are still adding data; use a coordinator.

**17. "An empty queue means all jobs are processed."** Wrong; consumers may still be processing dequeued jobs.

**18. "A FIFO queue guarantees FIFO completion across multiple consumers."** Wrong; completion order depends on processing duration.

**19. "`ConcurrentLinkedQueue` has `take()`."** Wrong; it does not implement `BlockingQueue`.

**20. "`poll` returning null always signals end of stream."** Wrong; the queue may just be temporarily empty.

**21. "`Thread.sleep` inside a `while` loop is a good handoff."** No; poll/sleep creates races and latency.

**22. "`remainingCapacity()>0` followed by `put` will never block."** Wrong; check and `put` are not atomic.

**23. "`size()` is an exact snapshot for counting in-flight jobs."** Wrong; already-taken jobs are excluded and `size` can fluctuate.

**24. "Without a capacity limit, memory is not an issue."** Wrong; unbounded backlog can cause OOM.

**25. "Shutting down the executor also closes the queue."** Wrong; they are two separate lifecycles.

**26. "`finally put(END)` always completes."** Wrong if the queue is full and consumers have stopped.

**27. "Swallowing `InterruptedException` to continue has no impact."** Wrong; loses the cancellation signal and can hang shutdown.

**28. "A taken job is processed exactly-once."** Wrong; failures can happen between `take` and commit.

**29. "If one consumer dies, another automatically picks up its in-progress job."** No; queues have no built-in visibility timeout/ACK.

**30. "`fairness=true` orders jobs by business priority."** Wrong; fairness applies to waiting threads, not job priority.

**31. "`ConcurrentLinkedQueue` is always faster than `BlockingQueue`."** Not guaranteed; depends on wait/wakeup patterns and contention.

**32. "Increasing consumer count indefinitely always speeds up processing."** Wrong; it can overload DB/network and increase context switching.

**33. "`addAll` into a `BlockingQueue` is an atomic transaction."** Not by default; bulk `Collection` operations are not necessarily atomic.

**34. "You can use `PriorityBlockingQueue` and still expect default FIFO."** Wrong; order depends on priority.

## 23. Implementation Checklist

- [ ] Are messages clearly typed without using `null` as a sentinel?
- [ ] Are producer and consumer ownership/lifecycles defined?
- [ ] Is a `BlockingQueue` chosen when waiting is needed, avoiding busy-spins on `ConcurrentLinkedQueue`?
- [ ] Does the queue have finite capacity when backpressure is needed?
- [ ] For `LinkedBlockingQueue`, is an explicit capacity passed?
- [ ] Are `put`/`offer`/timed `offer` chosen according to deadlines and overload policy?
- [ ] Is `offer(e)` returning false checked instead of ignoring enqueue failures?
- [ ] Is `InterruptedException` handled and the interrupt flag restored when needed?
- [ ] Are queue receipt and business processing clearly separated?
- [ ] Are message objects immutable or protected against post-enqueue mutation?
- [ ] If data contains mutable arrays/buffers, is ownership or defensive copying handled?
- [ ] Is happens-before between publish and consume understood?
- [ ] Are producers prevented from mutating objects while consumers read them?
- [ ] Are per-producer FIFO and required business ordering specified?
- [ ] With multiple consumers, do tests avoid asserting completion order?
- [ ] When using poison pills, is the count equal to the number of consumers?
- [ ] With multiple producers, does a coordinator wait for all of them before sending `END`?
- [ ] Is there a fallback if a producer fails before sending all `END` tokens?
- [ ] Is there a solution for sending `END` during shutdown when a queue is full?
- [ ] Do checks avoid treating `queue.isEmpty()` as proof all jobs are processed?
- [ ] Are in-flight jobs tracked separately via Futures/ACKs/counters?
- [ ] If using `SynchronousQueue`, is zero capacity and `offer` returning false understood?
- [ ] If using `TransferQueue`, are `put`, `transfer`, `tryTransfer`, and timed `tryTransfer` distinguished?
- [ ] Is `TransferQueue.put` avoided as a substitute for a bounded queue?
- [ ] If using a nonblocking queue, are a wakeup mechanism and backpressure in place?
- [ ] Does the worker pool have sufficient capacity for tasks that may block on `put`/`take`?
- [ ] Are graceful/forced/cancel shutdown policies and deadlines defined?
- [ ] Are consumer failures, submission rejections, interrupts, and timeouts tested?
- [ ] Are poison pills handled as control messages rather than valid data?
- [ ] If durable delivery is required, is architecture beyond in-memory `BlockingQueue` used?
- [ ] Are metrics collected for enqueue/dequeue rates, backlog, processing latency, and failures/timeouts?
- [ ] Are benchmarks run on realistic application data and contention?
- [ ] Are APIs and sample code compatible with Java 17+?

## 24. Self-Check Questions

**1.** What is producer–consumer? — One side creates jobs, the other takes and processes them, potentially on different threads.

**2.** How does `BlockingQueue` differ from a non-blocking queue? — It supports operations that wait for space or data, such as `put/take`.

**3.** What does `put(e)` do when a bounded queue is full? — Waits until space is available or the thread is interrupted.

**4.** What does `offer(e)` do when a queue is full? — Returns false immediately.

**5.** What does `offer(e, timeout, unit)` do? — Waits up to a deadline to insert the element.

**6.** What does `take()` do when a queue is empty? — Waits until an element arrives or the thread is interrupted.

**7.** Does `poll()` returning null mean EOF? — No; only that the queue had no element at that moment.

**8.** Does `BlockingQueue` accept `null` elements? — No.

**9.** Does `BlockingQueue` have a built-in close/shutdown API? — No.

**10.** What does a bounded queue provide? — Limits backlog by element count and forces a backpressure policy.

**11.** Is `LinkedBlockingQueue` without a capacity argument completely memory-safe? — No; the default limit is very large.

**12.** What is the capacity of `SynchronousQueue`? — No buffer, capacity 0.

**13.** What does `SynchronousQueue.offer` return when there is no waiting consumer? — False.

**14.** What can `SynchronousQueue.put` wait for? — A matching consumer arriving to receive the element.

**15.** Does `LinkedTransferQueue.put` wait for a consumer? — No, because its capacity is unbounded.

**16.** What does `LinkedTransferQueue.transfer` do? — Waits until the element is received by a consumer.

**17.** Does `tryTransfer(e)` store the element when no consumer is waiting? — No, it returns false.

**18.** What does a timed `tryTransfer` return on timeout? — False; the element is no longer enqueued.

**19.** Does `ConcurrentLinkedQueue` have `take()`? — No.

**20.** Does a successful handoff mean the consumer finished DB processing? — No.

**21.** What does `BlockingQueue`'s happens-before guarantee state? — Writes prior to enqueuing are visible after a consumer retrieves the element.

**22.** Should a producer mutate a mutable message after enqueuing? — No, not without synchronization/ownership transfer.

**23.** With three consumers, how many `END` messages are needed in the poison-pill pattern? — Typically three, one `END` per consumer.

**24.** With multiple producers, when does the coordinator send `END`? — After all producers have finished enqueuing data and no new producers can submit.

**25.** Does an empty queue prove all jobs are finished? — No, jobs may still be in-flight.

**26.** Does a FIFO queue guarantee FIFO completion across multiple consumers? — No.

**27.** Why can an executor with too few threads deadlock? — Running tasks block while other necessary tasks sit queued without a thread to run.

**28.** How should interrupts during `take/put` be handled? — Per cancellation policy: propagate or restore the interrupt flag and clean up.

**29.** Can three consumers safely write results to a shared `ArrayList`? — Not safely without synchronization; use thread-local results aggregated later or a concurrent collection.

**30.** Does a poison pill solve a producer crashing before enqueuing `END`? — No; a failure/timeout/cancel fallback is needed.

**31.** What is needed for messages to survive a JVM crash? — A durable queue/broker or appropriate persistence/protocol.

**32.** Should `size()`/`remainingCapacity()` be used for atomic reservations? — No; they are fluctuating snapshots.

**33.** When to choose `SynchronousQueue` over a bounded buffer? — When direct handoff is desired and the producer should proceed only if a matching consumer is ready.

**34.** When to choose `TransferQueue`? — When you need both standard enqueuing and handoff waiting for consumer receipt with explicit semantics.

**35.** Why benchmark? — Throughput and latency depend on workload, payload, producer/consumer counts, downstream bottlenecks, and GC.

## 25. Official Java SE 17 Documentation

- [BlockingQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): add/offer/put/take/poll matrix, no null support, memory consistency, no close/shutdown.
- [ArrayBlockingQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO, capacity, and optional fairness.
- [LinkedBlockingQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): FIFO, configurable capacity, and producer–consumer.
- [SynchronousQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): zero-capacity rendezvous handoff, offer/put/take.
- [TransferQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TransferQueue.html): `transfer`, `tryTransfer`, and waiting consumer.
- [LinkedTransferQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): unbounded linked transfer queue and practical semantics.
- [ConcurrentLinkedQueue — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): nonblocking concurrent FIFO, no `take`.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): submitting/stopping worker pools and Futures.
- [Future — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): observing completion, exceptions, timeouts, cancellation.
- [AtomicBoolean — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): shutdown flag with memory visibility.
- [Java Concurrency Package — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects and primitives.

**Remember:** Safe producer–consumer handoff requires both a **thread-safe queue** and a **processing/shutdown protocol**. Use `BlockingQueue` so producers can `put/offer` and consumers can `take/poll`, choosing a bounded queue when backpressure is needed. `SynchronousQueue` provides unbuffered handoff; `LinkedTransferQueue.transfer` waits for consumer receipt, while its `put` does not bound backlog. Queues guarantee visibility of pre-enqueue writes, **not business ACKs or durable persistence**. With multiple consumers, one poison pill is not enough for everyone; coordinate producer completion and worker shutdown explicitly with timeouts, interrupts, and error handling.