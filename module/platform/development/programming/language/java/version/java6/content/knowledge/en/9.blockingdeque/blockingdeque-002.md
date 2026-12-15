# Capacity-Bounded LinkedBlockingDeque

## 1. Why does a concurrent deque need a bound?

`LinkedBlockingDeque<E>` is a double-ended queue that supports multiple threads adding/removing elements and provides waiting operations when an operation cannot proceed immediately.

If the work producer is faster than the processor, the number of pending work items can grow continuously. Setting a capacity bound helps the application control the number of **elements residing in the deque**, and then choose how to react when space runs out:

- Do not wait and report that the element could not be accepted.
- Wait until space becomes available.
- Wait for a time limit and then report failure.
- Treat being full as an error state and throw an exception.

Capacity bounding is part of a backpressure mechanism: the rate of accepting new work must be tied to the ability to free space. It does not by itself make the processor faster.

This remains a current API; see [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

## 2. Creating a fixed-capacity deque

```java
BlockingDeque<String> jobs = new LinkedBlockingDeque<>(100);
```

This snippet creates a deque holding at most 100 elements at a time.

- The `capacity` parameter must be greater than 0.
- Capacity is a fixed limit of the object, not an "initial capacity that automatically grows."
- Both ends share a single limit; it is not 100 elements per end.
- `null` elements are not accepted.
- `clear()` removes data but does not change the configured limit.

The no-argument constructor uses `Integer.MAX_VALUE`. That is a very large limit, not a memory-protection policy suitable for every application.

The constructor taking a collection also uses a capacity of `Integer.MAX_VALUE`; it does not turn the input collection's size into a small limit. If you want an explicit bound, create the deque with the capacity constructor and populate it according to your chosen rule. See [LinkedBlockingDeque constructors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

The class uses linked nodes allocated on insertion. Setting a capacity does not preallocate memory for `capacity` job objects.

## 3. Choosing methods by how fullness is handled

Both ends have corresponding method families:

| When adding while deque is full | Front end | Back end |
| --- | --- | --- |
| Throw `IllegalStateException` | `addFirst(e)` | `addLast(e)` |
| Return `false`, without waiting for space | `offerFirst(e)` | `offerLast(e)` |
| Wait for space | `putFirst(e)` | `putLast(e)` |
| Wait for space with a timeout | `offerFirst(e, t, unit)` | `offerLast(e, t, unit)` |

`putFirst`/`putLast` and the timed overloads can throw `InterruptedException`. When the wait timeout expires without inserting, a timed `offer` returns `false`.

This is a difference in **waiting policy for free space**. You should not describe `offer` as "never blocks" and infer that it has no internal contention whatsoever. See the [BlockingDeque contract table](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

Removal also has corresponding options: `remove` throws an exception if empty, `poll` returns `null`, `take` waits for an element, and timed `poll` waits up to a timeout. In this article, they are primarily used to free space for the inserting side.

## 4. Complete example runnable on Java 17+

The program tests the full state deterministically, then uses one producer and one consumer to transfer three jobs through a capacity-2 deque.

File `BoundedDequeDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;

public class BoundedDequeDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(2);
        deque.addLast("A");
        deque.addLast("B");
        System.out.println("full=" + deque);
        System.out.println("remaining when full=" + deque.remainingCapacity());
        System.out.println("offerFirst when full=" + deque.offerFirst("C"));

        try {
            deque.addLast("C");
            throw new AssertionError("addLast should fail when full");
        } catch (IllegalStateException expected) {
            System.out.println("addLast when full=IllegalStateException");
        }

        System.out.println("timed offer when full="
                + deque.offerLast("C", 20, TimeUnit.MILLISECONDS));
        System.out.println("removeFirst=" + deque.removeFirst());
        System.out.println("offerFirst after removal=" + deque.offerFirst("C"));
        System.out.println("after replacement=" + deque);
        deque.clear();
        System.out.println("remaining after clear=" + deque.remainingCapacity());

        List<String> consumed = new ArrayList<>();
        Thread consumer = new Thread(() -> {
            try {
                for (int i = 0; i < 3; i++) {
                    consumed.add(deque.takeFirst());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();
        deque.putLast("job-1");
        deque.putLast("job-2");
        deque.putLast("job-3");
        consumer.join();

        if (!consumed.equals(List.of("job-1", "job-2", "job-3"))) {
            throw new AssertionError("Unexpected consumed order");
        }
        System.out.println("consumed=" + consumed);
        System.out.println("final size=" + deque.size());
        System.out.println("final remaining=" + deque.remainingCapacity());

        try {
            new LinkedBlockingDeque<String>(0);
            throw new AssertionError("capacity zero should fail");
        } catch (IllegalArgumentException expected) {
            System.out.println("capacity zero=IllegalArgumentException");
        }
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 BoundedDequeDemo.java
java BoundedDequeDemo
```

Exact output:

```text
full=[A, B]
remaining when full=0
offerFirst when full=false
addLast when full=IllegalStateException
timed offer when full=false
removeFirst=A
offerFirst after removal=true
after replacement=[C, B]
remaining after clear=2
consumed=[job-1, job-2, job-3]
final size=0
final remaining=2
capacity zero=IllegalArgumentException
```

## 5. What happens when full?

### Both ends do not have separate capacity pools

After adding `A` and `B` at the tail, capacity 2 is full. `offerFirst("C")` still fails even though it inserts at the other end.

Capacity applies to the entire deque. Inserting at the front or back only determines position in the sequence, not extra capacity.

### add and offer express failure differently

`addLast("C")` throws `IllegalStateException`; `offerFirst("C")` returns `false`. Do not ignore `false` and treat the job as accepted.

The program catches the expected exception type. If `add` does not throw when full, it actively throws `AssertionError` so the check fails.

### Timed offer does not evict old elements

During the fullness check there is no consumer thread. Since no one frees space, timed `offer` returns `false` after failing to insert within the timeout.

It does not drop `A` or `B` to make room for `C`. Capacity limits do not automatically choose an eviction policy for old or new work.

The 20-millisecond mark in the example is only the timeout requested from the API. Do not use stdout to infer that actual elapsed time is always exactly 20 milliseconds on every machine and schedule.

### Removing one element recreates free space

`removeFirst()` returns `A`, leaving `[B]`. `offerFirst("C")` then succeeds, resulting in `[C, B]`.

This example shows that double-ended ordering works independently of the capacity limit: once space exists, you can insert at whichever end is needed.

## 6. put and take coordinate through waiting

The second phase starts after `clear()`, with remaining capacity 2.

The main thread calls `putLast` for `job-1`, `job-2`, and `job-3`. The consumer thread calls `takeFirst` three times.

- When the deque is empty, the consumer can wait in `take`.
- When the deque is full, the producer can wait in `put`.
- A removal frees space for the inserter.
- An insertion supplies data for the taker.

The actual runtime schedule decides which calls wait and for how long. The program uses no `sleep` and does not assume the third `put` is guaranteed to block on every run.

With a single producer appending in fixed order and a single consumer taking from the head, the consumed result is FIFO: `job-1, job-2, job-3`. With multiple producers, interleaving between them depends on which insertions actually succeed; do not infer ordering from thread names.

The `consumed` list in the example is modified only by the consumer. The main thread reads it after `join()`, once the consumer has finished, so there is no concurrent write/read access to that `ArrayList`.

Handing off data between threads is part of the `BlockingDeque` contract; see [BlockingDeque: memory consistency effects](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

## 7. remainingCapacity is not a reservation

For a deque of capacity `C` in a stable state:

```text
remainingCapacity = C - current element count
```

In multithreaded code, however, observing free space and inserting are two separate operations:

```java
// Do not use this to guarantee that the add will succeed.
if (jobs.remainingCapacity() > 0) {
    jobs.addLast(job);
}
```

Another thread can take the free slot before the `add` call. Each individual call obeys its contract, but the application's decision sequence is not atomic.

Call the method with the desired policy directly:

```java
// jobs is BlockingDeque<Job>, job is a valid work item.
boolean accepted = jobs.offerLast(job);
if (!accepted) {
    // Handle unaccepted work according to application policy.
}
```

This is an illustrative snippet, not a standalone program.

Use `remainingCapacity` or `size` for observation, monitoring, and diagnostics; do not treat the value read as a slot reserved exclusively for that thread. See [BlockingQueue.remainingCapacity](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html).

## 8. Bounding element count is not bounding all memory

Capacity counts the elements still residing in the deque. It does not measure:

- The size of data each element references.
- Work already taken out and still being processed.
- Candidates that producer threads have already constructed and are holding while waiting to `put`.
- Work stored in other buffers or other queues in the system.

Therefore, a capacity of 100 does not prove the application uses memory for only 100 jobs. If you need to control in-flight job count, payload sizes, or total resources, you must design additional management mechanisms.

Similarly, successfully accepting an item into the deque only means the element has been placed there. It does not mean the job has finished processing, been durably persisted, or can be recovered after the process stops.

## 9. Choosing how to react when space runs out

### Waiting with put

Appropriate when the producer can slow down and another party is guaranteed to keep freeing space. You need an interruption/cancellation policy and wait-time monitoring if business logic requires it.

Do not call `put` indefinitely on a thread that is not allowed to wait long without explicitly designing for the consequences.

### Non-blocking or timed offer

Appropriate when the caller must make an admission decision within a bounded time. Upon receiving `false`, the application must actively choose to report busy, retry by policy, reroute, or take another defined action.

Do not retry immediately in a hot infinite loop while the consumer is overloaded. A bounded deque is only useful if the caller handles the admission result meaningfully.

### add when full is an error under program assumptions

`add` makes sense if the code's contract assumes space is guaranteed and fullness is a defect that must be detected. If being full is a normal load state, `offer` usually expresses that branch more clearly than using exceptions for primary control flow.

Do not automatically delete old data to "fix being full" unless the business logic explicitly defines an eviction policy.

## 10. Thread lifecycle and interruption

Finite capacity introduces waiting, so it can also expose coordination bugs:

- A single thread adding more items than capacity with no taker can stall in `put`.
- If you start the producer, wait for the producer to finish, and only then start the consumer, the producer may never finish.
- If every worker in a pool is waiting to add and no worker is taking, the system makes no progress.
- Holding an external lock while waiting in `put`, when the consumer needs that lock to take or process, can create a wait cycle.

The example starts the consumer before the main thread puts three items in. The number of items to take is agreed in advance as three; do not pretend the deque knows on its own when the entire system is out of work.

`BlockingQueue`/`BlockingDeque` does not provide a general close operation to signal no more elements will be added. Real applications need proper termination/cancellation rules; see [BlockingQueue and lifecycle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html).

When catching `InterruptedException` without propagating it, you need a cancellation policy and should typically restore the interrupt state with `Thread.currentThread().interrupt()`. The example demonstrates the normal path without interruption; real systems also need coordinated cancellation of producers and consumers so neither side waits forever.

## 11. Choosing capacity and testing

Capacity should be based on production/consumption rates, acceptable short-term load bursts, wait latency, and resource limits. Larger capacity can absorb longer bursts but holds more queued work; it does not solve a situation where the producer is persistently faster than the processor over the long run.

Test cases should cover:

1. Capacity of 1 or 2 to easily exercise empty/full transitions.
2. Adding at both ends when the shared bound is full.
3. `offer` returning `false`, `add` throwing the right exception, and timed `offer` expiring.
4. Removing one element and then successfully adding again.
5. `clear` preserving the configured maximum capacity.
6. Producer and consumer making progress together, verifying counts/order according to the usage model.
7. Interrupting or cancelling while waiting, with a clear shutdown policy.
8. Non-positive capacity rejected at construction.

Exercise: change the example's capacity from 2 down to 1, update the full-state setup accordingly, and rerun the producer–consumer phase. Explain why three jobs can still be transferred even though all three never need to reside in the deque simultaneously.
