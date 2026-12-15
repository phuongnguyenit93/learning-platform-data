# takeFirst, takeLast, and Waiting When the Queue Is Empty

## 1. What does taking elements from both ends mean?

`BlockingDeque<E>` is a double-ended queue with waiting operations. The work creator puts elements into the deque; the processor takes elements out. `first` refers to the head of the deque, and `last` refers to the tail. A successful removal both returns the element and deletes it from the deque.

```text
head (first)                        tail (last)
    A  <------------>  B  <------------>  C

takeFirst() takes A             takeLast() takes C
```

The two calls above illustrate two options on the same initial state; if executed consecutively, the second call sees the state remaining after the first removal.

`takeFirst()` waits when no element is available at the head; `takeLast()` does the same at the tail. Both have the signature `E ...() throws InterruptedException`, take no timeout parameter, and do not return `null` to signal emptiness. `BlockingDeque` does not permit `null` elements. These contracts remain present in modern Java. [BlockingDeque documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html)

In this article, the implementation class is `LinkedBlockingDeque`. Do not substitute `ArrayDeque`: having the same double-ended shape does not mean having waiting capability or thread safety under concurrent access.

## 2. Why wait instead of polling repeatedly?

Suppose the worker thread is ready at 09:00:00, but work does not arrive until 09:00:02. That two-second gap is not an error; the producer and consumer run independently.

A common hand-rolled approach is calling `pollFirst()` in a loop until data arrives. When the queue stays empty for a long time, the loop keeps executing checks that produce no progress. Adding `sleep` to the loop forces you to pick an interval: too short causes excessive checks, too long delays reaction time.

With `takeFirst()`, the intent is expressed directly: "I need an element from the head; if none is available yet, wait." The calling thread cannot proceed to the processing statement until it obtains an element or the call terminates with an exception. Other threads can still add/remove work; the whole program does not freeze.

```java
// Illustrative snippet inside a method permitted to throw InterruptedException.
String job = deque.takeFirst();
process(job); // Runs only after job has been retrieved.
```

In this snippet, `deque` and `process` are provided by the application; it is not a standalone program. The waiting mechanism belongs to the deque implementation, so there is no need to wrap `takeFirst()` yourself with `synchronized`, `wait()`, or `notify()`.

## 3. Progression when the deque is empty

Consider one worker thread `C` and one producer thread `P`:

1. `C` calls `takeFirst()` when no work is present.
2. `C` does not receive a result yet and has to wait.
3. `P` puts an element into the deque.
4. If `C` obtains that element, the call returns and `C` proceeds to process it.

The phrase "if `C` obtains" matters when multiple worker threads exist. A single element is not broadcast to all waiting threads. One thread can take it first; the remaining threads still need to wait for other work. Do not deduce wakeup order or completion order from the call order of `takeFirst()`.

When the deque is empty, neither the head nor the tail holds an element. Therefore, a thread calling `takeLast()` can still be served by an element added via `putFirst()`. The insertion end and removal end do not have to match; they determine the job-ordering policy.

| Producer and consumer | Interpretation without interleaved operations |
| --- | --- |
| Insert sequentially with `putLast`, take with `takeFirst` | First-in, first-out (FIFO) order |
| Insert sequentially with `putLast`, take with `takeLast` | Last-in, first-out (LIFO) order |
| Mix adds/takes at both ends | Must analyze each operation; do not label FIFO by default |

With multiple threads, removal order also does not determine completion order: a job taken earlier can take longer to process than a job taken later.

## 4. Runnable program: taking from both ends and waiting for new work

Save the full code below as `TakeEndsDemo.java`. The example uses APIs available on Java 17+, requiring no external libraries. The timed `Future.get` here only serves to observe the program; it does not turn `takeFirst()` into a timed method.

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TakeEndsDemo {
    public static void main(String[] args) throws Exception {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(4);
        deque.putLast("A");
        deque.putLast("B");
        deque.putLast("C");

        System.out.println("first=" + deque.takeFirst());
        System.out.println("last=" + deque.takeLast());
        System.out.println("remaining=" + deque.takeFirst());
        System.out.println("empty=" + deque.isEmpty());

        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        try {
            Future<String> result = executor.submit(() -> {
                started.countDown();
                return deque.takeFirst();
            });

            started.await();
            try {
                result.get(100, TimeUnit.MILLISECONDS);
                throw new AssertionError("Deque is empty; no result expected");
            } catch (TimeoutException expected) {
                System.out.println("result-not-ready");
            }

            deque.putLast("NEW");
            System.out.println("received=" + result.get());
            System.out.println("empty=" + deque.isEmpty());
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 TakeEndsDemo.java
java TakeEndsDemo
```

Output:

```text
first=A
last=C
remaining=B
empty=true
result-not-ready
received=NEW
empty=true
```

The first three removals prove the operations genuinely delete elements: after `A` and `C` only `B` remains, and after `B` the deque is empty. The next task calls `takeFirst()` on that deque. No side adds data before the `result-not-ready` line, so the task cannot return an element yet.

`started` only confirms the task has started and reached the signaling point; it does not prove that at a specific instant the thread is in `Thread.State.WAITING`. This article does not rely on reading `Thread.State` or measuring an exact 100 ms. When `result.get(100, ...)` times out, the task still exists; `Future.get` does not cancel it. After the main thread adds `NEW`, the subsequent `get()` receives the result from that same task.

The untimed `result.get()` in the example is intentional: only one consumer is running and the main thread has just supplied exactly one element. In a real system, you need to design cancellation paths and producer error handling rather than assuming data is guaranteed to arrive.

## 5. Choosing methods by how emptiness should be handled

Waiting indefinitely is not always appropriate. The practical question is: "If no work is available yet, what is this thread allowed to do next?"

| Need | At deque head | At deque tail |
| --- | --- | --- |
| Must wait until work arrives, while still allowing interruption | `takeFirst()` | `takeLast()` |
| Do not wait; return `null` if empty | `pollFirst()` | `pollLast()` |
| Wait with a bound; return `null` on expiration | `pollFirst(timeout, unit)` | `pollLast(timeout, unit)` |
| Inspect only, without removing from deque | `peekFirst()` | `peekLast()` |

These are different contracts for when no element is present. With the timed `poll` variant, you must still handle `InterruptedException`. [Comparison of BlockingDeque operation groups](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html)

Illustrative timeout choice, not a standalone program:

```java
String job = deque.pollLast(2, TimeUnit.SECONDS);
if (job == null) {
    // No job received within the allowed time.
    // Application decides to retry, report timeout, or do other work.
} else {
    process(job);
}
```

Do not replace `takeFirst()` with `removeFirst()` and catch exceptions in a loop to simulate waiting. Doing so misrepresents a normal system state as a stream of errors and still leaves you to solve waiting yourself.

## 6. Thread interruption is a necessary exit path

`takeFirst()` and `takeLast()` can terminate with `InterruptedException`. Interruption is a cooperative mechanism to ask a task to stop waiting; the application must still decide how to handle it and end the task. Do not treat it as a received element, and do not catch and ignore it.

If the method you are writing can declare `throws InterruptedException`, let the exception propagate up to whatever manages the task lifecycle. If you are at a `Runnable` boundary and want to exit the loop, you can use the following pattern. This is an illustrative snippet inside `run()`, requiring application-provided `deque` and `process`:

```java
try {
    while (true) {
        String job = deque.takeFirst();
        process(job);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Exit run(); do not continue the work-taking loop.
}
```

This pattern restores the interrupt flag to preserve the signal for outer observers and then exits the task. Merely resetting the flag and immediately re-entering the wait loop can cause the task to repeatedly encounter interruption without progressing. [Thread interruption in Java](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt())

When new work and an interrupt request occur close together, do not promise that "calling interrupt guarantees no element is taken." The removal may have already completed before the signal was processed. Therefore, system shutdown also needs a policy for work already taken: finish processing it, return it, or save it for retry. The interrupt flag does not implement those policies automatically.

## 7. Mistakes that make a program wait forever

### Checking empty before taking

```java
// Do not use this check as a guarantee that the take call will not wait.
if (!deque.isEmpty()) {
    String job = deque.takeFirst();
    process(job);
}
```

`isEmpty()` only reflects state at the moment of the check. Another thread can take the last element before the current thread calls `takeFirst()`. If the requirement is not to wait, use `pollFirst()` directly and handle `null`; if waiting is required, use `takeFirst()` directly.

### Producer and consumer scheduled onto the same execution thread

Suppose an executor has only one thread. The first task waits in `takeFirst()` on an empty deque, while the second task in that same executor is responsible for adding the element. The second task has no thread to run on, so the program can fail to progress.

In the complete example, the side adding `NEW` is the main thread, independent of the single-threaded executor. When organizing a real system, ensure the producer can run while the consumer is waiting.

### Expecting the deque to know when "all work is done"

Empty only means no element is present at that moment. It does not indicate "no more work will ever arrive." `BlockingDeque` provides no close operation to make every `take` exit automatically. Do not use `null` as a termination signal because the deque does not accept `null`.

You can design a dedicated termination signal or use interruption coordinated by the task manager. If there are multiple consumers or mixed-end usage, the termination signal must also have clear distribution and ordering rules; placing one stop item in the deque does not automatically stop all threads.

### Holding an external lock while waiting

If the consumer holds an application lock and calls `takeFirst()`, while the producer needs that same lock before it can add work, the two sides can deadlock each other. Do not hold an external lock merely to wrap a deque operation that is already thread-safe. The deque's thread safety does not resolve locks held externally by the application.

### Confusing waiting time with operation complexity

`LinkedBlockingDeque` performs most operations in constant time excluding blocking time. A `take` call can still wait a very long time because no work has arrived; do not use complexity notation to infer latency bounds. [LinkedBlockingDeque characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html)

## 8. Pre-use checklist

- Do you want to take from the head or tail? Choose based on the application's work-ordering rule.
- Is the thread allowed to wait until an element arrives? If not, choose `poll`; if it may wait only within a limit, choose timed `poll`.
- Who can add work while this thread is waiting? Does that side have sufficient resources to run?
- When the system stops, who requests interruption or emits the termination signal? How will already-taken work be handled?
- Is any `isEmpty()` check or external lock being used as a false guarantee about the next removal?

Exercise: in the first part of `TakeEndsDemo`, swap the first removal to `takeLast()` and the second to `takeFirst()`. Predict the three retrieved values before running: `C`, `A`, `B`. Next, change the waiting call in the task to `takeLast()`: the program still receives `NEW` because at insertion time there is only a single element. These two experiments help separate choosing the removal end from waiting on empty.
