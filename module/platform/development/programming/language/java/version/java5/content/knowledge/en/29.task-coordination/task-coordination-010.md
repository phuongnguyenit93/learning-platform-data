# Exchanger and Bidirectional Data Handoff Between Two Threads

## 1. What problem does Exchanger solve?

In some pipelines, two threads do not merely need to signal each other; they need to **exchange data directly**. One thread hands over an object it holds and receives back the object supplied by the other thread. Both sides meet at a handoff point and then proceed with the data they just received.

Java provides `Exchanger<V>` in `java.util.concurrent` for this model. A call to `exchange(value)` waits for another thread to also call `exchange` on the same Exchanger; when paired successfully, each thread receives the value sent by the other thread.

Examples:

- A producer swaps a filled buffer for an empty buffer from a consumer.
- Two tasks swap snapshots or data packets needed for the next step.
- Two workers exchange intermediate state in a pipeline.
- A parallel algorithm needs to transfer two data regions between two processing groups.

`Exchanger` was introduced in Java 5 and remains a standard concurrency API. It fits when two sides need pairwise bidirectional exchange; it is neither a queue holding a backlog nor a barrier for an arbitrary group.

## 2. Bidirectional rendezvous mechanism

Each exchange has two sides:

1. Thread A calls `exchange(a)` and waits.
2. Thread B calls `exchange(b)` on the same Exchanger.
3. The two calls are paired together.
4. Thread A receives `b`; Thread B receives `a`.
5. Both proceed after the exchange completes.

~~~text
Thread A                         Thread B
--------                         --------
exchange(object A)               exchange(object B)
       |                                |
       +----------- rendezvous --------+
       |                                |
nhận object B                    nhận object A
       |                                |
tiếp tục                         tiếp tục
~~~

Exchanger does not copy objects. Both sides receive the references passed in by the other side. When passing mutable objects, both sides must follow an explicit ownership convention after handoff.

One `exchange` call pairs with one call from one other thread. Multiple threads can wait on the same Exchanger, but each exchange forms a single pair.

## 3. Creating an Exchanger and the exchanged data type

Exchanger is generic:

~~~java
import java.util.concurrent.Exchanger;

Exchanger<String> exchanger = new Exchanger<String>();
~~~

Type `V` specifies the type of data exchanged by both sides. Two threads must use the same Exchanger instance to meet; two separate instances do not form a rendezvous with each other.

Example using `String`:

~~~java
Exchanger<String> exchanger = new Exchanger<String>();

// Cả hai thread đều gọi exchange trên chính exchanger này.
String received = exchanger.exchange("message");
~~~

An Exchanger can be reused for subsequent exchanges. After one pair completes, threads can call `exchange` again to form the next pair. Each call still needs a matching call from another thread.

## 4. The exchange(V) method

Basic method:

~~~java
V exchange(V x) throws InterruptedException;
~~~

Meaning:

- The thread offers value `x` at the exchange point.
- If no thread is available to pair with yet, the call waits.
- When another thread exchanges successfully, the call returns the value that the other thread sent.
- If the waiting thread is interrupted, the method throws `InterruptedException`.

There is no timeout parameter, so the call can wait indefinitely if no partner arrives. Consider the timed overload if the system needs to bound wait time.

The return value is the partner's data, not the value the caller itself just sent.

## 5. Example: two threads exchanging data

The following example uses two threads to exchange two strings:

~~~java
import java.util.concurrent.Exchanger;

public class ExchangerBasicDemo {
    public static void main(String[] args) throws InterruptedException {
        final Exchanger<String> exchanger =
                new Exchanger<String>();

        Thread first = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String received = exchanger.exchange("data-from-A");
                    System.out.println("A nhận: " + received);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "worker-A");

        Thread second = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String received = exchanger.exchange("data-from-B");
                    System.out.println("B nhận: " + received);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "worker-B");

        first.start();
        second.start();

        first.join();
        second.join();
    }
}
~~~

Logical outcome:

- Worker A receives `data-from-B`.
- Worker B receives `data-from-A`.

The order of the two log lines may vary depending on thread scheduling. What is guaranteed is that after `exchange` succeeds, each side receives the value from its partner in that pair.

## 6. Exchanger can serve multiple pairs of threads

An Exchanger is not restricted to only two threads over its lifetime. Multiple threads can share the same instance; waiting calls are paired off two at a time.

For example, four workers can form two exchange pairs. However, an application must not assume which worker will be paired with which without a dedicated protocol.

~~~text
Cùng một Exchanger
       |
       +---- Thread A <----> Thread C
       |
       +---- Thread B <----> Thread D
~~~

This is only an illustration of two pairs that could form. When multiple threads wait simultaneously, the specific partner depends on arrival order and how the implementation pairs waiters; the API provides no partner selection by ID or FIFO guarantee.

If business logic requires A to exchange specifically with B, use separate Exchangers per pair or implement routing/identification at the application layer.

## 7. Exchanger can be reused

After a successful exchange, the same instance can be used for the next round of exchanges:

~~~java
Exchanger<String> exchanger = new Exchanger<String>();

// Thread A
String firstFromB = exchanger.exchange("A-1");
String secondFromB = exchanger.exchange("A-2");

// Thread B
String firstFromA = exchanger.exchange("B-1");
String secondFromA = exchanger.exchange("B-2");
~~~

A's first call pairs with B's first call; the next call pairs with the next call as long as both continue following the same protocol.

Exchanger does not store a value for a later-arriving thread to pick up at any time. If one side calls a second time before the other side completes the first, it will wait at the next exchange. Both sides' protocol must agree on the number of rounds and exchange order.

## 8. Swapping buffers between producer and consumer

A typical use case is passing buffers back and forth between two tasks. The producer fills a buffer and swaps it for an empty buffer. The consumer receives the filled buffer, processes the data, and hands the buffer back in the next exchange.

The code below illustrates one handoff:

~~~java
import java.util.concurrent.Exchanger;

final class DataBuffer {
    private String payload;

    void fill(String value) {
        payload = value;
    }

    String read() {
        return payload;
    }

    void clear() {
        payload = null;
    }
}

public class BufferHandoffDemo {
    public static void main(String[] args) throws InterruptedException {
        final Exchanger<DataBuffer> exchanger =
                new Exchanger<DataBuffer>();

        Thread producer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    DataBuffer filled = new DataBuffer();
                    filled.fill("batch-001");

                    DataBuffer empty = exchanger.exchange(filled);
                    // Producer nhận buffer do consumer gửi.
                    System.out.println("Producer nhận buffer rỗng: " + empty.read());
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    DataBuffer empty = new DataBuffer();
                    DataBuffer filled = exchanger.exchange(empty);

                    System.out.println("Consumer xử lý: " + filled.read());
                    filled.clear();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }
}
~~~

After the exchange:

- The consumer receives the buffer containing `batch-001`.
- The producer receives the empty buffer sent by the consumer.
- Producer and consumer can continue with their newly received buffers according to the application protocol.

In this simplified example, the consumer clears the buffer after processing; to swap the processed buffer back to the producer for the next round, both sides would call `exchange` one more time in the same protocol order.

Do not use the same mutable buffer on both sides after handoff if both sides might modify it concurrently. Exchanger transfers references; it does not copy or lock objects after returning.

## 9. Data ownership after exchange

A commonly used safe convention is **single-owner handoff**:

- Before `exchange`, each thread modifies only the object it currently owns.
- During `exchange`, logical ownership is transferred to the receiving thread.
- After `exchange` returns, a thread operates only on the object it just received.
- The sending thread stops modifying the object transferred to its partner.
- If an object must be shared across multiple threads after handoff, proper synchronization must be used.

Example:

~~~java
DataBuffer outgoing = createBuffer();
fillBuffer(outgoing);

DataBuffer incoming = exchanger.exchange(outgoing);

// Từ đây incoming là buffer do đối tác gửi.
// Không tiếp tục sửa outgoing như thể mình vẫn sở hữu nó.
process(incoming);
~~~

This is an application-level ownership convention, not a mechanism enforced by Exchanger. If a thread retains an alias to `outgoing` and keeps modifying it, the receiving thread may observe unexpected mutations.

With immutable objects, passing references is easier to control because there are no mutations after publication.

## 10. Timed exchange to bound wait time

Exchanger provides an overload:

~~~java
V exchange(V x, long timeout, TimeUnit unit)
        throws InterruptedException, TimeoutException;
~~~

If no partner thread pairs up within the deadline, the caller receives `TimeoutException`. The timeout limits how long the caller waits; it does not cancel another thread or stop business work.

Example:

~~~java
import java.util.concurrent.Exchanger;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Exchanger<String> exchanger = new Exchanger<String>();

try {
    String partnerData = exchanger.exchange(
            "request",
            2,
            TimeUnit.SECONDS
    );

    process(partnerData);
} catch (TimeoutException ex) {
    handleMissingPartner();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    cancelCurrentOperation();
}
~~~

Timed exchange is useful when:

- The partner may fail to start.
- A worker may fail before reaching the exchange point.
- The system needs to detect a slow partner.
- The caller must meet a request deadline.

On timeout, the caller's exchange does not complete. A waiting partner thread may continue waiting until another thread pairs with it, its own timeout expires, or it is interrupted. Both sides' designs need compatible timeout/cancellation policies.

## 11. Interruption while waiting for a partner

Untimed `exchange` can wait for a long time. If the waiting thread is interrupted, the method throws `InterruptedException`.

~~~java
try {
    Object received = exchanger.exchange(outgoing);
    process(received);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

When `InterruptedException` is caught, the interrupt status has usually been cleared. If not propagating the exception while wanting to preserve the stop request, restore it using `Thread.currentThread().interrupt()`.

If Exchanger is used inside an ExecutorService task, `Future.cancel(true)` can send an interrupt to the worker; tasks must handle interrupts to terminate cooperatively.

Do not catch the exception and call `exchange` again indefinitely as if no cancellation request existed. If one side leaves the protocol, the remaining side also needs a timeout or explicit stop mechanism so it does not hang forever.

## 12. Memory relationship between the two exchanging sides

Exchanger provides a memory consistency guarantee:

**Actions in each thread prior to calling `exchange()` happen-before actions following the return from the corresponding `exchange` in the partner thread.**

This means data prepared before sending is visible to the receiving thread after `exchange` succeeds, according to the Java Memory Model.

Example:

~~~java
final Exchanger<DataBuffer> exchanger =
        new Exchanger<DataBuffer>();

// Thread A
DataBuffer outgoing = new DataBuffer();
outgoing.fill("prepared");
DataBuffer received = exchanger.exchange(outgoing);

// Thread B
DataBuffer empty = new DataBuffer();
DataBuffer incoming = exchanger.exchange(empty);
System.out.println(incoming.read()); // prepared
~~~

Thread A writes the payload before `exchange`. Thread B receives the corresponding reference after `exchange` and can observe the state prepared prior to the exchange point.

This guarantee does not make objects thread-safe for modifications after `exchange`. If thread A continues modifying `outgoing` while B reads `incoming`, that remains unprotected mutable sharing. The ownership protocol must ensure the sender stops accessing the object after handoff.

## 13. Exchanger is not a queue and holds no backlog

Exchanger differs from a queue in that it does not store elements for a consumer to take later:

| Characteristic | Exchanger | BlockingQueue |
| --- | --- | --- |
| Model | Bidirectional exchange between a pair | Unidirectional: producer puts, consumer takes |
| Buffering | Holds no backlog | May buffer or not depending on implementation |
| Send result | Caller receives partner's object | Producer receives no object from consumer |
| Partner pairing | Two exchange calls pair together | Producer and consumer operate independently |
| Fits | Swapping buffers/snapshots back and forth | Pipelines with a work queue |

If a producer must keep creating tasks while a consumer processes them gradually, `BlockingQueue` usually fits better. If two sides need to swap buffers or state directly and must meet before proceeding, Exchanger fits.

## 14. Exchanger and starvation risk in thread pools

Exchanger can stall if two tasks need to pair up, yet the executor lacks enough workers to run both concurrently.

Dangerous example: a single-thread executor runs task A. Task A calls `exchange` and blocks; task B sits in the executor's queue and can never run to pair with A.

~~~text
Single-thread executor
        |
        v
     Task A chạy
        |
     exchange()
        |
       chờ  <---- Task B nằm trong queue, chưa được chạy
~~~

If two tasks must exchange, the executor must be able to run at least those two tasks concurrently. With multiple pairs exchanging simultaneously, worker counts and resource limits must suffice for the expected concurrency.

You can avoid this by:

- Using an executor with enough workers for the sides needing to rendezvous.
- Not blocking a worker of the same pool when its partner can only run on that pool and no workers remain.
- Using timeouts and cancellation to bound how long tasks can stay stuck.
- Considering an asynchronous or queue-based design if direct rendezvous is unnecessary.

Increasing thread counts without bound is not a solution either. Calculate the maximum exchanging pairs, processing times, and resource limits.

## 15. Pairing does not mean fairness or routing

When multiple threads wait on one Exchanger, the API provides no way to specify a particular partner or guarantee FIFO pairing order for business logic.

Do not rely on assumptions that:

- The thread arriving first will definitely pair with the thread arriving next.
- Worker A will definitely receive data from worker B.
- Two threads with the same name or task type will be paired together.
- One exchange can broadcast data to multiple receivers.

If identity-based exchange is required, create dedicated Exchanger channels per pair or use a keyed routing mechanism. If broadcasting is needed, use a pub/sub or fan-out abstraction instead.

## 16. When to choose Exchanger?

| Requirement | Utility to consider | Reason |
| --- | --- | --- |
| Two tasks swap buffers directly | Exchanger | Each side sends one object and receives the other |
| Producer sends multiple tasks for consumer to process later | BlockingQueue | Can store a backlog |
| One thread waits for a group of tasks to finish | CountDownLatch | One-time completion coordination |
| Multiple threads meet across multiple phases | CyclicBarrier or Phaser | Supports phase-based synchronization |
| One task returns a result to caller | Future | Carries result, exception, and cancellation |
| Multi-stage asynchronous pipeline | CompletableFuture (Java 8+) | Composes stages and callbacks |
| Two sides need to exchange with a deadline | Exchanger timed exchange | Bounds rendezvous wait time |

Exchanger fits best when bidirectional swapping is a natural part of the algorithm, such as two alternating buffers or two workers swapping snapshots.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only one thread calls exchange | That thread waits forever with no partner | Ensure a partner exists or use timeout |
| Using two different Exchanger instances | Two threads never pair up | Share the same instance |
| Thinking exchange returns the object you sent | Caller receives the partner's data | Use the return value to get the exchanged object |
| Thinking Exchanger stores objects like a queue | No backlog for a later-arriving consumer | Use BlockingQueue if buffering is needed |
| Assuming a specific partner | Data may pair with a different thread | Route explicitly or create dedicated Exchangers |
| Continuing to modify an object after handoff | Both sides can access a mutable object concurrently | Apply single-owner handoff or synchronize the object |
| Thinking happens-before makes objects always thread-safe | Only actions prior to exchange are published | Synchronize modifications after exchange |
| Not handling timeout/interrupt | One side may wait too long | Use timed exchange and a stop protocol |
| Using a single-worker pool for two exchanging tasks | First task blocks, partner task never runs | Provide enough workers or change the model |
| Using Exchanger for broadcast or arbitrary groups | Semantics only pair two calls at a time | Use an appropriate queue, barrier, phaser, or pub/sub |

## 18. Practice exercises

**Exercise 1 — Exchanging two values.** Create an `Exchanger<String>` and two threads sending two different strings. Verify each thread receives the other thread's string.

**Exercise 2 — Reusing Exchanger.** Have two threads perform three rounds of `exchange`. Attach the round number to the payload to verify both sides keep protocol order.

**Exercise 3 — Buffer handoff.** Create a mutable `DataBuffer`. The producer fills data and exchanges; the consumer receives and processes it. Clearly specify which thread owns the buffer before and after each exchange.

**Exercise 4 — Timed exchange.** Have one thread call `exchange` with a timeout without starting the partner. Verify `TimeoutException` and design how to stop the partner side if it is waiting.

**Exercise 5 — Interrupt.** Have a thread wait on `exchange` and then interrupt it. Handle `InterruptedException`, restore the interrupt flag, and ensure the thread exits.

**Exercise 6 — Memory visibility.** Thread A writes the payload before `exchange`; thread B reads it after a successful `exchange`. Explain happens-before and try adding a mutation after `exchange` to identify the guarantee boundary.

**Exercise 7 — Thread pool starvation.** Run two exchanging tasks on a single-thread executor and observe the first task blocking. Switch to a pool with two workers, add a timeout, and explain why sufficient concurrent capacity is needed.

**Exercise 8 — Choosing an abstraction.** Compare Exchanger, BlockingQueue, CountDownLatch, Phaser, and Future for requirements involving bidirectional swapping, backlog delivery, waiting for group completion, multi-phase synchronization, and retrieving task results.

## 19. Takeaways

- Exchanger is a bidirectional rendezvous point: each thread sends one value and receives the value sent by its partner thread.
- Both sides must call on the same instance; one exchange call requires a matching partner call to complete.
- Exchanger can be reused for multiple rounds and serve multiple pairs of threads, but does not route partners by identity or guarantee FIFO for business logic.
- `exchange(V)` can wait indefinitely; the timed overload throws `TimeoutException` if the caller does not pair within the deadline.
- Interruptions while waiting are signaled with `InterruptedException`; callers must handle cancellation and interrupt state intentionally.
- Exchanger passes references, not copies of objects. Use single-owner handoff or separate synchronization if objects are mutable.
- Actions before `exchange` in each thread happen-before actions after a successful `exchange` in the partner thread; this guarantee does not synchronize subsequent modifications.
- Exchanger holds no backlog; use BlockingQueue when producer and consumer need to operate independently.
- Ensure the executor has enough workers for tasks that need to pair; if the partner cannot run, an exchanging task can stall the pool.
- Choose Exchanger when two tasks genuinely need to swap data directly; use Future, CountDownLatch, Phaser, or CompletableFuture for other coordination goals.
