# Concurrent Queues in Java: Weakly Consistent Iterators and Multi-Step Operations

## 1. Practical Problem

A Java service has multiple producers inserting work into a queue and multiple consumers pulling work for processing. Meanwhile, a monitoring thread wants to traverse the queue to log entries or export a status table while other threads continuously call `offer()` and `poll()`.

Two questions are frequently conflated:

1. **Is iterating a queue safe while other threads are adding/removing elements?** For many Java concurrent queue implementations, the answer is **yes, via a weakly consistent iterator**; it does not throw `ConcurrentModificationException` simply because other threads modify the queue, yet it is **not an immutable full snapshot of one point in time**.
2. **If individual operations are thread-safe, is chaining multiple operations automatically atomic?** **No.** A block like `if (queue.size() < LIMIT) queue.offer(e)` is a multi-step **check-then-act** operation with a race. Two producers can both read `size() == 0` and both insert an element, leaving 2 elements in the queue even though `LIMIT = 1`.

This lesson focuses on **two boundaries**: traversal consistency guarantees and the atomicity of multi-step sequences. Understanding them prevents subtle bugs such as skewed/missing stats, exceeded limits, duplicate work, or accidental message loss.

All APIs used **remain current** in modern Java. `ConcurrentLinkedQueue` and `LinkedBlockingQueue` date from Java 5; `LinkedTransferQueue` arrived in **Java 7**. This lesson sits in the **Java 7** module because concurrent queue usage remains fully relevant today; complete runnable programs target **JDK 17+**.

### Learning Outcomes

After this lesson, you will be able to:

- Define **weakly consistent iterator** accurately and distinguish it from fail-fast and snapshot iterators.
- Explain why a `for (E e : queue)` loop **does not lock the queue** and does not guarantee seeing all concurrent updates.
- Understand the limits of `size()`, `isEmpty()`, `contains()`, and `peek()` with multiple writers/consumers.
- Identify races in `size → offer`, `peek → poll`, `contains → remove`, and `iterate → remove`.
- Pick safe single operations like `poll()` and bounded `offer()` instead of check-then-act.
- Know when to use a shared lock, bounded queue, snapshot after pausing writers, or a separate acknowledgment protocol.
- Understand why `removeIf`, `forEach`, `addAll`, and other bulk operations are not guaranteed **atomic with concurrent updates**.
- Test races **coordinated with barriers/latches**, rather than relying on scheduler luck or `Thread.sleep`.
- Distinguish thread-safety of the **queue structure** from thread-safety of **objects inside the queue**.

## 2. Key Concurrent Queues

| Class/API | Primary purpose | Iterator | Design notes |
| --- | --- | --- | --- |
| `ConcurrentLinkedQueue<E>` | Non-blocking FIFO queue for multiple threads | **Weakly consistent** | Unbounded; O(n) `size()`, unsuitable for enforcing capacity |
| `LinkedTransferQueue<E>` | FIFO queue with `transfer`/`tryTransfer` | **Weakly consistent** | Unbounded; adds producer–consumer handoff mechanism |
| `LinkedBlockingQueue<E>` | Blocking FIFO queue with optional capacity | **Weakly consistent** | `put/take` can block; can be created bounded |
| `ArrayBlockingQueue<E>` | Array-backed bounded FIFO queue | **Weakly consistent** | Capacity enforced inside queue operations, not external checks |
| `PriorityBlockingQueue<E>` | Unbounded priority queue (non-blocking add) | **Weakly consistent** | Iterator **does not promise priority order**; `poll/take` retrieves by priority |
| `SynchronousQueue<E>` | Zero-storage rendezvous queue | Not intended for traversing backlog | `put/take` coordinate directly; `size` is typically 0 |

**Do not generalize that every concurrent collection shares the same iterator behavior.** Always read the **implementation's** Javadoc. Some concurrent collections use snapshots or distinct traversal strategies; even two classes with "concurrent" in their names can differ in ordering and observed elements.

### 2.1. Why Know the Implementation?

`Queue<E>` and `BlockingQueue<E>` are interfaces defining common operations. However, **traversal strategy, internal structure, `size()` runtime, capacity, and blocking** depend on the implementation.

For example:

```java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

Queue<String> queue = new ConcurrentLinkedQueue<>();
queue.offer("task-A");
queue.offer("task-B");

for (String item : queue) {
    System.out.println(item);
}
```

This illustrative snippet can live in `main`. With no other thread mutating the queue here, output is simply:

```text
task-A
task-B
```

If another producer/consumer runs concurrently, **never** treat these exact two output lines as a promise that every traversal on a concurrent queue behaves identically.

## 3. What Is a Weakly Consistent Iterator?

A **weakly consistent** iterator allows a traversing thread **to proceed while other threads modify the queue**, without stopping all threads to take a snapshot. Under the `ConcurrentLinkedQueue` contract:

- The iterator yields elements reflecting queue state at **some point at or since iterator creation**.
- The iterator **does not throw `ConcurrentModificationException` merely because the queue is concurrently modified**.
- It can continue iterating while `offer()`, `poll()`, or `remove()` run on other threads.
- Implementations have specific guarantees about not returning duplicates of elements continuously present since iterator creation.
- **Do not** infer that the iterator represents the **exact complete queue state at either start or end time**.

For `ConcurrentLinkedQueue`, the Javadoc specifically states that elements **continuously present in the queue since the iterator was created** are returned once. That is a **class-specific guarantee**; do not blindly extend it to all other concurrent iterators, nor infer that removed or newly added elements during traversal must appear.

### 3.1. How Can Elements Appear or Be Skipped?

Suppose an iterator is created when the queue holds `[A, B, C]`. Another thread removes `B` and adds `D` while traversal is underway.

You might observe `[A, C]`, `[A, B, C]`, or include `D`, depending on timing and implementation contracts. These are **illustrations of possible observations**, not an exhaustive list of guaranteed execution schedules.

Important boundaries:

- If `B` is removed **after the iterator already returned `B`**, the application already saw `B`.
- If `B` is removed **before the iterator reaches that node**, whether `B` is still returned depends on state and implementation traversal rules.
- If `D` is added while iterating, the iterator **may or may not** see `D`.
- There is no "single capture instant" forcing all results to match the queue at one exact timestamp.
- Never use an iterator to count exact pending work while producers/consumers continue modifying the queue.

**Weakly consistent does not mean corrupted data, random order, or arbitrary exceptions.** It is a consistency contract **deliberately weaker than a snapshot** to permit concurrent progress. Each implementation's traversal order still matters: `ConcurrentLinkedQueue.iterator()` traverses head-to-tail, whereas `PriorityBlockingQueue.iterator()` does not guarantee priority order.

### 3.2. Not a Fail-Fast Iterator

On `ArrayList`, the iterator detects structural modifications made outside the iterator and typically throws `ConcurrentModificationException`. This is **best-effort bug detection**, not a locking or thread-safety synchronization mechanism.

Comparison:

| Property | Fail-fast iterator (e.g., `ArrayList`) | Weakly consistent iterator (`ConcurrentLinkedQueue`) |
| --- | --- | --- |
| Safe to traverse while another thread modifies? | No; requires external synchronization | Yes, per implementation contract |
| Can concurrent modification throw CME? | **Yes**, best-effort | **No** due to concurrent queue modifications |
| Fixed snapshot? | **No** | **No** |
| Waits for writers to stop for a snapshot? | Not automatically | Not automatically |
| Can reflect changes made after iterator creation? | Not a safely usable mechanism | **May** |
| Suitable for exact accounting during concurrent edits? | No | No |

**Never write code assuming "if CME occurs, data changed" or "no CME means exact snapshot."** Both assumptions violate synchronization contracts.

### 3.3. Not a Snapshot Iterator

A collection like `CopyOnWriteArrayList` provides a **snapshot** iterator over the backing array at iterator creation time: subsequent modifications do not affect that iterator's elements, and `Iterator.remove` is unsupported on snapshot iterators.

That is a very different strategy from `ConcurrentLinkedQueue`. **`CopyOnWriteArrayList` is not a drop-in queue replacement**; it is mentioned strictly to contrast consistency models.

If business logic requires "give me the exact list of jobs at end-of-day close," a weak iterator **does not satisfy** that. Establish a **quiescence** period (halting queue edits), use a writer/reader-coordinated snapshot, or use an epoch/version protocol.

### 3.4. Seeing an Object Does Not Mean the Object Is Immutable

An iterator may safely obtain a reference to an element, yet the **inner object** can still be mutable.

```java
final class MutableJob {
    volatile int progress;
}
```

This is an illustrative snippet: `volatile` makes writes to one specific field visible, but does not automatically yield a consistent multi-field snapshot of an object. If another thread mutates the payload while the iterator reads it, the app must still design payload synchronization/immutability.

Common practice is creating a **`record` or immutable DTO** before `offer`, and never mutating the object after publication.

## 4. `Iterator.remove()`: Supported, Not a Transaction

`ConcurrentLinkedQueue` and `LinkedTransferQueue` support the optional `Iterator.remove()` operation. It can remove the last element returned by the iterator per the iterator contract.

Example with no concurrent mutation:

```java
import java.util.Iterator;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> jobs = new ConcurrentLinkedQueue<>();
jobs.offer("old");
jobs.offer("new");

Iterator<String> it = jobs.iterator();
System.out.println(it.next()); // old
it.remove();                    // Removes last visited element.
System.out.println(jobs.contains("old")); // false
```

In this sequential example, output is:

```text
old
false
```

However:

- Iterator `remove()` is **not** a command to "delete every element matching a business condition."
- If another thread already removed the same node, removing via iterator may have no additional effect.
- The iterator can see partial concurrent updates, so `iterate + remove` is **not** an atomic batch.
- If equal elements or duplicate IDs exist in the queue, separate removal and checking can suffer identity races.
- Never use an iterator to ensure **a job is claimed by only one worker**. To claim the head element, use `poll()` or `take()`.

### 4.1. Do Not Remove Processed Elements via `for-each`

```java
for (Job job : queue) {
    process(job);
    queue.remove(job);
}
```

This is an illustrative anti-pattern with application-defined `Job` and `process`. During iteration, another consumer may already have taken or removed that job, the queue might contain equal values, producers can add new jobs, and iteration does not represent a claimed work list.

**Better worker-processing pattern:**

```java
Job job;
while ((job = queue.poll()) != null) {
    process(job);
}
```

This sketches a single drain pass at the current moment. `poll` **claims by removing** one head item for the caller instead of merely inspecting via iterator. Still, if producers keep adding after `poll` returns `null`, this loop does **not** mean the queue will stay empty or the service shut down. For long-lived consumers, use blocking `take()` with a shutdown protocol.

### 4.2. Dequeuing Does Not Guarantee Business Exactly-Once

`poll`/`take` ensures **one caller receives the element on that removal** per queue contract, yet the caller can crash before `process(job)` completes. If work cannot be lost, add retries/acks/durable storage or a separate stateful claim protocol.

Avoid saying "`poll` is atomic so the entire business operation is atomic." Atomic queue removal does not encompass databases, network calls, or business transactions.

## 5. Why Are Multi-Step Operations Not Atomic?

**Thread-safe per operation** does not automatically extend to a code block spanning multiple calls.

Consider:

```java
if (queue.size() < 1) {
    queue.offer(job);
}
```

`size()` is one operation; `offer(job)` is another. Between those two calls, another thread can change the queue. The two statements do not execute under a shared transaction.

### 5.1. `size → offer` Timeline Exceeding the Limit

```text
Business limit: at most 1 element.
Initial queue: []

Thread A                       Thread B
--------                       --------
size() -> 0
                               size() -> 0
0 < 1, condition true          0 < 1, condition true
offer(A)                       offer(B)

Queue after both calls: [A, B]
size() = 2  > limit 1
```

Both `offer` calls are **valid and thread-safe** on `ConcurrentLinkedQueue`, yet the composite logic **fails to enforce the limit**.

Worse, on `ConcurrentLinkedQueue` and `LinkedTransferQueue`, `size()` can require an **O(n)** traversal and be inaccurate while the queue changes during counting. Hence `size() < LIMIT` is not just racy between read and write, it is also an unsuitable metric for correctness conditions.

### 5.2. Solution: Bounded Queues Enforce Capacity Inside `offer`

```java
import java.util.concurrent.ArrayBlockingQueue;

ArrayBlockingQueue<String> bounded = new ArrayBlockingQueue<>(1);

boolean first = bounded.offer("A");
boolean second = bounded.offer("B");
```

In the sequential example, results are:

```text
first  = true
second = false
```

With multiple concurrent producers, `ArrayBlockingQueue` still enforces capacity inside `offer` itself: if capacity 1 is empty and no consumer runs, only one producer can succeed. You **do not need and should not** read `size` beforehand to decide whether to insert.

With a bounded waiting policy:

```java
boolean accepted = bounded.offer(
        job, 250, TimeUnit.MILLISECONDS);
```

This snippet belongs in a method handling `InterruptedException`; `job` must match the queue type and be initialized, with `TimeUnit` imported. Timed `offer` waits for **free space**, unlike `TransferQueue.tryTransfer` which waits for **direct consumer receipt**.

### 5.3. For Unbounded Queues, Use a Quota/Permit if Necessary

If you must use `ConcurrentLinkedQueue` and want to cap element counts via permits, place a `Semaphore` ahead of enqueuing. This is not a trivial drop-in replacement for `ArrayBlockingQueue`: the application must **release the permit exactly once** when the item leaves the queue and handle exceptions, shutdown, and retries.

Sketch:

```java
if (permits.tryAcquire()) {
    boolean stored = queue.offer(job);
    if (!stored) {
        permits.release();
    }
} else {
    onCapacityReached(job);
}
```

This is **illustrative code**, not standalone: `permits`, `queue`, `job`, and `onCapacityReached` are application-defined. `ConcurrentLinkedQueue.offer` normally succeeds for valid elements, yet releasing in the failure branch demonstrates cleanup discipline. In production, if `offer` throws an unchecked exception, release the permit; when a consumer removes the item, release exactly once; when retrying a job, avoid acquiring duplicate permits.

If no special queue behavior is needed, **`ArrayBlockingQueue` / bounded `LinkedBlockingQueue` is simpler** for enforcing capacity.

### 5.4. Do Not Use `queue.size()` as a Business Event Counter

If you need counts of accepted/completed jobs, update dedicated metrics at **state transitions** with proper logic rather than inferring processed counts from queue size. `LongAdder` suits high-concurrency **statistical metrics**, though updating a `LongAdder` alongside a separate queue call **does not combine two operations into a transaction**.

## 6. Check-Then-Act: `peek → poll` Can Return Two Different Elements

`peek()` merely **observes** the head without removing it. `poll()` retrieves and removes a head **at a later instant**. If another thread takes the original head in between, getting different elements is completely valid.

Timeline example:

```text
Initial queue: [A]

Thread 1                         Thread 2
--------                         --------
peek() -> A
                                 poll() -> A
                                 offer(B)
poll() -> B

Thread 1 observed A yet actually retrieved B.
```

**Wrong:**

```java
String observed = queue.peek();
if (observed != null) {
    String claimed = queue.poll();
    useAsIfSame(observed, claimed);
}
```

This snippet illustrates code with an application-defined `useAsIfSame`. There is no atomic guarantee that `observed == claimed`; `claimed` could even be `null`.

**Right when you want to claim and work with the exact element:**

```java
String claimed = queue.poll();
if (claimed != null) {
    process(claimed);
}
```

This is illustrative code; act on **the value `poll` actually returns**, never on a prior `peek`.

### 6.1. One Element Is Never Handed Twice to Two Concurrent `poll` Calls

On a `ConcurrentLinkedQueue` holding one element `42`, when two consumers concurrently call `poll`:

- One call can receive `42`.
- The other call can receive `null` if no producer adds another element.
- Both cannot claim **the same node** `42` via `poll` as two successes.

**This does not guarantee which consumer wins**, nor does it guarantee end-to-end business processing happens once.

### 6.2. When the Goal Is "Check State Then Remove"

A block like:

```java
if (queue.contains(job)) {
    queue.remove(job);
}
```

also suffers from a check-then-act race. For a specific value, `queue.remove(job)` is a single call returning a boolean: call it directly, though it **still does not solve** complex business conditions or atomic compare-and-delete against external state.

If you must atomically "remove only while job is still `PENDING`" and update a map/DB, place that logic in a structure with matching atomic primitives (e.g., `ConcurrentHashMap.computeIfPresent` for **one map key**) or a storage-layer transaction. Queues do not commit across resources.

## 7. Iterators and Bulk Operations: Beware of Imaginary Snapshots

Java provides convenient methods:

```java
queue.forEach(this::inspect);
queue.removeIf(this::expired);
queue.addAll(batch);
Object[] copied = queue.toArray();
```

This is a **non-standalone sketch**, with `this::inspect`, `this::expired`, and `batch` defined by the application.

Per the Javadocs of `ConcurrentLinkedQueue` and `LinkedTransferQueue`, bulk operations that **add, remove, or examine multiple elements**—such as `addAll`, `removeIf`, and `forEach`—**are not guaranteed to be atomic with respect to other concurrent operations**.

### 7.1. `addAll` Does Not Publish a Batch as a Transaction

If thread A calls `queue.addAll(List.of(A, B, C))` while thread B traverses with `forEach`, B can observe a **subset** of the new items rather than all of A/B/C together.

If downstream logic requires "see the whole batch or nothing," `addAll` on a concurrent queue cannot replace a transaction. Package **the entire batch into one immutable object** and call `offer(batch)`, or use a separate commit phase.

### 7.2. `removeIf` Does Not Guarantee the Whole Queue Is Cleaned at One Instant

`queue.removeIf(predicate)` can be handy for best-effort cleanup, but if producers keep inserting items matching the predicate, there is no guarantee that once the method returns **no matching item remains**.

For example, a new task can be inserted **right after** the iterator passed that spot. `removeIf` returning does not prove the predicate is false across all currently queued items at one instant.

For correctness, validate each job **when a consumer claims it**—such as checking its deadline/version/current state before execution—rather than expecting `removeIf` to act as a strict barrier.

### 7.3. `forEach` Is Also a Weakly Consistent Traversal

`forEach` on a concurrent queue does not lock writers to form a snapshot. It is reasonable for best-effort telemetry/debugging, not for an **exact end-of-day audit** while the queue is changing.

Avoid putting slow network/database side effects inside `forEach` and treating the result as a batch transaction. When inspection needs acks/rollback, separate data from the protocol explicitly.

### 7.4. Does `toArray` Create a Snapshot?

Once `toArray()` **has returned**, the array is a **separate** structure, so adding items to the queue **afterward** will not mutate the array. However, if other threads **modify the queue while `toArray` is running**, the result is still not guaranteed to be an **atomic point-in-time snapshot**.

Distinguish:

- **Static copy after the call completes:** true, array slots hold copies of references collected.
- **Linearizable snapshot of the whole queue amid concurrent mutations:** **not automatically guaranteed**.
- **Objects pointed to by array slots are immutable:** no; depends on the payload type.

If exact data is needed, coordinate writers/consumers to pause during capture, or use a state/version design.

### 7.5. Streams and Spliterators Do Not "Freeze" the Queue

On `ConcurrentLinkedQueue`, `spliterator()` is also **weakly consistent** and reports `CONCURRENT`, `ORDERED`, `NONNULL` per Javadoc.

This enables stream traversals alongside concurrent writers, yet **creates neither a transaction nor a full-queue snapshot**. `parallelStream()` does not magically make sums or counts atomic over a mutating queue.

When reports require exact figures, establish an event-time cutoff, committed data sources, and dedicated snapshot/aggregation workflows.

### 7.6. Priority Order Is Not Iterator Order

`PriorityBlockingQueue` enforces priority semantics when **retrieving elements** via `poll`/`take`, yet **its iterator guarantees no particular order**. To iterate in priority order over stable data, take an appropriate copy and sort with a comparator; if concurrent producers remain active, sampling is still not an atomic global snapshot.

Never infer from traversal order that workers will definitely process tasks in that order.

## 8. When to Use an Iterator vs. `poll`/`take`?

| Goal | Suitable API/design | Avoid |
| --- | --- | --- |
| Dashboard sampling pending work | Best-effort `iterator`/`forEach` | Calling it an exact snapshot while writers run |
| Approximate stats | Dedicated metrics; sampled iteration if error is acceptable | Counting via traversal and treating it as an invariant |
| Consumer actually claiming work | `poll()`/`take()` | Looping iterator and calling `process` as if claimed |
| Capping queue at N items | `ArrayBlockingQueue(N)`, bounded `LinkedBlockingQueue` | `if (size < N) offer` |
| Removing a specific element | `remove(x)`, inspect boolean | `contains(x)` then `remove(x)` treated as atomic |
| Checking and taking head | `poll()` and use returned value | `peek()` then `poll()` assumed equal |
| Submitting a batch as one unit | `offer(immutableBatch)` or higher-level transaction | `addAll` expecting all-or-nothing visibility |
| True point-in-time snapshot | Coordinate writers/consumers; bounded snapshot | Weak iterator running amid mutations |
| Removing expired items | Check deadline/version at claim time + auxiliary cleanup | `removeIf` as a barrier blocking all expired items |
| Business exactly-once processing | Message ID + durable claim/ack/idempotency | Believing atomic `poll` equals exactly-once processing |

### 8.1. Using `poll` in a Loop Is Only a Single Drain

```java
E item;
while ((item = queue.poll()) != null) {
    consume(item);
}
```

This is conceptual code requiring `E`, `queue`, and `consume` in Java scope. When `poll()` returns `null`, you know only that **at that call, no item was retrieved**. Producers can `offer` a new item immediately afterward.

For long-lived consumers, use `BlockingQueue.take()`/timed `poll()` governed by a shutdown policy—do not treat a single empty drain as system termination.

### 8.2. When You Need a Snapshot for Reporting

A possible design:

1. Coordinator stops admitting new work or switches producers to another queue.
2. Wait for active producers/consumers on the current batch to reach **quiescence**.
3. Copy queue contents or committed versioned state.
4. Publish an immutable snapshot to the reporting thread.
5. Resume producers/consumers.

Wrapping just the reader loop in `synchronized(queue)` **is insufficient** if other threads keep calling `queue.offer`/`poll` **without acquiring that same lock**. Concurrent queues manage synchronization internally rather than honoring arbitrary external application monitors as transactions.

### 8.3. You Don't Need to Pause the System for Every Dashboard

A dashboard needing only approximate status can use a weak iterator and approximate counters. The key is **documenting the semantics clearly**: "this is a best-effort observation," never treating it as an authoritative list for billing, auditing, or safety quotas.

## 9. Thread Safety and Memory Visibility

Java concurrent collections provide **memory consistency** guarantees. On `ConcurrentLinkedQueue`, a thread creates an object, initializes its fields, and places it in the queue; actions **prior to insertion** *happen-before* actions **subsequent to another thread accessing or removing** that element from the queue.

Example:

```java
record Job(long id, String description) {}

ConcurrentLinkedQueue<Job> pending = new ConcurrentLinkedQueue<>();
pending.offer(new Job(101L, "rebuild-index"));

Job received = pending.poll();
if (received != null) {
    System.out.println(received.description());
}
```

This illustrative snippet runs inside a Java 17 method. With no competing threads, output is:

```text
rebuild-index
```

**Notes:**

- `Job` as a `record` keeps this example payload immutable, simplifying ownership transfer between threads.
- Happens-before safely publishes the initialized object, yet if the producer mutates a mutable payload **after enqueuing**, synchronization is required for those mutations.
- A weak iterator can safely read an object under memory visibility, yet **the count of observed objects** is still not an atomic snapshot.
- If a message causes database side effects, queue memory visibility does not mean the database transaction committed.

### 9.1. Distinguish Three Levels of Guarantees

1. **Thread safety of a single queue operation:** methods are implemented so concurrent calls do not corrupt the data structure.
2. **Atomicity of multiple operations:** `size → offer`, `peek → poll`, and `iterate → remove` **do not automatically form a transaction**.
3. **Business correctness:** message content, acks, persistence, retries, and idempotency belong to application-layer protocols.

An API can satisfy level 1 without automatically providing level 2 or 3.

### 9.2. A Queue Is Not a Durable Audit Source

`ConcurrentLinkedQueue`/`LinkedTransferQueue` keep data **in JVM memory**. If the process crashes, prior iterator output creates no recoverable log or exactly-once guarantee.

For billing or event processing with durable SLAs, use durable stores, checkpoints/versions, and idempotent consumers—never weak iterators as proof "every job was processed."

## 10. Complete Java 17+ Program: Controlled Race Testing

Create **`WeakIteratorAndCompoundActionsDemo.java`**. The program runs independent checks:

1. `ConcurrentLinkedQueue<Integer>` populated with 0..99. Create an iterator and take the first element, **then** a worker removes 0..49 and offers 100..199. Traverse the remainder, verifying no `ConcurrentModificationException`, no out-of-domain values, and no duplicate IDs; **do not assert an exact iterator list**, as concurrent modifications vary observations. After the worker finishes, verify the final queue holds exactly 50..199.
2. Use `CyclicBarrier(2)` to force two producers **both to observe `size() < 1` on an empty queue** before calling `offer`. The final queue has **2 elements**, proving compound check-then-act fails to enforce capacity.
3. Repeat with `ArrayBlockingQueue(1)`; two producers call `offer` with no consumer: **only one succeeds**, and the queue holds exactly 1 item.
4. Use `CountDownLatch` to force one worker to `peek` `"A"`, another thread to `poll` `"A"` and `offer` `"B"`, and the first worker to `poll` and receive `"B"`. Zero scheduler guesswork.
5. Two consumers call `poll()` nearly simultaneously on a queue holding only `42`; one claims `42` and the other gets `null`.
6. Copy via `toArray` when the queue holds `"old"`; add `"new"` **after copying completes** and verify the returned array did not mutate.
7. With no concurrent writer, call `ConcurrentLinkedQueue.iterator().remove()` on the visited element and verify the new element remains.
8. Shut down the demo-owned executor and await termination.

**Results are deterministic at the invariant level.** The program does not measure how many items the iterator sees, which thread wins `offer`, or which consumer claims `42`: those details **cannot and need not be promised**. The test uses synchronization to enforce before/after checkpoints rather than relying on lucky interleavings.

### 10.1. Full Code: `WeakIteratorAndCompoundActionsDemo.java`

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ConcurrentLinkedQueue;

public final class WeakIteratorAndCompoundActionsDemo {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            ConcurrentLinkedQueue<Integer> queue = new ConcurrentLinkedQueue<>();
            for (int i = 0; i < 100; i++) queue.offer(i);
            Iterator<Integer> iterator = queue.iterator();
            Integer first = iterator.next();
            check(first == 0, "unexpected first entry");
            Future<?> changing = pool.submit(() -> {
                for (int i = 0; i < 50; i++) {
                    check(queue.remove(i), "initial element missing");
                }
                for (int i = 100; i < 200; i++) queue.offer(i);
            });
            changing.get(5, TimeUnit.SECONDS);

            Set<Integer> visited = new HashSet<>();
            visited.add(first);
            while (iterator.hasNext()) {
                Integer item = iterator.next();
                check(item >= 0 && item < 200,
                        "unexpected item value");
                check(visited.add(item),
                        "duplicate item in iterator");
            }
            check(queue.size() == 150, "final queue size");
            for (int i = 0; i < 50; i++) {
                check(!queue.contains(i), "removed item remained");
            }
            for (int i = 50; i < 200; i++) {
                check(queue.contains(i), "expected item missing");
            }
            System.out.println("weak iterator during writes = PASS");
            System.out.println("final queue state = PASS");

            ConcurrentLinkedQueue<Integer> race = new ConcurrentLinkedQueue<>();
            CyclicBarrier checkBarrier = new CyclicBarrier(2);
            Future<?> addOne = pool.submit(() -> {
                if (race.size() < 1) {
                    checkBarrier.await(5, TimeUnit.SECONDS);
                    race.offer(1);
                }
                return null;
            });
            Future<?> addTwo = pool.submit(() -> {
                if (race.size() < 1) {
                    checkBarrier.await(5, TimeUnit.SECONDS);
                    race.offer(2);
                }
                return null;
            });
            addOne.get(5, TimeUnit.SECONDS);
            addTwo.get(5, TimeUnit.SECONDS);
            check(race.size() == 2, "size check race not observed");
            System.out.println(
                    "size-check then offer exceeded limit = true");

            ArrayBlockingQueue<Integer> bounded = new ArrayBlockingQueue<>(1);
            CyclicBarrier offerBarrier = new CyclicBarrier(2);
            Future<Boolean> offerOne = pool.submit(() -> {
                offerBarrier.await(5, TimeUnit.SECONDS);
                return bounded.offer(1);
            });
            Future<Boolean> offerTwo = pool.submit(() -> {
                offerBarrier.await(5, TimeUnit.SECONDS);
                return bounded.offer(2);
            });
            boolean one = offerOne.get(5, TimeUnit.SECONDS);
            boolean two = offerTwo.get(5, TimeUnit.SECONDS);
            check(one != two && bounded.size() == 1,
                    "bounded offer must allow one");
            System.out.println(
                    "bounded queue enforced capacity = true");

            ConcurrentLinkedQueue<String> checkThenAct =
                    new ConcurrentLinkedQueue<>();
            checkThenAct.offer("A");
            CountDownLatch peekComplete = new CountDownLatch(1);
            CountDownLatch allowPoll = new CountDownLatch(1);
            Future<String> observer = pool.submit(() -> {
                String peeked = checkThenAct.peek();
                peekComplete.countDown();
                check(allowPoll.await(5, TimeUnit.SECONDS),
                        "poll release");
                return peeked + "->" + checkThenAct.poll();
            });
            check(peekComplete.await(5, TimeUnit.SECONDS),
                    "observer did not peek");
            check("A".equals(checkThenAct.poll()),
                    "other consumer");
            checkThenAct.offer("B");
            allowPoll.countDown();
            check("A->B".equals(observer.get(5, TimeUnit.SECONDS)),
                    "peek and poll should be independent operations");
            System.out.println(
                    "peek and later poll can differ = true");

            ConcurrentLinkedQueue<Integer> single =
                    new ConcurrentLinkedQueue<>();
            single.offer(42);
            CyclicBarrier consumers = new CyclicBarrier(2);
            Future<Integer> popA = pool.submit(() -> {
                consumers.await(5, TimeUnit.SECONDS);
                return single.poll();
            });
            Future<Integer> popB = pool.submit(() -> {
                consumers.await(5, TimeUnit.SECONDS);
                return single.poll();
            });
            Integer a = popA.get(5, TimeUnit.SECONDS);
            Integer b = popB.get(5, TimeUnit.SECONDS);
            check((a == null && Integer.valueOf(42).equals(b))
                    || (b == null && Integer.valueOf(42).equals(a)),
                    "poll must claim the item once");
            System.out.println(
                    "atomic poll gives one winner = true");

            ConcurrentLinkedQueue<String> copySource =
                    new ConcurrentLinkedQueue<>();
            copySource.offer("old");
            Object[] stableCopy = copySource.toArray();
            copySource.offer("new");
            check(Arrays.equals(stableCopy, new Object[] {"old"}),
                    "copy should not change after return");
            System.out.println(
                    "completed array copy independent = true");

            Iterator<String> removable = copySource.iterator();
            check("old".equals(removable.next()), "iterator first");
            removable.remove();
            check(!copySource.contains("old")
                            && copySource.contains("new"),
                    "iterator.remove should remove last visited element");
            System.out.println("iterator.remove supported = true");
            System.out.println("checks = PASS");
        } finally {
            pool.shutdownNow();
            check(pool.awaitTermination(5, TimeUnit.SECONDS),
                    "pool did not terminate");
        }
        System.out.println("pool terminated = true");
    }
}
```

### 10.2. Compile and Run Commands

Save the file matching the class name and run on JDK 17+:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 WeakIteratorAndCompoundActionsDemo.java
java WeakIteratorAndCompoundActionsDemo
```

**Exact stdout from an actual run on JDK 17:**

```text
weak iterator during writes = PASS
final queue state = PASS
size-check then offer exceeded limit = true
bounded queue enforced capacity = true
peek and later poll can differ = true
atomic poll gives one winner = true
completed array copy independent = true
iterator.remove supported = true
checks = PASS
pool terminated = true
```

Compiled cleanly with zero warnings using `-Xlint:all -Werror` and executed successfully. `Future.get(5, TimeUnit.SECONDS)`/`CyclicBarrier.await` calls use deadlines so tests detect stalled workers. If an overloaded machine fails to spawn threads, the test fails due to the environment; never secretly treat that as a PASS.

### 10.3. Why Doesn't the Iterator Test Assert the Traversed List?

Iteration starts when the queue holds `0..99`, with concurrent changes occurring. The program asserts only:

- The first element before mutation is `0`, per queue FIFO with no writers yet.
- Every traversed value falls within the test's domain.
- No duplicate ID appears during the test's traversal.
- No `ConcurrentModificationException` is thrown.
- After the mutator finishes, the queue **actually** holds `50..199` (150 elements).

Demanding that the iterator return exactly `0..99` or `50..199` would couple the test to a scheduling accident instead of the weak-consistency contract. The lesson is **assert the contract**, not one run's incidental output.

### 10.4. Why Does `CyclicBarrier` Prove the Race?

Both producers execute:

```java
if (race.size() < 1) {
    checkBarrier.await(5, TimeUnit.SECONDS);
    race.offer(value);
}
```

This snippet comes from the complete program with `race`, `checkBarrier`, and `value` in scope. The barrier forces **both threads past `size() < 1`** before either is allowed to call `offer`. Without a consumer, the queue reliably receives both items. This tests the **race in the composed logic**, not a bug in `ConcurrentLinkedQueue`.

### 10.5. Why Does `ArrayBlockingQueue(1)` Solve It?

Both producers can call `bounded.offer` concurrently, yet capacity 1 is enforced inside **the insert operation itself**. One call gets `true`, the other gets `false`; the application must **handle `false`** (backpressure, retry, or reject) per policy.

No prior `size() == 0` check is needed. This moves the invariant into the proper synchronization primitive.

### 10.6. Why Do `peek` and `poll` Yield Different Results?

The test uses latches to enforce ordering: observer peeks `"A"`, main polls `"A"` and offers `"B"`, then observer is allowed to `poll`. Thus `"A->B"` is **intentionally** produced to show the two methods do not form a transaction. Never use `peek` to guarantee which item will be claimed.

### 10.7. Why Does `poll` Have Only One Winner?

When the queue holds only `42` and no producer adds more, two concurrent `poll` calls cannot both return that same node `42`. The test asserts only "one returns 42, one returns null," **not whether consumer A or B wins**. That is the exact contract of single-operation removal.

### 10.8. Why Is `toArray` Considered a Copy Yet Not a Concurrent Snapshot?

In the test, `toArray` finishes **before** main calls `offer("new")`, so the unchanged array is expected. The test does **not** claim that if a writer modifies the queue **while `toArray` runs**, the resulting array is an atomic point-in-time snapshot.

This is the exact boundary to remember for production reporting.

### 10.9. Why Is `iterator.remove` Tested Without Concurrent Writers?

The goal is verifying that **the iterator API supports `remove`**, without misleading readers into thinking iterator removal is atomic with other deleting/inserting threads. With active writers, target existence and identity may vary; business requirements need stronger protocols.

## 11. Proper Testing and Observation Techniques

### 11.1. Never Use `Thread.sleep` to "Prove" a Race

Writing:

```java
Thread.sleep(10);
queue.offer(item);
```

does not guarantee two threads interleave as intended. Scheduler/JIT/GC/CPU timings differ between CI and laptops. `Thread.sleep` may help introduce a pause inside a **timed poll test**, not create explicit happens-before checkpoints.

Use `CountDownLatch`, `CyclicBarrier`, `Phaser`, or other synchronization primitives to enforce verifiable ordering. Furthermore, **test outcomes must never depend on which thread wins**, unless order itself was coordinated.

### 11.2. Additional Stress Testing

A multi-producer/multi-consumer stress run can track:

- Total message IDs successfully `offer`ed by producers.
- Total IDs `poll`/`take`n by consumers.
- Duplicate, missing, corrupted, or reprocessed IDs.
- At shutdown, remaining pending messages and in-flight messages.
- p95/p99 claim latency, queue throughput, producer/consumer imbalance.
- Number of `offer` calls rejected by capacity.
- Discrepancies from best-effort snapshots are **not** evidence of lost messages.

Use unique IDs and thread-safe result sets to verify **claimed** data, rather than judging correctness from a monitoring iterator during a stress run.

### 11.3. Avoid Overly Strong Assertions on Weak Iterators

A broken test:

```java
Iterator<Job> it = queue.iterator();
// Afterward, a producer adds 100 jobs.
assertCountExactly100(it); // Wrong if requiring iterator to see all new jobs.
```

This is a non-standalone sketch. Because an iterator may miss concurrent updates, asserting an exact count turns a correct application into a flaky test.

A valid test focuses on **no corruption/CME**, all values within the domain, and invariants explicitly guaranteed by the Javadoc. If an exact snapshot is needed, **change the system synchronization and test design**, rather than forcing the iterator to provide unpromised guarantees.

## 12. Common Mistakes

| Mistake | Real issue | Fix |
| --- | --- | --- |
| "Concurrent queue iterators are snapshots" | Weakly consistent is not a snapshot | Use only best-effort or build coordinated snapshots |
| "Iterators always see all newly added elements" | Concurrent additions may be missed | Never use for exact counting |
| "No `ConcurrentModificationException` means atomic" | Refers only to traversal contract | Separate traversal from transactions |
| "Iterating and processing claims the job" | Iterators only observe | Use `poll`/`take` |
| "A `for-each` loop lists every pending job at 12:00" | Concurrent mutations exist | Quiescence, epoch/version, durable snapshot |
| "`queue.size()` is constant-time" | CLQ/LTQ `size` can be O(n) | Avoid on hot paths |
| "`size() < N` then `offer` enforces N" | Check-then-act race | Bounded queue or atomic quota |
| "`isEmpty()` is true so `poll` is guaranteed null" | Producers can insert between calls | Rely on `poll` result |
| "`peek` then `poll` gets the same item" | Another consumer can take it first | Poll directly and use return value |
| "`contains` then `remove` is atomic compare-and-delete" | Two separate operations | Call `remove` directly or use suitable state primitive |
| "`removeIf` sweeps every expired item at one instant" | Bulk operation not atomic with writers | Validate at claim time + auxiliary cleanup |
| "`addAll` submits a batch all-or-nothing" | Readers may see a partial batch | Wrap batch in one object or transaction |
| "`toArray` is always an atomic snapshot with writers" | Copy does not mean linearizability | Coordinate writers and snapshot |
| "`forEach` is safe so it can drive billing directly" | No fixed membership set | Separate audit source |
| "`iterator.remove` is unsupported because concurrent" | CLQ/LTQ support it | Use when semantics suffice, not for business claims |
| "Queue item count equals unfinished tasks" | Polled items may still be processing | Track in-flight + pending |
| "Atomic `poll` means exactly-once processing" | Consumer can crash after `poll` | Ack/idempotency/durability |
| "Thread-safe queue makes mutable payloads safe" | Objects still have data races | Immutable DTOs/ownership |
| "`ArrayBlockingQueue` still needs a `size` check before `offer`" | Capacity enforced by `offer` | Call `offer` and handle boolean |
| "`SynchronousQueue` holds backlog to iterate" | Zero-capacity handoff | Never use as a pending list |
| "`PriorityBlockingQueue` iterator yields priority order" | Iterator is not priority-ordered | Coordinated `poll`/drain, or sort snapshot |
| "`synchronized(queue)` on the reader alone is enough" | Writers do not hold that lock | Share one lock across all sides or redesign |
| "Once-per-second snapshots prove zero job loss" | Items can pass between samples | Counters/ack logs at state transitions |
| "No CME means business data wasn't mutated" | CME covers only structural traversal | Synchronize payloads separately |
| "`parallelStream` freezes the queue" | Spliterator remains weakly consistent | Never use for exact audits |
| "No need to stop producers when shutting down workers" | Late jobs can arrive after drain | Lifecycle/stopping gate |
| "A passing stress test proves every interleaving works" | Stress runs do not cover all schedules | Combine with deterministic race tests |
| "Ignoring `offer` returning false on bounded queues" | Jobs may be rejected | Responsible retry/reject/fallback |

## 13. Self-Practice Exercises With Answers

### Exercise 1 — Definition

`ConcurrentLinkedQueue`'s iterator is called **weakly consistent**. Does that mean it returns a snapshot at creation time?

**Answer:** No. It may reflect partial updates during traversal, does not lock writers, and does not throw `ConcurrentModificationException` on concurrent structural changes.

### Exercise 2 — Newly Added Items

An iterator is created before a producer adds 20 elements. Is the iterator guaranteed to return all 20 new elements?

**Answer:** No. New additions may or may not be observed depending on traversal progress and implementation. Exact counts require state coordination.

### Exercise 3 — `ConcurrentModificationException`

A CLQ iterator traverses while another thread continuously calls `offer`/`poll`. Does the absence of CME prove the queue was immutable?

**Answer:** No. That is weak iteration contract behavior, not proof that no writes occurred.

### Exercise 4 — Fail-Fast vs. Weak

Where do `ArrayList.iterator` and `ConcurrentLinkedQueue.iterator` primarily differ?

**Answer:** `ArrayList`'s iterator fails-fast on a best-effort basis upon improper structural edits; CLQ's iterator is weakly consistent and proceeds while the queue is concurrently modified. Neither is a point-in-time snapshot under concurrent writers.

### Exercise 5 — Check-Then-Act

Two producers both execute `if (queue.size() < 1) queue.offer(job)` on an empty CLQ. Can the queue end up with 2 elements?

**Answer:** Yes. Both can read size 0 and both offer. They are two separate non-transactional operations.

### Exercise 6 — Real Capacity

To allow at most one pending item in the queue, which structure enforces it more cleanly than checking `size`?

**Answer:** `ArrayBlockingQueue<>(1)` or `LinkedBlockingQueue<>(1)`, calling `offer` and handling true/false. Capacity is enforced inside the insert itself.

### Exercise 7 — `peek`/`poll`

Worker A sees `peek() == "A"`. Worker B polls `"A"` and offers `"B"`. Worker A calls `poll`. Can it receive `"B"`?

**Answer:** Yes. `peek` does not reserve the item for the caller; `poll` is a later operation.

### Exercise 8 — Claiming Work

Should jobs be processed via a `for-each` loop over CLQ or a `poll` loop?

**Answer:** To have each consumer **claim/remove** an element for processing, use `poll` or `take` on a blocking queue. Iterators suit best-effort observation.

### Exercise 9 — `removeIf`

A producer continues adding expired jobs while another thread calls `removeIf(Job::expired)`. Once `removeIf` returns, are zero expired jobs guaranteed in the queue?

**Answer:** No. It is a bulk operation not guaranteed atomic with concurrent updates; producers can add during or after the sweep.

### Exercise 10 — `addAll`

A producer calls `addAll(List.of(A, B, C))`. Can a running iterator observe only `A` and `B`?

**Answer:** Possibly, because `addAll` does not guarantee all-or-nothing visibility under concurrent traversal. If batches must be business-atomic, send the batch as one message or use a transaction.

### Exercise 11 — `size` Complexity

Why avoid calling `ConcurrentLinkedQueue.size()` on every request to check a quota?

**Answer:** `size` traverses in O(n), can be inaccurate under concurrent edits, and check+offer is non-atomic. Use a bounded queue or synchronized quota instead.

### Exercise 12 — `toArray`

`Object[] copy = queue.toArray()`; after the method returns, a new item is added to the queue. Does the `copy` array automatically gain the new item?

**Answer:** No. The separate array stays stable for the copied elements. However, if the queue changes **while** `toArray` runs, do not treat it as an atomic point-in-time snapshot.

### Exercise 13 — `Iterator.remove`

Is `ConcurrentLinkedQueue.iterator().remove()` supported, and is it an exactly-once job claim protocol?

**Answer:** Optional `iterator.remove` is supported, yet it is **not** a business/claim transaction across workers. To claim jobs, use `poll`/`take` and separate ack state.

### Exercise 14 — Priority

Does `PriorityBlockingQueue.iterator()` return elements in priority order?

**Answer:** Not guaranteed. Priority semantics apply to removal operations, not the iterator.

### Exercise 15 — Exact Snapshot

To audit backlog at period close, should you use a weak iterator while producers keep writing continuously?

**Answer:** No. Use a coordinated snapshot/quiescence, versioned state, or a durable log with clear boundaries.

### Exercise 16 — Memory Visibility

A producer builds an immutable `Job` and calls `offer`; a consumer receives it via `poll`. What ensures visibility?

**Answer:** Memory consistency / happens-before of concurrent collections for actions prior to publication and subsequent to access/removal in another thread. It does not make a mutable object thread-safe if mutated after publication.

### Exercise 17 — Exactly Once

Two consumers call `poll` on the same node `42`; can both receive `42` from that same node? Does this guarantee exactly-once business processing?

**Answer:** Both cannot claim the same node via `poll`; however, processing can crash or retry. Atomic claim differs from exactly-once processing.

### Exercise 18 — No Items

`poll()` returns `null`. Can the service assume it will never receive another item?

**Answer:** No. Producers can offer immediately afterward; a shutdown protocol must confirm work submission has stopped.

### Exercise 19 — External Synchronization

A reader wraps `toArray` in `synchronized(queue)`, while writers do not use `synchronized(queue)`. Is the snapshot atomic?

**Answer:** No. Writers are not respecting that external lock. All sides must use the same protocol or change the architecture.

### Exercise 20 — Bounded `offer`

Two threads concurrently call `offer` on an empty `ArrayBlockingQueue(1)` with no consumer. Can both return `true`?

**Answer:** No. Capacity is enforced per call; only one gets `true` and the other `false`. Which thread wins is non-deterministic.

### Exercise 21 — Monitoring

A dashboard counts 90 jobs via a weak iterator while the system accepted 100 jobs. Does that prove the queue lost 10 jobs?

**Answer:** No. Some jobs may have been taken, added, or removed during traversal. To verify, reconcile accepted, claimed, processed, rejected, and in-flight counts via dedicated tracking.

### Exercise 22 — Bulk Operations

`queue.forEach` reads elements while another thread calls `addAll` with a batch. Must it see either all or none of the batch?

**Answer:** No. Per Javadoc, bulk operations are not guaranteed atomic with concurrent operations; a partial batch may be observed.

### Exercise 23 — Mutable Payload

An offered `Job` has two mutable fields continuously edited by the producer; an iterator reads both fields. Are both values guaranteed to be from the same version?

**Answer:** No. You need an immutable snapshot, a lock, or a suitable version/atomic protocol on the payload itself.

### Exercise 24 — Testing Races

Why is testing `size < 1` with `CyclicBarrier` better than calling `Thread.sleep` and hoping two threads read size 0 together?

**Answer:** The barrier deterministically forces "both pass the check before either offers," letting you observe the race reliably without relying on lucky sleep timing.

## 14. Application Checklist

- [ ] Identify the specific queue implementation and its iterator contract.
- [ ] Never treat a weakly consistent iterator as an immutable snapshot.
- [ ] Never rely on an iterator for exact counting/auditing under concurrent writers.
- [ ] Never expect an iterator to definitely see every element added after creation.
- [ ] Never use `ConcurrentModificationException` as a synchronization mechanism.
- [ ] Separate queue thread-safety from payload thread-safety.
- [ ] Keep messages immutable or enforce clear ownership transfer rules.
- [ ] Use `poll`/`take` for consumer job claiming rather than `for-each` processing loops.
- [ ] Distinguish atomic claims from exactly-once business processing.
- [ ] Never use `size < N` then `offer` to enforce capacity.
- [ ] Remember CLQ and LTQ `size()` is O(n) and not a transactional count.
- [ ] Use a bounded queue when pending element counts must be enforced.
- [ ] Handle `offer` returning `false` instead of losing work.
- [ ] Never treat `peek` as reserving an item for a subsequent `poll`.
- [ ] When removing by value, check `remove`'s boolean result rather than treating `contains + remove` as atomic.
- [ ] Never treat `addAll`/`removeIf`/`forEach` as queue-wide transactions.
- [ ] Never use `parallelStream` on a weak spliterator to build an exact snapshot.
- [ ] Understand `toArray` returns an independent copy once finished, yet may not reflect a single instant during concurrent edits.
- [ ] Use the same synchronization protocol across all writers/consumers when capturing exact state.
- [ ] Never hold a shared lock across slow network/database calls causing stalls.
- [ ] Never assume an empty queue means the system has stopped.
- [ ] Maintain shutdown signals, no-more-work boundaries, and pending/in-flight accounting.
- [ ] Test with barriers/latches and deadlines instead of sleeps alone.
- [ ] Assert invariants rather than which thread wins.
- [ ] On priority queues, never assume the iterator yields a sorted list.
- [ ] Use current Java APIs; complete examples verified on JDK 17.

## 15. Official Java Documentation

- [Java SE 17 — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): weakly consistent iterator, `Iterator.remove`, O(n) `size`, bulk-operation caveats, and memory consistency.
- [Java SE 17 — LinkedTransferQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedTransferQueue.html): weakly consistent iterator, handoff, O(n) `size`, and bulk operations.
- [Java SE 17 — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): iterator, blocking FIFO, and capacity.
- [Java SE 17 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded queue and `offer/put/take`.
- [Java SE 17 — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority on `take`/`poll`, no guaranteed iterator order.
- [Java SE 17 — BlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): differences between `offer`, `put`, `poll`, and `take`.
- [Java SE 17 — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): contrasting **snapshot iterator** example, not an equivalent queue.
- [Java SE 17 — CyclicBarrier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): coordination tool for deterministic race tests.

## 16. Summary

**Weakly consistent** iterators on concurrent queues like `ConcurrentLinkedQueue` permit safe traversal alongside `offer`/`poll` without throwing `ConcurrentModificationException` due to structural edits. However, they are **not atomic snapshots** and should not be used to verify exact backlogs, full work completion, or audit concurrently mutated message batches.

At the same time, individual `size`, `offer`, `peek`, `poll`, `contains`, and `remove` calls being thread-safe **does not make a sequence of two or three calls atomic**. `size() < LIMIT` followed by `offer` can exceed the cap; `peek` followed by `poll` can see two different items; `addAll`/`removeIf`/`forEach` are not queue-wide transactions.

To **claim** an item, use `poll`/`take` and act on its return value. To enforce **real capacity**, use a bounded queue or synchronized quota. To obtain an **exact snapshot**, coordinate writers/consumers or use versioned/durable state. To achieve **exactly-once business processing**, build dedicated idempotency, acknowledgment, and persistence protocols. These core principles of concurrent programming **remain fully applicable in modern Java**, without relying on legacy APIs.