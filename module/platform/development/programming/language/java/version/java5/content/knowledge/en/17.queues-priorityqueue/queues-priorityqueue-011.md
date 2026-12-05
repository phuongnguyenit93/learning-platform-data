# Thread-Safety Limitations of PriorityQueue

## 1. Problem: multiple threads pushing jobs into a priority queue simultaneously

Suppose an application receives requests with varying priority levels:

- **Urgent** requests must be processed before ordinary requests.
- Two ingestion threads push jobs into the queue simultaneously.
- One or more processing threads take the next job for execution.

`PriorityQueue<E>` in `java.util` is a suitable structure when needing to retrieve the smallest element by natural ordering or by a `Comparator`. However, **`PriorityQueue` is not thread-safe (*not thread-safe*)**: multiple threads must not access it concurrently without coordination if at least one thread modifies the queue.

This is a limitation to keep in mind when using collection APIs introduced in Java 5. In module **JAVA_VERSION_JAVA5**, under chapter **Queue and PriorityQueue**, this lesson focuses on mechanisms still practical in modern Java: concurrency limitations of `PriorityQueue`, how to synchronize access properly, and when to choose `PriorityBlockingQueue` from `java.util.concurrent`.

**Objectives after this lesson:** distinguish thread safety from priority ordering, recognize race conditions, choose the right queue type, design safe multi-step operations, and avoid mistaking `PriorityBlockingQueue` for a capacity-bounded queue.

## 2. What PriorityQueue guarantees and what it does not

`PriorityQueue` maintains a **heap** to support selecting the highest-priority element according to a `Comparator` (typically the **smallest** element in comparison). Example:

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(30);
queue.offer(10);
queue.offer(20);

System.out.println(queue.peek()); // 10
System.out.println(queue.poll()); // 10
System.out.println(queue.poll()); // 20
System.out.println(queue.poll()); // 30
```

In a single-threaded example:

- `offer(e)` adds an element to the heap.
- `peek()` inspects the head element **without removing it**; returns `null` when empty.
- `poll()` retrieves and removes the head element; returns `null` when empty.
- `remove()` (no-arg) also takes the head element but throws `NoSuchElementException` if empty.
- `PriorityQueue` **does not accept `null` elements**; no element carries the meaning "empty queue".

However, these properties **do not mean** operations can be performed arbitrarily from multiple threads.

### 2.1. Thread-safety limitations table

| Aspect | What does `PriorityQueue` guarantee? | What does it not guarantee? |
| --- | --- | --- |
| Priority ordering | `peek`/`poll` select the heap head by comparator order in valid usage | Does not guarantee iterator traverses in priority order |
| Add, take, remove | Works under the `Queue` contract when access is properly coordinated | Does not automatically synchronize between producers and consumers |
| Reading `size()` or `isEmpty()` | Reflects state when there are no uncoordinated concurrent modifications | Does not create a stable snapshot for subsequent operations |
| Iterator | Has a best-effort *fail-fast* mechanism | Exceptions cannot be relied upon to detect all concurrent modifications |
| Equal priority | Either element may stand at the head according to comparator | Does not guarantee FIFO or insertion order among equal-priority elements |
| Concurrency | Can be used from multiple threads **if all related accesses are protected by the same synchronization mechanism** | Not a concurrent collection with internal locking |
| Waiting for work | `poll()` returns immediately (or `null`) | Does not support `take()` waiting for an element |

`PriorityQueue` is designed as an unsynchronized collection. If multiple threads mutate the same instance without synchronization, the result is not merely "getting the wrong order": the heap can be corrupted, data lost, inconsistent state read, or runtime errors raised, depending on execution interleaving.

## 3. Why seemingly simple operations still have race conditions

A single `offer` is not just "writing one element into one slot". The heap implementation may have to check size, ensure storage capacity, and move elements to maintain the priority relation.

Similarly, `poll` typically involves multiple steps: updating size, taking the head element, and restoring the heap property.

Suppose two producers run simultaneously:

```text
Producer A                      Producer B
----------                      ----------
Đọc size hiện tại               Đọc size hiện tại
Tính vị trí / điều chỉnh heap    Tính vị trí / điều chỉnh heap
Ghi dữ liệu mới                  Ghi dữ liệu mới
Cập nhật trạng thái              Cập nhật trạng thái
```

Without synchronization, steps can interleave. This is only a diagram explaining the risk, **not a fixed execution schedule** or a promise that every JVM always exhibits this exact failure. The key point is that the `PriorityQueue` API does not guarantee those update sequences execute atomically across threads.

Another bug can occur even with a thread-safe structure if multiple calls are combined incorrectly:

```java
// KHÔNG an toàn khi có consumer khác:
// if (!queue.isEmpty()) {
//     Job job = queue.remove();
// }
```

After one thread sees the queue is non-empty, another thread may take the last element before the `remove()` call happens. With an unsynchronized `PriorityQueue`, the problem is even worse; with a concurrent queue, **a "check-then-act" sequence still does not turn into an atomic transaction automatically**.

Do not use `Thread.sleep(...)` or `volatile` on a reference variable pointing to a `PriorityQueue` to "fix" a race condition:

```java
// volatile chỉ áp dụng cho việc đọc/ghi chính biến tham chiếu;
// nó không biến các thao tác nội bộ của PriorityQueue thành thread-safe.
// private volatile PriorityQueue<Job> shared = new PriorityQueue<>();
```

The solution is proper **synchronization and inter-thread communication**, not relying on sleep intervals or luck in a single test run.

## 4. Approach 1: guard PriorityQueue with a shared lock

If a `PriorityQueue` already exists and the application must continue using it, all accessing operations can be guarded with **the same lock**.

### 4.1. A wrapper class that does not expose the underlying queue

The following example uses `synchronized` to protect `offer`, `poll`, and creating a copy:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

final class LockedPriorityQueue<E> {
    private final Object lock = new Object();
    private final PriorityQueue<E> delegate;

    LockedPriorityQueue(Comparator<? super E> order) {
        delegate = new PriorityQueue<>(11, order);
    }

    void offer(E item) {
        synchronized (lock) {
            delegate.offer(item);
        }
    }

    E poll() {
        synchronized (lock) {
            return delegate.poll();
        }
    }

    int size() {
        synchronized (lock) {
            return delegate.size();
        }
    }

    List<E> snapshotInPriorityOrder() {
        synchronized (lock) {
            PriorityQueue<E> copy = new PriorityQueue<>(delegate);
            List<E> ordered = new ArrayList<>(copy.size());

            while (!copy.isEmpty()) {
                ordered.add(copy.poll());
            }
            return ordered;
        }
    }
}
```

Important points:

1. `delegate` is `private`, never returning a reference to the underlying queue to external code.
2. Every method interacting with the queue synchronizes on **the exact same `lock` object**.
3. `snapshotInPriorityOrder()` copies the queue while holding the lock, then polls sequentially on the copy by priority; it does not return the underlying queue's iterator.
4. `new PriorityQueue<>(delegate)` preserves the comparator when copying from a `PriorityQueue`; the copy holds the original **element references**, not deep copies of each object.
5. Operations in the example are **non-blocking**: `poll()` returns `null` if empty. If consumers need to wait for work, `PriorityBlockingQueue` is usually simpler than building a manual wait loop with `wait/notify`.

A wrapper only makes sense when **all access points** go through it. If any code still calls `delegate.offer(...)` directly or holds an iterator outside the lock, thread safety is broken.

### 4.2. Must synchronize the entire sequence of operations requiring consistency

The following snippet calls two individually locked methods yet **does not** form a single transaction:

```java
// Không nên dựa vào kết quả size() để quyết định poll()
// khi các luồng khác vẫn đang offer/poll.
if (safeQueue.size() > 0) {
    Job job = safeQueue.poll(); // Vẫn có thể trả null.
}
```

If you just need to take one element when available, the better way is to call **a single `poll()` method** and check its return value:

```java
Job job = safeQueue.poll();
if (job != null) {
    process(job);
}
```

For complex rules requiring "check a condition and modify the queue at the same instant", define **a method on the wrapper class** and execute all steps under one lock. Do not compose individually synchronized methods externally assuming the entire sequence is atomic.

### 4.3. Synchronization is not the same as proper waiting

If using `wait()`/`notifyAll()` to build a manual blocking queue, the program must also handle **spurious wakeups**, `while`-loop wait conditions, `InterruptedException`, notifications on insertion, and queue shutdown lifecycles. This is error-prone and usually unnecessary.

For truly concurrent producer/consumer workflows, prefer built-in concurrency APIs instead of inventing your own waiting mechanism.

## 5. Approach 2: use PriorityBlockingQueue when multiple threads exist

`java.util.concurrent.PriorityBlockingQueue<E>` is a **thread-safe `BlockingQueue`** ordered by priority. It is the standard choice when multiple producers/consumers access a priority queue concurrently.

```java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue = new PriorityBlockingQueue<>();

queue.offer(30);
queue.offer(10);
queue.offer(20);

System.out.println(queue.take()); // 10
```

Core differences:

- Individual operations such as `offer`, `poll`, and `take` are designed for safe use across threads.
- `take()` **waits when the queue is empty** and can be interrupted with `InterruptedException`.
- `poll()` immediately returns the head element or `null` if empty.
- `PriorityBlockingQueue` uses the elements' natural ordering or a provided `Comparator`.
- Elements with the same priority **are not guaranteed FIFO** if the comparator lacks a secondary rule.
- **This queue has no fixed capacity limit**: the `initialCapacity` parameter only determines initial capacity of the storage structure, not a maximum element count.

### 5.1. Comparing key APIs

| Situation | `PriorityQueue` | `PriorityBlockingQueue` |
| --- | --- | --- |
| Multiple threads calling `offer/poll` | Requires external synchronization | Thread-safe per operation |
| Waiting until an element is available | No `take()` | Has `take()` |
| `poll()` when empty | Returns `null` | Returns `null` |
| Priority order | By comparator/natural order | By comparator/natural order |
| Equal priority has FIFO? | No | No |
| Queue has bounded element count? | No | **No** |
| `put(e)` waits for free space | No `put` | **Does not wait for capacity**; queue does not block on capacity |
| Iterator | Unsafe under concurrent modification without external lock | *Weakly consistent*, no priority-order guarantee |
| Check-then-take sequence atomic? | No, unless whole sequence is locked | **No** merely because each operation is safe |

An important note: `PriorityBlockingQueue` lets multiple threads interact safely with the queue, yet **does not automatically make individual job-processing logic thread-safe**. If jobs concurrently mutate a shared resource, that resource still needs an appropriate protection mechanism.

### 5.2. Capacity is not backpressure

Constructor:

```java
PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<>(100);
```

**`100` is the initial capacity, not a 100-element limit.** The queue can still grow if producers insert faster than consumers process. `put` and `offer` do not provide **capacity-based backpressure** like a bounded blocking queue.

If the system needs to bound memory and job-admission rate:

- If **priority is not needed**, consider `ArrayBlockingQueue` or an appropriate bounded `BlockingQueue`.
- If **both priority and bounding are needed**, you must also design a quota/semaphore mechanism, rejection policy, producer throttling, or a verified bounded priority queue implementation.
- Do not use `size() < limit` then `offer(...)` as a safe bounding measure when multiple producers run in parallel; the check/insert sequence is not atomic and can exceed the limit.

Choosing a data structure must consider **priority**, **concurrency**, **waiting when empty**, and **memory limits** simultaneously, because no single standard queue satisfies all four out of the box.

## 6. Complete Java program: two producers and priority ordering

Example using `ExecutorService`, `Future`, and `PriorityBlockingQueue`. Two producers add jobs via executor threads; after both finish, the program retrieves them in priority order.

To make results easy to verify, each job carries three pieces of data: name, priority level, and a sequence number as a **tie-breaker**. **Smaller priority numbers are processed first**.

Create file `PriorityQueueConcurrencyDemo.java`:

```java
import java.util.Comparator;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.PriorityBlockingQueue;

public class PriorityQueueConcurrencyDemo {

    static final class Job {
        final String name;
        final int priority;
        final long sequence;

        Job(String name, int priority, long sequence) {
            this.name = name;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    static final Comparator<Job> ORDER =
        Comparator.comparingInt((Job j) -> j.priority)
                  .thenComparingLong(j -> j.sequence);

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        // 11 là initialCapacity, KHÔNG phải capacity tối đa.
        PriorityBlockingQueue<Job> tasks =
                new PriorityBlockingQueue<>(11, ORDER);

        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<?> producerA = workers.submit(() -> {
                tasks.offer(new Job("report", 3, 0));
                tasks.offer(new Job("payment", 1, 2));
            });

            Future<?> producerB = workers.submit(() -> {
                tasks.offer(new Job("security", 1, 1));
            });

            // Chờ các producer hoàn tất trước khi in thứ tự duyệt.
            producerA.get();
            producerB.get();

            System.out.println("size=" + tasks.size());

            for (int i = 0; i < 3; i++) {
                Job next = tasks.take();
                System.out.println(
                    next.name + ":p" + next.priority + ":s" + next.sequence
                );
            }

            // take() có thể chờ nếu queue chưa có phần tử.
            Future<Job> consumer = workers.submit(new Callable<Job>() {
                @Override
                public Job call() throws InterruptedException {
                    return tasks.take();
                }
            });

            tasks.offer(new Job("late", 0, 3));
            System.out.println("take=" + consumer.get().name);
        } finally {
            workers.shutdown();
        }
    }
}
```

Run with JDK 8 or above (using lambdas and Java 8 `Comparator` factory methods):

```bash
javac PriorityQueueConcurrencyDemo.java
java PriorityQueueConcurrencyDemo
```

Expected output:

```text
size=3
security:p1:s1
payment:p1:s2
report:p3:s0
take=late
```

**Detailed explanation:**

1. The two producers may interleave execution, yet `PriorityBlockingQueue` protects insertions from race conditions on the queue structure.
2. The two `Future.get()` calls serve to wait for producers to finish; when the retrieval loop starts, all three jobs are already in the queue.
3. The comparator checks `priority` first, so `security` and `payment` (priority 1) come before `report` (priority 3).
4. With equal priority 1, the comparator next checks `sequence`, so `security` (1) comes before `payment` (2). It does not depend on the actual thread execution order or the order `offer` calls occurred.
5. After three `take` calls, the queue is empty. Another consumer is submitted and eventually receives the `late` job when it is added. Depending on scheduling, `take()` may actually wait briefly or find the job already present; both satisfy the contract.
6. `shutdown()` stops the executor from accepting new tasks. The program uses `Future.get()` to ensure tasks have completed, avoiding `Thread.sleep` for synchronization.

**Clarifying the meaning:** the example demonstrates valid usage of the concurrent API and illustrates retrieval order once elements are all present; it does not prove that arbitrary tasks flowing through a queue are always processed in priority order by real-world arrival time.

## 7. "Thread-safe" does not mean atomic across multiple operations

Even with `PriorityBlockingQueue`, externally composed operations can still suffer races:

```java
// Không coi đoạn này là một thao tác nguyên tử khi có consumer khác.
if (!tasks.isEmpty()) {
    Job head = tasks.peek();
    Job removed = tasks.poll();
    // head có thể không phải chính removed.
}
```

Between `peek` and `poll`, another thread may take the head element or add a higher-priority element. `size()`, `isEmpty()`, and `peek()` describe state at the instant they are called, without "reserving" an element for the next call.

If needing to take an element:

```java
Job next = tasks.poll();
if (next != null) {
    process(next);
}
```

If needing to wait for an element:

```java
Job next = tasks.take();
process(next);
```

Here, **a single `poll()` or `take()` call** performs selection and removal of the queue head as a thread-safe operation. `process(next)` happens **after the job has left the queue**: the queue does not automatically guarantee the job will finish, be recorded as succeeded, or be processed exactly once if the process fails midway.

If business logic requires "checking another state then taking a job" as a transaction, design a dedicated coordination mechanism. Do not call multiple methods on a concurrent collection assuming the entire group of calls is locked together.

## 8. Other limitations remain when using PriorityBlockingQueue

### 8.1. Priority only applies among elements currently in the queue

Suppose a consumer takes a priority-5 job first, and afterward a producer adds a priority-1 job. The priority-1 job **cannot go back in time** to be retrieved before a job that already left the queue.

Therefore:

- `PriorityBlockingQueue` guarantees **selecting the head element by comparator during retrieval**, not a global order across all jobs in the system.
- Parallel execution by multiple consumers can allow a low-priority job to **finish before** a high-priority job taken later, because processing durations vary.
- A system continuously receiving high-priority jobs can make low-priority jobs wait very long. The queue does not provide business-level *aging* or anti-starvation mechanisms on its own.

If fair SLAs across priority levels are desired, add a separate scheduling policy and measure actual load.

### 8.2. Order among equal elements is unspecified

When the comparator returns `0` for two jobs, `PriorityQueue` and `PriorityBlockingQueue` do not guarantee they are retrieved in insertion order.

Solution if a stable rule is required:

```java
Comparator<Job> order =
    Comparator.comparingInt((Job j) -> j.priority)
              .thenComparingLong(j -> j.sequence);
```

`sequence` can be issued from `AtomicLong.getAndIncrement()` when accepting a job. However, distinguish **sequence-issuance order** from **actual insertion order**: in multithreading, one thread might receive a number first yet execute `offer` after another thread.

If FIFO at a specific receipt point is needed, design sequence issuance right at that coordinated ingestion point; do not take values issued from independent threads and infer an unspecified global order.

### 8.3. Do not mutate fields used for comparison while elements sit in the heap

Example to avoid:

```java
// Ví dụ rủi ro: nếu priority là trường mutable.
Job job = new Job("mail", 5, 1);
tasks.offer(job);

// Không đổi priority của job sau khi đưa vào heap
// (ví dụ job.priority = 0 nếu trường không phải final).
```

The heap does not reorganize itself merely because an object's contents changed. The same risk exists with both queue types. If priority must change, design objects with immutable comparison fields and update through an explicitly coordinated workflow (such as cancelling/removing then re-adding under appropriate rules).

In the complete example, `priority` and `sequence` are `final`, keeping comparison order stable.

Comparators must also be consistent and safe when called from multiple threads. Avoid comparators that depend on shared mutable state or have side effects.

### 8.4. Do not use an iterator to take jobs by priority

```java
for (Job job : tasks) {
    // KHÔNG bảo đảm job xuất hiện theo thứ tự ưu tiên.
}
```

`PriorityBlockingQueue`'s iterator is *weakly consistent*: it can traverse while other threads modify the queue without using `PriorityQueue`'s fail-fast model, yet it **does not promise priority order** or an immutable point-in-time snapshot of the entire state.

With `PriorityQueue`, the iterator is also **not** guaranteed to traverse in priority order, and must not be arbitrarily iterated while other threads mutate without an external lock.

If wanting to **process** jobs by priority, use `poll`/`take`. If wanting to **capture a report by priority** without losing jobs, create a copy/snapshot in alignment with the synchronization mechanism and pull elements from the copy, like `snapshotInPriorityOrder()` in section 4.

### 8.5. Enqueueing too fast can exhaust memory

Because `PriorityBlockingQueue` does not bound element count, producers can accumulate jobs faster than consumers resolve them. This can increase GC pressure, latency, memory footprint, or cause resource errors.

Common remedies include rate-limiting producers, capping pending requests, monitoring queue depth, job-rejection mechanisms, and recovery mechanisms. **Thread safety only solves concurrent access to the data structure**, not overload by itself.

## 9. Java Memory Model and job state synchronization

Thread safety involves two distinct layers of concerns:

1. **Safety of the queue structure:** can insertions/removals happen without corrupting the heap or breaking internal consistency?
2. **Safety of job data:** how are fields of `Job` objects and other state observed, mutated, and coordinated across threads?

With `PriorityQueue` guarded by `synchronized`, `unlock` and `lock` actions on **the same monitor** provide the necessary *happens-before* relationship under the Java Memory Model. However, users must obey that exact locking scheme in all relevant places.

With `PriorityBlockingQueue` (a `BlockingQueue` in `java.util.concurrent`), the concurrent collection's memory-consistency contract ensures producer actions **prior to placing an object into the queue** are properly visible to the consumer **after taking/accessing that object**. This supports safe work handoff between threads.

However, if after `offer(job)`, the producer continues mutating mutable fields of `job` while the consumer reads them, the queue does not guard those new accesses. Design job objects as immutable whenever possible or use proper synchronization for mutable state.

### A common design bug

```java
// Không nên:
// 1. Producer offer(job).
// 2. Producer sửa các trường của job không có đồng bộ.
// 3. Consumer take() rồi đọc các trường ấy.
// Việc queue thread-safe không làm bước 2 và 3 tự an toàn.
```

Do not confuse **safely transferring an object through a queue** with **permission to mutate an object unconditionally from multiple threads**.

## 10. When to choose which structure?

| Need | Option to consider | Remaining limitation |
| --- | --- | --- |
| Single-threaded algorithm needing elements by priority | `PriorityQueue` | Not automatically thread-safe |
| Existing priority queue, few access points, needs synchronization | `PriorityQueue` wrapped by a shared lock | Must lock every operation and related sequence; no built-in `take` |
| Multiple producers/consumers, need waiting when empty and priority retrieval | `PriorityBlockingQueue` | Unbounded capacity; no FIFO guarantee on equal priority |
| Multiple producers/consumers, need element count limit, no priority needed | `ArrayBlockingQueue` | Does not sort elements by priority |
| Need both **priority and pending limit** | Priority queue design plus verified admission/backpressure mechanism | More complex, requires clear atomicity and lifecycle rules |

Do not use `Collections.synchronizedCollection(new PriorityQueue<>())` and cast the result to `Queue`. That method returns a wrapper under the `Collection` interface, not a synchronized `Queue` API with full `Queue` semantics. When needing to preserve `Queue` and operations like `poll`, a custom wrapper or `PriorityBlockingQueue` is clearer.

If using `PriorityBlockingQueue` as the *work queue* in `ThreadPoolExecutor`, ensure the `Runnable` objects actually placed in the queue have a valid comparison method. In particular, `submit(...)` usually wraps tasks in a `FutureTask`; the original `Runnable` having a priority does not mean the generated wrapper is automatically comparable. Do not integrate these two APIs via a mere cast; design an appropriate comparator/task-wrapper strategy.

## 11. Common mistakes and fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Two threads concurrently calling `offer` on regular `PriorityQueue` | Heap and internal state are unsynchronized | Lock all access or use `PriorityBlockingQueue` |
| Using `volatile PriorityQueue` believing it is safe | `volatile` does not lock internal operations | Use a shared monitor or concurrent collection |
| Calling `size`/`isEmpty` then `remove` from two consumers | Check and take are not atomic | Use `poll`/`take`; if multi-step transaction needed, design proper locking |
| Iterating iterator believing it is sorted by priority | Iterator has no contract to traverse in heap-head order | Retrieve via `poll`/`take` or sort a snapshot |
| Believing `PriorityBlockingQueue(100)` holds only 100 elements | `100` is only initial capacity | Have a separate backpressure strategy |
| Believing `take()` guarantees task completion | `take` only pulls from queue | Design retries, idempotency, and business error handling |
| Mutating priority of element sitting in heap | Heap does not self-reorganize when comparison key is edited | Use immutable comparison keys and controlled update operations |
| Assuming equal priority means first-in, first-out | Tie-breaking is not guaranteed | Add a sequence criterion with clear semantics |
| Assuming all high-priority tasks finish first | Parallel execution and differing arrival times exist | Separate job-retrieval order from completion order |
| Thinking a thread-safe queue makes mutable `Job`s thread-safe | Queue only guards structure and element transfer | Use immutable data or synchronize `Job` state |

## 12. Self-check exercises

Consider the program:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.concurrent.PriorityBlockingQueue;

class Exercise {
    static final class Item {
        final String name;
        final int priority;

        Item(String name, int priority) {
            this.name = name;
            this.priority = priority;
        }
    }

    static final Comparator<Item> ORDER =
        Comparator.comparingInt((Item item) -> item.priority);
}
```

**Questions:**

1. If two threads call `offer` concurrently on the same `PriorityQueue<Item>` without an external lock, can we rely on the correctness of the heap?
2. If using `PriorityBlockingQueue<Item>`, is each `offer` or `poll` call thread-safe? Then is `if (!q.isEmpty()) q.remove()` an atomic transaction?
3. With smaller `priority` being more important, between two items with `priority == 1`, does the queue guarantee first-in, first-out?
4. Will `new PriorityBlockingQueue<Item>(10, Exercise.ORDER)` reject the 11th item just because of parameter `10`?
5. If consumers should wait when the queue is empty, should `poll()` or `take()` be used? What exception must be considered?
6. When iterating `for (Item item : queue)`, is the result guaranteed to be in priority order?
7. If a low-priority item was already taken and is being processed, and then a higher-priority item arrives, can the queue "take back" the item already handed to the consumer?
8. A job is retrieved with `take()` and throws an exception during processing. Does the queue automatically put it back and guarantee exactly-once processing?

**Answers and explanations:**

1. **No.** `PriorityQueue` is not thread-safe; all read/write accesses must be properly coordinated when concurrent modification exists.
2. **Yes** for each individual operation protected by `PriorityBlockingQueue`. **No** for the entire sequence; another thread can empty the queue between the check and `remove()`.
3. **No.** The comparator only returns equal priority, with no FIFO contract. A secondary criterion is needed if deterministic ordering is desired.
4. **No.** `10` is initial capacity; the queue is not bounded by that parameter.
5. Use `take()` if waiting for an element to appear is needed; it can throw `InterruptedException` when the thread is interrupted while waiting.
6. **No.** Iterators do not guarantee priority order in either `PriorityQueue` or `PriorityBlockingQueue`.
7. **No.** The queue decides among elements present at retrieval time; it cannot recall an already-dispatched task merely because higher priority arrives later.
8. **No.** Queues do not provide transactions/acknowledgements or exactly-once processing. Separate error handling, retry, idempotency, and monitoring mechanisms are required.

## 13. References

- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): explicitly notes unsynchronized structure, head ordering, iterator characteristics, and core operations.
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): thread safety, priority, tie-breaking, capacity, and iterator.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): `take`/`put` contract and memory consistency effects.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded-capacity queue option when priority is not needed.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker organization and work-queue selection.
- [JLS 17.4 — Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): happens-before relations and thread coordination rules.

**Key takeaway:** `PriorityQueue` is suited to single-threaded priority algorithms, yet **is not safe when multiple threads operate without synchronization**. If multiple producers/consumers are needed and consumers wait when empty, prefer `PriorityBlockingQueue`; remember that it **is unbounded**, does not guarantee FIFO on equal priority, and does not make multi-operation sequences or mutable job data atomic. Concurrent queue design must be paired with load management, priority rules, and contract-accurate testing.
