# DelayQueue, Delayed, and Element Expiration Timing

## 1. Problem: Add Immediately, Retrieve When Due

A system may need to store elements that should only be processed after a certain point in time: expired sessions, notifications due to be sent, caches needing refresh, retries that have come due, or records to be cleaned up after a duration.

`DelayQueue<E extends Delayed>` is a blocking queue in the Java Collections Framework for data types that have a delay time. The element with the earliest expiration time sits at the head of the queue. A consumer can only take an element once its delay time has expired.

Key points:

- Producers can **add elements to the queue immediately**, even if the processing time is still in the future.
- `poll()` only retrieves an element that has come due; if no element has come due yet, it returns `null`.
- `take()` waits until the head element has come due.
- `peek()` can see the head element even if that element has not yet come due.
- `DelayQueue` does not execute work itself; a consumer must take the element and perform the corresponding action.

Conceptual example:

```text
Thời điểm hiện tại: 10:00:00

Queue:
  session-A hết hạn 10:00:10
  session-B hết hạn 10:00:05
  session-C hết hạn 10:00:30

Thứ tự ưu tiên:
  session-B -> session-A -> session-C

10:00:00: producer thêm cả ba phần tử
10:00:05: consumer lấy session-B
10:00:10: consumer lấy session-A
10:00:30: consumer lấy session-C
```

`DelayQueue` and `Delayed` have existed since Java 5 and remain standard APIs in modern Java. They are useful when you need a queue of events that have a processing-eligibility time; for general task scheduling, `ScheduledExecutorService` is usually a more suitable abstraction.

## 2. What Are DelayQueue and Delayed?

`Delayed` is an interface extending `Comparable<Delayed>`. An element implementing this interface must provide its remaining delay time and comparison order:

```java
public interface Delayed extends Comparable<Delayed> {
    long getDelay(TimeUnit unit);
}
```

`DelayQueue<E extends Delayed>` is a `BlockingQueue<E>` that only allows elements implementing `Delayed`:

```java
import java.util.concurrent.DelayQueue;
import java.util.concurrent.Delayed;

DelayQueue<Delayed> queue = new DelayQueue<Delayed>();
```

Responsibility model:

| Component | Responsibility |
|---|---|
| `Delayed` implementation | Holds the deadline or expiration time, returns remaining time, and compares order |
| `DelayQueue` | Orders elements by delay time, supports concurrent producers/consumers |
| Producer | Creates and inserts elements into the queue |
| Consumer | Waits, retrieves expired elements, and then performs the work |
| Application | Handles retry, expiration, cleanup, or business actions |

The queue does not know about "expired session" or "send email". It only knows which element currently has the smallest delay and which element is eligible to be retrieved.

## 3. getDelay(TimeUnit): Remaining Time Until Deadline

`getDelay(unit)` returns the remaining time before the element's delay expires, expressed in the requested unit:

```java
long remainingMillis = delayed.getDelay(TimeUnit.MILLISECONDS);
long remainingNanos = delayed.getDelay(TimeUnit.NANOSECONDS);
```

Convention:

- Positive value: the element is not yet due.
- Zero value: due, or remaining time is less than the resolution of the requested unit.
- Negative value: the deadline has passed.

`DelayQueue` uses the delay time to decide which element can be retrieved. Therefore, `getDelay` must reflect the actual deadline and decrease over time.

Do not return a fixed number saved when the element was created. If you only store `delayMillis = 5000` and always return 5000, the queue will think the element never expires.

A correct example must compute remaining time from the deadline:

```java
public long getDelay(TimeUnit unit) {
    long remaining = deadlineNanos - System.nanoTime();
    return unit.convert(remaining, TimeUnit.NANOSECONDS);
}
```

## 4. compareTo(Delayed): Determining the Head Element

`Delayed` extends `Comparable<Delayed>`, so the implementation must provide `compareTo`. This ordering must be consistent with `getDelay`: the element with the shorter remaining time must be ordered first.

Example:

```java
public int compareTo(Delayed other) {
    long thisDelay = getDelay(TimeUnit.NANOSECONDS);
    long otherDelay = other.getDelay(TimeUnit.NANOSECONDS);

    if (thisDelay < otherDelay) {
        return -1;
    }
    if (thisDelay > otherDelay) {
        return 1;
    }
    return 0;
}
```

If `thisDelay` is smaller, the current object expires sooner and therefore comes first.

In real-world applications, there should be a tie-breaker rule if two elements have the same deadline and deterministic ordering is needed. Otherwise, multiple elements with the same delay may be considered equal in order; `DelayQueue` does not promise insertion-order FIFO for all equal elements.

A buggy comparator can cause the queue to retrieve an element that is not yet due while another element has already expired. Hence, `getDelay` and `compareTo` are two parts of the same contract and should be designed and tested together.

## 5. Why Should System.nanoTime() Be Used for Deadlines?

To measure elapsed time, use `System.nanoTime()` instead of the wall clock `System.currentTimeMillis()`.

`currentTimeMillis()` represents calendar wall-clock time and can be altered by NTP synchronization, manual clock adjustments, or system clock changes. If a deadline is computed using wall-clock time, a clock adjustment can cause elements to expire earlier or later than expected.

`nanoTime()` provides a monotonic time source suitable for computing elapsed time and relative deadlines. The returned value is not a calendar timestamp and has no meaning for displaying date and time.

Pattern:

```java
long delayNanos = TimeUnit.SECONDS.toNanos(30);
long deadlineNanos = System.nanoTime() + delayNanos;

long remainingNanos = deadlineNanos - System.nanoTime();
```

Subtracting two `nanoTime` values is the standard way to measure elapsed time. For practical durations smaller than roughly half the `long` range (approximately 292 years), the difference calculation still works properly even when the nano counter wraps around.

Do not store `System.nanoTime()` in a database as a calendar timestamp that can be reused after a process restart. If a deadline must survive across restarts or be exchanged between machines, store an appropriate calendar timestamp/`Instant` and convert it to a relative duration using the monotonic clock at runtime.

## 6. An Immutable Delayed Class

The following example creates an element with an ID and a deadline. The fields that determine ordering are `final`, because changing the deadline while the object is in the heap can corrupt internal ordering.

```java
import java.util.concurrent.Delayed;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class ExpiringTask implements Delayed {
    private static final AtomicLong SEQUENCE = new AtomicLong();

    private final String id;
    private final long deadlineNanos;
    private final long sequence;

    public ExpiringTask(String id, long delay, TimeUnit unit) {
        if (id == null || unit == null) {
            throw new NullPointerException();
        }

        long delayNanos = unit.toNanos(delay);
        if (delayNanos < 0) {
            delayNanos = 0;
        }

        this.id = id;
        this.deadlineNanos = System.nanoTime() + delayNanos;
        this.sequence = SEQUENCE.getAndIncrement();
    }

    public String getId() {
        return id;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        long remaining = deadlineNanos - System.nanoTime();
        return unit.convert(remaining, TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }

        if (other instanceof ExpiringTask) {
            ExpiringTask that = (ExpiringTask) other;
            long difference = deadlineNanos - that.deadlineNanos;

            if (difference < 0) {
                return -1;
            }
            if (difference > 0) {
                return 1;
            }

            if (sequence < that.sequence) {
                return -1;
            }
            if (sequence > that.sequence) {
                return 1;
            }
            return 0;
        }

        long thisDelay = getDelay(TimeUnit.NANOSECONDS);
        long otherDelay = other.getDelay(TimeUnit.NANOSECONDS);

        if (thisDelay < otherDelay) {
            return -1;
        }
        if (thisDelay > otherDelay) {
            return 1;
        }
        return 0;
    }
}
```

Points to note:

- `deadlineNanos` is computed once at object creation time.
- `getDelay` returns the difference between the deadline and the current monotonic time.
- `compareTo` orders by deadline; if deadlines are equal, sequence is used to produce a stable order within the same task type.
- For delays smaller than the safe difference range of `nanoTime`, deadline subtraction works across wrap-around.
- Do not modify deadline or sequence while the object is still in the queue.

The example uses `AtomicLong` to generate sequence numbers, available since Java 5. If sequence is used in an extremely long-running continuous system, understand that a `long` counter can wrap around; in practice, the number of insertions required for this to happen is huge.

## 7. Inserting Elements: offer, put, and add Do Not Wait for the Deadline

A common misconception is that `DelayQueue.offer(task)` waits until the task's delay expires before accepting it. In reality, the producer inserts the element into the queue **immediately**, even when the deadline is still far away.

```java
DelayQueue<ExpiringTask> queue =
        new DelayQueue<ExpiringTask>();

queue.offer(new ExpiringTask("session-A", 30, TimeUnit.SECONDS));
queue.put(new ExpiringTask("session-B", 2, TimeUnit.MINUTES));
queue.add(new ExpiringTask("session-C", 5, TimeUnit.SECONDS));

System.out.println(queue.size()); // 3
```

`DelayQueue` does not have a finite capacity under standard configuration, so:

- `offer(e)` inserts immediately if the element is valid.
- `put(e)` also inserts immediately, without waiting for consumers to free space.
- `offer(e, timeout, unit)` does not need to wait for capacity like a bounded queue.
- The queue does not accept `null`.
- `remainingCapacity()` returns `Integer.MAX_VALUE` per the unbounded queue contract.

`put` still declares `InterruptedException` because it implements `BlockingQueue`, but insertion into DelayQueue does not wait for elements to expire and does not block due to a full queue.

**DelayQueue does not provide capacity-based backpressure.** If producers insert faster than consumers process, the number of waiting elements can grow and consume memory. The application needs admission control, input limiting, or its own cleanup policy if backlog must be bounded.

## 8. poll(): Retrieves Only Expired Elements

`poll()` is a non-blocking operation. It returns and removes the head element if that element's delay has expired; if the queue is empty or the head element is not yet due, it returns `null`.

```java
ExpiringTask task = queue.poll();

if (task == null) {
    System.out.println("Chưa có task nào đến hạn");
} else {
    processExpired(task);
}
```

Importantly, `poll()` does not return the head element just because it is at the top of the heap. The head element may still have remaining wait time.

If you want to inspect which element is currently at the head, even if not yet due, use `peek()`. If you want to wait until an element becomes eligible, use `take()` or `poll(timeout, unit)`.

## 9. peek(): Inspects the Head Even Before Delay Expires

`peek()` returns the current head element in priority order without removing it. Unlike `poll()`, `peek()` does not require the delay to have expired.

```java
ExpiringTask head = queue.peek();

if (head != null) {
    long remainingMs = head.getDelay(TimeUnit.MILLISECONDS);
    System.out.println("Task đầu còn " + remainingMs + " ms");
}
```

For example, the queue has a task due in 30 seconds:

- `peek()` can return the task right now.
- `poll()` returns `null` until the task's delay expires.
- `take()` waits until the task is eligible.

Therefore, `peek()` is suitable for observing the upcoming deadline or displaying remaining time, but it does not mean the task is ready for processing.

## 10. take(): Waits Until the Head Element Is Due

`take()` is the primary blocking operation of DelayQueue. If the queue is empty, the consumer waits for an element to be added. If the head element is not yet due, the consumer waits for the remaining duration. Once the element expires, it is retrieved.

```java
try {
    ExpiringTask expired = queue.take();
    processExpired(expired);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

A simple consumer loop:

```java
public final class ExpirationWorker implements Runnable {
    private final DelayQueue<ExpiringTask> queue;

    public ExpirationWorker(DelayQueue<ExpiringTask> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                ExpiringTask task = queue.take();
                expire(task);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void expire(ExpiringTask task) {
        System.out.println("Expire " + task.getId());
    }
}
```

When the thread is interrupted while `take` is waiting, `take` throws `InterruptedException`. The loop restores the interrupt status; the loop condition then terminates. If there are resources to release, place cleanup logic in `finally` or the worker's lifecycle.

Do not swallow `InterruptedException` and keep waiting indefinitely, because doing so loses the stop signal from the application.

## 11. poll(timeout, unit): Bounded Waiting

`poll(timeout, unit)` waits at most the specified duration to retrieve an element whose delay has expired:

```java
try {
    ExpiringTask task =
            queue.poll(2, TimeUnit.SECONDS);

    if (task == null) {
        System.out.println("Không có task đến hạn trong thời gian chờ");
    } else {
        processExpired(task);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

The method can return `null` in two scenarios:

- The queue has no element that comes due within the wait time.
- The wait time expires before the head element comes due.

This is the timeout of the **element retrieval operation**, and it does not cancel or remove elements currently sitting in the queue. After the caller receives `null`, those elements can still expire later.

## 12. Operation Comparison Table

| Operation | Waits? | Requires delay expired? | Removes element? |
|---|---|---|---|
| `offer(e)` | No | No | Inserts |
| `put(e)` | Does not wait for capacity | No | Inserts |
| `poll()` | No | Yes | Yes if due |
| `peek()` | No | No | No |
| `take()` | Yes | Yes | Yes |
| `poll(timeout, unit)` | Bounded | Yes | Yes if due within wait time |
| `remove(Object)` | No | No | Yes if element is found |

Distinguish `remove(Object)` from `poll()`:

- `poll()` only takes the head element that has come due.
- `remove(object)` can remove the specified element even if its delay has not expired.
- `peek()` only inspects the head element; it is not confirmation that it is due.

For `drainTo`, the queue transfers **available** elements, meaning elements whose delay has expired; it does not take elements that are still waiting for expiration.

## 13. The Queue Is Ordered by Deadline, Not Insertion Order

`DelayQueue` uses the ordering provided by `compareTo` on `Delayed` elements. The element with the shortest remaining time stands at the head.

Example where the producer inserts in order C, A, B:

```java
queue.offer(new ExpiringTask("C", 30, TimeUnit.SECONDS));
queue.offer(new ExpiringTask("A", 5, TimeUnit.SECONDS));
queue.offer(new ExpiringTask("B", 15, TimeUnit.SECONDS));
```

The eligible retrieval order will be A, B, C, not C, A, B.

Diagram:

```text
Producer thêm: C(30s), A(5s), B(15s)

Heap ưu tiên:
       A(5s)
       /   \
   C(30s)  B(15s)

Khi hết hạn:
  A -> B -> C
```

This is ordering by deadline. If two tasks have the same deadline and FIFO is desired, a sequence tie-breaker is needed in `compareTo`. You should not assume DelayQueue automatically preserves insertion order among all elements with the same time.

## 14. Iterator and size Do Not Reflect the Due List

`size()` counts **all elements stored in the queue**, including elements whose delay has not yet expired.

```java
int allTasks = queue.size();
ExpiringTask head = queue.peek();

System.out.println("Tổng task đang lưu: " + allTasks);
System.out.println("Task đầu còn: " +
        (head == null ? "none" :
         head.getDelay(TimeUnit.MILLISECONDS) + " ms"));
```

The iterator of `DelayQueue` does not guarantee traversal in priority order. Do not use a `for-each` loop assuming tasks appear in ascending deadline order.

```java
for (ExpiringTask task : queue) {
    // Không được giả định vòng lặp theo thứ tự deadline.
    inspect(task);
}
```

If you need to process by deadline, use `take()` or `poll()` repeatedly. If you need a sorted snapshot for display, copy the elements to a list and sort with a comparator consistent with the deadline.

`remainingCapacity()` returns `Integer.MAX_VALUE`; because the queue is unbounded, capacity utilization ratio is not meaningful as in `ArrayBlockingQueue`.

## 15. Updating Deadlines: Do Not Mutate Keys While the Object Is in the Queue

A dangerous mistake is mutating an element's deadline field after adding it to DelayQueue:

```java
// Thiết kế không an toàn:
task.setDeadlineNanos(newDeadline);
```

The queue already ordered the object by the old deadline. If the deadline changes without the heap being re-sorted, the element may sit in the wrong position:

- A task with an earlier new deadline still sits lower in the heap.
- Consumers wait according to the old deadline at the head of the queue.
- Due tasks may be processed late.
- The result of `compareTo` may no longer match the current structure.

A simpler, safer approach:

1. Create a new immutable element with the new deadline.
2. Remove the old element from the queue using `remove(old)` if it is still there.
3. Add the new element using `offer(new)`.
4. Use an ID/version to ignore the old record if a consumer already took it before removal.

Example:

```java
ExpiringTask oldTask = currentById.get("session-A");

if (oldTask != null) {
    queue.remove(oldTask);
}

ExpiringTask replacement =
        new ExpiringTask("session-A", 60, TimeUnit.SECONDS);

currentById.put("session-A", replacement);
queue.offer(replacement);
```

This conceptual snippet must be protected by a synchronization protocol if multiple threads concurrently renew or consumers concurrently process sessions. `remove` and `offer` do not form an atomic transaction.

## 16. Canceling or Rescheduling Safely with Versioning

In a system with many session renewal requests, a consumer can take the old task at the exact moment a producer replaces the deadline. Relying solely on `remove` is not enough to eliminate races between taking and updating.

A common strategy is attaching a version:

```java
final class SessionExpiry implements Delayed {
    private final String sessionId;
    private final long version;
    private final long deadlineNanos;

    SessionExpiry(String sessionId, long version, long delay, TimeUnit unit) {
        this.sessionId = sessionId;
        this.version = version;
        this.deadlineNanos =
                System.nanoTime() + unit.toNanos(delay);
    }

    public String getSessionId() {
        return sessionId;
    }

    public long getVersion() {
        return version;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        return unit.convert(
                deadlineNanos - System.nanoTime(),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        long a = getDelay(TimeUnit.NANOSECONDS);
        long b = other.getDelay(TimeUnit.NANOSECONDS);
        if (a < b) return -1;
        if (a > b) return 1;

        if (other instanceof SessionExpiry) {
            SessionExpiry that = (SessionExpiry) other;
            int byId = sessionId.compareTo(that.sessionId);
            if (byId != 0) return byId;
            return version < that.version ? -1 :
                    (version > that.version ? 1 : 0);
        }
        return 0;
    }
}
```

When a consumer takes the task:

```java
SessionExpiry expiry = queue.take();

Long currentVersion = versions.get(expiry.getSessionId());

if (currentVersion != null
        && currentVersion.longValue() == expiry.getVersion()) {
    expireSession(expiry.getSessionId());
} else {
    // Task cũ đã được thay bằng version mới; bỏ qua.
}
```

Versioning prevents an old expired task from affecting new state. In real applications, updating the version and session state must be synchronized or performed via a data store with appropriate atomic operations. `DelayQueue` only orders schedules; it does not provide transactions between the queue and maps.

## 17. DelayQueue Is Not ScheduledExecutorService

Both APIs have a concept of time, but their goals differ:

| Criterion | `DelayQueue` | `ScheduledExecutorService` |
|---|---|---|
| Role | Queue of delayed elements | Scheduled task execution |
| Elements | Must implement `Delayed` | `Runnable` or `Callable<V>` |
| Consumer | Application writes its own via `take/poll` | Executor manages workers |
| Recurring schedule | Build reschedule logic manually | Has `scheduleAtFixedRate` and `scheduleWithFixedDelay` |
| Cancellation | Remove element or manage state/version | `ScheduledFuture.cancel` |
| Exception handling | Consumer/application handles itself | Scheduled task's Future stores abnormal completion status |
| Best suited for | Expiration queue, retry queue, deadline events | Task timers and periodic work |

If you only need to run a task after 30 seconds, `ScheduledExecutorService.schedule` is usually simpler and safer than building a DelayQueue plus consumer yourself.

`DelayQueue` is more suitable when the queue is part of the data model: the application needs to manage many expiring objects, coordinate custom consumers, cancel/change deadlines by ID, or integrate an expiration pipeline.

## 18. DelayQueue Does Not Provide Backpressure

`DelayQueue` does not bound element count with a finite capacity. Producers can keep adding tasks even when consumers process slowly.

That means:

- `offer` is not a load-control point.
- `put` does not wait for consumers to take elements.
- `remainingCapacity` does not reflect an actual heap limit.
- The queue can hold many objects and references to related data.
- If tasks have distant deadlines, they can stay in the queue for a long time and consume memory.

If the system needs to limit backlog, place admission control before insertion:

- Limit the number of active sessions/schedules.
- Use a semaphore to limit the number of registrations.
- Reject or coalesce duplicate schedules by key.
- Remove old schedules on renewal or when the entity terminates.
- Measure queue size and set operational thresholds at the application layer.

Do not use `remainingCapacity()` of DelayQueue as a quota. It returns a large value per the unbounded queue contract.

## 19. Multi-Threaded Consumers and Concurrency Safety

`DelayQueue` is a concurrent blocking queue: multiple producers can insert elements and multiple consumers can wait to take elements. Queue operations are synchronized per the thread-safe contract.

However, thread safety of the queue does not mean all related state is also thread-safe:

- Lookup maps by ID need concurrent structures or explicit locking.
- Session state needs atomic updates or synchronization.
- `Delayed` objects should be immutable while in the queue.
- Consumers need idempotency if expiration handling can be retried.
- If multiple consumers receive tasks, each element is removed from the queue by only one consumer, but downstream business logic still needs error handling and safe repeatability.

Multi-worker consumer loop example:

```java
public final class ExpiryConsumer implements Runnable {
    private final DelayQueue<ExpiringTask> queue;

    public ExpiryConsumer(DelayQueue<ExpiringTask> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                ExpiringTask task = queue.take();
                process(task);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void process(ExpiringTask task) {
        // Xử lý idempotent; kiểm tra version/trạng thái nghiệp vụ.
    }
}
```

Multiple `ExpiryConsumer` instances can be submitted to an executor. If task processing is heavy, multiple consumers can increase throughput; however, avoid overloading the database or dependent services.

## 20. Complexity and Performance

`DelayQueue` in the JDK is implemented based on a priority heap structure. The following practical estimates can be used to predict cost, though these are not mandatory Big-O guarantees for every implementation of the interface:

| Operation | Typical complexity | Reason |
|---|---|---|
| `offer/add` | `O(log n)` | Insert into heap and sift position |
| `peek` | `O(1)` | Read head of heap |
| `poll` taking a due element | `O(log n)` | Remove root and restore heap |
| `take` | `O(log n)` for removal, plus wait time | Wait for deadline then remove root |
| `remove(Object)` | `O(n)` typical | Search arbitrary element in heap then repair structure |
| `size` | `O(1)` typical | Read element count |

Other factors:

- `compareTo` is called many times on insertion/removal; it should be cheap and stable.
- The queue can hold many elements not yet due; memory grows with total element count, not just due elements.
- Many tasks with the same deadline need a tie-breaker if business requirements demand deterministic order.
- Slow consumer processing after `take` reduces retrieval rate, even though the queue remains thread-safe.
- Calling `remove(Object)` frequently for renewal/cancellation can be expensive; versioning/lazy invalidation may be more suitable when carefully designed.

## 21. Complete Example: Expiration Worker

The following example combines DelayQueue with a consumer. Expired tasks are retrieved and processed; producers can add new deadlines at any time.

```java
import java.util.concurrent.DelayQueue;
import java.util.concurrent.Delayed;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

final class SessionExpiry implements Delayed {
    private static final AtomicLong SEQUENCE = new AtomicLong();

    private final String sessionId;
    private final long deadlineNanos;
    private final long sequence;

    SessionExpiry(String sessionId, long delay, TimeUnit unit) {
        this.sessionId = sessionId;
        long nanos = unit.toNanos(delay);
        if (nanos < 0) {
            nanos = 0;
        }
        this.deadlineNanos = System.nanoTime() + nanos;
        this.sequence = SEQUENCE.getAndIncrement();
    }

    String getSessionId() {
        return sessionId;
    }

    @Override
    public long getDelay(TimeUnit unit) {
        return unit.convert(
                deadlineNanos - System.nanoTime(),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public int compareTo(Delayed other) {
        if (other == this) {
            return 0;
        }

        if (other instanceof SessionExpiry) {
            SessionExpiry that = (SessionExpiry) other;
            long diff = deadlineNanos - that.deadlineNanos;

            if (diff < 0) return -1;
            if (diff > 0) return 1;

            if (sequence < that.sequence) return -1;
            if (sequence > that.sequence) return 1;
            return 0;
        }

        long a = getDelay(TimeUnit.NANOSECONDS);
        long b = other.getDelay(TimeUnit.NANOSECONDS);
        return a < b ? -1 : (a > b ? 1 : 0);
    }
}

public final class SessionExpiryDemo {
    public static void main(String[] args) {
        final DelayQueue<SessionExpiry> queue =
                new DelayQueue<SessionExpiry>();

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                while (!Thread.currentThread().isInterrupted()) {
                    try {
                        SessionExpiry expiry = queue.take();
                        System.out.println(
                                "Expire session " + expiry.getSessionId());
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            }
        }, "session-expiry-worker");

        consumer.start();

        boolean interrupted = false;
        try {
            queue.offer(new SessionExpiry(
                    "session-A", 10, TimeUnit.SECONDS));
            queue.offer(new SessionExpiry(
                    "session-B", 3, TimeUnit.SECONDS));
            queue.offer(new SessionExpiry(
                    "session-C", 7, TimeUnit.SECONDS));

            // Chờ ví dụ chạy qua các deadline.
            Thread.sleep(12000);
        } catch (InterruptedException ex) {
            interrupted = true;
        } finally {
            consumer.interrupt();
            try {
                consumer.join();
            } catch (InterruptedException ex) {
                interrupted = true;
            }
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Expected processing result by deadline: session-B, session-C, session-A. Actual timing may be later than the deadline due to thread scheduling and processing time; DelayQueue only guarantees not retrieving an element before its delay expires per contract.

The illustrative example needs real lifecycle management in an application: keep a reference to the consumer thread, interrupt and join when closing the service; if the consumer calls external resources, handle cleanup and errors separately.

## 22. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking `offer` waits until the deadline | Producer semantics are misunderstood | Offer inserts immediately; consumers are the ones that wait |
| Using `poll()` to wait for a due element | Receives null when not yet due | Use `take()` or `poll(timeout)` |
| Thinking `peek()` only returns expired elements | Misunderstands processing time | Peek returns head even when not yet expired |
| Returning a fixed delay | Task never expires or expires incorrectly | Compute remaining from deadline |
| Using currentTimeMillis for durations | Affected by clock changes | Use nanoTime for relative deadlines |
| Mutating deadline while object is in heap | Heap order becomes corrupted | Remove/reinsert or use versioning |
| Thinking iterator follows deadline | Processing out of order | Use take/poll; iterator does not guarantee order |
| Thinking size only counts due tasks | Misjudges backlog | Size counts non-due tasks as well |
| Thinking DelayQueue has bounded capacity | Backlog can grow without bound | Admission control at the application layer |
| Thinking DelayQueue executes tasks itself | Without a consumer, tasks stay forever | Write a consumer or use ScheduledExecutorService |
| Ignoring interrupt in take | Worker is hard to stop on shutdown | Restore interrupt and exit loop |
| Comparator inconsistent with getDelay | Elements may be retrieved out of order | Test both deadline and compareTo |

## 23. Practice Exercises

**Context:** A session management service needs to automatically handle expired sessions. Sessions can be renewed before their deadline, and multiple consumers process expirations concurrently.

### Exercise A — Build a Delayed Implementation

1. Create class `SessionExpiry implements Delayed`.
2. Store session ID and deadline calculated with `System.nanoTime()`.
3. Implement `getDelay(TimeUnit)` and `compareTo(Delayed)`.
4. Add three elements with delays of 2, 5, and 1 seconds.
5. Verify `take` order by deadline.

### Exercise B — Compare poll, peek, and take

1. Add a task with a 3-second delay.
2. Call `peek` immediately after adding and observe that the element is still visible.
3. Call `poll` immediately and verify it can return `null`.
4. Call `take` and measure wait time.
5. Call `poll(1, SECONDS)` on a task with a longer delay and explain the null result.

### Exercise C — Session Renewal

1. Add a task expiring after 5 seconds.
2. After 2 seconds, change the deadline to 10 seconds from renewal time.
3. Use remove/reinsert or versioning so the old task does not delete the new session.
4. Create a scenario where a consumer takes the old task concurrently with the producer renewing.
5. Propose session state synchronization to handle the race.

### Exercise D — Multiple Consumers

1. Create two or more consumers calling `take` on the same DelayQueue.
2. Add multiple tasks with different deadlines.
3. Verify each element is retrieved from the queue only once.
4. Test interrupting a consumer when the queue is empty and while waiting for a deadline.
5. Design worker cleanup and shutdown.

### Exercise E — Compare with ScheduledExecutorService

Write the same requirement "delete session after 30 seconds" using `DelayQueue` and `ScheduledExecutorService.schedule`. Compare:

- Which parts must be managed manually with DelayQueue?
- Which API is suitable when only one-shot execution is needed?
- Which approach is suitable when lookup/cancellation/deadline updates by ID are needed?
- How do both handle cancellation and lifecycle?

**Completion criteria:** accurately explain the semantics of `offer`/`poll`/`peek`/`take`, implement Delayed with a monotonic deadline, keep compareTo consistent, handle renewal/cancellation safely, and know when to use a higher-level scheduler.

## 24. Key Takeaways

- `Delayed` extends `Comparable<Delayed>`; `getDelay(unit)` returns remaining time and `compareTo` determines priority deadline.
- `DelayQueue` is an unbounded `BlockingQueue` holding `Delayed` elements; producers insert elements even when deadlines are in the future.
- `poll()` only takes due elements; `take()` waits until an expired element is available; `poll(timeout)` waits with a bound.
- `peek()` can return the head element even if its delay has not expired; `size()` counts all elements, not just due elements.
- Ordering is based on deadline, not insertion order; iterator does not guarantee traversal by deadline.
- Use `System.nanoTime()` to compute relative deadlines; do not use monotonic timestamps as calendar time stored across restarts.
- Keep deadlines and comparison keys immutable while objects are in the queue; update via remove/reinsert or versioning.
- `cancel` or renewal does not automatically form a transaction with business state maps; separate synchronization and idempotency are required.
- DelayQueue does not bound backlog and does not provide backpressure; admission control is needed at the application layer.
- DelayQueue only stores and releases due elements; consumers must execute the work themselves.
- For ordinary task schedules, evaluate `ScheduledExecutorService` first; use DelayQueue when a custom expiration/deadline queue model is needed.

### Standard Reference Documentation

- [Java SE API — DelayQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/DelayQueue.html)
- [Java SE API — Delayed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Delayed.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)
- [Java SE API — System.nanoTime()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
