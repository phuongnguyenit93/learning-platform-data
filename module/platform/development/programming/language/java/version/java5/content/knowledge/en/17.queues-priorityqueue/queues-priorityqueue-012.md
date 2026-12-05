# Priority-Based Task Processing Use Cases

## 1. Problem and objectives

In a system, not every job needs to be processed in exact receipt order. For example:

- A payment connectivity outage alert must be inspected before an ordinary metrics aggregation task.
- Critical service recovery work may be placed ahead of report update tasks.
- Urgent customer support requests may be prioritized over low-impact requests.
- A batch processor wants to pick the most important task **among those currently waiting**, rather than always picking the earliest submitted task.

`java.util.PriorityQueue`, present since Java 5 and still widely used, provides a heap-based **priority queue**. Unlike an ordinary FIFO queue, it retrieves the element considered **smallest under comparison order** first.

A priority-based job-processing system must address **two distinct problem layers**:

1. **Organizing retrieval order:** determining which task is retrieved next by `poll()` or `take()`. `PriorityQueue` handles this layer.
2. **Executing work:** running the action, controlling thread count, error handling, retries, load limiting, and ensuring completion. `PriorityQueue` itself **does not automatically provide** these capabilities.

After this lesson, you should be able to:

1. Model a `Job` with priority level, task payload, and receipt order.
2. Define a proper `Comparator` so important tasks are retrieved first.
3. Preserve **FIFO among tasks of the same priority** using a secondary `sequence` key rather than relying on unguaranteed heap stability.
4. Use `offer`, `peek`, and `poll` properly and recognize iteration-order limitations.
5. Design priority updates, error handling, starvation avoidance, and load control.
6. Distinguish single-threaded `PriorityQueue` from `PriorityBlockingQueue` when multiple producers/consumers exist.
7. Choose a solution matching durability, scalability, and real-world business requirements.

> **Scope:** This lesson focuses on features of the Java Collections Framework and concurrency APIs that still apply in modern Java. It does not use obsolete scheduling techniques or concurrency APIs.

## 2. Understanding the `Queue` contract before choosing `PriorityQueue`

`Queue<E>` is an interface in the Java Collections Framework. Commonly used methods:

| Need | Method returning special value | Method throwing exception when impossible |
| --- | --- | --- |
| Insert element | `offer(e)` | `add(e)` |
| Retrieve and remove head element | `poll()` | `remove()` |
| Inspect head element only | `peek()` | `element()` |

On an empty queue, `poll()` and `peek()` return `null`; `remove()` and `element()` throw `NoSuchElementException`. `Queue` uses `null` as the signal for no element in these APIs, so `PriorityQueue` **does not allow inserting `null` elements**.

For capacity-bounded queues, `offer(e)` may return `false` when there is no room, while `add(e)` may throw `IllegalStateException`. Regular `PriorityQueue` is **unbounded by a fixed configured capacity**; insertion can still fail from resource exhaustion, such as `OutOfMemoryError`. `initialCapacity` is only the initial memory size, **not a limit on accepted jobs**.

### 2.1. Where do FIFO and priority queues differ?

An ordinary FIFO queue, such as `ArrayDeque` used as a `Queue`, retrieves elements in insertion order:

```java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> fifo = new ArrayDeque<>();
fifo.offer("LOW");
fifo.offer("CRITICAL");

System.out.println(fifo.poll()); // LOW
```

`PriorityQueue` retrieves elements in the order specified by `Comparable` or `Comparator`:

```java
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> scores = new PriorityQueue<>();
scores.offer(30);
scores.offer(10);
scores.offer(20);

System.out.println(scores.poll()); // 10
System.out.println(scores.poll()); // 20
System.out.println(scores.poll()); // 30
```

For integers, "smallest" is naturally the smallest number. Yet in business logic, "highest priority" is often represented by a **lower score** such as `CRITICAL = 0`, `HIGH = 1`. What matters is aligning the meaning of the `Comparator` with how the application reads results.

### 2.2. Not a fully sorted queue for iteration

`PriorityQueue` uses a **heap**. It guarantees `peek()` and `poll()` see/retrieve the head element with priority according to the comparator, rather than guaranteeing the iterator returns all elements in priority order.

Code with a wrong assumption:

```java
PriorityQueue<Integer> q = new PriorityQueue<>();
q.offer(40);
q.offer(10);
q.offer(30);
q.offer(20);

// Không nên kỳ vọng vòng lặp dưới đây in 10, 20, 30, 40.
for (Integer value : q) {
    System.out.println(value);
}
```

If you want to **preview retrieval order without modifying the original queue**, copy and `poll()` sequentially; this is only suitable when the original state is not modified concurrently:

```java
PriorityQueue<Integer> copy = new PriorityQueue<>(q);
while (!copy.isEmpty()) {
    System.out.println(copy.poll()); // 10, 20, 30, 40
}
```

Do not use `PriorityQueue`'s `toString()`, `iterator()`, or `toArray()` as a display-order guarantee. If an ordered display list is desired, create a snapshot and `sort` with the same comparator or use a copy to `poll()`.

## 3. Designing the job model and priority rules

Before writing code, define the policy:

- **Priority levels:** `CRITICAL`, `HIGH`, `NORMAL`, `LOW`.
- **Order across levels:** `CRITICAL` before `HIGH`, then `NORMAL`, finally `LOW`.
- **Tasks at the same level:** take the earlier received job via ascending `sequence`.
- **Dequeue point:** a job already taken to run does not automatically return merely because a higher-priority job arrives later.
- **Outcomes and errors:** handle outside the queue, without letting one exception break the entire dispatch loop.

An explicit ordering table:

| Level | `rank` | Meaning |
| --- | ---: | --- |
| `CRITICAL` | 0 | Severe impact, needs processing first |
| `HIGH` | 1 | Important |
| `NORMAL` | 2 | Ordinary |
| `LOW` | 3 | Can be processed later |

Using an explicit `rank` attribute decouples business order from the enum's `ordinal()`. When changing enum constant positions in source code, we still preserve priority order per the intended contract.

### 3.1. Comparator needs two sorting tiers

```java
Comparator<Job> order = Comparator
        .comparingInt((Job job) -> job.priority.rank())
        .thenComparingLong(job -> job.sequence);
```

The comparator yields the order:

1. Lower `priority.rank()` is retrieved first.
2. On equal rank, lower `sequence` is retrieved first.

`PriorityQueue` **does not guarantee stability** for elements considered equal by the comparator. Adding a sequence number creates an explicit secondary key for jobs with equal priority. The condition is that `sequence` values are issued uniquely and remain unmodified while the element sits in the queue.

Do not compare using subtraction:

```java
// Không nên dùng nếu rank/sequence có miền giá trị lớn:
// (a, b) -> a.rank() - b.rank()
```

Subtraction can overflow and break the comparison rule. `Comparator.comparingInt`, `comparingLong`, or `Integer.compare`, `Long.compare` express intent more clearly and avoid overflow bugs of difference-based comparison.

## 4. Complete Java example: Single-threaded job processor

The following pattern intentionally executes in **one thread** to illustrate job retrieval order clearly. A job consists of an identifier, priority level, receipt order, and a `Runnable` action.

Save everything in file `PriorityWorkDemo.java`:

```java
import java.util.Comparator;
import java.util.Objects;
import java.util.PriorityQueue;

public final class PriorityWorkDemo {

    enum Priority {
        CRITICAL(0),
        HIGH(1),
        NORMAL(2),
        LOW(3);

        private final int rank;

        Priority(int rank) {
            this.rank = rank;
        }

        int rank() {
            return rank;
        }
    }

    static final class Job {
        final String id;
        final Priority priority;
        final long sequence;
        final Runnable action;

        Job(String id, Priority priority, long sequence, Runnable action) {
            this.id = Objects.requireNonNull(id, "id");
            this.priority = Objects.requireNonNull(priority, "priority");
            this.sequence = sequence;
            this.action = Objects.requireNonNull(action, "action");
        }
    }

    private static final Comparator<Job> ORDER =
            Comparator.comparingInt((Job job) -> job.priority.rank())
                      .thenComparingLong(job -> job.sequence);

    private final PriorityQueue<Job> pending = new PriorityQueue<>(ORDER);
    private long nextSequence = 0;

    public void submit(String id, Priority priority, Runnable action) {
        // Demo đơn luồng: việc gán sequence và offer diễn ra tuần tự.
        Job job = new Job(id, priority, nextSequence++, action);
        pending.offer(job);
    }

    public void executeAll() {
        Job job;
        while ((job = pending.poll()) != null) {
            System.out.print(job.id + " -> ");
            try {
                job.action.run();
            } catch (RuntimeException failure) {
                System.out.println("FAILED: " + failure.getMessage());
                // Ứng dụng thật cần ghi trạng thái và áp dụng retry/DLQ.
            }
        }
    }

    public static void main(String[] args) {
        PriorityWorkDemo scheduler = new PriorityWorkDemo();

        scheduler.submit("L-1", Priority.LOW,
                () -> System.out.println("background"));
        scheduler.submit("H-1", Priority.HIGH,
                () -> System.out.println("urgent A"));
        scheduler.submit("N-1", Priority.NORMAL,
                () -> System.out.println("regular"));
        scheduler.submit("C-1", Priority.CRITICAL,
                () -> System.out.println("incident"));
        scheduler.submit("H-2", Priority.HIGH,
                () -> System.out.println("urgent B"));

        scheduler.executeAll();
    }
}
```

Compile and run:

```text
javac PriorityWorkDemo.java
java PriorityWorkDemo
```

Output:

```text
C-1 -> incident
H-1 -> urgent A
H-2 -> urgent B
N-1 -> regular
L-1 -> background
```

**Analysis:**

- `C-1` was added later yet processed first because `CRITICAL` has `rank = 0`.
- `H-1` was processed before `H-2` because both have `HIGH` and `H-1` received a smaller `sequence`.
- `L-1` was added first yet processed last because it is `LOW`.
- The loop uses `poll()` to **completely remove** the running job from the queue.
- `try/catch` illustrates recording a business error so the entire queue is not abandoned. It does not yet provide retries or durable results after the process stops.

This is an **in-memory dispatcher**, not a distributed job scheduler, without durable storage and without concurrent execution. It solves the exact problem of choosing **the next job among waiting jobs**.

## 5. Priority order does not mean preempting running tasks

A serious misconception: "If `CRITICAL` exists, it is guaranteed to execute before every `LOW` job". The `PriorityQueue` contract **makes no such guarantee over time**.

Suppose:

1. At 09:00, a worker picks job `LOW-1` and starts processing for 20 seconds.
2. At 09:01, a new job `CRITICAL-1` is added to the queue.
3. The current worker is still executing `LOW-1`. `PriorityQueue` does not stop, preempt, or cancel it automatically.
4. Only when the worker returns to pick up work is `CRITICAL-1` prioritized.

Even with a perfect comparator, priority only acts on **the decision to pull work from the queue**, not directly on work already handed to a worker.

A typical timeline:

```text
Thời điểm       Worker                          Hàng đợi chờ
t0              lấy LOW-1                       []
t1              đang chạy LOW-1                 [CRITICAL-1]
t2              hoàn thành LOW-1                 [CRITICAL-1]
t3              lấy CRITICAL-1                  []
```

**Design implication:** If incident response within a very short deadline is required, you may need to split worker pools by priority group, manage cooperative timeouts/cancellation, or design another coordination mechanism. Simply putting everything into `PriorityQueue` does not create an OS with preemptive scheduling.

## 6. Operations to use inside the job-processing loop

| Operation | Example | Meaning for job system |
| --- | --- | --- |
| Submit job | `queue.offer(job)` | Adds job to waiting set |
| Inspect next job | `queue.peek()` | Inspects head job without removing |
| Take next job | `queue.poll()` | Retrieves and removes head job; returns `null` when empty |
| Check empty | `queue.isEmpty()` | Whether waiting jobs exist |
| Count waiting | `queue.size()` | Counts entries in queue; excludes running jobs |
| Remove specific job | `queue.remove(job)` | Attempts to remove a waiting job by `equals` |
| Find job | `queue.contains(job)` | Checks existence by `equals`, not by comparator |

If the queue is empty, `poll()` is safer than `remove()` in a loop where emptiness is normal. `peek()` does not modify the queue, yet do not split `peek()` and `poll()` into two steps assuming the same job across multiple threads; `PriorityQueue` is not multithread-safe to begin with, and even with a concurrent queue, two separate operations do not form an atomic transaction.

### 6.1. Algorithmic complexity

Key characteristics of `PriorityQueue`:

| Operation | Typical complexity | Remarks |
| --- | --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` | Heap adjusts element position |
| `poll()` / head `remove()` | `O(log n)` | Retrieves highest-priority element by comparator |
| `peek()` / `element()` | `O(1)` | Inspects head only |
| `contains(e)` | `O(n)` | No default ID lookup index |
| `remove(Object)` | `O(n)` | Usually must find element then adjust heap |
| `size()` | `O(1)` | Only reports number of elements remaining in queue |

The complexities above exclude **executing the job itself**, such as calling external APIs or writing to a database. Do not equate a fast queue operation with a job-processing system guaranteed to have low latency.

### 6.2. `PriorityQueue` does not forbid duplicate jobs

If two entries share the same ID, `PriorityQueue` can still hold both. A heap has no uniqueness mechanism by `job.id` and does not automatically deduplicate.

```java
PriorityQueue<Integer> q = new PriorityQueue<>();
q.offer(5);
q.offer(5);

System.out.println(q.size()); // 2
```

When duplicate tasks must be avoided, design for it separately: for example a `Map<String, Job>` by ID combined with the queue, or ensure idempotency at the storage layer. Note when adding a `Map` that additions/removals between map and queue must stay consistent, especially with multiple threads.

## 7. Increasing or decreasing priority of a waiting job

A heap is organized by comparator outcomes **at the time an element is inserted or the structure is adjusted**. If you silently mutate fields deciding order of an element already inside `PriorityQueue`, the heap **does not automatically reorder itself** to the new value.

Example **not to do**:

```java
class MutableJob {
    int rank;
    MutableJob(int rank) { this.rank = rank; }
}

PriorityQueue<MutableJob> q = new PriorityQueue<>(
        Comparator.comparingInt(job -> job.rank)
);

MutableJob job = new MutableJob(3);
q.offer(job);

// job.rank = 0; // Không có thông báo cho PriorityQueue để chỉnh heap.
// Kết quả poll/peek sau đó có thể không còn tuân thủ ưu tiên dự kiến.
```

Better model:

1. Keep attributes affecting the comparator **immutable** while the job stays in the queue.
2. If changing priority, **remove the old entry** then **insert a new entry** with the new rank/sequence.
3. If the job has already been picked by a worker, you cannot use `remove` from the queue to change the running job.
4. Define the policy for preserving old order versus issuing a new sequence when changing priority levels.

Example when holding the exact reference `Job oldJob` in the queue:

```java
boolean removed = queue.remove(oldJob); // O(n).
if (removed) {
    // Tạo đối tượng Job mới bất biến với mức ưu tiên mới.
    // queue.offer(updatedJob);
} else {
    // Job có thể đã được poll/cancel hoặc không tồn tại.
}
```

This is illustrative code, with `queue` and `updatedJob` managed inside the coordinating component. With multiple threads, the entire sequence **verify state -> remove -> create new -> insert** must be guarded as a coordinated operation, or use an appropriate update data structure/protocol. `PriorityBlockingQueue` provides thread safety for individual operations yet does not make the above sequence atomic on its own.

If reprioritizing large numbers of jobs by ID with high performance is needed, consider adding an index or versioned lazy invalidation; do not assume `PriorityQueue` directly supports `decreaseKey` like some heap structures in algorithm textbooks.

## 8. Multithreaded work: `PriorityQueue` is not thread-safe

`PriorityQueue` **is not synchronized**. If multiple threads insert/remove concurrently without protection, race conditions or inconsistent state can occur. Likewise, the `sequence` counter in the single-threaded example was not synchronized either.

For multi-producer and multi-consumer patterns, the Java library provides `java.util.concurrent.PriorityBlockingQueue<E>`:

```java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

PriorityBlockingQueue<PriorityWorkDemo.Job> waiting =
        new PriorityBlockingQueue<>(11, Comparator
                .comparingInt((PriorityWorkDemo.Job job) ->
                        job.priority.rank())
                .thenComparingLong(job -> job.sequence));

AtomicLong counter = new AtomicLong();

waiting.offer(new PriorityWorkDemo.Job(
        "H-3",
        PriorityWorkDemo.Priority.HIGH,
        counter.getAndIncrement(),
        () -> System.out.println("Work from another producer")
));

PriorityWorkDemo.Job next = waiting.take(); // Chờ nếu queue rỗng.
next.action.run();
```

The snippet reuses the nested `Job` and `Priority` types from the section 4 example, so place them in the same package or adjust access levels appropriately in a project. This is an **illustration of concurrent API usage**, not a worker program with full startup/shutdown/cleanup.

Differences to remember:

| Characteristic | `PriorityQueue` | `PriorityBlockingQueue` |
| --- | --- | --- |
| Ordered by comparator | Yes | Yes |
| Safe for individual concurrent operations | No | Yes |
| Has `take()` waiting when no work | No | Yes |
| Automatically executes `Runnable` | No | No |
| Has default hard capacity limit | No | No |
| Automatically ensures high-priority jobs finish first | No | No |
| Iterator guaranteed sorted | No | No |

`PriorityBlockingQueue.take()` can wait when the queue is empty and throw `InterruptedException`. A real worker loop needs an explicit shutdown policy:

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        PriorityWorkDemo.Job job = waiting.take();

        try {
            job.action.run();
        } catch (RuntimeException jobFailure) {
            // Ghi trạng thái lỗi; chọn retry hoặc dead-letter.
            System.err.println("Job failed: " + job.id);
        }

    } catch (InterruptedException stop) {
        Thread.currentThread().interrupt();
        break;
    }
}
```

When stopping a worker, calling `interrupt()` to wake `take()` is part of the shutdown policy; code owning the worker must manage threads/executors and unprocessed state. Never swallow `InterruptedException` and continue indefinitely as if no stop request occurred.

### 8.1. Actual ordering with multiple workers

With two workers, worker A might take `LOW-1` before `CRITICAL-1` is added; worker B might take `CRITICAL-1` later yet **finish earlier**. The system does not guarantee jobs finish in priority order.

In addition, using `AtomicLong.getAndIncrement()` as a tie-breaker across multiple producers creates **sequence-issuance order**, which may not match actual insertion order if two threads pause between taking a sequence and calling `offer()`. If business logic requires strict FIFO by receipt time, define and protect **a single sequential ingestion point** or corresponding transaction.

`PriorityBlockingQueue` also does not automatically implement a scheduler with preemption, fair scheduling, retries, and data durability.

## 9. Backpressure: do not let an unbounded queue exhaust memory

Both `PriorityQueue` and `PriorityBlockingQueue` are generally regarded as **unbounded** at the API level: the `initialCapacity` parameter does not create a maximum limit.

If producers add 50,000 jobs/second while consumers only process 5,000 jobs/second, waiting jobs grow rapidly. With jobs carrying large payloads, the queue can retain many objects and lead to increased GC or out-of-memory errors.

### 9.1. Capacity is a design concern

A serious system should decide:

- How many **pending + running** jobs to accept at most?
- When full, do producers wait, return an error, downgrade priority, spill to storage, or drop regenerable work?
- Is there a timeout when waiting for a slot?
- Are there quotas per tenant, task type, or priority group?
- Should urgent work be prioritized without starving ordinary groups?

These decisions are not solved merely by replacing `PriorityQueue` with `PriorityBlockingQueue`.

### 9.2. Bounding with `Semaphore`

One technique for in-memory processing is using a `Semaphore` to cap **the number of waiting or running jobs**. Illustrative example:

```java
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.Semaphore;

final class BoundedPriorityDispatcher {
    private final PriorityBlockingQueue<RunnableJob> waiting;
    private final Semaphore slots = new Semaphore(100);

    BoundedPriorityDispatcher(java.util.Comparator<RunnableJob> comparator) {
        waiting = new PriorityBlockingQueue<>(11, comparator);
    }

    void submit(RunnableJob job) throws InterruptedException {
        slots.acquire(); // Chờ đến khi còn quyền nhận một job.
        boolean submitted = false;
        try {
            waiting.put(job); // PBQ tự nó không giới hạn capacity.
            submitted = true;
        } finally {
            if (!submitted) {
                slots.release();
            }
        }
    }

    void processOne() throws InterruptedException {
        RunnableJob job = waiting.take();
        try {
            job.run();
        } finally {
            slots.release(); // Trả slot sau khi job thực sự kết thúc.
        }
    }

    interface RunnableJob extends Runnable {
    }
}
```

When using this, pass a consistent comparator for `RunnableJob`, such as one using priority rank and sequence. `processOne()` is a single execution explicitly invoked by an application worker, not a thread automatically spawned when constructing the dispatcher.

**Meaning of the bound:** Each accepted job must hold one permit until completion or cancellation along a path that releases the permit. If dropping a job from the queue due to cancellation/timeout, return the permit **exactly once** under the ownership policy. If workers are stopped while jobs remain, resolve cleanup and in-flight work handling. The illustrative snippet focuses on backpressure, not covering every shutdown/cancellation case.

If policy intends to bound **only the waiting count**, the permit can be released right when a worker removes the job from the queue instead of on completion. The two ways of measuring capacity have different meanings; choose according to system contract.

### 9.3. Notes when using `ThreadPoolExecutor`

`ThreadPoolExecutor` can accept a `BlockingQueue<Runnable>`; however, do not immediately pass a `PriorityBlockingQueue<Runnable>` into an executor assuming every task submitted via `submit()` will be ordered properly by priority. `submit()` usually wraps tasks in a `FutureTask`; those wrappers do not automatically carry a comparator matching `Job`'s priority, so specific integration design is needed.

Additionally, with an **unbounded work queue**, `maximumPoolSize` typically does not expand worker count the way readers intuitively expect; the executor prefers queueing work rather than spawning threads beyond `corePoolSize` in ordinary circumstances.

If a complete priority executor is required, design the task class and submission path to conform to the `Runnable`/`Future` contract, comparator, cancellation, and shutdown; or use a separate dispatcher paired with a worker pool. Do not equate a thread-safe queue with a complete execution framework.

## 10. Starvation: high priority can leave low-priority work waiting indefinitely

Suppose job `LOW-1` is waiting, while the system **continuously** receives `CRITICAL` or `HIGH` jobs faster than processing speed. If always selecting the highest priority, `LOW-1` may never run.

That is **starvation**: a valid task is continually postponed due to priority policy. A basic priority queue does not provide fairness or a maximum wait-time SLA.

Remedies depending on requirements:

1. **Controlled aging:** increase effective priority when a job has waited long enough.
2. **Quota/weighted scheduling:** process a number of high-level jobs then yield turns to other levels.
3. **Separate workers or queues:** guarantee minimum capacity for each group.
4. **Explicit deadlines:** tasks with execution deadlines may need deadline-based scheduling instead of static priority levels.
5. **Throttle high-priority sources:** prevent one client/tenant from monopolizing the entire system.

### 10.1. Do not put a ticking clock directly into the heap comparator

Error-prone example:

```java
// Không nên dùng comparator phụ thuộc trực tiếp vào thời gian hiện tại:
// Comparator<Job> order = Comparator.comparingInt(
//     job -> job.priority.rank() - calculateAging(System.nanoTime(), job)
// );
```

As time advances, comparison order among elements already inside the heap can also change, yet `PriorityQueue` **does not automatically reorder itself** to match that change. If the comparator shifts meaning while the queue holds data, `peek()/poll()` choices may no longer match expectations.

A safer approach for aging is:

- At defined intervals, rebuild the queue with a **fixed computed effective priority score** for each job, or
- Store jobs in multiple queues by tier and use a round-robin/weighted coordinator, or
- Use a structure/scheduler supporting dynamic priority policies and test fairness.

Each option must clearly define when aging scores update, which cases get promoted, and whether order within the same tier must preserve FIFO.

### 10.2. Priority differs from deadline scheduling

If the requirement is "run after 30 seconds" or "do not run before a timestamp", `PriorityQueue` **does not automatically wait by the clock**. `PriorityBlockingQueue.take()` retrieves the head element **as soon as the queue has an element**, without waiting until a timestamp stored inside the job.

For tasks needing execution at scheduled times, consider `ScheduledExecutorService` and `ScheduledThreadPoolExecutor`; for queues with delay semantics, explore `DelayQueue`. Combining **due time** and **importance level** is a distinct scheduling problem and may require two coordination layers.

## 11. Managing the job lifecycle: from receipt to completion

A priority queue only stores waiting elements. A real system needs explicit states and state-transition mechanisms.

Example:

```text
SUBMITTED -> QUEUED -> RUNNING -> SUCCEEDED
                    \-> CANCELLED
                         RUNNING -> FAILED
                                 -> RETRY_QUEUED
```

This diagram only describes a few common states; actual state-transition rules must be defined per system.

| State | Meaning | Who is responsible |
| --- | --- | --- |
| `QUEUED` | Job is still in queue | Dispatcher |
| `RUNNING` | Worker took job and is processing | Worker/runtime |
| `SUCCEEDED` | Job completed per contract | Business logic/tracking |
| `FAILED` | Execution failed | Error handler |
| `RETRY_QUEUED` | Retryable error; has delay/backoff policy | Retry scheduler |
| `CANCELLED` | Processing discontinued per cancellation rules | Cancellation manager |

### 11.1. Distinguish transient errors from permanent errors

Not every error should be put right back into a high-priority queue. If a job calls an external API that is down and keeps failing then immediately gets re-queued as `CRITICAL`, it can occupy workers and clog the entire queue.

Determine:

- **Retryable?** Network timeout differs from invalid schema data.
- **Retry cap:** avoid infinite loops.
- **Backoff:** appropriate waiting interval between attempts.
- **Idempotency:** will re-running the same job create duplicate transactions/writes?
- **Dead-letter or terminal failure state:** record root cause when unrecoverable.

If retries need delay, add a time-based scheduler; do not merely `offer()` the job back into `PriorityQueue` immediately.

### 11.2. Outcomes and state must be tracked separately

`poll()` shrinking the queue **does not mean the job succeeded**. A job may be running, failed, or canceled after being removed from the queue.

Do not use `queue.size() == 0` to conclude "all jobs are done" while workers are still processing. Track `queued`, `running`, `succeeded`, `failed`, and other critical states.

For tasks requiring durability across restarts, an in-memory `PriorityQueue` is insufficient. Consider durable job storage in a database or messaging/queue system with matching guarantees, along with recovery, job-claiming, and idempotency flows.

## 12. Priority-processing example in a real system

Suppose a service receives jobs to check order statuses:

| Job | Work | Priority | Rule |
| --- | --- | --- | --- |
| `job-101` | Investigate widespread payment outage | `CRITICAL` | Prioritized ahead of other waiting tasks |
| `job-102` | Sync a high-value order | `HIGH` | After CRITICAL, before NORMAL |
| `job-103` | Aggregate daily report | `LOW` | Runs when capacity allows |
| `job-104` | Check sync of another order | `HIGH` | After earlier HIGH job |
| `job-105` | Update search index | `NORMAL` | After HIGH, before LOW |

If all entered the queue before workers started and sequences were assigned in table order, the `poll()` order will be:

```text
job-101 (CRITICAL)
job-102 (HIGH)
job-104 (HIGH)
job-105 (NORMAL)
job-103 (LOW)
```

If `job-103` was already picked and started running **before** `job-101` was submitted, the queue cannot go back in time to run `job-101` first. That is the difference between **backlog dispatch order** and **completion order on the real timeline**.

### 12.1. Recommended components for production deployment

A simple architecture can be separated into:

```text
Producer / API
      |
      v
Validation + Authentication + Admission Control
      |
      v
Bounded Pending Jobs (priority + sequence)
      |
      v
Dispatcher / Worker Pool
      |
      +--> Success tracking
      |
      +--> Failure / Retry / Dead-letter
      |
      +--> Metrics / Logs / Tracing
```

If using an in-memory queue, the system must tolerate losing jobs not persisted durably if the process stops. If loss is unacceptable, persist jobs first or use a durable queue service with appropriate processing guarantees.

Useful metrics:

- Pending job count per priority level.
- Wait time (`enqueue -> start`) by level.
- Processing time (`start -> finish`).
- Success, failure, retry, and overdue job rates.
- Worker utilization and rejection/wait rates from backpressure.
- Wait age of the lowest-priority job to detect starvation.

Priority is not just getting the comparator right; it is also a matter of controlling **latency, load, and fairness** across the entire system.

## 13. Choosing a data structure by requirements

| Problem | Potentially suitable structure/API | Warning |
| --- | --- | --- |
| Single-threaded FIFO processing | `ArrayDeque` via `Queue` | No priority |
| Picking smallest element by comparator | `PriorityQueue` | Not thread-safe; does not execute work itself |
| Multiple producers/consumers, needing priority and waiting when empty | `PriorityBlockingQueue` | No hard capacity limit; needs backpressure |
| Running after a time interval | `ScheduledExecutorService` | Focuses on timing, not automatic business priority |
| Waiting until an element is due | `DelayQueue` | Uses `Delayed` and delay contract |
| Processor with fixed worker count taking ordinary tasks | `ExecutorService` / `ThreadPoolExecutor` | Does not implicitly guarantee priority by job field |
| Work must survive restarts with durable retries | Persistent storage/job service/messaging | In-memory `PriorityQueue` is insufficient |
| Priority with aging, quotas, and complex fairness | Specialized scheduler or multiple queues | Avoid comparator shifting while heap holds elements |

When choosing, first ask: **Do you need retrieval ordering, multithreaded execution, time-based due scheduling, or durable job processing?** None of the structures above solves every problem automatically.

## 14. Common mistakes during implementation

| Misconception | Truth to remember |
| --- | --- |
| "High priority" means rank number must be high | `PriorityQueue` takes the **smallest element by comparator**; define rank clearly |
| `PriorityQueue` processes FIFO for all elements | Follows comparator only; equal levels lack FIFO unless a tie-breaker is added |
| Iterating `PriorityQueue` with `for-each` shows priority order | Iterator/toArray are not guaranteed sorted |
| `null` can be inserted because `poll()` can return `null` | `PriorityQueue` rejects `null` |
| `peek()` already claims a job to run | `peek()` only inspects; `poll()` removes |
| Comparator updates heap automatically when job priority mutates | Must remove/re-insert or rebuild according to policy |
| `PriorityQueue` works directly across multiple threads | Not thread-safe; consider `PriorityBlockingQueue` or synchronization |
| `PriorityBlockingQueue(100, comparator)` caps at 100 jobs | `100` is only initial capacity, queue can still grow |
| `take()` lets new high-priority job interrupt running job | `take()` only pulls waiting work; does not preempt |
| Comparator can compare via `a.rank - b.rank` regardless of value range | Can overflow; use `comparingInt` or `Integer.compare` |
| `queue.size() == 0` means everything is finished | Excludes currently running jobs |
| Priority queue avoids starvation automatically | Low-tier jobs can wait very long when high-tier jobs arrive continuously |
| `PriorityQueue` handles retries, persistence, and spawning threads | It is only a data structure |
| Attaching `PriorityBlockingQueue` to `ThreadPoolExecutor` suffices to prioritize every `submit` | Must handle wrapper/comparator, lifecycle, and executor behavior |
| `AtomicLong` sequence guarantees exact insertion-time FIFO in every case | It produces issuance order; concurrent enqueues may differ from that order |

## 15. Exercises and answers

### Exercise 1: Predict job retrieval order

Given policy `CRITICAL = 0`, `HIGH = 1`, `NORMAL = 2`, `LOW = 3`; equal level compares ascending `sequence`.

| ID | Priority | Sequence |
| --- | --- | ---: |
| A | NORMAL | 0 |
| B | HIGH | 1 |
| C | LOW | 2 |
| D | HIGH | 3 |
| E | CRITICAL | 4 |

If all jobs are present before `poll()` begins, write the processing order.

**Answer:** `E -> B -> D -> A -> C`. `E` comes first due to critical level, `B` before `D` because both are HIGH yet `B` has a lower sequence. There is no requirement to call `sort` on the whole queue to achieve this order; the heap comparator governs each `poll()`.

### Exercise 2: Same priority without sequence

If the comparator only compares `priority.rank()`, will `B` always be retrieved before `D`?

**Answer:** No. `PriorityQueue` does not guarantee stable ordering among elements considered equal by the comparator. Add `sequence` or a valid secondary key if FIFO among equal-tier jobs is needed.

### Exercise 3: Low-priority task already running

A worker is processing `LOW-1` when `CRITICAL-1` is inserted. Does `PriorityQueue` stop `LOW-1`?

**Answer:** No. It only selects the next job when the worker returns to pull work. Stop/cancel/resource-partitioning mechanisms require separate design.

### Exercise 4: Mutating priority in place

A job already `offer`ed into `PriorityQueue` has `rank = 3`. The program directly modifies the `rank` field to `0`. Why should `peek()` not be trusted to reflect the new priority?

**Answer:** The heap structure is not rebuilt when an object inside mutates. Keep comparator fields immutable, remove the old entry and insert a new entry, or use a rebuild mechanism.

### Exercise 5: Two producers and workers

A system has two producers and two workers concurrently updating a `PriorityQueue`. Identify at least two problems.

**Answer:** (1) `PriorityQueue` is not thread-safe so a concurrent structure or synchronization is needed. (2) Sequence issuance must be safe and have a clear ordering policy. Additionally, multiple workers can finish jobs in a different order from dispatch even though the queue selects elements by comparator.

### Exercise 6: Full queue and retries

A system uses `PriorityBlockingQueue` with initial capacity 32, and producers accelerate rapidly. One `HIGH` job always fails and is immediately put back into the queue. Name three risks and one mitigation per risk.

**Answer:** (1) The queue remains unbounded and can grow until memory exhaustion -> add admission control/backpressure. (2) Failing job retried immediately clogs workers -> cap retry attempts and use backoff/time-based scheduling. (3) LOW-tier jobs suffer starvation -> add quotas, controlled aging, or dedicated workers per group. The system also needs idempotency and durable processing state if zero job loss is required.

### Exercise 7: Iterator and ordering

To export a backlog list in priority order, should `for (Job job : queue)` be used directly?

**Answer:** No. Use a copy of the queue and `poll()`, or create a snapshot and `sort` with the comparator. With multiple threads, snapshot creation must also have a consistent contract; the iterator does not become a sorted snapshot on its own.

## 16. Checklist and reference documentation

### Pre-implementation checklist

1. Define priority: does a lower rank mean more important or the reverse?
2. Is there a FIFO rule for equal-level jobs? Are sequences issued and stored consistently?
3. Are fields participating in the comparator **immutable** while the job sits in the heap?
4. Is `poll()` used in the right place and not confused with `peek()`?
5. Is it understood that `iterator()` does not guarantee priority order?
6. Is the queue accessed by multiple threads? If yes, which thread-safe structure is used and how is shutdown managed?
7. Are pending/running jobs capped, with a strategy when capacity runs out?
8. Is starvation avoided or is a maximum wait SLA defined for low-priority jobs?
9. Is priority separated from **time-based scheduling**?
10. Are retries, idempotency, cancellation, running jobs, and terminal failures tracked?
11. Do jobs need to survive restarts and ensure reprocessing?
12. Are tests covering poll order with all waiting jobs, as well as a high-priority job arriving **after** a worker starts processing?

### Standard reference sources

- [Java SE 25 — `java.util.Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): contract for `add/offer`, `remove/poll`, `element/peek`.
- [Java SE 25 — `java.util.PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): heap by natural/comparator order, rejecting `null`, complexity, no iterator-order guarantee, and not thread-safe.
- [Java SE 25 — `java.util.Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `comparingInt`, `thenComparingLong`, and comparison contract.
- [Java SE 25 — `java.util.concurrent.PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority queue for concurrent access, `take`, unbounded nature, and ordering rules.
- [Java SE 25 — `java.util.concurrent.Semaphore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): permits to support admission control.
- [Java SE 25 — `java.util.concurrent.ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) and [`ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): boundaries between work queue, worker pool, and time-based scheduling.

**Key takeaway:** `PriorityQueue` is an effective tool for **retrieving the next job by priority level**, not a complete job-execution system. Set comparator ordering clearly, use a sequence if FIFO among tied jobs is needed, do not rely on iterators to produce sorted order, and add concurrency handling, backpressure, retries, fairness, and persistence according to real operational requirements.
