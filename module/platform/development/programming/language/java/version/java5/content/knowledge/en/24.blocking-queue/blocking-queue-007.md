# PriorityBlockingQueue and Priority Ordering

## 1. Why Do We Need PriorityBlockingQueue?

In the producer-consumer model, a FIFO queue processes elements in insertion order. However, some systems need to process important work first: urgent requests before normal requests, critical alerts before informational notifications, or high-priority tasks before background tasks.

Java 5 provides **`PriorityBlockingQueue`** in `java.util.concurrent`. This is an implementation of `BlockingQueue` that stores elements in priority order determined by natural ordering (`Comparable`) or a `Comparator`. The element at the head of the queue is the element that comes first according to the chosen comparison rule.

`PriorityBlockingQueue` is still a standard API in modern Java. It is useful when multiple threads concurrently add and remove work, and consumers need to select elements by priority instead of FIFO.

This lesson belongs to the **BlockingQueue** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on how to define ordering, element-taking behavior, queue limits, handling elements with the same priority, and risks such as starvation and mutating priority while an element is in the queue. The lesson also distinguishes a priority queue from time-based scheduling and notes considerations when integrating with a thread pool.

## 2. PriorityBlockingQueue Is a Synchronized Priority Queue

Basic declaration:

~~~java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();
~~~

If no comparator is passed, elements must have a natural ordering by implementing `Comparable`. For `Integer`, smaller values are taken first:

~~~java
queue.offer(Integer.valueOf(30));
queue.offer(Integer.valueOf(10));
queue.offer(Integer.valueOf(20));

System.out.println(queue.poll()); // 10
System.out.println(queue.poll()); // 20
System.out.println(queue.poll()); // 30
~~~

Points to remember:

- The queue keeps elements in priority order, not insertion order.
- The queue is safe when multiple threads operate on it concurrently.
- `take()` waits when the queue is empty.
- The queue **is unbounded in capacity by API contract**.
- Elements with the same priority level are not guaranteed to preserve FIFO order.
- The iterator does not guarantee traversal in priority order.

`PriorityBlockingQueue` is typically implemented using a heap structure. The element at the top of the heap is the next element to be taken. You should not depend on internal structure; rely on the API contract and use `poll()` or `take()` when you need to retrieve elements in order.

## 3. Natural Ordering with Comparable

If the element type has a suitable default sorting rule, implement `Comparable<T>`:

~~~java
final class Job implements Comparable<Job> {
    private final int priority;
    private final String name;

    Job(int priority, String name) {
        this.priority = priority;
        this.name = name;
    }

    public int compareTo(Job other) {
        if (this.priority < other.priority) {
            return -1;
        }
        if (this.priority > other.priority) {
            return 1;
        }
        return 0;
    }

    public String toString() {
        return name + "(priority=" + priority + ")";
    }
}
~~~

Putting jobs into the queue:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>();

jobs.offer(new Job(5, "background"));
jobs.offer(new Job(1, "urgent"));
jobs.offer(new Job(3, "normal"));

while (!jobs.isEmpty()) {
    System.out.println(jobs.poll());
}
~~~

Result in order:

~~~text
urgent(priority=1)
normal(priority=3)
background(priority=5)
~~~

In the example, a smaller number represents higher priority. This is a convention of the Job class, not a fixed rule of `PriorityBlockingQueue`. If business logic wants larger numbers to have higher priority, define the comparator or `compareTo` in the reverse direction.

### Contract of compareTo

`compareTo` must produce a consistent, transitive ordering that does not change arbitrarily while the element is in the queue. Do not write:

~~~java
// Tránh cách này: phép trừ có thể overflow.
public int compareTo(Job other) {
    return this.priority - other.priority;
}
~~~

If two priorities are at opposite ends of the `int` range, subtraction can overflow and produce the wrong order. Compare using `<`, `>` branches as in the example above, or use an overflow-safe comparator appropriate for your target Java version.

`compareTo` returns a negative number if the current object comes before, a positive number if it comes after, and 0 if the two objects are equal under the defined ordering. For a priority queue, the element that compares smaller will be taken first.

## 4. Using Comparator When Multiple Priority Rules Are Needed

A business class should not always have a single natural ordering. For example, `Job` might be ordered by priority level in one processing flow, while elsewhere it needs to be ordered by creation time. In that case, use `Comparator`:

~~~java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;

final class Job {
    final int priority;
    final String name;

    Job(int priority, String name) {
        this.priority = priority;
        this.name = name;
    }
}

Comparator<Job> byPriority = new Comparator<Job>() {
    public int compare(Job left, Job right) {
        if (left.priority < right.priority) {
            return -1;
        }
        if (left.priority > right.priority) {
            return 1;
        }
        return 0;
    }
};

PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(11, byPriority);
~~~

The constructor takes an initial capacity and a comparator. The value `11` is only the initial capacity allocated for the backing storage structure; it **is not a maximum element limit**.

If you need larger numbers prioritized first, you can reverse the comparison direction:

~~~java
Comparator<Job> highestNumberFirst = new Comparator<Job>() {
    public int compare(Job left, Job right) {
        if (left.priority > right.priority) {
            return -1;
        }
        if (left.priority < right.priority) {
            return 1;
        }
        return 0;
    }
};
~~~

Name comparators after the priority direction so readers do not have to infer it. For example, `highestNumberFirst` makes it clear that larger numbers come first.

### Choosing Comparable or Comparator?

| Criterion | Comparable | Comparator |
|---|---|---|
| Where does the rule live? | Inside the element class itself | In an external comparison object |
| Number of ordering rules | Usually one natural ordering | Can have multiple rules |
| When to use | A meaningful, stable default order of the type | Ordering depends on the use case |
| Changing the element class | Must edit the class to change natural order | Can add a comparator without editing the class |

Do not cram a temporary business rule into `compareTo` if the same data type is used across many different contexts.

## 5. Handling Elements with the Same Priority

If the comparator returns `0` for two elements, the queue treats them as equal in priority order. **PriorityBlockingQueue does not guarantee FIFO among elements with the same priority.**

Example:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(11, byPriority);

jobs.offer(new Job(1, "urgent-A"));
jobs.offer(new Job(1, "urgent-B"));
jobs.offer(new Job(1, "urgent-C"));
~~~

All three jobs have equal priority. The retrieval order is not guaranteed to be A, B, C. Do not rely on an incidental order observed in a single run.

If business requirements demand FIFO within the same priority level, add an incrementing sequence number as a tie-breaker:

~~~java
import java.util.concurrent.atomic.AtomicLong;

final class OrderedJob {
    private static final AtomicLong NEXT_SEQUENCE =
        new AtomicLong(0);

    final int priority;
    final long sequence;
    final String name;

    OrderedJob(int priority, String name) {
        this.priority = priority;
        this.name = name;
        this.sequence = NEXT_SEQUENCE.getAndIncrement();
    }
}

Comparator<OrderedJob> byPriorityThenSequence =
    new Comparator<OrderedJob>() {
        public int compare(OrderedJob left, OrderedJob right) {
            if (left.priority < right.priority) {
                return -1;
            }
            if (left.priority > right.priority) {
                return 1;
            }
            if (left.sequence < right.sequence) {
                return -1;
            }
            if (left.sequence > right.sequence) {
                return 1;
            }
            return 0;
        }
    };
~~~

When priorities are equal, the smaller sequence is taken first. This order reflects when the sequence was assigned; if multiple producers contend, it does not necessarily match the exact moment each element was inserted into the queue.

Do not use sequence subtraction to compare because a `long` sequence number can also overflow after a sufficiently long time. Using `<` and `>` branches avoids overflow bugs in comparison.

## 6. Important BlockingQueue Operations

`PriorityBlockingQueue` implements `BlockingQueue`, so it provides the familiar operation groups:

| Method | Behavior |
|---|---|
| `offer(e)` | Inserts element; returns `true` if accepted |
| `put(e)` | Inserts element; does not wait for capacity because the queue is unbounded |
| `offer(e, timeout, unit)` | Inserts element; no need to wait for space since the queue is unbounded |
| `add(e)` | Inserts element; returns `true` if successful |
| `take()` | Takes the highest-priority element; waits if the queue is empty |
| `poll()` | Takes the head element or returns `null` if empty |
| `poll(timeout, unit)` | Waits for an element up to the specified time |
| `peek()` | Views the head element without removing it |
| `remove()` | Takes and removes the head element; throws `NoSuchElementException` if empty |
| `remainingCapacity()` | Returns `Integer.MAX_VALUE` per the unbounded queue contract |

Example of a consumer waiting for an element:

~~~java
Job next = jobs.take();
process(next);
~~~

If the queue is empty, `take()` waits until an element becomes available or the thread is interrupted. The method can throw `InterruptedException`, so the consumer must propagate or handle interruption properly.

Example of waiting with a timeout:

~~~java
Job next = jobs.poll(2, TimeUnit.SECONDS);

if (next == null) {
    handleNoJobAvailable();
} else {
    process(next);
}
~~~

`poll(timeout, unit)` is useful when the consumer only wants to wait for a bounded duration. It does not turn the queue into a bounded queue; the timeout here is the wait time for **an element to appear**, not the wait time for free space.

### put and timed offer Do Not Create Capacity-Based Backpressure

Because the queue is unbounded, `put(e)` does not have to wait for consumers to take elements to make room. Similarly, `offer(e, timeout, unit)` does not wait until timeout just because the queue already holds many elements. Do not use these methods assuming they will slow down producers when backlog grows.

If you need to limit the number of waiting elements, choose another bounded queue or add an external admission control mechanism.

## 7. Unbounded Queue: Initial Capacity Is Not Maximum Capacity

This is the most important characteristic when operating `PriorityBlockingQueue`:

**The queue can grow its capacity when needed and has no element count limit by API contract.**

Example:

~~~java
PriorityBlockingQueue<Job> jobs =
    new PriorityBlockingQueue<Job>(100);
~~~

The number `100` is the initial capacity of the backing storage structure; it does not mean the queue only accepts at most 100 jobs. When needed, the structure can expand to accept more elements.

Consequences:

- `remainingCapacity()` is not the actual number of remaining slots; it returns `Integer.MAX_VALUE`.
- `offer()` does not reject because the queue has reached a finite capacity.
- Producers can continue adding work when consumers cannot keep up.
- Backlog can hold many objects and payloads in the heap.
- When memory is exhausted, the application can encounter `OutOfMemoryError`.

Do not use `PriorityBlockingQueue` as an automatic load-limiting solution. It provides producer-consumer synchronization and priority-based retrieval, but it does not provide bounded admission.

### When Is Bounded Admission Needed?

If the system is only allowed to have at most 500 tasks waiting or being processed, enforce the limit at the admission layer. You can use a `Semaphore` to grant a permit before accepting a task and release the permit when the task completes. If you only want to limit the number of waiting elements, the permit must be released when a consumer takes the element; if you want to limit all outstanding tasks, release the permit after processing finishes.

You can also use a bounded queue like `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` if FIFO fits the business requirements. You cannot simply pass a small capacity to the `PriorityBlockingQueue` constructor to turn it into a bounded queue.

## 8. Iterator Does Not Traverse in Priority Order

A common misconception is thinking that iterating over `PriorityBlockingQueue` with a `for-each` loop yields elements from highest priority to lowest.

~~~java
for (Job job : jobs) {
    System.out.println(job);
}
~~~

The iterator of `PriorityBlockingQueue` **does not guarantee traversal in priority order**. It reflects how elements are stored in the internal structure, not a sorted sequence.

If you need to retrieve elements in priority order, loop using `poll()`:

~~~java
Job job;
while ((job = jobs.poll()) != null) {
    process(job);
}
~~~

This approach retrieves and removes each element in priority order. If you only want to create a sorted copy without modifying the original queue, copy the elements into a collection/list and sort the copy with the appropriate comparator; do not rely on iterator order.

### toArray Is Also Not a Sorted Data Export API

Do not infer that `toArray()` returns an array in priority order. If you need a priority-ordered snapshot, make a copy and sort the copy, or poll from a temporary queue initialized with the same comparator. Only use `poll()` on the original queue when you truly want to consume the elements.

## 9. Priority Order Does Not Mean Execution Order

`PriorityBlockingQueue` determines which element is taken next when a consumer calls `take()` or `poll()`. It cannot:

- Stop a running task to make room for a newly arrived high-priority task.
- Guarantee a high-priority task is processed immediately when workers are busy.
- Guarantee completion order matches retrieval order.
- Guarantee which waiting thread will be woken up in FIFO order.

For example, a consumer has already taken a low-priority task and started processing it. Afterward, a high-priority task is added to the queue. The running task is not automatically preempted; the high-priority task only stands ahead of remaining waiting elements.

If there are multiple consumers, a task taken earlier can take longer to process than a task taken later. Therefore, processing start order and completion order are two different concepts.

If business logic requires higher priority to have the right to interrupt running work, you need to design cancellation/preemption at the task layer and a separate safe protocol. A priority queue does not provide that mechanism by itself.

## 10. Starvation: Low-Priority Tasks Can Wait Forever

If the system continuously adds high-priority tasks, low-priority tasks can always be pushed to the back. This is **starvation**.

Example:

~~~text
Queue ban đầu:
  P1: ưu tiên thấp

Producer tiếp tục thêm:
  P0, P0, P0, P0, ...

Consumer luôn lấy P0 trước.
P1 có thể chờ rất lâu.
~~~

A priority queue guarantees ordering by the comparator; it does not guarantee every element will be served within a deadline.

Approaches to reduce starvation:

- **Priority aging:** gradually increase priority based on wait time, while updating the heap structure properly.
- **Multiple queues by priority level:** each queue holds one priority group; a scheduler selects using weighted round-robin or quota.
- **Ratio limits:** reserve a portion of processing capacity for low-priority tasks.
- **Deadlines:** reject or handle expired tasks separately according to business policy.

You should not write a comparator that depends directly on `System.currentTimeMillis()` or the current time so that an element's priority changes by itself while sitting in the queue. When the comparison key changes without remove/reinsert, the heap structure may no longer maintain the right order. If implementing aging, reclassify and re-insert the element into the queue through a synchronized process, or use multiple queues with a dedicated scheduler.

## 11. Do Not Mutate Priority Fields While an Element Is in the Queue

The queue relies on comparison results at insertion and sorting time. If a field used as priority changes while the element is still in the queue, the element's position may no longer be correct.

Design bug example:

~~~java
final class MutableJob {
    private int priority;

    MutableJob(int priority) {
        this.priority = priority;
    }

    int getPriority() {
        return priority;
    }

    void setPriority(int priority) {
        this.priority = priority;
    }
}

Comparator<MutableJob> comparator = new Comparator<MutableJob>() {
    public int compare(MutableJob left, MutableJob right) {
        if (left.getPriority() < right.getPriority()) return -1;
        if (left.getPriority() > right.getPriority()) return 1;
        return 0;
    }
};

PriorityBlockingQueue<MutableJob> mutableJobs =
    new PriorityBlockingQueue<MutableJob>(11, comparator);

MutableJob job = new MutableJob(5);
mutableJobs.offer(job);
job.setPriority(1); // Queue không tự sắp xếp lại phần tử.
~~~

After the change, the queue does not automatically know to re-sort the element. Calls to `peek()` or `poll()` may not reflect the order that the comparator would produce if all elements were rebuilt from scratch.

Safe handling:

1. Use an immutable (`final`) priority field in objects placed into the queue.
2. If priority needs to change, coordinate with consumers to remove the old element.
3. Update priority after removal has succeeded.
4. Insert the element back into the queue so the heap orders it by the new key.

Conceptual example:

~~~java
if (jobs.remove(job)) {
    job = job.withPriority(1);
    jobs.offer(job);
}
~~~

The example assumes `withPriority` creates a new immutable object. In a multi-producer/consumer environment, you need to handle the case where a consumer already took the task before `remove` succeeded; changing priority must follow the application's synchronization protocol.

`remove(Object)` searches for the element by `equals`, not by comparator. If the class does not override `equals`, removal typically relies on the same object reference.

## 12. PriorityBlockingQueue and Other Queues

| Queue | Retrieval order | Waits when empty? | Capacity bound |
|---|---|---|---|
| `ArrayBlockingQueue` | FIFO | Yes, with `take()` | Fixed bound |
| `LinkedBlockingQueue` | FIFO | Yes, with `take()` | Can be bounded; default constructor has very large capacity |
| `PriorityBlockingQueue` | By natural order/comparator | Yes, with `take()` | Unbounded by contract |
| `SynchronousQueue` | Direct handoff, stores no backlog | Yes | Stores no waiting elements |
| `DelayQueue` | Earliest-expiring element can be taken first | Yes, waits for element to expire | Unbounded by contract |

Choose `PriorityBlockingQueue` when priority order is a real requirement. If you only need FIFO and want bounded capacity, `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)` is usually more suitable.

If the requirement is to take work only when an activation time has arrived, look at `DelayQueue` or `ScheduledExecutorService`. Priority based on a business number does not automatically turn into a time scheduler.

## 13. Integrating PriorityBlockingQueue with ThreadPoolExecutor

`ThreadPoolExecutor` takes a `BlockingQueue<Runnable>`. You can pass a `PriorityBlockingQueue<Runnable>` so workers take waiting tasks according to a comparator. However, two issues should be noted.

### Tasks Must Be Comparable

If no comparator is passed, `Runnable` elements placed into the queue must implement `Comparable` with compatible types. If the queue requires a comparator, the comparator must understand the actual element type being inserted.

### submit Usually Wraps Tasks in FutureTask

`ExecutorService.submit(...)` normally creates a `RunnableFuture` object (usually `FutureTask`) and submits that wrapper object to the executor. `FutureTask` does not implement `Comparable` by default. Therefore, simply creating a `PriorityBlockingQueue<Runnable>` and calling `submit` with arbitrary tasks can lead to `ClassCastException` when the queue needs to compare the wrappers.

If you want to use priority with `submit`, you need to design `ThreadPoolExecutor`/`AbstractExecutorService` appropriately, for instance overriding `newTaskFor` to create a comparable `RunnableFuture` that carries priority metadata. This is specialized integration work that requires testing cancellation, removal, and tie-breaking as well.

In addition, tasks used to start core workers may be handed directly to a worker instead of going through the queue. Therefore priority only orders tasks that are actually waiting in the queue; it does not reorder tasks already running or preempt a running task.

Because `PriorityBlockingQueue` has unbounded capacity and can always accept more elements while memory remains, `ThreadPoolExecutor` normally puts tasks into the queue after reaching `corePoolSize`. Because the queue keeps accepting tasks, the condition to expand workers to `maximumPoolSize` usually does not occur. Thus, configuring a large `maximumPoolSize` does not automatically cause the pool to scale up workers when using this queue.

Do not treat `PriorityBlockingQueue` as a simple configuration option to turn any `ExecutorService` into a priority scheduler. If you only need a standalone priority queue between producers and consumers, using `PriorityBlockingQueue` directly is usually easier to understand. If you need a priority pool, you must intentionally design task wrappers and lifecycle.

## 14. Practical Example: Consumer Taking Jobs by Priority

The following example uses the natural ordering of `Job`. Smaller priority numbers are taken first; if equal, smaller sequence numbers are taken first:

~~~java
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public class PriorityQueueDemo {

    static final class Job implements Comparable<Job> {
        private static final AtomicLong NEXT =
            new AtomicLong(0);

        private final int priority;
        private final long sequence;
        private final String name;

        Job(int priority, String name) {
            this.priority = priority;
            this.name = name;
            this.sequence = NEXT.getAndIncrement();
        }

        public int compareTo(Job other) {
            if (priority < other.priority) {
                return -1;
            }
            if (priority > other.priority) {
                return 1;
            }
            if (sequence < other.sequence) {
                return -1;
            }
            if (sequence > other.sequence) {
                return 1;
            }
            return 0;
        }

        public String toString() {
            return name + "[priority=" + priority + "]";
        }
    }

    public static void main(String[] args) {
        PriorityBlockingQueue<Job> queue =
            new PriorityBlockingQueue<Job>();

        queue.offer(new Job(5, "background"));
        queue.offer(new Job(1, "urgent-A"));
        queue.offer(new Job(3, "normal"));
        queue.offer(new Job(1, "urgent-B"));

        Job job;
        while ((job = queue.poll()) != null) {
            System.out.println(job);
        }
    }
}
~~~

Result in order:

~~~text
urgent-A[priority=1]
urgent-B[priority=1]
normal[priority=3]
background[priority=5]
~~~

In the single-threaded example, sequence makes the ordering of two jobs with the same priority deterministic. If multiple producers create jobs concurrently, sequence is the atomic issuance order; it is the application's clearly defined tie-breaker.

### Example of Consumer Waiting with take

When you want the consumer to wait until a job is available, you can use:

~~~java
Runnable consumer = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
};
~~~

If the queue is empty, the consumer waits in `take()`. When interrupted, `take()` throws `InterruptedException`; the consumer restores the flag and then ends the task lifecycle. A separate shutdown protocol is needed to coordinate all consumers and handle remaining jobs in the queue.

## 15. Common Mistakes

| Mistake | Cause | How to handle |
|---|---|---|
| Thinking elements added earlier will be taken first | Queue orders by priority | Define `Comparable` or `Comparator` clearly |
| Thinking larger priority is always taken first | Sorting direction depends on the comparator | Document the small/large number convention clearly in code |
| Using iterator to process by priority | Iterator does not guarantee order | Use `poll()`/`take()` |
| Thinking constructor capacity is a maximum limit | It is only the initial capacity | Add admission control if a limit is needed |
| Using `put()` to create backpressure | Queue does not wait for space | Use a bounded queue or semaphore |
| Thinking elements with equal priority are FIFO | No stability guarantee | Add sequence as a tie-breaker |
| Changing priority while task is in the queue | Heap does not automatically re-sort | Remove then reinsert under a safe protocol |
| Comparator uses subtraction | Can overflow | Compare using `<` and `>` |
| Using dynamic priority based on current time | Comparator results change while elements sit in the heap | Reclassify/reinsert or design a separate scheduler |
| Letting low-priority tasks wait forever | Continuous stream of high-priority tasks | Controlled aging, quota, or multiple queues |
| Using PBQ for tasks with deadlines | Priority does not represent allowed execution time | Use DelayQueue or ScheduledExecutorService |
| Calling submit on a pool with PBQ without handling FutureTask | Wrapper is not necessarily Comparable | Create an ordered RunnableFuture or use specialized integration |

## 16. Self-Check Exercises

### Exercise 1 — Natural Order

~~~java
PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();

queue.offer(8);
queue.offer(2);
queue.offer(5);

System.out.println(queue.poll());
~~~

**Answer:** `2`. `Integer` uses ascending natural order, so the smallest element is taken first.

### Exercise 2 — Equal Priorities

Three elements with the same priority are added in order A, B, C. Does the queue guarantee returning A, B, C?

**Answer:** No. `PriorityBlockingQueue` does not guarantee FIFO among elements with the same priority order. Add a sequence to the comparator if business requirements need a stable tie-breaker.

### Exercise 3 — Iterator

Does iterating the queue with a for-each loop guarantee that the highest-priority element appears first?

**Answer:** No. The iterator does not guarantee priority order. Use `poll()` or `take()` to consume in order.

### Exercise 4 — Capacity

Initialize `new PriorityBlockingQueue<Job>(20)`. When adding the 21st element, does the queue reject it because it is full?

**Answer:** Not because of capacity 20. That is the initial capacity; the queue is unbounded in capacity by contract. Memory remains the practical limit.

### Exercise 5 — Blocking Behavior

The queue is empty. How do `poll()` and `take()` differ?

**Answer:** `poll()` returns `null` immediately; `take()` waits until an element is available or the thread is interrupted.

### Exercise 6 — Backpressure

A producer adds tasks faster than consumers process them. Does `put()` automatically wait when the queue grows large?

**Answer:** No. Because the queue is unbounded, `put()` does not wait for capacity. Bounded admission via a semaphore or another bounded queue is needed if business logic requires a limit.

### Exercise 7 — Changing Priority

A task has already been placed into the queue and then its priority changes. Does the queue automatically re-sort?

**Answer:** No. The comparison result changes, but the heap does not automatically know to move the element. Successfully remove, update, and reinsert under a synchronized protocol.

### Exercise 8 — Choosing a Scheduling API

Need to run a task after 30 seconds and repeat every minute. Should `PriorityBlockingQueue` be used directly?

**Answer:** Not the most suitable choice. `PriorityBlockingQueue` only orders elements by comparator; it does not manage due times itself. Use `ScheduledExecutorService` with `schedule` or `scheduleAtFixedRate`/`scheduleWithFixedDelay`.

## 17. Takeaways for Applying in Modern Java

**`PriorityBlockingQueue` is a thread-safe BlockingQueue that retrieves elements by natural order or Comparator.** Use `Comparable` when the element type has a suitable natural order; use `Comparator` when priority rules depend on the use case. If elements with the same priority need FIFO, add a sequence as a tie-breaker because the queue does not guarantee stable order for equal elements.

`take()` waits when the queue is empty, whereas `poll()` retrieves immediately and returns `null` if no element is available. Iterator and `toArray()` are not ways to obtain sorted data; use `poll()`/`take()` when priority order is needed. Constructor capacity is only initial capacity: the queue is unbounded and does not create backpressure automatically. When backlog limits are needed, add admission control or choose an appropriate bounded queue.

Keep priority immutable while the element is in the queue, avoid time-varying comparators, monitor starvation of low-priority tasks, and distinguish priority from deadlines. If integrating with `ThreadPoolExecutor`, handle the `FutureTask` wrapper of `submit` and remember that the queue does not preempt running tasks. These are the principles for using `PriorityBlockingQueue` properly in modern Java.
