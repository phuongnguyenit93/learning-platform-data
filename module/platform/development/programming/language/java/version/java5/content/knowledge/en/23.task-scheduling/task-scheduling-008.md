# TimeUnit and Time Duration Representation

## 1. Why Is TimeUnit Needed?

A call like `Thread.sleep(500)` or `future.get(2, ...)` contains a time number. Looking only at the number `500` or `2`, the reader has to guess whether the unit is milliseconds, seconds, or another unit. Manually multiplying/dividing between units also easily causes rounding errors, overflow, or passing the wrong unit to an API.

Java 5 introduced the **`TimeUnit`** enum in `java.util.concurrent` to represent time units explicitly. Instead of passing a contextless number, code can write `TimeUnit.SECONDS`, `TimeUnit.MILLISECONDS`, or `TimeUnit.NANOSECONDS`. This enum also provides conversion methods and several timed wait operations.

`TimeUnit` is still widely used in modern Java, especially in concurrency and scheduling APIs:

- `Future.get(timeout, unit)`.
- `BlockingQueue.poll(timeout, unit)` and `offer(element, timeout, unit)`.
- `CountDownLatch.await(timeout, unit)`.
- `Lock.tryLock(timeout, unit)`.
- `ExecutorService.awaitTermination(timeout, unit)`.
- `ScheduledExecutorService.schedule(..., delay, unit)`.
- `ThreadPoolExecutor` with `keepAliveTime` and `TimeUnit`.

This lesson belongs to the **Task Scheduling** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on representing durations, unit conversion, precision and arithmetic limits, passing timeouts into APIs, and measuring elapsed time properly in multithreaded programs. These Java 5 concepts still apply today.

## 2. TimeUnit Is an Enum of Time Units

`TimeUnit` defines seven constants:

| Constant | Unit | Relationship |
|---|---|---|
| `NANOSECONDS` | Nanosecond (ns) | `1 second = 1,000,000,000 ns` |
| `MICROSECONDS` | Microsecond (µs) | `1 second = 1,000,000 µs` |
| `MILLISECONDS` | Millisecond (ms) | `1 second = 1,000 ms` |
| `SECONDS` | Second | Base unit commonly used for timeouts |
| `MINUTES` | Minute | `1 minute = 60 seconds` |
| `HOURS` | Hour | `1 hour = 60 minutes` |
| `DAYS` | 24-hour day | `1 day = 24 hours` |

Example:

~~~java
import java.util.concurrent.TimeUnit;

TimeUnit unit = TimeUnit.SECONDS;

System.out.println(unit.toMillis(5)); // 5000
System.out.println(unit.toMinutes(120)); // 2
~~~

`TimeUnit` is an enum, so its values are a fixed set of constants. It can be used directly in API calls or stored in variables to pass the unit alongside a time value.

### Why Is an Explicit Unit Better Than a Magic Number?

Compare:

~~~java
// Phải nhớ 3000 là mili giây:
Thread.sleep(3000);

// Đơn vị được thể hiện ngay trong code:
TimeUnit.SECONDS.sleep(3);
~~~

The second form helps readers recognize the meaning of the duration without looking up documentation or inferring from the number. It also reduces the risk of passing a seconds value to an API expecting milliseconds.

`TimeUnit` represents only **the unit of a time duration**. It does not by itself represent a calendar point in time, timezone, or date.

## 3. Converting Units Using the toX Methods

Each `TimeUnit` value has methods to convert to a target unit:

- `toNanos(duration)`
- `toMicros(duration)`
- `toMillis(duration)`
- `toSeconds(duration)`
- `toMinutes(duration)`
- `toHours(duration)`
- `toDays(duration)`

Example:

~~~java
long millis = TimeUnit.SECONDS.toMillis(3);
long seconds = TimeUnit.MILLISECONDS.toSeconds(2500);
long nanos = TimeUnit.MILLISECONDS.toNanos(2);

System.out.println(millis);  // 3000
System.out.println(seconds); // 2
System.out.println(nanos);   // 2000000
~~~

The method name indicates **the result unit**. The enum instance before the dot is the target unit:

~~~java
long result = TimeUnit.SECONDS.toMillis(5);
// 5 giây được đổi thành 5000 mili giây.
~~~

Conversely:

~~~java
long result = TimeUnit.MILLISECONDS.toSeconds(5500);
// 5500 mili giây được đổi thành 5 giây.
~~~

There is no need to multiply/divide manually using constants like `1000` or `1_000_000`. Using `TimeUnit` makes the code express its intent and uses the library's own conversion rules.

## 4. convert: Converting When the Source Unit Is Passed In

If the source unit is only known at runtime, use `convert`:

~~~java
long converted = TimeUnit.SECONDS.convert(
    2500,
    TimeUnit.MILLISECONDS
);

System.out.println(converted); // 2
~~~

Syntax:

~~~java
targetUnit.convert(duration, sourceUnit)
~~~

Another example:

~~~java
long micros = TimeUnit.MICROSECONDS.convert(
    3,
    TimeUnit.MILLISECONDS
);

System.out.println(micros); // 3000
~~~

Distinguishing the two calls:

| Call | Meaning |
|---|---|
| `TimeUnit.SECONDS.toMillis(3)` | Source value is 3 seconds, converted to milliseconds |
| `TimeUnit.MILLISECONDS.convert(3, TimeUnit.SECONDS)` | Source value is 3 seconds, target unit is milliseconds |
| `TimeUnit.SECONDS.convert(2500, TimeUnit.MILLISECONDS)` | Source value is 2500 milliseconds, target unit is seconds |

In business code, read the call in order: **target unit first, value and source unit after**.

## 5. Converting from a Finer Unit to a Coarser Unit Can Truncate Fractional Parts

An important aspect of `TimeUnit` is that conversion methods return an integer of type `long`. When converting a duration from a finer unit to a coarser unit, the fractional part is truncated toward 0.

~~~java
long seconds = TimeUnit.SECONDS.convert(
    1999,
    TimeUnit.MILLISECONDS
);

System.out.println(seconds); // 1
~~~

`1999 ms` equals `1.999 seconds`, yet the `long` result in seconds is `1`.

Similarly:

~~~java
System.out.println(TimeUnit.SECONDS.convert(
    999, TimeUnit.MILLISECONDS
)); // 0

System.out.println(TimeUnit.MINUTES.convert(
    119, TimeUnit.SECONDS
)); // 1
~~~

Do not interpret a result of `0` as a zero source duration. It can be a positive duration smaller than one target unit.

For negative values, truncation also goes toward 0:

~~~java
System.out.println(TimeUnit.SECONDS.convert(
    -1500, TimeUnit.MILLISECONDS
)); // -1
~~~

`-1500 ms` equals `-1.5 seconds`; the converted `long` seconds result is `-1`.

### Choosing the Target Unit Based on Required Precision

If you need to preserve the millisecond portion, do not convert to seconds prematurely:

~~~java
long elapsedMillis = 1999;
long elapsedSeconds = TimeUnit.SECONDS.convert(
    elapsedMillis,
    TimeUnit.MILLISECONDS
); // 1, mất 999 ms
~~~

If milliseconds still matter, keep data in milliseconds or use a finer unit:

~~~java
long elapsedMillis = 1999;
long elapsedNanos = TimeUnit.MILLISECONDS.toNanos(elapsedMillis);
~~~

Converting to a finer unit preserves better resolution, though you must still consider `long` limits and the fact that overflow is handled by saturation.

## 6. Overflow: Conversions Saturate Instead of Wrapping Around

`TimeUnit` conversions use saturation when the result exceeds the `long` range. If a positive value is too large, the result is clamped at `Long.MAX_VALUE`; if a negative value is too small, the result is clamped at `Long.MIN_VALUE`.

Example:

~~~java
long hugeNanos = TimeUnit.DAYS.toNanos(
    Long.MAX_VALUE
);

System.out.println(hugeNanos); // Long.MAX_VALUE
~~~

Here `Long.MAX_VALUE` days converted to nanoseconds would exceed the capacity of `long`, so the result saturates at the maximum value instead of wrapping around to a negative number.

Another example:

~~~java
long nanos = TimeUnit.NANOSECONDS.convert(
    Long.MAX_VALUE,
    TimeUnit.DAYS
);

System.out.println(nanos == Long.MAX_VALUE); // true
~~~

Saturation prevents a dangerous form of arithmetic error, yet does not make the result an exact duration. If the result equals `Long.MAX_VALUE`, the true value may have exceeded the limit.

### Do Not Multiply Durations Manually Without Checking for Overflow

The following snippet can overflow:

~~~java
long timeoutMillis = timeoutSeconds * 1000;
~~~

If `timeoutSeconds` is too large, the `long` multiplication can wrap around. You can write:

~~~java
long timeoutMillis =
    TimeUnit.SECONDS.toMillis(timeoutSeconds);
~~~

The conversion method handles saturation. However, if the system needs to reject out-of-range configurations instead of accepting a saturated value, validate the input and report an error explicitly before converting.

## 7. Using TimeUnit with Thread.sleep

`TimeUnit.sleep(timeout)` is a utility method that converts the unit and invokes `Thread`'s sleep mechanism:

~~~java
import java.util.concurrent.TimeUnit;

public class SleepDemo {
    public static void main(String[] args) throws InterruptedException {
        System.out.println("Bắt đầu");
        TimeUnit.SECONDS.sleep(2);
        System.out.println("Sau khoảng chờ");
    }
}
~~~

This is more readable than:

~~~java
Thread.sleep(2000);
~~~

Both can throw `InterruptedException`. If the sleeping thread receives an interrupt, the wait operation responds with the exception; calling code must propagate or handle the interrupt signal properly.

### Sleep Does Not Guarantee Waking Up at the Exact Requested Time

`TimeUnit.SECONDS.sleep(2)` asks the thread to sleep for that duration, yet the actual time it resumes running still depends on the operating system scheduler, CPU load, and runtime factors. Do not use sleep as a precision timer or a synchronization mechanism between threads.

If you need to schedule task execution, use `ScheduledExecutorService`. If you need to wait for a condition, use mechanisms like `Condition`, `CountDownLatch`, or `BlockingQueue` instead of looping with `sleep` to poll state.

## 8. Using TimeUnit with timedWait and timedJoin

`TimeUnit` provides two utility methods for Java's waiting operations:

- `timedWait(Object obj, long timeout)` invokes `Object.wait` with the chosen unit.
- `timedJoin(Thread thread, long timeout)` invokes `Thread.join` with the chosen unit.

Example waiting on a monitor:

~~~java
private final Object lock = new Object();

void waitForSignal(long timeoutMillis)
        throws InterruptedException {
    synchronized (lock) {
        TimeUnit.MILLISECONDS.timedWait(lock, timeoutMillis);
    }
}
~~~

Calling `timedWait` must be performed while the thread owns the corresponding monitor, just like the requirement for `Object.wait`. Calling it outside a `synchronized(lock)` block causes `IllegalMonitorStateException`.

In real code, conditions must be checked in a loop because `wait` can experience spurious wakeups, or wake up when the business condition is no longer true:

~~~java
synchronized (lock) {
    while (!conditionSatisfied()) {
        TimeUnit.MILLISECONDS.timedWait(lock, timeoutMillis);
    }
}
~~~

This only illustrates the condition-checking structure. If an overall timeout for the entire loop is needed, you must compute the remaining time after each wakeup instead of passing the full timeout again on every iteration; a later section presents how to compute deadlines.

Example waiting for a thread to finish:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        doWork();
    }
});

worker.start();
TimeUnit.SECONDS.timedJoin(worker, 5);

if (worker.isAlive()) {
    System.out.println("Worker vẫn chưa kết thúc");
}
~~~

`timedJoin` returns when the thread finishes or the wait time expires. Because the method does not return a boolean, check `isAlive()` afterward to know whether the worker is still running. The call can also throw `InterruptedException`.

## 9. TimeUnit in Timed Concurrency APIs

A major benefit of `TimeUnit` is that many Java 5 APIs share the convention of passing a value and a unit:

| API | Example | Meaning |
|---|---|---|
| `Future.get` | `future.get(2, TimeUnit.SECONDS)` | Wait for the result at most two seconds |
| `BlockingQueue.poll` | `queue.poll(500, TimeUnit.MILLISECONDS)` | Wait to take an element at most 500 ms |
| `BlockingQueue.offer` | `queue.offer(task, 1, TimeUnit.SECONDS)` | Wait for space at most one second |
| `CountDownLatch.await` | `latch.await(3, TimeUnit.SECONDS)` | Wait for the latch to open at most three seconds |
| `Lock.tryLock` | `lock.tryLock(100, TimeUnit.MILLISECONDS)` | Wait to acquire the lock at most 100 ms |
| `ExecutorService.awaitTermination` | `pool.awaitTermination(30, TimeUnit.SECONDS)` | Wait for the pool to terminate at most 30 seconds |
| `ScheduledExecutorService.schedule` | `scheduler.schedule(task, 5, TimeUnit.SECONDS)` | Schedule to run after five seconds |

Example with `BlockingQueue`:

~~~java
String item = queue.poll(500, TimeUnit.MILLISECONDS);

if (item == null) {
    System.out.println("Chưa có phần tử trong thời gian chờ");
}
~~~

Example with `Lock`:

~~~java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
~~~

The APIs above may have their own interpretations of timeouts when the value is 0 or negative. Do not assume all APIs handle non-positive timeouts identically; read the contract of the specific method. `TimeUnit` only represents and converts units; it does not unify the timeout policies of APIs.

## 10. Time Units in ScheduledExecutorService Scheduling

`ScheduledExecutorService` uses `TimeUnit` to represent initial delays and periods:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

scheduler.schedule(
    new Runnable() {
        public void run() {
            refreshCache();
        }
    },
    5,
    TimeUnit.SECONDS
);
~~~

The task is scheduled to run after an initial delay of five seconds. The delay is not a promise to run at exactly the fifth second; the executor can only start once the time becomes eligible and a worker is available.

The two repeating APIs have different semantics:

~~~java
scheduler.scheduleAtFixedRate(
    refreshTask,
    0,
    10,
    TimeUnit.SECONDS
);

scheduler.scheduleWithFixedDelay(
    cleanupTask,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

- `scheduleAtFixedRate`: runs are scheduled at a fixed cadence measured from the scheduled start time of the first run.
- `scheduleWithFixedDelay`: the delay is measured from when one run finishes to the start time of the next run.

If a fixed-rate run extends beyond the period, subsequent runs do not execute concurrently on the same periodic task as a result; they may start later than the scheduled cadence. With fixed-delay, the rest interval after completion is preserved according to the configured delay.

`TimeUnit` specifies the unit for `initialDelay`, `period`, or `delay`; it does not alter fixed-rate/fixed-delay semantics.

### Closing the Scheduler According to Lifecycle

A scheduler is an `ExecutorService`, so the owning component must call `shutdown()` when scheduling is no longer needed and wait for termination according to the application's policy. Do not create a new scheduler for each schedule call if an appropriately lifecycled scheduler can be reused.

## 11. Duration vs. Instant: Time Interval and Point in Time

A common design mistake is using a time value without distinguishing whether it represents a **duration** or a **point in time**.

- **Duration:** an interval, such as waiting 5 seconds, a 200 ms timeout, a 1-minute period.
- **Instant/time point:** a point on the timeline, such as when a record was created or when a transaction was recorded.

`TimeUnit` is suitable for representing the unit of a duration. It is not a data type for storing calendar points in time.

For example, `5000` could mean:

- 5000 milliseconds (duration).
- 5000 seconds (duration).
- A timestamp 5000 milliseconds from the epoch (an instant encoded by convention).
- An ID number unrelated to time.

Do not infer meaning from the `long` type; name variables and APIs with explicit units.

### currentTimeMillis and nanoTime

Java provides two common time sources:

| API | Suitable Purpose | Characteristics |
|---|---|---|
| `System.currentTimeMillis()` | System-clock timestamp, logs, or exchanging points in time | Can change due to system clock adjustments |
| `System.nanoTime()` | Measuring elapsed duration within the same process/JVM | Does not represent date/time; meaningful only as differences between readings |

Use `currentTimeMillis()` when you need a point in time on the calendar clock. Use `nanoTime()` when you need to measure actual elapsed time or check timeouts. Do not take a `nanoTime()` value and interpret it as a date and time.

## 12. Computing Timeouts with nanoTime and Remaining Time

If a loop has multiple waits, do not pass the entire initial timeout again on each iteration. Doing so can cause the total wait time to far exceed the limit.

For example, needing to wait for a condition for at most three seconds, you can use a start timestamp and calculate elapsed time:

~~~java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long startNanos = System.nanoTime();

while (!conditionSatisfied()) {
    long elapsedNanos = System.nanoTime() - startNanos;
    long remainingNanos = timeoutNanos - elapsedNanos;

    if (remainingNanos <= 0) {
        break;
    }

    TimeUnit.NANOSECONDS.sleep(
        Math.min(
            remainingNanos,
            TimeUnit.MILLISECONDS.toNanos(100)
        )
    );
}
~~~

The example illustrates the principle of computing remaining time. In real code, if the condition is woken by an event, prefer `Condition.awaitNanos(remainingNanos)` or a timed wait API instead of polling with sleep.

### Why Use the Difference Between Two nanoTime Calls?

You should not depend on the absolute value of `System.nanoTime()`. This clock has an arbitrary origin; only differences between two readings within the same JVM are meaningful for measuring duration.

Computing:

~~~java
long elapsed = System.nanoTime() - start;
~~~

is generally safer than creating a deadline via addition:

~~~java
long deadline = System.nanoTime() + timeoutNanos;
~~~

Deadline addition can overflow if the timeout is very large. Comparing time differences is designed to handle nanoTime counter wrap-around, provided the measured interval is less than roughly half the `long` range (a limit far larger than typical timeouts).

### Example with Condition.awaitNanos

`Condition.awaitNanos` returns an estimate of the remaining nanoseconds when woken up. You can use that value to continue waiting without resetting the entire timeout:

~~~java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(3);

    while (!conditionSatisfied() && remaining > 0) {
        remaining = condition.awaitNanos(remaining);
    }

    if (!conditionSatisfied()) {
        handleTimeout();
    }
} finally {
    lock.unlock();
}
~~~

The loop still needs to check the condition because of possible spurious wakeups or being woken when the condition is no longer true. `awaitNanos` supports managing remaining time using the API's monotonic clock.

## 13. Choosing an Appropriate Time Resolution

Merely using nanoseconds does not give an application nanosecond precision. Representation units and the actual resolution of the clock/operating system are two different things.

| Unit | When Commonly Used | Notes |
|---|---|---|
| Days/hours/minutes | Business scheduling, long durations | Easy to read, rarely needs fine resolution |
| Seconds | API timeouts, normal periodic schedules | Fits many service configurations |
| Milliseconds | I/O waits, request timeouts, common latency measurement | Actual resolution depends on platform |
| Microseconds | Certain measurements or protocols needing sub-ms units | Does not guarantee scheduler response accurate to µs |
| Nanoseconds | Measuring duration with `nanoTime`, wait APIs needing small units | Actual precision does not equal declared resolution |

If an API accepts nanoseconds, it means it accepts the timeout value in ns units; it does not mean the OS will wake the thread to the exact nanosecond.

Do not convert back and forth between finer and coarser units unnecessarily. Every conversion from a finer unit to a coarser unit can discard fractional parts.

## 14. Common Mistakes When Using TimeUnit

| Mistake | Consequence | Fix |
|---|---|---|
| Passing the wrong unit into an API | Timeout is many times longer or shorter than intended | Use the `TimeUnit` enum directly at the call site |
| Manually multiplying `seconds * 1000` | Can overflow `long` | Use `TimeUnit.SECONDS.toMillis(...)` |
| Converting ms to seconds and continuing to use it | Loses the millisecond portion | Keep a unit fine enough for required precision |
| Thinking `toSeconds(999 ms)` returns a decimal | Result is `0` due to `long` type | Choose a finer target unit or use an appropriate representation |
| Thinking `nanoTime()` is a timestamp | Value has no epoch origin | Only use differences to measure duration |
| Using `currentTimeMillis()` to measure long timeouts | The system clock can be adjusted | Use `nanoTime()` to measure elapsed time |
| Using sleep for synchronization | Creates no synchronization relationship between threads | Use latch, lock, condition, or queue |
| Passing the full timeout again after each wakeup | Total wait time can exceed the limit | Calculate remaining time from a start mark |
| Assuming all timeout APIs handle 0 identically | May lead to unexpected behavior | Read the contract of the specific API |
| Thinking nanosecond units guarantee nanosecond accuracy | Misunderstanding scheduler and clock capabilities | Distinguish representation unit from actual resolution |

## 15. Practice Example: Overall Timeout for a Wait Operation

Suppose an operation needs to wait for data to appear. It may be woken multiple times, yet total wait time must not exceed a limit. We use `BlockingQueue.poll` with remaining time:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueTimeoutDemo {

    static String awaitItem(
            BlockingQueue<String> queue,
            long timeout,
            TimeUnit unit) throws InterruptedException {

        long timeoutNanos = unit.toNanos(timeout);
        long start = System.nanoTime();

        while (true) {
            long elapsed = System.nanoTime() - start;
            long remaining = timeoutNanos - elapsed;

            if (remaining <= 0) {
                return null;
            }

            String item = queue.poll(
                remaining,
                TimeUnit.NANOSECONDS
            );

            if (item != null) {
                return item;
            }

            // poll hết thời gian chờ; vòng lặp kiểm tra lại deadline.
        }
    }
}
~~~

The method takes a timeout along with its unit, converts it to nanoseconds once, and then computes remaining time based on `nanoTime`. `poll` can throw `InterruptedException`, which is propagated to the caller so the caller can decide the stopping policy.

In this example, `null` means no element was retrieved before the wait time expired. The queue does not permit `null` elements, so the result can serve as a timeout signal. If the system has more result states, use a dedicated result type to distinguish timeouts, closed data sources, and other scenarios.

When `timeout` is 0 or negative, the calculation yields a non-positive remaining time and the method returns immediately. If business rules need a different convention, validate parameters at the start of the method.

## 16. Self-Check Exercises

### Exercise 1 — Unit Conversion

What is the result of the following expression?

~~~java
long value = TimeUnit.SECONDS.convert(
    2750,
    TimeUnit.MILLISECONDS
);
~~~

**Answer:** `2`. 2750 ms equals 2.75 seconds; the fractional part is truncated when the result is `long` seconds.

### Exercise 2 — Identifying the Target Unit

~~~java
long value = TimeUnit.MILLISECONDS.toSeconds(2500);
~~~

**Answer:** `2`. The enum before `toSeconds` is `MILLISECONDS`, while the method name explicitly states the target unit is seconds.

### Exercise 3 — Timeout and Precision

A developer calls `TimeUnit.SECONDS.convert(999, TimeUnit.MILLISECONDS)` and gets `0`. Does that mean the source operation took zero time?

**Answer:** No. The duration is 999 ms, less than one second; when converted to `long` seconds, the fractional part is truncated, resulting in 0.

### Exercise 4 — Choosing a Clock

A method needs to know how much time has elapsed since processing started. Should it use `System.currentTimeMillis()` or `System.nanoTime()`?

**Answer:** Use `System.nanoTime()` and compute the difference between the end reading and the start reading. `currentTimeMillis()` is better suited for calendar-clock timestamps.

### Exercise 5 — Distinguishing Timeout and Duration

Does `TimeUnit.SECONDS.sleep(5)` guarantee the thread resumes running after exactly five seconds?

**Answer:** No. This is a sleep request per the operation's contract, yet the actual time scheduled to resume depends on the operating system and runtime load.

### Exercise 6 — Overall Timeout

A loop waiting for a condition calls `await(5, SECONDS)` on every wakeup. If it wakes up spuriously three times, can total time exceed five seconds?

**Answer:** Yes. Each iteration supplies a brand-new full timeout. Record the start time or remaining time and subtract elapsed time after each wakeup.

### Exercise 7 — Saturation on Conversion

A very large duration value is converted from days to nanoseconds and the result is `Long.MAX_VALUE`. Can you conclude the exact duration equals that value?

**Answer:** No. This may be a saturated result because the true value exceeded the representable range of `long`.

### Exercise 8 — Choosing an API

You need to wait for an item in a queue for at most 300 ms, and if none arrives, proceed with timeout handling. Which method should you use?

**Answer:** `queue.poll(300, TimeUnit.MILLISECONDS)`. This is a timed wait method and can throw `InterruptedException`, which must be handled or propagated.

## 17. Key Takeaways for Modern Java

**`TimeUnit` makes the time unit an explicit part of the API call.** The enum provides seven units from nanoseconds to days, `toX` and `convert` methods for conversion, along with wait utilities such as `sleep`, `timedWait`, and `timedJoin`. When converting from a finer unit to a coarser one, fractional parts are truncated; when a result exceeds the `long` range, conversion saturates instead of wrapping around.

Use `TimeUnit` directly with `Future`, `BlockingQueue`, `Lock`, `CountDownLatch`, `ExecutorService`, and `ScheduledExecutorService`. Distinguish durations from calendar points in time; use `System.nanoTime()` to measure elapsed time and `System.currentTimeMillis()` for system-clock timestamps. For an overall timeout across multiple waits, compute remaining time from a starting mark instead of re-supplying the full timeout. Representing a unit in nanoseconds does not guarantee the scheduler has nanosecond accuracy; always design according to the API contract and actual platform resolution.
