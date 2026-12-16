# Representing Bounded Channels with BlockingQueue

## Lesson Objectives

In **Dataflow Programming**, operators often run on different threads and exchange records across data edges. In Java, a straightforward way to represent an edge between producers and consumers is **BlockingQueue**. When a queue has finite capacity, it becomes a bounded channel: producers must wait or apply an overflow policy when the queue is full, while consumers wait when the queue is empty.

Bounded channels help control pending work, create backpressure, and bound memory usage. However, an in-memory queue is strictly an in-memory data handoff mechanism; it does not automatically provide durability, retries, checkpoints, or exactly-once processing.

After this lesson, learners can:

- Model dataflow edges using BlockingQueue.
- Distinguish bounded, unbounded, and rendezvous queues.
- Choose ArrayBlockingQueue, LinkedBlockingQueue, or SynchronousQueue.
- Use put/take, offer/poll, and timed operations properly.
- Explain how capacity generates backpressure and how to estimate buffer sizes.
- Build producer-consumer pipelines with multiple workers.
- Design termination signals, interruption handling, and graceful shutdown.
- Preserve ordering when multiple producers or consumers exist.
- Handle errors, retries, and acknowledgements without losing records.
- Recognize the limits of BlockingQueue compared to Reactive Streams and durable brokers.

## 1. BlockingQueue as a Channel Between Operators

A simple dataflow can be represented as:

~~~mermaid
flowchart LR
    S["Producer / Source"] --> Q[("Bounded BlockingQueue")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
~~~

Producers insert records into the queue. Consumers take records out and process them. The queue decouples data production time from consumption time so both sides need not run synchronously call-by-call.

In Java, BlockingQueue<E> is a thread-safe interface designed for producer-consumer handoff. Basic operations:

- put(element): waits until space becomes available and inserts the element.
- take(): waits until an element becomes available and removes it.
- offer(element): inserts immediately if space is available; returns false if full.
- poll(): removes immediately if an element exists; returns null if empty.
- offer(element, timeout, unit): waits up to the timeout to insert.
- poll(timeout, unit): waits up to the timeout to retrieve.

BlockingQueue does not accept null. Null is used by poll to signal no element is available, so null cannot be a valid message in the queue.

### Queues Create a Boundary Between Two Stages

Without a queue, a producer calls the consumer directly and is bound to the consumer's speed on the same call stack. With a queue, the producer can keep working within capacity limits while consumers process independently.

A queue also establishes a boundary that requires design decisions:

- How many records may wait?
- What does the producer do when the queue is full?
- What does the consumer do when the queue is empty?
- How many consumers pull records concurrently?
- What ordering is preserved?
- On shutdown, how do consumers know no more records will arrive?
- When a worker fails after take, how is the record recovered?

### Thread Safety and Visibility

BlockingQueue supports safe data handoff across threads. Actions prior to placing an object into a queue happen-before actions subsequent to another thread retrieving and accessing that object via the queue.

This provides proper memory visibility when publishing objects across threads. However, the queue does not copy objects automatically. If a producer continues mutating a mutable object after enqueueing it, a consumer can observe unexpected modifications. Prefer immutable records or explicit ownership transfer upon enqueueing.

## 2. Bounded and Unbounded Channels

A bounded queue enforces an element limit. Upon reaching capacity, producers must wait or apply an overflow policy.

~~~mermaid
flowchart TD
    P["Producer"] --> F{"Queue has space?"}
    F -->|"Yes"| E["Enqueue"]
    F -->|"No"| B["Block / wait"]
    B --> F
    E --> Q[("Bounded queue")]
    Q --> C["Consumer"]
    C -->|"take frees capacity"| F
~~~

### Bounded Queues

Example ArrayBlockingQueue with capacity 100:

~~~java
BlockingQueue<Order> channel = new ArrayBlockingQueue<>(100);
~~~

The queue holds at most 100 elements at a time. If consumers are slow, producers block at put or must handle false returned by offer.

Benefits:

- Caps the number of objects waiting in the queue.
- Limits backlog along an edge.
- Applies backpressure to producers when using put or timed offer.
- Makes memory sizing more predictable.

### Unbounded Queues

Some queues lack a practical capacity limit. Example:

~~~java
BlockingQueue<Order> channel = new LinkedBlockingQueue<>();
~~~

The no-arg constructor of LinkedBlockingQueue defaults to a huge bound (`Integer.MAX_VALUE`). If a producer consistently outpaces consumers, the queue backlog grows until the JVM runs out of memory.

An unbounded queue can make a system appear stable briefly because producers never block, yet it only delays overload symptoms. Latency climbs and memory pressure accumulates behind the scenes.

### Element-Count Capacity Does Not Always Bound Memory

A capacity of 1,000 records does not guarantee small, fixed memory usage. A record might hold a few bytes or tens of megabytes.

For highly variable payload sizes, add limits on total in-flight bytes, cap record sizes, or store large payloads off-heap/externally and enqueue only references.

## 3. Choosing the Right Implementation

| Implementation | Characteristics | Best suited for |
|---|---|---|
| ArrayBlockingQueue | Fixed array, bounded, FIFO; optional fairness | Simple bounded channels with stable capacity |
| LinkedBlockingQueue | Linked nodes; bounded if capacity given, otherwise practically unbounded | Workloads needing linked queues and configurable capacity |
| SynchronousQueue | Stores zero elements; every put pairs with a take | Direct handoff between producer and consumer |
| PriorityBlockingQueue | Retrieves by comparator/priority, not FIFO; unbounded | Prioritized tasks, not for bounded capacity |
| DelayQueue | Retrieves only expired-delay elements; unbounded | Time-eligible tasks |
| LinkedBlockingDeque | Double-ended queue, can be capacity-bounded | Put/take at both ends or controlled work-stealing |

### ArrayBlockingQueue

~~~java
BlockingQueue<Event> channel = new ArrayBlockingQueue<>(500);
~~~

Uses a fixed-size array. Capacity never grows at runtime. Provides a constructor accepting a fairness flag:

~~~java
BlockingQueue<Event> fairChannel =
    new ArrayBlockingQueue<>(500, true);
~~~

Fairness prioritizes longer-waiting threads under contention. It can reduce throughput relative to non-fair mode; enable it only when thread fairness between producers/consumers is worthwhile.

### LinkedBlockingQueue

~~~java
BlockingQueue<Event> channel = new LinkedBlockingQueue<>(500);
~~~

Pass an explicit capacity to enforce bounds. Linked queues carry per-node overhead and allocations; they are not automatically faster than ArrayBlockingQueue.

### SynchronousQueue

~~~java
BlockingQueue<Task> handoff = new SynchronousQueue<>();
~~~

SynchronousQueue has capacity 0. A put completes only when a consumer accepts the matching element. It represents a rendezvous/handoff rather than a buffer. Use it when producers should hand work directly to a ready worker.

### Choose Queues Beyond Just the Name

Evaluate capacity, memory allocation, fairness, throughput, latency, contention, payload size, and shutdown behavior. A queue is part of the edge contract; swapping implementations changes buffering and scheduling behavior.

## 4. Blocking Operations vs. Non-Blocking Operations

### put and take

~~~java
channel.put(event);       // Waits if queue is full.
Event event = channel.take(); // Waits if queue is empty.
~~~

put and take fit when producers/consumers may block and backpressure is propagated by blocking threads. Both can throw InterruptedException.

### offer and poll

~~~java
boolean accepted = channel.offer(event);
Event event = channel.poll();
~~~

These two methods do not wait. The producer must decide what to do if accepted is false: retry, pause the source, spill to an overflow store, or reject per contract.

### Timed offer and poll

~~~java
boolean accepted = channel.offer(event, 200, TimeUnit.MILLISECONDS);
Event event = channel.poll(200, TimeUnit.MILLISECONDS);
~~~

Timed operations are useful when bounded waiting is desired. Timeouts must align with end-to-end deadlines; if each offer times out after 200 ms yet the caller retries infinitely, total duration remains unbounded.

### remainingCapacity Is Not a Reservation

Do not write:

~~~java
if (channel.remainingCapacity() > 0) {
    channel.put(event);
}
~~~

Between checking and calling put, another thread can take the last slot. This is a check-then-act race condition. Call offer or put directly so the queue handles concurrency atomically.

remainingCapacity is only a point-in-time observation and does not guarantee the next enqueue will succeed immediately.

### drainTo for Batch Retrieval

~~~java
List<Event> batch = new ArrayList<>(100);
channel.drainTo(batch, 100);
~~~

drainTo transfers up to the specified number of elements into a collection. Batching reduces take overhead and can boost sink efficiency. However, clarify:

- Is the batch committed atomically?
- If processing fails mid-batch, which elements are retried?
- Does the source acknowledge per record or per batch?
- How does batch size affect latency and memory?

## 5. Capacity and Backpressure

Backpressure slows upstream down when downstream cannot accept more work. With a bounded BlockingQueue, put blocks when full, indirectly throttling producer speed to consumer speed.

### Producer and Consumer Rate Example

Suppose:

- Producer emits 1,000 records/second.
- Consumer processes 800 records/second.
- Queue capacity is 2,000 records.

Backlog grows by 200 records/second on average under sustained load. Without changes, the queue fills in roughly:

\[
2000 / (1000 - 800) = 10 \text{ seconds}
\]

Afterward, the producer blocks on put. The queue does not make the consumer faster; it merely absorbs bursts for a finite interval.

### Little's Law for Buffer Sizing

In a steady-state system:

\[
L = \lambda W
\]

Where:

- $L$ is the average number of elements in the system.
- $\lambda$ is the average throughput.
- $W$ is the average time an element spends in the system.

If throughput is 500 records/second and average queue wait is 0.2 seconds, the average queued count is around 100. This is a reference average, not maximum capacity.

Capacity needs headroom for bursts, yet over-sizing allows long-lived backlogs and raises tail latency. Size according to SLAs, payload sizes, burst profiles, and recovery requirements.

### Queue Full: Choosing an Overflow Policy

| Policy | Behavior | When suitable |
|---|---|---|
| Block | Wait for consumer to free space | Zero record loss allowed, producer can block |
| Timed offer | Wait up to deadline then return false | Deadlines or timeouts needed |
| Pause upstream | Temporarily stop polling/reading source | Source supports pause/resume |
| Spill to durable storage | Write backlog to durable storage | Large bursts, data must be preserved |
| Reject | Refuse record with feedback | API can signal caller to retry |
| Drop | Discard records by rule | Only for telemetry/lossy streams explicitly allowed |

Never choose drop for orders, financial transactions, or lossless events unless the contract explicitly permits it.

### Where Can Backpressure Stall?

When a producer thread calls put, it blocks on the queue. However, if the producer runs inside a small thread pool and every thread blocks trying to enqueue, tasks needed to drain the queue may have no available threads left. This causes thread starvation/deadlock.

Do not run mutually dependent producers and consumers on the same small executor if producers can block. Separate executors or use non-blocking admission/demand mechanisms.

## 6. Producer-Consumer with One Producer and One Consumer

Short example:

~~~java
BlockingQueue<String> channel = new ArrayBlockingQueue<>(3);

Thread producer = new Thread(() -> {
    try {
        channel.put("A");
        channel.put("B");
        channel.put("C");
        channel.put("STOP");
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

Thread consumer = new Thread(() -> {
    try {
        while (true) {
            String value = channel.take();
            if ("STOP".equals(value)) {
                break;
            }
            System.out.println("Consume " + value);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

consumer.start();
producer.start();
~~~

This is a brief illustration. Using the string STOP as a sentinel is only safe if STOP cannot be valid data. If the producer is interrupted before enqueueing STOP, the consumer can wait forever; the next section uses a dedicated message type and sends the stop signal inside finally.

## 7. Termination Signals and Poison Pills

BlockingQueue has no close or complete method. An empty queue does not indicate whether the producer finished or simply has no data momentarily.

A common pattern is placing a **poison pill** or stop message into the queue. When a consumer reads the marker, it exits its loop.

### Using Distinct Message Types

~~~java
sealed interface Message permits Data, Stop {}

record Data(Order order) implements Message {}

enum Stop implements Message {
    INSTANCE
}
~~~

Data and Stop are distinct types, making it impossible to confuse a valid Order with the termination marker.

### Order of Sending Stop Markers

With one producer and one consumer:

1. Producer enqueues all data.
2. Producer enqueues Stop after the data.
3. Consumer reads in FIFO order.
4. Consumer processes all data preceding Stop and then terminates.

With multiple consumers, one Stop is needed per active consumer. A single Stop terminates only one consumer.

With multiple producers, a coordinator must wait for all producers to finish before sending Stop. If one producer sends Stop while another is still enqueueing, a consumer could read Stop and exit before later data arrives.

### Stop Markers and Failures

Poison pills work for graceful shutdown. If consumers have died or stopped draining, a producer can block indefinitely trying to enqueue Stop into a full queue. Production systems need supervision monitoring workers and forced shutdown/interruption mechanisms.

Stop markers are not durable. A process crash loses both the queue and any markers in heap.

## 8. Java 17: Bounded Channel with Multiple Consumers

The following example uses one producer, three consumers, and an ArrayBlockingQueue of capacity 4. Distinct message types separate data from the stop marker. The producer sends markers in a finally block; even if interrupted mid-production, it attempts to send enough markers so consumers can finish after draining already-enqueued data.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    record Order(int id, String customerId, long amountCents) {}

    sealed interface Message permits Data, Stop {}

    record Data(Order order) implements Message {}

    enum Stop implements Message {
        INSTANCE
    }

    static void process(int workerId, Order order) {
        System.out.printf(
            "worker=%d order=%d customer=%s amount=%d%n",
            workerId, order.id(), order.customerId(), order.amountCents()
        );
    }

    static void consume(
            int workerId,
            BlockingQueue<Message> channel) {
        try {
            while (true) {
                Message message = channel.take();
                if (message == Stop.INSTANCE) {
                    return;
                }

                Data data = (Data) message;
                process(workerId, data.order());
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void sendStopUninterruptibly(
            BlockingQueue<Message> channel,
            int consumerCount) {
        boolean interrupted = false;

        for (int i = 0; i < consumerCount; i++) {
            boolean sent = false;
            while (!sent) {
                try {
                    channel.put(Stop.INSTANCE);
                    sent = true;
                } catch (InterruptedException e) {
                    interrupted = true;
                }
            }
        }

        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    static void produce(
            BlockingQueue<Message> channel,
            int consumerCount) {
        boolean interrupted = false;
        try {
            for (int i = 1; i <= 12; i++) {
                Order order = new Order(i, "customer-" + (i % 3), i * 100L);
                channel.put(new Data(order));
            }
        } catch (InterruptedException e) {
            interrupted = true;
        } finally {
            // Each consumer needs one marker to exit.
            // Helper waits for queue space and restores interrupt status afterward.
            boolean wasInterrupted = Thread.interrupted();
            sendStopUninterruptibly(channel, consumerCount);
            if (interrupted || wasInterrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int consumerCount = 3;
        BlockingQueue<Message> channel = new ArrayBlockingQueue<>(4);

        Thread[] consumers = new Thread[consumerCount];
        for (int i = 0; i < consumerCount; i++) {
            int workerId = i + 1;
            consumers[i] = new Thread(
                () -> consume(workerId, channel),
                "consumer-" + workerId
            );
            consumers[i].start();
        }

        Thread producer = new Thread(
            () -> produce(channel, consumerCount),
            "producer"
        );
        producer.start();

        producer.join();
        for (Thread consumer : consumers) {
            consumer.join();
        }
    }
}
~~~

### How It Works

1. The queue holds at most four messages at a time.
2. The producer calls put, naturally blocking when the queue is full.
3. Three consumers concurrently call take; each data message is picked up by one consumer.
4. Once the producer finishes emitting data, it sends three Stop markers.
5. Each consumer receives one Stop and exits.
6. Main joins the producer and all consumers to wait for program completion.

### Ordering in the Example

ArrayBlockingQueue preserves FIFO by successful enqueue order. With three consumers, however, start or completion order of process may differ from enqueue order. For example, order 4 might finish before order 3 if order 3's worker runs slower.

If ordered output is required, process sequentially or add a sequence/reorder buffer downstream. A FIFO queue alone does not guarantee completion order across multiple consumers.

### Limitations of the Example

- The queue resides in heap and loses data on a process crash.
- The example lacks source offsets, checkpoints, or sink commits.
- The demo consumer has no business error handling; production needs error channels and worker supervision.
- If a consumer dies abnormally, the producer can block on a full queue; a coordinator must detect this and halt the producer.
- Stop markers describe graceful completion, not forced cancellation.
- If a consumer is interrupted, it exits its loop; a record already taken but unprocessed may require replay from a durable source.

## 9. Multiple Producers and Multiple Consumers

### Multiple Producers

Multiple producers can concurrently call put on a single BlockingQueue. The queue preserves thread-safety and FIFO in actual enqueue order.

However, if producer A emits event sequences 1 and 3 while producer B emits sequence 2, thread interleaving does not necessarily yield 1, 2, 3. If ordering by key or sequence is required, route or sort explicitly.

### Multiple Consumers

Multiple consumers compete to take elements from the same queue. Each element is taken by only one consumer, yet completion times do not follow FIFO.

This model fits when:

- Records are independent.
- Global sequential processing is not required.
- The sink supports concurrent writes or appropriate partitioning.
- Side effects are idempotent if retries/redeliveries can occur.

### One Shared Queue or One Queue Per Partition?

| Design | Pros | Cons |
|---|---|---|
| Shared queue | Simple, workers take work when idle | Does not preserve per-key order; queue contention |
| Per-partition/key queue | Easy to preserve ordering and state affinity | More queues, complex load distribution and lifecycle |
| Per-worker queue | Low contention with good routing | Load imbalance if one worker gets too much |

If state is partitioned by customerId, per-partition/key queues ensure all events for the same customer reach the same owner. Using a shared queue with multiple consumers allows two events for the same customer to run concurrently.

### Poison Pills with Multiple Producers

A coordinator must know all producers have finished before sending stop markers:

~~~text
start all producers
wait for all producers to finish
send one Stop per consumer
wait for all consumers to finish
~~~

Do not let each producer send a marker independently if that marker could terminate a worker while other producers still have data. With multiple independent sources, use a producer completion counter or supervisor to issue the single shutdown signal.

## 10. Ordering and Fairness

### Queue FIFO

ArrayBlockingQueue and LinkedBlockingQueue preserve FIFO in successful enqueue order. That FIFO order does not automatically establish business event order across competing producers.

### Thread Fairness

Queues such as ArrayBlockingQueue allow enabling fairness. Fairness prioritizes longer-waiting threads under contention. It is not a business-event ordering guarantee and can lower throughput.

### Preserving Per-Key Ordering

One design approach:

1. Choose a partition key, such as customerId.
2. Use a stable partitioner to route the same key to the same queue/worker.
3. Process sequentially within each partition.
4. Allow different partitions to run in parallel.

If a hot key overloads a partition, a specialized strategy is needed. You cannot split the same key across multiple workers while preserving sequential state without mergeable computations or a synchronization protocol.

### Sequences and Reorder Buffers

When parallel processing must emit ordered output:

~~~text
Input sequence:     1, 2, 3, 4
Worker completion:  2, 4, 1, 3
Ordered output:     1, 2, 3, 4
~~~

A reorder buffer needs element and byte caps, timeouts for missing sequences, and explicit gap policies. If an earlier sequence stalls, later outputs must wait; that is head-of-line blocking.

## 11. Interrupts, Cancellation, and Shutdown

put and take operations can be interrupted. InterruptedException is a cooperative signal telling a thread to stop waiting and clean up.

### Never Swallow Interrupts

Standard pattern:

~~~java
try {
    Message message = channel.take();
    process(message);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Never catch InterruptedException and ignore it. If unable to propagate the exception, restore the interrupt status or relay the cancellation signal to the coordinator.

### Graceful Shutdown

1. Stop accepting new inputs from the source.
2. Wait for producers to finish or stop emitting new records.
3. Send one Stop marker per consumer.
4. Wait for consumers to drain all data before the marker.
5. Flush and commit the sink.
6. Commit source offsets/checkpoints.
7. Close executors, clients, and resources.

Stop markers only exit the consumer loop. They do not flush sinks or commit source offsets; those belong to the completion protocol.

### Forced Cancellation

When the shutdown deadline expires:

- Interrupt workers blocked in put/take or interruptible I/O.
- Cancel running tasks via cooperative cancellation.
- Never ACK records without a durable outcome.
- Close resources and retain checkpoint/replay positions for recovery.

Interrupts do not guarantee halting every I/O call or computation. Underlying APIs must support cancellation or timeouts.

### Shutdown Races Between Producers and Consumers

If a producer sends Stop before all producers finish, trailing data can be stranded behind the marker. If a consumer is interrupted before draining the queue, remaining heap messages may go unprocessed. A supervisor must decide whether to resume, replay, or fail the job.

## 12. Error Handling and Retries

BlockingQueue only transports messages; it does not decide error handling.

### Errors in Consumers

Consumers must distinguish:

- Permanent record errors: route the record to a DLQ or rejection sink.
- Transient dependency errors: retry with backoff and limits.
- Worker/invariant errors: notify the supervisor and potentially restart the worker/partition.

Never let exceptions escape a worker without supervision. If a worker dies, consumer count drops and the queue can fill up, blocking producers indefinitely.

### Records Taken That Fail Processing

take removes the message from the queue. If a consumer crashes after take but before committing the sink, an in-memory queue does not automatically return the message.

To avoid losing records:

- Keep source offsets unacknowledged until the sink commits.
- Or log messages to durable storage before enqueueing.
- Use event IDs/idempotency keys so replays are safe.
- Use bounded retry queues or let the source replay.

Do not equate taking a message with successfully processing it.

### Do Not Sleep Workers for Long Retries

If a consumer calls Thread.sleep while waiting on backoff, that worker slot remains occupied without processing records. For long retry delays, move retries to a scheduler/delayed queue or source retry mechanism. Retry queues need bounded capacity and deadlines.

### DLQs Can Fill Up Too

If the error sink is slow or unavailable, the consumer must not silently drop failures. Enforce backpressure, durable overflow policies, and alerts. Never ACK the source before the failed record is durably handed off.

## 13. BlockingQueue Is Not a Durable Broker

| Capability | BlockingQueue | Durable broker/log |
|---|---|---|
| Thread-safe handoff | Yes | Yes |
| Bounded in-memory capacity | Depends on implementation | May have separate quotas/retention |
| Data survives process crash | No | Typically yes |
| Replay by offset | Not built-in | Typically yes |
| Consumer groups/partition ownership | Not built-in | Broker-dependent |
| Durable ACK/commit | No | Dedicated mechanisms |
| Exactly-once transactions | Not built-in | System and sink integration dependent |
| Backpressure | Blocking/timed operations | Pause, demand, quotas, or flow control |

BlockingQueue fits connecting stages within one JVM as a bounded buffer or thread handoff. When data must survive restarts, support replay, distribute across hosts, or serve independent consumers, use a durable broker/log or state store.

### BlockingQueue vs. Reactive Streams

BlockingQueue applies backpressure by blocking threads or requiring callers to handle offer=false. Reactive Streams expresses demand via request(n), letting the publisher know how many elements the subscriber is ready to accept.

| Criterion | BlockingQueue | Reactive Streams |
|---|---|---|
| Mechanism | put/take, offer/poll | Publisher/Subscriber/Subscription |
| Waiting | Usually blocks threads | Can orchestrate asynchronously |
| Demand | Inferred from capacity and consumer progress | Explicitly expressed via request(n) |
| Capacity | Queue capacity | Operator/runtime buffer policies |
| Cancellation | Interrupts/flags and custom lifecycle | cancel subscription |
| Best suited for | In-JVM thread handoff | Asynchronous streams with backpressure contracts |

Do not treat BlockingQueue like an asynchronous stream API if producers cannot block and no pause or admission-control mechanism exists.

## 14. Observability and Testing Bounded Channels

Useful metrics:

| Metric | Meaning |
|---|---|
| queue_depth | Number of waiting elements |
| queue_capacity | Configured capacity |
| queue_utilization | queue_depth / queue_capacity |
| enqueue_wait_seconds | Time producers spend waiting on put/offer |
| enqueue_rejected_total | Count of failed offers or overflows |
| dequeue_wait_seconds | Time consumers spend waiting on take |
| consumer_processing_seconds | Record processing time |
| in_flight_records | Records taken but not yet settled |
| worker_active_count | Active consumer count |
| worker_failure_total | Count of worker failures |
| oldest_message_age | Age of the oldest waiting message |

Persistently high queue utilization usually signals consumer capacity below input rate or key skew. An always-empty queue may signal a slow source or excess consumers; an empty queue is not always an error.

### Test Cases

1. put into an empty queue and take retrieves the exact element.
2. put on a full queue blocks until space opens.
3. offer on a full queue returns false.
4. timed offer returns false upon expiration.
5. take on an empty queue waits until an element arrives or interrupted.
6. Multiple consumers competing: each message is received by only one consumer.
7. Multiple producers enqueueing: queue structure stays intact.
8. Sending enough Stop markers: all consumers terminate.
9. Producers finish before Stop is sent: data is processed before markers.
10. A consumer crashes after take: source stays unacknowledged for replay.
11. Full queue and slow sink: producer experiences backpressure or pauses per policy.
12. Interrupt during put/take: thread handles interruption and cleans up.

### Invariants

- queue_depth never exceeds capacity.
- Null is never enqueued.
- Each data message is received by one consumer per successful enqueue.
- Stop is never sent before all producers have stopped emitting data.
- Stop marker count matches the number of consumers to terminate.
- Source only ACKs after durable output or durable error handoff.
- The queue is never used as sole storage if crash recovery is required.
- Bounded capacity and overflow policies are explicitly configured.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using LinkedBlockingQueue without capacity | Backlog grows and may exhaust heap | Pass capacity explicitly |
| Overly large capacity | Tail latency and memory grow | Size by bursts/SLAs and bytes |
| Checking remainingCapacity before put | Race condition | Call offer/put directly |
| Dropping on full queue without contract | Data loss | Block, pause, spill, or reject explicitly |
| Running producer/consumer on tiny pool | Thread starvation/deadlock | Separate executors or non-blocking admission |
| One Stop for multiple consumers | Only one worker exits | Send one marker per consumer |
| Sending Stop before other producers finish | Trailing data left behind marker | Coordinator awaits all producers |
| Sentinel colliding with valid data | Consumer exits prematurely | Distinct message types |
| Assuming FIFO guarantees completion order | Out-of-order output with multiple consumers | Sequencing or per-key sequential processing |
| Swallowing InterruptedException | Unresponsive shutdown | Restore interrupt status and clean up |
| Treating take as ACK | Crashes can lose records | ACK after sink commit |
| Retrying via sleep inside consumer | Shrinks worker capacity | Delayed retry scheduler/queue |
| Assuming in-memory queue survives crashes | Entire heap backlog lost | Durable broker/log |

## 16. Applied Exercises

### Exercise 1 — Choosing Capacity

A producer emits 2,000 events/second, and a consumer processes 1,500 events/second during a 4-second burst. Estimate the added backlog assuming no other changes. Pick a capacity with headroom and explain why capacity alone cannot solve sustained overload.

### Exercise 2 — Choosing an Implementation

Compare ArrayBlockingQueue(1,000), LinkedBlockingQueue(1,000), and SynchronousQueue for three scenarios: batch processing, direct worker handoff, and a workload needing fixed queue capacity.

### Exercise 3 — Queue Full

An HTTP handler cannot block for long when enqueueing. Design a timed offer, response on full queue, and upstream retry strategy without causing a retry storm.

### Exercise 4 — Multiple Producers

Producer A emits sequences 1, 3, 5; producer B emits sequences 2, 4, 6. Why doesn't a single FIFO queue guarantee the consumer sees 1..6? Propose a way to preserve global or per-key ordering.

### Exercise 5 — Multiple Consumers and State

Three consumers concurrently process balance-update events for an account. Describe potential races and design a partitioned/keyed queue to keep ordering per account.

### Exercise 6 — Poison Pills

There are 4 producers and 3 consumers. Who is responsible for sending Stop? Why shouldn't each producer send a Stop when it finishes? Describe the shutdown protocol.

### Exercise 7 — Crash After take

A consumer takes a message from the queue and the process crashes before the sink commits. Why doesn't the message return to the queue automatically? Design source ACK/replay and idempotency for recovery.

### Exercise 8 — Interruption

A producer is interrupted while the queue is full. Describe how to halt data emission, safely deliver stop markers, restore interrupt status, and await consumer termination.

### Pre-Deployment Checklist for BlockingQueue Channels

- Does the queue implementation enforce a finite capacity matching needs?
- Was capacity sized for bursts, latency, and payload sizes?
- Does the producer use put, offer, or timed offer per contract?
- When full, will the queue block, pause, spill, reject, or drop?
- Do producers and consumers run on executors with enough threads?
- Do data messages and stop markers use distinct types?
- Does the coordinator await all producers before sending Stop?
- Are enough Stop markers sent for all consumers needing termination?
- Is ordering FIFO enqueue, per-key, or requiring a sequence/reorder buffer?
- Do worker failures and interruptions have supervision/cleanup?
- Does source ACK happen only after sink commit or durable error handoff?
- Is there a durable source for replay on process crash?
- Do metrics track depth, wait time, utilization, and oldest message age?

BlockingQueue is a direct way to represent data channels between Java threads. Finite capacity bounds backlogs and creates backpressure; put/take offer simple waiting mechanics; stop markers and interruption support producer-consumer lifecycles. A sound design also requires capacity/overflow policies, ordering contracts, worker supervision, and completion protocols. Because an in-memory queue resides only in RAM, any data requiring crash recovery must still rely on durable sources or sinks and be acknowledged only after durable outcomes.
