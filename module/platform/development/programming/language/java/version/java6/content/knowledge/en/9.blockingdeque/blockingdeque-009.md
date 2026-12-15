# Shutting Down a Pipeline Without a Queue Close Operation

## 1. An empty queue does not mean the pipeline is finished

A pipeline typically consists of producers, an intermediate queue, and consumers. With `BlockingDeque`, receivers can call `takeFirst()` to sleep while waiting for data.

After the last producer finishes, the deque may become empty. However, a receiver cannot tell from emptiness alone whether:

- This is merely a pause between two submissions.
- A producer is still computing the next element.
- All producers have finished permanently.
- A producer hit an error and can no longer generate data.

`BlockingDeque` has no `close()` operation to enter a "no new data accepted, drain remaining items, then finish" state. You must design a **shutdown protocol** between components. The [BlockingQueue documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html), the parent interface of `BlockingDeque`, explicitly notes that closing and end-of-stream markers belong to application coordination.

Keep this mental model in mind: **the deque manages elements; the coordinator manages pipeline lifecycle**. A thread-safe add or remove operation does not turn the entire sequence "stop sending → drain remaining → shut down" into an atomic operation.

## 2. Define the shutdown goal before choosing a technique

There are two distinct goals:

| Goal | Meaning | Common coordination approach |
| --- | --- | --- |
| Orderly shutdown | Stop accepting new work; drain accepted work; wait for tasks to finish | End marker, or producers-done flag combined with timed polling |
| Stop due to error or cancellation | Ask tasks to exit; handle unfinished work separately | Cooperative interruption, deadlines, error reporting and in-flight tracking |

Do not call stopping on error "successfully drained." A pipeline may have emptied the deque while work is still being processed, or some data may have failed.

In this article, the success path uses an end marker; the failure path uses wait timeouts and interrupt requests on tasks owned by the example. These mechanisms remain applicable in modern Java. Complete code uses Java 17 or later.

## 3. End marker: control data traveling through the same queue

An end marker, often called an end-of-stream marker or poison pill, is a special element defined by the application. When a receiver takes it, it exits its loop instead of treating it as business data.

Conceptual illustration:

```text
deque head                                      deque tail
   [Data A] [Data B] [Data C] [End] [End]
       ↑ taken via takeFirst()              added via putLast()
```

For this protocol to be correct, several conditions must hold:

1. All producers have finished adding data before any end marker is emitted.
2. Data and end markers follow the same FIFO order: added at the tail, taken from the head.
3. The number of markers equals the number of participating receivers, if each receiver takes one marker and stops.
4. Receivers do not process the marker as data and do not take more items after receiving it.
5. There is a way to detect errors or timeouts, since markers may fail to reach every receiver if a component crashes.

A marker does not close the deque at the API level. If other code still holds a reference and keeps adding data after the marker, the deque will still accept it. Preventing new writes must be enforced by application ownership and protocol.

### Why not use null or an arbitrary string?

`BlockingDeque` rejects `null`; `null` from `poll` also means "no element retrieved." Using a string like `"END"` risks colliding with real data.

Use a dedicated message type instead. Java 17 example:

```java
// Member types inside a class.
sealed interface Message permits Data, End {}

record Data(int value) implements Message {}

enum End implements Message {
    INSTANCE
}
```

`Data` holds payload, while `End.INSTANCE` serves a control role. Integer payloads can never be mistaken for the marker. An enum instance can be added to the deque multiple times; each insertion still creates a distinct entry to be removed individually.

## 4. Coordinating multiple producers and multiple consumers

### 4.1. One producer finishing is not enough

Suppose there are two producers `P1` and `P2`. If `P1` finishes first and adds two markers for two consumers, both consumers might stop while `P2` is still generating data. Data `P2` sends afterward will have no processor left.

A clean approach is having a coordinator:

```text
start consumers
        ↓
start producers
        ↓
wait for ALL producers to complete successfully
        ↓
coordinator emits enough end markers
        ↓
wait for ALL consumers to complete successfully
        ↓
confirm pipeline completion
```

If one producer fails, do not proceed as though the dataset were complete. The coordinator must switch to its failure policy.

### 4.2. Two consumers need two markers in this protocol

Once a marker is removed, it is no longer in the deque. If only one marker is added for two consumers, one may exit while the other stays stuck in `takeFirst()`.

Do not rely on scheduler fairness to distribute markers. Because each consumer exits immediately upon seeing its first marker, it cannot steal the second marker; the remaining marker goes to a consumer that has not exited yet.

You can design a re-enqueuing single-marker variant, but you must prove re-enqueueing cannot stall when the deque is full, cannot get lost if a consumer crashes, and remains valid when consumer counts change. With a fixed consumer count, emitting one marker per consumer is easier to verify.

## 5. Double-ended specifics of BlockingDeque

FIFO is a prerequisite of the illustrated protocol, not an inherent property of all deque usage. Per the [BlockingDeque contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html), applications can add and remove at both ends.

The following usages can let markers overtake data:

| Usage | Problem with end marker |
| --- | --- |
| Adding data and markers with `putLast`, but taking with `takeLast` | Newly added markers can be retrieved before older data |
| Adding markers with `putFirst` while data is still waiting | Head consumers can exit immediately, stranding data |
| Some consumers taking from head, others from tail | No unified FIFO reasoning for markers |
| Priority data added at head after markers were emitted | The "no more new data" invariant is broken |

For pipelines using both ends for prioritization or work stealing, you need a lifecycle protocol matched to the actual removal pattern. Do not copy a FIFO poison-pill template verbatim and assume it still holds.

Even under FIFO, markers only follow data **currently sitting in the deque**. One consumer may still be processing an element it already took while another consumer hits a marker and exits. Thus you must still wait for all consumers to complete, not merely observe that a marker was consumed.

## 6. Complete runnable example: two producers, two consumers

The example uses:

- Two producers generating numbers 1 through 6.
- Two consumers summing and counting processed items.
- A capacity-2 deque so waiting for free space is a normal occurrence.
- A four-thread executor so all producers and consumers can run concurrently.
- A coordinator waiting for both producers to succeed before adding two markers.
- Timeouts on waiting for results or adding markers; errors are never converted into success outcomes.

Save file **PipelineCompletionDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class PipelineCompletionDemo {
    sealed interface Message permits Data, End {}

    record Data(int value) implements Message {}

    enum End implements Message {
        INSTANCE
    }

    private static Void produce(
            BlockingDeque<Message> deque, int first, int last)
            throws InterruptedException {
        for (int value = first; value <= last; value++) {
            deque.putLast(new Data(value));
        }
        return null;
    }

    private static Void consume(
            BlockingDeque<Message> deque,
            AtomicInteger count,
            AtomicInteger sum,
            AtomicInteger ended) throws InterruptedException {
        while (true) {
            Message message = deque.takeFirst();
            if (message == End.INSTANCE) {
                ended.incrementAndGet();
                return null;
            }

            Data data = (Data) message;
            sum.addAndGet(data.value());
            count.incrementAndGet();
        }
    }

    private static void stopAfterFailure(ExecutorService pool) {
        pool.shutdownNow();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Workers did not terminate");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Cleanup wait interrupted");
        }
    }

    public static void main(String[] args) throws Exception {
        int consumerCount = 2;
        BlockingDeque<Message> deque = new LinkedBlockingDeque<>(2);
        AtomicInteger count = new AtomicInteger();
        AtomicInteger sum = new AtomicInteger();
        AtomicInteger ended = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            List<Future<Void>> consumers = new ArrayList<>();
            for (int i = 0; i < consumerCount; i++) {
                consumers.add(pool.submit(
                        () -> consume(deque, count, sum, ended)));
            }

            List<Future<Void>> producers = List.of(
                    pool.submit(() -> produce(deque, 1, 3)),
                    pool.submit(() -> produce(deque, 4, 6)));

            for (Future<Void> producer : producers) {
                producer.get(5, TimeUnit.SECONDS);
            }

            for (int i = 0; i < consumerCount; i++) {
                if (!deque.offerLast(End.INSTANCE, 5, TimeUnit.SECONDS)) {
                    throw new TimeoutException("Cannot enqueue end marker");
                }
            }

            for (Future<Void> consumer : consumers) {
                consumer.get(5, TimeUnit.SECONDS);
            }

            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new TimeoutException("Executor did not terminate");
            }

            System.out.println("processed: " + count.get());
            System.out.println("sum: " + sum.get());
            System.out.println("consumers ended: " + ended.get());
            System.out.println("deque empty: " + deque.isEmpty());
            System.out.println("executor terminated: " + pool.isTerminated());
        } finally {
            if (!pool.isTerminated()) {
                stopAfterFailure(pool);
            }
        }
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac PipelineCompletionDemo.java
java PipelineCompletionDemo
```

Stdout on success:

```text
processed: 6
sum: 21
consumers ended: 2
deque empty: true
executor terminated: true
```

### Why does the example terminate cleanly?

Both producer `Future`s completing successfully means all six data insertions have finished. After this point, no producer adds `Data`.

Two markers are added at the tail, behind all pending data. Each consumer takes from the head and exits immediately upon receiving one marker. Calling `get` on every consumer `Future` ensures processing inside those tasks completed successfully.

The program prints only after all those checks, so the sum and counts are deterministic. Which consumer processes which number, how many items each takes, and when each receives a marker still depend on scheduling; the program does not assume those are fixed.

### Limitations to understand in the sample code

Five seconds is the limit for **each individual wait**, not a single five-second deadline for the entire pipeline. When an application needs an overall deadline, compute remaining time and pass it into each wait operation.

If `produce` or `consume` throws, `Future.get` propagates the failure via `ExecutionException`. The example lets errors escape `main`, while `finally` stops the executor. If a task fails to report an error and gets stuck waiting, the timed `get` prevents the coordinator from waiting forever.

The cleanup path attempts interruption and bounded waiting. If you replace the addition with code that ignores interruption, the example cannot forcibly terminate that code; it reports when threads fail to stop. Unfinished work needs an application-specific policy.

## 7. A full deque must not stall shutdown forever

End markers consume capacity just like ordinary elements. With a bounded deque, emitting markers may have to wait for consumers to drain some items.

You do not need to reserve empty slots equal to the consumer count in the example: while the coordinator adds markers one by one, consumers remain active and free space. The requirement is that they are still able to make progress.

Danger arises when all consumers have crashed while the coordinator calls an unbounded `putLast(End)` on a full deque. That is why the example uses timed `offerLast` and checks the result. If all markers cannot be emitted, the pipeline fails; it must never print "completed successfully."

Do not replace this with `addLast` ignoring the full exception, or untimed `offerLast` ignoring `false`. Either mistake can drop markers and leave a consumer waiting forever.

## 8. Alternative: producers-done flag paired with timed polling

Not every pipeline can conveniently inject control elements into the data stream. You can pair a "no more producers" state with timed `pollFirst`, provided cross-thread visibility and check ordering are carefully designed.

The sketch below is valid only when:

- The coordinator sets `producersDone` only after all producers complete successfully.
- Once the flag is set, strictly no new data insertions can occur.
- `producersDone` is an `AtomicBoolean`.
- Each consumer processes sequentially and does not hand off work to background tasks.

```java
// Consumer body snippet; not a standalone program.
while (true) {
    Message message = deque.pollFirst(100, TimeUnit.MILLISECONDS);
    if (message != null) {
        process(message);
        continue;
    }

    if (producersDone.get() && deque.isEmpty()) {
        break;
    }
}
```

`process` is provided by the application; `InterruptedException` from the wait operation must be propagated or handled at the task boundary.

Why check the deque again after reading the flag? A `poll` may return `null`, then a producer inserts the final element, and then the coordinator sets the flag. If you checked only the flag after `poll == null` and stopped immediately, the consumer could miss the item just added. Once `true` is observed, checking emptiness next is meaningful only because the protocol forbids any future insertions.

This approach ties shutdown responsiveness to the poll timeout and still requires handling producer failures. Do not set a "completed successfully" flag inside a `finally` block of a failed producer and treat the data as complete. When any component fails, the manager must record the error and transition the whole pipeline to its failure-shutdown policy.

## 9. ExecutorService.shutdown does not close the deque

The executor and the deque are two objects with separate lifecycles.

- `shutdown()` stops accepting **new tasks into the executor**; already-submitted tasks keep running. It does not insert markers and does not wake a consumer blocked in `takeFirst()`.
- `awaitTermination` waits for the executor to finish; it does not make a consumer loop exit by itself.
- `shutdownNow()` attempts to interrupt running tasks; it is not a drain-all-data protocol and does not guarantee every task responds.
- The list of unstarted tasks returned by `shutdownNow()` comes from the executor's task queue, not elements sitting in your business `BlockingDeque`.

These distinctions are documented in [ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html).

Another resource-allocation mistake is placing all producers in a thread pool already saturated by consumers waiting for data, so producers never get to run. The reverse can happen too: all threads running producers block on a full deque while consumers have not yet been allocated threads. Ensure interdependent components can run concurrently, or use an execution structure that avoids such wait cycles.

## 10. Multi-stage pipelines must close each link

Consider this topology:

```text
Source → deque A → stage 1 workers → deque B → stage 2 workers → Output
```

Markers on deque A only tell stage 1 workers that the source is finished. They do not prove stage 1 has finished writing all results into deque B.

A straightforward coordination sequence:

1. Stop the source and confirm all source tasks finish.
2. Shut down stage 1 via deque A's protocol.
3. Wait for all stage 1 tasks to finish writing outputs into B.
4. Emit enough markers for stage 2 onto deque B.
5. Wait for all of stage 2 to finish.

Do not let the first stage-1 worker that sees a marker announce B is done: other stage-1 workers may still be processing. The marker count for each link equals the consumer count of the next stage, not necessarily the previous stage.

If a stage-1 worker delegates processing to subtasks and returns before those subtasks finish, waiting for stage-1 tasks alone is also insufficient. "Completion" must encompass every task capable of emitting downstream data.

## 11. Audit the protocol before deploying

Questions you must answer in concrete control flow:

- Who has authority to decide no new data remains? Are there any unmanaged producers?
- Who emits markers, when, and how many?
- Do all consumers use the exact deque end required by the protocol?
- If the deque is full or a consumer dies, how does the marker emitter exit?
- If a producer fails, where is the error reported?
- Did we wait for in-flight work to finish, or merely observe an empty deque?
- When cancelled mid-run, are items already taken but unfinished discarded, saved, or retried?

An in-memory deque provides no crash recovery, durable processing acknowledgment, or exactly-once guarantee. If business requirements demand those properties, the completion protocol must coordinate with appropriate storage, transactions, or messaging systems.

## 12. Practice

1. Change the consumer count to 3 in the example and provide enough threads for all three consumers and both producers. Keep the marker count equal to the consumer count; verify the sum remains 21 and ended consumers equals 3.
2. Use a capacity-1 deque. Explain why multiple markers can still be emitted sequentially as long as consumers remain active.
3. On paper, change `takeFirst` to `takeLast` and trace an interleaving where a marker is received before data. Do not treat a single successful test run as proof the protocol is valid.
4. Have one producer throw an exception before producing all items. Verify the program reports failure and runs cleanup rather than printing success totals.
5. Extend this to two stages. Identify the exact condition required before the coordinator may emit markers into the second deque.

A valid shutdown protocol must prove all three conditions: no producer can add more work, accepted work has been handled according to policy, and all pipeline tasks have either terminated or clearly reported failure.
