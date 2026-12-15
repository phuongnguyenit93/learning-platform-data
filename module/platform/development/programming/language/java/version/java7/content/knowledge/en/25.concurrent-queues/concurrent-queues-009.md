# Concurrent Queues in Java: Verifying Shared Data and Cross-Thread Visibility Guarantees

## 1. Goal: A Thread-Safe Queue Differs From a Thread-Safe Object

When building a Java producer–consumer system, one thread prepares a message and puts it into a queue; another thread retrieves and processes it. Two correctness questions must be answered separately:

1. **Is the queue safe when multiple threads concurrently call `put`, `offer`, `take`, `poll`?**
2. **Does the consumer see the exact data the producer wrote, and are subsequent mutations still safe?**

`BlockingQueue`, `LinkedBlockingQueue`, `ArrayBlockingQueue`, `ConcurrentLinkedQueue`, `LinkedTransferQueue`, and other concurrent collections provide concurrency safety and **memory visibility guarantees when publishing elements**. However, a queue **does not lock every field of an inserted object**, does not make an `ArrayList` inside a message thread-safe, does not guarantee post-send edits are observed accurately, and does not confirm business processing succeeded.

The lesson **"Verifying Shared Data and Cross-Thread Visibility Guarantees"** under **"Concurrent Queues"** uses knowledge from **Java 7** that remains valid in **Java 17+**:

- The Java Memory Model (JMM), `happens-before` relationships, and safe publication.
- Guarantees from producer **prior to placing an element into a concurrent collection** to consumer **subsequent to accessing/removing that element**.
- Why mutating a mutable object **after enqueue** requires additional synchronization.
- Designing **immutable messages** and defensive copies.
- Shared data outside queues: `volatile`, `AtomicInteger`, locks, and multi-field invariants.
- Testing based on `CountDownLatch`, `Thread.join`, and `AtomicReference` without relying on `Thread.sleep`.
- Differences between **queue empty**, **received**, and **processed**.

This lesson includes `QueueVisibilityDemo.java`, which **compiles and runs on Java 17+**. Actual results were verified with `javac` and `java`; intentional data-race cases are shown strictly as counterexample code, never run as nondeterministic tests.

## 2. The Three-Layer Guarantee Picture

A pipeline can be viewed as three independent layers:

```text
Producer thread                  Concurrent queue            Consumer thread
---------------                  ----------------            ---------------
packet.version = 7
packet.payload = "READY"
packet.samples = [2, 3]

queue.put(packet) --------------> [ packet ] ----------------> packet = take()
       ^                                                       |
       |                                                       v
  ENQUEUED                                                 READ fields
  (accepted)                                                (visibility
                                                             guaranteed
                                                             for writes
                                                             BEFORE put)

                                                               |
                                                               v
                                                          process(packet)
                                                               |
                                                               v
                                                            COMPLETED
                                                          (needs own ack)
```

**Layer A — queue operation:** a single insert/remove executes per the implementation's concurrency contract. For example, `take()` returns an element and removes it from the queue.

**Layer B — memory visibility:** writes performed prior to publishing an element into the concurrent queue are visible to the consumer accessing that element via `happens-before` rules.

**Layer C — business completion:** the consumer processed, committed, persisted, or replied. The queue **does not provide** this confirmation level; you need a `Future`, separate processing state, transaction, acknowledgment, or equivalent protocol.

Having A and B does not imply C. Nor does A order actions that occur **after sending** with respect to the consumer.

## 3. Java Memory Model and `happens-before`

### 3.1. What Does `happens-before` Mean?

`happens-before` is a memory-ordering relationship in the JMM. If write `W` on thread A `happens-before` read `R` on thread B, with no intervening conflicting writes under JMM rules, the read is guaranteed to observe `W`'s effects properly. This is not merely wall-clock ordering; it is a Java-defined **visibility and ordering rule**.

Common sources of `happens-before` include:

- Program order within the same thread.
- Exiting a `synchronized` block followed by another thread entering the same monitor.
- Writing a `volatile` field followed by another thread reading that field.
- `Thread.start()`: actions before `start` happen-before actions in the started thread.
- `Thread.join()`: actions in a finished thread happen-before successful return from `join`.
- `CountDownLatch.countDown()` followed by successful `await()` on the same latch.
- Placing an element into a concurrent collection followed by another thread accessing/removing that element.
- Submitting a task to an `ExecutorService` before task execution, and task completion before retrieving the result via `Future.get()` per contract.

These guarantees are documented in the Java SE 17 `java.util.concurrent` package and JLS Chapter 17.

### 3.2. Specific Guarantee of Concurrent Queues

Per the `BlockingQueue` and `java.util.concurrent` documentation:

> Actions in a producer thread **prior to placing an object into a concurrent collection** `happen-before` actions in a consumer thread **subsequent to the access or removal of that element** from the collection.

Expressed in code:

```java
final class Packet {
    int version;
    String payload;
}

BlockingQueue<Packet> queue = new ArrayBlockingQueue<>(10);

// Producer thread:
Packet message = new Packet();
message.version = 7;
message.payload = "READY";
queue.put(message);

// Consumer thread:
Packet received = queue.take();
int v = received.version;      // Sees 7 per publication contract.
String s = received.payload;   // Sees "READY".
```

This is a **two-thread snippet**, not a standalone program; `queue` is shared, requiring `import java.util.concurrent.*` and `InterruptedException` handling. The fact that `Packet`'s two fields are non-`volatile` **does not break the example**: writes occurred **before `put`**, and reads occur **after `take`**. The `happens-before` edge through the queue suffices for this handoff.

### 3.3. Chain of Relationships

```text
Producer writes fields (W)
         |
         | program order
         v
Concurrent queue.put(message)
         |
         | queue publication / access happens-before
         v
Consumer queue.take() returns message
         |
         | program order
         v
Consumer reads fields (R)

Therefore: W happens-before R.
```

Transitivity is the key: fields initialized prior to enqueue do not strictly require `volatile`. However, if either consumer or producer **writes to those same fields afterward**, additional relationships are needed for those subsequent writes.

### 3.4. Do Not Over-Extrapolate Beyond Scope

Queue publication covers actions **prior to the relevant publication**. It does not mean arbitrary global variables touched on two threads are always fresh, does not make counter increments atomic, and does not guarantee a sequence of post-enqueue multi-field writes is read by consumers as a consistent snapshot.

**A safely published object is not automatically safe for concurrent mutation forever.**

## 4. A Thread-Safe Queue Does Not Mean a Thread-Safe Payload

### 4.1. Mutating an Object After Enqueue

Consider this counterexample:

```java
final class MutableJob {
    int status;
    String note;
}

MutableJob job = new MutableJob();
job.status = 1;
queue.put(job);      // Publishes status=1.
job.status = 2;      // POST-ENQUEUE WRITE, no sync with consumer.
```

This is **counterexample code**, not a recommended pattern. If the consumer reads `job.status` concurrently with `status = 2`, the queue establishes `happens-before` only for writes **before `put`**. Writing `2` is not automatically synchronized with the consumer; this can be a **data race**. The JMM does not guarantee the consumer sees `2` merely because "the producer updated it earlier on the wall clock."

Never run a test 1,000 times and conclude "my machine always sees `2`, so the code is safe." Races can stay hidden on one CPU/JIT and surface in another environment.

### 4.2. Thread-Safe Reference Differs From Thread-Safe State

`BlockingQueue<MutableJob>` protects **operations on the queue**, not the entire `MutableJob`. Common misconceptions:

- "The queue is concurrent so every field of inserted objects is volatile." — False.
- "`queue.put` clones the object automatically." — False; the queue stores the reference per contract, without copying payloads by default.
- "Once a consumer calls `take`, the producer no longer has a reference." — False; the producer may retain a reference and mutate it.
- "`final MutableJob job` makes fields immutable." — False; `final` on a reference only prevents reassigning that variable.
- "`volatile MutableJob ref` makes all fields of `MutableJob` thread-safe." — False. Volatile publication provides ordering, not mutual exclusion or atomicity for object mutations.

### 4.3. Atomic `int` Reads/Writes Are Not Enough

Ordinary `int` reads/writes are typically atomic at the single-value level, yet do not guarantee seeing the **latest version** without synchronization. Moreover, `count++` is read–modify–write, not an atomic update—even if `count` is `volatile int`.

With multiple writers, choose synchronization matching **the data's invariants**, not merely "lack of word tearing."

## 5. Designing Immutable Messages to Prevent Post-Send Races

### 5.1. Prefer Immutable Objects

A message should be finalized **before enqueuing**, then read by the consumer without modifying fields:

```java
record Event(long id, String payload, List<String> tags) {
    Event {
        tags = List.copyOf(tags);
    }
}
```

This is a Java 17+ snippet importing `java.util.List`. `record` gives components `final` fields; `List.copyOf(tags)` creates an unmodifiable list holding a snapshot of **element references** at construction time.

**Key detail:** `List.copyOf` does not deep-copy nested objects. If elements themselves are mutable objects, their internal state can still be mutated externally. The example uses `String` tags because strings themselves are immutable.

### 5.2. Defensive Copying Before Publication

```java
List<String> draft = new ArrayList<>(List.of("A", "B"));
Event event = new Event(42, "READY", draft);
queue.put(event);

// The draft source can still be modified without changing tags inside event.
draft.add("LATE");
```

`draft` and `queue` are illustrative variables requiring `java.util.*` and `java.util.concurrent.*`. `Event` stores its own snapshot of the list, so the consumer sees `[A, B]`, not `[A, B, LATE]`. Preventing mutators from modifying `event.tags()` also prevents races.

### 5.3. Arrays and `ByteBuffer`

`byte[]`, `int[]`, and `ByteBuffer` are normally mutable. If a producer reuses a buffer after enqueuing while a consumer reads it, the consumer can see mutated bytes.

Options:
- Clone the array before sending: `data.clone()`.
- Use an immutable representation or copy the valid slice into a fresh array.
- Transfer full **ownership** of the buffer to the consumer, with the producer never touching it until an explicit completion ack.
- Use a buffer pool with explicit lifecycle/ref-counting/acks.
- For `ByteBuffer.asReadOnlyBuffer()`, remember the view only blocks writes through that view—it **does not protect data if a writable alias still mutates the backing memory**.

### 5.4. Practical Ownership Transfer

A clean design:

```text
Producer creates message
Producer fills all fields
Producer makes immutable snapshot (or relinquishes mutable ownership)
Producer enqueues
Producer DOES NOT mutate published payload
Consumer dequeues
Consumer reads/processes
Consumer returns explicit completion ack if required
```

No `BlockingQueue` method strips the reference from the producer. "Do not mutate after enqueue" is a **design convention or codebase invariant** that the team must enforce and test.

## 6. When Post-Enqueue Mutation Is Unavoidable, Add Synchronization

### 6.1. Example Using `CountDownLatch`

`CountDownLatch` creates an additional `happens-before` edge outside the queue:

```java
// Consumer thread (after queue.take()):
MutableJob job = queue.take();
updated.await();
int status = job.status;

// Producer thread (after queue.put() and signal that consumer took it):
job.status = 2;
updated.countDown();
```

This is a **two-thread snippet**, where `updated` is a shared `CountDownLatch(1)`, requiring `InterruptedException` handling. Properly coordinated, writing `status = 2` before `countDown` `happens-before` the read after `await` returns. This guarantee comes from the latch, **not from the earlier enqueue**.

### 6.2. `volatile`: Visibility and Ordering for a Signal

A pattern suited when there is a single writer and consumers wait for a state:

```java
final class SharedState {
    int result;
    volatile boolean ready;
}

// Writer thread:
shared.result = 42;
shared.ready = true;

// Reader thread:
if (shared.ready) {
    int value = shared.result;
}
```

This is an illustrative snippet where `shared` is safely published by another means. Writing `volatile ready = true` has a `happens-before` edge to reading `ready`; earlier writes such as `result = 42` become visible once the reader observes `ready`. Never use an infinite busy-spin `while (!ready) {}` in production: it wastes CPU, lacks deadlines, and ignores cancellation.

`volatile` **does not** make `result++`, `if (...) result = ...`, or multi-field updates transactional.

### 6.3. `AtomicInteger` and CAS

Use when multiple workers update one counter:

```java
AtomicInteger completed = new AtomicInteger();
completed.incrementAndGet();
int count = completed.get();
```

This performs an atomic read–modify–write, avoiding **lost updates** from concurrent `count++`. `LongAdder` helps for high-contention counters, though `sum()` is not an atomic snapshot alongside concurrent updates; it fits telemetry better than counters guarding strict invariants.

### 6.4. `synchronized` / `Lock` When Multiple Fields Must Be Consistent

If business state pairs `balance` and `lastTransactionId`, readers must never observe half-old/half-new updates. Both writes and reads may need a shared lock:

```java
synchronized (sharedLock) {
    state.balance += delta;
    state.lastTransactionId = transactionId;
}
```

Readers must synchronize on **the same lock** to get a consistent snapshot. Synchronizing only the writer while reading unsynchronized still allows data races.

### 6.5. Atomic Snapshot of Multiple Metrics

Two separate `AtomicInteger`s make each counter atomic individually, **not both consistent together in a single read** while workers update mid-flight.

To update `count` and `sum` atomically as one state:

```java
record Stats(int count, int sum) {}

AtomicReference<Stats> stats =
        new AtomicReference<>(new Stats(0, 0));

int value = 5;
stats.updateAndGet(old ->
        new Stats(old.count() + 1, old.sum() + value));

Stats snapshot = stats.get();
```

This uses an immutable snapshot and CAS. The function passed to `updateAndGet` **must be side-effect-free** because under contention it may be re-invoked multiple times. Never call databases, send emails, or increment external counters inside that lambda.

## 7. What Should Memory Visibility Testing Rely On?

### 7.1. One Successful Run Does Not Prove JMM Correctness

If a data race exists yet always "looks right" on your machine, that does not make the code right. Data races depend on:
- CPU caches/coherence and core count.
- JIT compilation and optimizations.
- Thread scheduling.
- Contention frequency.
- Legal JVM/CPU reordering under the JMM.

Safety arguments must derive from **`happens-before` relationships or synchronization invariants** guaranteed by the API/JLS. Tests serve as supplementary execution evidence.

### 7.2. Synchronize Tests With Latches

To test ordering deterministically, use `CountDownLatch`:

- Producer/consumer `countDown()` signals an event occurred.
- `await(timeout, unit)` waits and fails loudly if the event never arrives.
- `Thread.join(timeout)` awaits worker exit and detects thread leaks.
- `AtomicReference<Throwable>` forwards worker exceptions to `main` instead of swallowing them.

Never use `Thread.sleep(50)` to assume a consumer dequeued an item. Sleeping only delays by time; it does not guarantee the scheduler ran the consumer to the measured line.

### 7.3. Test Contract Compliance Rather Than Trying to Force a Race

Rather than trying to write a test where "the consumer definitely reads a stale non-volatile field" (impossible to guarantee on every JVM), verify:
1. **Pre-enqueue writes** are read accurately by the consumer via the queue.
2. **Post-enqueue writes** are read only after a latch providing an extra HB edge.
3. Defensive copies do not mutate when the source list is modified.
4. A gate proving the queue is empty while business processing has not finished.
5. Two workers updating counters via atomics and checking totals after both join.

Those are the five scenarios in `QueueVisibilityDemo`.

## 8. Empty Queue Does Not Mean Consumer Finished Processing

When a consumer calls `take()`, the element leaves the queue **before business code finishes processing**. The queue can be empty while the consumer is still computing, calling APIs, writing to a database, or hasn't sent an ack yet.

```text
Time T1: producer puts JOB             queue=[JOB], processed=false
Time T2: consumer takes JOB             queue=[],    processed=false
Time T3: consumer starts processing     queue=[],    processed=false
Time T4: consumer finishes processing   queue=[],    processed=true
```

Do not write:

```java
while (!queue.isEmpty()) {
    Thread.onSpinWait();
}
reportSuccess(); // Wrong: empty queue does not prove job was processed.
```

This is a **counterexample**, not runnable; `reportSuccess()` illustrates premature reporting. Beyond wasting CPU, `isEmpty` is a snapshot that can change immediately if another producer sends more work.

To know **all work finished**, use explicit acks, synchronized `inFlight` counts, a `CountDownLatch` for a fixed batch, task `Future`s, or a stateful lifecycle protocol. Close submission rights before declaring the system idle so producers aren't still adding messages.

### 8.1. Enqueued vs. Received vs. Processed

| Milestone | Meaningful observation | What is NOT guaranteed |
| --- | --- | --- |
| Enqueued | `put` returns / `offer` returns `true` | Consumer took it |
| Received | `take`/`poll` returns element; producer `transfer` can wait until here | Business logic succeeded |
| Processed | Worker sends ack/completes future after processing | Durability unless durably committed |
| Persisted | Transaction/commit or durable broker confirms per contract | End-to-end exactly-once unless explicitly designed |

`LinkedTransferQueue.transfer` provides **handoff to consumer**, not waiting for consumer logic to finish. This lesson focuses on memory safety; when business completion is needed, distinguish these confirmation levels.

## 9. Why `size()`, `peek()`, and `isEmpty()` Are Not Barriers

### 9.1. Observations Are Snapshots

`size()`/`isEmpty()`/`peek()` have thread-safe semantics per individual call, yet return state **at the moment of observation**. In multi-producer/multi-consumer systems, state can change right after returning.

Never write "if `!queue.isEmpty()`, `queue.take()` definitely won't block":

```java
if (!queue.isEmpty()) {
    Object work = queue.take(); // Another consumer may have taken it first.
}
```

This is a check-then-act counterexample. For non-blocking behavior, call `poll()` **once** and check for `null`.

### 9.2. `ConcurrentLinkedQueue.size()`

This class may traverse nodes to count and accuracy is not guaranteed during concurrent updates. Never use `size` as a "transaction boundary" or business correctness condition. Metrics can use approximate reads, keeping traversal cost and latency in mind.

### 9.3. `peek()` and Safe Publication

The memory-consistency Javadoc states actions prior to publication `happen-before` **access or removal** of the element, so `peek`ing an object from a concurrent collection gains visibility guarantees for pre-publication writes. However, `peek` **does not remove the element**, transfer ownership, prevent other producers/consumers from mutating or removing it, or report processing completion.

Never stretch memory-publication guarantees to treat `peek` as a business acknowledgment.

## 10. Distinguishing Immutable Objects, `final` Fields, `volatile`, and Atomics

| Mechanism | Primary guarantee | What it does NOT provide automatically |
| --- | --- | --- |
| Concurrent queue handoff | Thread-safe queue ops and HB on publish/access | Thread safety for subsequent payload mutations |
| `final` field | JMM final-field initialization rules | Deep immutability of referenced objects |
| `record` | Final component fields, clear data structure | Defensive copying of mutable arrays/lists unless written |
| `List.copyOf` | Unmodifiable snapshot list of elements | Deep copy of element objects |
| `volatile` | Visibility/ordering for accesses to that field | Atomicity of `counter++`, composite invariants |
| `AtomicInteger` | Atomic read–modify–write on one integer | Transactions across multiple independent fields |
| `AtomicReference<ImmutableState>` | Atomic swap of a snapshot object | Side-effect freedom of update lambda if misused |
| `synchronized` | Mutual exclusion and HB via same monitor | Safety if writer/reader use different locks |
| `CountDownLatch` | Event HB via successful `countDown`/`await` | Resetting once count reaches 0 |
| `Thread.join` | Observing worker termination and HB | Timeout if worker stays alive |
| `Future.get` | Receiving task result and HB | Automatic persistence or retry of results |

Important: there is no "magic keyword" making all shared state automatically safe. Identify **which threads write, which threads read, what synchronization links them, and what invariants need protection**.

## 11. Production Pattern Example: Explicit Ownership Message Handling

### 11.1. Message Built Completely Before Enqueue

```java
record OrderEvent(String orderId, long amountCents) {}

BlockingQueue<OrderEvent> queue = new ArrayBlockingQueue<>(1024);

// Producer:
queue.put(new OrderEvent("order-42", 12_500L));

// Consumer (different thread):
OrderEvent event = queue.take();
processOrder(event);
```

Illustrative snippet; `processOrder` needs definition and the queue needs lifecycle management. `OrderEvent` uses only `String` and primitive `long`, making it naturally immutable. The producer makes no mutations on the payload after enqueue.

### 11.2. Do Not Update Message Status via Shared Aliases

If a consumer wants to mark processing state, update a **store keyed by `orderId`** or return results via an ack rather than mutating `event.status` on a mutable object read concurrently by the producer without synchronization.

### 11.3. When Separate Mutable State Must Be Maintained

Use a concurrent map of request states:

```java
record ProcessingState(boolean done, String result) {}

ConcurrentHashMap<String, ProcessingState> states =
        new ConcurrentHashMap<>();

states.put("order-42", new ProcessingState(false, ""));
states.compute("order-42", (id, old) ->
        new ProcessingState(true, "OK"));
```

Illustrative snippet. `ConcurrentHashMap.compute` provides per-key atomic semantics per contract; the mapping function should be short, non-blocking, and free of side effects that cannot safely retry. Multi-key or database transactions require dedicated synchronization/transaction handling.

### 11.4. Completion Ack

If consumers can fail after `take`, distinguish:
- `received` — message was dequeued.
- `started` — consumer began processing.
- `succeeded` / `failed` — processing finished, with cause.
- `persisted` — state committed durably.

None of this appears automatically from `BlockingQueue.put` or `LinkedTransferQueue.transfer`.

## 12. Complete Compiled and Verified Java 17+ Program

The following program proves **five scenarios** under controlled conditions without forcing nondeterministic data races.

Save **`QueueVisibilityDemo.java`**:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class QueueVisibilityDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static void await(CountDownLatch latch, String label)
            throws InterruptedException {
        check(latch.await(5, TimeUnit.SECONDS), label);
    }

    static void join(Thread thread) throws InterruptedException {
        thread.join(5000);
        if (thread.isAlive()) {
            thread.interrupt();
            throw new AssertionError("Thread did not finish: " + thread.getName());
        }
    }

    static final class MutablePacket {
        int version;
        String payload;
        int[] samples;
        int afterPublication;
    }

    static void safePublication() throws Exception {
        BlockingQueue<MutablePacket> queue = new ArrayBlockingQueue<>(1);
        AtomicReference<String> seen = new AtomicReference<>();
        AtomicReference<Throwable> failure = new AtomicReference<>();
        CountDownLatch consumed = new CountDownLatch(1);
        Thread receiver = new Thread(() -> {
            try {
                MutablePacket packet = queue.take();
                check(packet.version == 7, "version");
                check("READY".equals(packet.payload), "payload");
                check(packet.samples[0] == 2 && packet.samples[1] == 3,
                        "samples");
                seen.set(packet.version + ":" + packet.payload + ":"
                        + (packet.samples[0] + packet.samples[1]));
            } catch (Throwable t) {
                failure.set(t);
            } finally {
                consumed.countDown();
            }
        }, "visibility-reader");

        receiver.start();
        try {
            MutablePacket packet = new MutablePacket();
            packet.version = 7;
            packet.payload = "READY";
            packet.samples = new int[]{2, 3};
            queue.put(packet);
            await(consumed, "consumer did not receive packet");
            join(receiver);
            check(failure.get() == null, "read failed: " + failure.get());
            check("7:READY:5".equals(seen.get()), "read mismatch");
            System.out.println("publication.consumerSaw=7:READY:5");
            System.out.println("publication.prePutWritesVisible=true");
        } finally {
            receiver.interrupt();
            join(receiver);
        }
    }

    static void laterWriteNeedsSynchronization() throws Exception {
        BlockingQueue<MutablePacket> queue = new ArrayBlockingQueue<>(1);
        CountDownLatch took = new CountDownLatch(1);
        CountDownLatch updated = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicReference<Integer> before = new AtomicReference<>();
        AtomicReference<Integer> after = new AtomicReference<>();
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread receiver = new Thread(() -> {
            try {
                MutablePacket packet = queue.take();
                before.set(packet.version);
                took.countDown();
                await(updated, "update signal missing");
                after.set(packet.afterPublication);
            } catch (Throwable t) {
                failure.set(t);
                took.countDown();
            } finally {
                finished.countDown();
            }
        }, "later-write-reader");

        receiver.start();
        try {
            MutablePacket packet = new MutablePacket();
            packet.version = 11;
            queue.put(packet);
            await(took, "consumer not ready for later update");
            packet.afterPublication = 99;
            updated.countDown();
            await(finished, "consumer did not finish");
            join(receiver);
            check(failure.get() == null, "later update error: " + failure.get());
            check(Integer.valueOf(11).equals(before.get())
                    && Integer.valueOf(99).equals(after.get()),
                    "post-put update not seen");
            System.out.println("laterWrite.prePutValue=" + before.get());
            System.out.println("laterWrite.withLatch=" + after.get());
            System.out.println("laterWrite.extraHappensBefore=true");
        } finally {
            updated.countDown();
            receiver.interrupt();
            join(receiver);
        }
    }

    record Snapshot(int id, List<String> labels) {
        Snapshot {
            labels = List.copyOf(labels);
        }
    }

    static void immutableSnapshot() throws Exception {
        List<String> source = new ArrayList<>(List.of("A", "B"));
        Snapshot snapshot = new Snapshot(42, source);
        BlockingQueue<Snapshot> queue = new ArrayBlockingQueue<>(1);
        queue.put(snapshot);
        source.add("LATE");
        Snapshot taken = queue.take();
        check(taken.id() == 42, "snapshot id");
        check(taken.labels().equals(List.of("A", "B")),
                "snapshot changed after source mutation");
        boolean immutable;
        try {
            taken.labels().add("X");
            immutable = false;
        } catch (UnsupportedOperationException expected) {
            immutable = true;
        }
        check(immutable, "snapshot labels should not be mutable");
        System.out.println("snapshot.labels=" + taken.labels());
        System.out.println("snapshot.originalListSize=" + source.size());
        System.out.println("snapshot.unmodifiable=" + immutable);
    }

    static void emptyQueueIsNotProcessed() throws Exception {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);
        CountDownLatch taken = new CountDownLatch(1);
        CountDownLatch allowFinish = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(1);
        AtomicBoolean processed = new AtomicBoolean(false);
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread consumer = new Thread(() -> {
            try {
                String job = queue.take();
                check("JOB".equals(job), "wrong job");
                taken.countDown();
                await(allowFinish, "processing release missing");
                processed.set(true);
            } catch (Throwable t) {
                failure.set(t);
                taken.countDown();
            } finally {
                done.countDown();
            }
        }, "process-reader");

        consumer.start();
        try {
            queue.put("JOB");
            await(taken, "job was not taken");
            boolean queueEmpty = queue.isEmpty();
            boolean processedBefore = processed.get();
            check(queueEmpty && !processedBefore,
                    "must show queue empty before processing");
            System.out.println("processing.queueEmptyAfterTake=" + queueEmpty);
            System.out.println("processing.doneBeforeRelease="
                    + processedBefore);
            allowFinish.countDown();
            await(done, "processing did not finish");
            join(consumer);
            check(failure.get() == null, "processing failed");
            check(processed.get(), "job not processed");
            System.out.println("processing.doneAfterAck=" + processed.get());
        } finally {
            allowFinish.countDown();
            consumer.interrupt();
            join(consumer);
        }
    }

    static void atomicAggregate() throws Exception {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(8);
        AtomicInteger count = new AtomicInteger();
        AtomicInteger sum = new AtomicInteger();
        AtomicReference<Throwable> failure = new AtomicReference<>();
        Thread[] consumers = new Thread[2];
        for (int i = 0; i < consumers.length; i++) {
            consumers[i] = new Thread(() -> {
                try {
                    while (true) {
                        int task = queue.take();
                        if (task == -1) return;
                        count.incrementAndGet();
                        sum.addAndGet(task);
                    }
                } catch (Throwable t) {
                    failure.compareAndSet(null, t);
                }
            }, "counter-consumer-" + i);
            consumers[i].start();
        }

        try {
            for (int n = 1; n <= 4; n++) queue.put(n);
            queue.put(-1);
            queue.put(-1);
            for (Thread consumer : consumers) join(consumer);
            check(failure.get() == null, "counting failed: " + failure.get());
            check(count.get() == 4 && sum.get() == 10,
                    "atomic aggregate mismatch");
            System.out.println("aggregate.processedCount=" + count.get());
            System.out.println("aggregate.sum=" + sum.get());
        } finally {
            for (Thread consumer : consumers) consumer.interrupt();
            for (Thread consumer : consumers) join(consumer);
        }
    }

    public static void main(String[] args) throws Exception {
        safePublication();
        laterWriteNeedsSynchronization();
        immutableSnapshot();
        emptyQueueIsNotProcessed();
        atomicAggregate();
        System.out.println("checks=PASS");
    }
}
```

### 12.1. How to Run

Requires JDK 17 or newer because the example uses `record` and `List.copyOf`. The JMM/queue guarantees discussed applied earlier too, yet this demo intentionally chooses modern syntax.

```bash
javac -encoding UTF-8 QueueVisibilityDemo.java
java QueueVisibilityDemo
```

### 12.2. Exact Verified Stdout

```text
publication.consumerSaw=7:READY:5
publication.prePutWritesVisible=true
laterWrite.prePutValue=11
laterWrite.withLatch=99
laterWrite.extraHappensBefore=true
snapshot.labels=[A, B]
snapshot.originalListSize=3
snapshot.unmodifiable=true
processing.queueEmptyAfterTake=true
processing.doneBeforeRelease=false
processing.doneAfterAck=true
aggregate.processedCount=4
aggregate.sum=10
checks=PASS
```

The program compiled with `javac -encoding UTF-8` and ran cleanly via `java` on a compatible JDK, exiting with code 0 and printing `checks=PASS`. The entire file is a single Java class needing no external project, network, or database.

## 13. Explaining the Five Tests in the Program

### 13.1. `safePublication()`

The consumer runs on a separate thread calling `queue.take()`. The producer populates all ordinary fields of `MutablePacket`:
- `version = 7`,
- `payload = "READY"`,
- `samples = [2, 3]`,

then calls `put(packet)`. The consumer verifies them all and builds the summary `7:READY:5`. Fields are **not declared `volatile`** yet gain visibility through the queue, per the `BlockingQueue` contract.

Note that the code also uses `CountDownLatch`/`Thread.join` so `main` **awaits the test result**, whereas consumer visibility of fields written before enqueue is guaranteed by the queue publication relationship. Never extend one run's success into claims beyond the Javadoc.

### 13.2. `laterWriteNeedsSynchronization()`

The producer calls `put(packet)` with `version = 11`. After `take`, the consumer signals the `took` latch. Only then does the producer write `afterPublication = 99` and call `updated.countDown()`. The consumer **reads the second field only** after `updated.await` returns.

Key takeaways:
- The queue guarantees visibility of `version = 11` written prior to enqueue.
- The `updated` latch creates an **additional HB relationship** for `afterPublication = 99`, because that field was written **after enqueue**.
- Removing the latch and letting the consumer read `afterPublication` concurrently with the producer's update leaves no queue guarantee covering that later write.

`laterWrite.extraHappensBefore=true` notes the synchronization used, not a measurement claiming all mutable data on the machine is always safe.

### 13.3. `immutableSnapshot()`

The producer creates `List<String> source = [A, B]`, constructs `record Snapshot` using `List.copyOf(source)`, and puts the snapshot into the queue. Even after `source` adds `LATE`, `snapshot.labels` stays `[A, B]`. Calling `snapshot.labels().add("X")` throws `UnsupportedOperationException`.

Because the tags are `String`s, they are immutable. If a list holds a `MutablePerson`, `List.copyOf` does not clone `MutablePerson`; deep-copy according to your domain.

### 13.4. `emptyQueueIsNotProcessed()`

The consumer receives `JOB`, signals the `taken` latch, yet **waits on `allowFinish`** before setting `processed = true`. Main observes `queue.isEmpty() == true` while `processed == false`.

Only after releasing the gate and awaiting `done` does it print `processing.doneAfterAck=true`. This is controlled proof: **a message leaving the queue and a worker finishing processing are two distinct milestones**.

### 13.5. `atomicAggregate()`

Two consumers concurrently `take` four numbers `1, 2, 3, 4`; each increments `AtomicInteger count` and adds to `AtomicInteger sum`. After `main` sends two `-1` sentinels to stop both workers, it joins them and verifies:
- `processedCount = 4`,
- `sum = 10`.

Using atomics prevents lost updates. Still, **two separate `AtomicInteger`s do not create an atomic snapshot for the `(count, sum)` pair while workers are running**. The demo reads the pair **only after both workers exit**, so `4, 10` is stable. To read a consistent pair amid concurrent updates, use a shared lock or an immutable `AtomicReference<Stats>` snapshot.

### 13.6. Sentinels and Shutdown

The demo sends **two `-1` values** because there are two consumers. This is a demo-scoped protocol, and `-1` lies outside valid data `1..4`. In a real service, use an explicit `Stop` message type rather than a magic number; with multiple producers, send stop signals **only after closing admission of new work** so workers do not exit before final jobs are enqueued.

## 14. Common Visibility Bug Patterns

| Pattern | Issue | Fix |
| --- | --- | --- |
| Creating payload and sending before filling all fields | Consumer may see incomplete object | Finalize object before enqueue |
| `queue.put(job)` then mutating `job.status` | Queue HB does not cover post-enqueue writes | Immutable message or extra sync |
| Using `volatile Job ref` then mutating `ref.list` | Volatile reference does not lock object graph | Defensive copy / lock / ownership |
| `final List<String> list` with concurrent `list.add` | `final` reference does not make `List` immutable | `List.copyOf`, unmodifiable snapshot |
| Sending `byte[]` then producer reuses it right away | Consumer may read overwritten bytes | Copy or transfer ownership |
| Multiple threads doing `volatile count++` | Non-atomic read–modify–write | `AtomicInteger.incrementAndGet` |
| Updating count & sum in two atomics, reading "consistent" pair | Fields update independently | Immutable pair CAS/lock |
| Treating `queue.isEmpty` as business-done | Consumer may still be processing | Completion ack / `inFlight` counter |
| `if (!queue.isEmpty()) queue.take()` | Check-then-act race across consumers | Single `poll()` call |
| Using `Thread.sleep(100)` to test visibility | Timing is not synchronization | Latches/joins/atomics |
| Running test 10,000 times with PASS, assuming zero races | Empirical runs cannot prove JMM safety | HB analysis, reviews/extra stress |
| Reading `AtomicInteger` assuming all side effects committed | Counters do not replace transactions | Ack after commit and lifecycle |
| Calling `queue.clear` while consumers run | May drop work or race with processing | Stop producers, drain/ack, policy-driven shutdown |
| Using `ConcurrentLinkedQueue.size()` as an invariant | Result may be inaccurate under concurrency | Track state with proper mechanisms |
| Using in-memory queue as a durable log | JVM crash can lose data | Durable broker/outbox/DB |
| Treating `transfer` as a processing ack | Waits only for receiver receipt | Completion future/status |
| Using `Collections.unmodifiableList(source)` as defensive copy | Wrapper still sees edits via source alias | `List.copyOf(source)` / clone |
| Treating `List.copyOf` as a deep copy | Element references remain shared | Copy mutable elements |
| Catching `InterruptedException` and looping endlessly | Hard shutdown, lost stop signals | Restore flag and apply policy |
| Using two different locks on producer/consumer | No mutual exclusion/HB across different monitors | Share the same lock or use concurrent primitives |

## 15. Edge Cases Related to Queue Implementations

### 15.1. `ArrayBlockingQueue`: Bounded and Blocking

Capacity-bounded queue:

```java
BlockingQueue<String> q = new ArrayBlockingQueue<>(2);
q.put("A");
q.put("B");
```

Calling another `put("C")` without a consumer removing items blocks the producer waiting for space. That is **capacity backpressure**, not waiting for business completion. It does not alter memory-publication rules for `A`/`B`/`C` when retrieved.

### 15.2. `LinkedBlockingQueue` and `LinkedTransferQueue`

`LinkedBlockingQueue` accepts an optional capacity; the no-arg constructor uses a large logical limit. `LinkedTransferQueue` is unbounded and adds `transfer`/`tryTransfer`. Both still provide concurrent-collection memory-consistency guarantees, differing in capacity, handoff, and waiting.

Avoid mutating payloads after enqueuing regardless of which queue implementation is chosen.

### 15.3. `ConcurrentLinkedQueue`

This is a concurrent queue lacking `BlockingQueue`'s `take()`; consumers use `poll()` which can return `null` and need proper scheduling/signaling. Its Javadoc still guarantees memory-consistency effects for actions before adding and after accessing/removing an element.

Never busy-poll forever in production without backoff or notification mechanisms.

### 15.4. `SynchronousQueue`

`SynchronousQueue` has **zero capacity** and performs direct producer–consumer handoff. It holds no backlog. A matched `put`/`take` transfers the element and still guarantees visibility when exchanged. Yet receiving the object still does not prove processing completed.

### 15.5. Bulk Operations

`BlockingQueue` explicitly states that operations such as `addAll`, `removeAll`, and `retainAll` are not necessarily atomic overall unless an implementation guarantees it. If a batch must transfer as a transaction, define your own atomicity boundary instead of assuming a "thread-safe queue" makes all bulk operations indivisible.

`drainTo` has its own semantics and can move multiple elements, yet creates no business transaction across consumer processing steps.

## 16. Troubleshooting Hard-to-Reproduce Issues

When someone reports "the consumer occasionally sees an empty field":
1. Check whether the payload was completely populated **before** enqueuing.
2. Check whether references escaped/were exposed to other threads before construction finished.
3. Check whether the producer mutated fields or collections **after enqueuing**.
4. Check whether the consumer accessed the object **from the queue** or via another unsynchronized shared reference.
5. Check whether updated fields require an atomic multi-field invariant.
6. Check whether `CountDownLatch`, `Future.get`, `AtomicReference`, or a shared lock connects the producer/consumer pair properly.
7. Never insert `Thread.sleep` to "fix" timing without creating an HB edge.
8. With batching or queue draining, check whether non-queue operations are synchronized.
9. With shared buffers, audit ownership lifecycles and pool reuse.
10. Record JDK, OS, producer/consumer counts, payload types, event order, and queue construction.

**Specifically:** you do not need to reproduce a data race before fixing it. If code lacks a `happens-before` edge or leaves mutable shared state unprotected, JMM analysis alone suffices to prove the risk.

## 17. QA Matrix and Concurrency Testing

| Test | What it must prove | What must NOT be inferred |
| --- | --- | --- |
| Producer writes fields then `put`; consumer `take` | Consumer reads pre-publication writes accurately | Post-`put` mutations are safe |
| Consumer reads after a latch signal | Writes before `countDown` visible after `await` | The latch protects unrelated mutable variables |
| `List.copyOf` with `String` elements | Mutating source list does not alter snapshot | Deep copy of arbitrary objects |
| Empty queue after `take` | No waiting elements remain at snapshot | Job processing finished |
| Completion ack after processing | Worker confirmed protocol completion | Data durably stored if ack isn't tied to commit |
| 2 consumers increment `AtomicInteger` | Zero lost counter updates | Multiple counters form an atomic snapshot |
| `volatile counter++` | No atomic RMW guarantee | Running fast means it's right |
| Another consumer steals after `!isEmpty` | Race exists between check and `take` | Check-then-act is acceptable |
| Producer mutates array after `put` | Data race can exist | Error will always reproduce on test box |
| Multiple producers and poison pills | Shutdown safe only with proper stop protocol | Queue closes/shuts down on its own |
| `put` on full queue | May block waiting for capacity | Consumer finished processing |
| `LinkedTransferQueue.transfer` | Handoff to consumer | Business committed |

### 17.1. Writing Deterministic Tests

- Use **gates** to control when a worker may proceed.
- Put **timeouts** on every blocking wait in tests.
- Capture worker exceptions into an `AtomicReference<Throwable>` and fail `main` on error.
- Always include a `finally` block to open gates/interrupt/join workers if a test fails.
- Assert **final results** only after relevant workers finish.
- Never assert thread names, context-switch counts, or absolute wall-clock timestamps.

### 17.2. Stress Testing Is Valuable but Does Not Replace Proof

For complex concurrent algorithms, tools like OpenJDK's **jcstress** test outcomes permitted by the JMM under varied interleavings. Even so, a stress test showing "no failures" does not prove zero data races; start by analyzing contracts and synchronization edges.

For performance, separate benchmarks from correctness tests and use proper tooling. Never cite a single `System.nanoTime` measurement as evidence of thread safety.

## 18. FAQ

**1. Does `BlockingQueue.put` guarantee the consumer sees previously set fields?**  
Yes, when the consumer accesses/removes that element from the queue under the memory-consistency contract and no unsynchronized concurrent writes alter that state.

**2. Must I declare all fields `volatile` before putting into a queue?**  
No, if data is completely constructed prior to publication and not concurrently mutated afterward. The queue establishes HB for pre-enqueue writes.

**3. What if the payload is modified after `put`?**  
Those modifications are not synchronized by the prior queue publication. Use an immutable snapshot, ownership transfer, `volatile`/atomics, locks, or latches as appropriate.

**4. Does `final Job job` make all fields of `Job` immutable?**  
No. It only prevents reassigning the `job` reference variable.

**5. Does a `record` automatically deep-copy a `List`?**  
No. You must explicitly use `List.copyOf` or deep-copy mutable elements if required.

**6. Does `List.copyOf` make mutable elements inside the list immutable?**  
No. It creates an unmodifiable list; element objects themselves can still be mutable.

**7. Is `volatile count++` safe when updated by multiple workers?**  
No. Use `AtomicInteger.incrementAndGet` or a lock.

**8. Do two `AtomicInteger` counters form a consistent snapshot?**  
Not during concurrent updates. Use a lock or immutable state inside an `AtomicReference`.

**9. Does `queue.isEmpty() == true` prove all work is done?**  
No. Consumers may have just called `take` and still be processing.

**10. Does `transfer` wait for the consumer to finish processing?**  
No. It waits for the consumer to receive the element per contract, not for database commits or business acks.

**11. Does `peek` break the queue's visibility guarantee?**  
Not necessarily; Javadoc specifies access/removal receives HB for pre-publication writes. Still, `peek` neither transfers ownership nor confirms processing finished.

**12. Why can `if (!queue.isEmpty()) queue.take()` still block?**  
Because another consumer can take the element between those two method calls.

**13. Can `CountDownLatch` synchronize post-enqueue writes?**  
Yes, if the write occurs before `countDown` and the consumer reads after a successful `await` on the same latch.

**14. Does a test passing 100,000 times rule out races?**  
No. Scheduling, JIT, or CPU state may simply not have triggered the bad interleaving yet.

**15. Is an in-memory queue durable storage?**  
No. JVM/process crashes can lose unprocessed elements.

**16. How should `InterruptedException` in `take`/`put` be handled?**  
Follow the application's shutdown/cancellation policy—typically restoring the interrupt flag and exiting/propagating cleanly rather than swallowing it indefinitely.

**17. What should be used when stronger processing ACKs are needed?**  
Futures, acks, result stores, or transactions with request IDs and idempotency to handle retries and late results.

**18. Why must the `AtomicReference.updateAndGet` lambda be side-effect-free?**  
CAS can retry under contention, invoking the update function multiple times; external side effects would execute repeatedly.

## 19. Code Review Checklist

- [ ] Producer completes payload initialization before enqueuing.
- [ ] Consumer receives payload via a suitable concurrent queue without bypassing through unsynchronized aliases.
- [ ] HB semantics of `BlockingQueue`/concurrent collections are understood.
- [ ] Thread-safe queue is never confused with thread-safe payload.
- [ ] Payload is not mutated after enqueue without ownership/synchronization.
- [ ] `record` types with mutable components perform defensive copies.
- [ ] `List.copyOf` is not mistaken for deep-copying arbitrary objects.
- [ ] Arrays/`ByteBuffer`s are not reused by producers after enqueue in violation of protocol.
- [ ] When post-enqueue updates are required, explicit extra HB is designed.
- [ ] `volatile` is used appropriately for visibility, never as atomic increment.
- [ ] Multi-writer counters use atomics/locks.
- [ ] Multi-field invariants are read/written under the same synchronization.
- [ ] `size`/`isEmpty`/`peek` are never used as business-completion acks.
- [ ] Check-then-act on queues and shared state is avoided.
- [ ] Consumer processing uses a separate ack when needed by the app.
- [ ] Bounded/unbounded queues enforce backpressure and memory budgets.
- [ ] Shutdown stops producers first, then handles in-flight work and workers in order.
- [ ] Poison pills match worker counts and are sent at the right time if used.
- [ ] Worker errors are not swallowed; `main`/tests receive the cause.
- [ ] Tests use latches/joins/deadlines rather than relying on sleeps.
- [ ] Even passing stress tests receive JMM/HB review.
- [ ] Java code, file/class names, and stdout are compilation-verified.
- [ ] Only knowledge still valid for Java 17+ is used.

## 20. Conclusion and Official Documentation

The lesson **"Verifying Shared Data and Cross-Thread Visibility Guarantees"** must maintain clear boundaries across three guarantees:

1. **Queue operations** are thread-safe per the implementation's API.
2. **Memory publication** ensures writes prior to enqueue are visible to consumers after accessing/removing the element via `happens-before`.
3. **Mutable shared state and business completion** require separate design: immutable messages, ownership transfer, `volatile`/atomics/locks/latches, and acknowledgments.

Takeaways applicable in Java 17+:
- **Before enqueue:** finish populating data; concurrent queues provide a visibility edge.
- **After enqueue:** never mutate shared objects without a synchronization protocol.
- **Multiple writers:** use atomics/locks for invariants, never `volatile++`.
- **Empty queue:** describes only queued items, never proves processing finished.
- **Testing:** prove safety via HB and contracts, and verify implementations/protocols with concurrency tests rather than accidental timings.

### Official Java SE 17 Documentation

- [Oracle `java.util.concurrent` — Memory Consistency Properties](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/package-summary.html): `happens-before` relationships for concurrent collections, Executors, Futures, locks, and atomics.
- [Oracle `BlockingQueue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `put/take/offer/poll`, memory consistency guarantees, capacity, and concurrency semantics.
- [Oracle `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded producer–consumer queue.
- [Oracle `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): lock-free concurrent queue and memory consistency.
- [Oracle `LinkedTransferQueue`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): enqueue and consumer handoff, publication semantics.
- [Oracle `AtomicInteger`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic read–modify–write.
- [Oracle `AtomicReference`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): CAS and updating immutable snapshots.
- [Oracle `CountDownLatch`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): HB via `countDown`/`await`.
- [Oracle `List`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html): `List.copyOf` and unmodifiable-list semantics.
- [Java Language Specification 17, 17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html#jls-17.4.5): memory visibility and ordering model.