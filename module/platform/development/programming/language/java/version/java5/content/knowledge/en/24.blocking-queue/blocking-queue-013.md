# Memory Visibility Guarantees When Passing Elements via Queues

## 1. Why can putting an object into a BlockingQueue safely publish data?

In multithreaded programs, a producer typically creates an object, populates its data, and then puts it into a queue. A consumer takes the object out and processes it. The critical question is: does the consumer see the values that the producer wrote before putting the object into the queue?

The Java Memory Model (JMM) defines an explicit memory guarantee for `BlockingQueue`:

> Actions in a thread prior to placing an object into a `BlockingQueue` happen-before actions subsequent to the access or removal of that element from the `BlockingQueue` in another thread.

In other words, a queue is not merely a place to pass a reference between producer and consumer. The API contract also provides a **happens-before** edge to publish modifications made before placing the element into the queue.

This is very useful when passing objects with ordinary fields, without needing to mark every field as `volatile` solely so the consumer sees the state set before enqueuing.

However, this guarantee has a clear boundary: it publishes state set **before putting the object into the queue**. If the producer continues modifying the object after enqueuing while the consumer is reading it, the queue does not automatically synchronize those subsequent modifications.

This lesson belongs to the **BlockingQueue** chapter of module `JAVA_VERSION_JAVA5`. These memory consistency rules still apply in modern Java, regardless of whether the application uses `ArrayBlockingQueue`, `LinkedBlockingQueue`, `PriorityBlockingQueue`, or `SynchronousQueue`.

After this lesson, you can:

1. Accurately state the memory consistency effect of `BlockingQueue`.
2. Use the `happens-before` relationship to explain safe publication through queues.
3. Understand why consumers can read fields written before `put()` or `offer()`.
4. Identify the limitation when a producer keeps modifying an object after enqueuing.
5. Design ownership and immutable messages to avoid data races.
6. Chain multiple producer–consumer stages using the transitivity of `happens-before`.
7. Distinguish visibility, atomicity, FIFO ordering, and backpressure.

## 2. Memory consistency effect of BlockingQueue

The `BlockingQueue` API documentation states the memory consistency effect:

- Actions in a thread **prior to placing an object** into a `BlockingQueue`.
- Happen-before actions **subsequent to another thread accessing or removing that object** from the `BlockingQueue`.

Basic chain:

```text
Producer thread                         Consumer thread

ghi các trường của message
        |
        v
queue.put(message)  ------------------> queue.take()
        |                                  |
        |        happens-before            v
        +--------------------------------> đọc các trường message
```

This can be expressed with notation:

```text
Producer:
    W1: message.id = 42
    W2: message.description = "created"
    P : queue.put(message)

Consumer:
    T : message = queue.take()
    R1: đọc message.id
    R2: đọc message.description

W1 hb P
W2 hb P
P hb T
T hb R1
T hb R2

Suy ra:
W1 hb R1
W2 hb R2
```

Where:

- `W1` and `W2` are data write operations.
- `P` is the operation that puts the element into the queue.
- `T` is the operation that takes the element out.
- `R1` and `R2` are read operations on the consumer side.

Edges within the same thread come from program order; the edge connecting producer and consumer comes from the memory consistency effect of `BlockingQueue`. Transitivity of `happens-before` connects the initial writes to the final reads.

### 2.1. Volatile is not needed for every field published via a queue

Example:

```java
final class Message {
    int id;
    String text;
}

// Producer:
Message message = new Message();
message.id = 42;
message.text = "created";
queue.put(message);

// Consumer:
Message received = queue.take();
System.out.println(received.id);
System.out.println(received.text);
```

If the consumer retrieves the exact object the producer placed into the queue, it is guaranteed to see the values written before the enqueue operation. The `id` and `text` fields do not need to be declared volatile just for this publication.

That does not mean every access to those fields throughout the entire object lifecycle is automatically safe. Any write occurring after enqueue or from another thread still needs to be ordered by an appropriate mechanism.

### 2.2. The contract applies to queue operations, independent of a specific implementation

`BlockingQueue` is an interface. The memory consistency effect is part of the API contract that implementations follow.

Common implementations:

| Implementation | Main characteristics | Memory consistency when passing elements |
| --- | --- | --- |
| `ArrayBlockingQueue` | FIFO, bounded, array-backed | Yes |
| `LinkedBlockingQueue` | FIFO, can be bounded or default to a very large capacity | Yes |
| `PriorityBlockingQueue` | Retrieves elements by comparator/natural order | Yes |
| `DelayQueue` | Retrieves elements only when their delay has expired | Yes |
| `SynchronousQueue` | Direct handoff, stores no waiting elements | Yes |
| `LinkedTransferQueue` | Supports transfer and concurrent queue operations | Yes |

Retrieval order varies by implementation, but the queue's data publication guarantee still holds. With `PriorityBlockingQueue`, for example, consumers retrieve elements in priority order; that does not break the memory relationship when an element is handed off.

## 3. Complete example: producer creates a message, consumer reads the data

The following example uses ordinary fields. The producer creates a message, fills in data, and calls `put()`. The consumer calls `take()` and reads the fields.

Save in `BlockingQueuePublicationDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public final class BlockingQueuePublicationDemo {

    static final class Message {
        int id;
        String description;
        boolean validated;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            Message message = new Message();
            message.id = 42;
            message.description = "order-created";
            message.validated = true;

            try {
                queue.put(message);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                Message message = queue.take();

                System.out.println("id=" + message.id);
                System.out.println("description=" + message.description);
                System.out.println("validated=" + message.validated);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }
}
```

Output when the producer enqueues successfully and the consumer takes the message:

```text
id=42
description=order-created
validated=true
```

The fields are not declared volatile. The consumer still sees the data because all writes occur before `queue.put(message)` and the consumer reads after `queue.take()` returns.

### 3.1. Why does this example not rely only on thread start?

The queue is created before the two threads are started. However, the message is created and populated **inside the producer**, after the producer has already started running. The consumer cannot rely on main's program order to see those writes.

The edge connecting the two threads is the queue's memory consistency effect: writes before enqueuing happen-before reads after the consumer retrieves the element.

This makes the example demonstrate the exact goal: the queue serves as a data publication medium between threads.

### 3.2. put, offer, and add

Insertion operations have different waiting behaviors:

| Method | Behavior when queue is full | Use when |
| --- | --- | --- |
| `put(e)` | Waits until space is available or thread is interrupted | Producer accepts waiting |
| `offer(e)` | Returns `false` immediately if there is no space | Want a fast decision when full |
| `offer(e, timeout, unit)` | Waits up to the specified time then returns `false` | Need to bound wait time |
| `add(e)` | Adds or throws `IllegalStateException` if unable to add | Want to represent failure with an exception |

When an insertion succeeds, the queue's memory consistency effect applies to the element placed in the queue. If `offer` returns false or the insertion fails, there is no successful enqueue to publish the object through the queue.

Correspondingly, consumers typically use `take()` to wait for an element or `poll()` to retrieve immediately when available. The memory relationship is tied to the consumer accessing/removing the exact element placed by the producer.

## 4. Safe publication via queues

**Safe publication** is publishing an object to another thread using a mechanism with memory guarantees so that the receiving thread sees the state initialized prior to publication.

`BlockingQueue` is a natural safe publication mechanism:

1. Producer creates the object.
2. Producer sets the required fields and data structures.
3. Producer puts the object into the queue.
4. Consumer takes the object out.
5. Consumer uses the published state.

Example of an object with a nested collection:

```java
final class Batch {
    int batchId;
    List<String> recordIds;
}

Batch batch = new Batch();
batch.batchId = 7;
batch.recordIds = new ArrayList<>();
batch.recordIds.add("r-1");
batch.recordIds.add("r-2");

queue.put(batch);
```

If the consumer takes the batch afterward, it sees the state of the batch and the elements added to the list prior to enqueuing. The memory consistency effect applies to actions before placing the object into the queue, not solely to primitive fields of the outermost object.

However, the producer must not continue modifying the list while the consumer is iterating over it without additional synchronization. Initial publication does not automatically make a mutable collection thread-safe.

### 4.1. Object graphs also need clear ownership

A message can reference many nested objects: lists, maps, arrays, buffers, or other domain objects. The queue transfers the message reference; it does not copy the entire object graph.

If the producer set up the nested objects before enqueuing and does not modify them afterward, the consumer can read the published state under the happens-before relationship. If the producer keeps an alias and continues mutating nested objects after enqueuing, those mutations are not part of the initial publication chain.

Good designs typically use:

- Immutable messages or records.
- Defensive copies for input collections/arrays.
- Ownership transfer convention: after enqueuing, the producer no longer modifies the object.
- Consumer creates a new object for results instead of modifying an object shared among multiple parties.

## 5. Important limitation: queues do not synchronize modifications after enqueue

Consider this example:

```java
final class MutableMessage {
    int status;
}

MutableMessage message = new MutableMessage();
message.status = 1;

queue.put(message);

// Producer tiếp tục sửa sau khi enqueue:
message.status = 2;
```

The consumer takes the message and reads `status`. The queue guarantees publishing `status = 1` because that is the value written before enqueuing. However, the write `status = 2` occurs after enqueuing, so it is not guaranteed by that publication edge.

If the producer and consumer access it concurrently, a data race can form. The consumer may read different values depending on execution scheduling and other synchronization relationships in the program.

**Do not assume that "once an object has been put into a BlockingQueue, all subsequent modifications are safe".**

### 5.1. An example with a data race

```java
final class MutableMessage {
    int status;
}

// Producer:
MutableMessage message = new MutableMessage();
message.status = 1;
queue.put(message);
message.status = 2; // Ghi sau enqueue.

// Consumer:
MutableMessage received = queue.take();
System.out.println(received.status);
```

The queue relationship guarantees that the write `status = 1` before enqueuing is published. It does not automatically create a happens-before edge from the write `status = 2` to the consumer's read.

If the consumer needs to see updates after enqueuing, choose an additional protocol:

- The producer only enqueues after the object is complete and does not modify it further.
- Send a new message representing the updated state.
- Use a volatile/atomic field when publishing a simple state.
- Use a lock or an appropriate concurrent abstraction for multiple fields sharing an invariant.
- Transfer ownership clearly so that only one thread mutates at a time.

### 5.2. Volatile does not automatically protect an object graph

A field can be declared volatile, but volatile only provides semantics for that variable itself and related ordering relationships. It does not automatically make all mutable collections or nested objects thread-safe.

For example, `volatile boolean ready` can be used as a flag to publish a completed state if the producer writes data before the volatile write and the consumer reads the volatile flag before reading the data. However, if multiple threads continue updating a list concurrently, separate synchronization is needed for those operations.

## 6. Ownership transfer: the convention that producers stop modifying after enqueue

A simple and easy-to-verify model is **ownership transfer**:

```text
Producer owns message
       |
       v
Producer builds complete state
       |
       v
queue.put(message)
       |
       v
Consumer receives message
       |
       v
Consumer owns message for processing
```

After enqueuing, the producer no longer modifies the message. The consumer is responsible for processing and may mutate internals if no other alias accesses it simultaneously.

Java does not enforce ownership transfer at the language level; this is an architectural convention. The queue transfers a reference without invalidating the producer's reference. Therefore, code reviews and APIs must clarify who is allowed to mutate the object at each stage.

### 6.1. Immutable messages help reduce risk

Example:

```java
import java.util.List;

final class OrderCreated {
    private final String orderId;
    private final List<String> itemIds;

    OrderCreated(String orderId, List<String> itemIds) {
        this.orderId = orderId;
        this.itemIds = List.copyOf(itemIds);
    }

    String orderId() {
        return orderId;
    }

    List<String> itemIds() {
        return itemIds;
    }
}
```

`List.copyOf` creates an unmodifiable snapshot of the input list. When the message is enqueued, the consumer receives an object with more stable state; modifying the original input list by the producer does not alter the list inside the message.

Immutable messages combined with queues help reduce synchronization needs for passed data. When nested objects are also mutable, deep copying or explicit ownership is required; `List.copyOf` only copies the list structure, not cloning the objects inside the list.

## 7. Transitivity across multiple queues and multiple consumers

A queue's memory consistency effect can be chained with program order relationships and other synchronization mechanisms.

Example of a two-queue pipeline:

```text
Producer A             Worker B                Worker C

tạo Message
     |
queue1.put(message)
     |
     +---------------> queue1.take()
                              |
                         xử lý dữ liệu
                              |
                       queue2.put(result)
                              |
                              +---------------> queue2.take()
                                                     |
                                                đọc result
```

If Worker B reads the message, processes it, and places the result into the second queue, actions in B before enqueuing the result happen-before C accesses/removes the result. Combined with the edge from the first queue and program order in B, data from A can be published across the entire pipeline.

### 7.1. Two-stage chain example

```java
BlockingQueue<Input> inputQueue = new ArrayBlockingQueue<>(10);
BlockingQueue<Result> resultQueue = new ArrayBlockingQueue<>(10);

// Producer A
Input input = new Input();
input.value = 21;
inputQueue.put(input);

// Worker B
Input received = inputQueue.take();
Result result = new Result();
result.value = received.value * 2;
resultQueue.put(result);

// Worker C
Result completed = resultQueue.take();
System.out.println(completed.value); // 42
```

Reasoning:

1. A writes `input.value` before `inputQueue.put`.
2. A's put operation happens-before B accesses/removes that element.
3. B reads input and computes the result before `resultQueue.put`.
4. B's put operation for the result happens-before C accesses/removes the result.
5. Program order in B connects receiving input with creating and enqueuing result.
6. Transitivity connects A's input write to C's result read.

C does not need to know Producer A or share the same monitor with A. The two queues create separate publication stages, while happens-before connects the entire chain.

### 7.2. Multiple producers and consumers

With multiple producers, each object is published via its corresponding enqueue operation. Whichever element a consumer takes, it receives the guarantee for actions prior to placing that specific element.

One must not deduce that all actions of producer A always happen-before all actions of producer B. If two producers have no other synchronization relationship, the order between their independent actions may be undetermined.

With multiple consumers, only the consumer that actually accesses/removes the element receives the publication edge for that element. If a consumer takes an object and forwards it to another consumer via a second queue, a second publication edge is needed.

## 8. BlockingQueue and other synchronization mechanisms

`BlockingQueue` provides thread safety for queue operations and memory consistency when passing elements. Do not add `synchronized(queue)` solely so the consumer sees enqueued data; the queue contract already provides that publication guarantee.

However, a queue does not replace all synchronization mechanisms.

| Need | Appropriate mechanism |
| --- | --- |
| Passing messages between producers and consumers | `BlockingQueue` |
| Publishing initialized objects | Queue insertion/removal under the memory consistency effect |
| Protecting multiple operations on shared mutable state | `synchronized` or `Lock` |
| Updating a single variable atomically | `AtomicInteger`, `AtomicReference`, or an appropriate atomic type |
| Waiting for a group of threads to complete | `CountDownLatch`, `Phaser`, or `Future` |
| Limiting concurrent access | `Semaphore` |
| Passing an immutable state | Immutable object + appropriate publication mechanism |

### 8.1. A queue does not make compound operations atomic

Example:

```java
if (!queue.isEmpty()) {
    Message message = queue.peek();
    process(message);
    queue.poll();
}
```

The sequence `isEmpty()`, `peek()`, `poll()` consists of multiple separate operations. Another consumer can take the element between calls; producers can also alter the queue. Do not use check-then-act as if the whole sequence were a single transaction.

If you need to receive an element, use `take()` or `poll()` directly. If processing and completion confirmation are required, build a separate acknowledgement protocol; queue removal does not mean business processing succeeded.

### 8.2. A queue does not automatically create a business transaction

When a producer enqueues successfully, the queue guarantees element transfer and visibility per its contract. It does not guarantee:

- That the consumer will process successfully.
- That the message is durably stored when the JVM stops.
- That consumer side effects are committed exactly once.
- That retries will not cause duplicate processing.
- That a chain of multiple queues and database updates is an atomic transaction.

If durability or an exactly-once effect is needed, durable storage, idempotency, acknowledgement, and transaction/outbox patterns are required according to system architecture.

## 9. Bounded queues, backpressure, and visibility are two different concerns

`BlockingQueue` can be bounded or unbounded. Capacity controls whether producers must wait or get rejected when the queue is full; it does not change the memory consistency principle when an element is successfully enqueued.

| Operation | Admission meaning | Memory publication |
| --- | --- | --- |
| `put(e)` | Waits until space is available | When placed successfully, publishes actions prior to enqueue |
| `offer(e)` returns true | Placed immediately | Has publication effect |
| `offer(e)` returns false | Could not be placed | No successful enqueue |
| `offer(e, timeout, unit)` returns true | Placed within timeout | Has publication effect |
| `offer(e, timeout, unit)` returns false | Timed out without placing | No successful enqueue |

Backpressure protects the system from accepting more work than it can handle. Visibility ensures consumers see the published state of transferred elements. These are two different contracts.

### 9.1. Null is not a valid message

`BlockingQueue` does not allow `null`. `null` is commonly used as a special return value of `poll()` to indicate an empty queue, so `null` cannot be used as a poison pill or payload.

If a stop signal is needed, define a dedicated message object, sentinel enum, or message type with an explicit type field.

## 10. Example with multiple consumers and poison pills

A common producer–consumer pattern uses a sentinel to signal stop. With multiple consumers, enough sentinels must be sent according to convention so each consumer can receive a stop signal.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public final class WorkerQueueDemo {

    static final class Message {
        final int id;
        final String text;
        final boolean stop;

        Message(int id, String text, boolean stop) {
            this.id = id;
            this.text = text;
            this.stop = stop;
        }

        static Message data(int id, String text) {
            return new Message(id, text, false);
        }

        static Message poison() {
            return new Message(-1, "stop", true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new ArrayBlockingQueue<>(16);

        Runnable consumer = () -> {
            try {
                while (true) {
                    Message message = queue.take();

                    if (message.stop) {
                        break;
                    }

                    System.out.printf(
                            "%s processed %d: %s%n",
                            Thread.currentThread().getName(),
                            message.id,
                            message.text);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        };

        Thread c1 = new Thread(consumer, "consumer-1");
        Thread c2 = new Thread(consumer, "consumer-2");
        c1.start();
        c2.start();

        for (int i = 1; i <= 5; i++) {
            queue.put(Message.data(i, "event-" + i));
        }

        // Mỗi consumer cần nhận một sentinel.
        queue.put(Message.poison());
        queue.put(Message.poison());

        c1.join();
        c2.join();
    }
}
```

Data messages are fully constructed before enqueuing. Consumers take messages and read the published final fields. Sentinels are also regular messages matching the data type, without using `null`.

In real applications, sending sentinels must be coordinated with the producer lifecycle: stop producers first, ensure no new messages are sent after sentinels, and choose sentinel ordering consistent with queue semantics. With priority queues, do not assume sentinels will be taken last unless the comparator specifies so.

## 11. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Queues only pass references, with no visibility guarantee | BlockingQueue has a memory consistency effect defined in the API |
| Every field of a message must be volatile | Volatile is not needed solely to publish writes made before enqueue |
| Once a consumer takes an object, all post-enqueue modifications are also visible | Only actions prior to that enqueue are connected by that publication edge |
| Queues copy objects | Queues transfer references, not cloning the object graph |
| A mutable object becomes thread-safe after put | Concurrent mutations after publication still require synchronization |
| All producers have a global order | Independent producers do not automatically have a happens-before order with one another |
| Bounded queues provide better visibility than unbounded queues | Capacity affects admission/backpressure, not changing the memory consistency contract |
| A thread-safe queue means check-then-act is safe | Multiple separate calls do not automatically form a single transaction |
| Removing an element means business processing succeeded | Removal only receives the message; acknowledgement is needed if business rules require it |
| An in-memory queue guarantees messages survive restarts | BlockingQueue is not a persistent message broker |
| Using synchronized(queue) is mandatory for consumers to see data | Queues already have publication semantics; an external lock is unnecessary for that purpose |
| A single poison pill can stop all consumers | Usually one sentinel per consumer or another stop protocol is required |

## 12. How to review a data flow through BlockingQueue

When reviewing producer–consumer code, reason through these steps:

1. Identify which thread creates the object.
2. List the fields and nested objects written before the enqueue operation.
3. Identify the successful insertion operation: `put`, `offer`, or `add`.
4. Identify which thread accesses or removes that exact element.
5. Connect the queue's memory consistency edge with program order in both threads.
6. Find any mutations after enqueue and check whether they are synchronized.
7. Check aliases: does the producer keep a reference and continue modifying the object?
8. Check whether the consumer forwards the object through another queue; if so, add the publication edge for the next stage.
9. Distinguish visibility from atomicity of update operations.
10. Check retry, acknowledgement, and durability if the queue participates in critical business processing.

Example review table:

| Action | Thread | Relationship to prove |
| --- | --- | --- |
| Set message fields | Producer | Program order before enqueue |
| Put message into queue | Producer | Publication edge to the consumer accessing/removing the message |
| Take message | Consumer | Program order before reads |
| Modify message after taking | Consumer | Ownership or synchronization with all other threads |
| Put result into next queue | Consumer/worker | Publication edge for the next stage |

If there is a write after enqueue but before the consumer reads, do not automatically include it in the happens-before chain. Find another synchronization edge or change ownership.

## 13. Self-assessment exercises

### Exercise 1. Ordinary fields being published

A producer assigns `message.id = 10` and then calls `queue.put(message)`. A consumer takes the message using `take()` and reads id. Is it necessary to declare id as volatile?

**Answer:** Not solely to publish the write before enqueue. BlockingQueue's memory consistency effect connects the write before put to the read after the consumer takes the element.

### Exercise 2. Mutation after enqueue

A producer sets `message.status = 1`, enqueues it, and then assigns `message.status = 2`. A consumer takes the message and reads status. Does the queue guarantee the consumer sees 2?

**Answer:** No. The publication edge guarantees actions before enqueue; writing 2 occurs after enqueue, so an additional synchronization mechanism is needed if the consumer must see it.

### Exercise 3. Object graph

A message has a list containing two elements added before enqueue. A consumer takes the message and then reads the list. Does it see those two elements?

**Answer:** Yes, if the additions occur before enqueue and the consumer reads after taking the message. Actions prior to publication are connected via happens-before. If the producer continues modifying the list concurrently after enqueue, separate synchronization is required.

### Exercise 4. Two queues

Producer A enqueues input into queue 1; Worker B takes input, creates result, and enqueues it into queue 2; Worker C takes result. Why does C see the data initialized by A?

**Answer:** Queue 1 publishes data from A to B; program order connects B reading input with creating result; queue 2 publishes result from B to C. Transitivity connects the two stages.

### Exercise 5. offer returns false

A producer calls `queue.offer(message)` but receives false. Does the consumer receive a publication effect from that call?

**Answer:** No element was placed into the queue in that call, so there is no publication edge through this enqueue attempt. The producer needs to retry, wait, or handle rejection per policy.

### Exercise 6. Multiple producers

Two independent producers concurrently enqueue two messages. Can we assert that all writes by producer A happen-before all reads of messages created by producer B?

**Answer:** No. Each message has its own publication edge from its respective producer to the consumer accessing/taking that message. There is no global order between the two producers without another synchronization mechanism.

### Exercise 7. Thread-safe queue

A consumer calls `isEmpty()`, then `peek()`, processes the element, and then calls `poll()`. Why is this sequence not an atomic operation?

**Answer:** Each call is a separate operation; another consumer can take the element between steps. Use `take()` or `poll()` to receive an element in a single queue operation, then process the received object.

## 14. Checklist for applying in modern Java applications

Before using BlockingQueue as a data-passing channel:

1. Is the message fully initialized before enqueuing?
2. Did the enqueue operation succeed?
3. Does the consumer take/access the exact published element?
4. Are any fields modified by the producer after enqueuing?
5. Are there mutable nested objects or external aliases that continue changing?
6. Can immutable messages or defensive copies be used?
7. If passing through multiple queues, has each publication edge been identified?
8. Is memory visibility being confused with atomicity or transactions?
9. Is it understood that queue capacity and backpressure are separate issues from visibility?
10. Is there a clear policy when offer fails, times out, or a thread is interrupted?
11. If there are multiple consumers, is shutdown/poison pill compatible with queue ordering?
12. Are persistence, acknowledgement, retry, or idempotency needed outside BlockingQueue?

## 15. References

- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): memory consistency effects, put/offer/take/poll contracts, and null restrictions.
- [Java SE 25 API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO queue.
- [Java SE 25 API — `LinkedBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked blocking queue and capacity.
- [Java SE 25 API — `PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): concurrent priority queue.
- [Java SE 25 API — `SynchronousQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): direct handoff without storing elements.
- [Java Language Specification `17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): happens-before relationship and transitivity.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects of concurrency APIs.

**Remember:** When a producer successfully places an object into a BlockingQueue, actions prior to that operation happen-before subsequent actions by the consumer when accessing or removing the object. This is a useful safe publication mechanism for messages and multi-stage pipelines. Queues do not copy objects, do not make post-enqueue mutations automatically safe, and do not turn message passing into a business transaction. Publish complete state, manage ownership, and synchronize separately for any subsequent updates.
