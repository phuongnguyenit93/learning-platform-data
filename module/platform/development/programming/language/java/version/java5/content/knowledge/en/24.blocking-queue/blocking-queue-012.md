# Coordinating Shutdown with Multiple Producers or Consumers

## 1. Why does producer/consumer shutdown need a protocol?

In the producer/consumer model, multiple producers can concurrently put work into a `BlockingQueue` and multiple consumers can concurrently take work out. When the application needs to shut down, merely calling `interrupt()` on one thread or sending an arbitrary stop signal is not enough to guarantee that all accepted work is processed properly.

A shutdown protocol needs to answer the following questions:

- When does the system stop accepting new work?
- How are producers that are running or waiting on `put()` terminated?
- How do we know **all producers** have stopped adding elements?
- Must consumers finish processing all queued elements before exiting?
- How many stop signals need to be sent when there are multiple consumers?
- If a thread is interrupted or a task fails during shutdown, who is responsible for handling the remaining work?

`BlockingQueue<E>` provides the coordination mechanism between producers and consumers, but the interface itself **does not have a close/shutdown method** to broadcast a completion notification to all readers. The application must define the lifecycle protocol at a higher layer.

This lesson belongs to the **BlockingQueue** chapter of module `JAVA_VERSION_JAVA5`. The focus is on coordinating an orderly shutdown when there are multiple producers and consumers, using sentinels/poison pills, `CountDownLatch`, interruption, and the `ExecutorService` lifecycle. These APIs are still used in modern Java; the content focuses on standard concurrency mechanisms without relying on deprecated thread management approaches.

**Important principle:** if accepted work needs to be drained, stop producers first, wait for all producers to finish, and only then send stop signals to consumers. If a poison pill is sent while producers can still add work, consumers may exit early and leave unprocessed work behind.

## 2. Distinguishing graceful shutdown and immediate shutdown

Two different shutdown goals lead to two different protocols.

| Goal | Desired behavior | Commonly used coordination |
| --- | --- | --- |
| Graceful shutdown | Stop accepting new work, finish processing all accepted work, then let consumers terminate | Stop producers, wait for producers to finish, send sentinels, wait for consumers |
| Immediate shutdown | Request threads to stop early, accepting that unprocessed work remains | Interrupt/cancel workers, shutdownNow executor, decide whether to persist or discard remaining work |

### 2.1. Graceful shutdown

A typical sequence:

```text
Ngừng nhận yêu cầu mới
        |
        v
Không tạo thêm producer
        |
        v
Chờ tất cả producer kết thúc
        |
        v
Đưa một sentinel cho mỗi consumer
        |
        v
Consumer xử lý việc trước sentinel rồi thoát
        |
        v
Chờ consumer kết thúc
        |
        v
Shutdown executor
```

With a FIFO queue such as `ArrayBlockingQueue` or `LinkedBlockingQueue`, when all producers have finished and sentinels are added afterward, previously enqueued jobs sit ahead of the sentinels in queue order. Consumers take the jobs first, then receive a sentinel and terminate.

This is **drain**: work already accepted by the queue continues to be processed according to the protocol.

### 2.2. Immediate shutdown

When an early stop is needed, for example when the application is shut down urgently or a critical error prevents the pipeline from continuing:

1. Stop accepting new input.
2. Request producers and consumers to stop via interruption/cancellation.
3. Call `shutdownNow()` on executors owned by the application.
4. Record unprocessed jobs for retry, durable persistence, or discarding according to business policy.
5. Do not assume interrupt rolled back side effects or automatically cleared elements in an application-managed `BlockingQueue`.

`shutdownNow()` attempts to interrupt workers and returns executor tasks that have not started. It **does not automatically remove elements in an application-managed `BlockingQueue`**. The business queue and the executor's internal work queue are two different structures.

## 3. What is a poison pill?

A *poison pill* (sentinel or stop message) is a special element placed into the queue to tell a consumer that it should terminate its loop.

Example using a data type with a stop flag:

```java
final class Job {
    final String id;
    final boolean stop;

    Job(String id, boolean stop) {
        this.id = id;
        this.stop = stop;
    }

    static Job work(String id) {
        return new Job(id, false);
    }

    static Job stopSignal() {
        return new Job("STOP", true);
    }
}
```

The consumer receives and checks:

```java
while (true) {
    Job job = queue.take();

    if (job.stop) {
        break;
    }

    process(job);
}
```

A poison pill is an application convention, not a special value provided by `BlockingQueue`. It must be clearly distinguished from valid work.

### 3.1. Do not use null as a poison pill

`BlockingQueue` does not allow adding `null`. `poll()` operations also use `null` to represent an empty queue when no element is available at call time. Therefore, `queue.put(null)` is invalid and null cannot be used to signal termination.

Use an explicit sentinel object, a message type with a `stop` field, or a type that distinguishes data from control signals.

### 3.2. One sentinel per consumer

With C independently running consumers, the common protocol is to send **C sentinels**, with each consumer taking one sentinel and exiting.

```text
Queue sau khi producer đã dừng:
[job-1] [job-2] [job-3] [STOP] [STOP] [STOP]
                                  |      |      |
                                  v      v      v
                              Consumer 1  2      3
                              thoát       thoát  thoát
```

Each consumer terminates after taking one sentinel. Failing to send enough stop signals can leave some consumers waiting indefinitely in `take()`.

The number of sentinels must match the **number of consumers that actually need to terminate**, not the number of producers and not the number of executor workers if other task types also run there.

### 3.3. Why must producers be stopped before sending sentinels?

Suppose a FIFO queue currently contains:

```text
[job-A] [STOP]
```

The consumer takes `job-A`, then takes `STOP` and exits. If another producer is still running and adds `job-B` after the sentinel, no consumer remains to process `job-B`.

Therefore, the safe order for graceful shutdown is:

1. Stop creating producers and stop accepting new work.
2. Wait for all current producers to finish adding elements.
3. Only after being sure no producer is adding work, place sentinels into the queue.
4. Wait for consumers to finish.

Do not use a single unsynchronized boolean variable read/written without synchronization to guess that producers have stopped. Use a coordination mechanism such as `CountDownLatch`, `Future.get()`, or a clearly guarded lifecycle.

## 4. CountDownLatch coordinates multiple producers completing

`CountDownLatch` is suitable when a coordinator thread needs to wait for a group of producers to finish.

Initialize the latch with the number of producers:

```java
int producerCount = 3;
CountDownLatch producersDone =
        new CountDownLatch(producerCount);
```

Each producer calls `countDown()` in `finally` to guarantee completion is signaled even on error:

```java
Runnable producer = new Runnable() {
    @Override
    public void run() {
        try {
            produceAndPutItems();
        } finally {
            producersDone.countDown();
        }
    }
};
```

The coordinator thread waits:

```java
producersDone.await();

// Tới đây tất cả producer đã đi qua finally.
// Có thể bắt đầu giai đoạn gửi sentinel.
```

If a producer is interrupted inside `queue.put()` and exits, `finally` still runs, preventing the latch from getting stuck just because a producer did not finish normally.

However, the latch only signals that producers have passed the counting point. It does not itself prevent another component from continuing to create new producers. The system must **close the work-intake gate** before starting to await the latch to ensure the producer set is fixed.

### 4.1. Memory consistency of CountDownLatch

Actions in a thread prior to calling `countDown()` happen-before actions following a successful return from `await()` in another thread once the latch reaches zero, according to the `CountDownLatch` contract.

This allows the coordinator thread to observe the actions producers completed before reporting done. It also supports the sequence: producer enqueues work, then counts down; coordinator finishes awaiting, then enqueues sentinels.

### 4.2. Do not count down the latch in a branch that can be skipped

If a producer has multiple exit paths, place `countDown()` in `finally`:

```java
try {
    if (shouldSkip()) {
        return;
    }

    produce();
} finally {
    producersDone.countDown();
}
```

If `countDown()` is placed only at the end of the method body, an exception or early return can prevent the latch from ever reaching zero and cause the coordinator to wait forever.

## 5. Coordinating multiple consumers with poison pills

Once producers have finished, the coordinator sends one sentinel per consumer:

```java
for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}
```

Use `put` instead of immediate `offer` if waiting until the queue has space is needed. With a bounded queue, the coordinator may have to wait for consumers to take some elements before adding the next sentinel.

Consumers remain active while the coordinator sends sentinels, so they can continue draining the queue and freeing space.

### 5.1. A sentinel is also an element in the queue

A poison pill occupies capacity like any other element. If the queue capacity is smaller than the number of sentinels, that does not necessarily cause an error: `put` will wait, as long as consumers are still running and taking the sentinels already sent.

But if all consumers have stopped or failed before taking sentinels, the coordinator can block at `put`. Therefore, when designing shutdown, there must be a policy for handling consumer failures and a timeout for the entire closing process.

### 5.2. Do not send sentinels when all consumers have already been canceled

If immediate shutdown has been chosen and all consumers have been interrupted, there is no need to keep sending poison pills to those consumers. Putting additional sentinels into the queue may only leave unused control elements behind.

Choose a consistent termination protocol for each phase:

- Graceful drain: producers stop, sentinels are sent, consumers exit after draining.
- Immediate stop: interrupt/cancel, clean up per policy, do not wait for consumers to receive sentinels.

Mixing the two protocols without a defined ordering can cause hangs or leave unprocessed data behind.

## 6. Complete example: two producers and three consumers

The example below uses:

- An `ArrayBlockingQueue` with capacity 2 to demonstrate that producers may have to wait when the queue is full.
- Two producers running in a dedicated producer pool.
- Three consumers running in a dedicated consumer pool.
- A `CountDownLatch` signaling that all producers have finished.
- Three poison pills added after producers finish.
- `Future` to wait on and observe producer/consumer tasks.

Separating the two pools prevents producers from occupying all workers while consumers need workers to take elements from the queue. This avoids starvation caused by using a single pool that is too small for both blocking producers and blocking consumers.

Create file `MultiProducerConsumerShutdownDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class MultiProducerConsumerShutdownDemo {

    static final class Job {
        final String id;
        final boolean stop;

        Job(String id, boolean stop) {
            this.id = id;
            this.stop = stop;
        }

        static Job work(String id) {
            return new Job(id, false);
        }

        static Job stopSignal() {
            return new Job("STOP", true);
        }
    }

    static final class Producer implements Callable<Void> {
        private final BlockingQueue<Job> queue;
        private final CountDownLatch done;
        private final String producerId;
        private final int itemCount;

        Producer(
                BlockingQueue<Job> queue,
                CountDownLatch done,
                String producerId,
                int itemCount) {
            this.queue = queue;
            this.done = done;
            this.producerId = producerId;
            this.itemCount = itemCount;
        }

        @Override
        public Void call() throws Exception {
            try {
                for (int i = 1; i <= itemCount; i++) {
                    queue.put(Job.work(producerId + "-" + i));
                }
                return null;
            } finally {
                done.countDown();
            }
        }
    }

    static final class Consumer implements Callable<Void> {
        private final BlockingQueue<Job> queue;
        private final String consumerId;

        Consumer(BlockingQueue<Job> queue, String consumerId) {
            this.queue = queue;
            this.consumerId = consumerId;
        }

        @Override
        public Void call() throws Exception {
            while (true) {
                Job job = queue.take();

                if (job.stop) {
                    System.out.println(consumerId + " stopped");
                    return null;
                }

                System.out.println(
                    consumerId + " processed " + job.id
                );
            }
        }
    }

    private static void cancelAll(List<Future<Void>> futures) {
        for (Future<Void> future : futures) {
            future.cancel(true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final int producerCount = 2;
        final int consumerCount = 3;

        BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(2);

        CountDownLatch producersDone =
                new CountDownLatch(producerCount);

        ExecutorService producerPool =
                Executors.newFixedThreadPool(producerCount);

        ExecutorService consumerPool =
                Executors.newFixedThreadPool(consumerCount);

        List<Future<Void>> producerFutures =
                new ArrayList<Future<Void>>();

        List<Future<Void>> consumerFutures =
                new ArrayList<Future<Void>>();

        try {
            // Khởi động consumer trước để queue luôn có bên lấy phần tử.
            for (int i = 1; i <= consumerCount; i++) {
                consumerFutures.add(
                    consumerPool.submit(
                        new Consumer(queue, "consumer-" + i)
                    )
                );
            }

            // Gửi tất cả producer; mỗi producer báo done trong finally.
            producerFutures.add(
                producerPool.submit(
                    new Producer(queue, producersDone, "P1", 4)
                )
            );

            producerFutures.add(
                producerPool.submit(
                    new Producer(queue, producersDone, "P2", 4)
                )
            );

            // Chờ mọi producer kết thúc việc enqueue.
            producersDone.await();
            producerPool.shutdown();

            // Quan sát lỗi producer sau khi tất cả đã kết thúc.
            for (Future<Void> future : producerFutures) {
                try {
                    future.get();
                } catch (ExecutionException ex) {
                    System.err.println(
                        "producer failed: " + ex.getCause()
                    );
                }
            }

            // Không còn producer nào thêm job: gửi đúng một sentinel
            // cho mỗi consumer để consumer drain rồi thoát.
            for (int i = 0; i < consumerCount; i++) {
                queue.put(Job.stopSignal());
            }

            // Đợi tất cả consumer nhận sentinel và kết thúc.
            for (Future<Void> future : consumerFutures) {
                try {
                    future.get();
                } catch (ExecutionException ex) {
                    System.err.println(
                        "consumer failed: " + ex.getCause()
                    );
                }
            }

        } catch (InterruptedException ex) {
            // Immediate fallback nếu luồng điều phối bị ngắt.
            cancelAll(producerFutures);
            cancelAll(consumerFutures);
            producerPool.shutdownNow();
            consumerPool.shutdownNow();
            Thread.currentThread().interrupt();
        } finally {
            producerPool.shutdown();
            consumerPool.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac MultiProducerConsumerShutdownDemo.java
java MultiProducerConsumerShutdownDemo
```

The output order of `processed` lines may vary because multiple producers and consumers run concurrently. Things to observe:

- Both P1 and P2 can add jobs interleaved.
- Each consumer takes jobs from the same queue.
- Only after both producers complete does the coordinator add three sentinels.
- Each consumer prints its stop message after taking one sentinel.
- Jobs accepted by the queue before the sentinels are processed before the stop signal in a FIFO queue.

### 6.1. Why does the example use two executors?

If a single shared pool with few workers is used, consumers calling `take()` can occupy all workers while producers are still waiting to run. With no workers left to run producers, the system can wait forever even though the queue is empty.

The example separates the producer pool and consumer pool while dedicating the exact number of workers for each group. In larger systems, a shared executor can be used if enough workers are provisioned and an appropriate scheduling strategy is in place, but the risk of thread starvation when tasks block for long periods must be checked.

### 6.2. What if a producer fails?

In the example, each producer calls `countDown()` in `finally`. Therefore, the coordinator still knows that producer has finished even if `call()` throws an exception. When `Future.get()` observes the error, the coordinator logs the error and can still send sentinels after **all producers have finished**.

This is an important point: a producer failure does not mean sentinels can be sent immediately. Other producers may still be adding work. Only when all producers have stopped enqueuing can the coordinator begin terminating consumers under the drain protocol.

If business rules do not allow continuing after a producer failure, choose fail-fast: request cancellation of the remaining producers, wait for them to stop, and then decide whether to persist or discard remaining jobs in the queue before terminating consumers.

## 7. Interruption during shutdown

The coordinator thread may be interrupted while:

- Waiting on `producersDone.await()`.
- Waiting for space when sending sentinels with `queue.put()`.
- Waiting for a Future to complete with `future.get()`.

If interruption occurs during graceful shutdown, the application must switch to an explicit fallback policy. Do not catch the exception and continue sending sentinels as if all producers had completed.

Handling pattern:

```java
try {
    producersDone.await();
    // Gửi sentinel sau khi producer đã hoàn tất.
} catch (InterruptedException ex) {
    cancelAllProducerTasks();
    cancelAllConsumerTasks();
    producerPool.shutdownNow();
    consumerPool.shutdownNow();

    Thread.currentThread().interrupt();
}
```

`InterruptedException` typically clears the interrupt flag when thrown. If not propagating the exception upward, restore the flag before exiting so higher-level callers recognize the stop request.

### 7.1. Do not send sentinels before producers are stopped

A common mistake:

```java
// Sai: producer vẫn có thể đang chạy.
for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}

// Sau đó mới chờ producer.
producersDone.await();
```

Consumers may take the sentinels and exit before producers put the remaining jobs into the queue. Elements added after the sentinels can be left behind.

Correct:

```java
producersDone.await();

for (int i = 0; i < consumerCount; i++) {
    queue.put(Job.stopSignal());
}
```

The prerequisite is that the system has stopped accepting new producers and the latch accurately counts all active producers.

## 8. FIFO, PriorityBlockingQueue, and sentinel position

The simple poison pill protocol relies on the assumption that the queue has FIFO ordering. `ArrayBlockingQueue` and `LinkedBlockingQueue` maintain FIFO order.

However, `BlockingQueue` is an interface; not every implementation is FIFO. For example, `PriorityBlockingQueue` retrieves elements according to a comparator. If the sentinel has the highest priority or sorts first according to the comparator, consumers may take the sentinel before remaining jobs and exit early.

When using a priority queue:

- The comparator must place sentinels after all jobs that need to be drained.
- Or use a separate stop control channel.
- Or manage closing state and outstanding work counts with a different coordination protocol.
- Do not assume that just because an object was enqueued last, it will be dequeued last.

With queues that have custom ordering, check the semantics of the implementation and comparator before using poison pills to drain.

## 9. Relaying a single sentinel for multiple consumers: when should it be used?

One variant sends only a single sentinel. The first consumer that takes the sentinel puts it back into the queue and then exits, so the next consumer takes and relays it:

```java
while (true) {
    Job job = queue.take();

    if (job.stop) {
        queue.put(job); // Chuyển tín hiệu cho consumer tiếp theo.
        return;
    }

    process(job);
}
```

The relay approach can reduce the number of sentinels to send, but adds conditions and risks:

- Only use when all consumers share the same queue and can continue taking the sentinel.
- Consumers must successfully relay before exiting; a bounded queue may cause `put` to wait.
- It must be guaranteed that no producer adds work after the sentinel.
- If a consumer fails after taking the sentinel but before relaying it, the signal can be lost.
- With non-FIFO or comparator-based queues, the sentinel can still appear out of order.
- When consumers stop for multiple different reasons, counting and monitoring become harder.

Therefore, **one sentinel per consumer** is usually easier to verify. Relaying should only be used when there is a clear reason and the protocol is thoroughly tested.

## 10. Limitations when consumers or producers encounter errors

Poison pills do not automatically solve every error scenario.

### 10.1. A consumer dies before receiving a sentinel

If a consumer throws an exception and terminates early, the number of active consumers decreases. If the coordinator still sends sentinels according to the initial consumer count, leftover sentinels may remain unconsumed.

With a bounded queue, the coordinator can still finish sending if the remaining consumers continue taking, but extra sentinels may be left over after all surviving consumers exit. The system needs to monitor consumer Futures and recalculate the number of live consumers or switch to fail-fast.

Do not count only the initially submitted threads; pay attention to the number of consumers actually participating in the drain protocol.

### 10.2. A producer fails while putting

If a producer is interrupted during `put()`, the element from the interrupted put is not considered successfully enqueued. The producer should terminate or handle retry according to policy, then report done in `finally`.

The coordinator sends sentinels only after all producers have finished, so no producer continues enqueuing after the drain phase begins.

### 10.3. A failed job does not necessarily have to stop the consumer

If `process(job)` throws a business error, the application needs to decide:

- Log the error and continue with the next job.
- Send the job to a retry queue or dead-letter mechanism.
- Stop the consumer and switch the pipeline to fail-fast.
- Ensure idempotency if the job can be retried after partial side effects have occurred.

Do not let an unhandled exception make a consumer disappear while the coordinator still assumes it will receive a sentinel.

## 11. Managing the executor and the queue are two separate lifecycles

A producer/consumer system typically has at least two resource groups:

1. The executor managing threads that execute producers/consumers.
2. The application queue holding jobs waiting to be processed.

`ExecutorService.shutdown()` only stops accepting new executor tasks and allows already-accepted tasks to finish. It does not close the business `BlockingQueue` and does not automatically generate poison pills.

Conversely, putting sentinels into the queue only notifies consumers according to the application protocol; it does not shut down the executor. After consumers receive sentinels and finish, the executor still needs to be shut down.

A typical graceful order:

```java
// 1. Ngừng nhận producer mới ở tầng ứng dụng.
// 2. Chờ tất cả producer hiện tại kết thúc.
// 3. Gửi sentinel cho consumer.
// 4. Chờ Future consumer hoàn tất.
// 5. Shutdown executor sở hữu các task.
producerPool.shutdown();
consumerPool.shutdown();
```

If producers and consumers share an executor, ensure consumers are not shut down before receiving and processing sentinels; already-submitted consumer tasks can still continue after `shutdown()`, but the executor will not accept new tasks.

### 11.1. Do not confuse the executor's work queue with the business BlockingQueue

`ThreadPoolExecutor` also has its own work queue to hold `Runnable` tasks waiting for workers. The business queue may hold `Job` items. These two queues are different:

| Queue | What does it hold? | Who consumes it? |
| --- | --- | --- |
| Executor work queue | `Runnable`/`Callable` wrapped as tasks waiting to execute | Executor workers |
| Business queue | Messages/jobs created by producers | Application consumers |

Sentinels for consumers must be placed into the **business queue**. Do not put a `Job.stopSignal()` into the executor's work queue and expect consumers to receive it automatically.

## 12. Common mistakes and how to fix them

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Sending sentinels before all producers stop | Consumers may exit before the last job is enqueued | Stop intake, wait for producers to finish, then send sentinels |
| Sending only one sentinel for multiple consumers | One consumer exits, others may wait forever | Send one sentinel per consumer or use a controlled relay |
| Using `null` as a sentinel | `BlockingQueue` does not accept null | Use a clearly typed sentinel message |
| Sending sentinels based on producer count | Signal count does not match consumer count | Count the consumers that need to terminate |
| Counting down latch outside finally | A failing producer can make the coordinator wait forever | Call `countDown()` inside `finally` |
| Creating new producers after latch reaches zero | Coordinator thinks drain is done while new producers still enqueue | Close the producer creation gate before awaiting the latch |
| Using poison pills on a priority queue without considering comparator | Sentinel may be taken before jobs | Define sentinel ordering or use a separate control channel |
| Using a single too-small executor for both blocking producers/consumers | Workers get occupied by the waiting group, preventing the other group from running | Separate pools or ensure enough workers and proper scheduling |
| Ignoring consumer failures | Actual live consumer count is lower than sentinel count | Monitor Futures, worker errors, and adjust the protocol |
| Thinking executor shutdown automatically closes the business queue | Consumers can still wait inside `take()` | Use sentinels or interruption |
| Thinking sentinels automatically shut down the executor | Workers finish but the pool lifecycle remains open | Call shutdown/awaitTermination |
| Calling shutdownNow and assuming jobs in the application queue are cleared | Jobs can still remain in the queue | Define a separate drain/persist/retry/discard policy |
| Mixing graceful drain and immediate interrupt without ordering | Can drop jobs or hang coordination | Choose one primary protocol and a clear fallback |

## 13. Self-check exercises

Suppose there are 4 producers, 3 consumers, and an `ArrayBlockingQueue` with capacity 5.

1. If we want to finish processing all enqueued jobs before stopping, which group must we wait for to finish first?
2. After all producers complete, how many poison pills need to be sent under the one-sentinel-per-consumer protocol?
3. If only one sentinel is sent, what can happen to the other two consumers?
4. Why cannot `queue.put(null)` be used as a stop signal?
5. If the queue is full when the coordinator sends sentinels, what can `put` do?
6. Why should sentinels not be sent while producers are still running?
7. In which block of a producer should `CountDownLatch` be decremented?
8. If a producer is interrupted during `put()`, what must the coordinator wait for before sending sentinels?
9. When using `PriorityBlockingQueue`, why can a sentinel added last still be taken before jobs?
10. Does `ExecutorService.shutdown()` close the business queue?
11. If a consumer fails before receiving a sentinel, what does the coordinator need to monitor?
12. During an emergency shutdown, why is a policy still needed for jobs remaining in the queue?
13. Why can separating the producer pool and consumer pool avoid thread starvation?
14. In the example, why does `CountDownLatch.await()` happen before the sentinel-sending loop?

**Answer hints:**

1. Wait for all producers to finish enqueuing.
2. Three sentinels, one for each consumer.
3. One consumer receives the sentinel and exits; the remaining consumers may continue waiting on the queue.
4. `BlockingQueue` does not allow null.
5. Wait until consumers take some elements or the coordinator thread is interrupted.
6. Consumers could take sentinels and exit before producers add the remaining jobs.
7. Inside `finally` to guarantee completion is signaled even on error or early return.
8. Wait for all producers to have stopped, including the interrupted producer, via the latch or Future.
9. A priority queue retrieves elements according to the comparator, not insertion order.
10. No. It manages executor tasks, not closing the business queue.
11. Consumer Futures, the number of live consumers, and the number of sentinels still needed to dispatch.
12. Because jobs may still be unprocessed; they must be persisted, retried, moved elsewhere, or discarded per business rules.
13. Producers can block on put and consumers can block on take; separate pools ensure one group does not occupy all workers needed by the other group.
14. To prove that no producer can enqueue after sentinels are added.

## 14. References

- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): producer/consumer contract, put/take, and null restrictions.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating waiting for multiple tasks to complete and memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown, shutdownNow, and executor lifecycle.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): status, cancellation, and awaiting tasks.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded-capacity FIFO queue.
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority queue and differences from FIFO.

**Remember:** `BlockingQueue` has no shared close operation for producers and consumers. For graceful shutdown, stop accepting new work, wait for all producers to finish, then send one sentinel per consumer; consumers process elements ahead of the sentinel and exit. For immediate shutdown, use interruption/cancellation and clearly decide whether remaining jobs will be persisted, retried, or discarded. Monitor producer/consumer Futures, ensure the latch is always decremented in `finally`, and do not assume executor shutdown automatically closes the business queue.
