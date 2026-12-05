# Choosing a Queue by Ordering, Capacity, and Waiting Strategy

Choosing a concurrent queue is not just choosing a structure to store elements. In Java, implementations of `BlockingQueue` and related interfaces determine **the order in which elements are retrieved, how many elements can wait, how producers coordinate with consumers, and how the system behaves under overload**. Choosing the wrong queue can cause backlog to grow uncontrollably, lose business ordering, or make workers wait unexpectedly long.

This lesson belongs to the **BlockingQueue** chapter of module `JAVA_VERSION_JAVA5`. The goal of the module is to systematize Java 5 APIs that remain useful in modern Java; therefore, the lesson focuses on concurrent queues still in use such as `ArrayBlockingQueue`, `LinkedBlockingQueue`, `SynchronousQueue`, `PriorityBlockingQueue`, `DelayQueue`, `LinkedTransferQueue`, and `LinkedBlockingDeque`.

## 1. Three questions before choosing a queue

Before selecting an implementation, determine three requirements:

1. **Retrieval order:** FIFO, by priority, by expiration time, or direct handoff to a consumer?
2. **Capacity:** do you need a bounded buffer to limit backlog, or an unbounded queue according to the API contract?
3. **Strategy when unable to add immediately:** should the producer wait, try adding and get a result, wait with a timeout, or perform a direct handoff?

These three questions usually determine most of the choice. Only afterward should you consider fairness, memory, throughput, latency, and operations.

## 2. Comparison table of common implementations

| Queue | Retrieval order | Capacity | Characteristic behavior |
| --- | --- | --- | --- |
| `ArrayBlockingQueue` | FIFO | Bounded, fixed capacity | Array-backed buffer; has fairness option |
| `LinkedBlockingQueue` | FIFO | Can be bounded; defaults to very large capacity | Linked buffer; suitable for producer-consumer |
| `SynchronousQueue` | Does not store elements | No buffer, capacity is 0 | Direct handoff between producer and consumer |
| `PriorityBlockingQueue` | By priority/comparator | Unbounded in business capacity | Higher-priority elements are taken first |
| `DelayQueue` | By delay expiration time | Unbounded in business capacity | Elements can only be taken once due |
| `LinkedTransferQueue` | FIFO by queue order | Unbounded in business capacity | Supports transfer so producer waits for consumer to receive |
| `LinkedBlockingDeque` | Double-ended deque | Can be bounded; defaults to very large capacity | Add/remove at head or tail |

Each of these queues serves a distinct purpose. "Unbounded" in the table describes the API capacity contract, not that computer memory is infinite. An unbounded queue can still cause heap growth to the point of GC pressure or out-of-memory if producers outpace consumers for an extended period.

## 3. FIFO: choose `ArrayBlockingQueue` or `LinkedBlockingQueue`

If business rules require elements to be retrieved in insertion order, the two common choices are `ArrayBlockingQueue` and `LinkedBlockingQueue`.

### `ArrayBlockingQueue`

`ArrayBlockingQueue` is a bounded FIFO queue backed by a fixed-size array:

```java
BlockingQueue<Job> jobs = new ArrayBlockingQueue<Job>(500);
```

Characteristics:

- Capacity must be specified when creating the queue and cannot be changed.
- No need to allocate a linked node for each element; queue storage memory is allocated according to capacity.
- When full, `put` waits, `offer` returns `false`, or timed `offer` waits within a limit.
- The constructor can take a fairness parameter to coordinate waiting producers/consumers.

```java
BlockingQueue<Job> fairJobs =
    new ArrayBlockingQueue<Job>(500, true);
```

Consider it when an explicit backlog limit is needed, buffer capacity should be known in advance, and FIFO is required. Capacity must be chosen based on arrival rate, processing rate, memory per job, and acceptable wait time.

### `LinkedBlockingQueue`

`LinkedBlockingQueue` uses linked nodes and allows specifying capacity:

```java
BlockingQueue<Job> jobs =
    new LinkedBlockingQueue<Job>(500);
```

If no capacity is passed, the default constructor uses a very large limit of `Integer.MAX_VALUE`. Therefore, when bounded backpressure is needed, specify capacity explicitly.

Characteristics:

- FIFO.
- Can be used as a bounded queue when passing capacity.
- Allocates nodes according to the number of currently stored elements, rather than pre-allocating a fixed-capacity array.
- The API does not provide a fairness parameter like `ArrayBlockingQueue`.

### Choosing between the two FIFO queues

| Criterion | `ArrayBlockingQueue` | `LinkedBlockingQueue` |
| --- | --- | --- |
| Structure | Fixed-size circular array | Linked nodes |
| Capacity | Mandatory to specify | Optional to specify; defaults to very large |
| Queue memory | Storage region sized by capacity | Nodes allocated per element |
| Fairness | Has fairness option in constructor | No corresponding fairness parameter |
| Use when | Want fixed capacity, easy buffer control | Want FIFO and ability to choose capacity by load |

Do not conclude that one queue is always faster. Performance depends on producer/consumer counts, contention, element size, GC, fairness, and actual load. Benchmark a representative workload if throughput is a key requirement.

## 4. Direct handoff: choose `SynchronousQueue`

`SynchronousQueue` does not store elements for consumers to take later. Every insertion operation must pair with a consumer receiving the element:

```java
BlockingQueue<Runnable> handoff =
    new SynchronousQueue<Runnable>();
```

Meaning of insertion methods:

- `offer(task)` succeeds when a consumer can receive immediately; otherwise returns `false`.
- `put(task)` waits until a consumer receives or the producer is interrupted.
- `offer(task, timeout, unit)` waits for a consumer within the timeout and returns `false` if no handoff occurs.
- `add(task)` throws `IllegalStateException` if immediate transfer is not possible.

This queue is suitable when producers only want to hand off work when a worker is ready to receive it. It is used in some executor configurations capable of scaling workers on demand.

Do not choose `SynchronousQueue` if a buffer is needed to absorb bursts. Because no backlog is stored, producers may wait or get rejected frequently when consumers are unavailable.

## 5. Priority: choose `PriorityBlockingQueue`

When elements need to be retrieved by priority instead of FIFO, use `PriorityBlockingQueue`:

```java
BlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(32, jobComparator);
```

The queue retrieves elements ordered by `Comparable` or `Comparator`. Elements with higher priority according to the comparator's rules sit at the head and are taken first.

Key points to remember:

- `PriorityBlockingQueue` does not bound element count by business capacity; the constructor capacity is only an initial sizing hint.
- `put` does not wait due to capacity being full; the queue has no finite full bound to apply backpressure.
- `offer` normally accepts elements, except on errors such as null or comparison errors.
- The iterator does not guarantee traversal in priority order; to retrieve by priority, call `poll()` or `take()` repeatedly.
- Elements with the same priority level are not guaranteed FIFO unless the comparator adds a secondary tie-breaker criterion.

Comparator example:

```java
final class Job {
    final int priority;
    final long sequence;
    final String name;

    Job(int priority, long sequence, String name) {
        this.priority = priority;
        this.sequence = sequence;
        this.name = name;
    }
}

Comparator<Job> order =
    Comparator.comparingInt((Job job) -> job.priority)
              .thenComparingLong(job -> job.sequence);
```

The example above sorts priority in ascending order; if the convention is that smaller numbers mean higher priority, jobs with smaller priority are taken first. `sequence` creates a stable secondary order for jobs with the same priority level. If larger numbers mean higher priority, reverse the comparator according to business convention.

Priority queues can cause starvation: low-priority jobs can wait a very long time if high-priority jobs arrive continuously. If wait-time guarantees are needed, consider aging (increasing priority over time), splitting into multiple queues by priority level, or a scheduler with a fairness policy.

## 6. Delay: choose `DelayQueue`

`DelayQueue` is an unbounded queue holding elements that implement `Delayed`. An element can only be taken once its delay has expired:

```java
public interface Delayed extends Comparable<Delayed> {
    long getDelay(TimeUnit unit);
}
```

Example of an element expiring by relative time:

```java
final class ExpiringTask implements Delayed {
    private final long deadlineNanos;
    private final String id;

    ExpiringTask(String id, long delay, TimeUnit unit) {
        this.id = id;
        this.deadlineNanos =
            System.nanoTime() + unit.toNanos(delay);
    }

    public long getDelay(TimeUnit unit) {
        long remaining = deadlineNanos - System.nanoTime();
        return unit.convert(remaining, TimeUnit.NANOSECONDS);
    }

    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }
        ExpiringTask that = (ExpiringTask) other;
        return Long.compare(this.deadlineNanos, that.deadlineNanos);
    }

    public String getId() {
        return id;
    }
}
```

Usage:

```java
DelayQueue<ExpiringTask> expirations =
    new DelayQueue<ExpiringTask>();

expirations.put(
    new ExpiringTask("session-42", 30, TimeUnit.SECONDS)
);

ExpiringTask expired = expirations.take();
```

`take()` waits until the element at the head of the queue expires its delay. The element with the shortest remaining time is considered first.

Suitable for:

- Managing tasks that need to run after a delay interval.
- Expiring session/cache entries by relative time.
- Scheduled-wait retries or deferred tasks within a single process.

Do not use `DelayQueue` as a durable scheduler. Elements reside in the process heap; when the process stops, an in-memory queue does not automatically persist the schedule. If schedules must survive restarts, store deadlines in durable storage or use a dedicated scheduler.

## 7. Transfer: choose `LinkedTransferQueue`

`LinkedTransferQueue` implements `TransferQueue` and `BlockingQueue`. It supports both regular enqueuing and transfer operations that can wait for a consumer:

```java
TransferQueue<Message> messages =
    new LinkedTransferQueue<Message>();
```

Notable operations:

| Method | Meaning |
| --- | --- |
| `put(e)` | Puts element into queue; does not wait for consumer to receive |
| `offer(e)` | Puts element into queue immediately |
| `transfer(e)` | Waits until a consumer receives the element |
| `tryTransfer(e)` | Transfers only if a consumer can receive immediately; otherwise returns `false` |
| `tryTransfer(e, timeout, unit)` | Waits for a consumer to receive within timeout |
| `hasWaitingConsumer()` | Estimates whether any consumer is waiting to receive |

Key difference: `LinkedTransferQueue` can hold elements in the queue, but `transfer` requires the producer to wait until a consumer receives it. This is the choice when some messages require handoff confirmation at the level that a consumer has taken them, while other messages can be enqueued normally.

This queue has no finite capacity to create element-count backpressure. If producers continuously use `put` or `offer` while consumers cannot keep up, backlog can still grow. Using `transfer` does not replace timeout policies, durable persistence, or system-wide load limits.

## 8. Double-ended: choose `LinkedBlockingDeque`

`BlockingDeque` extends `BlockingQueue` and allows adding/removing elements at both the head and tail. `LinkedBlockingDeque` is a linked implementation that can be bounded:

```java
BlockingDeque<String> deque =
    new LinkedBlockingDeque<String>(100);
```

Typical operations:

- `putFirst(e)` / `putLast(e)`: wait for capacity then add at head/tail.
- `offerFirst(e)` / `offerLast(e)`: try adding immediately.
- `takeFirst()` / `takeLast()`: wait for an element then take from head/tail.
- `pollFirst(timeout, unit)` / `pollLast(timeout, unit)`: wait to take an element within timeout.

A deque can be used as FIFO when adding at the tail and taking from the head, or as LIFO when adding/taking at the same end. LIFO is useful in certain work-stack algorithms, but can cause older elements to wait a long time if new elements are continuously added.

Only use a deque when business logic genuinely needs double-ended operations or a work queue/stack model. If only FIFO producer-consumer is needed, `BlockingQueue` usually expresses intent more clearly.

## 9. Choosing by capacity and backpressure

Queue capacity determines how much work can wait in memory:

| Need | Typically suitable choice |
| --- | --- |
| Must bound backlog finitely | `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` |
| No buffer needed, deliver only when consumer is ready | `SynchronousQueue` |
| Priority by comparator, accepting no finite capacity | `PriorityBlockingQueue` |
| Wait until delay expiration time | `DelayQueue` |
| Normal enqueue and consumer-waiting handoff | `LinkedTransferQueue` |
| Need add/remove from both ends and optional capacity bound | `LinkedBlockingDeque(capacity)` |

When a bounded queue is full, the choice of insertion operation determines backpressure:

- `put` blocks the producer until space becomes available.
- `offer` returns `false` immediately for the caller to handle overload.
- `offer(timeout, unit)` waits within a time budget and returns `false` if still full.
- `add` throws an exception if unable to add immediately.

With API-unbounded queues like `PriorityBlockingQueue` or `LinkedTransferQueue`, `put` does not create capacity-based backpressure. A limit at another layer such as a semaphore, rate limiter, admission control, or an upstream bounded queue is needed if waiting work volume must be controlled.

## 10. Fairness: fairness among waiting threads

Fairness is the policy for choosing which waiting producer/consumer gets access to the queue. It differs from element ordering:

- FIFO is the order in which elements are retrieved.
- Priority is element ordering by comparator.
- Fairness is the policy for distributing opportunity among waiting threads.

`ArrayBlockingQueue` allows choosing fairness in its constructor:

```java
BlockingQueue<Job> queue =
    new ArrayBlockingQueue<Job>(100, true);
```

`SynchronousQueue` also has a constructor accepting fairness. Fairness can reduce starvation among waiting threads, but typically lowers throughput or increases coordination overhead.

Do not assume that every FIFO queue is fair among producers. `LinkedBlockingQueue` does not provide a corresponding fairness parameter. Only enable fairness when thread fairness is a meaningful requirement, and re-measure performance.

## 11. Waiting strategies when taking elements

Choosing a queue also requires deciding how consumers wait:

| Retrieval method | When queue is empty |
| --- | --- |
| `remove()` | Throws `NoSuchElementException` |
| `poll()` | Returns `null` immediately |
| `take()` | Waits until an element is available |
| `poll(timeout, unit)` | Waits within timeout; returns `null` on expiration |

`null` is not a valid `BlockingQueue` message. Therefore, `poll()` returning `null` can be used to indicate no element is available yet; with `take()`, the thread only returns when it has retrieved an element or been interrupted.

Example of a consumer using timeout to check a stop signal:

```java
while (!Thread.currentThread().isInterrupted()) {
    Job job = queue.poll(500, TimeUnit.MILLISECONDS);
    if (job != null) {
        process(job);
    } else {
        checkShutdownSignal();
    }
}
```

If using `take()`, the consumer can wait indefinitely when the queue is empty and requires interruption or a sentinel protocol to stop. Choose the waiting approach according to latency requirements, load, and consumer lifecycle.

## 12. Example of choosing a queue for a work-processing pipeline

Suppose a system receives jobs from an API and processes them in workers:

```java
BlockingQueue<Job> queue =
    new ArrayBlockingQueue<Job>(300);

ExecutorService consumers = Executors.newFixedThreadPool(4);

for (int i = 0; i < 4; i++) {
    consumers.submit(() -> {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    });
}

boolean accepted = queue.offer(
    incomingJob, 100, TimeUnit.MILLISECONDS
);

if (!accepted) {
    respondOverloaded();
}
```

Choices here:

- FIFO preserves enqueue order in the queue.
- Capacity 300 limits the number of waiting jobs in memory.
- Timed `offer` bounds how long the producer request must wait.
- Consumers use `take` to wait when the queue is empty.
- If the queue is full for over 100 ms, the API responds with overload instead of holding request threads indefinitely.

The example illustrates queue policy, not the service's complete shutdown design. In a real application, you need to determine how to stop consumers, handle in-flight jobs, ensure no data is lost, and close the executor by its proper owner.

## 13. Memory consistency and element ownership

`BlockingQueue` has a memory consistency effect: **actions by thread A prior to placing an object into the queue happen-before actions by thread B subsequent to accessing or removing that object from the queue**. This happens-before relationship publishes changes made before enqueue; it does not synchronize object modifications occurring afterward.

Example:

```java
final class Job {
    int input;
}

Job job = new Job();
job.input = 42;
queue.put(job);
```

Consumer:

```java
Job received = queue.take();
System.out.println(received.input); // 42
```

Changes before enqueue are published to the consumer under the memory consistency contract. However, the queue does not make mutable objects thread-safe:

- Producers should not continue modifying the object after enqueuing if consumers may read it concurrently.
- If multiple consumers receive the same reference through another channel and modify the object, separate synchronization is required.
- Prefer immutable messages or a clear ownership-transfer convention after enqueuing.

## 14. Operational metrics to monitor

Do not choose a queue solely from throughput benchmarks. In operations, monitor:

| Metric | What to know |
| --- | --- |
| Queue depth | Is the backlog growing or shrinking? |
| Enqueue wait time | How long must producers wait to add elements? |
| Offer rejection count | How many jobs are rejected due to a full queue or no consumers? |
| Queue residence time | How long do jobs wait before a consumer takes them? |
| Consumer processing time | Are consumers processing slower than producer arrival rate? |
| Oldest item age | Is any element waiting too long or experiencing starvation? |
| Heap/GC pressure | Is the backlog holding too many objects in memory? |

With `PriorityBlockingQueue`, monitor wait times by priority level to detect starvation. With `DelayQueue`, monitor the count of due but unprocessed elements. With `SynchronousQueue`, monitor failed handoffs or producer wait counts.

## 15. Common mistakes when choosing a queue

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an unbounded queue for burst-prone loads | Backlog grows until causing heap/GC pressure | Use a bounded queue and an explicit overload policy |
| Using `PriorityBlockingQueue` while expecting FIFO | Processing order differs from enqueue order | Use a FIFO queue or a comparator expressing business order |
| Expecting priority queue iterator to follow priority order | Iterator does not guarantee priority order | Use `poll()`/`take()` to retrieve in priority order |
| Using `SynchronousQueue` as a buffer | Producers cannot accumulate tasks when consumers are busy | Choose a bounded queue if bursts must be absorbed |
| Using `DelayQueue` for schedules durable across restarts | Queue elements exist only in process memory | Persist deadlines durably and restore schedules on startup |
| Using `LinkedTransferQueue.put()` thinking producer waits for consumer | `put()` only enqueues without waiting for handoff | Use `transfer()` if waiting for consumer receipt is needed |
| Enabling fairness by default without measuring | May reduce throughput or fail to address actual starvation | Clarify fairness requirements and benchmark |
| Using a deque without specifying head/tail ends for add/remove | FIFO/LIFO order is unclear | Clearly specify `putFirst/putLast` and `takeFirst/takeLast` |
| Measuring only queue size | Misses wait time and processing latency | Track residence time, enqueue wait, and oldest age |
| Assuming a thread-safe queue protects objects inside | Data races can occur when objects continue being modified | Use immutable messages or ownership transfer |

## 16. Practice exercises

### Exercise 1: Choose bounded FIFO

A pipeline needs to preserve job arrival order and limit waiting jobs in memory to at most 1,000.

**Hint:** `ArrayBlockingQueue` or `LinkedBlockingQueue<>(1000)`. Choose based on contention characteristics, fairness, and benchmarks; both satisfy bounded FIFO.

### Exercise 2: Direct handoff

A producer may only send a job when a consumer is immediately ready to receive it, without storing a backlog.

**Answer:** `SynchronousQueue`. Use `offer` to try immediately or `put` if the producer is allowed to wait for a consumer to receive.

### Exercise 3: Prioritize urgent jobs

Jobs have a priority level, where smaller numbers mean more urgent. With the same priority, the earlier-arriving job must be taken first.

**Hint:** `PriorityBlockingQueue` with a comparator sorting priority ascending then sequence ascending. If backlog limiting is required, add admission control or a bounded queue at the intake layer.

### Exercise 4: Tasks only run after expiration time

Each element has a relative deadline and consumers must not take it before the delay expires.

**Answer:** `DelayQueue` with elements implementing `Delayed`; compute delay using monotonic time such as `System.nanoTime()`.

### Exercise 5: Wait until consumer receives message

A producer must know that a consumer has received the message before continuing.

**Answer:** `LinkedTransferQueue.transfer(e)` or timed `tryTransfer` if a time limit is needed. `put(e)` has no guarantee of waiting for consumer receipt.

### Exercise 6: Choose FIFO or LIFO

An algorithm needs to process the newest element first to model a work stack.

**Hint:** `LinkedBlockingDeque`; add and take at the same end for LIFO behavior. If FIFO is needed, add at the tail and take from the head.

## 17. Rules for applying in modern Java

1. Start from ordering requirements: FIFO uses `ArrayBlockingQueue`/`LinkedBlockingQueue`; priority uses `PriorityBlockingQueue`; delay uses `DelayQueue`; direct handoff uses `SynchronousQueue`.
2. Use a bounded queue when backlog limits and backpressure are needed; set an explicit finite capacity on `LinkedBlockingQueue` if using that implementation.
3. Understand that API-unbounded queues still have practical memory limits; monitor backlog and apply admission control when needed.
4. Choose `put`, `offer`, or timed `offer` according to waiting budget and overload policy.
5. Use `LinkedTransferQueue.transfer` when producers must wait for consumers to receive; `put` only enqueues elements.
6. Use `LinkedBlockingDeque` when business logic needs double-ended operations; explicitly specify FIFO or LIFO.
7. Enable fairness only when fairness among waiting threads is needed and performance impact has been evaluated.
8. Do not rely on a priority queue's iterator for priority ordering; use element retrieval operations.
9. Prefer immutable messages or ownership transfer after enqueuing; queue memory consistency does not protect subsequent modifications.
10. Measure queue depth, wait times, rejections, residence time, and oldest item age to confirm the queue fits real load.

Good queue selection starts with **processing order, backlog limits, and how producers handle backpressure**. When these requirements are clearly defined, Java's implementations express concurrency policies directly in the API and make producer-consumer pipelines easier to predict, monitor, and operate.
