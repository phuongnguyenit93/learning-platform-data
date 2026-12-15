# Timed offer, poll, and Controlling Wait Time

## 1. The model: waiting for a condition, with a bound

`BlockingDeque<E>` is a double-ended queue supporting coordination between threads. Producer threads add work; consumer threads remove work. When the queue is full, the inserter needs to wait for free space; when the queue is empty, the taker needs to wait for an element.

In a service, waiting indefinitely is often incompatible with request deadlines. For instance, a request may only have 200 ms left to be admitted into the queue. If the queue is still full when that budget expires, the program needs to know so it can reject or reroute the work.

The timed variants of `offer` and `poll` solve exactly this: **attempt the operation; wait for the necessary condition only within the granted time**. They do not force sleeping for the full duration and do not bound processing time after the item is removed.

The APIs below have existed since Java 6 and still apply in modern Java. Examples use Java 17+, requiring no external libraries. Relationships between methods are specified in the [Java SE 25 BlockingDeque documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

## 2. Choosing the right end and reading the result properly

| Timed operation | Condition that may require waiting | On success | When time expires without completion |
| --- | --- | --- | --- |
| `offerFirst(e, timeout, unit)` | Free space available | Inserts at head, returns `true` | Returns `false` |
| `offerLast(e, timeout, unit)` | Free space available | Inserts at tail, returns `true` | Returns `false` |
| `pollFirst(timeout, unit)` | Element available | Retrieves and removes head element | Returns `null` |
| `pollLast(timeout, unit)` | Element available | Retrieves and removes tail element | Returns `null` |

The two short names follow FIFO direction:

- `offer(e, timeout, unit)` is equivalent to `offerLast(e, timeout, unit)`.
- `poll(timeout, unit)` is equivalent to `pollFirst(timeout, unit)`.

For example, `offerLast` paired with `pollFirst` creates a tail-in, head-out flow. Switching to `pollLast` takes the newest job first; that changes processing order, not a way to extend wait time.

Comparing the three common groups:

| Intent | Add | Take |
| --- | --- | --- |
| Do not wait for full/empty condition to change | `offer(e)` | `poll()` |
| Wait for condition, with no time limit | `put(e)` | `take()` |
| Wait for condition within allowed time | `offer(e, timeout, unit)` | `poll(timeout, unit)` |

`BlockingDeque` does not accept `null` elements, so `null` from `poll` reliably indicates no element was obtained. Never dereference the result before checking it. Timed methods can also throw `InterruptedException`; that is a separate branch from `false` or `null`. See the [Java SE 17 BlockingDeque method contracts](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

## 3. How is the timeout applied?

### Proceed immediately when the condition holds

If the queue has space, `offerLast(x, 5, SECONDS)` can insert right away. If an element is already present, `pollFirst(5, SECONDS)` can take right away. Five seconds is a waiting budget, not a mandatory delay.

If waiting is needed, a change from another thread can let the operation complete early. The producer gets free space after a consumer removes an item; the consumer gets data after a producer adds an item. There is no need to hand-write an `isEmpty()` and `sleep()` loop.

### Units must express intent clearly

`offerLast(job, 100, TimeUnit.MILLISECONDS)` and `offerLast(job, 100, TimeUnit.SECONDS)` have the same numeric literal but differ 1,000-fold in duration. Name variables clearly such as `enqueueTimeoutMillis` or normalize to a consistent internal unit.

When converting from smaller to larger units, fractional parts can be truncated: `TimeUnit.NANOSECONDS.toMillis(500_000)` equals `0`. Therefore, when passing remaining budget across operations, keeping nanosecond units usually avoids losing small remaining slices of time. Nanosecond units do not mean the OS guarantees nanosecond-accurate wakeups. [TimeUnit defines duration representation and conversion](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html).

### A timeout is not a real-time guarantee

Do not write tests requiring `poll(100, MILLISECONDS)` to return in exactly 100 ms or strictly never exceed 100 ms. The thread must be rescheduled by the OS; synchronization contention and JVM activity also affect when the caller resumes.

Treat timeouts as a way to bound condition waiting, and measure actual durations for operational monitoring. It does not create a hard guarantee for the entire request.

### Cases where timeout is zero or negative

With `LinkedBlockingDeque`, a timeout of zero or less grants no extra waiting time for the full/empty condition to change. The operation can still succeed if the condition already holds. For instance, `pollFirst(0, MILLISECONDS)` on a non-empty deque still retrieves the element.

This is not a reason to use negative numbers to mean "wait forever." If the application does not accept negative configuration, validate configuration up front. When you only want an immediate try, the untimed variants usually express intent more clearly.

## 4. Complete runnable example: success, timeout, and thread interruption

Use a capacity-1 deque to reliably produce both full and empty states. No auxiliary thread modifies the deque in this example, so value outcomes are deterministic; actual elapsed time is not printed to stdout.

Save as `TimedDequeDemo.java`:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;

public class TimedDequeDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(1);

        System.out.println("offer A: "
                + deque.offerLast("A", 100, TimeUnit.MILLISECONDS));

        // Deque is full; no thread removes A.
        System.out.println("offer B: "
                + deque.offerLast("B", 20, TimeUnit.MILLISECONDS));

        System.out.println("poll: "
                + deque.pollFirst(100, TimeUnit.MILLISECONDS));

        // Deque is empty; no thread adds an element.
        System.out.println("empty poll: "
                + deque.pollFirst(20, TimeUnit.MILLISECONDS));

        deque.addLast("C");
        System.out.println("zero-time poll: "
                + deque.pollFirst(0, TimeUnit.MILLISECONDS));

        // Quick cancellation illustration: set interrupt flag before an interruptible call.
        Thread.currentThread().interrupt();
        try {
            deque.pollFirst(1, TimeUnit.SECONDS);
            throw new AssertionError("Expected InterruptedException");
        } catch (InterruptedException e) {
            System.out.println("interrupted");
            System.out.println("flag in catch: "
                    + Thread.currentThread().isInterrupted());
            Thread.currentThread().interrupt();
            System.out.println("flag restored: "
                    + Thread.currentThread().isInterrupted());
        }
    }
}
```

Compile and run:

```shell
javac --release 17 TimedDequeDemo.java
java TimedDequeDemo
```

Stdout:

```text
offer A: true
offer B: false
poll: A
empty poll: null
zero-time poll: C
interrupted
flag in catch: false
flag restored: true
```

Interpretation:

1. `A` is added immediately because space is available.
2. `B` is not added because the deque remains full after the wait time. `A` stays in the deque; `false` neither drops `A` nor saves `B` elsewhere.
3. `pollFirst` removes `A`.
4. The next retrieval times out on the empty deque and returns `null`.
5. `C` is retrieved despite a zero timeout, because `C` already exists.
6. The final call is interrupted. When `InterruptedException` is thrown in this situation, the interrupt flag has been cleared. The example restores the flag before exiting.

Do not use `Thread.interrupted()` merely to observe the interrupt flag: that method also clears the flag. In the example, `isInterrupted()` only reads the state.

## 5. Handling expiration differs from handling cancellation

From the application's perspective, there are three outcomes:

| Outcome | Meaning | Decision the application can take |
| --- | --- | --- |
| `true` or non-`null` element | Operation succeeded | Proceed to the next step |
| `false` or `null` | Could not complete within allowed time | Reject, report timeout, or retry by policy |
| `InterruptedException` | Thread received an interrupt signal | Stop work or propagate cancellation up to caller |

If your method allows declaring `throws InterruptedException`, it is usually best to propagate the exception so the layer owning the work lifecycle can decide. If catching the exception at the thread boundary, restoring the flag with `Thread.currentThread().interrupt()` and exiting is the standard pattern.

Do not catch an interrupt and keep retrying indefinitely. That can prevent a service from shutting down. Also do not convert every interrupt into "queue timed out": doing so loses the cancellation cause.

An `offer` returning `true` only proves the job was admitted to the deque. It does not prove a worker processed it, succeeded, or finished before a business deadline. If you need outcome tracking, you need a separate feedback mechanism.

Conversely, a `poll` returning `null` does not prove all producers have finished. Data could arrive right afterward. Terminating consumer threads must rely on an application shutdown protocol, not a single empty-queue observation.

## 6. One shared budget across multiple operations

Suppose a step needs to retrieve two jobs and may wait at most around 200 ms total. Calling `pollFirst(200, MILLISECONDS)` twice grants 200 ms each time; cumulative wait time could approach 400 ms.

The proper approach is to record the start time, measure elapsed time before each wait, and pass only the remaining budget. Use `System.nanoTime()` for elapsed time. Do not use `currentTimeMillis()` for this measurement because wall-clock time can jump due to clock adjustments. `nanoTime()`'s origin is not wall-clock time; only differences between measurements in the same JVM are meaningful here. See [System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()).

Save as `BudgetedPollDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;

public class BudgetedPollDemo {
    static <E> List<E> pollUpTo(
            BlockingDeque<E> deque,
            int maxItems,
            long timeout,
            TimeUnit unit) throws InterruptedException {

        Objects.requireNonNull(deque, "deque");
        Objects.requireNonNull(unit, "unit");
        if (maxItems < 0 || timeout < 0) {
            throw new IllegalArgumentException("Negative argument");
        }

        long budgetNanos = unit.toNanos(timeout);
        long started = System.nanoTime();
        List<E> result = new ArrayList<>();

        while (result.size() < maxItems) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Polling cancelled");
            }

            long elapsed = System.nanoTime() - started;
            long remaining = budgetNanos - elapsed;
            if (remaining <= 0) {
                break;
            }

            E item = deque.pollFirst(remaining, TimeUnit.NANOSECONDS);
            if (item == null) {
                break;
            }
            result.add(item);
        }

        return result;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(2);
        deque.addLast("A");

        List<String> items =
                pollUpTo(deque, 2, 30, TimeUnit.MILLISECONDS);

        // Only A exists; result can be empty if thread was delayed past budget.
        boolean valid = items.isEmpty() || items.equals(List.of("A"));
        System.out.println("valid partial result: " + valid);
        System.out.println("at most two: " + (items.size() <= 2));
    }
}
```

Compile and run:

```shell
javac --release 17 BudgetedPollDemo.java
java BudgetedPollDemo
```

Stdout:

```text
valid partial result: true
at most two: true
```

Under normal execution conditions, the method takes `A` and uses the remaining time to wait for a second element. If the JVM or OS delays the thread past the budget before the first retrieval, an empty result is also valid. Therefore, the example verifies correctness properties rather than asserting exact measured time or a fixed item count.

Decisions to understand in the code:

- `timeout == 0` returns an empty list because this custom method's contract starts operations only while budget remains. This is a choice of `pollUpTo`, distinct from calling `pollFirst(0, unit)` directly.
- Elapsed time is measured via subtraction `nanoTime() - started`. Business budgets should be finite, practical, and very small compared to the interval range representable by `long`.
- The result is a partial or full count of requested items. Two removals are not an atomic transaction; if `A` is taken and the budget expires, `A` has already left the deque.
- If interrupted after taking some items, the method throws an exception and does not roll back earlier removals. In real business logic, you must decide ownership and recovery for items already taken; do not assume pushing them back is safe without considering reordering or duplicate processing.
- Interruption is checked between loop iterations, yet this remains cooperative cancellation, not a guarantee of halting every operation at the exact instant of interruption.

The same remaining-budget principle applies to multiple `offerLast` calls. However, "partially added then expired" also requires a clear business policy; successful additions are not automatically retracted.

## 7. Applying this to producer and consumer flows

### Set capacity intentionally

With `new LinkedBlockingDeque<>(capacity)`, you can bound pending work. If the producer is faster than the consumer, timed `offerLast` gives the producer a window to wait before reporting failure to accept.

If no capacity is passed, `LinkedBlockingDeque` defaults to `Integer.MAX_VALUE`. In that case, an `offer` timeout usually fails to throttle load as intended: memory can become a problem before hitting the element limit. Capacity is measured in elements, not object bytes. See [LinkedBlockingDeque and its constructors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

### Decide clearly when unable to admit

When `offerLast` returns `false`, choose a policy based on the job type: report busy to the caller, record the rejection, or route to a designed durable store. Do not silently drop work simply by ignoring the return value.

If retrying, bound the attempt count or use a shared budget. An unbounded retry loop with a 100 ms timeout per iteration can still wait forever across the whole request.

### Do not check before operating

The pattern `if (deque.remainingCapacity() > 0) deque.addLast(job);` has a race window between checking and adding: another thread can claim the slot. Likewise, `!deque.isEmpty()` does not guarantee the next retrieval has data.

Let a single `offerLast` or `pollFirst` call check the condition and mutate the deque, and handle that call's return value directly.

## 8. Common mistakes and self-check

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Ignoring `false` from `offer` | Job is not in deque while caller assumes it was accepted | Handle the rejection branch |
| Calling methods on unchecked `poll` result | Possible `NullPointerException` on expiration | Check for `null` first |
| Treating timeout as mandatory sleep time | Misunderstanding why calls finish early | Remember operations can succeed immediately |
| Granting full budget on every loop iteration | Exceeds total request deadline | Measure elapsed time and pass remaining budget |
| Swallowing `InterruptedException` | Hard to stop threads, loses cancel signal | Propagate exception or restore flag and exit |
| Treating timed-out `poll` as "no more data ever" | Consumer exits prematurely | Use a separate shutdown protocol |
| Timing the removal and assuming processing is bounded too | Downstream work can still run long | Manage processing timeouts in the work-owning layer |

Self-check:

1. A capacity-1 deque holds `A`. No other thread interferes. What does `offerLast("B", 10, MILLISECONDS)` return and what remains in the deque? **Returns `false`; `A` remains.**
2. A deque holds `A`. Must `pollFirst(1, SECONDS)` wait a full second? **No; it can take `A` immediately.**
3. Do two removals each given 300 ms guarantee total wait time never exceeds 300 ms? **No; you must share the remaining budget.**
4. Does `offerLast` returning `true` mean the job processed successfully? **No; it only confirms insertion into the deque.**
5. Why distinguish `null` from `InterruptedException`? **One indicates no item was retrieved within the allowed time; the other is an interrupt signal requiring task-lifecycle handling.**
