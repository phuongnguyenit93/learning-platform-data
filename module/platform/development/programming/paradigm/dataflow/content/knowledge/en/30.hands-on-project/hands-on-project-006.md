# Building a Bounded BlockingQueue Pipeline with Explicit Termination

A producer-consumer pipeline often generates data at a different rate than it processes it. If producers emit faster than consumers can process, an unbounded queue can accumulate more and more objects in the heap, increasing garbage collection pressure and eventually causing OutOfMemoryError. If the queue is too small or termination is ambiguous, producers may block forever, consumers may exit prematurely, or the program may fail to terminate.

This project builds a Java 17 pipeline using a bounded BlockingQueue. Multiple producers submit work items into the queue; multiple consumers take and process them. When the queue is full, producers wait via blocking rather than continuing to accumulate data. Once all producers finish, the coordinator sends one poison pill per consumer to signal termination explicitly.

This lesson belongs to the **Hands-on Projects** chapter of the DATAFLOW_PROGRAMMING module. It focuses on bounded buffer design, backpressure, producer-consumer synchronization, terminating multiple consumers, interruption handling, and testing pipeline invariants.

## 1. Project Objectives

After completing this project, you can:

1. Build a producer-consumer pipeline using Java BlockingQueue.
2. Choose ArrayBlockingQueue to bound the number of elements held in the buffer.
3. Explain backpressure when producers are faster than consumers.
4. Run multiple producers and consumers concurrently.
5. Distinguish an empty queue, a full queue, and a terminated queue.
6. Design a poison pill with its own distinct data type.
7. Guarantee termination signals are sent only after all producers have stopped.
8. Send the exact number of poison pills for multiple consumers.
9. Use interruption for controlled pipeline cancellation.
10. Measure queue depth, throughput, and wait time.
11. Test for zero dropped records, zero duplicate processing, and clean termination without hangs.
12. Extend the project with retries, a dead-letter queue, and graceful shutdown.

## 2. Problem to Solve

Build a pipeline processing WorkItem with the initial configuration:

| Component | Value |
| --- | ---: |
| Producers | 3 |
| Consumers | 2 |
| Items per producer | 10 |
| Queue capacity | 5 |
| Expected total items | 30 |

Each producer creates 10 items. Consumers take items from the queue and process them. The queue may hold at most 5 items at a time. When the queue is full, a producer's put call must wait until a consumer removes an item.

After all three producers finish, the program must send two STOP signals. Each consumer receives one signal and exits. The main thread waits for producers and consumers to finish before printing results.

### 2.1. Completion Conditions

- Exactly 30 data items are produced in a normal run.
- Each item has a unique identity given by the pair producerId and sequence.
- The queue never exceeds capacity 5.
- Consumers process only data items, never treating STOP as business data.
- Never send STOP while any producer is still active.
- Exactly one STOP per consumer.
- The program terminates after all consumers have received STOP.
- Do not use busy-wait loops to poll the queue.

## 3. Overall Architecture

~~~mermaid
flowchart LR
    P1["Producer 1"] --> Q["ArrayBlockingQueue<br/>capacity = 5"]
    P2["Producer 2"] --> Q
    P3["Producer 3"] --> Q
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    C1 --> S["Processing result"]
    C2 --> S
    M["Coordinator"] -->|Start producers| P1
    M -->|Start consumers| C1
    M -->|After all producers join: STOP x N| Q
~~~

The queue is the data-exchange boundary between the two task groups. Producers do not need to know which consumer receives an item. Consumers do not need to know which producer created an item beyond metadata inside WorkItem.

The coordinator manages the lifecycle:
1. Start consumers.
2. Start producers.
3. Wait for all producers to finish.
4. Enqueue STOP messages into the queue.
5. Wait for all consumers to finish.
6. Report processed counts.

## 4. Why Use BlockingQueue?

BlockingQueue provides built-in synchronization operations:

| Method | When queue is full/empty | Usage |
| --- | --- | --- |
| put(item) | Blocks if full | Producer needs backpressure |
| take() | Blocks if empty | Consumer waits for data |
| offer(item) | Returns false if full | Does not want to wait |
| offer(item, timeout, unit) | Waits up to timeout | Bounded wait time needed |
| poll() | Returns null if empty | Non-blocking read |
| poll(timeout, unit) | Waits up to timeout | Consumer needs timeout |

In this project, use put and take. Producers block when the buffer is full; consumers block when the buffer is empty. The JVM and queue coordinate waking threads when state changes.

Do not poll queue.isEmpty() in a tight loop before calling poll. That wastes CPU and introduces a race condition: queue state can change right after the check.

## 5. Choosing a Bounded Buffer

ArrayBlockingQueue has a fixed capacity set at creation:

~~~java
BlockingQueue<WorkItem> queue = new ArrayBlockingQueue<>(5);
~~~

Capacity must be greater than 0. Once created, the queue never grows automatically.

Benefits:
- Limits the number of queued items in memory.
- Applies natural backpressure to producers.
- Helps estimate an upper bound on buffered elements.
- Makes overload behavior explicit.

Capacity is not the limit on total items in the entire pipeline. Beyond the queue, items may be actively processed by consumers, held temporarily in producers, or buffered in sources/sinks. With C consumers, up to C items may be in processing; thus a simple estimate for items held by the queue and consumers is capacity + consumerCount, excluding copies and other buffers.

### 5.1. Fairness Between Threads

ArrayBlockingQueue lets you pick a fair or non-fair lock via its constructor. Fair mode favors longer-waiting threads via lock fairness, though it can reduce throughput. The project uses non-fair by default to keep the example simple. Enable fair mode only when fairness is justified by measurements or semantics.

## 6. Backpressure When the Queue Is Full

Suppose producers generate 100 items/second while consumers process only 60 items/second. The queue fills up. With a finite queue, once full, producers must wait at put.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    P->>Q: put(item 1)
    P->>Q: put(item 2)
    P->>Q: put(item 3)
    Note over Q: Queue reaches capacity
    P->>Q: put(item 4)
    Note over P: Producer blocks
    C->>Q: take()
    Q-->>P: Capacity becomes available
    P->>Q: put(item 4) completes
~~~

Here, backpressure propagates backward from consumer to producer through blocking operations. Producers slow their emission rate down to the rate at which the queue drains.

This protects memory, with trade-offs:
- Producers may hold resources while waiting.
- If producer threads share a pool with consumers, starvation risk arises.
- If downstream stops working, producers can block indefinitely.
- Overall pipeline throughput is bounded by the slowest stage.

A bounded queue does not make a system handle sustained overload by itself. It turns overload into a bounded waiting point that the system can control.

## 7. Data Model and Termination Signal

Do not use null as a termination signal because BlockingQueue forbids null. Do not use a business value like a negative number or empty string as a sentinel if that value could be valid data.

Use a message type with two explicit states:

~~~java
enum Kind {
    DATA,
    STOP
}

record WorkItem(Kind kind, int producerId, int sequence) {
    static WorkItem data(int producerId, int sequence) {
        return new WorkItem(Kind.DATA, producerId, sequence);
    }

    static WorkItem stop() {
        return new WorkItem(Kind.STOP, -1, -1);
    }
}
~~~

STOP is not a business WorkItem. It is a control message telling consumers to exit their loop.

If the system needs arbitrary payloads, use a sealed interface with Data and Stop as separate records. That lets the compiler and pattern matching distinguish message kinds cleanly.

## 8. Rules for Sending Poison Pills with Multiple Producers

The most critical part of the project is the shutdown sequence.

Right:
1. Start consumers.
2. Start all producers.
3. Wait for all producers to finish via join.
4. Coordinator sends one STOP per consumer.
5. Wait for all consumers to finish.

Wrong:
- Each producer sends STOP as soon as that producer finishes.
- Sending STOP immediately after starting producers.
- Sending only one STOP when there are multiple consumers.
- Sending STOP before the last producer finishes.

If producer A sends STOP while producer B still has data, a consumer could pick up STOP and exit before B finishes sending all items. Remaining items might then go unprocessed.

With N consumers, send N STOPs. Each consumer exits immediately upon taking its first STOP. Because an exited consumer cannot take another STOP, the remaining STOPs will be picked up by the other consumers.

## 9. Implementing the Project in Java 17

Create BoundedQueuePipeline.java. The code below is a complete program using three producers, two consumers, and an ArrayBlockingQueue of capacity 5.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;

public class BoundedQueuePipeline {
    private static final int PRODUCER_COUNT = 3;
    private static final int CONSUMER_COUNT = 2;
    private static final int ITEMS_PER_PRODUCER = 10;
    private static final int QUEUE_CAPACITY = 5;

    enum Kind {
        DATA,
        STOP
    }

    record WorkItem(Kind kind, int producerId, int sequence) {
        static WorkItem data(int producerId, int sequence) {
            return new WorkItem(Kind.DATA, producerId, sequence);
        }

        static WorkItem stop() {
            return new WorkItem(Kind.STOP, -1, -1);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<WorkItem> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);

        LongAdder processed = new LongAdder();
        AtomicReference<Throwable> producerFailure =
            new AtomicReference<>();

        List<Thread> producers = new ArrayList<>();
        List<Thread> consumers = new ArrayList<>();

        try {
            // Start consumers first so producers always have active receivers.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                Thread consumer = new Thread(
                    () -> consume(queue, processed),
                    "consumer-" + i
                );
                consumers.add(consumer);
                consumer.start();
            }

            // Start all producers.
            for (int i = 0; i < PRODUCER_COUNT; i++) {
                final int producerId = i;
                Thread producer = new Thread(
                    () -> produce(
                        queue,
                        producerId,
                        ITEMS_PER_PRODUCER,
                        producerFailure
                    ),
                    "producer-" + producerId
                );
                producers.add(producer);
                producer.start();
            }

            // Wait until no producer can enqueue more data.
            for (Thread producer : producers) {
                producer.join();
            }

            // One control message for each consumer.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                queue.put(WorkItem.stop());
            }

            // Wait until every consumer has received its STOP message.
            for (Thread consumer : consumers) {
                consumer.join();
            }
        } catch (InterruptedException interrupted) {
            // Cancellation path: stop workers and preserve interrupt status.
            producers.forEach(Thread::interrupt);
            consumers.forEach(Thread::interrupt);
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        Throwable failure = producerFailure.get();
        if (failure != null) {
            throw new IllegalStateException(
                "A producer failed; inspect source progress before restart",
                failure
            );
        }

        int expected = PRODUCER_COUNT * ITEMS_PER_PRODUCER;
        System.out.println("expected=" + expected);
        System.out.println("processed=" + processed.sum());
        System.out.println("queueCapacity=" + QUEUE_CAPACITY);
    }

    private static void produce(
            BlockingQueue<WorkItem> queue,
            int producerId,
            int itemCount,
            AtomicReference<Throwable> producerFailure) {

        try {
            for (int sequence = 0; sequence < itemCount; sequence++) {
                WorkItem item = WorkItem.data(producerId, sequence);

                // Blocks while the bounded queue is full.
                queue.put(item);
            }
        } catch (InterruptedException interrupted) {
            producerFailure.compareAndSet(null, interrupted);
            Thread.currentThread().interrupt();
        } catch (RuntimeException failure) {
            producerFailure.compareAndSet(null, failure);
        }
    }

    private static void consume(
            BlockingQueue<WorkItem> queue,
            LongAdder processed) {

        try {
            while (true) {
                // Blocks while the queue is empty.
                WorkItem item = queue.take();

                if (item.kind() == Kind.STOP) {
                    return;
                }

                process(item);
                processed.increment();
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static void process(WorkItem item) {
        // Replace with the actual transformation or sink operation.
        System.out.printf(
            "%s processed producer=%d sequence=%d%n",
            Thread.currentThread().getName(),
            item.producerId(),
            item.sequence()
        );
    }
}
~~~

### 9.1. Running the Program

Using JDK 17:

~~~text
javac BoundedQueuePipeline.java
java BoundedQueuePipeline
~~~

Log output from the two consumers will interleave depending on thread scheduling. The summary lines in a normal run must show:

~~~text
expected=30
processed=30
queueCapacity=5
~~~

Processing order is not guaranteed globally by producerId or sequence. The queue maintains FIFO order based on enqueue order; since multiple producers contend, enqueue order can differ between runs.

## 10. Reading the Execution Flow

### 10.1. Consumers Start First

Consumers immediately call take and wait if the queue has no data yet. When a producer puts the first item, a consumer wakes up to receive it.

Starting consumers first prevents producers from waiting a long time if the queue fills up before receivers exist.

### 10.2. Producers Use put

Each producer creates a WorkItem and calls put. If the queue has space, the item is added. If the queue is full, the producer thread waits until a consumer removes an item.

Producers do not need to check size before put. Checking first and then putting gives no guarantee because queue state can change between the two operations.

### 10.3. Consumers Use take

Consumers call take. If the queue is empty, the thread waits. Upon receiving an item, the consumer distinguishes DATA from STOP.

For DATA, the consumer calls process and increments the processed counter. For STOP, the consumer exits the loop and the thread finishes.

### 10.4. Coordinator Waits for Producers

Joining each producer guarantees the coordinator enters the termination phase only after every producer thread has finished. No producer can enqueue further DATA after this point.

### 10.5. Coordinator Sends STOP

The coordinator uses put to send as many STOPs as there are consumers. If the queue is full, the coordinator waits until consumers drain some data. This ensures STOP never overwrites or discards waiting DATA.

### 10.6. Coordinator Waits for Consumers

Each consumer takes STOP and exits. Joining consumers ensures all consumers have stopped before the program reports results.

## 11. Invariants to Maintain

| Invariant | Meaning | How to verify |
| --- | --- | --- |
| queue size never exceeds capacity | Bounded buffer | Snapshot size vs. capacity |
| Every DATA has unique identity | Detect duplicates | producerId + sequence |
| No DATA after STOP | Producers finished before STOP was sent | Check lifecycle ordering |
| STOP count equals consumer count | All consumers exit | Count control messages |
| Consumers never process STOP as DATA | Control and data separated | Check kind |
| Every normal DATA processed once per run | No drops or duplicates on happy path | Compare expected vs. processed |
| Main exits only after consumers | No orphaned workers | Join all threads |

These invariants apply only to normal in-process runs. If the process is killed abruptly, the in-memory queue is lost with the process. Data recovery requires a durable source or log to replay from.

## 12. Measuring Queue Depth and Backpressure

You can record the following metrics:
- Queue depth: queue.size().
- Remaining capacity: queue.remainingCapacity().
- Processed total: LongAdder or counter.
- Producer blocked time: time around put.
- Consumer processing time: time around process.
- Throughput: processed items divided by elapsed time.

Example timing put:

~~~java
long startedAt = System.nanoTime();
queue.put(item);
long putDurationNanos = System.nanoTime() - startedAt;
~~~

putDurationNanos includes both performing the operation and waiting if the queue is full. To separate them, measure queue depth before put as a reference signal, noting that a snapshot does not guarantee exact state when put starts.

Use System.nanoTime() to measure durations. Do not use currentTimeMillis() for intervals because wall-clock time can be adjusted.

### 12.1. Occupancy Ratio

With fixed queue capacity:

\[
Occupancy = \frac{QueueDepth}{QueueCapacity}
\]

If capacity is 5 and the queue currently holds 4 items, occupancy is 80%.

This is a snapshot. The queue can change immediately after reading. Never use occupancy as a synchronization lock or condition to decide whether put can proceed.

## 13. Backpressure and Throughput

Suppose:
- Producers generate a total of 120 items/second.
- Two consumers each process an average of 50 items/second.
- Total processing capacity is around 100 items/second.

Over time, arrival rate exceeds service rate. The queue fills and producers must wait. A bounded queue brings the observed producer rate down toward the pipeline's consumption capacity.

If producers emit slower than consumers, the queue is usually empty and consumers spend time waiting. If rates are matched, the queue fluctuates around a level depending on bursts and scheduling.

Increasing capacity can absorb short bursts, but does not solve sustained insufficient capacity. When downstream is continuously slower, increase processing capacity, reduce per-item work, bound admission, or throttle the upstream source.

## 14. Why Not Arbitrarily Share One Thread Pool?

If consumers are submitted to a fixed thread pool and every worker in the pool blocks on take, unscheduled producer tasks cannot run to put data into the queue. This is thread starvation.

Similarly, if all workers running producers block on put while consumers have no threads to run on, the pipeline can deadlock.

Design guidelines:
- Use separate thread groups for producers and consumers in the project.
- Or ensure the executor has enough workers for both groups and never lets all workers wait on a condition only unscheduled tasks can satisfy.
- For blocking I/O tasks, separate the blocking executor from the CPU executor.
- Monitor active threads, queue wait, and blocked time.

## 15. Interruption and Pipeline Cancellation

Interruption is a cooperative mechanism to signal threads to stop. put and take throw InterruptedException when a thread is interrupted while waiting.

In the code:
- Producers record failure/cancellation, restore interrupt status, and exit.
- Consumers restore interrupt status and exit.
- If main is interrupted, main interrupts the workers and rethrows InterruptedException.

Cancellation may leave some items in the queue unprocessed. This is an emergency stop; never report the pipeline as completed successfully. In real systems, source offsets should only be committed up to durable progress so unfinished work can be replayed.

### 15.1. Graceful Shutdown vs. Immediate Cancellation

Graceful shutdown:
1. Stop accepting new inputs.
2. Wait for producers to finish.
3. Send STOP after DATA.
4. Wait for consumers to drain the queue.
5. Close sinks and resources.

Immediate cancellation:
1. Send interrupt.
2. Stop producers/consumers per policy.
3. Record incomplete work.
4. Recover via replay or retry from a durable source.

Do not use poison pills as a substitute for immediate cancellation when workers must stop immediately. Poison pills sit behind data and usually require consumers to drain the queue.

## 16. Handling Errors in Consumers

The main example assumes process never throws to stay focused on queue lifecycle. In real applications, pick an explicit policy:

| Policy | Behavior | Condition |
| --- | --- | --- |
| Retry in consumer | Retry the item | Transient error, bounded attempts and backoff |
| Dead-letter queue | Write failed item separately | Remaining items can still proceed |
| Fail pipeline | Stop consumer/job | Errors cannot be skipped safely |
| Controlled skip | Record skipped item | Business rules allow dropping that item |

Do not merely increment a failed counter and discard the item if the pipeline requires zero data loss. With a DLQ, mark an item failed only after the DLQ write succeeds. The DLQ should also have its own capacity, retention, and retry policy.

If a consumer dies unexpectedly, the coordinator must monitor it so it does not keep sending STOP into a queue with no remaining receivers. In production, use a worker supervisor or executor Futures to detect abnormal task termination and cancel the pipeline per policy.

## 17. Testing the Project

Tests must verify both data and lifecycle.

| Test | Setup | Expected result |
| --- | --- | --- |
| Happy path | 3 producers, 2 consumers, 30 items | processed = 30 |
| Bounded capacity | Queue capacity = 5, fast producer | Queue never exceeds 5 |
| Slow consumer | Increase process duration | Producers experience put wait time |
| Empty queue | Start consumers before producers | Consumers wait in take, no busy-spin |
| Multiple consumers | 2 or more consumers | Each consumer receives one STOP |
| Skewed producer completion | One producer generates slower | No consumer exits before last producer |
| Interruption | Interrupt blocked worker | Worker exits and preserves interrupt status |
| Producer failure | One producer ends abnormally | Coordinator exits cleanly and reports error |
| Duplicate identity | Check producerId/sequence pair | Every identity appears once per run |

### 17.1. Testing Bounded Capacity with Synchronization

Use a CountDownLatch to hold consumers before taking items, then feed data until the queue fills. Verify the next producer has not completed put. When consumers are released, the producer proceeds.

Do not use Thread.sleep to guess when the queue is full. Use latches, barriers, or test hooks to control state deterministically.

### 17.2. Testing Poison Pills

Create multiple consumers and a small queue capacity. Wait for all producers to finish, send the exact number of STOPs. Verify all consumers terminate within a timeout.

An important test makes the last producer slower than the others. If STOP were sent by each producer upon completion, this test catches consumers exiting before the slowest producer finishes.

### 17.3. Checking Identity and Counts

In tests, record the identity of each processed item in a concurrent set. After consumers finish:
- The number of identities must equal the expected total items.
- No identity appears twice.
- No identity lies outside the input set.
- STOP is not counted as a business item.

## 18. Extension Exercises

After running the basic project, try the following:

1. Replace ArrayBlockingQueue capacity 5 with capacities 1, 10, and 100; measure throughput and producer wait time.
2. Test fair vs. non-fair queues; compare throughput and wait-time distribution.
3. Scale consumers from 1 to 2, 4, and 8; find where throughput stops increasing.
4. Increase process duration to induce backpressure.
5. Replace put with offer with timeout; define clear behavior on timeout.
6. Add graceful shutdown when the source stops emitting.
7. Add cancellation via interrupt and report remaining queued items.
8. Add a bounded DLQ and test what happens when the DLQ fills up.
9. Add retries with backoff while preserving item identity.
10. Add metrics for queue depth, producer wait, consumer service time, and processed rate.
11. Add multiple message types while keeping control messages separate.
12. Run stress tests with many producers and consumers repeatedly.
13. Create a test where the last producer finishes late to verify STOP ordering.
14. Simulate consumer failure and design a supervisor detecting dead workers.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an unbounded queue | Backlog grows until OOM | Use a bounded queue |
| Producer calls offer and ignores false | Items silently dropped | Handle result or use put |
| Consumer calls poll in a tight loop | Busy-spin, wastes CPU | Use take or timed poll |
| Sending one STOP for multiple consumers | One consumer exits, others hang forever | Send one STOP per consumer |
| Producers send STOP individually upon finishing | Consumers may exit before other producers | Coordinator waits for all producers |
| Sending STOP before all DATA is enqueued | Data arriving after STOP is missed | Send STOP only after producers finish |
| Using null as sentinel | BlockingQueue rejects null | Use a distinct message type |
| Using a business value as sentinel | Can collide with real data | Use Kind.STOP |
| Sharing an undersized pool | Thread starvation or deadlock | Separate pools or provision enough workers |
| Swallowing InterruptedException | Cannot cancel threads properly | Restore interrupt or propagate error |
| Raising capacity to fix sustained overload | Only delays when queue fills | Adjust service capacity/admission |
| Counting STOP as data | Wrong throughput and processed count | Separate control and data |

## 20. Deliverables

The project is complete when you have:

- Java file BoundedQueuePipeline.java.
- Configuration of producers, consumers, and queue capacity.
- Happy-path run output for 30 items.
- Measurement table of queue depth and put wait time for at least three capacities.
- Test verifying multiple consumers receive enough STOPs.
- Test where the last producer finishes late.
- Description of cancellation and remaining items on interrupt.
- Consumer error-handling design using retry, DLQ, or fail-pipeline.
- Explanation of why a finite queue creates backpressure without increasing service capacity.

## 21. Key Takeaways

- ArrayBlockingQueue bounds the number of items waiting in the buffer.
- put waits when the queue is full; take waits when the queue is empty.
- Bounded queues create natural backpressure onto producers.
- Queue capacity is not the total memory limit of the pipeline.
- Control messages must be separated from data messages.
- With multiple consumers, one poison pill per consumer is required.
- The coordinator sends poison pills only after all producers finish.
- join guarantees lifecycle ordering between producers, coordinator, and consumers.
- Interruption is used for cancellation; unprocessed data must be replayed from a durable source.
- Consumer failures require a retry, DLQ, or fail-pipeline policy; never silently drop items.
- Use metrics and synchronized tests to verify capacity, backpressure, and termination.

The project is complete when the pipeline bounds its backlog, throttles producers to match consumer capacity, and has unambiguous termination rules. Treat the bounded queue as part of the contract between stages: it specifies how much work may wait, how pressure propagates backward, and when the system stops accepting more data.
